# Computational Performance, Memory Footprint & HDF5 Storage Benchmarks

## 1. Execution Environment & Benchmarking Methodology

All 10 completed runs were executed locally on WSL2 Ubuntu (AMD Ryzen 7 8840HS, 24 GB system RAM) using **FLASH 4.8** compiled with `gfortran`/OpenMPI (`4` MPI ranks, `MAXBLOCKS = 5000` per rank). To keep multi-gigabyte HDF5 outputs out of version control, `tools/run_case.sh` runs each case inside an isolated scratch directory (`~/FLASHphysics/runs/<run_id>/`) wrapped in `/usr/bin/time -v` to record exact wall-clock runtime and peak resident set size (`peak_rss_mb`), while `analysis/verify_run.py` parses `sedov.log` and measures exact HDF5 plot and checkpoint sizes.

---

## 2. Full Computational Cost & Storage Table (4 MPI Ranks)

| Run ID | Mode | Eff. Grid | Wall Time (s) | Peak RSS (MiB) | Steps | Final Leaf / Total Blocks | Zone-Cycles / s | 1 Plot (MiB) | 1 Chk (MiB) | Total HDF5 I/O (MiB) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `2d_amr_l4` | AMR | $64^2$ | `1.70` | `264.0` | `110` | `64 / 85` | `2.86e+05` | `0.18` | `0.91` | `3.76` |
| `2d_amr_l5` | AMR | $128^2$ | `1.75` | `264.2` | `157` | `160 / 213` | `9.47e+05` | `0.35` | `2.19` | `7.35` |
| `2d_amr_l6` | AMR | $256^2$ | `4.85` | `269.6` | `295` | `388 / 517` | `1.47e+06` | `0.78` | `5.22` | `16.23` |
| `2d_amr_l7` | AMR | $512^2$ | `18.78` | `272.3` | `576` | `1,084 / 1,445` | `1.87e+06` | `2.07` | `14.49` | `38.44` |
| `2d_uni_l6` | Uniform | $256^2$ | `15.23` | `266.4` | `295` | `1,024 / 1,365` | `1.69e+06` | `1.95` | `13.69` | `62.55` |
| `3d_amr_l3` | AMR | $32^3$ | `14.54` | `3,210.2` | `80` | `64 / 73` | `2.06e+05` | `0.94` | `5.80` | `27.70` |
| `3d_amr_l4` | AMR | $64^3$ | `85.69` | `3,227.6` | `246` | `456 / 521` | `5.96e+05` | `6.34` | `40.96` | `128.85` |
| `3d_amr_l5` | AMR | $128^3$ | `339.66` | `3,289.6` | `353` | `1,632 / 1,865` | `7.13e+05` | `22.53` | `146.47` | `428.08` |
| `3d_amr_l6` | AMR | $256^3$ | `2,194.57` | `3,462.4` | `726` | `6,000 / 6,857` | `7.57e+05` | `82.66` | `538.33` | `1,443.90` |
| `3d_uni_l5` | Uniform | $128^3$ | `1,288.12` | `3,370.4` | `353` | `4,096 / 4,681` | `6.57e+05` | `56.45` | `367.52` | `1,723.50` |

![Computational cost, mesh growth, and HDF5 storage scaling](figures/fig5_cost_and_io_scaling.png)

---

## 3. Systems & Scaling Findings

### 3.1 Runtime Scaling & Startup Latency Floor
* **Fixed initialization overhead in small 2D runs:** Runtime stays virtually flat between `2d_amr_l4` (`1.70 s`) and `2d_amr_l5` (`1.75 s`) despite a `2.5×` jump in leaf blocks and `1.43×` more time steps. At sub-2-second runtimes, execution is bounded by a fixed ~`1.5 s` MPI launch, PARAMESH setup, and HDF5 file-creation floor rather than hydro compute.
* **3D cost explosion ($\mathcal{O}(N_{\text{eff}}^3)$ AMR time-to-solution):** Combining surface-area block growth ($\propto N_{\text{eff}}^{1.86}$) with CFL time-step halving ($\Delta t \propto \Delta x_{\min} \propto N_{\text{eff}}^{-1}$) predicts runtime scaling near $N_{\text{eff}}^{2.86}$. Stepping from `3d_amr_l5` (`5.66 min`) to `3d_amr_l6` (`36.58 min`) increases wall time by `6.46×` ($2^{2.69}$, slightly below $2^{2.86}$ as zone-cycle throughput improves with larger per-rank work).
* **2D vs. 3D at matched resolution ($\Delta x_{\min} = 1/256$):** `3d_amr_l6` (`2,194.6 s`) is **452× slower** than `2d_amr_l6` (`4.85 s`), reflecting `15.5×` more leaf blocks (`6,000` vs. `388`), `8×` more cells per block ($8^3 = 512$ vs. $8^2 = 64$), `2.46×` more time steps (`726` vs. `295`), and `1.94×` lower zone-cycle throughput in 3D.

