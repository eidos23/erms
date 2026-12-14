"""WRITE PATH v3: retrieval test (multi-pond, with sham control).

Question: does a stored mark (pebble at the bottom, retain=0.2) make the
pebble read SHARPER at the stored f, and leave other f unchanged?

  main (6 ponds):  unmarked reads (500, 820)  vs  mark(500) then reads
                   (500, 820). Within each marked pond the 820 read is
                   the regime-matched null.
  sham (3 ponds):  mark(820) then reads (500, 820) -> the SHARPENED read
                   must move to 820, not stay at 500.

metric: med_still = median stillness of the pebble active set (least-still
in-band nodes). Lower = the read found a sharper, more-active core.

Run:  venv/Scripts/python.exe scripts/diagnose_mark3.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice

N = 10000
RETAIN = 0.2


def mk(seed_id):
    L = Lattice(n_nodes=N, k_neighbors=12, rng_seed=seed_id)
    L.run(30)
    return L


def reads(L, fqs=(500.0, 820.0)):
    out = {}
    for fq in fqs:
        r = L.pebble({"f": fq, "A": 5.0, "sigma": 60.0}, top_k=50)
        out[fq] = float(np.median([a["stillness"] for a in r["active_set"]]))
    return out


def main():
    print("== main: mark(500) -> sharpened read at 500 only? ==")
    rows = []
    for s in (1, 2, 3, 4, 5, 6):
        Lu = mk(s)
        ru = reads(Lu)
        Lm = mk(s)
        Lm.mark({"f": 500.0, "A": 5.0, "sigma": 60.0}, retain=RETAIN)
        rm = reads(Lm)
        rows.append((s, ru, rm))
        print(f"  seed {s}: unmarked 500={ru[500.0]:.3f} 820={ru[820.0]:.3f} | "
              f"marked 500={rm[500.0]:.3f} 820={rm[820.0]:.3f}")

    u500 = np.array([r[1][500.0] for r in rows])
    u820 = np.array([r[1][820.0] for r in rows])
    m500 = np.array([r[2][500.0] for r in rows])
    m820 = np.array([r[2][820.0] for r in rows])
    d_main = float(np.mean(u500 - m500))          # sharpening at stored f
    d_null = float(np.mean(u820 - m820))          # regime-matched null
    print(f"  mean differential: stored-500 sharpening = {d_main:+.4f}   "
          f"null-820 = {d_null:+.4f}   "
          f"ratio = {abs(d_main)/max(abs(d_null),1e-9):.1f}x")
    print(f"  marked-pond within-pond gap (820-500): "
          f"unmarked {np.mean(u820-u500):+.4f}  vs  marked {np.mean(m820-m500):+.4f}")

    print()
    print("== sham: mark(820) -> sharpening must move to 820 ==")
    shams = []
    for s in (9, 10, 11):
        Ls = mk(s)
        rs = reads(Ls)
        Ls.mark({"f": 820.0, "A": 5.0, "sigma": 60.0}, retain=RETAIN)
        rsh = reads(Ls)
        shams.append((rs, rsh))
        print(f"  seed {s}: unmarked 500={rs[500.0]:.3f} 820={rs[820.0]:.3f} | "
              f"sham820 500={rsh[500.0]:.3f} 820={rsh[820.0]:.3f}")
    sd_sham = float(np.mean([a[500.0] - b[500.0] for a, b in shams]))
    sd_null = float(np.mean([a[820.0] - b[820.0] for a, b in shams]))
    print(f"  mean differential: stored-820 sharpening = {sd_null:+.4f}   "
          f"null-500 = {sd_sham:+.4f}")
    print()
    print("verdict: sharpening must track the stored f (main 500, sham 820)")


if __name__ == "__main__":
    main()
