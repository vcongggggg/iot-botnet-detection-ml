# HƯỚNG DẪN FLOW DEMO & KỊCH BẢN THUYẾT TRÌNH TRƯỚC GIẢNG VIÊN

Tài liệu này giúp bạn tự tin vận hành và giải thích trôi chảy toàn bộ **4 chế độ demo** của hệ thống **AI IoT-NIDS (Nhóm 4)** trên nhánh `feat/roadmap-9-10-eval`.

> **Chuẩn bị trước khi lên bảo vệ (mất 1 phút):**
> - Trên máy Windows có cài Docker Desktop đang chạy PBL6 hoặc dịch vụ khác chiếm cổng **`5000`**, **luôn dùng cổng `5050` cho Guardian SOC**.
> - Mở sẵn **3 tab trình duyệt** (Blue SOC, Victim SmartCam, Red Team) xếp cạnh nhau để giảng viên thấy hiệu ứng thời gian thực ngay trên 1 màn hình.
> - **Lưu ý mặc định an toàn:** `real_packet_lab/start_real_lab.ps1` và `docker-compose.yml` mặc định **`RED_ALLOW_RADMIN_VPN=0`** (chặn dải `26.0.0.0/8`). Chỉ đặt `$env:RED_ALLOW_RADMIN_VPN = "1"` khi chạy Chế độ 4 (Radmin VPN).
> - **Token xác thực của lab (không ghi cứng trong tài liệu):**
>   - Blue Team SOC (`X-SOC-Token`): lấy từ biến môi trường `$env:SOC_ADMIN_TOKEN` (hoặc đặt giá trị ngẫu nhiên cục bộ trước khi chạy script; ký hiệu `<SOC_ADMIN_TOKEN>` bên dưới).
>   - Red Team Black-Box `:9091` (`X-Red-Console-Token`): lấy từ biến môi trường `$env:RED_CONSOLE_TOKEN` (ký hiệu `<RED_CONSOLE_TOKEN>` bên dưới).

---

## 1. Bảng Chọn Nhanh Chế Độ Demo

| Chế độ | Khi nào nên chọn | Giao diện sử dụng | Điểm mạnh khi trình bày |
| :--- | :--- | :--- | :--- |
| **Chế độ 1 — Real-Packet Docker Lab (Khuyên dùng chính)** | Demo 1 máy có Docker Desktop bật | `:5050` + `:8088` + `:9092` (hoặc gộp `:9091`) | Bắn gói tin thật (`nmap`, `hydra`, `hping3`, `nc`), Zeek `9.0.2` bắt sống, chặn thật bằng `iptables DROP` trong kernel Linux. |
| **Chế độ 2 — 1 máy Native Black-Box (Không Docker)** | Máy yếu / Docker trục trặc | `:5050` + `:8088` + `:9091` | Bật nhanh bằng Python thuần, thấy ngay `200 OK -> 403 Forbidden` và cô lập TCP RST. |
| **Chế độ 3 — JSON Simulator (`:9090`)** | Cần đối chiếu con số Chương 3 trong 20 giây | `:5050` + `:9090` | Tái tạo khoảng **ML đơn khoảng `23/28` -> +IP-Blacklist `27/28` -> Hybrid-L2 `28/28` (`0/4` báo giả)** *(lệch ±1 luồng ở ML đơn do nhiễu ngẫu nhiên của bộ sinh `:9090`)*. |
| **Chế độ 4 — 2 máy qua LAN / Radmin VPN (`26.x.x.x`)** | Demo tách biệt 2 laptop thật khác mạng | Máy 1: `:5050/:8088`; Máy 2: `:9091` hoặc `:9092` | Tách biệt hoàn toàn IP nguồn (`26.x.x.x`), chứng minh cổng `:5000`/`:5050` không lộ ra ngoài. |

---

## 2. Kịch Bản Chính — Chế Độ 1: Docker Real-Packet + Zeek `9.0.2` + `iptables DROP`

