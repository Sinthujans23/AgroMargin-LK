import numpy as np
import pandas as pd


def global_importance(bundle):

    model = bundle["model"]

    importance = pd.DataFrame({
        "Feature": model.term_names_,
        "Importance": model.term_importances()
    })

    total = importance["Importance"].sum()

    importance["Importance_pct"] = (
        importance["Importance"] / total * 100
        if total > 0 else 0
    )

    return importance.sort_values(
        "Importance",
        ascending=False
    ).reset_index(drop=True)


def explain_prediction(bundle, row):

    if len(row) != 1:
        raise ValueError(
            "Exactly one observation is required"
        )

    if bundle["target_mode"] != "log_return":
        raise ValueError(
            "Expected log-return EBM"
        )

    model = bundle["model"]
    alpha = float(bundle["alpha"])

    X = row[bundle["features"]]

    lag = float(row["lag_1"].iloc[0])

    intercept = float(
        np.asarray(model.intercept_).reshape(-1)[0]
    )

    scores = np.asarray(
        model.eval_terms(X)
    )[0]

    raw_prediction = float(
        model.predict(X)[0]
    )

    reconstructed = intercept + scores.sum()

    if not np.isclose(
        reconstructed,
        raw_prediction,
        atol=1e-7
    ):
        raise ValueError(
            "EBM explanation reconstruction failed"
        )

    def price_transform(log_return):

        return lag * (
            (1 - alpha)
            + alpha * np.exp(
                np.clip(log_return, -5, 5)
            )
        )

    base_price = price_transform(intercept)

    final_price = price_transform(
        raw_prediction
    )

    total_score = float(scores.sum())

    # Proportional allocation of the nonlinear
    # price transformation along a common path.

    if abs(total_score) > 1e-10:

        conversion = (
            final_price - base_price
        ) / total_score

    else:

        conversion = (
            alpha * lag * np.exp(intercept)
            if -5 < intercept < 5
            else 0.0
        )

    contributions = scores * conversion

    explanation = pd.DataFrame({
        "Feature": model.term_names_,
        "Log_Return_Contribution": scores,
        "Price_Contribution_LKR": contributions
    })

    explanation["Direction"] = np.where(
        explanation["Price_Contribution_LKR"] > 0,
        "Increase",
        np.where(
            explanation["Price_Contribution_LKR"] < 0,
            "Decrease",
            "Neutral"
        )
    )

    explanation["Absolute_Contribution"] = (
        explanation["Price_Contribution_LKR"]
        .abs()
    )

    explanation = explanation.sort_values(
        "Absolute_Contribution",
        ascending=False
    ).reset_index(drop=True)

    reconstructed_price = (
        base_price
        + contributions.sum()
    )

    if not np.isclose(
        reconstructed_price,
        final_price,
        atol=1e-6
    ):
        raise ValueError(
            "Price explanation reconstruction failed"
        )

    return {
        "previous_price": lag,
        "base_price": float(base_price),
        "predicted_log_return": raw_prediction,
        "predicted_price": float(final_price),
        "price_change": float(final_price - lag),
        "alpha": alpha,
        "contributions": explanation
    }
