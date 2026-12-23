@echo off
chcp 65001 >nul
title RED TEAM (MAY 2) - STRICT BLACK-BOX IoT ATTACK CONSOLE
echo ============================================================================
echo   RED TEAM (MAY 2) - STRICT BLACK-BOX IoT ATTACK CONSOLE (100%% STANDALONE)
echo ============================================================================
set "RED_TARGET_IP="
set /p "RED_TARGET_IP=Nhap IPv4 LAN cua May 1 Blue Team (bat buoc, khong nhap localhost): "
if not defined RED_TARGET_IP (
    echo [!] Can nhap IP LAN cua May 1 de demo hai may.
    pause
    exit /b 1
)

powershell -NoProfile -Command "if ($env:RED_TARGET_IP -notmatch '^[0-9.]+$') { exit 1 }; $parsed=$null; if(-not [System.Net.IPAddress]::TryParse($env:RED_TARGET_IP,[ref]$parsed) -or [System.Net.IPAddress]::IsLoopback($parsed) -or $parsed.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork) { exit 1 }"
if errorlevel 1 (
    echo [!] Nhap IPv4 LAN hop le cua May 1; localhost va IPv6 khong duoc chap nhan cho demo hai may.
    pause
    exit /b 1
)

echo [*] Khoi dong Red Team Console tai http://127.0.0.1:9091
if not defined RED_CONSOLE_TOKEN (
    set /p "RED_CONSOLE_TOKEN=Nhap RED_CONSOLE_TOKEN (Enter de tu sinh va luu vao %TEMP%\iot_nids_red_token.txt): "
    if not defined RED_CONSOLE_TOKEN (
        for /f "usebackq delims=" %%T in (`powershell -NoProfile -Command "$t=[Guid]::NewGuid().ToString('N'); Set-Content -Path (Join-Path $env:TEMP 'iot_nids_red_token.txt') -Value $t -Encoding ascii; Write-Output $t"`) do set "RED_CONSOLE_TOKEN=%%T"
        echo [+] Da luu RED_CONSOLE_TOKEN vao: %TEMP%\iot_nids_red_token.txt ^(mo file nay de copy token vao :9091^).
    ) else (
        echo [+] RED_CONSOLE_TOKEN da duoc nhap thu cong ^(khong in ra man hinh^).
    )
) else (
    echo [+] RED_CONSOLE_TOKEN da duoc nap tu bien moi truong ^(khong in ra man hinh^).
)
start "RED TEAM - BLACK-BOX CONSOLE (:9091)" cmd /k "python "%~dp0blackbox_attacker.py" --host 127.0.0.1 --port 9091 --target-ip %RED_TARGET_IP%"

powershell -NoProfile -Command "for($i=0;$i -lt 30;$i++){try{$r=Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:9091/api/history' -TimeoutSec 1; if($r.StatusCode -eq 200){exit 0}}catch{}; Start-Sleep -Milliseconds 300}; exit 1"
if errorlevel 1 (
    echo [!] Khong ket noi duoc toi Red Team Console (:9091). Kiem tra cua so cmd!
    pause
    exit /b 1
)

start http://127.0.0.1:9091
echo [+] Red Team Black-Box Console da san sang!
pause
