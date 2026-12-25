# Real-Packet Live Lab (Đủ 3 UI + Gói tin thật + Zeek 9.0.2 + `iptables` DROP)

Tích hợp đầy đủ **3 giao diện** và công cụ Linux thật (`curl`, `dig`, `nmap -sT/-sS`, `hping3`, `hydra`, `nc`), chạy được cả **1 máy (Docker + Zeek + `iptables DROP`)** lẫn **2 máy khác mạng (LAN / Radmin VPN `26.x.x.x`)**:

- `victim-iot` (`172.31.99.10`, publish `127.0.0.1:8088`): Chạy [victim_portal_server.py](victim_portal_server.py) phục vụ giao diện light-mode **SmartCam IoT (`:8088`)** dùng chung `render_iot_portal_html()` + 11 dịch vụ TCP/UDP thật (`HTTP 80`, `HTTPS 443`, `Telnet 23/2323`, `SSH 22`, `MQTT 1883`, `DNS 53`, `NTP 123`, `C&C 4444/6667/8443`).
- `zeek-sensor`: Tự dò đúng card mạng mang `172.31.99.10` (`iot_real_wire`), chạy **Zeek 9.0.2** và flush `logs/conn.log` mỗi giây (không bị lẫn traffic trình duyệt trên `127.0.0.1:8088`).
- `red-attacker` (`172.31.99.30`, publish `127.0.0.1:9092`): Giao diện [red_tool_console.py](red_tool_console.py) cho phép nhập **Target IP** (mặc định `172.31.99.10`, hỗ trợ dải LAN RFC1918 và Radmin VPN `26.0.0.0/8` khi `RED_ALLOW_RADMIN_VPN=1`; chặn IP public/loopback/hostname).
- `live_zeek_enforcer.py` (trên Windows): Đọc `logs/conn.log` theo thời gian thực -> gửi sang `Guardian SOC (:5050)` -> tự động thêm/xóa luật `iptables -I/-D INPUT -s <ip> -j DROP` thật trong `iot-real-victim`.

## Chế độ 1 — 1 máy đầy đủ (Docker + Zeek 9.0.2 + `iptables DROP`)
```powershell
.\real_packet_lab\start_real_lab.ps1
```
- **Blue Team SOC:** `http://127.0.0.1:5050` (Token: đặt qua biến môi trường `$env:SOC_ADMIN_TOKEN`; nếu chưa đặt, `start_real_lab.ps1` tự sinh token tạm cho phiên đó)
- **Victim SmartCam UI:** `http://127.0.0.1:8088`
- **Red Team CLI Console:** `http://127.0.0.1:9092` (giữ Target IP = `172.31.99.10`)
- Tự gõ lệnh tay: `docker exec -it iot-real-red bash`
- Kiểm tra luật chặn kernel: `docker exec iot-real-victim iptables -L INPUT -n`

## Chế độ 2 — 2 máy qua LAN / Radmin VPN (`26.x.x.x`)
- **Máy 1 (Blue Team + Victim):** chạy `blue_team\start_blue_team.bat` trực tiếp trên Windows (giữ nguyên IP nguồn thật của Máy 2, không qua Docker NAT).
- **Máy 2 (Red Team):** mở `http://127.0.0.1:9092` (hoặc bản gộp `red_team\blackbox_attacker.py` ở `:9091` khi container `iot-real-red` đang chạy), nhập **Target IP = IP LAN/Radmin `26.x.x.x` của Máy 1**, ưu tiên dùng **`nmap -sT`**, **`hydra`**, **`nc`**, **`curl`** *(lưu ý: qua NAT của Docker Desktop WSL2 trên Windows, `nmap -sS` và `hping3` raw SYN có thể bị drop hoặc không giữ nguyên cờ)*.

## Dừng lab
```powershell
.\real_packet_lab\stop_real_lab.ps1
```
