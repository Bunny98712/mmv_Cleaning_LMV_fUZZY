import requests
import json
from bs4 import BeautifulSoup

url = "https://www.cardekho.com/hyundai/creta/specs"

headers = {
    "User-Agent": "Mozilla/5.0"
}

html = requests.get(url, headers=headers).text
soup = BeautifulSoup(html, "html.parser")

# JSON-LD
json_ld = json.loads(
    soup.find("script", {"type":"application/ld+json"}).text
)

car = json_ld[0]
engine = car["vehicleEngine"][0]

print(engine["engineDisplacement"]["value"])
print(engine["enginePower"]["value"])
print(engine["torque"]["value"])

# Tables
tables = soup.find_all("table")

for i, table in enumerate(tables):
    print(f"\nTABLE {i}")
    print(table.get_text("\n", strip=True))