# Blue Team Module (Máy 1 — Defender & Protected IoT Zone)

Thư mục `blue_team/` triển khai kiến trúc tách biệt hoàn toàn trên **Máy 1** với nguyên tắc cô lập vùng quản trị AI NIDS khỏi máy tấn công Red Team:

1. **`guardian_soc.py`** — Chạy **AI NIDS / Admin SOC Dashboard** ở `127.0.0.1:5000` (loopback-only). Máy Red Team trong mạng LAN không thể truy cập `/api/inspect_flow`, `/api/stats` hay `/api/admin/*`.
2. **`iot_network_sensor.py`** — Cảm biến mạng thực TCP/UDP + Thiết bị IoT giả lập `DUT-SmartCam-Pro-X1` lắng nghe trên `0.0.0.0`:
   - HTTP Portal: `8088` (trả `200 OK` hoặc `403 Forbidden` / `503 Service Unavailable`, không rò rỉ điểm số AI ra ngoài).
   - Telnet IoT Service: `2323`.
   - Các cổng cảm biến IoT & C&C: `2222, 5555, 7547, 8080, 37215, 52869, 4444, 6667, 8443` và UDP `1230`.
   - Tự đo đặc trưng luồng mạng từ kết nối socket thật và chuyển nội bộ qua `http://127.0.0.1:5000/api/inspect_flow`; đồng bộ Blacklist mỗi `0.5s` để ngắt kết nối bằng TCP `RST` hoặc HTTP `403`.

## Khởi chạy nhanh trên Windows (Máy 1)
```bat
blue_team\start_blue_team.bat
```
Hoặc chạy thủ công bằng PowerShell (bắt buộc thiết lập `SOC_ADMIN_TOKEN`):
```powershell
$env:SOC_ADMIN_TOKEN = "nhom4-soc-2026"
python blue_team/guardian_soc.py --host 127.0.0.1 --port 5000
python blue_team/iot_network_sensor.py --host 0.0.0.0 --http-port 8088 --telnet-port 2323 --guardian-url http://127.0.0.1:5000
```

## Mở Windows Firewall trên Máy 1 (khi demo 2 Laptop qua Wi-Fi/LAN)
Chạy PowerShell với quyền Administrator để cho phép Red Team kết nối các cổng IoT (vẫn giữ `:5000` đóng trên LAN):
```powershell
New-NetFirewallRule -DisplayName "IoT-NIDS Blue Team IoT Ports" -Direction Inbound -Protocol TCP -LocalPort 8088,2323,2222,5555,7547,8080,37215,52869,4444,6667,8443 -Action Allow
New-NetFirewallRule -DisplayName "IoT-NIDS Blue Team UDP Sensor" -Direction Inbound -Protocol UDP -LocalPort 1230 -Action Allow
```

## Tùy chọn cầu nối Zeek thật trên Linux/WSL2
Khi triển khai cùng Zeek (`conn.log`), có thể đẩy luồng trực tiếp vào Guardian nội bộ qua `live_demo/live_pcap_bridge.py`:
```bash
python live_demo/live_pcap_bridge.py --log-path /path/to/conn.log --guardian-url http://127.0.0.1:5000
```
