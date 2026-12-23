# Red Team Module (Máy 2 — giao diện Black-Box độc lập)

Thư mục `red_team/` hoạt động độc lập bằng Python 3 chuẩn, không import model hoặc module Blue Team. Trong buổi demo, chạy giao diện này trên **Máy 2** và chạy Blue Team trên **Máy 1**. Máy 2 gửi probe mạng thật tới IP LAN của Máy 1; không dùng `localhost` làm IP đích và không đọc SOC telemetry.

> **Phân tách giao diện và port:** Blue Team chạy SOC `:5000` (loopback nội bộ Máy 1) và Victim `:8088/:2323` (LAN). Red Team Black-Box chạy riêng trên Máy 2 tại `:9091`. Console mô phỏng tích hợp `live_demo/attacker_botnet_console.py` dùng `:9090` và gọi Guardian API, nên không phải giao diện Black-Box độc lập cho demo hai máy.

## Khởi chạy nhanh trên Windows (Máy 2)
```bat
red_team\start_red_team.bat
```
Script yêu cầu IP LAN của Máy 1, rồi tự hỏi hoặc sinh `RED_CONSOLE_TOKEN`. Token được lưu tại `%TEMP%\iot_nids_red_token.txt`; dán token vào ô Console Token trên giao diện `:9091`.

Trên Máy 2, chạy bằng terminal (giao diện chỉ bind loopback trên chính Máy 2):
```powershell
$env:RED_CONSOLE_TOKEN = "<token-rieng>"
python red_team/blackbox_attacker.py --host 127.0.0.1 --port 9091 --target-ip <IP_LAN_MAY_1>
```
Mở `http://127.0.0.1:9091` trên trình duyệt của Máy 2. Chỉ cần cho phép kết nối LAN từ Máy 2 tới các port Victim trên Máy 1 (`8088`, `2323`, và port dịch vụ probe tương ứng); port `5000` của SOC vẫn giữ loopback.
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
