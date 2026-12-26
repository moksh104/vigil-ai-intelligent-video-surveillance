from __future__ import annotations

import csv
import io
import json
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool

from .database import (
    get_analytics,
    get_stats,
    init_db,
    insert_events,
    insert_session,
    list_events,
    update_event_review,
)
from .live import camera_manager
from .vision import BASE_DIR, OUTPUT_DIR, SNAPSHOT_DIR, analyze_video

APP_DIR = Path(__file__).resolve().parent
STORAGE_DIR = BASE_DIR / "storage"
UPLOAD_DIR = STORAGE_DIR / "uploads"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv"}
MAX_UPLOAD_BYTES = 100 * 1024 * 1024

app = FastAPI(
    title="VIGIL AI API",
    version="0.4.0",
    description="Intelligent surveillance prototype API with YOLO11n, ByteTrack, evidence snapshots, and reporting.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.on_event("shutdown")
def shutdown() -> None:
    camera_manager.stop_all()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "online", "project": "VIGIL AI", "model": "YOLO11n + ByteTrack (CPU)"}


@app.get("/api/stats")
def stats() -> dict[str, int]:
    return get_stats()


@app.get("/api/events")
def events(
    limit: int = 100,
    severity: str | None = None,
    event_type: str | None = None,
    reviewed: int | None = None,
    search: str | None = None,
    camera_name: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict]:
    return list_events(
        limit=max(1, min(limit, 500)),
        severity=severity,
        event_type=event_type,
        reviewed=reviewed,
        search=search,
        camera_name=camera_name,
        date_from=date_from,
        date_to=date_to,
    )


@app.get("/api/events/export")
def export_events(
    format: str = Query("csv", pattern="^(csv|json)$"),
    severity: str | None = None,
    event_type: str | None = None,
    reviewed: int | None = None,
    search: str | None = None,
    camera_name: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> StreamingResponse:
    rows = list_events(
        limit=500,
        severity=severity,
        event_type=event_type,
        reviewed=reviewed,
        search=search,
        camera_name=camera_name,
        date_from=date_from,
        date_to=date_to,
    )
    if format == "json":
        payload = json.dumps(rows, indent=2)
        return StreamingResponse(
            io.BytesIO(payload.encode("utf-8")),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=vigil_ai_incidents.json"},
        )

    output = io.StringIO()
    fieldnames = [
        "id",
        "event_type",
        "severity",
        "track_id",
        "camera_name",
        "location",
        "source_video",
        "timestamp_seconds",
        "dwell_seconds",
        "confidence",
        "reviewed",
        "notes",
        "message",
        "snapshot_url",
        "created_at",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode("utf-8")),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=vigil_ai_incidents.csv"},
    )


@app.patch("/api/events/{event_id}/review")
def review_event(
    event_id: str,
    reviewed: bool = Form(True),
    notes: str | None = Form(None),
) -> dict[str, bool]:
    updated = update_event_review(event_id, reviewed, notes=notes)
    if not updated:
        raise HTTPException(status_code=404, detail="Event not found")
    return {"success": True, "reviewed": reviewed}


