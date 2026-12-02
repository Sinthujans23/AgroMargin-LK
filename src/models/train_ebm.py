import time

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


print("=" * 65)
print("AGROMARGIN-LK - EBM MODEL TRAINING")
print("=" * 65)

train = pd.read_csv(SPLITS / "train.csv")

val = pd.read_csv(
    SPLITS / "validation.csv"
)

X_train = train[FEATURES]
y_train = train[TARGET]

X_val = val[FEATURES]
y_val = val[TARGET]

feature_types = [
    "nominal"
    if feature in CATEGORICAL_FEATURES
    else "continuous"
    for feature in FEATURES
]

model = ExplainableBoostingRegressor(
    feature_names=FEATURES,
    feature_types=feature_types,
    interactions=5,
    learning_rate=0.03,
    max_bins=128,
    max_interaction_bins=32,
    max_rounds=1500,
    min_samples_leaf=5,
    validation_size=0,
    outer_bags=1,
    early_stopping_rounds=0,
    random_state=RANDOM_STATE,
    n_jobs=-1
)

print("\nTraining EBM model...")

start = time.perf_counter()

model.fit(X_train, y_train)

elapsed = time.perf_counter() - start

prediction = np.maximum(
    model.predict(X_val), 0
)

metrics = evaluate_regression(
    y_val, prediction
)

print("\nEBM VALIDATION RESULTS")

for name, value in metrics.items():
    print(f"{name}: {value:.4f}")

print(f"\nTraining time: {elapsed:.2f} seconds")

joblib.dump(
    model,
    MODEL_DIR / "ebm_model.pkl"
)

summary = pd.DataFrame([{
    "Model": "EBM",
    **metrics,
    "Training_seconds": elapsed
}])

summary.to_csv(
    RESULTS_DIR / "ebm_validation.csv",
    index=False
)

predictions = val[
    [
        "reporting_period",
        "product_code",
        "commodity",
        TARGET
    ]
].copy()

predictions["EBM"] = prediction

predictions.to_csv(
    RESULTS_DIR / "ebm_predictions.csv",
    index=False
)

importance = pd.DataFrame({
    "Feature": model.term_names_,
    "Importance": model.term_importances()
})

importance = importance.sort_values(
    "Importance",
    ascending=False
)

importance.to_csv(
    RESULTS_DIR / "ebm_feature_importance.csv",
    index=False
)

print("\nTOP 10 IMPORTANT FEATURES")

print(
    importance.head(10)
    .to_string(index=False)
)

print("\nEBM training completed.")
