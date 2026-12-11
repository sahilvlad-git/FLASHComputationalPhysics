# Runtime, Memory, and Storage Benchmarks

## Where the runs were executed

I first installed, compiled, and ran a test Sedov simulation on the institutional Linux workstation (`hpc-08`, documented in `config/environment.md` and `docs/02-installing-and-building-flash.md`). After that, I moved the workflow to my personal laptop running WSL2 Ubuntu (AMD Ryzen 7 8840HS, 24 GB RAM) and ran all 10 benchmark cases there with **FLASH 4.8** (`gfortran`/OpenMPI, 4 MPI ranks, `MAXBLOCKS = 5000` per rank).

To keep multi-gigabyte HDF5 files out of Git, `tools/run_case.sh` runs each case in a separate scratch folder (`~/FLASHphysics/runs/<run_id>/`) wrapped with `/usr/bin/time -v` to record wall time and peak memory (`peak_rss_mb`), while `analysis/verify_run.py` reads `sedov.log` and measures the plot and checkpoint file sizes.

---

## Cost and storage table (4 MPI ranks)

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

## Observations

### Runtime scaling
- **Small 2D startup floor:** `2d_amr_l4` (`1.70 s`) and `2d_amr_l5` (`1.75 s`) take almost the same wall time even though `l5` has `2.5x` as many leaf blocks and `1.43x` as many steps. Under ~2 seconds, most of the time is just MPI startup, PARAMESH setup, and opening HDF5 files.
- **3D cost jump:** Since 3D AMR leaf blocks grow roughly as $N_{\text{eff}}^{1.86}$ and the CFL timestep halves each time $\Delta x_{\min}$ halves ($\Delta t \propto N_{\text{eff}}^{-1}$), total work scales close to $N_{\text{eff}}^{2.86}$. Going from `3d_amr_l5` (`5.66 min`) to `3d_amr_l6` (`36.58 min`) takes `6.46x` longer ($2^{2.69}$, slightly below $2^{2.86}$ because zone-cycle throughput improves once each rank has more work).
- **2D vs. 3D at the same cell width ($\Delta x_{\min} = 1/256$):** `3d_amr_l6` (`2,194.6 s`) is **452x slower** than `2d_amr_l6` (`4.85 s`), coming from `15.5x` more leaf blocks (`6,000` vs. `388`), `8x` more cells per block ($8^3 = 512$ vs. $8^2 = 64$), `2.46x` more time steps (`726` vs. `295`), and `1.94x` lower zone-cycle throughput in 3D.

### Memory usage (`MAXBLOCKS`)
- Peak RAM barely changes with resolution: across a `17x` jump in leaf blocks in 2D (`64` to `1,084`), RSS stays between `264` and `272 MiB` (`+3.2%`). Across a `94x` jump in 3D (`64` to `6,000`), RSS only moves from `3,210` to `3,462 MiB` (`+7.9%`).
- This happens because PARAMESH allocates static block arrays up front based on the compile-time `MAXBLOCKS = 5000` per MPI rank. In 3D, each block stores $16^3$ cells including 4 guard cells per side across all hydro and scratch variables, which sets a ~`3.2 GiB` baseline for 4 ranks (`~800 MiB/rank`).
- Because of that static allocation, running more MPI ranks in 3D on a laptop requires recompiling with a smaller `MAXBLOCKS` per rank so the process does not run out of memory, even when the active mesh uses far fewer blocks.

### Zone-cycle throughput
- Throughput improves sharply once per-rank work is large enough to outweigh MPI halo exchanges and regridding: `0.29M` to `1.87M` zone-cycles/s in 2D (`6.5x` from `l4` to `l7`) and `0.21M` to `0.76M` zone-cycles/s in 3D (`3.7x` from `l3` to `l6`).
- At `2d_l6`, the uniform grid (`1.69M` zc/s) runs slightly faster per zone-cycle than AMR (`1.47M` zc/s) since it never regrids. At `3d_l5`, AMR (`0.71M` zc/s) edges out uniform (`0.66M` zc/s), likely because each rank holds a smaller active block set in cache/RAM (`408` vs. `1,024` leaf blocks/rank).

### HDF5 disk output
- Single checkpoint files are `6.5x`–`7.0x` larger than single plot files (`538.3 MiB` vs. `82.7 MiB` for `3d_amr_l6`; `14.49 MiB` vs. `2.07 MiB` for `2d_amr_l7`), because checkpoints store full `float64` restart state for all variables whereas plot files store `float32` subsets (`dens`, `pres`, `temp`, `vel*`).
- Even though `3d_amr_l6`'s final plot (`82.7 MiB`) and checkpoint (`538.3 MiB`) are `46%` larger than `3d_uni_l5`'s (`56.5` and `367.5 MiB`), its **total** disk output over the whole run is `16.2%` smaller (`1,443.9` vs. `1,723.5 MiB`). The uniform grid writes all `4,096` blocks at every dump from $t = 0$ ($11 \times 56.45 + 3 \times 367.52 = 1,723.5\text{ MiB}$), while `3d_amr_l6` starts small and grows with the shock, using only `57.2%` of what a constant-mesh run of its final size would write (`2,524.3 MiB`).
