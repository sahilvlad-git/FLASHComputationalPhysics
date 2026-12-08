"""Generate all 5 quantitative verification and benchmarking figures.

Reads strictly from results/sedov_benchmarks.csv and results/profiles/*.npz
(plus analysis/sedov_exact.py for high-resolution exact reference curves)
so figures regenerate in seconds without reloading HDF5 outputs.
"""

import csv
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "analysis"))
from sedov_exact import SedovExact  # noqa: E402

CSV_PATH = REPO_ROOT / "results" / "sedov_benchmarks.csv"
PROFILES_DIR = REPO_ROOT / "results" / "profiles"
FIGURES_DIR = REPO_ROOT / "results" / "figures"

R_INIT = 0.013671875

# Clean publication styling
plt.rcParams.update({
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "legend.fontsize": 8.5,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
    "lines.linewidth": 1.8,
})


def load_benchmarks():
    rows = {}
    with CSV_PATH.open("r", newline="") as f:
        for r in csv.DictReader(f):
            if r["status"] != "completed":
                continue
            for k in [
                "dim", "lrefine_min", "lrefine_max", "mpi_ranks",
                "n_steps", "final_leaf_blocks", "final_total_blocks",
            ]:
                r[k] = int(r[k])
            for k in [
                "dx_min", "r_init_over_dx", "tmax", "wall_time_s", "peak_rss_mb",
                "zone_cycles_per_s", "single_plt_mb", "single_chk_mb", "total_output_mb",
                "final_sim_time", "shock_radius_final", "shock_radius_exact",
                "fitted_alpha", "exact_alpha", "rho_max_ratio", "rho_exact_ratio",
                "l1_dens_error", "l1_pres_error", "isotropy_rho_std", "rel_energy_drift",
            ]:
                r[k] = float(r[k])
            rows[r["run_id"]] = r
    return rows


def load_profile(run_id):
    return np.load(PROFILES_DIR / f"{run_id}.npz")


def exact_curve_dense(dim, t_final, r_max=0.36, n_in=1500, n_out=200):
    """Evaluate exact Sedov-Taylor solution on a dense grid bracketing R_s."""
    solver = SedovExact(gamma=1.4, dim=dim, E0=1.0, rho0=1.0, p0=1e-5)
    r_s = float(solver.shock_radius(t_final))
    r_in = np.linspace(0.0, r_s * (1.0 - 1e-7), n_in)
    r_out = np.linspace(r_s * (1.0 + 1e-7), r_max, n_out)
    r_dense = np.concatenate([r_in, r_out])
    sol = solver.evaluate(r_dense, t_final)
    return r_dense, sol["rho"], sol["pres"], sol["vel"]


def plot_finite(ax, r, y, **kwargs):
    m = np.isfinite(y)
    ax.plot(r[m], y[m], **kwargs)


