import time

import joblib
import numpy as np
import pandas as pd

from sklearn.pipeline import Pipeline
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor

from config import (
    SPLITS,
    MODEL_DIR,
    RESULTS_DIR,
    FEATURES,
    TARGET,
    RANDOM_STATE
)

from metrics import evaluate_regression
from preprocessing import build_preprocessor


print("=" * 65)
print("AGROMARGIN-LK - BASELINE MODEL TRAINING")
print("=" * 65)

train = pd.read_csv(SPLITS / "train.csv")

val = pd.read_csv(
    SPLITS / "validation.csv"
)

X_train = train[FEATURES]
y_train = train[TARGET]

X_val = val[FEATURES]
y_val = val[TARGET]

results = []

predictions = val[
    [
        "reporting_period",
        "product_code",
        "commodity",
        TARGET
    ]
].copy()


def record_result(name, prediction, seconds=0):

    prediction = np.maximum(
        np.asarray(prediction), 0
    )

    metrics = evaluate_regression(
        y_val, prediction
    )

    results.append({
        "Model": name,
        **metrics,
        "Training_seconds": seconds
    })

    predictions[name] = prediction

    print(f"\n{name}")

    for metric, value in metrics.items():
        print(f"{metric}: {value:.4f}")


# 1. Naive baseline

record_result(
    "Naive",
    val["lag_1"]
)


# 2. Seasonal Naive baseline
# Fall back to lag_1 if last year's price
# is unavailable.

seasonal_prediction = (
    val["lag_48"]
    .fillna(val["lag_1"])
)

record_result(
    "Seasonal_Naive",
    seasonal_prediction
)

print(
    "Seasonal fallback rows:",
    val["lag_48"].isna().sum()
)


# 3. Linear Regression

linear = Pipeline([
    (
        "preprocessor",
        build_preprocessor(scale=True)
    ),
    (
        "model",
        LinearRegression()
    )
])

start = time.perf_counter()

linear.fit(X_train, y_train)

elapsed = time.perf_counter() - start

record_result(
    "Linear_Regression",
    linear.predict(X_val),
    elapsed
)

joblib.dump(
    linear,
    MODEL_DIR / "linear_regression.pkl"
)


# 4. Random Forest

forest = Pipeline([
    (
        "preprocessor",
        build_preprocessor()
    ),
    (
        "model",
        RandomForestRegressor(
            n_estimators=200,
            max_depth=12,
            min_samples_leaf=3,
            random_state=RANDOM_STATE,
            n_jobs=-1
        )
    )
])

start = time.perf_counter()

forest.fit(X_train, y_train)

elapsed = time.perf_counter() - start

record_result(
    "Random_Forest",
    forest.predict(X_val),
    elapsed
)

joblib.dump(
    forest,
    MODEL_DIR / "random_forest.pkl"
)


# 5. Save validation results

summary = pd.DataFrame(results)

summary = summary.sort_values("MAE")

summary.to_csv(
    RESULTS_DIR / "baseline_validation.csv",
    index=False
)

predictions.to_csv(
    RESULTS_DIR / "baseline_predictions.csv",
    index=False
)

print("\n" + "=" * 65)
print("BASELINE VALIDATION COMPARISON")
print("=" * 65)

print(
    summary[
        [
            "Model",
            "MAE",
            "RMSE",
            "R2",
            "MAPE",
            "WAPE"
        ]
    ].round(4).to_string(index=False)
)

print("\nBaseline training completed.")
