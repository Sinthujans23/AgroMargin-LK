import time
import json

import joblib
import numpy as np
import pandas as pd

from interpret.glassbox import (
    ExplainableBoostingRegressor
)

from config import (
    SPLITS,
    MODEL_DIR,
    RESULTS_DIR,
    FEATURES,
    CATEGORICAL_FEATURES,
    TARGET,
    RANDOM_STATE
)

from metrics import evaluate_regression


print("=" * 75)
print("AGROMARGIN-LK - EBM OPTIMIZATION")
print("=" * 75)

train = pd.read_csv(SPLITS / "train.csv")
val = pd.read_csv(SPLITS / "validation.csv")

X_train = train[FEATURES]
X_val = val[FEATURES]

y_train = train[TARGET].to_numpy()
y_val = val[TARGET].to_numpy()

lag_train = train["lag_1"].to_numpy()
lag_val = val["lag_1"].to_numpy()

feature_types = [
    "nominal"
    if f in CATEGORICAL_FEATURES
    else "continuous"
    for f in FEATURES
]

target_modes = [
    "direct",
    "residual",
    "log_return"
]

configurations = [
    {
        "learning_rate": 0.03,
        "max_rounds": 1000,
        "interactions": 0,
        "min_samples_leaf": 5
    },
    {
        "learning_rate": 0.03,
        "max_rounds": 2000,
        "interactions": 0,
        "min_samples_leaf": 10
    },
    {
        "learning_rate": 0.02,
        "max_rounds": 1500,
        "interactions": 3,
        "min_samples_leaf": 10
    },
    {
        "learning_rate": 0.05,
        "max_rounds": 1000,
        "interactions": 5,
        "min_samples_leaf": 5
    }
]


def transform_target(y, lag, mode):

    if mode == "residual":
        return y - lag

    if mode == "log_return":
        return np.log(y / lag)

    return y


def restore_prediction(pred, lag, mode):

    if mode == "residual":
        return lag + pred

    if mode == "log_return":
        return lag * np.exp(
            np.clip(pred, -5, 5)
        )

    return pred


baseline = evaluate_regression(
    y_val, lag_val
)

print("\nNaive MAE:", baseline["MAE"])

results = []

best_mae = float("inf")
best_bundle = None
best_prediction = None

experiment = 0

for mode in target_modes:

    transformed_target = transform_target(
        y_train, lag_train, mode
    )

    for params in configurations:

        experiment += 1

        print(
            f"\nExperiment {experiment}/12"
            f" | {mode}"
        )

        print(params)

        model = ExplainableBoostingRegressor(
            feature_names=FEATURES,
            feature_types=feature_types,
            max_bins=128,
            max_interaction_bins=32,
            validation_size=0,
            outer_bags=1,
            early_stopping_rounds=0,
            random_state=RANDOM_STATE,
            n_jobs=-1,
            **params
        )

        start = time.perf_counter()

        model.fit(
            X_train,
            transformed_target
        )

        elapsed = (
            time.perf_counter() - start
        )

        raw_prediction = model.predict(
            X_val
        )

        restored = restore_prediction(
            raw_prediction,
            lag_val,
            mode
        )

        # Alpha controls how much we trust
        # the EBM prediction versus Naive.

        for alpha in [
            0.0, 0.25, 0.5, 0.75, 1.0
        ]:

            prediction = (
                alpha * restored
                + (1 - alpha) * lag_val
            )

            prediction = np.maximum(
                prediction, 0
            )

            metrics = evaluate_regression(
                y_val,
                prediction
            )

            improvement = (
                (
                    baseline["MAE"]
                    - metrics["MAE"]
                )
                / baseline["MAE"]
            ) * 100

            result = {
                "experiment": experiment,
                "target_mode": mode,
                "alpha": alpha,
                **params,
                **metrics,
                "MAE_Improvement_pct": improvement,
                "Training_seconds": elapsed
            }

            results.append(result)

            if metrics["MAE"] < best_mae:

                best_mae = metrics["MAE"]

                best_bundle = {
                    "model": model,
                    "target_mode": mode,
                    "alpha": alpha,
                    "features": FEATURES,
                    "params": params,
                    "validation_metrics": metrics
                }

                best_prediction = prediction.copy()

        print(
            "Best MAE so far:",
            round(best_mae, 4)
        )


summary = pd.DataFrame(results)

summary = summary.sort_values(
    "MAE"
).reset_index(drop=True)

summary.to_csv(
    RESULTS_DIR / "ebm_optimization.csv",
    index=False
)

joblib.dump(
    best_bundle,
    MODEL_DIR / "ebm_optimized.pkl"
)

predictions = val[
    [
        "reporting_period",
        "product_code",
        "commodity",
        TARGET
    ]
].copy()

predictions["prediction"] = best_prediction

predictions.to_csv(
    RESULTS_DIR / "ebm_optimized_predictions.csv",
    index=False
)

metadata = {
    key: value
    for key, value in best_bundle.items()
    if key != "model"
}

with open(
    RESULTS_DIR / "ebm_best_config.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        metadata,
        file,
        indent=4
    )

print("\n" + "=" * 75)
print("TOP 10 EBM CONFIGURATIONS")
print("=" * 75)

print(
    summary[
        [
            "experiment",
            "target_mode",
            "alpha",
            "MAE",
            "RMSE",
            "R2",
            "MAPE",
            "MAE_Improvement_pct"
        ]
    ].head(10).round(4).to_string(
        index=False
    )
)

print("\nBEST CONFIGURATION")

print(json.dumps(metadata, indent=4))

print("\nOriginal EBM MAE: 54.9665")
print("Naive MAE:", round(baseline["MAE"], 4))
print("Optimized MAE:", round(best_mae, 4))

if best_bundle["alpha"] == 0:

    print(
        "\nWARNING: Selected prediction is "
        "Naive only. EBM has not improved MAE."
    )

print("\nEBM optimization completed.")