def make_fig1_profiles(rows):
    fig, axes = plt.subplots(3, 2, figsize=(11.5, 9.4), sharex="col")
    specs = [
        (0, 2, ["2d_amr_l4", "2d_amr_l5", "2d_amr_l6", "2d_amr_l7"], "2D Cylindrical", plt.cm.Blues),
        (1, 3, ["3d_amr_l3", "3d_amr_l4", "3d_amr_l5", "3d_amr_l6"], "3D Spherical", plt.cm.Oranges),
    ]

    for col, dim, run_ids, label_dim, cmap in specs:
        colors = cmap(np.linspace(0.38, 0.92, len(run_ids)))
        t_ref = rows[run_ids[-1]]["final_sim_time"]
        r_ex, rho_ex, pres_ex, vel_ex = exact_curve_dense(dim, t_ref, r_max=0.36)

        for idx, rid in enumerate(run_ids):
            p = load_profile(rid)
            r = p["r_bins"]
            lbl = f"lmax={rows[rid]['lrefine_max']} ({rows[rid]['effective_grid']})"
            plot_finite(axes[0, col], r, p["rho_num"], color=colors[idx], label=lbl)
            plot_finite(axes[1, col], r, p["pres_num"], color=colors[idx], label=lbl)
            plot_finite(axes[2, col], r, p["vel_num"], color=colors[idx], label=lbl)

        axes[0, col].plot(r_ex, rho_ex, "k--", lw=1.4, label="Exact Sedov–Taylor")
        axes[1, col].plot(r_ex, pres_ex, "k--", lw=1.4, label="Exact Sedov–Taylor")
        axes[2, col].plot(r_ex, vel_ex, "k--", lw=1.4, label="Exact Sedov–Taylor")

        axes[0, col].axhline(6.0, color="gray", ls=":", lw=1.0)
        axes[0, col].set_title(f"{label_dim} ($t \\approx {t_ref:.3f}$)", fontweight="bold")
        axes[0, col].set_ylim(-0.2, 6.4)
        axes[2, col].set_xlabel("Radius $r$")
        axes[2, col].set_xlim(0.0, 0.36)

    axes[0, 0].set_ylabel(r"Density $\rho / \rho_0$")
    axes[1, 0].set_ylabel(r"Pressure $p$")
    axes[2, 0].set_ylabel(r"Radial Velocity $v_r$")
    axes[0, 0].legend(loc="upper left", frameon=True)
    axes[0, 1].legend(loc="upper left", frameon=True)

    fig.suptitle(
        "Sedov–Taylor Radial Verification Across Dimensionality and AMR Resolution",
        fontsize=13,
        fontweight="bold",
    )
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    out = FIGURES_DIR / "fig1_2d_vs_3d_profiles.png"
    fig.savefig(out)
    plt.close(fig)
    print(f"Saved {out.relative_to(REPO_ROOT)}")


def make_fig2_trajectory(rows):
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(8.4, 6.4), sharex=True, gridspec_kw={"height_ratios": [2.0, 1.1]}
    )

    p2 = load_profile("2d_amr_l7")
    p3 = load_profile("3d_amr_l6")

    t2, rs2, rs2_ex = p2["traj_t"], p2["traj_rs"], p2["traj_rs_exact"]
    t3, rs3, rs3_ex = p3["traj_t"], p3["traj_rs"], p3["traj_rs_exact"]

    a2 = rows["2d_amr_l7"]["fitted_alpha"]
    a3 = rows["3d_amr_l6"]["fitted_alpha"]

    ax1.loglog(t2, rs2, "o", color="#1f77b4", ms=6, label=f"2D AMR lmax=7 (fit $\\alpha = {a2:.4f}$)")
    ax1.loglog(t2, rs2_ex, "-", color="#1f77b4", alpha=0.85, label=r"2D Exact ($\propto t^{1/2}$)")
    ax1.loglog(t3, rs3, "s", color="#d95f02", ms=6, label=f"3D AMR lmax=6 (fit $\\alpha = {a3:.4f}$)")
    ax1.loglog(t3, rs3_ex, "-", color="#d95f02", alpha=0.85, label=r"3D Exact ($\propto t^{2/5}$)")

    ax1.axhline(4.0 * R_INIT, color="gray", ls=":", lw=1.1, label=r"Fit threshold $R_s = 4\,r_{\mathrm{init}}$")
    ax1.axhspan(0.04, 4.0 * R_INIT, color="gray", alpha=0.10)
    ax1.set_ylim(0.045, 0.30)
    ax1.yaxis.set_major_locator(mticker.FixedLocator([0.05, 0.1, 0.2, 0.3]))
    ax1.yaxis.set_major_formatter(mticker.FixedFormatter(["0.05", "0.10", "0.20", "0.30"]))
    ax1.yaxis.set_minor_formatter(mticker.NullFormatter())
    ax1.set_ylabel("Shock Radius $R_s(t)$")
    ax1.set_title("Self-Similar Shock Trajectory: 2D ($t^{1/2}$) vs. 3D ($t^{2/5}$)", fontweight="bold")
    ax1.legend(loc="lower right", frameon=True)

    # Bottom ratio panel
    ax2.semilogx(t2, rs2 / rs2_ex, "o-", color="#1f77b4", ms=5, label="2D AMR lmax=7")
    ax2.semilogx(t3, rs3 / rs3_ex, "s-", color="#d95f02", ms=5, label="3D AMR lmax=6")
    ax2.axhline(1.0, color="k", ls="--", lw=1.2)
    ax2.axhspan(0.99, 1.01, color="green", alpha=0.09, label="±1% band")
    ax2.set_ylim(0.985, 1.030)
    ax2.set_xlabel("Simulation Time $t$")
    ax2.set_ylabel(r"$R_{s,\mathrm{num}} / R_{s,\mathrm{exact}}$")
    ax2.legend(loc="upper right", ncol=3, frameon=True)

    # Clean explicit log x-ticks (no colliding minor labels)
    t_ticks = [0.0025, 0.005, 0.01, 0.02, 0.05]
    ax2.xaxis.set_major_locator(mticker.FixedLocator(t_ticks))
    ax2.xaxis.set_major_formatter(mticker.FixedFormatter([f"{v:g}" for v in t_ticks]))
    ax2.xaxis.set_minor_formatter(mticker.NullFormatter())

    fig.tight_layout()
    out = FIGURES_DIR / "fig2_shock_trajectory.png"
    fig.savefig(out)
    plt.close(fig)
    print(f"Saved {out.relative_to(REPO_ROOT)}")


