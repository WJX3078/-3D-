# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

import hashlib
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator

from app_conf import (
    CHECKPOINTS_PATH,
    DATA_PATH,
    DEFAULT_VIDEO_PATH,
    DICOM_SERIES_PATH,
    EXPORT_JOB_RETENTION_SECONDS,
    EXPORT_RETENTION_SECONDS,
    GALLERY_PATH,
    GALLERY_PREFIX,
    MAX_ACTIVE_EXPORT_JOBS,
    MAX_RETAINED_EXPORTS,
    MIN_EXPORT_FREE_BYTES,
    MODEL_REGISTRY_PATH,
    MODEL_SIZE,
    POSTERS_PATH,
    POSTERS_PREFIX,
    SAM2_CHECKPOINT_NAME,
    SEGMENTATION_EXPORTS_PATH,
    UPLOADS_PATH,
    UPLOADS_PREFIX,
    WORKFLOW_MANIFEST_PATH,
)
from data.loader import preload_data
from data.schema import schema
from data.store import set_videos
from flask import Flask, jsonify, make_response, Request, request, Response, send_from_directory
from flask_cors import CORS
from inference.data_types import PropagateDataResponse, PropagateInVideoRequest
from inference.multipart import MultipartResponseBuilder
from inference.predictor import InferenceAPI
from medical3d.pipeline import run_volume_pipeline
from medical3d.spatial import SpatialGeometry, load_dicom_series
from project_status import build_project_status
from reliability.cleanup import cleanup_exports
from reliability.export_jobs import ExportJobManager, ExportQueueFull
from reliability.export_request import parse_export_request
from reliability.readiness import build_readiness_report
from strawberry.flask.views import GraphQLView

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

app = Flask(__name__)
cors = CORS(app, supports_credentials=True)

videos = preload_data()
set_videos(videos)

inference_api = InferenceAPI()
export_jobs = ExportJobManager(
    retention_seconds=EXPORT_JOB_RETENTION_SECONDS,
    max_active_jobs=MAX_ACTIVE_EXPORT_JOBS,
)


def _default_video_file() -> Path:
    return DATA_PATH / (DEFAULT_VIDEO_PATH or "")


def _readiness_report():
    return build_readiness_report(
        model_ready=inference_api is not None,
        checkpoint_path=inference_api.checkpoint,
        default_video_path=_default_video_file(),
        export_root=SEGMENTATION_EXPORTS_PATH,
        min_free_bytes=MIN_EXPORT_FREE_BYTES,
    )


def _cleanup_export_artifacts() -> None:
    try:
        removed = cleanup_exports(
            SEGMENTATION_EXPORTS_PATH,
            retention_seconds=EXPORT_RETENTION_SECONDS,
            max_retained=MAX_RETAINED_EXPORTS,
            protected_export_ids=export_jobs.active_export_ids(),
        )
    except OSError as exc:
        logger.warning("could not clean retained segmentation exports: %s", exc)
        return
    if removed:
        logger.info("removed %d retained segmentation exports", len(removed))


def _build_export_result(export_id, object_id, coverage, report):
    manifest = report["manifest"]
    artifact_urls = {
        name: f"/exports/{export_id}/{artifact['path']}"
        for name, artifact in manifest["artifacts"].items()
    }
    artifact_urls["manifest.json"] = f"/exports/{export_id}/manifest.json"
    return {
        "status": "complete",
        "exportId": export_id,
        "objectId": object_id,
        "coverage": coverage,
        "volume": manifest["volume"],
        "spatial": manifest["spatial"],
        "mesh": manifest["mesh"],
        "metrics": manifest["metrics"],
        "artifacts": artifact_urls,
    }


def _safe_export_request_error(exc: Exception) -> str:
    message = str(exc).lower()
    if "incomplete" in message:
        return "Mask propagation is incomplete; track the object across all frames first"
    if "cannot find" in message or "expired" in message:
        return "The segmentation session is missing or expired; start a new session"
    if "dicom" in message or "volume shape" in message:
        return "The mask volume does not match the configured DICOM geometry"
    return "The export request is invalid; inspect backend logs"


_cleanup_export_artifacts()


@app.route("/healthy")
def healthy() -> Response:
    return make_response("OK", 200)


@app.route("/ready")
def ready() -> Response:
    report = _readiness_report()
    return jsonify(report), 200 if report["ready"] else 503


@app.route("/api/project-status")
def get_project_status() -> Response:
    status = build_project_status(
        checkpoints_dir=CHECKPOINTS_PATH,
        registry_path=MODEL_REGISTRY_PATH,
        manifest_path=WORKFLOW_MANIFEST_PATH,
        active_checkpoint=SAM2_CHECKPOINT_NAME,
        device=str(inference_api.device),
        model_size=MODEL_SIZE,
    )
    return jsonify(status)


