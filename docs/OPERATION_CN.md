# AI Training Video Tool V1.0 RC8 逐步操作手冊

適用 Windows 11，英文介面；更新日期 2026-12-28。以已人工驗收的 RC7 為基礎。RC8 是供 GitHub 組譯的候選版，須完成新的 Windows 驗證後放行。第一次建議逐一點選頁籤，不要一開始使用 Run Next Stage 自動往下跑。

## 01｜新版組譯及安裝（只需一次）
1. 保留 RC7 EXE 完整資料夾、原始 MP4、已驗收影片及完整 Project 備份。不要覆蓋 RC7。
2. 解壓 Clean GitHub Upload ZIP，沿用原本 private repository（不需新建）。先備份舊版程式碼或建立 Git tag，再用這次 ZIP 的內容更新 repository 根目錄。含隱藏的 .github 資料夾。勿只把 ZIP 上傳，也勿將 Complete Package 或工廠影片放入 GitHub。
3. Actions → Windows Build → Run workflow（或 push main/master 自動觸發）。等全部步驟呈綠色 PASS；若失敗先提供完整 failing step log。
4. 下載 AITrainingVideoTool_V1.0_RC8_Windows artifact，完整解壓至新的資料夾，例如 D:\AITrainingVideoTool_RC8。
5. 保留 AITrainingVideoTool.exe、_internal、tools、models、THIRD_PARTY_NOTICES、tools_manifest.json 在同一層。不可單獨移出 EXE。
6. 雙擊 AITrainingVideoTool.exe；標題應顯示 1.0.0-rc8。操作電腦不用另裝 Python、FFmpeg、Whisper，也不用改 PowerShell Execution Policy。編譯主機負責下載及驗證固定版本依賴。

## 02｜檢查環境 Settings & Logs
1. 啟動後等待右上 Environment: READY。若出現 BLOCKED，先進 Settings & Logs。
2. FFmpeg / FFprobe / Whisper CLI / Model override 四欄維持空白（使用隨程式交付的工具）。若載入舊版設定，按 Use Bundled Defaults。
3. CPU threads 預設 6，非誤輸入；一般先不改。Approved API endpoint/model 留空即可（手動翻譯流程）。
4. 按 Check Dependencies，等待結果視窗，確認全部 READY。若失敗，展開下方列表並用 Open Environment Logs。
5. RC6 已改用 Windows 原生 SAPI COM；Zira 不出現時到 Narration → Check Installed Voices。只使用實際已安裝語音；公司政策或語音包問題請 IT 協助，不修改 PowerShell 安全設定。

## 03｜RC7 升級驗證：不要重做既有成果
1. 關閉 RC4、RC6、RC7、RC8 等所有程式副本，先將整個已驗收 RC7 Project 資料夾複製到安全備份。
2. RC8 → Open Project → 選你準備測試的備份中的 project.json。不要選程式資料夾的 tools_manifest.json。
3. Project is locked 表示已有鎖。若確定所有程式都已關閉且是上次異常留下的 .project.lock，才在該測試專案內刪除這個鎖，再開啟；勿刪 project.json，勿刪正在使用的鎖。
4. 到 Project 檢查 Model、Source video (original)、Current project folder、Duration（OPH-4941 00:03:56,167）、實際 Project 路徑。原片移動時按 Relink Source，指定完全相同的 MP4；SHA-256 不符則禁止。
5. 按 Save Project As，挑另一個工作資料夾的父目錄，例如 D:\AIProjects。按 Yes 確認。程式另建一個帶隨機識別碼的新專案，並切換至新專案。中文、英文、核准狀態、語音及快取會保留；舊成品與舊 Final 核准留在原專案，不會複製到新專案。原始 MP4 仍引用原位置，不必重複存一份。Current project folder 顯示新專案的實際路徑；New project parent folder 只用於 Create Project，並非目前專案路徑。
6. Review 確認校正過的繁體字幕，Translation 確認英文，Narration 確認已完成語音、Timeline 確認原字幕仍在。若都 APPROVED，不要重跑 Whisper、Generate / Fit All、Auto Split / Align。
7. 直接到第 10 節設定字幕外觀、第 11 節選輸出目錄並重新匯出。若用的是 RC4 備份，依尚未核准的頁面繼續（例如 Translation 起步）。

