import sys

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0, str(ROOT / "src/models")
)

sys.path.insert(
    0, str(ROOT / "src/explainability")
)

from inference import predict_ebm

from ebm_explainer import (
    global_importance,
    explain_prediction
)


@pytest.fixture(scope="module")
def bundle():

    return joblib.load(
        ROOT / "models/ebm_optimized.pkl"
    )


@pytest.fixture(scope="module")
def sample():

    return pd.read_csv(
        ROOT /
        "data/features/splits/validation.csv"
    ).head(10)


def test_global_importance(bundle):

    importance = global_importance(bundle)

    assert not importance.empty

    assert (
        importance["Importance"] >= 0
    ).all()

    assert np.isclose(
        importance["Importance_pct"].sum(),
        100
    )


def test_local_prediction_reconstruction(
    bundle, sample
):

    for i in range(len(sample)):

        row = sample.iloc[[i]]

        explanation = explain_prediction(
            bundle, row
        )

        expected = predict_ebm(
            bundle, row
        )[0]

        assert np.isclose(
            explanation["predicted_price"],
            expected,
            atol=1e-6
        )


def test_price_contribution_additivity(
    bundle, sample
):

    for i in range(len(sample)):

        explanation = explain_prediction(
            bundle,
            sample.iloc[[i]]
        )

        contributions = explanation[
            "contributions"
        ]

        reconstructed = (
            explanation["base_price"]
            + contributions[
                "Price_Contribution_LKR"
            ].sum()
        )

        assert np.isclose(
            reconstructed,
            explanation["predicted_price"],
            atol=1e-6
        )


def test_missing_feature_explanation(
    bundle, sample
):

    row = sample.iloc[[0]].copy()

    row["lag_48"] = np.nan

    explanation = explain_prediction(
        bundle, row
    )

    assert np.isfinite(
        explanation["predicted_price"]
    )

    assert np.isfinite(
        explanation["contributions"][
            "Price_Contribution_LKR"
        ]
    ).all()


def test_explanation_requires_single_row(
    bundle, sample
):

    with pytest.raises(ValueError):

        explain_prediction(
            bundle,
            sample
        )
