#!/usr/bin/env python3
"""Freeze the fresh 900-second, six-core SA study with timed input conversion."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent / "classical_wmis_sa_plain_900s_6workers_20261009"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    target = ROOT / "preregistration.json"
    if target.exists():
        raise FileExistsError("refusing to replace an existing frozen registration")
    old_path = PARENT / "preregistration.json"
    old = json.loads(old_path.read_text(encoding="utf-8"))
    excluded_path = ROOT / "parent_excluded_timing_scope.json"
    excluded = json.loads(excluded_path.read_text(encoding="utf-8"))
    if (old["status"] != "frozen" or excluded["schema"] != "plain_sa_excluded_timing_scope_v1" or
            excluded["reuse_in_v2"] != 0 or excluded["result_files_after_stop"] or
            excluded["finished_before_stop"] != 0):
        raise ValueError("old batch exclusion is not verified clean")
    for filename, wanted in (
        ("plain_sa.cpp", old["algorithm"]["source_sha256"]),
        ("plain_sa", old["algorithm"]["binary_sha256"]),
        ("convert_npz_to_metis.py", old["reference_converter_sha256"]),
    ):
        if sha256(ROOT / filename) != wanted:
            raise ValueError(filename + " differs from frozen predecessor/reference")

    protocol = dict(old)
    protocol["schema"] = "cipheur_plain_sa_900s_timed_conversion_preregistration_v2"
    protocol["study"] = "Minimal simulated annealing with original NPZ-to-DIMACS conversion inside each 900-second position"
    protocol["algorithm"] = dict(old["algorithm"])
    protocol["algorithm"]["runner_sha256"] = sha256(ROOT / "run_plain_sa.py")
    protocol["launcher_sha256"] = sha256(ROOT / "run_batch.py")
    protocol["audit_sha256"] = sha256(ROOT / "audit_plain_sa.py")
    protocol["budget"] = dict(old["budget"])
    protocol["budget"]["clock_scope"] = (
        "start before original NPZ and frozen-DIMACS hash checks; within each 900-second position "
        "convert original NPZ to a fresh DIMACS using the exact frozen converter, hash-compare the fresh file, "
        "load it in the native solver, search, extract the certificate and independently audit against NPZ; "
        "exclude process creation and final receipt persistence"
    )
    protocol["budget"]["cpu_affinity"] = (
        "six distinct physical cores, CPU IDs 0–5, launcher taskset from process birth; "
        "one CPU ID per position"
    )
    protocol["budget"]["max_simultaneous_positions"] = 6
    protocol["timed_input_conversion"] = {
        "converter_relative_path": "convert_npz_to_metis.py",
        "converter_sha256": old["reference_converter_sha256"],
        "function": "graph_arrays(source_npz) then write_dimacs(fresh_runtime_path, weights, edge_u, edge_v)",
        "fresh_per_position": True,
        "equality_check": "SHA-256 of fresh runtime DIMACS must equal registered exact frozen DIMACS SHA-256",
        "clock_includes_conversion": True,
    }
    protocol["frozen_at_utc"] = datetime.now(timezone.utc).isoformat()
    protocol["parent_excluded_protocol_sha256"] = sha256(old_path)
    protocol["parent_exclusion_receipt_sha256"] = sha256(excluded_path)
    protocol["resource_replacement"] = {
        "reason": "Predecessor six-worker SA excluded because source NPZ-to-DIMACS conversion was outside each 900-second clock",
        "excluded_root": "/root/autodl-tmp/cipheur_sa_plain_6workers_900_20261009",
        "new_root": "/root/autodl-tmp/cipheur_sa_plain_6workers_v2_900_20261009",
        "reused_measured_positions": 0,
        "registered_workers": 6,
        "registered_cpu_ids": list(range(6)),
    }
    protocol["activation_gate"] = [
        "verify old EXCLUDED_TIMING_SCOPE record and zero reused results",
        "verify exact source, binary, runner, launcher and converter hashes on cloud",
        "run short pilot with timed fresh NPZ-to-DIMACS conversion and independent certificate/trace audit",
        "verify six physical CPU cores 0–5 and 3GiB per-process RLIMIT_AS before measured launch",
        "launch all 40 fresh graph/seed positions with no old result reuse",
    ]
    target.write_text(json.dumps(protocol, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "protocol_sha256": sha256(target),
        "runner_sha256": protocol["algorithm"]["runner_sha256"],
        "launcher_sha256": protocol["launcher_sha256"],
        "converter_sha256": protocol["reference_converter_sha256"],
        "parent_exclusion_sha256": protocol["parent_exclusion_receipt_sha256"],
    }))


if __name__ == "__main__":
    main()