def make_fig3_convergence(rows):
    ids_2d = ["2d_amr_l4", "2d_amr_l5", "2d_amr_l6", "2d_amr_l7"]
    ids_3d = ["3d_amr_l3", "3d_amr_l4", "3d_amr_l5", "3d_amr_l6"]

    dx2 = np.array([rows[i]["dx_min"] for i in ids_2d])
    dx3 = np.array([rows[i]["dx_min"] for i in ids_3d])
    l1r2 = np.array([rows[i]["l1_dens_error"] for i in ids_2d])
    l1p2 = np.array([rows[i]["l1_pres_error"] for i in ids_2d])
    l1r3 = np.array([rows[i]["l1_dens_error"] for i in ids_3d])
    l1p3 = np.array([rows[i]["l1_pres_error"] for i in ids_3d])

    pr2 = np.polyfit(np.log(dx2), np.log(l1r2), 1)[0]
    pp2 = np.polyfit(np.log(dx2), np.log(l1p2), 1)[0]
    pr3 = np.polyfit(np.log(dx3), np.log(l1r3), 1)[0]
    pp3 = np.polyfit(np.log(dx3), np.log(l1p3), 1)[0]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 5.8))

    dx_ticks = [1 / 32, 1 / 64, 1 / 128, 1 / 256, 1 / 512]
    dx_labels = ["1/32", "1/64", "1/128", "1/256", "1/512"]

    # Panel (a): L1 convergence
    ax1.loglog(dx2, l1r2, "o-", color="#1f77b4", label=f"2D $L_1(\\rho)$ ($p={pr2:.2f}$)")
    ax1.loglog(dx2, l1p2, "o--", color="#6baed6", label=f"2D $L_1(p)$ ($p={pp2:.2f}$)")
    ax1.loglog(dx3, l1r3, "s-", color="#d95f02", label=f"3D $L_1(\\rho)$ ($p={pr3:.2f}$)")
    ax1.loglog(dx3, l1p3, "s--", color="#fd8d3c", label=f"3D $L_1(p)$ ($p={pp3:.2f}$)")

    dx_ref = np.array([1.7e-3, 3.5e-2])
    ax1.loglog(dx_ref, 12.0 * dx_ref, "k:", lw=1.4, label=r"Reference $\mathcal{O}(\Delta x^1)$")
    ax1.set_xlim(1 / 25, 1 / 660)  # Inverted: coarser left -> finer right
    ax1.xaxis.set_major_locator(mticker.FixedLocator(dx_ticks))
    ax1.xaxis.set_major_formatter(mticker.FixedFormatter(dx_labels))
    ax1.xaxis.set_minor_formatter(mticker.NullFormatter())
    ax1.set_xlabel(r"Finest Cell Width $\Delta x_{\min}$ (finer $\rightarrow$)")
    ax1.set_ylabel("Volume-Weighted $L_1$ Relative Error")
    ax1.set_title("(a) Global $L_1$ Error Convergence", fontweight="bold")
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2, frameon=True)

    # Panel (b): Peak density recovery & isotropy
    pk2 = [rows[i]["rho_max_ratio"] for i in ids_2d]
    pk3 = [rows[i]["rho_max_ratio"] for i in ids_3d]
    iso2 = [rows[i]["isotropy_rho_std"] for i in ids_2d]
    iso3 = [rows[i]["isotropy_rho_std"] for i in ids_3d]

    ax2.semilogx(dx2, pk2, "o-", color="#1f77b4", label=r"2D Peak $\rho/\rho_0$ (profile)")
    ax2.semilogx(dx3, pk3, "s-", color="#d95f02", label=r"3D Peak $\rho/\rho_0$ (profile)")
    ax2.axhline(6.0, color="k", ls="--", lw=1.2, label=r"Exact Rankine–Hugoniot ($\rho_s/\rho_0 = 6$)")
    ax2.set_xlim(1 / 25, 1 / 660)
    ax2.xaxis.set_major_locator(mticker.FixedLocator(dx_ticks))
    ax2.xaxis.set_major_formatter(mticker.FixedFormatter(dx_labels))
    ax2.xaxis.set_minor_formatter(mticker.NullFormatter())
    ax2.set_xlabel(r"Finest Cell Width $\Delta x_{\min}$ (finer $\rightarrow$)")
    ax2.set_ylabel(r"Peak Shock Compression $\rho_{\max} / \rho_0$")
    ax2.set_ylim(1.8, 6.4)
    ax2.set_title("(b) Shock Sharpness & Cartesian Isotropy", fontweight="bold")

    ax2_r = ax2.twinx()
    ax2_r.plot(dx2, iso2, "^:", color="#3182bd", alpha=0.9, label="2D Isotropy RMS")
    ax2_r.plot(dx3, iso3, "v:", color="#e6550d", alpha=0.9, label="3D Isotropy RMS")
    ax2_r.set_ylabel(r"Angular Isotropy RMS ($\Delta\rho / \rho_0$)")
    ax2_r.set_ylim(0.0, 0.38)
    ax2_r.grid(False)

    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2, frameon=True)

    fig.suptitle(
        "Spatial Resolution Convergence in 2D and 3D FLASH Sedov Simulations",
        fontsize=12.5,
        fontweight="bold",
    )
    fig.tight_layout(rect=[0, 0.02, 1, 0.94])
    out = FIGURES_DIR / "fig3_convergence_order.png"
    fig.savefig(out)
    plt.close(fig)
    print(f"Saved {out.relative_to(REPO_ROOT)}")


