# HƯỚNG DẪN CHẠY DEMO 3 BÊN, KỊCH BẢN THUYẾT TRÌNH & BẢO VỆ ĐỒ ÁN CUỐI KỲ
**Học phần:** Kiểm thử xâm nhập (Penetration Testing) — Khoa Công nghệ Thông tin, Trường Đại học Bách Khoa - Đại học Đà Nẵng  
**Đề tài:** Phát hiện và phân loại hành vi mã độc Botnet trên thiết bị IoT (Mirai, Hajime, Torii) sử dụng Machine Learning  
**Nhóm thực hiện:** Nhóm 4  
- **Nguyễn Công Minh** — SĐT: `0825385889`  
- **Ngô Văn Công** — SĐT: `0775745371`  

---

## PHẦN 1: THÔNG TIN ĐĂNG KÝ TRÊN GOOGLE SHEET CỦA LỚP
Copy nội dung dưới đây để điền vào file Google Sheets đăng ký đề tài (`DANHSACHPENTEST.xlsx`):

- **Nhóm:** Nhóm 4
- **Thành viên 1:** Nguyễn Công Minh (`0825385889`)
- **Thành viên 2:** Ngô Văn Công (`0775745371`)
- **Tên đề tài đăng ký:**
  > Phát hiện và phân loại hành vi mã độc Botnet trên thiết bị IoT (Mirai, Hajime, Torii) sử dụng Machine Learning
- **Dataset sử dụng:**
  > Stratosphere IoT-23 Malware Dataset (Czech Technical University, 2020) — 5.696.295 bản ghi lưu lượng mạng Zeek Conn-Log (`https://www.stratosphereips.org/datasets-iot23`)
- **Mô hình & Công nghệ:**
  > Huấn luyện và đối sánh 5 thuật toán (Logistic Regression, Decision Tree, Random Forest, XGBoost, LightGBM) theo chuẩn chia tách Stratified 80/20 (4.557.036 dòng Train / 1.139.259 dòng Test độc lập) với quy trình chống rò rỉ dữ liệu (`StandardScaler` fit chỉ trên 9 cột số học, `OrdinalEncoder` fit chỉ trên Train). Tích hợp mô hình LightGBM Nhị phân (Accuracy 99.99%, F1-Score 99.9955%, ROC-AUC 0.999992, PR-AUC 0.999999, suy luận batch ~0.00134 ms/flow, đơn luồng C++ Booster 0.0906 ms/flow — trung bình 1.000 lần trong Notebook 02) cùng LightGBM Đa lớp 6 hành vi và phòng tuyến Hybrid-L2 vào Hệ thống Phòng vệ NIDS/IPS 3 bên (Attacker - AI NIDS Guardian - Victim IoT Device).

---

## PHẦN 2: KIẾN TRÚC DEMO GIẢ LẬP 3 BÊN (CHẠY TRÊN 1 LAPTOP HOẶC 2 LAPTOP QUA WI-FI/LAN)

Hệ thống được thiết kế theo mô hình **Simulation Testbed** linh hoạt, chuẩn hóa và an toàn trong phòng Lab. Các phân hệ được đánh số thống nhất:

