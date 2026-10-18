"""Create or verify the repository artifact checksum inventory."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "provenance/SHA256SUMS.json"
EXCLUDED_DIRS = {".git", "__pycache__", ".venv", ".runtime", "dependencies", "scratch"}


def inventory():
    files = {}
    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT)
        if not path.is_file() or path == MANIFEST or any(p in EXCLUDED_DIRS for p in rel.parts):
            continue
        if path.suffix in {".pyc", ".log", ".pid"} or path.name.startswith(".env"):
            continue
        files[rel.as_posix()] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    current = inventory()
    if args.write:
        MANIFEST.parent.mkdir(exist_ok=True)
        MANIFEST.write_text(json.dumps({"schema": "artifact_sha256_inventory_v1", "files": current}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Recorded {len(current)} files")
        return
    saved = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
    errors = [p for p in sorted(set(saved) | set(current)) if saved.get(p) != current.get(p)]
    if errors:
        raise SystemExit("Checksum inventory differs: " + ", ".join(errors[:12]))
    imports = json.loads((ROOT / "provenance/import_manifest.json").read_text(encoding="utf-8"))["materials"]
    for material in imports:
        path = material["destination"]
        if current[path]["sha256"] != material["sha256"]:
            raise SystemExit(f"Imported archival material changed: {path}")
    print(f"Verified {len(current)} files and {len(imports)} imported materials")


if __name__ == "__main__":
    main()

