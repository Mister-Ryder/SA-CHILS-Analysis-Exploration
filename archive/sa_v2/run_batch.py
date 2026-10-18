#!/usr/bin/env python3
"""Launch the frozen 40-position plain-SA study on distinct physical CPUs."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import resource
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def save(path: Path, data: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def limit_position_memory() -> None:
    cap = 3 * 1024 ** 3
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))


def preflight(root: Path, inputs: Path, protocol: dict) -> None:
    if protocol.get("status") != "frozen":
        raise ValueError("registration is not frozen; record cloud binary SHA256 first")
    identity = protocol["algorithm"]
    for path, wanted in ((root / "plain_sa.cpp", identity["source_sha256"]),
                         (root / "plain_sa", identity["binary_sha256"]),
                         (root / "run_plain_sa.py", identity["runner_sha256"]),
                         (root / "convert_npz_to_metis.py", protocol["reference_converter_sha256"]),
                         (root / "run_batch.py", protocol["launcher_sha256"])):
        if not wanted or sha256(path) != wanted:
            raise ValueError(f"source or executable hash mismatch: {path}")
    if protocol["budget"]["wall_seconds_per_position"] != 900:
        raise ValueError("unexpected wall cap")
    if len(protocol["graphs"]) != 8 or len(protocol["seeds"]) != 5 or protocol["expected_positions"] != 40:
        raise ValueError("registration requires eight views and five seeds")
    for graph in protocol["graphs"].values():
        npz = inputs / "data" / "CP-SCALE-AU-L002" / graph["npz_name"]
        dimacs = inputs / "graphs" / graph["dimacs_name"]
        if sha256(npz) != graph["npz_sha256"] or sha256(dimacs) != graph["dimacs_sha256"]:
            raise ValueError(f"input hash mismatch: {graph['npz_name']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--inputs-root", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=24)
    args = ap.parse_args()
    root = args.root.resolve(strict=True)
    inputs = args.inputs_root.resolve(strict=True)
    protocol_path = root / "preregistration.json"
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    preflight(root, inputs, protocol)
    allowed = sorted(os.sched_getaffinity(0))
    if (args.workers != 6 or protocol["budget"]["max_simultaneous_positions"] != 6 or
            allowed != list(range(6))):
        raise ValueError("formal batch requires exactly six allowed CPUs 0–5")
    cpus = allowed[:args.workers]
    physical = []
    for cpu in cpus:
        topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        physical.append((int((topology / "physical_package_id").read_text()),
                         int((topology / "core_id").read_text())))
    if len(set(physical)) != 6:
        raise ValueError("CPUs 0–5 are not six distinct physical cores")
    jobs = [(graph_id, seed) for graph_id in protocol["graphs"] for seed in protocol["seeds"]]
    if len(jobs) != protocol["expected_positions"] or len(set(jobs)) != len(jobs):
        raise ValueError("position frame mismatch")
    random.Random(20261009).shuffle(jobs)
    for graph_id, seed in jobs:
        if (root / "results" / f"{graph_id}__s{seed:04d}.json").exists():
            raise FileExistsError("position already exists")
    progress_path = root / "batch_progress.json"
    if progress_path.exists():
        raise FileExistsError("batch progress already exists")
    (root / "launch_logs").mkdir(exist_ok=True)
    progress = {"schema": "plain_sa_900s_batch_v1", "started_at_utc": now(),
                "protocol_sha256": sha256(protocol_path), "launcher_sha256": sha256(Path(__file__)),
                "workers": args.workers, "cpus": cpus, "scheduled": len(jobs), "launched": 0,
                "physical_core_identities": physical,
                "finished": 0, "completed": [], "failed": [], "active": [], "status": "running"}
    active: dict[int, dict] = {}
    available = list(cpus)
    next_job = 0
    while next_job < len(jobs) or active:
        while available and next_job < len(jobs):
            cpu = available.pop(0)
            graph_id, seed = jobs[next_job]
            next_job += 1
            log_path = root / "launch_logs" / f"{graph_id}__s{seed:04d}.log"
            command = [sys.executable, str(root / "run_plain_sa.py"), "--root", str(root),
                       "--inputs-root", str(inputs), "--graph-id", graph_id,
                       "--seed", str(seed), "--cpu", str(cpu)]
            with log_path.open("wb") as log:
                child = subprocess.Popen(command, cwd=root, stdout=log, stderr=subprocess.STDOUT,
                                         start_new_session=True, preexec_fn=limit_position_memory,
                                         env=dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                                                  MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1"))
            active[child.pid] = {"process": child, "graph_id": graph_id, "seed": seed,
                                 "cpu": cpu, "started_at_utc": now(), "log": str(log_path.relative_to(root))}
            progress["launched"] += 1
        for pid, task in list(active.items()):
            rc = task["process"].poll()
            if rc is None:
                continue
            item = {k: v for k, v in task.items() if k != "process"}
            item.update(return_code=rc, finished_at_utc=now())
            progress["completed" if rc == 0 else "failed"].append(item)
            progress["finished"] += 1
            available.append(task["cpu"])
            del active[pid]
        available.sort()
        progress["active"] = [{k: v for k, v in task.items() if k != "process"} for task in active.values()]
        progress["updated_at_utc"] = now()
        save(progress_path, progress)
        if active:
            time.sleep(5)
    progress["status"] = "complete" if not progress["failed"] else "completed_with_failures"
    progress["completed_at_utc"] = now()
    save(progress_path, progress)
    print(json.dumps({k: progress[k] for k in ("status", "scheduled", "finished", "failed")}))
    if progress["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
