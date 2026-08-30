import json
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class MetricsTests(unittest.TestCase):
    def test_binary_metrics_report_known_dice_and_iou(self):
        from medical3d.metrics import compute_binary_metrics

        prediction = np.array([1, 1, 0, 0], dtype=np.uint8)
        ground_truth = np.array([1, 0, 1, 0], dtype=np.uint8)

        metrics = compute_binary_metrics(prediction, ground_truth)

        self.assertEqual(metrics["true_positive"], 1)
        self.assertEqual(metrics["false_positive"], 1)
        self.assertEqual(metrics["false_negative"], 1)
        self.assertAlmostEqual(metrics["dice"], 0.5)
        self.assertAlmostEqual(metrics["iou"], 1 / 3)

    def test_two_empty_masks_score_one(self):
        from medical3d.metrics import compute_binary_metrics

        metrics = compute_binary_metrics(
            np.zeros((2, 3, 4), dtype=np.uint8),
            np.zeros((2, 3, 4), dtype=np.uint8),
        )

        self.assertEqual(metrics["dice"], 1.0)
        self.assertEqual(metrics["iou"], 1.0)

    def test_volume_metrics_include_global_and_per_slice_summary(self):
        from medical3d.metrics import evaluate_volume

        prediction = np.zeros((2, 4, 4), dtype=np.uint8)
        ground_truth = np.zeros_like(prediction)
        prediction[0, 1:3, 1:3] = 1
        ground_truth[0, 1:3, 1:3] = 1

        report = evaluate_volume(prediction, ground_truth)

        self.assertEqual(report["status"], "evaluated")
        self.assertEqual(report["global"]["dice"], 1.0)
        self.assertEqual(len(report["per_slice"]), 2)
        self.assertEqual(report["summary"]["dice_mean"], 1.0)


class MaskIoTests(unittest.TestCase):
    def test_mask_pngs_are_sorted_by_numeric_suffix(self):
        from medical3d.io import load_mask_series

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            for index, value in [(10, 10), (2, 2), (1, 1)]:
                image = np.zeros((2, 2), dtype=np.uint8)
                image[0, 0] = value
                Image.fromarray(image).save(root / f"out_{index}.png")

            volume, files = load_mask_series(root, threshold=0)

        self.assertEqual([path.name for path in files], ["out_1.png", "out_2.png", "out_10.png"])
        self.assertEqual(volume[:, 0, 0].tolist(), [1, 1, 1])

    def test_rle_store_builds_full_volume_with_empty_missing_frames(self):
        from pycocotools.mask import encode

        from medical3d.rle import RLEMaskVolumeStore

        mask = np.zeros((3, 4), dtype=np.uint8, order="F")
        mask[1, 2] = 1
        rle = encode(mask)
        rle["counts"] = rle["counts"].decode("ascii")
        store = RLEMaskVolumeStore(num_frames=3)

        store.record(1, 7, {"size": rle["size"], "counts": rle["counts"]})
        volume = store.volume_for_object(7)

        self.assertEqual(volume.shape, (3, 3, 4))
        self.assertEqual(int(volume.sum()), 1)
        self.assertEqual(volume[1, 1, 2], 1)

    def test_rle_store_rejects_incomplete_volume_when_required(self):
        from pycocotools.mask import encode

        from medical3d.rle import RLEMaskVolumeStore

        mask = np.zeros((3, 4), dtype=np.uint8, order="F")
        mask[1, 2] = 1
        rle = encode(mask)
        rle["counts"] = rle["counts"].decode("ascii")
        store = RLEMaskVolumeStore(num_frames=3)
        store.record(1, 7, rle)

        with self.assertRaisesRegex(ValueError, "incomplete.*1/3"):
            store.volume_for_object(7, require_complete=True)


