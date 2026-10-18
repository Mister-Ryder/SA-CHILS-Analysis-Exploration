"""Read pinned upstream Git objects without changing the user's checkout."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / "references.lock.json").read_text(encoding="utf-8"))


def read_blob(repo, path, dependency="controls"):
    ref = LOCK[dependency]["commit"]
    result = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{path}"], capture_output=True)
    if result.returncode:
        raise RuntimeError(f"Cannot read pinned upstream object {ref}:{path}; fetch the documented branch first")
    return result.stdout


def default_controls_repo():
    candidates = [ROOT.parent / "AAMAS-CIPHEUR-C05-controls-900s", ROOT / "dependencies/c05-controls"]
    return next((p for p in candidates if (p / ".git").exists()), candidates[-1])

