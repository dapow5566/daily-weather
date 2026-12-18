<#
.SYNOPSIS
    一鍵準備 Kindle Paperwhite 2 天氣看板 USB 部署套件（含靜態 ARMv7 curl 與最新 CA 憑證）。
.DESCRIPTION
    自動執行以下作業：
    1. 複製 kindle/weather 與 kindle/extensions 到 kindle_usb_root/。
    2. 強制將所有 .sh 檔案轉為 Unix LF 換行（避免 Windows CRLF 造成 Kindle BusyBox 執行失敗）。
    3. 從 stunnel/static-curl 下載相容 PW2 之靜態 armv7-musl curl，並從 curl.se 下載最新 cacert.pem。
    4. 依傳入的 -ImageUrl（或互動輸入）產生 config.env。
.EXAMPLE
    .\scripts\prepare_kindle_bundle.ps1 -ImageUrl "https://你的帳號.github.io/kindle-weather/dashboard_kindle.png"
#>
param(
    [string]$ImageUrl = "",
    [string]$WakeTimes = "06:30 18:30",
    [switch]$SkipDownload
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$OutputRoot = Join-Path $ProjectRoot "kindle_usb_root"
$WeatherOut = Join-Path $OutputRoot "weather"
$BinOut = Join-Path $WeatherOut "bin"
$ExtOut = Join-Path $OutputRoot "extensions"

Write-Host "=== 正在建立 Kindle PW2 部署套件 ===" -ForegroundColor Cyan

if (Test-Path $OutputRoot) {
    Remove-Item -Recurse -Force $OutputRoot
}
New-Item -ItemType Directory -Path $BinOut -Force | Out-Null
New-Item -ItemType Directory -Path $ExtOut -Force | Out-Null

# 1. 複製腳本與 KUAL 選單
Copy-Item -Path (Join-Path $ProjectRoot "kindle\weather\*") -Destination $WeatherOut -Recurse -Force
Copy-Item -Path (Join-Path $ProjectRoot "kindle\extensions\*") -Destination $ExtOut -Recurse -Force

# 2. 產生 config.env
if ([string]::IsNullOrWhiteSpace($ImageUrl)) {
    Write-Host ""
    $ImageUrl = Read-Host "請輸入您的 GitHub Pages 圖片網址（留空可稍後再手動編輯 config.env）"
}

$ConfigEnvPath = Join-Path $WeatherOut "config.env"
$ExampleText = Get-Content -Path (Join-Path $WeatherOut "config.env.example") -Raw -Encoding UTF8
if (-not [string]::IsNullOrWhiteSpace($ImageUrl)) {
    $ExampleText = $ExampleText -replace 'IMAGE_URL=".*"', ('IMAGE_URL="' + $ImageUrl.Trim() + '"')
}
$ExampleText = $ExampleText -replace 'WAKE_TIMES=".*"', ('WAKE_TIMES="' + $WakeTimes.Trim() + '"')
$ExampleText = $ExampleText -replace "`r`n", "`n"
[System.IO.File]::WriteAllText($ConfigEnvPath, $ExampleText, (New-Object System.Text.UTF8Encoding($false)))

# 3. 確保所有 .sh 與 .env 皆為 Unix LF（無 UTF-8 BOM）
Get-ChildItem -Path $OutputRoot -Recurse -Include *.sh, *.env, *.example | ForEach-Object {
    $raw = [System.IO.File]::ReadAllText($_.FullName, [System.Text.Encoding]::UTF8)
    $lf = $raw -replace "`r`n", "`n"
    [System.IO.File]::WriteAllText($_.FullName, $lf, (New-Object System.Text.UTF8Encoding($false)))
}
Write-Host "[OK] 已確保所有 Shell 腳本皆為 Unix LF 換行格式" -ForegroundColor Green

# 4. 下載靜態 ARMv7 curl 與最新 CA 憑證
if (-not $SkipDownload) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

    Write-Host "正在下載最新 CA 憑證 (cacert.pem)..."
    $CaPath = Join-Path $WeatherOut "cacert.pem"
    Invoke-WebRequest -Uri "https://curl.se/ca/cacert.pem" -OutFile $CaPath -UseBasicParsing
    Write-Host "[OK] 已下載 $CaPath" -ForegroundColor Green

    Write-Host "正在查詢 stunnel/static-curl 最新 armv7-musl 版本..."
    $Headers = @{ "User-Agent" = "KindlePW2BundleBuilder/1.0" }
    $Release = Invoke-RestMethod -Uri "https://api.github.com/repos/stunnel/static-curl/releases/latest" -Headers $Headers
    $Asset = $Release.assets | Where-Object { $_.name -match "curl-linux-armv7-musl-.*\.tar\.xz$" } | Select-Object -First 1

    if ($null -eq $Asset) {
        throw "在 stunnel/static-curl 最新 Release 中找不到 armv7-musl 檔案，請至 GitHub Releases 手動下載並放入 $BinOut\curl"
    }

    $TempDir = Join-Path $env:TEMP ("kindle_curl_" + [Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $TempDir -Force | Out-Null
    try {
        $ArchivePath = Join-Path $TempDir $Asset.name
        Write-Host "正在下載 $($Asset.name) ..."
        Invoke-WebRequest -Uri $Asset.browser_download_url -OutFile $ArchivePath -UseBasicParsing

        & tar -xf $ArchivePath -C $TempDir
        $CurlExtracted = Get-ChildItem -Path $TempDir -Recurse -File -Filter "curl" | Select-Object -First 1
        if ($null -eq $CurlExtracted) {
            throw "解壓縮後找不到 curl 執行檔"
        }
        Copy-Item -Path $CurlExtracted.FullName -Destination (Join-Path $BinOut "curl") -Force
        Write-Host "[OK] 已打包靜態 ARMv7 curl 至 $BinOut\curl" -ForegroundColor Green
    }
    finally {
        Remove-Item -Recurse -Force $TempDir -ErrorAction SilentlyContinue
    }
}
else {
    Write-Host "[SKIP] 已略過下載靜態 curl 與 cacert.pem（測試模式）" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "=== 打包完成！ ===" -ForegroundColor Cyan
Write-Host "請將以下資料夾內的「weather」與「extensions」直接複製到 Kindle USB 根目錄："
Write-Host "  $OutputRoot" -ForegroundColor White