@app.post("/api/analyze")
async def analyze(
    file: UploadFile = File(...),
    zone_enabled: bool = Form(False),
    zone_x: float = Form(0.55),
    zone_y: float = Form(0.15),
    zone_width: float = Form(0.35),
    zone_height: float = Form(0.7),
    dwell_enabled: bool = Form(True),
    dwell_seconds: float = Form(20.0),
    camera_name: str = Form("Uploaded Clip"),
    location: str = Form("Main Hall"),
) -> dict:
    original_name = Path(file.filename or "video.mp4").name
    extension = Path(original_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Upload an MP4, AVI, MOV or MKV video.")

    zone = None
    if zone_enabled:
        if not (0 <= zone_x < 1 and 0 <= zone_y < 1 and 0 < zone_width <= 1 and 0 < zone_height <= 1):
            raise HTTPException(status_code=400, detail="Zone coordinates must be normalized between 0 and 1.")
        if zone_x + zone_width > 1 or zone_y + zone_height > 1:
            raise HTTPException(status_code=400, detail="The restricted zone must fit inside the video frame.")
        zone = {"x": zone_x, "y": zone_y, "width": zone_width, "height": zone_height}

    safe_camera = (camera_name or "Uploaded Clip").strip()[:80]
    safe_location = (location or "Main Hall").strip()[:80]

    upload_id = str(uuid.uuid4())
    input_path = UPLOAD_DIR / f"{upload_id}{extension}"
    output_name = f"{upload_id}_annotated.mp4"
    output_path = OUTPUT_DIR / output_name

    size = 0
    try:
        with input_path.open("wb") as destination:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="Video exceeds the 100 MB prototype limit.")
                destination.write(chunk)
    except Exception:
        input_path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    dwell_threshold = max(1.0, min(float(dwell_seconds), 300.0))

    try:
        result = await run_in_threadpool(
            analyze_video,
            input_path,
            output_path,
            original_name,
            zone,
            dwell_enabled,
            dwell_threshold,
            safe_camera,
            safe_location,
        )
        insert_events(result["events"])
        insert_session(
            {
                "id": upload_id,
                "mode": "upload",
                "camera_name": safe_camera,
                "location": safe_location,
                "source_label": original_name,
                "frames_total": result["frames_total"],
                "frames_analyzed": result["frames_analyzed"],
                "duration_seconds": result["duration_seconds"],
                "unique_tracked_ids": result["unique_people"],
                "person_detections": result["person_detections"],
                "phone_detections": result["phone_detections"],
                "event_count": result["event_count"],
            }
        )
        return {
            "success": True,
            "source_video": original_name,
            "output_url": f"/outputs/{output_name}",
            "summary": {key: value for key, value in result.items() if key != "events"},
            "events": result["events"],
        }
    except HTTPException:
        raise
    except Exception as exc:
        output_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Video analysis failed: {exc}") from exc
    finally:
        input_path.unlink(missing_ok=True)


