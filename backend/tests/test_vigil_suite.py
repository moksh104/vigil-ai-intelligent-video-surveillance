from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import database
from app.live import CameraManager, mask_stream_source
from app.vision import _event_severity, _inside_zone


class VigilRegressionTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._orig_db = database.DB_PATH
        database.DB_PATH = Path(self._tmpdir.name) / "test_vigil.db"

    def tearDown(self) -> None:
        database.DB_PATH = self._orig_db
        self._tmpdir.cleanup()

    def test_legacy_stage2_migration_preserves_records(self) -> None:
        # Create a legacy Stage 2 schema without track_id, dwell_seconds, snapshot_path, severity, camera_name, location, notes
        conn = sqlite3.connect(database.DB_PATH)
        try:
            conn.execute(
                """
                CREATE TABLE events (
                    id TEXT PRIMARY KEY,
                    event_type TEXT NOT NULL,
                    message TEXT NOT NULL,
                    source_video TEXT NOT NULL,
                    timestamp_seconds REAL NOT NULL,
                    confidence REAL,
                    created_at TEXT NOT NULL,
                    reviewed INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                """
                INSERT INTO events (id, event_type, message, source_video, timestamp_seconds, confidence, created_at, reviewed)
                VALUES ('legacy-1', 'restricted_zone_entry', 'Legacy alert', 'old.mp4', 1.2, 0.85, '2026-12-26T06:00:00+00:00', 0)
                """
            )
            conn.commit()
        finally:
            conn.close()

        database.init_db()
        rows = database.list_events()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], "legacy-1")
        self.assertEqual(rows[0]["severity"], "Medium")
        self.assertEqual(rows[0]["camera_name"], "Uploaded Clip")
        self.assertIsNone(rows[0]["track_id"])
        self.assertIsNone(rows[0]["snapshot_url"])

    def test_iso_week_aggregation_including_year_boundaries(self) -> None:
        database.init_db()
        database.insert_events(
            [
                {
                    "id": "e1",
                    "event_type": "restricted_zone_entry",
                    "message": "Dec 26 2026 test",
                    "source_video": "v.mp4",
                    "timestamp_seconds": 1.0,
                    "confidence": 0.8,
                    "created_at": "2026-12-26T06:00:00+00:00",
                    "reviewed": 0,
                    "severity": "Medium",
                    "camera_name": "Cam A",
                    "location": "Hall",
                },
                {
                    "id": "e2",
                    "event_type": "prolonged_presence",
                    "message": "Jan 1 2026 test",
                    "source_video": "v.mp4",
                    "timestamp_seconds": 2.0,
                    "confidence": 0.9,
                    "created_at": "2026-01-01T10:00:00+00:00",
                    "reviewed": 1,
                    "severity": "High",
                    "camera_name": "Cam A",
                    "location": "Hall",
                },
                {
                    "id": "e3",
                    "event_type": "mobile_phone_detected",
                    "message": "Dec 31 2025 ISO week 2026-W01",
                    "source_video": "v.mp4",
                    "timestamp_seconds": 3.0,
                    "confidence": 0.75,
                    "created_at": "2025-12-31T23:59:00+00:00",
                    "reviewed": 0,
                    "severity": "High",
                    "camera_name": "Cam B",
                    "location": "Lab",
                },
            ]
        )
        weekly = database.get_analytics(bucket="week")
        periods = {item["period"]: item["total"] for item in weekly["timeline"]}
        # 2026-12-26 MUST be ISO week 2026-W52 (not 2026-W51!)
        self.assertEqual(periods.get("2026-W52"), 1)
        # 2025-12-31 and 2026-01-01 both belong to ISO week 2026-W01
        self.assertEqual(periods.get("2026-W01"), 2)

        stats = database.get_stats()
        self.assertEqual(stats["total_events"], weekly["overview"]["total_events"])
        self.assertEqual(stats["high_severity_events"], weekly["severity_distribution"]["High"])

    def test_empty_database_analytics_graceful(self) -> None:
        database.init_db()
        analytics = database.get_analytics(bucket="day")
        self.assertEqual(analytics["overview"]["total_events"], 0)
        self.assertEqual(analytics["by_camera"], [])
        self.assertEqual(analytics["timeline"], [])
        self.assertIsNone(analytics["overview"]["most_active_camera"])

    def test_review_and_notes_persistence(self) -> None:
        database.init_db()
        database.insert_events(
            [
                {
                    "id": "rev-1",
                    "event_type": "restricted_zone_entry",
                    "message": "Check note",
                    "source_video": "demo.mp4",
                    "timestamp_seconds": 0.5,
                    "confidence": 0.88,
                    "created_at": "2026-12-26T08:00:00+00:00",
                    "reviewed": 0,
                    "track_id": 2,
                    "severity": "Medium",
                    "camera_name": "Cam 1",
                    "location": "Gate",
                }
            ]
        )
        ok = database.update_event_review("rev-1", True, notes="Authorized staff")
        self.assertTrue(ok)
        rows = database.list_events()
        self.assertEqual(rows[0]["reviewed"], 1)
        self.assertEqual(rows[0]["notes"], "Authorized staff")
        self.assertFalse(database.update_event_review("missing-id", True))

    def test_credential_masking(self) -> None:
        raw = "rtsp://admin:SuperSecret123@192.168.1.50:554/stream1"
        masked = mask_stream_source(raw)
        self.assertNotIn("SuperSecret123", masked)
        self.assertNotIn("admin:", masked)
        self.assertEqual(masked, "rtsp://***:***@192.168.1.50:554/stream1")

        # No-auth URLs remain intact
        plain = "rtsp://192.168.1.50:554/live"
        self.assertEqual(mask_stream_source(plain), plain)

    def test_zone_geometry_and_severity_rules(self) -> None:
        zone = {"x": 0.5, "y": 0.2, "width": 0.4, "height": 0.6}
        self.assertTrue(_inside_zone(0.6, 0.5, zone))
        self.assertTrue(_inside_zone(0.5, 0.2, zone))
        self.assertFalse(_inside_zone(0.49, 0.5, zone))
        self.assertFalse(_inside_zone(0.95, 0.5, zone))

        self.assertEqual(_event_severity("prolonged_presence", 0.5), "High")
        self.assertEqual(_event_severity("mobile_phone_detected", 0.7), "High")
        self.assertEqual(_event_severity("mobile_phone_detected", 0.4), "Medium")
        self.assertEqual(_event_severity("restricted_zone_entry", 0.9), "Medium")
        self.assertEqual(_event_severity("other_event", 0.5), "Info")

    def test_camera_manager_lifecycle_isolation(self) -> None:
        mgr = CameraManager()
        s1 = mgr.start_camera(
            camera_name="Cam 1",
            location="Lobby",
            source_type="rtsp",
            source="rtsp://user:pw@127.0.0.1:19991/s1",
            zone=None,
            camera_id="c1",
        )
        s2 = mgr.start_camera(
            camera_name="Cam 2",
            location="Lab",
            source_type="rtsp",
            source="rtsp://user:pw@127.0.0.1:19992/s2",
            zone=None,
            camera_id="c2",
        )
        self.assertNotEqual(s1["camera_id"], s2["camera_id"])
        self.assertNotIn("pw", s1["source"])
        self.assertEqual(len(mgr.list_cameras()), 2)
        mgr.stop_camera("c1", remove=True)
        self.assertEqual(len(mgr.list_cameras()), 1)
        mgr.stop_all()
        self.assertEqual(len(mgr.list_cameras()), 0)

    def test_session_summary_aggregation(self) -> None:
        database.init_db()
        database.insert_session(
            {
                "id": "sess-1",
                "mode": "upload",
                "camera_name": "North Cam",
                "location": "Floor 2",
                "source_label": "clip.mp4",
                "frames_total": 60,
                "frames_analyzed": 30,
                "duration_seconds": 6.0,
                "unique_tracked_ids": 4,
                "person_detections": 90,
                "phone_detections": 2,
                "event_count": 1,
                "created_at": "2026-12-26T09:00:00+00:00",
            }
        )
        analytics = database.get_analytics(camera_name="North Cam")
        self.assertEqual(analytics["overview"]["total_sessions"], 1)
        self.assertEqual(analytics["overview"]["total_object_detections"], 92)
        self.assertEqual(analytics["overview"]["total_session_unique_ids"], 4)


if __name__ == "__main__":
    unittest.main()