@app.route("/api/segmentations/export", methods=["POST"])
def export_segmentation() -> Response:
    try:
        session_id, object_id = parse_export_request(request.get_json(silent=True))
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    readiness = _readiness_report()
    if not readiness["ready"]:
        return jsonify(readiness), 503

    session_hash = hashlib.sha256(session_id.encode("utf-8")).hexdigest()
    try:
        job, created = export_jobs.reserve((session_id, object_id))
    except ExportQueueFull:
        return jsonify(
            {
                "status": "error",
                "message": "The export queue is full; wait for an active job to finish",
            }
        ), 429
    if not created:
        logger.info(
            "segmentation export reused job_id=%s session=%s object_id=%d",
            job["jobId"],
            session_hash[:8],
            object_id,
        )
        return jsonify({**job, "reused": True}), 202

    try:
        _cleanup_export_artifacts()
        session_export = inference_api.get_mask_volume(session_id, object_id)
        volume = session_export["volume"]
        geometry = SpatialGeometry.identity(volume.shape)
        dicom_status = "not_configured"
        dicom_summary = None
        if DICOM_SERIES_PATH is not None:
            dicom_series = load_dicom_series(DICOM_SERIES_PATH)
            dicom_series.geometry.validate_volume_shape(volume.shape)
            geometry = dicom_series.geometry
            dicom_status = "matched"
            dicom_summary = dicom_series.to_summary()

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        export_id = f"{timestamp}-{uuid.uuid4().hex[:8]}"
        coverage = session_export["coverage"]
        video_name = Path(session_export["video_path"]).name
    except (OSError, RuntimeError, ValueError) as exc:
        export_jobs.fail_reservation(job["jobId"], "Export request was rejected")
        logger.warning(
            "segmentation export rejected session=%s object_id=%d reason=%s",
            hashlib.sha256(session_id.encode("utf-8")).hexdigest()[:8],
            object_id,
            exc,
        )
        return jsonify(
            {"status": "error", "message": _safe_export_request_error(exc)}
        ), 400

    def run_export(progress_callback):
        _cleanup_export_artifacts()
        preflight = _readiness_report()
        if not preflight["ready"]:
            failed_checks = [
                name for name, check in preflight["checks"].items() if not check["ok"]
            ]
            raise RuntimeError(
                "Export preflight failed: " + ", ".join(failed_checks)
            )
        output_dir = SEGMENTATION_EXPORTS_PATH / export_id
        report = run_volume_pipeline(
            volume,
            output_dir=output_dir,
            geometry=geometry,
            ground_truth=None,
            provenance={
                "entrypoint": "sam2_session_export",
                "session_sha256": session_hash,
                "object_id": object_id,
                "video_path": video_name,
                "active_checkpoint": SAM2_CHECKPOINT_NAME,
                "mask_coverage": coverage,
                "dicom_status": dicom_status,
                "dicom": dicom_summary,
            },
            progress_callback=progress_callback,
        )
        return _build_export_result(export_id, object_id, coverage, report)

    job = export_jobs.start(job["jobId"], run_export, export_id=export_id)
    logger.info(
        "segmentation export queued job_id=%s session=%s object_id=%d",
        job["jobId"],
        session_hash[:8],
        object_id,
    )
    return jsonify(
        {
            **job,
            "reused": False,
        }
    ), 202


@app.route("/api/segmentations/export/<job_id>", methods=["GET"])
def get_segmentation_export(job_id: str) -> Response:
    job = export_jobs.get(job_id)
    if job is None:
        return jsonify({"status": "error", "message": "export job not found"}), 404
    return jsonify(job)


@app.route("/exports/<path:path>", methods=["GET"])
def send_segmentation_export(path: str) -> Response:
    return send_from_directory(SEGMENTATION_EXPORTS_PATH, path, as_attachment=True)


@app.route(f"/{GALLERY_PREFIX}/<path:path>", methods=["GET"])
def send_gallery_video(path: str) -> Response:
    try:
        return send_from_directory(
            GALLERY_PATH,
            path,
        )
    except:
        raise ValueError("resource not found")


@app.route(f"/{POSTERS_PREFIX}/<path:path>", methods=["GET"])
def send_poster_image(path: str) -> Response:
    try:
        return send_from_directory(
            POSTERS_PATH,
            path,
        )
    except:
        raise ValueError("resource not found")


@app.route(f"/{UPLOADS_PREFIX}/<path:path>", methods=["GET"])
def send_uploaded_video(path: str):
    try:
        return send_from_directory(
            UPLOADS_PATH,
            path,
        )
    except:
        raise ValueError("resource not found")


# TOOD: Protect route with ToS permission check
@app.route("/propagate_in_video", methods=["POST"])
def propagate_in_video() -> Response:
    data = request.json
    args = {
        "session_id": data["session_id"],
        "start_frame_index": data.get("start_frame_index", 0),
    }

    boundary = "frame"
    frame = gen_track_with_mask_stream(boundary, **args)
    return Response(frame, mimetype="multipart/x-savi-stream; boundary=" + boundary)


def gen_track_with_mask_stream(
    boundary: str,
    session_id: str,
    start_frame_index: int,
) -> Generator[bytes, None, None]:
    with inference_api.autocast_context():
        request = PropagateInVideoRequest(
            type="propagate_in_video",
            session_id=session_id,
            start_frame_index=start_frame_index,
        )

        for chunk in inference_api.propagate_in_video(request=request):
            yield MultipartResponseBuilder.build(
                boundary=boundary,
                headers={
                    "Content-Type": "application/json; charset=utf-8",
                    "Frame-Current": "-1",
                    # Total frames minus the reference frame
                    "Frame-Total": "-1",
                    "Mask-Type": "RLE[]",
                },
                body=chunk.to_json().encode("UTF-8"),
            ).get_message()


class MyGraphQLView(GraphQLView):
    def get_context(self, request: Request, response: Response) -> Any:
        return {"inference_api": inference_api}


# Add GraphQL route to Flask app.
app.add_url_rule(
    "/graphql",
    view_func=MyGraphQLView.as_view(
        "graphql_view",
        schema=schema,
        # Disable GET queries
        # https://strawberry.rocks/docs/operations/deployment
        # https://strawberry.rocks/docs/integrations/flask
        allow_queries_via_get=False,
        # Strawberry recently changed multipart request handling, which now
        # requires enabling support explicitly for views.
        # https://github.com/strawberry-graphql/strawberry/issues/3655
        multipart_uploads_enabled=True,
    ),
)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
    MAX_RETAINED_EXPORTS,
    MIN_EXPORT_FREE_BYTES,
