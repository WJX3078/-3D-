import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional


logger = logging.getLogger(__name__)


def _load_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return None
    except (OSError, json.JSONDecodeError) as error:
        logger.warning("Could not read project metadata %s: %s", path, error)
        return None

    return data if isinstance(data, dict) else None


def _nested(data: Dict[str, Any], *keys: str) -> Any:
    value: Any = data
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _fallback_model(filename: str) -> Dict[str, Any]:
    stem = Path(filename).stem
    snapshot_text = stem.removeprefix("checkpoint_")
    snapshot = int(snapshot_text) if snapshot_text.isdigit() else None
    return {
        "id": stem.replace("_", "-"),
        "label": f"Checkpoint {snapshot_text}" if snapshot else stem,
        "filename": Path(filename).name,
        "snapshot": snapshot,
        "sha256": None,
        "role": "active",
    }


def _model_status(
    checkpoints_dir: Path,
    model: Dict[str, Any],
    active_checkpoint: str,
) -> Dict[str, Any]:
    filename = Path(str(model.get("filename", ""))).name
    checkpoint_path = checkpoints_dir / filename
    available = bool(filename) and checkpoint_path.is_file()
    adapter = model.get("adapter") if isinstance(model.get("adapter"), dict) else {}
    training = (
        model.get("training") if isinstance(model.get("training"), dict) else {}
    )
    return {
        "id": str(model.get("id") or checkpoint_path.stem.replace("_", "-")),
        "label": str(model.get("label") or checkpoint_path.stem),
        "filename": filename,
        "snapshot": model.get("snapshot"),
        "role": str(model.get("role") or "candidate"),
        "architecture": model.get("architecture"),
        "adapterType": adapter.get("type"),
        "loraRank": adapter.get("rank"),
        "trainSteps": training.get("trainSteps"),
        "validationSteps": training.get("validationSteps"),
        "sha256": model.get("sha256"),
        "available": available,
        "active": filename == active_checkpoint,
        "sizeBytes": checkpoint_path.stat().st_size if available else None,
    }


def build_project_status(
    *,
    checkpoints_dir: Path,
    registry_path: Path,
    manifest_path: Path,
    active_checkpoint: str,
    device: str,
    model_size: str,
) -> Dict[str, Any]:
    active_checkpoint = Path(active_checkpoint).name
    registry = _load_json(registry_path) or {}
    registry_models = registry.get("models")
    models: List[Dict[str, Any]] = (
        [model for model in registry_models if isinstance(model, dict)]
        if isinstance(registry_models, list)
        else []
    )

    if not any(Path(str(model.get("filename", ""))).name == active_checkpoint for model in models):
        models.append(_fallback_model(active_checkpoint))

    manifest = _load_json(manifest_path) or {}
    outputs = manifest.get("outputs") if isinstance(manifest.get("outputs"), dict) else {}

    return {
        "service": {
            "status": "ready",
            "device": device,
            "modelSize": model_size,
        },
        "activeCheckpoint": active_checkpoint,
        "models": [
            _model_status(checkpoints_dir, model, active_checkpoint) for model in models
        ],
        "workflow": {
            "ctSlices": _nested(manifest, "inputs", "ct_images", "count"),
            "videoFrames": _nested(manifest, "stages", "convert_ct_video", "frames"),
            "videoFps": _nested(manifest, "stages", "convert_ct_video", "fps"),
            "videoCodec": _nested(manifest, "stages", "convert_ct_video", "codec"),
            "pointCount": _nested(manifest, "stages", "generate_pointcloud", "points"),
            "pointCloudSlices": _nested(
                manifest, "stages", "generate_pointcloud", "slices"
            ),
            "threshold": _nested(
                manifest, "stages", "generate_pointcloud", "threshold"
            ),
        },
        "artifacts": {
            "manifest": manifest_path.is_file(),
            "video": bool(_nested(outputs, "ct_video", "exists")),
            "pointCloud": bool(_nested(outputs, "point_cloud", "exists")),
            "mesh": bool(_nested(outputs, "mesh", "exists")),
        },
        "generatedAt": manifest.get("generated_at"),
    }
