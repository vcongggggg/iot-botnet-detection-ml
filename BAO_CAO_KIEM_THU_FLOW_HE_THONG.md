# BÁO CÁO KIỂM THỬ XUYÊN SUỐT FLOW HỆ THỐNG (RED TEAM & BLUE TEAM)

- **Nhánh Git kiểm thử:** `feat/roadmap-9-10-eval`
- **Ngày thực hiện:** `25/12/2026`
- **Chế độ kiểm thử:** Chạy thật 100% (**Docker + Zeek 9.0.2 + kernel `iptables DROP`** cho Phần A; **Native Python trên Windows** cho Phần B) — **không dùng fallback giả lập**.
- **Bộ test tự động sau khi sửa lỗi:** `pytest -q` -> **`55 passed in 42.28s`**; `python test_quick_audit.py` -> **PASS**.

---

## 1. Tổng Quan Kiến Trúc & Quy Trình Đã Kiểm Thử

![Sơ đồ quy trình kiểm thử thực tế và kết quả đo đạc](real_packet_lab/test_report_assets/06_e2e_flow_summary.png)

Hệ thống được kiểm thử toàn diện qua **2 giai đoạn độc lập**:

1. **Phần A — Real-Packet Docker Lab (3 container thật):**
   - `iot-real-victim` (`172.31.99.10`, mở cổng `127.0.0.1:8088`): giao diện SmartCam light-mode + 11 dịch vụ TCP/UDP thật (`22, 23, 53, 80, 123, 443, 1883, 2323, 4444, 6667, 8088, 8443`).
   - `iot-real-zeek` (Zeek `9.0.2`, dùng chung network namespace với `victim-iot`): tự dò động card mạng mang IP `172.31.99.10` qua `/usr/sbin/ifconfig` (**`eth1`** ở lần chụp Hình 2, **`eth0`** ở lần chạy tái kiểm chứng `part_a_docker_results_post_fix.json`), flush `conn.log` mỗi 1 giây.
   - `iot-real-red` (`172.31.99.30`, mở cổng `127.0.0.1:9092`): chạy công cụ Linux thật (`curl`, `dig`, `nmap -sT`, `nmap -sS`, `hping3`, `hydra`, `nc`) với `shell=False`.
   - `live_zeek_enforcer.py` + `ai_nids_guardian_server.py --port 5050` trên Windows: đẩy luồng Zeek thật vào mô hình LightGBM và đồng bộ luật `iptables -I/-D INPUT -s <ip> -j DROP` thật trong kernel Linux của nạn nhân.
   - `red_team/blackbox_attacker.py --port 9091 --target-ip 172.31.99.10`: giao diện hợp nhất tự ủy quyền công cụ CLI thật qua `docker exec -i iot-real-red` khi nhắm dải `172.31.99.x`.
2. **Phần B — Native Windows Stack (không Docker):**
   - Blue Team SOC (`:5050`) + Inline Sensor & SmartCam (`:8088`, `:2323`) + Red Team Black-Box (`:9091`) + Red Team JSON Simulator (`:9090`).

> **Ghi chú về cổng `5000` trên máy kiểm thử:** Một container Docker khác đang chạy sẵn (dự án khác) chiếm cổng `127.0.0.1:5000`. Khi bật Docker Desktop trên máy này, Guardian SOC luôn chạy ở cổng **`5050`** (đã cấu hình mặc định trong `real_packet_lab/start_real_lab.ps1` và `live_zeek_enforcer.py`).

---

## 2. Hình Ảnh Minh Họa Thực Tế (Đã Kiểm Tra Bằng Mắt & Gắn Ghi Chú)

### 2.1. Thiết bị IoT Nạn Nhân — SmartCam `:8088` (Docker)
![Giao diện SmartCam Victim 8088](real_packet_lab/test_report_assets/01_smartcam_victim_8088.png)

- Trạng thái thực tế đổi từ `LOCKED` -> `UNLOCKED`, bộ đếm gói sạch tăng đúng `3` sau 3 thao tác `sync_ntp`, `send_mqtt`, `toggle_lock`.
- Traffic người dùng mở giao diện `127.0.0.1:8088` đi qua cầu `iot_ui_bridge` nên không lẫn vào card nội bộ (`eth0`/`eth1` mang `172.31.99.10`) của Zeek và **không gây báo giả**.

