# Changelog

## 1.0.0-rc8 (2026-12-28)
- Maintenance release based on operator-accepted RC7. Main and Timeline tabs have high contrast using the clam ttk theme.
- Fix actual top-center ASS burn-in via FFmpeg force_style internal SSA alignment 6 (RC7 used 8, middle-left). Bottom unchanged; frame-coordinate regression covers preview and final.
- Clarify current project path vs new project parent; refresh source field after successful relink.
- Enable Custom CRF only in Custom mode; separate next-run settings and latest completed run's actual settings from QA data. Pin export action rows above scrolling settings.
- Preserve core project schema and approval behavior, dependency versions, SAPI, Whisper, video quality and subtitle modes; additive export options metadata only. Updated step-by-step Chinese guide and Windows UAT.

## 1.0.0-rc7 (2026-12-24)
- Preserve RC6 dependency lock, Whisper staging, SAPI COM, narration timing/cache, approval logic, schema 1 and existing export modes.
- Independent Save Project As (tracks, approvals, voice, logs; prior final exports remain at source); optional per-project-session export destination and Open Export Folder. No automatic deletion of project locks.
- Separate timeline tabs, cue counts and explicit auto-align completion; confirm replacement.
- Burn-in style controls, RC6 preset, real silent 10-second preview, sample-based size estimate; High Quality and Custom CRF, source/output bytes in QA.
- Detailed Chinese operation guide including RC6 regression and new project workflow. Windows RC7 compilation and on-device UAT remain pending.
## 1.0.0-rc6 (2026-12-24)
- Fix Windows test path identity: short 8.3 and resolved long alias denote the same file. Use samefile, explicitly reject a different file with identical bytes, and verify relink/reopen/hash failure. Audit directory versus path equality in regression tests and private fixture script.
- Add early source identity and COM regression step before offline dependencies download. RC5 runtime functionality and locks remain unchanged; Windows actual RC6 CI remains pending.
## 1.0.0-rc5 (2026-12-24)
- Direct Windows SAPI COM via pinned pywin32, remove PowerShell script; Test Voice, Zira priority; frozen self-test checks COM and renders a short sample if a female voice is present.
- Unicode Whisper input/model/executable/output staging with cleanup; UTF-8/BOM/Windows ANSI/OEM log decoding, manual environment summary.
- Work-area bounded dialogs, fixed action footer, scrollbar, direct text/metadata edit, literal find/replace, Previous/Next, Chinese segment preview and corrected-only import.
- RC4 schema preserved; SHA-256 verified source relink, contrast style for burned subtitles.
- Real backup/video regression and original media export technical validation; Windows SAPI, real Whisper and DPI remain UAT gates.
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