| Phân hệ (Node) | File thực thi | Cổng mạng (Port) | Vai trò trong kịch bản Pentest & Phòng thủ |
| :--- | :--- | :--- | :--- |
| **Bên 1: Trạm Kẻ tấn công (Red Team Attacker Console)** | `live_demo/attacker_botnet_console.py` | Web UI: `9090` | Giao diện điều khiển chiến dịch Botnet (`http://127.0.0.1:9090`) cho phép phát động 5 kịch bản (Benign SmartHome, Mirai Port Scan, Telnet Brute-Force, Torii C&C, Hajime DDoS Flood) hoặc chạy tự động bằng lệnh `--auto-demo`. |
| **Bên 2: Trạm Phòng vệ AI NIDS/IPS (Admin SOC Guardian)** | `live_demo/ai_nids_guardian_server.py` | SOC Dashboard: `5000` | Đóng vai trò Inline Gateway & Admin SOC (`http://127.0.0.1:5000`). Nạp cả Binary (`iot_nids_bundle.joblib`) và Multiclass 6 lớp (`iot_nids_multiclass_bundle.joblib`), suy luận qua C++ Booster (Guardian AI EMA `0.56–0.63 ms`), hỗ trợ **IPS Auto-Block**, **Hybrid-L2** (giám sát C&C port `4444/6667/8443` + Sliding Window `>= 5` port/60s) và xác thực quản trị qua header `X-SOC-Token`. |
| **Bên 3: Cảm biến & Thiết bị IoT Nạn nhân (Inline Sensor / Victim)** | `blue_team/iot_network_sensor.py`<br>*(HTML: `live_demo/victim_iot_server.py`)* | Web Portal: `8088`<br>Telnet: `2323`<br>Decoy/UDP: `1230` | Giả lập Camera thông minh `DUT-SmartCam-Pro-X1` (`http://127.0.0.1:8088`, ảnh chụp `figures_slide/victim_portal.png`), đo luồng TCP/UDP thật trên socket, thực thi **Fail-Closed** (`403`/`503`) và ngắt `TCP RST` ngay khi IP bị khóa. |
| **Cầu nối Zeek Log (`conn.log` Parser)** | `live_demo/live_pcap_bridge.py` | Đọc `conn.log` | Bộ parse `conn.log` theo dòng từ Zeek (`tail -f`, `--from-start` hoặc `--dry-run`) chuyển đổi trường số/phân loại và đẩy sang endpoint `/api/inspect_flow` của Guardian Server (chỉ cho phép localhost/IP literal). |

### Bảo mật Endpoint Quản trị (`X-SOC-Token`)
- Mọi endpoint quản trị (`/api/admin/toggle_autoblock`, `/api/admin/toggle_l2`, `/api/admin/block_ip`, `/api/admin/unblock_ip`, `/api/admin/clear_logs`, `/api/admin/export_csv`) đều yêu cầu HTTP Header **`X-SOC-Token`** được đối chiếu an toàn bằng `hmac.compare_digest` (tuyệt đối **không** truyền token qua URL query parameter).
- Khi khởi chạy `ai_nids_guardian_server.py`, biến môi trường `SOC_ADMIN_TOKEN` **bắt buộc** phải được thiết lập trước (khi chạy `blue_team\start_blue_team.bat`, nhấn `Enter` sẽ tự sinh token lưu vào `%TEMP%\iot_nids_soc_token.txt`) và không bao giờ in giá trị token đầy đủ ra console hoặc nhúng vào HTML. Quản trị viên nhập token vào ô `X-SOC-Token` trên Dashboard Web (`sessionStorage`).
- Với Red Team Black-Box (`red_team/blackbox_attacker.py` trên cổng `9091`), endpoint `/api/launch` yêu cầu biến môi trường `RED_CONSOLE_TOKEN` và header `X-Red-Console-Token` (tách biệt hoàn toàn khỏi `SOC_ADMIN_TOKEN`).

---

## PHẦN 3: HƯỚNG DẪN KHỞI CHẠY NHANH TRƯỚC KHI LÊN BỤC BẢO VỆ

### Cách 1: Chạy toàn bộ Blue Team & Red Team trên 1 Laptop (Khuyên dùng khi thuyết trình nhanh, ổn định 100%)
1. Mở **PowerShell #1** (Blue Team):
   ```powershell
   cd c:\Study\HocKy6\IoT_NIDS_Pipeline
   $env:SOC_ADMIN_TOKEN = "nhom4-soc-2026"
   .\blue_team\start_blue_team.bat
   ```
