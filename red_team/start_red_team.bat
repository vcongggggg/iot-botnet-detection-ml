@echo off
chcp 65001 >nul
title RED TEAM (MAY 2) - STRICT BLACK-BOX IoT ATTACK CONSOLE
echo ============================================================================
echo   RED TEAM (MAY 2) - STRICT BLACK-BOX IoT ATTACK CONSOLE (100%% STANDALONE)
echo ============================================================================
set "RED_TARGET_IP="
set /p "RED_TARGET_IP=Nhap IP May 1 Blue Team (Enter de dung mac dinh 127.0.0.1): "
if not defined RED_TARGET_IP set "RED_TARGET_IP=127.0.0.1"

powershell -NoProfile -Command "if ($env:RED_TARGET_IP -notmatch '^(localhost|[0-9a-fA-F.:]+)$') { exit 1 }"
if errorlevel 1 (
    echo [!] Dia chi IP muc tieu khong hop le ^(chi cho phep localhost hoac ky tu IP^).
    pause
    exit /b 1
)

echo [*] Khoi dong Red Team Console tai http://127.0.0.1:9091
start "RED TEAM - BLACK-BOX CONSOLE (:9091)" cmd /k "python "%~dp0blackbox_attacker.py" --host 127.0.0.1 --port 9091"

powershell -NoProfile -Command "for($i=0;$i -lt 30;$i++){try{$r=Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:9091/api/history' -TimeoutSec 1; if($r.StatusCode -eq 200){exit 0}}catch{}; Start-Sleep -Milliseconds 300}; exit 1"
if errorlevel 1 (
    echo [!] Khong ket noi duoc toi Red Team Console (:9091). Kiem tra cua so cmd!
    pause
    exit /b 1
)

start http://127.0.0.1:9091
echo [+] Red Team Black-Box Console da san sang!
pause