### Bước 0 — Khởi động 1 lệnh
```powershell
.\real_packet_lab\start_real_lab.ps1
```
Mở 3 tab:
- Tab 1 (Blue Team SOC): `http://127.0.0.1:5050` *(nhập `<SOC_ADMIN_TOKEN>` từ `$env:SOC_ADMIN_TOKEN` khi bấm nút admin)*
- Tab 2 (SmartCam Victim): `http://127.0.0.1:8088`
- Tab 3 (Red Team CLI): `http://127.0.0.1:9092` *(giữ nguyên Target IP = `172.31.99.10`)*

*(Mẹo: mở thêm 1 cửa sổ PowerShell nhỏ chạy lệnh xem tường lửa kernel để chiếu khi giảng viên hỏi: `docker exec iot-real-victim iptables -L INPUT -n`.)*

### Bước 1 — Chứng minh thiết bị sạch hoạt động bình thường (Baseline)
- **Thao tác:** Trên Tab 2 (`:8088`), bấm `Sync NTP`, `Publish MQTT`, `Toggle Door Lock`. Sau đó qua Tab 3 (`:9092`), bấm **`Run Benign HTTP (curl)`** rồi **`Run Benign DNS (dig)`**.
- **Kết quả kỳ vọng:** `curl` trả `HTTP/1.0 200 OK` (`~16 ms`), `dig` trả `172.30.99.10` (`~41 ms`). Bên Tab 1 (`:5050`), **IP Blacklist = 0**.
- **Lời nói gợi ý:** *"Trước khi tấn công, thiết bị SmartCam hoạt động bình thường. Lưu lượng người dùng hợp lệ qua `curl` và `dig` đều được Zeek ghi nhận là Benign và không bị chặn nhầm."*

### Bước 2 — Bắn tấn công thật bằng công cụ Linux chuẩn
- **Thao tác:** Trên Tab 3 (`:9092`), bấm **`Run Port Scan (nmap -sT)`** *(có thể chạy thêm `nmap -sS`, `hydra`, `nc`, `hping3` nếu còn thời gian)*.
- **Kết quả kỳ vọng:** Lần quét đầu tiên hiện 10/10 cổng `open`. Sau khoảng **1–3 giây**, Tab 1 (`:5050`) nổi lên **`172.31.99.30`** trong bảng **IP Blacklist** với nhãn **`LightGBM-Multiclass: PortScan`** và độ trễ lõi AI `< 0.5 ms/luồng`.
- **Lời nói gợi ý:** *"Ở đây tụi em không gửi JSON giả lập mà chạy trực tiếp `nmap`, `hydra`, `hping3`, `netcat` thật. Zeek 9.0.2 tự dò card nội bộ mang `172.31.99.10` (`eth0` hoặc `eth1` tùy Docker gán), gửi đặc trưng luồng về mô hình LightGBM, và tự động đẩy lệnh chặn xuống kernel Linux."*

### Bước 3 — Chứng minh chặn thật ở tầng kernel Linux
- **Thao tác:** Quay lại Tab 3 (`:9092`), bấm lại **`Run Benign HTTP (curl)`** và **`Run Port Scan (nmap -sT)`**. Đồng thời chạy `docker exec iot-real-victim iptables -L INPUT -n`.
- **Kết quả kỳ vọng:**
  - `curl` bị **timeout (`exit=28`)** do gói tin bị drop im lặng.
  - `nmap -sT` chuyển toàn bộ **10/10 cổng sang `filtered`**.
  - Bảng `iptables` hiện dòng: `DROP 0 -- 172.31.99.30 0.0.0.0/0`.
- **Lời nói gợi ý:** *"Mặc dù em chỉ gửi lại `curl` hợp lệ, vì IP nguồn `172.31.99.30` đã vào Blacklist nên kernel nạn nhân lập tức `DROP` ở tầng mạng — toàn bộ 10 cổng đều chuyển thành `filtered`."*

