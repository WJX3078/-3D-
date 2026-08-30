from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Sequence

import numpy as np

from .io import load_volume_source, write_mask_series
from .metrics import evaluate_volume
from .reconstruction import marching_cubes_mesh, write_ply_mesh, write_stl_mesh
from .spatial import LPS_TO_RAS, SpatialGeometry, load_dicom_series


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _artifact_record(path: Path, output_dir: Path) -> Dict[str, Any]:
    return {
        "path": path.relative_to(output_dir).as_posix(),
        "bytes": path.stat().st_size,
        "sha256": _sha256(path),
    }


def _source_series_sha256(paths: Sequence[Path]) -> str:
    digest = hashlib.sha256(b"medical3d-source-series-v1\0")
    for index, path in enumerate(paths):
        digest.update(f"{index}\0{Path(path).name}\0".encode("utf-8"))
        digest.update(_sha256(Path(path)).encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


def _write_nifti(
    volume_zyx: np.ndarray,
    geometry: SpatialGeometry,
    output_path: Path,
) -> None:
    try:
        import nibabel as nib
    except ImportError as exc:
        raise RuntimeError("nibabel is required to write NIfTI volumes") from exc
    volume_xyz = np.transpose(volume_zyx.astype(np.uint8), (2, 1, 0))
    image = nib.Nifti1Image(volume_xyz, geometry.affine_ras)
    image.header.set_xyzt_units("mm")
    image.set_data_dtype(np.uint8)
    nib.save(image, str(output_path))


def run_volume_pipeline(
    prediction: np.ndarray,
    *,
    output_dir: Path,
    geometry: Optional[SpatialGeometry] = None,
    ground_truth: Optional[np.ndarray] = None,
    ground_truth_affine_ras: Optional[np.ndarray] = None,
    provenance: Optional[Dict[str, Any]] = None,
    mask_names: Optional[list[str]] = None,
    progress_callback: Optional[Callable[[str, int, str], None]] = None,
) -> Dict[str, Any]:
    prediction = (np.asarray(prediction) > 0).astype(np.uint8)
    if prediction.ndim != 3:
        raise ValueError(f"Expected a 3D prediction volume, got {prediction.shape}")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    geometry = geometry or SpatialGeometry.identity(prediction.shape)
    geometry.validate_volume_shape(prediction.shape)
    if progress_callback is not None:
        progress_callback("preparing_volume", 5, "Validated the binary mask volume")
    binary_sha256 = hashlib.sha256(
        np.ascontiguousarray(prediction).tobytes(order="C")
    ).hexdigest()

    if ground_truth is None:
        metrics = {
            "status": "ground_truth_missing",
            "message": "No ground-truth volume was supplied; Dice and IoU were not computed.",
        }
    else:
        ground_truth = (np.asarray(ground_truth) > 0).astype(np.uint8)
        if ground_truth_affine_ras is not None and not np.allclose(
            ground_truth_affine_ras,
            geometry.affine_ras,
            rtol=1e-5,
            atol=1e-4,
        ):
            raise ValueError("Ground-truth NIfTI affine does not match prediction geometry")
        metrics = evaluate_volume(prediction, ground_truth)

    if progress_callback is not None:
        progress_callback("writing_volume", 25, "Writing masks and volume files")
    mask_output_dir = output_dir / "masks"
    if mask_output_dir.exists() and any(mask_output_dir.iterdir()):
        raise ValueError(
            "Existing mask output directory is not empty; choose a fresh output directory"
        )
    mask_paths = write_mask_series(
        prediction,
        mask_output_dir,
        names=mask_names,
    )
    npz_path = output_dir / "mask_volume.npz"
    np.savez_compressed(
        npz_path,
        volume=prediction,
        affine_lps=geometry.affine_lps,
        affine_ras=geometry.affine_ras,
        spacing_xyz=np.asarray(geometry.spacing_xyz),
        axis_order=np.asarray("zyx"),
        coordinate_system=np.asarray(geometry.coordinate_system),
    )
    nifti_path = output_dir / "mask_volume.nii.gz"
    _write_nifti(prediction, geometry, nifti_path)

    if progress_callback is not None:
        progress_callback("reconstructing_mesh", 50, "Reconstructing the surface mesh")
    mesh = marching_cubes_mesh(prediction, geometry=geometry)
    ply_path = output_dir / "mesh.ply"
    stl_path = output_dir / "mesh.stl"
    if progress_callback is not None:
        progress_callback("writing_artifacts", 75, "Writing mesh and evaluation artifacts")
    write_ply_mesh(mesh, ply_path)
    write_stl_mesh(mesh, stl_path)
    metrics_path = output_dir / "metrics.json"
    _write_json(metrics_path, metrics)

    artifact_paths = {
        "mask_volume.npz": npz_path,
        "mask_volume.nii.gz": nifti_path,
        "mesh.ply": ply_path,
        "mesh.stl": stl_path,
        "metrics.json": metrics_path,
    }
    manifest = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "provenance": provenance or {},
        "volume": {
            "shape_zyx": list(prediction.shape),
            "axis_order": "zyx",
            "dtype": "uint8",
            "foreground_voxels": int(prediction.sum()),
            "binary_sha256": binary_sha256,
        },
        "mask_series": {
            "path": "masks",
            "file_count": len(mask_paths),
            "sha256": _source_series_sha256(mask_paths),
        },
        "spatial": geometry.to_dict(),
        "mesh": {
            "algorithm": "marching_cubes",
            "level": 0.5,
            "vertices": int(len(mesh.vertices)),
            "faces": int(len(mesh.faces)),
            "coordinate_system": mesh.coordinate_system,
        },
        "metrics": metrics,
        "artifacts": {
            name: _artifact_record(path, output_dir)
            for name, path in artifact_paths.items()
        },
        "warnings": list(geometry.warnings),
    }
    if progress_callback is not None:
        progress_callback("finalizing_manifest", 95, "Finalizing checksums and manifest")
    manifest_path = output_dir / "manifest.json"
    _write_json(manifest_path, manifest)
    if progress_callback is not None:
        progress_callback("complete", 100, "Export completed")
    return {
        "output_dir": str(output_dir),
        "metrics": metrics,
        "manifest": manifest,
    }


