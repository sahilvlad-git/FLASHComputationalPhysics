# Spatial Resolution Convergence & Error Analysis (2D vs. 3D)

## 1. Objective & Verification Metrics

This report quantifies spatial convergence across four AMR refinement levels in 2D (`lmax = 4–7`, $64^2 \to 512^2$ effective) and four levels in 3D (`lmax = 3–6`, $32^3 \to 256^3$ effective). Every accuracy metric is evaluated directly on native PARAMESH leaf cells in `analysis/verify_run.py` without uniform resampling:

* **Volume-weighted global $L_1$ relative error** over the inscribed evaluation domain $r \le R_{\text{eval}} = 0.45$:
  $$L_1(q) = \frac{\sum_{i:\,r_i \le 0.45} |q_i - q_{\text{exact}}(r_i)|\,V_i}{\sum_{i:\,r_i \le 0.45} q_{\text{exact}}(r_i)\,V_i}, \qquad q \in \{\rho, p\}$$
* **Peak shock compression** $\rho_{\max}/\rho_0$ measured from radial profiles (exact Rankine–Hugoniot limit = `6.000`).
* **Gradient-free Cartesian angular isotropy RMS** over the blast region $r \in [0.1\,R_s, 1.1\,R_s]$:
  $$\sigma_{\text{iso}} = \sqrt{\frac{\sum_i \left[\left(\rho_i - \bar{\rho}(r_i)\right)/\rho_0\right]^2 V_i}{\sum_i V_i}}$$
* **Relative total energy drift** $|E(t_{\text{final}}) - E(0)| / E(0)$ parsed from FLASH integrated diagnostics (`sedov.dat`).

---

## 2. Quantitative Convergence Table

| Run ID | Dim | Effective Grid | $\Delta x_{\min}$ | $r_{\text{init}}/\Delta x$ | $R_s$ Rel. Err | Fitted $\alpha$ | Peak $\rho/\rho_0$ | $L_1(\rho)$ | $L_1(p)$ | Isotropy RMS | Rel. Energy Drift |
| :--- | :-: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `2d_amr_l4` | 2D | $64^2$ | `1/64` | `0.875` | `+2.66%` | `0.50686` | `3.0444` | `0.11308` | `0.19048` | `0.26368` | `1.48e-14` |
| `2d_amr_l5` | 2D | $128^2$ | `1/128` | `1.75` | `+1.43%` | `0.48439` | `3.7061` | `0.06344` | `0.09108` | `0.19988` | `1.28e-14` |
| `2d_amr_l6` | 2D | $256^2$ | `1/256` | `3.50` | `+0.77%` | `0.49097` | `4.3996` | `0.03859` | `0.05486` | `0.16948` | `4.76e-14` |
| `2d_amr_l7` | 2D | $512^2$ | `1/512` | `7.00` | `+0.42%` | `0.49645` | `4.9248` | `0.02336` | `0.03233` | `0.14245` | `2.87e-14` |
| `3d_amr_l3` | 3D | $32^3$ | `1/32` | `0.4375` | `+7.94%` | `0.36719` | `2.2116` | `0.12091` | `0.41082` | `0.30987` | `8.64e-15` |
| `3d_amr_l4` | 3D | $64^3$ | `1/64` | `0.875` | `+3.53%` | `0.38614` | `2.6880` | `0.07360` | `0.22659` | `0.20937` | `5.69e-13` |
| `3d_amr_l5` | 3D | $128^3$ | `1/128` | `1.75` | `+1.68%` | `0.39059` | `3.4616` | `0.04197` | `0.12925` | `0.12434` | `1.02e-12` |
| `3d_amr_l6` | 3D | $256^3$ | `1/256` | `3.50` | `+0.85%` | `0.39560` | `4.0534` | `0.02390` | `0.07237` | `0.11688` | `2.31e-12` |

![Spatial resolution convergence in 2D and 3D](figures/fig3_convergence_order.png)

---

## 3. Empirical Convergence Orders & Physical Interpretation

Linear least-squares fits to $\log L_1$ vs. $\log \Delta x_{\min}$ across all four levels in each dimension yield:

