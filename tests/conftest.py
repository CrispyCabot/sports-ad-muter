import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def pytest_addoption(parser):
    parser.addoption("--update-baseline", action="store_true", help="save the results on the real recordings as the new baseline")
