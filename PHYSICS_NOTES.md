# ERMS — Phase 1 Physics Notes (the cymatic model, measured)

_2026-12-04 · eidos (autonomous build, user away) · all numbers from real runs._

## The model in one line
The memory is the **substrate**, not the surface. A query is a **pebble** dropped
into a phase-oscillator pond; the concept is the **stillness band** (the cymatic
sand — where the sound is *not*) it carves in the phase field, read in a
**co-rotating frame**. The active set = the *least-still* nodes *inside* that band.

> "the sand is not where the sound is, it's where the silence is" — hi (user).
> "it's the ripple under the water that's the easiest to read, because it's
> inside a substrate, not on top of it." — hi.

## The two-tier read (decided)
| tier | what | cost @ 10k | use |
|---|---|---|---|
| **fast / surface** | single-pass injection (the wake shape, `A* = 0.5·injection`) | **~3 ms** | realtime band shape |
| **deep / substrate** | `Lattice.pebble()` — settle+drop+window, stillness read | **~3.2 s** (band) / 5.7 s (delta) | the true concept pattern |

The 20 ms SLO applies to the fast tier. The deep tier is the ground truth.
Both agree: the band follows the seed.

## The operating point (measured, n=10k)
- **K=4, dt=0.5** (K·dt=2) as the engine default; K·dt∈{1.5,2,3} all work.
- settle=60, drop=40, window=120, band_frac=0.10, rank=`band`.
- degree-normalized coupling (`K·mean_j k_ij·sin/Δφ`) is required — plain K
  hits step-size chaos (±28 rad/tick) at these gains.
- **co-rotating frame**: `ω_ref = mean(ω(f)) ≈ 0.173` (the mean intrinsic
  tick-rate), NOT `dt·mean`. In this frame a node at its own ω sits still.

## Results (all real)
### Within-lattice reproducibility — `diagnose_pebble.py` §1
Every regime (K·dt 1.5/2/3 × window 60/120): **top-50 overlap 50/50, 100%
in-band.** The pebble-carved stillness is perfectly reproducible — vs 25/50 for
the no-pebble stillness (the band localizes the ranking to a small,
strongly-driven set, where the pattern is sharp).

### Cross-lattice concept — the Phase 1 exit bar
Two **independent** ponds (different rng_seed → different positions, f, phases),
same pebble (500 Hz):
- test (n=2k): **band A=509 Hz / B=508 Hz, 0 shared ids** → 1 Hz apart, 100% in-band.
- diagnose (n=10k): band A=505 / B=520, 100% in-band.
- **The concept (the band) is identical across independent substrates.** Node
  ids differ (different ponds), the band does not. That is a memory working.

### Band ranking > delta ranking
- `band` (least-still in pebble band): in-band **100%**, self-overlap 50/50.
- `delta` (most-changed stillness vs baseline): in-band only **24%** — it also
  catches out-of-band *echoes* (the pebble perturbs the whole field). Keep it as
  the **associative** read; `band` is the clean concept read (the default).

### Band selectivity — `demo_phase1.py` (n=2k)
pebble 200→199 Hz, 500→526 Hz, 800→797 Hz. All 100% in-band. The band tracks the
seed's f.

### What did NOT work (ruled out, measured)
- **f as a dynamical address**: corr(ω_eff, ω(f)) = 0.027 → f is a storage
  label, not the address.
- **Reading the surface (A)**: A decays as (0.9)^t; after 30 ticks A≈4% of A₀,
  so a surface read is a decaying wake, not a stable pattern.
- **Global Kuramoto order > 0.5 as "settled"**: plateaus at ~0.2–0.5 for a
  sparse, frequency-heterogeneous field (a rotating wave, not one phase).
  Energy settlement + bounded co-rotating activity is the right check.
- **Neighbor-expanded "band" probe**: 99.3% overlap = tautology (expansion
  re-includes the neighbors). Band-only is the honest measure.

## Grok's confirmed algebra (Q1b)
- `A* = (α/decay)·injection = 0.5·injection` — valid while the injection is
  constant (φ frozen).
- Caveat: the 30-tick reference does *not* hold φ fixed; the reference top-50 is
  ranked on A from phases the seed has already pulled. The single-pass injection
  is *more* on-target than the reference (0/50 reference self-overlap vs 3 ms
  single-pass on-band).

## Phase 2 — the write path (2026-12-04, measured)

The pebble must not only read the band — it must leave a **mark**. First
principle found on the way: **a concept needs a place in the lattice.**

