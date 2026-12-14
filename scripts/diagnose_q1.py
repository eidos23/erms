"""Q1 decisive test: band-only probe (no neighbor expansion) vs full field.

Also tests whether omega_ref = field lock rate makes the stopping rule
actually converge (Test D showed delta plateaus at ~1.31 under a constant
seed drive in the lab frame).

Run:  venv/Scripts/python.exe scripts/diagnose_q1.py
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
    lock_rate = float(Lc.osc.dt * Lc.osc.intrinsic_omega(Lc.f).mean())
    print(f"field lock rate (measured A-test): {0.0865:.4f} rad/tick; "
          f"dt*mean(omega(f)) = {lock_rate:.4f} rad/tick")

    # ── full-field reference (lab frame) ──────────────────────
    t0 = time.perf_counter()
    rf = Lc.harmonic_query({"f": f_q, "A": a_q, "phi": phi_q, "sigma": sigma},
                           top_k=50, max_iters=30, tol=1e-2)
    t_full = (time.perf_counter() - t0) * 1000
    full_ids = [a["node_id"] for a in rf["active_set"]]
    st = rf["field_stats"]

    # ── band-only probe, lab frame ────────────────────────────
    mask = kq > 0.01 * a_q
    sub = mask[Lc.src] & mask[Lc.dst]
    s, d, kv = Lc.src[sub], Lc.dst[sub], Lc.k[sub]
    kq_c = np.where(mask, kq, 0.0)

    def probe(omega_ref):
        t0 = time.perf_counter()
        phi, A = Lc.phi.copy(), Lc.A.copy()
        prev, t, delta, conv = None, 30, float("inf"), False
        traj = []
        for t in range(1, 31):
            drive = kq_c * np.sin(phi_q - phi)
            ac = kq_c * np.cos(phi_q - phi)
            phi, A, coupler = Lc.osc.step(
                phi, A, Lc.f, s, d, kv, drive, ac, omega_ref)
            delta = (float(np.mean(np.abs(coupler - prev)))
                     if prev is not None else float("inf"))
            prev = coupler
            traj.append(delta)
            if delta < 1e-2:
                conv = True
                break
        dt_ms = (time.perf_counter() - t0) * 1000
        ids = [Lc.node_ids[i] for i in np.argsort(-A)[:50]]
        return dt_ms, t, delta, conv, ids, traj

    t_band, tb, db, cb, band_ids, traj_lab = probe(0.0)
    ov = len(set(full_ids) & set(band_ids))
    print(f"  subgraph: nodes {mask.sum()} ({100 * mask.mean():.1f}%), "
          f"undirected edges {int(s.size // 2)} ({100 * s.size / Lc.src.size:.1f}%)")
    print(f"  full-field (lab): {t_full:7.1f} ms  ticks={st['ticks']} "
          f"conv={st['converged']}")
    print(f"  band-only  (lab): {t_band:7.1f} ms  ticks={tb} conv={cb} "
          f"final_delta={db:.4f}")
    print(f"  top-50 overlap: {ov}/50  (Jaccard {ov / (100 - ov):.3f})")
    print(f"  lab-frame delta traj (every 5th): "
          + "  ".join(f"{x:.3f}" for x in traj_lab[::5]))

    # ── band-only probe, co-rotating frame ────────────────────
    t_co, tc, dc, cc, co_ids, traj_co = probe(lock_rate)
    ov2 = len(set(full_ids) & set(co_ids))
    print(f"  band-only (co-rot, omega_ref={lock_rate:.4f}): "
          f"{t_co:7.1f} ms  ticks={tc} conv={cc} final_delta={dc:.6f}")
    print(f"  overlap vs full-field: {ov2}/50")
    print(f"  co-rot delta traj: "
          + "  ".join(f"{x:.4f}" for x in traj_co[::3])
          + (f" ... {traj_co[-1]:.6f}" if len(traj_co) > 10 else ""))


if __name__ == "__main__":
    main()
