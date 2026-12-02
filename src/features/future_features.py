import numpy as np
import pandas as pd


TARGET = "retail_price_lkr"

LAGS = [1, 2, 3, 4, 8, 12, 24, 48]


def period_label(index):

    year = index // 48
    month = (index % 48) // 4 + 1
    week = index % 4 + 1

    return f"{year}-{month:02d}-W{week}"


def build_forecast_features(
    history,
    product_code,
    target_period=None
):

    history = history.copy()

    if history.duplicated(
        ["product_code", "period_index"]
    ).any():

        raise ValueError(
            "Duplicate historical records"
        )

    first_period = int(
        history["period_index"].min()
    )

    if target_period is None:

        target_period = int(
            history["period_index"].max()
        ) + 1

    target_period = int(target_period)

    # Never use observations from the
    # target period or later periods.

    available = history[
        history["period_index"] < target_period
    ].copy()

    group = available[
        available["product_code"] == product_code
    ].sort_values("period_index")

    if group.empty:

        raise ValueError(
            "No historical data for this product"
        )

    metadata = group.iloc[0]

    prices = group.set_index(
        "period_index"
    )[TARGET]

    prices = pd.to_numeric(
        prices, errors="coerce"
    )

    prices = prices.where(
        np.isfinite(prices) & (prices > 0)
    )

    prices = prices.reindex(
        range(first_period, target_period + 1)
    )

    row = {
        "period_index": target_period,
        "reporting_period":
            period_label(target_period),
        "year": target_period // 48,
        "month": (target_period % 48) // 4 + 1,
        "week_of_month": target_period % 4 + 1,
        "product_code": product_code,
        "commodity": metadata["commodity"],
        "category": metadata["category"],
        "unit": metadata["unit"],
        "trend_index":
            target_period - first_period
    }

    for lag in LAGS:

        row[f"lag_{lag}"] = prices.get(
            target_period - lag,
            np.nan
        )

    previous_4 = prices.reindex(
        range(target_period - 4, target_period)
    )

    previous_12 = prices.reindex(
        range(target_period - 12, target_period)
    )

    if previous_4.count() >= 3:

        row["rolling_mean_4"] = previous_4.mean()
        row["rolling_std_4"] = previous_4.std()
        row["rolling_min_4"] = previous_4.min()
        row["rolling_max_4"] = previous_4.max()

    else:

        for name in [
            "rolling_mean_4",
            "rolling_std_4",
            "rolling_min_4",
            "rolling_max_4"
        ]:
            row[name] = np.nan

    if previous_12.count() >= 8:

        row["rolling_mean_12"] = (
            previous_12.mean()
        )

        row["rolling_std_12"] = (
            previous_12.std()
        )

    else:

        row["rolling_mean_12"] = np.nan
        row["rolling_std_12"] = np.nan

    lag_5 = prices.get(
        target_period - 5,
        np.nan
    )

    row["price_change_1"] = (
        row["lag_1"] / row["lag_2"] - 1
    ) * 100 if row["lag_2"] > 0 else np.nan

    row["price_change_4"] = (
        row["lag_1"] / lag_5 - 1
    ) * 100 if lag_5 > 0 else np.nan

    row["momentum_4"] = row["lag_1"] - lag_5

    row["month_sin"] = np.sin(
        2 * np.pi * (row["month"] - 1) / 12
    )

    row["month_cos"] = np.cos(
        2 * np.pi * (row["month"] - 1) / 12
    )

    result = pd.DataFrame([row]).replace(
        [np.inf, -np.inf],
        np.nan
    )

    required = [
        "lag_1",
        "lag_2",
        "rolling_mean_4",
        "rolling_mean_12"
    ]

    missing = [
        feature
        for feature in required
        if pd.isna(result[feature].iloc[0])
    ]

    if missing:

        raise ValueError(
            "Insufficient recent price history: "
            + ", ".join(missing)
        )

    return result
