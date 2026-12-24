import React from "react";

export type NavPage =
  | "Overview"
  | "AI Assistant"
  | "Agents"
  | "Memory"
  | "Projects"
  | "Workflows"
  | "Integrations"
  | "System Monitor"
  | "Security Center"
  | "Settings";

const NAV_ITEMS: NavPage[] = [
  "Overview",
  "AI Assistant",
  "Agents",
  "Memory",
  "Projects",
  "Workflows",
  "Integrations",
  "System Monitor",
  "Security Center",
  "Settings",
];

interface SidebarProps {
  active: NavPage;
  onSelect: (page: NavPage) => void;
  theme: "dark" | "light";
  onToggleTheme: () => void;
}

export function Sidebar({ active, onSelect, theme, onToggleTheme }: SidebarProps) {
  return (
    <aside
      aria-label="Primary Navigation"
      style={{
        width: 240,
        background: "var(--bg-secondary)",
        borderRight: "1px solid var(--border-subtle)",
        padding: 16,
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
      }}
    >
      <div>
        <div
          style={{
            fontFamily: "var(--font-display)",
            fontWeight: 700,
            fontSize: 18,
            letterSpacing: "0.14em",
            marginBottom: 24,
            color: "var(--text-primary)",
          }}
        >
          J.A.R.V.I.S.
        </div>
        <nav style={{ display: "flex", flexDirection: "column", gap: 4 }}>
          {NAV_ITEMS.map((item) => {
            const isActive = item === active;
            return (
              <button
                key={item}
                onClick={() => onSelect(item)}
                aria-current={isActive ? "page" : undefined}
                style={{
                  textAlign: "left",
                  padding: "10px 12px",
                  borderRadius: "var(--radius-md)",
                  border: "none",
                  cursor: "pointer",
                  background: isActive ? "var(--surface)" : "transparent",
                  color: isActive ? "var(--accent-primary)" : "var(--text-secondary)",
                  fontWeight: isActive ? 600 : 400,
                }}
              >
                {item}
              </button>
            );
          })}
        </nav>
      </div>
      <button
        onClick={onToggleTheme}
        style={{
          padding: "8px 12px",
          borderRadius: "var(--radius-md)",
          border: "1px solid var(--border-subtle)",
          background: "var(--surface)",
          color: "var(--text-primary)",
          cursor: "pointer",
        }}
      >
        Theme: {theme === "dark" ? "Dark" : "Light"}
      </button>
    </aside>
  );
}
