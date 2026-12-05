"""Diagnose a source checkout and validate an existing archive without loading models."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from src.deployment.artifacts import load_manifest, inventory, compatibility
from src.mlops.common import sha256, timestamp, write_json


def diagnose(archive,root=ROOT):
    root=Path(root);archive=Path(archive)
    manifest=load_manifest(root)
    tracked=set(subprocess.check_output(['git','ls-files'],cwd=root,text=True).splitlines())
    missing=[e for e in manifest['files'] if e['required'] and e['path'] not in tracked]
    sidecar=json.loads(archive.with_suffix('.json').read_text(encoding='utf-8'))
    digest=sha256(archive)
    if digest!=sidecar['sha256'] or archive.stat().st_size!=sidecar['size_bytes']:
        raise ValueError('Existing archive does not match its checksum/size sidecar')
    entries={e['path']:e for e in manifest['files']}
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise ValueError('Archive CRC failure')
        names=z.namelist()
        if len(names)!=len(set(names)) or any(n not in entries for n in names):raise ValueError('Unexpected archive contents')
        if not {e['path'] for e in entries.values() if e['required']}.issubset(names):raise ValueError('Incomplete archive')
        for n in names:
            raw=z.read(n);expected=entries[n]
            if len(raw)!=expected['size_bytes'] or hashlib.sha256(raw).hexdigest()!=expected['sha256']:
                raise ValueError('Manifest mismatch: '+n)
    return dict(checked_at=timestamp(),cause='Clean Git checkout excludes the five inference files; permission-gated delivery is not configured.',
                inferred_missing_from_clean_checkout=missing,live_cloud_inventory='Not remotely inspected; Streamlit URL not supplied',
                local_inventory=inventory(root),compatibility=compatibility(root),
                archive=dict(filename=archive.name,size_bytes=archive.stat().st_size,sha256=digest,members=len(names),
                             sidecar_verified=True,all_member_checksums_verified=True),
                permission='Unverified; no flag changed and no artifact uploaded',
                exact_secret_names=['deployment.public_data_permission_confirmed','deployment.artifact_url',
                                    'deployment.artifact_sha256','deployment.artifact_token (optional)'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,default=ROOT/'artifacts/production_bundle_cloud.zip')
    args=parser.parse_args();report=diagnose(args.archive)
    report['other_local_archives']=[]
    for other in sorted((ROOT/'artifacts').glob('*.zip')):
        if other.resolve()==args.archive.resolve():continue
        try:
            diagnose(other)
            outcome='compatible with the current deployment manifest'
        except Exception as error:
            outcome=str(error)
        report['other_local_archives'].append(dict(filename=other.name,outcome=outcome))
    write_json(ROOT/'reports/deployment_diagnosis.json',report)
    print(json.dumps({k:v for k,v in report.items() if k not in ['local_inventory','compatibility']},indent=2))
