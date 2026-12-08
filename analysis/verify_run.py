"""Quantitative verification and cost-logging pipeline for a single FLASH Sedov run.

Reads native FLASH AMR HDF5 outputs via yt (no .vti resampling), compares against
the exact Sedov-Taylor analytical solution, parses timing/RAM/conservation logs,
saves a lightweight 1D radial profile (.npz), and updates results/sedov_benchmarks.csv.
"""

import argparse
import csv
import glob
import os
import re
import sys
from pathlib import Path

import numpy as np
from scipy.stats import linregress
import yt

# Suppress verbose yt info logs so verification metrics stay readable
yt.set_log_level(40)

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "analysis"))
from sedov_exact import SedovExact  # noqa: E402

CSV_PATH = REPO_ROOT / "results" / "sedov_benchmarks.csv"
PROFILES_DIR = REPO_ROOT / "results" / "profiles"

GAMMA = 1.4
E0 = 1.0
RHO0 = 1.0
P0 = 1e-5
R_INIT = 0.013671875
CENTER = (0.5, 0.5, 0.5)
R_EVAL_MAX = 0.45  # Inscribed radius safely inside [0, 1]^d


def parse_wall_time_to_seconds(text):
    """Parse GNU time elapsed string (h:mm:ss or m:ss.ss) into float seconds."""
    m = re.search(r"Elapsed \(wall clock\) time.*?:\s*([0-9:.]+)", text)
    if not m:
        return None
    parts = [float(p) for p in m.group(1).split(":")]
    if len(parts) == 2:
        return parts[0] * 60.0 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600.0 + parts[1] * 60.0 + parts[2]
    return parts[0]


def parse_time_log(path):
    if not path.exists():
        return None, None
    text = path.read_text(errors="replace")
    wall_s = parse_wall_time_to_seconds(text)
    m_rss = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)", text)
    peak_rss_mb = (int(m_rss.group(1)) / 1024.0) if m_rss else None
    return wall_s, peak_rss_mb


def parse_sedov_log(path):
    """Extract final step count, total/leaf blocks, and zone-cycles/s from sedov.log."""
    info = {
        "n_steps": None,
        "final_leaf_blocks": None,
        "final_total_blocks": None,
        "zone_cycles_per_s": None,
    }
    if not path.exists():
        return info
    text = path.read_text(errors="replace")

    # Match step lines: step: n=123 t=... dt=...
    steps = re.findall(r"step:\s*n=(\d+)", text)
    if steps:
        info["n_steps"] = int(steps[-1])

    # Match PARAMESH block count summaries
    # Common FLASH 4.8 format: [GRID amr_refine_derefine] min blks ... tot blks N ...
    # or "number of leaf blocks" / "tot leaf blks"
    tot_matches = re.findall(r"tot blks\s+(\d+)", text)
    if tot_matches:
        info["final_total_blocks"] = int(tot_matches[-1])

    leaf_matches = re.findall(r"tot leaf blks\s+(\d+)", text)
    if leaf_matches:
        info["final_leaf_blocks"] = int(leaf_matches[-1])

    # Optional FLASH perf_summary zone-cycles/sec if printed
    m_zc = re.search(r"zone[- ]cycles\s*/\s*sec.*?([0-9.eE+-]+)", text, re.IGNORECASE)
    if m_zc:
        info["zone_cycles_per_s"] = float(m_zc.group(1))

    return info


