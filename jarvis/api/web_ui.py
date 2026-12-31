"""Shared HTML Web UI served by the authenticated FastAPI gateway."""

from __future__ import annotations

from urllib.parse import quote


def build_web_app_url(base_url: str = "http://127.0.0.1:8000", token: str = "") -> str:
    """Build the Web App URL passing the API token via client-only #token= fragment."""
    clean_base = base_url.rstrip("/")
    clean_token = token.strip()
    if clean_token:
        return f"{clean_base}/#token={quote(clean_token, safe='')}"
    return f"{clean_base}/"


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>J.A.R.V.I.S.</title>
<link rel="icon" type="image/svg+xml" href="/logo.svg">
<style>
  :root {
    --bg:#0B1020; --panel:#121A33; --border:#1E2744; --text:#E6EAF5; --muted:#93A0C0;
    --accent:#5EEAD4; --second:#818CF8; --danger:#F16B75; --ok:#35C98A; --warn:#F5B94C;
    --on-accent:#0B1020; --surface:#0F172D;
  }
  [data-theme="light"] {
    --bg:#F4F6FB; --panel:#FFFFFF; --border:#DCE3F0; --text:#0F172A; --muted:#475569;
    --accent:#0D9488; --second:#4F46E5; --danger:#DC2626; --ok:#16A34A; --warn:#D97706;
    --on-accent:#FFFFFF; --surface:#EEF2F9;
  }
  * { box-sizing:border-box; }
  html, body { margin:0; height:100%; background:var(--bg); color:var(--text); font-family:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; }
  .shell { display:grid; grid-template-columns:230px minmax(0,1fr) 270px; height:100vh; overflow:hidden; background:radial-gradient(circle at 50% -10%, rgba(94,234,212,0.09), transparent 45%), radial-gradient(circle at 95% 85%, rgba(129,140,248,0.09), transparent 40%), var(--bg); }
  .sidebar, .right-panel { background:rgba(18,26,51,0.88); backdrop-filter:blur(12px); border-color:var(--border); display:flex; flex-direction:column; padding:16px; gap:14px; overflow-y:auto; }
  [data-theme="light"] .sidebar, [data-theme="light"] .right-panel { background:rgba(255,255,255,0.92); }
  .sidebar { border-right:1px solid var(--border); }
  .right-panel { border-left:1px solid var(--border); }
  .brand { display:flex; align-items:center; gap:10px; padding:4px 4px 12px; border-bottom:1px solid var(--border); }
  .brand img { width:34px; height:34px; border-radius:10px; }
  .brand-name { font-weight:700; font-size:15px; letter-spacing:0.1em; }
  .brand-sub { font-size:11px; color:var(--muted); }
  .nav { display:flex; flex-direction:column; gap:4px; }
  .nav-btn { display:flex; align-items:center; gap:10px; width:100%; text-align:left; background:transparent; color:var(--muted); border:1px solid transparent; padding:10px 12px; border-radius:10px; font-size:13.5px; cursor:pointer; transition:all 0.15s; }
  .nav-btn:hover { background:var(--surface); color:var(--text); }
  .nav-btn.active { background:rgba(94,234,212,0.12); border-color:rgba(94,234,212,0.35); color:var(--accent); font-weight:600; }
  .sidebar-foot { margin-top:auto; padding-top:12px; border-top:1px solid var(--border); display:flex; gap:6px; flex-wrap:wrap; }
  .center { display:flex; flex-direction:column; min-width:0; height:100vh; background:var(--bg); }
  .topbar { display:flex; align-items:center; justify-content:space-between; padding:12px 20px; border-bottom:1px solid var(--border); background:var(--panel); gap:10px; }
  .topbar-left { display:flex; align-items:center; gap:10px; min-width:0; }
  .menu-btn { display:none; background:var(--surface); color:var(--text); border:1px solid var(--border); border-radius:8px; padding:6px 10px; font-size:13px; cursor:pointer; }
  .greeting { font-size:15px; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .model-pill { font-size:11.5px; color:var(--accent); background:rgba(94,234,212,0.1); border:1px solid rgba(94,234,212,0.28); padding:3px 9px; border-radius:999px; white-space:nowrap; }
  .top-actions { display:flex; gap:6px; flex-shrink:0; }
  .btn-ghost { background:transparent; color:var(--muted); border:1px solid var(--border); padding:6px 11px; border-radius:8px; font-size:12px; cursor:pointer; }
  .btn-ghost:hover { color:var(--text); background:var(--surface); }
  .btn-stop { background:transparent; color:var(--danger); border:1px solid var(--danger); padding:6px 11px; border-radius:8px; font-size:12px; font-weight:600; cursor:pointer; }
  .btn-stop:hover { background:var(--danger); color:#0B1020; }
  .orb-stage { display:flex; flex-direction:column; align-items:center; justify-content:center; padding:16px 16px 6px; gap:8px; }
  .orb-wrap { position:relative; width:76px; height:76px; display:flex; align-items:center; justify-content:center; }
  .orb-core { width:62px; height:62px; border-radius:50%; background:radial-gradient(circle at 30% 30%, var(--accent), var(--second) 70%, #0B1020 100%); box-shadow:0 0 24px rgba(94,234,212,0.35), 0 0 44px rgba(129,140,248,0.2); transition:all 0.3s; }
  .orb-stage.listening .orb-core { animation:orbPulse 1.1s infinite; box-shadow:0 0 32px rgba(94,234,212,0.75); }
  .orb-stage.thinking .orb-core { animation:orbSpin 1.8s linear infinite; box-shadow:0 0 32px rgba(129,140,248,0.75); }
  .orb-stage.speaking .orb-core { animation:orbPulse 0.7s infinite; box-shadow:0 0 36px rgba(94,234,212,0.85), 0 0 56px rgba(129,140,248,0.45); }
  @keyframes orbPulse { 0%,100%{transform:scale(1)} 50%{transform:scale(1.1)} }
  @keyframes orbSpin { 0%{filter:hue-rotate(0deg)} 100%{filter:hue-rotate(360deg)} }
  .waves { display:flex; align-items:center; gap:4px; height:18px; }
  .waves span { width:3px; height:6px; border-radius:99px; background:linear-gradient(180deg, var(--accent), var(--second)); opacity:0.55; transition:height 0.2s; }
  .orb-stage.listening .waves span, .orb-stage.thinking .waves span, .orb-stage.speaking .waves span { opacity:1; animation:wave 0.9s ease-in-out infinite; }
  .waves span:nth-child(2){animation-delay:0.1s} .waves span:nth-child(3){animation-delay:0.2s} .waves span:nth-child(4){animation-delay:0.3s} .waves span:nth-child(5){animation-delay:0.4s}
  @keyframes wave { 0%,100%{height:5px} 50%{height:18px} }
  .orb-label { font-size:12px; color:var(--muted); letter-spacing:0.04em; }
  .view-pane { flex:1; overflow-y:auto; padding:12px 22px 18px; display:none; flex-direction:column; gap:14px; max-width:860px; width:100%; margin:0 auto; }
  .view-pane.active { display:flex; }
  .msg { max-width:84%; line-height:1.6; font-size:14px; padding:11px 15px; border-radius:14px; word-break:break-word; }
  .user { align-self:flex-end; background:linear-gradient(135deg, rgba(94,234,212,0.16), rgba(129,140,248,0.16)); border:1px solid rgba(94,234,212,0.35); color:var(--text); }
  .jarvis { align-self:flex-start; background:var(--panel); border:1px solid var(--border); color:var(--text); }
  .card { background:var(--panel); border:1px solid var(--border); border-radius:12px; padding:14px; display:flex; flex-direction:column; gap:10px; }
  .card h3 { margin:0; font-size:13px; color:var(--muted); text-transform:uppercase; letter-spacing:0.06em; }
  .list-item { padding:8px 10px; background:var(--surface); border:1px solid var(--border); border-radius:8px; font-size:13px; }
  .muted { color:var(--muted); font-size:12.5px; }
  .composer { padding:10px 20px 18px; border-top:1px solid var(--border); background:var(--bg); }
  .chips { display:flex; gap:8px; flex-wrap:wrap; max-width:860px; margin:0 auto 10px; }
  .chip { background:var(--panel); border:1px solid var(--border); color:var(--text); padding:6px 12px; border-radius:999px; font-size:12px; cursor:pointer; }
  .chip:hover { border-color:var(--accent); color:var(--accent); }
  .preview-bar { max-width:860px; margin:0 auto 8px; display:none; align-items:center; justify-content:space-between; background:var(--panel); border:1px solid var(--border); border-radius:10px; padding:6px 12px; font-size:12.5px; color:var(--muted); }
  .preview-bar.show { display:flex; }
  .preview-left { display:flex; align-items:center; gap:8px; }
  .preview-left img { width:34px; height:34px; object-fit:cover; border-radius:6px; border:1px solid var(--border); }
  .input-box { max-width:860px; margin:0 auto; display:flex; align-items:center; gap:8px; background:var(--panel); border:1px solid var(--border); border-radius:12px; padding:7px 9px; }
  .input-box:focus-within { border-color:var(--accent); }
  input[type="text"], #input { flex:1; background:transparent; border:none; color:var(--text); font-size:14px; outline:none; padding:6px 4px; min-width:0; }
  input::placeholder { color:var(--muted); }
  .act-btn { padding:7px 12px; border-radius:8px; font-size:12.5px; font-weight:600; cursor:pointer; border:1px solid var(--border); background:var(--surface); color:var(--text); }
  .act-btn:hover { border-color:var(--accent); }
  #sendBtn { background:var(--accent); color:var(--on-accent); border-color:var(--accent); }
  .metric-row { display:flex; flex-direction:column; gap:5px; }
  .metric-head { display:flex; justify-content:space-between; font-size:12.5px; }
  .bar { height:7px; border-radius:99px; background:var(--surface); border:1px solid var(--border); overflow:hidden; }
  .bar-fill { height:100%; width:0%; border-radius:99px; background:linear-gradient(90deg, var(--accent), var(--second)); transition:width 0.35s; }
  @media (max-width: 980px) {
    .shell { grid-template-columns:1fr; }
    .menu-btn { display:inline-block; }
    .sidebar, .right-panel { display:none; position:fixed; top:0; bottom:0; width:270px; z-index:40; box-shadow:0 12px 40px rgba(0,0,0,0.45); }
    .sidebar { left:0; }
    .right-panel { right:0; }
    .sidebar.open, .right-panel.open { display:flex; }
  }
</style>
</head>
<body>
<div class="shell">
  <aside class="sidebar" id="sidebar">
    <div class="brand">
      <img src="/logo.svg" alt="J.A.R.V.I.S. Logo" />
      <div>
        <div class="brand-name">J.A.R.V.I.S.</div>
        <div class="brand-sub">Personal AI OS</div>
      </div>
    </div>
    <nav class="nav" aria-label="Primary navigation">
      <button class="nav-btn active" data-view="chat" onclick="switchView('chat')">Chat</button>
      <button class="nav-btn" data-view="productivity" onclick="switchView('productivity')">Reminders &amp; To-do</button>
      <button class="nav-btn" data-view="notes" onclick="switchView('notes')">Notes &amp; Quiz</button>
      <button class="nav-btn" data-view="files" onclick="switchView('files')">Files</button>
      <button class="nav-btn" data-view="settings" onclick="switchView('settings')">Settings</button>
    </nav>
    <div class="sidebar-foot">
      <button class="btn-ghost" onclick="refreshAllPanels()">Refresh</button>
      <button class="btn-ghost" onclick="clearChat()">Clear chat</button>
    </div>
  </aside>

  <main class="center">
    <header class="topbar">
      <div class="topbar-left">
        <button class="menu-btn" type="button" onclick="toggleSidePanels()" aria-label="Toggle menu">Menu</button>
        <div class="greeting" id="greeting">Good evening, Aditya Sir.</div>
        <span class="model-pill" id="modelStatus">Model: checking...</span>
      </div>
      <div class="top-actions">
        <button class="btn-stop" id="stopBtn" onclick="stopAll()">Stop</button>
        <button class="btn-ghost" id="themeBtn" onclick="toggleTheme()">Light</button>
        <button class="btn-ghost" id="voiceBtn" onclick="toggleVoice()">Voice: On</button>
      </div>
    </header>

    <section class="orb-stage idle" id="orbStage" aria-live="polite">
      <div class="orb-wrap"><div class="orb-core"></div></div>
      <div class="waves" aria-hidden="true"><span></span><span></span><span></span><span></span><span></span></div>
      <div class="orb-label" id="status">Idle · Ready</div>
    </section>

    <div class="view-pane active" id="view-chat">
      <div class="msg jarvis">Good evening, Aditya Sir. How can I help?</div>
    </div>

    <div class="view-pane" id="view-productivity">
      <div class="card"><h3>Pending Reminders</h3><div id="remindersList" class="muted">Connect token to load live reminders.</div></div>
      <div class="card"><h3>To-do List</h3><div id="todosList" class="muted">Connect token to load live to-dos.</div></div>
    </div>

    <div class="view-pane" id="view-notes">
      <div class="card">
        <h3>Exam Quiz</h3>
        <button class="act-btn" style="align-self:flex-start;" onclick="switchView('chat'); quickAsk('start quiz')">Start Quiz from My Notes</button>
      </div>
      <div class="card"><h3>Saved Notes</h3><div id="notesList" class="muted">Connect token to load saved notes.</div></div>
    </div>

    <div class="view-pane" id="view-files">
      <div class="card">
        <h3>Safe Files (Documents / Downloads / Notes)</h3>
        <div id="filesList" class="muted">Connect token to browse safe files.</div>
      </div>
    </div>

    <div class="view-pane" id="view-settings">
      <div class="card">
        <h3>Appearance &amp; Voice</h3>
        <div class="muted">Use the top bar to switch Dark / Light theme or toggle Voice output.</div>
        <button class="act-btn" style="align-self:flex-start;" onclick="promptForToken()">Set / Update API Token</button>
      </div>
      <div class="card">
        <h3>Active Models</h3>
        <div id="settingsModelInfo" class="muted">Waiting for authenticated metrics...</div>
      </div>
    </div>

    <div class="composer">
      <div class="chips">
        <button class="chip" onclick="switchView('chat'); quickAsk('Good morning')">Daily briefing</button>
        <button class="chip" onclick="switchView('chat'); quickAsk('aaj ka schedule kya hai')">Schedule</button>
        <button class="chip" onclick="switchView('chat'); quickAsk('take a screenshot')">Screenshot</button>
        <button class="chip" onclick="switchView('chat'); quickAsk('screen ka error samjhao')">Screen samjhao</button>
        <button class="chip" onclick="switchView('chat'); quickAsk('start quiz')">Start quiz</button>
        <button class="chip" onclick="sendFeedback(1)" title="Good reply">+1</button>
        <button class="chip" onclick="sendFeedback(-1)" title="Needs improvement">-1</button>
      </div>
      <div id="photoPreview" class="preview-bar">
        <div class="preview-left">
          <img id="photoThumb" alt="Selected photo preview" />
          <span id="photoName"></span>
        </div>
        <button class="btn-ghost" onclick="clearPhoto()">Remove</button>
      </div>
      <div class="input-box">
        <input id="photoInput" type="file" accept="image/*" capture="environment" hidden onchange="onPhotoSelected(this)" />
        <button class="act-btn" id="photoBtn" type="button" onclick="document.getElementById('photoInput').click()">Photo</button>
        <input id="input" placeholder="Message JARVIS or upload a photo..." onkeydown="if(event.key==='Enter')send()" />
        <button class="act-btn" id="micBtn" type="button" onclick="startMic()">Mic</button>
        <button class="act-btn" id="sendBtn" type="button" onclick="send()">Send</button>
      </div>
    </div>
  </main>

  <aside class="right-panel" id="rightPanel">
    <div class="card">
      <h3>Live System</h3>
      <div class="metric-row"><div class="metric-head"><span>CPU</span><span id="cpuVal">--</span></div><div class="bar"><div class="bar-fill" id="cpuBar"></div></div></div>
      <div class="metric-row"><div class="metric-head"><span>RAM</span><span id="ramVal">--</span></div><div class="bar"><div class="bar-fill" id="ramBar"></div></div></div>
      <div class="metric-row"><div class="metric-head"><span>Battery</span><span id="batVal">--</span></div><div class="bar"><div class="bar-fill" id="batBar"></div></div></div>
    </div>
    <div class="card">
      <h3>Today's To-dos</h3>
      <div id="sideTodos" class="muted">No data yet</div>
    </div>
    <div class="card">
      <h3>Next Reminder</h3>
      <div id="sideNextReminder" class="muted">No data yet</div>
    </div>
  </aside>
</div>

<script>
const chat = document.getElementById('view-chat');
const input = document.getElementById('input');
const statusEl = document.getElementById('status');
const orbStage = document.getElementById('orbStage');
let voiceEnabled = true;
let activeController = null;
let selectedPhotoBase64 = '';
let selectedPhotoName = '';
let lastBotReply = '';
let pollTimer = null;
let authInvalid = false;

async function sendFeedback(rating) {
  const token = getApiToken();
  if (!token || !lastBotReply) return;
  try {
    await fetch('/api/v1/feedback', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
      body: JSON.stringify({ session_id: getSessionId(), reply_text: lastBotReply, rating })
    });
    addMsg(rating > 0 ? 'Feedback saved (+1).' : 'Feedback noted (-1).', 'jarvis');
  } catch (_) {}
}

function esc(str) {
  return String(str == null ? '' : str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function setState(mode, label) {
  orbStage.className = 'orb-stage ' + mode;
  statusEl.textContent = label || mode;
}

function updateGreeting() {
  const h = new Date().getHours();
  const g = h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening';
  document.getElementById('greeting').textContent = g + ', Aditya Sir.';
}
updateGreeting();

function toggleSidePanels() {
  document.getElementById('sidebar').classList.toggle('open');
  document.getElementById('rightPanel').classList.toggle('open');
}

function switchView(name) {
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.view === name));
  document.querySelectorAll('.view-pane').forEach(p => p.classList.toggle('active', p.id === 'view-' + name));
  if (window.innerWidth <= 980) {
    document.getElementById('sidebar').classList.remove('open');
    document.getElementById('rightPanel').classList.remove('open');
  }
  refreshAllPanels();
}

(function captureToken() {
  if (window.location.hash && window.location.hash.includes('token=')) {
    const params = new URLSearchParams(window.location.hash.slice(1));
    const t = params.get('token');
    if (t) {
      try { sessionStorage.setItem('jarvis-api-token', t); } catch (_) {}
      history.replaceState(null, '', window.location.pathname + window.location.search);
    }
  }
})();

function getSessionId() {
  try {
    let sid = sessionStorage.getItem('jarvis-session-id');
    if (!sid) {
      sid = 'web-' + Math.random().toString(36).slice(2, 10) + '-' + Date.now().toString(36);
      sessionStorage.setItem('jarvis-session-id', sid);
    }
    return sid;
  } catch (_) {
    return 'web-default';
  }
}

function getApiToken() {
  try { return sessionStorage.getItem('jarvis-api-token') || ''; } catch (_) { return ''; }
}

function promptForToken() {
  const t = (window.prompt('Enter your JARVIS_API_TOKEN:') || '').trim();
  if (!t) return '';
  authInvalid = false;
  try { sessionStorage.setItem('jarvis-api-token', t); } catch (_) {}
  if (!pollTimer) pollTimer = setInterval(refreshAllPanels, 15000);
  refreshAllPanels();
  return t;
}

function applyTheme(mode) {
  document.documentElement.setAttribute('data-theme', mode);
  document.getElementById('themeBtn').textContent = mode === 'dark' ? 'Light' : 'Dark';
  try { localStorage.setItem('jarvis-theme', mode); } catch (_) {}
}
function toggleTheme() {
  applyTheme((document.documentElement.getAttribute('data-theme') || 'dark') === 'dark' ? 'light' : 'dark');
}
(function initTheme() {
  let saved = 'dark';
  try { saved = localStorage.getItem('jarvis-theme') || 'dark'; } catch (_) {}
  applyTheme(saved);
})();

function toggleVoice() {
  voiceEnabled = !voiceEnabled;
  document.getElementById('voiceBtn').textContent = 'Voice: ' + (voiceEnabled ? 'On' : 'Off');
  if (!voiceEnabled && 'speechSynthesis' in window) window.speechSynthesis.cancel();
}

function stopAll() {
  if ('speechSynthesis' in window) window.speechSynthesis.cancel();
  if (activeController) {
    try { activeController.abort(); } catch (_) {}
    activeController = null;
  }
  setState('idle', 'Stopped');
}

function clearChat() {
  chat.innerHTML = '<div class="msg jarvis">Conversation cleared.</div>';
}

function onPhotoSelected(el) {
  const file = el.files && el.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    selectedPhotoBase64 = String(reader.result || '');
    selectedPhotoName = file.name;
    document.getElementById('photoThumb').src = selectedPhotoBase64;
    document.getElementById('photoName').textContent = file.name;
    document.getElementById('photoPreview').classList.add('show');
  };
  reader.readAsDataURL(file);
}

function clearPhoto() {
  selectedPhotoBase64 = '';
  selectedPhotoName = '';
  document.getElementById('photoInput').value = '';
  document.getElementById('photoPreview').classList.remove('show');
}

function formatSafeText(text) {
  return esc(text)
    .replace(/`([^`]+)`/g, '<code style="background:var(--surface);padding:2px 5px;border-radius:4px;font-size:12.5px;">$1</code>')
    .replace(/\\*\\*(.*?)\\*\\*/g, '<strong>$1</strong>')
    .replace(/\\n/g, '<br>');
}

function addMsg(text, cls) {
  const d = document.createElement('div');
  d.className = 'msg ' + cls;
  if (cls === 'jarvis') d.innerHTML = formatSafeText(text);
  else d.textContent = text;
  chat.appendChild(d);
  chat.scrollTop = chat.scrollHeight;
  return d;
}

function speakText(text) {
  if (!voiceEnabled || !('speechSynthesis' in window) || !text) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  const isHindi = /[\\u0900-\\u097F]/.test(text);
  u.lang = isHindi ? 'hi-IN' : 'en-IN';
  u.rate = 1.0;
  u.onstart = () => setState('speaking', 'Speaking...');
  u.onend = () => setState('idle', 'Idle · Ready');
  u.onerror = () => setState('idle', 'Idle · Ready');
  window.speechSynthesis.speak(u);
}

async function apiGet(path) {
  const token = getApiToken();
  if (!token || authInvalid) return null;
  const res = await fetch(path, { headers: { 'Authorization': 'Bearer ' + token } });
  if (res.status === 401 || res.status === 403) {
    authInvalid = true;
    try { sessionStorage.removeItem('jarvis-api-token'); } catch (_) {}
    document.getElementById('modelStatus').textContent = 'Auth expired — Settings';
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    return null;
  }
  if (!res.ok) return null;
  return await res.json();
}

function promptForTokenAndResume() {
  authInvalid = false;
  const t = promptForToken();
  if (t && !pollTimer) pollTimer = setInterval(refreshAllPanels, 15000);
}

async function refreshAllPanels() {
  const token = getApiToken();
  if (!token) {
    document.getElementById('modelStatus').textContent = 'Auth required';
    return;
  }
  try {
    const m = await apiGet('/api/v1/system/metrics');
    if (m) {
      document.getElementById('modelStatus').textContent = 'Model: ' + (m.model || 'unknown');
      document.getElementById('settingsModelInfo').textContent = 'Chat: ' + (m.model || 'unknown') + ' · Vision: ' + (m.vision_model || 'unknown');
      const cpu = Number(m.cpu_percent ?? 0);
      const ram = Number(m.ram_percent ?? 0);
      document.getElementById('cpuVal').textContent = cpu.toFixed(0) + '%';
      document.getElementById('cpuBar').style.width = Math.min(100, cpu) + '%';
      document.getElementById('ramVal').textContent = ram.toFixed(0) + '%';
      document.getElementById('ramBar').style.width = Math.min(100, ram) + '%';
      if (m.battery_percent !== null && m.battery_percent !== undefined) {
        const bp = Number(m.battery_percent);
        document.getElementById('batVal').textContent = bp.toFixed(0) + (m.power_plugged ? '% (AC)' : '%');
        document.getElementById('batBar').style.width = Math.min(100, bp) + '%';
      } else {
        document.getElementById('batVal').textContent = 'N/A';
        document.getElementById('batBar').style.width = '0%';
      }
    }
    const p = await apiGet('/api/v1/productivity');
    if (p) {
      const rems = p.reminders || [];
      const todos = p.todos || [];
      document.getElementById('remindersList').innerHTML = rems.length
        ? rems.map(r => '<div class="list-item">#' + esc(r.id) + ' ' + esc(r.message) + ' <span class="muted">(' + esc((r.due_at || '').slice(0, 16)) + ')</span></div>').join('')
        : '<div class="muted">No pending reminders.</div>';
      document.getElementById('todosList').innerHTML = todos.length
        ? todos.map(t => '<div class="list-item">#' + esc(t.id) + ' ' + esc(t.title) + '</div>').join('')
        : '<div class="muted">No pending to-dos.</div>';
      document.getElementById('sideTodos').innerHTML = todos.length
        ? todos.slice(0, 3).map(t => '<div class="list-item">' + esc(t.title) + '</div>').join('')
        : '<div class="muted">No pending to-dos.</div>';
      document.getElementById('sideNextReminder').innerHTML = rems.length
        ? '<div class="list-item">' + esc(rems[0].message) + '</div>'
        : '<div class="muted">No pending reminders.</div>';
    }
    const n = await apiGet('/api/v1/notes');
    if (n) {
      const notes = n.notes || [];
      document.getElementById('notesList').innerHTML = notes.length
        ? notes.map(x => '<div class="list-item">' + esc(x) + '</div>').join('')
        : '<div class="muted">No saved notes.</div>';
    }
    const f = await apiGet('/api/v1/files');
    if (f) {
      const files = f.files || [];
      document.getElementById('filesList').innerHTML = files.length
        ? files.map(x => '<div class="list-item">' + esc(x.name) + ' <span class="muted">(' + esc(x.folder) + ')</span></div>').join('')
        : '<div class="muted">No safe files found.</div>';
    }
  } catch (_) {}
}

function quickAsk(text) { input.value = text; send(); }

async function send() {
  const text = input.value.trim();
  if (!text && !selectedPhotoBase64) return;
  let token = getApiToken();
  if (!token) { token = promptForToken(); if (!token) return; }

  if (selectedPhotoBase64) {
    const imgB64 = selectedPhotoBase64;
    const fname = selectedPhotoName || 'photo';
    const q = text || 'Describe this photo or document clearly and read any important text.';
    input.value = '';
    clearPhoto();
    addMsg('[Photo: ' + fname + '] ' + q, 'user');
    setState('thinking', 'Thinking...');
    const botEl = addMsg('Analyzing photo...', 'jarvis');
    activeController = new AbortController();
    try {
      const res = await fetch('/api/v1/vision/analyze', {
        method:'POST',
        headers:{'Content-Type':'application/json', 'Authorization':'Bearer ' + token},
        body:JSON.stringify({image_base64:imgB64, question:q}),
        signal:activeController.signal
      });
      const data = await res.json();
      if (!res.ok) botEl.textContent = data.detail || ('Vision error: ' + res.status);
      else { botEl.innerHTML = formatSafeText(data.reply || ''); speakText(data.reply || ''); }
    } catch (e) {
      botEl.textContent = e.name === 'AbortError' ? 'Stopped.' : 'Connection error.';
    }
    activeController = null;
    if (orbStage.className.includes('thinking')) setState('idle', 'Idle · Ready');
    return;
  }

  input.value = '';
  addMsg(text, 'user');
  setState('thinking', 'Thinking...');
  const botEl = addMsg('...', 'jarvis');
  let fullText = '';
  activeController = new AbortController();
  try {
    const res = await fetch('/api/v1/ask_stream', {
      method:'POST',
      headers:{'Content-Type':'application/json', 'Authorization':'Bearer ' + token},
      body:JSON.stringify({text, session_id:getSessionId()}),
      signal:activeController.signal
    });
    if (!res.ok) {
      botEl.textContent = res.status === 401 ? 'Unauthorized: Invalid JARVIS_API_TOKEN.' : ('Server error: ' + res.status);
      activeController = null;
      setState('idle', 'Idle · Ready');
      return;
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      fullText += decoder.decode(value, { stream: true });
      botEl.innerHTML = formatSafeText(fullText);
      chat.scrollTop = chat.scrollHeight;
    }
    lastBotReply = fullText;
    speakText(fullText);
    refreshAllPanels();
  } catch (e) {
    botEl.textContent = e.name === 'AbortError' ? (fullText ? fullText + ' [stopped]' : 'Stopped.') : 'Connection error.';
  }
  activeController = null;
  if (orbStage.className.includes('thinking')) setState('idle', 'Idle · Ready');
}

function startMic() {
  stopAll();
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { alert('SpeechRecognition not supported in this browser.'); return; }
  const rec = new SR();
  rec.lang = 'en-IN';
  setState('listening', 'Listening...');
  rec.onresult = e => { input.value = e.results[0][0].transcript; send(); };
  rec.onerror = () => setState('idle', 'Idle · Ready');
  rec.start();
}

refreshAllPanels();
pollTimer = setInterval(refreshAllPanels, 15000);
</script>
</body>
</html>"""
