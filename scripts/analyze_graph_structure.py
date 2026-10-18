#!/usr/bin/env python3
"""Audit one physical source's frozen contact graphs without running a solver.

Requires NumPy; SciPy accelerates connected-component counting when available.
The accepted NPZ schema is the original contact-graph schema: weight_ticks,
start_ticks, end_ticks, edge_u, edge_v, edge_mask, and resource labels. No graph
or objective is changed. Each source file's SHA-256 is recorded in the JSON.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

try:
    import scipy
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import connected_components
except ImportError:
    scipy = None


QUANTILES = (0, 0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99, 1)
PERCENTILE_NAMES = ("min", "p01", "p05", "p25", "median", "p75", "p95", "p99", "max")
INT64_MAX = np.iinfo(np.int64).max


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def array_digest(*arrays: np.ndarray) -> str:
    digest = hashlib.sha256()
    for array in arrays:
        array = np.ascontiguousarray(array)
        digest.update(str((array.shape, array.dtype.str)).encode("ascii"))
        digest.update(array.tobytes())
    return digest.hexdigest()


def integer_vector(data, key: str, length: int | None = None) -> np.ndarray:
    array = data[key]
    require(array.ndim == 1 and array.dtype.kind in "iu", f"{key}: expected integer vector")
    if length is not None:
        require(len(array) == length, f"{key}: length differs from expected {length}")
    if len(array):
        require(int(array.max()) <= INT64_MAX, f"{key}: value exceeds signed 64-bit range")
    return array.astype(np.int64, copy=False)


def scalar(data, key: str):
    array = data[key]
    require(array.ndim == 0, f"{key}: expected scalar")
    return array.item()


def integer_scalar(data, key: str) -> int:
    require(data[key].dtype.kind in "iu", f"{key}: expected integer scalar")
    value = int(scalar(data, key))
    require(0 <= value <= INT64_MAX, f"{key}: outside nonnegative signed 64-bit range")
    return value


def labels(data, key: str, length: int) -> np.ndarray:
    array = data[key]
    require(array.ndim == 1 and len(array) == length, f"{key}: wrong label length")
    require(array.dtype.kind in "US", f"{key}: expected string labels")
    return array


def percentiles(values: np.ndarray, prefix: str) -> dict:
    result = np.quantile(values, QUANTILES, method="linear")
    return {f"{prefix}_{key}": float(value) for key, value in zip(PERCENTILE_NAMES, result)}


def component_sizes(n: int, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    if scipy is not None:
        # Build from the audited edge list, independently of the archived CSR.
        matrix = csr_matrix((np.ones(len(u), dtype=np.uint8), (u, v)), shape=(n, n))
        _, membership = connected_components(matrix, directed=False)
        return np.sort(np.bincount(membership))[::-1]

    # A NumPy-only fallback keeps the script usable without SciPy.
    parent = list(range(n))
    size = [1] * n

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in zip(u, v):
        a, b = find(int(a)), find(int(b))
        if a != b:
            if size[a] < size[b]:
                a, b = b, a
            parent[b] = a
            size[a] += size[b]
    return np.array(sorted((size[i] for i in range(n) if parent[i] == i), reverse=True))


def analyze(path: Path) -> tuple[dict, dict, dict]:
    with np.load(path, allow_pickle=False) as data:
        weight = integer_vector(data, "weight_ticks")
        n = len(weight)
        require(n > 0 and bool(np.all(weight > 0)), "weights must be nonempty and positive")
        start = integer_vector(data, "start_ticks", n)
        end = integer_vector(data, "end_ticks", n)
        require(int(end.max()) - int(start.min()) <= INT64_MAX, "duration subtraction can overflow")
        require(bool(np.array_equal(end - start, weight)), "weight differs from complete-window duration")
        ticks_per_second = integer_scalar(data, "ticks_per_second")
        require(0 < ticks_per_second <= INT64_MAX, "invalid tick scale")
        total_weight = sum(map(int, weight))
        require(total_weight <= INT64_MAX, "total weight exceeds signed 64-bit objective range")

        source_id = str(scalar(data, "source_id"))
        source_group = str(scalar(data, "source_group"))
        config_id = str(scalar(data, "config_id"))
        require(source_id and source_group and config_id, "empty source or configuration identity")
        require(config_id == path.stem, "configuration scalar differs from NPZ filename")
        contact = labels(data, "contact_id", n)
        satellite = labels(data, "satellite_id", n)
        antenna = labels(data, "antenna_id", n)
        require(len(np.unique(contact)) == n, "duplicate contact IDs")

        u = integer_vector(data, "edge_u")
        m = len(u)
        v = integer_vector(data, "edge_v", m)
        mask = integer_vector(data, "edge_mask", m)
        require(bool(np.all((u >= 0) & (u < v) & (v < n))), "invalid edge endpoints or self-edge")
        if m > 1:
            require(bool(np.all((u[1:] > u[:-1]) | ((u[1:] == u[:-1]) & (v[1:] > v[:-1])))),
                    "edges must be lexicographically sorted and unique")
        require(bool(np.all((mask >= 0) & (mask <= 15))), "unknown edge-mask bits")
        require(bool(np.all((mask & 3) != 0)), "edge has no resource reason")
        require(bool(np.all(((mask & 12) == 4) | ((mask & 12) == 8))), "invalid temporal reason mask")

        gap = integer_vector(data, "ground_gap_by_node_ticks", n)
        sat_gap = integer_scalar(data, "satellite_gap_ticks")
        require(bool(np.all(gap >= 0)) and sat_gap >= 0, "negative switching gap")
        earlier_end = np.where(start[u] <= start[v], end[u], end[v])
        later_start = np.maximum(start[u], start[v])
        margin = later_start - earlier_end
        same_antenna = antenna[u] == antenna[v]
        same_satellite = satellite[u] == satellite[v]
        require(bool(np.all(gap[u[same_antenna]] == gap[v[same_antenna]])), "inconsistent antenna gap")
        require(bool(np.array_equal((mask & 1) != 0, same_antenna & (margin < gap[u]))),
                "ground reason bits disagree with resource/time predicate")
        require(bool(np.array_equal((mask & 2) != 0, same_satellite & (margin < sat_gap))),
                "satellite reason bits disagree with resource/time predicate")
        require(bool(np.array_equal((mask & 4) != 0, margin < 0)), "overlap bits disagree with endpoints")

        degree = np.bincount(u, minlength=n) + np.bincount(v, minlength=n)
        require(int(degree.sum()) == 2 * m, "degree sum differs from twice edge count")
        indptr = integer_vector(data, "indptr", n + 1)
        require(indptr[0] == 0 and indptr[-1] == 2 * m, "archived CSR boundary mismatch")
        require(bool(np.array_equal(np.diff(indptr), degree)), "archived CSR degree mismatch")
        sizes = component_sizes(n, u, v)
        duration_seconds = weight / ticks_per_second
        correlation = (float(np.corrcoef(duration_seconds, degree)[0, 1])
                       if np.std(degree) > 0 and np.std(duration_seconds) > 0 else None)
        row = {
            "source_id": source_id, "source_group": source_group, "config_id": config_id,
            "n": n, "m": m, "average_degree": float(degree.mean()),
            "density": 2 * m / (n * (n - 1)) if n > 1 else 0.0,
            "degree_std_population": float(degree.std()),
            **percentiles(degree, "degree"),
            "weight_seconds_mean": float(duration_seconds.mean()),
            "weight_seconds_std_population": float(duration_seconds.std()),
            **percentiles(duration_seconds, "weight_seconds"),
            "total_weight_ticks": total_weight,
            "total_weight_seconds": total_weight / ticks_per_second,
            "weight_degree_pearson": correlation,
            "bottom_weight_quartile_mean_degree": float(degree[weight <= np.quantile(weight, 0.25)].mean()),
            "top_weight_quartile_mean_degree": float(degree[weight >= np.quantile(weight, 0.75)].mean()),
            "components": len(sizes), "largest_component": int(sizes[0]),
            "largest_component_fraction": float(sizes[0] / n),
            "isolated_vertices": int(np.count_nonzero(degree == 0)),
            "ground_edges": int(np.count_nonzero(mask & 1)),
            "satellite_edges": int(np.count_nonzero(mask & 2)),
            "both_resource_edges": int(np.count_nonzero((mask & 3) == 3)),
            "ground_only_edges": int(np.count_nonzero((mask & 3) == 1)),
            "satellite_only_edges": int(np.count_nonzero((mask & 3) == 2)),
            "overlap_edges": int(np.count_nonzero(mask & 4)),
            "gap_only_edges": int(np.count_nonzero(mask & 8)),
            "ground_edge_fraction": float(np.count_nonzero(mask & 1) / m) if m else 0.0,
            "satellite_edge_fraction": float(np.count_nonzero(mask & 2) / m) if m else 0.0,
            "gap_only_edge_fraction": float(np.count_nonzero(mask & 8) / m) if m else 0.0,
            "antenna_count": len(np.unique(antenna)), "satellite_count": len(np.unique(satellite)),
            "ground_gap_seconds_min": float(gap.min() / ticks_per_second),
            "ground_gap_seconds_max": float(gap.max() / ticks_per_second),
            "satellite_gap_seconds": sat_gap / ticks_per_second,
        }
        provenance = {
            "input_file": str(path.resolve()), "input_sha256": sha256_file(path),
            "ticks_per_second": ticks_per_second,
            "node_data_sha256": array_digest(contact, satellite, antenna, start, end, weight),
            "weight_ticks_sha256": array_digest(weight),
            "edge_mask_exact_counts": {str(int(k)): int(c) for k, c in zip(*np.unique(mask, return_counts=True))},
            "component_sizes": sizes.astype(int).tolist(),
            "checks": {
                "positive_integer_duration_weights": True,
                "signed_64bit_weight_and_total": True,
                "sorted_unique_in_range_nonself_edges": True,
                "edge_masks_match_resource_time_predicates": True,
                "archived_csr_degrees_match_edge_list": True,
            },
        }
        common = {
            "source_id": source_id, "source_group": source_group, "n": n,
            "ticks_per_second": ticks_per_second,
            "node_data_sha256": provenance["node_data_sha256"],
            "weight_ticks_sha256": provenance["weight_ticks_sha256"],
            "weight_seconds_mean": row["weight_seconds_mean"],
            **percentiles(duration_seconds, "weight_seconds"),
        }
        return row, provenance, common


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graphs-dir", required=True, type=Path, help="One physical source's original NPZ directory")
    parser.add_argument("--output-dir", required=True, type=Path, help="Destination for CSV and JSON summaries")
    args = parser.parse_args()
    graphs_dir, output_dir = args.graphs_dir.resolve(), args.output_dir.resolve()
    require(graphs_dir.is_dir(), "graphs directory does not exist")
    require(output_dir != graphs_dir and graphs_dir not in output_dir.parents,
            "output directory must not be inside the frozen input directory")
    inputs = sorted(graphs_dir.glob("*.npz"))
    require(bool(inputs), "no NPZ files found")
    rows, details, common = [], [], None
    for path in inputs:
        row, provenance, shared = analyze(path)
        if common is None:
            common = shared
        require(shared == common, "input directory mixes physical sources, node mappings, weights or scales")
        rows.append(row)
        details.append({**row, **provenance})
        print(f"{row['config_id']}: {row['n']:,} vertices; {row['m']:,} edges; {row['components']} component(s)")
    require(len({row["config_id"] for row in rows}) == len(rows), "duplicate configuration IDs")
    report = {
        "schema_version": "contact_graph_structure_v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "script_sha256": sha256_file(Path(__file__)),
        "graphs_dir": str(graphs_dir), "graph_count": len(rows),
        "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                    "scipy": scipy.__version__ if scipy is not None else None,
                    "connectivity_backend": "scipy" if scipy is not None else "union_find"},
        "shared_source_and_weights": common,
        "methods": {
            "quantiles": "NumPy quantile, linear interpolation",
            "standard_deviations": "population standard deviation, ddof=0",
            "correlation": "Pearson correlation of original duration weight and unweighted degree; null if constant",
            "connectivity": "undirected components computed from edge_u/edge_v",
            "edge_mask_bits": {"ground": 1, "satellite": 2, "overlap": 4, "gap_only": 8},
            "resource_counts": "Ground/satellite counts may overlap; both_resource_edges records their intersection",
        },
        "coverage_notes": [
            "One physical source only; configuration views reuse identical contacts and duration weights.",
            "These are input-structure statistics, not solver results or independent physical replications.",
            "Checks validate stored edge reasons, uniqueness and CSR degrees; they do not regenerate every possible missing edge.",
            "No benchmark file is copied or modified; no optimization solver is invoked.",
        ],
        "graphs": details,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "graph_structure.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with (output_dir / "weight_profile.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(common))
        writer.writeheader()
        writer.writerow(common)
    (output_dir / "graph_structure.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows)} configuration rows and one shared weight profile to {output_dir}")


if __name__ == "__main__":
    main()