@app.get("/outputs/{filename}")
def get_output(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    path = OUTPUT_DIR / safe_name
    if not path.is_file() or not safe_name.endswith("_annotated.mp4"):
        raise HTTPException(status_code=404, detail="Output video not found")
    return FileResponse(path, media_type="video/mp4", filename=safe_name)


@app.get("/snapshots/{filename}")
def get_snapshot(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    path = SNAPSHOT_DIR / safe_name
    if not path.is_file() or not safe_name.endswith(".jpg"):
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return FileResponse(path, media_type="image/jpeg", filename=safe_name)


# --- Stage 5: Live CCTV Integration ---


@app.get("/api/live/cameras")
def list_live_cameras() -> list[dict]:
    return camera_manager.list_cameras()


@app.post("/api/live/cameras/start")
def start_live_camera(
    source_type: str = Form("webcam"),
    webcam_index: int = Form(0),
    stream_url: str = Form(""),
    camera_name: str = Form("Live Camera 01"),
    location: str = Form("Main Hall"),
    zone_enabled: bool = Form(True),
    zone_x: float = Form(0.55),
    zone_y: float = Form(0.15),
    zone_width: float = Form(0.35),
    zone_height: float = Form(0.70),
    dwell_enabled: bool = Form(True),
    dwell_seconds: float = Form(20.0),
    camera_id: str | None = Form(None),
) -> dict:
    src_type = source_type.lower().strip()
    if src_type not in {"webcam", "rtsp"}:
        raise HTTPException(status_code=400, detail="source_type must be 'webcam' or 'rtsp'.")

    if src_type == "webcam":
        if webcam_index < 0 or webcam_index > 16:
            raise HTTPException(status_code=400, detail="Invalid webcam index.")
        source = str(webcam_index)
    else:
        url = stream_url.strip()
        if not url or not (url.startswith("rtsp://") or url.startswith("http://") or url.startswith("https://")):
            raise HTTPException(
                status_code=400,
                detail="Enter a valid rtsp://, http://, or https:// camera stream URL.",
            )
        source = url

    zone = None
    if zone_enabled:
        if not (0 <= zone_x < 1 and 0 <= zone_y < 1 and 0 < zone_width <= 1 and 0 < zone_height <= 1):
            raise HTTPException(status_code=400, detail="Zone coordinates must be normalized between 0 and 1.")
        if zone_x + zone_width > 1 or zone_y + zone_height > 1:
            raise HTTPException(status_code=400, detail="The restricted zone must fit inside the video frame.")
        zone = {"x": zone_x, "y": zone_y, "width": zone_width, "height": zone_height}

    dwell_threshold = max(1.0, min(float(dwell_seconds), 300.0))
    return camera_manager.start_camera(
        camera_name=(camera_name or "Live Camera").strip()[:80],
        location=(location or "Main Hall").strip()[:80],
        source_type=src_type,
        source=source,
        zone=zone,
        dwell_enabled=dwell_enabled,
        dwell_seconds=dwell_threshold,
        camera_id=camera_id,
    )


@app.post("/api/live/cameras/{camera_id}/stop")
def stop_live_camera(camera_id: str, remove: bool = Query(False)) -> dict:
    stopped = camera_manager.stop_camera(camera_id, remove=remove)
    if stopped is None:
        raise HTTPException(status_code=404, detail="Live camera session not found.")
    return stopped


@app.get("/api/live/cameras/{camera_id}/stream")
def stream_live_camera(camera_id: str) -> StreamingResponse:
    session = camera_manager.get_camera(camera_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Live camera session not found.")
    return StreamingResponse(
        camera_manager.iter_mjpeg(camera_id),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


# --- Stage 6: Analytics & Monitoring ---


def _build_analytics_payload(
    bucket: str = "day",
    camera_name: str | None = None,
    event_type: str | None = None,
    severity: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict:
    data = get_analytics(
        bucket=bucket,
        camera_name=camera_name or None,
        event_type=event_type or None,
        severity=severity or None,
        date_from=date_from or None,
        date_to=date_to or None,
    )
    cams = camera_manager.list_cameras()
    connected = sum(1 for c in cams if c["status"] == "running")
    active = sum(1 for c in cams if c["status"] in {"running", "starting", "reconnecting"})
    disconnected = sum(1 for c in cams if c["status"] in {"stopped", "error"})
    data["cameras_status"] = {
        "total": len(cams),
        "connected": connected,
        "active": active,
        "disconnected": disconnected,
    }
    return data


@app.get("/api/analytics")
def analytics(
    bucket: str = Query("day", pattern="^(day|week|month)$"),
    camera_name: str | None = None,
    event_type: str | None = None,
    severity: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict:
    return _build_analytics_payload(
        bucket=bucket,
        camera_name=camera_name,
        event_type=event_type,
        severity=severity,
        date_from=date_from,
        date_to=date_to,
    )


@app.get("/api/analytics/export")
def export_analytics(
    format: str = Query("csv", pattern="^(csv|json)$"),
    bucket: str = Query("day", pattern="^(day|week|month)$"),
    camera_name: str | None = None,
    event_type: str | None = None,
    severity: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> StreamingResponse:
    data = _build_analytics_payload(
        bucket=bucket,
        camera_name=camera_name,
        event_type=event_type,
        severity=severity,
        date_from=date_from,
        date_to=date_to,
    )
    if format == "json":
        payload = json.dumps(data, indent=2)
        return StreamingResponse(
            io.BytesIO(payload.encode("utf-8")),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=vigil_ai_analytics.json"},
        )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["camera_name", "incidents", "pending", "high_severity", "sessions", "unique_tracked_ids", "object_detections"])
    for row in data["by_camera"]:
        writer.writerow([
            row["camera_name"],
            row["incidents"],
            row["pending"],
            row["high_severity"],
            row["sessions"],
            row["unique_tracked_ids"],
            row["object_detections"],
        ])
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode("utf-8")),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=vigil_ai_analytics.csv"},
    )
