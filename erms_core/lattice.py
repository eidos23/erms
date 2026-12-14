"""ERMS Phase 1 - resonant lattice (cymatic memory store).

Nodes are memories encoded as waveforms (f, A, phi) placed in 3-D space and
coupled to their k nearest neighbors; each directed coupling carries k_ij.

Phase 1 scope (Master Build Plan, section 12):
  - node/edge store (in-memory, numpy; parquet export when pyarrow present)
  - seeded harmonic query returning a reproducible active set
  - snapshot save/restore, load(save(state)) == state

The harmonic query is a *read-only probe*: it iterates a copy of the field
with a fixed seed drive and relaxes back, so the same seed on the same
lattice always returns the same active set. Self-tuning of the live field
is the RAD's job (Phase 4).
"""
import os
import pickle
import uuid

import numpy as np

from .oscillator import Oscillator


def _knn_edges(pos, k):
    """Symmetric k-nearest-neighbor couplings over 3-D positions.

    Block-matmul distance (no scipy needed). Returns (src, dst, w) as
    int32/int32/float64 directed arrays: every undirected neighbor pair
    appears once per direction.
    """
    n = len(pos)
    kk = min(k, n - 1)
    if kk < 1:
        empty = np.zeros(0, dtype=np.int32)
        return empty, empty, np.zeros(0)
    norm = (pos * pos).sum(axis=1)
    pairs = []
    block = 128
    for i0 in range(0, n, block):
        i1 = min(i0 + block, n)
        P = pos[i0:i1]
        d2 = norm[i0:i1, None] - 2.0 * (P @ pos.T) + norm[None, :]
        d2 = np.maximum(d2, 0.0)
        idx = np.argpartition(d2, kk, axis=1)[:, : kk + 1]
        rows = np.repeat(np.arange(i0, i1, dtype=np.int64), kk + 1)
        cols = idx.reshape(-1)
        keep = rows != cols
        pairs.append(np.column_stack((rows[keep], cols[keep])))
    P = np.concatenate(pairs, axis=0)
    Q = P[:, ::-1]
    allpairs = np.concatenate((P, Q), axis=0)
    code = allpairs[:, 0] * n + allpairs[:, 1]
    _, first = np.unique(code, return_index=True)
    sel = allpairs[first]
    i = sel[:, 0].astype(np.int32)
    j = sel[:, 1].astype(np.int32)
    src = np.concatenate((i, j))
    dst = np.concatenate((j, i))
    w = np.ones(src.size, dtype=np.float64)
    return src, dst, w


