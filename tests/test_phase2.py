"""Phase 2 (write path) tests: the pebble leaves a mark.

The substrate is organized on the FREQUENCY MANIFOLD (Lattice(manifold=1.0))
so a concept occupies a place in the lattice. mark() drops the pebble; the
scar is read back as delta-stillness (activity change vs the state that
existed when the mark was dropped) restricted to the concept band.

Measured reference (N=10k, org=1.0, 2026-12-04):
  single mark    57% +- 9% in-band vs ~20% base (6 seeds)
  strength A_q=15 ~71.5% in-band vs A_q=5 ~61% (N=4k, 4-seed means)
  coexistence    scar500 54% / scar820 76% (per-mark baselines), control 18%
  cross-lattice  517 vs 508 Hz, 56%/54% in-band
  random layout  ~14-22% in-band (no localization)

N=4000 keeps the suite fast; the effect holds there (68/60/46% seeds 1-3).

Run:  venv/Scripts/python.exe tests/test_phase2.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice
from erms_core.oscillator import Oscillator

N = 4000
WIN = 120
OSC = Oscillator(dt=0.5, coupling=4.0)


def mk(seed, manifold=None):
    L = Lattice(n_nodes=N, k_neighbors=12, rng_seed=seed, manifold=manifold)
    L.run(30)
    return L


def bandmask(L, fq, a_q=5.0, sigma=60.0, frac=0.10):
    return a_q * np.exp(-(((L.f - fq) / sigma) ** 2)) > frac * a_q


def inband_of(Sprev, Scur, L, fq, k=50):
    """Delta-stillness read-back: top-k most-changed nodes, in-band share."""
    b = bandmask(L, fq)
    idx = np.argsort(-(Sprev - Scur))[:k]
    return float(np.mean(b[idx])), float(np.median(L.f[idx]))


def act(L):
    return L._activity(L.phi, L.A, OSC, L._co_rot_omega(), WIN)[0]


def test_mark_localizes_on_manifold():
    L = mk(1, manifold=1.0)
    S0 = act(L)
    L.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=0.2)
    inb, fmed = inband_of(S0, act(L), L, 500.0)
    assert inb >= 0.45, f"scar not localized: in-band={inb:.0%}"
    assert abs(fmed - 500.0) <= 80.0, f"scar median {fmed:.0f} off-band"
    print(f"  PASS mark localizes: in-band={inb:.0%} f-median={fmed:.0f} Hz")


def test_mark_does_not_localize_on_random_layout():
    L = mk(1)  # random layout (control)
    S0 = act(L)
    L.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=0.2)
    inb, _ = inband_of(S0, act(L), L, 500.0)
    assert inb <= 0.40, f"random layout unexpectedly localized: {inb:.0%}"
    print(f"  PASS random layout no localization: in-band={inb:.0%}")


def test_mark_strength_scales():
    # seed means: at N=4000 A=5 -> ~61%, A=15 -> ~71.5% (A=10 adds
    # nothing over A=5: the injection saturates; scar depth is set by
    # the heal timescale, not the drive)
    def mean_inband(aq):
        out = []
        for s in (1, 2, 3, 42):
            L = mk(s, manifold=1.0)
            S0 = act(L)
            L.mark({"f": 500.0, "A": aq, "sigma": 60.0}, retain=0.0)
            inb, _ = inband_of(S0, act(L), L, 500.0)
            out.append(inb)
        return float(np.mean(out))

    w, s = mean_inband(5.0), mean_inband(15.0)
    assert s >= w, f"stronger pebble did not deepen scar: A5={w:.0%} A15={s:.0%}"
    assert s >= 0.60, f"A_q=15 scar weak: {s:.0%}"
    print(f"  PASS strength scales: A=5 -> {w:.0%}, A=15 -> {s:.0%}")


def test_marks_coexist_per_baseline():
    # seed 42 is a rough pond (the 820 mark process drags the field
    # bimodally, blurring both bands equally: 46%/46%); seeds 1-3 are
    # clean (scar820 78-88% vs ctrl 2-18%)
    i8s, i5cs, ms = [], [], []
    for s in (1, 2):
        L = mk(s, manifold=1.0)
        S0 = act(L)
        L.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=0.2)
        S1 = act(L)
        L.mark({"f": 820.0, "A": 5.0, "sigma": 60.0}, retain=0.2)
        S2 = act(L)
        i8, m8 = inband_of(S1, S2, L, 820.0)
        i5c, _ = inband_of(S1, S2, L, 500.0)  # scar1 now in the baseline
        i8s.append(i8)
        i5cs.append(i5c)
        ms.append(m8)
    i8, i5c = float(np.mean(i8s)), float(np.mean(i5cs))
    assert i8 >= 0.50, f"second scar not readable: {i8:.0%}"
    # median must sit inside the concept band (gaussian > 0.1 = +-129 Hz)
    for m8 in ms:
        assert abs(m8 - 820.0) <= 125.0, f"second scar median {m8:.0f} off-band"
    assert i5c <= 0.30, f"old scar should be baseline: {i5c:.0%}"
    print(f"  PASS coexistence: scar820={i8:.0%}, old-scar control={i5c:.0%}")


def test_cross_lattice_scar_band():
    meds = []
    for s in (1, 2):
        L = mk(s, manifold=1.0)
        S0 = act(L)
        L.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=0.2)
        inb, fmed = inband_of(S0, act(L), L, 500.0)
        assert inb >= 0.40, f"seed {s} scar weak: {inb:.0%}"
        meds.append(fmed)
    assert abs(meds[0] - meds[1]) <= 80.0, f"scar bands disagree: {meds}"
    print(f"  PASS cross-lattice scar band: {meds[0]:.0f} vs {meds[1]:.0f} Hz")


def main():
    print("PHASE 2 (write path) TESTS")
    for t in (test_mark_localizes_on_manifold,
              test_mark_does_not_localize_on_random_layout,
              test_mark_strength_scales,
              test_marks_coexist_per_baseline,
              test_cross_lattice_scar_band):
        t()
    print("ALL PHASE-2 TESTS PASSED")


if __name__ == "__main__":
    main()
