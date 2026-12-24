# AI Training Video Tool — 1.0.0-rc1

Initial review candidate; Windows EXE and UAT pending.

- Separate reusable project data, glossary profiles and independent narration/subtitle timeline.
- Local Whisper CLI integration with audio extraction; timed SRT/TSV import, draft/edit/approval.
- External text exchange/JSON import and explicit opt-in HTTPS OpenAI-compatible translation adapter.
- Windows System.Speech David/Zira bridge; measured rate/tempo fit, per-block caching, conflict report, master WAV/MP3; import existing master.
- Chinese original / English narration, Chinese/English/bilingual/none subtitles, switchable/burn-in/sidecar; Preserve/Balanced/Compact.
- Quick stage progression stops at mandatory review gates; Advanced stage tabs. Preview range, GUI settings, technical QA, manual final approval.
- Python stdlib and unittest (no pytest requirement); Windows onedir CI. No customer media or secrets in CI.
- Known limitations: no local AI translation model, approximate subtitles and bilingual mapping, external preview player, Windows SAPI/Whisper/API/EXE end-to-end unverified. Non-zero source video PTS blocked. API manual retry only; cancellation cannot interrupt an already-sent HTTP request. No exact file-size target. Burn-in requires re-encode.
