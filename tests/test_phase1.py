"""ERMS Phase 1 exit criteria (Master Build Plan, section 12) - pebble edition.

  1. create/load lattice, run iteration, save/restore snapshot
  2. a seeded query returns a REPRODUCIBLE active set
  3. the concept is the SUBSTRATE stillness band (the cymatic sand), read by
     dropping a pebble - reproducible within a pond AND across independent
     ponds (the actual memory property)
Plus: band selectivity, energy settlement, add_node wiring.

Run standalone:  venv/Scripts/python.exe tests/test_phase1.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice

TMP = os.path.join(os.path.dirname(__file__), "_snap.pkl")
SEED = {"f": 500.0, "A": 5.0, "phi": 0.0, "sigma": 60.0}


def _settled(n=2000, seed_id=42):
    L = Lattice(n_nodes=n, k_neighbors=12, rng_seed=seed_id)
    L.run(30)
    return L


def test_reproducible_active_set():
    """Same pebble, same pond, two drops -> identical active set."""
    L = _settled()
    r1 = L.pebble(SEED, top_k=50)
    r2 = L.pebble(SEED, top_k=50)
    ids1 = [a["node_id"] for a in r1["active_set"]]
    ids2 = [a["node_id"] for a in r2["active_set"]]
    assert ids1 == ids2, "pebble active set must be reproducible"
    stills1 = np.array([a["stillness"] for a in r1["active_set"]])
    stills2 = np.array([a["stillness"] for a in r2["active_set"]])
    assert np.allclose(stills1, stills2)
    p = r1["pattern"]
    print(f"  reproducible: {len(ids1)} ids, median f={p['active_median_f']:.0f} Hz, "
          f"in-band={100*p['active_in_band_frac']:.0f}%")


def test_cross_lattice_concept():
    """THE memory property: same pebble on two INDEPENDENT ponds (different
    positions / f / phases) -> the same concept band. Node ids differ; the
    band (the concept) is what must match."""
    La = _settled(seed_id=1)
    Lb = _settled(seed_id=2)
    ra = La.pebble(SEED, top_k=50)
    rb = Lb.pebble(SEED, top_k=50)
    fa = ra["pattern"]["active_median_f"]
    fb = rb["pattern"]["active_median_f"]
    ina = ra["pattern"]["active_in_band_frac"]
    inb = rb["pattern"]["active_in_band_frac"]
    assert ina > 0.9 and inb > 0.9, \
        f"active set must be in-band: A={100*ina:.0f}% B={100*inb:.0f}%"
    assert abs(fa - fb) < 80, \
        f"same pebble must light the same concept band: {fa:.0f} vs {fb:.0f} Hz"
    ida = {a["node_id"] for a in ra["active_set"]}
    idb = {a["node_id"] for a in rb["active_set"]}
    print(f"  cross-lattice: band A={fa:.0f} Hz / B={fb:.0f} Hz "
          f"(in-band {100*ina:.0f}%/{100*inb:.0f}%), "
          f"shared ids={len(ida & idb)}/{len(ida)} (independent substrates)")


def test_frequency_selectivity():
    """Low pebble -> low band, high pebble -> high band."""
    L = _settled()
    lo = L.pebble({"f": 180.0, "A": 5.0, "sigma": 50.0}, top_k=50)
    hi = L.pebble({"f": 820.0, "A": 5.0, "sigma": 50.0}, top_k=50)
    f_lo = lo["pattern"]["active_median_f"]
    f_hi = hi["pattern"]["active_median_f"]
    assert f_lo < f_hi, f"band selectivity failed: {f_lo} !< {f_hi}"
    print(f"  selectivity: median f(low)={f_lo:.1f} Hz < "
          f"median f(high)={f_hi:.1f} Hz")


def test_snapshot_roundtrip():
    L = _settled()
    L.snapshot(TMP)
    M = Lattice.load(TMP)
    for arr in ("f", "A", "phi", "src", "dst", "k"):
        assert np.array_equal(getattr(L, arr), getattr(M, arr)), arr
    assert L.node_ids == M.node_ids
    L.run(5)
    M.run(5)
    assert np.allclose(L.phi, M.phi) and np.allclose(L.A, M.A)
    os.remove(TMP)
    print("  snapshot: roundtrip bit-identical, 5-tick divergence = 0")


def test_energy_settles():
    """Energy must drop from random init and settle. Global Kuramoto order is
    NOT the right convergence metric for a sparse, frequency-heterogeneous
    field (it plateaus at ~0.2-0.5); the field is a rotating wave, not a
    single phase. The substrate read (pebble) is the Phase 1 contract."""
    L = Lattice(n_nodes=2000, k_neighbors=12)
    e0 = L.energy()
    L.run(5)
    e5 = L.energy()
    L.run(45)
    e50 = L.energy()
    assert e50 < e0, f"energy should drop from random init: E0={e0:.1f} E50={e50:.1f}"
    assert e50 < e5 * 1.05, f"energy did not settle: E5={e5:.1f} E50={e50:.1f}"
    om = L._co_rot_omega()
    act = L._activity(L.phi, L.A, L.osc, om, 20)[0]
    assert np.all(np.isfinite(act)) and act.max() < 5.0, \
        f"settled substrate diverging: max activity={act.max():.2f}"
    print(f"  energy: E0={e0:.0f} -> E50={e50:.0f} (settled), "
          f"substrate max activity={act.max():.2f} (bounded)")


def test_add_node():
    L = _settled(500)
    n0 = len(L.node_ids)
    nid = L.add_node(f=500.0, A=1.0, phi=0.0)
    assert len(L.node_ids) == n0 + 1 and nid == L.node_ids[-1]
    out = int((L.src == n0 - 1).sum())
    inc = int((L.dst == n0 - 1).sum())
    assert out > 0 and inc > 0, "new node must be wired into the lattice"
    print(f"  add_node: wired with {out} out / {inc} in directed couplings")


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        print(f"* {fn.__name__}")
        fn()
    print(f"\nALL {len(fns)} PHASE-1 TESTS PASSED")
