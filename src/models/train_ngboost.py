import time

import joblib
import numpy as np
import pandas as pd

from ngboost import NGBRegressor
from ngboost.distns import Normal
from ngboost.scores import LogScore

from sklearn.tree import DecisionTreeRegressor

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
print("AGROMARGIN-LK - NGBOOST MODEL TRAINING")
print("=" * 65)

train = pd.read_csv(SPLITS / "train.csv")

val = pd.read_csv(
    SPLITS / "validation.csv"
)

X_train = train[FEATURES]
y_train = train[TARGET].to_numpy()

X_val = val[FEATURES]
y_val = val[TARGET].to_numpy()

preprocessor = build_preprocessor()

X_train_processed = (
    preprocessor.fit_transform(X_train)
)

X_val_processed = (
    preprocessor.transform(X_val)
)

base_learner = DecisionTreeRegressor(
    max_depth=3,
    min_samples_leaf=10,
    random_state=RANDOM_STATE
)

model = NGBRegressor(
    Dist=Normal,
    Score=LogScore,
    Base=base_learner,
    natural_gradient=True,
    n_estimators=500,
    learning_rate=0.03,
    minibatch_frac=1.0,
    verbose=True,
    verbose_eval=50,
    random_state=RANDOM_STATE
)

print("\nTraining NGBoost model...")

start = time.perf_counter()

model.fit(
    X_train_processed,
    y_train
)

elapsed = time.perf_counter() - start

distribution = model.pred_dist(
    X_val_processed
)

mean = np.asarray(
    distribution.loc
)

std = np.asarray(
    distribution.scale
)

prediction = np.maximum(mean, 0)

# 90% prediction interval

lower = distribution.ppf(0.05)
upper = distribution.ppf(0.95)

metrics = evaluate_regression(
    y_val, prediction
)

coverage = np.mean(
    (y_val >= lower)
    & (y_val <= upper)
) * 100

interval_width = np.mean(
    upper - lower
)

nll = -np.mean(
    distribution.logpdf(y_val)
)

print("\nNGBOOST VALIDATION RESULTS")

for name, value in metrics.items():
    print(f"{name}: {value:.4f}")

print("\nPROBABILISTIC EVALUATION")

print(
    f"90% Interval Coverage: "
    f"{coverage:.2f}%"
)

print(
    f"Mean Interval Width: "
    f"{interval_width:.2f} LKR"
)

print(
    f"Negative Log Likelihood: "
    f"{nll:.4f}"
)

print(
    "Negative lower bounds:",
    int(np.sum(lower < 0))
)

print(
    f"\nTraining time: "
    f"{elapsed:.2f} seconds"
)

joblib.dump(
    {
        "model": model,
        "preprocessor": preprocessor,
        "features": FEATURES
    },
    MODEL_DIR / "ngboost_model.pkl"
)

summary = pd.DataFrame([{
    "Model": "NGBoost",
    **metrics,
    "PICP_90": coverage,
    "MPIW_90": interval_width,
    "NLL": nll,
    "Training_seconds": elapsed
}])

summary.to_csv(
    RESULTS_DIR / "ngboost_validation.csv",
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

predictions["NGBoost"] = prediction
predictions["predicted_std"] = std
predictions["lower_90"] = lower
predictions["upper_90"] = upper

predictions.to_csv(
    RESULTS_DIR / "ngboost_predictions.csv",
    index=False
)

print("\nNGBoost training completed.")