2. Mở **PowerShell #2** (Red Team Black-Box — nhấn `Enter` để dùng mục tiêu mặc định `127.0.0.1`):
   ```powershell
   cd c:\Study\HocKy6\IoT_NIDS_Pipeline
   $env:RED_CONSOLE_TOKEN = "red-token-2026"
   .\red_team\start_red_team.bat
   ```
3. Trình duyệt sẽ mở 3 tab tương ứng:
   - **Tab 1 (Admin SOC — Cổng 5000):** `http://127.0.0.1:5000` (nhập `nhom4-soc-2026` vào ô `X-SOC-Token`)
   - **Tab 2 (Thiết bị IoT Nạn nhân — Cổng 8088):** `http://127.0.0.1:8088`
   - **Tab 3 (Red Team Black-Box Console — Cổng 9091):** `http://127.0.0.1:9091` (nhập `red-token-2026` vào ô `Console Token`)

### Cách 2: Chạy chế độ Canonical 3 Bên trên 2 Laptop qua Wi-Fi/LAN (Đo chuẩn số liệu `21/28 -> 28/28`)
Giả sử **Laptop 1 (Blue Team & IoT)** có địa chỉ IP Wi-Fi là `192.168.1.10` và **Laptop 2 (Red Team Attacker)** có địa chỉ IP Wi-Fi là `192.168.1.25`:

- **Trên Laptop 1 (Khởi chạy Trạm Gác AI NIDS + Cảm biến IoT Nạn nhân):**
  Mở 2 cửa sổ PowerShell tại thư mục `c:\Study\HocKy6\IoT_NIDS_Pipeline`:
  ```powershell
  # Cửa sổ 1: Thiết lập token quản trị và khởi chạy AI NIDS Guardian lắng nghe trên LAN (cần cờ --allow-lan)
  $env:SOC_ADMIN_TOKEN = "nhom4-soc-2026"
  python live_demo/ai_nids_guardian_server.py --host 0.0.0.0 --allow-lan --port 5000

  # Cửa sổ 2: Khởi chạy Cảm biến & Thiết bị IoT Nạn nhân
  python blue_team/iot_network_sensor.py --host 0.0.0.0 --http-port 8088 --telnet-port 2323 --guardian-url http://127.0.0.1:5000
  ```

- **Trên Laptop 2 (Khởi chạy Bảng điều khiển Kẻ tấn công Red Team):**
  Mở PowerShell tại thư mục `c:\Study\HocKy6\IoT_NIDS_Pipeline`:
  ```powershell
  # Khởi chạy Red Team Attacker Console trỏ thẳng vào IP của Laptop 1
  python live_demo/attacker_botnet_console.py --host 0.0.0.0 --port 9090 --guardian-url http://192.168.1.10:5000 --victim-ip 192.168.1.10 --victim-telnet-port 2323
  ```
  Sau đó mở trình duyệt trên Laptop 2 tại `http://127.0.0.1:9090` để phát động tấn công. Màn hình SOC trên Laptop 1 (`http://192.168.1.10:5000`) sẽ lập tức nhận luồng, phân loại hành vi (Binary + Multiclass 6 lớp) và kích hoạt IPS Auto-Block!

### Cách 3: Chế độ Tách 2 Module Độc Lập (`blue_team/` vs `red_team/` — Strict Black-Box 2 Máy)
Khắc phục giới hạn Gray-Box của `live_demo/` khi giảng viên yêu cầu chứng minh **tách độc lập Blue Team và Red Team trên 2 máy thật**:

1. **Trên Máy 1 (Blue Team — Defender & Protected IoT Zone):**
   - Nhấp đúp `blue_team\start_blue_team.bat` (hoặc chạy `blue_team/guardian_soc.py --host 127.0.0.1 --port 5000` + `blue_team/iot_network_sensor.py --host 0.0.0.0 --http-port 8088 --telnet-port 2323 --guardian-url http://127.0.0.1:5000`).
   - AI NIDS Guardian `:5000` được cô lập **strict loopback (`127.0.0.1:5000`)** để Red Team không thể chạm API nội bộ.
   - Inline IoT Network Sensor lắng nghe TCP/UDP thật trên các cổng `8088, 2323, 2222, 5555, 7547, 8080, 37215, 4444, 6667, 8443` và UDP `1230` (khi chạy qua Wi-Fi/LAN cần mở Windows Firewall inbound cho các cổng IoT này, tuyệt đối giữ đóng `:5000`).
   - Sensor tự đo kích thước/cờ/trạng thái ở tầng socket, chuyển nội bộ sang Guardian `:5000` và đồng bộ Blacklist mỗi `0.5s` để thực thi chặn cứng bằng HTTP `403 Forbidden` (không rò rỉ điểm AI) và TCP `RST` (`SO_LINGER`).

2. **Trên Máy 2 (Red Team — 100% Standalone Strict Black-Box):**
   - Chỉ cần copy duy nhất thư mục `red_team/` sang Máy 2 (chạy thuần Python 3 chuẩn, không phụ thuộc `joblib` hay bất kỳ file nào của Blue Team).
   - Thiết lập `$env:RED_CONSOLE_TOKEN = "red-token-2026"` rồi chạy `red_team\start_red_team.bat` (nhập IP LAN của Máy 1), hoặc chạy:
     ```powershell
     $env:RED_CONSOLE_TOKEN = "red-token-2026"
     python red_team/blackbox_attacker.py --host 127.0.0.1 --port 9091 --target-ip 192.168.1.10
     ```
   - Mở `http://127.0.0.1:9091` trên Máy 2 (nhập `red-token-2026` vào ô `Console Token`) để kiểm chứng cô lập cổng `:5000` (`Probe Internal Port :5000` -> `ISOLATED`), gửi lưu lượng Benign (`200 OK`), phát động tấn công Telnet Brute-Force / Port Scan / C&C / TCP Flood và quan sát trực tiếp phản ứng chặn HTTP `403` & TCP `RST` hoàn toàn theo góc nhìn Black-Box.

### LƯU Ý VỀ TÍNH CHẤT DEMO (SIMULATION TESTBED vs. ZEEK LIVE BRIDGE)
- Hệ thống demo được xây dựng theo mô hình **Simulation Testbed**: Module Attacker (`attacker_botnet_console.py`) mô phỏng luồng metadata chuẩn của các kịch bản Botnet Kill-Chain dưới dạng JSON và gửi qua REST API `/api/inspect_flow` của Trạm gác AI NIDS (Guardian AI EMA `0.56–0.63 ms`; độ trễ HTTP End-to-End `/api/inspect_flow` trung bình `9.72 ms`, `P95 = 26.67 ms`).
- Khi tích hợp với Zeek thực tế trên Linux/Lab, có thể dùng cầu nối **`live_demo/live_pcap_bridge.py`** (`python live_demo/live_pcap_bridge.py --log-path /path/to/conn.log --guardian-url http://127.0.0.1:5000`) để đọc real-time `conn.log` và đẩy luồng trực tiếp vào Guardian SOC. Ngoài ra có thể kiểm thử cú pháp nhanh bằng `--dry-run`.
- Khi thuyết trình, nhóm nêu rõ: Đây là kiến trúc **Simulation Testbed + Lightweight Zeek Log Bridge** phục vụ kiểm thử an toàn, có kiểm soát trong môi trường nghiên cứu; hướng phát triển thực tế tiếp theo là nhúng trực tiếp mô hình LightGBM + Hybrid-L2 lên phần cứng Gateway (OpenWrt / eBPF-XDP).

---

## PHẦN 4: KỊCH BẢN DEMO 4 BƯỚC TRÊN BỤC GIẢNG (THỜI LƯỢNG 3 - 5 PHÚT)

