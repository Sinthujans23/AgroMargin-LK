# AgroMargin-LK

An Explainable and Probabilistic Market Intelligence
System for Sri Lankan Vegetable Supply Chains.

## Project Overview

AgroMargin-LK forecasts vegetable retail prices and quantifies
market uncertainty with explainable and probabilistic models.

## Data Source

Department of Census and Statistics, Sri Lanka (DCS).

- Discovered official reports: 327
- Processed vegetable snapshot: January 2017 - September 2026
- Dataset construction: completed locally; 11,232 records, 24 varieties

Official source:
https://www.statistics.gov.lk/InflationAndPrices/StaticalInformation/RetailPrices

## Machine Learning Models

- Explainable Boosting Machine (EBM)
- Natural Gradient Boosting (NGBoost)
- Baseline regression models

## Technologies

- Python
- Pandas and NumPy
- Scikit-learn
- InterpretML
- NGBoost
- MLflow
- Streamlit
- GitHub Actions

## Current Progress

- [x] Project initialization
- [x] Python environment setup
- [x] Official data source discovery
- [x] Historical report manifest generation
- [x] Dataset extraction and validation
- [x] Feature engineering
- [x] Model training and evaluation
- [x] Explainable AI
- [x] MLOps pipeline (verified locally)
- [ ] Application deployment

## Academic Context

CM3720 - Machine Learning
Faculty of Information Technology
University of Moratuwa

## Project Status

Implemented and verified locally. Public deployment remains unverified.

## Implemented release and data

The dashboard forecasts one reporting period ahead for 24 vegetable varieties using optimized EBM (explanations), optimized NGBoost (point forecasts) and a separate probabilistic NGBoost (intervals/distributions). Prices are retail LKR/kg, not farmer profits or live market data.

