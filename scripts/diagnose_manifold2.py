"""MANIFOLD TEST 2: confirm the write path on the frequency manifold.

Test 1 (manifold, org=1.0): mark localizes (54% in-band vs 20% base).
Now confirm it is real, not a one-pond fluke:

  1  replication: 6 seeds, mark(500) -> read-back in-band %
  2  strength: A_q in {5, 10}, retain in {0, 0.2} -> does a stronger
     pebble carve a deeper scar?
  3  coexistence: marks 500 + 820, per-band delta read-back
  4  cross-lattice: two ponds, same mark -> same localized scar band
  5  shape: histogram of the read-back f (scar profile)

Run:  venv/Scripts/python.exe scripts/diagnose_manifold2.py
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


def readback(L, S0, fq, k=50):
    om = L._co_rot_omega()
    S1 = L._activity(L.phi, L.A, OSC, om, WIN)[0]
    b = bandmask(L, fq)
    delta = S0 - S1
    idx = np.argsort(-delta)[:k]
    return float(np.mean(b[idx])), L.f[idx], S1


def main():
    print("== 1: replication on manifold (org=1.0), mark(500) ==")
    inbs = []
    for s in (1, 2, 3, 4, 5, 6):
        L = mk(1.0, s)
        om = L._co_rot_omega()
        S0 = L._activity(L.phi, L.A, OSC, om, WIN)[0]
        L.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=0.2)
        inb, fset, _ = readback(L, S0, 500.0)
        inbs.append(inb)
        print(f"  seed {s}: read-back in-band={100*inb:.0f}%  "
              f"scar f-median={np.median(fset):.0f} Hz")
    inbs = np.array(inbs)
    print(f"  mean={100*inbs.mean():.0f}%  std={100*inbs.std():.0f}%  "
          f"(base 20%)")

    print()
    print("== 2: strength (org=1.0, seed 42) ==")
    for aq in (5.0, 10.0):
        for r in (0.0, 0.2):
            L = mk(1.0, 42)
            om = L._co_rot_omega()
            S0 = L._activity(L.phi, L.A, OSC, om, WIN)[0]
            L.mark({"f": 500.0, "A": aq, "sigma": 60.0}, retain=r)
            inb, fset, _ = readback(L, S0, 500.0)
            print(f"  A_q={aq:4.1f} retain={r:3.1f}: in-band={100*inb:.0f}%  "
                  f"scar f-median={np.median(fset):.0f} Hz")

    print()
    print("== 3: coexistence (org=1.0, seed 42): marks 500 + 820 ==")
    L = mk(1.0, 42)
    om = L._co_rot_omega()
    S0 = L._activity(L.phi, L.A, OSC, om, WIN)[0]
    L.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=0.2)
    L.mark({"f": 820.0, "A": 5.0, "sigma": 60.0}, retain=0.2)
    for fq in (500.0, 820.0):
        inb, fset, _ = readback(L, S0, fq)
        print(f"  read-back @ {fq:.0f}: in-band={100*inb:.0f}%  "
              f"scar f-median={np.median(fset):.0f} Hz")

    print()
    print("== 4: cross-lattice (org=1.0): same mark, two ponds ==")
    scars = {}
    for tag, s in (("pond A", 1), ("pond B", 2)):
        L = mk(1.0, s)
        om = L._co_rot_omega()
        S0 = L._activity(L.phi, L.A, OSC, om, WIN)[0]
        L.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=0.2)
        inb, fset, _ = readback(L, S0, 500.0)
        scars[tag] = fset
        print(f"  {tag}: in-band={100*inb:.0f}%  scar f-median="
              f"{np.median(fset):.0f} Hz")
    overlap = len(set(scars["pond A"].astype(np.int64)) &
                  set(scars["pond B"].astype(np.int64)))
    print(f"  scar f overlap (rounded to Hz): {overlap}/50")

    print()
    print("== 5: scar profile (org=1.0, seed 42, mark 500) ==")
    L = mk(1.0, 42)
    om = L._co_rot_omega()
    S0 = L._activity(L.phi, L.A, OSC, om, WIN)[0]
    L.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=0.2)
    _, fset, _ = readback(L, S0, 500.0, k=50)
    hist, edges = np.histogram(fset, bins=10, range=(340, 660))
    for i, (lo, hi, c) in enumerate(zip(edges[:-1], edges[1:], hist)):
        bar = "#" * int(c * 2)
        print(f"  {lo:5.0f}-{hi:5.0f} Hz | {c:2d} {bar}")


if __name__ == "__main__":
    main()
