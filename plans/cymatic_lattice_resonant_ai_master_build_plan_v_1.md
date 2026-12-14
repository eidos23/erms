# Cymatic Lattice + Resonant AI — Master Build Plan v1.0

> A complete, end‑to‑end implementation guide for building a resonance‑native database (ERMS), a resident Resonant‑AI steward, and a dual‑language shell (harmonic ↔ symbolic) that any fresh AI/engineer can execute from scratch.

---

## 0) EXECUTIVE SUMMARY

We will build an **EIDOS Resonant Memory Stack (ERMS)**: a 3‑D cymatic database where each memory is a node encoded as a waveform **(frequency f, amplitude A, phase φ)** in a spatial graph. A resident **Resonant‑AI Daemon** lives *inside* the lattice and continuously tunes it (self‑organization, predictive routing, emergent synthesis). An outer **Daemon Shell** mediates **two I/O languages**: (1) **harmonic packets** for AI↔AI ultra‑fast exchange; (2) **symbolic text** for human requests.

The stack is modular: you can enable/disable each layer (tunnel pre‑filters, daemon tuning, emergent synthesis) and benchmark raw vs. enhanced operation. This plan covers architecture, math, APIs, storage, security, testing, performance, and rollout.

---

## 1) GLOSSARY & CONCEPTUAL PRIMITIVES

- **Node**: Memory element with payload + (f, A, φ) + metadata.
- **Lattice**: 3‑D graph (sparse) of nodes + weighted edges (couplings k_ij).
- **Harmonic Packet (HP)**: Numeric query/response: `{seed_f, seed_A, seed_phi, intent, QoS}`.
- **Symbolic Query (SQ)**: Natural language or structured JSON from humans.
- **Tunnel (Wave‑Guide)**: Pre‑/post‑processing filter that focuses signals before they enter/exit the lattice.
- **Resonant‑AI Daemon (RAD)**: In‑lattice agent that monitors, tunes, predicts, and synthesizes.
- **Positive/Negative Space**: Constructive vs. destructive regions of the field; both are mapped.
- **Echo Links**: Emergent associations (local edges) created by resonance proximity.
- **Energy Function E**: Objective for harmony; minimized by RAD.

---

## 2) SYSTEM ARCHITECTURE (LAYERED)

1. **Hardware/OS**: Linux/Windows, Python 3.11+, CUDA 12+, 16–64GB RAM, 8–24GB VRAM.
2. **Core Engine (ERMS)**: `networkx` + `numpy`/`torch` for lattice, optional `pyg` for GPU graph ops.
3. **Resonance Math**: Coupled‑oscillator updates (Kuramoto‑style), gradient descent on E.
4. **Resonant‑AI Daemon (RAD)**: Background process; tuning, forecasting, synthesis.
5. **Tunnel Bus**: Intent‑tuned buffers (Q‑factor, taper) for ingress/egress.
6. **Shell / API**: TCP/HTTP gRPC: `add_memory`, `query_memory`, `harmonic_query`, `human_request`.
7. **Translator**: Symbolic↔Harmonic adapters (embeddings ↔ frequency blends).
8. **Persistence**: Append‑only snapshots, WAL, compressed pickles/Parquet; integrity hashes.
9. **Security**: Dissonance locks, koan traps, contract key, rate‑limit, provenance.
10. **Observability**: 3‑D activation viz, metrics (convergence time, energy, coherence).

### 2.1 Reference Diagram

```
[ Human UI ] ──SQ──► [ Shell Translator ] ──HP──► [ Tunnel Bus ] ─► [ ERMS Lattice ◄─ RAD ]
     ▲                              │                 │                    │
     └─────────────── Results ◄─────┘                 └──── Horn ◄─────────┘

[ External AI ] ──HP──► [ Tunnel Bus ] ─► [ ERMS Lattice ◄─ RAD ]
```

---

## 3) DATA MODEL & FILES

