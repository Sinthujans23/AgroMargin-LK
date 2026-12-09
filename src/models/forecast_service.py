import sys
import json
import io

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
from shap_explainer import explain_ngboost


class ForecastService:

    def explain_shap(self, row, global_samples=6):
        """Compute on-demand SHAP values for the deployed NGBoost point output."""
        return explain_ngboost(
            self.ngboost,
            row,
            self.history,
            global_samples=global_samples,
        )

    def __init__(self, history_bytes=None, model_bytes=None, history_source='session_upload'):

        sys.path.insert(0, str(ROOT))
        from src.deployment.artifacts import require_artifacts
        from src.deployment.dataset import validate_history_bytes
        from src.deployment.model_bundle import installed_model_payloads, verify_model_payloads, require_model_compatibility
        # Fail closed on missing manifests, modified bytes or incompatible pins.
        # Only inference files are needed here; dashboard resources are checked by the app.
        if history_bytes is None:
            require_artifacts(ROOT, core_only=True)
            history_bytes = (ROOT/'data/processed/vegetables_2017_2026.csv').read_bytes()
            self.history_source = 'local_release'
        else:
            self.history_source = history_source
        self.history = validate_history_bytes(history_bytes, ROOT)
        require_model_compatibility(ROOT)
        payloads = installed_model_payloads(ROOT) if model_bytes is None else verify_model_payloads(model_bytes, ROOT)
        self.models_source = 'installed_release' if model_bytes is None else 'session_bundle'
        # Every byte is checked against trusted metadata before pickle loading.
        self.ebm = joblib.load(io.BytesIO(payloads['models/ebm_optimized.pkl']))
        self.ngboost = joblib.load(io.BytesIO(payloads['models/ngboost_optimized.pkl']))
        self.probabilistic = joblib.load(io.BytesIO(payloads['models/ngboost_probabilistic.pkl']))
        self.calibration = json.loads(payloads['models/calibration.json'].decode('utf-8'))

    def forecast(
        self,
        product_code,
        confidence=90,
        target_period=None,
        history=None
    ):

        if confidence not in [80, 90, 95]:

            raise ValueError(
                "Unsupported confidence level"
            )

        row = build_forecast_features(
            self.history if history is None else history,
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

    def forecast_until(self, product_code, end_period, confidence=90):
        """Recursively forecast each reporting slot through end_period.

        Each NGBoost point forecast is treated as the next observed price when
        constructing later lag and rolling features. Returned interval bounds
        are one-step conditional intervals; they do not include accumulated
        multi-step forecast error.
        """
        end_period = int(end_period)
        latest_period = int(self.history["period_index"].max())
        if end_period <= latest_period:
            raise ValueError("end_period must be after the latest historical period")

        working_history = self.history.copy()
        forecasts = []
        for period in range(latest_period + 1, end_period + 1):
            result = self.forecast(
                product_code,
                confidence=confidence,
                target_period=period,
                history=working_history,
            )
            forecasts.append(result)
            synthetic = {
                "product_code": product_code,
                "period_index": period,
                "reporting_period": result["reporting_period"],
                "retail_price_lkr": result["ngboost_prediction"],
            }
            for column in ("commodity", "category", "unit"):
                if column in working_history.columns:
                    synthetic[column] = result["features"][column].iloc[0]
            working_history = pd.concat(
                [working_history, pd.DataFrame([synthetic])],
                ignore_index=True,
            )
        return forecasts
