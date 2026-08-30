# Interview Showcase Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an interview-ready MedSeg 3D workbench that exposes live model, weight, workflow, and artifact evidence around the existing SAM2 editor.

**Architecture:** A small Flask status service reads a sanitized model registry and the existing workflow manifest. A React status bar and evidence drawer fetch that endpoint without coupling to Relay, while shell entrypoints select checkpoint 390 or 400 through an environment variable.

**Tech Stack:** Python 3.9, Flask, unittest, Bash, React 18, TypeScript, StyleX, Heroicons, Vite.

---

### Task 1: Runtime status contract

**Files:**
- Create: `sam2-weight_map/demo/backend/server/project_status.py`
- Create: `sam2-weight_map/checkpoints/model_registry.json`
- Modify: `sam2-weight_map/demo/backend/server/app_conf.py`
- Modify: `sam2-weight_map/demo/backend/server/app.py`
- Test: `tests/test_project_showcase.py`

- [x] Write tests that construct temporary registries/manifests and assert active model, actual file availability, workflow metrics, artifact booleans, and absence of absolute paths.
- [x] Run `python3 -m unittest tests.test_project_showcase -v` and confirm it fails because `project_status` does not exist.
- [x] Implement pure status-building functions and add `GET /api/project-status`.
- [x] Run the focused test and confirm it passes.

### Task 2: Checkpoint selection

**Files:**
- Modify: `sam2-weight_map/demo/backend/server/app_conf.py`
- Modify: `sam2-weight_map/demo/backend/server/inference/predictor.py`
- Modify: `start_sam2_backend.sh`
- Modify: `start_complete_demo.sh`
- Test: `tests/test_project_showcase.py`

- [x] Add failing tests for the `SAM2_CHECKPOINT_NAME` configuration and `--active-checkpoint 390|400` launch arguments.
- [x] Run the focused tests and confirm the expected assertions fail.
- [x] Resolve the custom checkpoint from the configured filename and pass the selected value through both scripts.
- [x] Run focused Python tests and `bash -n start_sam2_backend.sh start_complete_demo.sh`.

### Task 3: Interview workbench UI

**Files:**
- Create: `sam2-weight_map/demo/frontend/src/showcase/projectStatus.ts`
- Create: `sam2-weight_map/demo/frontend/src/showcase/ProjectShowcase.tsx`
- Create: `sam2-weight_map/demo/frontend/src/showcase/ProjectShowcase.scss`
- Modify: `sam2-weight_map/demo/frontend/src/layouts/RootLayout.tsx`

- [x] Define the typed status response and fetch helper using the configured backend endpoint.
- [x] Add the MedSeg 3D status bar and accessible evidence drawer with loading, offline, ready, and retry states.
- [x] Render workflow, model registry, artifacts, and explicit capability boundaries without changing editor behavior.
- [x] Run `npm run build` in `sam2-weight_map/demo/frontend` and fix TypeScript or bundle errors.

### Task 4: Documentation and full verification

**Files:**
- Create: `docs/INTERVIEW_DEMO.md`
- Modify: `README.md`

- [x] Document a five-minute interview flow, weight explanation, honest limitations, and exact 390/400 commands.
- [x] Run `python3 -m unittest discover -s tests -v`.
- [x] Run the frontend production build and shell syntax checks.
- [x] Start the backend/frontend, verify health, status, GraphQL default video, and the video URL. Browser automation could not inspect localhost because the in-app browser security policy blocks scripted localhost navigation; HTTP and production-build verification completed instead.
