# FLASH Physics Research Notebook

> An open laboratory notebook documenting my journey into computational physics—from learning Linux and high-performance computing to developing and analyzing numerical simulations.

---

## About

This repository chronologically records my exploration of computational physics with FLASH.

The objective is not simply to learn a simulation package, but to understand the complete computational research workflow:

- Scientific computing on Linux
- High-performance computing (HPC)
- Numerical methods
- Scientific software
- Data analysis
- Scientific visualisation
- Reproducible computational research

The project begins with the **FLASH** multiphysics simulation framework and will gradually expand into independent computational research in my physics interests.

---

## Current Objectives

- Learn the FLASH codebase
- Understand adaptive mesh refinement (AMR)
- Build a reproducible simulation workflow
- Develop scientific visualisation skills
- Explore numerical approaches for scientific computing

---

## Repository Structure

```
docs/               Research log and documentation
config/             Configuration files
analysis/           Python analysis, verification, and plotting scripts
results/            Verification reports, benchmark CSV, profiles, and figures
runs/               Simulation parameter configurations (flash.par)
tools/              Run automation and ParaView (.vti) export utilities
```

---

## Research Log

This repository is maintained as an open research notebook.

Each major milestone, including successful simulations, failed attempts, debugging sessions, visualisation workflows, and project ideas, is documented to preserve both results and the reasoning behind them.

---

## Results

- [Sedov-Taylor Blast Wave Results](results/sedov-blast-wave.md) — 2D/3D radial profiles, shock trajectories, and temperature/entropy checks
- [Spatial Convergence Study](results/convergence-study.md) — $L_1$ convergence rates, shock compression, isotropy, and energy conservation
- [AMR vs. Uniform Grid Comparison](results/mesh-refinement.md) — runtime/storage savings vs. accuracy and block-count scaling
- [Runtime, Memory & Storage Benchmarks](results/performance-benchmarks.md) — wall time, `MAXBLOCKS` memory usage, and HDF5 output sizes
- [Benchmark Dataset](results/sedov_benchmarks.csv) — numbers for all 10 completed runs (`results/profiles/*.npz`, `results/figures/*.png`)

---

## Current Progress

- [x] Linux environment setup
- [x] FLASH 4.8 installation
- [x] Compiler configuration
- [x] Successful compilation
- [x] Sedov benchmark simulation
- [x] Initial HDF5 data inspection
- [x] Initial AMR exploration
- [x] Robust visualisation workflow
- [x] 2D Sedov setup & compilation
- [x] 3D Sedov setup & compilation (-3d flag)
- [x] 2D & 3D Sedov convergence study (10 runs)
- [x] AMR vs. uniform grid & runtime benchmarks
- [x] Temperature & entropy profile analysis
- [x] Python verification, plotting, and `.vti` export scripts
- [ ] 3D volumetric simulation & ParaView rendering

---

## Long-Term Vision

This repository will evolve alongside my project work as I develop experience in computational physics and scientific computing.

It aims to document the complete learning process—including challenges, solutions, and insights gained along the way.

---

## Notes

This repository documents my process of learning computational physics with FLASH.
Some utility scripts were initially developed with AI assistance and have since been
adapted, tested, and integrated into my workflow. The emphasis of this repository is
on understanding, reproducibility, and scientific methodology rather than software
development alone.

---

## Disclaimer and License

It contains only original documentation, analysis scripts, configuration files, and notes developed as part of my learning and research.

- **Repository License:** The original analysis code, documentation, and utility scripts in this repository are available under the [MIT License](LICENSE).
- **FLASH Code:** This repository does **not** redistribute the FLASH source code. This product includes software developed by and/or derived from the Flash Center for Computational Science ([https://flash.rochester.edu](https://flash.rochester.edu)) to which the U.S. Government retains certain rights.

## Acknowledgments

The software used in this work was developed in part by the DOE NNSA- and DOE Office of Science-supported Flash Center for Computational Science at the University of Chicago and the University of Rochester.

### Primary Papers
Please consult the [Flash Center Bibliography](https://flash.rochester.edu/site/publications/flash_pubs.shtml) to identify and cite the specific FLASH papers relevant to your work.