def parse_energy_drift(dat_path):
    """Parse sedov.dat and compute max relative total-energy drift |E(t)-E(0)|/|E(0)|."""
    if not dat_path.exists():
        return None, None, None
    header = None
    rows = []
    with dat_path.open("r", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            if s.startswith("#"):
                header = s.lstrip("#").strip()
                continue
            vals = [float(x) for x in s.split()]
            rows.append(vals)

    if len(rows) < 2:
        return None, None, header

    data = np.array(rows, dtype=float)
    # Standard FLASH Sedov sedov.dat columns:
    # 0:time, 1:mass, 2:x-mom, 3:y-mom, 4:z-mom, 5:E_total, 6:E_kinetic, 7:E_internal
    if data.shape[1] >= 6:
        e_tot = data[:, 5]
        mass = data[:, 1]
        rel_e_drift = float(np.max(np.abs(e_tot - e_tot[0])) / abs(e_tot[0]))
        rel_m_drift = float(np.max(np.abs(mass - mass[0])) / abs(mass[0]))
        return rel_e_drift, rel_m_drift, header
    return None, None, header


def compute_file_sizes(run_dir):
    plt_files = sorted(glob.glob(str(run_dir / "sedov_hdf5_plt_cnt_*")))
    chk_files = sorted(glob.glob(str(run_dir / "sedov_hdf5_chk_*")))
    all_hdf5 = sorted(glob.glob(str(run_dir / "sedov_hdf5_*")))

    mib = 1024.0 ** 2
    single_plt_mb = (os.path.getsize(plt_files[-1]) / mib) if plt_files else None
    single_chk_mb = (os.path.getsize(chk_files[-1]) / mib) if chk_files else None
    total_out_mb = sum(os.path.getsize(p) for p in all_hdf5) / mib if all_hdf5 else None
    return plt_files, chk_files, single_plt_mb, single_chk_mb, total_out_mb


def extract_leaf_arrays(ds, dim, load_temp=False):
    """Read native leaf-cell coordinates, volumes, density, pressure, and radial velocity."""
    ad = ds.all_data()
    x = ad[("index", "x")].to_value("code_length")
    y = ad[("index", "y")].to_value("code_length")
    dx = ad[("index", "dx")].to_value("code_length")
    dy = ad[("index", "dy")].to_value("code_length")

    rx = x - CENTER[0]
    ry = y - CENTER[1]

    if dim == 2:
        r = np.sqrt(rx**2 + ry**2)
        vol = dx * dy
    else:
        z = ad[("index", "z")].to_value("code_length")
        dz = ad[("index", "dz")].to_value("code_length")
        rz = z - CENTER[2]
        r = np.sqrt(rx**2 + ry**2 + rz**2)
        vol = dx * dy * dz

    vol_sum = float(np.sum(vol))
    if abs(vol_sum - 1.0) > 1e-4:
        raise RuntimeError(f"Leaf-cell volume check failed: sum(vol)={vol_sum:.6f} != 1.0")

    dens = ad[("flash", "dens")].to_value()
    pres = ad[("flash", "pres")].to_value()

    vel_r = None
    field_names = {f[1] for f in ds.field_list}
    if "velx" in field_names and "vely" in field_names:
        vx = ad[("flash", "velx")].to_value()
        vy = ad[("flash", "vely")].to_value()
        r_safe = np.where(r > 1e-14, r, 1.0)
        if dim == 2:
            vel_r = (vx * rx + vy * ry) / r_safe
        elif "velz" in field_names:
            vz = ad[("flash", "velz")].to_value()
            vel_r = (vx * rx + vy * ry + vz * rz) / r_safe
        if vel_r is not None:
            vel_r = np.where(r > 1e-14, vel_r, 0.0)

    temp = ad[("flash", "temp")].to_value() if (load_temp and "temp" in field_names) else None
    n_leaf_blocks = int(ds.index.num_grids)
    return r, vol, dens, pres, vel_r, temp, n_leaf_blocks


def build_radial_profile(r, vol, dens, pres, vel_r, n_bins, r_max=0.48):
    edges = np.linspace(0.0, r_max, n_bins + 1)
    centers = 0.5 * (edges[:-1] + edges[1:])
    idx = np.digitize(r, edges) - 1
    valid = (idx >= 0) & (idx < n_bins)

    idx_v = idx[valid]
    vol_v = vol[valid]
    w_sum = np.bincount(idx_v, weights=vol_v, minlength=n_bins)

    def vmean(arr):
        s = np.bincount(idx_v, weights=arr[valid] * vol_v, minlength=n_bins)
        return np.where(w_sum > 0, s / np.where(w_sum > 0, w_sum, 1.0), np.nan)

    rho_prof = vmean(dens)
    pres_prof = vmean(pres)
    vel_prof = vmean(vel_r) if vel_r is not None else np.full(n_bins, np.nan)
    return centers, rho_prof, pres_prof, vel_prof, w_sum


def estimate_shock_radius(r_bins, rho_prof):
    """Estimate shock radius via outer half-maximum crossing (sub-cell precision)."""
    valid = np.isfinite(rho_prof)
    r_v = r_bins[valid]
    rho_v = rho_prof[valid]
    peak_idx = int(np.argmax(rho_v))
    rho_peak = float(rho_v[peak_idx])
    r_peak = float(r_v[peak_idx])

    threshold = 0.5 * (rho_peak + RHO0)
    # Walk outward from peak to find first drop below half-maximum
    for i in range(peak_idx, len(rho_v) - 1):
        if rho_v[i] >= threshold and rho_v[i + 1] < threshold:
            frac = (rho_v[i] - threshold) / (rho_v[i] - rho_v[i + 1])
            return float(r_v[i] + frac * (r_v[i + 1] - r_v[i])), r_peak, rho_peak
    return r_peak, r_peak, rho_peak


def evaluate_exact_fast(solver, r_cells, t, n_table=4000):
    """Fast vectorized evaluation of exact Sedov solution via fine xi lookup table."""
    R_s = float(solver.shock_radius(t))
    xi_tab = np.linspace(0.0, 1.0 - 1e-12, n_table)
    sol_tab = solver.evaluate(xi_tab * R_s, t)

    xi_cells = r_cells / R_s
    rho_ex = np.where(
        xi_cells < 1.0,
        np.interp(np.clip(xi_cells, 0.0, 1.0 - 1e-12), xi_tab, sol_tab["rho"]),
        solver.rho0,
    )
    pres_ex = np.where(
        xi_cells < 1.0,
        np.interp(np.clip(xi_cells, 0.0, 1.0 - 1e-12), xi_tab, sol_tab["pres"]),
        solver.p0,
    )
    vel_ex = np.where(
        xi_cells < 1.0,
        np.interp(np.clip(xi_cells, 0.0, 1.0 - 1e-12), xi_tab, sol_tab["vel"]),
        0.0,
    )
    return R_s, rho_ex, pres_ex, vel_ex


def update_csv_row(run_id, updates):
    with CSV_PATH.open("r", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    found = False
    for row in rows:
        if row["run_id"] == run_id:
            for k, v in updates.items():
                if k in row and v is not None:
                    row[k] = v
            found = True
            break

    if not found:
        raise KeyError(f"run_id '{run_id}' not found in {CSV_PATH}")

    with CSV_PATH.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="Verify a completed FLASH Sedov run.")
    parser.add_argument("run_id", help="Run identifier from results/sedov_benchmarks.csv")
    parser.add_argument(
        "--scratch-root",
        default=os.path.expanduser("~/FLASHphysics/runs"),
        help="Root directory containing simulation outputs",
    )
    parser.add_argument("--no-csv", action="store_true", help="Do not modify sedov_benchmarks.csv")
    args = parser.parse_args()

    # Load metadata row from CSV
    meta = None
    with CSV_PATH.open("r", newline="") as f:
        for row in csv.DictReader(f):
            if row["run_id"] == args.run_id:
                meta = row
                break
    if meta is None:
        raise KeyError(f"run_id '{args.run_id}' not found in {CSV_PATH}")

    dim = int(meta["dim"])
    dx_min = float(meta["dx_min"])
    run_dir = Path(args.scratch_root) / args.run_id
    if not run_dir.exists():
        raise FileNotFoundError(f"Run directory not found: {run_dir}")

    # 1. Parse cost, logs, conservation, and file sizes
    wall_s, peak_rss_mb = parse_time_log(run_dir / "time.log")
    log_info = parse_sedov_log(run_dir / "sedov.log")
    rel_e_drift, rel_m_drift, dat_header = parse_energy_drift(run_dir / "sedov.dat")
    plt_files, chk_files, single_plt_mb, single_chk_mb, total_out_mb = compute_file_sizes(run_dir)

    if not plt_files:
        raise FileNotFoundError(f"No sedov_hdf5_plt_cnt_* files found in {run_dir}")

    solver = SedovExact(gamma=GAMMA, dim=dim, E0=E0, rho0=RHO0, p0=P0)
    n_bins = max(96, min(300, int(round(0.48 / dx_min))))

    # 2. Track shock trajectory R_s(t) across all plot files
    times = []
    r_shocks = []
    r_peaks = []
    rho_peaks = []
    leaf_counts = []

    for pf in plt_files:
        ds = yt.load(pf)
        t_cur = float(ds.current_time.to_value())
        if t_cur <= 0.0:
            continue
        r, vol, dens, pres, vel_r, _, n_leaf = extract_leaf_arrays(ds, dim, load_temp=False)
        r_bins, rho_prof, _, _, _ = build_radial_profile(r, vol, dens, pres, vel_r, n_bins)
        rs_half, rs_peak, rho_pk = estimate_shock_radius(r_bins, rho_prof)
        times.append(t_cur)
        r_shocks.append(rs_half)
        r_peaks.append(rs_peak)
        rho_peaks.append(rho_pk)
        leaf_counts.append(n_leaf)

    times = np.array(times)
    r_shocks = np.array(r_shocks)

    # Fit power-law exponent alpha only in self-similar regime (R_s >= 4 * r_init)
    fit_mask = (times > 0) & (r_shocks >= 4.0 * R_INIT)
    if np.sum(fit_mask) >= 3:
        reg = linregress(np.log(times[fit_mask]), np.log(r_shocks[fit_mask]))
        fitted_alpha = float(reg.slope)
        alpha_stderr = float(reg.stderr)
    else:
        fitted_alpha = float("nan")
        alpha_stderr = float("nan")

    # 3. Full native-cell verification on final snapshot
    ds_final = yt.load(plt_files[-1])
    t_final = float(ds_final.current_time.to_value())
    r, vol, dens, pres, vel_r, temp_final, n_leaf_final = extract_leaf_arrays(ds_final, dim, load_temp=True)
    r_bins, rho_prof, pres_prof, vel_prof, _ = build_radial_profile(
        r, vol, dens, pres, vel_r, n_bins
    )
    rs_final, rs_peak_final, rho_max_prof = estimate_shock_radius(r_bins, rho_prof)
    rho_max_cell = float(np.max(dens))

    # Exact solution on native leaf cells inside R_EVAL_MAX
    rs_exact, rho_ex_cells, pres_ex_cells, _ = evaluate_exact_fast(solver, r, t_final)
    eval_mask = r <= R_EVAL_MAX
    v_eval = vol[eval_mask]
    l1_dens = float(
        np.sum(np.abs(dens[eval_mask] - rho_ex_cells[eval_mask]) * v_eval)
        / np.sum(rho_ex_cells[eval_mask] * v_eval)
    )
    l1_pres = float(
        np.sum(np.abs(pres[eval_mask] - pres_ex_cells[eval_mask]) * v_eval)
        / np.sum(pres_ex_cells[eval_mask] * v_eval)
    )

    # Gradient-free angular isotropy RMS over blast region [0.1*R_s, 1.1*R_s]
    valid_bins = np.isfinite(rho_prof)
    iso_mask = (r >= 0.1 * rs_final) & (r <= 1.1 * rs_final)
    rho_radial_at_cell = np.interp(r[iso_mask], r_bins[valid_bins], rho_prof[valid_bins])
    iso_diff = (dens[iso_mask] - rho_radial_at_cell) / RHO0
    iso_vol = vol[iso_mask]
    isotropy_std = float(np.sqrt(np.sum((iso_diff**2) * iso_vol) / np.sum(iso_vol)))

    # Fallback leaf block count & estimated zone-cycles/s
    final_leaf_blocks = log_info["final_leaf_blocks"] or n_leaf_final
    cells_per_block = 64 if dim == 2 else 512
    zc_per_s = log_info["zone_cycles_per_s"]
    if zc_per_s is None and wall_s and wall_s > 0 and log_info["n_steps"]:
        mean_leaf = float(np.mean(leaf_counts)) if leaf_counts else float(final_leaf_blocks)
        zc_per_s = (mean_leaf * cells_per_block * log_info["n_steps"]) / wall_s

    # Thermodynamic radial profiles (native T/T0 and specific entropy proxy K = p/rho^gamma)
    dr = r_bins[1] - r_bins[0]
    edges_t = np.concatenate([[r_bins[0] - 0.5 * dr], r_bins + 0.5 * dr])
    if temp_final is not None:
        amb_mask = r > 0.40
        t0_amb = float(np.median(temp_final[amb_mask])) if np.any(amb_mask) else float(np.min(temp_final))
        t_norm = temp_final / t0_amb
        v_sum, _ = np.histogram(r, bins=edges_t, weights=vol)
        tv_sum, _ = np.histogram(r, bins=edges_t, weights=t_norm * vol)
        m_sum, _ = np.histogram(r, bins=edges_t, weights=dens * vol)
        tm_sum, _ = np.histogram(r, bins=edges_t, weights=t_norm * dens * vol)
        temp_vol_prof = np.where(v_sum > 0, tv_sum / np.where(v_sum > 0, v_sum, 1.0), np.nan)
        temp_mass_prof = np.where(m_sum > 0, tm_sum / np.where(m_sum > 0, m_sum, 1.0), np.nan)
    else:
        t0_amb = float("nan")
        temp_vol_prof = np.where(
            np.isfinite(rho_prof) & np.isfinite(pres_prof) & (rho_prof > 0),
            (pres_prof / P0) / np.where(rho_prof > 0, rho_prof / RHO0, 1.0),
            np.nan,
        )
        temp_mass_prof = temp_vol_prof.copy()

    entropy_num = np.where(
        np.isfinite(rho_prof) & np.isfinite(pres_prof) & (rho_prof > 0),
        pres_prof / np.where(rho_prof > 0, rho_prof, 1.0) ** GAMMA,
        np.nan,
    )

    # Exact radial profile curves for saving (.npz)
    exact_prof = solver.evaluate(r_bins, t_final)
    rho_ex_p = exact_prof["rho"]
    pres_ex_p = exact_prof["pres"]
    temp_exact = np.where(rho_ex_p > 0, (pres_ex_p / P0) / np.where(rho_ex_p > 0, rho_ex_p / RHO0, 1.0), np.nan)
    entropy_exact = np.where(rho_ex_p > 0, pres_ex_p / np.where(rho_ex_p > 0, rho_ex_p, 1.0) ** GAMMA, np.nan)

    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    npz_path = PROFILES_DIR / f"{args.run_id}.npz"
    np.savez_compressed(
        npz_path,
        run_id=args.run_id,
        dim=dim,
        t_final=t_final,
        r_bins=r_bins,
        rho_num=rho_prof,
        pres_num=pres_prof,
        vel_num=vel_prof,
        rho_exact=rho_ex_p,
        pres_exact=pres_ex_p,
        vel_exact=exact_prof["vel"],
        temp_vol_num=temp_vol_prof,
        temp_mass_num=temp_mass_prof,
        temp_exact=temp_exact,
        entropy_num=entropy_num,
        entropy_exact=entropy_exact,
        T0_ambient=np.array(t0_amb),
        traj_t=times,
        traj_rs=r_shocks,
        traj_rs_exact=solver.shock_radius(times),
        traj_r_peak=np.array(r_peaks),
        traj_rho_peak=np.array(rho_peaks),
    )

    # Print full diagnostic report
    print("=" * 68)
    print(f"VERIFICATION SUMMARY : {args.run_id} ({dim}D, {meta['grid_mode']}, lmax={meta['lrefine_max']})")
    print("=" * 68)
    print(f"Final sim time        : {t_final:.6f}  (plot files: {len(plt_files)}, chk files: {len(chk_files)})")
    print(f"Shock radius R_s      : {rs_final:.6f}  (exact: {rs_exact:.6f}, rel err: {abs(rs_final-rs_exact)/rs_exact:.2%})")
    print(f"Shock R_peak (dens)   : {rs_peak_final:.6f}")
    print(f"Power-law alpha       : {fitted_alpha:.5f} +/- {alpha_stderr:.5f}  (exact: {float(meta['exact_alpha']):.3f})")
    print(f"Peak rho/rho0 (prof)  : {rho_max_prof:.4f}  (max cell: {rho_max_cell:.4f}, exact: 6.0000)")
    print(f"Volume-wtd L1(dens)   : {l1_dens:.5f}")
    print(f"Volume-wtd L1(pres)   : {l1_pres:.5f}")
    print(f"Isotropy RMS (d_rho)  : {isotropy_std:.5f}")
    if rel_e_drift is not None:
        print(f"Energy / Mass drift   : dE/E0={rel_e_drift:.3e}, dM/M0={rel_m_drift:.3e}")
    else:
        print("Energy / Mass drift   : N/A (check sedov.dat)")
    print("-" * 68)
    print(f"Wall time (s)         : {wall_s:.2f}" if wall_s is not None else "Wall time (s)         : N/A")
    print(f"Peak RSS / rank (MB)  : {peak_rss_mb:.1f}" if peak_rss_mb is not None else "Peak RSS / rank (MB)  : N/A")
    print(f"Steps / Leaf / Total  : {log_info['n_steps']} / {final_leaf_blocks} / {log_info['final_total_blocks']}")
    print(f"Est. zone-cycles/s    : {zc_per_s:,.0f}" if zc_per_s is not None else "Est. zone-cycles/s    : N/A")
    print(f"I/O (plt / chk / tot) : {single_plt_mb:.2f} / {single_chk_mb:.2f} / {total_out_mb:.2f} MiB")
    print(f"Saved 1D profile      : {npz_path.relative_to(REPO_ROOT)}")
    print("=" * 68)

    if not args.no_csv:
        updates = {
            "status": "completed",
            "wall_time_s": f"{wall_s:.3f}" if wall_s is not None else "",
            "peak_rss_mb": f"{peak_rss_mb:.2f}" if peak_rss_mb is not None else "",
            "n_steps": str(log_info["n_steps"]) if log_info["n_steps"] is not None else "",
            "final_leaf_blocks": str(final_leaf_blocks),
            "final_total_blocks": str(log_info["final_total_blocks"]) if log_info["final_total_blocks"] is not None else "",
            "zone_cycles_per_s": f"{zc_per_s:.1f}" if zc_per_s is not None else "",
            "single_plt_mb": f"{single_plt_mb:.3f}" if single_plt_mb is not None else "",
            "single_chk_mb": f"{single_chk_mb:.3f}" if single_chk_mb is not None else "",
            "total_output_mb": f"{total_out_mb:.3f}" if total_out_mb is not None else "",
            "final_sim_time": f"{t_final:.6f}",
            "shock_radius_final": f"{rs_final:.6f}",
            "shock_radius_exact": f"{rs_exact:.6f}",
            "fitted_alpha": f"{fitted_alpha:.5f}" if np.isfinite(fitted_alpha) else "",
            "rho_max_ratio": f"{rho_max_prof:.4f}",
            "l1_dens_error": f"{l1_dens:.6f}",
            "l1_pres_error": f"{l1_pres:.6f}",
            "isotropy_rho_std": f"{isotropy_std:.6f}",
            "rel_energy_drift": f"{rel_e_drift:.3e}" if rel_e_drift is not None else "",
        }
        update_csv_row(args.run_id, updates)
        print(f"Updated row '{args.run_id}' in {CSV_PATH.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()