1. **Bước 1 — Trạng thái bình thường (Baseline Benign):**
   - Mở song song màn hình **Admin SOC (`:5000`)** bên trái và **Victim IoT Portal (`:8088`)** bên phải.
   - Bấm nút **"Gửi Telemetry hợp lệ ngay"** trên trang thiết bị IoT (`:8088`).
   - Chỉ cho giảng viên thấy trên bảng SOC (`:5000`): Dòng log hiển thị màu xanh lá `Benign (Sạch)` với giao thức `TCP / SF`, trạng thái `ALLOW` (`0/4` False Positive), và chỉ số CPU của thiết bị IoT duy trì ở mức ổn định.

2. **Bước 2 — Đối sánh ML trực tiếp vs. ML + IP-Blacklist vs. Hybrid-L2 khi phát động chuỗi tấn công Botnet:**
   - Đảm bảo nút trên thanh công cụ Admin SOC (`:5000`) đang bật **IPS Auto-Block** và thử nghiệm 2 chế độ (tổng 28 luồng độc hại + 4 luồng Benign = 32 luồng/vòng, kiểm chứng 3 vòng reset sạch Blacklist trong `demo_results_summary.json`):
     * **Chế độ ML-Only (Tắt Hybrid-L2):** Chuyển sang **Red Team Attacker Console (`:9090`)**, chạy các kịch bản tấn công. Ở mức **ML trực tiếp (`pred==1`)**, mô hình LightGBM bắt **`21/28 (75.0%)`** (`Benign 0/4 = 0.0%`, `Mirai Scan 4/8 = 50.0%`, `Telnet Brute-Force 6/6 = 100.0%`, `Torii C&C 1/4 = 25.0%` ở cổng `6667`, `Hajime DDoS 10/10 = 100.0%`). Khi kết hợp cổng khóa IP ở mức **Hệ thống (`ML + IP-Blacklist`, không L2)**, tổng chặn đạt **`27/28 (96.4%)`** (`21` ML + `6` luồng bị chặn thêm qua IP-Blacklist gồm `4` Mirai + `2` Torii sau luồng đầu tiên; Torii đạt `3/4 = 75.0%`, `ML-Only để lọt` 1 luồng Torii C&C cổng `4444`).
     * **Bật chế độ Hybrid-L2:** Kích hoạt **Hybrid-L2** trên Admin SOC (`:5000`), reset sạch và chạy lại kịch bản. Tầng L2 bổ sung luật phát hiện cổng C&C (`4444/6667/8443`) và Sliding Window quét đa cổng (`>= 5` cổng/60s), nâng tỷ lệ chặn lên **`28/28 (100.0%)`** (`21` ML + `1` L2-only trên luồng Torii cổng `4444` đầu tiên + `6` IP-Blacklist; `Torii 4/4 = 100.0%`) trong khi giữ **`0/4 (0.0% FP)`** trên lưu lượng Benign!
   - *Lưu ý minh bạch khi thuyết trình:* Việc mức hệ thống không L2 tăng từ `24/28 -> 27/28` khi KHÔNG retrain hoàn toàn do sửa kịch bản Torii giả lập sang hành vi thực tế (`SF`, `ShADadFf`, phiên dài thay cho `S0`/1-gói mâu thuẫn), không phải mô hình ML tự mạnh lên; năng lực khoa học thật trên Torii vẫn đo qua OOD (`11/30` Deployed Overlap, `0/30` Strict OOD).
   - Đồng thời chỉ ra cột phân loại chi tiết **LightGBM-Multiclass** hiển thị chính xác từng lớp hành vi (`PortScan`, `Attack/BruteForce`, `DDoS`, `Torii (C&C)`).

3. **Bước 3 — Kiểm chứng Chặn chủ động Fail-Closed trên Thiết bị Victim (`:8088`):**
   - Khi IPS Auto-Block tắt (chế độ IDS Passive Alert), Victim Portal (`:8088`) nhận đủ lưu lượng tấn công và hiển thị cảnh báo quá tải CPU.
   - Khi IPS Auto-Block bật, Victim thực thi cơ chế **Fail-Closed** (từ chối truy cập HTTP 403/503 với IP trong Blacklist), bảo vệ thiết bị IoT an toàn.

