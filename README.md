# Kindle Paperwhite 2 橫向電子紙天氣看板（台中市南屯區）

將閒置的 **Kindle Paperwhite 2（6th Gen，758×1024）** 改造成一台**橫向（1024×758）**、**超長續航**、**每天自動透過 Wi-Fi 更新**的個人電子紙氣象＋行程看板。

- **雲端零費用**：透過 GitHub Actions 每天定時產圖並發佈至 GitHub Pages，免自備主機、免 API Key。
- **超長電池續航**：Kindle 平常關閉 Wi-Fi 與前光背光並進入 Suspend-to-RAM 深度休眠，僅在設定時刻（預設每天 `06:30`、`18:30`）由硬體 RTC 喚醒下載顯示，充一次電可用數週。
- **支援老舊 Kindle HTTPS**：內建 Windows 一鍵打包腳本，自動打包靜態編譯 ARMv7 `curl` 與最新 `cacert.pem`，解決舊韌體 OpenSSL 無法連線現代 HTTPS 的問題。
- **全程免登入 Amazon 帳號**：手冊涵蓋 PW2 `5.4.5.1` 升級至最終版 `5.12.2.2` 並以 WatchThis 離線越獄的完整步驟。

## 看板功能一覽

- **即時天氣與環境指標**（Open-Meteo，免 Key）：台中市南屯區目前氣溫、體感溫度、今日高低溫、降雨機率、濕度、風速、紫外線 UVI、PM2.5 與 US AQI。
- **未來 24 小時趨勢圖**：氣溫折線圖＋降雨機率長條圖。
- **未來 5 日預報**：每日天氣圖示、高低溫與降雨機率。
- **農曆日期、二十四節氣與月相**：純天文演算法計算農曆月日、節氣與高對比北半球月相圓圖。
- **智慧生活建議**：依當日溫差、降雨機率、UVI 與 PM2.5 自動產生穿搭／帶傘／口罩建議。
- **NCDR 台灣天氣警特報橫幅**（免 Key）：自動偵測台中市／南屯區有效之大雨、豪雨、低溫、強風、颱風等警特報，有警報時自動於頂部跳出黑底白字橫幅，平時無警報完全不佔版面。
- **Google Calendar 今日／明日行程（選配）**：透過 GitHub Secret (`GCAL_ICS_URL`) 安全讀取私密 `.ics`（支援重複行程）；未設定時自動隱藏並放大氣象預報區塊。

## 專案目錄結構

```text
.
├── config.json                                 # 地點、顯示開關、旋轉方向設定
├── requirements.txt                            # Python 依賴套件
├── .github/workflows/update-weather.yml        # GitHub Actions 排程產圖與 Pages 發佈
├── renderer/
│   ├── weather_api.py                          # Open-Meteo 天氣與空品 API
│   ├── alerts.py                               # NCDR 民生示警 CAP 警特報篩選
│   ├── lunar.py                                # 農曆、二十四節氣與月相計算
│   ├── advisor.py                              # 智慧穿搭／帶傘／空品建議引擎
│   ├── calendar_ical.py                        # Google Calendar .ics 行程解析
│   ├── icons.py                                # 高對比電子紙向量圖示與月相繪製
│   └── render_dashboard.py                     # 1024x758 繪圖與 758x1024 Kindle 輸出
├── kindle/
│   ├── weather/                                # Kindle 裝置端省電腳本與設定範本
│   └── extensions/weather_dashboard/           # KUAL 圖形化控制選單
├── scripts/
│   └── prepare_kindle_bundle.ps1               # Windows 一鍵打包腳本（含靜態 curl）
├── tests/
│   └── test_renderer.py                        # 單元測試與輸出格式驗證
└── docs/
    └── KINDLE_SETUP.md                         # PW2 (5.4.5.1) 免帳號越獄與安裝完整手冊
```

## 快速開始

1. 完整越獄、GitHub Pages 設定與 Kindle 部署步驟，請直接閱讀 **[docs/KINDLE_SETUP.md](docs/KINDLE_SETUP.md)**。
2. 若電腦已安裝 Python 3.10+，也可在本機執行離線預覽測試：
   ```bash
   pip install -r requirements.txt
   pytest -v
   python -m renderer.render_dashboard --mock --mock-full
   ```
   產出的預覽圖位於 `dist/dashboard_preview.png`（1024×758 橫向）與 `dist/dashboard_kindle.png`（758×1024 Kindle 專用灰階圖）。
