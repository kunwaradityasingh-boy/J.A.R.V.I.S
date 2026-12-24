import React, { useState } from "react";
import "./styles/tokens.css";
import { NavPage, Sidebar } from "./components/layout/Sidebar";
import { OverviewPage } from "./features/dashboard/OverviewPage";

export function App() {
  const [activePage, setActivePage] = useState<NavPage>("Overview");
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [messages, setMessages] = useState<Array<{ role: string; text: string }>>([]);

  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
  };

  const handleQuickAsk = (prompt: string) => {
    setMessages((prev) => [...prev, { role: "user", text: prompt }]);
    setActivePage("AI Assistant");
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
      <main style={{ flex: 1, overflowY: "auto" }}>
        {activePage === "Overview" ? (
          <OverviewPage onQuickAsk={handleQuickAsk} />
        ) : (
          <section style={{ maxWidth: 820, margin: "0 auto", padding: "32px 24px" }}>
            <h1 style={{ fontFamily: "var(--font-display)", fontSize: 24, marginBottom: 12 }}>
              {activePage}
            </h1>
            {activePage === "AI Assistant" && messages.length > 0 ? (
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
              </div>
            ) : (
              <p style={{ color: "var(--text-secondary)" }}>
                Connect to the authenticated FastAPI gateway (`/api/v1/chat`) to view live data for {activePage}.
              </p>
            )}
          </section>
        )}
      </main>
    </div>
  );
}
