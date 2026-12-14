"""Grok Q1/Q2 verification diagnostics (ERMS Phase 1).

Measures, on settled fields, the four tests Grok named:
  A  dynamical address: corr(node effective tick-rate, omega(f)) + per-band table
  B  K vs dt step-size: same K at dt = 1/K, compare E and r (Wu 2026 bound)
  C  band probe vs full-field query: top-50 overlap + timings (the SLO question)
  D  full-field stopping-rule trajectory: why max_iters=30 is hit

Run:  venv/Scripts/python.exe scripts/diagnose_grok.py
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice
from erms_core.oscillator import Oscillator, TWO_PI


def _addr_test(n, osc):
    """Test A: corr(node effective tick-rate, omega(f)) on a settled field."""
    L = Lattice(n_nodes=n, k_neighbors=12, osc=osc)
    L.run(30)
    om_i = L.osc.intrinsic_omega(L.f)
    prev = L.phi.copy()
    phis = []
    for _ in range(20):
        L.tick()
        phis.append((L.phi - prev + np.pi) % TWO_PI - np.pi)
        prev = L.phi.copy()
    om_eff = np.mean(phis, axis=0)
    r = float(np.corrcoef(om_eff, om_i)[0, 1])
    print(f"  corr(omega_eff, omega(f)) = {r:.3f}")
    print(f"  omega_eff: mean={om_eff.mean():.4f}  std={om_eff.std():.4f} rad/tick")
    print(f"  omega(f):  mean={om_i.mean():.4f}  std={om_i.std():.4f} rad/tick")
    bins = np.linspace(100, 1000, 10)
    idx = np.digitize(L.f, bins) - 1
    for b in range(10):
        m = idx == b
        if m.sum():
            print(f"  band {bins[b]:6.0f}-{bins[b+1]:6.0f} Hz: "
                  f"omega_eff={om_eff[m].mean():.4f} (intrinsic {om_i[m].mean():.4f})")
    return L


def main():
    # ── A: is f still a dynamical address after settle? ───────
    print("══ A1: dynamical address test, K=1 dt=1 (n=5000, 30+20 ticks) ══")
    _addr_test(5000, Oscillator(dt=1.0, coupling=1.0))
    print()
    print("══ A2: dynamical address test, K=2 dt=0.5 (n=5000, 30+20 ticks) ══")
    _addr_test(5000, Oscillator(dt=0.5, coupling=2.0))

    # ── B: was the K=3 energy rise step-size chaos? ───────────
    print()
    print("══ B: K vs dt step-size test (n=2000, identical init, 50 ticks) ══")
    for K in (1.0, 2.0, 3.0):
        dt = 1.0 / K
        Lb = Lattice(n_nodes=2000, k_neighbors=12,
                     osc=Oscillator(dt=dt, coupling=K))
        e0 = Lb.energy()
        Lb.run(50)
        print(f"  K={K:.0f}  dt={dt:.3f}:  E0={e0:7.0f} -> E50={Lb.energy():8.1f}   "
              f"r={Lb.order():.3f}")

    # ── C: band probe vs full-field, same seed, n=10k ─────────
    print()
    print("══ C: band probe vs full-field (n=10000, K=2 dt=0.5, seed f=500 A=5 sigma=60) ══")
    Lc = Lattice(n_nodes=10000, k_neighbors=12,
                 osc=Oscillator(dt=0.5, coupling=2.0))
    Lc.run(30)
    f_q, a_q, phi_q, sigma = 500.0, 5.0, 0.0, 60.0
    kq = a_q * np.exp(-((Lc.f - f_q) / sigma) ** 2)

    t0 = time.perf_counter()
    rf = Lc.harmonic_query({"f": f_q, "A": a_q, "phi": phi_q, "sigma": sigma},
                           top_k=50, max_iters=30, tol=1e-2)
    t_full = (time.perf_counter() - t0) * 1000
    full_ids = [a["node_id"] for a in rf["active_set"]]
    st = rf["field_stats"]

    tau = 0.01 * a_q
    mask = kq > tau
    nbr = mask.copy()
    nbr[Lc.dst[mask[Lc.src]]] = True
    nbr[Lc.src[mask[Lc.dst]]] = True
    sub = nbr[Lc.src] & nbr[Lc.dst]
    s, d, kv = Lc.src[sub], Lc.dst[sub], Lc.k[sub]
    kq_c = np.where(nbr, kq, 0.0)
    print(f"  candidates: {mask.sum()} ({100*mask.mean():.1f}%)   "
          f"+neighbors: {nbr.sum()} ({100*nbr.mean():.1f}%)   "
          f"sub-edges: {int(s.size // 2)}")

    t0 = time.perf_counter()
    phi, A = Lc.phi.copy(), Lc.A.copy()
    prev, t, delta, conv = None, 30, float("inf"), False
    for t in range(1, 31):
        drive = kq_c * np.sin(phi_q - phi)
        ac = kq_c * np.cos(phi_q - phi)
        phi, A, coupler = Lc.osc.step(phi, A, Lc.f, s, d, kv, drive, ac)
        delta = (float(np.mean(np.abs(coupler - prev)))
                 if prev is not None else float("inf"))
        prev = coupler
        if delta < 1e-2:
            conv = True
            break
    t_band = (time.perf_counter() - t0) * 1000
    band_ids = [Lc.node_ids[i] for i in np.argsort(-A)[:50]]
    ov = len(set(full_ids) & set(band_ids))
    print(f"  full-field: {t_full:7.1f} ms  ticks={st['ticks']:2d}  "
          f"converged={str(st['converged']):5s}  final_delta={st['final_delta']:.4f}")
    print(f"  band probe: {t_band:7.1f} ms  ticks={t:2d}  "
          f"converged={str(conv):5s}  final_delta={delta:.4f}")
    print(f"  top-50 overlap: {ov}/50   (Jaccard {ov / (100 - ov):.3f})")

    # ── D: why does the full-field stopping rule hit 30? ──────
    print()
    print("══ D: full-field stopping-rule trajectory (all 30 deltas) ══")
    phi, A = Lc.phi.copy(), Lc.A.copy()
    deltas, prev = [], None
    for _ in range(1, 31):
        drive = kq * np.sin(phi_q - phi)
        ac = kq * np.cos(phi_q - phi)
        phi, A, coupler = Lc.osc.step(
            phi, A, Lc.f, Lc.src, Lc.dst, Lc.k, drive, ac)
        deltas.append(float(np.mean(np.abs(coupler - prev)))
                      if prev is not None else float("inf"))
        prev = coupler
    for i in range(0, 30, 4):
        row = deltas[i:i + 4]
        print("  " + "  ".join(f"{x:7.3f}" if x == x else "   inf" for x in row))


if __name__ == "__main__":
    main()
