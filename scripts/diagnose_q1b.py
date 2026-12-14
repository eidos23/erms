"""Q1 final measurement: is the seed-driven STEADY-STATE injection profile a
faithful, single-pass (O(M)) surrogate for the 30-iteration full-field query?

The settled field is a stationary rotating wave in its co-rotating frame, so
the amplitude relaxes to A* = (alpha/lambda) * injection, with
injection_i = K*mean_j cos(phi_j-phi_i)  [background, O(M)]
            + kq_i * cos(phi_q - phi_i)  [seed, O(N)].

If ranking by injection reproduces the 30-tick full-field top-50, the query
is one vectorized pass over all edges (~12 ms @ 10k) with full faithfulness.

Run:  venv/Scripts/python.exe scripts/diagnose_q1b.py
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice
from erms_core.oscillator import Oscillator


def main():
    n = 10000
    osc = Oscillator(dt=0.5, coupling=2.0)
    Lc = Lattice(n_nodes=n, k_neighbors=12, osc=osc)
    Lc.run(30)
    f_q, a_q, phi_q, sigma = 500.0, 5.0, 0.0, 60.0
    kq = a_q * np.exp(-((Lc.f - f_q) / sigma) ** 2)

    # reference: 30-tick full-field, rank by A
    t0 = time.perf_counter()
    rf = Lc.harmonic_query({"f": f_q, "A": a_q, "phi": phi_q, "sigma": sigma},
                           top_k=50, max_iters=30, tol=1e-2)
    t_ref = (time.perf_counter() - t0) * 1000
    ref_ids = [a["node_id"] for a in rf["active_set"]]

    phi = Lc.phi
    dphi = phi[Lc.dst] - phi[Lc.src]
    deg = np.maximum(np.bincount(Lc.src, minlength=n), 1).astype(float)
    t0 = time.perf_counter()
    bg = (np.bincount(Lc.src, weights=osc.coupling * np.cos(dphi),
                      minlength=n) / deg)          # O(M) background
    seed = kq * np.cos(phi_q - phi)                # O(N) seed
    inj = bg + seed
    t_inj = (time.perf_counter() - t0) * 1000

    def top(score, exclude_bg=False):
        s = score.copy()
        if exclude_bg:
            s = s - bg  # seed-only
        return [Lc.node_ids[i] for i in np.argsort(-s)[:50]]

    ov_inj = len(set(ref_ids) & set(top(inj)))
    ov_seed = len(set(ref_ids) & set(top(seed)))
    # also: what if we keep the background as a constant offset? it does not
    # change the *relative* ranking only if it were uniform; measure both.
    print(f"reference 30-tick full-field: {t_ref:7.1f} ms")
    print(f"single-pass injection profile: {t_inj:7.3f} ms  (bg O(M) + seed O(N))")
    print(f"  overlap injection(bg+seed) vs ref: {ov_inj}/50")
    print(f"  overlap seed-only           vs ref: {ov_seed}/50")

    # median f of each ranked set (band selectivity sanity)
    for name, ids in (("ref", ref_ids), ("inj", top(inj)), ("seed", top(seed))):
        m = np.array([Lc.f[Lc.node_ids.index(i)] for i in ids])
        print(f"  {name:4s} active-set median f = {np.median(m):6.1f} Hz "
              f"(seed f={f_q:.0f})")


if __name__ == "__main__":
    main()
