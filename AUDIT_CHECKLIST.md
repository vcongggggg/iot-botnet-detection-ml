# INDEPENDENT AUDIT GUIDE & VERIFICATION FRAMEWORK
**Đề tài:** Phát hiện và phân loại hành vi mã độc Botnet trên thiết bị IoT (Mirai, Hajime, Torii) sử dụng Machine Learning  
**Học phần:** Kiểm thử xâm nhập (Penetration Testing) — ĐH Bách Khoa, ĐH Đà Nẵng  
**Nhóm thực hiện:** Nhóm 4 — Nguyễn Công Minh (`0825385889`) & Ngô Văn Công (`0775745371`)  
**Repository:** `https://github.com/vcongggggg/iot-botnet-detection-ml`  

---

## 1. DÀNH CHO AGENT / AUDITOR ĐỘC LẬP (QUICK START AUDIT)

Để thẩm định nhanh toàn bộ đề tài, chạy các lệnh sau tại thư mục gốc của repository:
```bash
python test_quick_audit.py
pytest tests/test_nids_full_suite.py
```
Script `test_quick_audit.py` sẽ tự động kiểm tra:
1. Tính toàn vẹn của Báo cáo Word (`Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx`), Slide PowerPoint (`Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx`), `benchmark_results.csv`, `roc_auc_results.csv` và 27 biểu đồ khoa học 300 DPI trong `report_assets/`.
2. Kiểm tra bộ đôi mô hình `iot_nids_bundle.joblib` (Binary LightGBM) và `iot_nids_multiclass_bundle.joblib` (Multiclass 6 lớp), xác minh metadata nguồn gốc huấn luyện (provenance), đúng 12 đặc trưng hành vi (không có `service`, `missed_bytes`, `id.orig_h`, `id.resp_h`), và `StandardScaler.mean_.shape == (9,)`.
3. Đánh giá kiểm thử mù trên `sample_test_data/sample_test_flows_5000.csv` và đo độ trễ suy luận đơn luồng C++ Booster (`< 0.5 ms/flow`).
4. Xác minh sự sẵn sàng của hệ thống giả lập Tấn công - Phòng thủ 3 bên (và `pytest` kiểm tra xác thực `X-SOC-Token` header, chống XSS, Fail-Closed).

---

## 2. NỘI DUNG VÀ TIÊU CHÍ THẨM ĐỊNH (AUDIT MATRIX)

### Tiêu chí 1: Phòng chống rò rỉ dữ liệu (Anti-Data Leakage Pipeline)
- **Vấn đề lịch sử:** Nhiều nghiên cứu trước đây chia Train/Test theo từng file log riêng lẻ khiến tập Train bị mất cân bằng cực đoan hoặc thiếu nhãn `Benign`.
- **Giải pháp của đề tài:**
  - Hợp nhất toàn bộ `5.696.295` dòng của Stratosphere IoT-23 (`scripts/build_combined_dataset.py` hỗ trợ `--dry-run`) và chia tách phân tầng (**Stratified Split 80/20** với `random_state=42`).
  - **Tập Train (80%):** `4.557.036` dòng (`4.158.670` Malicious — 91,26% | `398.366` Benign — 8,74%).
  - **Tập Test độc lập (20%):** `1.139.259` dòng (`1.039.667` Malicious — 91,26% | `99.592` Benign — 8,74%).
  - `OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)` và `StandardScaler` (`shape=(9,)`) **chỉ được `fit` trên tập Train** và chỉ `transform` sang tập Test.
  - Loại bỏ hoàn toàn các trường định danh hoặc khuyết >99% (`ts`, `uid`, `id.orig_h`, `id.resp_h`, `service`, `local_orig`, `local_resp`, `missed_bytes`).

