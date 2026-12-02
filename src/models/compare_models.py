import pandas as pd

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt

from config import RESULTS_DIR

files = [
    "baseline_validation.csv",
    "ebm_validation.csv",
    "ngboost_validation.csv"
]

results = pd.concat(
    [
        pd.read_csv(RESULTS_DIR / file)
        for file in files
    ],
    ignore_index=True
)

baseline_mae = results.loc[
    results["Model"] == "Naive",
    "MAE"
].iloc[0]

results["MAE_Improvement_pct"] = (
    (baseline_mae - results["MAE"])
    / baseline_mae
) * 100

results = results.sort_values("MAE")

results.to_csv(
    RESULTS_DIR / "model_comparison.csv",
    index=False
)

print("=" * 80)
print("AGROMARGIN-LK - MODEL COMPARISON")
print("=" * 80)

columns = [
    "Model",
    "MAE",
    "RMSE",
    "R2",
    "MAPE",
    "WAPE",
    "MAE_Improvement_pct"
]

print(
    results[columns]
    .round(4)
    .to_string(index=False)
)

for metric in ["MAE", "RMSE", "R2", "WAPE"]:

    fig, ax = plt.subplots(
        figsize=(10, 6)
    )

    ax.bar(
        results["Model"],
        results[metric]
    )

    ax.set_title(
        f"Validation Model Comparison - {metric}"
    )

    ax.set_ylabel(metric)

    ax.tick_params(
        axis="x",
        rotation=25
    )

    ax.grid(
        axis="y",
        alpha=0.2
    )

    fig.tight_layout()

    fig.savefig(
        RESULTS_DIR / f"comparison_{metric}.png",
        dpi=200
    )

    plt.close(fig)

print("\nLowest validation MAE:")

print(
    results.iloc[0]["Model"]
)

print("\nComparison completed.")
