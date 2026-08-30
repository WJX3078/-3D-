import importlib.util
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def load_module(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ReproducibleWorkflowTests(unittest.TestCase):
    def test_workflow_paths_resolve_current_project_root(self):
        paths = load_module(PROJECT_ROOT / "workflow_paths.py")

        self.assertEqual(paths.PROJECT_ROOT, PROJECT_ROOT)
        self.assertEqual(paths.CT_IMAGES_DIR, PROJECT_ROOT / "CT图像")
        self.assertEqual(paths.SAM2_ROOT, PROJECT_ROOT / "sam2-weight_map")
        self.assertEqual(
            paths.SAM2_CT_VIDEO,
            PROJECT_ROOT / "sam2-weight_map/demo/data/gallery/ct_bone.mp4",
        )
        self.assertEqual(
            paths.PROCESSED_CT_VIDEO,
            PROJECT_ROOT / "output/processed/ct_bone.mp4",
        )
        self.assertEqual(
            paths.LIGHT_POINTCLOUD,
            PROJECT_ROOT / "output/processed/point_cloud.ply",
        )

    def test_workflow_paths_can_be_built_with_runtime_overrides(self):
        paths = load_module(PROJECT_ROOT / "workflow_paths.py")

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            data_root = temp_path / "ct_pngs"
            output_root = temp_path / "demo_output"
            checkpoint = temp_path / "checkpoint_390.pt"

            runtime_paths = paths.build_paths(
                data_root=data_root,
                output_root=output_root,
                checkpoint_path=checkpoint,
            )

        self.assertEqual(runtime_paths.CT_IMAGES_DIR, data_root)
        self.assertEqual(runtime_paths.OUTPUT_DIR, output_root)
        self.assertEqual(runtime_paths.PROCESSED_OUTPUT_DIR, output_root / "processed")
        self.assertEqual(runtime_paths.PROCESSED_CT_VIDEO, output_root / "processed/ct_bone.mp4")
        self.assertEqual(runtime_paths.LIGHT_POINTCLOUD, output_root / "processed/point_cloud.ply")
        self.assertEqual(runtime_paths.ROOT_CHECKPOINT_390, checkpoint)

    def test_executable_scripts_do_not_reference_copied_trae_path(self):
        scripts = [
            "3D点云转mesh网格_轻量版.py",
            "3D点云转mesh网格_简化版.py",
            "3D点云转mesh网格_适配PNG.py",
            "convert_ct_to_video.py",
            "complete_workflow_demo.py",
            "run_sam2_backend.py",
            "start_sam2_backend.sh",
            "start_complete_demo.sh",
            "支持手动划分修改的操作/pointcloud_masking_final.py",
            "支持手动划分修改的操作/pointcloud_processor_simple.py",
            "支持手动划分修改的操作/test_pointcloud.py",
        ]

        for script in scripts:
            text = (PROJECT_ROOT / script).read_text(encoding="utf-8")
            self.assertNotIn("/Users/bytedance/Desktop/TRAE", text, script)

    def test_reproducible_workflow_entrypoint_exists_and_declares_stages(self):
        workflow = load_module(PROJECT_ROOT / "run_reproducible_workflow.py")

        self.assertTrue(callable(workflow.main))
        self.assertEqual(
            workflow.STAGES,
            (
                "validate_inputs",
                "sync_checkpoint",
                "convert_ct_video",
                "generate_pointcloud",
                "sync_video_to_gallery",
                "build_frontend",
                "smoke_test_backend",
            ),
        )

    def test_cli_accepts_path_and_port_overrides(self):
        workflow = load_module(PROJECT_ROOT / "run_reproducible_workflow.py")

        args = workflow.parse_args(
            [
                "--data-root",
                "/tmp/ct_pngs",
                "--checkpoint-path",
                "/tmp/checkpoint_390.pt",
                "--output-root",
                "/tmp/medical3d-output",
                "--backend-port",
                "8123",
                "--frontend-port",
                "8122",
                "--skip-frontend-build",
                "--skip-backend-smoke",
            ]
        )

        self.assertEqual(Path(args.data_root), Path("/tmp/ct_pngs"))
        self.assertEqual(Path(args.checkpoint_path), Path("/tmp/checkpoint_390.pt"))
        self.assertEqual(Path(args.output_root), Path("/tmp/medical3d-output"))
        self.assertEqual(args.backend_port, 8123)
        self.assertEqual(args.frontend_port, 8122)
        self.assertEqual(args.api_url, "http://localhost:8123")

    def test_manifest_records_parameters_outputs_and_checksums(self):
        workflow = load_module(PROJECT_ROOT / "run_reproducible_workflow.py")
        paths = load_module(PROJECT_ROOT / "workflow_paths.py")

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            data_root = temp_path / "ct_pngs"
            output_root = temp_path / "output"
            data_root.mkdir()
            (data_root / "out_0000.png").write_bytes(b"png-a")
            (data_root / "out_0001.png").write_bytes(b"png-b")
            runtime_paths = paths.build_paths(data_root=data_root, output_root=output_root)
            runtime_paths.PROCESSED_OUTPUT_DIR.mkdir(parents=True)
            runtime_paths.PROCESSED_CT_VIDEO.write_bytes(b"video")
            runtime_paths.LIGHT_POINTCLOUD.write_bytes(b"pointcloud")

            manifest = workflow.build_manifest(
                runtime_paths,
                results={"validate_inputs": {"ct_image_count": 2}},
                parameters={"video_frames": 2, "backend_port": 8123},
            )

        expected_video_sha = hashlib.sha256(b"video").hexdigest()
        expected_pointcloud_sha = hashlib.sha256(b"pointcloud").hexdigest()
        self.assertEqual(manifest["parameters"]["backend_port"], 8123)
        self.assertEqual(manifest["inputs"]["ct_images"]["count"], 2)
        self.assertEqual(manifest["outputs"]["ct_video"]["sha256"], expected_video_sha)
        self.assertEqual(manifest["outputs"]["point_cloud"]["sha256"], expected_pointcloud_sha)

    def test_backend_smoke_script_checks_default_video_and_static_file(self):
        workflow = load_module(PROJECT_ROOT / "run_reproducible_workflow.py")

        script = workflow.backend_smoke_script("gallery/ct_bone.mp4")

        self.assertIn("defaultVideo", script)
        self.assertIn("client.get('/gallery/ct_bone.mp4')", script)
        self.assertIn("static video failed", script)

    def test_backend_loader_reads_video_dimensions_without_ffmpeg(self):
        import cv2
        import numpy as np

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            os.environ["DATA_PATH"] = str(temp_path / "backend_data")
            converter = load_module(PROJECT_ROOT / "convert_ct_to_video.py")
            server_dir = PROJECT_ROOT / "sam2-weight_map/demo/backend/server"
            if str(server_dir) not in sys.path:
                sys.path.insert(0, str(server_dir))
            from data import loader

            frame = np.full((64, 64, 3), 120, dtype=np.uint8)
            cv2.imwrite(str(temp_path / "out_0000.png"), frame)
            video_path = temp_path / "ct_bone.mp4"
            converter.convert_images_to_video(temp_path, video_path, num_frames=1, fps=8)

            original_which = loader.shutil.which
            loader.shutil.which = lambda _: None
            try:
                video = loader.get_video(video_path, temp_path)
            finally:
                loader.shutil.which = original_which

        self.assertEqual(video.width, 64)
        self.assertEqual(video.height, 64)

    def test_ct_video_converter_outputs_browser_compatible_h264(self):
        import cv2
        import numpy as np

        converter = load_module(PROJECT_ROOT / "convert_ct_to_video.py")

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            for index in range(2):
                frame = np.full((64, 64, 3), index * 80, dtype=np.uint8)
                cv2.imwrite(str(temp_path / f"out_{index:04d}.png"), frame)

            output_video = temp_path / "ct_bone.mp4"
            converter.convert_images_to_video(temp_path, output_video, num_frames=2, fps=8)

            cap = cv2.VideoCapture(str(output_video))
            try:
                fourcc = int(cap.get(cv2.CAP_PROP_FOURCC))
                codec = "".join(chr((fourcc >> 8 * i) & 255) for i in range(4))
            finally:
                cap.release()

        self.assertEqual(codec.lower(), "h264")

    def test_backend_launcher_allows_default_video_override(self):
        script = (PROJECT_ROOT / "start_sam2_backend.sh").read_text(encoding="utf-8")

        self.assertIn(
            'export DEFAULT_VIDEO_PATH="${DEFAULT_VIDEO_PATH:-gallery/ct_bone.mp4}"',
            script,
        )

    def test_start_complete_demo_accepts_ports_and_checks_port_conflicts(self):
        script = (PROJECT_ROOT / "start_complete_demo.sh").read_text(encoding="utf-8")

        self.assertIn("--backend-port", script)
        self.assertIn("--frontend-port", script)
        self.assertIn("lsof -tiTCP", script)
        self.assertIn("端口已被占用", script)

    def test_start_complete_demo_forwards_output_root_to_interactive_exports(self):
        script = (PROJECT_ROOT / "start_complete_demo.sh").read_text(encoding="utf-8")

        self.assertIn(
            'SEGMENTATION_EXPORTS_PATH="$OUTPUT_ROOT/segmentations"',
            script,
        )

    def test_frontend_references_existing_public_font(self):
        expected_font = "/fonts/Inter-VariableFont_opsz,wght.ttf"
        app_scss = (
            PROJECT_ROOT / "sam2-weight_map/demo/frontend/src/assets/scss/App.scss"
        ).read_text(encoding="utf-8")
        video_worker = (
            PROJECT_ROOT
            / "sam2-weight_map/demo/frontend/src/common/components/video/VideoWorkerContext.ts"
        ).read_text(encoding="utf-8")

        self.assertIn(expected_font, app_scss)
        self.assertIn(expected_font, video_worker)
        self.assertNotIn("/fonts/Inter-VariableFont.ttf", app_scss)
        self.assertNotIn("/fonts/Inter-VariableFont.ttf", video_worker)

    def test_vite_uses_debug_labels_only_in_development(self):
        vite_config = (
            PROJECT_ROOT / "sam2-weight_map/demo/frontend/vite.config.ts"
        ).read_text(encoding="utf-8")

        self.assertIn("mode === 'development'", vite_config)
        self.assertIn("developmentBabelPlugins", vite_config)
        self.assertIn("manualChunks", vite_config)
        self.assertIn("chunkSizeWarningLimit", vite_config)

    def test_replace_effect_uses_public_icon_urls_to_avoid_duplicate_asset_emits(self):
        replace_effect = (
            PROJECT_ROOT
            / "sam2-weight_map/demo/frontend/src/common/components/video/effects/ReplaceGLEffect.ts"
        ).read_text(encoding="utf-8")

        self.assertNotIn("@/assets/icons", replace_effect)
        for icon in ["/icons/angery.png", "/icons/heart.png", "/icons/whistle.png"]:
            self.assertIn(icon, replace_effect)

    def test_requirements_file_documents_python_runtime_dependencies(self):
        requirements = (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8")

        for dependency in ["av", "opencv-python", "open3d", "Pillow", "numpy", "peft"]:
            self.assertIn(dependency, requirements)

    def test_project_gitignore_excludes_heavy_generated_and_sensitive_files(self):
        gitignore = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")

        for pattern in [
            ".DS_Store",
            "__MACOSX/",
            "node_modules/",
            "output/",
            "outputs/",
            "*.zip",
            "*.pt",
            "today_messages.json",
            "p2p_messages.json",
        ]:
            self.assertIn(pattern, gitignore)

    def test_root_package_metadata_uses_project_name(self):
        package_json = (PROJECT_ROOT / "package.json").read_text(encoding="utf-8")
        package_lock = (PROJECT_ROOT / "package-lock.json").read_text(encoding="utf-8")

        self.assertIn('"name": "medical3d-workflow-demo"', package_json)
        self.assertIn('"name": "medical3d-workflow-demo"', package_lock)
        self.assertNotIn('"name": "TRAE"', package_lock)


if __name__ == "__main__":
    unittest.main()