### Bước 4 — Gỡ khóa (Admin Unblock) & xác nhận hồi phục
- **Thao tác:** Trên Tab 1 (`:5050`), bấm nút **`Unblock`** cạnh `172.31.99.30` (nhập `<SOC_ADMIN_TOKEN>`). Chờ 2 giây rồi qua Tab 3 (`:9092`) bấm lại **`Run Benign HTTP (curl)`**.
- **Kết quả kỳ vọng:** Dòng `DROP` biến mất khỏi `iptables`, `curl` lập tức quay về **`HTTP/1.0 200 OK` (~9–49 ms; thực đo mới nhất sau vá `8.8 ms`)**.
- **Lời nói gợi ý:** *"Quản trị viên xác thực bằng `X-SOC-Token` có thể gỡ khóa ngay trên giao diện SOC; hệ thống tự đồng bộ xóa luật `iptables` và có cửa sổ ân hạn 4 giây để log cũ không vô tình khóa lại IP vừa mở."*
- **Lưu ý giới hạn kỹ thuật:** Trong 4 giây sau `Unblock`, `live_zeek_enforcer.py` bỏ qua toàn bộ luồng của IP đó (kể cả lưu lượng tấn công mới nếu kẻ tấn công đánh ngay trong 4 giây). Hết 4 giây, cơ chế chặn tự động kích hoạt lại bình thường. Đây là cửa sổ chống race buffer phục vụ lab, không dùng cho môi trường production.

### Bước 5 — Dừng lab gọn gàng
```powershell
.\real_packet_lab\stop_real_lab.ps1
```

---

## 3. Chế Độ 2 — 1 Máy Native Black-Box (`:5050` + `:8088` + `:9091`)

Dùng khi không bật Docker hoặc muốn demo giao diện **Red Team hợp nhất `:9091`**:

```powershell
# Cửa sổ 1 (Blue Team SOC + Inline Sensor) — tự đặt chuỗi bí mật cục bộ
$env:SOC_ADMIN_TOKEN = "<SOC_ADMIN_TOKEN>"
python live_demo/ai_nids_guardian_server.py --port 5050

# Cửa sổ 2 (SmartCam :8088 + Telnet :2323)
python blue_team/iot_network_sensor.py --guardian-url http://127.0.0.1:5050

# Cửa sổ 3 (Red Team Black-Box Hợp Nhất :9091) — tự đặt chuỗi bí mật cục bộ
$env:RED_CONSOLE_TOKEN = "<RED_CONSOLE_TOKEN>"
$env:RED_ALLOW_RADMIN_VPN = "1"
python red_team/blackbox_attacker.py --port 9091 --target-ip 127.0.0.1
```

**Thứ tự bấm trên `:9091` (nhập `CONSOLE TOKEN` = giá trị `$env:RED_CONSOLE_TOKEN`):**
1. `Run Benign Probe` -> `ALLOWED` (`HTTP 200 OK`).
2. `Run Port Scan` (Mirai) hoặc `Run Okiru Scan` -> chặn IP (`127.0.0.1`).
3. `Run Benign Probe` lại -> **`BLOCKED (HTTP 403)`**.
4. Mở lại ở Tab `:8088` hoặc chạy `Unblock` trên `:5050` -> khôi phục `200 OK`.
5. Nếu chạy kèm Docker `iot-real-red`, nhập Target IP = `172.31.99.10` rồi bấm dải nút **`Real CLI Tools`** ngay trong `:9091` (`curl HTTP`, `nmap -sT`, `nmap -sS`, `hping3`, `hydra Telnet`, `nc C&C`).

---

## 4. Chế Độ 3 — Đối Sánh Nhanh Số Liệu Báo Cáo (`:9090`)

