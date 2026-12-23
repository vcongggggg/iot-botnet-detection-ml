@echo off
chcp 65001 >nul
title BLUE TEAM (MAY 1) - AI IoT-NIDS SOC + INLINE SENSOR
echo ============================================================================
echo   KHOI DONG BLUE TEAM (MAY 1 - DEFENDER ^& PROTECTED IoT ZONE)
echo   1. AI NIDS Admin SOC (Loopback Isolated): http://127.0.0.1:5000
echo   2. IoT Sensor bind LAN                   : 0.0.0.0:8088 (Telnet :2323)
echo ============================================================================

if not defined SOC_ADMIN_TOKEN (
    set /p "SOC_ADMIN_TOKEN=Nhap X-SOC-Token (Enter de tu sinh va luu vao %TEMP%\iot_nids_soc_token.txt): "
    if not defined SOC_ADMIN_TOKEN (
        for /f "usebackq delims=" %%T in (`powershell -NoProfile -Command "$t=[Guid]::NewGuid().ToString('N'); Set-Content -Path (Join-Path $env:TEMP 'iot_nids_soc_token.txt') -Value $t -Encoding ascii; Write-Output $t"`) do set "SOC_ADMIN_TOKEN=%%T"
        echo [+] Da luu X-SOC-Token vao: %TEMP%\iot_nids_soc_token.txt ^(mo file nay de copy token vao :5000^).
    ) else (
        echo [+] X-SOC-Token da duoc nhap thu cong ^(khong in ra man hinh^).
    )
) else (
    echo [+] X-SOC-Token da duoc nap tu bien moi truong ^(khong in ra man hinh^).
)

for /f "usebackq delims=" %%I in (`powershell -NoProfile -Command "$ip=(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -match '^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[0-1])\.)' -and $_.PrefixOrigin -ne 'WellKnown' } | Select-Object -First 1 -ExpandProperty IPAddress); if(-not $ip){$ip='127.0.0.1'}; Write-Output $ip"`) do set "LAN_IP=%%I"
echo [+] Dia chi IP LAN cua May 1 (giao cho Red Team nhap): %LAN_IP%
echo [+] Victim Portal tren May 1: http://%LAN_IP%:8088

start "BLUE TEAM - AI NIDS GUARDIAN (:5000 LOOPBACK)" cmd /k "python "%~dp0guardian_soc.py" --host 127.0.0.1 --port 5000"
start "BLUE TEAM - INLINE IoT NETWORK SENSOR (:8088/:2323)" cmd /k "python "%~dp0iot_network_sensor.py" --host 0.0.0.0 --http-port 8088 --telnet-port 2323 --guardian-url http://127.0.0.1:5000"

echo [*] Dang cho Guardian (:5000) va IoT Sensor (:8088) san sang...
powershell -NoProfile -Command "$urls=@('http://127.0.0.1:5000/api/stats','http://127.0.0.1:8088/api/status'); for($i=0;$i -lt 40;$i++){$ok=$true; foreach($u in $urls){try{$r=Invoke-WebRequest -UseBasicParsing -Uri $u -TimeoutSec 1; if($r.StatusCode -ne 200){$ok=$false;break}}catch{$ok=$false;break}}; if($ok){exit 0}; Start-Sleep -Milliseconds 300}; exit 1"
if errorlevel 1 (
    echo [!] Dich vu Blue Team khong phan hoi kip thoi. Kiem tra 2 cua so cmd vua mo!
    pause
    exit /b 1
)

start http://127.0.0.1:5000
start http://127.0.0.1:8088
echo [+] Blue Team da san sang! Red Team chi can nhap Target IP: %LAN_IP%
pause