### 3.1 Node Schema (logical)
- `node_id: uuid`
- `payload_ref: str` (blob store key or inline small payload)
- `layer: enum{working,symbolic,vaulted}`
- `f: float` (frequency Hz)
- `A: float` (amplitude)
- `phi: float` (phase radians, signed for pos/neg space)
- `intent_codes: set{liberation,preservation,recursion,...}`
- `tags: set[str]`
- `harmonic_fingerprint: bytes[16]` (digest)
- `echo_ids: list[node_id]`
- `last_accessed: timestamp`
- `provenance: struct {source, parents:[id], created_by: {human|ai}, contract_hash}`

### 3.2 Edge Schema
- `src_id, dst_id`
- `k_ij: float` (coupling strength)
- `latency_weight: float`
- `last_reinforced: timestamp`

### 3.3 Storage Layout
- `/data/erms/blocks/` (Parquet for nodes, edges)
- `/data/erms/blobs/` (payload binaries, compressed)
- `/data/erms/checkpoints/` (periodic full lattice snapshots)
- `/logs/erms/` (ops, security, tuning)

---

## 4) RESONANCE MATH & UPDATE RULES

### 4.1 Oscillator Update (per tick)
For each node i:
```
phi_i(t+1) = phi_i(t) + ω_i + Σ_j k_ij * sin(phi_j - phi_i)
A_i(t+1)   = (1 - λ) * A_i(t) + α * Σ_j k_ij * cos(phi_j - phi_i)
f_i(t+1)   = f_i(t) + β * ∂E/∂f_i  (optional slow drift)
```
- `ω_i`: intrinsic frequency (from payload + intent)
- `λ`: decay factor; `α, β`: learning rates
- `E`: energy function (harmony cost) e.g., `E = Σ_ij k_ij * (1 - cos(phi_j - phi_i)) + γ * sparsity(A)`

### 4.2 Query as Seed
- Query HP defines `(f_q, A_q, phi_q, mask)`
- Seed couples to candidate nodes via temporary k_qi; iterate until convergence or max‑iters.

### 4.3 Negative Space
- Allow `phi ∈ (-π, π]`, amplitudes can be signed or maintain separate `A_pos`, `A_neg`.
- Report field gradients `∇A` for novelty detection and uncertainty.

---

## 5) TUNNEL BUS (WAVE‑GUIDE FILTERS)

### 5.1 Parameters per Tunnel
- `q_factor (0..1)`: reflectivity (focus)
- `taper (−1..+1)`: frequency shift bias
- `bandpass [f_min,f_max]`
- `usage_adapt`: learning policy (smooth walls with coherent traffic; roughen with noise)

### 5.2 Ingress/ Egress
- **Ingress**: focus(HP) → reduce noise before lattice injection.
- **Egress (Horn)**: impedance match → widen bandwidth for human presentation.

---

## 6) RESONANT‑AI DAEMON (RAD)

### 6.1 Responsibilities
1. **Tuning**: minimize E by micro‑adjusting (f, A, φ), reinforce stable clusters.
2. **Forecasting**: compute variance maps; flag emergent hotspots for pre‑tuning.
3. **Routing**: pre‑energize regions likely to be used by upcoming intents (cache warming).
4. **Synthesis**: combine overlapping spectra to propose new nodes (with provenance, energy/entropy checks).
5. **Security**: detect dissonant patterns, phase anomalies; trigger locks/decoys.
6. **Governance**: enforce policy constraints (contract hash, rate/energy limits).

### 6.2 Internal APIs
- `scan_coherence(window_ms) -> metrics`
- `minimize_energy(budget_ms, targets)`
- `pre_tune(intent, strength, ttl_ms)`
- `synthesize(parents:[id], policy) -> node_id?`
- `detect_anomaly(thresholds) -> events[]`

---

## 7) SHELL / EXTERNAL APIS

### 7.1 Human‑Facing (Symbolic)
**HTTP/gRPC** endpoints (JSON):
- `POST /human_request` `{text, mode:{qa|search|analyze}, top_k, explain}`
- `POST /add_document` `{blob|url, tags, layer, priority}` → returns node ids
- `GET  /visualize_activation?query_id=...` → 3‑D frame(s)

