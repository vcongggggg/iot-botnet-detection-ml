# Real-Packet Live Lab (Gói tin thật + Zeek 9.0.2 + `iptables` DROP)

Mô hình tách biệt hoàn toàn với `live_demo/` cũ để Red Team bắn **gói tin thật** bằng công cụ Linux chuẩn (`curl`, `dig`, `nmap`, `hping3`, `hydra`, `nc`) qua mạng Docker cô lập `172.31.99.0/24` (`internal: true`):

- `victim-iot` (`172.31.99.10`): Dịch vụ IoT đa giao thức (HTTP `80/8088`, HTTPS `443`, Telnet `23/2323`, SSH `22`, MQTT `1883`, DNS `53`, NTP `123`, C&C `4444/6667/8443`).
- `zeek-sensor`: Gắn cùng network namespace với `victim-iot`, đọc gói tin thật trên `eth0` và flush `logs/conn.log` mỗi giây.
- `red-attacker` (`172.31.99.30`): Mở giao diện `http://127.0.0.1:9092` gọi trực tiếp `nmap`, `hping3`, `hydra`, `nc`, `curl`, `dig` (`shell=False`, khóa cứng đích `172.31.99.10`).
- `live_zeek_enforcer.py` (trên Windows): Đọc `logs/conn.log` theo thời gian thực -> gửi sang `Guardian SOC (:5050)` -> tự động thêm/xóa luật `iptables -I/-D INPUT -s <ip> -j DROP` thật trong `iot-real-victim`.

## Chạy nhanh
```powershell
.\real_packet_lab\start_real_lab.ps1
```
- Red Team CLI Console: `http://127.0.0.1:9092`
- Blue Team SOC Dashboard: `http://127.0.0.1:5050` (Token: `nhom4-real-lab-2026`; dùng `:5050` để không đụng cổng `5000` của Docker khác)
- Hoặc tự gõ lệnh tay: `docker exec -it iot-real-red bash`
- Kiểm tra luật chặn kernel: `docker exec iot-real-victim iptables -L INPUT -n`

## Dừng lab
```powershell
.\real_packet_lab\stop_real_lab.ps1
```
