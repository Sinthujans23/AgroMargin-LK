from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

FEATURES = ROOT / "data/features/vegetable_ml_features.csv"

RAW = ROOT / "data/processed/vegetables_2017_2026.csv"


def test_no_duplicate_keys():

    df = pd.read_csv(FEATURES)

    assert not df.duplicated(
        ["product_code", "period_index"]
    ).any()


def test_target_prices_valid():

    df = pd.read_csv(FEATURES)

    assert df["retail_price_lkr"].notna().all()

    assert (df["retail_price_lkr"] > 0).all()


def test_lag_1_matches_previous_period():

    features = pd.read_csv(FEATURES)
    raw = pd.read_csv(RAW)

    previous = raw[
        [
            "product_code",
            "period_index",
            "retail_price_lkr"
        ]
    ].copy()

    previous["period_index"] += 1

    previous = previous.rename(
        columns={
            "retail_price_lkr": "expected_lag"
        }
    )

    merged = features.merge(
        previous,
        on=["product_code", "period_index"],
        how="left",
        validate="one_to_one"
    )

    assert merged["expected_lag"].notna().all()

    assert np.allclose(
        merged["lag_1"],
        merged["expected_lag"]
    )


def test_rolling_mean_excludes_target():

    features = pd.read_csv(FEATURES)
    raw = pd.read_csv(RAW)

    for code, group in raw.groupby("product_code"):

        series = group.set_index(
            "period_index"
        )["retail_price_lkr"].sort_index()

        series = series.reindex(
            range(
                series.index.min(),
                series.index.max() + 1
            )
        )

        expected = series.shift(1).rolling(
            4, min_periods=3
        ).mean()

        actual = features[
            features["product_code"] == code
        ].set_index("period_index")

        assert np.allclose(
            actual["rolling_mean_4"],
            expected.reindex(actual.index),
            equal_nan=True
        )


def test_chronological_split():

    folder = ROOT / "data/features/splits"

    train = pd.read_csv(folder / "train.csv")

    val = pd.read_csv(folder / "validation.csv")

    test = pd.read_csv(folder / "test.csv")

    assert (
        train["period_index"].max()
        < val["period_index"].min()
    )

    assert (
        val["period_index"].max()
        < test["period_index"].min()
    )
