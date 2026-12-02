import sys

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(
    0, str(ROOT / "src/models")
)

from config import (
    SPLITS,
    MODEL_DIR,
    FEATURES,
    TARGET
)

from inference import predict_ngboost


OUTPUT = ROOT / "results/explainability"
OUTPUT.mkdir(parents=True, exist_ok=True)

bundle = joblib.load(
    MODEL_DIR / "ngboost_optimized.pkl"
)

val = pd.read_csv(
    SPLITS / "validation.csv"
)

y = val[TARGET].to_numpy()

baseline_prediction = predict_ngboost(
    bundle, val
)

baseline_mae = np.mean(
    np.abs(y - baseline_prediction)
)

rng = np.random.default_rng(42)

results = []

print("=" * 65)
print("NGBOOST PERMUTATION IMPORTANCE")
print("=" * 65)

print("Baseline MAE:", baseline_mae)

for feature in FEATURES:

    errors = []

    for repeat in range(5):

        shuffled = val.copy()

        shuffled[feature] = rng.permutation(
            val[feature].to_numpy()
        )

        prediction = predict_ngboost(
            bundle, shuffled
        )

        mae = np.mean(
            np.abs(y - prediction)
        )

        errors.append(
            mae - baseline_mae
        )

    results.append({
        "Feature": feature,
        "MAE_Increase": np.mean(errors),
        "Importance_Std": np.std(errors)
    })

    print(
        feature,
        round(np.mean(errors), 4)
    )

importance = pd.DataFrame(
    results
).sort_values(
    "MAE_Increase",
    ascending=False
)

importance.to_csv(
    OUTPUT / "ngboost_permutation_importance.csv",
    index=False
)

top = importance.head(15).sort_values(
    "MAE_Increase"
)

fig, ax = plt.subplots(
    figsize=(10, 7)
)

ax.barh(
    top["Feature"],
    top["MAE_Increase"],
    xerr=top["Importance_Std"]
)

ax.set_title(
    "NGBoost Hybrid - Permutation Importance"
)

ax.set_xlabel(
    "Increase in MAE (LKR/kg)"
)

ax.grid(axis="x", alpha=0.2)

fig.tight_layout()

fig.savefig(
    OUTPUT / "ngboost_importance.png",
    dpi=200
)

plt.close(fig)

print("\nTOP 10 IMPORTANT FEATURES")

print(
    importance.head(10)
    .round(4)
    .to_string(index=False)
)

print("\nNGBoost explanation completed.")

