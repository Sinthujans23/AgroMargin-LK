from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data/processed/vegetables_2017_2026.csv"

OUTPUT = ROOT / "results/eda"
OUTPUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(DATA)

TARGET = "retail_price_lkr"

df = df.sort_values(
    ["product_code", "period_index"]
)

print("=" * 65)
print("AGROMARGIN-LK - EXPLORATORY DATA ANALYSIS")
print("=" * 65)

print("\nTotal rows:", len(df))
print("Products:", df["product_code"].nunique())
print("Valid prices:", df[TARGET].notna().sum())
print("Missing prices:", df[TARGET].isna().sum())

print("\nMissing percentage:",
      round(df[TARGET].isna().mean() * 100, 2))

print("\nDuplicate keys:",
      df.duplicated(
          ["product_code", "period_index"]
      ).sum())

print("\nPrice statistics:")
print(df[TARGET].describe())

# Approximate dates for visualization only.
# These are not actual collection dates.

df["plot_date"] = pd.to_datetime({
    "year": df["year"],
    "month": df["month"],
    "day": 1 + (df["week_of_month"] - 1) * 7
})

# 1. Product statistics

summary = df.groupby(
    ["product_code", "commodity"]
)[TARGET].agg(
    ["count", "mean", "median", "std", "min", "max"]
).reset_index()

summary["coefficient_of_variation"] = (
    summary["std"] / summary["mean"]
)

summary.to_csv(
    OUTPUT / "price_statistics.csv",
    index=False
)

# 2. Historical price trends

selected = [
    "Brinjal_LCVEG_1kg",
    "Carrot_UPCVEG_1kg",
    "Green_Chillies_LCVEG_1kg",
    "Tomatoe_No1._UPCVEG_1kg",
    "Beans_Green_UPCVEG_1kg"
]

fig, ax = plt.subplots(figsize=(14, 7))

for product in selected:

    temp = df[df["product_code"] == product]

    if not temp.empty:
        ax.plot(
            temp["plot_date"],
            temp[TARGET],
            label=temp["commodity"].iloc[0],
            linewidth=1
        )

ax.set_title("Historical Vegetable Retail Prices")
ax.set_xlabel("Year")
ax.set_ylabel("Price (LKR/kg)")
ax.legend()
ax.grid(alpha=0.2)

fig.tight_layout()
fig.savefig(
    OUTPUT / "historical_price_trends.png",
    dpi=200
)
plt.close(fig)

# 3. Missing values by commodity

missing = (
    df.groupby("commodity")[TARGET]
    .apply(lambda x: x.isna().mean() * 100)
    .sort_values()
)

fig, ax = plt.subplots(figsize=(12, 9))

missing.plot(kind="barh", ax=ax)

ax.set_title("Missing Price Observations")
ax.set_xlabel("Missing observations (%)")

fig.tight_layout()
fig.savefig(
    OUTPUT / "missing_values.png",
    dpi=200
)
plt.close(fig)

# 4. Price distribution

fig, ax = plt.subplots(figsize=(14, 9))

groups = [
    group[TARGET].dropna().values
    for _, group in df.groupby("commodity")
]

labels = list(
    df.groupby("commodity").groups.keys()
)

ax.boxplot(
    groups,
    tick_labels=labels,
    orientation="horizontal",
    showfliers=True
)

ax.set_title("Vegetable Price Distributions")
ax.set_xlabel("Price (LKR/kg)")

fig.tight_layout()
fig.savefig(
    OUTPUT / "price_distribution.png",
    dpi=200
)
plt.close(fig)

# 5. Seasonal patterns

seasonal = df.pivot_table(
    index="commodity",
    columns="month",
    values=TARGET,
    aggfunc="median"
)

# Normalize each vegetable by its median
# to compare seasonal patterns.

seasonal = seasonal.div(
    seasonal.median(axis=1),
    axis=0
)

fig, ax = plt.subplots(figsize=(13, 10))

im = ax.imshow(
    seasonal.values,
    aspect="auto",
    cmap="coolwarm"
)

ax.set_xticks(range(len(seasonal.columns)))
ax.set_xticklabels(seasonal.columns)

ax.set_yticks(range(len(seasonal.index)))
ax.set_yticklabels(seasonal.index)

ax.set_title("Relative Monthly Price Patterns")
ax.set_xlabel("Month")

fig.colorbar(im, ax=ax)

fig.tight_layout()
fig.savefig(
    OUTPUT / "seasonal_patterns.png",
    dpi=200
)
plt.close(fig)

# 6. Price change and volatility

wide = df.pivot(
    index="period_index",
    columns="commodity",
    values=TARGET
).sort_index()

# Preserve missing reporting periods.

wide = wide.reindex(
    range(wide.index.min(), wide.index.max() + 1)
)

returns = wide.pct_change(fill_method=None)

returns = returns.replace(
    [np.inf, -np.inf], np.nan
)

volatility = (
    returns.std() * 100
).sort_values(ascending=False)

volatility.to_csv(
    OUTPUT / "price_volatility.csv",
    header=["period_change_std_pct"]
)

fig, ax = plt.subplots(figsize=(12, 9))

volatility.sort_values().plot(
    kind="barh",
    ax=ax
)

ax.set_title("Vegetable Price Volatility")
ax.set_xlabel("Standard deviation of price changes (%)")

fig.tight_layout()
fig.savefig(
    OUTPUT / "price_volatility.png",
    dpi=200
)
plt.close(fig)

# 7. Correlation of price changes

corr = returns.corr(min_periods=48)

corr.to_csv(
    OUTPUT / "price_change_correlation.csv"
)

fig, ax = plt.subplots(figsize=(15, 13))

im = ax.imshow(
    corr.values,
    cmap="coolwarm",
    vmin=-1,
    vmax=1
)

ax.set_xticks(range(len(corr.columns)))
ax.set_xticklabels(
    corr.columns,
    rotation=90,
    fontsize=8
)

ax.set_yticks(range(len(corr.index)))
ax.set_yticklabels(
    corr.index,
    fontsize=8
)

ax.set_title("Vegetable Price Change Correlations")

fig.colorbar(im, ax=ax)

fig.tight_layout()
fig.savefig(
    OUTPUT / "price_correlation.png",
    dpi=200
)
plt.close(fig)

print("\nTOP 5 VOLATILE VEGETABLES:")
print(volatility.head(5))

print("\nEDA completed successfully.")
print("Results saved to:", OUTPUT)
