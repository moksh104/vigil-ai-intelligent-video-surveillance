# VIGIL AI — Test Results

**Run Date:** 2026-12-26  
**Environment:** Windows, Python 3.11 (`.venv`), Node.js v24.18.0, npm 11.16.0, FFmpeg installed

## 1. Automated Backend Regression Suite

Command:
```powershell
cd backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

| Test | Result |
| :--- | :--- |
| `test_camera_manager_lifecycle_isolation` | PASS |
| `test_credential_masking` | PASS |
| `test_empty_database_analytics_graceful` | PASS |
| `test_iso_week_aggregation_including_year_boundaries` | PASS |
| `test_legacy_stage2_migration_preserves_records` | PASS |
| `test_review_and_notes_persistence` | PASS |
| `test_session_summary_aggregation` | PASS |
| `test_zone_geometry_and_severity_rules` | PASS |

**Summary:** `Ran 8 tests in 0.178s — OK`

## 2. Frontend Production Build

Command:
```powershell
cd frontend
npm run build
```

- `dist/index.html` — `0.56 kB`
- `dist/assets/index-tCFMPsrz.css` — `25.10 kB`
- `dist/assets/index-B3ZgrZJa.js` — `264.63 kB`
- **Result:** `BUILD OK` (`896ms`, 0 errors)

## 3. Live End-to-End & Security Checks

| Check | Expected | Actual | Result |
| :--- | :--- | :--- | :--- |
| `GET /api/analytics?bucket=week` (`2026-12-26`) | `2026-W52` | `{"period":"2026-W52","total":13,"high_severity":2}` | PASS |
| `GET /outputs/..%2F..%2Fapp%2Fmain.py` | `404` | `404` | PASS |
| `GET /snapshots/..%2F..%2Fapp%2Fmain.py` | `404` | `404` | PASS |
| `POST /api/analyze` with `.exe` file | `400` | `400` | PASS |
| `POST /api/analyze` with out-of-bounds zone | `400` | `400` | PASS |
| `GET /api/stats` consistency | `13` total | `13` total (`12` pending, `10` zone, `3` dwell, `2` high, `11` medium) | PASS |
| `GET http://127.0.0.1:5173/` | `200` | `200` | PASS |
| Prior H.264 output video (`ffprobe`) | `h264 / avc1` | `codec_name=h264, codec_tag_string=avc1, yuv420p` | PASS |
| Prior JPEG evidence snapshot | `200 image/jpeg` | `200 image/jpeg` (`81,925` bytes) | PASS |
| Prior RTSP credential masking | Password redacted | `rtsp://***:***@127.0.0.1:19999/test` | PASS |
