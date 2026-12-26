from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "vigil_ai.db"


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
    finally:
        connection.close()


def init_db() -> None:
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id TEXT PRIMARY KEY,
                event_type TEXT NOT NULL,
                message TEXT NOT NULL,
                source_video TEXT NOT NULL,
                timestamp_seconds REAL NOT NULL,
                confidence REAL,
                created_at TEXT NOT NULL,
                reviewed INTEGER NOT NULL DEFAULT 0,
                track_id INTEGER,
                dwell_seconds REAL,
                snapshot_path TEXT,
                severity TEXT NOT NULL DEFAULT 'Medium',
                camera_name TEXT NOT NULL DEFAULT 'Uploaded Clip',
                location TEXT NOT NULL DEFAULT 'Main Hall',
                notes TEXT
            )
            """
        )
        # Safe migrations for existing Stage 2 / 3 / 4 databases
        existing_cols = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(events)").fetchall()
        }
        migrations = [
            ("track_id", "INTEGER"),
            ("dwell_seconds", "REAL"),
            ("snapshot_path", "TEXT"),
            ("severity", "TEXT NOT NULL DEFAULT 'Medium'"),
            ("camera_name", "TEXT NOT NULL DEFAULT 'Uploaded Clip'"),
            ("location", "TEXT NOT NULL DEFAULT 'Main Hall'"),
            ("notes", "TEXT"),
        ]
        for col_name, col_def in migrations:
            if col_name not in existing_cols:
                connection.execute(f"ALTER TABLE events ADD COLUMN {col_name} {col_def}")

        # Stage 6: Session-level aggregate summaries (lightweight, never stores every frame)
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis_sessions (
                id TEXT PRIMARY KEY,
                mode TEXT NOT NULL,
                camera_name TEXT NOT NULL,
                location TEXT NOT NULL,
                source_label TEXT NOT NULL,
                frames_total INTEGER NOT NULL DEFAULT 0,
                frames_analyzed INTEGER NOT NULL DEFAULT 0,
                duration_seconds REAL NOT NULL DEFAULT 0,
                unique_tracked_ids INTEGER NOT NULL DEFAULT 0,
                person_detections INTEGER NOT NULL DEFAULT 0,
                phone_detections INTEGER NOT NULL DEFAULT 0,
                event_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.commit()


def _normalize_row(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    snap = item.get("snapshot_path")
    item["snapshot_url"] = f"/snapshots/{snap}" if snap else None
    item["severity"] = item.get("severity") or "Medium"
    item["camera_name"] = item.get("camera_name") or "Uploaded Clip"
    item["location"] = item.get("location") or "Main Hall"
    return item


def insert_events(events: list[dict[str, Any]]) -> None:
    if not events:
        return
    with get_connection() as connection:
        connection.executemany(
            """
            INSERT INTO events (
                id, event_type, message, source_video, timestamp_seconds,
                confidence, created_at, reviewed, track_id, dwell_seconds,
                snapshot_path, severity, camera_name, location, notes
            ) VALUES (
                :id, :event_type, :message, :source_video, :timestamp_seconds,
                :confidence, :created_at, :reviewed, :track_id, :dwell_seconds,
                :snapshot_path, :severity, :camera_name, :location, :notes
            )
            """,
            [
                {
                    **event,
                    "track_id": event.get("track_id"),
                    "dwell_seconds": event.get("dwell_seconds"),
                    "snapshot_path": event.get("snapshot_path"),
                    "severity": event.get("severity") or "Medium",
                    "camera_name": event.get("camera_name") or "Uploaded Clip",
                    "location": event.get("location") or "Main Hall",
                    "notes": event.get("notes"),
                }
                for event in events
            ],
        )
        connection.commit()


def insert_session(summary: dict[str, Any]) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO analysis_sessions (
                id, mode, camera_name, location, source_label,
                frames_total, frames_analyzed, duration_seconds,
                unique_tracked_ids, person_detections, phone_detections,
                event_count, created_at
            ) VALUES (
                :id, :mode, :camera_name, :location, :source_label,
                :frames_total, :frames_analyzed, :duration_seconds,
                :unique_tracked_ids, :person_detections, :phone_detections,
                :event_count, :created_at
            )
            """,
            {
                "id": summary["id"],
                "mode": summary.get("mode", "upload"),
                "camera_name": summary.get("camera_name", "Uploaded Clip"),
                "location": summary.get("location", "Main Hall"),
                "source_label": summary.get("source_label", "video"),
                "frames_total": int(summary.get("frames_total", 0)),
                "frames_analyzed": int(summary.get("frames_analyzed", 0)),
                "duration_seconds": float(summary.get("duration_seconds", 0.0)),
                "unique_tracked_ids": int(summary.get("unique_tracked_ids", 0)),
                "person_detections": int(summary.get("person_detections", 0)),
                "phone_detections": int(summary.get("phone_detections", 0)),
                "event_count": int(summary.get("event_count", 0)),
                "created_at": summary.get("created_at") or datetime.now(timezone.utc).isoformat(),
            },
        )
        connection.commit()


