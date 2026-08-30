# Single-host interview demo reliability design

## Goal

Make the existing medical segmentation demo dependable for a single-machine
interview presentation. The design must make startup failures explicit, keep
long 3D exports responsive, and prevent stale sessions or large STL exports
from exhausting the machine.

This is not a multi-user production deployment. Authentication, Redis,
Celery, databases, horizontal scaling, and multiple model workers are out of
scope.

## Runtime architecture

The backend runs as one Waitress process bound to `127.0.0.1` by default. A
single process is required because loading the SAM2 checkpoint in multiple
workers would duplicate roughly one gigabyte of model memory. Waitress may use
several request threads, while the existing inference lock continues to
serialize model access.

The current synchronous `medical3d` pipeline remains the source of truth for
CLI and test use. An in-memory export job manager wraps that pipeline for the
web API. It uses one background worker, so only one mesh/STL export consumes
CPU and memory at a time.

## Readiness contract

`GET /healthy` remains a lightweight liveness endpoint.

`GET /ready` returns HTTP 200 only when the demo can complete its expected
workflow. It reports these checks as structured JSON:

- SAM2 model initialization completed;
- selected checkpoint exists and is readable;
- default gallery video exists and is readable;
- segmentation export root can be created and written;
- available disk space is above the configured minimum;
- required medical export libraries can be imported.

Failed checks return HTTP 503 with a concise remediation message. The startup
script waits for `/ready`, not merely for an open port, and prints failed
checks before exiting.

Configuration is provided through environment variables with conservative
defaults:

- `BACKEND_HOST=127.0.0.1`;
- `MIN_EXPORT_FREE_BYTES=2147483648` (2 GiB);
- `SESSION_TTL_SECONDS=7200`;
- `MAX_LIVE_SESSIONS=3`;
- `EXPORT_RETENTION_SECONDS=86400`;
- `MAX_RETAINED_EXPORTS=10`;
- `EXPORT_JOB_RETENTION_SECONDS=3600`.

## Asynchronous export API

The existing export request becomes a job submission:

```text
POST /api/segmentations/export
202 Accepted
{ "status": "queued", "jobId": "..." }
```

Before returning 202, the request validates the session and object, requires
complete mask propagation, and snapshots the binary volume. This separates
the job from later session expiry or prompt edits. A second submission for the
same session/object while a job is queued or running returns the same active
job ID.

Job status is read from:

```text
GET /api/segmentations/export/<job-id>
```

The response contains `status`, `stage`, `progress`, `message`, timestamps,
and, after completion, the current export result with artifact URLs. States
are `queued`, `running`, `completed`, and `failed`. Stages are:

1. `preparing_volume`;
2. `writing_volume`;
3. `reconstructing_mesh`;
4. `writing_artifacts`;
5. `finalizing_manifest`;
6. `complete`.

`run_volume_pipeline` accepts an optional progress callback but stays fully
synchronous when no callback is supplied. Exceptions are logged with the job
ID and converted to a concise failed-job message. Tracebacks are not returned
to the browser.

The frontend starts a job and polls once per second. It shows the server stage
and progress, stops polling on completion/failure, aborts polling when the
component unmounts, and applies a ten-minute client timeout. Download behavior
and the final result schema remain unchanged.

## Lifecycle and cleanup

SAM2 sessions record creation and last-access monotonic timestamps. Cleanup is
performed before opening a new session and after explicit close operations.
Sessions idle beyond the TTL are closed. If the configured session limit is
reached, the least recently used idle session is removed before a new one is
created.

Completed and failed job metadata is retained for one hour. Active jobs are
never removed.

Export cleanup is deliberately narrow. Only directory names matching the
generated export pattern `YYYYMMDDTHHMMSSZ-xxxxxxxx` are candidates. Fixed
directories such as `synthetic-validation`, user-provided output paths, raw
DICOM data, and workflow artifacts are never touched. Generated exports older
than the retention period are removed, then the newest configured count is
kept. Cleanup runs at backend startup and before queuing a new export.

If disk space is below the configured threshold, readiness is 503 and new
exports fail before writing any artifacts.

## Observability and error handling

Backend logs include job ID, session hash prefix, stage, elapsed time, output
directory, and terminal status. Raw DICOM identifiers and full session IDs are
not written into new log messages.

Expected input errors return HTTP 400. Unknown jobs return 404. Readiness
failures return 503. Unexpected export failures are captured by the job and do
not terminate the server.

The existing optional SAM2 `_C` warning and macOS FFmpeg dynamic-library
warnings remain documented environment limitations; they do not make
readiness fail because the validated workflow works without the optional hole
filling extension.

## Tests and acceptance

Automated tests cover:

- readiness success and each failed check;
- job state transitions, progress ordering, deduplication, and failure capture;
- full-propagation enforcement before job submission;
- session TTL and least-recently-used cleanup;
- export cleanup pattern safety, age retention, and count retention;
- disk threshold rejection before export writes;
- existing CLI, DICOM, NIfTI, Dice/IoU, and mesh behavior;
- frontend polling success, failure, timeout, and unmount cancellation through
  testable polling helpers.

Final acceptance requires all Python tests, frontend lint/build, shell syntax,
the synthetic medical validation, and a browser run that demonstrates:

1. `/ready` reports ready;
2. an incomplete mask cannot be queued;
3. a complete two-frame QA propagation returns 202;
4. progress reaches 100 without blocking the page;
5. NIfTI, PLY, STL, metrics, and manifest remain downloadable;
6. backend and frontend stay running at `127.0.0.1:7263` and `127.0.0.1:7262`.