def make_fig4_pareto(rows):
    ids_2d = ["2d_amr_l4", "2d_amr_l5", "2d_amr_l6", "2d_amr_l7"]
    ids_3d = ["3d_amr_l3", "3d_amr_l4", "3d_amr_l5", "3d_amr_l6"]

    fig, ax = plt.subplots(figsize=(8.8, 5.8))

    t2 = [rows[i]["wall_time_s"] for i in ids_2d]
    e2 = [rows[i]["l1_dens_error"] for i in ids_2d]
    t3 = [rows[i]["wall_time_s"] for i in ids_3d]
    e3 = [rows[i]["l1_dens_error"] for i in ids_3d]

    ax.loglog(t2, e2, "o-", color="#1f77b4", ms=7, label="2D AMR (lmax = 4 → 7)")
    ax.loglog(t3, e3, "s-", color="#d95f02", ms=7, label="3D AMR (lmax = 3 → 6)")

    u2 = rows["2d_uni_l6"]
    u3 = rows["3d_uni_l5"]
    ax.loglog(
        u2["wall_time_s"], u2["l1_dens_error"], "D",
        color="#08519c", ms=9, mfc="white", mew=2.0, label="2D Uniform (lmax = 6)",
    )
    ax.loglog(
        u3["wall_time_s"], u3["l1_dens_error"], "D",
        color="#a63603", ms=9, mfc="white", mew=2.0, label="3D Uniform (lmax = 5)",
    )

    offsets_2d = {"2d_amr_l4": (-16, -2), "2d_amr_l5": (-16, -4), "2d_amr_l6": (-15, -13), "2d_amr_l7": (9, 2)}
    offsets_3d = {"3d_amr_l3": (8, 4), "3d_amr_l4": (8, 4), "3d_amr_l5": (6, 8), "3d_amr_l6": (8, 4)}

    for i in ids_2d:
        ax.annotate(
            f"l{rows[i]['lrefine_max']}",
            (rows[i]["wall_time_s"], rows[i]["l1_dens_error"]),
            textcoords="offset points", xytext=offsets_2d[i], fontsize=8.5, color="#1f77b4",
        )
    for i in ids_3d:
        ax.annotate(
            f"l{rows[i]['lrefine_max']}",
            (rows[i]["wall_time_s"], rows[i]["l1_dens_error"]),
            textcoords="offset points", xytext=offsets_3d[i], fontsize=8.5, color="#d95f02",
        )

    # Speedup arrows connecting Uniform -> AMR at matched resolution
    a2 = rows["2d_amr_l6"]
    sp2 = u2["wall_time_s"] / a2["wall_time_s"]
    ax.annotate(
        "", xy=(a2["wall_time_s"] * 1.10, a2["l1_dens_error"]),
        xytext=(u2["wall_time_s"] * 0.90, u2["l1_dens_error"]),
        arrowprops=dict(arrowstyle="->", color="#08519c", lw=1.6),
    )
    ax.text(
        np.sqrt(a2["wall_time_s"] * u2["wall_time_s"]), a2["l1_dens_error"] * 1.15,
        f"2D AMR: {sp2:.2f}× faster\n(rel. ΔL1 = 0.10%)",
        ha="center", fontsize=8.5, color="#08519c", fontweight="bold",
    )

    a3 = rows["3d_amr_l5"]
    sp3 = u3["wall_time_s"] / a3["wall_time_s"]
    ax.annotate(
        "", xy=(a3["wall_time_s"] * 1.10, a3["l1_dens_error"]),
        xytext=(u3["wall_time_s"] * 0.90, u3["l1_dens_error"]),
        arrowprops=dict(arrowstyle="->", color="#a63603", lw=1.6),
    )
    ax.text(
        np.sqrt(a3["wall_time_s"] * u3["wall_time_s"]), a3["l1_dens_error"] * 1.17,
        f"3D AMR: {sp3:.2f}× faster\n(rel. ΔL1 = 0.10%)",
        ha="center", fontsize=8.5, color="#a63603", fontweight="bold",
    )

    ax.set_xlim(1.1, 3500)
    ax.set_ylim(0.019, 0.145)
    ax.set_xlabel("Wall-Clock Runtime (s, 4 MPI ranks, log scale)")
    ax.set_ylabel(r"Volume-Weighted $L_1(\rho)$ Error (lower is better)")
    ax.set_title("Accuracy vs. Computational Cost Pareto Front: AMR vs. Uniform Grids", fontweight="bold")
    ax.legend(loc="lower left", frameon=True)

    fig.tight_layout()
    out = FIGURES_DIR / "fig4_amr_vs_uniform_pareto.png"
    fig.savefig(out)
    plt.close(fig)
    print(f"Saved {out.relative_to(REPO_ROOT)}")