def _event_filter_sql(
    severity: str | None = None,
    event_type: str | None = None,
    reviewed: int | None = None,
    search: str | None = None,
    camera_name: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    if severity:
        clauses.append("LOWER(severity) = LOWER(?)")
        params.append(severity)
    if event_type:
        clauses.append("event_type = ?")
        params.append(event_type)
    if reviewed is not None:
        clauses.append("reviewed = ?")
        params.append(1 if reviewed else 0)
    if camera_name:
        clauses.append("LOWER(camera_name) = LOWER(?)")
        params.append(camera_name)
    if date_from:
        clauses.append("substr(created_at, 1, 10) >= ?")
        params.append(date_from[:10])
    if date_to:
        clauses.append("substr(created_at, 1, 10) <= ?")
        params.append(date_to[:10])
    if search:
        like = f"%{search.strip()}%"
        clauses.append(
            "(source_video LIKE ? OR message LIKE ? OR camera_name LIKE ? OR location LIKE ? OR event_type LIKE ?)"
        )
        params.extend([like, like, like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


def list_events(
    limit: int = 100,
    severity: str | None = None,
    event_type: str | None = None,
    reviewed: int | None = None,
    search: str | None = None,
    camera_name: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict[str, Any]]:
    where_sql, params = _event_filter_sql(
        severity=severity,
        event_type=event_type,
        reviewed=reviewed,
        search=search,
        camera_name=camera_name,
        date_from=date_from,
        date_to=date_to,
    )
    query = f"SELECT * FROM events {where_sql} ORDER BY created_at DESC LIMIT ?"
    params.append(limit)

    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [_normalize_row(row) for row in rows]


def update_event_review(
    event_id: str, reviewed: bool, notes: str | None = None
) -> bool:
    with get_connection() as connection:
        if notes is not None:
            cursor = connection.execute(
                "UPDATE events SET reviewed = ?, notes = ? WHERE id = ?",
                (1 if reviewed else 0, notes.strip() or None, event_id),
            )
        else:
            cursor = connection.execute(
                "UPDATE events SET reviewed = ? WHERE id = ?",
                (1 if reviewed else 0, event_id),
            )
        connection.commit()
        return cursor.rowcount > 0


def get_stats() -> dict[str, int]:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN reviewed = 0 THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN event_type = 'mobile_phone_detected' THEN 1 ELSE 0 END) AS phone,
                SUM(CASE WHEN event_type = 'restricted_zone_entry' THEN 1 ELSE 0 END) AS restricted,
                SUM(CASE WHEN event_type = 'prolonged_presence' THEN 1 ELSE 0 END) AS dwell,
                SUM(CASE WHEN LOWER(severity) = 'high' THEN 1 ELSE 0 END) AS high_sev,
                SUM(CASE WHEN LOWER(severity) = 'medium' THEN 1 ELSE 0 END) AS medium_sev,
                SUM(CASE WHEN LOWER(severity) = 'info' THEN 1 ELSE 0 END) AS info_sev
            FROM events
            """
        ).fetchone()
    return {
        "total_events": int(row["total"] or 0),
        "pending_events": int(row["pending"] or 0),
        "phone_events": int(row["phone"] or 0),
        "restricted_zone_events": int(row["restricted"] or 0),
        "dwell_events": int(row["dwell"] or 0),
        "high_severity_events": int(row["high_sev"] or 0),
        "medium_severity_events": int(row["medium_sev"] or 0),
        "info_severity_events": int(row["info_sev"] or 0),
    }


def _format_period(created_at: str, bucket: str) -> str:
    """Format an ISO timestamp into day (YYYY-MM-DD), ISO 8601 week (YYYY-Www), or month (YYYY-MM)."""
    try:
        dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except Exception:
        return (created_at or "Unknown")[:10]
    if bucket == "week":
        iso_year, iso_week, _ = dt.isocalendar()
        return f"{iso_year}-W{iso_week:02d}"
    if bucket == "month":
        return f"{dt.year:04d}-{dt.month:02d}"
    return f"{dt.year:04d}-{dt.month:02d}-{dt.day:02d}"


def get_analytics(
    bucket: str = "day",
    camera_name: str | None = None,
    event_type: str | None = None,
    severity: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    safe_bucket = bucket if bucket in {"day", "week", "month"} else "day"
    ev_where, ev_params = _event_filter_sql(
        severity=severity,
        event_type=event_type,
        camera_name=camera_name,
        date_from=date_from,
        date_to=date_to,
    )

    sess_clauses: list[str] = []
    sess_params: list[Any] = []
    if camera_name:
        sess_clauses.append("LOWER(camera_name) = LOWER(?)")
        sess_params.append(camera_name)
    if date_from:
        sess_clauses.append("substr(created_at, 1, 10) >= ?")
        sess_params.append(date_from[:10])
    if date_to:
        sess_clauses.append("substr(created_at, 1, 10) <= ?")
        sess_params.append(date_to[:10])
    sess_where = f"WHERE {' AND '.join(sess_clauses)}" if sess_clauses else ""

    with get_connection() as connection:
        # Overview from events
        ev_ov = connection.execute(
            f"""
            SELECT
                COUNT(*) AS total_events,
                SUM(CASE WHEN reviewed = 0 THEN 1 ELSE 0 END) AS pending_events,
                SUM(CASE WHEN reviewed = 1 THEN 1 ELSE 0 END) AS reviewed_events,
                SUM(CASE WHEN event_type = 'restricted_zone_entry' THEN 1 ELSE 0 END) AS restricted_zone_events,
                SUM(CASE WHEN event_type = 'prolonged_presence' THEN 1 ELSE 0 END) AS dwell_events,
                SUM(CASE WHEN event_type = 'mobile_phone_detected' THEN 1 ELSE 0 END) AS phone_events,
                SUM(CASE WHEN LOWER(severity) = 'high' THEN 1 ELSE 0 END) AS high_sev,
                SUM(CASE WHEN LOWER(severity) = 'medium' THEN 1 ELSE 0 END) AS medium_sev,
                SUM(CASE WHEN LOWER(severity) = 'info' THEN 1 ELSE 0 END) AS info_sev
            FROM events {ev_where}
            """,
            ev_params,
        ).fetchone()

        # Overview from analysis_sessions
        sess_ov = connection.execute(
            f"""
            SELECT
                COUNT(*) AS total_sessions,
                SUM(person_detections) AS person_detections,
                SUM(phone_detections) AS phone_detections,
                SUM(unique_tracked_ids) AS session_unique_ids
            FROM analysis_sessions {sess_where}
            """,
            sess_params,
        ).fetchone()

        # Camera-wise events
        cam_events_rows = connection.execute(
            f"""
            SELECT
                COALESCE(NULLIF(camera_name, ''), 'Uploaded Clip') AS cam,
                COUNT(*) AS incidents,
                SUM(CASE WHEN reviewed = 0 THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN LOWER(severity) = 'high' THEN 1 ELSE 0 END) AS high_severity
            FROM events {ev_where}
            GROUP BY cam
            ORDER BY incidents DESC
            """,
            ev_params,
        ).fetchall()

        # Camera-wise sessions
        cam_sess_rows = connection.execute(
            f"""
            SELECT
                COALESCE(NULLIF(camera_name, ''), 'Uploaded Clip') AS cam,
                COUNT(*) AS sessions,
                SUM(unique_tracked_ids) AS unique_tracked_ids,
                SUM(person_detections + phone_detections) AS object_detections
            FROM analysis_sessions {sess_where}
            GROUP BY cam
            """,
            sess_params,
        ).fetchall()

        # Timeline (fetched with exact timestamps and bucketed using ISO 8601 calendar rules)
        timeline_raw = connection.execute(
            f"""
            SELECT created_at, severity
            FROM events {ev_where}
            ORDER BY created_at ASC
            """,
            ev_params,
        ).fetchall()

        # Distinct available cameras (unfiltered, for dropdown)
        cams_ev = {
            r["cam"]
            for r in connection.execute(
                "SELECT DISTINCT COALESCE(NULLIF(camera_name, ''), 'Uploaded Clip') AS cam FROM events"
            ).fetchall()
        }
        cams_sess = {
            r["cam"]
            for r in connection.execute(
                "SELECT DISTINCT COALESCE(NULLIF(camera_name, ''), 'Uploaded Clip') AS cam FROM analysis_sessions"
            ).fetchall()
        }

    cam_map: dict[str, dict[str, Any]] = {}
    for row in cam_events_rows:
        cam_map[row["cam"]] = {
            "camera_name": row["cam"],
            "incidents": int(row["incidents"] or 0),
            "pending": int(row["pending"] or 0),
            "high_severity": int(row["high_severity"] or 0),
            "sessions": 0,
            "unique_tracked_ids": 0,
            "object_detections": 0,
        }
    for row in cam_sess_rows:
        entry = cam_map.setdefault(
            row["cam"],
            {
                "camera_name": row["cam"],
                "incidents": 0,
                "pending": 0,
                "high_severity": 0,
                "sessions": 0,
                "unique_tracked_ids": 0,
                "object_detections": 0,
            },
        )
        entry["sessions"] = int(row["sessions"] or 0)
        entry["unique_tracked_ids"] = int(row["unique_tracked_ids"] or 0)
        entry["object_detections"] = int(row["object_detections"] or 0)

    by_camera = sorted(
        cam_map.values(), key=lambda x: (x["incidents"], x["object_detections"]), reverse=True
    )
    most_active_camera = by_camera[0]["camera_name"] if by_camera else None

    total_events = int(ev_ov["total_events"] or 0)
    restricted = int(ev_ov["restricted_zone_events"] or 0)
    dwell = int(ev_ov["dwell_events"] or 0)
    phone = int(ev_ov["phone_events"] or 0)
    other = max(0, total_events - restricted - dwell - phone)

    person_dets = int(sess_ov["person_detections"] or 0)
    phone_dets = int(sess_ov["phone_detections"] or 0)

    timeline_buckets: dict[str, dict[str, int]] = {}
    for r in timeline_raw:
        period = _format_period(r["created_at"], safe_bucket)
        entry = timeline_buckets.setdefault(period, {"total": 0, "high_severity": 0})
        entry["total"] += 1
        if (r["severity"] or "").lower() == "high":
            entry["high_severity"] += 1
    timeline_list = [
        {"period": period, "total": counts["total"], "high_severity": counts["high_severity"]}
        for period, counts in sorted(timeline_buckets.items())
    ]

    return {
        "bucket": safe_bucket,
        "overview": {
            "total_events": total_events,
            "pending_events": int(ev_ov["pending_events"] or 0),
            "reviewed_events": int(ev_ov["reviewed_events"] or 0),
            "restricted_zone_events": restricted,
            "dwell_events": dwell,
            "phone_events": phone,
            "total_sessions": int(sess_ov["total_sessions"] or 0),
            "total_person_detections": person_dets,
            "total_phone_detections": phone_dets,
            "total_object_detections": person_dets + phone_dets,
            "total_session_unique_ids": int(sess_ov["session_unique_ids"] or 0),
            "most_active_camera": most_active_camera,
        },
        "event_distribution": {
            "restricted_zone_entry": restricted,
            "prolonged_presence": dwell,
            "mobile_phone_detected": phone,
            "other": other,
        },
        "severity_distribution": {
            "High": int(ev_ov["high_sev"] or 0),
            "Medium": int(ev_ov["medium_sev"] or 0),
            "Info": int(ev_ov["info_sev"] or 0),
        },
        "by_camera": by_camera,
        "timeline": timeline_list,
        "available_cameras": sorted(cams_ev | cams_sess),
    }
