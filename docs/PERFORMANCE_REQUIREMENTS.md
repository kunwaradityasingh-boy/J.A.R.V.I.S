# Performance Requirements — J.A.R.V.I.S.

- **Hardware Baseline:** Intel Core i5-12450H, 16 GB RAM, NVIDIA RTX 2050 (4 GB VRAM), Windows 11.
- **Voice-to-First-Token Latency:** < 2.0s on local `qwen2.5:3b` + `whisper-small`.
- **Idle Memory Footprint:** < 500 MB RAM when vision models are unloaded.
- **VRAM Cap:** <= 4 GB (auto-fallback Whisper to CPU `int8` if CUDA unavailable or constrained).
