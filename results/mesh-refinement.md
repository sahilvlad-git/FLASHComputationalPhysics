# Adaptive Mesh Refinement (AMR) Efficiency & Uniform Grid Comparison

## 1. Objective & Experimental Design

Adaptive Mesh Refinement (PARAMESH) concentrates fine cells along the expanding shock front while coarsening the undisturbed ambient exterior ($r > R_s$) and flat-pressure interior cavity down to `lrefine_min = 2`. To quantify the true accuracy–cost trade-off rather than assuming AMR is lossless, we executed matched-resolution **AMR vs. Uniform** benchmark pairs at identical finest cell widths ($\Delta x_{\min}$) and identical 4-rank MPI layouts:

* **2D Pair ($\Delta x_{\min} = 1/256$, $256^2$ effective):** `2d_amr_l6` (`lmin=2, lmax=6`) vs. `2d_uni_l6` (`lmin=lmax=6`).
* **3D Pair ($\Delta x_{\min} = 1/128$, $128^3$ effective):** `3d_amr_l5` (`lmin=2, lmax=5`) vs. `3d_uni_l5` (`lmin=lmax=5`).

*(A 3D uniform run at `lmax = 6` requires $32^3 = 32,768$ leaf blocks, exceeding the 4-rank × 5,000 `MAXBLOCKS` capacity and workstation RAM ceiling; `lmax = 5` with `4,096` leaf blocks is the largest controlled uniform 3D baseline on this machine.)*

---

## 2. Head-to-Head AMR vs. Uniform Results

| Metric | `2d_amr_l6` | `2d_uni_l6` | 2D AMR Advantage | `3d_amr_l5` | `3d_uni_l5` | 3D AMR Advantage |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Wall-clock time (4 MPI ranks) | `4.85 s` | `15.23 s` | **3.14× faster** | `339.66 s` | `1,288.12 s` | **3.79× faster** |
| Final leaf blocks | `388` | `1,024` | **-62.1% blocks** | `1,632` | `4,096` | **-60.2% blocks** |
| Total time steps (`n_steps`) | `295` | `295` | Identical CFL | `353` | `353` | Identical CFL |
| Single plot file (`0010`) | `0.78 MiB` | `1.95 MiB` | **-60.2%** | `22.53 MiB` | `56.45 MiB` | **-60.1%** |
| Single checkpoint (`0002`) | `5.22 MiB` | `13.69 MiB` | **-61.8%** | `146.47 MiB` | `367.52 MiB` | **-60.1%** |
| Cumulative HDF5 I/O | `16.23 MiB` | `62.55 MiB` | **-74.1% disk I/O** | `428.08 MiB` | `1,723.50 MiB` | **-75.2% disk I/O** |
| Shock radius $R_s$ | `0.226598` | `0.226598` | Exact match | `0.240126` | `0.240126` | Exact match |
| Peak compression $\rho_{\max}/\rho_0$ | `4.3996` | `4.3996` | Exact match | `3.4616` | `3.4616` | Exact match |
| Angular isotropy RMS | `0.16948` | `0.16948` | Exact match | `0.12434` | `0.12434` | Exact match |
| $L_1(\rho)$ error | `0.038592` | `0.038633` | `rel. ΔL1 = 0.11%` | `0.041967` | `0.041932` | `rel. ΔL1 = 0.08%` |
| $L_1(p)$ error | `0.054863` | `0.054863` | Exact match | `0.129253` | `0.129253` | Exact match |
| Core $T/T_0$ ($r = 0.05$) | `1.16e+07` | `1.16e+07` | Exact match | `3.07e+08` | `3.07e+08` | Exact match |
| Core entropy $K$ ($r = 0.05$) | `6.53e+02` | `6.53e+02` | Exact match | `4.30e+04` | `4.30e+04` | Exact match |

![Accuracy vs computational cost Pareto front](figures/fig4_amr_vs_uniform_pareto.png)

* **Pareto dominance with negligible accuracy penalty:** In both 2D and 3D, AMR delivers `3.14×`–`3.79×` faster runtimes and `~75%` smaller cumulative disk footprints while reproducing shock position, peak density, pressure error, angular isotropy, and core thermodynamics identically (relative $L_1(\rho)$ difference $\le 0.11\%$).
* **Why cumulative I/O savings (`~75%`) exceed final leaf-block savings (`~61%`):** Uniform grids write full `1,024`-block (2D) or `4,096`-block (3D) meshes at *every* early output dump from $t = 0$. AMR starts with a compact refined region around $r_{\text{init}}$ and grows active blocks only as the shock perimeter/surface expands.
* **Thermodynamic invariance under derefinement:** Coarsening the flat-pressure core cavity down to `lrefine_min = 2` introduces zero measurable drift in either core temperature ($T/T_0$) or specific entropy proxy ($K = p/\rho^\gamma$) compared to keeping the entire cavity at `lmax`.

---

## 3. Geometric Mesh Scaling ($N_{\text{eff}} = 1/\Delta x_{\min}$)

In a uniform mesh, active leaf blocks grow as the domain volume: $N_{\text{blocks}} \propto N_{\text{eff}}^2$ in 2D and $N_{\text{eff}}^3$ in 3D. When AMR tracks a thin shock front of codimension 1 (a 1D ring in 2D or a 2D spherical shell in 3D), asymptotic leaf-block scaling should drop by one power of $N_{\text{eff}}$:

$$N_{\text{blocks, 2D AMR}} \propto N_{\text{eff}}^1 \text{ (perimeter)}, \qquad N_{\text{blocks, 3D AMR}} \propto N_{\text{eff}}^2 \text{ (surface area)}$$

![Active mesh, runtime, and storage scaling](figures/fig5_cost_and_io_scaling.png)

* **Measured exponents from Panel (a):**
  * **2D AMR (`l4–l7`):** $N_{\text{leaf}} \propto N_{\text{eff}}^{\mathbf{1.35}}$ (down from $N^2$). The `+0.35` excess over pure $N^1$ perimeter scaling comes from the finite width of the refined shock band and PARAMESH's 2:1 nested refinement buffer zones around the shock ring.
  * **3D AMR (`l4–l6`):** $N_{\text{leaf}} \propto N_{\text{eff}}^{\mathbf{1.86}}$ (down from $N^3$, closely tracking the theoretical $N^2$ surface-area law).
* **Coarse saturation kink at `3d_amr_l3`:** At `lmax = 3` ($32^3$ effective), the entire domain contains only $4^3 = 64$ blocks; the shock and its 2:1 buffer saturate all 64 blocks, making `3d_amr_l3` effectively uniform. True surface-area AMR savings activate from `lmax = 4` onward, enabling `3d_amr_l6` ($256^3$ effective) to run on `6,000` leaf blocks—**81.7% fewer** than the `32,768` blocks a uniform $256^3$ grid would demand.
* **Memory caveat (`MAXBLOCKS`):** Because PARAMESH statically allocates `MAXBLOCKS = 5000` blocks per MPI rank at startup, AMR's lower active block count reduces wall-clock runtime and HDF5 storage immediately, but does **not** proportionally reduce peak RAM unless `MAXBLOCKS` is tuned downward (see `results/performance-benchmarks.md`).
EOF
