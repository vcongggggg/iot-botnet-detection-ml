# Red Team Module (Máy 2 — 100% Standalone Strict Black-Box Attacker)

Thư mục `red_team/` hoạt động hoàn toàn độc lập bằng Python 3 chuẩn (không cần `joblib`, `lightgbm`, `scikit-learn` hay bất kỳ file nào của Blue Team). Để triển khai sang **Máy 2** (Laptop tấn công trong phòng Lab), bạn chỉ cần copy duy nhất thư mục `red_team/`.

> **Hai console Red Team (ponytail round-2 #7):** console **canonical** cho demo 3 bên là `live_demo/attacker_botnet_console.py` (cổng **9090**) — các số đã công bố **21/28 (ML-direct), 27/28 (hệ thống), 28/28 (Hybrid)** đều đo bằng console này. Console Black-Box này (`red_team/blackbox_attacker.py`) chạy ở cổng **9091** để không đụng cổng với console canonical.

## Khởi chạy nhanh trên Windows (Máy 2)
```bat
red_team\start_red_team.bat
```
*(Script sẽ tự hỏi hoặc sinh `RED_CONSOLE_TOKEN` và lưu vào `%TEMP%\iot_nids_red_token.txt` để bạn dán vào ô **Console Token** trên giao diện `:9091`; tránh lỗi HTTP `403`.)*
Hoặc chạy bằng terminal (Web Console tại `http://127.0.0.1:9091`):
```bash
python red_team/blackbox_attacker.py --host 127.0.0.1 --port 9091 --target-ip <IP_MAY_1>
```
Chạy toàn bộ chiến dịch tự động qua CLI:
```bash
python red_team/blackbox_attacker.py --target-ip <IP_MAY_1> --auto-campaign
```

## Chạy 2 máy khác mạng qua Radmin VPN (26.x.x.x)
Mặc định `blackbox_attacker.py` chỉ cho phép loopback/IP private RFC1918. Để cho phép dải Radmin VPN `26.0.0.0/8` (opt-in, vẫn chặn Public IP), bật `RED_ALLOW_RADMIN_VPN=1` trên Máy 2 trước khi chạy:
```powershell
$env:RED_CONSOLE_TOKEN = "red-token-2026"
$env:RED_ALLOW_RADMIN_VPN = "1"
.\red_team\start_red_team.bat
```
Hoặc chạy CLI tự động qua Radmin VPN:
```powershell
$env:RED_ALLOW_RADMIN_VPN = "1"
python red_team/blackbox_attacker.py --target-ip <IP_RADMIN_MAY_1> --auto-campaign
```

## Lệnh Black-Box thô bằng công cụ ngoài (Kali Linux / Windows)
Blue Team Sensor lắng nghe TCP/UDP thật nên cũng tương thích trực tiếp với các công cụ chuẩn:
- Kiểm tra truy cập hợp lệ HTTP: `curl -i http://<IP_MAY_1>:8088/` (trả `200 OK`, sau khi bị IPS khóa trả `403 Forbidden`)
- Quét cổng IoT: `nmap -sT -Pn -p 2323,2222,5555,7547,8080,37215,52869,8088 <IP_MAY_1>`
- Chứng minh cô lập cổng quản trị SOC: `nc -zv <IP_MAY_1> 5000` (kết nối bị từ chối vì Guardian chỉ mở loopback trên Máy 1)