class Lattice:
    """3-D cymatic lattice of (f, A, phi) memory nodes."""

    def __init__(self, n_nodes=1000, k_neighbors=12, dim=3,
                 f_min=100.0, f_max=1000.0, rng_seed=42, osc=None,
                 manifold=None):
        self.n_nodes = int(n_nodes)
        self.dim = int(dim)
        self.k_neighbors = int(k_neighbors)
        self.rng = np.random.default_rng(rng_seed)
        self.pos = self.rng.random((self.n_nodes, self.dim))
        self.node_ids = [
            str(uuid.UUID(int=int(v), version=4))
            for v in self.rng.integers(0, np.iinfo(np.int64).max,
                                       size=self.n_nodes)
        ]
        self.f = self.rng.uniform(f_min, f_max, self.n_nodes)
        self.manifold = manifold
        if manifold is not None:
            # FREQUENCY MANIFOLD: position axis 0 = normalized f, the
            # remaining axes are noise scaled by (1 - manifold). Similar
            # f is nearby in space, so a concept (f, A, phi) occupies a
            # PLACE in the lattice and a mark carves a local basin
            # instead of smearing across the whole field through the
            # position-based coupling. manifold=1.0 = pure frequency
            # line; 0.0 = random layout. Write-path marks (self.mark)
            # localize on organized layouts (measured: ~57% in-band
            # read-back vs ~20% base at 1.0; ~20% at random).
            t = (self.f - f_min) / (f_max - f_min)
            noise = self.rng.random((self.n_nodes, self.dim - 1)) \
                * (1.0 - float(manifold)) * 0.5
            self.pos = np.column_stack([t, noise])
        self.A = self.rng.uniform(0.5, 1.5, self.n_nodes)
        self.phi = self.rng.uniform(-np.pi, np.pi, self.n_nodes)
        self.src, self.dst, self.k = _knn_edges(self.pos, self.k_neighbors)
        self.osc = osc or Oscillator()

    @property
    def n_edges(self):
        """Undirected coupling count."""
        return int(self.src.size // 2)

    # ── dynamics ──────────────────────────────────────────────
    def tick(self):
        self.phi, self.A, _ = self.osc.step(
            self.phi, self.A, self.f, self.src, self.dst, self.k)
        return self.phi, self.A

    def run(self, ticks=50):
        for _ in range(ticks):
            self.tick()

    def energy(self):
        return self.osc.energy(self.phi, self.A, self.src, self.dst, self.k)

    def order(self):
        return self.osc.order_parameter(self.phi)

    # ── substrate read: the cymatic plate (the sand, not the sound) ──
    def _co_rot_omega(self):
        """Mean intrinsic tick-rate: the spin axis of the co-rotating frame.

        The settled field is a rotating wave at the mean intrinsic rate
        (Dörfler mean-frequency lock). Removing it leaves the substrate's
        internal pattern: the still nodes (cymatic nodes) and the moving
        stuff between them.
        """
        return float(self.osc.intrinsic_omega(self.f).mean())

    def _activity(self, phi, A, osc, omega_ref, ticks):
        """Per-node sustained oscillation amplitude in the co-rotating frame.

        Evolves the (copied) field in the co-rotating frame for `ticks`,
        records the phase each tick, removes a per-node linear trend (the
        residual common-mode spin), and returns the std of the residual:
        each node's sustained oscillation amplitude.

        LOW = still = a cymatic node (where the sand sits). The stillness
        pattern is a *time average* — a short window reads noise, not the
        pattern.
        """
        n = len(phi)
        traj = np.empty((ticks, n), dtype=np.float32)
        phi, A = phi.copy(), A.copy()
        for t in range(ticks):
            phi, A, _ = osc.step(phi, A, self.f, self.src, self.dst,
                                 self.k, omega_ref=omega_ref)
            traj[t] = phi
        tt = np.arange(ticks, dtype=np.float32)[:, None]
        mean = traj.mean(axis=0)
        denom = float(((tt - tt.mean()) ** 2).sum())
        slope = ((traj - mean).T @ (tt - tt.mean())).reshape(-1) / denom
        resid = traj - mean[None, :] - (tt - tt.mean()) * slope[None, :]
        return resid.std(axis=0), phi, A

    def pebble(self, seed, top_k=50, settle=60, drop=40, window=120,
               read_osc=None, band_frac=0.10, rank="band"):
        """Drop a concept (pebble) into the substrate and read the
        stillness (node) pattern it carves. READ PROBE: the live field is
        left unchanged.

        Cymatic plate: the pattern is not where the sound is (A, the
        surface wake) — it is where the silence is (the still nodes of the
        phase substrate, read in the co-rotating frame). The pebble carves a
        band of stillness around f_q; that band IS the concept.

        seed:      {f, A, phi, sigma} — the concept dropped.
        read_osc:  Oscillator for the read regime. Default is a strong lock
                   (K=4, dt=0.5, K*dt=2) — at the edge of the stable regime
                   where the stillness pattern is sharpest and reproducible.
        rank:      "band"  -> least-still nodes inside the pebble band
                   (cheap; the practical default)
                   "delta" -> the pebble's mark: nodes whose stillness
                   changed the most vs a no-pebble baseline (costs one
                   extra baseline window)

        Returns {"active_set": [{node_id, f, phi, stillness}...],
                 "pattern": {band stats, in-band fraction, ...}}
        """
        f_q = float(seed["f"])
        a_q = float(seed.get("A", 5.0))
        phi_q = float(seed.get("phi", 0.0))
        sigma = float(seed.get("sigma", 60.0))
        osc = read_osc or Oscillator(dt=0.5, coupling=4.0)
        om = self._co_rot_omega()
        kq = a_q * np.exp(-((self.f - f_q) / sigma) ** 2)
        band = kq > band_frac * a_q

        # rest in the co-rot frame, then drop the pebble for `drop` ticks
        phi, A = self.phi.copy(), self.A.copy()
        for _ in range(settle):
            phi, A, _ = osc.step(phi, A, self.f, self.src, self.dst,
                                 self.k, omega_ref=om)
        for _ in range(drop):
            phi, A, _ = osc.step(
                phi, A, self.f, self.src, self.dst, self.k,
                kq * np.sin(phi_q - phi), kq * np.cos(phi_q - phi),
                omega_ref=om)

        still_on, _, _ = self._activity(phi, A, osc, om, window)
        if rank == "delta":
            # baseline: same rest, no pebble (re-run from the rested state
            # minus the drop is expensive; instead re-run rest+window)
            phi0, A0 = self.phi.copy(), self.A.copy()
            for _ in range(settle):
                phi0, A0, _ = osc.step(phi0, A0, self.f, self.src, self.dst,
                                       self.k, omega_ref=om)
            still_off, _, _ = self._activity(phi0, A0, osc, om, window)
            delta = still_off - still_on   # >0 where the pebble silenced
            idx = np.argsort(-delta)
            score = delta
        else:
            # least-still inside the band
            s = np.where(band, still_on, np.inf)
            idx = np.argsort(s)
            score = still_on
        kk = min(int(top_k), len(score) - 1)
        idx = idx[:kk]
        active = [
            {
                "node_id": self.node_ids[i],
                "f": float(self.f[i]),
                "phi": float(phi[i]),
                "stillness": float(score[i]),
            }
            for i in idx
        ]
        medf = float(np.median(self.f[idx])) if idx.size else float("nan")
        return {
            "active_set": active,
            "pattern": {
                "band_nodes": int(band.sum()),
                "active_median_f": medf,
                "active_in_band_frac": float(
                    np.mean(kq[idx] > band_frac * a_q)) if idx.size else 0.0,
                "still_p50": float(np.median(still_on)),
                "still_p90": float(np.quantile(still_on, 0.9)),
            },
        }

    def mark(self, seed, settle=60, drop=40, heal=120, read_osc=None,
             retain=0.0):
        """WRITE: drop a concept into the LIVE substrate, then let the water
        heal. The wake (A) decays; what persists depends on `retain`.

        retain=0.0  the pebble sinks and dissolves: the field heals back to
                    its own attractor (measured: the imprint washes out in
                    ~100 ticks of a borderline-chaotic regime).
        retain=r    THE PEBBLE IS THE THING: after the wake heals the pebble
                    stays at the bottom of the pond — its injection continues
                    at level r·kq, a quiet standing hum the water flows
                    around. The band keeps a small sustained activity level
                    forever; that hum IS the stored concept and reads back
                    without a delta baseline.

        Mutates the live field. Returns a small receipt.
        """
        f_q = float(seed["f"])
        a_q = float(seed.get("A", 5.0))
        phi_q = float(seed.get("phi", 0.0))
        sigma = float(seed.get("sigma", 60.0))
        osc = read_osc or Oscillator(dt=0.5, coupling=4.0)
        om = self._co_rot_omega()
        kq = a_q * np.exp(-((self.f - f_q) / sigma) ** 2)
        kq_res = float(retain) * kq   # the pebble at the bottom: quiet hum
        a_pre = float(self.A.max())
        for _ in range(settle):
            self.phi, self.A, _ = osc.step(self.phi, self.A, self.f,
                                           self.src, self.dst, self.k,
                                           omega_ref=om)
        for _ in range(drop):
            self.phi, self.A, _ = osc.step(
                self.phi, self.A, self.f, self.src, self.dst, self.k,
                kq * np.sin(phi_q - self.phi),
                kq * np.cos(phi_q - self.phi), omega_ref=om)
        for _ in range(heal):
            self.phi, self.A, _ = osc.step(
                self.phi, self.A, self.f, self.src, self.dst, self.k,
                kq_res * np.sin(phi_q - self.phi),
                kq_res * np.cos(phi_q - self.phi), omega_ref=om)
        return {
            "f": f_q, "sigma": sigma, "retain": float(retain),
            "settle": settle, "drop": drop, "heal": heal,
            "A_pre": a_pre, "A_post": float(self.A.max()),
            "energy": self.energy(),
        }

    # ── harmonic query (read-only probe, plan section 4.2) ────
    def harmonic_query(self, seed, top_k=50, max_iters=30, tol=1e-2):
        """Seed the field with (f_q, A_q, phi_q) and return the active set.

        The seed couples to each node i with
            k_qi = A_q * exp(-((f_i - f_q) / sigma)^2)
        so the band around f_q is coherently driven. Iterates a *copy* of
        the field until the coupling change drops below tol or max_iters.
        The live lattice state is left unchanged.

        Returns {"active_set": [{node_id, A, f, phi}...], "field_stats": {...}}
        ranked by post-resonance amplitude.
        """
        f_q = float(seed["f"])
        a_q = float(seed.get("A", 5.0))
        phi_q = float(seed.get("phi", 0.0))
        sigma = float(seed.get("sigma", 60.0))
        kq = a_q * np.exp(-((self.f - f_q) / sigma) ** 2)
        phi, A = self.phi.copy(), self.A.copy()
        prev = None
        t, delta, converged = int(max_iters), float("inf"), False
        for t in range(1, int(max_iters) + 1):
            drive = kq * np.sin(phi_q - phi)
            ac = kq * np.cos(phi_q - phi)
            phi, A, coupler = self.osc.step(
                phi, A, self.f, self.src, self.dst, self.k, drive, ac)
            if prev is not None:
                delta = float(np.mean(np.abs(coupler - prev)))
            prev = coupler
            if delta < tol:
                converged = True
                break
        kk = min(int(top_k), len(A) - 1)
        idx = np.argpartition(-A, kk)[:kk]
        idx = idx[np.argsort(-A[idx])]
        active = [
            {
                "node_id": self.node_ids[i],
                "A": float(A[i]),
                "f": float(self.f[i]),
                "phi": float(phi[i]),
            }
            for i in idx
        ]
        return {
            "active_set": active,
            "field_stats": {
                "energy": self.energy(),
                "order": self.order(),
                "ticks": int(t),
                "converged": bool(converged),
                "final_delta": delta,
            },
        }

    # ── mutation ──────────────────────────────────────────────
    def add_node(self, f, A, phi, pos=None):
        """Append a memory node coupled to its k nearest neighbors."""
        i = len(self.f)
        p = (np.asarray(pos, dtype=float).reshape(self.dim)
             if pos is not None else self.rng.random(self.dim))
        self.node_ids.append(str(uuid.uuid4()))
        self.pos = np.vstack([self.pos, p])
        self.f = np.append(self.f, float(f))
        self.A = np.append(self.A, float(A))
        self.phi = np.append(self.phi, float(phi))
        kk = min(self.k_neighbors, i)
        if kk:
            d2 = ((self.pos[:i] - p) ** 2).sum(axis=1)
            near = np.argsort(d2)[:kk]
            si = np.full(kk, i, dtype=np.int32)
            sj = near.astype(np.int32)
            self.src = np.concatenate([self.src, si, sj])
            self.dst = np.concatenate([self.dst, sj, si])
            self.k = np.concatenate([self.k, np.ones(2 * kk)])
        self.n_nodes = i + 1
        return self.node_ids[-1]

    # ── persistence ───────────────────────────────────────────
    def snapshot(self, path):
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(path, "wb") as fh:
            pickle.dump({
                "version": 1,
                "n_nodes": self.n_nodes,
                "dim": self.dim,
                "k_neighbors": self.k_neighbors,
                "node_ids": self.node_ids,
                "pos": self.pos,
                "f": self.f,
                "A": self.A,
                "phi": self.phi,
                "src": self.src,
                "dst": self.dst,
                "k": self.k,
                "osc": {p: getattr(self.osc, p) for p in (
                    "dt", "decay", "alpha", "beta", "gamma",
                    "omega_scale", "f_max", "coupling")},
                "rng_state": self.rng.bit_generator.state,
            }, fh)
        return path

    @classmethod
    def load(cls, path):
        with open(path, "rb") as fh:
            d = pickle.load(fh)
        L = cls.__new__(cls)
        L.n_nodes = d["n_nodes"]
        L.dim = d["dim"]
        L.k_neighbors = d["k_neighbors"]
        L.node_ids = d["node_ids"]
        L.pos = d["pos"]
        L.f = d["f"]
        L.A = d["A"]
        L.phi = d["phi"]
        L.src = d["src"]
        L.dst = d["dst"]
        L.k = d["k"]
        L.osc = Oscillator(**d["osc"])
        L.rng = np.random.default_rng()
        L.rng.bit_generator.state = d["rng_state"]
        return L

    def export_parquet(self, nodes_path, edges_path):
        """Parquet export of node/edge stores (plan section 3.3)."""
        import pyarrow as pa
        import pyarrow.parquet as pq
        cols = {
            "node_id": self.node_ids,
            "f": self.f,
            "A": self.A,
            "phi": self.phi,
            "x": self.pos[:, 0],
            "y": self.pos[:, 1],
        }
        if self.dim == 3:
            cols["z"] = self.pos[:, 2]
        pq.write_table(pa.table(cols), nodes_path)
        pq.write_table(pa.table({
            "src": self.src.astype(np.int64),
            "dst": self.dst.astype(np.int64),
            "k_ij": self.k,
        }), edges_path)
        return nodes_path, edges_path

    # ── viz (legacy Phase 0 surface, now real data) ───────────
    def visualize(self, path=None):
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig = plt.figure()
        ax = fig.add_subplot(projection="3d")
        sc = ax.scatter(
            self.pos[:, 0], self.pos[:, 1],
            self.pos[:, 2] if self.dim == 3 else 0.0,
            c=self.A, s=2)
        fig.colorbar(sc, ax=ax)
        if path:
            fig.savefig(path, dpi=100)
        return path
