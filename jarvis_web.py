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
  :root { --bg:#111113; --surface:#18181b; --border:#27272a; --text:#f4f4f5; --muted:#a1a1aa; --accent:#fafafa; --green:#22c55e; --amber:#f59e0b; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--text); font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; display:flex; flex-direction:column; height:100vh; }
  header { padding:14px 24px; display:flex; align-items:center; justify-content:space-between; border-bottom:1px solid var(--border); background:var(--bg); }
  .brand { display:flex; align-items:center; gap:10px; font-weight:600; font-size:15px; letter-spacing:-0.01em; }
  .dot { width:8px; height:8px; border-radius:50%; background:var(--green); transition:background 0.2s; }
  .dot.listening { background:#3b82f6; }
  .dot.thinking { background:var(--amber); }
  .controls { display:flex; gap:8px; }
  .btn-ghost { background:transparent; color:var(--muted); border:1px solid var(--border); padding:6px 12px; border-radius:8px; font-size:12.5px; cursor:pointer; transition:all 0.15s; }
  .btn-ghost:hover { color:var(--text); background:var(--surface); }
  #chat { flex:1; overflow-y:auto; padding:28px 20px; display:flex; flex-direction:column; gap:18px; max-width:740px; width:100%; margin:0 auto; }
  .msg { max-width:85%; line-height:1.6; font-size:14.5px; }
  .user { align-self:flex-end; background:var(--surface); border:1px solid var(--border); padding:10px 15px; border-radius:14px; color:var(--text); }
  .jarvis { align-self:flex-start; color:#e4e4e7; padding:4px 0; }
  .typing { display:inline-flex; gap:4px; padding:6px 0; }
  .typing span { width:6px; height:6px; border-radius:50%; background:var(--muted); animation:blink 1.2s infinite; }
  .typing span:nth-child(2) { animation-delay:0.2s; }
  .typing span:nth-child(3) { animation-delay:0.4s; }
  @keyframes blink { 0%,80%,100%{opacity:0.25} 40%{opacity:1} }
  .composer-area { padding:12px 20px 20px; background:var(--bg); }
  .chips { display:flex; gap:6px; flex-wrap:wrap; max-width:740px; margin:0 auto 10px; }
  .chip { background:var(--surface); border:1px solid var(--border); color:var(--muted); padding:5px 11px; border-radius:8px; font-size:12px; cursor:pointer; transition:all 0.15s; }
  .chip:hover { color:var(--text); border-color:#3f3f46; }
  .input-box { max-width:740px; margin:0 auto; display:flex; align-items:center; gap:8px; background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:6px 8px 6px 14px; }
  .input-box:focus-within { border-color:#52525b; }
  input { flex:1; background:transparent; border:none; color:var(--text); font-size:14.5px; outline:none; padding:6px 0; }
  input::placeholder { color:#71717a; }
  .act-btn { padding:7px 14px; border:none; border-radius:8px; font-size:13px; font-weight:500; cursor:pointer; }
  #micBtn { background:#27272a; color:var(--text); }
  #micBtn:hover { background:#3f3f46; }
  #sendBtn { background:var(--accent); color:#09090b; }
  #sendBtn:hover { opacity:0.9; }
</style>
</head>
<body>
<header>
  <div class="brand">
    <div id="orb" class="dot"></div>
    <span>JARVIS</span>
    <span id="status" style="font-size:12px;color:var(--muted);font-weight:400;">Ready</span>
  </div>
  <div class="controls">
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
    .replace(/```([\s\S]*?)```/g, '<pre style="background:#18181b;padding:12px;border-radius:8px;overflow-x:auto;border:1px solid #27272a;font-size:13px;"><code>$1</code></pre>')
    .replace(/`([^`]+)`/g, '<code style="background:#27272a;padding:2px 5px;border-radius:4px;font-size:13px;">$1</code>')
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
  const voices = window.speechSynthesis.getVoices();
  const female = voices.find(v => /zira|aria|hazel|female/i.test(v.name));
  if (female) u.voice = female;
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

    active_win = get_active_window_title()
    rag_ctx = rag.query(text)
    prompt_text = text
    if active_win or rag_ctx:
        extra = []
        if active_win:
            extra.append(f"[Active Window: {active_win}]")
        if rag_ctx:
            extra.append(f"[Local Docs Context:\n{rag_ctx[:500]}]")
        prompt_text = f"{text}\n\n" + "\n".join(extra)

    history.append({"role": "user", "content": prompt_text})
    memory.save_message("user", prompt_text)
    messages = [{"role": "system", "content": jarvis.SYSTEM_PROMPT}, *list(history)[-6:]]

    def _gen():
        full = []
        resp = requests.post(
            jarvis.OLLAMA_CHAT_URL,
            json={
                "model": jarvis.OLLAMA_MODEL,
                "messages": messages,
                "stream": True,
                "keep_alive": "10m",
                "options": {"temperature": 0.2, "num_predict": 200},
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