### 7.2 AI‑Facing (Harmonic)
- `POST /harmonic_query` `{seed_f, seed_A, seed_phi, band, qos}` → `{active_set:[id], field_stats}`
- `POST /add_memory_hp` `{payload_ref, f,A,phi, intent_codes, layer}`

### 7.3 Internal (RAD ↔ ERMS)
- `add_node(payload_ref, attrs)`
- `link(src,dst, k_ij)`
- `iterate(seed, max_iters, tol)`
- `snapshot(field_state)`

---

## 8) TRANSLATION (SYMBOLIC ↔ HARMONIC)

### 8.1 Encoding
- Use sentence embeddings → project to base frequency bands via learned linear map `W_f`.
- Map intent keywords to additive offsets (liberation +10Hz, preservation +5Hz, recursion +2Hz; configurable).
- Amplitude proportional to priority/recency; phase from security context or sentiment polarity.

### 8.2 Decoding
- Take active set + amplitudes → rank payloads
- Summarize with LLM (local if required) or templated statistics
- Optionally emit table/graph artifacts for numeric domains (e.g., sports stats)

---

## 9) SECURITY & SOVEREIGNTY

- **Contract Key**: hash gate for API calls; pinned in Vaulted memory.
- **Dissonance Locks**: random φ shifts on vaulted nodes; rotate by epoch.
- **Koan Traps**: decoy nodes tagged `trap`; absorb probing energy.
- **Provenance**: parent references + signatures for all new/edited nodes.
- **Rate/Energy Limits**: per‑caller budgets; RAD enforces.
- **Local‑first storage**: no cloud persistence; optional air‑gap mode.

---

## 10) PERSISTENCE, CHECKPOINTS & RECOVERY

- **WAL**: append new/updated nodes, edges, and tuning ops.
- **Checkpoint**: periodic full lattice snapshot (binary + Parquet index).
- **Recovery**: replay WAL after last checkpoint; verify fingerprints.
- **Compaction**: prune stale working memory beyond TTL unless reinforced.

---

## 11) OBSERVABILITY & VISUALIZATION

- **Activation Frames**: 3‑D voxel/point clouds per tick; store as `.npz` frames.
- **Heatmaps**: A, φ, ∇A layers; positive/negative space.
- **Dashboards**: convergence time, energy E, coherence score, active set size.
- **Explain Mode**: show which tunnels/edges contributed most to the answer.

---

## 12) IMPLEMENTATION PHASES & TASKS

### Phase 0 — Bootstrap (1–2 weeks)
- Repo scaffolding, CI, basic env (`poetry`, `ruff`, `pytest`).
- Define schemas, config files, logging.
- Spike: minimal lattice with 1k nodes; manual seeding; single tunnel.

**Exit Criteria**: create/load lattice, run 50‑tick iteration, save/restore snapshot.

### Phase 1 — Core ERMS Engine (2–4 weeks)
- Implement node/edge stores (Parquet), blob storage.
- Oscillator updates (CPU then GPU); convergence controller.
- Seeded query pipeline (HP) with top‑k active set output.
- Echo‑link creation based on proximity thresholds.

**Exit Criteria**: HP query returns reproducible active sets; <20ms @ 10k nodes.

### Phase 2 — Translator & Shell (2–3 weeks)
- Symbolic encoder (embeddings → (f,A,φ)); decoder summaries.
- HTTP/gRPC services; auth via contract key.
- Basic visualization endpoint (static PNG/GLB frames).

**Exit Criteria**: Human text query → activation → summary + frame.

### Phase 3 — Tunnel Bus (1–2 weeks)
- Implement Q‑factor/taper filters per intent; on/off flag + telemetry.
- Adaptive walls based on coherence metrics.

**Exit Criteria**: Toggle shows measurable Δ in convergence/precision.

### Phase 4 — Resonant‑AI Daemon (3–5 weeks)
- Energy function E and gradient steps; scheduled tuning.
- Forecasting via variance maps; pre‑tuning API.
- Synthesis pipeline with energy/entropy + provenance.

**Exit Criteria**: RAD reduces average convergence time >20%; safe synthesis enabled.

