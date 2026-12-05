"""Build a source-only local ZIP and truthful links/checklist. No upload or Git push."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'deliverables'
sys.path.insert(0,str(Path(__file__).parent))
from content import SLIDES


def source_paths():
    tracked=subprocess.check_output(['git','ls-files'],cwd=ROOT,text=True).splitlines()
    allowed=[]
    metric_names={'final_model_comparison.csv','probabilistic_evaluation.csv','distribution_metrics.json',
                  'monthly_metrics.csv','vegetable_wise_metrics.csv','model_comparison.csv',
                  'baseline_validation.csv','ebm_validation.csv','ngboost_validation.csv','calibration_validation.csv',
                  'ebm_optimization.csv','ngboost_optimization.csv','ebm_global_importance.csv','ngboost_permutation_importance.csv','price_volatility.csv'}
    for name in tracked:
        path=ROOT/name
        if not path.is_file():continue
        if name.startswith(('src/','tests/','.github/')) or name in {'.streamlit/config.toml','.gitignore','.gitattributes','pytest.ini'}:
            allowed.append(name)
        elif '/' not in name and (name.endswith('.md') or (name.startswith('requirements') and name.endswith('.txt'))):allowed.append(name)
        elif name.startswith('artifacts/') and path.suffix=='.json':allowed.append(name)
        elif name=='reports/vegetable_data_quality.csv':allowed.append(name)
        elif name.startswith('results/') and (path.name in metric_names or path.name.endswith('_config.json')):allowed.append(name)
    allowed.extend(p.relative_to(ROOT).as_posix() for p in (ROOT/'scripts/submission').glob('*.py'))
    allowed.append('requirements-submission.txt')
    return sorted(set(allowed))


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(ROOT/'DATASET_CARD.md',OUT/'DATASET_CARD.md')
    shutil.copyfile(ROOT/'DATA_REUSE_EVIDENCE.md',OUT/'DATA_REUSE_EVIDENCE.md')
    shutil.copyfile(ROOT/'DEPLOYMENT.md',OUT/'DEPLOYMENT.md')
    audit=json.loads((ROOT/'reports/submission_audit.json').read_text())
    links=f'''AgroMargin-LK — submission links
Prepared: 5 December 2026

Repository: https://github.com/Sinthujans23/AgroMargin-LK
Audited base commit: https://github.com/Sinthujans23/AgroMargin-LK/commit/{audit['source_commit']}
Feature branch: https://github.com/Sinthujans23/AgroMargin-LK/tree/feature/cloud-deployment
Recorded hosted CI run: {audit['ci_evidence']['url']}
CI scope: independent tests and Ubuntu clean-clone startup passed; trusted-artifact integration was skipped.
Official DCS source: https://www.statistics.gov.lk/DashBoard/Prices/
Structured official endpoint: https://www.statistics.gov.lk/DashBoard/Prices/Prices_Data.php

Public deployment URL: {audit['public_deployment_url']} — verified HTTP 200 and all eight page headings in a fresh browser on 5 December 2026.
Public processed dataset URL: https://github.com/Sinthujans23/AgroMargin-LK/releases/download/v1.0.0/vegetable_retail_prices_2017_2026.csv (HTTP 206 byte-range probe; 2,238,873 bytes; SHA-256 8d4c922a761115bf4defb6fbfc0dc8cd5fa285107cdf2fc8defbf308312821d7). Public availability confirmed; reuse permission remains unverified.
Local dataset candidate: data/publication/vegetable_retail_prices_2017_2026.csv (outside this source ZIP).
Local dashboard: http://localhost:8501 (only when running; not a public deployment).
Local MLflow: http://127.0.0.1:5000 (only when running; not a public service).

Snapshot ends: 2026-09-W4. Next-snapshot forecast: 2026-10-W1. Not live December 2026 pricing.

Editable report: AgroMargin-LK_Report.docx
Report PDF: AgroMargin-LK_Report.pdf
Editable presentation: AgroMargin-LK_Presentation.pptx
Presentation PDF: AgroMargin-LK_Presentation.pdf
Source archive: AgroMargin-LK_Source.zip
Supporting evidence: evidence/, screenshots/ and figures/ in this local deliverables directory.

The source ZIP reflects the local submission working tree based on commit {audit['source_commit']}; current submission files are not committed or published.
It omits model binaries, datasets, local databases, secrets and caches. Full inference/integration needs authorized artifacts.
Report charts and screenshots contain source-derived information and are local academic artifacts, not public publication.
Student name/registration were not supplied. Assessment_Guidelines.pdf was reviewed; it contains no separate points rubric. See the checklist before submission.
'''
    (OUT/'SUBMISSION_LINKS.txt').write_text(links,encoding='utf-8')
    paths=source_paths()
    for p in paths:
        if p.startswith(('data/','models/','.venv','mlartifacts/','mlruns/','deliverables/')) or p.endswith(('.pkl','.db','.pyc')) or 'secrets' in p.lower():
            raise ValueError('Restricted or unnecessary source ZIP path: '+p)
    provenance=dict(base_commit=audit['source_commit'],snapshot='reviewed local working tree; no automatic publication',
                    files={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths},
                    excluded='datasets, model binaries, virtual environments, caches, secrets, local tracking stores, per-record predictions')
    archive=OUT/'AgroMargin-LK_Source.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in paths:z.write(ROOT/p,p)
        z.writestr('SOURCE_SNAPSHOT.json',json.dumps(provenance,indent=2))
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise ValueError('ZIP CRC failed')
        for p,checksum in provenance['files'].items():
            if hashlib.sha256(z.read(p)).hexdigest()!=checksum:raise ValueError('ZIP member checksum failed')
    print(f'Source ZIP: {archive.stat().st_size:,} bytes; {len(paths)} source/metadata files; CRC and SHA-256 verified.')


if __name__=='__main__':main()
