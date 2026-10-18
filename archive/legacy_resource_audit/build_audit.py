"""Rebuild the private, read-only audit of the obsolete 2026-10-08 SA batch.

This script reads frozen local mirrors only. It never changes study inputs/results.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import statistics
from datetime import datetime
from pathlib import Path


HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[1]
CLASSICAL = WORKSPACE / "experiments" / "classical_wmis_900s_20261009"
OLD = CLASSICAL / "local_mirror_900s"
C05 = next(WORKSPACE.glob("*/v0.6.0/experiments/c05_900s_codex_20261009"))
C05_OLD = C05 / "local_mirror_900s"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while block := source.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def timestamp(value: str | int | float) -> float:
    return float(value) if isinstance(value, (int, float)) else datetime.fromisoformat(value).timestamp()


def quantiles(values: list[float]) -> dict:
    ordered = sorted(values)

    def at(p: float) -> float:
        x = (len(ordered) - 1) * p
        lo = math.floor(x)
        hi = math.ceil(x)
        return ordered[lo] * (hi - x) + ordered[hi] * (x - lo) if hi != lo else ordered[lo]

    return {
        "min": ordered[0], "p10": at(0.1), "median": at(0.5),
        "p90": at(0.9), "max": ordered[-1],
        "mean": statistics.fmean(ordered),
        "sample_sd": statistics.stdev(ordered) if len(ordered) > 1 else 0,
    }


def concurrency(positions: list[dict]) -> tuple[dict, int, int]:
    """Integrate counts over each [launch_start, launch_finish) position."""
    points = sorted({x["start"] for x in positions} | {x["finish"] for x in positions})
    segments = []
    for a, b in zip(points, points[1:]):
        if b <= a:
            continue
        midpoint = (a + b) / 2
        active = [x for x in positions if x["start"] <= midpoint < x["finish"]]
        segments.append((a, b, len(active), active))
    stats = {}
    for pos in positions:
        start, finish = pos["start"], pos["finish"]
        duration = finish - start
        if duration <= 0:
            raise ValueError("nonpositive batch position duration")
        total = same = full24 = 0.0
        peak_all = peak_same = 0
        for a, b, count, active in segments:
            overlap = max(0, min(b, finish) - max(a, start))
            if overlap <= 0:
                continue
            same_count = sum(other["arm"] == pos["arm"] for other in active)
            total += overlap * count
            same += overlap * same_count
            full24 += overlap * (count == 24)
            peak_all = max(peak_all, count)
            peak_same = max(peak_same, same_count)
        stats[pos["key"]] = {
            "batch_duration_seconds": duration,
            "mean_all_concurrent": total / duration,
            "mean_same_arm_concurrent": same / duration,
            "fraction_at_24_all_concurrent": full24 / duration,
            "peak_all_during_position": peak_all,
            "peak_same_arm_during_position": peak_same,
        }
    overall_peak = max(s[2] for s in segments)
    same_arm_peak = max(
        sum(p["arm"] == arm for p in active)
        for _, _, _, active in segments
        for arm in {p["arm"] for p in active}
    )
    return stats, overall_peak, same_arm_peak


def old_positions() -> tuple[list[dict], dict]:
    progress = read_json(OLD / "batch_progress.json")
    launches = progress["completed"] + progress["failed"]
    assert len(launches) == progress["launched"] == 104
    positions = []
    for row in launches:
        positions.append({
            "key": (row["arm"], row["graph_id"], row["seed"]),
            "arm": row["arm"],
            "start": timestamp(row["started_at_utc"]),
            "finish": timestamp(row["finished_at_utc"]),
            "cpu": row["cpu"],
        })
    return positions, progress


def c05_positions() -> tuple[list[dict], dict]:
    specs = {
        "C05-Codex": C05_OLD / "results" / "codex",
        "C05-KNN": C05_OLD / "results" / "knn",
        "C05-LinUCB": C05_OLD / "results" / "linucb",
        "CHILS-p4-custom": C05_OLD / "chils_p4" / "results",
    }
    positions, receipts = [], {}
    for arm, folder in specs.items():
        paths = sorted(folder.glob("*.json"))
        assert len(paths) == 40, (arm, len(paths))
        for path in paths:
            raw = read_json(path)
            assert raw["status"] == "ok", path
            start = raw.get("started_unix", raw.get("started_utc"))
            finish = raw.get("finished_unix", raw.get("finished_utc"))
            key = (arm, raw["graph_id"], raw["seed"])
            positions.append({
                "key": key, "arm": arm, "start": timestamp(start),
                "finish": timestamp(finish), "cpu": raw["worker_cpu"],
            })
            receipts[key] = (path, raw)
    assert len(positions) == len(receipts) == 160
    return positions, receipts


def main() -> None:
    protocol = read_json(OLD / "preregistration.json")
    old_launches, progress = old_positions()
    old_concurrency, old_peak, _ = concurrency(old_launches)
    c05_launches, c05_receipts = c05_positions()
    c05_concurrency, c05_peak, _ = concurrency(c05_launches)
    independent = read_json(CLASSICAL / "analysis" / "classical_900s_independent_audit.json")
    invalid_paths = {Path(x["path"]).name for x in independent["invalid"]}
    assert independent["all_graphs_exactly_equivalent"] is True
    assert not any("simulated_annealing" in x["path"] for x in independent["invalid"])

    sa_folder = OLD / "results" / "simulated_annealing"
    sa_paths = sorted(sa_folder.glob("*.json"))
    assert len(sa_paths) == 40
    fields = [
        "graph_id", "seed", "status", "value_ticks", "wall_limit_seconds",
        "wall_seconds", "cpu_seconds", "cpu_to_wall_ratio", "cpu_id",
        "cpu_affinity", "native_threads", "native_seconds_commanded",
        "native_offset_seconds_commanded", "native_restarts", "native_iterations",
        "native_child_peak_rss_bytes", "launch_duration_seconds",
        "mean_all_concurrent", "mean_same_arm_concurrent",
        "fraction_at_24_all_concurrent", "peak_all_during_position",
        "peak_same_arm_during_position", "input_sha256", "dimacs_sha256",
        "source_sha256", "binary_sha256", "runner_sha256", "protocol_sha256",
        "receipt_relative_path",
    ]
    sa_rows = []
    for path in sa_paths:
        raw = read_json(path)
        key = (raw["arm"], raw["graph_id"], raw["seed"])
        assert raw["status"] == "ok" and path.name not in invalid_paths
        assert raw["input_sha256"] == protocol["graph_sha256"][raw["graph_id"]]
        assert raw["wall_limit_seconds"] == 900 and raw["config"]["pilot_seconds"] is None
        assert raw["cpu_affinity"] == [raw["cpu_id"]] and raw["config"]["native_threads"] == 1
        assert raw["native_return_code"] == 0 and raw["value_ticks"] == raw["native_meta"]["value_ticks"]
        assert key in old_concurrency
        command = raw["command"]
        native_seconds = float(command[command.index("--seconds") + 1])
        offset = float(command[command.index("--offset-seconds") + 1])
        row = {
            "graph_id": raw["graph_id"], "seed": raw["seed"],
            "status": raw["status"], "value_ticks": raw["value_ticks"],
            "wall_limit_seconds": raw["wall_limit_seconds"],
            "wall_seconds": raw["wall_seconds"], "cpu_seconds": raw["cpu_seconds"],
            "cpu_to_wall_ratio": raw["cpu_seconds"] / raw["wall_seconds"],
            "cpu_id": raw["cpu_id"], "cpu_affinity": str(raw["cpu_affinity"]),
            "native_threads": raw["config"]["native_threads"],
            "native_seconds_commanded": native_seconds,
            "native_offset_seconds_commanded": offset,
            "native_restarts": raw["native_meta"]["restarts"],
            "native_iterations": raw["native_meta"]["iterations"],
            "native_child_peak_rss_bytes": raw["peak_rss_bytes"],
            "launch_duration_seconds": old_concurrency[key]["batch_duration_seconds"],
            **{k: v for k, v in old_concurrency[key].items() if k != "batch_duration_seconds"},
            "input_sha256": raw["input_sha256"],
            "dimacs_sha256": raw["dimacs_sha256"],
            "source_sha256": raw["source_sha256"],
            "binary_sha256": raw["binary_sha256"],
            "runner_sha256": raw["runner_sha256"],
            "protocol_sha256": raw["protocol_sha256"],
            "receipt_relative_path": str(path.relative_to(WORKSPACE)),
        }
        sa_rows.append(row)
    assert len({(r["graph_id"], r["seed"]) for r in sa_rows}) == 40
    assert set(r["seed"] for r in sa_rows) == set(protocol["seeds"])
    assert {r["graph_id"] for r in sa_rows} == set(protocol["graph_sha256"])

    with (HERE / "sa_40_positions.csv").open("w", newline="", encoding="utf-8-sig") as out:
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        writer.writerows(sa_rows)

    arm_rows = []

    def summarize_arm(name: str, rows: list[dict], full: dict, receipt_type: str) -> None:
        assert rows
        wall = [float(r["wall_seconds"]) for r in rows]
        cpu = [float(r["cpu_seconds"]) for r in rows]
        cps = [full[r["key"]] for r in rows]
        arm_rows.append({
            "arm": name, "receipt_type": receipt_type, "n": len(rows),
            "wall_mean_s": statistics.fmean(wall), "wall_min_s": min(wall), "wall_max_s": max(wall),
            "cpu_mean_s": statistics.fmean(cpu), "cpu_min_s": min(cpu), "cpu_max_s": max(cpu),
            "mean_all_concurrent": statistics.fmean(x["mean_all_concurrent"] for x in cps),
            "mean_same_arm_concurrent": statistics.fmean(x["mean_same_arm_concurrent"] for x in cps),
            "max_same_arm_concurrent": max(x["peak_same_arm_during_position"] for x in cps),
            "mean_fraction_all_24": statistics.fmean(x["fraction_at_24_all_concurrent"] for x in cps),
            "worker_cpu_ids": ",".join(map(str, sorted({r["cpu_id"] for r in rows}))),
            "single_cpu_affinity_n": sum(r["cpu_affinity"] == [r["cpu_id"]] for r in rows),
            "status_ok_n": sum(r["status"] == "ok" for r in rows),
        })

    sa_summary_rows = []
    for row in sa_rows:
        key = ("simulated_annealing", row["graph_id"], row["seed"])
        sa_summary_rows.append({
            "key": key, "wall_seconds": row["wall_seconds"], "cpu_seconds": row["cpu_seconds"],
            "cpu_id": row["cpu_id"], "cpu_affinity": [row["cpu_id"]], "status": row["status"],
        })
    summarize_arm("legacy-SA", sa_summary_rows, old_concurrency, "classical batch")
    for name in ("grasp", "stablesolver_large_neighborhood_search", "stablesolver_greedy_gwmin"):
        subset = []
        for path in sorted((OLD / "results" / name).glob("*.json")):
            raw = read_json(path)
            subset.append({
                "key": (name, raw["graph_id"], raw["seed"]),
                "wall_seconds": raw["wall_seconds"], "cpu_seconds": raw["cpu_seconds"],
                "cpu_id": raw["cpu_id"], "cpu_affinity": raw["cpu_affinity"],
                "status": raw["status"],
            })
        summarize_arm(name, subset, old_concurrency, "classical batch")
    for name in ("C05-Codex", "C05-KNN", "C05-LinUCB", "CHILS-p4-custom"):
        subset = []
        for key, (_, raw) in c05_receipts.items():
            if key[0] != name:
                continue
            subset.append({
                "key": key, "wall_seconds": raw["wall_seconds"], "cpu_seconds": raw["cpu_seconds"],
                "cpu_id": raw["worker_cpu"], "cpu_affinity": raw["worker_affinity"],
                "status": raw["status"],
            })
        summarize_arm(name, subset, c05_concurrency, "C05 batch")

    with (HERE / "arm_comparison.csv").open("w", newline="", encoding="utf-8-sig") as out:
        writer = csv.DictWriter(out, fieldnames=list(arm_rows[0]))
        writer.writeheader()
        writer.writerows(arm_rows)

    evidence_paths = [
        OLD / "batch_progress.json", OLD / "environment_receipt.json",
        OLD / "preregistration.json", CLASSICAL / "run_cloud_batch.py",
        CLASSICAL / "implementations" / "run_classical.py",
        CLASSICAL / "implementations" / "classical_mwis.cpp",
        CLASSICAL / "analysis" / "classical_900s_independent_audit.json",
        C05 / "run_c05_controls_900s.py",
        C05 / "local_source_validation" / "source_c05_controls_900s" / "cipheur_v06" / "plan_solver.py",
        C05_OLD / "evidence" / "environment_midrun_2.json",
    ]
    audit = {
        "schema": "legacy_sa_resource_audit_v1",
        "status": "legacy_sa_plain_baseline_invalid_excluded_from_new_aggregate",
        "scope": "Original 40 simulated_annealing positions only; no new experiment launched",
        "source_sha256": {str(p.relative_to(WORKSPACE)): sha256(p) for p in evidence_paths},
        "all_40_sa_receipts_sha256": {str(p.relative_to(WORKSPACE)): sha256(p) for p in sa_paths},
        "formulas": {
            "position_interval": "[batch started_at_utc, batch finished_at_utc)",
            "mean_all_concurrent": "sum over all batch position j of overlap_seconds(I_i,I_j) / duration_seconds(I_i)",
            "mean_same_arm_concurrent": "sum over same-arm position j of overlap_seconds(I_i,I_j) / duration_seconds(I_i)",
            "fraction_at_24_all_concurrent": "length_seconds({t in I_i: all batch active count(t)=24}) / duration_seconds(I_i)",
            "cpu_to_wall_ratio": "receipt cpu_seconds / receipt wall_seconds",
            "quantile": "sorted observations, linear interpolation at (n-1)*p",
        },
        "classical_batch": {
            "launched": progress["launched"], "finished": progress["finished"],
            "workers": progress["workers"], "cpus": progress["cpus"],
            "observed_peak_all": old_peak,
            "environment": read_json(OLD / "environment_receipt.json"),
        },
        "c05_batch": {
            "positions": len(c05_launches), "observed_peak_all": c05_peak,
            "environment_sample": {
                k: read_json(C05_OLD / "evidence" / "environment_midrun_2.json")[k]
                for k in ("host_logical_cpus", "cgroup_cpu_max", "cgroup_cpu_quota_cores", "cgroup_cpuset_effective", "cgroup_memory_max_bytes")
            },
        },
        "sa_40": {
            "count": len(sa_rows),
            "valid_certificates_in_independent_audit": 40,
            "exact_input_conversion_audited": independent["all_graphs_exactly_equivalent"],
            "seeds": sorted({r["seed"] for r in sa_rows}),
            "views": sorted({r["graph_id"] for r in sa_rows}),
            "receipt_statuses": sorted({r["status"] for r in sa_rows}),
            "source_sha256_unique": sorted({r["source_sha256"] for r in sa_rows}),
            "binary_sha256_unique": sorted({r["binary_sha256"] for r in sa_rows}),
            "runner_sha256_unique": sorted({r["runner_sha256"] for r in sa_rows}),
            "protocol_sha256_unique": sorted({r["protocol_sha256"] for r in sa_rows}),
            "wall_seconds": quantiles([r["wall_seconds"] for r in sa_rows]),
            "cpu_seconds": quantiles([r["cpu_seconds"] for r in sa_rows]),
            "cpu_to_wall_ratio": quantiles([r["cpu_to_wall_ratio"] for r in sa_rows]),
            "native_seconds_commanded": quantiles([r["native_seconds_commanded"] for r in sa_rows]),
            "native_offset_seconds_commanded": quantiles([r["native_offset_seconds_commanded"] for r in sa_rows]),
            "native_child_peak_rss_bytes": quantiles([r["native_child_peak_rss_bytes"] for r in sa_rows]),
            "mean_all_concurrent": quantiles([r["mean_all_concurrent"] for r in sa_rows]),
            "mean_same_arm_concurrent": quantiles([r["mean_same_arm_concurrent"] for r in sa_rows]),
            "fraction_at_24_all_concurrent": quantiles([r["fraction_at_24_all_concurrent"] for r in sa_rows]),
            "max_same_arm_concurrent": max(r["peak_same_arm_during_position"] for r in sa_rows),
            "native_restarts_counts": {str(n): sum(r["native_restarts"] == n for r in sa_rows)
                                       for n in sorted({r["native_restarts"] for r in sa_rows})},
        },
        "arm_comparison": arm_rows,
        "critical_interpretation": [
            "Old SA 40/40 values are independently feasible but invalid as a plain-SA comparator.",
            "SA per-position affinity is one Linux CPU ID; same-arm concurrency differs, but total cgroup concurrency is similar. No evidence of extra per-position cloud CPU.",
            "Legacy GRASP reaches 15 same-arm concurrent positions, versus 6 in each C05 arm; rerun GRASP under a six-worker cap for a matched main comparison.",
            "Legacy LNS peaks at 4 and GWMIN at 2 same-arm positions, but both have only 8 original measurements.",
            "SA native-child ru_maxrss excludes Python wrapper and is not a combined job peak.",
            "RLIMIT_AS=3GiB is inherited per process and limits virtual address space, not combined parent+child RSS.",
            "Physical core identity, CPU frequency, cache/NUMA effects, whole-job RSS and per-position throttling are not in saved receipts.",
            "Old SA used preconverted DIMACS outside the 900-second clock; C05 loaded source NPZ inside solve clock after hash precheck.",
            "No old-SA values should enter replacement-SA aggregate tables, ranks, or curves.",
        ],
    }
    (HERE / "audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "sa_count": len(sa_rows), "classical_peak": old_peak, "c05_peak": c05_peak,
        "sa_wall": audit["sa_40"]["wall_seconds"],
        "sa_cpu": audit["sa_40"]["cpu_seconds"],
        "sa_concurrency": audit["sa_40"]["mean_all_concurrent"],
        "arms": arm_rows,
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
