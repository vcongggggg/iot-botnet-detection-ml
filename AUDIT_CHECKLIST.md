# INDEPENDENT AUDIT GUIDE & VERIFICATION FRAMEWORK
**Đề tài:** Phát hiện và phân loại hành vi mã độc Botnet trên thiết bị IoT (Mirai, Hajime, Okiru, Torii) sử dụng Machine Learning  
**Học phần:** Kiểm thử xâm nhập (Penetration Testing) — ĐH Bách Khoa, ĐH Đà Nẵng  
**Nhóm thực hiện:** Nhóm 4 — Nguyễn Công Minh (`0825385889`) & Ngô Văn Công (`0775745371`)  
**Nhánh triển khai:** `main` (Toàn bộ 23/23 kịch bản Stratosphere IoT-23 — đã merge PR #1 và PR #2)  
**Repository:** `https://github.com/vcongggggg/iot-botnet-detection-ml`

---

## 1. DÀNH CHO AGENT / AUDITOR ĐỘC LẬP (QUICK START AUDIT)

Để thẩm định nhanh toàn bộ đề tài, chạy các lệnh sau tại thư mục gốc của repository:
```powershell
python test_quick_audit.py
python -m pytest tests/test_nids_full_suite.py tests/test_blue_red_separation.py -v --junitxml=tests/pytest_results.xml
python scripts/verify_report_numbers.py --check-git-clean
```
Script `test_quick_audit.py` và `verify_report_numbers.py` sẽ tự động kiểm tra:
1. Tính toàn vẹn của Báo cáo Word (`Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx`, 56 trang PDF), Slide PowerPoint (`Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx`, 14 trang PDF), 7 tệp CSV/JSON thực nghiệm và 29 biểu đồ & sơ đồ khoa học 300 DPI trong `report_assets/`.
2. Kiểm tra bộ đôi mô hình `iot_nids_bundle.joblib` (Binary LightGBM, `provenance['option'] == 'B-23s-Hygiene'`) và `iot_nids_multiclass_bundle.joblib` (Multiclass **7 lớp**), đúng 12 đặc trưng hành vi (không có `service`, `missed_bytes`, `id.orig_h`, `id.resp_h`), và `StandardScaler.mean_.shape == (9,)`.
3. Đánh giá kiểm thử mù trên `sample_test_data/sample_test_flows_5000.csv` và đo độ trễ suy luận đơn luồng C++ Booster (`< 0.5 ms/flow`).
4. Xác minh sự sẵn sàng của hệ thống giả lập Tấn công - Phòng thủ 3 bên (**55/55 PyTest**: `29` full-suite + `7` tách độc lập `blue_team/` và `red_team/` + `8` trong `test_minh_features.py` + `8` trong `test_real_packet_lab.py` + `3` trong `test_roadmap_experiments.py`; giao diện SOC `:5000` / `:5050` sidebar trái `240px`, SmartCam `:8088` light mode, Red Team `:9090` / `:9091`).

---

## 2. NỘI DUNG VÀ TIÊU CHÍ THẨM ĐỊNH (AUDIT MATRIX)

### Tiêu chí 1: Thu thập 23 Kịch bản, Data Hygiene & Phòng chống rò rỉ dữ liệu
- **Giải pháp mở rộng 23/23 kịch bản (`scripts/build_23scenarios_dataset.py`):**
  - Đọc streaming từ `iot_23_datasets_small.tar.gz` (20 kịch bản malware + 3 honeypots sạch) với trần **250.000 dòng/kịch bản lớn**, thu được `3.452.765` dòng thô (`2.762.212` train raw / `690.553` test raw).
  - Áp dụng **Data Hygiene** loại bỏ **`274.073` dòng nhiễu xung đột nhãn** (TCP Port `23` `S0` gán nhầm `Benign` tại `Capture-35-1` và `Capture-43-1`, giữ nguyên `Capture-33-1`), còn **`3.178.692` luồng sạch** (nếu không lọc nhiễu, FPR trên `690.553` dòng raw unfiltered vọt lên `64.97%`).
  - **Tập Train sạch (80%):** `2.542.956` dòng (`2.424.455` Malicious — `95.34%` | `118.501` Benign — `4.66%`, tỷ lệ lệch **`20.5:1`**).
  - **Tập Test sạch độc lập (20%):** `635.736` dòng (`606.116` Malicious | `29.620` Benign).
  - `OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)` (`proto=3`, `conn_state=13`, `history=185`) và `StandardScaler` (`shape=(9,)`) **chỉ được `fit` trên tập Train** và chỉ `transform` sang tập Test.
  - Loại bỏ hoàn toàn các trường định danh hoặc khuyết (`ts`, `uid`, `id.orig_h`, `id.resp_h`, `service`, `local_orig`, `local_resp`, `missed_bytes`).

### Tiêu chí 2: Đối sánh công bằng 5 Mô hình ML & Điều chuẩn LightGBM (635,736 Clean Test Set)
Thực nghiệm so sánh 5 thuật toán trên `2,542,956` dòng Train sạch và `635,736` dòng Clean Test (`benchmark_results.csv` & `roc_auc_results.csv`):
1. **Logistic Regression (`max_iter=200`):** Accuracy `99.25%` (`0.992484`), Precision `99.37%`, Recall `99.85%`, F1 `99.61%`, ROC-AUC `0.962827`, PR-AUC `0.997111`, FPR `12.96%` (`FP=3,840`), Train `23.78s`, Infer `0.108s`.
2. **Decision Tree (`max_depth=12`):** Accuracy `99.84%`, Precision `99.84%`, Recall `99.99%`, F1 `99.92%`, ROC-AUC `0.999592`, PR-AUC `0.999967`, FPR `3.31%` (`FP=980`), Train `17.81s`, Infer `0.103s`.
3. **Random Forest (`n_estimators=25, max_depth=12`):** Accuracy `99.75%`, Precision `99.74%`, Recall `100.00%` (`99.9984%`), F1 `99.87%`, ROC-AUC `0.999920`, PR-AUC `0.999996`, FPR `5.24%` (`FP=1,551`), Train `51.45s`, Infer `2.458s`.
4. **XGBoost (`n_estimators=100, max_depth=6, lr=0.1`):** Accuracy `99.97%`, Precision `99.98%`, Recall `99.99%`, F1 `99.99%`, ROC-AUC `0.999955`, PR-AUC `0.999998`, FPR `0.49%` (`FP=144`), Train `34.95s`, Infer `1.535s`.
5. **LightGBM Regularized (Đề xuất — `n_estimators=250, max_depth=7, num_leaves=31, lr=0.08, colsample_bytree=0.7, reg_lambda=5.0`):** Accuracy `99.99%` (`99.9912%`), Precision `99.9932%`, Recall `99.9975%`, F1 `99.9954%`, ROC-AUC `0.999998`, PR-AUC `1.000000`, Train `45.24s`, Infer `19.485s` (~`0.03065 ms/flow` batch; **`0.1819 ms/flow` đơn luồng C++ Booster**, `p95 = 0.1874 ms`). Triệt tiêu **0/50** báo nhầm ngẫu nhiên trên cổng `8088` (`prob = 0.1064–0.2882`).
- **Ma trận nhầm lẫn chuẩn (LightGBM trên 635,736 Test):** `TN=29,579`, `FP=41` (`FPR=0.14%` [`0.1384%`], `TNR=99.86%`), `FN=15`, `TP=606,101` (`Recall=99.9975%`, `Precision=99.9932%`).
- **Đối chứng chéo (`data_23s/evaluation_23s_summary.json`):** Legacy `test_set.csv` `1.14M` đạt `99.9863%` Acc (`F1=99.9925%`); 3 Honeypots sạch đạt **`99.23%` TNR**.
- **Chiến lược Dữ liệu lệch `20.5:1` (`data_23s/imbalance_comparison.json`):** Đối chứng 6 phương án chứng minh Binary giữ Natural Prior + Threshold Tuning (`0.5–0.95`) vượt trội hơn `Soft Cost {0:3,1:1}` (`ML=7/28`) và `class_weight='balanced'` (`ML=9/28, FP=1/4`).
- **Explainability & Nâng cao:**
  - Split Counts (`total=7,034`): `id.resp_p=2,201`, `id.orig_p=1,299`, `orig_ip_bytes=663`, `duration=643`, `history=522`, `conn_state=416`, `orig_pkts=411`, `proto=130`.
  - Native TreeSHAP (10k stratified): `id.resp_p=1.3935`, `id.orig_p=0.9372`, `proto=0.6827`, `orig_ip_bytes=0.5416`, `orig_pkts=0.4344`, `history=0.4063`.
  - True Retrain Ablation: Baseline `99.9954%`, Drop Both Ports `99.6718%` (`-0.3236%`), Drop Categorical `99.9917%` (`-0.0037%`), Drop Flow Volume `99.9936%` (`-0.0017%`). Stratified 50k Permutation Importance: `id.resp_p=0.0352`, `proto=0.0039`, `id.orig_p=0.0032`.
  - Multiclass **7-class**: Macro F1 `98.59%`, Overall Accuracy `99.98%` (`Okiru` F1 `100.00%`, `Torii` Recall `6/6 = 100.00%`).
  - Clean **5-Scenario LOSO OOD** (`26,599` Benign Hold-out Pool): `LOSO_Hakai` F1 `35.37%` (PR `0.8969`), `LOSO_Muhstik` F1 `90.51%` (PR `0.9956`), `LOSO_Mirai-Var` F1 `81.75%` (PR `0.9627`), `LOSO_Torii` F1 `0.00%` (PR `0.0626`), `LOSO_Okiru` F1 `66.48%` (PR `0.9994`). Đối chứng Torii Raw: `Deployed_Bundle_on_Torii_Raw` Recall `20/30 (66.67%)`, `Strict_OOD_on_Torii_Raw` Recall `0/30 (0.00%)` (PR `0.9157`).

### Tiêu chí 3: Hệ thống Giả lập Tấn công - Phòng thủ 3 Bên, Hybrid-L2 & Bảo mật
Hệ thống chạy linh hoạt trên 1 Laptop hoặc phân tán qua Wi-Fi/LAN:
- **Bên 1 (Attacker Red Team - Cổng 9090 / Black-Box 9091):** Phát động 5 kịch bản (Benign SmartHome, Mirai Port Scan, Telnet Brute-Force, Torii C&C, Hajime DDoS Flood).
- **Bên 2 (Admin SOC Guardian - Cổng 5000):** Nạp cả `iot_nids_bundle.joblib` và `iot_nids_multiclass_bundle.joblib` (7 lớp), suy luận qua C++ Booster (Guardian AI EMA `0.23–0.26 ms`; HTTP E2E `/api/inspect_flow` mean `5.971 ms`, P95 `16.254 ms`). Theo `demo_results_summary.json`: **ML trực tiếp (`pred==1`)** bắt **`23/28 (82.14%)`** (Mirai `6/8`, Telnet `6/6`, Torii `1/4` cổng `6667`, Hajime `10/10`), **Hệ thống (`ML + IP-Blacklist`, không L2)** chặn **`27/28 (96.4%)`** (`+4` IP-Blacklist), và **Hybrid-L2** chặn **`28/28 (100.0%)`** (`+1` L2-only trên luồng Torii cổng `4444` đầu tiên) với `0/4 (0.0% FP)` trên Benign. Endpoint quản trị `/api/admin/*` bảo vệ bằng header `X-SOC-Token` (`hmac.compare_digest`).
- **Bên 3 (Victim IoT Device - Cổng 8088 & Telnet 2323):** Giả lập Camera thông minh `DUT-SmartCam-Pro-X1`, gửi lưu lượng sạch (Benign SF) và thực thi chặn **Fail-Closed** (HTTP `403`/`503`).
- **Zeek Bridge (`live_demo/live_pcap_bridge.py`):** Hỗ trợ đọc real-time `conn.log` (`--dry-run` / `tail -f`) chuyển tiếp sang `/api/inspect_flow`.

### Tiêu chí 4: Chuẩn mực Học thuật & Báo cáo
- Báo cáo Word [Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx) và bản PDF **56 trang** kèm 29 biểu đồ & sơ đồ khoa học 300 DPI trong `report_assets/` (bao gồm `fig1_system_architecture.png`, `fig1_2_ml_pipeline_steps.png`, `fig3_5_live_defense_flow.png` và `fig18` minh chứng `84.21%` S0 Benign trên Test Set).
- Slide Thuyết trình [Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx) và bản PDF **14 trang** chuẩn Widescreen 16:9.
- Tài liệu kỹ thuật [BAO_CAO_23_KICH_BAN_V2.md](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/BAO_CAO_23_KICH_BAN_V2.md) phân tích chi tiết 23 kịch bản, Data Hygiene và mất cân bằng `20.5:1`.

---

## 3. LỆNH KIỂM CHỨNG TRỰC TIẾP HỆ THỐNG DEMO 3 BÊN

```powershell
# Cách 1: Chạy Blue Team (:5000/:8088/:2323) & Red Team Black-Box (:9091) trên Windows:
$env:SOC_ADMIN_TOKEN = "nhom4-soc-2026"; .\blue_team\start_blue_team.bat
$env:RED_CONSOLE_TOKEN = "red-token-2026"; .\red_team\start_red_team.bat

# Cách 2: Chạy kiểm thử từng service thủ công:
$env:SOC_ADMIN_TOKEN = "nhom4-soc-2026"
python blue_team/guardian_soc.py --host 127.0.0.1 --port 5000
python blue_team/iot_network_sensor.py --host 0.0.0.0 --http-port 8088 --telnet-port 2323 --guardian-url http://127.0.0.1:5000
python live_demo/attacker_botnet_console.py --auto-demo
python red_team/blackbox_attacker.py --target-ip 127.0.0.1 --auto-campaign

# Chạy toàn bộ 55/55 PyTest, Quick Audit & Consistency Verifier:
python -m pytest tests/test_nids_full_suite.py tests/test_blue_red_separation.py -v --junitxml=tests/pytest_results.xml
python test_quick_audit.py
python scripts/verify_report_numbers.py --check-git-clean
```
