"""Recheck archived certificates against pinned NPZs; do not run a solver."""
import argparse
import csv
import hashlib
import io
import json
from decimal import Decimal
from pathlib import Path

import numpy as np
from dependencies import ROOT, LOCK, default_controls_repo, read_blob


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--controls-repo", type=Path, default=default_controls_repo())
    ap.add_argument("--output", type=Path, default=ROOT / "results/sa_v2/certificate_reaudit.json")
    args = ap.parse_args()
    archive = ROOT / "archive/sa_v2"
    protocol = json.loads((archive / "preregistration.json").read_text(encoding="utf-8"))
    protocol_hash = digest(archive / "preregistration.json")
    for filename, field in [("plain_sa.cpp", "source_sha256"), ("run_plain_sa.py", "runner_sha256")]:
        if digest(archive / filename) != protocol["algorithm"][field]:
            raise ValueError(f"Frozen source hash mismatch: {filename}")
    converter = read_blob(args.controls_repo, LOCK["controls"]["converter"])
    if hashlib.sha256(converter).hexdigest() != protocol["reference_converter_sha256"]:
        raise ValueError("Pinned converter differs from the original registered converter")
    graphs = {}
    for gid, meta in protocol["graphs"].items():
        blob = read_blob(args.controls_repo, f'{LOCK["controls"]["graphs"]}/{meta["npz_name"]}')
        if hashlib.sha256(blob).hexdigest() != meta["npz_sha256"]:
            raise ValueError(f"Pinned NPZ hash mismatch: {gid}")
        with np.load(io.BytesIO(blob), allow_pickle=False) as data:
            graphs[gid] = tuple(data[k].copy() for k in ("weight_ticks", "edge_u", "edge_v"))
    expected = {(g, s) for g in protocol["graphs"] for s in protocol["seeds"]}
    seen, positions, total = set(), [], 0
    for path in sorted((archive / "results").glob("*.json")):
        r = json.loads(path.read_text(encoding="utf-8"))
        k = (r["graph_id"], r["seed"])
        if k not in expected or k in seen or r["status"] != "ok":
            raise ValueError(f"Bad or duplicate position: {path.name}")
        seen.add(k)
        if r["protocol_sha256"] != protocol_hash or r["configuration"] != protocol["algorithm"]["configuration"]:
            raise ValueError(f"Registration mismatch: {path.name}")
        for field in ("source_sha256", "runner_sha256", "binary_sha256"):
            if r[field] != protocol["algorithm"][field]:
                raise ValueError(f"Receipt identity mismatch: {path.name}:{field}")
        if r["input_sha256"] != protocol["graphs"][k[0]]["npz_sha256"]:
            raise ValueError(f"Input mismatch: {path.name}")
        weights, u, v = graphs[k[0]]
        selected = r["selected_zero_based"]
        if any(type(x) is not int or not 0 <= x < len(weights) for x in selected) or len(set(selected)) != len(selected):
            raise ValueError(f"Invalid selection: {path.name}")
        bits = np.zeros(len(weights), dtype=np.bool_)
        bits[selected] = True
        if np.any(bits[u] & bits[v]):
            raise ValueError(f"Conflicting selection: {path.name}")
        exact = sum(int(weights[x]) for x in selected)
        if exact != r["value_ticks"]:
            raise ValueError(f"Integer objective mismatch: {path.name}")
        native = json.loads((archive / r["native_path"]).read_text(encoding="utf-8"))
        if native["selected"] != selected or native["value_ticks"] != exact or r["native_return_code"] != 0:
            raise ValueError(f"Native witness mismatch: {path.name}")
        previous_t, previous_v, previous_i, count = -1., -1, -1, 0
        with (archive / r["trajectory_path"]).open(encoding="utf-8", newline="") as stream:
            for point in csv.DictReader(stream):
                t, value, iteration = float(point["elapsed_seconds"]), int(point["value_ticks"]), int(point["iteration"])
                if not (0 <= t <= 900.1 and t >= previous_t):
                    raise ValueError(f"Trace time mismatch: {path.name}")
                if count == 0 and (value != 0 or iteration != 0):
                    raise ValueError("Trace does not start at the empty state")
                if count and (value <= previous_v or iteration <= previous_i):
                    raise ValueError(f"Trace is not a strict incumbent trace: {path.name}")
                previous_t, previous_v, previous_i = t, value, iteration
                count += 1
        if previous_v != exact or not 0 < r["wall_seconds"] <= 900.1 or r["cpu_affinity"] != [r["cpu_id"]]:
            raise ValueError(f"Terminal trace or recorded budget mismatch: {path.name}")
        total += exact
        positions.append({"graph_id": k[0], "seed": k[1], "value_ticks": exact, "trace_points": count})
    if seen != expected or len(seen) != 40:
        raise ValueError("Incomplete measured frame")
    mean = Decimal(total) / len(seen) / 1_000_000
    result = {"status": "passed", "valid_positions": len(seen), "mean_contact_seconds_exact": str(mean),
              "solver_runs_launched": 0, "upstream_commit": LOCK["controls"]["commit"],
              "scope": "Source and converter identity, original NPZ hash, final independent-set feasibility, exact integer objective, native witness and incumbent trace consistency",
              "limitations": ["Does not rerun solver or validate intermediate-state feasibility: trace rows contain values only",
                              "Original executable and per-position DIMACS are omitted; their historical hashes and recorded resources are not fresh runtime measurements"],
              "positions": positions}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("status", "valid_positions", "mean_contact_seconds_exact", "solver_runs_launched")}))


if __name__ == "__main__":
    main()

