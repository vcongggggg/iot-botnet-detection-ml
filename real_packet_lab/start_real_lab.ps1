$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$env:SOC_ADMIN_TOKEN = "nhom4-real-lab-2026"

New-Item -ItemType Directory -Force -Path (Join-Path $PSScriptRoot "logs") | Out-Null

Write-Host "[1/3] Khoi dong Docker Real-Packet Lab (victim + Zeek 9.0.2 + red CLI)..." -ForegroundColor Cyan
docker compose -f (Join-Path $PSScriptRoot "docker-compose.yml") up -d --build

Write-Host "[2/3] Mo Blue Team Guardian SOC (:5050)..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$RepoRoot'; `$env:SOC_ADMIN_TOKEN='nhom4-real-lab-2026'; python live_demo/ai_nids_guardian_server.py --port 5050"

Start-Sleep -Seconds 2

Write-Host "[3/3] Mo Live Zeek -> Guardian -> iptables Enforcer..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$RepoRoot'; python real_packet_lab/live_zeek_enforcer.py --guardian-url http://127.0.0.1:5050"

Write-Host ""
Write-Host "SAN SANG!" -ForegroundColor Green
Write-Host "  - Red Team CLI Console : http://127.0.0.1:9092"
Write-Host "  - Blue Team SOC        : http://127.0.0.1:5050 (Token: nhom4-real-lab-2026)"
Write-Host "  - Terminal tan cong tay: docker exec -it iot-real-red bash"
Write-Host "  - Xem luat chan kernel : docker exec iot-real-victim iptables -L INPUT -n"
Write-Host "  - Dung lab             : .\real_packet_lab\stop_real_lab.ps1"
