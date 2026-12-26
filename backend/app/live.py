from __future__ import annotations

import os
import re
import threading
import time
import uuid
from collections import deque
from typing import Any, Iterator

import cv2
from ultralytics import YOLO

from .database import insert_events, insert_session
from .vision import (
    CONFIDENCE_THRESHOLD,
    MODEL_NAME,
    SNAPSHOT_DIR,
    TRAIL_MAX_POINTS,
    _inside_zone,
    _make_event,
    _track_color,
)

LIVE_FRAME_STRIDE = max(1, int(os.getenv("VIGIL_LIVE_FRAME_STRIDE", "2")))
MAX_RECONNECT_BACKOFF = 5.0


def mask_stream_source(source: str) -> str:
    """Redact credentials in RTSP/HTTP URLs so passwords are never leaked to APIs or logs."""
    return re.sub(r"://([^:/@\s]+):([^@/\s]+)@", r"://***:***@", source)


class LiveCameraSession:
    """Manages a single live webcam or RTSP stream with isolated ByteTrack state."""

    def __init__(
        self,
        camera_id: str,
        camera_name: str,
        location: str,
        source_type: str,
        source: str,
        zone: dict[str, float] | None,
        dwell_enabled: bool = True,
        dwell_seconds: float = 20.0,
    ) -> None:
        self.camera_id = camera_id
        self.camera_name = camera_name
        self.location = location
        self.source_type = source_type
        self._raw_source = source
        self.masked_source = (
            f"Webcam #{source}" if source_type == "webcam" else mask_stream_source(source)
        )
        self.zone = zone
        self.dwell_enabled = dwell_enabled
        self.dwell_seconds = dwell_seconds

        self.status = "starting"
        self.last_error: str | None = None
        self.unique_people = 0
        self.active_people = 0
        self.alerts_count = 0
        self.fps = 0.0
        self.frames_processed = 0
        self.started_at = time.time()

        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._latest_jpeg: bytes | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self.status = "starting"
        self.last_error = None
        self._thread = threading.Thread(
            target=self._run_loop,
            name=f"vigil-cam-{self.camera_id}",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=4.0)
        self.status = "stopped"

    def is_running(self) -> bool:
        return bool(self._thread and self._thread.is_alive() and not self._stop_event.is_set())

    def get_latest_jpeg(self) -> bytes | None:
        with self._lock:
            return self._latest_jpeg

    def snapshot_status(self) -> dict[str, Any]:
        return {
            "camera_id": self.camera_id,
            "camera_name": self.camera_name,
            "location": self.location,
            "source_type": self.source_type,
            "source": self.masked_source,
            "status": self.status,
            "last_error": self.last_error,
            "unique_people": self.unique_people,
            "active_people": self.active_people,
            "alerts_count": self.alerts_count,
            "fps": round(self.fps, 1),
            "frames_processed": self.frames_processed,
            "zone": self.zone,
            "dwell_enabled": self.dwell_enabled,
            "dwell_seconds": self.dwell_seconds,
            "stream_url": f"/api/live/cameras/{self.camera_id}/stream",
        }

    def _open_capture(self) -> cv2.VideoCapture:
        if self.source_type == "webcam":
            cap = cv2.VideoCapture(int(self._raw_source))
        else:
            cap = cv2.VideoCapture(self._raw_source)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    def _run_loop(self) -> None:
        SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        model = YOLO(MODEL_NAME)
        unique_person_ids: set[int] = set()
        trails: dict[int, deque[tuple[int, int]]] = {}
        person_zone_state: dict[int, dict[str, Any]] = {}
        last_event_second: dict[str, float] = {}
        cached_boxes: list[dict[str, Any]] = []
        phone_cooldown_seconds = 4.0

        frame_index = 0
        fps_window_start = time.time()
        fps_frames = 0
        reconnect_delay = 1.0
        cap: cv2.VideoCapture | None = None

        try:
            while not self._stop_event.is_set():
                if cap is None or not cap.isOpened():
                    cap = self._open_capture()
                    if not cap.isOpened():
                        self.status = "error"
                        self.last_error = f"Could not open {self.masked_source}. Retrying…"
                        cap.release()
                        cap = None
                        self._stop_event.wait(reconnect_delay)
                        reconnect_delay = min(MAX_RECONNECT_BACKOFF, reconnect_delay * 1.5)
                        continue
                    self.status = "running"
                    self.last_error = None
                    reconnect_delay = 1.0

                ok, frame = cap.read()
                if not ok or frame is None:
                    self.status = "reconnecting"
                    self.last_error = f"Lost frames from {self.masked_source}. Reconnecting…"
                    cap.release()
                    cap = None
                    self._stop_event.wait(reconnect_delay)
                    reconnect_delay = min(MAX_RECONNECT_BACKOFF, reconnect_delay * 1.5)
                    continue

                now_sec = time.time() - self.started_at
                height, width = frame.shape[:2]
                is_inference_frame = frame_index % LIVE_FRAME_STRIDE == 0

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
                    self.frames_processed += 1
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
                new_events: list[dict[str, Any]] = []
                frame_snapshot_ids: list[str] = []
                people_in_frame = 0

                if self.zone:
                    zx1 = int(self.zone["x"] * width)
                    zy1 = int(self.zone["y"] * height)
                    zx2 = int((self.zone["x"] + self.zone["width"]) * width)
                    zy2 = int((self.zone["y"] + self.zone["height"]) * height)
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

                for det in cached_boxes:
                    x1 = max(0, min(width - 1, int(det["x1"])))
                    y1 = max(0, min(height - 1, int(det["y1"])))
                    x2 = max(0, min(width - 1, int(det["x2"])))
                    y2 = max(0, min(height - 1, int(det["y2"])))
                    class_name = det["class_name"]
                    confidence = det["confidence"]
                    track_id = det["track_id"]

                    is_person = det["class_id"] == 0 or class_name.lower() == "person"
                    is_phone = det["class_id"] == 67 or class_name.lower() in {
                        "cell phone",
                        "mobile phone",
                        "phone",
                    }

                    cx_px = int((x1 + x2) / 2)
                    cy_px = int((y1 + y2) / 2)
                    cx_norm = cx_px / max(1, width)
                    cy_norm = cy_px / max(1, height)

                    if is_person:
                        people_in_frame += 1
                        color = _track_color(track_id)
                        if is_inference_frame and track_id is not None:
                            unique_person_ids.add(track_id)
                            trail = trails.setdefault(track_id, deque(maxlen=TRAIL_MAX_POINTS))
                            trail.append((cx_px, cy_px))

                            if self.zone:
                                now_inside = _inside_zone(cx_norm, cy_norm, self.zone)
                                state = person_zone_state.get(track_id)
                                if state is None:
                                    person_zone_state[track_id] = {
                                        "inside": now_inside,
                                        "entered_at": now_sec if now_inside else None,
                                        "dwell_alerted": False,
                                    }
                                    if now_inside:
                                        ev = _make_event(
                                            "restricted_zone_entry",
                                            f"[LIVE] Tracked person ID #{track_id} entered the restricted zone at {self.location}.",
                                            self.masked_source,
                                            now_sec,
                                            confidence,
                                            track_id=track_id,
                                            camera_name=self.camera_name,
                                            location=self.location,
                                        )
                                        new_events.append(ev)
                                        frame_snapshot_ids.append(ev["id"])
                                else:
                                    prev_inside = state["inside"]
                                    if not prev_inside and now_inside:
                                        state["inside"] = True
                                        state["entered_at"] = now_sec
                                        state["dwell_alerted"] = False
                                        ev = _make_event(
                                            "restricted_zone_entry",
                                            f"[LIVE] Tracked person ID #{track_id} entered the restricted zone from outside at {self.location}.",
                                            self.masked_source,
                                            now_sec,
                                            confidence,
                                            track_id=track_id,
                                            camera_name=self.camera_name,
                                            location=self.location,
                                        )
                                        new_events.append(ev)
                                        frame_snapshot_ids.append(ev["id"])
                                    elif prev_inside and not now_inside:
                                        state["inside"] = False
                                        state["entered_at"] = None
                                        state["dwell_alerted"] = False
                                    elif (
                                        prev_inside
                                        and now_inside
                                        and self.dwell_enabled
                                        and not state["dwell_alerted"]
                                        and state["entered_at"] is not None
                                    ):
                                        dwell_elapsed = now_sec - state["entered_at"]
                                        if dwell_elapsed >= self.dwell_seconds:
                                            state["dwell_alerted"] = True
                                            ev = _make_event(
                                                "prolonged_presence",
                                                f"[LIVE] Tracked person ID #{track_id} remained in the restricted zone at {self.location} for {dwell_elapsed:.1f}s.",
                                                self.masked_source,
                                                now_sec,
                                                confidence,
                                                track_id=track_id,
                                                dwell_seconds=round(dwell_elapsed, 2),
                                                camera_name=self.camera_name,
                                                location=self.location,
                                            )
                                            new_events.append(ev)
                                            frame_snapshot_ids.append(ev["id"])

                        if track_id is not None and track_id in trails and len(trails[track_id]) > 1:
                            pts = list(trails[track_id])
                            for i in range(1, len(pts)):
                                thickness = max(1, int(1 + (i / len(pts)) * 2.5))
                                cv2.line(annotated, pts[i - 1], pts[i], color, thickness)

                        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
                        id_tag = f"ID #{track_id}" if track_id is not None else "Person"
                        dwell_tag = ""
                        if self.zone and track_id is not None:
                            st = person_zone_state.get(track_id)
                            if st and st["inside"] and st["entered_at"] is not None:
                                dwell_tag = f" · {max(0.0, now_sec - st['entered_at']):.0f}s"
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
                        cv2.putText(
                            annotated,
                            f"Phone {confidence:.2f}",
                            (x1, max(20, y1 - 7)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.52,
                            phone_color,
                            2,
                        )
                        if is_inference_frame:
                            key = f"phone_{track_id}" if track_id is not None else "mobile_phone_detected"
                            if now_sec - last_event_second.get(key, -phone_cooldown_seconds) >= phone_cooldown_seconds:
                                ev = _make_event(
                                    "mobile_phone_detected",
                                    f"[LIVE] A mobile phone was detected at {self.location}. Human verification required.",
                                    self.masked_source,
                                    now_sec,
                                    confidence,
                                    track_id=track_id,
                                    camera_name=self.camera_name,
                                    location=self.location,
                                )
                                new_events.append(ev)
                                frame_snapshot_ids.append(ev["id"])
                                last_event_second[key] = now_sec

                self.unique_people = len(unique_person_ids)
                self.active_people = people_in_frame

                hud_text = f"LIVE | {self.camera_name} | People: {self.unique_people} | Alerts: {self.alerts_count + len(new_events)}"
                cv2.rectangle(annotated, (10, 10), (10 + len(hud_text) * 9 + 16, 38), (12, 18, 32), -1)
                cv2.putText(
                    annotated,
                    hud_text,
                    (18, 29),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.52,
                    (52, 211, 153),
                    1,
                    cv2.LINE_AA,
                )

                if new_events:
                    for ev_id in frame_snapshot_ids:
                        cv2.imwrite(
                            str(SNAPSHOT_DIR / f"{ev_id}.jpg"),
                            annotated,
                            [int(cv2.IMWRITE_JPEG_QUALITY), 88],
                        )
                    try:
                        insert_events(new_events)
                        self.alerts_count += len(new_events)
                    except Exception as exc:
                        self.last_error = f"Database write error: {exc}"

                ok_enc, buf = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
                if ok_enc:
                    with self._lock:
                        self._latest_jpeg = buf.tobytes()

                frame_index += 1
                fps_frames += 1
                elapsed = time.time() - fps_window_start
                if elapsed >= 1.0:
                    self.fps = fps_frames / elapsed
                    fps_frames = 0
                    fps_window_start = time.time()
        except Exception as exc:
            self.status = "error"
            self.last_error = str(exc)
        finally:
            if cap is not None:
                cap.release()
            if self.frames_processed > 0:
                try:
                    insert_session(
                        {
                            "id": f"live-{self.camera_id}-{uuid.uuid4().hex[:8]}",
                            "mode": "live",
                            "camera_name": self.camera_name,
                            "location": self.location,
                            "source_label": self.masked_source,
                            "frames_total": frame_index,
                            "frames_analyzed": self.frames_processed,
                            "duration_seconds": round(max(0.0, time.time() - self.started_at), 2),
                            "unique_tracked_ids": self.unique_people,
                            "person_detections": 0,
                            "phone_detections": 0,
                            "event_count": self.alerts_count,
                        }
                    )
                except Exception:
                    pass
            if self.status != "error":
                self.status = "stopped"


class CameraManager:
    """Thread-safe registry for active live CCTV sessions."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sessions: dict[str, LiveCameraSession] = {}

    def start_camera(
        self,
        camera_name: str,
        location: str,
        source_type: str,
        source: str,
        zone: dict[str, float] | None,
        dwell_enabled: bool = True,
        dwell_seconds: float = 20.0,
        camera_id: str | None = None,
    ) -> dict[str, Any]:
        cid = camera_id or str(uuid.uuid4())[:8]
        with self._lock:
            existing = self._sessions.get(cid)
            if existing:
                existing.stop()
            session = LiveCameraSession(
                camera_id=cid,
                camera_name=camera_name,
                location=location,
                source_type=source_type,
                source=source,
                zone=zone,
                dwell_enabled=dwell_enabled,
                dwell_seconds=dwell_seconds,
            )
            self._sessions[cid] = session
            session.start()
        return session.snapshot_status()

    def stop_camera(self, camera_id: str, remove: bool = False) -> dict[str, Any] | None:
        with self._lock:
            session = self._sessions.get(camera_id)
            if not session:
                return None
            session.stop()
            snap = session.snapshot_status()
            if remove:
                self._sessions.pop(camera_id, None)
            return snap

    def get_camera(self, camera_id: str) -> LiveCameraSession | None:
        with self._lock:
            return self._sessions.get(camera_id)

    def list_cameras(self) -> list[dict[str, Any]]:
        with self._lock:
            return [s.snapshot_status() for s in self._sessions.values()]

    def stop_all(self) -> None:
        with self._lock:
            sessions = list(self._sessions.values())
            self._sessions.clear()
        for session in sessions:
            session.stop()

    def iter_mjpeg(self, camera_id: str) -> Iterator[bytes]:
        session = self.get_camera(camera_id)
        if not session:
            return
        while session.is_running() or session.status in {"starting", "reconnecting"}:
            frame = session.get_latest_jpeg()
            if frame is not None:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
                )
            time.sleep(0.08)


camera_manager = CameraManager()