## 04｜新專案：Project（已有專案可略過）
1. 建議資料夾分開：D:\AITrainingVideoTool_RC8 放工具，D:\TrainingSource 放原始 MP4，D:\AIProjects 放專案，D:\TrainingExport 放成品。不需要限制 D 槽；中文及空格路徑已設計支援，仍須實際 Windows 驗證。
2. Project 填 Model（例如 OPH-4941）、Workflow（FQC）、Project Title（Training）。
3. Source video → Browse 選有中文旁白的原始 MP4；New project parent folder → Browse 選專案父目錄。
4. 按 Create Project，等待建立完成。上方出現機種與標題；Current project folder 顯示實際路徑，下方有 Project 路徑、Source、Duration、解析度及音軌數。Preview Source 可播放原片。
5. 按 Save Project。日後 Open Project 選該專案的 project.json；不是重新 Create。
6. Export Profile / Import Profile 可重用同機種的術語表，不會把舊影片內容帶入新專案。

## 05｜Transcribe：中文語音辨識
1. 進 Transcribe；Audio track index 通常 0（第一音軌）。
2. 按 Start Local Whisper，會自動擷取音訊再使用隨附多語言模型。Extract Chinese WAV 僅擷取，通常不必另按。等待完成，依影片長度及 CPU 而異。
3. 成功後 Review 顯示逐段中文與時間戳；原始辨識稿仍在 Transcribe。若有現成原始 SRT/TSV，可用 Import Chinese SRT / TSV 取代辨識。
4. 若重新辨識已存在的中文稿，確認提示會重設下游核准；若只想校正錯字，不要重跑。
5. 中文原聲影片是離線處理；辨識可能有簡體、同音字、英文專有名詞誤判。需到 Review 校正。

## 06｜Review：校正中文字幕及技術名詞
1. 進 Review 選一列（例如 C004），按 Edit Selected 或雙擊該列。
2. 若只改文字，不動 Start Time / End Time（格式 00:00:21,000）。修改 Subtitle / Narration Text，例如把 Proton Data 改為 Production Data。
3. 底部 Save Changes 儲存；Ctrl+Enter 也可儲存，Esc 或 Cancel 放棄。長文字可捲動。Previous / Next 切換列；Play Selected Segment 播放該範圍。
4. 已有校正 SRT/TSV 時選 Import Corrected SRT / TSV，保留原辨識稿。若選 Import Chinese SRT / TSV（Transcribe）則會更換原始及校正版，兩者用途不同。
5. Find / Replace 可找字、Find Next 定位，Replace All 前檢查匹配數及上下文；大小寫敏感。Edit Glossary 編修 zh/en/spoken 三欄：中文、英文、讀音文字。Term Suggestions 只提供候選，不自動判定。
6. Split Selected 可分段，依視窗修改 split（新切點）、first、second 文字；Merge Next 將所選段與下一段合併。保持時間不重疊。
7. 核對畫面、SN/MAC、BMSID、PSE、FQC、Lot ID、批量、單位、否定詞及判定條件。確認全部正確後按 Approve Chinese → Yes，應顯示 APPROVED。Save Project。
8. 中文內容改變會重設英文稿及語音等下游核准，原稿保留，這是品質防呆而非資料遺失。只改字幕顯示稿不必重新配音。

## 07｜Translation：英文翻譯（手動 AI 文字交換）
無內建離線英文翻譯模型。可使用公司核准的 AI、已有英文 SRT/TSV 或自行編輯。對外提供文字需先檢查機密資訊，不上傳原始影片、帳密、真實序號或客戶機密。

