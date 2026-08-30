from __future__ import annotations

import importlib
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, Iterable


DEFAULT_DEPENDENCIES = ("nibabel", "mcubes", "pydicom", "pycocotools")


def _check(ok: bool, message: str, remediation: str, **details: Any) -> Dict[str, Any]:
    return {
        "ok": bool(ok),
        "message": message,
        "remediation": remediation,
        **details,
    }


def _probe_writable(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=str(path), prefix=".ready-", delete=True):
        pass


def build_readiness_report(
    *,
    model_ready: bool,
    checkpoint_path: Path,
    default_video_path: Path,
    export_root: Path,
    min_free_bytes: int,
    dependencies: Iterable[str] = DEFAULT_DEPENDENCIES,
    disk_usage: Callable[[Path], Any] = shutil.disk_usage,
    import_module: Callable[[str], Any] = importlib.import_module,
    write_probe: Callable[[Path], None] = _probe_writable,
) -> Dict[str, Any]:
    checkpoint_path = Path(checkpoint_path)
    default_video_path = Path(default_video_path)
    export_root = Path(export_root)
    checks: Dict[str, Dict[str, Any]] = {}

    checks["model"] = _check(
        model_ready,
        "SAM2 model is initialized" if model_ready else "SAM2 model is not initialized",
        "Restart the backend and inspect the model-loading error.",
    )

    checkpoint_ok = checkpoint_path.is_file() and os.access(checkpoint_path, os.R_OK)
    checks["checkpoint"] = _check(
        checkpoint_ok,
        "Checkpoint is readable" if checkpoint_ok else "Checkpoint is missing or unreadable",
        "Set SAM2_CHECKPOINT_NAME to a readable checkpoint in APP_ROOT/checkpoints.",
        path=str(checkpoint_path),
    )

    video_ok = default_video_path.is_file() and os.access(default_video_path, os.R_OK)
    checks["default_video"] = _check(
        video_ok,
        "Default gallery video is readable" if video_ok else "Default gallery video is missing or unreadable",
        "Set DEFAULT_VIDEO_PATH to an existing file under DATA_PATH.",
        path=str(default_video_path),
    )

    export_error = None
    try:
        write_probe(export_root)
        export_ok = True
    except (OSError, PermissionError) as exc:
        export_ok = False
        export_error = str(exc)
    checks["export_root"] = _check(
        export_ok,
        "Export directory is writable" if export_ok else "Export directory is not writable",
        "Create SEGMENTATION_EXPORTS_PATH and grant the current user write access.",
        path=str(export_root),
        error=export_error,
    )

    free_bytes = 0
    disk_error = None
    try:
        probe_path = export_root if export_root.exists() else export_root.parent
        free_bytes = int(disk_usage(probe_path).free)
        disk_ok = free_bytes >= int(min_free_bytes)
    except OSError as exc:
        disk_ok = False
        disk_error = str(exc)
    checks["disk_space"] = _check(
        disk_ok,
        "Export disk has enough free space" if disk_ok else "Export disk space is below the configured minimum",
        "Free disk space or lower MIN_EXPORT_FREE_BYTES for a small controlled demo.",
        freeBytes=free_bytes,
        minimumBytes=int(min_free_bytes),
        error=disk_error,
    )

    missing = []
    dependency_errors = {}
    for dependency in dependencies:
        try:
            import_module(dependency)
        except Exception as exc:
            missing.append(dependency)
            dependency_errors[dependency] = str(exc)
    dependencies_ok = not missing
    checks["dependencies"] = _check(
        dependencies_ok,
        "Required export dependencies are importable" if dependencies_ok else "Required export dependencies are missing",
        "Install the pinned Python requirements before starting the demo.",
        missing=missing,
        errors=dependency_errors,
    )

    ready = all(check["ok"] for check in checks.values())
    return {
        "status": "ready" if ready else "not_ready",
        "ready": ready,
        "checks": checks,
    }
