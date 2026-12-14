"""MANIFOLD TEST: give the concept a PLACE in the lattice.

Finding from the write path (v1-v3): the mark shifts the pond globally and
does not localize, because f is a storage label scattered in 3-D space
while the dynamics couple by POSITION (kNN). An f-local injection therefore
spreads across the whole pond through the coupling.

Hypothesis: organize the substrate on a FREQUENCY MANIFOLD (similar f =
nearby position). Then the pebble\'s injection is f-local AND position-local
-> the mark should carve a local basin (hum visible in-band, read-back
localizes), and the pebble read must keep working.

layouts:
  random     current init: pos = uniform, f = uniform (control)
  org 0.3    pos_x = f-axis, xy-noise = 0.7 * random
  org 1.0    pure frequency line (tiny noise floor 0.0)

per layout:
  1  pebble read: two drops -> top-50 overlap + in-band median f
  2  mark(500, retain=0.2): hum ratio (co-rot activity in/out of band)
     + read-back top-50 in-band fraction (delta vs no-mark, same layout)
  3  coexistence: mark 500 + 820 -> each band\'s hum ratio

Run:  venv/Scripts/python.exe scripts/diagnose_manifold.py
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


def mk(layout, seed_id):
    L = Lattice(n_nodes=N, k_neighbors=12, rng_seed=seed_id)
    if layout != "random":
        org = layout
        t = (L.f - 100.0) / 900.0
        noise = L.rng.random((N, 2)) * (1.0 - org) * 0.5
        pos = np.column_stack([t, noise])
        L.pos = pos
        L.src, L.dst, L.k = _knn_edges(pos, L.k_neighbors)
    L.run(30)
    return L


def bandmask(L, fq, a_q=5.0, sigma=60.0, frac=0.10):
    return a_q * np.exp(-(((L.f - fq) / sigma) ** 2)) > frac * a_q


def pebble_probe(L, fq=500.0):
    r1 = L.pebble({"f": fq, "A": 5.0, "sigma": 60.0}, top_k=50)
    r2 = L.pebble({"f": fq, "A": 5.0, "sigma": 60.0}, top_k=50)
    i1 = {a["node_id"] for a in r1["active_set"]}
    i2 = {a["node_id"] for a in r2["active_set"]}
    f1 = np.array([a["f"] for a in r1["active_set"]])
    return len(i1 & i2), float(np.median(f1)), r1


def mark_probe(L, fq=500.0, retain=0.2):
    """hum ratio + read-back localization for a fresh mark."""
    om = L._co_rot_omega()
    S0 = L._activity(L.phi, L.A, OSC, om, WIN)[0]
    L.mark({"f": fq, "A": 5.0, "sigma": 60.0}, retain=retain)
    S1 = L._activity(L.phi, L.A, OSC, om, WIN)[0]
    b = bandmask(L, fq)
    ratio = float(np.median(S1[b]) / max(np.median(S1[~b]), 1e-9))
    delta = S0 - S1
    idx = np.argsort(-delta)[:50]
    inb = float(np.mean(b[idx]))
    return ratio, inb, S1


def main():
    for layout in ("random", 0.3, 1.0):
        print(f"══ layout: {layout} ══")
        L = mk(layout, 42)
        om = L._co_rot_omega()
        S0 = L._activity(L.phi, L.A, OSC, om, WIN)[0]
        b = bandmask(L, 500.0)
        ref_ratio = float(np.median(S0[b]) / max(np.median(S0[~b]), 1e-9))
        print(f"  unmarked hum ratio (500 in/out): {ref_ratio:.2f}")

        ov, medf, _ = pebble_probe(L, 500.0)
        print(f"  pebble 500: two-drop overlap={ov}/50  median f={medf:.0f} Hz")

        ratio, inb, S1 = mark_probe(L, 500.0)
        print(f"  mark(500):  hum ratio={ratio:.2f} (x{ratio/ref_ratio:.1f} "
              f"vs unmarked)  read-back in-band={100*inb:.0f}% "
              f"(base {100*float(np.mean(bandmask(L,500.0))):.0f}%)")

        # coexistence
        L2 = mk(layout, 42)
        L2.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=0.2)
        L2.mark({"f": 820.0, "A": 5.0, "sigma": 60.0}, retain=0.2)
        om2 = L2._co_rot_omega()
        S2 = L2._activity(L2.phi, L2.A, OSC, om2, WIN)[0]
        b5 = bandmask(L2, 500.0)
        b8 = bandmask(L2, 820.0)
        bne = ~(b5 | b8)
        r5 = float(np.median(S2[b5]) / max(np.median(S2[bne]), 1e-9))
        r8 = float(np.median(S2[b8]) / max(np.median(S2[bne]), 1e-9))
        print(f"  coexist:    500-band hum={r5:.2f}  820-band hum={r8:.2f}")
        print()


if __name__ == "__main__":
    main()
