from __future__ import annotations

import os
import shutil
import subprocess
import uuid
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
from ultralytics import YOLO

BASE_DIR = Path(__file__).resolve().parents[1]
STORAGE_DIR = BASE_DIR / "storage"
OUTPUT_DIR = STORAGE_DIR / "outputs"
SNAPSHOT_DIR = STORAGE_DIR / "snapshots"
MODEL_NAME = os.getenv("VIGIL_YOLO_MODEL", "yolo11n.pt")
CONFIDENCE_THRESHOLD = float(os.getenv("VIGIL_CONFIDENCE", "0.35"))
INFERENCE_EVERY_N_FRAMES = max(1, int(os.getenv("VIGIL_FRAME_STRIDE", "2")))
TRAIL_MAX_POINTS = 28


def _create_session_model() -> YOLO:
    """Create a fresh YOLO instance per video so ByteTrack IDs never leak across sessions."""
    return YOLO(MODEL_NAME)


def _track_color(track_id: int | None) -> tuple[int, int, int]:
    if track_id is None:
        return (40, 190, 90)
    palette = [
        (52, 211, 153),   # emerald
        (56, 189, 248),   # sky
        (251, 191, 36),   # amber
        (192, 132, 252),  # violet
        (248, 113, 113),  # rose
        (45, 212, 191),   # teal
    ]
    r, g, b = palette[(track_id - 1) % len(palette)]
    return (b, g, r)  # OpenCV uses BGR


def _event_severity(event_type: str, confidence: float) -> str:
    if event_type == "prolonged_presence":
        return "High"
    if event_type == "mobile_phone_detected":
        return "High" if confidence >= 0.55 else "Medium"
    if event_type == "restricted_zone_entry":
        return "Medium"
    return "Info"


