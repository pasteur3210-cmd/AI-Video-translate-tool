# AI Training Video Tool V1.0 RC1 使用說明（Windows 11）
## 1. 先編譯
本版是可上傳 GitHub 的 Python 原始碼候選版，非已編譯 EXE。解壓 Clean GitHub Upload，將內部所有檔案（含 .github/workflows/windows-build.yml）上傳至 GitHub private repo，Actions → Windows Build → Run workflow。成功後下載 AITrainingVideoTool_V1.0_RC1_Windows artifact，完整解壓再執行 AITrainingVideoTool.exe。不可只抽取 EXE，因為 onedir 需要 _internal。
## 2. 第一次設定（工具沿用 2026-12-23 SOP）
Settings & Logs：Browse 既有 ffmpeg.exe、ffprobe.exe（同一個 bin）、whisper-cli.exe、ggml-small-q5_1.bin。依電腦實際路徑選，不硬編舊路徑。CPU Threads=6 預設。Save Settings 再 Check Dependencies。未安裝工具請使用 SOP 的核准下載來源；無 Python 的操作 PC 也可執行 EXE。需 en-US David/Zira Desktop（Windows System.Speech），Settings > Time & language > Speech 或 Language & region 安裝語音包。若公司 PowerShell 政策阻擋，請 IT 核准；不永久調整 Execution Policy。
## 3. 短片情境
Project：Model OPH-4941、Workflow FQC、Project Title（自訂）、Source video（錄好中文的 MP4）、Projects folder → Create Project。原始影片不會被覆寫。
- Transcribe：Start Local Whisper（本機，無資料送出）；等待中文 SRT、TXT。已辨識的字幕可直接 Import Chinese SRT/TSV。
- Review：選一列 Edit Selected，JSON 編輯 start/end/text（時間格式 HH:MM:SS,mmm），可 Split/Merge；Edit Glossary 管理 zh/en/spoken 三欄。檢查技術數值、SN/MAC、否定、步驟、判定，Approve Chinese。
- Translation：Import English SRT/TSV；或 Export AI Request 輸出核准且遮蔽的文字 JSON，用 ChatGPT 等公司允許工具翻譯後 Import AI JSON。必須完整保留每一 ID，格式見 README。離線手動翻譯可 Create English Draft，編完所有 [TRANSLATE] 後 Approve Narration。API 受控模式需要自行設定公司核准 HTTPS endpoint/model、環境變數 ATVT_API_KEY，並確認要送出的文字；未核准不送出。無本機 AI 翻譯模型。
- Narration：Check Installed Voices、選 Microsoft Zira Desktop 或 Microsoft David Desktop、Generate / Fit All。自動測量 WAV、從 Rate 0 到上限逐試、必要時 atempo；失敗顯示 NEEDS EDIT（所有失敗段列 voice_timing.csv）。不剪詞。更改英文稿或時間窗後再核准，Generate 只重算變動段。若已有對齊的英文 WAV，Import Existing English WAV，Listen Master，逐段聽審後 Approve Voice。
- Timeline：Import English Subtitle SRT（OPH 最終 33 段），與 Translation 的 16 narration blocks 分開。Auto Split / Align 以字數加權近似時間，不是精確詞級。可 Edit / Split / Merge / Preview Range，Approve English Subtitles。中英雙語先核准中英文字幕再 Create Bilingual Draft，人工編修重疊文字、Approve Bilingual。
- Export & QA：Audio 選 English / Original Chinese；Subtitle Language 選 English / Chinese / Bilingual / None；Subtitle Mode 選 Switchable / Burn-in / Sidecar only；Video Quality Preserve/Balanced/Compact。Render & Verify MP4 → Play Latest Export → 實際確認整段後 Approve Latest Final。Burn-in 需重編，壓縮不保證目標大小。
- Quick Mode 用 Run Next Stage 跑下一階段，停在人工核准點；Advanced 可直接選各功能頁。RC1 非全無人化，這是品質防呆。
## 4. 已完成配音／字幕重用
新建 Project 後直接 Translation → Import English SRT/TSV（16 段）→ Approve Narration；Narration → Import Existing English WAV（236.24 秒）、Listen Master → Approve Voice；Timeline → Import English Subtitle SRT（33 段）→ Approve English Subtitles；Export & QA → English / English / Switchable / Preserve。無須重跑 Whisper 或 SAPI。僅字幕時可選 Original Chinese 並匯入獨立英文 SRT。
## 5. 異常回報
請提供 Project 的 logs/execution.jsonl、logs/debug.log、05_voice/voice_timing.csv、07_export/Run_xxx/QA_report.json，加上截圖及操作步驟；不要把原始影片、登入資訊、API key 自動分享到外部。若 crash 留 .project.lock，確定所有程式副本均已退出才手動刪除。
## 6. 尚待實機驗證
Windows 11 GUI/DPI、David/Zira 真實語音、Whisper 實際模型、GitHub EXE build、API provider、16:28 完整長片、實際字幕燒錄/發音/操作同步均待 UAT。此版使用外部播放器做預覽，時間軸以表格編輯，未完成嵌入式拖拉式剪輯器。不要將 RC1 當正式生產放行版本。
