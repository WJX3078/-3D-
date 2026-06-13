#!/usr/bin/env python3
import argparse
import hashlib
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

import workflow_paths as paths


DEFAULT_VIDEO_PATH = "gallery/ct_bone.mp4"

STAGES = (
    "validate_inputs",
    "sync_checkpoint",
    "convert_ct_video",
    "generate_pointcloud",
    "sync_video_to_gallery",
    "build_frontend",
    "smoke_test_backend",
)


def load_local_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    if spec.loader is None:
        raise RuntimeError(f"Cannot load module from {path}")
    spec.loader.exec_module(module)
    return module


def file_sha256(path: Path) -> Optional[str]:
    if not path.exists() or not path.is_file():
        return None

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_record(workflow_paths: paths.WorkflowPaths, path: Path) -> Dict[str, Any]:
    record: Dict[str, Any] = {
        "path": workflow_paths.display_path(path),
        "exists": path.exists(),
    }
    if path.exists() and path.is_file():
        record["size_bytes"] = path.stat().st_size
        record["sha256"] = file_sha256(path)
    return record


def ct_images_record(workflow_paths: paths.WorkflowPaths) -> Dict[str, Any]:
    image_files = sorted(workflow_paths.CT_IMAGES_DIR.glob("out_*.png"))
    record: Dict[str, Any] = {
        "path": workflow_paths.display_path(workflow_paths.CT_IMAGES_DIR),
        "count": len(image_files),
    }
    if image_files:
        record.update(
            {
                "first_image": workflow_paths.display_path(image_files[0]),
                "last_image": workflow_paths.display_path(image_files[-1]),
                "first_image_sha256": file_sha256(image_files[0]),
                "last_image_sha256": file_sha256(image_files[-1]),
            }
        )
    return record


def validate_inputs(workflow_paths: paths.WorkflowPaths) -> Dict[str, Any]:
    image_files = sorted(workflow_paths.CT_IMAGES_DIR.glob("out_*.png"))
    if not image_files:
        raise FileNotFoundError(f"No CT PNG files found in {workflow_paths.CT_IMAGES_DIR}")

    return {
        "ct_image_count": len(image_files),
        "first_image": workflow_paths.display_path(image_files[0]),
        "last_image": workflow_paths.display_path(image_files[-1]),
    }


def sync_checkpoint(workflow_paths: paths.WorkflowPaths) -> Dict[str, Any]:
    checkpoint = workflow_paths.SAM2_CHECKPOINT_390
    source = workflow_paths.ROOT_CHECKPOINT_390
    checkpoint.parent.mkdir(parents=True, exist_ok=True)

    copied = False
    if not checkpoint.exists():
        if not source.exists():
            raise FileNotFoundError(f"Missing checkpoint: {checkpoint} or {source}")
        shutil.copy2(source, checkpoint)
        copied = True

    duplicate_source_exists = False
    if source.exists():
        duplicate_source_exists = source.resolve() != checkpoint.resolve()

    return {
        "checkpoint": file_record(workflow_paths, checkpoint),
        "source": workflow_paths.display_path(source),
        "copied": copied,
        "duplicate_source_exists": duplicate_source_exists,
        "note": "The SAM2 backend uses sam2-weight_map/checkpoints/checkpoint_390.pt as the canonical runtime checkpoint.",
    }


def video_metadata(workflow_paths: paths.WorkflowPaths, video_path: Path) -> Dict[str, Any]:
    try:
        import cv2
    except ImportError:
        return file_record(workflow_paths, video_path)

    cap = cv2.VideoCapture(str(video_path))
    try:
        fourcc = int(cap.get(cv2.CAP_PROP_FOURCC))
        codec = "".join(chr((fourcc >> 8 * i) & 255) for i in range(4))
        return {
            **file_record(workflow_paths, video_path),
            "opened": bool(cap.isOpened()),
            "frames": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
            "fps": cap.get(cv2.CAP_PROP_FPS),
            "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "codec": codec,
        }
    finally:
        cap.release()


def convert_ct_video(
    workflow_paths: paths.WorkflowPaths,
    num_frames: int,
    fps: int,
) -> Dict[str, Any]:
    converter = load_local_module(
        "convert_ct_to_video", workflow_paths.PROJECT_ROOT / "convert_ct_to_video.py"
    )
    output = converter.convert_images_to_video(
        workflow_paths.CT_IMAGES_DIR,
        workflow_paths.PROCESSED_CT_VIDEO,
        num_frames=num_frames,
        fps=fps,
    )
    return video_metadata(workflow_paths, Path(output))