### 2.2. Trạm Gác Blue Team AI NIDS SOC — `:5050` (Sau khi Zeek bắt tấn công thật)
![Giao diện Blue Team SOC 5050](real_packet_lab/test_report_assets/02_blue_soc_5050_blocked.png)

- Zeek `9.0.2` bắt sống trên card nội bộ mang `172.31.99.10` (`eth1` ở lần chụp ảnh này; tự dò sang `eth0` ở lần chạy tái kiểm chứng `part_a_docker_results_post_fix.json`), gửi **54 luồng thật** (42 sạch, 12 độc hại, 50 bị chặn qua Blacklist, độ trễ suy luận lõi AI trung bình `0,41 ms/luồng`).
- IP kẻ tấn công `172.31.99.30` bị tự động đưa vào **IP Blacklist** với nhãn `LightGBM-Multiclass: PortScan` và đồng bộ `iptables DROP` xuống kernel nạn nhân.

### 2.3. Red Team Real-Packet CLI Console — `:9092` (Sau khi bị khóa)
![Giao diện Red Team CLI 9092](real_packet_lab/test_report_assets/03_red_cli_console_9092.png)

- Toàn bộ 7 công cụ Linux chuẩn chạy trực tiếp qua nút bấm với `shell=False` và khóa phạm vi IP (`172.31.99.10`, RFC1918 LAN, Radmin VPN `26.0.0.0/8`; chặn IP public như `8.8.8.8`).
- Khung terminal hiển thị kết quả thật của `nmap -sT` sau khi bị AI khóa: **10/10 cổng (`22..8443`) đều trả về `filtered`** do kernel `iot-real-victim` đã `DROP` gói tin từ `172.31.99.30`.

### 2.4. Red Team Black-Box Hợp Nhất — `:9091` (Socket + Real CLI Tools)
![Giao diện Red Team Black-Box 9091](real_packet_lab/test_report_assets/04_red_blackbox_9091.png)

- Tích hợp cả **6 kịch bản TCP/HTTP thuần** (gồm `Okiru Router & Telnet Scan`, `C&C mô phỏng`, `SYN Flood mô phỏng`) lẫn dải nút **Real CLI Tools** (`curl`, `nmap -sT/-sS`, `hping3`, `hydra`, `nc`).
- Nhật ký **Probe History** cho thấy `cli_curl` trả `BLOCKED (TIMEOUT)` (`exit=28`) và `cli_nmap_connect` chạy xuyên suốt qua `docker:iot-real-red` (`exit=0`).

### 2.5. Red Team JSON Simulator — `:9090` (Đối sánh ML-Only vs IP-Blacklist vs Hybrid-L2)
![Giao diện Red Team JSON 9090](real_packet_lab/test_report_assets/05_red_json_9090.png)

- Đã đồng bộ nhãn chuẩn học thuật (`C&C mô phỏng`, `SYN Flood mô phỏng`, `OKIRU Router & Telnet Scan`).
- Chuyên dùng để tái tạo số liệu đối sánh trong Chương 3 báo cáo (`23/28 -> 27/28 -> 28/28`, Benign `0/4` báo giả), **không thay thế** cho kiểm thử gói tin thật bằng Docker/Zeek ở Hình 3.

---

## 3. Kết Quả Chi Tiết Từng Hạng Mục

### 3.1. Phần A — Real-Packet Docker + Zeek `9.0.2` + `iptables DROP`

