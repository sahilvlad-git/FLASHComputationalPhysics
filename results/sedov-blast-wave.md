# Sedov-Taylor Blast Wave Results (2D and 3D)

## Setup

After getting FLASH 4.8 to compile and run cleanly, I set up a small set of 2D cylindrical and 3D spherical Sedov-Taylor runs (unsplit PPM hydro, PARAMESH AMR, ideal-gas `Gamma` EOS with $\gamma = 1.4$) and compared them against the exact self-similar solution in `analysis/sedov_exact.py`.

All 10 runs use the same unit box $[0, 1]^d$ centered at $(0.5, 0.5[, 0.5])$ and the same physical inputs:

| Parameter | Symbol | Value | Notes |
| :--- | :--- | :--- | :--- |
| Adiabatic index | $\gamma$ | `1.4` | Ideal gas; strong-shock density jump is $(\gamma+1)/(\gamma-1) = 6$ |
| Explosion energy | $E_0$ | `1.0` | Put into thermal energy inside $r_{\text{init}}$ |
| Ambient density | $\rho_0$ | `1.0` | Uniform background |
| Ambient pressure | $p_0$ | `1.0e-5` | Low enough to stay in the strong-shock regime ($p_s/p_0 \sim 10^5$–$10^6$) |
| Deposition radius | $r_{\text{init}}$ | `0.013671875` | Fixed at $7/512$ across all runs |
| End time | $t_{\max}$ | `0.05` (2D), `0.025` (3D) | Chosen so the final shock sits around $R_s \approx 0.22$–$0.24$ in both |

Keeping $r_{\text{init}}$ fixed across resolutions turned out to be useful: it separates numerical error (which shrinks as $\Delta x_{\min}$ gets smaller) from the physical difference between a finite initial hot region and an ideal point explosion ($r_{\text{init}} \to 0$).

---

## Radial profiles ($\rho, p, v_r$)

![2D vs 3D Sedov-Taylor radial profiles](figures/fig1_2d_vs_3d_profiles.png)

As the maximum AMR level increases (`lmax = 4` to `7` in 2D, `lmax = 3` to `6` in 3D), the shock sharpens steadily toward the exact jump of $\rho/\rho_0 = 6$. At the finest runs, the binned radial peak reaches `4.925` in `2d_amr_l7` ($512^2$ effective) and `4.053` in `3d_amr_l6` ($256^3$ effective). Behind the shock ($r \lesssim 0.15$), pressure flattens out near the exact central plateau ($p_c \approx 1.56$ in 2D at $t \approx 0.050$ and $p_c \approx 4.30$ in 3D at $t \approx 0.025$).

One thing that looked odd at first was the jagged radial velocity $v_r(r)$ inside $r \in [0.05, 0.16]$ on the coarser grids. Checking the saved profiles in `results/profiles/*.npz` showed two separate reasons for it:

1. **Bin width vs. cell width:** On `3d_amr_l3` ($\Delta x = 1/32$), the radial bins ($\Delta r = 0.005$) are much thinner than a grid cell, so 12 bins between $0.04$ and $0.18$ have no cell centers at all (3 bins in `2d_amr_l4`). That creates discrete grid-stepping noise, especially near the outer shock edge ($r \approx 0.25$–$0.28$).
2. **Very low density in the core:** `3d_amr_l4` ($\Delta x = 1/64$) has no empty bins, yet still shows the biggest velocity spike (`max|dv_r| = 0.469` at $r = 0.098$, where $\rho = 0.0035$). Since AMR coarsens the flat-pressure interior down to `lrefine_min = 2`, small momentum errors across coarse-fine boundaries get divided by a tiny density ($\delta v_r = \delta(\rho v_r)/\rho$). Refining the mesh brings `max|dv_r|` down by 26x (`0.469` at `l4` -> `0.059` at `l5` -> `0.018` at `l6`).

---

## Shock radius vs. time ($R_s \propto t^\alpha$)

