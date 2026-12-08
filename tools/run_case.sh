#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
    echo "Usage: $0 <run_id>"
    echo "Example: $0 2d_amr_l4"
    exit 1
fi

RUN_ID="$1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CSV_PATH="$REPO_ROOT/results/sedov_benchmarks.csv"
PAR_SRC="$REPO_ROOT/runs/$RUN_ID/flash.par"
FLASH_ROOT="${FLASH_ROOT:-$HOME/FLASHphysics/FLASH4.8}"
SCRATCH_ROOT="${SCRATCH_ROOT:-$HOME/FLASHphysics/runs}"
RUN_DIR="$SCRATCH_ROOT/$RUN_ID"

if [ ! -f "$PAR_SRC" ]; then
    echo "ERROR: Missing $PAR_SRC. Run python tools/generate_runs.py first."
    exit 1
fi

# Extract dim and mpi_ranks directly from sedov_benchmarks.csv
read -r DIM MPI_RANKS MAXBLOCKS <<< "$(python3 -c "
import csv, sys
with open('$CSV_PATH', newline='') as f:
    for r in csv.DictReader(f):
        if r['run_id'] == '$RUN_ID':
            print(r['dim'], r['mpi_ranks'], r['maxblocks_per_rank'])
            sys.exit(0)
sys.exit(1)
")"

EXE="$FLASH_ROOT/build_${DIM}d/flash4"
if [ ! -x "$EXE" ]; then
    echo "ERROR: Executable not found or not executable: $EXE"
    exit 1
fi

if [ -d "$RUN_DIR" ] && [ "$(ls -A "$RUN_DIR" 2>/dev/null)" ]; then
    echo "ERROR: $RUN_DIR already exists and is non-empty."
    echo "Remove it explicitly if you want a clean rerun: rm -rf $RUN_DIR"
    exit 1
fi

mkdir -p "$RUN_DIR"
cp "$PAR_SRC" "$RUN_DIR/flash.par"

echo "============================================================"
echo "Launching FLASH benchmark : $RUN_ID"
echo "Dimension / MPI ranks     : ${DIM}D / np=${MPI_RANKS} (expected MAXBLOCKS=${MAXBLOCKS})"
echo "Executable                : $EXE"
echo "Run directory             : $RUN_DIR"
echo "============================================================"

cd "$RUN_DIR"
/usr/bin/time -v -o time.log \
    mpirun -np "$MPI_RANKS" "$EXE" 2>&1 | tee stdout.log

echo "============================================================"
echo "Finished $RUN_ID. Key resource lines from time.log:"
grep -E "Elapsed \(wall clock\)|Maximum resident set size|Exit status" time.log
echo "Output files:"
ls -lh sedov.log sedov.dat sedov_hdf5_* 2>/dev/null | head -n 20
echo "============================================================"
