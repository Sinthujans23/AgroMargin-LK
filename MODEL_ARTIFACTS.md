# Model-only deployment artifacts and publication scope

Prepared and reviewed on 2 December 2026. The model-only bundle is **241,936 bytes**, SHA-256 `8b2a459d08540a9e6c65ae13c13045e52018741d02357b765928c1ac6816999f`. It contains only three trusted release pickles and calibration JSON, totaling 1,410,793 uncompressed bytes. It does not include historical CSVs, raw records, engineered rows, splits, per-record predictions, Random Forest, MLflow storage or virtual environments.

| Artifact | Bytes | Role |
|---|---:|---|
| `models/ebm_optimized.pkl` | 114,349 | Explainable log-return point model |
| `models/ngboost_optimized.pkl` | 645,039 | Primary residual point model |
| `models/ngboost_probabilistic.pkl` | 650,858 | Conditional log-return distribution |
| `models/calibration.json` | 547 | Validation-derived interval multipliers |

The app checks each member against server-trusted release metadata **before** deserialization. A user-uploaded ZIP cannot replace the expected model hashes or add a dataset. Model/data compatibility remains Python 3.13 with the same pinned numerical/model libraries. JSON5 0.17.3 is added for the reused extraction pipeline; no model library was upgraded or model refitted.

## What the terms establish

The [InterpretML source license](https://github.com/interpretml/interpret/blob/develop/LICENSE) is MIT. [NGBoost's source license](https://github.com/stanfordmlgroup/ngboost/blob/master/LICENSE) is Apache 2.0. Installed scikit-learn metadata declares BSD-3-Clause. These software licenses describe the libraries; they are not a DCS dataset license or an automatic grant covering this project's generated weights/calibration. Preserve applicable notices if distributing third-party code.

The official [DCS price dashboard](https://www.statistics.gov.lk/DashBoard/Prices/) reserves rights. Its [microdata policy](https://www.statistics.gov.lk/Publication/Policy/MDD_Policy) concerns licensed census/survey microdata and does not establish a specific grant or prohibition for publishing the learned parameters from these aggregate price tables. No blanket conclusion that model publication is forbidden is made. Conversely, this audit did not obtain dataset-specific permission, an owner declaration licensing these generated artifacts, or an applicable grant independently clearing their public release. Learned parameters, preprocessing statistics and calibration multipliers are data-derived even though the raw historical CSV is absent.

**Publication outcome: not independently cleared; bundle prepared locally, not uploaded.** Removing the CSV solves artifact separation and avoids including historical records in that ZIP. It does not by itself settle all ownership, source-use or public-model publication terms. An operator who has the relevant rights can use the separately gated `model_artifact_use_confirmed` setting and an approved free host; no confirmation is invented by this implementation.

For the final automatic v1.0.0 architecture, the existing full `production_bundle_cloud.zip` is reused after its 23 member hashes are verified. It contains these same three models/calibration and the frozen historical CSV. Its existing `public_data_permission_confirmed` gate must cover the full bundle's dataset/model distribution and public app use together. The separate model-only flag does not authorize this full bundle. The [release configuration](release/v1.0.0.json) and local staging files prepare the publication without asserting that rights or a hosted asset exist. `dataset_mode = "release"` rechecks its gate even when inference is already cached.

## Practical assignment demonstration

Use Streamlit Community Cloud in `dataset_mode = "upload"`. The presenter supplies the original checksum-matching CSV and this model-only ZIP for that session, confirms authority to process those files, and then accesses all eight unchanged dashboard pages. Inputs and their forecast cache remain in session memory; they are not installed into shared server data/model paths, placed in global Streamlit caches or automatically offered to other visitors. No public artifact host or fake public-license confirmation is needed. Upload processing still occurs on the Cloud server; it is not browser-only, and the presenter/operator remains responsible for authorization for that processing.

This is a working **upload-based demonstration**, not a claim of a fully automatic public forecasting deployment. Other sessions start with their own upload form. Session state can disappear when the connection/session ends, and **Clear demonstration session** removes the app-held service/cache. Reupload if needed. The source-based public mode remains disabled until its separate source-use and model-use requirements are actually satisfied.
