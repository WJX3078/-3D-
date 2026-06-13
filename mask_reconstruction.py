#!/usr/bin/env python3
import argparse
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

import numpy as np
from PIL import Image


Point = Tuple[float, float, float]
Face = Tuple[int, int, int]


def load_binary_mask_series(
    mask_dir: Path,
    *,
    pattern: str = "out_*.png",
    threshold: int = 0,
    max_slices: int = 0,
) -> np.ndarray:
    mask_dir = Path(mask_dir)
    mask_files = sorted(mask_dir.glob(pattern))
    if max_slices > 0:
        mask_files = mask_files[:max_slices]
    if not mask_files:
        raise ValueError(f"No mask PNG files found in {mask_dir}")

    slices = []
    for mask_file in mask_files:
        image = Image.open(mask_file).convert("L")
        slices.append(np.array(image) > threshold)
    return np.stack(slices)


def volume_to_point_cloud(
    volume: np.ndarray,
    *,
    spacing: Sequence[float] = (1.0, 1.0, 1.0),
) -> np.ndarray:
    zyx = np.argwhere(volume.astype(bool))
    if len(zyx) == 0:
        return np.empty((0, 3), dtype=float)

    sx, sy, sz = spacing
    points = np.empty((len(zyx), 3), dtype=float)
    points[:, 0] = zyx[:, 2] * sx
    points[:, 1] = zyx[:, 1] * sy
    points[:, 2] = zyx[:, 0] * sz
    return points


def write_ascii_ply_points(points: np.ndarray, output_path: Path) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        handle.write("ply\n")
        handle.write("format ascii 1.0\n")
        handle.write(f"element vertex {len(points)}\n")
        handle.write("property float x\n")
        handle.write("property float y\n")
        handle.write("property float z\n")
        handle.write("end_header\n")
        for x, y, z in points:
            handle.write(f"{x:.6f} {y:.6f} {z:.6f}\n")


def _add_vertex(
    vertices: List[Point],
    vertex_index: dict,
    vertex: Point,
) -> int:
    if vertex not in vertex_index:
        vertex_index[vertex] = len(vertices)
        vertices.append(vertex)
    return vertex_index[vertex]


def volume_to_surface_mesh(
    volume: np.ndarray,
    *,
    spacing: Sequence[float] = (1.0, 1.0, 1.0),
) -> Tuple[List[Point], List[Face]]:
    occupied = volume.astype(bool)
    sx, sy, sz = spacing
    vertices: List[Point] = []
    vertex_index = {}
    faces: List[Face] = []

    directions = [
        ((-1, 0, 0), [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)]),
        ((1, 0, 0), [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)]),
        ((0, -1, 0), [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)]),
        ((0, 1, 0), [(0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)]),
        ((0, 0, -1), [(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)]),
        ((0, 0, 1), [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]),
    ]

    z_count, y_count, x_count = occupied.shape
    for z, y, x in np.argwhere(occupied):
        for (dx, dy, dz), quad in directions:
            nx, ny, nz = x + dx, y + dy, z + dz
            neighbor_inside = (
                0 <= nx < x_count
                and 0 <= ny < y_count
                and 0 <= nz < z_count
            )
            if neighbor_inside and occupied[nz, ny, nx]:
                continue

            quad_indices = []
            for ox, oy, oz in quad:
                vertex = ((x + ox) * sx, (y + oy) * sy, (z + oz) * sz)
                quad_indices.append(_add_vertex(vertices, vertex_index, vertex))
            faces.append((quad_indices[0], quad_indices[1], quad_indices[2]))
            faces.append((quad_indices[0], quad_indices[2], quad_indices[3]))

    return vertices, faces


def write_ascii_ply_mesh(
    vertices: Iterable[Point],
    faces: Iterable[Face],
    output_path: Path,
) -> None:
    vertices = list(vertices)
    faces = list(faces)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        handle.write("ply\n")
        handle.write("format ascii 1.0\n")
        handle.write(f"element vertex {len(vertices)}\n")
        handle.write("property float x\n")
        handle.write("property float y\n")
        handle.write("property float z\n")
        handle.write(f"element face {len(faces)}\n")
        handle.write("property list uchar int vertex_indices\n")
        handle.write("end_header\n")
        for x, y, z in vertices:
            handle.write(f"{x:.6f} {y:.6f} {z:.6f}\n")
        for a, b, c in faces:
            handle.write(f"3 {a} {b} {c}\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Reconstruct point cloud and mesh from exported 2D mask PNG slices.")
    parser.add_argument("--mask-dir", required=True)
    parser.add_argument("--output-dir", default="output/processed")
    parser.add_argument("--pattern", default="out_*.png")
    parser.add_argument("--threshold", type=int, default=0)
    parser.add_argument("--max-slices", type=int, default=0)
    parser.add_argument("--spacing", nargs=3, type=float, default=(1.0, 1.0, 1.0))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    volume = load_binary_mask_series(
        Path(args.mask_dir),
        pattern=args.pattern,
        threshold=args.threshold,
        max_slices=args.max_slices,
    )
    points = volume_to_point_cloud(volume, spacing=args.spacing)
    vertices, faces = volume_to_surface_mesh(volume, spacing=args.spacing)
    write_ascii_ply_points(points, output_dir / "mask_point_cloud.ply")
    write_ascii_ply_mesh(vertices, faces, output_dir / "mask_mesh.ply")
    print(f"mask voxels={len(points)} mesh_vertices={len(vertices)} mesh_faces={len(faces)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