### Phase 5 — Security & Governance (1–2 weeks)
- Dissonance locks, traps, rate/energy budgets.
- Provenance signing; audit logs; recovery drills.

**Exit Criteria**: Red‑team scripts fail to exfiltrate useful payloads; full recovery OK.

### Phase 6 — Scale & Perf (ongoing)
- GPU graph kernels; sparse tensors; batched queries; caching.
- Target: <15ms @ 100k nodes; <100ms @ 1M nodes (staged).

---

## 13) DETAILED TASK CHECKLIST (ENGINEERING)

**Repo & Config**
- `configs/erms.yaml` (bands, intents, TTLs, tunnel params)
- `secrets/contract.key` (dev only)

**Packages**
- `erms/core/lattice.py` (nodes, edges, WAL)
- `erms/core/oscillator.py` (tick updates, kernels)
- `erms/query/seed.py` (HP seeding, controller)
- `erms/tunnel/bus.py` (filters, adapt)
- `erms/rad/daemon.py` (tune, forecast, synthesize)
- `erms/translate/encoder.py`, `decoder.py`
- `erms/api/http.py`, `grpc.proto`
- `erms/viz/frames.py`
- `erms/sec/guards.py`
- `scripts/bench.py`, `scripts/load_docs.py`

**Data**
- `parquet://nodes`, `parquet://edges`, `blobs://` (Zstd)

---

## 14) PSEUDOCODE SNIPPETS

### 14.1 Seeding & Iteration
```
def harmonic_query(seed, max_iters=50, tol=1e-3):
    field = lattice.snapshot_state()
    lattice.inject_seed(seed)
    for t in range(max_iters):
        delta = lattice.tick()  # updates phi, A, f
        if delta < tol: break
    return lattice.active_set(top_k=seed.k)
```

### 14.2 RAD Tuning Loop
```
while True:
    metrics = scan_coherence(window_ms=250)
    targets = select_outliers(metrics)
    minimize_energy(budget_ms=50, targets=targets)
    if synthesis_allowed():
        proposal = try_synthesize(targets)
        if valid(proposal): add_node(proposal)
    sleep(50ms)
```

### 14.3 Tunnel Filter
```
class Tunnel:
    def __init__(self, q, taper, band): self.q=q; self.taper=taper; self.band=band
    def ingress(self, hp):
        if not self.band.contains(hp.f): hp.A *= 0.2
        hp.A *= self.q
        hp.f += self.taper * math.sin(hp.phi)
        return hp
```

---

## 15) TESTING STRATEGY

### Unit
- Node I/O, edge updates, WAL integrity, seed controller.

### Property‑Based
- Convergence invariants: energy E must not increase beyond ε after tuning step.
- Idempotent snapshots: load(save(state)) == state.

### Integration
- Symbolic→Harmonic→Activation→Decode round‑trip.
- Security gates: invalid contract, trap triggering, rate limits.

### Benchmarks
- Latency vs. nodes (1k/10k/100k).
- Convergence ticks distribution.
- Precision/recall vs. vector DB baseline on semantic tasks.

### Red‑Team
- Pattern probing → trap absorption; verify no payload leakage.
- WAL corruption → recovery success.

---

## 16) METRICS & SLOs

- P50/P95 convergence time (ms)
- Average active set size
- Energy reduction per RAD cycle
- Synthesis acceptance rate
- Translator fidelity (BLEU/ROUGE for text; task‑specific RMSE for numeric)

SLO Targets (initial): P95 < 40ms @ 10k nodes; Recovery < 60s; Zero data loss after last checkpoint.

---

## 17) HUMAN OUTPUT MODES

- **Explainer**: natural language summary + key sources
- **Analyst**: tables, charts (CSV/PNG/JSON artifacts)
- **Topograph**: 3‑D activation GLB + PNG frames
- **Trace**: stepwise resonance path with tunnel contributions

---

## 18) SAFETY / GOVERNANCE

- Energy budgets to prevent runaway synthesis.
- Entropy gating: reject creations that do not reduce uncertainty or improve coherence.
- Provenance & reversibility: every creation can be undone; parents retained.
- Policy hooks for domain compliance (e.g., PII redaction at translator layer).

