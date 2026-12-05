"""On-demand SHAP explanations for the production NGBoost price forecast."""
import numpy as np
import pandas as pd

from future_features import build_forecast_features
from inference import predict_ngboost


def _background_rows(history, features, size=24):
    """Build deterministic, prior-only reference rows from the training era."""
    first_period = int(history['period_index'].min())
    last_training_period = min(
        int(history['period_index'].max()),
        2025 * 48 - 1,
    )
    first_usable_period = max(first_period + 49, 2019 * 48)
    if first_usable_period > last_training_period:
        raise ValueError(
            'Not enough pre-2025 history to create a SHAP reference sample.'
        )

    products = sorted(history['product_code'].dropna().unique().tolist())
    count = min(size, len(products))
    periods = np.linspace(
        first_usable_period,
        last_training_period,
        num=min(6, last_training_period - first_usable_period + 1),
        dtype=int,
    )
    rows = []
    for index, product in enumerate(products[:count]):
        target_period = int(periods[index % len(periods)])
        row = build_forecast_features(
            history,
            product,
            target_period=target_period,
        )
        rows.append(row.loc[:, features])

    background = pd.concat(rows, ignore_index=True)
    if background.empty or background.isna().all(axis=None):
        raise ValueError('Could not create a usable SHAP reference sample.')
    return background


def explain_ngboost(bundle, row, history, global_samples=6, background_size=24):
    """Explain the deployed hybrid NGBoost price in LKR/kg.

    The SHAP background is reconstructed from prior-only features whose target
    periods fall within the original training era (through 2024).
    """
    import shap

    features = list(bundle['features'])
    if global_samples < 1 or background_size < 1:
        raise ValueError('SHAP sample sizes must be positive.')
    if len(row) != 1:
        raise ValueError('SHAP local explanation requires one forecast row.')

    target = row.loc[:, features].reset_index(drop=True)
    background = _background_rows(history, features, size=background_size)
    numeric = [name for name in features if name not in {'product_code', 'category'}]

    def predict_frame(values):
        frame = values.copy() if isinstance(values, pd.DataFrame) else pd.DataFrame(values, columns=features)
        frame = frame.loc[:, features].copy()
        for name in numeric:
            frame[name] = pd.to_numeric(frame[name], errors='coerce')
        for name in ('product_code', 'category'):
            frame[name] = frame[name].astype('string').fillna('Unknown').astype(str)
        return predict_ngboost(bundle, frame)

    explainer = shap.PermutationExplainer(
        predict_frame,
        background,
        feature_names=features,
        seed=42,
    )
    max_evals = 2 * (len(features) + 1)
    local = explainer(target, max_evals=max_evals)
    values = np.asarray(local.values, dtype=float).reshape(-1)
    base_value = float(np.asarray(local.base_values).reshape(-1)[0])
    prediction = float(predict_frame(target)[0])
    reconstructed = base_value + float(values.sum())
    if not np.isclose(reconstructed, prediction, rtol=1e-5, atol=1e-4):
        raise ValueError('SHAP contributions did not reconstruct the NGBoost forecast.')

    local_table = pd.DataFrame({
        'Feature': features,
        'SHAP_Value_LKR': values,
        'Direction': np.where(values > 0, 'Raises forecast', np.where(values < 0, 'Lowers forecast', 'No change')),
    })
    local_table['Absolute_SHAP_Value'] = local_table['SHAP_Value_LKR'].abs()
    local_table = local_table.sort_values('Absolute_SHAP_Value', ascending=False).reset_index(drop=True)

    sample_indices = np.linspace(
        0,
        len(background) - 1,
        num=min(global_samples, len(background)),
        dtype=int,
    )
    reference_rows = background.iloc[sample_indices].reset_index(drop=True)
    global_values = explainer(reference_rows, max_evals=max_evals)
    global_table = pd.DataFrame({
        'Feature': features,
        'Mean_Absolute_SHAP_LKR': np.abs(np.asarray(global_values.values, dtype=float)).mean(axis=0),
    }).sort_values('Mean_Absolute_SHAP_LKR', ascending=False).reset_index(drop=True)

    return {
        'base_value_lkr': base_value,
        'prediction_lkr': prediction,
        'reconstructed_lkr': reconstructed,
        'local': local_table,
        'global': global_table,
        'background_rows': len(background),
        'global_rows_explained': len(reference_rows),
        'background_period_scope': 'Training-era reference features through 2024; prior-only construction',
    }