| Bước kiểm thử | Lệnh / Công cụ thật | Kết quả thực đo | Trạng thái |
| :--- | :--- | :--- | :---: |
| Khởi động Zeek `9.0.2` | Auto-detect qua `/usr/sbin/ifconfig` | Hình 2: `eth1`; lần tái kiểm chứng `part_a_docker_results_post_fix.json`: `eth0` (cả hai đều đúng card `172.31.99.10`) | PASS |
| SmartCam `:8088` | `GET /`, `sync_ntp`, `send_mqtt`, `toggle_lock`, `bad_action` | `200 OK`, `LOCKED -> UNLOCKED`, `+3 telemetry`, `bad_action -> 400` | PASS |
| Traffic mở web từ Windows | Truy cập `127.0.0.1:8088` | `flows=0`, `blocked=[]` (0 báo giả) | PASS |
| Mặc định `RED_ALLOW_RADMIN_VPN=0` | `docker compose` + `:9092` -> `26.10.20.30` | `got='0'` trong container; chặn `26.10.20.30` -> HTTP `400` | PASS |
| Baseline `curl` sạch | `curl -sS -i --max-time 3 http://172.31.99.10:8088/...` | Lần chụp: `16.1 ms`; lần tái kiểm chứng: `25.7 ms`, `HTTP/1.0 200 OK`, `exit=0` | PASS |
| Baseline `dig` sạch | `dig @172.31.99.10 -p 53 iot.local +short` | Lần chụp: `41.3 ms`; lần tái kiểm chứng: `51.5 ms`, `exit=0`, `0` block | PASS |
| Quét `nmap -sT` | 10 cổng (`22..8443`) | `exit=0`, `83.1 ms` (post-fix: `76.5 ms`), 10/10 cổng `open` trước khi khóa | PASS |
| Quét `nmap -sS` | 10 cổng (`22..8443`) | `exit=0`, `475.6 ms` (post-fix: `424.7 ms`), 10/10 cổng `open` | PASS |
| C&C `nc` | `4444`, `6667`, `8443` | `exit=0`, `16.4 ms` (post-fix: `7.1 ms`) (`OK`, `:lab.irc NOTICE * :ready`) | PASS |
| Brute-force `hydra` | `telnet://172.31.99.10:2323`, 6 mật khẩu | `exit=0`, `1270.5 ms` (post-fix: `1272.3 ms`) | PASS |
| Flood `hping3` | `hping3 -S -p 80 -c 40 -i u20000` | `exit=0`, `967.0 ms` (post-fix: `956.5 ms`, phản hồi `flags=SA`) | PASS |
| AI phát hiện & khóa IP | `live_zeek_enforcer.py` -> Guardian `:5050` | Hình 2: `54 luồng` (`42 sạch / 12 độc`); post-fix: khóa ngay tại `12 luồng / 3 độc` (`172.31.99.30`) | PASS |
| Chặn thật trong kernel | `iptables -L INPUT -n` | `DROP 0 -- 172.31.99.30 0.0.0.0/0` | PASS |
| Kiểm tra `curl` khi bị khóa | `:9092 benign_http` | `exit=28` (`Connection timed out`, `3015.8 ms`; post-fix: `3008.9 ms`) | PASS |
| Kiểm tra `:9091` khi bị khóa | `cli_curl` + `cli_nmap_connect` qua `docker:iot-real-red` | `cli_curl -> BLOCKED (TIMEOUT, exit=28)`; `nmap -> 10/10 filtered` | PASS |
| Chặn IP public sai phạm | `:9092 nmap_connect` -> `8.8.8.8` | HTTP `400` (từ chối đúng chuẩn an toàn) | PASS |
| **Gỡ khóa (Admin Unblock)** | `POST /api/admin/unblock_ip` (đã fix grace 4s) | **Xác minh lại toàn bộ Phần A sau bản vá (`23/23 PASS`, `part_a_docker_results_post_fix.json`):** xóa sạch rule `DROP`, `:9092 curl` hồi phục `200 OK (8.8 ms)`, `:9091 cli_curl` -> `ALLOWED (200 OK)`. | PASS |

### 3.2. Phần B — Native Windows (`:5050`, `:8088/:2323`, `:9091`, `:9090`)

Tổng hợp lần chạy `audit_part_b_native.py`: **`31/32 PASS`**.

