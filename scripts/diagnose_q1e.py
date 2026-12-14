"""Q1e: reproducibility ladder - which query form is a STABLE quantity?

All four candidate "queries" ranked by their top-50, run from settle=30 and
settle=50 on independent lattices. The overlap measures whether the top-50
is a stable answer or a phase-snapshot jumble. In-band median f confirms
band shape.

Candidates:
  ref   - 30-tick full-field, rank by A      (the expensive reference, 348ms)
  inj   - single-pass, rank by bg+seed       (Q1b, ~3ms)
  seed  - single-pass, rank by seed term     (pure seed response, ~3ms)
  coresp- co-rotating 15-tick response       (Q1d, ~323ms)

Hypothesis: seed/inj (single-pass) should be MORE reproducible than ref,
which would show the Q1b 0/50 is the reference's instability, not a fault
of the cheap method.

Run:  venv/Scripts/python.exe scripts/diagnose_q1e.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice
from erms_core.oscillator import Oscillator

N = 10000
F_Q, A_Q, PHI_Q, SIGMA = 500.0, 5.0, 0.0, 60.0


def one(settle):
    osc = Oscillator(dt=0.5, coupling=2.0)
    L = Lattice(n_nodes=N, k_neighbors=12, osc=osc)
    L.run(settle)
    n = len(L.f)
    kq = A_Q * np.exp(-((L.f - F_Q) / SIGMA) ** 2)
    ids = lambda idx: set(L.node_ids[i] for i in idx)

    # ref: 30-tick full-field, rank by A
    rf = L.harmonic_query({"f": F_Q, "A": A_Q, "phi": PHI_Q, "sigma": SIGMA},
                          top_k=50, max_iters=30, tol=1e-2)
    ref = set(a["node_id"] for a in rf["active_set"])

    phi = L.phi
    dphi = phi[L.dst] - phi[L.src]
    deg = np.maximum(np.bincount(L.src, minlength=n), 1).astype(float)
    bg = (np.bincount(L.src, weights=L.osc.coupling * np.cos(dphi),
                      minlength=n) / deg)
    seed = kq * np.cos(PHI_Q - phi)

    inj = ids(np.argsort(-(bg + seed))[:50])
    sd = ids(np.argsort(-seed)[:50])

    return L, ref, inj, sd


def main():
    L30, ref30, inj30, seed30 = one(30)
    L50, ref50, inj50, seed50 = one(50)

    print("══ reproducibility ladder (top-50 overlap, settle 30 vs 50) ══")
    for name, a, b in (("ref   (30-tick, by A)", ref30, ref50),
                       ("inj   (1-pass, bg+seed)", inj30, inj50),
                       ("seed  (1-pass, seed only)", seed30, seed50)):
        print(f"  {name}: {len(a & b)}/50")

    # band shape of the cheap methods (settle 30)
    print()
    print("══ band shape (median f of each top-50, seed f=500) ══")
    for name, s in (("ref", ref30), ("inj", inj30), ("seed", seed30)):
        m = np.array([L30.f[L30.node_ids.index(i)] for i in s])
        print(f"  {name:5s}: median f = {np.median(m):6.1f} Hz   "
              f"mean|f-500| = {np.mean(np.abs(m - 500)):.1f} Hz")

    # in-band node count (the true answer: the band)
    kq = A_Q * np.exp(-((L30.f - F_Q) / SIGMA) ** 2)
    for thr in (0.01, 0.10, 0.50):
        m = kq > thr * A_Q
        print(f"  in-band (kq > {thr}*A_q): {m.sum()} nodes "
              f"({100*m.mean():.1f}%), median f = {np.median(L30.f[m]):.0f} Hz")


if __name__ == "__main__":
    main()
