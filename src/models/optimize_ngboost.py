import json
import time

import joblib
import numpy as np
import pandas as pd

from scipy.stats import norm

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


print("=" * 75)
print("AGROMARGIN-LK - NGBOOST OPTIMIZATION")
print("=" * 75)

train = pd.read_csv(SPLITS / "train.csv")
val = pd.read_csv(SPLITS / "validation.csv")

X_train = train[FEATURES]
X_val = val[FEATURES]

y_train = train[TARGET].to_numpy()
y_val = val[TARGET].to_numpy()

lag_train = train["lag_1"].to_numpy()
lag_val = val["lag_1"].to_numpy()

preprocessor = build_preprocessor()

X_train_p = preprocessor.fit_transform(
    X_train
)

X_val_p = preprocessor.transform(
    X_val
)

baseline = evaluate_regression(
    y_val, lag_val
)

target_modes = [
    "direct",
    "residual",
    "log_return"
]

configurations = [
    {
        "max_depth": 2,
        "min_samples_leaf": 20,
        "n_estimators": 300,
        "learning_rate": 0.03
    },
    {
        "max_depth": 3,
        "min_samples_leaf": 15,
        "n_estimators": 400,
        "learning_rate": 0.02
    },
    {
        "max_depth": 3,
        "min_samples_leaf": 10,
        "n_estimators": 500,
        "learning_rate": 0.03
    }
]


def transform_target(y, lag, mode):

    if mode == "residual":
        return y - lag

    if mode == "log_return":
        return np.log(y / lag)

    return y


def restore_values(values, lag, mode):

    if mode == "residual":
        return lag + values

    if mode == "log_return":
        return lag * np.exp(values)

    return values


results = []

best_mae = float("inf")
best_nll = float("inf")

best_bundle = None
best_probabilistic_bundle = None
best_predictions = None

experiment = 0

for mode in target_modes:

    transformed_y = transform_target(
        y_train, lag_train, mode
    )

    for params in configurations:

        experiment += 1

        print(
            f"\nExperiment {experiment}/9"
            f" | {mode}"
        )

        print(params)

        base = DecisionTreeRegressor(
            max_depth=params["max_depth"],
            min_samples_leaf=params[
                "min_samples_leaf"
            ],
            random_state=RANDOM_STATE
        )

        model = NGBRegressor(
            Dist=Normal,
            Score=LogScore,
            Base=base,
            natural_gradient=True,
            n_estimators=params[
                "n_estimators"
            ],
            learning_rate=params[
                "learning_rate"
            ],
            random_state=RANDOM_STATE,
            verbose=False
        )

        start = time.perf_counter()

        model.fit(
            X_train_p,
            transformed_y
        )

        elapsed = (
            time.perf_counter() - start
        )

        dist = model.pred_dist(X_val_p)

        loc = np.asarray(dist.loc)
        scale = np.asarray(dist.scale)

        if (
            not np.isfinite(loc).all()
            or not np.isfinite(scale).all()
            or (scale <= 0).any()
        ):
            raise ValueError(
                "Invalid predictive distribution"
            )

        # Median forecast is appropriate
        # when optimizing absolute error.

        point = restore_values(
            loc, lag_val, mode
        )

        lower = restore_values(
            dist.ppf(0.05),
            lag_val,
            mode
        )

        upper = restore_values(
            dist.ppf(0.95),
            lag_val,
            mode
        )

        transformed_val = transform_target(
            y_val, lag_val, mode
        )

        log_density = norm.logpdf(
            transformed_val,
            loc=loc,
            scale=scale
        )

        # Jacobian correction converts
        # log-return density into price density.

        if mode == "log_return":

            log_density = (
                log_density - np.log(y_val)
            )

        nll = float(
            -np.mean(log_density)
        )

        coverage = float(
            np.mean(
                (y_val >= lower)
                & (y_val <= upper)
            ) * 100
        )

        width = float(
            np.mean(upper - lower)
        )

        # Select probability model separately
        # using original-price-scale NLL.

        if nll < best_nll:

            best_nll = nll

            best_probabilistic_bundle = {
                "model": model,
                "preprocessor": preprocessor,
                "target_mode": mode,
                "features": FEATURES,
                "params": params.copy(),
                "validation_nll": nll,
                "validation_coverage": coverage,
                "validation_width": width
            }

        for alpha in [
            0.0, 0.25, 0.5, 0.75, 1.0
        ]:

            prediction = (
                alpha * point
                + (1 - alpha) * lag_val
            )

            prediction = np.maximum(
                prediction, 0
            )

            metrics = evaluate_regression(
                y_val, prediction
            )

            improvement = (
                (
                    baseline["MAE"]
                    - metrics["MAE"]
                )
                / baseline["MAE"]
            ) * 100

            results.append({
                "experiment": experiment,
                "target_mode": mode,
                "alpha": alpha,
                **params,
                **metrics,
                "MAE_Improvement_pct": improvement,
                "Unblended_PICP_90": coverage,
                "Unblended_MPIW_90": width,
                "Unblended_NLL": nll,
                "Training_seconds": elapsed
            })

            if metrics["MAE"] < best_mae:

                best_mae = metrics["MAE"]

                best_bundle = {
                    "model": model,
                    "preprocessor": preprocessor,
                    "target_mode": mode,
                    "alpha": alpha,
                    "features": FEATURES,
                    "params": params.copy(),
                    "validation_metrics": metrics
                }

                best_predictions = prediction.copy()

        print(
            "Unblended coverage:",
            round(coverage, 2)
        )

        print(
            "Unblended NLL:",
            round(nll, 4)
        )

        print(
            "Best MAE so far:",
            round(best_mae, 4)
        )


summary = pd.DataFrame(results)

summary = summary.sort_values(
    "MAE"
).reset_index(drop=True)

summary.to_csv(
    RESULTS_DIR / "ngboost_optimization.csv",
    index=False
)

joblib.dump(
    best_bundle,
    MODEL_DIR / "ngboost_optimized.pkl"
)

joblib.dump(
    best_probabilistic_bundle,
    MODEL_DIR / "ngboost_probabilistic.pkl"
)

predictions = val[
    [
        "reporting_period",
        "product_code",
        "commodity",
        TARGET
    ]
].copy()

predictions["prediction"] = best_predictions

predictions.to_csv(
    RESULTS_DIR /
    "ngboost_optimized_predictions.csv",
    index=False
)


def save_metadata(bundle, filename):

    metadata = {
        key: value
        for key, value in bundle.items()
        if key not in [
            "model",
            "preprocessor"
        ]
    }

    with open(
        RESULTS_DIR / filename,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            metadata,
            file,
            indent=4
        )

    return metadata


point_metadata = save_metadata(
    best_bundle,
    "ngboost_best_config.json"
)

prob_metadata = save_metadata(
    best_probabilistic_bundle,
    "ngboost_probabilistic_config.json"
)

print("\n" + "=" * 75)
print("TOP 10 NGBOOST CONFIGURATIONS")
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

print("\nBEST POINT FORECAST CONFIGURATION")

print(
    json.dumps(
        point_metadata,
        indent=4
    )
)

print("\nBEST PROBABILISTIC CONFIGURATION")

print(
    json.dumps(
        prob_metadata,
        indent=4
    )
)

print("\nOriginal NGBoost MAE: 50.2712")

print(
    "Naive MAE:",
    round(baseline["MAE"], 4)
)

print(
    "Optimized MAE:",
    round(best_mae, 4)
)

if best_bundle["alpha"] == 0:

    print(
        "WARNING: Best point forecast "
        "is Naive only."
    )

print("\nNGBoost optimization completed.")
