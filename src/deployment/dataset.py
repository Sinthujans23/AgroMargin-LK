"""Frozen-history validation and permission-gated, cached DCS reconstruction."""
import hashlib
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request

from src.deployment.artifacts import ROOT, load_manifest
from src.deployment.bootstrap import HTTPSArtifactRedirect

DATASET_PATH = 'data/processed/vegetables_2017_2026.csv'
DCS_ENDPOINT = 'https://www.statistics.gov.lk/DashBoard/Prices/Prices_Data.php'
PAYLOAD_SHA256 = '3e9b2b4f24a7df96d76d48d5681a86e236761317c75dfc3183471de75ca5f4bd'
MAX_DATASET_BYTES = 4 * 1024 * 1024
_CACHE_LOCK = threading.Lock()


def expected_history(root=ROOT):
    return next(e for e in load_manifest(root)['files'] if e['path'] == DATASET_PATH)


def validate_history_bytes(content, root=ROOT):
    expected = expected_history(root)
    if (not isinstance(content, bytes) or len(content) > MAX_DATASET_BYTES or
            len(content) != expected['size_bytes'] or hashlib.sha256(content).hexdigest() != expected['sha256']):
        raise ValueError('Historical CSV does not match the trusted frozen snapshot. Upload the original '
                         'vegetables_2017_2026.csv; do not resave it in Excel or substitute live/newer data.')
    import pandas as pd
    frame = pd.read_csv(io.BytesIO(content))
    required = {'product_code', 'period_index', 'reporting_period', 'retail_price_lkr', 'commodity',
                'category', 'year', 'month', 'week_of_month', 'unit'}
    if not required.issubset(frame.columns) or frame.duplicated(['product_code', 'period_index']).any():
        raise ValueError('Frozen historical data schema/keys are invalid')
    return frame


def fetch_pinned_payload():
    """Low-level fetch for approved use or explicitly requested local technical evaluation."""
    request = urllib.request.Request(DCS_ENDPOINT, headers={
        'User-Agent': 'AgroMargin-LK-FrozenSnapshot/1', 'Referer': 'https://www.statistics.gov.lk/DashBoard/Prices/'})
    with urllib.request.build_opener(HTTPSArtifactRedirect()).open(request, timeout=60) as response:
        content = response.read(16 * 1024 * 1024 + 1)
    if len(content) > 16 * 1024 * 1024 or hashlib.sha256(content).hexdigest() != PAYLOAD_SHA256:
        raise ValueError('The official DCS payload changed or failed integrity verification. '
                         'This release will not update silently; use the authorized frozen CSV upload.')
    return content


def reconstruct_history(payload, root=ROOT):
    """Replay the existing scripts in isolation; normalize CSV line endings only."""
    if hashlib.sha256(payload).hexdigest() != PAYLOAD_SHA256:
        raise ValueError('Official source payload checksum failed before parsing')
    root = Path(root).resolve()
    parent = (root/'.cache/agromargin/reconstruction').resolve()
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='snapshot_', dir=parent) as directory:
        work = Path(directory).resolve()
        if not work.is_relative_to(parent):
            raise ValueError('Reconstruction workspace escapes cache root')
        source = work/'data/raw/dcs/dashboard/Prices_Data.js'
        source.parent.mkdir(parents=True); source.write_bytes(payload)
        for relative in ['src/ingestion/extract_dashboard_data.py', 'src/preprocessing/clean_dcs_data.py']:
            target = work/relative; target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root/relative, target)
            completed = subprocess.run([sys.executable, str(target)], cwd=work, capture_output=True,
                                       text=True, encoding='utf-8', errors='replace', timeout=120)
            if completed.returncode:
                raise ValueError('Existing DCS extraction/preprocessing failed. Install production requirements '
                                 'and use the original snapshot; no source data were overwritten.')
        # The approved Windows-produced CSV has CRLF. Values and column order
        # come exclusively from the existing pipeline; its exact hash is checked.
        content = (work/DATASET_PATH).read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        validate_history_bytes(content, root)
        return content


def cached_official_history(root=ROOT):
    """Content-addressed disk cache; no uploads ever enter this shared cache."""
    root = Path(root)
    cache = root/'.cache/agromargin/history'/f"{expected_history(root)['sha256']}.csv"
    with _CACHE_LOCK:
        if cache.exists():
            content = cache.read_bytes(); validate_history_bytes(content, root)
            return content
        content = reconstruct_history(fetch_pinned_payload(), root)
        cache.parent.mkdir(parents=True, exist_ok=True)
        temporary = cache.with_suffix('.csv.tmp'); temporary.write_bytes(content); temporary.replace(cache)
        return content


def official_history(settings, root=ROOT):
    # Check before reading even an existing cache. A prior local technical check
    # is not a public-use permission grant.
    if settings.get('official_source_use_confirmed') is not True:
        raise ValueError('Official-source public processing/display permission is not confirmed. '
                         'Use the session upload demonstration with files you are authorized to process.')
    return cached_official_history(root)
