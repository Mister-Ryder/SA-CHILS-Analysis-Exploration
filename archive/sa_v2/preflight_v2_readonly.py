#!/usr/bin/env python3
"""Read-only cloud preflight for the fresh SA timed-conversion study."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path


ROOT = Path("/root/autodl-tmp/cipheur_sa_plain_6workers_v2_900_20261009")
OLD = Path("/root/autodl-tmp/cipheur_sa_plain_6workers_900_20261009")
INPUTS = Path("/root/autodl-tmp/cipheur_classical_900_20261009/inputs")
PROTOCOL_SHA256 = "53a9d3c9392d0982da303c9b7dc6e2dc20956155d77a23100dab4c43c1634609"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    protocol_path = ROOT / "preregistration.json"
    if sha256(protocol_path) != PROTOCOL_SHA256:
        raise ValueError("new protocol bytes differ from frozen hash")
    p = json.loads(protocol_path.read_text(encoding="utf-8"))
    if (p["status"] != "frozen" or p["expected_positions"] != 40 or
            p["budget"]["wall_seconds_per_position"] != 900 or
            p["budget"]["max_simultaneous_positions"] != 6 or
            p["timed_input_conversion"]["clock_includes_conversion"] is not True or
            p["resource_replacement"]["reused_measured_positions"] != 0):
        raise ValueError("new protocol frame or timing policy differs")
    excluded = OLD / "EXCLUDED_TIMING_SCOPE.json"
    if sha256(excluded) != p["parent_exclusion_receipt_sha256"] or sha256(ROOT / "parent_excluded_timing_scope.json") != sha256(excluded):
        raise ValueError("parent exclusion receipt differs")
    for filename, wanted in (
        ("plain_sa.cpp", p["algorithm"]["source_sha256"]),
        ("plain_sa", p["algorithm"]["binary_sha256"]),
        ("run_plain_sa.py", p["algorithm"]["runner_sha256"]),
        ("run_batch.py", p["launcher_sha256"]),
        ("audit_plain_sa.py", p["audit_sha256"]),
        ("convert_npz_to_metis.py", p["reference_converter_sha256"]),
    ):
        if sha256(ROOT / filename) != wanted:
            raise ValueError("frozen source/tool differs: " + filename)
    if not os.access(ROOT / "plain_sa", os.X_OK):
        raise ValueError("native binary is not executable")
    for graph_id, row in p["graphs"].items():
        if sha256(INPUTS / "data" / "CP-SCALE-AU-L002" / row["npz_name"]) != row["npz_sha256"]:
            raise ValueError("original NPZ differs: " + graph_id)
        if sha256(INPUTS / "graphs" / row["dimacs_name"]) != row["dimacs_sha256"]:
            raise ValueError("frozen DIMACS differs: " + graph_id)
    identities = []
    for cpu in range(6):
        topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        identities.append((int((topology / "physical_package_id").read_text()),
                           int((topology / "core_id").read_text())))
    if len(set(identities)) != 6 or not set(range(6)).issubset(os.sched_getaffinity(0)):
        raise ValueError("CPU IDs 0–5 are not six available distinct physical cores")
    if (ROOT / "batch_progress.json").exists() or (ROOT / "batch_launcher.pid").exists() or (ROOT / "results").exists():
        raise ValueError("fresh measured root already has launch or result files")
    if list((OLD / "results").glob("*.json")):
        raise ValueError("old excluded batch unexpectedly has a result")
    memory_limit = Path("/sys/fs/cgroup/memory.max")
    cpu_limit = Path("/sys/fs/cgroup/cpu.max")
    output = {
        "status": "ready", "protocol_sha256": PROTOCOL_SHA256,
        "positions": 40, "workers": 6, "cpu_ids": list(range(6)),
        "physical_identities": identities,
        "address_space_limit_bytes_per_process": p["budget"]["address_space_limit_bytes_per_process"],
        "cgroup_memory_max": memory_limit.read_text().strip() if memory_limit.exists() else None,
        "cgroup_cpu_max": cpu_limit.read_text().strip() if cpu_limit.exists() else None,
        "old_results_reused": 0,
    }
    print(json.dumps(output))


if __name__ == "__main__":
    main()
