"""Verify the real archive in an isolated clean checkout, without public permission claims."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from src.deployment.bootstrap import install_archive
from src.deployment.artifacts import inventory
from src.deployment.diagnose import diagnose
from src.mlops.common import sha256, timestamp, write_json


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,default=ROOT/'artifacts/production_bundle_cloud.zip')
    args=parser.parse_args()
    diagnosis=diagnose(args.archive)
    protected=list((ROOT/'models').glob('*'))+list((ROOT/'results/final_evaluation').glob('*'))
    before={p:sha256(p) for p in protected if p.is_file()}
    parent=(ROOT/'reports/delivery_smoke').resolve();parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='checkout_',dir=parent) as directory:
        target=Path(directory).resolve()
        if not target.is_relative_to(parent):raise ValueError('Smoke checkout escapes intended workspace')
        tracked=subprocess.check_output(['git','ls-files'],cwd=ROOT,text=True).splitlines()
        # Copy source/current fixes, never copy the ignored core artifacts first.
        for relative in tracked:
            source=ROOT/relative
            if not source.is_file() or relative.startswith(('data/','models/')):continue
            path=target/relative;path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,path)
        shutil.copytree(ROOT/'src/deployment',target/'src/deployment',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
        missing=[r['path'] for r in inventory(target) if r['required'] and r['status']=='missing']
        if len(missing)!=5:raise ValueError('Expected five missing core files in clean checkout')
        subprocess.run([sys.executable,'src/deployment/smoke_app.py','--expect-missing'],cwd=target,check=True)
        # Private local archive installation is authorized local testing, not a
        # public permission flag or a network/publication claim.
        install_archive(args.archive.read_bytes(),diagnosis['archive']['sha256'],target)
        subprocess.run([sys.executable,'src/deployment/validate.py','--smoke'],cwd=target,check=True)
        subprocess.run([sys.executable,'src/deployment/smoke_app.py'],cwd=target,check=True)
        result=dict(checked_at=timestamp(),status='passed',clean_checkout_missing=missing,
                    archive=diagnosis['archive'],all_eight_pages=True,private_local_install_only=True,
                    public_permission_asserted=False,cloud_instance_verified=False)
    if any(sha256(p)!=digest for p,digest in before.items()):raise RuntimeError('Original release files changed')
    write_json(parent/'result.json',result);print(json.dumps(result,indent=2))


if __name__=='__main__':main()