### Tiêu chí 2: Tính khách quan trong đối sánh thuật toán (5 Mô hình ML — Full 1,139,259 Test Set)
Thực nghiệm so sánh 5 thuật toán học máy trên toàn bộ `4,557,036` dòng Train và `1,139,259` dòng Test độc lập (`benchmark_results.csv` & `roc_auc_results.csv`):
1. **Logistic Regression (`max_iter=200`):** Accuracy `98.85%`, Precision `99.30%`, Recall `99.44%`, F1 `99.37%`, ROC-AUC `0.992799`, PR-AUC `0.998782`, Train `77.98s`, Infer `0.091s`.
2. **Decision Tree (`max_depth=12`):** Accuracy `99.99%`, Precision `99.99%`, Recall `100.00%`, F1 `99.9959%`, ROC-AUC `0.999772`, PR-AUC `0.999956`, Train `55.93s`, Infer `0.140s`.
3. **Random Forest (`n_estimators=25, max_depth=12`):** Accuracy `99.89%`, Precision `99.89%`, Recall `100.00%`, F1 `99.94%`, ROC-AUC `0.999969`, PR-AUC `0.999997`, Train `70.61s`, Infer `0.662s`.
4. **XGBoost (`n_estimators=100, max_depth=6, lr=0.1`):** Accuracy `99.98%`, Precision `99.98%`, Recall `100.00%`, F1 `99.99%`, ROC-AUC `0.999949`, PR-AUC `0.999995`, Train `27.58s`, Infer `1.009s`.
5. **LightGBM (`n_estimators=100, max_depth=6, lr=0.1` — Đề xuất):** Accuracy `99.99%`, Precision `99.99%`, Recall `100.00%`, F1 `99.9955%`, ROC-AUC `0.999992`, PR-AUC `0.999999`, Train `20.30s`, Infer `1.525s` (~`0.00134 ms/flow` batch; `0.0906 ms/flow` đơn luồng C++ Booster — trung bình 1.000 lần trong Notebook 02).
- **Ma trận nhầm lẫn chuẩn (LightGBM):** `TN=99,511`, `FP=81` (`FPR=0.08%`, `TNR=99.92%`), `FN=13`, `TP=1,039,654` (`Recall=99.9987%`, `Precision=99.9922%`).
- **Explainability & Nâng cao:**
  - Split Counts: `id.resp_p=1,522`, `id.orig_p=281`, `conn_state=217`, `duration=207`, `orig_ip_bytes=203`, `history=180`, `proto=87`.
  - Native TreeSHAP (10k stratified): `id.resp_p=1.8130`, `proto=1.7338`, `orig_ip_bytes=0.4972`, `history=0.4791`.
  - True Retrain Ablation: Baseline `99.9955%`, Drop Both Ports `99.5554%` (`-0.4400%`), Drop Flow Volume `99.9927%` (`-0.0028%`), Drop Categorical `99.9945%` (`-0.0010%`). Stratified 50k Permutation Importance: `id.resp_p=0.1320`, `proto=0.0190`.
  - Multiclass 6-class: Macro F1 `97.95%`, Overall Accuracy `99.94%`.
  - Clean 4-Scenario LOSO OOD (50k Benign Hold-out Pool): `LOSO_Hakai` F1 `0.00%` (PR `0.0202`), `LOSO_Muhstik` F1 `91.19%` (PR `0.9480`), `LOSO_Mirai-Var` F1 `0.95%` (PR `0.2840`), `LOSO_Torii` F1 `0.00%` (PR `0.0191`). Đối chứng Torii Raw: `Deployed_Bundle_on_Torii_Raw` Recall `11/30 (36.67%)` (OOD Overlap Limitation), `Strict_OOD_on_Torii_Raw` Recall `0/30 (0.00%)` (PR `0.9432`).