- **Bảo mật quản trị SOC (`:5050`):** 6/6 endpoint admin không kèm token (`toggle_autoblock`, `toggle_l2`, `block_ip`, `unblock_ip`, `clear_logs`, `export_csv`) đều trả `403`. Khi có `X-SOC-Token`, toàn bộ thao tác bật/tắt, khóa/mở khóa, xuất CSV trả `200`.
- **Thiết bị nạn nhân (`:8088`):** `GET /` `200`, 3 thao tác sạch đổi trạng thái thật (`ĐÃ KHÓA -> ĐANG MỞ`), action sai trả `400`, khi IP bị khóa trả `HTTP 403`.
- **Red Team Black-Box (`:9091`):**
  - Không có `X-Red-Console-Token` -> `403`.
  - `verify_isolation` -> `SAME-HOST (LOOPBACK)` đúng thực tế khi chạy 1 máy.
  - `benign_user` -> `ALLOWED` (trước) / `BLOCKED (HTTP 403)` (sau khi Mirai kích hoạt khóa).
  - `cli_curl` -> `ALLOWED` (trước) / `BLOCKED (HTTP 403)` (sau khi khóa).
  - `okiru_scan` (5 cổng gồm `52869`), `mirai_bruteforce`, `torii_cnc` (L2 ON), `hajime_flood` -> đều hoạt động và kích hoạt chặn đúng.
- **Red Team JSON (`:9090`):**
  - `L2-ON`: `ML = 23/28`, **`Hybrid-L2 = 28/28`**, **`Benign = 0/4 FP`** (PASS).
  - `L2-OFF`: `BLK = 27/28`, **`Benign = 0/4 FP`**, `ML = 24/28` (lệch `+1` so với mức assertion cứng `23/28` do nhiễu ngẫu nhiên 1 luồng trong bộ sinh JSON `:9090` — đây là lý do duy nhất mục `31/32` báo 1 `FAIL`).
  - `okiru_scan`: 6 luồng, khóa đúng `192.168.1.109` (PASS).

### 3.3. Trích Đoạn Log Công Cụ Thật Tiêu Biểu

```text
[zeek] listening strictly on eth1 (172.31.99.10 wire)
listening on eth1

$ curl -sS -i --max-time 3 http://172.31.99.10:8088/api/status
[exit=0]
HTTP/1.0 200 OK
{"device_name": "DUT-SmartCam-Pro-X1", "firmware": "v2.4.1-lab", "camera_mode": "1080p IR-Auto", "temperature": 26.8, "humidity": 61, "door_lock": "UNLOCKED", "telemetry_sent": 9}

$ nmap -sT -Pn -n --max-retries 1 -p 22,23,80,443,1883,2323,4444,6667,8088,8443 172.31.99.10
[docker:iot-real-red | exit=0] (SAU KHI BỊ KHÓA)
PORT     STATE    SERVICE
22/tcp   filtered ssh
23/tcp   filtered telnet
80/tcp   filtered http
443/tcp  filtered https
1883/tcp filtered mqtt
2323/tcp filtered 3d-nfsd
4444/tcp filtered krb524
6667/tcp filtered irc
8088/tcp filtered radan-http
8443/tcp filtered https-alt
Nmap done: 1 IP address (1 host up) scanned in 3.14 seconds

Chain INPUT (policy ACCEPT)
target     prot opt source               destination
DROP       0    --  172.31.99.30         0.0.0.0/0
```

### 3.4. Kiểm Thử Bổ Sung: Auto-Campaign 7 Bước & `live_demo` Local (`auto_campaign_7steps_and_live_demo.json`)

**A. Black-Box Auto-Campaign trọn 7 bước một lượt** (`python red_team/blackbox_attacker.py --target-ip 127.0.0.1 --auto-campaign`, `exit=0`, **`35` probes**, SOC ghi nhận **`31` luồng**: `8` sạch / `23` độc, khóa `127.0.0.1`):

| # | Kịch bản | Số probe | Kết quả đếm được |
| :-: | :--- | :-: | :--- |
| 1 | `verify_isolation` | 1 | `1 SAME-HOST (LOOPBACK)` (`3.18 ms`) |
| 2 | `benign_user` | 2 | `2/2 ALLOWED` (`131.48 ms`, `195.53 ms`) |
| 3 | `mirai_port_scan` | 7 | `2 OPEN` (`2323`, `8088`), `5 BLOCKED (TCP RST)` (`2222, 5555, 7547, 8080, 37215`) |
| 4 | `mirai_bruteforce` | 6 | `6/6 BLOCKED (TCP RST)` |
| 5 | `torii_cnc` | 4 | `3 BLOCKED (TCP RST)` (`4444, 6667, 4444`), `1 CLOSED (clean close)` (`8443`) |
| 6 | `hajime_flood` | 10 | `10/10 BLOCKED (TCP RST)` |
| 7 | `okiru_scan` | 5 | `4 BLOCKED (TCP RST)` (`2323, 37215, 52869, 8080`), `1 OPEN` (`8088`) |

