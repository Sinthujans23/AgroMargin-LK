import sys
import json

from pathlib import Path

import joblib
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(
    0, str(ROOT / "src/features")
)

sys.path.insert(
    0, str(ROOT / "src/explainability")
)

from config import MODEL_DIR, FEATURES

from future_features import (
    build_forecast_features
)

from inference import (
    predict_ebm,
    predict_ngboost,
    predict_distribution
)

from ebm_explainer import explain_prediction


class ForecastService:

    def __init__(self):

        manifest_path = ROOT / 'artifacts/model_manifest.json'
        if manifest_path.exists():
            # Verify before deserializing locally trusted pickle bundles.
            sys.path.insert(0, str(ROOT))
            from src.mlops.create_model_manifest import verify_manifest
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            # A dashboard bundle need not include training-only feature files.
            required_roles = {'explainable_point_forecast', 'primary_point_forecast',
                              'predictive_distribution', 'interval_calibration', 'processed_dataset'}
            checked = verify_manifest(manifest)
            release_paths = {a['path'] for a in manifest['artifacts'] if a['role'] in required_roles}
            if any(r['status'] != 'verified' for r in checked if r['path'] in release_paths):
                raise ValueError('Release artifact integrity failed before model loading')

        self.history = pd.read_csv(
            ROOT /
            "data/processed/vegetables_2017_2026.csv"
        )

        self.ebm = joblib.load(
            MODEL_DIR / "ebm_optimized.pkl"
        )

        self.ngboost = joblib.load(
            MODEL_DIR / "ngboost_optimized.pkl"
        )

        self.probabilistic = joblib.load(
            MODEL_DIR / "ngboost_probabilistic.pkl"
        )

        with open(
            MODEL_DIR / "calibration.json",
            encoding="utf-8"
        ) as file:

            self.calibration = json.load(file)

    def forecast(
        self,
        product_code,
        confidence=90,
        target_period=None
    ):

        if confidence not in [80, 90, 95]:

            raise ValueError(
                "Unsupported confidence level"
            )

        row = build_forecast_features(
            self.history,
            product_code,
            target_period
        )

        assert set(FEATURES).issubset(
            row.columns
        )

        previous = float(
            row["lag_1"].iloc[0]
        )

        ngb_price = float(
            predict_ngboost(
                self.ngboost, row
            )[0]
        )

        ebm_price = float(
            predict_ebm(
                self.ebm, row
            )[0]
        )

        dist = predict_distribution(
            self.probabilistic,
            row,
            confidence=confidence / 100
        )

        multiplier = self.calibration[
            "intervals"
        ][str(confidence)]["multiplier"]

        loc = float(dist["loc"][0])
        scale = float(dist["scale"][0])

        lower = previous * np.exp(
            loc - multiplier * scale
        )

        upper = previous * np.exp(
            loc + multiplier * scale
        )

        explanation = explain_prediction(
            self.ebm, row
        )

        probability = float(
            dist["increase_probability"][0]
        )

        change_pct = (
            ngb_price / previous - 1
        ) * 100

        # Heuristic uncertainty category,
        # not a trained risk classifier.

        relative_width = (
            (upper - lower)
            / float(dist["median"][0])
        ) * 100

        if relative_width >= 40:
            uncertainty = "High"

        elif relative_width >= 20:
            uncertainty = "Moderate"

        else:
            uncertainty = "Low"

        return {
            "product_code": product_code,
            "commodity":
                row["commodity"].iloc[0],
            "reporting_period":
                row["reporting_period"].iloc[0],
            "period_index":
                int(row["period_index"].iloc[0]),
            "previous_price": previous,
            "ngboost_prediction": ngb_price,
            "ebm_prediction": ebm_price,
            "predicted_change_pct": change_pct,
            "probabilistic_median":
                float(dist["median"][0]),
            "probabilistic_mean":
                float(dist["mean"][0]),
            "predicted_std":
                float(dist["std"][0]),
            "confidence": confidence,
            "lower_bound": float(lower),
            "upper_bound": float(upper),
            "raw_lower_bound":
                float(dist["lower"][0]),
            "raw_upper_bound":
                float(dist["upper"][0]),
            "increase_probability":
                probability * 100,
            "relative_interval_width_pct":
                float(relative_width),
            "uncertainty_level": uncertainty,
            "explanation": explanation,
            "features": row
        }