1. 確定 Review 已 Approve Chinese。進 Translation → Export AI Request。
2. Review/redact AI request 視窗顯示 JSON，確認或移除機密內容。維持 schema、segment ID 及資料結構；捲到需要的文字處。底部 Apply（Ctrl+Enter）繼續；Cancel 放棄。
3. 存 translation_request.json 到工作目錄。交給公司允許的 AI，要求「依每一個 ID 翻譯技術英文旁白，保留數字、單位、條件及步驟，簡潔且符合原時間長度。回傳 JSON 物件，包含 translations 陣列，每筆含 id、en；不可缺漏或重複 ID，不要附 Markdown。」
4. 例如回傳格式：{"translations":[{"id":"C001","en":"Open the application."}]}。此例僅示範結構，實際需涵蓋所有段落。儲存為 UTF-8 translation_response.json。
5. Translation → Import AI JSON → 選 translation_response.json。若出現 numeric/condition warning，回到每列確認，勿直接忽略。
6. 替代方式：Import English SRT / TSV 匯入整段英文旁白的時間檔；Create English Draft 可自行逐列翻譯，所有 [TRANSLATE] 必須移除。兩者不需要 AI JSON。
7. 選列 Edit Selected 修改英文；Find / Replace、Split Selected、Merge Next 可調整。技術意思不變，盡量縮短可避免語速太快。
8. 所有英文內容確認後按 Approve Narration → Yes；Save Project。若改了英文旁白，需重新核准並重做受影響配音，未改段可從快取重用。
9. Approved API 為選用進階功能：需 IT 核准 HTTPS Chat Completions endpoint/model 並事前設定 ATVT_API_KEY 環境變數；明示確認實際文字與目的地才會送出，不需要此功能即可完成手動流程。

## 08｜Narration：英文女生旁白
1. 進 Narration → Check Installed Voices，Voice 選 Microsoft Zira Desktop（常用美式英文女聲）。
2. 按 Test Voice，用 Windows 播放器確認聲音。在 RC6 已確認正常的機器，RC8 不需另裝語音或更改執行政策。
3. Maximum SAPI rate = 4；Maximum tempo multiplier = 1.15（初次維持預設，上限而非所有段固定倍速）。
4. 按 Generate / Fit All，逐段嘗試自然語速、必要時加速，自動測量與原畫面時間對齊。等待 Voice generation completed。
5. 按 Open Timing Report（05_voice\voice_timing.csv）。PASS 表示時間檢查通過；REVIEW SPEED 表示用了加速需聽審；NEEDS EDIT / 超時需修改英文稿，不能剪斷字詞。
6. 按 Listen Master，播放全片英文 WAV；確認每段讀音、語速、停頓及內容。必要時到 Translation 精簡該列、Approve Narration，再 Generate / Fit All。
7. 確認後按 Approve Voice → Yes。若你已有與整片對齊的英文 WAV/MP3，在英文旁白核准後可直接 Import Existing English WAV，再 Listen Master、Approve Voice。
8. 語音輸出 05_voice/english_master.wav、english.mp3、segments/ 與 timing CSV。注意不要用文字稿替代 WAV 匯入。

## 09｜Timeline：英文顯示字幕（與旁白分開）
1. 進 Timeline。深藍底白字是目前選取頁籤，淺藍灰底深色字是未選取頁籤；主頁籤與英文／雙語子頁籤一致。按 Auto Split / Align（需旁白已核准；有已生成語音時會參考實際結束點）。已有字幕會詢問是否更換，若要保留原核准選 No。
2. RC8 顯示完成視窗及產生幾段 English subtitle cues，按 OK；英文表格在 English display timeline 分頁，與 Bilingual display timeline 分開，不再共用上下狹窄表格。
3. 選列檢查 Start / End 及 Text；例如旁白 00:00:00–00:00:08.200 而語音實際結束於 00:00:05.953，字幕可依語音實際結束縮短。自動時間僅近似。
4. Edit Selected / Split Selected / Merge Next 修改顯示文字與時間；不要改錯 Narration ID 或與下一段重疊。Preview Range 可播放該段（外部播放器；可切換字幕可能需打開播放器字幕功能）。
5. 已有最終英文字幕 SRT 時，可按 Import English Subtitle SRT 替代 Auto Split / Align。這不是 Translation 匯入旁白的同一個功能。
6. 確認字幕、畫面和語音對齊後按 Approve English Subtitles → Yes。若只改顯示字幕，重新核准字幕即可，無需重配音。
7. 需要雙語：先核准中文及英文字幕，按 Bilingual display timeline 分頁 → Create Bilingual Draft → Edit Bilingual 檢查重複中文、段落及時間 → Approve Bilingual。

