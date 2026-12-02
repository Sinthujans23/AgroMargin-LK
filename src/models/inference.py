import numpy as np

from scipy.stats import norm


def restore_prediction(values, lag, mode):

    values = np.asarray(values)
    lag = np.asarray(lag)

    if mode == "residual":
        return lag + values

    if mode == "log_return":
        return lag * np.exp(values)

    if mode == "direct":
        return values

    raise ValueError(
        f"Unknown target mode: {mode}"
    )


def predict_ebm(bundle, df):

    X = df[bundle["features"]]

    lag = df["lag_1"].to_numpy()

    raw = bundle["model"].predict(X)

    if bundle["target_mode"] == "log_return":
        raw = np.clip(raw, -5, 5)

    restored = restore_prediction(
        raw,
        lag,
        bundle["target_mode"]
    )

    alpha = bundle["alpha"]

    prediction = (
        alpha * restored
        + (1 - alpha) * lag
    )

    return np.maximum(prediction, 0)


def predict_ngboost(bundle, df):

    X = df[bundle["features"]]

    lag = df["lag_1"].to_numpy()

    X_processed = (
        bundle["preprocessor"].transform(X)
    )

    distribution = bundle["model"].pred_dist(
        X_processed
    )

    restored = restore_prediction(
        distribution.loc,
        lag,
        bundle["target_mode"]
    )

    alpha = bundle["alpha"]

    prediction = (
        alpha * restored
        + (1 - alpha) * lag
    )

    return np.maximum(prediction, 0)


def predict_distribution(
    bundle,
    df,
    confidence=0.90
):

    if not 0 < confidence < 1:
        raise ValueError("Invalid confidence")

    X = df[bundle["features"]]

    lag = df["lag_1"].to_numpy()

    X_processed = (
        bundle["preprocessor"].transform(X)
    )

    distribution = bundle["model"].pred_dist(
        X_processed
    )

    loc = np.asarray(distribution.loc)
    scale = np.asarray(distribution.scale)

    mode = bundle["target_mode"]

    alpha = (1 - confidence) / 2

    lower = restore_prediction(
        distribution.ppf(alpha),
        lag,
        mode
    )

    upper = restore_prediction(
        distribution.ppf(1 - alpha),
        lag,
        mode
    )

    median = restore_prediction(
        loc,
        lag,
        mode
    )

    if mode == "log_return":

        mean = lag * np.exp(
            loc + 0.5 * scale ** 2
        )

        std = mean * np.sqrt(
            np.expm1(scale ** 2)
        )

        increase_probability = norm.sf(
            0, loc=loc, scale=scale
        )

    elif mode == "residual":

        mean = lag + loc
        std = scale

        increase_probability = norm.sf(
            0, loc=loc, scale=scale
        )

    else:

        mean = loc
        std = scale

        increase_probability = norm.sf(
            lag, loc=loc, scale=scale
        )

    result = {
        "median": median,
        "mean": mean,
        "std": std,
        "lower": lower,
        "upper": upper,
        "loc": loc,
        "scale": scale,
        "increase_probability": (
            increase_probability
        )
    }

    for key, value in result.items():

        if not np.isfinite(value).all():
            raise ValueError(
                f"Invalid distribution: {key}"
            )

    if (scale <= 0).any():
        raise ValueError("Invalid scale")

    return result
