"""ERMS Phase 1 benchmark harness (Master Build Plan, section 15 + appendix C).

Query latency (P50/P95) vs lattice size. Phase 1 SLO: P95 < 20 ms @ 10k nodes.

Run:  venv/Scripts/python.exe scripts/bench.py
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice


def bench_n(n, k=12, n_queries=30, top_k=50, max_iters=30, tol=1e-2):
    t0 = time.perf_counter()
    L = Lattice(n_nodes=n, k_neighbors=k)
    t_build = time.perf_counter() - t0
    L.run(30)  # settle into a live steady state first
    seed = {"f": 500.0, "A": 5.0, "phi": 0.0, "sigma": 60.0}
    L.harmonic_query(seed, top_k=top_k, max_iters=max_iters, tol=tol)  # warm
    ts, ticks, aset, conv = [], [], [], 0
    for _ in range(n_queries):
        t0 = time.perf_counter()
        r = L.harmonic_query(seed, top_k=top_k, max_iters=max_iters, tol=tol)
        ts.append((time.perf_counter() - t0) * 1000.0)
        ticks.append(r["field_stats"]["ticks"])
        aset.append(len(r["active_set"]))
        conv += r["field_stats"]["converged"]
    ts = np.array(ts)
    return {
        "n": n,
        "edges": L.n_edges,
        "build_s": round(t_build, 3),
        "p50_ms": round(float(np.percentile(ts, 50)), 3),
        "p95_ms": round(float(np.percentile(ts, 95)), 3),
        "max_ms": round(float(ts.max()), 3),
        "mean_ticks": round(float(np.mean(ticks)), 1),
        "converged_frac": round(conv / n_queries, 2),
        "energy": round(L.energy(), 1),
        "order": round(L.order(), 3),
    }


def main():
    rows = [bench_n(n) for n in (1_000, 10_000, 100_000)]
    print(f"{'N':>8} {'edges':>9} {'build_s':>8} {'p50_ms':>8} {'p95_ms':>8} "
          f"{'max_ms':>8} {'ticks':>6} {'conv':>5} {'energy':>10} {'order':>6}")
    for r in rows:
        print(f"{r['n']:>8} {r['edges']:>9} {r['build_s']:>8.2f} "
              f"{r['p50_ms']:>8.2f} {r['p95_ms']:>8.2f} {r['max_ms']:>8.2f} "
              f"{r['mean_ticks']:>6.1f} {r['converged_frac']:>5.2f} "
              f"{r['energy']:>10.1f} {r['order']:>6.3f}")
    p95_10k = next(r for r in rows if r["n"] == 10_000)["p95_ms"]
    verdict = "PASS" if p95_10k < 20 else "MISS (Phase 6 perf work)"
    print(f"\nPhase 1 SLO: P95 < 20 ms @ 10k nodes -> measured {p95_10k:.2f} ms -> {verdict}")
    out = os.path.join(os.path.dirname(__file__), "..", "logs", "bench_phase1.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as fh:
        json.dump(rows, fh, indent=2)
    print(f"results -> {os.path.abspath(out)}")


if __name__ == "__main__":
    main()
