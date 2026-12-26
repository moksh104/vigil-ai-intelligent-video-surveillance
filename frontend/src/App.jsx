import { useEffect, useMemo, useRef, useState } from 'react';

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

/* Crisp inline SVG icons */
const Icon = {
  grid: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="3" width="7" height="7" rx="1.5" />
      <rect x="14" y="3" width="7" height="7" rx="1.5" />
      <rect x="3" y="14" width="7" height="7" rx="1.5" />
      <rect x="14" y="14" width="7" height="7" rx="1.5" />
    </svg>
  ),
  video: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="m22 8-6 4 6 4V8Z" />
      <rect x="2" y="6" width="14" height="12" rx="2" />
    </svg>
  ),
  shield: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" />
      <path d="M12 8v4" />
      <path d="M12 16h.01" />
    </svg>
  ),
  phone: () => (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="6" y="2" width="12" height="20" rx="2" />
      <path d="M12 18h.01" />
    </svg>
  ),
  zone: () => (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 7V5a2 2 0 0 1 2-2h2" />
      <path d="M17 3h2a2 2 0 0 1 2 2v2" />
      <path d="M21 17v2a2 2 0 0 1-2 2h-2" />
      <path d="M7 21H5a2 2 0 0 1-2-2v-2" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  ),
  clock: () => (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" />
      <path d="M12 6v6l4 2" />
    </svg>
  ),
  activity: () => (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 12h-4l-3 9L9 3l-3 9H2" />
    </svg>
  ),
  upload: () => (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
      <polyline points="17 8 12 3 7 8" />
      <line x1="12" y1="3" x2="12" y2="15" />
    </svg>
  ),
  refresh: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8" />
      <path d="M21 3v5h-5" />
    </svg>
  ),
  play: () => (
    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polygon points="6 3 20 12 6 21 6 3" />
    </svg>
  ),
  download: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
      <polyline points="7 10 12 15 17 10" />
      <line x1="12" y1="15" x2="12" y2="3" />
    </svg>
  ),
  check: () => (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="20 6 9 17 4 12" />
    </svg>
  ),
  arrowRight: () => (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <path d="M5 12h14" />
      <path d="m12 5 7 7-7 7" />
    </svg>
  ),
};