From dimensional analysis, a point explosion expands as $R_s(t) = \beta(\gamma, \nu)\,(E_0/\rho_0)^{1/(\nu+2)}\,t^{2/(\nu+2)}$, which gives $\alpha = 0.5$ in 2D ($\nu = 2$) and $\alpha = 0.4$ in 3D ($\nu = 3$). For each plot file, `verify_run.py` finds $R_s$ from the outer half-maximum density crossing and fits a log-log slope only after $R_s \ge 4\,r_{\text{init}}$.

![Self-similar shock trajectory](figures/fig2_shock_trajectory.png)

| Finest Run | $t_{\text{final}}$ | $R_{s,\text{num}}$ | $R_{s,\text{exact}}$ | Rel. Error | Fitted $\alpha$ | Exact $\alpha$ | $\alpha$ Error |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `2d_amr_l7` ($512^2$) | `0.050029` | `0.225511` | `0.224572` | `+0.42%` | `0.49645` | `0.5000` | `-0.71%` |
| `3d_amr_l6` ($256^3$) | `0.025035` | `0.238278` | `0.236281` | `+0.85%` | `0.39560` | `0.4000` | `-1.10%` |

Every point in the ratio panel sits slightly above `1.00` (dropping from `+1.6%`–`+1.9%` early on to under `1%` at late times), and the fitted slopes sit about `0.7%`–`1.1%` below the exact values. Two simple effects explain both:
- Starting with finite $r_{\text{init}} > 0$ acts like a small time offset $t_0 > 0$, so $R_s \propto (t + t_0)^\alpha$ starts slightly ahead of $t^\alpha$ and looks slightly flatter on a $\log R_s$ vs. $\log t$ plot.
- Because the numerical shock is 2–3 cells wide, the outer half-maximum crossing sits slightly ahead of the exact discontinuity.

---

## Temperature and entropy

In a Sedov blast, density and temperature peak at opposite ends. The shock compresses gas into a dense shell ($\rho_s/\rho_0 = 6$), while the gas near the center expands to very low density at finite pressure, making it extremely hot. For an ideal point source ($r_{\text{init}} \to 0$), adiabatic expansion behind the shock gives:

$$\rho(\xi) \propto \xi^{\frac{\nu}{\gamma - 1}}, \qquad T(\xi) \propto \frac{p(\xi)}{\rho(\xi)} \propto \xi^{-\frac{\nu}{\gamma - 1}}$$

For $\gamma = 1.4$, that means $T \propto r^{-5}$ in 2D and $T \propto r^{-7.5}$ in 3D as $r \to 0$.

### Checking FLASH's `temp` field

When I inspected the native `("flash", "temp")` field in `2d_amr_l7` and `3d_amr_l6`, the raw ambient temperature came out to `1.202724e-13`. That looked strange until checking FLASH's `Gamma` EOS formula: even with dimensionless code inputs ($\rho_0 = 1$, $p_0 = 10^{-5}$), FLASH uses the CGS gas constant $R_{\text{gas}} = 8.3144626 \times 10^7\text{ erg mol}^{-1}\text{ K}^{-1}$ (with $\mu = 1$), so $T_0 = p_0 / (\rho_0 R_{\text{gas}}) = 1.202724 \times 10^{-13}$.

Normalizing everything as $T/T_0$ cancels that constant out. Across all leaf cells, `temp / T0` matches `(pres / p0) / (dens / rho0)` to a maximum relative difference of `1.87e-7` (2D) and `1.91e-7` (3D), which is right at 32-bit `float32` plot-file precision ($\approx 1.2 \times 10^{-7}$).

### Core temperature plateau from finite $r_{\text{init}}$

![Temperature and entropy profiles in 2D and 3D](figures/fig6_temperature_and_entropy.png)

