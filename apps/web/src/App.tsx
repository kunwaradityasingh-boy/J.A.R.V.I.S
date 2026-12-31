import React, { useEffect, useState } from "react";
import "./styles/tokens.css";
import { NavPage, Sidebar } from "./components/layout/Sidebar";
import { OverviewPage } from "./features/dashboard/OverviewPage";
import {
  fetchMetrics,
  fetchMissions,
  MissionItem,
  sendChat,
  SystemMetrics,
  triggerEmergencyStop,
} from "./services/api";

export function App() {
  const [activePage, setActivePage] = useState<NavPage>("Overview");
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [messages, setMessages] = useState<Array<{ role: string; text: string }>>([]);
  const [input, setInput] = useState("");
  const [status, setStatus] = useState<string>("Ready");
  const [metrics, setMetrics] = useState<SystemMetrics>({});
  const [missions, setMissions] = useState<MissionItem[]>([]);
  const [sessionId] = useState(() => `web-${Math.random().toString(36).slice(2, 10)}`);

  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
  };

  useEffect(() => {
    fetchMetrics()
      .then(setMetrics)
      .catch(() => setStatus("Authenticate via /auth/exchange to view live metrics."));
    fetchMissions()
      .then((res) => setMissions(res.missions))
      .catch(() => undefined);
  }, []);

  const handleSend = async (prompt: string) => {
    const trimmed = prompt.trim();
    if (!trimmed) return;
    setMessages((prev) => [...prev, { role: "user", text: trimmed }]);
    setActivePage("AI Assistant");
    setInput("");
    setStatus("Thinking...");
    try {
      const res = await sendChat(trimmed, sessionId);
      setMessages((prev) => [...prev, { role: "assistant", text: res.reply }]);
      setStatus(`Online (${res.model})`);
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "Request failed");
    }
  };

  const handleEmergencyStop = async () => {
    setStatus("Sending Emergency Stop...");
    try {
      const res = await triggerEmergencyStop("web_react_button");
      setStatus(res.triggered ? "EMERGENCY STOP ACTIVE" : "Stop state unchanged");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "Emergency Stop failed");
    }
  };

  return (
    <div
      style={{
        display: "flex",
        minHeight: "100vh",
        background: "var(--bg-primary)",
        color: "var(--text-primary)",
        fontFamily: "var(--font-ui)",
      }}
    >
      <Sidebar
        active={activePage}
        onSelect={setActivePage}
        theme={theme}
        onToggleTheme={toggleTheme}
      />
      <main style={{ flex: 1, overflowY: "auto", padding: "24px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
          <span style={{ color: "var(--text-secondary)", fontSize: 13 }}>{status}</span>
          <button
            onClick={handleEmergencyStop}
            style={{
              background: "#dc2626",
              color: "#fff",
              border: "none",
              borderRadius: 8,
              padding: "6px 12px",
              cursor: "pointer",
            }}
          >
            EMERGENCY STOP
          </button>
        </div>

        {activePage === "Overview" ? (
          <>
            <OverviewPage onQuickAsk={handleSend} />
            <div style={{ maxWidth: 820, margin: "16px auto", display: "flex", gap: 16 }}>
              <div>CPU: {metrics.cpu_percent ?? "—"}%</div>
              <div>RAM: {metrics.memory_percent ?? "—"}%</div>
              <div>Battery: {metrics.battery_percent ?? "—"}%</div>
              <div>Missions: {missions.length}</div>
            </div>
          </>
        ) : (
          <section style={{ maxWidth: 820, margin: "0 auto" }}>
            <h1 style={{ fontFamily: "var(--font-display)", fontSize: 24, marginBottom: 12 }}>
              {activePage}
            </h1>
            {activePage === "AI Assistant" && (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                {messages.map((m, i) => (
                  <div
                    key={i}
                    style={{
                      padding: 12,
                      borderRadius: "var(--radius-md)",
                      background: "var(--surface)",
                      border: "1px solid var(--border-subtle)",
                    }}
                  >
                    <strong>{m.role}:</strong> {m.text}
                  </div>
                ))}
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void handleSend(input);
                  }}
                  style={{ display: "flex", gap: 8, marginTop: 8 }}
                >
                  <input
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    placeholder="Ask J.A.R.V.I.S..."
                    style={{ flex: 1, padding: 10, borderRadius: 8 }}
                  />
                  <button type="submit" style={{ padding: "10px 16px", borderRadius: 8 }}>
                    Send
                  </button>
                </form>
              </div>
            )}
            {activePage !== "AI Assistant" && (
              <p style={{ color: "var(--text-secondary)" }}>
                Connected to FastAPI gateway (`/api/v1/*`) — {missions.length} mission(s) loaded for {activePage}.
              </p>
            )}
          </section>
        )}
      </main>
    </div>
  );
}
