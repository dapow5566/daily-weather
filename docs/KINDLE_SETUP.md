# Kindle Paperwhite 2（5.4.5.1、免登入帳號）越獄與天氣看板部署手冊

本手冊專為 **Kindle Paperwhite 2（第 6 代 / PW2）**、目前韌體 **`5.4.5.1`** 且 **不登入 Amazon 帳號** 的情境編寫，帶您一步步完成改造。

---

## 事前準備

- 一台 **Kindle Paperwhite 2（第 6 代）**（電量建議充至 60% 以上）
- 一條可傳輸資料的 Micro-USB 傳輸線（非純充電線）
- 一個免費的 **GitHub 帳號**
- 家中 2.4GHz Wi-Fi（PW2 不支援 5GHz Wi-Fi，請務必連接 2.4GHz SSID）

> [!NOTE]
> **確認機型**：在 Kindle 進入 `設定 (Settings)` → 右上角選單 → `裝置資訊 (Device Info)`，確認韌體為 `5.4.5.1` 且機型為 Paperwhite 2（序號前 4 碼通常為 `90D4`、`90D5`、`90D6`、`90D7`、`90D8`、`90F2`、`9017`、`9060`～`9063` 或 `B0` 開頭對應號段）。

---

## 第一階段：升級至 PW2 最終官方韌體 `5.12.2.2`

PW2 的官方最終版本是 `5.12.2.2`（Amazon 已停止更新此機型，因此**永遠不會**收到封鎖越獄的 `5.18.1+` OTA）。升級到 `5.12.2.2` 後系統較穩定，且可直接走免登入帳號的 **WatchThis** 越獄。

1. 下載 PW2 官方最終韌體：
   - 官方載點：`https://s3.amazonaws.com/firmwaredownloads/update_kindle_paperwhite_v2_5.12.2.2.bin`
