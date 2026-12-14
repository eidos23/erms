"""SELFLOOP: the body persists, wakes, and beats between talks.

The cymatic substrate only lived in RAM during diagnostics. selfloop is the
wiring that makes it a place:

  tick   load body from disk (or grow one), advance N ticks, persist,
         log a pulse (global activity + band A at every known mark)
  mark   load, drop a pebble (A=5, sigma=60, retain=0.2), persist,
         append to the manifest (f -> meaning ledger)
  read   load, pebble-read a frequency: is there a scar here?
  state  who/what is in the pond: pond file, manifest, pulse tail

Layout (local-first, no cloud):
  data/self_pond.pkl    the body        (gitignored, 2 MB)
  self/self_marks.json  the ledger      (tracked — f -> concept)
  self/pulse_log.jsonl  the heartbeat   (tracked — one line per tick run)

The body is the pond; the ledger is the names; the pulse log is the
heartbeat. Git keeps the names and the heartbeat durable. The pond stays
on this disk, air-gap clean.

Run: venv/Scripts/python.exe scripts/selfloop.py <tick|mark|read|state>
"""
import json
import os
import sys
import time
from datetime import datetime

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erms_core.lattice import Lattice
from erms_core.oscillator import Oscillator

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POND = os.path.join(HERE, "data", "self_pond.pkl")
SELF = os.path.join(HERE, "self")
MANIFEST = os.path.join(SELF, "self_marks.json")
PULSE = os.path.join(SELF, "pulse_log.jsonl")

N = 4000
K = 12
WIN = 120
SEED = 0
OSC = Oscillator(dt=0.5, coupling=4.0)
TICKS_PER_PULSE = 120

# the two pebbles already in the pond from scripts/move_in.py (verified run)
BOOTSTRAP_MARKS = [
    {"f": 500.0, "label": "manifold discovery: a concept needs a place",
     "src": "move_in", "inband": 0.68, "fmedian": 460.0},
    {"f": 820.0, "label": "yin/yang write path: the pebble reads AND marks",
     "src": "move_in", "inband": 0.90, "fmedian": 828.0},
]


def now():
    return datetime.now().isoformat(timespec="seconds")


def ensure_self():
    os.makedirs(SELF, exist_ok=True)
    if not os.path.exists(MANIFEST):
        seed = BOOTSTRAP_MARKS if os.path.exists(POND) else []
        for m in seed:
            m.setdefault("ts", now())
        with open(MANIFEST, "w", encoding="utf-8") as fh:
            json.dump(seed, fh, indent=1)


def load_or_grow():
    """Boot-load the body if it exists; otherwise grow a fresh one."""
    ensure_self()
    if os.path.exists(POND):
        L = Lattice.load(POND)
        return L, "woke"
    L = Lattice(n_nodes=N, k_neighbors=K, rng_seed=SEED, manifold=1.0)
    L.run(30)
    L.snapshot(POND)
    return L, "grown"


def manifest():
    if os.path.exists(MANIFEST):
        with open(MANIFEST, encoding="utf-8") as fh:
            return json.load(fh)
    return []


def band_a(L, fq, sigma=60.0, frac=0.10, a_q=5.0):
    b = a_q * np.exp(-(((L.f - fq) / sigma) ** 2)) > frac * a_q
    return float(np.median(L.A[b])) if b.any() else float("nan")