Instead of blowing up to infinity near $r = 0$, the simulated temperature flattens out inside $r \approx 0.12$. That happens because $E_0 = 1$ starts inside a finite volume $V_{\text{init}}$ ($\pi r_{\text{init}}^2$ in 2D, $\frac{4}{3}\pi r_{\text{init}}^3$ in 3D), giving the initial central gas a finite uniform pressure $p_{\text{init}} = (\gamma-1)E_0 / V_{\text{init}}$ and entropy proxy $K_{\text{init}} = p_{\text{init}}/\rho_0^\gamma$.

If that initial gas expands adiabatically ($p/\rho^\gamma = K_{\text{init}}$) down to the late-time core pressure $p_c$, mass conservation puts the boundary of the initial driver gas (the contact discontinuity) at $r_{\text{CD}} = r_{\text{init}}/\rho_{\text{core}}^{1/\nu}$:

| Quantity (at $t_{\text{final}}$) | 2D Estimate / Exact | `2d_amr_l7` Measured | 3D Estimate / Exact | `3d_amr_l6` Measured |
| :--- | :---: | :---: | :---: | :---: |
| Initial driver entropy $K_{\text{init}}$ | `6.81e+02` | `6.86e+02` ($r=0.05$, `+0.71%`) | `3.74e+04` | `4.36e+04` ($r=0.05$, `+16.7%`) |
| Isentropic core $T_{\text{core}}/T_0$ | `1.20e+07` | `1.20e+07` ($r=0.05$) | `2.80e+08` | `3.12e+08` ($r=0.05$) |
| Contact radius $r_{\text{CD}}$ | `0.120` | Transition at $r \approx 0.11$–$0.12$ | `0.118` | Transition at $r \approx 0.11$–$0.12$ |
| Shell $T/T_0$ at $r = 0.16$ | `4.45e+05` (exact point) | `4.83e+05` (`+8.5%`) | `4.74e+06` (exact point) | `5.01e+06` (`+5.7%`) |
| Post-shock $T_s/T_0$ at $R_{\text{peak}}$ | `7.00e+04` (Rankine-Hugoniot) | `7.14e+04` (`+2.0%`) | `1.98e+05` (Rankine-Hugoniot) | `2.40e+05` (`+21.2%`) |

A few quick checks from `fig6`:
- Inside $r < r_{\text{CD}} \approx 0.12$, the core stays close to the initial driver entropy rather than following the point-source divergence. In 2D, $K$ stays within `0.71%` of $K_{\text{init}}$ even after expanding ~9x in radius; the `+16.7%` offset in 3D likely comes from weak reflected shock heating near the center. Outside $r_{\text{CD}}$, the swept-up gas follows the exact Sedov curve across roughly five orders of magnitude.
- Volume-weighted $\langle T \rangle_V/T_0$ and mass-weighted $\langle T \rangle_m/T_0$ agree to three digits in the core (`1.20e+07` vs. `1.20e+07` in `2d_amr_l7`; `3.12e+08` vs. `3.11e+08` in `3d_amr_l6`), so the plateau is not driven by isolated low-density cells.
- Matched AMR and uniform runs give the exact same core values (`2d_amr_l6` and `2d_uni_l6`: `1.16e+07`, `K = 6.53e+02`; `3d_amr_l5` and `3d_uni_l5`: `3.07e+08`, `K = 4.30e+04`).
- The two small bumps outside the shock at $r \approx 0.30$–$0.33$ on `3d_amr_l3` come from minor pressure smearing ($p \sim 10^{-2}$ against $p_0 = 10^{-5}$), which is invisible on a linear pressure axis (`fig1`) but shows up on a log scale; it disappears by `lmax = 4`.

---

## Notes and reproducibility

These runs solve pure inviscid Euler hydrodynamics (no radiation, conduction, or viscosity), so $T/T_0$ here is just an ideal-gas measure of internal energy per unit mass.

All figures can be regenerated from `results/sedov_benchmarks.csv` and `results/profiles/*.npz` without the raw HDF5 files:

~~~bash
source ~/FLASHphysics/flash_env/bin/activate
python analysis/plot_results.py
~~~
