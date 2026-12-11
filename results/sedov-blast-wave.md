# Sedov–Taylor Blast Wave Verification & Thermodynamic Structure

## 1. Objective & Problem Formulation

This study verifies 2D cylindrical and 3D spherical Sedov–Taylor point-explosion simulations executed with **FLASH 4.8** (unsplit PPM hydrodynamics, PARAMESH AMR, ideal-gas `Gamma` EOS with $\gamma = 1.4$) against the exact analytical self-similar solution implemented in `analysis/sedov_exact.py`.

All 10 completed runs share a unit Cartesian domain $[0, 1]^d$ centered at $(0.5, 0.5[, 0.5])$ with identical dimensionless physical parameters:

| Parameter | Symbol | Value | Role |
| :--- | :--- | :--- | :--- |
| Adiabatic index | $\gamma$ | `1.4` | Diatomic ideal gas; strong-shock compression limit $\rho_s/\rho_0 = (\gamma+1)/(\gamma-1) = 6$ |
| Explosion energy | $E_0$ | `1.0` | Deposited thermally inside initial radius $r_{\text{init}}$ |
| Ambient density | $\rho_0$ | `1.0` | Uniform background gas |
| Ambient pressure | $p_0$ | `1.0e-5` | Ensures strong-shock regime ($p_s / p_0 \sim 10^5$–$10^6$) |
| Deposition radius | $r_{\text{init}}$ | `0.013671875` | Fixed physical deposition radius ($7/512$) held constant across all refinement levels |
| Final time | $t_{\max}$ | `0.05` (2D), `0.025` (3D) | Chosen so final shock radii match closely ($R_s \approx 0.225$ in 2D, $0.236$ in 3D) |

Holding $r_{\text{init}}$ fixed across resolutions separates **numerical discretization error** (which decreases as $\Delta x_{\min} \to 0$) from **finite-radius model discrepancy** relative to the idealized singular point explosion ($r_{\text{init}} \to 0$).

---

## 2. Hydrodynamic Radial Profiles ($\rho, p, v_r$)

![2D vs 3D Sedov-Taylor radial profiles](figures/fig1_2d_vs_3d_profiles.png)

* **Shock structure and compression:** As AMR resolution increases (`lmax = 4 → 7` in 2D; `lmax = 3 → 6` in 3D), the smeared numerical front sharpens monotonically onto the exact Rankine–Hugoniot jump ($\rho_s/\rho_0 = 6$). At the finest resolutions, radial-profile peak density reaches `4.925` in `2d_amr_l7` ($512^2$ effective) and `4.053` in `3d_amr_l6` ($256^3$ effective).
* **Interior pressure plateau:** Behind the shock shell ($r \lesssim 0.15$), pressure relaxes to a nearly uniform finite core value matching exact theory ($p_c \approx 1.56$ in 2D at $t \approx 0.050$; $p_c \approx 4.30$ in 3D at $t \approx 0.025$).
* **Coarse-grid radial velocity oscillations ($r \in [0.05, 0.16]$):** On coarse meshes, $v_r(r)$ exhibits noticeable sawtooth oscillations around the linear Sedov profile $v_r \propto r$ before converging cleanly onto exact theory at fine resolution. Direct inspection of `results/profiles/*.npz` isolates two distinct causes:
  1. **Radial-bin oversampling ($\Delta r = 0.005 \ll \Delta x$):** On `3d_amr_l3` ($\Delta x = 1/32$), 12 bins in $[0.04, 0.18]$ contain zero cell centers (3 bins in `2d_amr_l4`), producing discrete Cartesian lattice stepping—most visible as the outer shock shoulder at $r \approx 0.25$–$0.28$.
  2. **Evacuated-cavity amplification across AMR boundaries:** `3d_amr_l4` ($\Delta x = 1/64$) has zero empty bins yet displays the largest velocity spike (`max|dv_r| = 0.469` at $r = 0.098$, where $\rho = 0.0035$). Because AMR derefines the flat-pressure core to `lrefine_min = 2`, small momentum perturbations across coarse–fine boundaries divide by tiny $\rho$ ($\delta v_r = \delta(\rho v_r)/\rho$). Refining the mesh collapses `max|dv_r|` by **26×** (`0.469` at `l4` → `0.059` at `l5` → `0.018` at `l6`).

---

