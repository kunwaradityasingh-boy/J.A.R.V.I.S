# UI/UX Guidelines — J.A.R.V.I.S. 2.0

1. **Visual Identity:**
   - Dark-first futuristic HUD palette (`#0b101b` / `#111113` background, `#00d4ff` listening, `#ffaa00` thinking, `#00e676` speaking, `#22c55e` idle).
2. **State Transparency:**
   - Always display current assistant state (`IDLE`, `LISTENING`, `THINKING`, `SPEAKING`) and active privacy indicators (Mic/Cam/Screen).
3. **Confirmation UX:**
   - Tier 3 actions must show a clear modal/card with: **Action**, **Target**, **Risk**, and **Approve / Deny** buttons (plus voice confirmation).
4. **Accessibility & Responsiveness:**
   - Keyboard shortcuts for Mute Mic, Emergency Stop, and Send.
   - Responsive layout across Windows Desktop (PySide6), Web (React+TS), and Android.
