#!/usr/bin/env python3
"""Independent source-NPZ, converted-input, certificate and trace pilot audit."""

import csv
import hashlib
import json
from pathlib import Path

import numpy as np


ROOT = Path("/root/autodl-tmp/cipheur_sa_plain_6workers_v2_900_20261009")
INPUTS = Path("/root/autodl-tmp/cipheur_classical_900_20261009/inputs")
GRAPH_ID = "CP-SCALE-AU-L002__g1800"
SEED = 67


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    protocol = json.loads((ROOT / "preregistration.json").read_text(encoding="utf-8"))
    graph = protocol["graphs"][GRAPH_ID]
    pilot = ROOT / "pilot"
    receipt_path = pilot / "results" / f"{GRAPH_ID}__s{SEED:04d}.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    native = json.loads((pilot / receipt["native_path"]).read_text(encoding="utf-8"))
    runtime_graph = pilot / receipt["runtime_dimacs_path"]
    source = INPUTS / "data" / "CP-SCALE-AU-L002" / graph["npz_name"]
    if (receipt["status"] != "pilot_ok" or receipt["seed"] != SEED or receipt["graph_id"] != GRAPH_ID or
            receipt["wall_limit_seconds"] != 30 or not 0 < receipt["wall_seconds"] <= 30 or
            receipt["cpu_affinity"] != [0] or receipt["native_return_code"] != 0 or
            receipt["converter_sha256"] != protocol["reference_converter_sha256"] or
            receipt["runtime_dimacs_sha256"] != graph["dimacs_sha256"] or
            sha256(runtime_graph) != graph["dimacs_sha256"] or
            str(runtime_graph) not in receipt["command"] or
            sha256(source) != graph["npz_sha256"]):
        raise ValueError("pilot identity, budget, affinity or timed conversion differs")
    selected = receipt["selected_zero_based"]
    if (native["mode"] != "sa_plain" or native["seed"] != SEED or native["selected"] != selected or
            native["value_ticks"] != receipt["value_ticks"] or
            not isinstance(selected, list) or any(type(v) is not int for v in selected)):
        raise ValueError("native/receipt certificate differs")
    with np.load(source, allow_pickle=False) as data:
        weights = data["weight_ticks"]
        edge_u, edge_v = data["edge_u"], data["edge_v"]
    if len(set(selected)) != len(selected) or any(v < 0 or v >= len(weights) for v in selected):
        raise ValueError("certificate vertex IDs duplicate or out of range")
    chosen = np.zeros(len(weights), dtype=np.bool_)
    chosen[selected] = True
    if bool(np.any(chosen[edge_u] & chosen[edge_v])):
        raise ValueError("certificate has a source-NPZ conflict")
    exact = sum(int(weights[v]) for v in selected)
    if exact != receipt["value_ticks"]:
        raise ValueError("certificate objective differs from original NPZ")
    with (pilot / receipt["trajectory_path"]).open(newline="", encoding="utf-8") as stream:
        trace = list(csv.DictReader(stream))
    if not trace or int(trace[0]["value_ticks"]) != 0 or int(trace[-1]["value_ticks"]) != exact:
        raise ValueError("trace initial/final objective differs")
    if any(int(a["value_ticks"]) >= int(b["value_ticks"]) or
           float(a["elapsed_seconds"]) > float(b["elapsed_seconds"]) for a, b in zip(trace, trace[1:])):
        raise ValueError("trace not monotonically improving")
    print(json.dumps({
        "status": "pilot_independently_valid",
        "graph_id": GRAPH_ID, "seed": SEED,
        "wall_seconds": receipt["wall_seconds"],
        "value_ticks": exact, "improvements": len(trace) - 1,
        "runtime_dimacs_sha256": sha256(runtime_graph),
        "converter_sha256": receipt["converter_sha256"],
        "native_seconds_commanded": float(receipt["command"][receipt["command"].index("--seconds") + 1]),
    }))


if __name__ == "__main__":
    main()