## 3. Self-Similar Shock Trajectory ($R_s \propto t^\alpha$)

Dimensional analysis of a point explosion yields $R_s(t) = \beta(\gamma, \nu)\,(E_0/\rho_0)^{1/(\nu+2)}\,t^{2/(\nu+2)}$, predicting $\alpha = 1/2 = 0.5000$ in 2D ($\nu = 2$) and $\alpha = 2/5 = 0.4000$ in 3D ($\nu = 3$). Shock radii are extracted at every plot dump via sub-cell outer half-maximum density crossing and fitted in log-log space strictly over the self-similar window $R_s \ge 4\,r_{\text{init}}$.

![Self-similar shock trajectory](figures/fig2_shock_trajectory.png)

| Finest Run | $t_{\text{final}}$ | $R_{s,\text{num}}$ | $R_{s,\text{exact}}$ | Rel. Error | Fitted $\alpha$ | Exact $\alpha$ | $\alpha$ Error |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `2d_amr_l7` ($512^2$) | `0.050029` | `0.225511` | `0.224572` | `+0.42%` | `0.49645` | `0.5000` | `-0.71%` |
| `3d_amr_l6` ($256^3$) | `0.025035` | `0.238278` | `0.236281` | `+0.85%` | `0.39560` | `0.4000` | `-1.10%` |

* **Systematic positive $R_s$ offset and slight negative $\alpha$ bias:** Every ratio point in the lower panel sits slightly above `1.00` (relaxing from `+1.6%`–`+1.9%` at early dumps into the `±1%` band at late time), while fitted exponents lie ~`0.7%`–`1.1%` below theory. This reflects two physical/methodological effects rather than a solver bug:
  1. Starting from finite $r_{\text{init}} > 0$ behaves like a small positive time offset $t_0 > 0$ ($R_s \propto (t + t_0)^\alpha$), placing early numerical radii ahead of $t^\alpha$ and slightly flattening the apparent log-log slope.
  2. On a shock spread over ~2–3 grid zones, the outer half-maximum density crossing lies slightly ahead of the analytical discontinuity.

---

## 4. Thermodynamic Structure: Temperature Inversion & Finite-Radius Entropy Plateau

In a strong blast wave, **density and temperature peak at opposite ends of the flow**. The shock compresses ambient gas into a dense shell ($\rho_s/\rho_0 = 6$), while the innermost gas—heated when shock velocity was highest—expands to tiny density at finite pressure, driving extreme temperatures in the core. For a singular point explosion ($r_{\text{init}} \to 0$), adiabatic interior evolution predicts power-law core divergence:

$$\rho(\xi) \propto \xi^{\frac{\nu}{\gamma - 1}}, \qquad T(\xi) \propto \frac{p(\xi)}{\rho(\xi)} \propto \xi^{-\frac{\nu}{\gamma - 1}} \quad \Longrightarrow \quad T \propto r^{-5}\text{ (2D)}, \;\; T \propto r^{-7.5}\text{ (3D)}$$

### Native FLASH EOS Verification

Direct inspection of `("flash", "temp")` across all leaf cells in `2d_amr_l7` and `3d_amr_l6` confirms:

* **CGS EOS scaling:** FLASH evaluates $T = (\mu / R_{\text{gas}})(p/\rho)$ with $\mu = 1$ and $R_{\text{gas}} = 8.3144626 \times 10^7\text{ erg mol}^{-1}\text{ K}^{-1}$, yielding ambient $T_0 = p_0 / (\rho_0 R_{\text{gas}}) = 1.202724 \times 10^{-13}$ (exact match to 7 significant digits). All results are therefore normalized as dimensionless $T/T_0$.
* **Cell-level EOS precision:** The maximum relative discrepancy between native `temp / T0` and `(pres / p0) / (dens / rho0)` across all leaf cells is `1.87e-7` (2D) and `1.91e-7` (3D)—consistent with 32-bit `float32` HDF5 plot-file precision ($\epsilon \approx 1.19 \times 10^{-7}$).

### Finite-$r_{\text{init}}$ Isentropic Core vs. Point-Source Divergence

![Thermodynamic inversion and finite-radius entropy plateau](figures/fig6_thermodynamic_structure.png)

