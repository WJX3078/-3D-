import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SERVER_ROOT = PROJECT_ROOT / "sam2-weight_map" / "demo" / "backend" / "server"
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))


class ReadinessTests(unittest.TestCase):
    def test_ready_report_requires_all_checks(self):
        from reliability.readiness import build_readiness_report

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            checkpoint = root / "checkpoint.pt"
            video = root / "gallery" / "demo.mp4"
            checkpoint.write_bytes(b"weights")
            video.parent.mkdir()
            video.write_bytes(b"video")

            report = build_readiness_report(
                model_ready=True,
                checkpoint_path=checkpoint,
                default_video_path=video,
                export_root=root / "exports",
                min_free_bytes=100,
                dependencies=("numpy", "medical3d"),
                disk_usage=lambda _: SimpleNamespace(free=1000),
                import_module=lambda _: object(),
            )

        self.assertTrue(report["ready"])
        self.assertEqual(report["status"], "ready")
        self.assertTrue(all(check["ok"] for check in report["checks"].values()))

    def test_degraded_report_explains_each_failed_check(self):
        from reliability.readiness import build_readiness_report

        def missing_import(name):
            raise ImportError(name)

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            report = build_readiness_report(
                model_ready=False,
                checkpoint_path=root / "missing.pt",
                default_video_path=root / "missing.mp4",
                export_root=root / "exports",
                min_free_bytes=2000,
                dependencies=("missing_dependency",),
                disk_usage=lambda _: SimpleNamespace(free=1000),
                import_module=missing_import,
                write_probe=lambda _: (_ for _ in ()).throw(PermissionError("denied")),
            )

        self.assertFalse(report["ready"])
        self.assertEqual(report["status"], "not_ready")
        self.assertFalse(report["checks"]["model"]["ok"])
        self.assertFalse(report["checks"]["checkpoint"]["ok"])
        self.assertFalse(report["checks"]["default_video"]["ok"])
        self.assertFalse(report["checks"]["export_root"]["ok"])
        self.assertFalse(report["checks"]["disk_space"]["ok"])
        self.assertFalse(report["checks"]["dependencies"]["ok"])
        self.assertTrue(all(check["remediation"] for check in report["checks"].values()))

    def test_dependency_loader_native_error_becomes_failed_check(self):
        from reliability.readiness import build_readiness_report

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            checkpoint = root / "checkpoint.pt"
            video = root / "video.mp4"
            checkpoint.write_bytes(b"weights")
            video.write_bytes(b"video")

            report = build_readiness_report(
                model_ready=True,
                checkpoint_path=checkpoint,
                default_video_path=video,
                export_root=root / "exports",
                min_free_bytes=1,
                dependencies=("native_dependency",),
                disk_usage=lambda _: SimpleNamespace(free=1000),
                import_module=lambda _: (_ for _ in ()).throw(
                    OSError("native library failed to load")
                ),
            )

        self.assertFalse(report["ready"])
        self.assertEqual(
            report["checks"]["dependencies"]["missing"], ["native_dependency"]
        )


class ExportCleanupTests(unittest.TestCase):
    def test_cleanup_only_removes_matching_export_directories(self):
        from reliability.cleanup import cleanup_exports

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            removable = root / "20260820T120000Z-abcdef12"
            protected_name = root / "synthetic-validation"
            matching_file = root / "20260820T120001Z-abcdef13"
            removable.mkdir()
            protected_name.mkdir()
            matching_file.write_text("not a directory", encoding="utf-8")

            removed = cleanup_exports(
                root,
                retention_seconds=0,
                max_retained=10,
                now=time.time() + 1,
            )

            self.assertEqual(removed, [removable.name])
            self.assertTrue(protected_name.exists())
            self.assertTrue(matching_file.exists())

    def test_cleanup_expires_by_age_then_keeps_newest_count(self):
        from reliability.cleanup import cleanup_exports

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            names = [
                "20260820T120000Z-abcdef10",
                "20260820T120001Z-abcdef11",
                "20260820T120002Z-abcdef12",
                "20260820T120003Z-abcdef13",
            ]
            now = time.time()
            for index, name in enumerate(names):
                path = root / name
                path.mkdir()
                timestamp = now - (100 if index == 0 else 30 - index)
                path.touch()
                import os

                os.utime(path, (timestamp, timestamp))

            removed = cleanup_exports(
                root,
                retention_seconds=60,
                max_retained=2,
                now=now,
                protected_export_ids={names[1]},
            )

            self.assertEqual(set(removed), {names[0], names[2]})
            self.assertTrue((root / names[1]).exists())
            self.assertTrue((root / names[3]).exists())


class SessionLifecycleTests(unittest.TestCase):
    def test_expired_sessions_are_removed_before_lru_eviction(self):
        from reliability.session_lifecycle import select_session_ids_to_remove

        states = {
            "expired": {"last_access": 10.0},
            "oldest": {"last_access": 80.0},
            "newest": {"last_access": 90.0},
        }

        removed = select_session_ids_to_remove(
            states,
            now=100.0,
            ttl_seconds=50.0,
            max_live_sessions=2,
            incoming_sessions=1,
        )

        self.assertEqual(removed, ["expired", "oldest"])

    def test_no_session_is_removed_when_within_limits(self):
        from reliability.session_lifecycle import select_session_ids_to_remove

        removed = select_session_ids_to_remove(
            {"active": {"last_access": 95.0}},
            now=100.0,
            ttl_seconds=50.0,
            max_live_sessions=3,
            incoming_sessions=1,
        )

        self.assertEqual(removed, [])


