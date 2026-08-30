from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np

from .spatial import SpatialGeometry


@dataclass(frozen=True)
class Mesh:
    vertices: np.ndarray
    faces: np.ndarray
    coordinate_system: str


def marching_cubes_mesh(
    volume: np.ndarray,
    *,
    geometry: Optional[SpatialGeometry] = None,
    level: float = 0.5,
) -> Mesh:
    volume = (np.asarray(volume) > 0).astype(np.float32)
    if volume.ndim != 3:
        raise ValueError(f"Expected a 3D volume, got {volume.shape}")
    geometry = geometry or SpatialGeometry.identity(volume.shape)
    geometry.validate_volume_shape(volume.shape)

    if not np.any(volume):
        return Mesh(
            vertices=np.empty((0, 3), dtype=float),
            faces=np.empty((0, 3), dtype=np.int64),
            coordinate_system=geometry.coordinate_system,
        )
    try:
        import mcubes
    except ImportError as exc:
        raise RuntimeError("PyMCubes is required for marching cubes reconstruction") from exc

    padded = np.pad(volume, 1, mode="constant", constant_values=0)
    vertices_zyx, faces = mcubes.marching_cubes(padded, level)
    vertices_zyx = np.asarray(vertices_zyx, dtype=float) - 1.0
    voxel_xyz = vertices_zyx[:, [2, 1, 0]]
    homogeneous = np.column_stack([voxel_xyz, np.ones(len(voxel_xyz))])
    patient_xyz = (geometry.affine_lps @ homogeneous.T).T[:, :3]
    return Mesh(
        vertices=patient_xyz,
        faces=np.asarray(faces, dtype=np.int64),
        coordinate_system=geometry.coordinate_system,
    )


def write_ply_mesh(mesh: Mesh, output_path: Path) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="ascii") as handle:
        handle.write("ply\n")
        handle.write("format ascii 1.0\n")
        handle.write(f"comment coordinate_system {mesh.coordinate_system}\n")
        handle.write(f"element vertex {len(mesh.vertices)}\n")
        handle.write("property float x\nproperty float y\nproperty float z\n")
        handle.write(f"element face {len(mesh.faces)}\n")
        handle.write("property list uchar int vertex_indices\nend_header\n")
        for vertex in mesh.vertices:
            handle.write(f"{vertex[0]:.6f} {vertex[1]:.6f} {vertex[2]:.6f}\n")
        for face in mesh.faces:
            handle.write(f"3 {int(face[0])} {int(face[1])} {int(face[2])}\n")


def write_stl_mesh(mesh: Mesh, output_path: Path) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="ascii") as handle:
        handle.write(f"solid medical3d_{mesh.coordinate_system}\n")
        for face in mesh.faces:
            triangle = mesh.vertices[face]
            normal = np.cross(triangle[1] - triangle[0], triangle[2] - triangle[0])
            norm = np.linalg.norm(normal)
            if norm > 0:
                normal = normal / norm
            else:
                normal = np.zeros(3, dtype=float)
            handle.write(
                f"  facet normal {normal[0]:.8e} {normal[1]:.8e} {normal[2]:.8e}\n"
            )
            handle.write("    outer loop\n")
            for vertex in triangle:
                handle.write(
                    f"      vertex {vertex[0]:.8e} {vertex[1]:.8e} {vertex[2]:.8e}\n"
                )
            handle.write("    endloop\n  endfacet\n")
        handle.write(f"endsolid medical3d_{mesh.coordinate_system}\n")