function formatTime(seconds) {
  const total = Math.max(0, Math.floor(Number(seconds) || 0));
  return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`;
}

function eventLabel(type) {
  if (type === 'mobile_phone_detected') return 'Mobile phone detected';
  if (type === 'restricted_zone_entry') return 'Restricted-zone entry';
  if (type === 'prolonged_presence') return 'Prolonged presence';
  return type;
}

function clamp(val, min, max) {
  return Math.max(min, Math.min(max, Math.round(val)));
}

const APP_VERSION = 'v0.6';
const PAGE_SIZE = 10;

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [page, setPage] = useState(1);
  const [health, setHealth] = useState('checking');
  const [stats, setStats] = useState({ total_events: 0, pending_events: 0, phone_events: 0, restricted_zone_events: 0, dwell_events: 0 });
  const [events, setEvents] = useState([]);
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');
  const [videoRatio, setVideoRatio] = useState('16 / 9');
  const [videoDims, setVideoDims] = useState(null);
  const [draggingFile, setDraggingFile] = useState(false);

  const [zoneEnabled, setZoneEnabled] = useState(true);
  const [zoneX, setZoneX] = useState(55);
  const [zoneY, setZoneY] = useState(15);
  const [zoneWidth, setZoneWidth] = useState(35);
  const [zoneHeight, setZoneHeight] = useState(70);
  const [dwellEnabled, setDwellEnabled] = useState(true);
  const [dwellSeconds, setDwellSeconds] = useState(20);
  const [cameraName, setCameraName] = useState('Camera 01');
  const [locationName, setLocationName] = useState('Exam Hall A');

  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  const [filterType, setFilterType] = useState('all');
  const [severityFilter, setSeverityFilter] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedEvent, setSelectedEvent] = useState(null);
  const [reviewNote, setReviewNote] = useState('');
  const [savingReview, setSavingReview] = useState(false);

  // Stage 5: Live CCTV state
  const [liveCameras, setLiveCameras] = useState([]);
  const [liveSourceType, setLiveSourceType] = useState('webcam');
  const [liveWebcamIndex, setLiveWebcamIndex] = useState(0);
  const [liveStreamUrl, setLiveStreamUrl] = useState('');
  const [liveCamName, setLiveCamName] = useState('Webcam 01');
  const [liveLocation, setLiveLocation] = useState('Desk Monitor');
  const [liveBusy, setLiveBusy] = useState(false);
  const [liveError, setLiveError] = useState('');

  // Stage 6: Analytics & Monitoring state
  const [analytics, setAnalytics] = useState(null);
  const [analyticsBucket, setAnalyticsBucket] = useState('day');
  const [analyticsCamera, setAnalyticsCamera] = useState('');
  const [analyticsEventType, setAnalyticsEventType] = useState('');
  const [analyticsSeverity, setAnalyticsSeverity] = useState('');
  const [analyticsDateFrom, setAnalyticsDateFrom] = useState('');
  const [analyticsDateTo, setAnalyticsDateTo] = useState('');

  const canvasRef = useRef(null);
  const dragStartRef = useRef(null);

  async function fetchAnalytics(opts = {}) {
    const params = new URLSearchParams({ bucket: opts.bucket ?? analyticsBucket });
    const cam = opts.camera ?? analyticsCamera;
    const evType = opts.eventType ?? analyticsEventType;
    const sev = opts.severity ?? analyticsSeverity;
    const dFrom = opts.dateFrom ?? analyticsDateFrom;
    const dTo = opts.dateTo ?? analyticsDateTo;
    if (cam) params.set('camera_name', cam);
    if (evType) params.set('event_type', evType);
    if (sev) params.set('severity', sev);
    if (dFrom) params.set('date_from', dFrom);
    if (dTo) params.set('date_to', dTo);
    try {
      const res = await fetch(`${API}/api/analytics?${params.toString()}`);
      if (res.ok) setAnalytics(await res.json());
    } catch {
      // handled by main health poll
    }
  }

  function buildAnalyticsExportUrl(format) {
    const params = new URLSearchParams({ format, bucket: analyticsBucket });
    if (analyticsCamera) params.set('camera_name', analyticsCamera);
    if (analyticsEventType) params.set('event_type', analyticsEventType);
    if (analyticsSeverity) params.set('severity', analyticsSeverity);
    if (analyticsDateFrom) params.set('date_from', analyticsDateFrom);
    if (analyticsDateTo) params.set('date_to', analyticsDateTo);
    return `${API}/api/analytics/export?${params.toString()}`;
  }

  async function refresh() {
    try {
      const [healthResponse, statsResponse, eventsResponse, liveResponse] = await Promise.all([
        fetch(`${API}/api/health`),
        fetch(`${API}/api/stats`),
        fetch(`${API}/api/events?limit=100`),
        fetch(`${API}/api/live/cameras`),
      ]);
      if (!healthResponse.ok || !statsResponse.ok || !eventsResponse.ok) throw new Error('API unavailable');
      setHealth('online');
      setStats(await statsResponse.json());
      setEvents(await eventsResponse.json());
      if (liveResponse.ok) setLiveCameras(await liveResponse.json());
    } catch {
      setHealth('offline');
    }
  }

  useEffect(() => {
    refresh();
    fetchAnalytics();
    const timer = setInterval(refresh, 10000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    fetchAnalytics();
  }, [analyticsBucket, analyticsCamera, analyticsEventType, analyticsSeverity, analyticsDateFrom, analyticsDateTo]);

  useEffect(() => {
    if (!file) {
      setPreviewUrl('');
      return undefined;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const outputUrl = useMemo(() => (result?.output_url ? `${API}${result.output_url}` : ''), [result]);

  const filteredEvents = useMemo(() => {
    return events.filter((ev) => {
      if (filterType === 'pending' && ev.reviewed) return false;
      if (filterType === 'reviewed' && !ev.reviewed) return false;
      if (filterType === 'phone' && ev.event_type !== 'mobile_phone_detected') return false;
      if (filterType === 'zone' && ev.event_type !== 'restricted_zone_entry') return false;
      if (filterType === 'dwell' && ev.event_type !== 'prolonged_presence') return false;
      if (severityFilter !== 'all' && (ev.severity || 'Medium').toLowerCase() !== severityFilter) return false;
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        return (
          (ev.source_video || '').toLowerCase().includes(q) ||
          (ev.camera_name || '').toLowerCase().includes(q) ||
          (ev.location || '').toLowerCase().includes(q) ||
          (ev.notes || '').toLowerCase().includes(q) ||
          eventLabel(ev.event_type).toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [events, filterType, severityFilter, searchQuery]);

  const totalPages = Math.max(1, Math.ceil(filteredEvents.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pagedEvents = filteredEvents.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  useEffect(() => {
    setPage(1);
  }, [filterType, severityFilter, searchQuery]);

  function buildExportUrl(format) {
    const params = new URLSearchParams({ format });
    if (severityFilter !== 'all') params.set('severity', severityFilter);
    if (filterType === 'pending') params.set('reviewed', '0');
    if (filterType === 'reviewed') params.set('reviewed', '1');
    if (filterType === 'phone') params.set('event_type', 'mobile_phone_detected');
    if (filterType === 'zone') params.set('event_type', 'restricted_zone_entry');
    if (filterType === 'dwell') params.set('event_type', 'prolonged_presence');
    if (searchQuery.trim()) params.set('search', searchQuery.trim());
    return `${API}/api/events/export?${params.toString()}`;
  }

  function handleSelectFile(nextFile) {
    if (!nextFile) return;
    setError('');
    setMessage('');
    setResult(null);
    const allowed = /\.(mp4|avi|mov|mkv)$/i;
    if (!allowed.test(nextFile.name)) {
      setError(`Unsupported file "${nextFile.name}". Please upload an MP4, AVI, MOV, or MKV video.`);
      return;
    }
    if (nextFile.size > 100 * 1024 * 1024) {
      setError(`"${nextFile.name}" exceeds the 100 MB prototype upload limit.`);
      return;
    }
    setVideoDims(null);
    setVideoRatio('16 / 9');
    setFile(nextFile);
  }

  function handleDrop(e) {
    e.preventDefault();
    setDraggingFile(false);
    const dropped = e.dataTransfer?.files?.[0];
    if (dropped) handleSelectFile(dropped);
  }

  function applyPreset(x, y, w, h) {
    setZoneX(x);
    setZoneY(y);
    setZoneWidth(w);
    setZoneHeight(h);
  }

  function getPointerPct(e) {
    const rect = canvasRef.current?.getBoundingClientRect();
    if (!rect || rect.width === 0 || rect.height === 0) return null;
    const clientX = e.touches ? e.touches[0].clientX : e.clientX;
    const clientY = e.touches ? e.touches[0].clientY : e.clientY;
    return {
      x: clamp(((clientX - rect.left) / rect.width) * 100, 0, 100),
      y: clamp(((clientY - rect.top) / rect.height) * 100, 0, 100),
    };
  }

  function onCanvasPointerDown(e) {
    if (!zoneEnabled) return;
    e.preventDefault();
    const pt = getPointerPct(e);
    if (!pt) return;
    dragStartRef.current = pt;
    e.currentTarget.setPointerCapture?.(e.pointerId);
  }

  function onCanvasPointerMove(e) {
    if (!dragStartRef.current) return;
    const pt = getPointerPct(e);
    if (!pt) return;
    const start = dragStartRef.current;
    const left = Math.min(start.x, pt.x);
    const top = Math.min(start.y, pt.y);
    const width = Math.max(5, Math.abs(pt.x - start.x));
    const height = Math.max(5, Math.abs(pt.y - start.y));
    setZoneX(left);
    setZoneY(top);
    setZoneWidth(Math.min(width, 100 - left));
    setZoneHeight(Math.min(height, 100 - top));
  }

  function onCanvasPointerUp() {
    dragStartRef.current = null;
  }

  async function analyze(event) {
    event.preventDefault();
    setError('');
    setMessage('');
    setResult(null);
    if (!file) {
      setError('Please choose a video file first.');
      return;
    }
    if (file.size > 100 * 1024 * 1024) {
      setError('The prototype upload limit is 100 MB.');
      return;
    }
    if (zoneEnabled && (zoneWidth <= 0 || zoneHeight <= 0 || zoneX + zoneWidth > 100 || zoneY + zoneHeight > 100)) {
      setError('The restricted zone must stay within the frame (0–100%).');
      return;
    }

    const form = new FormData();
    form.append('file', file);
    form.append('zone_enabled', String(zoneEnabled));
    form.append('zone_x', String(zoneX / 100));
    form.append('zone_y', String(zoneY / 100));
    form.append('zone_width', String(zoneWidth / 100));
    form.append('zone_height', String(zoneHeight / 100));
    form.append('dwell_enabled', String(dwellEnabled));
    form.append('dwell_seconds', String(dwellSeconds));
    form.append('camera_name', cameraName.trim() || 'Uploaded Clip');
    form.append('location', locationName.trim() || 'Main Hall');

    setBusy(true);
    setMessage('Running YOLO11n inference on CPU. The very first run downloads yolo11n.pt weights automatically.');
    try {
      const response = await fetch(`${API}/api/analyze`, { method: 'POST', body: form });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || 'Video analysis failed.');
      setResult(payload);
      setMessage('Analysis complete. Check the annotated video and review flagged events below.');
      await refresh();
    } catch (err) {
      setError(err.message || 'Could not connect to the VIGIL AI backend.');
      setMessage('');
    } finally {
      setBusy(false);
    }
  }

  async function markReviewed(id, reviewed, notes = null) {
    setSavingReview(true);
    try {
      const form = new FormData();
      form.append('reviewed', String(reviewed));
      if (notes !== null) form.append('notes', notes);
      const response = await fetch(`${API}/api/events/${id}/review`, { method: 'PATCH', body: form });
      if (!response.ok) throw new Error('Could not update event status.');
      await refresh();
      if (selectedEvent && selectedEvent.id === id) {
        setSelectedEvent((prev) => (prev ? { ...prev, reviewed: reviewed ? 1 : 0, notes: notes !== null ? notes : prev.notes } : null));
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingReview(false);
    }
  }

  function openEvidence(ev) {
    setSelectedEvent(ev);
    setReviewNote(ev.notes || '');
  }

  async function startLiveCamera(e) {
    e.preventDefault();
    setLiveError('');
    if (liveSourceType === 'rtsp' && !liveStreamUrl.trim()) {
      setLiveError('Enter an RTSP or HTTP camera stream URL.');
      return;
    }
    const form = new FormData();
    form.append('source_type', liveSourceType);
    form.append('webcam_index', String(liveWebcamIndex));
    form.append('stream_url', liveStreamUrl.trim());
    form.append('camera_name', liveCamName.trim() || 'Live Camera');
    form.append('location', liveLocation.trim() || 'Main Hall');
    form.append('zone_enabled', String(zoneEnabled));
    form.append('zone_x', String(zoneX / 100));
    form.append('zone_y', String(zoneY / 100));
    form.append('zone_width', String(zoneWidth / 100));
    form.append('zone_height', String(zoneHeight / 100));
    form.append('dwell_enabled', String(dwellEnabled));
    form.append('dwell_seconds', String(dwellSeconds));

    setLiveBusy(true);
    try {
      const response = await fetch(`${API}/api/live/cameras/start`, { method: 'POST', body: form });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || 'Could not start live camera.');
      if (liveSourceType === 'rtsp') setLiveStreamUrl('');
      await refresh();
    } catch (err) {
      setLiveError(err.message || 'Failed to start live monitoring.');
    } finally {
      setLiveBusy(false);
    }
  }

  async function stopLiveCamera(cameraId, remove = false) {
    setLiveError('');
    try {
      const response = await fetch(`${API}/api/live/cameras/${cameraId}/stop?remove=${remove}`, { method: 'POST' });
      if (!response.ok) throw new Error('Could not stop camera.');
      await refresh();
    } catch (err) {
      setLiveError(err.message);
    }
  }

  const pageMeta = {
    overview: {
      eyebrow: `Team Dominator · Release ${APP_VERSION}`,
      title: 'Surveillance Overview',
      subtitle: 'See more. Detect smarter. Respond faster — live monitoring, incident evidence, and analytics.',
    },
    analysis: {
      eyebrow: 'YOLO11n · Video Pipeline',
      title: 'Video Analysis Studio',
      subtitle: 'Drag and drop a recording, draw the restricted zone over the real frame, and run object detection.',
    },
    live: {
      eyebrow: 'Stage 5 · Real-Time Feeds',
      title: 'Live CCTV Monitoring',
      subtitle: 'Connect laptop webcams or RTSP/IP cameras for live YOLO11n detection, ByteTrack tracking, and alerts.',
    },
    incidents: {
      eyebrow: 'SQLite · Incident Log',
      title: 'Incident History',
      subtitle: 'Search, filter, and verify automated alerts before treating them as policy violations.',
    },
    analytics: {
      eyebrow: 'Stage 6 · Operational Insights',
      title: 'Analytics & Monitoring',
      subtitle: 'Real SQLite aggregations, camera-wise breakdowns, time-series trends, and exportable reports.',
    },
  }[activeTab];

  const showStats = activeTab === 'overview';
  const showWorkspace = activeTab === 'overview' || activeTab === 'analysis';
  const showLive = activeTab === 'live';
  const showAnalytics = activeTab === 'analytics';
  const showEvents = activeTab === 'overview' || activeTab === 'incidents';
  const runningLiveCount = liveCameras.filter((c) => c.status === 'running' || c.status === 'starting' || c.status === 'reconnecting').length;

  return (
    <div className={`app-shell ${sidebarCollapsed ? 'sidebar-collapsed' : ''}`}>
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">V</div>
          <div className="brand-text">
            <strong>VIGIL AI</strong>
            <span>INTELLIGENT SURVEILLANCE</span>
          </div>
          <button
            type="button"
            className="collapse-btn"
            onClick={() => setSidebarCollapsed((v) => !v)}
            title={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {sidebarCollapsed ? '›' : '‹'}
          </button>
        </div>

        <div className="nav-section-label">WORKSPACE</div>
        <nav className="nav-list">
          <button
            type="button"
            className={`nav-item ${activeTab === 'overview' ? 'active' : ''}`}
            onClick={() => setActiveTab('overview')}
            aria-label="Overview"
            title="Overview"
          >
            <Icon.grid />
            <span className="nav-label">Overview</span>
          </button>
          <button
            type="button"
            className={`nav-item ${activeTab === 'analysis' ? 'active' : ''}`}
            onClick={() => setActiveTab('analysis')}
            aria-label="Video Analysis"
            title="Video Analysis"
          >
            <Icon.video />
            <span className="nav-label">Video Analysis</span>
          </button>
          <button
            type="button"
            className={`nav-item ${activeTab === 'live' ? 'active' : ''}`}
            onClick={() => setActiveTab('live')}
            aria-label="Live CCTV"
            title="Live CCTV"
          >
            <Icon.activity />
            <span className="nav-label">Live CCTV</span>
            {runningLiveCount > 0 && <span className="nav-badge live">{runningLiveCount} live</span>}
          </button>
        </nav>

        <div className="nav-section-label" style={{ marginTop: '18px' }}>INTELLIGENCE</div>
        <nav className="nav-list">
          <button
            type="button"
            className={`nav-item ${activeTab === 'incidents' ? 'active' : ''}`}
            onClick={() => setActiveTab('incidents')}
            aria-label="Incident History"
            title="Incident History"
          >
            <Icon.shield />
            <span className="nav-label">Incident History</span>
            {stats.pending_events > 0 && <span className="nav-badge">{stats.pending_events}</span>}
          </button>
          <button
            type="button"
            className={`nav-item ${activeTab === 'analytics' ? 'active' : ''}`}
            onClick={() => setActiveTab('analytics')}
            aria-label="Analytics"
            title="Analytics"
          >
            <Icon.zone />
            <span className="nav-label">Analytics</span>
          </button>
        </nav>

        <div className="sidebar-footer">
          <div className="status-card">
            <span className={`status-dot ${health}`} />
            <div>
              <strong>{health === 'online' ? 'Operational' : `Backend ${health}`}</strong>
              <small>FastAPI · 127.0.0.1:8000</small>
            </div>
          </div>
          <div className="sidebar-meta">{APP_VERSION} · Prototype Release</div>
        </div>
      </aside>

      <main className="main-content">
        <div className="main-inner">
          <header className="topbar">
            <div>
              <div className="eyebrow">{pageMeta.eyebrow}</div>
              <h1>{pageMeta.title}</h1>
              <p>{pageMeta.subtitle}</p>
            </div>
            <div className="topbar-actions">
              <div className="pill">
                <span className="live-dot" />
                YOLO11n · ByteTrack · CPU
              </div>
              <button type="button" className="icon-btn" onClick={refresh} title="Refresh stats & events">
                <Icon.refresh />
                Refresh
              </button>
            </div>
          </header>

          {showStats && (
            <>
              <section className="stats-grid">
                <StatCard label="Total events" value={stats.total_events} note="Recorded in SQLite database" icon={<Icon.shield />} tone="info" />
                <StatCard label="Pending review" value={stats.pending_events} note="Awaiting human verification" icon={<Icon.clock />} tone="amber" />
                <StatCard
                  label="Session tracked IDs"
                  value={analytics?.overview?.total_session_unique_ids ?? 0}
                  note="Summed across analysis sessions"
                  icon={<Icon.activity />}
                />
                <StatCard
                  label="Active cameras"
                  value={`${runningLiveCount} / ${liveCameras.length}`}
                  note="Live webcam & RTSP streams"
                  icon={<Icon.video />}
                />
              </section>
              <section className="incident-strip">
                <div className="strip-item">
                  <span>Restricted-zone alerts</span>
                  <strong>{stats.restricted_zone_events}</strong>
                </div>
                <div className="strip-item">
                  <span>Prolonged presence</span>
                  <strong>{stats.dwell_events ?? 0}</strong>
                </div>
                <div className="strip-item">
                  <span>Phone detections</span>
                  <strong>{stats.phone_events}</strong>
                </div>
                <div className="strip-item danger">
                  <span>High severity</span>
                  <strong>{stats.high_severity_events ?? 0}</strong>
                </div>
              </section>
            </>
          )}

          {showWorkspace && (
            <section className="workspace-grid">
              <div className="panel">
                <div className="panel-header">
                  <div>
                    <h2>Analyze a recording</h2>
                    <p>Upload an MP4, AVI, MOV, or MKV clip (up to 100 MB).</p>
                  </div>
                  <span className="step-badge">01 / INPUT</span>
                </div>

                <form onSubmit={analyze}>
                  <label
                    htmlFor="video-file"
                    className={`dropzone ${draggingFile ? 'dragging' : ''} ${file ? 'has-file' : ''}`}
                    onDragOver={(e) => {
                      e.preventDefault();
                      setDraggingFile(true);
                    }}
                    onDragLeave={() => setDraggingFile(false)}
                    onDrop={handleDrop}
                  >
                    <input
                      id="video-file"
                      type="file"
                      accept="video/mp4,video/avi,video/quicktime,video/x-matroska,.mp4,.avi,.mov,.mkv"
                      onChange={(e) => handleSelectFile(e.target.files?.[0])}
                    />
                    {!file ? (
                      <>
                        <div className="upload-icon"><Icon.upload /></div>
                        <strong>Click to choose a CCTV clip or drag &amp; drop it here</strong>
                        <span className="drop-sub">Short 10–30 second clips run fastest on CPU</span>
                      </>
                    ) : (
                      <>
                        <div className="file-info">
                          <div className="upload-icon"><Icon.video /></div>
                          <div className="file-meta">
                            <strong>{file.name}</strong>
                            <span className="drop-sub">
                              {(file.size / (1024 * 1024)).toFixed(2)} MB
                              {videoDims ? ` · ${videoDims.width}×${videoDims.height}` : ''}
                              {' · Ready for analysis'}
                            </span>
                          </div>
                        </div>
                        <div className="file-actions" onClick={(e) => e.preventDefault()}>
                          <button
                            type="button"
                            className="ghost-btn"
                            onClick={() => {
                              setFile(null);
                              setVideoDims(null);
                              setVideoRatio('16 / 9');
                              setResult(null);
                              setMessage('');
                            }}
                          >
                            Clear
                          </button>
                        </div>
                      </>
                    )}
                  </label>

                  <div className="meta-inputs">
                    <label className="text-field">
                      <span>Camera name</span>
                      <input
                        type="text"
                        value={cameraName}
                        maxLength={80}
                        placeholder="Camera 01"
                        onChange={(e) => setCameraName(e.target.value)}
                      />
                    </label>
                    <label className="text-field">
                      <span>Location</span>
                      <input
                        type="text"
                        value={locationName}
                        maxLength={80}
                        placeholder="Exam Hall A"
                        onChange={(e) => setLocationName(e.target.value)}
                      />
                    </label>
                  </div>

                  <div className="config-card">
                    <div className="config-top">
                      <div>
                        <strong>Restricted-zone detection</strong>
                        <small>Draw directly on the frame preview below or adjust percentages.</small>
                      </div>
                      <label className="switch" aria-label="Toggle restricted zone detection">
                        <input type="checkbox" checked={zoneEnabled} onChange={(e) => setZoneEnabled(e.target.checked)} />
                        <span />
                      </label>
                    </div>

                    {zoneEnabled && (
                      <div className="zone-editor-wrap">
                        <div className="zone-toolbar">
                          <span className="zone-hint">Click &amp; drag on the preview to draw the zone</span>
                          <div className="preset-group">
                            <button type="button" className="preset-btn" onClick={() => applyPreset(0, 0, 50, 100)}>Left Half</button>
                            <button type="button" className="preset-btn" onClick={() => applyPreset(25, 15, 50, 70)}>Center</button>
                            <button type="button" className="preset-btn" onClick={() => applyPreset(50, 0, 50, 100)}>Right Half</button>
                            <button type="button" className="preset-btn" onClick={() => applyPreset(55, 15, 35, 70)}>Reset</button>
                          </div>
                        </div>

                        <div
                          ref={canvasRef}
                          className="frame-canvas"
                          style={{ aspectRatio: videoRatio, width: 'auto', maxWidth: '100%', maxHeight: '420px', margin: '0 auto' }}
                          onPointerDown={onCanvasPointerDown}
                          onPointerMove={onCanvasPointerMove}
                          onPointerUp={onCanvasPointerUp}
                          onPointerCancel={onCanvasPointerUp}
                        >
                          {previewUrl ? (
                            <video
                              className="preview-video"
                              src={previewUrl}
                              muted
                              playsInline
                              onLoadedMetadata={(e) => {
                                const w = e.currentTarget.videoWidth;
                                const h = e.currentTarget.videoHeight;
                                if (w > 0 && h > 0) {
                                  setVideoRatio(`${w} / ${h}`);
                                  setVideoDims({ width: w, height: h });
                                }
                              }}
                            />
                          ) : (
                            <div className="canvas-placeholder">
                              <span>16:9 FRAME PREVIEW</span>
                            </div>
                          )}
                          <div
                            className="zone-rect"
                            style={{
                              left: `${zoneX}%`,
                              top: `${zoneY}%`,
                              width: `${zoneWidth}%`,
                              height: `${zoneHeight}%`,
                            }}
                          >
                            <span className="zone-tag">RESTRICTED ZONE</span>
                          </div>
                        </div>

                        <div className="zone-fields">
                          <NumberField label="Left (%)" value={zoneX} onChange={setZoneX} />
                          <NumberField label="Top (%)" value={zoneY} onChange={setZoneY} />
                          <NumberField label="Width (%)" value={zoneWidth} onChange={setZoneWidth} />
                          <NumberField label="Height (%)" value={zoneHeight} onChange={setZoneHeight} />
                        </div>

                        <div className="config-top" style={{ marginTop: '14px', paddingTop: '14px', borderTop: '1px solid var(--border)' }}>
                          <div>
                            <strong>Dwell-time alert</strong>
                            <small>Flag a tracked person remaining inside the zone longer than {dwellSeconds}s.</small>
                          </div>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                            <input
                              type="number"
                              min="1"
                              max="300"
                              value={dwellSeconds}
                              disabled={!dwellEnabled}
                              onChange={(e) => setDwellSeconds(clamp(Number(e.target.value) || 1, 1, 300))}
                              style={{
                                width: '70px',
                                background: 'var(--surface)',
                                border: '1px solid var(--border)',
                                borderRadius: '8px',
                                padding: '6px 8px',
                                color: 'var(--text)',
                                fontFamily: 'var(--font-mono)',
                                fontSize: '13px',
                              }}
                            />
                            <label className="switch" aria-label="Toggle dwell-time alert">
                              <input type="checkbox" checked={dwellEnabled} onChange={(e) => setDwellEnabled(e.target.checked)} />
                              <span />
                            </label>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>

                  <button className="primary-button" type="submit" disabled={busy || health !== 'online'}>
                    {busy ? (
                      <>
                        <span className="spinner" />
                        Analyzing video on CPU…
                      </>
                    ) : (
                      <>
                        Run AI analysis
                        <Icon.arrowRight />
                      </>
                    )}
                  </button>

                  {health !== 'online' && (
                    <div className="notice warn-notice">
                      Backend is currently <strong>{health}</strong>. Make sure FastAPI is running on <code>127.0.0.1:8000</code>.
                    </div>
                  )}
                  {message && (
                    <div className="notice success-notice">
                      <Icon.check />
                      <span>{message}</span>
                    </div>
                  )}
                  {error && <div className="notice error-notice">{error}</div>}
                </form>
              </div>

              <div className="panel output-panel">
                <div className="panel-header">
                  <div>
                    <h2>Annotated output</h2>
                    <p>Review YOLO bounding boxes and summary counts after processing.</p>
                  </div>
                  <span className="step-badge">02 / REVIEW</span>
                </div>

                {result && outputUrl ? (
                  <>
                    <div className="output-video-wrap">
                      <video className="output-video" src={outputUrl} controls />
                    </div>
                    <div className="output-actions">
                      <span className="drop-sub">Output saved to <code>backend/storage/outputs/</code></span>
                      <a className="icon-btn" href={outputUrl} download style={{ textDecoration: 'none' }}>
                        <Icon.download />
                        Download video
                      </a>
                    </div>
                    <div className="result-summary">
                      <SummaryTile label="Unique people" value={result.summary.unique_people ?? result.summary.person_detections} />
                      <SummaryTile label="Frames analyzed" value={result.summary.frames_analyzed} />
                      <SummaryTile label="Phone detections" value={result.summary.phone_detections} />
                      <SummaryTile label="Flagged events" value={result.summary.event_count} />
                    </div>
                  </>
                ) : (
                  <div className="empty-output">
                    <div className="empty-icon-ring"><Icon.play /></div>
                    <h3>No analyzed video yet</h3>
                    <p>Follow three quick steps to run your first detection pass with YOLO11n.</p>
                    <div className="how-steps">
                      <div className="how-step"><span>1</span>Drop a short CCTV-style video clip</div>
                      <div className="how-step"><span>2</span>Drag the orange restricted zone over the frame</div>
                      <div className="how-step"><span>3</span>Click Run AI analysis &amp; review events</div>
                    </div>
                  </div>
                )}
              </div>
            </section>
          )}

          {showLive && (
            <section className="live-layout">
              <div className="panel">
                <div className="panel-header">
                  <div>
                    <h2>Monitoring wall</h2>
                    <p>Real-time MJPEG feeds — each camera runs an isolated YOLO11n + ByteTrack worker.</p>
                  </div>
                  <span className="step-badge">{runningLiveCount} active · {liveCameras.length} configured</span>
                </div>

                {liveCameras.length === 0 ? (
                  <div className="empty-table">
                    No live cameras connected yet. Use the connection panel below to start your laptop webcam or an RTSP stream.
                  </div>
                ) : (
                  <div className="live-grid">
                    {liveCameras.map((cam) => {
                      const active = cam.status === 'running' || cam.status === 'starting' || cam.status === 'reconnecting';
                      return (
                        <div className="live-card" key={cam.camera_id}>
                          <div className="live-card-top">
                            <div>
                              <strong>{cam.camera_name}</strong>
                              <small>{cam.location} · {cam.source}</small>
                            </div>
                            <span className={`cam-status ${cam.status}`}>{cam.status}</span>
                          </div>

                          <div className="live-feed">
                            {active ? (
                              <img src={`${API}${cam.stream_url}`} alt={`${cam.camera_name} live stream`} />
                            ) : (
                              <div className="live-feed-off">Stream {cam.status}</div>
                            )}
                          </div>

                          {cam.last_error && <div className="notice warn-notice" style={{ marginTop: '8px' }}>{cam.last_error}</div>}

                          <div className="live-metrics">
                            <div><span>Unique IDs</span><strong>{cam.unique_people}</strong></div>
                            <div><span>In Frame</span><strong>{cam.active_people}</strong></div>
                            <div><span>Alerts</span><strong>{cam.alerts_count}</strong></div>
                            <div><span>FPS</span><strong>{cam.fps}</strong></div>
                          </div>

                          <div className="row-actions" style={{ marginTop: '10px' }}>
                            {active && (
                              <button type="button" className="action-btn reopen" onClick={() => stopLiveCamera(cam.camera_id, false)}>
                                Stop
                              </button>
                            )}
                            <button type="button" className="ghost-btn" onClick={() => stopLiveCamera(cam.camera_id, true)}>
                              Remove
                            </button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              <div className="panel">
                <div className="panel-header">
                  <div>
                    <h2>Connect a camera source</h2>
                    <p>Applies your configured restricted-zone &amp; dwell rules ({zoneEnabled ? `${zoneX}%,${zoneY}% ${zoneWidth}×${zoneHeight}%` : 'zone off'}, dwell {dwellEnabled ? `${dwellSeconds}s` : 'off'}).</p>
                  </div>
                  <div className="source-tabs">
                    <button
                      type="button"
                      className={`chip ${liveSourceType === 'webcam' ? 'active' : ''}`}
                      onClick={() => setLiveSourceType('webcam')}
                    >
                      Laptop Webcam
                    </button>
                    <button
                      type="button"
                      className={`chip ${liveSourceType === 'rtsp' ? 'active' : ''}`}
                      onClick={() => setLiveSourceType('rtsp')}
                    >
                      RTSP / IP Camera
                    </button>
                  </div>
                </div>

                <form onSubmit={startLiveCamera} className="live-connect-form">
                  <label className="text-field">
                    <span>Camera name</span>
                    <input type="text" value={liveCamName} maxLength={80} onChange={(e) => setLiveCamName(e.target.value)} />
                  </label>
                  <label className="text-field">
                    <span>Location</span>
                    <input type="text" value={liveLocation} maxLength={80} onChange={(e) => setLiveLocation(e.target.value)} />
                  </label>
                  {liveSourceType === 'webcam' ? (
                    <label className="text-field">
                      <span>Device index</span>
                      <input
                        type="number"
                        min="0"
                        max="16"
                        value={liveWebcamIndex}
                        onChange={(e) => setLiveWebcamIndex(clamp(Number(e.target.value) || 0, 0, 16))}
                      />
                    </label>
                  ) : (
                    <label className="text-field">
                      <span>RTSP / HTTP URL (credentials redacted)</span>
                      <input
                        type="password"
                        autoComplete="off"
                        placeholder="rtsp://user:pass@192.168.1.50:554/stream1"
                        value={liveStreamUrl}
                        onChange={(e) => setLiveStreamUrl(e.target.value)}
                      />
                    </label>
                  )}
                  <button className="primary-button compact-btn" type="submit" disabled={liveBusy || health !== 'online'}>
                    {liveBusy ? 'Starting…' : 'Start monitoring'}
                  </button>
                </form>
                {liveError && <div className="notice error-notice">{liveError}</div>}
              </div>
            </section>
          )}

          {showAnalytics && (
            <section className="analytics-layout">
              <div className="panel">
                <div className="panel-header">
                  <div>
                    <h2>Report filters</h2>
                    <p>Filter real SQLite incident records and session summaries.</p>
                  </div>
                  <div className="export-group">
                    <a className="icon-btn" href={buildAnalyticsExportUrl('csv')} download="vigil_ai_analytics.csv" style={{ textDecoration: 'none' }}>
                      <Icon.download />
                      Summary CSV
                    </a>
                    <a className="icon-btn" href={buildAnalyticsExportUrl('json')} download="vigil_ai_analytics.json" style={{ textDecoration: 'none' }}>
                      <Icon.download />
                      Summary JSON
                    </a>
                  </div>
                </div>

                <div className="analytics-filters">
                  <div className="filter-chips">
                    {[
                      ['day', 'Daily'],
                      ['week', 'Weekly'],
                      ['month', 'Monthly'],
                    ].map(([val, lbl]) => (
                      <button
                        key={val}
                        type="button"
                        className={`chip ${analyticsBucket === val ? 'active' : ''}`}
                        onClick={() => setAnalyticsBucket(val)}
                      >
                        {lbl}
                      </button>
                    ))}
                  </div>
                  <div className="analytics-controls-right">
                    <input
                      type="date"
                      className="severity-select"
                      value={analyticsDateFrom}
                      onChange={(e) => setAnalyticsDateFrom(e.target.value)}
                      title="Date from"
                    />
                    <input
                      type="date"
                      className="severity-select"
                      value={analyticsDateTo}
                      onChange={(e) => setAnalyticsDateTo(e.target.value)}
                      title="Date to"
                    />
                    <select className="severity-select" value={analyticsCamera} onChange={(e) => setAnalyticsCamera(e.target.value)}>
                      <option value="">All Cameras</option>
                      {(analytics?.available_cameras || []).map((cam) => (
                        <option key={cam} value={cam}>{cam}</option>
                      ))}
                    </select>
                    <select className="severity-select" value={analyticsEventType} onChange={(e) => setAnalyticsEventType(e.target.value)}>
                      <option value="">All Events</option>
                      <option value="restricted_zone_entry">Restricted-Zone Entry</option>
                      <option value="prolonged_presence">Prolonged Presence</option>
                      <option value="mobile_phone_detected">Mobile Phone</option>
                    </select>
                    <select className="severity-select" value={analyticsSeverity} onChange={(e) => setAnalyticsSeverity(e.target.value)}>
                      <option value="">All Severities</option>
                      <option value="High">High</option>
                      <option value="Medium">Medium</option>
                      <option value="Info">Info</option>
                    </select>
                  </div>
                </div>
              </div>

              {analytics && (
                <>
                  <div className="stats-grid">
                    <StatCard
                      label="Total incidents"
                      value={analytics.overview.total_events}
                      note={`${analytics.overview.pending_events} pending · ${analytics.overview.reviewed_events} reviewed`}
                      icon={<Icon.shield />}
                      tone="info"
                    />
                    <StatCard
                      label="Object detections"
                      value={analytics.overview.total_object_detections}
                      note={`Frame-level (${analytics.overview.total_person_detections} person, ${analytics.overview.total_phone_detections} phone)`}
                      icon={<Icon.zone />}
                    />
                    <StatCard
                      label="Session tracked IDs"
                      value={analytics.overview.total_session_unique_ids}
                      note={`Across ${analytics.overview.total_sessions} session(s), not permanent identities`}
                      icon={<Icon.activity />}
                      tone="amber"
                    />
                    <StatCard
                      label="Live cameras"
                      value={`${analytics.cameras_status.connected} / ${analytics.cameras_status.total}`}
                      note={`${analytics.cameras_status.active} active · ${analytics.cameras_status.disconnected} disconnected`}
                      icon={<Icon.video />}
                    />
                  </div>

                  <div className="analytics-charts-grid">
                    <div className="panel">
                      <div className="panel-header">
                        <div>
                          <h2>Incident trend ({analytics.bucket})</h2>
                          <p>Actual incident counts grouped by timestamp.</p>
                        </div>
                        <span className="step-badge">MOST ACTIVE: {analytics.overview.most_active_camera || '—'}</span>
                      </div>
                      {analytics.timeline.length === 0 ? (
                        <div className="empty-table">No incident data for the selected filters.</div>
                      ) : (
                        <div className="bar-chart">
                          {(() => {
                            const maxVal = Math.max(1, ...analytics.timeline.map((t) => t.total));
                            return analytics.timeline.map((item) => (
                              <div className="bar-col" key={item.period} title={`${item.period}: ${item.total} total (${item.high_severity} high)`}>
                                <span className="bar-val">{item.total}</span>
                                <div className="bar-track">
                                  <div className="bar-fill" style={{ height: `${Math.max(8, (item.total / maxVal) * 100)}%` }} />
                                </div>
                                <span className="bar-lbl">{item.period}</span>
                              </div>
                            ));
                          })()}
                        </div>
                      )}
                    </div>

                    <div className="panel">
                      <div className="panel-header">
                        <div>
                          <h2>Distribution</h2>
                          <p>Breakdown by event category &amp; severity.</p>
                        </div>
                      </div>
                      <DistGroup
                        title="EVENT CATEGORIES"
                        total={analytics.overview.total_events}
                        items={[
                          { label: 'Restricted-zone entry', value: analytics.event_distribution.restricted_zone_entry, color: '#34d399' },
                          { label: 'Prolonged presence', value: analytics.event_distribution.prolonged_presence, color: '#f87171' },
                          { label: 'Mobile phone detected', value: analytics.event_distribution.mobile_phone_detected, color: '#fbbf24' },
                        ]}
                      />
                      <DistGroup
                        title="SEVERITY"
                        total={analytics.overview.total_events}
                        items={[
                          { label: 'High', value: analytics.severity_distribution.High, color: '#ef4444' },
                          { label: 'Medium', value: analytics.severity_distribution.Medium, color: '#f59e0b' },
                          { label: 'Info', value: analytics.severity_distribution.Info, color: '#38bdf8' },
                        ]}
                      />
                    </div>
                  </div>

                  <div className="panel">
                    <div className="panel-header">
                      <div>
                        <h2>Camera-wise analytics</h2>
                        <p>Incidents, sessions, and detections per camera source.</p>
                      </div>
                      <span className="step-badge">{analytics.by_camera.length} cameras</span>
                    </div>
                    {analytics.by_camera.length === 0 ? (
                      <div className="empty-table">No camera records match your current filters.</div>
                    ) : (
                      <div className="table-wrap">
                        <table>
                          <thead>
                            <tr>
                              <th>CAMERA</th>
                              <th>INCIDENTS</th>
                              <th>PENDING</th>
                              <th>HIGH SEVERITY</th>
                              <th>SESSIONS</th>
                              <th>TRACKED IDs*</th>
                              <th>FRAME DETECTIONS</th>
                            </tr>
                          </thead>
                          <tbody>
                            {analytics.by_camera.map((row) => (
                              <tr key={row.camera_name}>
                                <td><strong>{row.camera_name}</strong></td>
                                <td className="mono-cell">{row.incidents}</td>
                                <td className="mono-cell">{row.pending}</td>
                                <td className="mono-cell">{row.high_severity}</td>
                                <td className="mono-cell">{row.sessions}</td>
                                <td className="mono-cell">{row.unique_tracked_ids}</td>
                                <td className="mono-cell">{row.object_detections}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                    <p className="disclaimer">
                      *Tracked IDs are summed per session (ByteTrack IDs are session-scoped, not permanent cross-session identities). Frame detections represent raw frame-level YOLO outputs.
                    </p>
                  </div>
                </>
              )}
            </section>
          )}

          {showEvents && (
            <section className="panel">
              <div className="panel-header">
                <div>
                  <h2>Incident history</h2>
                  <p>Automated detections saved locally for human verification.</p>
                </div>
                <div className="export-group">
                  <span className="step-badge">{filteredEvents.length} / {events.length} records</span>
                  <a className="icon-btn" href={buildExportUrl('csv')} download="vigil_ai_incidents.csv" style={{ textDecoration: 'none' }}>
                    <Icon.download />
                    CSV
                  </a>
                  <a className="icon-btn" href={buildExportUrl('json')} download="vigil_ai_incidents.json" style={{ textDecoration: 'none' }}>
                    <Icon.download />
                    JSON
                  </a>
                </div>
              </div>

              <div className="table-controls">
                <div className="filter-chips">
                  {[
                    ['all', 'All'],
                    ['pending', 'Pending'],
                    ['reviewed', 'Reviewed'],
                    ['phone', 'Phones'],
                    ['zone', 'Restricted Zone'],
                    ['dwell', 'Prolonged Presence'],
                  ].map(([key, label]) => (
                    <button
                      key={key}
                      type="button"
                      className={`chip ${filterType === key ? 'active' : ''}`}
                      onClick={() => setFilterType(key)}
                    >
                      {label}
                    </button>
                  ))}
                </div>
                <div className="right-controls">
                  <select
                    className="severity-select"
                    value={severityFilter}
                    onChange={(e) => setSeverityFilter(e.target.value)}
                    aria-label="Filter by severity"
                  >
                    <option value="all">All Severities</option>
                    <option value="high">High</option>
                    <option value="medium">Medium</option>
                    <option value="info">Info</option>
                  </select>
                  <input
                    type="search"
                    className="search-input"
                    placeholder="Search video, camera, location…"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                  />
                </div>
              </div>

              {filteredEvents.length === 0 ? (
                <div className="empty-table">
                  {events.length === 0
                    ? 'No events recorded yet. Analyze a video to populate incident history.'
                    : 'No events match your current filter or search.'}
                </div>
              ) : (
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>EVENT</th>
                        <th>SEVERITY</th>
                        <th>TRACK ID</th>
                        <th>CAMERA / LOCATION</th>
                        <th>VIDEO TIME</th>
                        <th>CONFIDENCE</th>
                        <th>STATUS</th>
                        <th>ACTION</th>
                      </tr>
                    </thead>
                    <tbody>
                      {pagedEvents.map((ev) => {
                        const sev = (ev.severity || 'Medium').toLowerCase();
                        return (
                          <tr key={ev.id}>
                            <td>
                              <div className="event-cell">
                                <span className={`event-icon ${ev.event_type === 'mobile_phone_detected' ? 'phone' : 'zone'}`}>
                                  {ev.event_type === 'mobile_phone_detected' ? <Icon.phone /> : <Icon.zone />}
                                </span>
                                <span>
                                  {eventLabel(ev.event_type)}
                                  {ev.dwell_seconds != null ? ` (${ev.dwell_seconds.toFixed(1)}s)` : ''}
                                </span>
                              </div>
                            </td>
                            <td>
                              <span className={`severity-badge ${sev}`}>{ev.severity || 'Medium'}</span>
                            </td>
                            <td className="mono-cell">{ev.track_id != null ? `ID #${ev.track_id}` : '—'}</td>
                            <td className="muted-cell" title={`${ev.camera_name || 'Uploaded Clip'} · ${ev.location || 'Main Hall'} (${ev.source_video})`}>
                              <strong>{ev.camera_name || 'Uploaded Clip'}</strong>
                              <span className="sub-loc">{ev.location || 'Main Hall'}</span>
                            </td>
                            <td className="mono-cell">{formatTime(ev.timestamp_seconds)}</td>
                            <td>
                              {ev.confidence == null ? (
                                <span className="mono-cell">—</span>
                              ) : (
                                <div className="conf-wrap">
                                  <div className="conf-bar">
                                    <div className="conf-fill" style={{ width: `${Math.round(ev.confidence * 100)}%` }} />
                                  </div>
                                  <span className="mono-cell">{Math.round(ev.confidence * 100)}%</span>
                                </div>
                              )}
                            </td>
                            <td>
                              <span className={`status-badge ${ev.reviewed ? 'reviewed' : 'pending'}`}>
                                {ev.reviewed ? 'Reviewed' : 'Pending'}
                              </span>
                            </td>
                            <td>
                              <div className="row-actions">
                                <button type="button" className="ghost-btn" onClick={() => openEvidence(ev)}>
                                  Evidence
                                </button>
                                <button
                                  type="button"
                                  className={`action-btn ${ev.reviewed ? 'reopen' : ''}`}
                                  onClick={() => markReviewed(ev.id, !ev.reviewed)}
                                >
                                  {ev.reviewed ? 'Reopen' : 'Review'}
                                </button>
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}

              {filteredEvents.length > PAGE_SIZE && (
                <div className="pagination-bar">
                  <span className="mono-cell">
                    Showing {(safePage - 1) * PAGE_SIZE + 1}–{Math.min(safePage * PAGE_SIZE, filteredEvents.length)} of {filteredEvents.length}
                  </span>
                  <div className="row-actions">
                    <button type="button" className="ghost-btn" disabled={safePage <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}>
                      Prev
                    </button>
                    <span className="mono-cell">Page {safePage} / {totalPages}</span>
                    <button type="button" className="ghost-btn" disabled={safePage >= totalPages} onClick={() => setPage((p) => Math.min(totalPages, p + 1))}>
                      Next
                    </button>
                  </div>
                </div>
              )}

              <p className="disclaimer">
                Disclaimer: Automated alerts are assistive flags only — never proof of cheating or wrongdoing. Always review the video footage and context.
              </p>
            </section>
          )}

          <footer>
            <div>VIGIL AI · Team Dominator · Release {APP_VERSION}</div>
            <span>Local demonstration build · React + FastAPI + YOLO11n + ByteTrack + OpenCV + SQLite</span>
          </footer>
        </div>
      </main>

      {selectedEvent && (
        <div className="modal-backdrop" onClick={() => setSelectedEvent(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div>
                <div className="eyebrow">INCIDENT EVIDENCE</div>
                <h3>{eventLabel(selectedEvent.event_type)}</h3>
              </div>
              <button type="button" className="ghost-btn" onClick={() => setSelectedEvent(null)}>
                Close
              </button>
            </div>

            <div className="modal-body">
              <div className="modal-media">
                {selectedEvent.snapshot_url ? (
                  <img src={`${API}${selectedEvent.snapshot_url}`} alt="Incident evidence snapshot" />
                ) : (
                  <div className="modal-no-img">No snapshot available for this legacy event (recorded before Stage 4).</div>
                )}
              </div>

              <div className="modal-meta-grid">
                <div><span>Severity</span><strong><span className={`severity-badge ${(selectedEvent.severity || 'Medium').toLowerCase()}`}>{selectedEvent.severity || 'Medium'}</span></strong></div>
                <div><span>Track ID</span><strong className="mono-cell">{selectedEvent.track_id != null ? `ID #${selectedEvent.track_id}` : '—'}</strong></div>
                <div><span>Camera</span><strong>{selectedEvent.camera_name || 'Uploaded Clip'}</strong></div>
                <div><span>Location</span><strong>{selectedEvent.location || 'Main Hall'}</strong></div>
                <div><span>Source Video</span><strong className="mono-cell">{selectedEvent.source_video}</strong></div>
                <div><span>Video Time</span><strong className="mono-cell">{formatTime(selectedEvent.timestamp_seconds)}</strong></div>
              </div>

              <p className="modal-message">{selectedEvent.message}</p>

              <label className="text-field" style={{ marginTop: '12px' }}>
                <span>Operator review note</span>
                <textarea
                  rows="2"
                  placeholder="Add verification note (e.g., Confirmed authorized staff or false positive)…"
                  value={reviewNote}
                  onChange={(e) => setReviewNote(e.target.value)}
                />
              </label>
            </div>

            <div className="modal-footer">
              {selectedEvent.snapshot_url && (
                <a className="icon-btn" href={`${API}${selectedEvent.snapshot_url}`} download style={{ textDecoration: 'none' }}>
                  <Icon.download />
                  Save snapshot
                </a>
              )}
              <button
                type="button"
                className="primary-button"
                style={{ width: 'auto', marginTop: 0, padding: '10px 18px' }}
                disabled={savingReview}
                onClick={() => markReviewed(selectedEvent.id, !selectedEvent.reviewed, reviewNote)}
              >
                {savingReview ? 'Saving…' : selectedEvent.reviewed ? 'Save note & reopen' : 'Mark reviewed & save note'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function StatCard({ label, value, note, icon, tone = '' }) {
  return (
    <div className="stat-card">
      <div className="stat-top">
        <span className="stat-label">{label}</span>
        <div className={`stat-icon ${tone}`}>{icon}</div>
      </div>
      <div className="stat-value">{value}</div>
      <div className="stat-note">{note}</div>
    </div>
  );
}

function NumberField({ label, value, onChange }) {
  return (
    <label className="number-field">
      <span>{label}</span>
      <input
        type="number"
        min="0"
        max="100"
        value={value}
        onChange={(e) => onChange(clamp(Number(e.target.value) || 0, 0, 100))}
      />
    </label>
  );
}

function SummaryTile({ label, value }) {
  return (
    <div className="summary-tile">
      <strong>{value}</strong>
      <span>{label}</span>
    </div>
  );
}

function DistGroup({ title, total, items }) {
  const safeTotal = Math.max(1, total);
  return (
    <div className="dist-group">
      <div className="dist-title">{title}</div>
      {items.map((item) => {
        const pct = total > 0 ? Math.round((item.value / safeTotal) * 100) : 0;
        return (
          <div className="dist-row" key={item.label}>
            <div className="dist-meta">
              <span>{item.label}</span>
              <strong className="mono-cell">{item.value} ({pct}%)</strong>
            </div>
            <div className="dist-track">
              <div className="dist-fill" style={{ width: `${pct}%`, background: item.color }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}
