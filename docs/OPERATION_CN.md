# AI Training Video Tool V1.0 RC6 使用說明（Windows 11）
## 1. 先編譯
本版是可上傳 GitHub 的 Python 原始碼候選版，非已編譯 EXE。解壓 Clean GitHub Upload，將內部所有檔案（含 .github/workflows/windows-build.yml）上傳至 GitHub private repo，Actions → Windows Build → Run workflow。成功後下載 AITrainingVideoTool_V1.0_RC6_Windows artifact，完整解壓再執行 AITrainingVideoTool.exe。不可只抽取 EXE，因為 onedir 需要 _internal。
## 2. 第一次使用（不需另裝第三方工具）
Actions 編譯階段直接取得固定版 FFmpeg/FFprobe、whisper.cpp CPU x64、small-q5_1 多語言模型、所需 DLL，驗證 SHA-256 後隨 Windows Artifact 交付。請完整解壓，保留 EXE、_internal、tools、models、THIRD_PARTY_NOTICES、tools_manifest.json。不要單獨搬 EXE。
啟動會自動檢查各項工具、模型、英文女聲、輸出資料夾與可用空間，結果顯示於 Settings & Logs；若有 BLOCKED 會切換到環境頁。四個 override 欄位維持空白；若曾使用 RC1 既有路徑，按 Use Bundled Defaults 還原。CPU Threads=6 預設。不需要自行下載、安裝或輸入 FFmpeg/Whisper 路徑。若檔案缺少、損毀，請重新下載完整 artifact，絕不自動改用 PATH 上其他工具。環境 log 由 Open Environment Logs 開啟。
Windows SAPI 語音屬 OS：優先預設 Zira/其他 en-US 女聲，沒有女聲會提示 BLOCKED；如明確需要其他英文語音，可操作選擇並確認。缺少語音請透過公司核准的 Windows 語音包安裝程序；RC6 直接使用 SAPI COM，無 PowerShell 語音腳本，無需調整 Execution Policy。Test Voice 可試聽；若 COM 也受到政策限制，請 IT 協助。無本機自動 AI 英文翻譯：ChatGPT 文字交換須手動操作並遵守資料政策。
## 3. 短片情境
Project：Model OPH-4941、Workflow FQC、Project Title（自訂）、Source video（錄好中文的 MP4）、Projects folder → Create Project。原始影片不會被覆寫。
- Transcribe：Start Local Whisper（本機，無資料送出）；等待中文 SRT、TXT。已辨識的字幕可直接 Import Chinese SRT/TSV。
- Review：選一列 Edit Selected，直接修改文字或獨立時間欄（HH:MM:SS,mmm），可 Split/Merge；Import Corrected SRT / TSV 只更換校正稿（原稿不變）；Find / Replace、Previous/Next、Play Selected Segment；Edit Glossary 管理 zh/en/spoken 三欄。檢查技術數值、SN/MAC、否定、步驟、判定，Approve Chinese。
- Translation：Import English SRT/TSV；或 Export AI Request 輸出核准且遮蔽的文字 JSON，用 ChatGPT 等公司允許工具翻譯後 Import AI JSON。必須完整保留每一 ID，格式見 README。離線手動翻譯可 Create English Draft，編完所有 [TRANSLATE] 後 Approve Narration。API 受控模式需要自行設定公司核准 HTTPS endpoint/model、環境變數 ATVT_API_KEY，並確認要送出的文字；未核准不送出。無本機 AI 翻譯模型。
- Narration：Check Installed Voices、Test Voice、選已偵測的 Microsoft Zira Desktop 或其他英文女聲（其他語音需明確確認）、Generate / Fit All。自動測量 WAV、從 Rate 0 到上限逐試、必要時 atempo；失敗顯示 NEEDS EDIT（所有失敗段列 voice_timing.csv）。不剪詞。更改英文稿或時間窗後再核准，Generate 只重算變動段。若已有對齊的英文 WAV，Import Existing English WAV，Listen Master，逐段聽審後 Approve Voice。
- Timeline：Import English Subtitle SRT（OPH 最終 33 段），與 Translation 的 16 narration blocks 分開。Auto Split / Align 以字數加權近似時間，不是精確詞級。可 Edit / Split / Merge / Preview Range，Approve English Subtitles。中英雙語先核准中英文字幕再 Create Bilingual Draft，人工編修重疊文字、Approve Bilingual。
- Export & QA：Audio 選 English / Original Chinese；Subtitle Language 選 English / Chinese / Bilingual / None；Subtitle Mode 選 Switchable / Burn-in / Sidecar only；Video Quality Preserve/Balanced/Compact。Render & Verify MP4 → Play Latest Export → 實際確認整段後 Approve Latest Final。Burn-in 需重編，壓縮不保證目標大小。
- Quick Mode 用 Run Next Stage 跑下一階段，停在人工核准點；Advanced 可直接選各功能頁。RC6 非全無人化，這是品質防呆。
## 4. 已完成配音／字幕重用
新建 Project 後直接 Translation → Import English SRT/TSV（16 段）→ Approve Narration；Narration → Import Existing English WAV（236.24 秒）、Listen Master → Approve Voice；Timeline → Import English Subtitle SRT（33 段）→ Approve English Subtitles；Export & QA → English / English / Switchable / Preserve。無須重跑 Whisper 或 SAPI。僅字幕時可選 Original Chinese 並匯入獨立英文 SRT。
## 5. 異常回報
請提供 Project 的 logs/execution.jsonl、logs/debug.log、05_voice/voice_timing.csv、07_export/Run_xxx/QA_report.json，加上截圖及操作步驟；不要把原始影片、登入資訊、API key 自動分享到外部。若 crash 留 .project.lock，確定所有程式副本均已退出才手動刪除。
## 6. 尚待實機驗證
Windows 11 GUI/DPI、David/Zira 真實語音、Whisper 實際模型、GitHub EXE build、API provider、16:28 完整長片、實際字幕燒錄/發音/操作同步均待 UAT。此版使用外部播放器做預覽，時間軸以表格編輯，未完成嵌入式拖拉式剪輯器。不要將 RC6 當正式生產放行版本。

## 7. RC4 升級與視窗
- 解壓 RC6 到新的程式資料夾，不可混用 RC4 tools_manifest / _internal。關閉 RC4，保留原始 MP4 與備份，RC6 → Open Project → 既有 project.json。原始 37 段中文、37 段英文、原有中文核准與英文草稿狀態不變。若原片移動，Project → Relink Source，僅 SHA-256 完全匹配才允許。若備份內有 .project.lock，先確認兩版程式均關閉，再只刪除該專案的殘留鎖。
- Review / Translation 編輯視窗底部固定 Save Changes / Cancel；JSON 編輯視窗固定 Apply / Cancel，可滑動文字、Ctrl+Enter 確認、Esc 取消。
- 中文路徑 Whisper 使用可寫入的 ASCII 暫存目錄，程式結束/失敗清除；若無可用 ASCII 暫存路徑，依提示設定 TEMP/TMP 後重啟。需要額外模組/音訊暫存空間。
- 字幕在 Windows 內建播放器可能不顯示或背景不清楚；需永久顯示可使用 Burn-in（白字黑描邊，會重新編碼）；Switchable 由播放器決定呈現。
