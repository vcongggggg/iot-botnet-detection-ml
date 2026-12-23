# HƯỚNG DẪN CHẠY DEMO 3 BÊN, KỊCH BẢN THUYẾT TRÌNH & BẢO VỆ ĐỒ ÁN CUỐI KỲ
**Học phần:** Kiểm thử xâm nhập (Penetration Testing) — Khoa Công nghệ Thông tin, Trường Đại học Bách Khoa - Đại học Đà Nẵng  
**Đề tài:** Phát hiện và phân loại hành vi mã độc Botnet trên thiết bị IoT (Mirai, Hajime, Okiru, Torii) sử dụng Machine Learning  
**Nhóm thực hiện:** Nhóm 4  
- **Nguyễn Công Minh** — SĐT: `0825385889`  
- **Ngô Văn Công** — SĐT: `0775745371`  
**Nhánh mã nguồn:** `main` (Toàn bộ 23/23 kịch bản Stratosphere IoT-23 — đã merge PR #1 và PR #2)

---

## PHẦN 1: THÔNG TIN ĐĂNG KÝ & TÓM TẮT KỸ THUẬT ĐỀ TÀI

- **Nhóm:** Nhóm 4
- **Thành viên 1:** Nguyễn Công Minh (`0825385889`)
- **Thành viên 2:** Ngô Văn Công (`0775745371`)
- **Tên đề tài:**
  > Phát hiện và phân loại hành vi mã độc Botnet trên thiết bị IoT (Mirai, Hajime, Okiru, Torii) sử dụng Machine Learning
- **Dataset sử dụng (Toàn bộ 23/23 kịch bản):**
  > Stratosphere IoT-23 Malware Dataset (Czech Technical University, 2020) — **Toàn bộ 23/23 kịch bản** (`20` Malware + `3` Honeypot sạch), trích xuất streaming có kiểm soát trần `250.000` dòng/kịch bản lớn (`3.452.765` dòng thô), áp dụng **Data Hygiene** loại `274.073` dòng nhiễu xung đột nhãn (TCP Port `23` `S0` Benign tại `Capture-35-1` và `Capture-43-1`), thu được **`3.178.692` luồng sạch** (`https://www.stratosphereips.org/datasets-iot23`).
- **Mô hình & Công nghệ:**
  > Huấn luyện và đối sánh 5 thuật toán (Logistic Regression, Decision Tree, Random Forest, XGBoost, LightGBM Regularized) theo chuẩn chia tách **Stratified 80/20** (`2.542.956` dòng Train sạch / `635.736` dòng Test sạch; giữ phân phối lệch tự nhiên `20.5:1` kết hợp Threshold Tuning cho Binary) với quy trình chống rò rỉ dữ liệu (`StandardScaler` fit chỉ trên 9 cột số học, `OrdinalEncoder` fit chỉ trên Train). Tích hợp **LightGBM Binary** (Accuracy `99.99%` [`99.9912%`], F1-Score `99.9954%`, ROC-AUC `0.999998`, PR-AUC `1.000000`, FPR `0.14%`, đơn luồng C++ Booster `0.1819 ms/flow` — `p95 = 0.1874 ms`) cùng **LightGBM Multiclass 7 hành vi** (Macro F1 `98.59%`, Acc `99.98%`, gồm `PortScan`, `Okiru`, `DDoS`, `C&C`, `BruteForce`, `Torii`) và phòng tuyến **Hybrid-L2** vào Hệ thống Phòng vệ NIDS/IPS 3 bên (Attacker - AI NIDS Guardian - Victim IoT Device).

---

## PHẦN 2: KIẾN TRÚC DEMO GIẢ LẬP 3 BÊN (CHẠY TRÊN 1 LAPTOP HOẶC 2 LAPTOP QUA WI-FI/LAN)

Hệ thống được thiết kế theo mô hình **Simulation Testbed** linh hoạt, chuẩn hóa và an toàn trong phòng Lab. Các phân hệ được đánh số thống nhất:

| Phân hệ (Node) | File thực thi | Cổng mạng (Port) | Vai trò trong kịch bản Pentest & Phòng thủ |
| :--- | :--- | :--- | :--- |
| **Bên 1: Trạm Kẻ tấn công (Red Team Attacker Console)** | `live_demo/attacker_botnet_console.py`<br>*(Black-Box: `red_team/blackbox_attacker.py`)* | Web UI: `9090`<br>*(Black-Box: `9091`)* | Giao diện điều khiển chiến dịch Botnet (`http://127.0.0.1:9090`) cho phép phát động 5 kịch bản (Benign SmartHome, Mirai Port Scan, Telnet Brute-Force, Torii C&C, Hajime DDoS Flood) hoặc chạy tự động `--auto-demo`. Console `:9090` là bản canonical đo số liệu `23/28 -> 27/28 -> 28/28`. |
| **Bên 2: Trạm Phòng vệ AI NIDS/IPS (Admin SOC Guardian)** | `live_demo/ai_nids_guardian_server.py`<br>*(Loopback: `blue_team/guardian_soc.py`)* | SOC Dashboard: `5000` | Đóng vai trò Inline Gateway & Admin SOC (`http://127.0.0.1:5000`). Nạp cả Binary (`iot_nids_bundle.joblib`) và Multiclass **7 lớp** (`iot_nids_multiclass_bundle.joblib`), suy luận qua C++ Booster (Guardian AI EMA **`0.23–0.26 ms`**), hỗ trợ **IPS Auto-Block**, **Hybrid-L2** (giám sát C&C port `4444/6667/8443` + Sliding Window `>= 5` port/60s) và xác thực quản trị qua header `X-SOC-Token`. |
| **Bên 3: Cảm biến & Thiết bị IoT Nạn nhân (Inline Sensor / Victim)** | `blue_team/iot_network_sensor.py`<br>*(HTML: `live_demo/victim_iot_server.py`)* | Web Portal: `8088`<br>Telnet: `2323`<br>Decoy/UDP: `1230` | Giả lập Camera thông minh `DUT-SmartCam-Pro-X1` (`http://127.0.0.1:8088`, ảnh chụp `figures_slide/victim_portal.png`), đo luồng TCP/UDP thật trên socket, thực thi **Fail-Closed** (`403`/`503`) và ngắt `TCP RST` ngay khi IP bị khóa. |
| **Cầu nối Zeek Log (`conn.log` Parser)** | `live_demo/live_pcap_bridge.py` | Đọc `conn.log` | Bộ parse `conn.log` theo dòng từ Zeek (`tail -f`, `--from-start` hoặc `--dry-run`) chuyển đổi trường số/phân loại và đẩy sang `/api/inspect_flow` của Guardian Server (chỉ cho phép localhost/IP literal). |

### Bảo mật Endpoint Quản trị (`X-SOC-Token`)
- Mọi endpoint quản trị (`/api/admin/toggle_autoblock`, `/api/admin/toggle_l2`, `/api/admin/block_ip`, `/api/admin/unblock_ip`, `/api/admin/clear_logs`, `/api/admin/export_csv`) đều yêu cầu HTTP Header **`X-SOC-Token`** được đối chiếu an toàn bằng `hmac.compare_digest` (tuyệt đối **không** truyền token qua URL query parameter).
- Khi khởi chạy `ai_nids_guardian_server.py`, biến môi trường `SOC_ADMIN_TOKEN` **bắt buộc** phải được thiết lập trước (`blue_team\start_blue_team.bat` tự sinh token nếu nhấn `Enter`) và không bao giờ nhúng token vào HTML.
- Với Red Team Black-Box (`red_team/blackbox_attacker.py` trên cổng `9091`), endpoint `/api/launch` yêu cầu biến môi trường `RED_CONSOLE_TOKEN` và header `X-Red-Console-Token`.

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
3. Trình duyệt mở 3 tab:
   - **Tab 1 (Admin SOC — Cổng 5000):** `http://127.0.0.1:5000` (nhập `nhom4-soc-2026` vào ô `X-SOC-Token`)
   - **Tab 2 (Thiết bị IoT Nạn nhân — Cổng 8088):** `http://127.0.0.1:8088`
   - **Tab 3 (Red Team Black-Box Console — Cổng 9091):** `http://127.0.0.1:9091` (nhập `red-token-2026` vào ô `Console Token`)

### Cách 2: Chạy chế độ Canonical 3 Bên trên 2 Laptop qua Wi-Fi/LAN (Đo chuẩn số liệu `23/28 -> 28/28`)
Giả sử **Laptop 1 (Blue Team & IoT)** có IP Wi-Fi `192.168.1.10` và **Laptop 2 (Red Team Attacker)** có IP Wi-Fi `192.168.1.25`:
- **Trên Laptop 1:**
  ```powershell
  $env:SOC_ADMIN_TOKEN = "nhom4-soc-2026"
  python live_demo/ai_nids_guardian_server.py --host 0.0.0.0 --allow-lan --port 5000
  python blue_team/iot_network_sensor.py --host 0.0.0.0 --http-port 8088 --telnet-port 2323 --guardian-url http://127.0.0.1:5000
  ```
- **Trên Laptop 2:**
  ```powershell
  python live_demo/attacker_botnet_console.py --host 0.0.0.0 --port 9090 --guardian-url http://192.168.1.10:5000 --victim-ip 192.168.1.10 --victim-telnet-port 2323
  ```

### Cách 3: Chế độ Tách 2 Module Độc Lập (`blue_team/` vs `red_team/` — Strict Black-Box 2 Máy)
- **Máy 1 (`blue_team/`):** Guardian `:5000` (UI sidebar trái `240px`) cô lập loopback `127.0.0.1`, Inline Sensor lắng nghe TCP/UDP thật trên `8088, 2323, 2222, 5555, 7547, 8080, 37215, 52869, 4444, 6667, 8443` và UDP `1230`.
- **Máy 2 (`red_team/`):** Copy riêng `red_team/` (thuần Python stdlib), đặt `$env:RED_CONSOLE_TOKEN` và chạy `red_team/blackbox_attacker.py --host 127.0.0.1 --port 9091 --target-ip 192.168.1.10`.

---

## PHẦN 4: KỊCH BẢN DEMO 4 BƯỚC TRÊN BỤC GIẢNG (THỜI LƯỢNG 3 - 5 PHÚT)

1. **Bước 1 — Trạng thái bình thường (Baseline Benign):**
   - Mở song song **Admin SOC (`:5000`)** và **Victim IoT Portal (`:8088`)**.
   - Bấm **"Gửi Telemetry hợp lệ ngay"** trên Victim Portal (`:8088`).
   - Cho giảng viên thấy log xanh lá `Benign (Sạch)`, `ALLOW`, **0/4 (0.0% FP)** nhờ mô hình điều chuẩn LightGBM `colsample_bytree=0.7, reg_lambda=5.0` đã kiểm chứng `0/50` random seeds cổng `8088`.
2. **Bước 2 — Đối sánh ML trực tiếp vs. ML + IP-Blacklist vs. Hybrid-L2 (`23/28 -> 27/28 -> 28/28`):**
   - Bật **IPS Auto-Block** trên Admin SOC (`:5000`) và thử 2 chế độ (tổng 28 luồng độc hại + 4 luồng Benign = 32 luồng/vòng, kiểm chứng 3 vòng reset sạch Blacklist trong `demo_results_summary.json`):
     * **Chế độ ML-Only (Tắt Hybrid-L2):** Ở mức **ML trực tiếp (`pred==1`)**, LightGBM 23 kịch bản bắt **`23/28 (82.14%)`** (`Benign 0/4 = 0.0%`, `Mirai Scan 6/8 = 75.0%`, `Telnet Brute-Force 6/6 = 100.0%`, `Torii C&C 1/4 = 25.0%` tại cổng `6667`, `Hajime DDoS 10/10 = 100.0%`). Khi kết hợp cổng khóa IP (`ML + IP-Blacklist`), tổng chặn đạt **`27/28 (96.4%)`** (`+4` gate_reblocked: `2` Mirai + `2` Torii), còn `1` luồng đầu Torii C&C cổng `4444`.
     * **Bật chế độ Hybrid-L2:** Bổ sung luật cổng C&C (`4444/6667/8443`) + Sliding Window quét đa cổng (`>= 5` cổng/60s), nâng tỷ lệ chặn lên **`28/28 (100.0%)`** (`23` ML + `1` L2-only trên luồng Torii cổng `4444` đầu tiên + `4` gate_reblocked; `Torii 4/4 = 100.0%`) và giữ **`0/4 (0.0% FP)`** trên Benign.
     * Độ trễ đo thực tế: Guardian AI EMA **`0.23–0.26 ms`**, HTTP E2E `/api/inspect_flow` mean **`5.971 ms`** (`P95 = 16.254 ms`).
   - Chỉ ra cột phân loại chi tiết **LightGBM-Multiclass (7 lớp)** hiển thị nhãn chính xác (`PortScan`, `Attack/BruteForce`, `DDoS`, `Okiru`, `Torii (C&C)`).
3. **Bước 3 — Kiểm chứng Chặn chủ động Fail-Closed trên Thiết bị Victim (`:8088`):**
   - Khi IPS Auto-Block tắt, Victim hiển thị cảnh báo tấn công; khi bật IPS Auto-Block, Victim thực thi **Fail-Closed** (HTTP `403`/`503`) bảo vệ thiết bị.
4. **Bước 4 — Trích xuất Báo cáo Kiểm toán SOC (Export Audit CSV):**
   - Bấm **`Xuất CSV Báo cáo`** trên Dashboard (`:5000`, xác thực `X-SOC-Token`) tải xuống nhật ký sự cố.

---

## PHẦN 5: CÂU HỎI PHẢN BIỆN THƯỜNG GẶP & CÂU TRẢ LỜI MẪU CHO NHÓM 4

### Câu hỏi 1: Tại sao khi mở rộng lên 23 kịch bản nhóm phải lọc Data Hygiene 274.073 dòng, và xử lý mất cân bằng `20.5:1` thế nào?
- **Trả lời:** Khi phân tích toàn bộ 23 kịch bản, nhóm phát hiện `Capture-35-1` (`197.535` dòng) và `Capture-43-1` (`76.538` dòng) có `274.073` luồng TCP Port `23` trạng thái `S0` bị gán nhãn gốc `Benign`, xung đột trực tiếp với gần `100%` luồng độc hại cùng vector và `0` luồng cổng `23` trong 3 bộ Honeypot sạch (`4-1, 5-1, 7-1`). Loại bỏ minh bạch `274.073` dòng nhiễu này giúp FPR giảm từ `64.97%` (raw unfiltered) xuống **`0.14%`** (clean test) và giữ TNR trên 3 Honeypot đạt **`99.23%`**. Với tỷ lệ lệch **`20.5:1`** (`95.34%` Malicious / `4.66%` Benign), thực nghiệm `data_23s/imbalance_comparison.json` chứng minh giữ phân phối tự nhiên + Threshold Tuning cho mô hình Nhị phân đạt hiệu năng thực chiến tốt nhất (`23/28 ML -> 28/28 Hybrid-L2, 0/4 FP`), vượt trội `class_weight='balanced'` (`9/28 ML, 1/4 FP`), còn mô hình Đa lớp 7 hành vi dùng trọng số nghịch đảo tần suất để bắt trọn **Torii `6/6`**.

### Câu hỏi 2: Tại sao nhóm chọn LightGBM Regularized để đóng gói vào hệ thống NIDS thời gian thực?
- **Trả lời:** Trên `2,542,956` dòng Train sạch và `635,736` dòng Clean Test (`benchmark_results.csv` & `roc_auc_results.csv`):
  - **LightGBM Regularized** (`n_estimators=250, max_depth=7, num_leaves=31, lr=0.08, colsample_bytree=0.7, reg_lambda=5.0`, Train `45.24s`) đạt **Accuracy `99.99%` (`99.9912%`)**, Precision `99.9932%`, Recall `99.9975%`, **F1 `99.9954%`**, **ROC-AUC `0.999998`**, **PR-AUC `1.000000`**, `TN=29,579`, `FP=41` (`FPR=0.14%`), `FN=15`, `TP=606,101` — vượt cả 4 mô hình còn lại về F1, ROC-AUC, PR-AUC và FPR thấp nhất (`0.14%` vs `0.49%` của XGBoost và `3.31%–12.96%` của DT/RF/LR).
  - Việc bổ sung `colsample_bytree=0.7` và `reg_lambda=5.0` loại bỏ hoàn toàn lỗi chặn nhầm ngẫu nhiên cổng HTTP `8088` (**0/50** seeds bị gắn nhầm).
  - Độ trễ đơn luồng qua **C++ Booster API (`num_threads=1`)** chỉ **`0.1819 ms/flow`** (`p95 = 0.1874 ms`, nhanh hơn ngưỡng `0.5 ms`); trên Live Guardian AI EMA **`0.23–0.26 ms`**, HTTP E2E mean **`5.971 ms`** (`P95 = 16.254 ms`).

### Câu hỏi 3: Đặc trưng nào trong bộ dữ liệu IoT-23 đóng vai trò quan trọng nhất để phát hiện Botnet?
- **Trả lời:** Kiểm chứng đồng thuận qua 3 phương pháp độc lập:
  1. **LightGBM Split Count (`7,034` splits):** `id.resp_p` (`2,201`), `id.orig_p` (`1,299`), `orig_ip_bytes` (`663`), `duration` (`643`), `history` (`522`), `conn_state` (`416`), `orig_pkts` (`411`), `proto` (`130`).
  2. **Native TreeSHAP (10k stratified):** `id.resp_p` (`1.3935`), `id.orig_p` (`0.9372`), `proto` (`0.6827`), `orig_ip_bytes` (`0.5416`), `orig_pkts` (`0.4344`), `history` (`0.4063`).
  3. **True Retrain Ablation & Permutation:** Permutation khẳng định `id.resp_p` (`0.0352`) và `proto` (`0.0039`) đứng đầu; khi xóa sạch cả `id.resp_p` lẫn `id.orig_p` và train lại từ đầu, F1 chỉ giảm `-0.3236%` xuống `99.6718%`. Ngoài ra, `fig18` chỉ ra **`84.21%`** lưu lượng `Benign` cũng có `conn_state = S0` (UDP 53/123), bác bỏ việc lọc thô chỉ theo `S0`.

### Câu hỏi 4: Nếu gặp mã độc mới (Zero-Day / OOD) như Torii hoặc Okiru thì mô hình xử lý thế nào?
- **Trả lời:** Khi thực nghiệm **Clean 5-Scenario LOSO OOD** (`ood_evaluation_results.csv`) với `26,599` Benign Hold-out Pool: việc huấn luyện trên 23 kịch bản giúp nâng mạnh khả năng bắt họ chưa từng thấy như `LOSO_Muhstik` (`90.51%`), `LOSO_Mirai-Var` (`81.75%`), `LOSO_Okiru` (`66.48%`, PR-AUC `0.9994`) và `LOSO_Hakai` (`35.37%`, tăng mạnh từ `0.00%` ở bản 11 kịch bản). Tuy nhiên với C&C ẩn danh cực hiếm như `LOSO_Torii`, mô hình thuần ML tại ngưỡng `0.5` vẫn đạt `0/30` (`F1 = 0.00%`, dù ROC-AUC `0.9665`), và `Strict_OOD_on_Torii_Raw` đạt `0/30`. Vì vậy, tầng **Hybrid-L2** là bắt buộc để bọc lót điểm mù này, giúp hệ thống Demo đạt **`23/28` ML-direct -> `27/28` ML+IP-Blacklist -> `28/28` Hybrid-L2 (`100.0%`)** với `0/4` FP.
