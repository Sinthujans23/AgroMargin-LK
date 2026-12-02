# Streamlit Community Cloud deployment

**Current gate:** the code and local artifacts can be prepared and tested; public data-backed deployment is blocked until DCS reuse permission and authorized artifact hosting are confirmed. No public app URL has been created. See [rights evidence](DATA_REUSE_EVIDENCE.md) and [dataset card](DATASET_CARD.md).

## Exact Cloud settings

| Setting | Value |
|---|---|
| Hosting | Free Streamlit Community Cloud |
| Repository | `Sinthujans23/AgroMargin-LK` |
| Branch | `feature/cloud-deployment` |
| Main file path | `dashboard/app.py` |
| Python, Advanced settings | **3.13** |
| Dependency file | Repository-root `requirements.txt` |
| Theme/server configuration | `.streamlit/config.toml` at repository root |
| MLflow server | Not required; a verified JSON experiment summary is bundled |
| Public app URL | Not created or verified |

The official [deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) supports Python versions receiving security updates and exposes Python selection in Advanced settings. [File organization](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization) documents the root config location and dependency-file lookup. The old `dashboard/requirements.txt` was removed so it cannot shadow the production root file.

## Dependencies

Production direct pins: Streamlit 1.68.0, pandas 2.3.3, NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.9.1, interpret-core 0.7.8, NGBoost 0.6.1, joblib 1.6.0, CloudPickle 3.1.3 and Plotly 7.2.0. These match the existing trusted serialization environment. Do not downgrade packages to make an installation appear successful. `interpret-core` supplies the `interpret` package without the full optional explanation/server stack. Some scientific packages, including Matplotlib/lifelines, remain transitive NGBoost requirements even though the dashboard does not call their training APIs.

- `requirements.txt`: production inference and dashboard.
- `requirements-training.txt`: production plus plotting, extraction and preparation dependencies.
- `requirements-mlops.txt`: training plus local MLflow and tests.
- `requirements-dev.txt`: complete development/test entry point.
- `requirements-ci.txt`: independent checks without private artifacts.
- `requirements-original-windows.txt`: original environment snapshot retained for reference; not a production installer.

Runtime validation checks Python 3.13 and exact direct pins before loading models. Linux execution evidence is recorded locally in `reports/linux_validation.json` when actually run; Windows success alone is not Linux verification. Community Cloud is a separate host and must still pass its own startup checks.

## Artifact contract

`artifacts/deployment_manifest.json` lists all eight pages' required resources and optional monitoring/shape resources, with roles, sizes and exact SHA-256 values. `artifacts/model_manifest.json` remains the full 13-artifact research release manifest. Training-only files in that release are not required by the production app.

| Mandatory inference file | Bytes |
|---|---:|
| `models/ebm_optimized.pkl` | 114,349 |
| `models/ngboost_optimized.pkl` | 645,039 |
| `models/ngboost_probabilistic.pkl` | 650,858 |
| `models/calibration.json` | 547 |
| `data/processed/vegetables_2017_2026.csv` | 2,238,873 |
| **Core total** | **3,649,666** |

Other mandatory inputs are the model/experiment metadata, vegetable quality and volatility summaries, EBM/NGBoost global explanation CSVs, and final point/interval/vegetable evaluation summaries. Shape PNGs and drift CSV/JSON/PNG are included when available but are optional at runtime. Models from original training, Random Forest, Linear Regression, raw data, feature tables/splits, per-record predictions, MLflow SQLite/artifact stores and virtual environments are excluded from the production archive. The app does not need a running MLflow server.

`.gitattributes` preserves exact deployment-resource bytes across Windows and Linux. This avoids line-ending conversions invalidating hashes; evaluation values and original local artifact bytes are unchanged.

## Prepare and verify locally

