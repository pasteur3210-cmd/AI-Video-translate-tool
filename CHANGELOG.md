# Changelog
## 1.0.0-rc4 (2026-12-24)
- Correct Windows filesystem identity assertions: 8.3 alias RUNNER~1 vs runneradmin no longer produces false failure; use Path.samefile on existing binary/model and CRT selections.
- Add regression of alternate path spelling and unrelated file with identical bytes (must still fail). Keep integrity, no-PATH and model-corruption checks unchanged; correct stale error text.
- RC3 CRT discovery and dependency locks unchanged; real GitHub Windows run still pending.
## 1.0.0-rc3 (2026-12-24)
- Fix CI Redist discovery: stop casting directory names to PowerShell System.Version; select complete numeric x64 VC143 CRT candidates, with v143 alias fallback; skip incomplete or irrelevant folders.
- Add pre-download dependency regression step and five CRT discovery/CLI tests; preserve strict CRT and archive integrity requirements.
- No functional GUI, media, model, or voice changes. Windows CI rerun pending.
## 1.0.0-rc2 (2026-12-24)
- Deployment: lock Gyan FFmpeg/ffprobe 9.1, whisper.cpp v1.9.2 Windows x64 CPU, multilingual small-q5_1 model; build-time SHA-256 validation, safe ZIP extraction, DLLs, notices, app-local CRT where available, generated manifest.
- Runtime: resolve bundled tools beside executable; no default PATH reliance or runtime downloads. Explicit overrides only; integrity and inventory check, startup checks with per-component status and persistent logs.
- Voice: prefer available US English female (Zira first if default); no silent male fallback.
- CI: Python 3.11, regression suite using bundled FFmpeg, deploy after PyInstaller, verify full portable folder, real CLI/model-load silence smoke and frozen executable self-test before upload.
- Preserve RC1 editing, project schema, offline transcript, translation exchange, voice timing, export options, source hash protection. No automatic offline English translation added.
- Windows build, actual ASR accuracy and SAPI playback await CI/operator UAT.
## 1.0.0-rc1
Initial GUI, projects, transcription, translation, narration, subtitle tracks, video export, QA and logs; audit found external prerequisites not bundled.