| Dimension | Empirical $p_\rho$ ($L_1(\rho)$) | Empirical $p_p$ ($L_1(p)$) | Theoretical Bound (Strong Shock) |
| :--- | :---: | :---: | :---: |
| **2D AMR (`l4–l7`)** | `0.754` | `0.841` | $\le 1.0$ |
| **3D AMR (`l3–l6`)** | `0.783` | `0.833` | $\le 1.0$ |

* **Why convergence is sub-first-order ($p \approx 0.75$–$0.84$) instead of second-order:** Although FLASH's unsplit PPM solver achieves high-order accuracy on smooth flows, slope limiters locally drop to first order across discontinuities to maintain monotonicity (Godunov's theorem). Furthermore, the exact Sedov–Taylor profile behind the shock exhibits an integrable steep gradient directly behind $R_s^-$ plus a finite-$r_{\text{init}}$ core floor—both reducing global $L_1$ convergence rates to the classic $\mathcal{O}(\Delta x^{0.75\text{–}0.85})$ range.
* **Why $p_p > p_\rho$:** Pressure relaxes to a smooth finite core value ($p_c > 0$) with a gentler post-shock gradient than density, which spikes steeply to $6\rho_0$ in a thin swept-up shell before dropping toward zero.
* **Why 3D peak compression trails 2D at equal $\Delta x_{\min}$:** At $\Delta x_{\min} = 1/256$, `2d_amr_l6` reaches `4.400` (`73.3%` of exact `6.0`) whereas `3d_amr_l6` reaches `4.053` (`67.6%`). Because a sphere sweeps volume as $r^3$ vs. $r^2$ for a cylinder, the swept-up ambient mass packs into a **1.5× thinner** post-shock shell in 3D ($\Delta R_{\text{shell}}/R_s \propto 1/(\nu \cdot 6)$), meaning equal cell spacing resolves the 3D shell with ~`1.5×` fewer grid zones.
* **Cartesian isotropy and conservation:** Angular density RMS decreases monotonically from `0.264 → 0.142` in 2D and `0.310 → 0.117` in 3D as the shock radius spans more Cartesian cells. Total energy is conserved to `10^-14` in 2D and `10^-15`–`2.3e-12` in 3D (the slight growth with 3D refinement reflects accumulated floating-point flux-correction rounding across 3D AMR coarse–fine block interfaces over 726 steps, still 10 orders of magnitude below discretization error).

---

## 4. Methodological Caveat: Domain-Volume Dilution in Raw $L_1(\rho)$

A naive reading of Panel (a) in `fig3_convergence_order.png` might suggest 3D density accuracy is *better* than 2D at equal cell spacing (`L1(rho) = 0.02390` in `3d_amr_l6` vs. `0.03859` in `2d_amr_l6` at $\Delta x = 1/256$), contradicting both $L_1(p)$ (`0.07237` vs. `0.05486`) and peak compression (`4.05` vs. `4.40`).

**Verified explanation:** Because $L_1(\rho)$ integrates over $r \le 0.45$, undisturbed ambient gas ($\rho = 1$, zero error) contributes heavily to the denominator $\int \rho_{\text{exact}}\,dV$. The fraction of the evaluation volume actually inside the blast wave is:

$$f_{\text{blast, 2D}} = \left(\frac{0.22487}{0.45}\right)^2 = 25.0\%, \qquad f_{\text{blast, 3D}} = \left(\frac{0.23628}{0.45}\right)^3 = 14.5\%$$

Ambient gas therefore dilutes 3D $L_1(\rho)$ by a geometric factor of $25.0 / 14.5 = \mathbf{1.72\times}$ relative to 2D—closely matching the observed `1.61×` ratio. Removing this ambient dilution yields blast-interior normalized density errors of:

* `2d_amr_l6`: $L_1(\rho) / f_{\text{blast}} = \mathbf{0.1546}$
* `3d_amr_l6`: $L_1(\rho) / f_{\text{blast}} = \mathbf{0.1651}$

This restores full physical consistency across all metrics ($L_1(\rho)/f_{\text{blast}}$, $L_1(p)$, and $\rho_{\max}/\rho_0$): **3D is slightly harder to resolve than 2D at identical $\Delta x_{\min}$**. Note that $L_1(p)$ is immune to this dilution because ambient pressure $p_0 = 10^{-5} \approx 0$ contributes negligibly to its denominator.
