import sys
import json

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from scipy.stats import norm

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

from metrics import evaluate_regression

from inference import (
    predict_ebm,
    predict_ngboost,
    predict_distribution
)


OUTPUT = ROOT / "results/final_evaluation"
OUTPUT.mkdir(parents=True, exist_ok=True)

print("=" * 75)
print("AGROMARGIN-LK - FINAL TEST EVALUATION")
print("=" * 75)

test = pd.read_csv(
    SPLITS / "test.csv"
)

X = test[FEATURES]
y = test[TARGET].to_numpy()

lag = test["lag_1"].to_numpy()

print("\nTest records:", len(test))

print(
    "Test period:",
    test["reporting_period"].min(),
    "to",
    test["reporting_period"].max()
)

results = []

predictions = test[
    [
        "period_index",
        "reporting_period",
        "product_code",
        "commodity",
        TARGET
    ]
].copy()


def record(name, prediction):

    prediction = np.maximum(
        np.asarray(prediction), 0
    )

    if not np.isfinite(prediction).all():
        raise ValueError(
            f"Invalid prediction: {name}"
        )

    metrics = evaluate_regression(
        y, prediction
    )

    results.append({
        "Model": name,
        **metrics
    })

    predictions[name] = prediction

    print(
        f"{name}: "
        f"MAE={metrics['MAE']:.4f}, "
        f"RMSE={metrics['RMSE']:.4f}, "
        f"R2={metrics['R2']:.4f}"
    )


# 1. Baselines

record("Naive", lag)

record(
    "Seasonal_Naive",
    test["lag_48"].fillna(
        test["lag_1"]
    )
)

linear = joblib.load(
    MODEL_DIR / "linear_regression.pkl"
)

record(
    "Linear_Regression",
    linear.predict(X)
)

forest = joblib.load(
    MODEL_DIR / "random_forest.pkl"
)

record(
    "Random_Forest",
    forest.predict(X)
)


# 2. Original EBM

original_ebm = joblib.load(
    MODEL_DIR / "ebm_model.pkl"
)

record(
    "Original_EBM",
    original_ebm.predict(X)
)


# 3. Original NGBoost

original_ngb = joblib.load(
    MODEL_DIR / "ngboost_model.pkl"
)

original_dist = (
    original_ngb["model"].pred_dist(
        original_ngb["preprocessor"]
        .transform(X)
    )
)

record(
    "Original_NGBoost",
    original_dist.loc
)


# 4. Optimized EBM

ebm = joblib.load(
    MODEL_DIR / "ebm_optimized.pkl"
)

record(
    "Optimized_EBM",
    predict_ebm(ebm, test)
)


# 5. Optimized NGBoost

ngboost = joblib.load(
    MODEL_DIR / "ngboost_optimized.pkl"
)

record(
    "Optimized_NGBoost",
    predict_ngboost(ngboost, test)
)


# 6. Final point forecast comparison

summary = pd.DataFrame(results)

naive_mae = summary.loc[
    summary["Model"] == "Naive",
    "MAE"
].iloc[0]

summary["MAE_Improvement_pct"] = (
    (naive_mae - summary["MAE"])
    / naive_mae
) * 100

summary = summary.sort_values("MAE")

summary.to_csv(
    OUTPUT / "final_model_comparison.csv",
    index=False
)

print("\nFINAL MODEL COMPARISON")

print(
    summary[
        [
            "Model",
            "MAE",
            "RMSE",
            "R2",
            "MAPE",
            "WAPE",
            "MAE_Improvement_pct"
        ]
    ].round(4).to_string(index=False)
)


# 7. Probabilistic model evaluation

prob_model = joblib.load(
    MODEL_DIR / "ngboost_probabilistic.pkl"
)

with open(
    MODEL_DIR / "calibration.json",
    encoding="utf-8"
) as file:

    calibration = json.load(file)

dist = predict_distribution(
    prob_model, test
)

loc = dist["loc"]
scale = dist["scale"]

actual_return = np.log(y / lag)

nll = float(
    -np.mean(
        norm.logpdf(
            actual_return,
            loc=loc,
            scale=scale
        ) - np.log(y)
    )
)

predictions["Probabilistic_Median"] = (
    dist["median"]
)

predictions["Price_Increase_Probability"] = (
    dist["increase_probability"]
)

actual_increase = (y > lag).astype(int)

brier_score = float(
    np.mean(
        (
            dist["increase_probability"]
            - actual_increase
        ) ** 2
    )
)

prob_results = []

for confidence in [80, 90, 95]:

    nominal = confidence / 100

    original = predict_distribution(
        prob_model,
        test,
        confidence=nominal
    )

    multiplier = calibration[
        "intervals"
    ][str(confidence)]["multiplier"]

    lower_cal = lag * np.exp(
        loc - multiplier * scale
    )

    upper_cal = lag * np.exp(
        loc + multiplier * scale
    )

    for name, lower, upper in [
        (
            "Uncalibrated",
            original["lower"],
            original["upper"]
        ),
        (
            "Calibrated",
            lower_cal,
            upper_cal
        )
    ]:

        coverage = np.mean(
            (y >= lower) & (y <= upper)
        ) * 100

        width = np.mean(upper - lower)

        alpha = 1 - nominal

        interval_score = (
            upper - lower
            + (2 / alpha)
            * np.maximum(lower - y, 0)
            + (2 / alpha)
            * np.maximum(y - upper, 0)
        )

        prob_results.append({
            "Confidence": confidence,
            "Method": name,
            "Coverage": coverage,
            "Mean_Width": width,
            "Interval_Score": np.mean(
                interval_score
            )
        })

        predictions[
            f"{name}_Lower_{confidence}"
        ] = lower

        predictions[
            f"{name}_Upper_{confidence}"
        ] = upper


