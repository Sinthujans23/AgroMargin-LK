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

**Publication outcome: a full data/model bundle is now publicly accessible in the v1.0.0 GitHub Release, but applicable rights were not independently cleared in this review.** The separate model-only bundle remains useful for session uploads; removing the CSV from it avoids including historical records in that ZIP. Neither bundle format settles ownership, source-use or public-model publication terms. Do not infer a rights grant from the existing public upload.

For the final automatic v1.0.0 architecture, the public release includes `production_bundle_cloud.zip`, containing these three models/calibration and the frozen historical CSV. The separate CSV is also a release asset. The `public_data_permission_confirmed` gate is intended to cover the full bundle's dataset/model distribution and public app use together; the separate model-only flag does not authorize this full bundle. The public assets exist, but the applicable rights have not been independently verified here. `dataset_mode = "release"` rechecks its gate even when inference is already cached.

## Practical assignment demonstration

Use Streamlit Community Cloud in `dataset_mode = "upload"`. The presenter supplies the original checksum-matching CSV and this model-only ZIP for that session, confirms authority to process those files, and then accesses all eight unchanged dashboard pages. Inputs and their forecast cache remain in session memory; they are not installed into shared server data/model paths, placed in global Streamlit caches or automatically offered to other visitors. No public artifact host or fake public-license confirmation is needed. Upload processing still occurs on the Cloud server; it is not browser-only, and the presenter/operator remains responsible for authorization for that processing.

This section describes the **session upload alternative**. The public application was separately verified at https://agromargin-lk.streamlit.app/ on 5 December 2026. Other sessions in upload mode start with their own upload form. Session state can disappear when the connection/session ends, and **Clear demonstration session** removes the app-held service/cache. Reupload if needed. Permission for the public source-data/model deployment remains an unresolved evidence item.
