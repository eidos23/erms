"""WRITE PATH v2: the pebble is the thing (retain sweep).

v1 found: with retain=0 the imprint washes out (delta buried under the
borderline-chaotic noise floor). The user's metaphor: the pebble stays at
the BOTTOM of the pond. So mark(retain=r) keeps a quiet standing hum
(r*kq) in the band after the wake heals.

  1  retain sweep {0.0, 0.1, 0.2, 0.5}: does the band keep a sustained
     activity (co-rot) level above out-of-band, readable without any
     delta baseline? Plus the surface tell (A_band vs A_out).
  2  coexistence at best retain: marks 500 + 820 both hum, each readable
     in its own band.
  3  cross-lattice: two ponds, same mark -> same stored hum band.
  4  survival: hum survives further live evolution (run(30)) and extra
     healing (240 more ticks).
  5  retrieval: a marked pond's pebble read at the stored f is
     distinguishable from an unmarked pond's read (the stored concept
     changes the read).

Run:  venv/Scripts/python.exe scripts/diagnose_mark.py
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice
from erms_core.oscillator import Oscillator

N = 10000
WIN = 120


def mk(seed_id):
    L = Lattice(n_nodes=N, k_neighbors=12, rng_seed=seed_id)
    L.run(30)
    return L


def bandmask(L, fq, a_q=5.0, sigma=60.0, frac=0.10):
    return a_q * np.exp(-(((L.f - fq) / sigma) ** 2)) > frac * a_q


def humread(L, osc, om):
    """Sustained co-rot activity of the LIVE field (no delta baseline)."""
    return L._activity(L.phi, L.A, osc, om, WIN)[0]


def humstats(L, osc, om, fq):
    S = humread(L, osc, om)
    b = bandmask(L, fq)
    return {
        "S_in": float(np.median(S[b])),
        "S_out": float(np.median(S[~b])),
        "ratio": float(np.median(S[b]) / max(np.median(S[~b]), 1e-9)),
        "A_in": float(np.median(L.A[b])),
        "A_out": float(np.median(L.A[~b])),
    }


def main():
    osc = Oscillator(dt=0.5, coupling=4.0)

    # unmarked reference pond (same seed as the sweep ponds)
    Lr = mk(42)
    ref = humstats(Lr, osc, Lr._co_rot_omega(), 500.0)
    print(f"unmarked reference: hum ratio (in/out) 500-band = "
          f"{ref['ratio']:.2f}  (A_in={ref['A_in']:.3f})\n")

    print("== 1: retain sweep (mark 500, heal 120, read the hum) ==")
    print("  retain   hum ratio in/out   A_in  A_out   vs unmarked")
    for r in (0.0, 0.1, 0.2, 0.5):
        L = mk(42)
        om = L._co_rot_omega()
        L.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=r)
        h = humstats(L, osc, om, 500.0)
        print(f"  {r:4.1f}    {h['ratio']:6.2f}         "
              f"{h['A_in']:.3f}  {h['A_out']:.3f}   x{h['ratio']/ref['ratio']:.1f}")

    R = 0.2  # candidate operating point (revisit if sweep says otherwise)
    print(f"\n== 2: coexistence at retain={R} (500 + 820) ==")
    L = mk(7)
    om = L._co_rot_omega()
    L.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=R)
    h5 = humstats(L, osc, om, 500.0)
    L.mark({"f": 820.0, "A": 5.0, "sigma": 60.0}, retain=R)
    h5b = humstats(L, osc, om, 500.0)
    h8 = humstats(L, osc, om, 820.0)
    print(f"  after 500          : 500-band ratio={h5['ratio']:.2f}")
    print(f"  after 500+820      : 500-band ratio={h5b['ratio']:.2f}  "
          f"820-band ratio={h8['ratio']:.2f}")

    print(f"\n== 3: cross-lattice at retain={R} (same mark 500) ==")
    for tag, sid in (("pond A", 1), ("pond B", 2)):
        L = mk(sid)
        om = L._co_rot_omega()
        L.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=R)
        h = humstats(L, osc, om, 500.0)
        print(f"  {tag}: 500-band hum ratio={h['ratio']:.2f}  "
              f"(A_in={h['A_in']:.3f})")

    print(f"\n== 4: survival at retain={R} (live run(30) + heal(240)) ==")
    L = mk(42)
    om = L._co_rot_omega()
    L.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=R)
    h0 = humstats(L, osc, om, 500.0)
    L.run(30)
    for _ in range(240):
        L.phi, L.A, _ = osc.step(L.phi, L.A, L.f, L.src, L.dst, L.k,
                                 omega_ref=om)
    h1 = humstats(L, osc, om, 500.0)
    print(f"  right after mark   : ratio={h0['ratio']:.2f}")
    print(f"  after 30 live + 240 heal: ratio={h1['ratio']:.2f}  "
          f"(x{h1['ratio']/h0['ratio']:.2f} of fresh)")

    print(f"\n== 5: retrieval (marked vs unmarked pebble read @ 500/820) ==")
    Lm = mk(42)
    Lm.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=R)
    for tag, Lx in (("unmarked", Lr), ("marked-500", Lm)):
        row = []
        for fq in (500.0, 820.0):
            t0 = time.perf_counter()
            rr = Lx.pebble({"f": fq, "A": 5.0, "sigma": 60.0}, top_k=50)
            dt = (time.perf_counter() - t0) * 1000
            st = np.median([a["stillness"] for a in rr["active_set"]])
            row.append(f"f{fq:.0f}: med_still={st:.3f} "
                       f"({dt:.0f} ms)")
        print(f"  {tag:10s}: " + "   ".join(row))


if __name__ == "__main__":
    main()
