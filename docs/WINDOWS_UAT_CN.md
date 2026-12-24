# Windows 11 實機試驗清單（RC6 Windows 實機 PENDING）
1. GitHub Actions Windows Build 成功，下載整個 onedir artifact；無 Python 的 Windows 11 英文系統開啟 EXE。
2. 操作端確認未預裝 Python/FFmpeg/Whisper；四個 override 欄留空，自動 Check Dependencies。檢查工具/模型完整性、無 PATH fallback；另測缺模型、缺 DLL、修改模型、Voice 缺失（不可靜默改男聲）、讀寫權限、低空間與取消。断網重啟後應可進行本機流程。
3. OPH-4941 236.24s 原始 MP4：本機 Whisper 中文、原稿校訂、詞庫 SN/MAC/BMSID/RMDU/PSE、英文稿核准。
4. OPH 16 段英文旁白與 33 段字幕各自匯入；檢查 mapping，確認只改字幕不重配音。使用 David/Zira 實際生成全部英文段落；超時刻意測試，檢查 CSV 與 no truncation。聆聽每段。
5. 三種字幕模式、三種畫質選項、中文原聲＋中文/英文/雙語、英文女聲/男聲。檢查 VLC/PotPlayer 可開關及永久字幕可見；尤其 CJK 字型。確認畫面細字清楚、技術內容正確。
6. 16:28 SOP 原片、62 段英文口白及原字幕取得後進行同樣完整流程。量測 CPU 耗時、工具版本、記憶體/空間；匯出前後時長、解析度、完整解碼和人工首中尾＋所有操作點。
7. Windows DPI 100/125/150/175%，工作列不遮按鈕、滾動與視窗縮放、Enter 操作。關閉重開、減少變更引起的下游重配音、不同 model Profile 不殘留。
8. 測試離線模式斷網（除安裝之外不連網），若公司同意 API 則用非機密測試文字，確認只送出有明示同意的 payload，禁止媒體上傳。
9. 記錄每項 PASS/FAIL/BLOCKED、日期、OS、工具版本、截圖、logs、voice timing CSV、作品播放結果、QA_report.json。所有重大問題通過回歸後才可轉正式 V1.0。

10. RC4 實際專案：確認 37 段 zh/raw/blocks、中文核准、英文草稿不變；原片雜湊比對；必要時 Relink Source。Approve Narration → Check Installed Voices → Zira → Test Voice → Generate / Fit All；語音超時或缺失明確提示。
11. 中文/空格安裝、專案及輸入路徑，中文 Windows 帳號、TEMP/TMP 情境，實際 Whisper 辨識後檢查暫存資料夾清除；環境 Check Dependencies 最終結果提示、中文錯誤紀錄可讀。
12. 在 1366x768 及 1920x1080、100/125/150/175% DPI 下逐一測 Edit Selected、Split、Glossary、AI Request、Find/Replace 的固定底部按鈕，Ctrl+Enter、Esc、捲軸、Preview Range；檢查主視窗工作列及 Narration。
