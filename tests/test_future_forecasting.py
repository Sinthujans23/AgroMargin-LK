import sys

from pathlib import Path

import numpy as np
import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0, str(ROOT / "src/models")
)

sys.path.insert(
    0, str(ROOT / "src/features")
)

from config import FEATURES, NUMERIC_FEATURES

from future_features import (
    build_forecast_features,
    period_label
)

from forecast_service import ForecastService


@pytest.fixture(scope="module")
def service():

    return ForecastService()


@pytest.fixture(scope="module")
def sample():

    return pd.read_csv(
        ROOT /
        "data/features/splits/validation.csv"
    ).sample(
        30,
        random_state=42
    )


def test_period_rollover():

    december_w4 = 2025 * 48 + 47

    assert period_label(
        december_w4 + 1
    ) == "2026-01-W1"


def test_training_inference_feature_parity(
    service, sample
):

    for _, expected in sample.iterrows():

        generated = build_forecast_features(
            service.history,
            expected["product_code"],
            int(expected["period_index"])
        )

        for feature in NUMERIC_FEATURES:

            assert np.isclose(
                float(generated[feature].iloc[0]),
                float(expected[feature]),
                equal_nan=True,
                atol=1e-8
            ), feature

        for feature in [
            "product_code",
            "category"
        ]:

            assert (
                generated[feature].iloc[0]
                == expected[feature]
            )


def test_future_data_does_not_affect_features(
    service, sample
):

    row = sample.iloc[0]

    period = int(row["period_index"])

    code = row["product_code"]

    original = build_forecast_features(
        service.history,
        code,
        period
    )

    modified = service.history.copy()

    modified.loc[
        modified["period_index"] >= period,
        "retail_price_lkr"
    ] = 999999.0

    regenerated = build_forecast_features(
        modified,
        code,
        period
    )

    pd.testing.assert_frame_equal(
        original[FEATURES],
        regenerated[FEATURES]
    )


def test_missing_recent_price_rejected(
    service, sample
):

    row = sample.iloc[0]

    period = int(row["period_index"])

    code = row["product_code"]

    modified = service.history.copy()

    modified.loc[
        (
            modified["product_code"] == code
        )
        & (
            modified["period_index"] == period - 1
        ),
        "retail_price_lkr"
    ] = np.nan

    with pytest.raises(ValueError):

        build_forecast_features(
            modified,
            code,
            period
        )


def test_forecast_output(service, sample):

    row = sample.iloc[0]

    result = service.forecast(
        row["product_code"],
        target_period=int(row["period_index"])
    )

    assert result["ngboost_prediction"] >= 0

    assert result["ebm_prediction"] >= 0

    assert (
        0 <= result["increase_probability"] <= 100
    )

    assert (
        0 < result["lower_bound"]
        <= result["probabilistic_median"]
        <= result["upper_bound"]
    )


def test_calibrated_interval_nesting(
    service, sample
):

    row = sample.iloc[0]

    args = {
        "product_code": row["product_code"],
        "target_period":
            int(row["period_index"])
    }

    small = service.forecast(
        **args,
        confidence=80
    )

    large = service.forecast(
        **args,
        confidence=95
    )

    assert (
        large["lower_bound"]
        <= small["lower_bound"]
    )

    assert (
        large["upper_bound"]
        >= small["upper_bound"]
    )


def test_latest_forecast_period(service):

    expected = int(
        service.history["period_index"].max()
    ) + 1

    successful = 0

    for code in service.history[
        "product_code"
    ].unique():

        try:

            result = service.forecast(code)

        except ValueError:

            continue

        assert result["period_index"] == expected

        assert result["reporting_period"] == (
            period_label(expected)
        )

        successful += 1

    assert successful > 0