### Tiêu chí 3: Hệ thống Giả lập Tấn công - Phòng thủ 3 Bên, Hybrid-L2 & Bảo mật
Hệ thống chạy linh hoạt trên 1 Laptop hoặc phân tán qua Wi-Fi/LAN:
- **Bên 1 (Attacker Red Team - Cổng 9090):** Phát động 5 kịch bản (Benign SmartHome, Mirai Port Scan, Telnet Brute-Force, Torii C&C, Hajime DDoS Flood).
- **Bên 2 (Admin SOC Guardian - Cổng 5000):** Nạp cả `iot_nids_bundle.joblib` và `iot_nids_multiclass_bundle.joblib`, suy luận qua C++ Booster (Guardian AI EMA `0.56–0.63 ms`; HTTP E2E `/api/inspect_flow` mean `9.72 ms`, P95 `26.67 ms`). Theo `demo_results_summary.json`: **ML trực tiếp (`pred==1`)** bắt `21/28 (75.0%)` (Mirai `4/8`, Telnet `6/6`, Torii `1/4` cổng `6667`, Hajime `10/10`), **Hệ thống (`ML + IP-Blacklist`, không L2)** chặn `27/28 (96.4%)` (`+6` IP-Blacklist: `4` Mirai + `2` Torii, đạt Torii `3/4 = 75.0%`), và **Hybrid-L2** chặn **`28/28 (100.0%)`** (`+1` L2-only trên luồng Torii cổng `4444` đầu tiên, đạt Torii `4/4 = 100.0%`) với `0/4 (0.0% FP)` trên Benign. *(Lưu ý minh bạch: cải thiện `24/28 -> 27/28` ở mức hệ thống khi không retrain hoàn toàn do sửa profile Torii giả lập sang `SF`/`ShADadFf` phiên dài cho sát thực tế, không phải ML tự mạnh lên; năng lực thật trên Torii đo qua OOD `11/30` Deployed Overlap và `0/30` Strict OOD.)* Endpoint quản trị `/api/admin/*` bảo vệ bằng header `X-SOC-Token` (`hmac.compare_digest`, tuyệt đối không truyền token qua URL query parameter).
- **Bên 3 (Victim IoT Device - Cổng 8088 & Telnet 2323):** Giả lập Camera thông minh `DUT-SmartCam-Pro-X1`, gửi lưu lượng sạch (Benign SF) và thực thi chặn **Fail-Closed** (HTTP 403/503).
- **Zeek Bridge (`live_demo/live_pcap_bridge.py`):** Hỗ trợ đọc real-time `conn.log` (`--dry-run` / `tail -f`) chuyển tiếp sang `/api/inspect_flow`.

### Tiêu chí 4: Chuẩn mực Học thuật & Báo cáo
- Báo cáo Word [Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx) kèm 27 biểu đồ khoa học 300 DPI trong `report_assets/` (bao gồm `fig17`..`fig24`, minh chứng `90.87%` S0 Benign trên Test Set).
- Slide Thuyết trình [Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx) và bản PDF [Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pdf](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pdf) (đồng bộ sang thư mục `Pentest/`) gồm 14 slides 16:9 Widescreen chuẩn mực.

---

## 3. LỆNH KIỂM CHỨNG TRỰC TIẾP HỆ THỐNG DEMO 3 BÊN

```powershell
# Cách 1: Chạy Blue Team (:5000/:8088/:2323) & Red Team Black-Box (:9091) trên Windows:
$env:SOC_ADMIN_TOKEN = "nhom4-soc-2026"; .\blue_team\start_blue_team.bat
$env:RED_CONSOLE_TOKEN = "red-token-2026"; .\red_team\start_red_team.bat

# Cách 2: Chạy kiểm thử từng service thủ công:
# Terminal 1 - AI NIDS Guardian (bắt buộc SOC_ADMIN_TOKEN):
$env:SOC_ADMIN_TOKEN = "nhom4-soc-2026"
python blue_team/guardian_soc.py --host 127.0.0.1 --port 5000

# Terminal 2 - Inline IoT Network Sensor & Victim Portal:
python blue_team/iot_network_sensor.py --host 0.0.0.0 --http-port 8088 --telnet-port 2323 --guardian-url http://127.0.0.1:5000

# Terminal 3 - Red Team Attacker Canonical Auto-Demo (:9090) hoặc Black-Box CLI:
python live_demo/attacker_botnet_console.py --auto-demo
python red_team/blackbox_attacker.py --target-ip 127.0.0.1 --auto-campaign

# Chạy toàn bộ 36/36 PyTest & kiểm tra Zeek Bridge / Dataset:
python -m pytest tests/test_nids_full_suite.py tests/test_blue_red_separation.py -v
python live_demo/live_pcap_bridge.py --dry-run
python scripts/build_combined_dataset.py --dry-run
```
