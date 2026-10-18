"""Read-only reanalysis of archived SA; write only this follow-up's outputs.

No solver is run, no historical result is promoted to an accepted baseline,
and the eight constraint views are not treated as independent contact sources.
"""
from __future__ import annotations

import argparse
import bisect
import io
from dependencies import LOCK, read_blob, default_controls_repo
import csv
import hashlib
import json
import statistics
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/sa_v2"
SA = ROOT / "archive/sa_v2"

TICKS = Decimal(1_000_000)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def mean_seconds(rows):
    return Decimal(sum(int(r["value_ticks"]) for r in rows)) / len(rows) / TICKS


def write_csv(name, rows):
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def step_value(trace, t):
    times, values = trace
    i = bisect.bisect_right(times, t) - 1
    return values[i] if i >= 0 else 0


def first_strict_exceed(trace, target):
    times, values = trace
    return next((t for t, v in zip(times, values) if v > target), None)


def main():
    global OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--controls-repo", type=Path, default=default_controls_repo())
    ap.add_argument("--output-dir", type=Path, default=OUT)
    args = ap.parse_args()
    OUT = args.output_dir.resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    audit = read_json(SA / "independent_audit.json")
    protocol = read_json(SA / "preregistration.json")
    sa_rows = [read_json(p) for p in sorted((SA / "results").glob("*.json"))]
    assert len(sa_rows) == 40 and audit["valid_positions"] == 40
    assert audit["status"] == "audited_complete"
    key = lambda r: (r["graph_id"], int(r["seed"]))
    sa_index = {key(r): r for r in sa_rows}
    assert len(sa_index) == 40
    for r in sa_rows:
        assert r["status"] == "ok" and r["native_return_code"] == 0
        assert r["runtime_dimacs_sha256"] == r["dimacs_sha256"]
        assert r["input_sha256"] == protocol["graphs"][r["graph_id"]]["npz_sha256"]
        assert r["protocol_sha256"] == audit["protocol_sha256"]
    assert mean_seconds(sa_rows) == Decimal(audit["mean_contact_seconds_exact"])
    controls = []
    upstream_hashes = {}
    for path in LOCK["controls"]["positions"]:
        blob = read_blob(args.controls_repo, path)
        upstream_hashes[path] = hashlib.sha256(blob).hexdigest()
        controls.extend(csv.DictReader(io.StringIO(blob.decode("utf-8-sig"))))
    by_arm = defaultdict(list)
    for r in controls:
        assert r["audited_ok"] == "True" and not r.get("audit_errors")
        assert int(r["value_ticks"]) == int(r["recomputed_value_ticks"])
        by_arm[r["arm"]].append(r)
    for rows in by_arm.values():
        assert len(rows) == 40 and {key(r) for r in rows} == set(sa_index)
    codex = {key(r): r for r in by_arm["codex"]}
    chils_arm = next(a for a in by_arm if "chils" in a.lower())
    chils = {key(r): r for r in by_arm[chils_arm]}
    comparisons = []
    for arm, rows in by_arm.items():
        control_index = {key(r): r for r in rows}
        sa_mean, other_mean = mean_seconds(sa_rows), mean_seconds(rows)
        comparisons.append({
            "control": arm, "positions": len(rows),
            "sa_mean_seconds": str(sa_mean), "control_mean_seconds": str(other_mean),
            "sa_minus_control_seconds": str(sa_mean - other_mean),
            "relative_gain_percent": str(100 * (sa_mean / other_mean - 1)),
            "sa_wins": sum(int(sa_index[k]["value_ticks"]) > int(control_index[k]["value_ticks"]) for k in sa_index),
        })
    view_rows = []
    for graph_id in sorted({r["graph_id"] for r in sa_rows}):
        group = [r for r in sa_rows if r["graph_id"] == graph_id]
        cgroup = [codex[key(r)] for r in group]
        hgroup = [chils[key(r)] for r in group]
        sa_mean, c_mean = mean_seconds(group), mean_seconds(cgroup)
        graph = protocol["graphs"][graph_id]
        view_rows.append({
            "graph_id": graph_id, "vertices": graph["n"], "edges": graph["m"],
            "mean_degree": 2 * graph["m"] / graph["n"],
            "sa_mean_seconds": str(sa_mean),
            "sa_sample_sd_seconds": statistics.stdev(int(r["value_ticks"]) / 1e6 for r in group),
            "c05_mean_seconds": str(c_mean), "chils_mean_seconds": str(mean_seconds(hgroup)),
            "sa_gain_over_c05_percent": str(100 * (sa_mean / c_mean - 1)),
            "min_sa_minus_max_c05_seconds": str(Decimal(min(int(r["value_ticks"]) for r in group) - max(int(r["value_ticks"]) for r in cgroup)) / TICKS),
            "min_sa_minus_max_chils_seconds": str(Decimal(min(int(r["value_ticks"]) for r in group) - max(int(r["value_ticks"]) for r in hgroup)) / TICKS),
            "csr_adjacencies": 2 * graph["m"],
            "full_graph_chils_aap_size_gate_open": 2 * graph["m"] < (1 << 19),
        })
    sa_traces, c_traces = {}, {}
    crossing_rows = []
    for k, r in sa_index.items():
        with (SA / r["trajectory_path"]).open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        times = [float(p["elapsed_seconds"]) for p in rows]
        values = [int(p["value_ticks"]) for p in rows]
        assert values[-1] == int(r["value_ticks"])
        assert all(b > a for a, b in zip(values, values[1:]))
        sa_traces[k] = (times, values)
        paths = [ROOT / "archive/c05_incumbents" / f"{k[0]}__s{k[1]:04d}.json"]
        assert len(paths) == 1
        control_result = read_json(paths[0])
        assert int(control_result["value_ticks"]) == int(codex[k]["value_ticks"])
        assert control_result["input_sha256"] == r["input_sha256"]
        assert control_result["source_receipt_sha256"] == codex[k]["result_sha256"]
        # Historical incumbent traces already contain retained best values.
        points = sorted(control_result["incumbent_trace"], key=lambda p: p["elapsed"])
        c_traces[k] = ([p["elapsed"] for p in points], [int(p["value_ticks"]) for p in points])
        crossing_rows.append({
            "graph_id": k[0], "seed": k[1],
            "sa_first_exceeds_paired_c05_terminal_seconds": first_strict_exceed(sa_traces[k], int(codex[k]["value_ticks"])),
            "sa_last_improvement_seconds": times[-1],
            "sa_proposals": r["native_meta"]["iterations"],
        })
    progress = []
    for t in [10, 60, 120, 300, 360, 450, 600, 630, 660, 720, 840, 898.5]:
        sa_values = [step_value(sa_traces[k], t) for k in sa_index]
        c_values = [step_value(c_traces[k], t) for k in sa_index]
        progress.append({
            "elapsed_seconds": t,
            "sa_mean_contact_seconds": str(Decimal(sum(sa_values)) / 40 / TICKS),
            "c05_mean_contact_seconds": str(Decimal(sum(c_values)) / 40 / TICKS),
            "sa_wins_against_same_time_c05": sum(a > b for a, b in zip(sa_values, c_values)),
            "sa_exceeds_paired_c05_terminal": sum(v > int(codex[k]["value_ticks"]) for k, v in zip(sa_index, sa_values)),
        })
    crossings = [r["sa_first_exceeds_paired_c05_terminal_seconds"] for r in crossing_rows]
    assert all(t is not None for t in crossings)
    write_csv("paired_comparisons.csv", comparisons)
    write_csv("by_view.csv", view_rows)
    write_csv("progress.csv", progress)
    write_csv("first_exceeds_c05.csv", crossing_rows)
    curves = []
    for t in [*range(899), 898.5]:
        curves.append({
            "elapsed_seconds": t,
            "sa_mean_contact_seconds": float(Decimal(sum(step_value(sa_traces[k], t) for k in sa_index)) / 40 / TICKS),
            "c05_mean_contact_seconds": float(Decimal(sum(step_value(c_traces[k], t) for k in sa_index)) / 40 / TICKS),
        })
    write_csv("curves_1s.csv", curves)
    summary = {
        "status": "archival_exploration_only_not_accepted_baseline",
        "physical_source": "CP-SCALE-AU-L002",
        "physical_source_count": 1, "constraint_views": 8, "seeds_per_view": 5,
        "solver_runs_launched": 0,
        "mean_sa_contact_seconds_exact": str(mean_seconds(sa_rows)),
        "paired_comparisons": comparisons,
        "mean_sa_wall_seconds": statistics.mean(r["wall_seconds"] for r in sa_rows),
        "mean_sa_cpu_seconds": statistics.mean(r["cpu_seconds"] for r in sa_rows),
        "mean_sa_proposals": statistics.mean(r["native_meta"]["iterations"] for r in sa_rows),
        "first_exceeds_paired_c05_terminal_seconds": {
            "min": min(crossings), "median": statistics.median(crossings), "max": max(crossings),
        },
        "all_views_min_sa_exceeds_max_c05": all(Decimal(r["min_sa_minus_max_c05_seconds"]) > 0 for r in view_rows),
        "all_views_min_sa_exceeds_max_chils": all(Decimal(r["min_sa_minus_max_chils_seconds"]) > 0 for r in view_rows),
        "interpretation_limits": [
            "Eight constraint variants share contacts and weights; no independent-source significance claim.",
            "Same-seed pairing indexes run positions and does not match the two algorithms' random streams.",
            "Wall scopes and host partitions differ; progress uses each recorded outer clock.",
            "The temperature schedule spans the whole budget; a 360-second checkpoint of a 900-second run is not a completed 360-second SA run.",
            "AAP source gate is a code-level hypothesis, not a measured cause of the observed gain; smaller CHILS D-core graphs may enable AAP.",
            "This analysis script reuses historical control audits; a separate SA final-certificate re-audit is supplied in certificate_reaudit.json.",
        ],
        "upstream": {"commit": LOCK["controls"]["commit"], "blob_sha256": upstream_hashes},
        "source_sha256": {
            str(p.relative_to(ROOT)): sha256(p) for p in [SA / "preregistration.json", SA / "independent_audit.json", SA / "plain_sa.cpp"]
        },
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"sa_mean": summary["mean_sa_contact_seconds_exact"], "comparisons": comparisons, "crossings": summary["first_exceeds_paired_c05_terminal_seconds"], "progress": progress}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
