from __future__ import annotations

import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Hashable, Optional, Tuple


logger = logging.getLogger(__name__)
ACTIVE_STATES = {"queued", "running"}
TERMINAL_STATES = {"completed", "failed"}


class ExportQueueFull(RuntimeError):
    pass


def _iso_timestamp(value: Optional[float]) -> Optional[str]:
    if value is None:
        return None
    return datetime.fromtimestamp(value, timezone.utc).isoformat()


class ExportJobManager:
    def __init__(
        self,
        *,
        retention_seconds: int,
        max_active_jobs: int = 3,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.retention_seconds = int(retention_seconds)
        self.max_active_jobs = max(1, int(max_active_jobs))
        self.clock = clock
        self._lock = threading.Lock()
        self._jobs: Dict[str, Dict[str, Any]] = {}
        self._active_by_key: Dict[Hashable, str] = {}
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="medical-export")

    def submit(
        self,
        key: Hashable,
        worker: Callable[[Callable[[str, int, str], None]], Dict[str, Any]],
    ) -> Tuple[Dict[str, Any], bool]:
        job, created = self.reserve(key)
        if created:
            job = self.start(job["jobId"], worker)
        return job, created

    def reserve(self, key: Hashable) -> Tuple[Dict[str, Any], bool]:
        self.cleanup()
        with self._lock:
            existing_id = self._active_by_key.get(key)
            if existing_id is not None:
                existing = self._jobs.get(existing_id)
                if existing is not None and existing["status"] in ACTIVE_STATES:
                    return self._serialize(existing), False

            if len(self._active_by_key) >= self.max_active_jobs:
                raise ExportQueueFull(
                    f"Export queue is full ({self.max_active_jobs} active jobs)"
                )

            now = self.clock()
            job_id = uuid.uuid4().hex
            job = {
                "job_id": job_id,
                "key": key,
                "status": "queued",
                "stage": "queued",
                "progress": 0,
                "message": "Export is queued",
                "created_at": now,
                "started_at": None,
                "finished_at": None,
                "result": None,
            }
            self._jobs[job_id] = job
            self._active_by_key[key] = job_id
            return self._serialize(job), True

    def start(
        self,
        job_id: str,
        worker: Callable[[Callable[[str, int, str], None]], Dict[str, Any]],
        *,
        export_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job["status"] != "queued":
                raise RuntimeError("Export job is not reserved or has already started")
            if export_id is not None:
                job["export_id"] = export_id
            self._executor.submit(self._run, job_id, worker)
            return self._serialize(job)

    def fail_reservation(self, job_id: str, message: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job["status"] != "queued":
                return
            job["status"] = "failed"
            job["stage"] = "failed"
            job["message"] = message
            job["finished_at"] = self.clock()
            self._active_by_key.pop(job["key"], None)

    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        self.cleanup()
        with self._lock:
            job = self._jobs.get(job_id)
            return None if job is None else self._serialize(job)

    def active_export_ids(self) -> set:
        with self._lock:
            return {
                str(job.get("export_id"))
                for job in self._jobs.values()
                if job["status"] in ACTIVE_STATES and job.get("export_id")
            }

    def cleanup(self) -> None:
        now = self.clock()
        with self._lock:
            expired = [
                job_id
                for job_id, job in self._jobs.items()
                if job["status"] in TERMINAL_STATES
                and job["finished_at"] is not None
                and now - job["finished_at"] >= max(0, self.retention_seconds)
            ]
            for job_id in expired:
                self._jobs.pop(job_id, None)

    def shutdown(self, wait: bool = True) -> None:
        self._executor.shutdown(wait=wait)

    def _run(
        self,
        job_id: str,
        worker: Callable[[Callable[[str, int, str], None]], Dict[str, Any]],
    ) -> None:
        with self._lock:
            job = self._jobs[job_id]
            job["status"] = "running"
            job["stage"] = "preparing_volume"
            job["message"] = "Preparing export"
            job["started_at"] = self.clock()

        def report_progress(stage: str, progress: int, message: str) -> None:
            with self._lock:
                current = self._jobs[job_id]
                current["stage"] = str(stage)
                current["progress"] = max(current["progress"], min(100, int(progress)))
                current["message"] = str(message)
            logger.info(
                "export job progress job_id=%s stage=%s progress=%d",
                job_id,
                stage,
                progress,
            )

        try:
            result = worker(report_progress)
        except Exception as exc:
            logger.exception("background export job failed: job_id=%s", job_id)
            with self._lock:
                job = self._jobs[job_id]
                job["status"] = "failed"
                job["stage"] = "failed"
                job["message"] = "Export failed; inspect backend logs"
                job["finished_at"] = self.clock()
                self._active_by_key.pop(job["key"], None)
            return

        with self._lock:
            job = self._jobs[job_id]
            job["status"] = "completed"
            job["stage"] = "complete"
            job["progress"] = 100
            job["message"] = "Export completed"
            job["result"] = result
            job["finished_at"] = self.clock()
            self._active_by_key.pop(job["key"], None)
            elapsed = job["finished_at"] - job["started_at"]
        logger.info(
            "export job completed job_id=%s elapsed_seconds=%.3f output=%s",
            job_id,
            elapsed,
            result.get("exportId", "unknown"),
        )

    @staticmethod
    def _serialize(job: Dict[str, Any]) -> Dict[str, Any]:
        payload = {
            "jobId": job["job_id"],
            "status": job["status"],
            "stage": job["stage"],
            "progress": job["progress"],
            "message": job["message"],
            "createdAt": _iso_timestamp(job["created_at"]),
            "startedAt": _iso_timestamp(job["started_at"]),
            "finishedAt": _iso_timestamp(job["finished_at"]),
        }
        if job.get("result") is not None:
            payload["result"] = job["result"]
        return payload
