"""Q1d: does the co-rotating frame make the harmonic query STABLE, IN-BAND, CHEAP?

Root cause from Q1b/c: the settled field is a rotating wave in the lab frame,
and its background amplitude (~1.9 everywhere) swamps the seed's in-band bump,
so "rank by A after a 30-tick transient" is a phase-snapshot jumble (0/50 vs
single-pass, and 2/50 even vs a longer settle of itself).

Fix under test: iterate in the co-rotating frame (omega_ref = mean omega).
The steady rotating wave becomes a FIXED POINT, so the seed's interference
response relative to it is stationary -> a stable, meaningful active set.

Measured:
  1  co-rot convergence: does the field actually reach a fixed point (phi
      advance and A change -> 0)? contrast with the lab-frame 1.31 plateau.
  2  response = A(seed on) - A(seed off) at the co-rot fixed point.
     - corr(response, kq): does it track the band?
     - top-50 energized (response) and top-50 |response|: median f (in-band?)
  3  reproducibility: full pipeline from settle=30 vs settle=60 -> top-50
     overlap. A true fixed point => stable pattern => high overlap.
  4  speed of the response computation @ 10k.

Run:  venv/Scripts/python.exe scripts/diagnose_q1d.py
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice
from erms_core.oscillator import Oscillator


def corot_settle(L, omega_ref, ticks):
    """Manually co-rotate the field; return (phi, A, phi_drift_tail, a_change_tail)."""
    phi, A = L.phi.copy(), L.A.copy()
    drifts, a_changes = [], []
    for _ in range(ticks):
        p0, a0 = phi, A
        phi, A, _ = L.osc.step(phi, A, L.f, L.src, L.dst, L.k,
                               omega_ref=omega_ref)
        drifts.append(float(np.max(np.abs(phi - p0))))
        a_changes.append(float(np.max(np.abs(A - a0))))
    return phi, A, drifts, a_changes


def response_at(L, phi, A, f_q, a_q, phi_q, sigma, omega_ref, seed_ticks=15):
    kq = a_q * np.exp(-((L.f - f_q) / sigma) ** 2)
    t0 = time.perf_counter()
    # seed on
    pw, aw = phi.copy(), A.copy()
    for _ in range(seed_ticks):
        pw, aw, _ = L.osc.step(
            pw, aw, L.f, L.src, L.dst, L.k,
            kq * np.sin(phi_q - pw), kq * np.cos(phi_q - pw), omega_ref)
    # seed off (background at the same fixed point)
    po, ao = phi.copy(), A.copy()
    for _ in range(seed_ticks):
        po, ao, _ = L.osc.step(po, ao, L.f, L.src, L.dst, L.k,
                               omega_ref=omega_ref)
    ms = (time.perf_counter() - t0) * 1000
    return aw - ao, kq, ms


def main():
    f_q, a_q, phi_q, sigma = 500.0, 5.0, 0.0, 60.0
    osc = Oscillator(dt=0.5, coupling=2.0)
    L = Lattice(n_nodes=10000, k_neighbors=12, osc=osc)
    L.run(20)  # brief lab settle to start near the rotating wave
    omega_mean = float(L.osc.intrinsic_omega(L.f).mean())
    print(f"omega_ref (mean intrinsic) = {omega_mean:.4f} rad/tick")

    # ── 1: co-rot convergence ─────────────────────────────────
    print()
    print("══ 1: co-rotating-frame convergence (60 ticks) ══")
    phi, A, drifts, a_changes = corot_settle(L, omega_mean, 60)
    tail = slice(-5, None)
    print(f"  max|dphi|/tick   tail: {'  '.join(f'{d:.4f}' for d in drifts[tail])}")
    print(f"  max|dA|/tick     tail: {'  '.join(f'{d:.5f}' for d in a_changes[tail])}")
    print(f"  (lab frame, for contrast, plateaued dA-delta ~1.31 and never "
          f"converged)")

    # ── 2: response at the co-rot fixed point ─────────────────
    print()
    print("══ 2: seed response at the co-rot fixed point ══")
    resp, kq, ms = response_at(L, phi, A, f_q, a_q, phi_q, sigma, omega_mean)
    print(f"  corr(response, kq) = {np.corrcoef(resp, kq)[0,1]:.3f}")
    top_e = np.argsort(-resp)[:50]      # energized
    top_a = np.argsort(-np.abs(resp))[:50]  # |response| hot spots
    for name, idx in (("energized", top_e), ("|response|", top_a)):
        medf = np.median(L.f[idx])
        print(f"  top-50 {name:9s}: median f = {medf:6.1f} Hz (seed {f_q:.0f})")

    # ── 3: reproducibility across settle length ───────────────
    print()
    print("══ 3: reproducibility (settle 30 vs 60, co-rot) ══")
    def full(settle):
        osc2 = Oscillator(dt=0.5, coupling=2.0)
        L2 = Lattice(n_nodes=10000, k_neighbors=12, osc=osc2)
        L2.run(10)
        om = float(L2.osc.intrinsic_omega(L2.f).mean())
        p2, A2, _, _ = corot_settle(L2, om, settle)
        r2, kq2, _ = response_at(L2, p2, A2, f_q, a_q, phi_q, sigma, om)
        return set(L2.node_ids[i] for i in np.argsort(-r2)[:50])

    s30 = full(30)
    s60 = full(60)
    print(f"  top-50 overlap settle30 vs settle60: {len(s30 & s60)}/50")

    # ── 4: speed ──────────────────────────────────────────────
    print()
    print("══ 4: speed ══")
    print(f"  response (15 seed ticks + 15 bg ticks) @10k: {ms:.1f} ms")
    print(f"  single-pass injection (Q1b) @10k:            ~3.0 ms")


if __name__ == "__main__":
    main()