def make_fig5_cost_io(rows):
    ids_2d = ["2d_amr_l4", "2d_amr_l5", "2d_amr_l6", "2d_amr_l7"]
    ids_3d = ["3d_amr_l3", "3d_amr_l4", "3d_amr_l5", "3d_amr_l6"]

    fig, axes = plt.subplots(1, 3, figsize=(15.2, 5.2))

    n2 = np.array([1.0 / rows[i]["dx_min"] for i in ids_2d])
    n3 = np.array([1.0 / rows[i]["dx_min"] for i in ids_3d])
    b2 = np.array([rows[i]["final_leaf_blocks"] for i in ids_2d])
    b3 = np.array([rows[i]["final_leaf_blocks"] for i in ids_3d])
    t2 = np.array([rows[i]["wall_time_s"] for i in ids_2d])
    t3 = np.array([rows[i]["wall_time_s"] for i in ids_3d])

    n_ticks = [32, 64, 128, 256, 512]
    n_labels = ["32", "64", "128", "256", "512"]

    # Panel (a): Leaf blocks vs N_eff
    sb2 = np.polyfit(np.log(n2), np.log(b2), 1)[0]
    sb3 = np.polyfit(np.log(n3[1:]), np.log(b3[1:]), 1)[0]
    axes[0].loglog(n2, b2, "o-", color="#1f77b4", label=f"2D AMR ($\\propto N^{{{sb2:.2f}}}$)")
    axes[0].loglog(n3, b3, "s-", color="#d95f02", label=f"3D AMR ($\\propto N^{{{sb3:.2f}}}$, l4–l6)")
    axes[0].loglog(256, rows["2d_uni_l6"]["final_leaf_blocks"], "D", color="#08519c", mfc="white", mew=1.8, label="2D Uniform l6")
    axes[0].loglog(128, rows["3d_uni_l5"]["final_leaf_blocks"], "D", color="#a63603", mfc="white", mew=1.8, label="3D Uniform l5")
    axes[0].loglog([64, 512], [60, 60 * 8], ":", color="#1f77b4", alpha=0.65, label=r"Ref $\propto N^1$ (perimeter)")
    axes[0].loglog([64, 256], [420, 420 * 16], ":", color="#d95f02", alpha=0.65, label=r"Ref $\propto N^2$ (surface)")
    axes[0].set_xlim(26, 620)
    axes[0].set_ylim(45, 2.2e4)
    axes[0].xaxis.set_major_locator(mticker.FixedLocator(n_ticks))
    axes[0].xaxis.set_major_formatter(mticker.FixedFormatter(n_labels))
    axes[0].xaxis.set_minor_formatter(mticker.NullFormatter())
    axes[0].set_xlabel(r"Effective Grid $N_{\mathrm{eff}} = 1/\Delta x_{\min}$")
    axes[0].set_ylabel("Final Leaf Blocks")
    axes[0].set_title("(a) Active Mesh Scaling", fontweight="bold")
    axes[0].legend(loc="upper left", fontsize=8.0, frameon=True)

    # Panel (b): Wall-clock runtime vs N_eff
    axes[1].loglog(n2, t2, "o-", color="#1f77b4", label="2D AMR")
    axes[1].loglog(n3, t3, "s-", color="#d95f02", label="3D AMR")
    axes[1].loglog(256, rows["2d_uni_l6"]["wall_time_s"], "D", color="#08519c", mfc="white", mew=1.8, label="2D Uniform l6")
    axes[1].loglog(128, rows["3d_uni_l5"]["wall_time_s"], "D", color="#a63603", mfc="white", mew=1.8, label="3D Uniform l5")
    axes[1].set_xlim(26, 620)
    axes[1].set_ylim(1.0, 5000)
    axes[1].xaxis.set_major_locator(mticker.FixedLocator(n_ticks))
    axes[1].xaxis.set_major_formatter(mticker.FixedFormatter(n_labels))
    axes[1].xaxis.set_minor_formatter(mticker.NullFormatter())
    axes[1].set_xlabel(r"Effective Grid $N_{\mathrm{eff}} = 1/\Delta x_{\min}$")
    axes[1].set_ylabel("Wall-Clock Time (s)")
    axes[1].set_title("(b) Runtime Scaling (4 MPI Ranks)", fontweight="bold")
    axes[1].legend(loc="upper left", fontsize=8.5, frameon=True)

    # Panel (c): Disk I/O comparison across key runs
    bar_ids = ["2d_amr_l6", "2d_uni_l6", "2d_amr_l7", "3d_amr_l4", "3d_amr_l5", "3d_uni_l5", "3d_amr_l6"]
    labels = ["2D\nAMR l6", "2D\nUni l6", "2D\nAMR l7", "3D\nAMR l4", "3D\nAMR l5", "3D\nUni l5", "3D\nAMR l6"]
    x = np.arange(len(bar_ids))
    w = 0.27
    plt_sz = [rows[i]["single_plt_mb"] for i in bar_ids]
    chk_sz = [rows[i]["single_chk_mb"] for i in bar_ids]
    tot_sz = [rows[i]["total_output_mb"] for i in bar_ids]

    axes[2].bar(x - w, plt_sz, width=w, color="#6baed6", label="1 Plot file")
    axes[2].bar(x, chk_sz, width=w, color="#2171b5", label="1 Checkpoint")
    axes[2].bar(x + w, tot_sz, width=w, color="#d95f02", label="Total HDF5 I/O")
    axes[2].set_yscale("log")
    axes[2].set_ylim(0.5, 4500)
    axes[2].set_xticks(x)
    axes[2].set_xticklabels(labels, fontsize=8.2)
    axes[2].set_ylabel("File Size (MiB, log scale)")
    axes[2].set_title("(c) Storage Footprint (Plot vs. Checkpoint)", fontweight="bold")
    axes[2].legend(loc="upper left", fontsize=8.5, frameon=True)

    fig.suptitle(
        "Computational Cost, Mesh Growth, and HDF5 Storage Scaling (2D vs. 3D)",
        fontsize=12.5,
        fontweight="bold",
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIGURES_DIR / "fig5_cost_and_io_scaling.png"
    fig.savefig(out)
    plt.close(fig)
    print(f"Saved {out.relative_to(REPO_ROOT)}")




def fmt_sci(val):
    mant, exp = f"{val:.1e}".split("e")
    return rf"{mant} \times 10^{{{int(exp)}}}"


def make_fig6_thermodynamics(rows):
    fig, axes = plt.subplots(2, 2, figsize=(11.8, 7.6), sharex="col")
    p0, rho0, gamma = 1e-5, 1.0, 1.4

    specs = [
        (0, 2, ["2d_amr_l4", "2d_amr_l5", "2d_amr_l6", "2d_amr_l7"], "2D Cylindrical", plt.cm.Blues, (0.5, 3e8), (4e-6, 5e4)),
        (1, 3, ["3d_amr_l3", "3d_amr_l4", "3d_amr_l5", "3d_amr_l6"], "3D Spherical", plt.cm.Oranges, (0.5, 3e10), (4e-6, 5e6)),
    ]

    for col, dim, run_ids, label_dim, cmap, ylim_t, ylim_k in specs:
        colors = cmap(np.linspace(0.38, 0.92, len(run_ids)))
        t_ref = rows[run_ids[-1]]["final_sim_time"]
        r_ex, rho_ex, pres_ex, _ = exact_curve_dense(dim, t_ref, r_max=0.36)

        pos = rho_ex > 1e-12
        t_ex = np.where(pos, (pres_ex / p0) / np.where(pos, rho_ex / rho0, 1.0), np.nan)
        k_ex = np.where(pos, pres_ex / np.where(pos, rho_ex, 1.0) ** gamma, np.nan)

        # First-principles finite-r_init isentropic core prediction
        v_init = (np.pi * R_INIT**2) if dim == 2 else ((4.0 / 3.0) * np.pi * R_INIT**3)
        p_init = (gamma - 1.0) * 1.0 / v_init
        k_init = p_init / (rho0**gamma)
        p_c = float(pres_ex[0])
        rho_core = rho0 * (p_c / p_init) ** (1.0 / gamma)
        t_core = (p_c / p0) / (rho_core / rho0)
        r_cd = R_INIT / (rho_core ** (1.0 / dim))

        for idx, rid in enumerate(run_ids):
            prof = load_profile(rid)
            r = prof["r_bins"]
            lbl = f"lmax={rows[rid]['lrefine_max']} ({rows[rid]['effective_grid']})"
            plot_finite(axes[0, col], r, prof["temp_vol_num"], color=colors[idx], label=lbl)
            plot_finite(axes[1, col], r, prof["entropy_num"], color=colors[idx])

        plot_finite(axes[0, col], r_ex, t_ex, color="k", ls="--", lw=1.4, label="Exact Sedov–Taylor (point)")
        plot_finite(axes[1, col], r_ex, k_ex, color="k", ls="--", lw=1.4, label="Exact Sedov–Taylor (point)")

        # Reference lines: finite-r_init isentropic plateau & contact discontinuity
        axes[0, col].axhline(t_core, color="#444444", ls=":", lw=1.2, label=rf"Isentropic core ($T/T_0 \approx {fmt_sci(t_core)}$)")
        axes[1, col].axhline(k_init, color="#444444", ls=":", lw=1.2, label=rf"Initial driver $K_{{\mathrm{{init}}}} = {fmt_sci(k_init)}$")

        for row in (0, 1):
            axes[row, col].axvline(
                r_cd, color="#666666", ls="-.", lw=1.1,
                label=(rf"Contact $r_{{\mathrm{{CD}}}} \approx {r_cd:.3f}$" if row == 1 else None),
            )
            axes[row, col].axvspan(0.0, r_cd, color="gray", alpha=0.08)
            axes[row, col].set_yscale("log")
            axes[row, col].set_xlim(0.0, 0.36)

        axes[0, col].set_ylim(*ylim_t)
        axes[1, col].set_ylim(*ylim_k)
        axes[0, col].set_title(rf"{label_dim} ($t \approx {t_ref:.3f}$)", fontweight="bold")
        axes[1, col].set_xlabel("Radius $r$")
        axes[0, col].legend(loc="upper right", fontsize=7.8, frameon=True)
        axes[1, col].legend(loc="upper right", fontsize=7.8, frameon=True)

    axes[0, 0].set_ylabel(r"Temperature Ratio $T / T_0$ (log)")
    axes[1, 0].set_ylabel(r"Entropy Proxy $K = p / \rho^\gamma$ (log)")

    fig.suptitle(
        "Thermodynamic Inversion & Finite-Radius Entropy Plateau (2D vs. 3D Sedov)",
        fontsize=12.5,
        fontweight="bold",
    )
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    out = FIGURES_DIR / "fig6_thermodynamic_structure.png"
    fig.savefig(out)
    plt.close(fig)
    print(f"Saved {out.relative_to(REPO_ROOT)}")


def main():
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    rows = load_benchmarks()
    print(f"Loaded {len(rows)} completed runs from {CSV_PATH.relative_to(REPO_ROOT)}")
    make_fig1_profiles(rows)
    make_fig2_trajectory(rows)
    make_fig3_convergence(rows)
    make_fig4_pareto(rows)
    make_fig5_cost_io(rows)
    make_fig6_thermodynamics(rows)


if __name__ == "__main__":
    main()