#!/usr/bin/env python3
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from medical3d.pipeline import run_pipeline_from_paths


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a privacy-safe synthetic DICOM validation fixture."
    )
    parser.add_argument(
        "--fixture-dir",
        default=str(PROJECT_ROOT / "output" / "synthetic_validation_fixture"),
    )
    parser.add_argument(
        "--output-dir",
        default=str(PROJECT_ROOT / "output" / "segmentations" / "synthetic-validation"),
    )
    return parser.parse_args()


def _write_masks(volume: np.ndarray, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for index, mask in enumerate(volume):
        Image.fromarray(mask.astype(np.uint8) * 255).save(
            output_dir / f"out_{index:04d}.png"
        )


def _write_dicom_geometry(shape_zyx: tuple[int, int, int], output_dir: Path) -> None:
    from pydicom.dataset import FileDataset, FileMetaDataset
    from pydicom.uid import CTImageStorage, ExplicitVRLittleEndian

    output_dir.mkdir(parents=True, exist_ok=True)
    z_count, rows, columns = shape_zyx
    study_uid = "1.2.826.0.1.3680043.10.5432.1"
    series_uid = "1.2.826.0.1.3680043.10.5432.2"
    for index in range(z_count):
        sop_uid = f"1.2.826.0.1.3680043.10.5432.3.{index + 1}"
        file_meta = FileMetaDataset()
        file_meta.MediaStorageSOPClassUID = CTImageStorage
        file_meta.MediaStorageSOPInstanceUID = sop_uid
        file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
        dataset = FileDataset(
            str(output_dir / f"slice_{index:04d}.dcm"),
            {},
            file_meta=file_meta,
            preamble=b"\0" * 128,
        )
        dataset.SOPClassUID = CTImageStorage
        dataset.SOPInstanceUID = sop_uid
        dataset.StudyInstanceUID = study_uid
        dataset.SeriesInstanceUID = series_uid
        dataset.Modality = "CT"
        dataset.Rows = rows
        dataset.Columns = columns
        dataset.InstanceNumber = index + 1
        dataset.PixelSpacing = [0.8, 0.8]
        dataset.SliceThickness = 1.5
        dataset.SpacingBetweenSlices = 1.5
        dataset.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]
        dataset.ImagePositionPatient = [-25.6, -25.6, index * 1.5]
        dataset.save_as(output_dir / f"slice_{index:04d}.dcm", write_like_original=False)


def build_fixture(fixture_dir: Path) -> tuple[Path, Path, Path]:
    if fixture_dir.exists():
        shutil.rmtree(fixture_dir)
    prediction_dir = fixture_dir / "prediction"
    ground_truth_dir = fixture_dir / "ground_truth"
    dicom_dir = fixture_dir / "dicom"

    shape = (24, 64, 64)
    z, y, x = np.indices(shape)
    ground_truth = (
        ((x - 31.5) / 14.0) ** 2
        + ((y - 31.5) / 12.0) ** 2
        + ((z - 11.5) / 8.0) ** 2
        <= 1.0
    )
    prediction = (
        ((x - 33.0) / 13.0) ** 2
        + ((y - 31.0) / 11.5) ** 2
        + ((z - 11.5) / 7.5) ** 2
        <= 1.0
    )
    _write_masks(prediction, prediction_dir)
    _write_masks(ground_truth, ground_truth_dir)
    _write_dicom_geometry(shape, dicom_dir)
    return prediction_dir, ground_truth_dir, dicom_dir


def main() -> int:
    args = parse_args()
    fixture_dir = Path(args.fixture_dir)
    output_dir = Path(args.output_dir)
    if output_dir.exists():
        shutil.rmtree(output_dir)
    prediction_dir, ground_truth_dir, dicom_dir = build_fixture(fixture_dir)
    report = run_pipeline_from_paths(
        mask_source=prediction_dir,
        output_dir=output_dir,
        dicom_dir=dicom_dir,
        ground_truth_source=ground_truth_dir,
        provenance={
            "entrypoint": "scripts/run_synthetic_medical_validation.py",
            "dataset": "privacy-safe synthetic ellipsoid",
        },
    )
    metrics = report["metrics"]["global"]
    mesh = report["manifest"]["mesh"]
    print(f"output={output_dir}")
    print(f"dice={metrics['dice']:.6f} iou={metrics['iou']:.6f}")
    print(f"mesh_vertices={mesh['vertices']} mesh_faces={mesh['faces']}")
    print("spatial=DICOM_LPS nifti=DICOM_RAS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