class ExportJobManagerTests(unittest.TestCase):
    def test_reservation_reuses_duplicate_before_worker_is_started(self):
        from reliability.export_jobs import ExportJobManager

        manager = ExportJobManager(retention_seconds=60, max_active_jobs=2)
        try:
            first, first_created = manager.reserve(("session", 1))
            duplicate, duplicate_created = manager.reserve(("session", 1))

            self.assertTrue(first_created)
            self.assertFalse(duplicate_created)
            self.assertEqual(first["jobId"], duplicate["jobId"])
        finally:
            manager.shutdown()

    def test_queue_rejects_more_active_jobs_than_the_configured_limit(self):
        from reliability.export_jobs import ExportJobManager, ExportQueueFull

        manager = ExportJobManager(retention_seconds=60, max_active_jobs=1)
        try:
            manager.reserve(("session", 1))

            with self.assertRaises(ExportQueueFull):
                manager.reserve(("other-session", 1))
        finally:
            manager.shutdown()

    def test_job_reports_progress_and_completes(self):
        from reliability.export_jobs import ExportJobManager

        manager = ExportJobManager(retention_seconds=60)
        try:
            def worker(report_progress):
                report_progress("writing_volume", 25, "Writing volume")
                report_progress("complete", 100, "Done")
                return {"exportId": "export-1"}

            queued, created = manager.submit(("session", 1), worker)
            completed = self._wait_for_terminal(manager, queued["jobId"])

            self.assertTrue(created)
            self.assertEqual(completed["status"], "completed")
            self.assertEqual(completed["progress"], 100)
            self.assertEqual(completed["stage"], "complete")
            self.assertEqual(completed["result"]["exportId"], "export-1")
            self.assertIsNotNone(completed["startedAt"])
            self.assertIsNotNone(completed["finishedAt"])
        finally:
            manager.shutdown()

    def test_duplicate_active_job_is_reused(self):
        from reliability.export_jobs import ExportJobManager

        release = threading.Event()
        manager = ExportJobManager(retention_seconds=60)
        try:
            def worker(_):
                release.wait(timeout=2)
                return {"ok": True}

            first, first_created = manager.submit(("session", 4), worker)
            second, second_created = manager.submit(("session", 4), worker)
            release.set()

            self.assertTrue(first_created)
            self.assertFalse(second_created)
            self.assertEqual(first["jobId"], second["jobId"])
        finally:
            manager.shutdown()

    def test_worker_failure_is_safe_and_terminal(self):
        from reliability.export_jobs import ExportJobManager

        manager = ExportJobManager(retention_seconds=60)
        try:
            def worker(_):
                raise RuntimeError("mesh failed without a browser traceback")

            queued, _ = manager.submit(("session", 2), worker)
            failed = self._wait_for_terminal(manager, queued["jobId"])

            self.assertEqual(failed["status"], "failed")
            self.assertEqual(failed["message"], "Export failed; inspect backend logs")
            self.assertNotIn("mesh failed", failed["message"])
            self.assertNotIn("traceback", failed)
            self.assertIsNone(failed.get("result"))
        finally:
            manager.shutdown()

    def test_terminal_job_metadata_expires_but_active_job_does_not(self):
        from reliability.export_jobs import ExportJobManager

        clock = [100.0]
        release = threading.Event()
        manager = ExportJobManager(retention_seconds=10, clock=lambda: clock[0])
        try:
            completed, _ = manager.submit(("done", 1), lambda _: {"ok": True})
            self._wait_for_terminal(manager, completed["jobId"])
            active, _ = manager.submit(
                ("active", 1),
                lambda _: (release.wait(timeout=2) or {"ok": True}),
            )
            clock[0] = 111.0
            manager.cleanup()

            self.assertIsNone(manager.get(completed["jobId"]))
            self.assertIsNotNone(manager.get(active["jobId"]))
        finally:
            release.set()
            manager.shutdown()

    @staticmethod
    def _wait_for_terminal(manager, job_id):
        deadline = time.time() + 3
        while time.time() < deadline:
            job = manager.get(job_id)
            if job and job["status"] in {"completed", "failed"}:
                return job
            time.sleep(0.01)
        raise AssertionError("job did not finish")


class ExportRequestTests(unittest.TestCase):
    def test_request_payload_must_be_a_json_object(self):
        from reliability.export_request import parse_export_request

        with self.assertRaisesRegex(ValueError, "JSON object"):
            parse_export_request([])

    def test_request_payload_parses_session_and_object(self):
        from reliability.export_request import parse_export_request

        self.assertEqual(
            parse_export_request({"session_id": " session-1 ", "object_id": "4"}),
            ("session-1", 4),
        )


if __name__ == "__main__":
    unittest.main()