```powershell
# Chạy kèm Guardian :5050 ở trên
python red_team/red_team_attacker_server.py --port 9090 --guardian-url http://127.0.0.1:5050
```
**Thứ tự bấm để giảng viên thấy đúng `23/28 -> 27/28 -> 28/28`:**
1. Trên SOC `:5050`, tắt `Hybrid L2` (`OFF`) và bấm `Clear`.
2. Trên `:9090`, chạy trọn bộ 6 kịch bản (gồm `Benign`, `Mirai`, `OKIRU`, `Telnet BF`, `C&C mô phỏng`, `SYN Flood mô phỏng`) -> nói rõ: *"ML đơn bắt khoảng 23/28 (82,1%), nhờ IP-Blacklist nâng lên 27/28 (96,4%), 0/4 báo giả."*
3. Bật **`Hybrid L2: ON`** trên `:5050`, bấm `Clear` rồi chạy lại -> chỉ còn 1 luồng C&C đáng ngờ được luật L2 bù nốt -> **`28/28` (100%), `0/4` báo giả**.
4. **Nói rõ giới hạn học thuật (rất ăn điểm):** *"Bộ kịch bản `:9090` gửi JSON đặc trưng để đối sánh nhanh ML đơn vs Hybrid-L2; vì luật L2 và kịch bản do cùng nhóm thiết lập nên 28/28 không dùng để khẳng định hiệu quả ngoài thực tế — bằng chứng ngoài thực tế phải xem ở Chế độ 1 (gói tin thật)."*

---

## 5. Chế Độ 4 — 2 Máy Khác Mạng Qua LAN / Radmin VPN (`26.x.x.x`)

- **Máy 1 (Blue Team + Victim):**
  1. Cài Radmin VPN, ghi lại IP ảo (ví dụ `26.10.20.1`).
  2. Chạy Guardian (`:5050`) + Sensor (`:8088`, `:2323`) trực tiếp trên Windows (không qua Docker NAT để giữ đúng IP nguồn thật của Máy 2).
  3. Mở Windows Firewall chỉ cho các cổng nạn nhân (`8088, 2323, 8080, 2222, 5555, 7547, 37215, 52869, 4444, 6667, 8443`). **Giữ đóng cổng `:5000` / `:5050`**.
- **Máy 2 (Red Team):**
  1. Mở `:9091` hoặc `:9092` (đã đặt `RED_ALLOW_RADMIN_VPN=1`).
  2. Nhập **Target IP = `26.10.20.1`**.
  3. Bấm **`Probe Port :5000`** / `:5050` -> chứng minh cổng quản trị bị cô lập.
  4. Ưu tiên dùng **`nmap -sT`**, **`hydra`**, **`nc`**, **`curl`** (lưu ý: `nmap -sS` / `hping3` raw SYN đi qua NAT Docker Desktop WSL2 trên Windows có thể bị rơi gói).

---

## 6. Xử Lý Sự Cố Nhanh Trong Lúc Demo (Troubleshooting)

| Triệu chứng | Nguyên nhân | Cách xử lý 10 giây |
| :--- | :--- | :--- |
| Lỗi `port 5000 already allocated` / Guardian không lên | Container dự án khác (PBL6) đang giữ `:5000` | Chạy Guardian với `--port 5050` (và truyền `--guardian-url http://127.0.0.1:5050`). |
| Bấm nút trên `:5050` hoặc `:9091` báo `403` | Chưa nhập token hoặc lệch biến môi trường | Nhập đúng giá trị từ `$env:SOC_ADMIN_TOKEN` (SOC `:5050`) và `$env:RED_CONSOLE_TOKEN` (`:9091`). |
| `nmap -sT` trên `:9092` báo `filtered` ngay từ đầu | Quên gỡ khóa IP `172.31.99.30` từ lần test trước | Bấm `Unblock` trên `:5050` hoặc chạy `docker exec iot-real-victim iptables -F INPUT`. |
| Vừa gỡ khóa xong lại bị khóa lại ngay | Lưu lượng `conn.log` cũ đang chờ xử lý | Bản hiện tại đã có **grace 4s**; nếu bấm quá sát khi vừa bắn `hping3`, chờ 3s rồi bấm `Unblock` lại. |
| Red `:9092` trả lỗi `400` khi nhập IP | Nhập IP public (`8.8.8.8`), `127.0.0.1` hoặc hostname | Đúng thiết kế an toàn! Chỉ dùng `172.31.99.10`, dải LAN RFC1918, hoặc `26.x.x.x`. |

