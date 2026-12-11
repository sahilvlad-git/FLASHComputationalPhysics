# Spatial Convergence Study (2D and 3D)

## Metrics checked

To see how quickly the numerical solution approaches the exact Sedov-Taylor profile as the grid gets finer, I ran four AMR levels in 2D (`lmax = 4` to `7`, $64^2 \to 512^2$ effective) and four in 3D (`lmax = 3` to `6`, $32^3 \to 256^3$ effective). `analysis/verify_run.py` computes every metric directly on FLASH's PARAMESH leaf cells without resampling to a uniform grid:

- **Volume-weighted $L_1$ relative error** inside $r \le 0.45$ (staying away from the box boundaries):
  $$L_1(q) = \frac{\sum_{i:\,r_i \le 0.45} |q_i - q_{\text{exact}}(r_i)|\,V_i}{\sum_{i:\,r_i \le 0.45} q_{\text{exact}}(r_i)\,V_i}, \qquad q \in \{\rho, p\}$$
- **Peak shock density** $\rho_{\max}/\rho_0$ from the radial profile (exact strong-shock limit is `6.000`).
- **Angular isotropy RMS** across the blast region $r \in [0.1\,R_s, 1.1\,R_s]$, measuring how much individual cells deviate from the radial mean $\bar{\rho}(r)$ on a Cartesian grid:
  $$\sigma_{\text{iso}} = \sqrt{\frac{\sum_i \left[\left(\rho_i - \bar{\rho}(r_i)\right)/\rho_0\right]^2 V_i}{\sum_i V_i}}$$
- **Relative total energy drift** $|E(t_{\text{final}}) - E(0)| / E(0)$ read from `sedov.dat`.

---

## Convergence results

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

## Convergence rates and observations

Fitting $\log L_1$ against $\log \Delta x_{\min}$ across all four levels in each dimension gives:

| Dimension | Fitted $p_\rho$ | Fitted $p_p$ | Strong-Shock Limit |
| :--- | :---: | :---: | :---: |
| **2D AMR (`l4`–`l7`)** | `0.754` | `0.841` | $\le 1.0$ |
| **3D AMR (`l3`–`l6`)** | `0.783` | `0.833` | $\le 1.0$ |

A few things stand out from the table and `fig3`:

- **Why the slopes are around `0.75`–`0.84` instead of `2`:** Even though PPM is high-order on smooth flows, slope limiters drop to first order across a shock to prevent unphysical oscillations. On top of that, the exact Sedov profile has a very sharp drop right behind $R_s^-$ plus the finite-$r_{\text{init}}$ core difference, so getting $\mathcal{O}(\Delta x^{0.75\text{–}0.85})$ in $L_1$ is expected.
- **Why pressure converges slightly faster than density:** Behind the shock, pressure settles to a smooth, finite central value ($p_c > 0$), while density peaks sharply at $6\rho_0$ in a thin shell and drops almost to zero in the center.
- **Why 3D peak density lags 2D at the same cell size:** At $\Delta x_{\min} = 1/256$, `2d_amr_l6` hits `4.400` (`73.3%` of `6.0`), while `3d_amr_l6` reaches `4.053` (`67.6%`). Because a sphere's volume grows as $r^3$ instead of $r^2$, the swept-up mass gets squeezed into a post-shock shell that is roughly `1.5x` thinner in 3D ($\Delta R_{\text{shell}}/R_s \propto 1/(\nu \cdot 6)$), so the same $\Delta x$ puts fewer cells across the 3D shell.
- **Isotropy and energy conservation:** Angular RMS drops steadily from `0.264` to `0.142` in 2D and from `0.310` to `0.117` in 3D as more Cartesian cells resolve the curved shock. Total energy stays conserved to `10^-14` in 2D and `10^-15`–`2.3e-12` in 3D (the small rise in 3D is just floating-point rounding across AMR flux corrections over 726 steps, tiny compared to the spatial error).

---

## Why raw 3D $L_1(\rho)$ looks lower than 2D

Looking only at Panel (a) of `fig3`, `3d_amr_l6` appears to have a *smaller* density error than `2d_amr_l6` at the exact same cell spacing (`0.02390` vs. `0.03859`), even though 3D is worse in both $L_1(p)$ (`0.07237` vs. `0.05486`) and peak compression (`4.05` vs. `4.40`).

The reason is the ambient gas inside the $r \le 0.45$ integration region. Outside the shock, $\rho = 1$ with zero error, so it inflates the denominator $\int \rho_{\text{exact}}\,dV$. The fraction of the evaluation volume actually occupied by the blast wave is:

$$f_{\text{blast, 2D}} = \left(\frac{0.22487}{0.45}\right)^2 = 25.0\%, \qquad f_{\text{blast, 3D}} = \left(\frac{0.23628}{0.45}\right)^3 = 14.5\%$$

That extra undisturbed volume dilutes 3D $L_1(\rho)$ by a factor of $25.0 / 14.5 = 1.72$ relative to 2D, which explains the observed `1.61x` gap. Dividing by $f_{\text{blast}}$ to compare error over the blast interior itself gives:

- `2d_amr_l6`: $L_1(\rho) / f_{\text{blast}} = 0.1546$
- `3d_amr_l6`: $L_1(\rho) / f_{\text{blast}} = 0.1651$

Once that geometric factor is accounted for, all three metrics ($L_1(\rho)/f_{\text{blast}}$, $L_1(p)$, and peak compression) agree: 3D is slightly harder to resolve than 2D at the same $\Delta x_{\min}$. Pressure error $L_1(p)$ does not suffer from this dilution because $p_0 = 10^{-5}$ adds almost nothing to its denominator.
