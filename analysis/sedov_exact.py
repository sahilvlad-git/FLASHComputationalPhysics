"""Exact self-similar Sedov-Taylor blast-wave solver (uniform ambient medium).

Solves the inviscid Euler similarity equations for planar (dim=1),
cylindrical (dim=2), and spherical (dim=3) strong explosions following
Sedov (1959) and Kamm & Timmes (2007).
"""

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq

_trapz = getattr(np, "trapezoid", getattr(np, "trapz", None))


class SedovExact:
    """Analytical Sedov-Taylor solution for an ideal gas in a uniform medium."""

    def __init__(self, gamma=1.4, dim=3, E0=1.0, rho0=1.0, p0=1e-5):
        if dim not in (1, 2, 3):
            raise ValueError("dim must be 1, 2, or 3")
        self.gamma = float(gamma)
        self.dim = int(dim)
        self.E0 = float(E0)
        self.rho0 = float(rho0)
        self.p0 = float(p0)

        g = self.gamma
        j = float(self.dim)
        self.u_0 = 1.0 / g
        self.u_s = 2.0 / (g + 1.0)
        self.delta_s = g * self.u_s - 1.0
        self.k = 2.0 + j * (g - 1.0)
        self.u3 = (j + 2.0) / self.k

        def poly(x):
            return g * (g + 1.0) * x**2 - 2.0 * (g + 1.0) * x + 2.0

        # Partial-fraction exponents for xi(u)
        self.A = -2.0 / (j + 2.0)
        self.B = (g - 1.0) / (2.0 * g + j - 2.0)
        self.C = -poly(self.u3) / (self.k * self.u3 * (g * self.u3 - 1.0))

        # Partial-fraction exponents for G(u) = rho / rho0
        self.D1 = 2.0 / (g - 2.0)
        self.D2 = j / (2.0 * g + j - 2.0)
        self.D3 = -j * poly(self.u3) / (self.k * (1.0 - self.u3) * (g * self.u3 - 1.0))

        # Rankine-Hugoniot strong-shock jumps
        self.G_s = (g + 1.0) / (g - 1.0)
        self.P_s = 2.0 / (g + 1.0)
        self.sigma = {1: 2.0, 2: 2.0 * np.pi, 3: 4.0 * np.pi}[self.dim]

        # Dimensionless energy constant alpha_E = E0 / (rho0 * R^(j+2) / t^2)
        self.alpha_E = self._compute_energy_integral()
        self.beta = self.alpha_E ** (-1.0 / (j + 2.0))

    def _u_from_tau(self, tau):
        delta = self.delta_s * np.exp(tau)
        return (1.0 + delta) / self.gamma, delta

    def _log_xi_of_tau(self, tau):
        j, k = float(self.dim), self.k
        u, _ = self._u_from_tau(tau)
        f_u = u / self.u_s
        f_k = ((j + 2.0) - k * u) / ((j + 2.0) - k * self.u_s)
        return self.A * np.log(f_u) + self.B * tau + self.C * np.log(f_k)

    def _state_from_tau(self, tau):
        g, j, k = self.gamma, float(self.dim), self.k
        u, _ = self._u_from_tau(tau)
        xi = np.exp(self._log_xi_of_tau(tau))
        f_u = u / self.u_s
        f_1u = (1.0 - u) / (1.0 - self.u_s)
        f_k = ((j + 2.0) - k * u) / ((j + 2.0) - k * self.u_s)

        G = self.G_s * (f_1u ** self.D1) * np.exp(self.D2 * tau) * (f_k ** self.D3)
        pref = 0.5 * (g - 1.0) * self.G_s * (1.0 - self.u_s) / self.delta_s
        P_hat = (
            pref
            * (u ** 2)
            * (f_u ** (2.0 * self.A))
            * (f_1u ** (self.D1 + 1.0))
            * (f_k ** (2.0 * self.C + self.D3))
        )
        return xi, u, G, P_hat

    def _compute_energy_integral(self):
        g, j, k = self.gamma, float(self.dim), self.k
        a0 = 2.0 / (j + 2.0)

        def integrand_y(y):
            tau = np.log(y) / self.B
            xi, u, G, P_hat = self._state_from_tau(tau)
            e_dimless = 0.5 * G * (xi * u) ** 2 + P_hat / (g - 1.0)
            poly = g * (g + 1.0) * u**2 - 2.0 * (g + 1.0) * u + 2.0
            dlnxi_dtau = poly / (g * u * ((j + 2.0) - k * u))
            f_u = u / self.u_s
            f_k = ((j + 2.0) - k * u) / ((j + 2.0) - k * self.u_s)
            xi_over_y = (f_u ** self.A) * (f_k ** self.C)
            dxi_dy = xi_over_y * dlnxi_dtau / self.B
            return (xi ** (j - 1.0)) * e_dimless * dxi_dy

        val, _ = quad(integrand_y, 0.0, 1.0, epsabs=1e-13, epsrel=1e-13, limit=200)
        return self.sigma * (a0 ** 2) * val

    def shock_radius(self, t):
        t = np.asarray(t, dtype=float)
        return (
            self.beta
            * ((self.E0 / self.rho0) ** (1.0 / (self.dim + 2.0)))
            * (t ** (2.0 / (self.dim + 2.0)))
        )

    def shock_velocity(self, t):
        t = np.asarray(t, dtype=float)
        return (2.0 / (self.dim + 2.0)) * self.shock_radius(t) / t

    def evaluate(self, r, t):
        """Evaluate exact density, pressure, and radial velocity at radii r and time t."""
        r = np.asarray(r, dtype=float)
        R_s = float(self.shock_radius(t))
        U_s = float(self.shock_velocity(t))
        xi_arr = r / R_s

        rho = np.full_like(r, self.rho0, dtype=float)
        pres = np.full_like(r, self.p0, dtype=float)
        vel = np.zeros_like(r, dtype=float)

        _, _, _, P_center = self._state_from_tau(-500.0)

        for idx, xi in enumerate(xi_arr):
            if xi >= 1.0:
                continue
            if xi <= 1e-12:
                rho[idx] = 0.0
                pres[idx] = self.rho0 * (U_s ** 2) * P_center
                vel[idx] = 0.0
            else:
                target = np.log(xi)
                tau_low = min(-10.0, (target - 5.0) / self.B)
                while self._log_xi_of_tau(tau_low) > target:
                    tau_low *= 2.0
                tau = brentq(
                    lambda x: self._log_xi_of_tau(x) - target,
                    tau_low,
                    0.0,
                    xtol=1e-14,
                    rtol=1e-14,
                )
                _, u, G, P_hat = self._state_from_tau(tau)
                rho[idx] = self.rho0 * G
                pres[idx] = self.rho0 * (U_s ** 2) * P_hat
                vel[idx] = U_s * xi * u

        return {"R_s": R_s, "U_s": U_s, "rho": rho, "pres": pres, "vel": vel}