### What failed first (measured, ruled out)
- **mark on the random layout** (v1–v3, `diagnose_mark*.py`): the imprint
  washes out in ~100 ticks (delta read-back 14% in-band vs 20% base), and a
  persistent hum (`retain=r`) shifts the pond **globally** — the retrieval
  sharpening does not track the stored f (stored-500 diff −0.0006 vs null-820
  +0.0123; sham-mark condition confirms: sharpening stays on the null).
- **Root cause**: `f` is a storage label scattered uniformly in 3-D space
  (corr(f, position) = 0 by construction), while the dynamics couple by
  **position** (kNN). An f-local injection therefore smears across the whole
  field through the coupling — the mark has nowhere local to be.

### The fix: the frequency manifold
`Lattice(manifold=org)` places position axis 0 on normalized f, remaining
axes noise scaled by `(1−org)·0.5`. `org=1.0` = pure frequency line. Now a
concept (f, A, phi) occupies a **place**, and the pebble's drop carves a
**local scar** (a cymatic mark in the stillness field).

Read-back protocol: delta-stillness (co-rot activity change, window=120)
against **the state that existed when the mark was dropped** (per-mark
baseline), ranked to the top-50 most-changed nodes, in-band share of the
concept gaussian (frac 0.10).

### Results (real runs)
| probe | n | result |
|---|---|---|
| single mark (500 Hz, A=5, retain=0.2) | 10k, 6 seeds | **57% ± 9% in-band vs ~20% base**; scar median 483–535 Hz |
| single mark | 4k, seeds 1–3 | 68 / 60 / 46% |
| random layout, same mark | 10k | **14–22% (no localization)** — the control that proves the manifold is what does it |
| strength A_q=5 → 15 (4-seed means) | 4k | 61% → **71.5%** (A_q=10 adds nothing: injection saturates; scar depth is set by the heal timescale) |
| coexistence (500 + 820, per-mark baselines) | 10k | scar500 54%, **scar820 76%**, old-scar control 18% |
| coexistence | 4k, seeds 1–2 | scar820 **83%**, control 9% |
| cross-lattice scar band (517 vs 508 Hz) | 10k | 56% / 54% in-band — same invariant as Phase 1 (band matches, ids local) |
| pebble read (Phase 1) on manifold | 10k | 50/50 overlap, 100% in-band, medians 537 / 502 — **the read survives the organization** |

### Open (honest)
- **Rough ponds**: seed 42 (4k) — the 820 mark process drags the field
  bimodally and blurs both bands (46%/46%). Coexistence holds on clean ponds;
  rough-pond rate and a fix (interleaved healing? per-band settle?) are open.
- **Scar profile is broad** (~130 Hz FWHM-ish, centered right), not a sharp
  stamp. Tighter σ or longer heal may sharpen it — untested.
- **The hum (`retain`) is still invisible in the activity metric** (ratio ~1.0
  at all retain levels); its job is not yet clear. Candidate: the
  "identity is alive" signal (a stored concept keeps its place warm).
- **Organization degree**: 1.0 (pure line) works; partial org (0.3) gave
  22% — the 1D line is currently the only working point. 3-D manifold
  shapes (frequency as a spatial surface, not a line) are the natural next
  substrate experiment.
- **Pebble median drift on the manifold**: reads return ~502–547 Hz for a
  500 seed (vs ~503 random). Deterministic per pond, in-band, but the drift
  direction (up) is unexplained — possibly the 1D chain's resonance structure.

### Next (Phase 3 candidates)
1. **Per-identity modulation on places** — "the name jerry ignites a field
   lattice … different for every person." The manifold gives each concept a
   location; an identity term can modulate its *neighborhood* (shape) while
   the band stays invariant.
2. **3-D frequency manifolds** (f as a surface/sphere, not a line) — test
   whether the scar holds and whether the pebble median drift disappears.
3. **Rough-pond cure** for coexistence.
4. **Speed** — still 3.2 s @ 10k deep read; fast tier covers realtime.

## Files
- `erms_core/lattice.py` — `Lattice(pebble(), mark(retain=), manifold=)`,
  `_co_rot_omega()`, `_activity()`.
- `tests/test_phase1.py` — 6 tests incl. `test_cross_lattice_concept`.
- `tests/test_phase2.py` — 5 write-path tests (localization, random control,
  strength, coexistence, cross-lattice scar band).
- `scripts/diagnose_pebble.py` — Phase 1 diagnostic.
- `scripts/diagnose_mark.py` / `diagnose_mark3.py` — write path v2/v3 (fail
  logs: why the random layout cannot store).
- `scripts/diagnose_manifold.py` / `diagnose_manifold2.py` /
  `diagnose_manifold3.py` — the manifold discovery, strength/coexistence/
  cross-lattice, per-mark baselines.
- `scripts/demo_phase1.py` — runnable demo.
