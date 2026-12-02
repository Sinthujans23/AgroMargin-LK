import re
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]

SOURCE_URL = (
    "https://www.statistics.gov.lk/"
    "InflationAndPrices/StaticalInformation/RetailPrices"
)

OUTPUT = ROOT / "data/raw/dcs/report_manifest.csv"
OUTPUT.parent.mkdir(parents=True, exist_ok=True)

response = requests.get(
    SOURCE_URL,
    timeout=60,
    headers={"User-Agent": "AgroMargin-LK Academic Research"}
)
response.raise_for_status()

soup = BeautifulSoup(response.text, "html.parser")

pattern = re.compile(
    r"([1-5])(?:st|nd|rd|th)\s+week\s+"
    r"([A-Za-z]+)\s+(20\d{2})",
    re.IGNORECASE
)

records = []

for link in soup.find_all("a", href=True):

    text = " ".join(link.get_text(" ", strip=True).split())
    match = pattern.search(text)

    if not match:
        continue

    week, month, year = match.groups()
    year = int(year)

    if not 2020 <= year <= 2026:
        continue

    try:
        month_number = pd.to_datetime(
            month, format="%B"
        ).month
    except ValueError:
        continue

    records.append({
        "year": year,
        "month": month_number,
        "week_of_month": int(week),
        "report_title": text,
        "source_url": urljoin(
            SOURCE_URL, link["href"]
        )
    })

if not records:
    raise RuntimeError("No matching reports discovered.")

df = pd.DataFrame(records)

df = (
    df.drop_duplicates()
    .sort_values(["year", "month", "week_of_month"])
    .reset_index(drop=True)
)

df.to_csv(OUTPUT, index=False)

print("=" * 65)
print("AGROMARGIN-LK - OFFICIAL DATA DISCOVERY")
print("=" * 65)

print("\nTotal report links:", len(df))

print("\nReporting periods per year:")
print(
    df.drop_duplicates(
        ["year", "month", "week_of_month"]
    ).groupby("year").size()
)

print("\nFirst five reports:")
print(df.head().to_string(index=False))

print("\nLatest five reports:")
print(df.tail().to_string(index=False))

conflicts = df.duplicated(
    ["year", "month", "week_of_month"],
    keep=False
)

print("\nConflicting period links:", conflicts.sum())
print("\nManifest saved:", OUTPUT)
