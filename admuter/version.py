import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()


def version() -> str:
    """The number of commits on this copy of the code, which goes up with every change, the latest commit and its time."""
    updated = _git("log", "-1", "--format=%cd", "--date=format-local:%m/%d/%Y %I:%M:%S %p")
    return f"{_git('rev-list', '--count', 'HEAD')} ({_git('rev-parse', '--short', 'HEAD')}), updated {updated}"