Because $E_0 = 1$ is deposited over a finite volume $V_{\text{init}}$ ($\pi r_{\text{init}}^2$ in 2D; $\frac{4}{3}\pi r_{\text{init}}^3$ in 3D), the initial driver gas carries a **finite uniform specific entropy** $K_{\text{init}} = p_{\text{init}}/\rho_0^\gamma$ where $p_{\text{init}} = (\gamma-1)E_0 / V_{\text{init}}$. Expanding this driver gas isentropically down to the late-time core pressure $p_c$ predicts a finite isothermal/isentropic core plateau bounded by a contact discontinuity at $r_{\text{CD}} = r_{\text{init}}/\rho_{\text{core}}^{1/\nu}$:

| Quantity (at $t_{\text{final}}$) | 2D First-Principles Theory | `2d_amr_l7` Measured | 3D First-Principles Theory | `3d_amr_l6` Measured |
| :--- | :---: | :---: | :---: | :---: |
| Initial driver entropy $K_{\text{init}} = p_{\text{init}}/\rho_0^\gamma$ | `6.81e+02` | `6.86e+02` (at $r=0.05$, `+0.71%`) | `3.74e+04` | `4.36e+04` (at $r=0.05$, `+16.7%`) |
| Isentropic core plateau $T_{\text{core}}/T_0$ | `1.20e+07` | `1.20e+07` (at $r=0.05$) | `2.80e+08` | `3.12e+08` (at $r=0.05$) |
| Contact discontinuity radius $r_{\text{CD}}$ | `0.120` | Transition observed at $r \approx 0.11$–$0.12$ | `0.118` | Transition observed at $r \approx 0.11$–$0.12$ |
| Shock-heated shell $T/T_0$ at $r = 0.16$ | `4.45e+05` (exact point) | `4.83e+05` (`+8.5%`) | `4.74e+06` (exact point) | `5.01e+06` (`+5.7%`) |
| Post-shock jump $T_s/T_0$ at $R_{\text{peak}}$ | `7.00e+04` (Rankine–Hugoniot) | `7.14e+04` (`+2.0%`) | `1.98e+05` (Rankine–Hugoniot) | `2.40e+05` (`+21.2%`) |

* **Physical interpretation:** Inside $r < r_{\text{CD}} \approx 0.12$, the numerical solution faithfully preserves the finite-radius driver entropy rather than diverging to infinity; in 2D, core entropy is conserved to `0.71%` after a `~9×` radial expansion, while the `+16.7%` excess in 3D reflects weak inward-reflected shock heating. Outside $r_{\text{CD}}$, swept-up ambient gas tracks the exact point-source Sedov–Taylor $T/T_0$ and $K = p/\rho^\gamma$ curves cleanly across nearly five orders of magnitude.
* **Volume vs. mass weighting:** Volume-weighted $\langle T \rangle_V/T_0$ and mass-weighted $\langle T \rangle_m/T_0$ agree to three significant figures inside the core (`1.20e+07` vs. `1.20e+07` in `2d_amr_l7`; `3.12e+08` vs. `3.11e+08` in `3d_amr_l6`), ruling out single-cell low-$\rho$ artifacts.
* **AMR thermodynamic invariance:** Matched AMR and uniform runs yield identical core temperatures and entropies to three significant digits (`2d_amr_l6` vs. `2d_uni_l6`: `1.16e+07`, `K = 6.53e+02`; `3d_amr_l5` vs. `3d_uni_l5`: `3.07e+08`, `K = 4.30e+04`).
* **Coarse-grid log-scale foot (`3d_amr_l3`):** Small pressure-smearing bumps ($p \sim 10^{-2}$ vs. $p_0 = 10^{-5}$) at $r \approx 0.30$–$0.33$ are invisible on linear pressure plots (`fig1`) but span 2–3 decades on the log-scale $T/T_0$ and $K$ axes; they vanish completely by `lmax = 4`.

---

## 5. Limitations & Reproducibility

* **Model scope:** Inviscid ideal-gas Euler hydrodynamics without radiative cooling, thermal conduction, viscosity, or ionization; $T/T_0$ represents ideal-gas thermal energy per unit mass.
* **Regenerate all figures** strictly from versioned `results/sedov_benchmarks.csv` and `results/profiles/*.npz` (no HDF5 files required):

~~~bash
source ~/FLASHphysics/flash_env/bin/activate
python analysis/plot_results.py
~~~
