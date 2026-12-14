"""MANIFOLD TEST 3: coexistence with per-mark baselines + pebble
cross-lattice on the manifold.

v2 coexistence took the delta baseline BEFORE both marks, so scar 2 was
measured against scar 1 and the medians got confused. A real read happens
against the CURRENT state, so each mark's scar must be read against the
state that existed when it was dropped.

  A  coexistence, per-mark baseline:
     S0 (pre) -> mark500 -> S1 -> mark820 -> S2
     scar500 = in-band% of (S0-S1) @500
     scar820 = in-band% of (S1-S2) @820
     control = in-band% of (S1-S2) @500  (scar1 now in baseline: ~base)
  B  pebble cross-lattice on manifold (two ponds, 500/500, overlap + median)

Run:  venv/Scripts/python.exe scripts/diagnose_manifold3.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice, _knn_edges
from erms_core.oscillator import Oscillator

N = 10000
WIN = 120
OSC = Oscillator(dt=0.5, coupling=4.0)


def mk(org, seed_id):
    L = Lattice(n_nodes=N, k_neighbors=12, rng_seed=seed_id)
    if org is not None:
        t = (L.f - 100.0) / 900.0
        noise = L.rng.random((N, 2)) * (1.0 - org) * 0.5
        pos = np.column_stack([t, noise])
        L.pos = pos
        L.src, L.dst, L.k = _knn_edges(pos, L.k_neighbors)
    L.run(30)
    return L


def bandmask(L, fq, a_q=5.0, sigma=60.0, frac=0.10):
    return a_q * np.exp(-(((L.f - fq) / sigma) ** 2)) > frac * a_q


def inband_of(Sprev, Scur, L, fq, k=50):
    b = bandmask(L, fq)
    delta = Sprev - Scur
    idx = np.argsort(-delta)[:k]
    return float(np.mean(b[idx])), float(np.median(L.f[idx]))


def main():
    print("== A: coexistence, per-mark baselines (org=1.0, seed 42) ==")
    L = mk(1.0, 42)
    om = L._co_rot_omega()
    S0 = L._activity(L.phi, L.A, OSC, om, WIN)[0]
    L.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=0.2)
    S1 = L._activity(L.phi, L.A, OSC, om, WIN)[0]
    L.mark({"f": 820.0, "A": 5.0, "sigma": 60.0}, retain=0.2)
    S2 = L._activity(L.phi, L.A, OSC, om, WIN)[0]

    i500, m500 = inband_of(S0, S1, L, 500.0)
    i820, m820 = inband_of(S1, S2, L, 820.0)
    i500b, m500b = inband_of(S1, S2, L, 500.0)
    print(f"  scar500 vs pre   : in-band={100*i500:.0f}%  f-median={m500:.0f}")
    print(f"  scar820 vs post500: in-band={100*i820:.0f}%  f-median={m820:.0f}")
    print(f"  control 500 vs post500: in-band={100*i500b:.0f}%  f-median={m500b:.0f}")
    print(f"  (base ~20%)")

    print()
    print("== B: pebble cross-lattice on manifold (org=1.0) ==")
    sets = {}
    for tag, s in (("pond A", 1), ("pond B", 2)):
        L = mk(1.0, s)
        r = L.pebble({"f": 500.0, "A": 5.0, "sigma": 60.0}, top_k=50)
        ids = {a["node_id"] for a in r["active_set"]}
        sets[tag] = ids
        fmed = float(np.median([a["f"] for a in r["active_set"]]))
        b = bandmask(L, 500.0)
        fs = np.array([a["f"] for a in r["active_set"]])
        inb = float(np.mean(np.exp(-(((fs - 500.0) / 60.0) ** 2)) > 0.10))
        print(f"  {tag}: median f={fmed:.0f} Hz  in-band={100*inb:.0f}%")
    ov = len(sets["pond A"] & sets["pond B"])
    print(f"  node-id overlap: {ov}/50 (band match is the invariant)")


if __name__ == "__main__":
    main()
