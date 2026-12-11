# Software Environment

This document records the environments used during this project. I did the initial FLASH 4.8 installation, build troubleshooting, and first Sedov test run on an institutional Ubuntu workstation (`hpc-08`), then moved the workflow to my personal laptop (Ubuntu on WSL2) for the 10-run 2D/3D Sedov benchmark sweep and Python analysis.

---

## 1. Initial Build & Test Workstation (`hpc-08`)

Used for initial setup, compiler troubleshooting (`docs/02-installing-and-building-flash.md`), and early test runs.

| Component | Version / Details |
| :--- | :--- |
| Hardware | Intel Core i7-13700 (16 cores / 24 threads), ~30 GiB RAM (`x86_64`) |
| Operating System | Ubuntu 25.xx (64-bit) |
| GCC / GNU Fortran | `15.2.0` (`-fallow-argument-mismatch` required for FLASH 4.8) |
| OpenMPI | `5.0.8` |
| Parallel HDF5 | `1.14.5` (Ubuntu packages, enabled with `+parallelIO`) |
| FLASH | `4.8` |
| Visualization | VisIt `3.5.0` (tested initially), ParaView |

> **Note:** Ubuntu 25 caused library compatibility issues with precompiled Ubuntu 24 VisIt binaries, which is why the later visualization workflow moved to `yt` + `.vti` export for ParaView.

---

## 2. Benchmark & Analysis Laptop (WSL2)

Used for all 10 completed Sedov runs in `results/sedov_benchmarks.csv` (4 MPI ranks, `MAXBLOCKS = 5000` per rank) and for running `analysis/verify_run.py` and `analysis/plot_results.py`.

| Component | Version / Details |
| :--- | :--- |
| Hardware | AMD Ryzen 7 8840HS, 24 GB RAM (`x86_64`) |
| Operating System | Ubuntu 26.04 LTS on WSL2 (`6.18.33.2-microsoft-standard-WSL2`) |
| GCC / GNU Fortran | `15.2.0` (`-fallow-argument-mismatch` in `Makefile.h`) |
| MPI | OpenMPI (Ubuntu repository package, `mpirun -np 4`) |
| Parallel HDF5 | `1.14.6` (`+parallelIO`) |
| FLASH | `4.8` (compiled separately for 2D and 3D with `-3d`) |

### Python Analysis Environment (`flash_env`)

All post-processing, verification, and plotting scripts run inside a dedicated virtual environment (`~/FLASHphysics/flash_env`):

| Package | Version | Role |
| :--- | :--- | :--- |
| Python | `3.14.4` | Runtime for `analysis/` and `tools/` scripts |
| `yt` | `4.4.2` | Native reading of FLASH AMR HDF5 plot files |
| `numpy` | `2.5.2` | Array math, radial binning, `.npz` profile storage |
| `scipy` | `1.18.1` | Exact Sedov ODE integration (`sedov_exact.py`) and log-log fits |
| `matplotlib` | `3.11.1` | Generating the 6 figures in `results/figures/` |