## 10｜Export & QA：字幕樣式（含 RC8 定位修正）
1. 進 Export & QA。Audio 選 English；Subtitle Language 選 English；Subtitle Mode 選 Burn-in。Windows 內建播放器可直接看永久字幕，不用開啟額外字幕。
2. 按 Subtitle Style。RC8 Default 是 Auto 字型、白字、Font size 14、Outline 1、Shadow 0、Vertical margin 10、Bottom、Background opacity 0%。RC6 Style 可還原舊外觀參數（18/2/1/14）。
3. Font 可選 Auto、Arial、Segoe UI、Microsoft JhengHei；中文或雙語建議 Auto（微軟正黑體，取決於系統實際字型）。Text color 選 White 或 Yellow。
4. Font size 調整 10～26（ASS 相對大小，不是影片像素）；Outline 0～3、Shadow 0～2；Vertical margin 4～60，位置 Bottom（底部置中）／Top（頂部置中）。RC8 已修正 RC7 的 Top 左側置中問題，請分別預覽確認。Background opacity 0% 使用黑描邊，非零為黑底字幕框（百分比越大越不透明）。不要遮住 Test Result、START FQC TEST 等關鍵欄位。
5. 按 Apply（Ctrl+Enter）；已載入的專案會保存樣式。按 Cancel 不套用。
6. 按 Preview Subtitle Style，開始秒數輸入 0（開頭）、100（1 分 40 秒）或 224（接近結尾），按 OK，等待實際輸出最多 10 秒的無聲預覽影片並開外部播放器。這是外觀及畫質確認用，不是語音同步預覽，不影響既有核准。
7. 若字幕遮住操作欄位，回到 Subtitle Style，嘗試 size 12～14、Outline 1、Top 或更適合的 margin，再預覽。每次取樣畫面不同，請至少查首、中、尾。若選到無字幕時間，改其他開始秒數。
8. Style 只作用於 Burn-in；Switchable 或 Sidecar only 由播放器決定字幕樣式。精確字型、背景透明度和 Windows DPI 顯示以實機驗收為準。

## 11｜成品輸出目錄與影片品質
1. Audio 選 English 或 Original Chinese；Subtitle Language 選 English、Chinese、Bilingual 或 None；Subtitle Mode 選 Switchable（內嵌可開關）、Burn-in（燒錄到畫面）或 Sidecar only（MP4 + 外掛 SRT）。
2. NEXT EXPORT SETTINGS 是下一次輸出的設定；LATEST COMPLETED EXPORT 是上一次已完成影片的實際結果，變更下拉選單不會改寫上一支影片。Video Quality 選 Preserve（預設）：保留原解析度；相容 H.264 且無 Burn-in 時可直接複製影像流，Burn-in 一律重編 CRF 21。High Quality：原解析度，重編 CRF 17。Balanced：最高高度 1080，CRF 21。Compact：最高高度 720，CRF 25。Custom：原解析度，依 Custom CRF = 16～30 重編。數字越小通常越清楚且檔案越大；高品質不保證無損。RC8 僅在 Custom 時啟用 CRF 欄位，其他畫質為灰色不可選，避免誤認為有套用手動值。
3. OPH 工廠教學先選 Preserve + Burn-in；你已驗收的 RC7 範例為 243.92 MB → 8.80 MB（縮減 96.39%），字幕及畫質 OK。若還要壓縮，可試 Custom 23～25，比較同一影片的文字與容量；不保證每支影片都能達到此比例。若小字模糊試 High Quality；跨廠分享檔太大可用 Compact，但請核對畫面辨識會不會受影響。原始影片永遠不被覆寫。
4. Preview Subtitle Style 完成後顯示 sample-based estimate（短片樣本位元率＋名義音訊位元率推估）；僅粗估，不保證容量，場景差異會造成誤差。調整設定後需重新預覽。
5. Export destination (optional) → Browse 指定已存在資料夾，例如 D:\TrainingExport。每次產生唯一 Run_日期_時間_識別碼 子目錄。留空則維持原本 Project/07_export；Use Project Destination 可清空。目的地只在本次專案載入期間有效，換專案會清空，避免輸出到上一機種。
6. 按 Render & Verify MP4。等待渲染及完整影音解碼與檔案雜湊驗證；成功顯示 Technical PASS - HUMAN REVIEW REQUIRED，且 LATEST COMPLETED EXPORT 顯示實際聲音、字幕模式、畫質、CRF（或 Video stream copied）、字幕樣式、原始與輸出容量及縮減百分比。若較舊影片缺少原 QA report，實際設定顯示 unavailable，不猜測。輸出按鈕固定於頁面上方，捲動設定不會隱藏。
7. 按 Open Export Folder，應進入剛產生的 Run_ 資料夾，而非 EXE/RC4 舊資料夾。MP4 是成品；同目錄有對應 SRT（選字幕時）及 QA_report.json。進度為工作指示，不是精確百分比。

