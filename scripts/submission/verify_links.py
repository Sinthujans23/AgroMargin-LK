"""Read-only public-link checks; never requests unavailable dataset/app URLs."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import urllib.request

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(Path(__file__).parent))
from content import REFERENCES


def check(url):
    try:
        request=urllib.request.Request(url,headers={'User-Agent':'AgroMargin-LK-Academic-LinkCheck/1.0'})
        with urllib.request.urlopen(request,timeout=35) as response:
            response.read(128)
            return dict(url=url,status=response.status,resolved_url=response.url,verified=True)
    except Exception as error:return dict(url=url,verified=False,error=str(error))


def main():
    import json
    audit=json.loads((ROOT/'reports/submission_audit.json').read_text(encoding='utf-8'))
    urls=[u for _,u in REFERENCES]+['https://github.com/Sinthujans23/AgroMargin-LK',
         'https://github.com/Sinthujans23/AgroMargin-LK/commit/'+audit['source_commit'],
         'https://github.com/Sinthujans23/AgroMargin-LK/tree/feature/cloud-deployment',
         audit['ci_evidence']['url'],
         'https://www.statistics.gov.lk/DashBoard/Prices/Prices_Data.php']
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(check,urls))
    (ROOT/'deliverables/evidence/link_checks.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    print(json.dumps(rows,indent=2))
    if any(not r['verified'] for r in rows):raise SystemExit(1)


if __name__=='__main__':main()
