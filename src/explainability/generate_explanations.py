import sys
import json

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
    TARGET
)

from inference import predict_ebm

from ebm_explainer import (
    global_importance,
    explain_prediction
)


OUTPUT = ROOT / "results/explainability"

OUTPUT.mkdir(
    parents=True,
    exist_ok=True
)

print("=" * 70)
print("AGROMARGIN-LK - EXPLAINABLE AI")
print("=" * 70)

bundle = joblib.load(
    MODEL_DIR / "ebm_optimized.pkl"
)

model = bundle["model"]

val = pd.read_csv(
    SPLITS / "validation.csv"
)


# 1. Global feature importance

importance = global_importance(bundle)

importance.to_csv(
    OUTPUT / "ebm_global_importance.csv",
    index=False
)

print("\nGLOBAL FEATURE IMPORTANCE")

print(
    importance.head(10)
    .round(4)
    .to_string(index=False)
)

top = importance.head(15).sort_values(
    "Importance"
)

fig, ax = plt.subplots(
    figsize=(10, 7)
)

ax.barh(
    top["Feature"],
    top["Importance_pct"]
)

ax.set_title(
    "Optimized EBM - Global Feature Importance"
)

ax.set_xlabel(
    "Relative importance (%)"
)

ax.grid(axis="x", alpha=0.2)

fig.tight_layout()

fig.savefig(
    OUTPUT / "global_importance.png",
    dpi=200
)

plt.close(fig)


# 2. EBM feature shape functions

global_explanation = model.explain_global()

shape_features = importance[
    "Feature"
].head(6).tolist()

for feature in shape_features:

    index = model.term_names_.index(
        feature
    )

    data = global_explanation.data(index)

    names = np.asarray(data["names"])
    scores = np.asarray(data["scores"])

    if scores.ndim != 1:
        continue

    fig, ax = plt.subplots(
        figsize=(10, 5)
    )

    if len(names) == len(scores) + 1:

        edges = names.astype(float)

        ax.stairs(
            scores,
            edges
        )

    elif len(names) == len(scores):

        if np.issubdtype(
            names.dtype,
            np.number
        ):

            ax.plot(
                names,
                scores
            )

        else:

            ax.bar(
                names.astype(str),
                scores
            )

            ax.tick_params(
                axis="x",
                rotation=45
            )

    else:

        plt.close(fig)
        continue

    ax.axhline(
        0,
        linestyle="--",
        alpha=0.5
    )

    ax.set_title(
        f"EBM Shape Function - {feature}"
    )

    ax.set_xlabel(feature)

    ax.set_ylabel(
        "Contribution to predicted log return"
    )

    fig.tight_layout()

    fig.savefig(
        OUTPUT / f"shape_{feature}.png",
        dpi=200
    )

    plt.close(fig)


# 3. Missing-value contributions

missing_scores = []

for i, name in enumerate(
    model.term_names_
):

    scores = np.asarray(
        model.term_scores_[i]
    )

    if scores.ndim == 1:

        missing_scores.append({
            "Feature": name,
            "Missing_Log_Return_Score":
                float(scores[0])
        })

pd.DataFrame(missing_scores).to_csv(
    OUTPUT / "missing_value_scores.csv",
    index=False
)


# 4. Local explanations

products = [
    "Brinjal_LCVEG_1kg",
    "Carrot_UPCVEG_1kg",
    "Green_Chillies_LCVEG_1kg",
    "Tomatoe_No1._UPCVEG_1kg",
    "Beans_Green_UPCVEG_1kg"
]

local_summary = []

for code in products:

    row = val[
        val["product_code"] == code
    ].sort_values(
        "period_index"
    ).tail(1)

    if row.empty:
        continue

    explanation = explain_prediction(
        bundle, row
    )

    contributions = explanation[
        "contributions"
    ]

    prediction = predict_ebm(
        bundle, row
    )[0]

    assert np.isclose(
        prediction,
        explanation["predicted_price"],
        atol=1e-6
    )

    contributions.to_csv(
        OUTPUT / f"local_{code}.csv",
        index=False
    )

    commodity = row[
        "commodity"
    ].iloc[0]

    summary = {
        "commodity": commodity,
        "reporting_period":
            row["reporting_period"].iloc[0],
        "actual_price":
            float(row[TARGET].iloc[0]),
        "previous_price":
            explanation["previous_price"],
        "predicted_price":
            explanation["predicted_price"],
        "base_price":
            explanation["base_price"],
        "price_change":
            explanation["price_change"]
    }

    local_summary.append(summary)

    print("\nLOCAL EXPLANATION:", commodity)

    print(json.dumps(summary, indent=2))

    print(
        contributions.head(5)
        .round(4)
        .to_string(index=False)
    )

    plot_data = contributions.head(
        10
    ).sort_values(
        "Price_Contribution_LKR"
    )

    values = plot_data[
        "Price_Contribution_LKR"
    ]

    colors = [
        "#26866a" if value >= 0
        else "#c65c50"
        for value in values
    ]

    fig, ax = plt.subplots(
        figsize=(10, 6)
    )

    ax.barh(
        plot_data["Feature"],
        values,
        color=colors
    )

    ax.axvline(
        0,
        color="black",
        linewidth=0.8
    )

    ax.set_title(
        f"Local Price Explanation - {commodity}"
    )

    ax.set_xlabel(
        "Allocated price contribution (LKR/kg)"
    )

    fig.tight_layout()

    fig.savefig(
        OUTPUT / f"local_{code}.png",
        dpi=200
    )

    plt.close(fig)


pd.DataFrame(local_summary).to_csv(
    OUTPUT / "local_explanation_summary.csv",
    index=False
)

print("\nEXPLAINABILITY ANALYSIS COMPLETED")

print("Results:", OUTPUT)