def generate_pointcloud(
    workflow_paths: paths.WorkflowPaths,
    num_slices: int,
    threshold: int,
    voxel_size: float,
) -> Dict[str, Any]:
    pointcloud = load_local_module(
        "pointcloud_light",
        workflow_paths.PROJECT_ROOT / "3D点云转mesh网格_轻量版.py",
    )
    volume = pointcloud.load_png_series(workflow_paths.CT_IMAGES_DIR, num_images=num_slices)
    pcd = pointcloud.extract_and_save_point_cloud(
        volume,
        threshold=threshold,
        output_dir=workflow_paths.PROCESSED_OUTPUT_DIR,
        voxel_size=voxel_size,
        output_filename=workflow_paths.LIGHT_POINTCLOUD.name,
    )
    if pcd is None:
        raise RuntimeError("Point cloud generation produced no points")

    return {
        "pointcloud": file_record(workflow_paths, workflow_paths.LIGHT_POINTCLOUD),
        "points": len(pcd.points),
        "threshold": threshold,
        "slices": num_slices,
        "voxel_size": voxel_size,
    }


def sync_video_to_gallery(workflow_paths: paths.WorkflowPaths) -> Dict[str, Any]:
    source = workflow_paths.PROCESSED_CT_VIDEO
    destination = workflow_paths.SAM2_CT_VIDEO
    if not source.exists():
        raise FileNotFoundError(f"Missing processed CT video: {source}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    copied = source.resolve() != destination.resolve()
    if copied:
        shutil.copy2(source, destination)

    return {
        "source": file_record(workflow_paths, source),
        "destination": file_record(workflow_paths, destination),
        "default_video_path": DEFAULT_VIDEO_PATH,
        "copied": copied,
    }


def build_frontend(
    workflow_paths: paths.WorkflowPaths,
    api_url: str,
    frontend_port: int,
    skip: bool,
) -> Dict[str, Any]:
    if skip:
        return {"skipped": True, "api_url": api_url, "frontend_port": frontend_port}

    env = os.environ.copy()
    env["VITE_API_URL"] = api_url
    subprocess.run(
        ["npm", "run", "build"],
        cwd=workflow_paths.SAM2_FRONTEND_DIR,
        env=env,
        check=True,
    )
    return {
        "dist": workflow_paths.display_path(workflow_paths.SAM2_FRONTEND_DIR / "dist"),
        "api_url": api_url,
        "frontend_port": frontend_port,
    }


def backend_smoke_script(default_video_path: str) -> str:
    static_url = "/" + default_video_path
    return f"""
from app import app
with app.test_client() as client:
    response = client.get('/healthy')
    if response.status_code != 200 or response.data.decode() != 'OK':
        raise SystemExit(f'healthy failed: {{response.status_code}} {{response.data!r}}')
    response = client.post('/graphql', json={{'query': 'query {{ defaultVideo {{ path width height }} }}'}})
    if response.status_code != 200:
        raise SystemExit(f'graphql failed: {{response.status_code}} {{response.data!r}}')
    payload = response.get_json()
    video = payload['data']['defaultVideo']
    if video['path'] != '{default_video_path}':
        raise SystemExit(f'unexpected default video: {{video!r}}')
    response = client.get('{static_url}')
    if response.status_code != 200 or not response.data:
        raise SystemExit(f'static video failed: {{response.status_code}} bytes={{len(response.data)}}')
    print(f"healthy=OK default_video={{video['path']}} size={{video['width']}}x{{video['height']}} static_bytes={{len(response.data)}}")
"""


def smoke_test_backend(
    workflow_paths: paths.WorkflowPaths,
    api_url: str,
    skip: bool,
) -> Dict[str, Any]:
    if skip:
        return {"skipped": True, "api_url": api_url}

    env = os.environ.copy()
    env.update(
        {
            "APP_ROOT": str(workflow_paths.SAM2_ROOT),
            "PYTHONPATH": os.pathsep.join(
                [
                    str(workflow_paths.SAM2_ROOT),
                    str(workflow_paths.SAM2_BACKEND_SERVER_DIR),
                    env.get("PYTHONPATH", ""),
                ]
            ),
            "DATA_PATH": str(workflow_paths.SAM2_DATA_DIR),
            "MODEL_SIZE": "custom",
            "DEFAULT_VIDEO_PATH": DEFAULT_VIDEO_PATH,
            "API_URL": api_url,
            "PYTORCH_ENABLE_MPS_FALLBACK": "1",
        }
    )

    result = subprocess.run(
        [sys.executable, "-c", backend_smoke_script(DEFAULT_VIDEO_PATH)],
        cwd=workflow_paths.SAM2_BACKEND_SERVER_DIR,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    return {"stdout": result.stdout.strip(), "api_url": api_url}


def workflow_parameters(args: argparse.Namespace) -> Dict[str, Any]:
    return {
        "data_root": str(args.data_root),
        "checkpoint_path": str(args.checkpoint_path) if args.checkpoint_path else None,
        "output_root": str(args.output_root),
        "video_frames": args.video_frames,
        "video_fps": args.video_fps,
        "pointcloud_slices": args.pointcloud_slices,
        "pointcloud_threshold": args.pointcloud_threshold,
        "pointcloud_voxel_size": args.pointcloud_voxel_size,
        "backend_port": args.backend_port,
        "frontend_port": args.frontend_port,
        "api_url": args.api_url,
        "skip_frontend_build": args.skip_frontend_build,
        "skip_backend_smoke": args.skip_backend_smoke,
    }


def build_manifest(
    workflow_paths: paths.WorkflowPaths,
    *,
    results: Dict[str, Any],
    parameters: Dict[str, Any],
) -> Dict[str, Any]:
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "project_root": str(workflow_paths.PROJECT_ROOT),
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
        },
        "parameters": parameters,
        "inputs": {
            "ct_images": ct_images_record(workflow_paths),
            "checkpoint": file_record(workflow_paths, workflow_paths.SAM2_CHECKPOINT_390),
        },
        "outputs": {
            "ct_video": file_record(workflow_paths, workflow_paths.PROCESSED_CT_VIDEO),
            "sam2_gallery_video": file_record(workflow_paths, workflow_paths.SAM2_CT_VIDEO),
            "point_cloud": file_record(workflow_paths, workflow_paths.LIGHT_POINTCLOUD),
            "mesh": file_record(workflow_paths, workflow_paths.MESH_OUTPUT),
        },
        "stages": results,
    }


