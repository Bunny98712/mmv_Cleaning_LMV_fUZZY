import re
import pandas as pd
import clickhouse_connect

from rapidfuzz import fuzz, process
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

FROM live_elk.vehicle_registration_jan_to_june

""")

####################################################################################
# LOAD LMV MASTER
####################################################################################

master = client.query_df("""

SELECT

record_id,
manufacturer,
model

FROM vehicle_masters.lmv_master

WHERE is_current=1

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
# CLEAN MASTER
####################################################################################

master["manufacturer_clean"]=master.manufacturer.apply(clean)
master["model_clean"]=master.model.apply(clean)

####################################################################################
# CLEAN REGISTRATION
####################################################################################

registration["make_clean"]=registration["VEHICLE MAKE"].apply(clean)
registration["model_clean"]=registration["VEHICLE MODEL VARIANT"].apply(clean)

####################################################################################
# MANUFACTURER DICTIONARY
####################################################################################

master_makes=master.manufacturer_clean.unique().tolist()

####################################################################################
# MANUFACTURER MATCH
####################################################################################

manufacturer_cache={}

print("Matching manufacturers...")

for make in tqdm(registration.make_clean.unique(), desc="Manufacturers"):

    match=process.extractOne(

        make,
        master_makes,
        scorer=fuzz.token_set_ratio

    )

    if match:

        manufacturer_cache[make]={

            "manufacturer":match[0],
            "score":match[1]

        }

####################################################################################
# PRE-GROUP MASTER BY MANUFACTURER
# (this was the actual bottleneck: the old code re-filtered `master` on every
#  single registration row instead of once per manufacturer. Same manufacturer
#  showing up in 500 registration rows meant filtering the master table 500 times
#  for identical results. Grouping once fixes that.)
####################################################################################

master_groups = {

    manu: sub_df

    for manu, sub_df in master.groupby("manufacturer_clean")

}

####################################################################################
# MATCH MODELS
####################################################################################

results=[]

print("Matching models...")

for _,row in tqdm(registration.iterrows(), total=len(registration), desc="Models"):

    reg_make=row.make_clean
    reg_model=row.model_clean

    if reg_make not in manufacturer_cache:

        results.append({

            "vehicle_make":row["VEHICLE MAKE"],
            "vehicle_model_variant":row["VEHICLE MODEL VARIANT"],
            "matched_manufacturer":"",
            "matched_model":"",
            "manufacturer_score":0,
            "model_score":0,
            "final_score":0,
            "status":"NO_MATCH",
            "record_id":""

        })

        continue

    matched_make=manufacturer_cache[reg_make]["manufacturer"]

    make_score=manufacturer_cache[reg_make]["score"]

    subset=master_groups.get(matched_make)

    best_score=0
    best_row=None

    if subset is not None:

        for _,m in subset.iterrows():

            ts=fuzz.token_set_ratio(reg_model,m.model_clean)

            pr=fuzz.partial_ratio(reg_model,m.model_clean)

            tr=fuzz.token_sort_ratio(reg_model,m.model_clean)

            rr=fuzz.ratio(reg_model,m.model_clean)

            final=(

                ts*0.40+

                pr*0.30+

                tr*0.20+

                rr*0.10

            )

            if final>best_score:

                best_score=final

                best_row=m

    if best_row is None:

        results.append({

            "vehicle_make":row["VEHICLE MAKE"],
            "vehicle_model_variant":row["VEHICLE MODEL VARIANT"],
            "matched_manufacturer":"",
            "matched_model":"",
            "manufacturer_score":make_score,
            "model_score":0,
            "final_score":0,
            "status":"NO_MATCH",
            "record_id":""

        })

    else:

        status="MATCH"

        if best_score<80:

            status="NO_MATCH"

        elif best_score<90:

            status="REVIEW"

        results.append({

            "vehicle_make":row["VEHICLE MAKE"],
            "vehicle_model_variant":row["VEHICLE MODEL VARIANT"],

            "matched_manufacturer":best_row.manufacturer,

            "matched_model":best_row.model,

            "manufacturer_score":make_score,

            "model_score":best_score,

            "final_score":(make_score*0.30)+(best_score*0.70),

            "status":status,

            "record_id":str(best_row.record_id)

        })

####################################################################################
# SAVE
####################################################################################

output=pd.DataFrame(results)

####################################################################################
# CREATE TABLE
####################################################################################

client.command("""

CREATE TABLE IF NOT EXISTS live_elk.vehicle_registration_jan_to_june_clean_version

(

vehicle_make String,

vehicle_model_variant String,

matched_manufacturer String,

matched_model String,

manufacturer_score Float32,

model_score Float32,

final_score Float32,

status String,

record_id String

)

ENGINE=MergeTree

ORDER BY(vehicle_make,vehicle_model_variant)

""")

####################################################################################
# INSERT
####################################################################################

client.insert_df(

"live_elk.vehicle_registration_jan_to_june_clean_version",

output

)

print(output.head())

print()

print(output.status.value_counts())