prob_summary = pd.DataFrame(
    prob_results
)

prob_summary.to_csv(
    OUTPUT / "probabilistic_evaluation.csv",
    index=False
)

print("\nPROBABILISTIC EVALUATION")

print(
    prob_summary.round(4)
    .to_string(index=False)
)

print("\nUncalibrated price NLL:", round(nll, 4))

print(
    "Price increase Brier score:",
    round(brier_score, 4)
)

with open(
    OUTPUT / "distribution_metrics.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump({
        "Uncalibrated_NLL": nll,
        "Price_Increase_Brier": brier_score
    }, file, indent=4)


# 8. Vegetable-wise performance

vegetable_results = []

for code, group in predictions.groupby(
    "product_code"
):

    for name in [
        "Naive",
        "Optimized_EBM",
        "Optimized_NGBoost"
    ]:

        metrics = evaluate_regression(
            group[TARGET],
            group[name]
        )

        vegetable_results.append({
            "product_code": code,
            "commodity": group[
                "commodity"
            ].iloc[0],
            "Model": name,
            "Samples": len(group),
            **metrics
        })

vegetable_summary = pd.DataFrame(
    vegetable_results
)

vegetable_summary.to_csv(
    OUTPUT / "vegetable_wise_metrics.csv",
    index=False
)


# 9. Monthly performance

monthly_results = []

predictions["month"] = predictions[
    "reporting_period"
].str[:7]

for month, group in predictions.groupby(
    "month"
):

    for name in [
        "Naive",
        "Optimized_EBM",
        "Optimized_NGBoost"
    ]:

        metrics = evaluate_regression(
            group[TARGET],
            group[name]
        )

        monthly_results.append({
            "Month": month,
            "Model": name,
            "Samples": len(group),
            **metrics
        })

pd.DataFrame(monthly_results).to_csv(
    OUTPUT / "monthly_metrics.csv",
    index=False
)


# 10. Save predictions locally

predictions.to_csv(
    OUTPUT / "test_predictions.csv",
    index=False
)


# 11. Model comparison charts

for metric in ["MAE", "RMSE", "R2", "WAPE"]:

    fig, ax = plt.subplots(
        figsize=(12, 6)
    )

    ax.bar(
        summary["Model"],
        summary[metric]
    )

    ax.set_title(
        f"Final Test Comparison - {metric}"
    )

    ax.set_ylabel(metric)

    ax.tick_params(
        axis="x", rotation=30
    )

    ax.grid(
        axis="y", alpha=0.2
    )

    fig.tight_layout()

    fig.savefig(
        OUTPUT / f"test_{metric}.png",
        dpi=200
    )

    plt.close(fig)


# 12. Actual vs predicted plots

selected_products = [
    "Brinjal_LCVEG_1kg",
    "Carrot_UPCVEG_1kg",
    "Green_Chillies_LCVEG_1kg",
    "Tomatoe_No1._UPCVEG_1kg",
    "Beans_Green_UPCVEG_1kg"
]

for code in selected_products:

    group = predictions[
        predictions["product_code"] == code
    ].sort_values("period_index")

    if group.empty:
        continue

    fig, ax = plt.subplots(
        figsize=(12, 6)
    )

    periods = group["period_index"]

    ax.plot(
        periods,
        group[TARGET],
        label="Actual",
        linewidth=2
    )

    ax.plot(
        periods,
        group["Optimized_NGBoost"],
        label="NGBoost Point Forecast",
        linestyle="--"
    )

    ax.plot(
        periods,
        group["Probabilistic_Median"],
        label="Probabilistic Median",
        linestyle=":"
    )

    ax.fill_between(
        periods,
        group["Calibrated_Lower_90"],
        group["Calibrated_Upper_90"],
        alpha=0.2,
        label="Calibrated 90% Interval"
    )

    ax.set_title(
        group["commodity"].iloc[0]
        + " - Final Test Forecast"
    )

    ax.set_ylabel("Price (LKR/kg)")

    ax.set_xlabel("Reporting Period")

    ticks = group.iloc[::4]

    ax.set_xticks(
        ticks["period_index"],
        ticks["reporting_period"],
        rotation=30
    )

    ax.legend()

    ax.grid(alpha=0.2)

    fig.tight_layout()

    fig.savefig(
        OUTPUT / f"forecast_{code}.png",
        dpi=200
    )

    plt.close(fig)


print("\nFINAL TEST EVALUATION COMPLETED")

print(
    "Lowest observed test MAE:",
    summary.iloc[0]["Model"]
)

print(
    "Preselected primary point model:",
    "Optimized_NGBoost"
)

print("Results saved to:", OUTPUT)