**B. Kiểm chứng `live_demo/attacker_botnet_console.py` local:**
- Từ chối IP public (`--victim-ip 8.8.8.8 --auto-demo`): `exit=1`, **`ValueError: Disallowed target IP address: 8.8.8.8`** (PASS — đã vá bằng `validate_victim_host()` dùng `ssrf_guard._check_ip_allowed`).
- Chạy trọn `--auto-demo --include-okiru` (chế độ L2-OFF, `exit=0`, **`6/6` kịch bản**, **`38` luồng JSON**):
  - `benign_traffic` (4 luồng): `4 ALLOW`
  - `mirai_port_scan` (8 luồng): `8 BLOCK`
  - `mirai_bruteforce` (6 luồng): `6 BLOCK`
  - `torii_cnc` (4 luồng): `1 ALLOW`, `3 BLOCK`
  - `hajime_ddos` (10 luồng): `10 BLOCK`
  - `okiru_scan` (6 luồng): `6 BLOCK`
  - Thống kê SOC sau lượt chạy: **`44` luồng** (`10` sạch / `34` độc, gồm `38` luồng JSON + các kết nối socket TCP thực tới `:2323`), khóa đủ `6` IP (`192.168.1.105..109`, `127.0.0.1`).

---

## 4. Năm Lỗi Thực Tế Đã Phát Hiện & Sửa Triệt Để

| # | Tệp đã sửa | Nguyên nhân gốc | Cách sửa tối giản | Kết quả xác minh |
| :-: | :--- | :--- | :--- | :--- |
| 1 | `real_packet_lab/victim_portal_server.py` | Thiếu `device_name`, `firmware`, `camera_mode` trong dict trạng thái -> `KeyError` / `RemoteDisconnected` khi mở `:8088/`. | Bổ sung đúng 3 trường mà `render_iot_portal_html()` cần (`DUT-SmartCam-Pro-X1`, `v2.4.1-lab`, `1080p IR-Auto`). | `GET :8088/` trả `200 OK`, chụp sạch Hình 1. |
| 2 | `real_packet_lab/docker-compose.yml` | Container `zeek/zeek:latest` không có lệnh `ip`, rơi về mặc định `eth0` trong khi Docker có thể gán `172.31.99.10` cho `eth1` (không cố định thứ tự NIC). | Đổi auto-detect sang `/usr/sbin/ifconfig` + `awk`. | Zeek bắt đúng card `172.31.99.10` (`eth1` ở Hình 2, `eth0` ở lần post-fix), 0 báo giả từ traffic Windows. |
| 3 | `red_team/blackbox_attacker.py` | `cli_curl` chạy `curl.exe` trên Windows (không tới được mạng nội bộ `172.31.99.x`), nhắm vào `/api/status` (vốn được miễn chặn) và không parse mã `HTTP 403`. | Định tuyến `172.31.99.x` qua `docker exec -i iot-real-red`, đổi đường dẫn sang `/`, parse mã trạng thái `403/503/2xx/timeout`. | `:9091 cli_curl` trả đúng `ALLOWED`, `BLOCKED (HTTP 403)` (Native), và `BLOCKED (TIMEOUT)` (Docker). |
| 4 | `real_packet_lab/red_tool_console.py` | Không lưu/tải lại kết quả lệnh gần nhất khi mở trang và `benign_http` trỏ vào `/api/status` (miễn chặn). | Thêm `LAST_RESULT` + `GET /api/last` tự hiển thị khi mở trang; đổi `benign_http` sang đường dẫn được bảo vệ `/`. | Mở `:9092` thấy ngay output `nmap -sT` mới nhất; kiểm tra chặn `403`/`timeout` chuẩn xác. |
| 5 | `real_packet_lab/live_zeek_enforcer.py` | Khi Admin bấm Unblock, các dòng cũ còn tồn đọng trong buffer `conn.log` ngay lập tức khóa lại IP vừa mở (race condition). | Thêm cửa sổ ân hạn 4 giây sau unblock (`_unblock_grace_until`, `is_in_unblock_grace()`) và rút chu kỳ sync `iptables` từ `0.8s` -> `0.25s`. *(Giới hạn: trong 4s sau unblock, cả luồng cũ lẫn tấn công mới từ IP đó tạm thời được bỏ qua; hết 4s sẽ chặn lại bình thường — chỉ dùng cho lab demo.)* | Gỡ sạch rule `iptables DROP`, `curl` hồi phục `200 OK (8.8 ms)` trong `part_a_docker_results_post_fix.json` (`23/23 PASS`). |

