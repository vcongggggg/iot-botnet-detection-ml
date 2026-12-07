@echo off
chcp 65001 >nul
title HE THONG DEMO 3 BEN: ATTACKER - AI IoT-NIDS - VICTIM IoT
echo ============================================================================
echo   KHOI DONG MO HINH THUC NGHIEM 3 BEN (IOT BOTNET DETECTION - NHOM 4)
echo   1. Ben 1 (Ke tan cong Red Team Botnet)  : http://127.0.0.1:9090
echo   2. Ben 2 (Tram Gac AI NIDS - Admin SOC) : http://127.0.0.1:5000
echo   3. Ben 3 (Thiet bi IoT Nan nhan - User) : http://127.0.0.1:8088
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

start "BEN 1 - RED TEAM BOTNET CONSOLE (Port 9090)" cmd /k "python "%~dp0live_demo\attacker_botnet_console.py" --host 127.0.0.1 --port 9090"
start "BEN 2 - AI NIDS ADMIN SOC (Port 5000)" cmd /k "python "%~dp0live_demo\ai_nids_guardian_server.py" --host 127.0.0.1 --port 5000"
start "BEN 3 - VICTIM IoT DEVICE (Port 8088)" cmd /k "python "%~dp0live_demo\victim_iot_server.py" --host 127.0.0.1 --port 8088"

echo [*] Dang cho ca 3 dich vu san sang (9090, 5000, 8088)...
powershell -NoProfile -Command "$urls=@('http://127.0.0.1:9090/','http://127.0.0.1:5000/api/stats','http://127.0.0.1:8088/api/status'); for($i=0;$i -lt 40;$i++){$ok=$true; foreach($u in $urls){try{$r=Invoke-WebRequest -UseBasicParsing -Uri $u -TimeoutSec 1; if($r.StatusCode -ne 200){$ok=$false;break}}catch{$ok=$false;break}}; if($ok){exit 0}; Start-Sleep -Milliseconds 300}; exit 1"
if errorlevel 1 (
    echo [!] Mot hoac nhieu dich vu khong phan hoi kip thoi. Kiem tra cac cua so cmd vua mo!
    pause
    exit /b 1
)

start http://127.0.0.1:9090
start http://127.0.0.1:5000
start http://127.0.0.1:8088

echo [+] Da khoi dong thanh cong ca 3 ben va mo giao dien tren trinh duyet!
pause

