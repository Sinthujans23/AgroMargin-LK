# DCS Sri Lanka vegetable retail prices, 2017–2026

**v1.0.0 candidate: technically validated and prepared locally; public redistribution and app-use permission unverified. No dataset license is assigned.**

## Source and collection

Publisher: Department of Census and Statistics (DCS), Sri Lanka. [Official weekly retail-price dashboard](https://www.statistics.gov.lk/DashBoard/Prices/); [structured source endpoint](https://www.statistics.gov.lk/DashBoard/Prices/Prices_Data.php). This is a processed research derivative, not an official DCS release or endorsement.

The official dashboard describes collection from 14 markets/economic centres through January 2023, followed by a revised Colombo District market list from February 2023. This geography and collection-frame change limit interpretation as nationwide farm-gate prices. Collection weights and field validation procedures were not established from the dashboard; no additional collection methodology is assumed.

## Extraction and preparation

The project downloaded the DCS dashboard payload as `Prices_Data.js`. `src/ingestion/extract_dashboard_data.py` parses the `prices`, `pip` and `uvbl` JavaScript arrays with a quote-aware bracket scanner and JSON5, rather than evaluating JavaScript. `src/preprocessing/clean_dcs_data.py` melts wide tables, joins product metadata and unavailable-price reasons by validated keys, normalizes source reporting labels (including the documented `Auge` spelling), parses numeric prices, converts nonfinite/nonpositive values to missing, derives units and adds provenance. Vegetable rows are selected from the two official vegetable categories. Missing prices are retained; no future-price interpolation is used.

Reproduce locally using the source extraction/preprocessing scripts and authorized source inputs. The publication candidate is an exact byte copy of the validated processed vegetable CSV, preserving all original processed columns and missing values. Preparation does not imply permission to redistribute it.

From the repository root, with source access permitted, the reproduction sequence is:

```powershell
.\.venv\Scripts\python.exe src/ingestion/download_dcs_dashboard.py
.\.venv\Scripts\python.exe src/ingestion/extract_dashboard_data.py
.\.venv\Scripts\python.exe src/preprocessing/clean_dcs_data.py
.\.venv\Scripts\python.exe src/features/build_features.py
.\.venv\Scripts\python.exe src/features/split_dataset.py
```

The first command retrieves the publisher's current payload, which can differ from this frozen snapshot. Exact snapshot reproduction requires the authorized original payload or processed file with the checksum below. Run regeneration in a separate workspace: it can overwrite generated data and must not silently rebaseline this release. For the final frozen candidate, use `python src/deployment/prepare_publication.py`; it verifies the existing model/deployment manifests, copies the CSV byte for byte and stages local release assets without regenerating metadata or performing any upload. The optional runtime DCS reconstruction was independently verified on Windows and Linux, with exact payload/CSV hashes and a verified cache; it remains permission-gated.

## Coverage and quality

| Property | Actual snapshot |
|---|---|
| Reporting range | `2017-01-W1` to `2026-09-W4` |
| Reporting slots | 468; four slots per month, not ISO calendar weeks |
| Historical rows | 11,232 |
| Vegetable varieties | 24 |
| Categories | 15 Low Country; 9 Up Country vegetable varieties |
| Available retail prices | 10,983 |
| Missing retail prices | 249 (2.22%) |
| Duplicate product/period keys | 0 |
| Price/unit metadata | Sri Lankan rupees per 1 kg |
| Feature records, separate from publication CSV | 10,373 |
| Chronological feature split | 8,393 train through 2024; 1,130 validation 2025; 850 test 2026 |

There are 245 missing raw prices; four additional nonpositive/invalid prices become missing during cleaning. Recorded unavailable reasons are market unavailability (105), Easter Attack (48), Sinhala Tamil New Year (48), Presidential election (24), and curfew (24). Empty reason fields on available-price rows are expected. Per-vegetable coverage and price summaries are in `reports/vegetable_data_quality.csv`. Prices are nominal; inflation and structural market changes are not removed.

## Column dictionary

| Column | Meaning |
|---|---|
| `Date` | Original DCS reporting label |
| `product_code` | Original product/variety identifier, including unit |
| `raw_price` | Extracted source price value; may be empty or invalid |
| `missing_reason` | Source explanation for unavailability; otherwise empty |
| `commodity` | Source product display name |
| `category` | Low Country Vegetables or Up Country Vegetables |
| `year` | Reporting year |
| `month` | Reporting month, 1–12 |
| `week_of_month` | Official reporting slot, 1–4 |
| `period_index` | `year*48 + (month-1)*4 + week_of_month-1` |
| `reporting_period` | Normalized `YYYY-MM-Wn` label |
| `retail_price_lkr` | Cleaned positive retail price in LKR per kilogram; missing otherwise |
| `price_available` | Whether the cleaned retail price exists |
| `unit` | Source sale unit; this vegetable snapshot uses `1kg` |
| `source_agency` | `DCS Sri Lanka` |
| `source_url` | Official structured source URL |

## Publication candidate and reproducibility

Local file: `data/publication/vegetable_retail_prices_2017_2026.csv` (ignored by Git). Size: **2,238,873 bytes**, UTF-8 CSV with frozen CRLF line endings. SHA-256: `8d4c922a761115bf4defb6fbfc0dc8cd5fa285107cdf2fc8defbf308312821d7`. The adjacent JSON records counts, columns, source hash and the blocked publication status. Recheck/stage with `python src/deployment/prepare_publication.py`. It refuses to overwrite a differing publication copy. The original processed file is never rewritten.

The [v1.0.0 release configuration](release/v1.0.0.json) names a standalone CSV asset and the separate full production ZIP. The ZIP contains the same bytes under the runtime path `data/processed/vegetables_2017_2026.csv`; the standalone publication filename must not replace that internal path. `release_manifest.json` and `SHA256SUMS.txt` in the ignored local staging directory describe the actual upload set. No public release/download is claimed, and no CSV is pushed into Git history. Do not upload the CSV or data-containing archives until applicable rights and any required notices are documented. See [DEPLOYMENT.md](DEPLOYMENT.md) for the exact public release and automatic app steps.

## Intended uses and limitations

Suitable for academic study of historical retail prices, one-period forecasting, model explanation and uncertainty evaluation. Not a live December 2026 feed, a nationwide price guarantee, a farmer profit estimate, or a recommendation to buy/sell produce. Product names/categories retain source distinctions and spelling. Missingness can reflect disruptions rather than random sampling. Supply, weather, farm-gate costs and household-level records are absent. The snapshot ends in September 2026 even though it was prepared for this assignment in December 2026. EBM/NGBoost model selection and calibration reused the 2025 validation set; test evaluation is rolling one-period evaluation with observed past prices.

## Attribution and rights evidence

Suggested attribution: “Source: Department of Census and Statistics, Sri Lanka, Weekly Retail Prices dashboard; processed research derivative prepared by AgroMargin-LK. Reporting coverage January 2017–September 2026.” Include the official dashboard URL and identify any subsequent transformations.

The source dashboard carries an “All Rights Reserved” notice. No explicit open license for these retail-price tables was found in the reviewed official sources. DCS microdata policies concern licensed/public-use microdata and cannot be treated as a license for these aggregate tables. See [DATA_REUSE_EVIDENCE.md](DATA_REUSE_EVIDENCE.md) for the checked URLs, scope and safe next steps. Publication and public display through the app remain blocked pending confirmation covering the processed CSV, hosted historical charts/forecasts and any data-containing/model artifacts. Attribution alone does not resolve permission.
