"""Mark existing artifact-dependent suites explicitly; independent CI selects -m 'not integration'."""
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def pytest_collection_modifyitems(items):
    for item in items:
        if item.path.name not in {'test_mlops.py', 'test_deployment.py', 'test_alternative_deployment.py'}:
            item.add_marker(pytest.mark.integration)
