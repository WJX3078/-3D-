from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union


PathLike = Union[str, Path]


@dataclass(frozen=True)
class WorkflowPaths:
    PROJECT_ROOT: Path
    CT_IMAGES_DIR: Path
    PREDICTIONS_DIR: Path
    OUTPUT_DIR: Path
    OUTPUT_CT_DIR: Path
    OUTPUT_CT_LIGHT_DIR: Path
    PROCESSED_OUTPUT_DIR: Path
    REPORTS_OUTPUT_DIR: Path
    SAM2_ROOT: Path
    SAM2_FRONTEND_DIR: Path
    SAM2_BACKEND_SERVER_DIR: Path
    SAM2_DATA_DIR: Path
    SAM2_GALLERY_DIR: Path
    SAM2_CT_VIDEO: Path
    SAM2_CHECKPOINT_390: Path
    ROOT_CHECKPOINT_390: Path
    PROCESSED_CT_VIDEO: Path
    LIGHT_POINTCLOUD: Path
    MESH_OUTPUT: Path
    RAW_POINTCLOUD: Path
    FUNSR_DATA_DIR: Path
    WORKFLOW_MANIFEST: Path
    WORKFLOW_SUMMARY: Path

    def display_path(self, path: PathLike) -> str:
        path = Path(path)
        try:
            return str(path.relative_to(self.PROJECT_ROOT))
        except ValueError:
            return str(path)


PROJECT_ROOT = Path(__file__).resolve().parent


def _resolve_under_project(project_root: Path, value: Optional[PathLike], default: Path) -> Path:
    if value is None:
        return default
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = project_root / path
    return path


def build_paths(
    *,
    project_root: PathLike = PROJECT_ROOT,
    data_root: Optional[PathLike] = None,
    output_root: Optional[PathLike] = None,
    checkpoint_path: Optional[PathLike] = None,
) -> WorkflowPaths:
    project_root = Path(project_root).expanduser().resolve()
    output_dir = _resolve_under_project(project_root, output_root, project_root / "output")
    processed_output_dir = output_dir / "processed"
    reports_output_dir = output_dir / "reports"
    sam2_root = project_root / "sam2-weight_map"
    sam2_data_dir = sam2_root / "demo" / "data"

    return WorkflowPaths(
        PROJECT_ROOT=project_root,
        CT_IMAGES_DIR=_resolve_under_project(project_root, data_root, project_root / "CT图像"),
        PREDICTIONS_DIR=project_root / "predictions",
        OUTPUT_DIR=output_dir,
        OUTPUT_CT_DIR=project_root / "output_ct",
        OUTPUT_CT_LIGHT_DIR=project_root / "output_ct_light",
        PROCESSED_OUTPUT_DIR=processed_output_dir,
        REPORTS_OUTPUT_DIR=reports_output_dir,
        SAM2_ROOT=sam2_root,
        SAM2_FRONTEND_DIR=sam2_root / "demo" / "frontend",
        SAM2_BACKEND_SERVER_DIR=sam2_root / "demo" / "backend" / "server",
        SAM2_DATA_DIR=sam2_data_dir,
        SAM2_GALLERY_DIR=sam2_data_dir / "gallery",
        SAM2_CT_VIDEO=sam2_data_dir / "gallery" / "ct_bone.mp4",
        SAM2_CHECKPOINT_390=sam2_root / "checkpoints" / "checkpoint_390.pt",
        ROOT_CHECKPOINT_390=_resolve_under_project(
            project_root,
            checkpoint_path,
            project_root / "checkpoint_390.pt",
        ),
        PROCESSED_CT_VIDEO=processed_output_dir / "ct_bone.mp4",
        LIGHT_POINTCLOUD=processed_output_dir / "point_cloud.ply",
        MESH_OUTPUT=processed_output_dir / "mesh.ply",
        RAW_POINTCLOUD=output_dir / "bone_pointcloud_raw.ply",
        FUNSR_DATA_DIR=project_root / "FUNSR" / "FUNSR" / "data",
        WORKFLOW_MANIFEST=output_dir / "workflow_manifest.json",
        WORKFLOW_SUMMARY=reports_output_dir / "workflow_summary.md",
    )


DEFAULT_PATHS = build_paths()

CT_IMAGES_DIR = DEFAULT_PATHS.CT_IMAGES_DIR
PREDICTIONS_DIR = DEFAULT_PATHS.PREDICTIONS_DIR
OUTPUT_DIR = DEFAULT_PATHS.OUTPUT_DIR
OUTPUT_CT_DIR = DEFAULT_PATHS.OUTPUT_CT_DIR
OUTPUT_CT_LIGHT_DIR = DEFAULT_PATHS.OUTPUT_CT_LIGHT_DIR
PROCESSED_OUTPUT_DIR = DEFAULT_PATHS.PROCESSED_OUTPUT_DIR
REPORTS_OUTPUT_DIR = DEFAULT_PATHS.REPORTS_OUTPUT_DIR
SAM2_ROOT = DEFAULT_PATHS.SAM2_ROOT
SAM2_FRONTEND_DIR = DEFAULT_PATHS.SAM2_FRONTEND_DIR
SAM2_BACKEND_SERVER_DIR = DEFAULT_PATHS.SAM2_BACKEND_SERVER_DIR
SAM2_DATA_DIR = DEFAULT_PATHS.SAM2_DATA_DIR
SAM2_GALLERY_DIR = DEFAULT_PATHS.SAM2_GALLERY_DIR
SAM2_CT_VIDEO = DEFAULT_PATHS.SAM2_CT_VIDEO
SAM2_CHECKPOINT_390 = DEFAULT_PATHS.SAM2_CHECKPOINT_390
ROOT_CHECKPOINT_390 = DEFAULT_PATHS.ROOT_CHECKPOINT_390
PROCESSED_CT_VIDEO = DEFAULT_PATHS.PROCESSED_CT_VIDEO
LIGHT_POINTCLOUD = DEFAULT_PATHS.LIGHT_POINTCLOUD
MESH_OUTPUT = DEFAULT_PATHS.MESH_OUTPUT
RAW_POINTCLOUD = DEFAULT_PATHS.RAW_POINTCLOUD
FUNSR_DATA_DIR = DEFAULT_PATHS.FUNSR_DATA_DIR
WORKFLOW_MANIFEST = DEFAULT_PATHS.WORKFLOW_MANIFEST
WORKFLOW_SUMMARY = DEFAULT_PATHS.WORKFLOW_SUMMARY


def display_path(path: PathLike) -> str:
    return DEFAULT_PATHS.display_path(path)
