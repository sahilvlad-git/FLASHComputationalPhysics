"""Converts a FLASH HDF5 plot/checkpoint file to ParaView VTI format.

Intended strictly for qualitative visualization in ParaView. Quantitative
analysis should read the native FLASH AMR hierarchy directly via yt.
"""

import argparse
import os
import numpy as np
import pyvista as pv
import yt


def main():
    parser = argparse.ArgumentParser(description="Convert FLASH HDF5 output to VTI.")
    parser.add_argument("input_file", help="Path to FLASH HDF5 plot or checkpoint file")
    parser.add_argument(
        "--level",
        type=int,
        default=None,
        help="Covering-grid AMR level (default: dataset max_level; lower to save RAM in 3D)",
    )
    parser.add_argument("-o", "--output", default=None, help="Output .vti path")
    args = parser.parse_args()

    filename = os.path.abspath(os.path.expanduser(args.input_file))
    ds = yt.load(filename)

    level = ds.index.max_level if args.level is None else min(args.level, ds.index.max_level)
    base_dims = np.array(ds.domain_dimensions, dtype=int)
    # Only refine active spatial axes (prevents 2D z-axis extrusion bug)
    scale = np.where(base_dims > 1, 2 ** level, 1)
    dims = base_dims * scale

    n_cells = int(np.prod(dims))
    est_mb = (n_cells * 3 * 8) / (1024 ** 2)
    print(f"Input file      : {filename}")
    print(f"Dimensionality  : {ds.dimensionality}D")
    print(f"Covering level  : {level} (dataset max_level={ds.index.max_level})")
    print(f"Grid dimensions : {dims.tolist()} ({n_cells:,} cells, ~{est_mb:.1f} MB raw)")

    cg = ds.covering_grid(level=level, left_edge=ds.domain_left_edge, dims=dims)

    density = np.array(cg[("flash", "dens")])
    pressure = np.array(cg[("flash", "pres")])
    temperature = np.array(cg[("flash", "temp")])

    nx, ny, nz = density.shape
    grid = pv.ImageData()
    grid.dimensions = (nx + 1, ny + 1, nz + 1)
    grid.origin = tuple(ds.domain_left_edge.to_value())
    spacing = (ds.domain_right_edge.to_value() - ds.domain_left_edge.to_value()) / dims
    grid.spacing = tuple(spacing)

    grid.cell_data["density"] = density.ravel(order="F")
    grid.cell_data["pressure"] = pressure.ravel(order="F")
    grid.cell_data["temperature"] = temperature.ravel(order="F")

    outfile = args.output if args.output else filename + ".vti"
    grid.save(outfile)
    print(f"Saved VTI       : {outfile}")


if __name__ == "__main__":
    main()
