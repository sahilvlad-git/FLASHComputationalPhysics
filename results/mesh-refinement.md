# AMR vs. Uniform Grid Comparison

## Setup

PARAMESH puts fine cells around the expanding shock front while keeping the undisturbed outer region ($r > R_s$) and the flat-pressure interior coarse (down to `lrefine_min = 2`). To check how much runtime and storage AMR actually saves—and whether coarsening the interior hurts accuracy—I ran matched AMR and uniform pairs at the same finest cell size ($\Delta x_{\min}$) on 4 MPI ranks:

- **2D pair ($\Delta x_{\min} = 1/256$, $256^2$ effective):** `2d_amr_l6` (`lmin = 2, lmax = 6`) vs. `2d_uni_l6` (`lmin = lmax = 6`).
- **3D pair ($\Delta x_{\min} = 1/128$, $128^3$ effective):** `3d_amr_l5` (`lmin = 2, lmax = 5`) vs. `3d_uni_l5` (`lmin = lmax = 5`).

A 3D uniform run at `lmax = 6` would need $32^3 = 32,768$ leaf blocks, which goes past both the `4 x 5,000` `MAXBLOCKS` compile limit and available RAM on this machine, so `lmax = 5` (`4,096` leaf blocks) is the largest direct uniform 3D comparison here.

---

## AMR vs. uniform grid results

| Metric | `2d_amr_l6` | `2d_uni_l6` | 2D Difference | `3d_amr_l5` | `3d_uni_l5` | 3D Difference |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Wall time (4 MPI ranks) | `4.85 s` | `15.23 s` | **3.14x faster** | `339.66 s` | `1,288.12 s` | **3.79x faster** |
| Final leaf blocks | `388` | `1,024` | **-62.1%** | `1,632` | `4,096` | **-60.2%** |
| Time steps (`n_steps`) | `295` | `295` | Same | `353` | `353` | Same |
| Single plot file (`0010`) | `0.78 MiB` | `1.95 MiB` | **-60.2%** | `22.53 MiB` | `56.45 MiB` | **-60.1%** |
| Single checkpoint (`0002`) | `5.22 MiB` | `13.69 MiB` | **-61.8%** | `146.47 MiB` | `367.52 MiB` | **-60.1%** |
| Total HDF5 output | `16.23 MiB` | `62.55 MiB` | **-74.1%** | `428.08 MiB` | `1,723.50 MiB` | **-75.2%** |
| Shock radius $R_s$ | `0.226598` | `0.226598` | Same | `0.240126` | `0.240126` | Same |
| Peak $\rho_{\max}/\rho_0$ | `4.3996` | `4.3996` | Same | `3.4616` | `3.4616` | Same |
| Isotropy RMS | `0.16948` | `0.16948` | Same | `0.12434` | `0.12434` | Same |
| $L_1(\rho)$ error | `0.038592` | `0.038633` | `0.11%` diff | `0.041967` | `0.041932` | `0.08%` diff |
| $L_1(p)$ error | `0.054863` | `0.054863` | Same | `0.129253` | `0.129253` | Same |
| Core $T/T_0$ ($r = 0.05$) | `1.16e+07` | `1.16e+07` | Same | `3.07e+08` | `3.07e+08` | Same |
| Core entropy $K$ ($r = 0.05$) | `6.53e+02` | `6.53e+02` | Same | `4.30e+04` | `4.30e+04` | Same |

![Accuracy vs. runtime for AMR and uniform grids](figures/fig4_amr_vs_uniform.png)

The main takeaway from `fig4` is straightforward: AMR gives practically the same solution in roughly a third to a quarter of the wall time (`3.14x` faster in 2D, `3.79x` faster in 3D). Shock position, peak density, pressure error, angular isotropy, and core temperature/entropy all match to the digits printed, and the relative difference in $L_1(\rho)$ is only `0.11%` in 2D and `0.08%` in 3D.

One small detail worth noting is why total disk output drops by `~75%` when the final block count only drops by `~61%`: a uniform run writes all `1,024` (2D) or `4,096` (3D) blocks on every early dump starting from $t = 0$, whereas AMR starts small around $r_{\text{init}}$ and only adds blocks as the shock expands. Coarsening the flat-pressure core down to `lrefine_min = 2` also caused no drift in core $T/T_0$ or $K = p/\rho^\gamma$.

---

## How block count scales with resolution

On a uniform grid, leaf blocks grow with volume: $N_{\text{blocks}} \propto N_{\text{eff}}^2$ in 2D and $N_{\text{eff}}^3$ in 3D, where $N_{\text{eff}} = 1/\Delta x_{\min}$. Because AMR only needs to refine the thin shock shell (a ring in 2D, a spherical surface in 3D), the ideal scaling drops by one power of $N_{\text{eff}}$:

$$N_{\text{blocks, 2D AMR}} \propto N_{\text{eff}}^1 \text{ (perimeter)}, \qquad N_{\text{blocks, 3D AMR}} \propto N_{\text{eff}}^2 \text{ (surface area)}$$

![Active mesh, runtime, and storage scaling](figures/fig5_cost_and_io_scaling.png)

From Panel (a) of `fig5`:

- **2D AMR (`l4`–`l7`):** $N_{\text{leaf}} \propto N_{\text{eff}}^{1.35}$ (down from $N^2$). The extra `+0.35` above pure perimeter scaling comes from the finite thickness of the refined shock band and PARAMESH's 2:1 neighbor refinement buffers.
- **3D AMR (`l4`–`l6`):** $N_{\text{leaf}} \propto N_{\text{eff}}^{1.86}$ (down from $N^3$, close to the $N^2$ surface-area scaling).
- **Why `3d_amr_l3` sits off the 3D trend:** At `lmax = 3` ($32^3$ effective), the entire domain is only $4^3 = 64$ blocks, so the shock plus buffer fills all 64 blocks and makes `l3` effectively uniform. From `lmax = 4` onward AMR actually starts saving blocks; by `3d_amr_l6` ($256^3$ effective), it uses `6,000` leaf blocks instead of `32,768` (`81.7%` fewer).
- **RAM caveat:** Fewer active blocks speed up the solver and shrink HDF5 files, but they do not automatically cut peak RAM because PARAMESH statically allocates `MAXBLOCKS = 5000` blocks per MPI rank at compile time (covered in `results/performance-benchmarks.md`).
