"""Create the requested viva preparation Markdown from the actual implementation."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'deliverables'

QA=[
('Project and dataset',[
('What does your project do?','It predicts one reporting period ahead vegetable retail prices from a historical DCS snapshot, shows uncertainty and explanations, and verifies the local ML lifecycle. It is a forecasting research application, not a farmer-profit calculator.'),
('Why is the project relevant to Sri Lanka?','Vegetable-price variability affects consumer budgets and market planning. The source is Sri Lankan official retail-price data, but its described market collection frame is Colombo-area rather than nationwide.'),
('What are the exact dataset counts?','There are 11,232 historical rows for 24 varieties, with 10,983 available prices and 249 missing cleaned prices. Coverage is 2017-01-W1 through 2026-09-W4. Features yield 10,373 usable rows.'),
('How was the data collected and extracted?','DCS collected the prices. The project downloaded its structured Prices_Data.php payload, saved Prices_Data.js, and parsed prices, pip and uvbl arrays using a quote-aware bracket scanner and JSON5. Cleaning melts the wide tables and performs validated joins; it did not infer prices from chart pixels.'),
('Why not call the data nationally representative?','The official dashboard names specific Colombo-area markets and changes the market list from February 2023. I cannot infer district coverage, sampling weights or national representativeness from that information.'),
('Can you legally publish the cleaned CSV?','The CSV is publicly downloadable from the v1.0.0 GitHub Release (https://github.com/Sinthujans23/AgroMargin-LK/releases/download/v1.0.0/vegetable_retail_prices_2017_2026.csv), but applicable redistribution permission has not been verified. Public accessibility and attribution alone are insufficient evidence; the microdata policy has a different scope from these aggregate tables.')]),
('EDA and preprocessing',[
('What did EDA contribute?','It described price levels, volatility, missingness, correlations and monthly patterns. It motivated temporal/product features and a strong persistence baseline. Full-snapshot EDA is descriptive; it is not a claim that test labels were used for fitting.'),
('Why keep missing prices?','They are part of source quality and can reflect real disruptions. Historical rows retain missingness; the model table drops rows without valid targets and required history. Targets are never imputed.'),
('Are missingness reasons important?','Yes. Source reasons include market unavailability, the Easter Attack, New Year, election and curfew. Missingness may be associated with disruptions, so a missing-at-random assumption would be doubtful.'),
('What does one week mean here?','The source has four reporting slots per month. It is not an ISO-week calendar: the period index advances through 48 slots per year, and the annual seasonal lag is 48, not 52.'),
('How are remaining missing feature values handled?','NGBoost/regression preprocessing uses a training-fitted numeric median imputer with missing indicators and categorical most-frequent imputation followed by one-hot encoding. Linear Regression additionally scales numeric inputs. EBM uses its native categorical/numeric handling.')]),
('Features and leakage',[
('What are the 24 features?','Two product/context features, five calendar/trend features, eight price lags, six rolling history summaries and three historical price-change/momentum features. The report lists the exact names.'),
('Why reindex before shifting?','Without a complete product timeline, shift(1) could mean the previous observed row rather than the previous reporting slot. Reindexing keeps gaps meaningful and preserves the intended lag definitions.'),
('Why shift before rolling?','Rolling statistics must exclude the current target price. The implementation uses history = price.shift(1), then computes the rolling summaries.'),
('How do you demonstrate no future-data leakage?','Chronological splits prevent partition overlap, preprocessing fits on training data, and features use prior observations. A test changes prices at/after a forecast period and checks that its features do not change. Another test compares training and inference features. These checks support the implemented information set, not an absolute claim about every informal research decision.'),
('Why can earlier test prices appear in later test features?','This is rolling one-period evaluation with observed history. At each later forecast time, an earlier actual price is available. That does not leak future information. It would be invalid only if I claimed a recursive forecast of the entire test year made before any test prices were observed.'),
('Why not randomly split the rows?','A random split can train on later periods and evaluate earlier periods, overstating prospective performance and mixing highly related temporal/product observations. Training ends in 2024, validation is 2025 and test is 2026.'),
('Is the current protocol the strongest possible validation design?','No. One validation year can make choices sensitive to that particular period. Rolling-origin validation and a later untouched prospective period would provide stronger evidence.')]),
('Baselines and target strategies',[
('What is the Naive baseline?','It predicts the last observed price, lag_1. Its test MAE is 31.9435 LKR/kg. It is a strong short-horizon baseline because nearby prices often resemble each other.'),
('What is Seasonal Naive?','It predicts lag_48, falling back to lag_1 when unavailable. Its test MAE is 135.0535 and R² is negative. A year-old price alone is inadequate for this snapshot.'),
('Explain direct, residual and log-return targets.','Direct learns the price itself. Residual learns price minus the previous price and restores by addition. Log return learns log(current/previous) and restores by multiplying the previous price by exp(prediction). All are actually compared in the optimization scripts.'),
('What is alpha?','It is a validation-selected point-model blend: alpha × restored model price + (1−alpha) × lag_1. Selected alpha is 0.50 for EBM and 0.75 for point NGBoost. Alpha zero is persistence only, making the trade-off explicit.'),
('Does the primary point forecast equal the probabilistic median?','No. The primary point model uses a residual target and persistence blending. The separate probability model uses a log-return distribution. Its interval belongs to that separate distribution, not to an assumed distribution around the primary point estimate.')]),
('EBM and explainability',[
('What is an EBM in simple terms?','It combines learned nonlinear feature effects into an additive prediction. This allows inspection of the functions and local term contributions, rather than relying only on a separate black-box explanation method.'),
('Does your selected EBM include interactions?','The search includes configurations with interactions, but the selected optimized bundle has interactions = 0. The report separates generic EBM capabilities from the actual released configuration.'),
('What are its selected settings?','Log-return target, alpha 0.50, learning rate 0.03, max_rounds 1,000, min_samples_leaf 5 and no interactions. The configuration and validation metrics are saved in ebm_best_config.json.'),
('How did you integrate SHAP?','The updated Explainable AI page has a separate on-demand SHAP tab for the primary NGBoost point forecast. The update must be deployed before presenting it in the hosted app. A model-agnostic permutation explainer calls the same predict_ngboost inference function used by the app, so output is the deployed hybrid price in LKR/kg. Its reference rows are built from prior-only features in the training era through 2024. The local base value plus SHAP contributions is checked against the prediction. EBM-native explanations remain a separate method.'),
('What does a positive SHAP value mean here?','It means that, relative to the selected historical reference baseline and the explainer’s feature-masking setup, that feature pushes this NGBoost forecast upward in LKR/kg. A negative value pushes it downward. It is not a causal effect.'),
('Why might correlated lag features share SHAP attribution?','Lag and rolling inputs are related. Masking one while holding the others fixed can create unusual feature combinations, and attribution may be shared among correlated predictors. I interpret the results as model behavior under this background/masking setup, not independent effects.'),
('Do these explanations show what causes a price change?','No. Feature effects and importance are associations learned from this dataset. Correlation, omitted variables and the proportional allocation limit causal interpretation.'),
('Can the EBM explanation explain the NGBoost forecast?','It explains the parallel EBM estimate. It does not automatically explain the different primary NGBoost point forecast. NGBoost has separate validation permutation sensitivity, which is also not causal.'),
('Why is lag_1 permutation importance so large for NGBoost?','The saved analysis measures the hybrid point system, including its persistence anchor. Permuting lag_1 disrupts both model-related information and the anchor. Its 256.13 LKR MAE increase is not evidence that an isolated learned feature term has that causal effect.')]),
('NGBoost and optimization',[
('What does NGBoost predict?','It predicts parameters of a conditional probability distribution. The selected probability model predicts a Normal location and scale for log returns; these transform into positive price distributions.'),
('What is a natural gradient?','It rescales an ordinary parameter gradient according to local distribution geometry. This accounts for the fact that equal coordinate changes in different distribution parameters need not imply equal changes in the predicted distribution. NGBoost enables this through natural_gradient=True.'),
('Why use both EBM and NGBoost?','EBM provides native explanatory structure and competitive point accuracy. NGBoost provides a distributional modelling framework. The actual primary point role is selected empirically; interpretability and uncertainty are distinct design objectives.'),
('How many optimization experiments were run?','There are 12 EBM fits and 9 NGBoost fits in the optimized grids. Each fitted point candidate is checked at 5 blend weights, producing 60 EBM and 45 NGBoost result rows. These are not 105 separate model fits.'),
('How was the probability bundle selected?','By the lowest validation price-scale NLL, independently of the point-model MAE selection. The log-return density is adjusted by a Jacobian term when comparing price-scale likelihoods.'),
('Why is the log-return Jacobian needed?','A density changes under transformation. For r = log(y/lag), dr/dy = 1/y. Thus log price density is log return density minus log(y). Omitting it would make likelihood comparisons across target spaces inconsistent.')]),
('Metrics and results',[
('What is the main result?','Optimized NGBoost test MAE is 29.6130 LKR/kg, RMSE 59.5442, R² 0.9166 and MAPE 5.5816%. Optimized EBM MAE is 30.0255. These are the saved frozen test results.'),
('How is the 7.30% improvement calculated?','100 × (31.9434823529 − 29.6130330150) / 31.9434823529 = 7.295539%, rounded to 7.30%. It is an observed relative MAE reduction, not a confidence level.'),
('Does optimized NGBoost win every metric?','No. Original NGBoost has lower RMSE 55.8031 and higher R² 0.9268. The optimized point model wins the selected MAE criterion. This distinction prevents an exaggerated best-model claim.'),
('Why use MAE as the point selection criterion?','It is interpretable in LKR/kg and less dominated by large errors than squared-error metrics. The conditional median minimizes expected absolute error. RMSE still matters, so it is reported rather than hidden.'),
('How do MAPE and WAPE differ?','MAPE averages individual relative errors and can emphasize low-price rows. WAPE divides total absolute error by total absolute actual value. They answer different weighted questions and should not be treated as interchangeable.'),
('Is a negative R² impossible?','No. It means squared error exceeds the evaluation mean-response reference. Seasonal Naive has R² −0.0365 here. R² is not a classification accuracy percentage.'),
('Is the MAE improvement statistically significant?','No significance analysis or paired dependence-aware confidence interval is reported. The observed 7.30% difference alone does not establish statistical significance, causal benefit or guaranteed future improvement.')]),
('Distributions, intervals and calibration',[
('Why can a Normal log-return model produce positive prices?','Transforming r to y = lag × exp(r) yields positive prices when lag is positive. Its median is lag × exp(mu), while its mean additionally includes exp(sigma²/2); mean and median are generally different.'),
('What does a 90% prediction interval mean?','It is a model procedure targeting about 90% coverage of future outcomes under appropriate conditions. It is not a 90% guarantee for a particular case and is different from a confidence interval for a mean or parameter.'),
('How exactly is calibration done?','Compute absolute standardized log-return residuals on 1,130 validation rows. For coverage c, select rank min(n, ceil((n+1)c)) from the sorted scores. The selected multiplier replaces the Normal quantile in exp(mu ± q×sigma). Saved multipliers are 1.2963, 1.7437 and 2.3089.'),
('Is this independent split-conformal calibration?','No. The same 2025 validation period supports model selection and calibration, and observations are temporally dependent. The configuration explicitly records independent_calibration=False. A conformal-style rank does not by itself establish independent or IID finite-sample guarantees.'),
('Did calibration improve uncertainty?','Not uniformly. At nominal 90%, test coverage rises from 94.24% to 94.47%, mean width from 157.61 to 167.20 LKR, and interval score worsens from 201.09 to 204.28. The test intervals already overcover; more coverage also means conservatism.'),
('What is interval score?','For miscoverage alpha and bounds L,U, it combines width U−L with penalties 2/alpha×(L−y) below L and 2/alpha×(y−U) above U. Lower is better; simply widening every interval is penalized.'),
('What are NLL and Brier score?','NLL scores the predictive density at actual outcomes; the saved uncalibrated price-scale NLL is 4.9433. Brier score is mean squared error of predicted increase probabilities against the increase indicator; it is 0.2340 here. Neither alone proves full probabilistic calibration.'),
('Are price-increase probabilities calibrated?','No. The app uses the uncalibrated distribution’s probability of a positive log return. The empirical multiplier calibration adjusts interval bounds, not that probability.'),
('Are Low/Moderate/High risk labels learned classes?','No. They are heuristic uncertainty-width labels: relative interval width below 20%, between 20% and 40%, or at least 40%. They are not trained risk classifications or business-loss estimates.')]),
('MLOps, versioning and drift',[
('What is MLflow doing in this project?','It retrospectively imports existing metrics/configurations into a local SQLite experiment. Nine current-import evaluation runs cover eight point models and one probabilistic model. They are not fresh training runs created during submission preparation.'),
('Why can the UI show 12 runs when you report 9?','Three additional runs package/register trusted model wrappers. They are labelled artifact_packaging and kept separate from the nine retrospective evaluation runs.'),
('How do you avoid duplicate imports?','The importer fingerprints result/config/model contents and reuses finished runs with the same model name and fingerprint. Changed evidence can produce a new import. This local importer is designed for sequential use rather than concurrent multi-writer ingestion.'),
('What does the release manifest verify?','It records version 1.0.0, source identity, Python/dependency versions, provenance, roles, actual sizes and SHA-256 values for 13 artifacts. Verification detects missing or modified bytes, including same-size tampering.'),
('Does a matching checksum prove that a pickle is safe?','No. It proves equality to the trusted reference bytes, not that arbitrary serialized code is harmless. Only locally trusted artifacts should be deserialized. Checksums also do not grant dataset redistribution rights.'),
('What is PSI and what are its thresholds?','PSI sums (recent_share−reference_share)×log(recent_share/reference_share) across reference-based bins. The heuristic labels are stable below 0.10, moderate from 0.10 to below 0.25, and significant at least 0.25. Missing/invalid values receive their own bin.'),
('What drift was observed?','Across 24 actual input features, 17 are significant, 4 moderate and 3 stable under the heuristic. Training through 2024 is compared with held-out 2026. Trend movement and seasonal composition can shift as expected; these are not proven causes for every feature.'),
('Does significant drift mean the model is failing?','No. Distribution change can be expected or harmless, and a model can also degrade without large marginal PSI. Inspect missingness, feature relationships, labelled errors/coverage and business effects together. No automatic retraining is triggered by drift alone.'),
('Why interpret KS p-values cautiously?','Repeated vegetable panels and temporal dependence violate simple IID assumptions, and multiple features are tested. KS statistics/p-values are descriptive here; the project does not claim adjusted hypothesis-test significance or causal degradation.')]),
('Testing, CI, deployment and limits',[
('What testing evidence is real?','The recorded 98-test local run and hosted CI evidence predate the SHAP source update. The updated branch CI must complete before claiming the new explanation code has passed validation; trusted-artifact integration still requires its separately authorized runner.'),
('Did all GitHub jobs pass?','Two hosted jobs passed: independent tests and Ubuntu production installation/clean-clone startup. The trusted-artifact integration job was skipped because it requires an authorized runner/store. A skipped job is not counted as a passed integration test.'),
('What exactly was verified on Linux?','A clean production dependency installation under Kali WSL/Python 3.13.7 passed dependency checks, inference for all 24 varieties and all 8 dashboard pages. This is actual Linux execution, but not proof of Community Cloud deployment or its resource limits.'),
('Is CI the same as CD?','No. CI validates source/tests automatically. CD would deliver/deploy releases automatically. This project has CI and deployment preparation; public continuous deployment is not implemented or claimed.'),
('Does the dashboard need an MLflow server?','No. Production uses a sanitized, verified JSON experiment summary. MLflow, the SQLite database and training artifacts are not required in the production runtime or small dashboard bundle.'),
('What is the verified public app URL?','It is https://agromargin-lk.streamlit.app/. I checked it in a fresh browser on 5 December 2026: it returned HTTP 200 and all eight dashboard pages loaded. The forecast shows the 2026-09-W4 snapshot predicting 2026-10-W1. The v1.0.0 release has a public processed-CSV download link; that availability does not establish DCS reuse permission.'),
('What is the honest next step?','Resolve dataset-specific permission and authorized hosting, then verify the real deployed instance. For modelling, use rolling-origin validation, a separate calibration period, product-level error/coverage analysis and a later prospective test window.'),
('What must you check before handing this in?','Enter your real identity details, review your institution’s authorship/AI-assistance policy and declaration, compare the official rubric with the supplied checklist, rehearse within five minutes, and retain pending status for public URLs. Do not claim work or permission that is not evidenced.')]),
]


def main():
    lines=['# AgroMargin-LK viva preparation','',
           'Use these answers as preparation, not a substitute for understanding the code. All figures refer to the frozen historical snapshot. Assessment_Guidelines.pdf was reviewed; no separate points rubric was supplied. Student identity was not provided.','']
    count=0
    for group,items in QA:
        lines.extend(['## '+group,''])
        for question,answer in items:
            count+=1;lines.extend([f'### {count}. {question}','',answer,''])
    lines.extend(['## Five-minute presentation rehearsal','',
        'The editable deck has nine slides, a 270-second planned budget and concise speaker scripts. Read only the script portion of notes; source/timing notes are not spoken. Rehearse aloud and shorten explanations if needed. A word-count estimate is not a measured human presentation duration.','',
        '## Quick local demonstration','',
        '```powershell',r'.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py',r'.\.venv\Scripts\python.exe src/deployment/validate.py --smoke',r'.\.venv\Scripts\python.exe -m pytest -q','```','',
        'Open https://agromargin-lk.streamlit.app/ and demonstrate Price Forecasting, Explainable AI, Model Performance and Data & MLOps. State clearly that October 2026 is the next slot after the September snapshot, not a live December forecast.','',
        '## Primary references','',
        '- [DCS weekly retail-price source](https://www.statistics.gov.lk/DashBoard/Prices/)','- [InterpretML paper](https://arxiv.org/abs/1909.09223)','- [NGBoost paper](https://proceedings.mlr.press/v119/duan20a.html)','- See DATASET_CARD.md, DATA_REUSE_EVIDENCE.md, DEPLOYMENT.md and the report for project-specific evidence.',''])
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'VIVA_PREPARATION.md').write_text('\n'.join(lines),encoding='utf-8')
    print(f'Wrote {count} implementation-specific viva questions and answers.')


if __name__=='__main__':main()
