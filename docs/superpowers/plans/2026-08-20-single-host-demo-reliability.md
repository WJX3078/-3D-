# Single-Host Interview Demo Reliability Implementation Plan

> **For Codex:** Execute this plan continuously with test-driven checkpoints. The repository has no initial commit, so use test and diff checkpoints instead of commits.

**Goal:** Make the medical segmentation demo reliable for a single-machine interview: deterministic startup, actionable readiness checks, non-blocking exports, bounded resources, and visible frontend progress.

**Architecture:** Keep one Waitress-hosted Flask process bound to localhost. SAM2 inference remains serialized by its existing lock, while a one-worker in-memory export queue performs volume and mesh reconstruction in the background. Small, dependency-injected reliability modules isolate readiness, cleanup, job-state, and session-lifecycle behavior so they can be tested without loading the model.

**Tech Stack:** Python 3.9+, Flask, Waitress, NumPy, nibabel, PyMCubes, pydicom, React, TypeScript, Vite, Node test runner through `tsx`.

---

## Task 1: Add Observable Pipeline Progress

**Files:**
- Modify: `medical3d/pipeline.py`
- Test: `tests/test_medical3d_pipeline.py`

- [x] Add a failing test that records progress callbacks and asserts ordered stages ending at 100%.
- [x] Add an optional `progress_callback(stage, progress, message)` parameter without changing synchronous callers.
- [x] Emit `preparing_volume`, `writing_volume`, `reconstructing_mesh`, `writing_artifacts`, `finalizing_manifest`, and `complete` in monotonic order.
- [x] Run `python3 -m unittest tests.test_medical3d_pipeline`.

## Task 2: Implement Readiness and Safe Export Cleanup

**Files:**
- Create: `sam2-weight_map/demo/backend/server/reliability/__init__.py`
- Create: `sam2-weight_map/demo/backend/server/reliability/readiness.py`
- Create: `sam2-weight_map/demo/backend/server/reliability/cleanup.py`
- Test: `tests/test_backend_reliability.py`

- [x] Add failing tests for healthy and degraded readiness, missing assets, unwritable export roots, missing dependencies, and low disk space.
- [x] Build a structured readiness report with per-check remediation and an overall `ready` flag.
- [x] Add failing tests proving cleanup only removes timestamped export directories, expires by age first, and retains the newest configured count.
- [x] Implement strict export-directory matching and immediate-child-only cleanup.
- [x] Run `python3 -m unittest tests.test_backend_reliability`.

## Task 3: Add a Bounded Background Export Job Manager

**Files:**
- Create: `sam2-weight_map/demo/backend/server/reliability/export_jobs.py`
- Extend: `tests/test_backend_reliability.py`

- [x] Add failing tests for queued-to-completed transitions, progress updates, duplicate active-job reuse, exception capture, unknown jobs, and metadata retention.
- [x] Implement a thread-safe one-worker manager with `queued`, `running`, `completed`, and `failed` states.
- [x] Keep active jobs during cleanup and remove terminal metadata only after retention.
- [x] Ensure serialized public job payloads never expose tracebacks.
- [x] Run the focused reliability test module.

## Task 4: Bound SAM2 Session Lifetime

**Files:**
- Create: `sam2-weight_map/demo/backend/server/reliability/session_lifecycle.py`
- Modify: `sam2-weight_map/demo/backend/server/inference/predictor.py`
- Extend: `tests/test_backend_reliability.py`

- [x] Add failing pure-function tests for TTL expiry and least-recently-used eviction.
- [x] Store monotonic `created_at` and `last_access` timestamps in each session.
- [x] Touch sessions on access, clean expired sessions before creation and after close, and cap live sessions at three by evicting the least recently used idle session.
- [x] Keep cleanup under the existing inference lock.
- [x] Run focused tests and import checks without loading a checkpoint.

## Task 5: Refactor Flask APIs for Readiness and Async Export

**Files:**
- Modify: `sam2-weight_map/demo/backend/server/app_conf.py`
- Modify: `sam2-weight_map/demo/backend/server/app.py`
- Create or modify tests under: `tests/`

- [x] Add configuration defaults for host, disk threshold, session TTL/cap, export retention/count, and job retention.
- [x] Add `/ready` with HTTP 200 only when all checks pass; return HTTP 503 with structured remediation otherwise.
- [x] Change `POST /api/segmentations/export` to validate and snapshot the complete mask, then return HTTP 202 with a job ID.
- [x] Add `GET /api/segmentations/export/<job-id>` with stage, progress, timestamps, safe errors, and unchanged final artifact data.
- [x] Reuse active jobs for the same session/object and run safe artifact cleanup at startup and before export.
- [x] Add concise structured logs using job ID and a hashed session prefix.
- [x] Run backend-focused tests and the complete Python suite.

## Task 6: Harden Startup and Runtime Hosting

**Files:**
- Modify: `requirements.txt`
- Modify: `start_sam2_backend.sh`
- Modify: `start_complete_demo.sh`
- Modify: `Makefile`

- [x] Add a pinned Waitress dependency range.
- [x] Serve Flask through Waitress on `127.0.0.1` by default with configurable host and port.
- [x] Make the complete launcher wait for `/ready`, surface individual failed checks, and stop cleanly when startup fails.
- [x] Preserve explicit port-conflict diagnostics and shell argument support.
- [x] Run `bash -n` on launch scripts.

## Task 7: Add Frontend Export Polling and Progress UI

**Files:**
- Modify: `sam2-weight_map/demo/frontend/src/medical/medicalExport.ts`
- Modify: `sam2-weight_map/demo/frontend/src/medical/MedicalExportButton.tsx`
- Add: `sam2-weight_map/demo/frontend/src/medical/medicalExport.test.ts`
- Modify: `sam2-weight_map/demo/frontend/package.json`

- [x] Add failing Node tests for successful polling, failed jobs, timeout, and abort.
- [x] Split job creation from polling; poll every second by default with `AbortSignal` and a ten-minute timeout.
- [x] Show current stage and stable progress without changing final download behavior.
- [x] Abort polling on unmount or when a new export supersedes the old one.
- [x] Run frontend unit tests, lint, and production build.

## Task 8: Document, Verify, and Demonstrate

**Files:**
- Modify: `README.md`
- Modify: `docs/` troubleshooting or workflow documentation as appropriate

- [x] Document one-command startup, readiness, job-state semantics, cleanup limits, port recovery, and the non-clinical scope.
- [x] Run all Python tests, frontend unit tests, lint, build, shell syntax checks, and synthetic validation.
- [x] Start the backend and frontend on ports 7263/7262 and verify `/ready`.
- [x] Prove incomplete-volume rejection in automated tests, then use a complete 150-frame browser session to verify queuing, progress to 100%, artifact downloads, and server responsiveness.
- [x] Capture final commands, metrics, URLs, and residual warnings for the user.

## Plan Review Checklist

- [x] Every production behavior has a failing test before implementation where practical.
- [x] No cleanup path can traverse outside the configured export root.
- [x] No active inference state or export job is removed by retention cleanup.
- [x] No full session identifier or raw DICOM identifier is added to logs.
- [x] Existing synchronous `run_volume_pipeline` callers remain compatible.
- [x] Existing result and artifact-download shapes remain compatible after async completion.
