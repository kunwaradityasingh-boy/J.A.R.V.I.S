import React from "react";

interface OverviewPageProps {
  onQuickAsk: (prompt: string) => void;
}

export function OverviewPage({ onQuickAsk }: OverviewPageProps) {
  const [draft, setDraft] = React.useState("");

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!draft.trim()) return;
    onQuickAsk(draft.trim());
    setDraft("");
  };

  return (
    <section style={{ maxWidth: 820, margin: "0 auto", padding: "32px 24px" }}>
      <h1 style={{ fontFamily: "var(--font-display)", fontSize: 28, marginBottom: 6 }}>
        Good evening.
      </h1>
      <p style={{ color: "var(--text-secondary)", marginBottom: 32 }}>
        Your AI workspace is ready.
      </p>

      <div
        style={{
          background: "var(--surface)",
          border: "1px solid var(--border-subtle)",
          borderRadius: "var(--radius-lg)",
          padding: 32,
          textAlign: "center",
          marginBottom: 24,
        }}
      >
        <div
          aria-label="JARVIS Core Status"
          style={{
            width: 72,
            height: 72,
            borderRadius: "50%",
            margin: "0 auto 16px",
            border: "2px solid var(--accent-primary)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            color: "var(--accent-primary)",
            fontWeight: 700,
            fontSize: 12,
          }}
        >
          CORE
        </div>
        <p style={{ marginBottom: 20, fontSize: 16 }}>How can I help you today?</p>
        <form onSubmit={submit} style={{ display: "flex", gap: 8 }}>
          <input
            aria-label="Ask JARVIS anything"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="Ask JARVIS anything..."
            style={{
              flex: 1,
              padding: "12px 14px",
              borderRadius: "var(--radius-md)",
              border: "1px solid var(--border-subtle)",
              background: "var(--bg-primary)",
              color: "var(--text-primary)",
            }}
          />
          <button
            type="submit"
            style={{
              padding: "12px 18px",
              borderRadius: "var(--radius-md)",
              border: "none",
              background: "var(--accent-primary)",
              color: "#080B12",
              fontWeight: 600,
              cursor: "pointer",
            }}
          >
            Send
          </button>
        </form>
      </div>
    </section>
  );
}