```powershell
# Existing development environment; this verifies actual local MLflow evidence.
.\.venv\Scripts\python.exe src/deployment/prepare_release.py
.\.venv\Scripts\python.exe src/deployment/validate.py --smoke
.\.venv\Scripts\python.exe src/deployment/smoke_app.py
.\.venv\Scripts\python.exe -m pytest -q
# Choose a fresh output filename; existing archives are never overwritten.
.\.venv\Scripts\python.exe src/mlops/prepare_deployment.py --output artifacts/production_bundle.zip
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

Preparation creates a local publication CSV under ignored `data/publication/` and exports verified aggregate experiment evidence into `artifacts/experiment_summary.json`. It performs no upload. Review and commit the deployment manifest whenever deliberately preparing a new bundle: the running app trusts the committed manifest, not metadata embedded in an archive. Archive checksums/sizes are in its adjacent JSON sidecar. The current snapshot ends at **2026-09-W4** and predicts **2026-10-W1**, not live December 2026 prices.

## Authorized artifact delivery

A Git clone does not contain ignored core model/data files. After rights are confirmed, host the small production archive using an access-controlled HTTPS download with a stable or renewable signed URL. This task has not created a storage account, uploaded a bundle or granted permission. Keep credentials/URLs out of source control.

The app can provision missing mandatory files using these **platform secrets**, entered only after the permission review is complete:

```toml
[deployment]
public_data_permission_confirmed = false # keep false until applicable permission is documented
artifact_url = "REPLACE_WITH_APPROVED_HTTPS_DOWNLOAD_URL"
artifact_sha256 = "REPLACE_WITH_SHA256_FROM_THE_LOCAL_ARCHIVE_SIDECAR"
```

Set the confirmation to true only when actual permission covers public display/delivery. The default false blocks all fetching; it is not a substitute for permission evidence. See [Community Cloud secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management). For a pre-provisioned authorized host, files may instead be installed directly into repository-relative paths.

The downloader requires HTTPS, hides network exceptions that could contain signed URLs, limits archive/expanded size, verifies the archive SHA-256, rejects unexpected/duplicate/traversal paths and validates every member against the committed deployment manifest before writing any member. The manifest's core file hashes and exact package versions are checked again before trusted pickle loading. A checksum verifies identity relative to trusted metadata; it does not make an untrusted pickle safe or establish data rights. A permissions setting cannot prevent authorized data from being displayed by a public app; review public-display rights as well as storage rights.

## Manual deployment steps after blockers are resolved

1. Record the applicable DCS license/written permission and its conditions in the rights documentation. Confirm the approved production archive matches the committed deployment manifest.
2. Upload only the reviewed production bundle to the authorized HTTPS host. Record its SHA-256 from the sidecar and verify access. Do not upload the older full research bundle or the publication CSV without the required permission.
3. Sign in at `https://share.streamlit.io`, connect the intended GitHub repository and choose **Create app**.
4. Enter the exact repository, branch and entrypoint from the settings table. In **Advanced settings**, select **Python 3.13**, add the approved secrets and save.
5. Deploy and inspect installation/startup logs. Required failures must produce a clear startup error; do not replace missing data with invented prices. Confirm that no secrets appear in logs.
6. Visit all eight pages and confirm `2026-09-W4`/`2026-10-W1` snapshot labels, model forecasts/intervals/explanations, evaluation resources and optional monitoring behavior. Confirm permission-appropriate public accessibility and actual host memory/CPU suitability.
7. Record the real app URL and timestamp only after the deployed instance is verified. No deployment is asserted by these preparation steps.

## CI and Linux checks

The workflow has independent tests, an Ubuntu production install/clean-clone startup job, and a separate manually enabled trusted-artifact integration job. A clean clone must show the explicit missing-artifact screen; that smoke test does **not** count as model inference or eight-page integration. Integration remains skipped until an authorized ephemeral Linux runner and approved artifact store exist. Skipped jobs/tests are never described as passed.

For artifact integration, repository variable `ENABLE_ARTIFACT_INTEGRATION=true`, runner label `agromargin-artifacts`, and runner environment `AGROMARGIN_ARTIFACT_ROOT` are required. The source directory must hold authorized `models/` and `data/` trees matching the full release. The job checks the full manifest before running inference, all dashboard pages and the lifecycle suite. Results are uploaded as test evidence, without dataset/model publication.

Verified locally on 2 December 2026: **63 Windows tests passed, zero failures/skips**, including the original 46; the independent CI selection passed 31 tests with 5 artifact-dependent tests explicitly deselected. A fresh Linux production installation under Kali WSL/Python **3.13.7** passed its dependency check, trusted inference for **all 24 varieties**, and **all eight dashboard pages**. Runtime did not import MLflow. The isolated `.venv-linux-production/` directory and detailed `reports/linux_validation.json` are local and ignored. A pure-Python pip bootstrap was used because WSL lacked ensurepip; final pip checks and runtime used only the Linux environment. Docker's daemon was unavailable. WSL verification does not assert Community Cloud deployment success or replace the eventual Ubuntu/Cloud host checks.
