# AgroMargin-LK

Explainable and probabilistic forecasting of Sri Lankan vegetable **retail** prices, with an eight-page Streamlit dashboard and a verified local MLOps workflow. This is an academic research system built for CM3720, Faculty of Information Technology, University of Moratuwa.

## Why this matters

Vegetable-price volatility affects household food budgets and supply-chain planning in Sri Lanka. AgroMargin-LK makes historical price movements, one-reporting-period forecasts, uncertainty and model explanations accessible together. It does not estimate farmer profit: retail prices do not capture farm-gate receipts, production costs or transport margins. DCS collection covers specified Colombo-area markets; the snapshot should not be presented as a nationwide price guarantee.

## Data and provenance

Source: [Department of Census and Statistics, Sri Lanka, Weekly Retail Prices](https://www.statistics.gov.lk/DashBoard/Prices/). The processed snapshot contains **11,232 rows, 24 varieties and 468 reporting slots**, from **2017-01-W1 through 2026-09-W4**. There are 10,983 available prices and 249 missing prices. The two categories contain 15 Low Country and 9 Up Country vegetable varieties. Units are LKR per kilogram. Source metadata, missingness reasons and original reporting labels are preserved.

The extraction scripts parse the official structured dashboard payload and validate joins/keys; cleaning retains missing prices and records provenance. See [DATASET_CARD.md](DATASET_CARD.md) for all 16 columns, collection context, quality, extraction, limitations and the local publication candidate's checksum. [DATA_REUSE_EVIDENCE.md](DATA_REUSE_EVIDENCE.md) records the official sources reviewed. **Redistribution and public-display permission remain unverified.** The CSV, models and data-containing bundles stay local and ignored by Git. The public application URL is https://agromargin-lk.streamlit.app/; it was checked in a fresh browser on 5 December 2026, with all eight pages loading. This does not grant or establish dataset reuse permission.

## System architecture

```text
Official DCS payload -> extraction / cleaning -> validated historical snapshot
 -> lag and shifted rolling features -> chronological train / validation / test
 -> baselines + EBM + NGBoost -> validation optimization / uncertainty calibration
 -> frozen test evaluation + global/local explanations
 -> retrospective MLflow tracking + registered model wrappers
 -> release and deployment manifests + offline feature drift
 -> cached Streamlit inference + checksum / dependency checks
```

The feature table has **10,373 records**: 8,393 training records through 2024, 1,130 validation records in 2025 and 850 held-out test records in January–September 2026. Lag/rolling features use prior observations, preserve reporting gaps and exclude the current target. Preprocessors fit on training data. Test evaluation is rolling one-period forecasting with observed past prices, including earlier test observations for later lags; it is not an all-year recursive forecast from December 2025.

## Forecasting and actual evaluation

The **optimized EBM** models log returns with additive explanations and persistence blending. The **optimized NGBoost point model** learns residual prices and blends with the previous observed price. A separate **probabilistic NGBoost** learns log-return distributions for intervals and price-increase probabilities. Eight point-model results, including baselines/original models, are retained in [the frozen comparison](results/final_evaluation/final_model_comparison.csv).

| Held-out model | MAE (LKR/kg) | RMSE | R² | MAPE (%) | WAPE (%) |
|---|---:|---:|---:|---:|---:|
| Optimized NGBoost | 29.6130 | 59.5442 | 0.9166 | 5.5816 | 6.2675 |
| Optimized EBM | 30.0255 | 59.8093 | 0.9159 | 5.6430 | 6.3548 |
| Naive previous price | 31.9435 | 67.4656 | 0.8930 | 5.9257 | 6.7607 |

Primary NGBoost improves MAE by **7.30%** relative to Naive on this test snapshot. These are existing held-out results; deployment preparation does not retrain models or change evaluation outputs.

## Explainability and uncertainty

The dashboard provides EBM global term importance, shape functions and local contribution explanations, NGBoost permutation sensitivity, and an on-demand SHAP tab for the primary NGBoost price forecast. SHAP uses model-agnostic permutation attribution in LKR/kg, with a prior-only training-era reference sample through 2024; it checks that the base value plus feature contributions reconstructs the forecast. The historical global summary uses a small reference-row sample, so it is descriptive rather than a definitive ranking. Correlated lag/rolling inputs can share attribution, and neither SHAP nor EBM explanations are causal.

Empirical standardized-residual calibration uses 2025 validation data, which was also used for model selection: calibration is **not independent**. At the nominal 90% interval, observed test coverage is 94.24% before calibration and 94.47% afterward; mean width increases from 157.61 to 167.20 LKR and interval score from 201.09 to 204.28. Both versions are reported honestly in [the interval results](results/final_evaluation/probabilistic_evaluation.csv). Prediction intervals belong to the separate distribution model, not the blended primary point forecast; they are not guarantees. Price-increase probabilities remain uncalibrated.

## Installation and local execution

Use **Python 3.13** from the repository root. Exact inference versions preserve existing trusted model serialization compatibility.

```powershell
# Production only: no MLflow server or training tools required at runtime.
python -m venv .venv-production
.\.venv-production\Scripts\python.exe -m pip install -r requirements.txt
.\.venv-production\Scripts\python.exe -m pip check
.\.venv-production\Scripts\python.exe src/deployment/validate.py --smoke
.\.venv-production\Scripts\python.exe -m streamlit run dashboard/app.py
```

A clean clone opens the session-upload demonstration; supply the original frozen CSV and trusted model-only ZIP as described in [DEPLOYMENT.md](DEPLOYMENT.md). It never invents replacement data. Upload inputs and forecasts stay in that user's session; approved automatic-source inputs use a separate verified cache. All model bytes/dependency pins are checked before trusted deserialization. Root `requirements.txt` has eleven pinned direct runtime dependencies, including CloudPickle for serialization and JSON5 for optional source extraction; training, development, CI and MLflow requirements are separate. `requirements-original-windows.txt` retains the earlier full environment for reference. Optional scientific dependencies required transitively by NGBoost are retained by the resolver.

Latest observed period: **2026-09-W4**. The dashboard can now recursively forecast from **2026-10-W1 through a selected period, defaulting to 2026-12-W4**. After the first step, each NGBoost point prediction is inserted as the next period's assumed price for lag and rolling features. These are model-generated estimates, not observed prices or live December pricing. The displayed probabilistic intervals are conditional one-step intervals; accumulated multi-step forecast error is not propagated into them.

## MLOps lifecycle

```powershell
# Existing development environment:
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe src/mlops/pipeline.py --mode verify
.\.venv\Scripts\python.exe src/mlops/create_model_manifest.py --verify
.\.venv\Scripts\python.exe src/monitoring/data_drift.py
.\.venv\Scripts\python.exe src/mlops/track_experiments.py --register-models
.\.venv\Scripts\mlflow.exe ui --backend-store-uri sqlite:///mlflow.db --host 127.0.0.1 --port 5000
```

MLflow experiment `AgroMargin-LK-Forecasting` contains **nine retrospective evaluation runs** for the current import, with test/validation metrics separated and actual configurations logged. Content fingerprints prevent duplicate finished imports. Three additional registry-packaging runs register wrappers preserving transformations/blending; native versus registered predictions are checked. SQLite and `mlartifacts/` remain local. The production app reads the sanitized verified `artifacts/experiment_summary.json`; it never imports MLflow or needs a tracking server.

`artifacts/model_manifest.json` describes release **1.0.0** and 13 research artifacts, including data/configs/features/splits, actual sizes and SHA-256 hashes, dependency versions and source Git identity. Its source commit/dirty flag records the original release preparation honestly. `artifacts/deployment_manifest.json` provides the smaller production contract, distinguishing mandatory inference/dashboard files from optional monitoring/shape resources. Training-only artifacts are not needed on the public host. A manifest mismatch fails verification; rebaselining is an explicit release action.

Offline monitoring compares training through 2024 with held-out 2026 across 24 inputs. PSI uses reference quantile bins/infinite tails and a missing/invalid bin; categorical PSI uses category unions. Constants and all-missing inputs are handled. Heuristic labels: stable <0.10, moderate 0.10–<0.25, significant >=0.25. Current counts: **3 stable, 4 moderate, 17 significant**. Numeric KS and missing-rate changes are reported. Time/seasonal shifts have descriptive context; serial dependence limits IID-based KS interpretations. **Drift alone does not prove degradation or trigger automatic retraining.**

Verification reuses trained models and protects model/frozen-result hashes. Optional full training executes in a new sibling workspace:

```powershell
.\.venv\Scripts\python.exe src/mlops/pipeline.py --mode full --output-dir ..\AgroMargin-LK-training-new
```

It validates the processed snapshot, rebuilds features/splits, trains/optimizes, calibrates, evaluates, explains, tracks, versions, monitors and tests there. It does not redownload data or overwrite this release. Full retraining was not performed during deployment preparation.

## Automated verification and CI

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest tests/test_mlops.py tests/test_deployment.py -m 'not integration' -q
.\.venv\Scripts\python.exe src/deployment/validate.py --smoke
.\.venv\Scripts\python.exe src/deployment/smoke_app.py
```

The original 46 tests are retained, with added artifact/manifest/config/import/delivery/startup checks. Tests exercise all eight dashboard pages, optional monitoring failure and required-artifact failure. Windows protected pytest temporary directories may require execution with the appropriate local permissions; assertions must not be weakened to hide setup errors. Test temporary directories/caches are ignored.

GitHub Actions separates independent tests, Linux production installation/clean-clone startup, and manually authorized full artifact integration. The clean-clone job verifies the missing-artifact screen, not inference. The integration job requires a provisioned ephemeral Linux runner and authorized model/data inputs; otherwise it is skipped, not passed. See [DEPLOYMENT.md](DEPLOYMENT.md) for exact configuration. Actual hosted status must be checked on the commit's Actions run.

## Public deployment preparation

### Verified live application

Public app: https://agromargin-lk.streamlit.app/. Fresh-browser verification on 5 December 2026 returned HTTP 200 and confirmed all eight dashboard pages. The app shows the preserved 2026-09-W4 snapshot and forecasts 2026-10-W1; it is not a live December price feed. The processed CSV is publicly downloadable from the [v1.0.0 GitHub Release](https://github.com/Sinthujans23/AgroMargin-LK/releases/download/v1.0.0/vegetable_retail_prices_2017_2026.csv) (2,238,873 bytes; SHA-256 `8d4c922a761115bf4defb6fbfc0dc8cd5fa285107cdf2fc8defbf308312821d7`). The [production bundle](https://github.com/Sinthujans23/AgroMargin-LK/releases/download/v1.0.0/production_bundle_cloud.zip) is also public. Public availability does not establish DCS redistribution or display rights; applicable permission remains unverified.

The automatic production path is now prepared as **Community Cloud + GitHub Releases v1.0.0**, using `dataset_mode = "release"`. One verified ZIP supplies the frozen CSV and all trained inference models, so visitors can select a vegetable directly. The existing 935,327-byte archive matches the latest manifest and is reused without rebuilding. [Release configuration](release/v1.0.0.json), [prepared notes](release/v1.0.0.md) and [exact automatic Cloud secrets](.streamlit/secrets.release.example.toml) are committed. Prepare the local CSV/card/checksum/upload set with `python src/deployment/prepare_publication.py`; this never uploads or regenerates trained models, evaluation results or release metadata.

**The v1.0.0 release and dataset assets are publicly downloadable; applicable reuse rights remain unverified.** The automatic Cloud path uses the production bundle. Public availability does not prove permission to redistribute or display DCS data, and permission flags remain false pending a rights determination. [DEPLOYMENT.md](DEPLOYMENT.md) records the deployment check and evidence.

For a local or permission-neutral demonstration, **session upload mode** remains available. Set `[deployment] dataset_mode = "upload"` in Streamlit secrets, then upload the original frozen CSV and `artifacts/model_only_bundle.zip` (241,936 bytes) through the app. All eight pages use session-held, checksum-verified inputs and a session-only forecast cache. See [DEPLOYMENT.md](DEPLOYMENT.md) for exact steps and [MODEL_ARTIFACTS.md](MODEL_ARTIFACTS.md) for model-publication scope.

An optional permission-gated DCS mode now reconstructs the dataset using the existing extraction/preprocessing scripts, verifies both source and frozen CSV hashes, and caches the verified result. It remains off until applicable public source-use rights are confirmed. Models are delivered independently through a four-file ZIP or user upload. Model-only publication is not automatically declared cleared.

```powershell
.\.venv\Scripts\python.exe src/deployment/prepare_publication.py
.\.venv\Scripts\python.exe -m pytest -q
```

The production core totals **3,649,666 bytes**. The dashboard bundle excludes Random Forest, original training models, feature splits and local databases. Preparation creates a local-only publication CSV and checksum metadata; it does not upload anything. The app supports HTTPS artifact delivery only after an explicit permission gate, with archive and per-file integrity checks. Credentials belong in platform secrets.

Exact Cloud target: repository `Sinthujans23/AgroMargin-LK`, branch `feature/cloud-deployment`, entrypoint `dashboard/app.py`, Python **3.13**, root `requirements.txt`. Follow [DEPLOYMENT.md](DEPLOYMENT.md) for rights evidence and platform configuration. **The public app and release assets are accessible; applicable redistribution/public-display permission remains unresolved.**

## Known limitations

- Historical, geographically scoped retail snapshot; no weather, supply-chain or farm-cost inputs.
- Missing prices and a source collection-frame change can affect interpretation.
- Small chronological test snapshot does not establish future performance.
- Calibration reuses selection data; intervals/probabilities are imperfect and not guarantees.
- Explanations and drift context are descriptive, not causal findings.
- Local/WSL success does not establish Community Cloud uptime, available memory or successful public publication.
