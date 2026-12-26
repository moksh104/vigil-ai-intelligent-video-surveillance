# VIGIL AI — Known Limitations

This document records the honest, verified limitations of Prototype v0.6 for presentation and future engineering.

## 1. AI & Computer Vision
- **Session-scoped tracking IDs:** ByteTrack IDs identify objects within a single video or live camera session only. They are **not** permanent real-world identities, and IDs may switch under heavy occlusion, rapid camera motion, or missed detections.
- **Mobile phone detection:** Relies on pretrained COCO class `67 (cell phone)` in `yolo11n.pt`. Small, angled, or partially occluded phones may be missed. No real-world phone-holding clip has been validated yet.
- **No cheating or intent recognition:** Alerts flag observable conditions (phone object, zone entry, prolonged presence) for **human verification** only.
- **Panning test vs. real CCTV validation:** Automated end-to-end tests used a panning clip built from Ultralytics' `bus.jpg`. Before production or final grading, validate with genuine fixed-camera footage of moving people entering, dwelling, exiting, and re-entering.

## 2. Live CCTV & Performance
- **CPU-only inference by default:** Running multiple simultaneous RTSP/webcam feeds on CPU reduces per-camera FPS. Recommended baseline on Intel Core Ultra 5 (16 GB RAM): 1–2 live feeds at `imgsz=640`, stride `2`.
- **Live webcam/RTSP hardware:** Lifecycle, credential masking, and isolation are verified automatically, but physical webcam and external RTSP camera streams should be tested on the target network.
- **Live session frame-level detection counts:** Stopped live sessions record `frames_total`, `frames_analyzed`, `unique_tracked_ids`, and `event_count`; per-frame `person_detections`/`phone_detections` counters are currently populated for uploaded video sessions.

## 3. Security & Deployment
- **No authentication / RBAC:** Designed for local single-operator demonstration on `127.0.0.1`. Do **not** expose directly to the public internet without adding authentication, HTTPS, and reverse-proxy controls.
- **Local storage:** SQLite (`vigil_ai.db`), output MP4s, and evidence JPEGs are stored locally on disk without automated retention cleanup.
- **Legacy events:** Events recorded before Stage 4 do not have JPEG snapshots or session rows (`analysis_sessions`), so they display gracefully as legacy records.
