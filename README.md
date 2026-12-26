# VIGIL AI — Intelligent Surveillance Prototype

**Team Dominator** · Stages 1–6 Complete · Stage 7 Audited & Stabilized

A local full-stack intelligent video-surveillance platform combining **React.js + Vite**, **Python + FastAPI**, **YOLO11n + ByteTrack**, **OpenCV + FFmpeg**, and **SQLite**.

## Features

- **AI Object Detection (Stage 1):** Pretrained YOLO11n CPU inference detecting people and mobile phones (COCO class `67`).
- **Restricted-Zone Detection (Stage 2):** Interactive drag-to-draw zone editor mapped 1:1 to exact video aspect ratio, plus browser-playable **H.264 (`avc1`)** annotated video output via FFmpeg.
- **ByteTrack & Dwell-Time Monitoring (Stage 3):** Session-isolated person tracking IDs, movement trail polylines, outside→inside→outside entry/exit state machine, duplicate alert suppression, and configurable prolonged-presence alerts.
- **Intelligent Incident Management (Stage 4):** Automatic annotated JPEG evidence snapshots, Evidence Preview Modal, `High` / `Medium` / `Info` severity badges, camera/location metadata, operator review notes, and filtered CSV/JSON exports.
- **Live CCTV Integration (Stage 5):** Laptop webcam and RTSP/IP camera streams with isolated per-camera ByteTrack workers, credential masking, automatic reconnection, bounded memory, and live MJPEG streaming.
- **Analytics & Monitoring (Stage 6):** Real SQLite session summaries (`analysis_sessions`), Daily/Weekly (**ISO 8601**)/Monthly trends, event & severity distribution charts, camera-wise analytics table, date/camera/severity filters, and summary CSV/JSON exports.

## Requirements (Windows)

- **Python 3.11** (use `py -3.11` if another Python version is default)
- **Node.js 20.19+ or 22.12+** (tested on v24.18.0)
- **FFmpeg** (optional but strongly recommended for browser-playable H.264 output)

## Quick Start

### 1. Backend
```powershell
cd backend
setup_backend.bat   # First time only (creates .venv with Python 3.11)
run_backend.bat     # Starts FastAPI on http://127.0.0.1:8000
```
Verify: `http://127.0.0.1:8000/api/health` · Swagger docs: `http://127.0.0.1:8000/docs`

### 2. Frontend Dashboard
```powershell
cd frontend
install_dashboard.bat  # First time only (npm install)
run_dashboard.bat      # Starts Vite on http://127.0.0.1:5173
```

### 3. Automated Tests & Production Build
```powershell
# Backend regression suite
cd backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# Frontend production build
cd frontend
npm run build
```

## Key API Endpoints

- `GET /api/health` — Backend status & model info
- `GET /api/stats` — Aggregate event & severity counters
- `POST /api/analyze` — Upload & analyze video (`.mp4`, `.avi`, `.mov`, `.mkv`, ≤ 100 MB)
- `GET /api/events` — Filtered incident history
- `GET /api/events/export?format=csv|json` — Export incidents
- `PATCH /api/events/{event_id}/review` — Update review status & operator notes
- `GET /outputs/{filename}` · `GET /snapshots/{filename}` — Annotated video & JPEG evidence
- `GET /api/live/cameras` · `POST /api/live/cameras/start` · `POST /api/live/cameras/{id}/stop` · `GET /api/live/cameras/{id}/stream`
- `GET /api/analytics` · `GET /api/analytics/export?format=csv|json`

## Documentation

- [STAGE_7_FINAL_AUDIT.md](./STAGE_7_FINAL_AUDIT.md) — Defects found/fixed and 7-area audit report
- [TEST_RESULTS.md](./TEST_RESULTS.md) — Automated, build, security, and end-to-end test evidence
- [KNOWN_LIMITATIONS.md](./KNOWN_LIMITATIONS.md) — Honest prototype limitations and demo safety notes
