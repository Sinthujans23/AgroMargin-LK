import sys

from pathlib import Path

import joblib
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0, str(ROOT / "src/models")
)

from inference import (
    predict_ebm,
    predict_ngboost,
    predict_distribution
)


MODELS = ROOT / "models"

DATA = (
    ROOT / "data/features/splits/"
    "validation.csv"
)


def load_sample():

    return pd.read_csv(DATA).head(50)


def test_ebm_predictions():

    bundle = joblib.load(
        MODELS / "ebm_optimized.pkl"
    )

    df = load_sample()

    pred = predict_ebm(bundle, df)

    assert len(pred) == len(df)
    assert np.isfinite(pred).all()
    assert (pred >= 0).all()


def test_ngboost_predictions():

    bundle = joblib.load(
        MODELS / "ngboost_optimized.pkl"
    )

    df = load_sample()

    pred = predict_ngboost(bundle, df)

    assert len(pred) == len(df)
    assert np.isfinite(pred).all()
    assert (pred >= 0).all()


def test_probability_interval_order():

    bundle = joblib.load(
        MODELS / "ngboost_probabilistic.pkl"
    )

    result = predict_distribution(
        bundle, load_sample()
    )

    assert (
        result["lower"] <= result["median"]
    ).all()

    assert (
        result["median"] <= result["upper"]
    ).all()

    assert (result["lower"] > 0).all()


def test_price_increase_probability():

    bundle = joblib.load(
        MODELS / "ngboost_probabilistic.pkl"
    )

    result = predict_distribution(
        bundle, load_sample()
    )

    probability = result[
        "increase_probability"
    ]

    assert (probability >= 0).all()
    assert (probability <= 1).all()


def test_interval_confidence_levels():

    bundle = joblib.load(
        MODELS / "ngboost_probabilistic.pkl"
    )

    df = load_sample()

    interval_80 = predict_distribution(
        bundle, df, confidence=0.80
    )

    interval_95 = predict_distribution(
        bundle, df, confidence=0.95
    )

    assert (
        interval_95["lower"]
        <= interval_80["lower"]
    ).all()

    assert (
        interval_95["upper"]
        >= interval_80["upper"]
    ).all()


def test_ebm_reproduces_validation_results():

    bundle = joblib.load(
        MODELS / "ebm_optimized.pkl"
    )

    df = pd.read_csv(DATA)

    prediction = predict_ebm(bundle, df)

    mae = np.mean(
        np.abs(
            df["retail_price_lkr"]
            - prediction
        )
    )

    expected = bundle[
        "validation_metrics"
    ]["MAE"]

    assert np.isclose(
        mae, expected, atol=1e-6
    )


def test_ngboost_reproduces_validation_results():

    bundle = joblib.load(
        MODELS / "ngboost_optimized.pkl"
    )

    df = pd.read_csv(DATA)

    prediction = predict_ngboost(
        bundle, df
    )

    mae = np.mean(
        np.abs(
            df["retail_price_lkr"]
            - prediction
        )
    )

    expected = bundle[
        "validation_metrics"
    ]["MAE"]

    assert np.isclose(
        mae, expected, atol=1e-6
    )
