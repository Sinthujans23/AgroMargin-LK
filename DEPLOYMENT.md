# Streamlit Community Cloud deployment

## Automatic production preparation for v1.0.0

The intended public architecture is **Streamlit Community Cloud + one GitHub Release ZIP**. `dataset_mode = "release"` loads the frozen CSV, three existing trained models, calibration and dashboard resources automatically. Visitors then select vegetables without uploading files. There is no DCS startup dependency, paid host, training job, MLflow server or additional service. The original `local`, optional `dcs` and session `upload` modes remain available.

**Current status: the public Streamlit application and v1.0.0 release assets were verified on 5 December 2026.** Release assets include the [processed CSV](https://github.com/Sinthujans23/AgroMargin-LK/releases/download/v1.0.0/vegetable_retail_prices_2017_2026.csv) and [production bundle](https://github.com/Sinthujans23/AgroMargin-LK/releases/download/v1.0.0/production_bundle_cloud.zip). The dataset responded to a byte-range download probe and its SHA-256 matches the local manifest. Public availability does not establish DCS dataset redistribution or public-display permission; that status remains unverified. A 2 December check predates the observed release assets. See [DATA_REUSE_EVIDENCE.md](DATA_REUSE_EVIDENCE.md) and [MODEL_ARTIFACTS.md](MODEL_ARTIFACTS.md).

The source now adds on-demand model-agnostic SHAP explanations for NGBoost forecasts. SHAP 0.54.1 is included in the pinned production requirements. The explanation is computed only when a user requests it; it does not alter predictions or serialized model artifacts. The hosted app's 5 December verification predates this source change; the SHAP tab becomes available after the updated branch is deployed.

### Final files and preparation

[release/v1.0.0.json](release/v1.0.0.json) is the versioned release configuration; [release/v1.0.0.md](release/v1.0.0.md) contains prepared release notes. Prepare the exact local upload set without regenerating experiment metadata, model manifests, models or data:

```powershell
.\.venv\Scripts\python.exe src/deployment/prepare_publication.py
```

This verifies the 13 original research artifact hashes, every available deployment resource and all 23 existing production ZIP members. It copies the frozen CSV byte for byte to `data/publication/vegetable_retail_prices_2017_2026.csv`. The **935,327-byte** `production_bundle_cloud.zip` already matches the latest manifest and SHA-256 `17d4dc5280ca97ddfa796c0188c9034a2ab847877a8d1f0b0ec62972856a92aa`, so it is **reused without rebuilding**. Staged assets are local and ignored under `artifacts/release-v1.0.0/`:

1. `production_bundle_cloud.zip` — automatic app input, including its correctly named internal CSV.
2. `vegetable_retail_prices_2017_2026.csv` — standalone publication copy, not a second app download.
3. `DATASET_CARD.md` — attribution, schema, coverage, quality and rights status.
4. `deployment_manifest.json` — exact per-file contract.
5. `release_manifest.json` — actual staged asset hashes and source revision/dirty status.
6. `SHA256SUMS.txt` — SHA-256 for the other five assets.

The local `release_request.json` is a prepared GitHub API request with `draft = true` and the exact preparation commit. It is not one of the six release assets and is never sent automatically. A draft does not authorize uploading uncleared dataset/model binaries. The adjacent publication CSV JSON and `reports/publication_readiness.json` record local checks, not permission. Once the final source is committed, rerun preparation so the request targets that exact revision. Run `sha256sum -c SHA256SUMS.txt` on Linux in the staging directory before upload. Do not run the older `prepare_release.py` merely to recheck this frozen release: that older preparation path regenerates metadata.

### Remaining publication and Cloud steps

1. Establish and record applicable rights in the evidence documents, including scope, attribution/notice obligations and any conditions. Update the dataset card, release notes and release configuration with the actual outcome; do not replace an unresolved status with a deadline-based assumption. A library's software license is not a dataset/model grant.
2. Commit/push those evidence and notice updates on `feature/cloud-deployment`; rerun `prepare_publication.py` and tests. Do not modify frozen models, CSV or evaluation results. If a required notice would change a hashed runtime resource, prepare a deliberately reviewed new manifest/bundle instead of silently changing this archive's hash.
3. In GitHub **Releases → Draft a new release**, create tag `v1.0.0` targeting the exact commit in the prepared `release_request.json`. Use title **AgroMargin-LK v1.0.0** and the reviewed `release/v1.0.0.md` notes. Attach the six staged assets above, verify their names/checksums and publish. Do not attach raw datasets, feature/split files, MLflow stores or older ZIPs. GitHub Releases is sufficient and free for these small assets; see [official release quotas](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases).
4. Download the **published** production ZIP from its actual asset link and verify the exact SHA-256 again before configuring Cloud. Expected names, only after publication:

   ```text
   https://github.com/Sinthujans23/AgroMargin-LK/releases/download/v1.0.0/production_bundle_cloud.zip
   https://github.com/Sinthujans23/AgroMargin-LK/releases/download/v1.0.0/vegetable_retail_prices_2017_2026.csv
   ```

5. Keep the existing Community Cloud target: repository `Sinthujans23/AgroMargin-LK`, branch `feature/cloud-deployment`, main file `dashboard/app.py`, **Python 3.13**, root `requirements.txt`. Replace the single `[deployment]` secrets section with the exact configuration below. Only after steps 1–4 succeed, change its boolean to the TOML boolean `true`:

   ```toml
   [deployment]
   dataset_mode = "release"
   public_data_permission_confirmed = false # true ONLY after rights and publication are verified
   artifact_url = "https://github.com/Sinthujans23/AgroMargin-LK/releases/download/v1.0.0/production_bundle_cloud.zip"
   artifact_sha256 = "17d4dc5280ca97ddfa796c0188c9034a2ab847877a8d1f0b0ec62972856a92aa"
   official_source_use_confirmed = false
   model_artifact_use_confirmed = false
   ```

   `public_data_permission_confirmed` is the existing full-bundle gate and must cover dataset/model delivery and public use together; the other two flags apply to the separate DCS/model-only delivery path and stay false here. A public GitHub Release requires no `artifact_token`. Keep real secrets out of Git. The safe current template is [.streamlit/secrets.release.example.toml](.streamlit/secrets.release.example.toml).
6. Save secrets and reboot. On first valid startup, the app downloads the ZIP over HTTPS, verifies its transport hash and all member hashes before installing anything, then checks production dependencies before trusted model loading. Later sessions reuse verified installed files and cached inference; release permission is rechecked before using a warm app cache. Verify **Overview, Price Forecasting, Price Risk Analysis, Explainable AI, Vegetable Comparison, Model Performance, Data & MLOps and About**, and all 24 vegetable forecasts. There should be no upload form on successful release startup. The forecasting page recursively forecasts from `2026-10-W1` through a selected reporting period, defaulting to `2026-12-W4`, from the frozen `2026-09-W4` snapshot. These are model-generated estimates, not live prices; conditional one-step intervals do not propagate accumulated multi-step error. The public production bundle must be rebuilt and redeployed to publish this code change.
7. Upload mode remains an optional authorized fallback: set `dataset_mode = "upload"` and keep all permission flags false, then supply the original CSV and trusted model-only ZIP. A release startup failure also exposes that session upload form. It does not turn an unapproved release into public forecasting.

### Automatic-loading verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
# Existing isolated Linux production environment (WSL):
wsl -d kali-linux -- /mnt/c/Users/ASUS/Desktop/AgroMargin-LK/.venv-linux-production/bin/python3 /mnt/c/Users/ASUS/Desktop/AgroMargin-LK/src/deployment/automatic_smoke.py
```

The Linux smoke uses a fresh source-only checkout and a loopback HTTPS fixture with certificate verification, serving only the original trusted ZIP. It exercises the real downloader, one successful download, member validation/install, all eight pages, all 24 forecasts, a second no-upload session, warm-cache permission revocation and upload fallback. Its test-only authorization does not assert a public grant or change Cloud secrets. Original source model/data/evaluation hashes stay unchanged. Evidence is local under `reports/automatic_deployment/result.json`; the actual public Cloud instance has not been independently verified.

The final suite passes **98 tests**, retaining all 90 previous automated tests plus eight release/copy/permission regressions. The earlier 90-test verification results below remain historical evidence of the upload implementation. Pytest discovery is restricted to the project's `tests/` directory so concurrent isolated smoke checkouts under `reports/` are not collected as duplicate tests.

## Recommended assignment demonstration: no artifact host needed

The app now supports a **working upload-based demonstration**, separate from automatic public forecasting. When a clean checkout has no embedded CSV and no confirmed legacy public-delivery setting, it opens the upload screen instead of stopping at the old permission error. All eight original pages are available after validated inputs. No trained model is retrained and the dashboard theme/layout is retained.

1. Use the prepared local `artifacts/model_only_bundle.zip` and the original `data/processed/vegetables_2017_2026.csv`. Do not resave the CSV in Excel: its exact frozen bytes are checked.
2. In the existing Community Cloud app, keep repository `Sinthujans23/AgroMargin-LK`, branch `feature/cloud-deployment`, entrypoint `dashboard/app.py`, and **Python 3.13**. Root `requirements.txt` includes the pinned JSON5 parser for optional DCS reconstruction.
3. Save these exact **Settings → Secrets** values and reboot the app:

```toml
[deployment]
dataset_mode = "upload"
public_data_permission_confirmed = false
official_source_use_confirmed = false
model_artifact_use_confirmed = false
```

4. In the app, select the frozen historical CSV and the model-only ZIP. Confirm that you are authorized to upload/process these files for the session, then click **Open demonstration**.
5. Navigate the existing eight pages. The banner identifies a session-upload demonstration. The forecasting page recursively forecasts from the next slot through the selected period, defaulting to `2026-12-W4` after the `2026-09-W4` snapshot; these are not live December prices. **Clear demonstration session** removes session-held models/history/forecast cache.

This requires no paid infrastructure, release upload, model download URL or public data permission flag. Files are uploaded to the Streamlit server for processing, not kept entirely in the browser. They stay in that user's session state and are not written into shared model/data files or Streamlit's process-wide resource/data caches. A separate session must provide its own inputs. Session upload is not a license grant: the uploader/operator must be authorized to process the files, and public embedding/publication is a different use. Do not describe the upload form as a completed public forecasting deployment.

### Small model-only bundle

```text
artifacts/model_only_bundle.zip
Size: 241936 bytes (1410793 bytes uncompressed)
SHA-256: 8b2a459d08540a9e6c65ae13c13045e52018741d02357b765928c1ac6816999f
Members: models/ebm_optimized.pkl, models/ngboost_optimized.pkl,
         models/ngboost_probabilistic.pkl, models/calibration.json
Historical CSV / feature rows / predictions: excluded
```

Every member must match the trusted committed deployment manifest before pickle loading. Uploads cannot introduce arbitrary serialized models. The bundle and its checksum sidecar remain local and ignored by Git. Rebuild to a fresh filename with:

```powershell
.\.venv\Scripts\python.exe src/deployment/model_bundle.py --output artifacts/model_only_bundle_new.zip
```

See [MODEL_ARTIFACTS.md](MODEL_ARTIFACTS.md) for the model-publication evidence and scope. No public model upload is performed or declared authorized merely because the CSV was removed.

### Optional official-source mode, when applicable terms allow it

The runtime reuses the existing `extract_dashboard_data.py` and `clean_dcs_data.py` in an isolated workspace. It pins the official payload SHA-256, normalizes only generated CSV line endings to the frozen CRLF convention, and verifies the exact historical CSV checksum before use. It never accepts newer/different data silently. The verified CSV is cached by content hash under `.cache/agromargin/history/`; repeated uses do not fetch the endpoint again. A process lock avoids duplicate concurrent reconstruction in one app process. Corrupt caches fail verification. Uploads never enter that shared source cache.

The public app calls this path only if `official_source_use_confirmed = true`; the check happens before even a cached dataset is returned and before a cached app resource is reused. Leave it false while applicable official-source processing/display terms are unresolved. A successful technical download is not permission.

Once the operator has actually confirmed the relevant source-use rights and the model-delivery rights, the exact **alternative** configuration is:

```toml
[deployment]
dataset_mode = "dcs"
official_source_use_confirmed = false # change only after applicable use is confirmed
model_artifact_use_confirmed = false # independent model-hosting/use confirmation
model_bundle_url = "" # real direct HTTPS URL to the approved model-only ZIP
model_bundle_sha256 = "8b2a459d08540a9e6c65ae13c13045e52018741d02357b765928c1ac6816999f"
# model_bundle_token = "OPTIONAL_PRIVATE_HOST_READ_TOKEN"
public_data_permission_confirmed = false # legacy full CSV-bundle delivery is not used here
```

With both applicable confirmations actually true and a valid hosted model bundle, this path enables automatic source-based forecasting. The values above intentionally leave it disabled until those conditions are met. Models can alternatively be pre-provisioned by an authorized operator. GitHub Releases is a simple free model-only host after rights are confirmed; an authorized private host/read token is also supported. No host is needed for the upload demonstration.

The original full CSV-bundle path remains available with `dataset_mode = "local"` and its existing `artifact_url`/`artifact_sha256`/`artifact_token` settings. The remainder of this guide documents that legacy release path and its rights gate; it is not required for the recommended upload demonstration.

### Alternative verification commands

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe src/deployment/alternative_smoke.py --check-dcs
# Optional actual browser upload/session-isolation smoke (local Playwright/Chrome):
.\.venv\Scripts\python.exe scripts/deployment_upload_smoke.py
```

`--check-dcs` explicitly evaluates fresh source reconstruction in a temporary local workspace and verifies a second cache access without a network request. It does not set a public permission flag. The same check runs under Linux against the production dependencies; uploaded-service forecasts and all eight pages are exercised, with a second independent session receiving no history or forecasts. Existing release/model/evaluation checksums are retained. Local/WSL/browser checks do not assert that an unspecified public Cloud URL was independently tested.

Verification on 2 December 2026: the full suite passes **90 tests** (all prior 76 plus 14 regressions); the independent subset passes **56 tests**. Windows and Linux both reconstruct the exact frozen dataset and avoid network access on the second cache read. Linux production inference covers all 24 vegetables and all eight upload pages. A real Chrome test in a source-only checkout uploads both files, visits all eight pages, verifies a separate browser session starts empty, and confirms uploads are not installed into shared CSV/model paths. The original full production archive also passes its checksum/member checks and eight-page smoke test. Models were not retrained, and all 23 protected model/evaluation files plus the frozen CSV retain their original hashes.

**Historical gate update:** on 2 December 2026, the source-only checkout lacked five ignored inference files and the app URL had not been supplied. On 5 December, https://agromargin-lk.streamlit.app/ returned HTTP 200 in a fresh browser and all eight pages loaded. This later observation verifies the public service, but does not identify how its runtime receives artifacts or establish DCS display/redistribution permission. Keep those facts separate; do not infer authorization from availability. See [rights evidence](DATA_REUSE_EVIDENCE.md) and [dataset card](DATASET_CARD.md).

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
| Public app URL | https://agromargin-lk.streamlit.app/ — HTTP 200; all eight pages verified 5 Dec 2026 |

The official [deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) supports Python versions receiving security updates and exposes Python selection in Advanced settings. [File organization](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization) documents the root config location and dependency-file lookup. The old `dashboard/requirements.txt` was removed so it cannot shadow the production root file.

## Dependencies

Production direct pins: Streamlit 1.68.0, pandas 2.3.3, NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.9.1, interpret-core 0.7.8, NGBoost 0.6.1, joblib 1.6.0, CloudPickle 3.1.3, Plotly 7.2.0 and JSON5 0.17.3. The original serialization pins are preserved; JSON5 supports the existing extraction pipeline. Do not downgrade packages to make an installation appear successful. `interpret-core` supplies the `interpret` package without the full optional explanation/server stack. Some scientific packages, including Matplotlib/lifelines, remain transitive NGBoost requirements even though the dashboard does not call their training APIs.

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
# Optional for an approved private host; keep the actual read token in platform secrets:
# artifact_token = "REPOSITORY_SCOPED_READ_TOKEN"
```

Set the confirmation to true only when actual permission covers public display/delivery. The default false blocks all fetching; it is not a substitute for permission evidence. See [Community Cloud secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management). For a pre-provisioned authorized host, files may instead be installed directly into repository-relative paths.

The downloader requires HTTPS, hides network exceptions that could contain signed URLs, limits archive/expanded size, verifies the archive SHA-256, rejects unexpected/duplicate/traversal paths and validates every member against the committed deployment manifest before writing any member. The manifest's core file hashes and exact package versions are checked again before trusted pickle loading. A checksum verifies identity relative to trusted metadata; it does not make an untrusted pickle safe or establish data rights. A permissions setting cannot prevent authorized data from being displayed by a public app; review public-display rights as well as storage rights.

Private-host authentication uses the optional `artifact_token` HTTP Bearer header, never a token embedded in source code or a URL. HTTPS redirects are checked before following them; authentication is removed on cross-origin redirects. HTTP 401/403, HTTP 404 and checksum failures produce actionable messages without exposing signed URLs/tokens. Missing or corrupt required artifacts can be repaired only through the same explicit permission gate; already verified files are reused without downloading.

## Repairing the reported Cloud startup failure

The message has two distinct causes: **delivery inputs are absent** and **delivery is deliberately not authorized/configured**. Source pushes alone cannot supply ignored files. It does not establish an installed-package incompatibility; package/version validation follows successful file provisioning.

```powershell
.\.venv\Scripts\python.exe src/deployment/diagnose.py
.\.venv\Scripts\python.exe src/deployment/delivery_smoke.py
```

Diagnosis verifies actual ZIP bytes, sidecar size/SHA-256, every member and the committed manifest. The clean-checkout missing set is exactly the five core files in the size table above. All nine mandatory dashboard-resource files are tracked. A live Cloud filesystem cannot be inspected without access to the actual instance; this conclusion is based on the source checkout and the user-reported error.

Use **`artifacts/production_bundle_cloud.zip`**, not a similarly named older bundle:

```text
File size: 935327 bytes
SHA-256: 17d4dc5280ca97ddfa796c0188c9034a2ab847877a8d1f0b0ec62972856a92aa
Members: 23; all match artifacts/deployment_manifest.json
```

The `delivery_smoke.py` check creates an isolated source checkout, verifies its upload screen appears without inference inputs, privately installs the actual verified archive, then exercises inference and all eight pages. It never asserts public permission or uploads any artifact. The prior suite of **76 tests** is retained, with 14 further source/cache/model-bundle/session regressions added. Original model and frozen evaluation checksums remain unchanged.

### Free hosting choice and exact secrets

**Recommended after permission: GitHub Releases in this repository.** The existing account/repository is sufficient; upload the exact archive as a release asset, outside Git history. GitHub documents a per-asset limit below 2 GiB and no release bandwidth limit ([official quotas](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)). This archive is below 1 MB. A release asset in this public repository is publicly downloadable: do not upload it before applicable permission is documented. Workflow-run artifacts expire and are not a stable anonymous production download; avoid using their web pages as artifact URLs.

After permission, create a release/tag such as `inference-v1.0.0`, upload `production_bundle_cloud.zip`, and copy its actual direct download link. The following is the expected link **only if that release and asset are actually created**; neither has been published by this fix:

```text
https://github.com/Sinthujans23/AgroMargin-LK/releases/download/inference-v1.0.0/production_bundle_cloud.zip
```

**Private alternative:** Hugging Face Hub currently offers free private storage sufficient for this archive ([storage policy](https://huggingface.co/docs/hub/storage-limits)). Use a private repository, an immutable commit-pinned `resolve/<commit>/production_bundle_cloud.zip` URL, and a read token scoped to that repository ([token documentation](https://huggingface.co/docs/hub/security-tokens)). Set it as `artifact_token`. An additional account/repository and an authorized upload are still required; private hosting does not grant public-display or redistribution rights.

These are the exact implemented names. This safe TOML is valid but intentionally blocked until permission and a real hosted URL exist:

```toml
[deployment]
public_data_permission_confirmed = false
artifact_url = ""
artifact_sha256 = "17d4dc5280ca97ddfa796c0188c9034a2ab847877a8d1f0b0ec62972856a92aa"
# artifact_token = "PRIVATE_HOST_READ_TOKEN_IF_NEEDED"
```

Once applicable permission has actually been verified, replace the blank URL with the uploaded asset's real direct HTTPS URL and set the boolean to `true`. Public GitHub Releases need no `artifact_token`; private Hugging Face downloads do. Do not paste angle-bracket placeholders, HTML share pages, a different ZIP's hash, or the string `"true"`. The configuration example is also in `.streamlit/secrets.example.toml`; real secrets remain ignored.

There is no honest, already-working public download URL to provide before an authorized upload occurs. No grant of permission or hosted asset is inferred from an imminent deadline.

### Official DCS download at startup: investigated, not a permission workaround

```powershell
.\.venv\Scripts\python.exe src/deployment/dcs_probe.py
```

On 2 December 2026, a fresh official endpoint request returned HTTP 200 and **3,939,917 bytes**, SHA-256 `3e9b2b4f24a7df96d76d48d5681a86e236761317c75dfc3183471de75ca5f4bd`. Replaying the existing quote-aware extraction and preprocessing in an isolated Windows workspace produced the exact frozen **11,232-row, 24-variety** CSV, SHA-256 `8d4c922a761115bf4defb6fbfc0dc8cd5fa285107cdf2fc8defbf308312821d7`. Release files and evaluations were not overwritten. Metadata is saved locally in `reports/dcs_startup_probe.json`.

This demonstrates **technical reconstruction today**, not a reuse license. Downloading directly avoids distributing our CSV inside a release asset, but the Cloud host would still store/process/display the data. The official dashboard reserves rights and the reviewed microdata policy does not license these aggregate tables. No applicable grant for this public use was established. The optional direct-download implementation is therefore gated separately by `official_source_use_confirmed`, as described above; it is not enabled as a bypass.

A future approved direct-source implementation must pin/check the source payload and exact output bytes, bound network access, use the existing safe parser rather than evaluate JavaScript, handle publisher schema/availability changes and reproduce the frozen CSV's CRLF serialization on Linux. JSON5 is a training/extraction dependency, not currently part of the production environment. The three model bundles and calibration still require authorized delivery. Silently using a newer payload would invalidate the frozen release contract. The safest current course is a local demonstration plus published source/provenance links while permission is resolved.

### Remaining manual steps on the existing Streamlit instance

1. Obtain/record the applicable permission or license covering hosted historical display and the artifact delivery. Keep the flag false while this is unresolved.
2. Upload the verified `production_bundle_cloud.zip` to the approved GitHub Release or private Hub repository. Confirm that its direct HTTPS download produces the exact SHA-256 above.
3. In the existing Community Cloud app settings, confirm repository `Sinthujans23/AgroMargin-LK`, branch `feature/cloud-deployment`, main file `dashboard/app.py` and Python **3.13**. Root `requirements.txt` is authoritative; do not downgrade serialization dependencies.
4. Open **Settings → Secrets** (or Advanced settings during creation), supply the exact `[deployment]` table, real URL, real checksum and optional private-host read token. Set permission to true only after step 1. Save.
5. Reboot the app so the cached resource retries provisioning. Check logs for a sanitized download error if access fails; 404 means an incorrect/missing direct asset, 401/403 means host access, and checksum failure means different ZIP bytes. Do not disable verification to fix any of them.
6. The public app at https://agromargin-lk.streamlit.app/ was independently opened in a fresh browser on 5 December 2026. HTTP 200 and all eight page headings were verified; screenshots and the check record are under `deliverables/screenshots/deployed_*.png` and `deliverables/evidence/live_deployment_verification.json`. Recheck the live link at marking time because availability can change. Dataset public-display and redistribution rights remain a separate unresolved issue.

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