---

## 7. Bộ 6 Câu Hỏi Phản Biện Thường Gặp & Gợi Ý Trả Lời Ngắn Gọn

1. **"Vì sao mô hình `:9090` đạt `28/28` mà gói tin thật lại phải kiểm thử riêng qua Docker/Zeek?"**
   - *Trả lời:* `:9090` gửi thẳng đặc trưng JSON nên chỉ dùng để tách bạch đóng góp từng lớp (`ML đơn 23/28`, `+IP-Blacklist 27/28`, `+Hybrid-L2 28/28`). Khi bắn gói tin thật bằng `nmap`/`hydra`/`hping3`/`nc` qua Zeek `9.0.2`, nhóm đo được hiệu quả và độ trễ thật của cả đường ống bắt gói -> trích xuất đặc trưng -> suy luận -> `iptables DROP`.
2. **"Trong kết quả `28/28`, thực chất luật Hybrid-L2 đóng góp bao nhiêu?"**
   - *Trả lời:* Nói chính xác theo số đo thực nghiệm: mô hình ML đơn bắt `23/28`, **IP-Blacklist bù 4 luồng** lên `27/28`, và **luật L2 chỉ bù 1 luồng** để đạt `28/28`. Nhóm công bố tách bạch, không nói quá công của L2.
3. **"Có thực sự cần chặn ở tầng kernel `iptables` không, sao không chỉ trả HTTP `403`?"**
   - *Trả lời:* HTTP `403` chỉ bảo vệ duy nhất dịch vụ web `:8088` ở tầng ứng dụng. Khi botnet quét SSH, Telnet, MQTT hay bắn SYN flood, `iptables DROP` chặn toàn bộ mọi cổng TCP/UDP ngay ở kernel nạn nhân (như thấy rõ cả 10/10 cổng chuyển thành `filtered`).
4. **"Làm sao tránh việc kẻ tấn công nhập IP public để lợi dụng console Red Team đi tấn công bên ngoài?"**
   - *Trả lời:* Cả `:9091` lẫn `:9092` đều kiểm tra `validate_target_ip()`, khóa cứng chỉ cho phép dải mạng lab nội bộ (`172.31.99.x`, RFC1918 LAN, và `26.0.0.0/8` khi bật cờ `RED_ALLOW_RADMIN_VPN=1`), chặn hoàn toàn IP public và dùng `subprocess.run(..., shell=False)` chống command injection.
5. **"Trên máy Docker, làm sao trình duyệt Windows mở `:8088` mà Zeek không báo động giả?"**
   - *Trả lời:* `victim-iot` gắn 2 mạng tách biệt: `iot_ui_bridge` (cho trình duyệt Windows xem UI `:8088`) và `iot_real_wire` (`172.31.99.0/24`, nơi `red-attacker` bắn sang `victim-iot`). Container `zeek-sensor` tự dò bằng `/usr/sbin/ifconfig` và **chỉ nghe duy nhất card mạng mang `172.31.99.10` (`eth0` hoặc `eth1` tùy Docker gán)**.
6. **"Nếu chỉ dùng bộ dữ liệu IoT-23, liệu mô hình có bền vững khi chuyển sang môi trường thực tế khác capture?"**
   - *Trả lời:* Nhóm đã tự kiểm chứng và báo cáo trung thực trong báo cáo chính: khi chia **capture-disjoint** (khác hẳn chia ngẫu nhiên 80/20 có 83,89% dòng trùng đặc trưng), Macro F1 đa lớp tụt từ `98,59%` xuống `62,31%`, và mô hình nhị phân gặp suy giảm rõ rệt khi gặp hành vi mới. Vì vậy hệ thống cần thu thập/huấn luyện bổ sung từ lưu lượng thật trước khi triển khai sản xuất.