def run_pipeline_from_paths(
    *,
    mask_source: Path,
    output_dir: Path,
    dicom_dir: Optional[Path] = None,
    ground_truth_source: Optional[Path] = None,
    pattern: str = "out_*.png",
    threshold: int = 0,
    provenance: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    prediction = load_volume_source(mask_source, pattern=pattern, threshold=threshold)
    geometry = SpatialGeometry.identity(prediction.volume.shape)
    if prediction.affine_ras is not None:
        geometry = SpatialGeometry.from_affine(
            shape_zyx=prediction.volume.shape,
            affine_lps=LPS_TO_RAS @ prediction.affine_ras,
            source="volume_affine",
            warnings=(
                "Spatial geometry came from the source volume affine; "
                "DICOM tags were not supplied.",
            ),
        )
    dicom_summary = None
    if dicom_dir is not None:
        series = load_dicom_series(dicom_dir)
        series.geometry.validate_volume_shape(prediction.volume.shape)
        geometry = series.geometry
        dicom_summary = series.to_summary()

    ground_truth = None
    ground_truth_affine = None
    ground_truth_files = ()
    if ground_truth_source is not None:
        loaded_ground_truth = load_volume_source(
            ground_truth_source,
            pattern=pattern,
            threshold=threshold,
        )
        ground_truth = loaded_ground_truth.volume
        ground_truth_affine = loaded_ground_truth.affine_ras
        ground_truth_files = loaded_ground_truth.source_files

    source_names = (
        [path.name for path in prediction.source_files]
        if Path(mask_source).is_dir()
        else None
    )
    pipeline_provenance = {
        **(provenance or {}),
        "mask_source": Path(mask_source).name,
        "mask_file_count": len(prediction.source_files),
        "mask_source_sha256": _source_series_sha256(prediction.source_files),
        "dicom": dicom_summary,
        "ground_truth_supplied": ground_truth_source is not None,
        "ground_truth_source_sha256": (
            _source_series_sha256(ground_truth_files)
            if ground_truth_source is not None
            else None
        ),
    }
    return run_volume_pipeline(
        prediction.volume,
        output_dir=output_dir,
        geometry=geometry,
        ground_truth=ground_truth,
        ground_truth_affine_ras=ground_truth_affine,
        provenance=pipeline_provenance,
        mask_names=source_names,
    )
