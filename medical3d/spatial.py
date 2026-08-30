from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, List, Optional, Sequence, Tuple

import numpy as np


LPS_TO_RAS = np.diag([-1.0, -1.0, 1.0, 1.0])


def _float_tuple(values: Iterable[Any], length: int, label: str) -> Tuple[float, ...]:
    result = tuple(float(value) for value in values)
    if len(result) != length:
        raise ValueError(f"{label} must contain {length} values, got {result}")
    return result


@dataclass(frozen=True)
class SpatialGeometry:
    shape_zyx: Tuple[int, int, int]
    affine_lps: np.ndarray
    spacing_xyz: Tuple[float, float, float]
    origin_lps: Tuple[float, float, float]
    row_direction: Tuple[float, float, float]
    column_direction: Tuple[float, float, float]
    slice_direction: Tuple[float, float, float]
    coordinate_system: str = "DICOM_LPS"
    source: str = "dicom"
    warnings: Tuple[str, ...] = field(default_factory=tuple)

    @classmethod
    def from_affine(
        cls,
        *,
        shape_zyx: Sequence[int],
        affine_lps: np.ndarray,
        source: str,
        warnings: Sequence[str] = (),
    ) -> "SpatialGeometry":
        affine_lps = np.asarray(affine_lps, dtype=float)
        if affine_lps.shape != (4, 4):
            raise ValueError(f"Affine must be 4x4, got {affine_lps.shape}")
        axis_vectors = [affine_lps[:3, index] for index in range(3)]
        spacing = tuple(float(np.linalg.norm(vector)) for vector in axis_vectors)
        if any(value <= 0 for value in spacing):
            raise ValueError(f"Affine contains an invalid spacing: {spacing}")
        directions = [
            tuple(float(value) for value in vector / spacing[index])
            for index, vector in enumerate(axis_vectors)
        ]
        return cls(
            shape_zyx=tuple(int(value) for value in shape_zyx),
            affine_lps=affine_lps,
            spacing_xyz=spacing,
            origin_lps=tuple(float(value) for value in affine_lps[:3, 3]),
            row_direction=directions[0],
            column_direction=directions[1],
            slice_direction=directions[2],
            coordinate_system="DICOM_LPS" if source != "voxel" else "VOXEL_XYZ",
            source=source,
            warnings=tuple(warnings),
        )

    @classmethod
    def identity(cls, shape_zyx: Sequence[int]) -> "SpatialGeometry":
        return cls.from_affine(
            shape_zyx=shape_zyx,
            affine_lps=np.eye(4, dtype=float),
            source="voxel",
            warnings=("DICOM geometry was not supplied; coordinates are voxel indices.",),
        )

    @property
    def affine_ras(self) -> np.ndarray:
        if self.source == "voxel":
            return self.affine_lps.copy()
        return LPS_TO_RAS @ self.affine_lps

    def validate_volume_shape(self, shape_zyx: Sequence[int]) -> None:
        shape = tuple(int(value) for value in shape_zyx)
        if shape != self.shape_zyx:
            raise ValueError(
                f"Mask volume shape {shape} does not match DICOM shape {self.shape_zyx}"
            )

    def to_dict(self) -> dict:
        return {
            "status": "voxel_space" if self.source == "voxel" else "available",
            "source": self.source,
            "coordinate_system": self.coordinate_system,
            "shape_zyx": list(self.shape_zyx),
            "spacing_xyz_mm": list(self.spacing_xyz),
            "origin_lps_mm": list(self.origin_lps),
            "row_direction": list(self.row_direction),
            "column_direction": list(self.column_direction),
            "slice_direction": list(self.slice_direction),
            "affine_lps": self.affine_lps.tolist(),
            "affine_ras": self.affine_ras.tolist(),
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class DicomSeries:
    geometry: SpatialGeometry
    ordered_paths: Tuple[Path, ...]
    sop_instance_uids: Tuple[str, ...]
    instance_numbers: Tuple[int, ...]
    series_instance_uid: str = ""
    content_sha256: Optional[str] = None

    def to_summary(self) -> dict:
        series_uid_sha256 = (
            hashlib.sha256(self.series_instance_uid.encode("utf-8")).hexdigest()
            if self.series_instance_uid
            else None
        )
        content_sha256 = self.content_sha256 or _ordered_file_content_sha256(
            self.ordered_paths
        )
        return {
            "series_uid_sha256": series_uid_sha256,
            "content_sha256": content_sha256,
            "slice_count": len(self.ordered_paths),
            "first_instance_number": self.instance_numbers[0],
            "last_instance_number": self.instance_numbers[-1],
            "sort_method": "ImagePositionPatient projection",
            "geometry": self.geometry.to_dict(),
        }


def _ordered_file_content_sha256(paths: Sequence[Path]) -> Optional[str]:
    if not all(path.is_file() for path in paths):
        return None
    series_digest = hashlib.sha256(b"medical3d-dicom-series-v1\0")
    for index, path in enumerate(paths):
        file_digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                file_digest.update(chunk)
        series_digest.update(f"{index}\0".encode("ascii"))
        series_digest.update(file_digest.hexdigest().encode("ascii"))
        series_digest.update(b"\n")
    return series_digest.hexdigest()


def build_dicom_series_from_datasets(
    items: Sequence[Tuple[Path, Any]],
) -> DicomSeries:
    if not items:
        raise ValueError("No readable DICOM image slices were supplied")

    first = items[0][1]
    rows = int(first.Rows)
    columns = int(first.Columns)
    pixel_spacing = _float_tuple(first.PixelSpacing, 2, "PixelSpacing")
    orientation = _float_tuple(
        first.ImageOrientationPatient, 6, "ImageOrientationPatient"
    )
    row_direction = np.asarray(orientation[:3], dtype=float)
    column_direction = np.asarray(orientation[3:], dtype=float)
    row_direction /= np.linalg.norm(row_direction)
    column_direction /= np.linalg.norm(column_direction)
    slice_direction = np.cross(row_direction, column_direction)
    slice_direction /= np.linalg.norm(slice_direction)

    records = []
    warnings: List[str] = []
    for path, dataset in items:
        if int(dataset.Rows) != rows or int(dataset.Columns) != columns:
            raise ValueError("DICOM series contains inconsistent Rows or Columns")
        spacing = _float_tuple(dataset.PixelSpacing, 2, "PixelSpacing")
        if not np.allclose(spacing, pixel_spacing, atol=1e-5):
            raise ValueError("DICOM series contains inconsistent PixelSpacing")
        current_orientation = _float_tuple(
            dataset.ImageOrientationPatient, 6, "ImageOrientationPatient"
        )
        if not np.allclose(current_orientation, orientation, atol=1e-5):
            raise ValueError("DICOM series contains inconsistent orientation")

        position_value = getattr(dataset, "ImagePositionPatient", None)
        if position_value is None:
            raise ValueError(
                "DICOM ImagePositionPatient is required for patient-space geometry"
            )
        position = np.asarray(
            _float_tuple(position_value, 3, "ImagePositionPatient")
        )
        instance_number = int(getattr(dataset, "InstanceNumber", len(records) + 1))
        projection = (
            float(np.dot(position, slice_direction))
        )
        records.append((projection, instance_number, Path(path), dataset, position))

    records.sort(key=lambda record: (record[0], record[1]))

    if len(records) > 1:
        projected_steps = np.diff([record[0] for record in records])
        slice_spacing = float(np.median(np.abs(projected_steps)))
        if slice_spacing <= 0:
            raise ValueError("DICOM slices contain duplicate spatial positions")
        if not np.allclose(np.abs(projected_steps), slice_spacing, rtol=0.05, atol=1e-3):
            warnings.append("DICOM slice spacing is non-uniform; the median was used.")
    else:
        spacing_value = getattr(first, "SpacingBetweenSlices", None)
        if spacing_value is None:
            spacing_value = getattr(first, "SliceThickness", 1.0)
        slice_spacing = abs(float(spacing_value))
        if slice_spacing <= 0:
            slice_spacing = 1.0
            warnings.append("Invalid slice spacing was replaced with 1.0 mm.")

    origin = records[0][4]
    row_spacing, column_spacing = pixel_spacing
    affine_lps = np.eye(4, dtype=float)
    affine_lps[:3, 0] = row_direction * column_spacing
    affine_lps[:3, 1] = column_direction * row_spacing
    affine_lps[:3, 2] = slice_direction * slice_spacing
    affine_lps[:3, 3] = origin
    geometry = SpatialGeometry.from_affine(
        shape_zyx=(len(records), rows, columns),
        affine_lps=affine_lps,
        source="dicom",
        warnings=warnings,
    )

    ordered_paths = tuple(record[2] for record in records)
    return DicomSeries(
        geometry=geometry,
        ordered_paths=ordered_paths,
        sop_instance_uids=tuple(
            str(getattr(record[3], "SOPInstanceUID", "")) for record in records
        ),
        instance_numbers=tuple(record[1] for record in records),
        series_instance_uid=str(getattr(records[0][3], "SeriesInstanceUID", "")),
    )


def load_dicom_series(dicom_dir: Path) -> DicomSeries:
    try:
        import pydicom
    except ImportError as exc:
        raise RuntimeError("pydicom is required to read DICOM spatial metadata") from exc

    dicom_dir = Path(dicom_dir)
    if not dicom_dir.is_dir():
        raise ValueError(f"DICOM directory does not exist: {dicom_dir}")

    grouped = {}
    for path in sorted(dicom_dir.iterdir()):
        if not path.is_file():
            continue
        try:
            dataset = pydicom.dcmread(str(path), stop_before_pixels=True)
        except Exception:
            continue
        if not all(
            hasattr(dataset, attribute)
            for attribute in (
                "Rows",
                "Columns",
                "PixelSpacing",
                "ImageOrientationPatient",
            )
        ):
            continue
        series_uid = str(getattr(dataset, "SeriesInstanceUID", "unknown"))
        grouped.setdefault(series_uid, []).append((path, dataset))

    if not grouped:
        raise ValueError(f"No readable DICOM image series found in {dicom_dir}")
    series_uid, items = max(grouped.items(), key=lambda item: len(item[1]))
    series = build_dicom_series_from_datasets(items)
    if series.series_instance_uid:
        return series
    return DicomSeries(
        geometry=series.geometry,
        ordered_paths=series.ordered_paths,
        sop_instance_uids=series.sop_instance_uids,
        instance_numbers=series.instance_numbers,
        series_instance_uid=series_uid,
        content_sha256=series.content_sha256,
    )
