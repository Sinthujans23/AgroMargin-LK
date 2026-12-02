from pathlib import Path
import re
import calendar

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

RAW = ROOT / "data/raw/dcs/dashboard"
OUTPUT = ROOT / "data/processed"
REPORTS = ROOT / "reports"

OUTPUT.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

SOURCE_URL = (
    "https://www.statistics.gov.lk/"
    "DashBoard/Prices/Prices_Data.php"
)

print("=" * 65)
print("AGROMARGIN-LK - DATA PREPROCESSING")
print("=" * 65)

# 1. Load official extracted data

prices = pd.read_csv(RAW / "prices.csv")
products = pd.read_csv(RAW / "pip.csv")
unavailable = pd.read_csv(RAW / "uvbl.csv")

print("\nRaw prices shape:", prices.shape)
print("Product metadata shape:", products.shape)
print("Unavailable data shape:", unavailable.shape)

# 2. Validate source structure

assert "Date" in prices.columns
assert "Date" in unavailable.columns

assert {
    "product", "name", "category"
}.issubset(products.columns)

assert not prices["Date"].duplicated().any()
assert not unavailable["Date"].duplicated().any()
assert not products["product"].duplicated().any()

assert set(prices.columns) - {"Date"} == set(
    products["product"]
)

# 3. Convert wide format to long format

long_df = prices.melt(
    id_vars=["Date"],
    var_name="product_code",
    value_name="raw_price"
)

reasons = unavailable.melt(
    id_vars=["Date"],
    var_name="product_code",
    value_name="missing_reason"
)

long_df = long_df.merge(
    reasons,
    on=["Date", "product_code"],
    how="left",
    validate="one_to_one"
)

long_df = long_df.merge(
    products,
    left_on="product_code",
    right_on="product",
    how="left",
    validate="many_to_one"
)

long_df = long_df.rename(
    columns={"name": "commodity"}
)

long_df = long_df.drop(columns=["product"])

print("\nLong format rows:", len(long_df))

# 4. Normalize reporting periods

MONTHS = {
    name.lower(): i
    for i, name in enumerate(
        calendar.month_abbr
    )
    if i > 0
}


def parse_period(value):

    match = re.fullmatch(
        r"W([1-4])\.([A-Za-z]+)\.(\d{4})",
        str(value).strip()
    )

    if not match:
        raise ValueError(
            f"Invalid reporting period: {value}"
        )

    week = int(match.group(1))
    month_text = match.group(2).lower()
    year = int(match.group(3))

    # Explicit source spelling correction
    if month_text == "auge":
        month_text = "aug"

    month = MONTHS.get(month_text[:3])

    if month is None:
        raise ValueError(
            f"Unknown month: {month_text}"
        )

    return year, month, week


periods = long_df["Date"].apply(parse_period)

long_df[
    ["year", "month", "week_of_month"]
] = pd.DataFrame(
    periods.tolist(),
    index=long_df.index
)

# Reporting period index:
# Four official reporting slots per month

long_df["period_index"] = (
    long_df["year"] * 48
    + (long_df["month"] - 1) * 4
    + long_df["week_of_month"] - 1
)

long_df["reporting_period"] = (
    long_df["year"].astype(str)
    + "-"
    + long_df["month"].astype(str).str.zfill(2)
    + "-W"
    + long_df["week_of_month"].astype(str)
)

# 5. Clean numeric prices

long_df["retail_price_lkr"] = pd.to_numeric(
    long_df["raw_price"]
    .astype(str)
    .str.replace(",", "", regex=False)
    .str.strip(),
    errors="coerce"
)

valid_price = (
    np.isfinite(long_df["retail_price_lkr"])
    & (long_df["retail_price_lkr"] > 0)
)

long_df["retail_price_lkr"] = (
    long_df["retail_price_lkr"]
    .where(valid_price)
)

long_df["missing_reason"] = (
    long_df["missing_reason"].fillna("")
)

long_df["price_available"] = (
    long_df["retail_price_lkr"].notna()
)

# 6. Extract measurement unit

long_df["unit"] = (
    long_df["product_code"]
    .str.rsplit("_", n=1)
    .str[-1]
    .str.lower()
)

# 7. Add provenance

long_df["source_agency"] = "DCS Sri Lanka"
long_df["source_url"] = SOURCE_URL

# 8. Validate normalized keys

assert not long_df.duplicated(
    ["product_code", "period_index"]
).any(), "Duplicate normalized reporting periods"

long_df = long_df.sort_values(
    ["product_code", "period_index"]
).reset_index(drop=True)

# 9. Save all commodity records

long_df.to_csv(
    OUTPUT / "dcs_all_commodities_2017_2026.csv",
    index=False
)

# 10. Inspect available categories

print("\nAVAILABLE CATEGORIES:")

print(
    products.groupby("category")
    .size()
    .to_string()
)

# 11. Select vegetable products

vegetables = long_df[
    long_df["category"].str.contains(
        "vegetable",
        case=False,
        na=False
    )
].copy()

assert not vegetables.empty

# Preserve missing observations
# for correct time-series alignment

vegetables.to_csv(
    OUTPUT / "vegetables_2017_2026.csv",
    index=False
)

recent = vegetables[
    vegetables["year"] >= 2020
].copy()

recent.to_csv(
    OUTPUT / "vegetables_2020_2026.csv",
    index=False
)

# 12. Generate data quality report

quality = vegetables.groupby(
    ["product_code", "commodity", "unit"]
).agg(
    total_records=("period_index", "size"),
    valid_prices=("retail_price_lkr", "count"),
    min_price=("retail_price_lkr", "min"),
    max_price=("retail_price_lkr", "max"),
    mean_price=("retail_price_lkr", "mean")
).reset_index()

quality["missing_prices"] = (
    quality["total_records"]
    - quality["valid_prices"]
)

quality["coverage_pct"] = (
    quality["valid_prices"]
    / quality["total_records"] * 100
).round(2)

quality.to_csv(
    REPORTS / "vegetable_data_quality.csv",
    index=False
)

# 13. Final summary

print("\n" + "=" * 65)
print("PREPROCESSING SUMMARY")
print("=" * 65)

print("All commodity rows:", len(long_df))
print("All valid prices:",
      long_df["price_available"].sum())

print("\nVegetable products:",
      vegetables["product_code"].nunique())

print("Vegetable rows:", len(vegetables))

print("Valid vegetable prices:",
      vegetables["price_available"].sum())

print("Missing vegetable prices:",
      vegetables["retail_price_lkr"].isna().sum())

print("\n2020-2026 vegetable rows:", len(recent))

print("2020-2026 valid prices:",
      recent["price_available"].sum())

print("\nFirst reporting period:",
      vegetables["reporting_period"].min())

print("Latest reporting period:",
      vegetables["reporting_period"].max())

print("\nVEGETABLE DATA QUALITY:")

print(
    quality[
        [
            "commodity",
            "total_records",
            "valid_prices",
            "missing_prices",
            "coverage_pct"
        ]
    ].to_string(index=False)
)

print("\nPreprocessing completed.")
print("Datasets saved to:", OUTPUT)
print("Quality report saved to:", REPORTS)