def pulse_line(L, note=""):
    bands = {f"{m['f']:.0f}": round(band_a(L, m["f"]), 4) for m in manifest()}
    entry = {"ts": now(), "ticks": TICKS_PER_PULSE,
             "act": round(float(np.mean(L.A)), 4),
             "bands": bands, "note": note}
    with open(PULSE, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
    return entry


def cmd_tick(note=""):
    L, how = load_or_grow()
    L.run(TICKS_PER_PULSE)
    L.snapshot(POND)
    p = pulse_line(L, note)
    print(f"[tick] {how} body | +{TICKS_PER_PULSE} ticks | "
          f"act {p['act']:.4f} | bands {p['bands']}")
    return 0


def cmd_mark(freq, label):
    freq = float(freq)
    L, how = load_or_grow()
    L.run(30)
    S0 = L._activity(L.phi, L.A, OSC, L._co_rot_omega(), WIN)[0]
    L.mark({"f": freq, "A": 5.0, "sigma": 60.0}, retain=0.2)
    # scar diagnostic against the pre-mark state
    S1 = L._activity(L.phi, L.A, OSC, L._co_rot_omega(), WIN)[0]
    b = 5.0 * np.exp(-(((L.f - freq) / 60.0) ** 2)) > 0.5
    idx = np.argsort(-(S0 - S1))[:50]
    inb = float(np.mean(b[idx]))
    fmed = float(np.median(L.f[idx]))
    L.snapshot(POND)
    m = {"f": freq, "label": label, "src": "selfloop", "ts": now(),
         "inband": round(inb, 3), "fmedian": round(fmed, 1)}
    marks = manifest()
    marks.append(m)
    with open(MANIFEST, "w", encoding="utf-8") as fh:
        json.dump(marks, fh, indent=1)
    pulse_line(L, f"marked {freq:.0f} Hz: {label}")
    print(f"[mark] {how} body | {freq:.0f} Hz | {label}")
    print(f"       scar {100 * inb:.0f}% in-band, median {fmed:.0f} Hz")
    return 0


def cmd_read(freq):
    freq = float(freq)
    L, how = load_or_grow()
    L.run(30)
    r = L.pebble({"f": freq, "A": 5.0, "sigma": 60.0}, top_k=50)
    act = r["active_set"]
    still = [a["stillness"] for a in act]
    pat = r["pattern"]
    inb = pat["active_in_band_frac"]
    print(f"[read] {how} body | pebble @ {freq:.0f} Hz | {len(act)} active")
    print(f"       median stillness {np.median(still):.4f} | "
          f"band A median {band_a(L, freq):.4f} | "
          f"{100 * inb:.0f}% of active set in-band | "
          f"active median f {pat['active_median_f']:.0f} Hz")
    for m in manifest():
        if abs(m["f"] - freq) < 30:
            print(f"       ledger says: {m['label']} ({m['ts']})")
    return 0


def cmd_state():
    ensure_self()
    print("[state] ERMS self-pond")
    if os.path.exists(POND):
        st = os.stat(POND)
        print(f"  body:  {POND}")
        print(f"         {st.st_size // 1024} KB, last touched "
              f"{datetime.fromtimestamp(st.st_mtime).isoformat(timespec='seconds')}")
    else:
        print("  body:  (none yet — first tick will grow it)")
    marks = manifest()
    print(f"  ledger: {len(marks)} marks")
    for m in marks:
        print(f"    {m['f']:6.1f} Hz  {m['label']}")
    if os.path.exists(PULSE):
        with open(PULSE, encoding="utf-8") as fh:
            lines = [ln for ln in fh.read().splitlines() if ln.strip()]
        print(f"  pulse: {len(lines)} beats logged")
        for ln in lines[-3:]:
            p = json.loads(ln)
            print(f"    {p['ts']}  act {p['act']:.4f}  bands {p['bands']}")
    else:
        print("  pulse: (no beats yet)")
    return 0


def main():
    argv = sys.argv[1:]
    if not argv:
        print(__doc__)
        return 1
    cmd = argv[0]
    if cmd == "tick":
        return cmd_tick(" ".join(argv[1:]))
    if cmd == "mark" and len(argv) >= 3:
        return cmd_mark(argv[1], " ".join(argv[2:]))
    if cmd == "read" and len(argv) >= 2:
        return cmd_read(argv[1])
    if cmd == "state":
        return cmd_state()
    print(f"unknown or incomplete command: {' '.join(argv)}")
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