4. **Bước 4 — Trích xuất Báo cáo Kiểm toán SOC (Export Audit CSV):**
   - Trên màn hình **Admin SOC (`:5000`)**, bấm nút **`Xuất CSV Báo cáo`** (xác thực qua `X-SOC-Token`) để tải xuống file nhật ký sự cố phục vụ điều tra số (Digital Forensics).

---

## PHẦN 5: CÂU HỎI PHẢN BIỆN THƯỜNG GẶP & CÂU TRẢ LỜI MẪU CHO NHÓM 4

### Câu hỏi 1: Tại sao nhóm lại chia lại dữ liệu theo tỷ lệ 80/20 thay vì dùng nguyên file train/test cũ?
- **Trả lời:** Trong quá trình khảo sát dữ liệu (EDA), nhóm phát hiện cách chia cũ theo từng file kịch bản rời rạc khiến tập Train ban đầu bị lệch hoàn toàn phân phối (hoặc thiếu nhãn `Benign`), dẫn tới mô hình học vẹt. Do đó, nhóm đã hợp nhất toàn bộ `5.696.295` bản ghi (có script tái lập `scripts/build_combined_dataset.py`) và thực hiện chia tách phân tầng (**Stratified Train-Test Split 80/20** với `random_state=42`):
  - **Tập Train (80%):** `4.557.036` bản ghi (`4.158.670` Malicious — `91.26%`, `398.366` Benign — `8.74%`).
  - **Tập Test độc lập (20%):** `1.139.259` bản ghi (`1.039.667` Malicious — `91.26%`, `99.592` Benign — `8.74%`).
  - Quy trình **chống rò rỉ dữ liệu (Anti-Leakage)**: `StandardScaler` chỉ `fit` trên 9 cột số học của Train (`scaler.mean_.shape == (9,)`), `OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)` chỉ `fit` trên 3 cột phân loại của Train. Loại bỏ hoàn toàn định danh tĩnh (`ts`, `uid`, `id.orig_h`, `id.resp_h`, `service`, `local_orig`, `local_resp`, `missed_bytes`).

### Câu hỏi 2: Tại sao nhóm chọn LightGBM để đóng gói vào hệ thống NIDS thời gian thực mà không chọn Random Forest hay Decision Tree?
- **Trả lời:** Khi thực nghiệm trên `4,557,036` dòng huấn luyện và kiểm thử trên `1,139,259` dòng độc lập (`benchmark_results.csv` & `roc_auc_results.csv`):
  - **LightGBM** đạt Accuracy `99.99%`, Precision `99.99%`, Recall `100.00%` (`99.9987%`), F1-Score `99.9955%`, **ROC-AUC = `0.999992`** và **PR-AUC = `0.999999`** (cao nhất trong 5 mô hình). Trên ma trận nhầm lẫn chuẩn: `TN=99,511`, `FP=81` (`FPR=0.08%`), `FN=13`, `TP=1,039,654`.
  - **Decision Tree (`max_depth=12`)** cũng đạt Accuracy `99.99%` (`F1 = 99.9959%`, ROC-AUC `0.999772`), nhưng cây đơn lẻ dễ suy giảm khi dữ liệu biến thiên và mất `55.93 giây` huấn luyện.
  - **LightGBM** là tập hợp 100 cây Boosting (`max_depth=6`, `lr=0.1`) có thời gian huấn luyện **nhanh nhất (`20.30 giây`)** — nhanh hơn Decision Tree (`55.93s`), Random Forest (`70.61s`), XGBoost (`27.58s`), và Logistic Regression (`77.98s`).
  - Tốc độ suy luận đo trên `1,139,259` dòng Test chỉ mất `1.525 giây` (batch ~`0.00134 ms/flow`), và khi gọi đơn luồng qua **C++ Booster API (`num_threads=1`)** đạt `0.0906 ms/flow` (trung bình 1.000 lần — nguồn: `notebooks/02_IoT23_Model_Evaluation_and_Testing.ipynb`; trên live Guardian AI EMA `0.56–0.63 ms/luồng`; HTTP E2E `/api/inspect_flow` mean `9.72 ms`, `P95 = 26.67 ms`).

