$ErrorActionPreference = "Continue"
Write-Host "[*] Tat Docker Compose Real-Packet Lab..." -ForegroundColor Cyan
docker compose -f (Join-Path $PSScriptRoot "docker-compose.yml") down
Write-Host "[+] Da tat container & mang ao iot_real_wire. (Hay dong 2 cua so PowerShell Guardian / Enforcer neu con mo.)" -ForegroundColor Green