if __name__ == "__main__":
    print("Self-verification of SedovExact (gamma=1.4, E0=1, rho0=1, p0=1e-5):")
    for dim, tmax in [(2, 0.05), (3, 0.025)]:
        s = SedovExact(gamma=1.4, dim=dim, E0=1.0, rho0=1.0, p0=1e-5)
        R_s = float(s.shock_radius(tmax))
        U_s = float(s.shock_velocity(tmax))
        p_s = s.rho0 * U_s**2 * s.P_s
        r_grid = np.linspace(0.0, R_s * (1.0 - 1e-12), 5000)
        sol = s.evaluate(r_grid, tmax)
        e_dens = 0.5 * sol["rho"] * sol["vel"] ** 2 + sol["pres"] / (s.gamma - 1.0)
        E_num = _trapz(s.sigma * (r_grid ** (dim - 1)) * e_dens, r_grid)
        M_num = _trapz(s.sigma * (r_grid ** (dim - 1)) * sol["rho"], r_grid)
        M_exact = (s.sigma / dim) * (R_s ** dim) * s.rho0
        print(
            f"  {dim}D (t={tmax}): alpha_E={s.alpha_E:.6f}, beta={s.beta:.6f}, "
            f"R_s={R_s:.6f}, p_s/p0={p_s/1e-5:.2e}, "
            f"rho_s/rho0={sol['rho'][-1]:.6f}, "
            f"E_err={abs(E_num - 1.0):.2e}, M_err={abs(M_num - M_exact)/M_exact:.2e}"
        )