### Câu hỏi 3: Đặc trưng nào trong bộ dữ liệu IoT-23 đóng vai trò quan trọng nhất để phát hiện Botnet?
- **Trả lời:** Nhóm kiểm chứng bằng 3 phương pháp độc lập:
  1. **LightGBM Split Count (`iot_nids_bundle.joblib`):** `id.resp_p` (`1,522` splits), `id.orig_p` (`281`), `conn_state` (`217`), `duration` (`207`), `orig_ip_bytes` (`203`), `history` (`180`), `proto` (`87`).
  2. **Native TreeSHAP (`shap_feature_importance.csv` — 10,000 mẫu phân tầng):** `id.resp_p` (`1.8130`), `proto` (`1.7338`), `orig_ip_bytes` (`0.4972`), `history` (`0.4791`), `id.orig_p` (`0.0481`), `orig_bytes` (`0.0412`).
  3. **True Retrain Ablation & Stratified 50k Permutation Importance:** Permutation khẳng định `id.resp_p` (`0.1320`) và `proto` (`0.0190`) đứng đầu; khi loại bỏ cả hai cổng mạng và huấn luyện lại từ đầu, mô hình vẫn đạt `F1 = 99.5554%` (giảm chỉ `-0.4400%`) nhờ tương quan hành vi gói tin. Ngoài ra, thực nghiệm trên toàn bộ Test Set (`fig18`) cho thấy **90.87%** lưu lượng `Benign` cũng có `conn_state = S0` (UDP 53/123), chứng minh mô hình không học vẹt `S0` mà phối hợp đa đặc trưng.

### Câu hỏi 4: Nếu gặp mã độc mới (Zero-Day / OOD) như Torii thì mô hình xử lý thế nào?
- **Trả lời:** Khi thực nghiệm **Clean 4-Scenario LOSO OOD** (`ood_evaluation_results.csv`) với Fixed 50,000 Benign Hold-out Pool: mô hình khái quát tốt họ tương đồng (`LOSO_Muhstik` F1 = `91.19%`, PR-AUC = `0.9480`), nhưng gặp hạn chế ở ngưỡng 0.5 với họ khác biệt cấu trúc (`LOSO_Hakai` F1 = `0.00%`, `LOSO_Mirai-Var` F1 = `0.95%`, `LOSO_Torii` F1 = `0.00%`, PR-AUC = `0.0191` dù ROC-AUC `0.9783`; trên `Torii_Raw` đạt `11/30` với Deployed Overlap và `0/30` với Strict OOD). Chính vì phát hiện thực nghiệm trung thực này, nhóm thiết kế kiến trúc **Hybrid 2 tầng (ML + L2 Heuristic)** trong Guardian Server: trên 28 luồng tấn công demo (`demo_results_summary.json`), **ML trực tiếp (`pred==1`)** bắt `21/28 (75.0%)` (Mirai `4/8`, Telnet `6/6`, Torii `1/4` cổng `6667`, Hajime `10/10`), **ML + IP-Blacklist (không L2)** chặn `27/28 (96.4%)` (`+6` IP-Blacklist), và **Hybrid-L2** chặn **`28/28 (100.0%)`** (thêm `1` L2-only trên luồng Torii cổng `4444` đầu tiên, `Torii 4/4`) với `0/4 (0.0% FP)` trên Benign. Đồng thời nhóm công bố rõ cải thiện mức hệ thống `24/28 -> 27/28` không retrain là do sửa profile Torii giả lập sang `SF`/`ShADadFf` phiên dài cho sát thực tế, không phải mô hình ML tự mạnh lên.
