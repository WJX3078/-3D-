import json
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SERVER_ROOT = PROJECT_ROOT / "sam2-weight_map/demo/backend/server"
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))


class ProjectStatusTests(unittest.TestCase):
    def test_status_combines_registry_manifest_and_runtime_without_absolute_paths(self):
        from project_status import build_project_status

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            checkpoints = root / "checkpoints"
            checkpoints.mkdir()
            (checkpoints / "checkpoint_390.pt").write_bytes(b"checkpoint-390")

            registry = root / "model_registry.json"
            registry.write_text(
                json.dumps(
                    {
                        "schemaVersion": 1,
                        "models": [
                            {
                                "id": "checkpoint-390",
                                "label": "Checkpoint 390",
                                "filename": "checkpoint_390.pt",
                                "snapshot": 390,
                                "sha256": "hash-390",
                                "role": "default",
                                "architecture": "SAM 2.1 Hiera Large",
                                "adapter": {"type": "PEFT LoRA", "rank": 8},
                                "training": {"trainSteps": 249264, "validationSteps": 0},
                            },
                            {
                                "id": "checkpoint-400",
                                "label": "Checkpoint 400",
                                "filename": "checkpoint_400.pt",
                                "snapshot": 400,
                                "sha256": "hash-400",
                                "role": "candidate",
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )

            manifest = root / "workflow_manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "generated_at": "2026-06-09T16:39:25",
                        "inputs": {"ct_images": {"count": 383}},
                        "outputs": {
                            "ct_video": {"exists": True},
                            "point_cloud": {"exists": True},
                            "mesh": {"exists": False},
                        },
                        "stages": {
                            "convert_ct_video": {
                                "frames": 150,
                                "fps": 8.0,
                                "codec": "h264",
                            },
                            "generate_pointcloud": {
                                "points": 37644,
                                "slices": 50,
                                "threshold": 80,
                            },
                        },
                    }
                ),
                encoding="utf-8",
            )

            status = build_project_status(
                checkpoints_dir=checkpoints,
                registry_path=registry,
                manifest_path=manifest,
                active_checkpoint="checkpoint_390.pt",
                device="mps",
                model_size="custom",
            )

        self.assertEqual(status["service"]["status"], "ready")
        self.assertEqual(status["service"]["device"], "mps")
        self.assertEqual(status["activeCheckpoint"], "checkpoint_390.pt")
        self.assertTrue(status["models"][0]["available"])
        self.assertTrue(status["models"][0]["active"])
        self.assertEqual(status["models"][0]["adapterType"], "PEFT LoRA")
        self.assertEqual(status["models"][0]["loraRank"], 8)
        self.assertEqual(status["models"][0]["trainSteps"], 249264)
        self.assertFalse(status["models"][1]["available"])
        self.assertEqual(status["workflow"]["ctSlices"], 383)
        self.assertEqual(status["workflow"]["videoFrames"], 150)
        self.assertEqual(status["workflow"]["videoCodec"], "h264")
        self.assertEqual(status["workflow"]["pointCount"], 37644)
        self.assertTrue(status["artifacts"]["manifest"])
        self.assertTrue(status["artifacts"]["video"])
        self.assertTrue(status["artifacts"]["pointCloud"])
        self.assertFalse(status["artifacts"]["mesh"])
        self.assertNotIn(temp_dir, json.dumps(status))

    def test_status_falls_back_cleanly_when_registry_and_manifest_are_missing(self):
        from project_status import build_project_status

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            checkpoints = root / "checkpoints"
            checkpoints.mkdir()
            (checkpoints / "checkpoint_400.pt").write_bytes(b"400")

            status = build_project_status(
                checkpoints_dir=checkpoints,
                registry_path=root / "missing-registry.json",
                manifest_path=root / "missing-manifest.json",
                active_checkpoint="checkpoint_400.pt",
                device="cpu",
                model_size="custom",
            )

        self.assertEqual(len(status["models"]), 1)
        self.assertEqual(status["models"][0]["filename"], "checkpoint_400.pt")
        self.assertTrue(status["models"][0]["active"])
        self.assertIsNone(status["workflow"]["ctSlices"])
        self.assertFalse(status["artifacts"]["manifest"])


class CheckpointSelectionTests(unittest.TestCase):
    def test_app_config_reads_sanitized_checkpoint_name_from_environment(self):
        module_path = SERVER_ROOT / "app_conf.py"
        spec = importlib.util.spec_from_file_location("showcase_app_conf", module_path)
        module = importlib.util.module_from_spec(spec)
        self.assertIsNotNone(spec.loader)

        previous_app_root = os.environ.get("APP_ROOT")
        previous_checkpoint = os.environ.get("SAM2_CHECKPOINT_NAME")
        previous_data_path = os.environ.get("DATA_PATH")
        with tempfile.TemporaryDirectory() as temp_dir:
            os.environ["APP_ROOT"] = "/tmp/interview-sam2"
            os.environ["SAM2_CHECKPOINT_NAME"] = "../../checkpoint_400.pt"
            os.environ["DATA_PATH"] = str(Path(temp_dir) / "data")
            try:
                spec.loader.exec_module(module)
            finally:
                if previous_app_root is None:
                    os.environ.pop("APP_ROOT", None)
                else:
                    os.environ["APP_ROOT"] = previous_app_root
                if previous_checkpoint is None:
                    os.environ.pop("SAM2_CHECKPOINT_NAME", None)
                else:
                    os.environ["SAM2_CHECKPOINT_NAME"] = previous_checkpoint
                if previous_data_path is None:
                    os.environ.pop("DATA_PATH", None)
                else:
                    os.environ["DATA_PATH"] = previous_data_path

        self.assertEqual(module.SAM2_CHECKPOINT_NAME, "checkpoint_400.pt")
        self.assertEqual(
            module.CHECKPOINTS_PATH,
            Path("/tmp/interview-sam2/checkpoints"),
        )

    def test_predictor_uses_configured_custom_checkpoint(self):
        predictor = (SERVER_ROOT / "inference/predictor.py").read_text(
            encoding="utf-8"
        )

        self.assertIn("SAM2_CHECKPOINT_NAME", predictor)
        self.assertIn("build_sam2_video_predictor_with_lora", predictor)
        self.assertIn("builder = build_sam2_video_predictor_with_lora", predictor)
        self.assertNotIn('"checkpoints/checkpoint_390.pt"', predictor)

    def test_launchers_accept_and_forward_checkpoint_390_or_400(self):
        backend_script = (PROJECT_ROOT / "start_sam2_backend.sh").read_text(
            encoding="utf-8"
        )
        complete_script = (PROJECT_ROOT / "start_complete_demo.sh").read_text(
            encoding="utf-8"
        )

        for script in (backend_script, complete_script):
            self.assertIn("--active-checkpoint", script)
            self.assertIn("checkpoint_${ACTIVE_CHECKPOINT}.pt", script)
        self.assertIn("export SAM2_CHECKPOINT_NAME", backend_script)
        self.assertIn('--active-checkpoint "$ACTIVE_CHECKPOINT"', complete_script)


class FrontendShowcaseSourceTests(unittest.TestCase):
    def test_root_layout_mounts_project_showcase(self):
        root_layout = (
            PROJECT_ROOT
            / "sam2-weight_map/demo/frontend/src/layouts/RootLayout.tsx"
        ).read_text(encoding="utf-8")

        self.assertIn("ProjectShowcase", root_layout)
        self.assertIn("settings.videoAPIEndpoint", root_layout)

    def test_showcase_exposes_runtime_evidence_and_honest_boundaries(self):
        showcase_path = (
            PROJECT_ROOT
            / "sam2-weight_map/demo/frontend/src/showcase/ProjectShowcase.tsx"
        )
        status_client_path = (
            PROJECT_ROOT
            / "sam2-weight_map/demo/frontend/src/showcase/projectStatus.ts"
        )
        self.assertTrue(showcase_path.is_file(), showcase_path)
        self.assertTrue(status_client_path.is_file(), status_client_path)

        showcase = showcase_path.read_text(encoding="utf-8")
        status_client = status_client_path.read_text(encoding="utf-8")

        for label in [
            "工程证据",
            "模型权重",
            "能力边界",
            "Mask 驱动 Mesh",
            "LoRA r=",
        ]:
            self.assertIn(label, showcase)
        self.assertIn("/api/project-status", status_client)


if __name__ == "__main__":
    unittest.main()