The authoritative `artifacts/model_manifest.json` records actual dataset reporting periods, counts, source URLs, content version, dependency versions, artifact sizes and SHA-256 hashes. Dataset source: [DCS prices dashboard](https://www.statistics.gov.lk/DashBoard/Prices/Prices_Data.php). Official attribution does not grant redistribution rights; no explicit dataset redistribution permission has been established.

Training uses years through 2024, validation uses 2025 and the frozen test uses January–September 2026. Features shift prices before rolling calculations and preserve missing reporting periods. Evaluation uses observed earlier prices to predict the next reporting period, including earlier held-out observations for later test lags; it is not a recursive forecast of all 2026 from December 2025. Preprocessors fit on training data. Model selection and calibration reused validation data: calibration is **not independent**.

## MLOps architecture

```text
Official DCS snapshot -> data validation -> lag/rolling features -> chronological splits
 -> baseline training -> EBM/NGBoost optimization -> validation calibration
 -> frozen test evaluation + explainability
 -> retrospective MLflow SQLite tracking + trusted pyfunc registry
 -> checksum release manifest -> offline feature drift -> pytest evidence
 -> dashboard Data & MLOps page + deployment inventory
```

Verification checks existing artifacts without fitting models or regenerating frozen evaluation results. Model and final evaluation hashes are checked before and after the pipeline. The dashboard shows actual release/integrity/drift data and timestamped local evidence, with hosted CI/public deployment explicitly unverified.

## Environment and launch commands

Run from the repository root in PowerShell with the existing Python 3.13 environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-mlops.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
.\.venv\Scripts\mlflow.exe ui --backend-store-uri sqlite:///mlflow.db --host 127.0.0.1 --port 5000
```

Streamlit opens on `http://localhost:8501`; MLflow opens on `http://127.0.0.1:5000`. `requirements.txt` preserves the full original environment. `requirements-mlops.txt` supplies inference, monitoring, tracking and tests; `dashboard/requirements.txt` pins the installed inference dependencies beside the Cloud entrypoint. `requirements-ci.txt` supplies independent tests. Local `pip check` passes; Linux installation/loading still requires actual integration verification.

Models, raw/processed/feature data, databases, secrets and virtual environments are excluded from Git. A clean clone requires approved artifact delivery before the dashboard/full tests can run. Deserialize only trusted pickle files.

## MLflow tracking and registration

```powershell
.\.venv\Scripts\python.exe src/mlops/track_experiments.py
.\.venv\Scripts\python.exe src/mlops/track_experiments.py --register-models
```

Experiment `AgroMargin-LK-Forecasting` contains nine retrospective evaluation runs for unchanged source evidence: eight point models and one probabilistic NGBoost. Actual saved test/validation metrics use separate prefixes, including available MAE, RMSE, R2, MAPE, WAPE, SMAPE, MedianAE, Bias, improvement and timing metrics. Estimator/config hyperparameters are logged. Probability runs include calibrated/uncalibrated coverage, interval width/score, NLL, Brier score and calibration-validation summaries with their limitations.

Input content fingerprints prevent duplicate finished imports. Failed imports can be retried. This is a sequential local importer, not a concurrent multi-writer service. SQLite metadata (`mlflow.db`) and `mlartifacts/` are local and ignored; retain both in backups. The installed MLflow 3.18 supports registration: wrappers preserve target transformations/blending and registered loading is compared against native inference. Three additional runs are tagged `artifact_packaging`; they are not evaluation runs. Model versions are reused by checksum. Pipeline registry checks run in a subprocess because MLflow prepends packaged source paths to Python's search path.

## Model versioning and integrity

```powershell
.\.venv\Scripts\python.exe src/mlops/create_model_manifest.py --verify
# Explicitly establish a new baseline only after reviewing release changes:
.\.venv\Scripts\python.exe src/mlops/create_model_manifest.py --version 1.0.1
```

The manifest records version, UTC timestamp, source Git commit, dirty-workspace flag, Python/dependency versions, dataset provenance/content version/periods/counts, names/roles, configuration references and actual sizes/checksums. It covers three release models, calibration, processed data, training configs, feature table and splits. The source commit is recorded honestly; the dirty flag means that commit alone does not reproduce workspace changes.

Verification reuses the manifest and fails on mismatches rather than silently rebasing checksums. It detects missing files and same-size tampering. The forecasting service checks release model/data/calibration integrity before deserialization when a manifest exists. Training-only files can be absent on a dashboard-only host and appear missing in the full integrity table.

## Drift monitoring

```powershell
.\.venv\Scripts\python.exe src/monitoring/data_drift.py
```

`results/monitoring/data_drift_report.csv` compares actual training features through 2024 with held-out 2026 features. Numeric PSI uses reference quantile bins with infinite tails; categorical PSI uses category unions. Missing, infinite and unparseable numeric values enter a separate missing bin. Constant/all-missing features are supported; probability floors are renormalized. Heuristic thresholds are **stable <0.10**, **moderate 0.10–<0.25**, **significant >=0.25**.

The report includes numeric KS statistics/p-values, sample counts and missing-rate changes. Categorical KS is not applicable. `feature_drift.png` and `summary.json` provide visual/machine-readable evidence. Trend movement is expected by construction, month/week/cyclical shifts may reflect seasonal composition, product/category shifts need investigation and price features may reflect market movement. These context labels are hypotheses, not causal conclusions. KS p-values are descriptive because serial dependence/repeated products violate IID; no multiplicity-adjusted significance claim is made. **Drift alone does not prove degradation and never triggers automatic retraining.** Review actual performance, quality and impact together.

## Reproducible pipeline and tests

```powershell
# Default: existing artifacts only, no training or frozen evaluation overwrite.
.\.venv\Scripts\python.exe src/mlops/pipeline.py --mode verify
# Independent tests without private release inputs.
.\.venv\Scripts\python.exe -m pytest tests/test_mlops.py -m 'not integration' -q
# Full suite, including all existing assertions and eight dashboard pages.
.\.venv\Scripts\python.exe -m pytest -q
# Optional training in a NEW isolated sibling workspace only:
.\.venv\Scripts\python.exe src/mlops/pipeline.py --mode full --output-dir ..\AgroMargin-LK-training-new
```

Full mode validates the processed snapshot, regenerates features/splits, trains baselines/original models, optimizes EBM/NGBoost, calibrates on validation, evaluates frozen choices, generates explanations, tracks, versions, monitors and tests in the new workspace. It does not redownload source data or overwrite this release. Full training was not rerun for this MLOps implementation. Local pipeline/test evidence is saved in ignored `results/mlops/pipeline_status.json` and `pytest.xml`.

New tests cover distributions/PSI thresholds/constants/missingness, report schemas, manifest/checksum validation and tampering, actual release integrity and MLflow idempotence. Existing artifact-dependent suites are marked `integration`; their assertions remain intact. CI syntax/independent tests run on Ubuntu/Python 3.13. A separate manual opt-in integration job needs repository variable `ENABLE_ARTIFACT_INTEGRATION=true`, an isolated ephemeral Linux runner labelled `agromargin-artifacts`, and runner environment `AGROMARGIN_ARTIFACT_ROOT` holding approved `models/` and `data/` trees. It verifies the committed manifest before loading models. Without that infrastructure it is skipped, **not passed**. Hosted CI success is unverified until a real Actions run is inspected. CI does not publish data/models or deploy the app.

## Deployment preparation

```powershell
.\.venv\Scripts\python.exe src/mlops/deployment_readiness.py
.\.venv\Scripts\python.exe src/mlops/prepare_deployment.py --output artifacts/deployment_bundle.zip
```

`reports/deployment_readiness.json` inventories actual required files/sizes/missing inputs, Linux/dependency concerns and delivery requirements. The local archive preserves repository-relative paths and has a SHA-256/size sidecar. It includes private verification inputs and is ignored by Git. No upload occurs. After permission is established, transfer through an access-controlled channel, extract into the intended checkout and verify the manifest before model loading. The inventory identifies the smaller dashboard delivery inputs too.

For free Streamlit Community Cloud, connect the intended GitHub repository/branch, select `dashboard/app.py` and choose Python 3.13 in Advanced settings. The dependency file beside the entrypoint takes precedence over root requirements. Ignored artifacts do not arrive with Git checkout: arrange authorized provisioning before startup. Keep credentials in platform secrets. Confirm suitable memory/CPU and actual Linux dependency/model loading. Public deployment is **not verified**; redistribution permission and verified artifact provisioning remain prerequisites.

Official references: [deployment/Python settings](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy), [file organization](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization), [secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management), [resource limitations](https://docs.streamlit.io/deploy/streamlit-community-cloud/status).
