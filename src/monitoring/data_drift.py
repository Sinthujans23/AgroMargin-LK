"""Offline feature drift. PSI thresholds are heuristics, not degradation tests.

PSI < .1 stable, .1 <= PSI < .25 moderate, >= .25 significant.
Training quantile bins include infinite tails and a separate missing/invalid bin.
KS p-values are descriptive: repeated products and serial dependence violate IID.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.mlops.common import write_json, timestamp
from src.models.config import FEATURES, NUMERIC_FEATURES


def classify_psi(value):
    if not np.isfinite(value) or value < 0:
        raise ValueError('PSI must be finite and nonnegative')
    return 'stable' if value < .1 else 'moderate' if value < .25 else 'significant'


def numeric(values):
    return pd.to_numeric(pd.Series(values), errors='coerce').replace([np.inf, -np.inf], np.nan)


def psi(reference, recent, bins=10, categorical=False):
    if len(reference) == 0 or len(recent) == 0:
        raise ValueError('Both distributions need observations')
    if categorical:
        a, b = pd.Series(reference).astype('string'), pd.Series(recent).astype('string')
        # Missing gets its own bin and cannot collide with a category string.
        categories = sorted(set(a.dropna()) | set(b.dropna()))
        p = np.array([(a == c).sum() for c in categories] + [a.isna().sum()], dtype=float)
        q = np.array([(b == c).sum() for c in categories] + [b.isna().sum()], dtype=float)
    else:
        a, b = numeric(reference), numeric(recent)
        finite = a.dropna()
        if finite.empty:
            edges = np.array([-np.inf, np.inf])
        elif finite.nunique() == 1:
            c = float(finite.iloc[0])
            edges = np.array([-np.inf, np.nextafter(c, -np.inf), np.nextafter(c, np.inf), np.inf])
        else:
            edges = np.r_[-np.inf, np.unique(np.quantile(finite, np.linspace(0, 1, bins + 1)))[1:-1], np.inf]
        p = np.r_[np.histogram(a.dropna(), edges)[0], a.isna().sum()].astype(float)
        q = np.r_[np.histogram(b.dropna(), edges)[0], b.isna().sum()].astype(float)
    p, q = p / len(a), q / len(b)
    p, q = np.maximum(p, 1e-6), np.maximum(q, 1e-6)
    p, q = p / p.sum(), q / q.sum()
    return float(np.sum((q - p) * np.log(q / p)))


def compare_features(reference, recent, features=FEATURES):
    rows = []
    for feature in features:
        is_numeric = feature in NUMERIC_FEATURES
        a = numeric(reference[feature]) if is_numeric else reference[feature]
        b = numeric(recent[feature]) if is_numeric else recent[feature]
        value = psi(a, b, categorical=not is_numeric)
        ks, pvalue = (np.nan, np.nan)
        if is_numeric and a.notna().any() and b.notna().any():
            result = ks_2samp(a.dropna(), b.dropna())
            ks, pvalue = float(result.statistic), float(result.pvalue)
        context = ('expected_temporal' if feature == 'trend_index' else
                   'seasonal_composition' if feature in {'month', 'week_of_month', 'month_sin', 'month_cos'} else
                   'unexpected_feature_change' if feature in {'product_code', 'category'} else 'market_feature_change')
        rows.append(dict(feature=feature, psi=value, drift_category=classify_psi(value),
                         ks_statistic=ks, ks_pvalue=pvalue, reference_missing_rate=float(a.isna().mean()),
                         recent_missing_rate=float(b.isna().mean()), missing_rate_change=float(b.isna().mean()-a.isna().mean()),
                         reference_count=len(a), recent_count=len(b), context=context,
                         interpretation='Investigate; temporal/seasonal context is a hypothesis, not a causal finding'))
    return pd.DataFrame(rows)


def main():
    reference = pd.read_csv(ROOT / 'data/features/splits/train.csv')
    recent = pd.read_csv(ROOT / 'data/features/splits/test.csv')
    if reference.period_index.max() >= recent.period_index.min():
        raise ValueError('Chronological overlap')
    report = compare_features(reference, recent)
    out = ROOT / 'results/monitoring'
    out.mkdir(parents=True, exist_ok=True)
    report.to_csv(out / 'data_drift_report.csv', index=False)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    ordered = report.sort_values('psi')
    fig, axes = plt.subplots(1, 2, figsize=(15, 9))
    colors = ordered.drift_category.map({'stable': '#94A3B8', 'moderate': '#527DA5', 'significant': '#172E4D'})
    axes[0].barh(ordered.feature, ordered.psi, color=colors)
    axes[0].axvline(.1, color='#64748B', linestyle='--')
    axes[0].axvline(.25, color='#B45353', linestyle='--')
    axes[0].set_title('Training vs held-out 2026: PSI')
    axes[0].set_xlabel('PSI (heuristic thresholds 0.10 / 0.25)')
    axes[1].barh(ordered.feature, ordered.missing_rate_change * 100, color='#25476D')
    axes[1].set_title('Missing / invalid value change')
    axes[1].set_xlabel('Percentage points')
    fig.suptitle('AgroMargin-LK | Offline feature monitoring', color='#172E4D')
    fig.tight_layout()
    fig.savefig(out / 'feature_drift.png', dpi=180)
    plt.close(fig)
    summary = dict(created_at=timestamp(), reference_period=[reference.reporting_period.min(), reference.reporting_period.max()],
                   recent_period=[recent.reporting_period.min(), recent.reporting_period.max()],
                   categories=report.drift_category.value_counts().to_dict(),
                   limitation='Drift alone does not prove model degradation. No automatic retraining. KS assumes IID; seasonal context is descriptive.')
    write_json(out / 'summary.json', summary)
    print(summary)


if __name__ == '__main__':
    main()