### 3.2 Memory Footprint & Static `MAXBLOCKS` Allocation
* **Why Peak RSS barely grows with resolution:** Across a `17×` jump in active blocks in 2D (`64 → 1,084`), peak RSS stays within `264–272 MiB` (`+3.2%`). Across a `94×` jump in 3D (`64 → 6,000`), peak RSS stays within `3,210–3,462 MiB` (`+7.9%`).
* **Architectural cause:** FLASH's PARAMESH grid pre-allocates static block arrays sized by compile-time `MAXBLOCKS = 5000` per MPI rank. In 3D, each block stores $16^3$ cells including 4 guard cells per side across all hydro and scratch variables, producing a ~`3.2 GiB` baseline footprint for 4 ranks (`~800 MiB/rank`).
* **Operational lesson:** When scaling to `8` MPI ranks in 3D on a 24 GB WSL2 host, `MAXBLOCKS` must be recompiled lower (e.g., `2500` per rank, giving `20,000` total capacity) to avoid host OOM kills—even if the active mesh uses only `1,632` leaf blocks.

### 3.3 Zone-Cycle Throughput Saturation
* Throughput rises sharply once per-rank work amortizes MPI halo exchanges and AMR tree maintenance: `0.29M → 1.87M` zone-cycles/s in 2D (`6.5×` gain from `l4` to `l7`) and `0.21M → 0.76M` zone-cycles/s in 3D (`3.7×` gain from `l3` to `l6`).
* In 2D (`l6`), uniform-grid throughput (`1.69M` zc/s) exceeds AMR (`1.47M` zc/s) due to zero regridding overhead; in 3D (`l5`), AMR (`0.71M` zc/s) slightly outperforms uniform (`0.66M` zc/s), consistent with smaller active cache/memory working sets per rank (`408` vs. `1,024` leaf blocks/rank).

### 3.4 Storage Footprint: Plot vs. Checkpoint & Time-Dependent AMR I/O
* **Checkpoint-to-plot ratio:** Single checkpoints are `6.5×–7.0×` larger than single plot files (`538.3 MiB` vs. `82.7 MiB` in `3d_amr_l6`; `14.49 MiB` vs. `2.07 MiB` in `2d_amr_l7`) because checkpoints write full double-precision (`float64`) restart state across all grid variables, whereas plot files store `float32` subsets (`dens`, `pres`, `temp`, `vel*`).
* **Why `3d_amr_l6` uses less total disk I/O than `3d_uni_l5`:** Although `3d_amr_l6`'s *final* plot (`82.7 MiB`) and checkpoint (`538.3 MiB`) are **46% larger** than `3d_uni_l5`'s (`56.5` and `367.5 MiB`), its *cumulative* HDF5 I/O is **16.2% smaller** (`1,443.9` vs. `1,723.5 MiB`). A uniform grid writes all `4,096` blocks on every dump from $t = 0$ ($11 \times 56.45 + 3 \times 367.52 = 1,723.5\text{ MiB}$), whereas `3d_amr_l6` grows its mesh dynamically over time and consumes only **57.2%** of its constant-mesh I/O budget (`2,524.3 MiB`).

---

## 4. Planned Extension: Optional MPI Strong Scaling

Three optional strong-scaling rows (`3d_amr_l5_np1`, `3d_amr_l5_np2`, `3d_amr_l5_np8`) are pre-registered in `results/sedov_benchmarks.csv` alongside the completed 4-rank reference (`3d_amr_l5`, `339.66 s`). Executing them (with `MAXBLOCKS = 2500` for `np = 8`) will directly quantify parallel speedup $S(P) = T(1)/T(P)$ and PARAMESH communication efficiency $E(P) = S(P)/P$ on the 8-core Ryzen 7 8840HS host.
