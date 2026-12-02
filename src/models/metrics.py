import numpy as np

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    median_absolute_error
)


def evaluate_regression(y_true, y_pred):

    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)

    errors = y_true - y_pred

    mae = mean_absolute_error(
        y_true, y_pred
    )

    rmse = np.sqrt(
        mean_squared_error(
            y_true, y_pred
        )
    )

    mape = np.mean(
        np.abs(errors / y_true)
    ) * 100

    wape = (
        np.sum(np.abs(errors))
        / np.sum(np.abs(y_true))
    ) * 100

    smape = np.mean(
        2 * np.abs(errors)
        / np.maximum(
            np.abs(y_true) + np.abs(y_pred),
            1e-8
        )
    ) * 100

    return {
        "MAE": float(mae),
        "RMSE": float(rmse),
        "R2": float(r2_score(y_true, y_pred)),
        "MAPE": float(mape),
        "WAPE": float(wape),
        "SMAPE": float(smape),
        "MedianAE": float(
            median_absolute_error(
                y_true, y_pred
            )
        ),
        "Bias": float(
            np.mean(y_pred - y_true)
        )
    }