class DicomGeometryTests(unittest.TestCase):
    @staticmethod
    def _dataset(instance, z):
        return SimpleNamespace(
            Rows=4,
            Columns=5,
            PixelSpacing=[2.0, 3.0],
            ImageOrientationPatient=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0],
            ImagePositionPatient=[10.0, 20.0, float(z)],
            InstanceNumber=instance,
            SOPInstanceUID=f"1.2.3.{instance}",
            SeriesInstanceUID="1.2.840.113619.2.55.3.604688123.123.456",
        )

    def test_voxel_geometry_keeps_identity_ras_affine(self):
        from medical3d.spatial import SpatialGeometry

        geometry = SpatialGeometry.identity((3, 4, 5))

        np.testing.assert_allclose(geometry.affine_ras, np.eye(4))

    def test_dicom_slices_sort_by_projected_position_and_build_lps_affine(self):
        from medical3d.spatial import build_dicom_series_from_datasets

        inputs = [
            (Path("slice-c.dcm"), self._dataset(3, 8)),
            (Path("slice-a.dcm"), self._dataset(1, 0)),
            (Path("slice-b.dcm"), self._dataset(2, 4)),
        ]

        series = build_dicom_series_from_datasets(inputs)

        self.assertEqual([p.name for p in series.ordered_paths], ["slice-a.dcm", "slice-b.dcm", "slice-c.dcm"])
        self.assertEqual(series.geometry.shape_zyx, (3, 4, 5))
        self.assertEqual(series.geometry.spacing_xyz, (3.0, 2.0, 4.0))
        np.testing.assert_allclose(
            series.geometry.affine_lps,
            np.array(
                [
                    [3.0, 0.0, 0.0, 10.0],
                    [0.0, 2.0, 0.0, 20.0],
                    [0.0, 0.0, 4.0, 0.0],
                    [0.0, 0.0, 0.0, 1.0],
                ]
            ),
        )

    def test_dicom_geometry_rejects_missing_image_position(self):
        from medical3d.spatial import build_dicom_series_from_datasets

        dataset = self._dataset(1, 0)
        del dataset.ImagePositionPatient

        with self.assertRaisesRegex(ValueError, "ImagePositionPatient"):
            build_dicom_series_from_datasets([(Path("slice.dcm"), dataset)])

    def test_geometry_rejects_mask_shape_mismatch(self):
        from medical3d.spatial import build_dicom_series_from_datasets

        series = build_dicom_series_from_datasets(
            [(Path("slice.dcm"), self._dataset(1, 0))]
        )

        with self.assertRaisesRegex(ValueError, "does not match DICOM"):
            series.geometry.validate_volume_shape((2, 4, 5))

    def test_dicom_summary_hashes_series_uid(self):
        from medical3d.spatial import build_dicom_series_from_datasets

        series = build_dicom_series_from_datasets(
            [(Path("slice.dcm"), self._dataset(1, 0))]
        )

        summary = series.to_summary()

        self.assertNotIn("series_instance_uid", summary)
        self.assertEqual(len(summary["series_uid_sha256"]), 64)
        self.assertEqual(summary["sort_method"], "ImagePositionPatient projection")

    def test_dicom_summary_hashes_ordered_file_contents(self):
        from medical3d.spatial import build_dicom_series_from_datasets

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            paths = [root / "c.dcm", root / "a.dcm", root / "b.dcm"]
            for path, payload in zip(paths, (b"slice-c", b"slice-a", b"slice-b")):
                path.write_bytes(payload)
            series = build_dicom_series_from_datasets(
                [
                    (paths[0], self._dataset(3, 8)),
                    (paths[1], self._dataset(1, 0)),
                    (paths[2], self._dataset(2, 4)),
                ]
            )
            summary = series.to_summary()

        self.assertEqual(len(summary["content_sha256"]), 64)


class ReconstructionTests(unittest.TestCase):
    def test_marching_cubes_vertices_are_transformed_to_patient_space(self):
        from medical3d.reconstruction import marching_cubes_mesh
        from medical3d.spatial import SpatialGeometry

        volume = np.zeros((6, 6, 6), dtype=np.uint8)
        volume[1:4, 1:4, 1:4] = 1
        geometry = SpatialGeometry.from_affine(
            shape_zyx=volume.shape,
            affine_lps=np.array(
                [
                    [2.0, 0.0, 0.0, 10.0],
                    [0.0, 3.0, 0.0, 20.0],
                    [0.0, 0.0, 4.0, 30.0],
                    [0.0, 0.0, 0.0, 1.0],
                ]
            ),
            source="synthetic",
        )

        mesh = marching_cubes_mesh(volume, geometry=geometry)

        self.assertGreater(len(mesh.vertices), 0)
        self.assertGreater(len(mesh.faces), 0)
        np.testing.assert_allclose(mesh.vertices.min(axis=0), [11.0, 21.5, 32.0])
        np.testing.assert_allclose(mesh.vertices.max(axis=0), [17.0, 30.5, 44.0])