2. 用 USB 連接電腦，將 `.bin` 檔直接複製到 **Kindle 磁碟根目錄**（與 `documents` 資料夾同一層，不可放在子資料夾中）。
3. 安全退出 USB 並拔除線材。
4. 在 Kindle 上點 `選單 → 設定 (Settings) → 選單 → 更新您的 Kindle (Update Your Kindle)` 並確認更新。
5. **若從 `5.4.5.1` 直升時出現「無效的更新檔（Invalid Update File）」**：
   - 這是因 `5.4.x` 跨度過大所致，請先至 [KindleModding 韌體封存頁](https://kindlemodding.org/) 或 MobileRead 搜尋下載 PW2 中繼版本（如 `5.6.1.1`）的官方 `.bin` 檔，依相同方式先更新至 `5.6.1.1`，完成重開機後再刷入 `5.12.2.2`。

---

## 第二階段：免登入 Amazon 帳號越獄（WatchThis）

由於不登入 Amazon 帳號，請採用利用離線展示模式（Demo Mode）的 **WatchThis** 越獄，**全程完全不需要 Amazon 帳號**：

> 請同步對照最新社群套件頁面：[MobileRead WatchThis 主題](https://www.mobileread.com/forums/showthread.php?t=346037) 或 [KindleModding Wiki](https://kindlemodding.org/) 下載對應 PW2 `5.12.2.2` 的官方壓縮檔。

### 步驟 2.1：重置並進入離線 Demo Mode
1. 確認 Kindle 已經是 `5.12.2.2`，進入 `Settings → Menu → Reset Device`（恢復原廠設定）。
2. 重開機進入初始設定畫面時：
   - 語言請選擇 **`English (United Kingdom)`**（之後越獄完成可再改回中文）。
   - 要求連線 Wi-Fi 時，選擇「稍後設定 / 跳過」或故意輸入錯誤密碼後退回，**不要登入 Amazon 帳號**。
3. 進入主畫面後，點頂部搜尋列，精確輸入以下指令並按搜尋：
   ```text
   ;enter_demo
   ```
4. 重新啟動 Kindle（長按電源鍵選 Restart）。

### 步驟 2.2：載入 WatchThis 越獄檔案
1. 重開機後會進入 Demo Mode 初始設定畫面；在畫面右下角用**兩根手指同時點擊，接著立刻單指向左滑動**（密技手勢）以跳過 Demo 設定精靈。
2. 進入離線 Demo 主畫面後，在頂部搜尋列輸入：
   ```text
   ;demo
   ```
3. 在跳出的選單選擇 **`Sideload Content`**，然後接上 USB 線連接電腦。
4. 依照下載的 WatchThis 說明書，將解壓縮後的 payload 檔案（含 `.demo` 資料夾等）複製到 Kindle 根目錄。
5. 拔除 USB 並依 WatchThis 指示觸發重開機與安裝（畫面出現越獄完成字樣即成功）。

### 步驟 2.3：安裝 Hotfix、DevCerts、MRPI 與 KUAL（重要！）
> [!CAUTION]
> **未註冊裝置連網前必看**：請務必先裝完 **Hotfix** 與 **MRPI + KUAL + DevCerts**，最後才開啟 Wi-Fi 連線，避免未登入帳號的 Kindle 連網後重置開發者金鑰導致 KUAL 無法開啟。

1. **安裝 Universal Hotfix**：從 MobileRead NiLuJe Snapshots 下載 `JailBreak Hotfix`（`Update_jailbreak_hotfix_*_install.bin`），放進 Kindle 根目錄 → `Settings → Update Your Kindle` 執行安裝。
2. **安裝 MRPI（套件安裝器）**：下載 `MRPI` 壓縮檔，將裡面的 `extensions` 與 `mrpackages` 兩個資料夾複製到 Kindle 根目錄。
3. **安裝 KUAL（Booklet / Coplate 版）**：下載 `KUAL (coplate)` 壓縮檔，把裡面的 `Update_KUALBooklet_*_install.bin` 放進 Kindle 的 `mrpackages` 資料夾內。
4. 若有提供 `DevCerts` 套件，一併將 `.bin` 放入 `mrpackages` 資料夾。
5. 安全退出 USB，在 Kindle 搜尋列輸入以下指令並按搜尋：
   ```text
   ;log mrpi
   ```
6. 等待畫面安裝並自動重開機後，書庫清單就會出現 **KUAL**！
7. 接著到 `Settings → Wi-Fi` 連上家中 **2.4GHz Wi-Fi**（若跳出要求登入 Amazon 帳號，直接點 Cancel／Skip 跳過即可，Wi-Fi 連線設定仍會保留）。

---

## 第三階段：建立 GitHub 倉庫並啟用雲端免費產圖

本專案透過 GitHub Actions 每天台灣時間 **`06:15`** 與 **`18:15`** 自動在雲端產圖並發佈至 GitHub Pages，完全免費且家中不用開電腦。

### 步驟 3.1：將本專案上傳至您的 GitHub
1. 登入 GitHub，建立一個新的 **Public（公開）** 倉庫（例如命名為 `kindle-weather`；GitHub 免費帳號需設為 Public 才能免費使用 GitHub Pages）。
2. 將 `c:\AntiGravity\` 內的所有檔案（包含隱藏資料夾 `.github/workflows/update-weather.yml`）推送或上傳至 `main` 分支。
   - **特別注意**：若使用網頁拖曳上傳，請確認 `.github/workflows/update-weather.yml` 有確實被建立在倉庫中。

### 步驟 3.2：開啟 GitHub Pages
1. 進入倉庫的 **Settings → Pages**。
2. 在 **Build and deployment → Source** 下拉選單，選擇 **`GitHub Actions`**。

### 步驟 3.3：（選配）設定 Google Calendar 今日／明日行程
如果您希望看板右下角顯示今天與明天的行程：
1. 用電腦打開 [Google 日曆](https://calendar.google.com/) → 左側點目標日曆旁的 `⋮` → **設定和共用**。
2. 往下捲動到「整合日曆」→ 複製 **「iCal 格式的私密網址」**（結尾為 `.ics`）。
3. 回到 GitHub 倉庫 → **Settings → Secrets and variables → Actions → New repository secret**：
   - Name 填入：`GCAL_ICS_URL`
   - Secret 貼上剛複製的 `.ics` 網址 → 儲存。
4. **隱私提醒**：`GCAL_ICS_URL` 網址本身完全加密保密不會公開；但發佈到 GitHub Pages 的最終 PNG 圖片是公開網址。若不想讓敏感行程標題出現在圖片上，可改用「家庭／生活專用日曆」，或不設定 `GCAL_ICS_URL`（畫面會自動隱藏行程框並把 24 小時圖表與 5 日預報加大，版面依然美觀）。

### 步驟 3.4：手動觸發第一次產圖並預覽
1. 到 GitHub 倉庫上方點 **Actions** → 左側選 **`Update Kindle Weather Dashboard`** → 點右側 **`Run workflow`**。
2. 約 1～2 分鐘跑完變綠燈後，打開瀏覽器輸入：
   - 預覽頁：`https://<您的GitHub帳號>.github.io/<倉庫名稱>/`
   - Kindle 專用圖：`https://<您的GitHub帳號>.github.io/<倉庫名稱>/dashboard_kindle.png`
3. 確認預覽頁正常顯示**台中市南屯區**的天氣、農曆、月相、生活建議與預報圖！

---

## 第四階段：Windows 一鍵打包並部署到 Kindle PW2

舊版 Kindle 內建的 OpenSSL 不支援現代 GitHub Pages 的 TLS 1.2/1.3 加密，我們已寫好 PowerShell 腳本，會自動幫您抓好**靜態編譯 ARMv7 `curl`** 與最新 **`cacert.pem`** 並修正換行符號。

1. 在 Windows 開啟 PowerShell，切到專案目錄並執行（請換成您第三階段的真實網址）：
   ```powershell
   cd c:\AntiGravity
   .\scripts\prepare_kindle_bundle.ps1 -ImageUrl "https://<您的GitHub帳號>.github.io/<倉庫名稱>/dashboard_kindle.png"
   ```
2. 腳本完成後，會產生 `c:\AntiGravity\kindle_usb_root\`，裡面包含：
   - `weather/`（含所有腳本、設定好的 `config.env`、`bin/curl` 與 `cacert.pem`）
   - `extensions/weather_dashboard/`（KUAL 選單）
3. 將 Kindle 透過 USB 接上電腦，把 `kindle_usb_root/` 內的 **`weather`** 與 **`extensions`** 兩個資料夾直接複製到 **Kindle 根目錄**（若詢問合併 `extensions` 資料夾，請選擇合併／覆蓋）。
4. 安全退出並拔除 USB 線。

---

## 第五階段：實機驗收與正式啟用

請依序在 Kindle 上開啟 **KUAL** → **`Weather Dashboard (天氣看板)`** 進行三步驗收：

1. **步驟 1 — 單次立即更新測試（`單次立即更新測試`）**
   - 點擊後等待約 15～30 秒，Kindle 會開啟 Wi-Fi、下載最新圖片並全螢幕刷新。
   - **檢查方向**：橫放桌面時若文字上下顛倒，只要把 GitHub 上 `config.json` 裡的 `"rotate_for_kindle"` 從 `"ccw"` 改成 `"cw"`（反之亦然）再重跑 Action 即可。
2. **步驟 2 — 60 秒休眠喚醒測試（`60 秒休眠喚醒測試`）**
   - 點擊後會先更新一次畫面，關閉 Wi-Fi 與背光進入深度休眠；靜待 60 秒，確認 Kindle 會自己醒來再次更新第 2 次並自動退回原生介面。
3. **步驟 3 — 正式啟動（`啟動每日自動更新看板`）**
   - 確認以上都成功後，點此選項即正式進入每日 `06:30` 與 `18:30` 自動喚醒更新模式！

---

## 如何退出看板回到一般電子書／常見問題排解

### 如何退出看板模式？
- **方法 A（最簡單）**：長按 Kindle 電源鍵約 10～20 秒強制重開機，重開後就會回到原本的 Kindle 閱讀介面（不會自動鎖死）。
- **方法 B**：若在 KUAL 介面中，點選 `停止看板並恢復原生介面`。
- **方法 C**：接上 USB 後，在 Kindle 根目錄的 `weather/` 資料夾內新增一個名為 `STOP` 的空檔案，下次喚醒即會安全退出並恢復原生介面。

### 畫面沒有更新或顯示失敗怎麼查？
將 Kindle 接上電腦，用記事本開啟 `/weather/weather.log`，裡面會清楚記錄每次 Wi-Fi 連線、curl 下載狀態、PNG 驗證、電量與 RTC 鬧鐘設定結果。

### 想修改地點、更新時刻或顯示項目？
- **地點／旋轉方向／顯示模組**：編輯專案中的 `config.json` 並推送到 GitHub（或直接在 GitHub 網頁編輯提交），Actions 會自動重產圖片。
- **每日更新時間**：需同時調整兩處：
  1. `.github/workflows/update-weather.yml` 的 `cron`（UTC 時間，需比台灣時間減 8 小時，且建議比 Kindle 喚醒早 15 分鐘）。
  2. Kindle 上 `/mnt/us/weather/config.env` 的 `WAKE_TIMES`（台灣時間，例如 `"06:30 18:30"` 或 `"07:00"`）。
