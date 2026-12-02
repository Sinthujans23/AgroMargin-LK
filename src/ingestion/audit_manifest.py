from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

manifest = pd.read_csv(
    ROOT / "data/raw/dcs/report_manifest.csv"
)

expected = {
    (year, month, week)
    for year in range(2020, 2027)
    for month in range(1, 13)
    for week in range(1, 5)
    if (year, month) <= (2026, 11)
}

actual = set(
    manifest[
        ["year", "month", "week_of_month"]
    ].itertuples(index=False, name=None)
)

missing = sorted(expected - actual)

coverage = len(expected & actual) / len(expected) * 100

print("=" * 60)
print("AGROMARGIN-LK - DATA COVERAGE AUDIT")
print("=" * 60)

print("Expected periods:", len(expected))
print("Available periods:", len(expected & actual))
print("Missing periods:", len(missing))
print(f"Coverage: {coverage:.2f}%")

print("\nMissing reporting periods:")

for year, month, week in missing:
    print(f"{year}-{month:02d}-W{week}")

print("\nUnexpected periods:", sorted(actual - expected))

output = ROOT / "reports/missing_periods.csv"
output.parent.mkdir(parents=True, exist_ok=True)

pd.DataFrame(
    missing,
    columns=["year", "month", "week_of_month"]
).to_csv(output, index=False)

print("\nAudit saved:", output)
