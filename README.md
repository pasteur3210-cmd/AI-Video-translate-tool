# AI Training Video Tool V1.0 RC1
**Status: release candidate, NOT a validated Windows production release.**  
Version 1.0.0-rc1 (Windows 11 English x64). Source package; no prebuilt EXE.

## Build on GitHub (no Python on operator PC)
1. Extract the Clean GitHub Upload ZIP. Upload contents of the extracted root (including the hidden .github folder), not the ZIP itself, to a private GitHub repository.
2. Open Actions → Windows Build → Run workflow (or push to main/master).
3. Wait for all steps to pass, then download artifact `AITrainingVideoTool_V1.0_RC1_Windows`.
4. Extract the ENTIRE artifact; double-click `AITrainingVideoTool.exe` in the folder. Keep _internal/resource files. Do not run from inside ZIP.
5. First run: Settings & Logs → Browse existing FFmpeg, FFprobe, whisper-cli and model. Save Settings; Check Dependencies. EXE embeds Python, not external tools.
6. Windows SAPI requires installed en-US Microsoft Zira Desktop or Microsoft David Desktop. Settings → Time & language → Speech / Language & region, install approved US English speech pack if missing. Run Check Installed Voices. The bridge uses process-scoped RemoteSigned (like the prior generator); corporate MachinePolicy/UserPolicy still controls execution. Respect IT policy; do not bypass blocked PowerShell. If blocked, ask IT about signed/approved script deployment.
7. Actual runner output and Windows operator test are required before formal release. GitHub runner is Windows Server, not Windows 11. No real voice is fabricated in tests.

## Dependencies
- Existing SOP FFmpeg Essentials, ffprobe.exe, whisper.cpp Windows x64 CLI and ggml-small-q5_1.bin. Validate exact installed builds; no automated download or bundling. See official sources in the original specification. FFmpeg must support H.264 libx264, AAC, mov_text, libmp3lame, atempo, libass/subtitles. CI installs FFmpeg through Chocolatey if absent; it records installed version, package version is not pinned in RC.
- PowerShell 5.1 and Windows System.Speech, English US voices. Python application itself only standard library; PyInstaller build dependency pinned in requirements-dev.
- For multilingual Chinese recognition set Whisper model, CPU threads (default 6); use model with Chinese support (not .en).
- Preview uses Windows registered local player, VLC recommended for selectable subtitles. Save output on writable local disk.

## Typical procedure
1. Project → model/workflow/title → Source video → Projects folder → Create Project. A fresh folder contains project.json, input path/hash, all stage output and logs. Source is never written. Open Existing to resume; do not alter or move source without new project. Export Profile/Import Profile reuse same model's approved terminology; source and media are not copied.
2. Transcribe → Start Local Whisper (or import existing Chinese SRT/TSV). Review original + corrected tracks in Transcribe/Review. Use glossary suggestions, edit/split/merge entries, Approve Chinese. Edit dialog is JSON for this first release; timestamps HH:MM:SS,mmm.
3. Translation → offline Create English Draft (requires translating all placeholder text yourself) or Import English SRT/TSV. Old narration SRT can be imported without Chinese SRT. For AI translation, export text request JSON after reviewing/redacting, manually paste in approved AI, ask for JSON object {"translations":[{"id":"C001","en":"..."}]} across all IDs; save/import response. Translation is draft until manually approved. API button is optional: enter approved HTTPS Chat Completions endpoint ending /chat/completions and model in Settings; set ATVT_API_KEY as process environment via IT-approved method. Review actual redacted JSON and acknowledge destination. No media transfer; no implicit upload, no automatic retry. The app does not validate every technical fact automatically.
4. Narration → Check Installed Voices, select Zira or David, Generate / Fit All. Default SAPI rate 0–4, tempo max 1.15, guard 80 ms. Overflow lists every failed block; edit the words/win without changing technical requirements, approve and retry. Cache reuses unchanged segments. Optional Import Existing English WAV/MP3 (within 150ms and excess tail must be silent), after English narration approval. Listen Master, approve only after checking every block. MP3 and PCM16 mono 48k WAV generated.
5. Timeline → Import independently produced English SRT (e.g. 33 cues) or Auto Split/Align. Timing is approximate, not forced alignment. Preview selected range (source video or available English master; selected English subtitle range includes a switchable preview track, if available). Edit and approve English; optional bilingual draft based on overlap with corrected Chinese, review every cue to remove repeated or incorrect Chinese. Chinese subtitle mode uses approved corrected Chinese. Bilingual burn-in font depends on installed fonts.
6. Export & QA → Audio (Original Chinese or English), Subtitle Language (Chinese, English, Bilingual, None), Subtitle Mode (Switchable, Burn-in, Sidecar only), Quality (Preserve, Balanced, Compact). Render & Verify MP4, play latest export then manually approve final. Preserve keeps video stream when compatible; Burn-in always reencodes. CRF compression not guaranteed file size. Original source audio uses first stream. Source max length 3 hours; nonzero video start time blocked. Chinese original with no subtitles can export without translation. No online audio/TTS.
7. Quick mode Run Next Stage initiates the next eligible job and stops at review gates; Advanced selects tabs manually. No silent approval. Every run output gets its own directory. Changing upstream drafts invalidates downstream approvals; data preserved in revisions folder. Cancel may take up to current HTTP timeout if API already sent.

## Output paths
01_extract/zh_input.wav; 02_asr/zh_raw.srt/.txt; 03_review/zh_corrected.srt/.txt; 04_translation/en_narration.srt/.txt; 05_voice/segments/, voice_timing.csv, english_master.wav, english.mp3; 06_subtitles/en_subtitles.srt/.txt, bilingual.srt/.txt; 07_export/Run_*/MP4, matching SRT when selected, QA_report.json, manual_approval.json; logs/execution.jsonl, debug.log; verification/revisions and warning files.

## Runtime and release limits
- Windows real SAPI, Whisper and GUI layout/DPI must be tested on your PC. API needs provider approval, not tested against a real endpoint.
- 16m28s original media & 62-segment long guide not provided for full integration; synthetic 987.5-second timeline test is not real speech/video validation.
- Preview is external registered player; no embedded real-time playback or graphical draggable timeline. JSON editing is functional but usability feedback requested.
- Only technical decode/stream/timing checks labeled TECHNICAL PASS; manual approval requires playback and specification verification.
- If app crashed and project.lock remains, close all app instances before manually deleting .project.lock. Never change file permissions or PowerShell execution policy to bypass company restrictions.
