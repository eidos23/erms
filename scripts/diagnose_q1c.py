"""Q1c: is the 0/50 overlap real physics or an id-format bug?

1  id sanity: are ref_ids and inj_ids the same type/format, members of the
   same id universe? (if not, 0/50 is a tautology, not physics)
2  A-landscape: sorted A (reference 30-tick) and sorted injection (single-pass)
   at ranks 1/10/50/100/500/1000/5000 -> cliff (stable top-k) or plain (near-ties)
3  in-band pool: how many nodes are in-band, and how flat is A within them
4  reference self-stability: does the 30-tick query's top-50 even survive a
   longer settle (30 -> 50 ticks)? a moving target is not a good reference
5  driver: does the reference rank by background coherence (bg), seed, or kq?

Run:  venv/Scripts/python.exe scripts/diagnose_q1c.py
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice
from erms_core.oscillator import Oscillator


def build(settle):
    osc = Oscillator(dt=0.5, coupling=2.0)
    L = Lattice(n_nodes=10000, k_neighbors=12, osc=osc)
    L.run(settle)
    return L


def query_profile(L, f_q, a_q, phi_q, sigma):
    kq = a_q * np.exp(-((L.f - f_q) / sigma) ** 2)
    rf = L.harmonic_query({"f": f_q, "A": a_q, "phi": phi_q, "sigma": sigma},
                          top_k=50, max_iters=30, tol=1e-2)
    ref_ids = [a["node_id"] for a in rf["active_set"]]
    phi = L.phi
    dphi = phi[L.dst] - phi[L.src]
    deg = np.maximum(np.bincount(L.src, minlength=len(L.f)), 1).astype(float)
    bg = (np.bincount(L.src, weights=L.osc.coupling * np.cos(dphi),
                      minlength=len(L.f)) / deg)
    seed = kq * np.cos(phi_q - phi)
    inj = bg + seed
    return kq, bg, seed, inj, ref_ids, rf


def main():
    f_q, a_q, phi_q, sigma = 500.0, 5.0, 0.0, 60.0
    L = build(30)
    kq, bg, seed, inj, ref_ids, rf = query_profile(L, f_q, a_q, phi_q, sigma)
    n = len(L.f)

    # 1 ── id sanity ───────────────────────────────────────────
    all_ids = set(L.node_ids)
    inj_ids = [L.node_ids[i] for i in np.argsort(-inj)[:50]]
    print("══ 1: id sanity ══")
    print(f"  node_ids type: {type(L.node_ids[0]).__name__}  sample={L.node_ids[0]!r}")
    print(f"  ref  id type: {type(ref_ids[0]).__name__}  sample={ref_ids[0]!r}")
    print(f"  inj  id type: {type(inj_ids[0]).__name__}  sample={inj_ids[0]!r}")
    print(f"  ref ids in universe: {sum(i in all_ids for i in ref_ids)}/50")
    print(f"  inj ids in universe: {sum(i in all_ids for i in inj_ids)}/50")

    # 2 ── A-landscape ─────────────────────────────────────────
    print()
    print("══ 2: A-landscape (sorted descending) ══")
    # actual reference A after 30 ticks: recompute ranking from the query dynamics
    phi, A = L.phi.copy(), L.A.copy()
    for _ in range(30):
        drive = kq * np.sin(phi_q - phi)
        ac = kq * np.cos(phi_q - phi)
        phi, A, _ = L.osc.step(phi, A, L.f, L.src, L.dst, L.k, drive, ac)
    a_ref = -np.sort(-A)
    a_inj = -np.sort(-inj)
    ranks = [1, 10, 50, 100, 500, 1000, 5000]
    print("  rank   refA(30t)   inj(1p)   gap_ref   gap_inj")
    for r in ranks:
        gr = A[r-1] - A[r] if r < n else float("nan")
        gi = inj[r-1] - inj[r] if r < n else float("nan")
        print(f"  {r:5d}  {a_ref[r-1]:9.5f}  {a_inj[r-1]:9.5f}  {gr:8.6f}  {gi:8.6f}")

    # 3 ── in-band pool ────────────────────────────────────────
    print()
    print("══ 3: in-band pool ══")
    inb = kq > 0.01 * a_q
    print(f"  nodes with kq > 0.01*A_q: {inb.sum()} ({100*inb.mean():.1f}%)")
    print(f"  A_inj within in-band:  median={np.median(inj[inb]):.5f}  "
          f"p90={np.quantile(inj[inb],0.9):.5f}  max={inj[inb].max():.5f}")
    print(f"  A_inj out-of-band:     median={np.median(inj[~inb]):.5f}  "
          f"max={inj[~inb].max():.5f}")

    # 4 ── reference self-stability (30 vs 50 settle) ──────────
    print()
    print("══ 4: reference self-stability (settle 30 vs 50) ══")
    L50 = build(50)
    _, _, _, _, ref50, _ = query_profile(L50, f_q, a_q, phi_q, sigma)
    ov_self = len(set(ref_ids) & set(ref50))
    print(f"  top-50 overlap settle30 vs settle50: {ov_self}/50")

    # 5 ── what drives the reference ranking? ──────────────────
    print()
    print("══ 5: reference A drivers (corr over all nodes) ══")
    print(f"  corr(refA, bg)    = {np.corrcoef(A, bg)[0,1]:.3f}")
    print(f"  corr(refA, seed)  = {np.corrcoef(A, seed)[0,1]:.3f}")
    print(f"  corr(refA, kq)    = {np.corrcoef(A, kq)[0,1]:.3f}")


if __name__ == "__main__":
    main()