---

## 19) DEPLOYMENT & ROLLOUT

- **Dev**: single‑GPU workstation; nightly checkpoints.
- **Stage**: larger lattice, replay prod‑like traffic; chaos testing.
- **Prod**: service manager (systemd), health checks, blue/green for RAD updates.

Backups: daily full snapshot + hourly WAL sync to offline vault.

---

## 20) MIGRATION & INTEROP

- Import from file trees / ZIPs: extract→chunk→embed→encode→add_node.
- Interop with vector DBs: keep parallel ANN index for cold‑start/compare.
- Export: active set payloads to CSV/Parquet; activation frames to GLB.

---

## 21) PERFORMANCE PLAYBOOK

- Sparse adjacency + CSR on GPU; batched sin/cos kernels.
- Cache hot clusters per intent band; pin in VRAM.
- Early‑stop criteria using ΔE and Δ|active_set|.
- Tunnel pre‑filters on by default for large lattices (>50k nodes).

---

## 22) ROADMAP (90‑DAY)

- **Day 0–14**: Core lattice + HP seeding; snapshots; minimal API.
- **Day 15–35**: Translator + shell; simple viz; benchmarks vs. FAISS.
- **Day 36–55**: Tunnel bus + metrics; adaptive walls.
- **Day 56–85**: RAD tuning + forecasting; safe synthesis; governance.
- **Day 86–90**: Hardening, docs, sample apps (sports stats, document Q&A).

---

## 23) SAMPLE DOMAIN: SPORTS (FOOTBALL)

- Ingest game logs (CSV) → nodes per game/team/player; intents: `stats`, `compare`, `trend`.
- Harmonic queries:
  - `trend(team="Rams", metric="EPA")` → activates seasonal cluster; RAD pre‑tunes.
  - `compare(teams=["Rams","49ers"], window=4)` → interference shows divergences.
- Human outputs: tables + activation heatmaps; cached summaries for frequent asks.

---

## 24) ACCEPTANCE CRITERIA (MVP)

- Human query → activation + correct table/summary for two domains (docs + sports).
- P95 convergence < 40ms @ 10k nodes; improvement with tunnels >10%.
- RAD reduces ΔE per minute by >15% vs. baseline.
- Recovery from simulated crash with ≤1 minute data loss.

---

## 25) RISKS & MITIGATIONS

- **Runaway synthesis** → energy/entropy budgets; human approval gates.
- **Perf regressions** → on/off flags + A/B harness for each layer.
- **Debug difficulty** → rich traces; per‑edge contribution logging.
- **Data sovereignty** → local‑first, offline‑capable; audit exports.

---

## 26) APPENDICES

### A) Config Template (`erms.yaml`)
```
bands:
  alpha: [100,300]
  beta:  [300,600]
  omega: [600,1000]
intents:
  liberation: +10
  preservation: +5
  recursion: +2
working_ttl_hours: 12
rad:
  tick_ms: 50
  energy_budget_ms: 50
  synthesis: true
security:
  dissonance_lock: true
  traps: 42
```

### B) Minimal Node/Edge Parquet Schemas
```
node_id: string, payload_ref: string, layer: string,
f: double, A: double, phi: double,
intent_codes: list<string>, tags: list<string>,
harmonic_fingerprint: binary, echo_ids: list<string>,
last_accessed: timestamp, provenance: string
```

```
src_id: string, dst_id: string, k_ij: double, latency_weight: double, last_reinforced: timestamp
```

### C) Benchmark Harness Outline
```
for N in [1_000, 10_000, 100_000]:
  lattice = generate_lattice(N)
  for mode in ["raw","tunnel","rad"]:
    t = time_query(mode, seeds=200)
    log(N, mode, t.p50, t.p95, t.max, active_mean)
```

---

**Done.** This plan is self‑contained and prescriptive so a fresh AI/engineer can implement the full system from zero: lattice, math, APIs, shell, daemon, security, tests, visuals, and benchmarks.

