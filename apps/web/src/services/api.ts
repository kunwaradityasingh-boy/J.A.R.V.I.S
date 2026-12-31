export interface MissionItem {
  mission_id: string;
  goal: string;
  state: string;
  max_risk_tier: number;
  requires_approval: boolean;
  summary: string;
}

export interface SystemMetrics {
  cpu_percent?: number;
  memory_percent?: number;
  battery_percent?: number;
}

const DEFAULT_HEADERS = {
  "Content-Type": "application/json",
  "X-Requested-With": "JARVIS",
};

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  token?: string
): Promise<T> {
  const headers: Record<string, string> = {
    ...DEFAULT_HEADERS,
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(path, {
    credentials: "same-origin",
    ...options,
    headers,
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(`HTTP ${res.status}: ${detail}`);
  }
  return (await res.json()) as T;
}

export function sendChat(text: string, sessionId: string, token?: string) {
  return apiRequest<{ reply: string; lang: string; model: string }>(
    "/api/v1/chat",
    { method: "POST", body: JSON.stringify({ text, session_id: sessionId }) },
    token
  );
}

export function fetchMetrics(token?: string) {
  return apiRequest<SystemMetrics>("/api/v1/system/metrics", { method: "GET" }, token);
}

export function fetchMissions(token?: string) {
  return apiRequest<{ missions: MissionItem[] }>("/api/v1/missions", { method: "GET" }, token);
}

export function triggerEmergencyStop(reason = "web_react_stop", token?: string) {
  return apiRequest<{ triggered: boolean }>(
    "/api/v1/emergency-stop",
    { method: "POST", body: JSON.stringify({ reason }) },
    token
  );
}
