"""Pebble (engine method) - decisive tests.

  1  read-regime sweep: K*dt in {1.5, 2, 3}, window in {60, 120} ->
     within-lattice reproducibility (two pebble drops, same lattice) to pick
     the engine default.
  2  CROSS-LATTICE reproducibility (the Phase 1 exit bar): two INDEPENDENT
     lattices (different rng_seed -> different positions/f/phases), same
     pebble -> active-set band: median f, in-band fraction. The concept must
     be the same band even when the pond is different.
  3  band vs delta ranking: which active set is more in-band and more
     reproducible? (delta = the pebble's actual mark)
  4  timing @ 10k (the deep-read cost, honest number).

Run:  venv/Scripts/python.exe scripts/diagnose_pebble.py
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice
from erms_core.oscillator import Oscillator

N = 10000
SEED = {"f": 500.0, "A": 5.0, "phi": 0.0, "sigma": 60.0}


def mk(seed_id):
    return Lattice(n_nodes=N, k_neighbors=12, rng_seed=seed_id)


def one(L, osc, window, rank):
    t0 = time.perf_counter()
    r = L.pebble(SEED, top_k=50, settle=60, drop=40, window=window,
                 read_osc=osc, rank=rank)
    ms = (time.perf_counter() - t0) * 1000
    ids = {a["node_id"] for a in r["active_set"]}
    fs = np.array([a["f"] for a in r["active_set"]])
    return ids, fs, ms, r["pattern"]


def main():
    # ── 1: read-regime sweep (within-lattice reproducibility) ──
    print("══ 1: read-regime sweep (same lattice, two pebble drops) ══")
    print("  K*dt  window   top50 overlap   active_med_f  in-band%")
    for K in (3, 4, 6):
        for W in (60, 120):
            osc = Oscillator(dt=0.5, coupling=K)
            L = mk(42)
            i1, f1, m1, p1 = one(L, osc, W, "band")
            i2, f2, m2, p2 = one(L, osc, W, "band")
            ov = len(i1 & i2)
            print(f"  {K*0.5:4.1f}  {W:6d}   {ov:3d}/50        "
                  f"{np.median(f1):8.0f} Hz   {100*p1['active_in_band_frac']:.0f}%")

    # ── 2: cross-lattice reproducibility (THE exit bar) ───────
    print()
    print("══ 2: CROSS-LATTICE reproducibility (independent ponds) ══")
    osc = Oscillator(dt=0.5, coupling=4.0)
    L_a = mk(1)
    L_b = mk(2)
    i_a, f_a, ms_a, p_a = one(L_a, osc, 120, "band")
    i_b, f_b, ms_b, p_b = one(L_b, osc, 120, "band")
    print(f"  pond A: median f = {np.median(f_a):.0f} Hz  "
          f"in-band {100*p_a['active_in_band_frac']:.0f}%  mean|f-500| "
          f"= {np.mean(np.abs(f_a - 500)):.1f} Hz")
    print(f"  pond B: median f = {np.median(f_b):.0f} Hz  "
          f"in-band {100*p_b['active_in_band_frac']:.0f}%  mean|f-500| "
          f"= {np.mean(np.abs(f_b - 500)):.1f} Hz")
    # same pebble, pond A, second drop (within-lattice at the chosen regime)
    i_a2, f_a2, _, _ = one(L_a, osc, 120, "band")
    print(f"  pond A drop1 vs drop2 overlap: {len(i_a & i_a2)}/50")

    # ── 3: band vs delta ranking ──────────────────────────────
    print()
    print("══ 3: band vs delta ranking (pond A) ══")
    i_bd, f_bd, ms_bd, p_bd = one(L_a, osc, 120, "band")
    i_dt, f_dt, ms_dt, p_dt = one(L_a, osc, 120, "delta")
    i_dt2, f_dt2, _, _ = one(L_a, osc, 120, "delta")
    print(f"  band : median f = {np.median(f_bd):.0f} Hz  in-band "
          f"{100*p_bd['active_in_band_frac']:.0f}%  self-overlap "
          f"{len(i_bd & i_a)}/50  {ms_bd:.0f} ms")
    print(f"  delta: median f = {np.median(f_dt):.0f} Hz  in-band "
          f"{100*p_dt['active_in_band_frac']:.0f}%  self-overlap "
          f"{len(i_dt & i_dt2)}/50  {ms_dt:.0f} ms")

    # ── 4: timing ─────────────────────────────────────────────
    print()
    print("══ 4: timing @ 10k (honest deep-read cost) ══")
    print(f"  pebble band  read: {ms_a:.0f} ms")
    print(f"  pebble delta read: {ms_dt:.0f} ms (baseline window extra)")


if __name__ == "__main__":
    main()
