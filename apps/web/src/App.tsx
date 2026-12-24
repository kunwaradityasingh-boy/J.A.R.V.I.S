import React, { useState } from "react";

export function App() {
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<string[]>([
    "J.A.R.V.I.S. 3.0 Web Dashboard Ready.",
  ]);

  const sendMessage = async () => {
    if (!input.trim()) return;
    setMessages((prev) => [...prev, `You: ${input}`]);
    setInput("");
  };

  return (
    <main style={{ background: "#0b101b", color: "#e0f7fa", minHeight: "100vh", padding: 24 }}>
      <h1>J.A.R.V.I.S. 3.0</h1>
      <div>
        {messages.map((m, i) => (
          <p key={i}>{m}</p>
        ))}
      </div>
      <input
        value={input}
        onChange={(e) => setInput(e.target.value)}
        placeholder="Message JARVIS..."
      />
      <button onClick={sendMessage}>Send</button>
    </main>
  );
}
