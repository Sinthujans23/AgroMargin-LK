import json

import joblib
import numpy as np
import pandas as pd

from scipy.stats import norm

from config import (
    SPLITS,
    MODEL_DIR,
    RESULTS_DIR,
    TARGET
)

from inference import predict_distribution


print("=" * 70)
print("AGROMARGIN-LK - UNCERTAINTY CALIBRATION")
print("=" * 70)

val = pd.read_csv(
    SPLITS / "validation.csv"
)

bundle = joblib.load(
    MODEL_DIR / "ngboost_probabilistic.pkl"
)

if bundle["target_mode"] != "log_return":
    raise ValueError(
        "Expected log-return probability model"
    )

y = val[TARGET].to_numpy()
lag = val["lag_1"].to_numpy()

distribution = predict_distribution(
    bundle, val
)

loc = distribution["loc"]
scale = distribution["scale"]

actual_return = np.log(y / lag)

scores = np.abs(
    (actual_return - loc) / scale
)

calibration = {
    "method": (
        "post_selection_empirical_"
        "standardized_residual_calibration"
    ),
    "calibration_period": "2025",
    "sample_count": len(scores),
    "independent_calibration": False,
    "intervals": {}
}

results = []

for confidence in [0.80, 0.90, 0.95]:

    n = len(scores)

    rank = min(
        n,
        int(np.ceil((n + 1) * confidence))
    )

    multiplier = float(
        np.sort(scores)[rank - 1]
    )

    original_multiplier = float(
        norm.ppf((1 + confidence) / 2)
    )

    lower_before = lag * np.exp(
        loc - original_multiplier * scale
    )

    upper_before = lag * np.exp(
        loc + original_multiplier * scale
    )

    lower_after = lag * np.exp(
        loc - multiplier * scale
    )

    upper_after = lag * np.exp(
        loc + multiplier * scale
    )

    coverage_before = float(
        np.mean(
            (y >= lower_before)
            & (y <= upper_before)
        ) * 100
    )

    coverage_after = float(
        np.mean(
            (y >= lower_after)
            & (y <= upper_after)
        ) * 100
    )

    key = str(int(confidence * 100))

    calibration["intervals"][key] = {
        "multiplier": multiplier,
        "nominal_coverage": confidence
    }

    results.append({
        "Confidence": confidence * 100,
        "Original_multiplier": (
            original_multiplier
        ),
        "Calibrated_multiplier": multiplier,
        "Coverage_before": coverage_before,
        "Coverage_after": coverage_after,
        "Width_before": float(
            np.mean(
                upper_before - lower_before
            )
        ),
        "Width_after": float(
            np.mean(
                upper_after - lower_after
            )
        )
    })


with open(
    MODEL_DIR / "calibration.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        calibration, file, indent=4
    )

summary = pd.DataFrame(results)

summary.to_csv(
    RESULTS_DIR / "calibration_validation.csv",
    index=False
)

with open(
    RESULTS_DIR / "calibration_config.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        calibration, file, indent=4
    )

print(
    summary.round(4).to_string(index=False)
)

print(
    "\nCalibration completed."
)

print(
    "Validation coverage is in-sample "
    "for calibration."
)

print(
    "Final coverage must be evaluated "
    "on the untouched test set."
)
