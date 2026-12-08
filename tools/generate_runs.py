"""Generate versioned flash.par files for all cases listed in results/sedov_benchmarks.csv."""

import csv
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = REPO_ROOT / "results" / "sedov_benchmarks.csv"
RUNS_DIR = REPO_ROOT / "runs"


def render_flash_par(row):
    dim = int(row["dim"])
    run_id = row["run_id"]
    lmin = int(row["lrefine_min"])
    lmax = int(row["lrefine_max"])
    tmax = float(row["tmax"])
    plt_dt = float(row["plotfile_dt"])
    chk_dt = float(row["checkpoint_dt"])

    velz_line = 'plot_var_6 = "velz"\n' if dim == 3 else ""

    return f"""# Auto-generated reproducible runtime parameters for run_id: {run_id}
# Study group : {row["study_group"]}
# Grid mode   : {row["grid_mode"]} ({dim}D, effective {row["effective_grid"]}, dx_min={row["dx_min"]})

# --- Physical problem setup (fixed across all runs) ---
sim_pAmbient    = 1.E-5
sim_rhoAmbient  = 1.0
sim_expEnergy   = 1.0
sim_rInit       = 0.013671875
sim_xctr        = 0.5
sim_yctr        = 0.5
sim_zctr        = 0.5
sim_profFileName = "/dev/null"
gamma           = 1.4

# --- Domain & boundaries ---
geometry         = "cartesian"
xmin             = 0.0
xmax             = 1.0
ymin             = 0.0
ymax             = 1.0
zmin             = 0.0
zmax             = 1.0
xl_boundary_type = "outflow"
xr_boundary_type = "outflow"
yl_boundary_type = "outflow"
yr_boundary_type = "outflow"
zl_boundary_type = "outflow"
zr_boundary_type = "outflow"

# --- Time integration ---
cfl             = 0.8
nend            = 10000
tmax            = {tmax}
eintSwitch      = 1.E-4

# --- I/O & diagnostics ---
basenm                     = "sedov_"
run_comment                = "Sedov benchmark: {run_id}"
log_file                   = "sedov.log"
restart                    = .false.
checkpointFileIntervalTime = {chk_dt}
checkpointFileIntervalStep = 0
checkpointFileNumber       = 0
plotfileIntervalTime       = {plt_dt}
plotfileIntervalStep       = 0
plotfileNumber             = 0

plot_var_1 = "dens"
plot_var_2 = "pres"
plot_var_3 = "temp"
plot_var_4 = "velx"
plot_var_5 = "vely"
{velz_line}
# --- Adaptive Mesh Refinement (PARAMESH) ---
lrefine_min     = {lmin}
lrefine_max     = {lmax}
refine_var_1    = "dens"
refine_var_2    = "pres"

# --- Unsplit Hydrodynamics solver (FLASH 4.8 Sedov defaults) ---
iProcs           = 1
jProcs           = 1
kProcs           = 1
order            = 3
slopeLimiter     = "mc"
LimitedSlopeBeta = 1.0
charLimiting     = .true.
use_avisc        = .true.
cvisc            = 0.1
use_flattening   = .false.
use_steepening   = .false.
use_upwindTVD    = .false.
RiemannSolver    = "Roe"
entropy          = .false.
shockDetect      = .false.
useSTS           = .false.
nstepTotalSTS    = 5
nuSTS            = 0.2
"""


def main():
    if not CSV_PATH.exists():
        raise FileNotFoundError(
            f"Missing {CSV_PATH}. Copy sedov_benchmarks.csv into results/ first."
        )

    count = 0
    with CSV_PATH.open("r", newline="") as f:
        for row in csv.DictReader(f):
            out_dir = RUNS_DIR / row["run_id"]
            out_dir.mkdir(parents=True, exist_ok=True)
            par_path = out_dir / "flash.par"
            par_path.write_text(render_flash_par(row))
            count += 1
            print(f"Wrote {par_path.relative_to(REPO_ROOT)}")

    print(f"\nGenerated {count} versioned flash.par files.")


if __name__ == "__main__":
    main()
