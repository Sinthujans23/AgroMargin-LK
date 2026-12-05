"""Investigate official-source reconstruction in isolation; never enables public delivery."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from src.mlops.common import sha256, timestamp, write_json

URL='https://www.statistics.gov.lk/DashBoard/Prices/Prices_Data.php'


def main():
    parent=(ROOT/'data/raw/dcs').resolve();parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='startup_probe_',dir=parent) as directory:
        work=Path(directory).resolve()
        if not work.is_relative_to(parent):raise ValueError('Probe workspace escapes intended target')
        request=urllib.request.Request(URL,headers={'User-Agent':'AgroMargin-LK-SourceAudit/1','Referer':'https://www.statistics.gov.lk/DashBoard/Prices/'})
        with urllib.request.urlopen(request,timeout=60) as response:
            raw=response.read(16*1024*1024+1);http_status=response.status
        if len(raw)>16*1024*1024:raise ValueError('Official payload exceeds probe limit')
        payload=work/'data/raw/dcs/dashboard/Prices_Data.js';payload.parent.mkdir(parents=True);payload.write_bytes(raw)
        for relative in ['src/ingestion/extract_dashboard_data.py','src/preprocessing/clean_dcs_data.py']:
            target=work/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/relative,target)
            completed=subprocess.run([sys.executable,str(target)],cwd=work,capture_output=True,text=True,encoding='utf-8',errors='replace')
            if completed.returncode:raise RuntimeError('Isolated official-source processing failed: '+relative)
        import pandas as pd
        generated=work/'data/processed/vegetables_2017_2026.csv';frame=pd.read_csv(generated)
        expected=json.loads((ROOT/'artifacts/deployment_manifest.json').read_text())
        expected=next(e for e in expected['files'] if e['path']=='data/processed/vegetables_2017_2026.csv')
        frozen_source=ROOT/'data/raw/dcs/dashboard/Prices_Data.js'
        report=dict(checked_at=timestamp(),source_url=URL,http_status=http_status,payload_bytes=len(raw),payload_sha256=sha256(payload),
                    frozen_source_matches=frozen_source.exists() and sha256(frozen_source)==sha256(payload),
                    generated_csv_bytes=generated.stat().st_size,generated_csv_sha256=sha256(generated),
                    expected_csv_sha256=expected['sha256'],exact_snapshot_matches=sha256(generated)==expected['sha256'],
                    rows=len(frame),vegetables=int(frame.product_code.nunique()),date_range=[frame.reporting_period.min(),frame.reporting_period.max()],
                    environment=sys.platform,public_reuse_permission='Not established by this technical check; public display still needs applicable permission',
                    startup_decision='Not enabled. Live endpoint changes, schema, dependencies and platform CSV line endings can break the frozen checksum; model bundles are still required.',
                    isolation='Only temporary extraction/preprocessing outputs were written; source release data/models/evaluations were not overwritten.')
        write_json(ROOT/'reports/dcs_startup_probe.json',report);print(json.dumps(report,indent=2))


if __name__=='__main__':main()