def _transcode_to_h264(output_path: Path) -> None:
    """Re-encode OpenCV's mp4v output to browser-playable H.264 when FFmpeg is available."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not output_path.is_file():
        return
    temp_h264 = output_path.with_name(f"{output_path.stem}_h264.mp4")
    try:
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-i",
                str(output_path),
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(temp_h264),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=120,
        )
        if temp_h264.is_file() and temp_h264.stat().st_size > 0:
            temp_h264.replace(output_path)
    except Exception:
        temp_h264.unlink(missing_ok=True)


def _inside_zone(center_x: float, center_y: float, zone: dict[str, float]) -> bool:
    return (
        zone["x"] <= center_x <= zone["x"] + zone["width"]
        and zone["y"] <= center_y <= zone["y"] + zone["height"]
    )


def analyze_video(
    input_path: Path,
    output_path: Path,
    source_video: str,
    zone: dict[str, float] | None,
    dwell_enabled: bool = True,
    dwell_seconds_threshold: float = 20.0,
    camera_name: str = "Uploaded Clip",
    location: str = "Main Hall",
) -> dict[str, Any]:
    """Run YOLO11n + ByteTrack tracking, entry/exit state machine, dwell alerts & JPEG evidence."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)

    capture = cv2.VideoCapture(str(input_path))
    if not capture.isOpened():
        raise ValueError("The uploaded video could not be opened. Try an MP4 video.")

    fps = capture.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 0:
        fps = 25.0
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if width <= 0 or height <= 0:
        capture.release()
        raise ValueError("The video has invalid dimensions.")

    writer = cv2.VideoWriter(
        str(output_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height)
    )
    if not writer.isOpened():
        capture.release()
        raise ValueError("Could not create the annotated output video.")

    model = _create_session_model()
    frame_index = 0
    processed_frames = 0
    person_detections = 0
    phone_detections = 0
    unique_person_ids: set[int] = set()
    trails: dict[int, deque[tuple[int, int]]] = {}
    person_zone_state: dict[int, dict[str, Any]] = {}
    events: list[dict[str, Any]] = []
    last_event_second: dict[str, float] = {}
    cached_boxes: list[dict[str, Any]] = []
    phone_cooldown_seconds = 4.0

    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break

            is_inference_frame = frame_index % INFERENCE_EVERY_N_FRAMES == 0
            if is_inference_frame:
                prediction = model.track(
                    source=frame,
                    imgsz=640,
                    conf=CONFIDENCE_THRESHOLD,
                    device="cpu",
                    persist=True,
                    tracker="bytetrack.yaml",
                    verbose=False,
                )[0]
                processed_frames += 1
                cached_boxes = []

                if prediction.boxes is not None:
                    for box in prediction.boxes:
                        class_id = int(box.cls[0].item())
                        confidence = float(box.conf[0].item())
                        x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                        class_name = str(prediction.names.get(class_id, class_id))
                        track_id = int(box.id[0].item()) if box.id is not None else None
                        cached_boxes.append(
                            {
                                "class_id": class_id,
                                "class_name": class_name,
                                "confidence": confidence,
                                "track_id": track_id,
                                "x1": x1,
                                "y1": y1,
                                "x2": x2,
                                "y2": y2,
                            }
                        )

            annotated = frame.copy()
            current_second = frame_index / fps
            frame_snapshot_ids: list[str] = []

            # Draw restricted zone rectangle first so boxes & trails appear above it
            if zone:
                zx1 = int(zone["x"] * width)
                zy1 = int(zone["y"] * height)
                zx2 = int((zone["x"] + zone["width"]) * width)
                zy2 = int((zone["y"] + zone["height"]) * height)
                overlay = annotated.copy()
                cv2.rectangle(overlay, (zx1, zy1), (zx2, zy2), (0, 165, 255), -1)
                cv2.addWeighted(overlay, 0.14, annotated, 0.86, 0, annotated)
                cv2.rectangle(annotated, (zx1, zy1), (zx2, zy2), (0, 165, 255), 2)
                cv2.putText(
                    annotated,
                    "RESTRICTED ZONE",
                    (zx1 + 4, max(24, zy1 - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (0, 165, 255),
                    2,
                )

            # Process detections, update ByteTrack state & draw trails
            for detection in cached_boxes:
                x1 = max(0, min(width - 1, int(detection["x1"])))
                y1 = max(0, min(height - 1, int(detection["y1"])))
                x2 = max(0, min(width - 1, int(detection["x2"])))
                y2 = max(0, min(height - 1, int(detection["y2"])))
                class_name = detection["class_name"]
                confidence = detection["confidence"]
                track_id = detection["track_id"]

                is_person = detection["class_id"] == 0 or class_name.lower() == "person"
                is_phone = (
                    detection["class_id"] == 67
                    or class_name.lower() in {"cell phone", "mobile phone", "phone"}
                )

                cx_px = int((x1 + x2) / 2)
                cy_px = int((y1 + y2) / 2)
                cx_norm = cx_px / width
                cy_norm = cy_px / height

                if is_person:
                    color = _track_color(track_id)
                    if is_inference_frame:
                        person_detections += 1
                        if track_id is not None:
                            unique_person_ids.add(track_id)
                            trail = trails.setdefault(track_id, deque(maxlen=TRAIL_MAX_POINTS))
                            trail.append((cx_px, cy_px))

                            if zone:
                                now_inside = _inside_zone(cx_norm, cy_norm, zone)
                                state = person_zone_state.get(track_id)
                                if state is None:
                                    person_zone_state[track_id] = {
                                        "inside": now_inside,
                                        "entered_at": current_second if now_inside else None,
                                        "dwell_alerted": False,
                                    }
                                    if now_inside:
                                        ev = _make_event(
                                            "restricted_zone_entry",
                                            f"Tracked person ID #{track_id} entered the restricted zone at {location}. Human review required.",
                                            source_video,
                                            current_second,
                                            confidence,
                                            track_id=track_id,
                                            camera_name=camera_name,
                                            location=location,
                                        )
                                        events.append(ev)
                                        frame_snapshot_ids.append(ev["id"])
                                else:
                                    prev_inside = state["inside"]
                                    if not prev_inside and now_inside:
                                        state["inside"] = True
                                        state["entered_at"] = current_second
                                        state["dwell_alerted"] = False
                                        ev = _make_event(
                                            "restricted_zone_entry",
                                            f"Tracked person ID #{track_id} entered the restricted zone from outside at {location}. Human review required.",
                                            source_video,
                                            current_second,
                                            confidence,
                                            track_id=track_id,
                                            camera_name=camera_name,
                                            location=location,
                                        )
                                        events.append(ev)
                                        frame_snapshot_ids.append(ev["id"])
                                    elif prev_inside and not now_inside:
                                        state["inside"] = False
                                        state["entered_at"] = None
                                        state["dwell_alerted"] = False
                                    elif (
                                        prev_inside
                                        and now_inside
                                        and dwell_enabled
                                        and not state["dwell_alerted"]
                                        and state["entered_at"] is not None
                                    ):
                                        dwell_elapsed = current_second - state["entered_at"]
                                        if dwell_elapsed >= dwell_seconds_threshold:
                                            state["dwell_alerted"] = True
                                            ev = _make_event(
                                                "prolonged_presence",
                                                f"Tracked person ID #{track_id} remained in the restricted zone at {location} for {dwell_elapsed:.1f}s (threshold: {dwell_seconds_threshold:.0f}s).",
                                                source_video,
                                                current_second,
                                                confidence,
                                                track_id=track_id,
                                                dwell_seconds=round(dwell_elapsed, 2),
                                                camera_name=camera_name,
                                                location=location,
                                            )
                                            events.append(ev)
                                            frame_snapshot_ids.append(ev["id"])

                    # Draw movement trail polyline
                    if track_id is not None and track_id in trails and len(trails[track_id]) > 1:
                        pts = list(trails[track_id])
                        for i in range(1, len(pts)):
                            thickness = max(1, int(1 + (i / len(pts)) * 2.5))
                            cv2.line(annotated, pts[i - 1], pts[i], color, thickness)

                    # Draw person bounding box + ID label
                    cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
                    id_tag = f"ID #{track_id}" if track_id is not None else "Person"
                    dwell_tag = ""
                    if zone and track_id is not None:
                        st = person_zone_state.get(track_id)
                        if st and st["inside"] and st["entered_at"] is not None:
                            dwell_tag = f" · {max(0.0, current_second - st['entered_at']):.0f}s"
                    label = f"{id_tag} {confidence:.2f}{dwell_tag}"
                    (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
                    cv2.rectangle(annotated, (x1, max(0, y1 - th - 10)), (x1 + tw + 8, y1), color, -1)
                    cv2.putText(
                        annotated,
                        label,
                        (x1 + 4, max(12, y1 - 5)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        (10, 15, 25),
                        1,
                        cv2.LINE_AA,
                    )

                elif is_phone:
                    phone_color = (40, 150, 255)
                    cv2.rectangle(annotated, (x1, y1), (x2, y2), phone_color, 2)
                    label = f"Phone {confidence:.2f}"
                    cv2.putText(
                        annotated,
                        label,
                        (x1, max(20, y1 - 7)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.52,
                        phone_color,
                        2,
                    )
                    if is_inference_frame:
                        phone_detections += 1
                        key = f"phone_{track_id}" if track_id is not None else "mobile_phone_detected"
                        if current_second - last_event_second.get(key, -phone_cooldown_seconds) >= phone_cooldown_seconds:
                            ev = _make_event(
                                "mobile_phone_detected",
                                f"A mobile phone object was detected at {location}. Potential event — human verification required.",
                                source_video,
                                current_second,
                                confidence,
                                track_id=track_id,
                                camera_name=camera_name,
                                location=location,
                            )
                            events.append(ev)
                            frame_snapshot_ids.append(ev["id"])
                            last_event_second[key] = current_second

            # Top-left HUD overlay
            hud_text = f"VIGIL AI | {camera_name} | People: {len(unique_person_ids)} | Alerts: {len(events)}"
            cv2.rectangle(annotated, (10, 10), (10 + len(hud_text) * 9 + 16, 38), (12, 18, 32), -1)
            cv2.putText(
                annotated,
                hud_text,
                (18, 29),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.52,
                (235, 242, 250),
                1,
                cv2.LINE_AA,
            )

            # Save JPEG evidence snapshots after all annotations & HUD are drawn
            for ev_id in frame_snapshot_ids:
                snap_name = f"{ev_id}.jpg"
                snap_path = SNAPSHOT_DIR / snap_name
                cv2.imwrite(str(snap_path), annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 88])

            writer.write(annotated)
            frame_index += 1
    finally:
        capture.release()
        writer.release()

    if frame_index == 0:
        raise ValueError("The uploaded video contains no readable frames.")

    _transcode_to_h264(output_path)

    dwell_event_count = sum(1 for ev in events if ev["event_type"] == "prolonged_presence")

    return {
        "frames_total": frame_index,
        "frames_analyzed": processed_frames,
        "duration_seconds": round(frame_index / fps, 2),
        "unique_people": len(unique_person_ids),
        "person_detections": person_detections,
        "phone_detections": phone_detections,
        "dwell_events": dwell_event_count,
        "event_count": len(events),
        "events": events,
    }


def _make_event(
    event_type: str,
    message: str,
    source_video: str,
    timestamp_seconds: float,
    confidence: float,
    track_id: int | None = None,
    dwell_seconds: float | None = None,
    camera_name: str = "Uploaded Clip",
    location: str = "Main Hall",
) -> dict[str, Any]:
    event_id = str(uuid.uuid4())
    snap_name = f"{event_id}.jpg"
    return {
        "id": event_id,
        "event_type": event_type,
        "message": message,
        "source_video": source_video,
        "timestamp_seconds": round(timestamp_seconds, 2),
        "confidence": round(confidence, 4),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "reviewed": 0,
        "track_id": track_id,
        "dwell_seconds": dwell_seconds,
        "snapshot_path": snap_name,
        "snapshot_url": f"/snapshots/{snap_name}",
        "severity": _event_severity(event_type, confidence),
        "camera_name": camera_name,
        "location": location,
        "notes": None,
    }
