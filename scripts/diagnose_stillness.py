"""Stillness (substrate) read - the pebble's standing wave.

Everything before this read the SURFACE: A (amplitude, decays 10%/tick, the
wake/buoyancy). This reads the SUBSTRATE: the phase field in the co-rotating
frame. The "still points" (nodes of the standing wave) = nodes with the
smallest per-tick phase drift once the mean spin is removed. Cymatics: the
sand sits at the silent points, not the sound.

Measured:
  1  drift spread after co-rot rest  -> confirm partial (yin-yang), not fully
     still (which would erase the pattern) and not fully moving.
  2  STILLNESS reproducibility across settle lengths (30 vs 50). THE test A
     failed at (2/50). If stillness reproduces, the substrate is the stable
     layer.
  3  stillness top-50 median f WITHOUT pebble -> should be uniform/noise
     (no band until the pebble is dropped).
  4  pebble mark: stillness top-50 WITH seed on -> median f (in-band?), and
     overlap vs the no-pebble baseline (did the pebble move the stillness?).
  5  heal vs stay: seed on, then seed off, stillness top-50 -> overlap vs
     baseline (did the water heal it?) and vs the with-seed state (did the
     pebble stay?). The yin-yang question, measured.

Run:  venv/Scripts/python.exe scripts/diagnose_stillness.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice
from erms_core.oscillator import Oscillator

N = 10000
F_Q, A_Q, PHI_Q, SIGMA = 500.0, 5.0, 0.0, 60.0
MEASURE = 6  # ticks to average the co-rot drift over


def build(settle):
    osc = Oscillator(dt=0.5, coupling=2.0)
    L = Lattice(n_nodes=N, k_neighbors=12, osc=osc)
    L.run(10)          # brief lab settle
    om = float(L.osc.intrinsic_omega(L.f).mean())
    phi, A = L.phi.copy(), L.A.copy()
    for _ in range(settle):                     # rest in the co-rot frame
        phi, A, _ = L.osc.step(phi, A, L.f, L.src, L.dst, L.k,
                               omega_ref=om)
    L.phi, L.A = phi, A
    return L, om


def co_rot_drift(L, om, seed_on, kq):
    """Mean per-node |co-rot phase drift|/tick over MEASURE ticks."""
    phi, A = L.phi.copy(), L.A.copy()
    drifts = []
    drive = kq * np.sin(PHI_Q - phi) if seed_on else None
    ac = kq * np.cos(PHI_Q - phi) if seed_on else None
    for _ in range(MEASURE):
        p0 = phi
        phi, A, _ = L.osc.step(phi, A, L.f, L.src, L.dst, L.k,
                               drive, ac, omega_ref=om)
        if seed_on:
            drive = kq * np.sin(PHI_Q - phi)
            ac = kq * np.cos(PHI_Q - phi)
        drifts.append(np.abs(phi - p0))
    L.phi, L.A = phi, A
    return np.mean(drifts, axis=0)


def main():
    # ── 1 + 2: drift spread + stillness reproducibility ───────
    print("══ 1: co-rot drift spread (rest 30, no pebble) ══")
    L30, om30 = build(30)
    kq = A_Q * np.exp(-((L30.f - F_Q) / SIGMA) ** 2)
    drift = co_rot_drift(L30, om30, seed_on=False, kq=kq)
    print(f"  |co-rot dphi|/tick: mean={drift.mean():.4f}  "
          f"p10={np.quantile(drift,0.1):.4f}  p50={np.quantile(drift,0.5):.4f}  "
          f"p90={np.quantile(drift,0.9):.4f}  max={drift.max():.4f}")
    print(f"  -> spread across orders of magnitude = partial (yin-yang) "
          f"if p10<<p90; all ~0 = fully still (pattern lost)")

    L50, om50 = build(50)
    kq50 = A_Q * np.exp(-((L50.f - F_Q) / SIGMA) ** 2)
    d50 = co_rot_drift(L50, om50, seed_on=False, kq=kq50)
    still30 = set(L30.node_ids[i] for i in np.argsort(drift)[:50])
    still50 = set(L50.node_ids[i] for i in np.argsort(d50)[:50])
    print()
    print("══ 2: STILLNESS reproducibility (settle 30 vs 50, no pebble) ══")
    print(f"  top-50 still overlap: {len(still30 & still50)}/50   "
          f"(A-reference was 2/50)")

    # ── 3: stillness band shape WITHOUT pebble ────────────────
    print()
    print("══ 3: stillness top-50 median f, no pebble ══")
    m30 = np.array([L30.f[i] for i in np.argsort(drift)[:50]])
    print(f"  median f = {np.median(m30):.0f} Hz  "
          f"(no band expected -> should be ~550, the field mean)")

    # ── 4: pebble mark ────────────────────────────────────────
    print()
    print("══ 4: pebble mark (seed on, co-rot) ══")
    d_on = co_rot_drift(L30, om30, seed_on=True, kq=kq)
    still_on = set(L30.node_ids[i] for i in np.argsort(d_on)[:50])
    m_on = np.array([L30.f[i] for i in np.argsort(d_on)[:50]])
    print(f"  still top-50 median f WITH pebble = {np.median(m_on):.0f} Hz "
          f"(seed {F_Q:.0f})")
    print(f"  pebble stillness vs no-pebble stillness overlap: "
          f"{len(still_on & still30)}/50")

    # ── 5: heal vs stay ───────────────────────────────────────
    print()
    print("══ 5: heal vs stay (seed on, then off, co-rot) ══")
    # L30 is now in the seed-on rested state; turn the seed off, rest more.
    d_off = co_rot_drift(L30, om30, seed_on=False, kq=kq)
    still_off = set(L30.node_ids[i] for i in np.argsort(d_off)[:50])
    print(f"  after healing, stillness vs original no-pebble baseline: "
          f"{len(still_off & still30)}/50")
    print(f"  after healing, stillness vs the with-pebble state: "
          f"{len(still_off & still_on)}/50")
    print("  -> high vs baseline = water heals (read only)")
    print("  -> high vs with-pebble = pebble stays (write)")


if __name__ == "__main__":
    main()
