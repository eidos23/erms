"""Stillness v2 - the sand is a TIME-AVERAGE, not a snapshot.

v1 averaged 6 ticks of drift: noise, 0/50 reproducibility. v2:
  - long activity window (W=150 co-rot ticks), per-node linear detrend,
    activity_i = std of the residual = node's oscillation amplitude
  - sand top-k = LOWEST activity (cymatic nodes: the still points)

Tests:
  1  WITHIN-POND reproducibility: two back-to-back windows on the same
     rested pond -> sand top-50/500 overlap. (v1's rest30-vs-50 was 0/50)
  2  K-SWEEP: K in {2,4,8}, dt=1/K (Wu 2026 keeps K*dt=1 stable). Does a
     stronger lock make the pond stiller AND the sand more reproducible?
     (the 'make the pond rest' axis)
  3  sand shape, no pebble: median f (null ~550), spatial clustering
     (in-degree within sand set vs random) -> is the pattern real structure?
  4  PEBBLE MARK: drop seed 500Hz, co-rot 40 ticks, measure window ->
     sand top-50 median f (in-band?), overlap vs no-pebble sand.
  5  STAY VS HEAL: after pebble, remove seed, rest 80 ticks, measure ->
     sand vs pebble-state (stays?) vs baseline (heals?).

Run:  venv/Scripts/python.exe scripts/diagnose_stillness2.py
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice
from erms_core.oscillator import Oscillator

N = 10000
F_Q, A_Q, PHI_Q, SIGMA = 500.0, 5.0, 0.0, 60.0
W = 150          # activity window length (co-rot ticks)
REST = 60        # initial rest before measuring


def build(K, seed=42, dt=0.5):
    """K = coupling strength, dt = step. K*dt = coupling per step (Wu 2026:
    keep <=~2 for stable lock of the discrete map)."""
    osc = Oscillator(dt=dt, coupling=K)
    L = Lattice(n_nodes=N, k_neighbors=12, osc=osc, rng_seed=seed)
    L.run(10)
    om = float(L.osc.intrinsic_omega(L.f).mean())
    for _ in range(REST):
        L.phi, L.A, _ = L.osc.step(L.phi, L.A, L.f, L.src, L.dst,
                                   L.k, omega_ref=om)
    return L, om


def activity(L, om, seed_on, ticks=W):
    """Per-node oscillation amplitude in the co-rot frame over `ticks`.

    phi recorded each tick; per-node linear trend removed; activity = std
    of the residual (the oscillation about the trend).
    """
    kq = A_Q * np.exp(-((L.f - F_Q) / SIGMA) ** 2)
    phi, A = L.phi.copy(), L.A.copy()
    traj = np.empty((ticks, N), dtype=np.float32)
    for t in range(ticks):
        if seed_on:
            phi, A, _ = L.osc.step(
                phi, A, L.f, L.src, L.dst, L.k,
                kq * np.sin(PHI_Q - phi), kq * np.cos(PHI_Q - phi),
                omega_ref=om)
        else:
            phi, A, _ = L.osc.step(phi, A, L.f, L.src, L.dst, L.k,
                                   omega_ref=om)
        traj[t] = phi
    L.phi, L.A = phi, A
    # per-node linear detrend: residual = traj - (slope*t + intercept)
    t = np.arange(ticks, dtype=np.float32)[:, None]
    mean = traj.mean(axis=0)
    slope = (traj - mean).T @ (t - t.mean()) / ((t - t.mean()) ** 2).sum()
    slope = slope.reshape(-1)
    resid = (traj - mean[None, :] - (t - t.mean()) * slope[None, :])
    return resid.std(axis=0)


def main():
    # ── 1 + 2: K-sweep, within-pond reproducibility ───────────
    print(f"══ 1+2: within-pond sand reproducibility (W={W}) ══")
    print("   K    K*dt   act_p50   act_p90  top50  top500")
    for K in (2, 4, 6, 8):
        L, om = build(K)
        a1 = activity(L, om, seed_on=False)
        a2 = activity(L, om, seed_on=False)   # next window, same pond
        s50a = set(L.node_ids[i] for i in np.argsort(a1)[:50])
        s50b = set(L.node_ids[i] for i in np.argsort(a2)[:50])
        s500a = set(L.node_ids[i] for i in np.argsort(a1)[:500])
        s500b = set(L.node_ids[i] for i in np.argsort(a2)[:500])
        print(f"   {K:2d}  {K*0.5:5.2f}  {np.quantile(a1,0.5):7.4f}  "
              f"{np.quantile(a1,0.9):7.4f}  "
              f"{len(s50a & s50b):4d}/50  {len(s500a & s500b):4d}/500")

    # ── 3: sand shape at K=4 (best lock so far?) ──────────────
    print()
    print("══ 3: sand shape, no pebble (K=4, first window) ══")
    L, om = build(4)
    base = activity(L, om, seed_on=False)
    s500 = np.argsort(base)[:500]
    medf = np.median(L.f[s500])
    # spatial clustering: fraction of edges whose both endpoints in sand set
    in_s = np.zeros(N, dtype=bool)
    in_s[s500] = True
    frac = float((in_s[L.src] & in_s[L.dst]).mean())
    rand = np.zeros(N, dtype=bool)
    rand[np.random.default_rng(0).choice(N, 500, replace=False)] = True
    frac_rand = float((rand[L.src] & rand[L.dst]).mean())
    print(f"  sand-500 median f = {medf:.0f} Hz (null ~550)")
    print(f"  in-sand edge fraction = {frac:.3f} (random {frac_rand:.3f}) "
          f"-> cluster x{frac/max(frac_rand,1e-9):.1f}")

    # ── 4: pebble mark ────────────────────────────────────────
    print()
    print("══ 4: pebble mark (seed 500Hz on, co-rot 40 ticks, K=4) ══")
    kq = A_Q * np.exp(-((L.f - F_Q) / SIGMA) ** 2)
    for _ in range(40):
        L.phi, L.A, _ = L.osc.step(
            L.phi, L.A, L.f, L.src, L.dst, L.k,
            kq * np.sin(PHI_Q - L.phi), kq * np.cos(PHI_Q - L.phi),
            omega_ref=om)
    on = activity(L, om, seed_on=False)      # measure in the pebbled state
    s_on50 = np.argsort(on)[:50]
    base_s50 = np.argsort(base)[:50]
    print(f"  sand-50 WITH pebble: median f = {np.median(L.f[s_on50]):.0f} Hz")
    print(f"  overlap vs no-pebble sand-50: "
          f"{len(set(map(L.node_ids.__getitem__, s_on50)) & set(map(L.node_ids.__getitem__, base_s50)))}/50")

    # ── 5: stay vs heal ───────────────────────────────────────
    print()
    print("══ 5: stay vs heal (seed off, rest 80, K=4) ══")
    for _ in range(80):
        L.phi, L.A, _ = L.osc.step(L.phi, L.A, L.f, L.src, L.dst,
                                   L.k, omega_ref=om)
    off = activity(L, om, seed_on=False)
    s_off50 = np.argsort(off)[:50]
    vs_on = len(set(map(L.node_ids.__getitem__, s_off50))
               & set(map(L.node_ids.__getitem__, s_on50)))
    vs_base = len(set(map(L.node_ids.__getitem__, s_off50))
                 & set(map(L.node_ids.__getitem__, base_s50)))
    print(f"  healed state vs pebble state: {vs_on}/50  (stays)")
    print(f"  healed state vs baseline:     {vs_base}/50  (heals)")


if __name__ == "__main__":
    main()
