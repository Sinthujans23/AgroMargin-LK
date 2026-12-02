from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data/features/vegetable_ml_features.csv"

OUTPUT = ROOT / "data/features/splits"
OUTPUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(DATA)

train = df[df["year"] <= 2024].copy()

validation = df[df["year"] == 2025].copy()

test = df[df["year"] == 2026].copy()

assert not train.empty
assert not validation.empty
assert not test.empty

assert (
    train["period_index"].max()
    < validation["period_index"].min()
)

assert (
    validation["period_index"].max()
    < test["period_index"].min()
)

assert len(train) + len(validation) + len(test) == len(df)

print("=" * 65)
print("AGROMARGIN-LK - CHRONOLOGICAL DATA SPLIT")
print("=" * 65)

for name, split in [
    ("train", train),
    ("validation", validation),
    ("test", test)
]:

    split.to_csv(
        OUTPUT / f"{name}.csv",
        index=False
    )

    print(f"\n{name.upper()}")

    print("Rows:", len(split))

    print(
        "Percentage:",
        round(len(split) / len(df) * 100, 2)
    )

    print(
        "Products:",
        split["product_code"].nunique()
    )

    print(
        "Start:",
        split["reporting_period"].min()
    )

    print(
        "End:",
        split["reporting_period"].max()
    )

print("\nTotal rows:", len(df))
print("Temporal overlap: None")
print("Dataset splitting completed.")