class PipelineArtifactTests(unittest.TestCase):
    def test_pipeline_reports_ordered_progress_stages(self):
        from medical3d.pipeline import run_volume_pipeline

        prediction = np.zeros((4, 8, 8), dtype=np.uint8)
        prediction[1:3, 2:6, 2:6] = 1
        updates = []

        with tempfile.TemporaryDirectory() as temp_dir:
            run_volume_pipeline(
                prediction,
                output_dir=Path(temp_dir),
                progress_callback=lambda stage, progress, message: updates.append(
                    (stage, progress, message)
                ),
            )

        self.assertEqual(
            [stage for stage, _, _ in updates],
            [
                "preparing_volume",
                "writing_volume",
                "reconstructing_mesh",
                "writing_artifacts",
                "finalizing_manifest",
                "complete",
            ],
        )
        self.assertEqual([progress for _, progress, _ in updates], sorted(
            progress for _, progress, _ in updates
        ))
        self.assertEqual(updates[-1][1], 100)
        self.assertTrue(all(message for _, _, message in updates))

    def test_pipeline_writes_volume_mesh_metrics_and_manifest(self):
        from medical3d.pipeline import run_volume_pipeline
        from medical3d.spatial import SpatialGeometry

        prediction = np.zeros((6, 8, 8), dtype=np.uint8)
        prediction[1:5, 2:6, 2:6] = 1

        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir) / "export"
            report = run_volume_pipeline(
                prediction,
                output_dir=output_dir,
                geometry=SpatialGeometry.identity(prediction.shape),
                ground_truth=prediction.copy(),
                provenance={"test": "synthetic"},
            )
            manifest = json.loads(
                (output_dir / "manifest.json").read_text(encoding="utf-8")
            )

            for relative in [
                "mask_volume.npz",
                "mask_volume.nii.gz",
                "mesh.ply",
                "mesh.stl",
                "metrics.json",
                "manifest.json",
            ]:
                self.assertTrue((output_dir / relative).is_file(), relative)

        self.assertEqual(report["metrics"]["status"], "evaluated")
        self.assertEqual(report["metrics"]["global"]["dice"], 1.0)
        self.assertEqual(manifest["schema_version"], 1)
        self.assertEqual(manifest["volume"]["axis_order"], "zyx")
        self.assertEqual(len(manifest["volume"]["binary_sha256"]), 64)
        self.assertEqual(manifest["mask_series"]["file_count"], 6)
        self.assertEqual(len(manifest["mask_series"]["sha256"]), 64)
        self.assertGreater(manifest["mesh"]["faces"], 0)
        self.assertIn("sha256", manifest["artifacts"]["mesh.ply"])

    def test_path_pipeline_records_prediction_and_ground_truth_checksums(self):
        from medical3d.pipeline import run_pipeline_from_paths

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            prediction_dir = root / "prediction"
            ground_truth_dir = root / "ground_truth"
            prediction_dir.mkdir()
            ground_truth_dir.mkdir()
            for index in range(3):
                mask = np.zeros((8, 8), dtype=np.uint8)
                mask[2:6, 2:6] = 255
                Image.fromarray(mask).save(prediction_dir / f"out_{index:04d}.png")
                Image.fromarray(mask).save(ground_truth_dir / f"out_{index:04d}.png")

            report = run_pipeline_from_paths(
                mask_source=prediction_dir,
                ground_truth_source=ground_truth_dir,
                output_dir=root / "output",
            )

        provenance = report["manifest"]["provenance"]
        self.assertEqual(len(provenance["mask_source_sha256"]), 64)
        self.assertEqual(len(provenance["ground_truth_source_sha256"]), 64)
        self.assertNotIn(str(root), json.dumps(provenance))

    def test_path_pipeline_preserves_prediction_nifti_affine_without_dicom(self):
        import nibabel as nib

        from medical3d.pipeline import run_pipeline_from_paths

        volume_xyz = np.zeros((8, 9, 6), dtype=np.uint8)
        volume_xyz[2:6, 2:7, 1:5] = 1
        affine_ras = np.array(
            [
                [0.7, 0.0, 0.0, -10.0],
                [0.0, 0.8, 0.0, -20.0],
                [0.0, 0.0, 2.0, 30.0],
                [0.0, 0.0, 0.0, 1.0],
            ]
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "prediction.nii.gz"
            nib.save(nib.Nifti1Image(volume_xyz, affine_ras), str(source))

            report = run_pipeline_from_paths(
                mask_source=source,
                output_dir=root / "output",
            )

        spatial = report["manifest"]["spatial"]
        np.testing.assert_allclose(spatial["affine_ras"], affine_ras)
        self.assertEqual(spatial["source"], "volume_affine")
        self.assertEqual(spatial["status"], "available")
        self.assertEqual(report["manifest"]["mesh"]["coordinate_system"], "DICOM_LPS")

    def test_pipeline_rejects_nonempty_existing_mask_output(self):
        from medical3d.pipeline import run_volume_pipeline

        first = np.zeros((3, 8, 8), dtype=np.uint8)
        first[:, 2:6, 2:6] = 1
        second = first[:2]

        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir) / "export"
            run_volume_pipeline(first, output_dir=output_dir)

            with self.assertRaisesRegex(ValueError, "mask output.*not empty"):
                run_volume_pipeline(second, output_dir=output_dir)

    def test_pipeline_marks_missing_ground_truth_without_scores(self):
        from medical3d.pipeline import run_volume_pipeline

        prediction = np.zeros((3, 4, 5), dtype=np.uint8)
        prediction[1, 1:3, 1:4] = 1

        with tempfile.TemporaryDirectory() as temp_dir:
            report = run_volume_pipeline(
                prediction,
                output_dir=Path(temp_dir),
                ground_truth=None,
            )

        self.assertEqual(report["metrics"]["status"], "ground_truth_missing")
        self.assertNotIn("global", report["metrics"])


class PipelineCliTests(unittest.TestCase):
    def test_cli_reports_expected_input_errors_without_traceback(self):
        from medical_segmentation_pipeline import main

        with tempfile.TemporaryDirectory() as temp_dir:
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                exit_code = main(["--mask-dir", temp_dir])

        message = stderr.getvalue()
        self.assertEqual(exit_code, 2)
        self.assertIn("error: No mask files", message)
        self.assertNotIn("Traceback", message)


if __name__ == "__main__":
    unittest.main()
