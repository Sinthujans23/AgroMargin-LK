# DCS data reuse evidence

Reviewed on **2 December 2026 (Asia/Colombo)**. Outcome: **retail-price dataset redistribution permission not verified**. This records source evidence and its scope; it does not assign a license or make a legal determination.

| Official source | Observed evidence | Scope and conclusion |
|---|---|---|
| [Weekly Retail Prices dashboard](https://www.statistics.gov.lk/DashBoard/Prices/) | Copyright notice reserves rights to DCS; no explicit open license for the price tables was visible on the reviewed page | Public access is verified; public redistribution permission is not |
| [Prices_Data.php](https://www.statistics.gov.lk/DashBoard/Prices/Prices_Data.php) | Structured endpoint used by project extraction | Technical accessibility does not supply reuse terms |
| [Microdata Dissemination Policy, Ver.2-2026/03](https://www.statistics.gov.lk/Publication/Policy/MDD_Policy) | Section 5 describes coverage of licensed census/survey microdata; section 8 describes access/approval procedures | This policy does not establish an open license for published aggregate retail-price tables |
| [Earlier microdata dissemination policy](https://www.statistics.gov.lk/Datadessimination/DataDissaPolicy_2007Oct26) | Appendix B requires written DCS agreement for redistribution of public-use files | Applies to microdata public-use files; it is corroborating caution, not proof that the same provision governs these price tables |

No reviewed official evidence grants permission to redistribute this project's cleaned CSV. No blanket conclusion that research use is forbidden is drawn from the microdata documents. A broader government policy or a third-party site's license cannot be substituted for a verified grant covering this specific dataset.

A fresh technical source check on 2 December 2026 successfully reconstructed the exact historical CSV from the official structured endpoint in isolated Windows and Linux workspaces. This establishes reproducibility of the current payload, not permission for public Cloud processing/display. Optional direct-source startup is implemented with a separate `official_source_use_confirmed` gate checked before even cached data can be used. It does not resolve the applicable reuse terms and has not been enabled to evade the permission gate. Neither a public release asset nor private hosting has been treated as a grant of rights.

The dataset card records the source collection context and the actual processed schema/counts. The publication CSV and production archive remain local and ignored by Git. Existing aggregate evaluation resources are retained; no new dataset rows, model binaries, per-record predictions, raw source payloads or local databases are pushed by this deployment change.

The deployment alternative publishes the implementation and checksum metadata without uploading model/data binaries. Its session-upload demonstration requires users to confirm authority to upload and process the exact frozen inputs; this is server-side processing, not a browser-only tool or a grant of rights. Uploaded history/models/forecasts stay out of shared caches and disk paths. Use this mode only in an authorized setting. A private transfer or rebuilding data from the endpoint does not itself grant permission to republish it. See [MODEL_ARTIFACTS.md](MODEL_ARTIFACTS.md) for the separate unresolved model-publication question.

Before enabling a public data-backed app, obtain written permission or locate an explicit applicable license covering: the processed historical CSV, public historical-price display, forecast outputs, redistribution of data-containing resources, and delivery/use of trained models as applicable. Retain the evidence and its conditions. Contact DCS using the contact route on its official website; this task has not sent any message to DCS. The app's artifact-download permission setting must remain false until that review is complete.