## 12｜人工 QA 及最終放行
1. 按 Play Latest Export，完整播放影片（例 OPH-4941 3 分 56 秒）。
2. 確認原始畫面沒有縮放錯誤或重要資訊被遮；中文原聲已換為英文（若選 English）；無漏詞、截斷、過快及錯誤發音；字幕/敘述與操作同步。
3. 核對標題、規格、數值、單位、按鍵、步驟、PASS/FAIL 判定。Technical PASS 只表示技術檢查通過，不能代替人工內容確認。
4. 全部符合才按 Approve Latest Final → Yes；成品顯示 MANUAL APPROVED；Save Project。manual_approval.json 記錄此次成品核准。
5. 若僅字幕樣式不佳，回第 10 節調整並重新輸出、重新驗收，不需重做語音。如內容有錯則回對應 Review / Translation / Timeline 修正並重核准下游。
6. 保留先前成品及 QA 報告不變，每次新輸出有獨立資料夾；不會覆寫前一個 Run。

## 13｜工作資料夾與求助
- 01_extract：原聲 WAV；02_asr：原始辨識 SRT/TXT；03_review：修正中文；04_translation：英文旁白；05_voice：英文語音及 timing CSV；06_subtitles：顯示字幕；07_export：預設成品；verification：修訂、警告及預覽；logs：execution.jsonl、debug.log。
- Open Folder / Open Project Folder 開目前專案；Open Export Folder 開最近成品位置。Save Project 保存狀態；Save Project As 是新的工作副本，不是搬移已核准影片。
- 找不到 voice_timing.csv：先確認有成功 Generate / Fit All；Narration 的 Open Timing Report 直接開檔。匯入已有 WAV 未必有逐段 CSV。
- 如按鍵無反應：先看底部狀態、Wait/Cancel Job；檢查是否選列、已核准及是否有視窗在後面。Timeline 的 Auto Split / Align 完成會顯示提示。
- 若卡住可按 Cancel Job，等待取消完成再退出。不可直接刪除使用中的 .project.lock。中文路徑若 Whisper 暫存失敗，依提示選可寫 ASCII TEMP/TMP 後重啟；不使用未知第三方工具。
- 回報請提供版本、操作步驟、截圖、Settings & Logs、execution.jsonl、debug.log、voice_timing.csv（若有）、QA_report.json。若為編譯異常提供 GitHub Actions 完整失敗步驟。勿未授權上傳機密影片或登入資訊。

## 14｜RC8 首次驗收清單
- 保留 RC7 成功版本，確認 RC8 依賴 READY、Zira Test Voice 可聽。
- 先使用備份 Save Project As，確認 RC7 舊稿、語音及核准保留，新輸出不跑到原專案。
- 確認八個主頁籤及 Timeline 兩個子頁籤選取時深藍底白字，未選取淺藍灰底。切換 Timeline、打開 Edit Selected、AI Request 及 Subtitle Style 視窗，驗證 Windows 縮放與所有底部按鍵。
- 分別設定 Top、Bottom 並 Apply，再 Preview Subtitle Style 0、100、224 秒，確認分別置中在上方、下方且不遮重要按鈕；以 Preserve 輸出至自訂中文/空格路徑，播放驗收。
- 確認 Preserve 時 Custom CRF 灰色、Custom 時可選 25；更改選項後上一支已輸出影片的 Actual 欄不應變動。再以新專案走完整流程（含真實 Whisper、SAPI），測試 Balanced/Compact/High Quality/Custom，對比檔案大小與小字可讀性。
- RC8 的 Windows 11 EXE、真實 Whisper/SAPI 及 DPI 視覺驗收仍需實機確認。若 RC8 異常，可退回未修改的 RC7 程式及原專案備份。