def write_summary(
    workflow_paths: paths.WorkflowPaths,
    manifest: Dict[str, Any],
) -> None:
    workflow_paths.REPORTS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ct_images = manifest["inputs"]["ct_images"]
    ct_video = manifest["outputs"]["ct_video"]
    point_cloud = manifest["outputs"]["point_cloud"]
    summary = f"""# Workflow Summary

Generated at: {manifest["generated_at"]}

## Inputs

- CT images: {ct_images["path"]} ({ct_images["count"]} PNG slices)
- Checkpoint: {manifest["inputs"]["checkpoint"]["path"]}

## Outputs

- Browser video: {ct_video["path"]}
- SAM2 gallery video: {manifest["outputs"]["sam2_gallery_video"]["path"]}
- Point cloud: {point_cloud["path"]}
- Manifest: {workflow_paths.display_path(workflow_paths.WORKFLOW_MANIFEST)}

## Demo Ports

- Backend: {manifest["parameters"]["api_url"]}
- Frontend: http://localhost:{manifest["parameters"]["frontend_port"]}
"""
    workflow_paths.WORKFLOW_SUMMARY.write_text(summary, encoding="utf-8")


def write_manifest(
    workflow_paths: paths.WorkflowPaths,
    results: Dict[str, Any],
    parameters: Dict[str, Any],
) -> None:
    workflow_paths.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = build_manifest(workflow_paths, results=results, parameters=parameters)
    workflow_paths.WORKFLOW_MANIFEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    write_summary(workflow_paths, manifest)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Rebuild the reproducible 3D medical image segmentation demo workflow."
    )
    parser.add_argument("--data-root", default=str(paths.CT_IMAGES_DIR))
    parser.add_argument("--checkpoint-path")
    parser.add_argument("--output-root", default=str(paths.OUTPUT_DIR))
    parser.add_argument("--video-frames", type=int, default=150)
    parser.add_argument("--video-fps", type=int, default=8)
    parser.add_argument("--pointcloud-slices", type=int, default=50)
    parser.add_argument("--pointcloud-threshold", type=int, default=80)
    parser.add_argument("--pointcloud-voxel-size", type=float, default=3.0)
    parser.add_argument("--backend-port", type=int, default=7263)
    parser.add_argument("--frontend-port", type=int, default=7262)
    parser.add_argument("--api-url")
    parser.add_argument("--skip-frontend-build", action="store_true")
    parser.add_argument("--skip-backend-smoke", action="store_true")
    args = parser.parse_args(argv)
    if args.api_url is None:
        args.api_url = f"http://localhost:{args.backend_port}"
    return args


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    workflow_paths = paths.build_paths(
        data_root=args.data_root,
        output_root=args.output_root,
        checkpoint_path=args.checkpoint_path,
    )
    results: Dict[str, Any] = {}

    stage_functions = {
        "validate_inputs": lambda: validate_inputs(workflow_paths),
        "sync_checkpoint": lambda: sync_checkpoint(workflow_paths),
        "convert_ct_video": lambda: convert_ct_video(
            workflow_paths,
            args.video_frames,
            args.video_fps,
        ),
        "generate_pointcloud": lambda: generate_pointcloud(
            workflow_paths,
            args.pointcloud_slices,
            args.pointcloud_threshold,
            args.pointcloud_voxel_size,
        ),
        "sync_video_to_gallery": lambda: sync_video_to_gallery(workflow_paths),
        "build_frontend": lambda: build_frontend(
            workflow_paths,
            args.api_url,
            args.frontend_port,
            args.skip_frontend_build,
        ),
        "smoke_test_backend": lambda: smoke_test_backend(
            workflow_paths,
            args.api_url,
            args.skip_backend_smoke,
        ),
    }

    for stage in STAGES:
        print(f"\n[{stage}]")
        results[stage] = stage_functions[stage]()
        print(json.dumps(results[stage], ensure_ascii=False, indent=2))

    write_manifest(workflow_paths, results, workflow_parameters(args))
    print(f"\nManifest: {workflow_paths.display_path(workflow_paths.WORKFLOW_MANIFEST)}")
    print(f"Summary: {workflow_paths.display_path(workflow_paths.WORKFLOW_SUMMARY)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
