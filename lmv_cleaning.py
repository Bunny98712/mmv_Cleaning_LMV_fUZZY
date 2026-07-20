import re
import pandas as pd
import clickhouse_connect

from tqdm import tqdm

####################################################################################
# CLICKHOUSE CONNECTION
####################################################################################

client = clickhouse_connect.get_client(
    host="localhost",
    port=5002,
    username="vahan_retail_admin",
    password="Ret@il938",
    database="live_elk"
)

####################################################################################
# LOAD DISTINCT REGISTRATION DATA
####################################################################################

registration = client.query_df("""

SELECT DISTINCT

    `VEHICLE MAKE`,
    `VEHICLE MODEL VARIANT`

FROM live_elk.vehicle_registration_retail_data_jan_to_june

""")

####################################################################################
# LOAD LMV_MAPPING
# vehicle_make + vehicle_model_variant is the raw string pair that has already
# been resolved to mi_manufacturer / mi_model / mi_variants. This is now the
# ONLY source of truth -- no fuzzy fallback. A registration row either matches
# an entry here exactly (post-cleaning) or it doesn't.
####################################################################################

mapping = client.query_df("""

SELECT

vehicle_make,
vehicle_model_variant,
mi_manufacturer,
mi_model,
mi_variants

FROM live_elk.LMV_MAPPING

""")

####################################################################################
# CLEANING
####################################################################################

REMOVE_WORDS = {

'PETROL',
'DIESEL',
'CNG',
'LPG',
'EV',
'ELECTRIC',
'BS3',
'BS4',
'BS6',
'BS III',
'BS IV',
'BS VI',
'MANUAL',
'AUTOMATIC',
'AT',
'MT',
'AMT',
'CVT',
'DCT',
'DSG',
'4WD',
'2WD',
'4X4',
'AWD',
'FWD',
'RWD',
'NEW',
'FACELIFT',
'MY22',
'MY23',
'MY24',
'MY25',
'MY26'

}

####################################################################################

def clean(text):

    if pd.isna(text):
        return ""

    text = str(text).upper()

    text = re.sub(r'[^A-Z0-9 ]',' ',text)

    words=[]

    for w in text.split():

        if w not in REMOVE_WORDS:

            words.append(w)

    text=" ".join(words)

    text=re.sub(r'\s+',' ',text).strip()

    return text

####################################################################################

def make_key(make, model_variant):

    return clean(make) + "|" + clean(model_variant)

####################################################################################
# BUILD EXACT-MATCH LOOKUP FROM LMV_MAPPING
# If the same cleaned key appears more than once with different resolutions,
# that's a data quality problem in the mapping table -- we keep the first
# occurrence and report how many collisions were dropped, rather than picking
# silently.
####################################################################################

mapping["match_key"] = mapping.apply(

    lambda r: make_key(r.vehicle_make, r.vehicle_model_variant),
    axis=1

)

dupe_count = mapping.duplicated(subset="match_key").sum()

if dupe_count:

    print(f"WARNING: {dupe_count} duplicate keys in LMV_MAPPING after cleaning -- keeping first occurrence for each.")

mapping_lookup = (

    mapping.drop_duplicates(subset="match_key", keep="first")
    .set_index("match_key")[["mi_manufacturer", "mi_model", "mi_variants"]]
    .to_dict(orient="index")

)

####################################################################################
# EXACT MATCH REGISTRATION AGAINST MAPPING
####################################################################################

results = []

print("Matching against LMV_MAPPING (exact match only)...")

for _, row in tqdm(registration.iterrows(), total=len(registration), desc="Rows"):

    key = make_key(row["VEHICLE MAKE"], row["VEHICLE MODEL VARIANT"])

    hit = mapping_lookup.get(key)

    if hit is None:

        results.append({

            "vehicle_make": row["VEHICLE MAKE"],
            "vehicle_model_variant": row["VEHICLE MODEL VARIANT"],
            "matched_manufacturer": "",
            "matched_model": "",
            "matched_variant": "",
            "status": "NO_MATCH"

        })

    else:

        results.append({

            "vehicle_make": row["VEHICLE MAKE"],
            "vehicle_model_variant": row["VEHICLE MODEL VARIANT"],
            "matched_manufacturer": hit["mi_manufacturer"],
            "matched_model": hit["mi_model"],
            "matched_variant": hit["mi_variants"],
            "status": "MATCH"

        })

####################################################################################
# SAVE -- SPLIT INTO CLEANED / UNCLEANED
####################################################################################

output = pd.DataFrame(results)

cleaned_output = output[output.status == "MATCH"].reset_index(drop=True)

uncleaned_output = output[output.status == "NO_MATCH"].reset_index(drop=True)

####################################################################################
# CREATE TABLES
####################################################################################

client.command("""

CREATE TABLE IF NOT EXISTS live_elk.vehicle_registration_jan_to_june_clean_version

(

vehicle_make String,

vehicle_model_variant String,

matched_manufacturer String,

matched_model String,

matched_variant String,

status String

)

ENGINE=MergeTree

ORDER BY(vehicle_make,vehicle_model_variant)

""")

client.command("""

CREATE TABLE IF NOT EXISTS live_elk.vehicle_registration_jan_to_june_uncleaned_version

(

vehicle_make String,

vehicle_model_variant String,

matched_manufacturer String,

matched_model String,

matched_variant String,

status String

)

ENGINE=MergeTree

ORDER BY(vehicle_make,vehicle_model_variant)

""")

####################################################################################
# INSERT
####################################################################################

client.insert_df(

"live_elk.vehicle_registration_jan_to_june_clean_version",

cleaned_output

)

client.insert_df(

"live_elk.vehicle_registration_jan_to_june_uncleaned_version",

uncleaned_output

)

print("Cleaned:", len(cleaned_output))

print("Uncleaned:", len(uncleaned_output))

print()

print(output.status.value_counts())