import importlib.util
import json
from collections import deque
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse, Response, StreamingResponse
from pydantic import BaseModel
import requests
import uvicorn
from jarvis_features import MemoryDB, load_or_create_routines
from jarvis_pro import LocalRAG, get_active_window_title

_jarvis_spec = importlib.util.spec_from_file_location("jarvis_legacy", Path(__file__).with_name("jarvis.py"))
jarvis = importlib.util.module_from_spec(_jarvis_spec)
_jarvis_spec.loader.exec_module(jarvis)

app = FastAPI(title="JARVIS")
memory = MemoryDB()
rag = LocalRAG()
routines = load_or_create_routines()
history = deque(memory.load_recent_messages(jarvis.MAX_HISTORY_MESSAGES), maxlen=jarvis.MAX_HISTORY_MESSAGES)


class Query(BaseModel):
    text: str


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>JARVIS</title>
<style>
  :root { --bg:#080B12; --surface:#101725; --card:#151F30; --border:#1E293B; --text:#F4F7FC; --muted:#9AA8BA; --accent:#35D6F2; --violet:#8275FF; --green:#35C98A; --amber:#F5B94C; --on-accent:#080B12; --code-bg:#151F30; --jarvis-text:#E2E8F0; }
  [data-theme="light"] { --bg:#F8FAFC; --surface:#FFFFFF; --card:#F1F5F9; --border:#E2E8F0; --text:#0F172A; --muted:#475569; --accent:#0284C7; --violet:#6D28D9; --green:#16A34A; --amber:#D97706; --on-accent:#FFFFFF; --code-bg:#E2E8F0; --jarvis-text:#1E293B; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--text); font-family:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; display:flex; flex-direction:column; height:100vh; transition:background 0.2s, color 0.2s; }
  header { padding:14px 24px; display:flex; align-items:center; justify-content:space-between; border-bottom:1px solid var(--border); background:var(--surface); }
  .brand { display:flex; align-items:center; gap:12px; font-weight:700; font-size:15px; letter-spacing:0.1em; }
  .dot { width:10px; height:10px; border-radius:50%; background:var(--green); box-shadow:0 0 10px var(--green); transition:all 0.25s; }
  .dot.listening { background:var(--accent); box-shadow:0 0 12px var(--accent); animation:pulse 1.2s infinite; }
  .dot.thinking { background:var(--violet); box-shadow:0 0 12px var(--violet); animation:pulse 0.9s infinite; }
  @keyframes pulse { 0%,100%{transform:scale(1);opacity:1} 50%{transform:scale(1.35);opacity:0.7} }
  .controls { display:flex; gap:8px; }
  .btn-ghost { background:transparent; color:var(--muted); border:1px solid var(--border); padding:6px 12px; border-radius:8px; font-size:12.5px; cursor:pointer; transition:all 0.15s; }
  .btn-ghost:hover { color:var(--text); background:var(--card); }
  #chat { flex:1; overflow-y:auto; padding:28px 20px; display:flex; flex-direction:column; gap:18px; max-width:740px; width:100%; margin:0 auto; }
  .msg { max-width:85%; line-height:1.6; font-size:14.5px; }
  .user { align-self:flex-end; background:var(--surface); border:1px solid var(--border); padding:10px 15px; border-radius:14px; color:var(--text); }
  .jarvis { align-self:flex-start; color:var(--jarvis-text); padding:4px 0; }
  .typing { display:inline-flex; gap:4px; padding:6px 0; }
  .typing span { width:6px; height:6px; border-radius:50%; background:var(--muted); animation:blink 1.2s infinite; }
  .typing span:nth-child(2) { animation-delay:0.2s; }
  .typing span:nth-child(3) { animation-delay:0.4s; }
  @keyframes blink { 0%,80%,100%{opacity:0.25} 40%{opacity:1} }
  .composer-area { padding:12px 20px 20px; background:var(--bg); }
  .chips { display:flex; gap:6px; flex-wrap:wrap; max-width:740px; margin:0 auto 10px; }
  .chip { background:var(--surface); border:1px solid var(--border); color:var(--muted); padding:5px 11px; border-radius:8px; font-size:12px; cursor:pointer; transition:all 0.15s; }
  .chip:hover { color:var(--text); border-color:var(--accent); }
  .input-box { max-width:740px; margin:0 auto; display:flex; align-items:center; gap:8px; background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:6px 8px 6px 14px; }
  .input-box:focus-within { border-color:var(--accent); }
  input { flex:1; background:transparent; border:none; color:var(--text); font-size:14.5px; outline:none; padding:6px 0; }
  input::placeholder { color:var(--muted); }
  .act-btn { padding:7px 14px; border:none; border-radius:8px; font-size:13px; font-weight:500; cursor:pointer; }
  #micBtn { background:var(--card); color:var(--text); border:1px solid var(--border); }
  #micBtn:hover { border-color:var(--accent); }
  #sendBtn { background:var(--accent); color:var(--on-accent); font-weight:600; }
  #sendBtn:hover { opacity:0.9; }
</style>
</head>
<body>
<header>
  <div class="brand">
    <svg width="28" height="28" viewBox="0 0 100 100" fill="none" aria-hidden="true">
      <rect width="100" height="100" rx="22" fill="#080B12"/>
      <circle cx="50" cy="50" r="34" stroke="#35D6F2" stroke-width="3" stroke-dasharray="148 32" stroke-linecap="round"/>
      <path d="M56 28 V55 C56 65 50 70 41 70 C35 70 31 66 31 60" stroke="#F4F7FC" stroke-width="5.5" stroke-linecap="round"/>
      <circle cx="56" cy="20" r="4" fill="#8275FF"/>
    </svg>
    <div id="orb" class="dot"></div>
    <span>J.A.R.V.I.S.</span>
    <span id="status" style="font-size:12px;color:var(--muted);font-weight:400;letter-spacing:0;">Ready</span>
  </div>
  <div class="controls">
    <button class="btn-ghost" id="themeBtn" onclick="toggleTheme()">Light</button>
    <button class="btn-ghost" id="voiceBtn" onclick="toggleVoice()">Voice: On</button>
    <button class="btn-ghost" onclick="clearChat()">Clear</button>
  </div>
</header>
<div id="chat">
  <div class="msg jarvis">Good evening, Aditya Sir. How can I help?</div>
</div>
<div class="composer-area">
  <div class="chips">
    <button class="chip" onclick="quickAsk('Check my CPU and battery')">System health</button>
    <button class="chip" onclick="quickAsk('What is the weather?')">Weather</button>
    <button class="chip" onclick="quickAsk('Read my notes')">Notes</button>
    <button class="chip" onclick="quickAsk('Open YouTube')">YouTube</button>
    <button class="chip" onclick="quickAsk('Work mode')">Work mode</button>
  </div>
  <div class="input-box">
    <input id="input" placeholder="Message JARVIS..." onkeydown="if(event.key==='Enter')send()" />
    <button class="act-btn" id="micBtn" onclick="startMic()">Mic</button>
    <button class="act-btn" id="sendBtn" onclick="send()">Send</button>
  </div>
</div>
<script>
const chat = document.getElementById('chat');
const input = document.getElementById('input');
const statusEl = document.getElementById('status');
const orb = document.getElementById('orb');
let voiceEnabled = true;

function applyTheme(mode) {
  document.documentElement.setAttribute('data-theme', mode);
  document.getElementById('themeBtn').textContent = mode === 'dark' ? 'Light' : 'Dark';
  try { localStorage.setItem('jarvis-theme', mode); } catch (_) {}
}

function toggleTheme() {
  const cur = document.documentElement.getAttribute('data-theme') || 'dark';
  applyTheme(cur === 'dark' ? 'light' : 'dark');
}

(function initTheme() {
  let saved = 'dark';
  try { saved = localStorage.getItem('jarvis-theme') || 'dark'; } catch (_) {}
  applyTheme(saved);
})();

function setState(st) {
  statusEl.textContent = st;
  orb.className = 'dot ' + (st === 'Listening...' ? 'listening' : st === 'Thinking...' ? 'thinking' : '');
}

function toggleVoice() {
  voiceEnabled = !voiceEnabled;
  document.getElementById('voiceBtn').textContent = 'Voice: ' + (voiceEnabled ? 'On' : 'Off');
  if (!voiceEnabled && 'speechSynthesis' in window) window.speechSynthesis.cancel();
}

function clearChat() {
  chat.innerHTML = '<div class="msg jarvis">Conversation cleared.</div>';
}

function formatMarkdown(text) {
  return text
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/```([\s\S]*?)```/g, '<pre style="background:var(--code-bg);padding:12px;border-radius:8px;overflow-x:auto;border:1px solid var(--border);font-size:13px;"><code>$1</code></pre>')
    .replace(/`([^`]+)`/g, '<code style="background:var(--code-bg);padding:2px 5px;border-radius:4px;font-size:13px;">$1</code>')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\\n/g, '<br>');
}

function addMsg(text, cls) {
  const d = document.createElement('div');
  d.className = 'msg ' + cls;
  d.innerHTML = cls === 'jarvis' ? formatMarkdown(text) : text.replace(/</g, '&lt;');
  chat.appendChild(d);
  chat.scrollTop = chat.scrollHeight;
  return d;
}

function speakText(text) {
  if (!voiceEnabled || !('speechSynthesis' in window)) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  const isHindi = /[\u0900-\u097F]/.test(text);
  u.lang = isHindi ? 'hi-IN' : 'en-IN';
  u.rate = 1.0;
  u.pitch = 1.0;
  const voices = window.speechSynthesis.getVoices();
  const match = voices.find(v => isHindi ? /hi-IN|hindi|swara/i.test(v.lang + ' ' + v.name) : /en-IN|neerja|heera|ravi/i.test(v.lang + ' ' + v.name))
    || voices.find(v => /zira|aria|hazel|female/i.test(v.name));
  if (match) u.voice = match;
  window.speechSynthesis.speak(u);
}

function quickAsk(text) { input.value = text; send(); }

async function send() {
  const text = input.value.trim();
  if (!text) return;
  input.value = '';
  addMsg(text, 'user');
  setState('Thinking...');
  const botEl = addMsg('', 'jarvis');
  botEl.innerHTML = '<div class="typing"><span></span><span></span><span></span></div>';
  let fullText = '';
  try {
    const res = await fetch('/api/ask_stream', {
      method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({text})
    });
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      fullText += decoder.decode(value, { stream: true });
      botEl.innerHTML = formatMarkdown(fullText);
      chat.scrollTop = chat.scrollHeight;
    }
    speakText(fullText);
  } catch (e) {
    botEl.textContent = 'Connection error. Make sure JARVIS server is running.';
  }
  setState('Ready');
}

function startMic() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { alert('SpeechRecognition not supported in this browser.'); return; }
  const rec = new SR();
  rec.lang = 'en-IN';
  setState('Listening...');
  rec.onresult = e => { input.value = e.results[0][0].transcript; send(); };
  rec.onerror = () => setState('Ready');
  rec.start();
}
</script>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_PAGE


@app.get("/favicon.ico")
def favicon():
    icon_path = Path(__file__).resolve().parent / "assets" / "brand" / "jarvis_icon.svg"
    if icon_path.exists():
        return FileResponse(icon_path, media_type="image/svg+xml")
    return Response(status_code=204)


@app.post("/api/ask_stream")
def ask_stream(q: Query):
    text = q.text.strip()
    sys_reply = jarvis.handle_system_command(text, memory=memory, routines=routines)
    if sys_reply:
        return StreamingResponse(iter([sys_reply]), media_type="text/plain")

    needs_rag = any(w in text.lower() for w in ("doc", "file", "architecture", "prd", "srs", "project", "spec"))
    rag_ctx = rag.format_context(text) if (needs_rag and hasattr(rag, "format_context")) else (rag.query(text) if needs_rag else "")
    prompt_text = f"{text}\n\n[Local Docs Context:\n{rag_ctx[:400]}]" if rag_ctx else text

    history.append({"role": "user", "content": prompt_text})
    memory.save_message("user", prompt_text)
    messages = [{"role": "system", "content": jarvis.SYSTEM_PROMPT}, *list(history)[-4:]]

    def _gen():
        full = []
        resp = requests.post(
            jarvis.OLLAMA_CHAT_URL,
            json={
                "model": jarvis.OLLAMA_MODEL,
                "messages": messages,
                "stream": True,
                "keep_alive": "15m",
                "options": {"temperature": 0.0, "top_p": 0.9, "num_predict": 140, "num_ctx": 2048},
            },
            stream=True,
            timeout=120,
        )
        for line in resp.iter_lines(decode_unicode=True):
            if not line:
                continue
            chunk = json.loads(line)
            tok = chunk.get("message", {}).get("content", "")
            if tok:
                full.append(tok)
                yield tok
            if chunk.get("done"):
                break
        ans = "".join(full).strip()
        if ans:
            history.append({"role": "assistant", "content": ans})
            memory.save_message("assistant", ans)

    return StreamingResponse(_gen(), media_type="text/plain")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
