"""ERMS Phase 1 - coupled-oscillator update rules (Master Build Plan, section 4).

Per tick (degree-normalized mean-field form, so one tick stays a stable
discrete step independent of node degree):

    phi_i(t+1) = phi_i(t) + dt * (omega_i + K * mean_j k_ij * sin(phi_j - phi_i))
    A_i(t+1)   = (1 - decay) * A_i(t) + alpha * K * mean_j k_ij * cos(phi_j - phi_i)

Energy (harmony cost):

    E = sum_ij k_ij * (1 - cos(phi_j - phi_i)) + gamma * sum_i A_i^2

The steady state of a Kuramoto field is a *rotating wave*: every node keeps
drifting at its intrinsic frequency, so the convergence measure for a query
is the tick-over-tick *change* of the coupling term, not its magnitude.

All updates are numpy-vectorized over flat directed edge arrays so one tick
is O(M) with a small constant (M = directed couplings).
"""
import numpy as np

TWO_PI = 2.0 * np.pi


class Oscillator:
    """Holds coupling parameters and applies the per-tick field update."""

    def __init__(self, dt=1.0, decay=0.10, alpha=0.05, beta=0.0,
                 gamma=0.0, omega_scale=0.05, f_max=1000.0, coupling=1.0):
        self.dt = dt          # tick length
        self.decay = decay    # lambda: amplitude leakage
        self.alpha = alpha    # amplitude feed from in-phase coupling
        self.beta = beta      # slow f drift (Phase 6)
        self.gamma = gamma    # amplitude regularizer in E
        self.omega_scale = omega_scale  # Hz band -> rad/tick scaling
        self.f_max = f_max
        self.coupling = coupling  # K: effective coupling strength

    def intrinsic_omega(self, f):
        """Tick-domain intrinsic frequency: maps the Hz band to rad/tick.

        f in [0, f_max] -> omega in [0, 2*pi*omega_scale].
        """
        return TWO_PI * (f / self.f_max) * self.omega_scale

    def step(self, phi, A, f, src, dst, k, extra_drive=None, extra_cos=None,
             omega_ref=0.0):
        """One oscillator step over the whole field.

        extra_drive / extra_cos: optional (N,) arrays adding a fixed
        seed-node's contribution to the coupling sums (harmonic query,
        plan section 4.2). The seed itself is not updated.

        omega_ref: iterate in a co-rotating frame (steady rotating wave
        becomes a fixed point, so the coupling term actually converges).

        Returns (phi_new, A_new, coupler) where coupler is the phase
        coupling term used for the convergence measure.
        """
        dphi = phi[dst] - phi[src]
        s = np.sin(dphi)
        c = np.cos(dphi)
        deg = np.maximum(np.bincount(src, minlength=len(phi)), 1).astype(float)
        if k is None:
            coupler = np.bincount(src, weights=s, minlength=len(phi)) / deg
            acoupler = np.bincount(src, weights=c, minlength=len(phi)) / deg
        else:
            coupler = np.bincount(src, weights=k * s, minlength=len(phi)) / deg
            acoupler = np.bincount(src, weights=k * c, minlength=len(phi)) / deg
        if extra_drive is not None:
            coupler = self.coupling * coupler + extra_drive
            acoupler = self.coupling * acoupler + extra_cos
        else:
            coupler = self.coupling * coupler
            acoupler = self.coupling * acoupler
        phi_new = phi + self.dt * (self.intrinsic_omega(f) - omega_ref + coupler)
        A_new = (1.0 - self.decay) * A + self.alpha * acoupler
        return phi_new, A_new, coupler

    def energy(self, phi, A, src, dst, k):
        """Harmony cost E (plan section 4.1)."""
        dphi = phi[dst] - phi[src]
        e = float(np.sum(k * (1.0 - np.cos(dphi))))
        if self.gamma:
            e += self.gamma * float(np.sum(A * A))
        return e

    def order_parameter(self, phi):
        """Kuramoto order parameter r = |mean(e^{i*phi})| in [0, 1]."""
        return float(np.abs(np.mean(np.exp(1j * phi))))
