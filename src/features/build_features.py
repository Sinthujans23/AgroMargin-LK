from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

DATA = (
    ROOT / "data/processed/"
    "vegetables_2017_2026.csv"
)

OUTPUT = ROOT / "data/features"
OUTPUT.mkdir(parents=True, exist_ok=True)

TARGET = "retail_price_lkr"

LAGS = [1, 2, 3, 4, 8, 12, 24, 48]

print("=" * 65)
print("AGROMARGIN-LK - FEATURE ENGINEERING")
print("=" * 65)

df = pd.read_csv(DATA)

assert not df.duplicated(
    ["product_code", "period_index"]
).any()

df = df.sort_values(
    ["product_code", "period_index"]
)

all_features = []

first_period = int(df["period_index"].min())
last_period = int(df["period_index"].max())

for product_code, group in df.groupby("product_code"):

    group = group.copy()

    metadata = group.iloc[0]

    # Preserve the complete reporting timeline.
    # Missing periods must not shift lag features.

    group = group.set_index("period_index")

    group = group.reindex(
        range(first_period, last_period + 1)
    )

    group.index.name = "period_index"

    group["product_code"] = product_code
    group["commodity"] = metadata["commodity"]
    group["category"] = metadata["category"]
    group["unit"] = metadata["unit"]

    group["year"] = group.index // 48

    group["month"] = (
        (group.index % 48) // 4 + 1
    )

    group["week_of_month"] = (
        group.index % 4 + 1
    )

    # 1. Historical lag features

    for lag in LAGS:

        group[f"lag_{lag}"] = (
            group[TARGET].shift(lag)
        )

    # 2. Shift before rolling:
    # excludes the current target price.

    history = group[TARGET].shift(1)

    group["rolling_mean_4"] = (
        history.rolling(
            4, min_periods=3
        ).mean()
    )

    group["rolling_mean_12"] = (
        history.rolling(
            12, min_periods=8
        ).mean()
    )

    group["rolling_std_4"] = (
        history.rolling(
            4, min_periods=3
        ).std()
    )

    group["rolling_std_12"] = (
        history.rolling(
            12, min_periods=8
        ).std()
    )

    group["rolling_min_4"] = (
        history.rolling(
            4, min_periods=3
        ).min()
    )

    group["rolling_max_4"] = (
        history.rolling(
            4, min_periods=3
        ).max()
    )

    # 3. Historical price changes

    group["price_change_1"] = (
        group["lag_1"] / group["lag_2"] - 1
    ) * 100

    group["price_change_4"] = (
        group["lag_1"] / group[TARGET].shift(5) - 1
    ) * 100

    group["momentum_4"] = (
        group["lag_1"] - group[TARGET].shift(5)
    )

    # 4. Seasonal features

    group["month_sin"] = np.sin(
        2 * np.pi * (group["month"] - 1) / 12
    )

    group["month_cos"] = np.cos(
        2 * np.pi * (group["month"] - 1) / 12
    )

    group["trend_index"] = (
        group.index - first_period
    )

    # 5. Reporting period identifier

    group["reporting_period"] = (
        group["year"].astype(str)
        + "-"
        + group["month"].astype(str).str.zfill(2)
        + "-W"
        + group["week_of_month"].astype(str)
    )

    all_features.append(
        group.reset_index()
    )

features = pd.concat(
    all_features,
    ignore_index=True
)

features = features.replace(
    [np.inf, -np.inf],
    np.nan
)

FEATURE_COLUMNS = [
    "product_code",
    "category",
    "month",
    "week_of_month",
    "month_sin",
    "month_cos",
    "trend_index",
    *[f"lag_{lag}" for lag in LAGS],
    "rolling_mean_4",
    "rolling_mean_12",
    "rolling_std_4",
    "rolling_std_12",
    "rolling_min_4",
    "rolling_max_4",
    "price_change_1",
    "price_change_4",
    "momentum_4"
]

METADATA_COLUMNS = [
    "period_index",
    "reporting_period",
    "year",
    "commodity",
    "unit"
]

features = features[
    METADATA_COLUMNS
    + FEATURE_COLUMNS
    + [TARGET]
]

print("\nRows before filtering:", len(features))

# Never impute target prices.
# Require sufficient historical information.

features = features.dropna(
    subset=[
        TARGET,
        "lag_1",
        "lag_2",
        "rolling_mean_4",
        "rolling_mean_12"
    ]
).copy()

features = features.sort_values(
    ["period_index", "product_code"]
).reset_index(drop=True)

assert not features.duplicated(
    ["product_code", "period_index"]
).any()

assert (features[TARGET] > 0).all()

features.to_csv(
    OUTPUT / "vegetable_ml_features.csv",
    index=False
)

print("\nFinal feature rows:", len(features))
print("Number of features:", len(FEATURE_COLUMNS))
print("Products:", features["product_code"].nunique())

print("\nFEATURE COLUMNS:")

for i, feature in enumerate(FEATURE_COLUMNS, 1):
    print(f"{i}. {feature}")

print("\nMissing feature values:")

print(
    features[FEATURE_COLUMNS]
    .isna()
    .sum()
    .sort_values(ascending=False)
    .to_string()
)

print("\nRows by year:")

print(
    features.groupby("year")
    .size()
    .to_string()
)

print("\nFirst period:",
      features["reporting_period"].min())

print("Last period:",
      features["reporting_period"].max())

print("\nSample records:")

print(
    features[
        [
            "reporting_period",
            "commodity",
            "lag_1",
            "rolling_mean_4",
            TARGET
        ]
    ].head(10).to_string(index=False)
)

print("\nFeature engineering completed.")
print("Saved:", OUTPUT / "vegetable_ml_features.csv")