---

## 5. Kết Quả Bộ Test Tự Động Sau Khi Sửa

```text
pytest -q
-> 55 passed in 42.28s

python test_quick_audit.py
-> PASS
```

Toàn bộ regression test mới đã được bổ sung trong `tests/test_real_packet_lab.py` (bao phủ phân tích HTTP `403`, định tuyến `172.31.99.x` qua Docker, `is_in_unblock_grace()`, mặc định `RED_ALLOW_RADMIN_VPN=${RED_ALLOW_RADMIN_VPN:-0}`, và `validate_victim_host()` trong `live_demo/attacker_botnet_console.py`).

---

## 6. Đối Chiếu & Đồng Bộ Số Liệu Với DOCX / PPTX / PDF Hiện Hành

Đã kiểm tra và đồng bộ trực tiếp `Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx`, `Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx`, cùng 2 bản PDF tương ứng (`Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.pdf`, `Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pdf`).

- **Các mục đã khớp & đồng bộ hoàn tất:**
  1. **Giảng viên hướng dẫn:** cập nhật chuẩn thành **`TS. Nguyễn Năng Hùng Vân`** (trang bìa, lời cảm ơn DOCX; Slide 1 & speaker notes PPTX; 2 tệp PDF và script sinh báo cáo/slide).
  2. **Số lượng kiểm thử tự động:** cập nhật từ `44/44` / `52/52` lên **`55/55 PyTest`** (`29 + 7 + 8 + 8 + 3 = 55`) trên DOCX (`T4R8`, `T28R24`, `T28R37`), PPTX (`Slide 10`, `Slide 14`), `AUDIT_CHECKLIST.md`, `TONG_QUAN_PROJECT_VA_PIPELINE_IOT_NIDS.md` và các script build.
  3. **Cổng SOC dự phòng & Gia cố bảo mật:** DOCX `P249` ghi rõ `:5000` mặc định (dùng `:5050` khi `:5000` bị dịch vụ khác chiếm dụng như `real_packet_lab/`); `P269` cập nhật `RED_ALLOW_RADMIN_VPN=0` mặc định, `validate_victim_host()` trên `:9090` và bỏ token cứng trong script/hướng dẫn demo.
  4. **Chi tiết hậu vá lỗi `real_packet_lab/` & E2E (`0f3ecc5`, `1c729c2`, `fcf17bb`):** DOCX `P287` và `T28R14` cập nhật auto-detect động `eth0`/`eth1` bằng `/usr/sbin/ifconfig`, đồng bộ `iptables` mỗi `0,25 s` + grace `4 s` sau Unblock, kiểm chứng hậu vá `23/23 PASS | 0 FAIL` (`curl` hồi phục `200 OK` trong `8,8 ms`), `--auto-campaign` 7 bước (`35` probe) và `55/55 PyTest`.
  5. **Bộ slide rút gọn:** `Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx`/`.pdf` gồm **10 slide chính + 4 slide phụ lục = 14 trang**, khớp `KICH_BAN_THUYET_TRINH_IOT_NIDS.md`.
- **Chỉ số nền tảng giữ nguyên đồng nhất:**
  1. `Accuracy 99,9912%`, `F1 99,9954%`, `FPR 0,14%` (đã lọc) / `64,97%` (thô), trùng 12 cột `83,89%`, Capture-Disjoint Macro F1 `62,31%` (vs `98,59%` chia ngẫu nhiên).
  2. Đối sánh `:9090`: `ML 23/28` (dao động ngẫu nhiên `±1` luồng giữa các lượt sinh JSON), `ML+IP-Blacklist 27/28`, `Hybrid-L2 28/28`, Benign `0/4` báo giả.
  3. Độ trễ lõi C++: `0,18 ms/luồng` (`0,1819 ms` trung bình, `P95 = 0,1874 ms`).
