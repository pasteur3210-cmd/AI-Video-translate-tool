# Changelog
## 1.0.0-rc2 (2026-12-24)
- Deployment: lock Gyan FFmpeg/ffprobe 9.1, whisper.cpp v1.9.2 Windows x64 CPU, multilingual small-q5_1 model; build-time SHA-256 validation, safe ZIP extraction, DLLs, notices, app-local CRT where available, generated manifest.
- Runtime: resolve bundled tools beside executable; no default PATH reliance or runtime downloads. Explicit overrides only; integrity and inventory check, startup checks with per-component status and persistent logs.
- Voice: prefer available US English female (Zira first if default); no silent male fallback.
- CI: Python 3.11, regression suite using bundled FFmpeg, deploy after PyInstaller, verify full portable folder, real CLI/model-load silence smoke and frozen executable self-test before upload.
- Preserve RC1 editing, project schema, offline transcript, translation exchange, voice timing, export options, source hash protection. No automatic offline English translation added.
- Windows build, actual ASR accuracy and SAPI playback await CI/operator UAT.
## 1.0.0-rc1
Initial GUI, projects, transcription, translation, narration, subtitle tracks, video export, QA and logs; audit found external prerequisites not bundled.
