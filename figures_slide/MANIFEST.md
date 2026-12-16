# BẢNG KÊ KHAI DỮ LIỆU & HÌNH ẢNH TRÌNH CHIẾU SLIDE (MANIFEST — 23 SCENARIOS V2.2)
## HỆ THỐNG PHÁT HIỆN XÂM NHẬP IoT-NIDS (STRATOSPHERE IoT-23 — 23/23 KỊCH BẢN)

- **Mục đích:** Cung cấp đầy đủ số liệu thực nghiệm định lượng chuẩn hóa (nhánh `feat/iot23-full-23-scenarios`) và các biểu đồ khoa học độ phân giải cao (300 DPI, nền trắng, nhãn trục rõ ràng) phục vụ bộ Slide thuyết trình đề tài (`Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx` / `.pdf`).
- **Cam kết chất lượng:** 100% hình ảnh và số liệu được sinh ra từ các lần chạy thật trên máy trạm cục bộ, không dùng số liệu ước lượng, không sử dụng file mẫu giả.

---

## 1. DANH MỤC 7 TẬP TIN HÌNH ẢNH TRONG THƯ MỤC `figures_slide/`

| STT | Tên Tập Tin | Độ Phân Giải / Định Dạng | Nội Dung Trực Quan Hóa | Nguồn Dữ Liệu Thực Nghiệm | Lệnh Tái Sinh Dữ Liệu |
|---|---|---|---|---|---|
| **1** | `demo_scenarios.png` | 300 DPI, PNG | Biểu đồ thanh ngang nhóm 3 cột đối sánh tỷ lệ phát hiện/chặn thực tế giữa **LightGBM Trực tiếp (ML Direct)**, **ML + IP-Blacklist (không L2)** và **Hybrid ML + L2 Heuristic** qua 3 vòng reset sạch Blacklist: Benign (`0/4 = 0.0% FP` ở cả 3 tầng), Mirai Port Scan (ML trực tiếp `6/8 = 75.0%`; ML+IP-Blacklist `8/8 = 100.0%`; Hybrid-L2 `8/8 = 100.0%`), Credential Brute-Force (`6/6 = 100.0%`), Torii C&C (ML trực tiếp `1/4 = 25.0%`; ML+IP-Blacklist `3/4 = 75.0%`; Hybrid-L2 `4/4 = 100.0%`), Hajime DDoS (`10/10 = 100.0%`). Tổng: **`23/28 -> 27/28 -> 28/28`**. | `demo_results_summary.json` (3 vòng chạy `--auto-demo` cho mỗi chế độ, có `X-SOC-Token` reset sạch trước mỗi vòng). | `python scripts/run_demo_and_capture.py` |
| **2** | `per_family_recall.png` | 300 DPI, PNG | Biểu đồ thanh ngang tỷ lệ phát hiện (Recall/TNR) chi tiết theo từng họ mã độc và dạng hành vi trên **635,736 luồng Clean Test 23 kịch bản** (7 lớp hành vi gồm `Okiru`): PortScan (`100.00%`, N=394,900), DDoS (`100.00%`, N=75,931), **Okiru (`100.00%`, N=130,920)**, C&C Generic (`99.84%`, N=3,081), Attack/BruteForce (`99.92%`, N=1,278), Benign (`99.86%` TNR, N=29,620), Torii C&C (`66.67%`, 4/6 ở ML Nhị phân; Multiclass bắt `6/6 = 100.00%`). | `multiclass_evaluation_results.csv` sinh từ toàn bộ `data_23s/test_23s.parquet`. | `python scripts/generate_slide_figures_task2.py` |
| **3** | `ood_results.png` | 300 DPI, PNG | Biểu đồ đường cong kép đối sánh ngoài miền (OOD) trên `6,495` luồng Botnet Torii thô (`Capture-20-1` & `21-1`: `30` Torii + `6,465` Benign): `Deployed_Bundle_on_Torii_Raw` (Overlap `24/30`: Recall `20/30 = 66.67%`, F1 `80.00%`, ROC `1.0000`, PR `1.0000`) vs `Strict_OOD_on_Torii_Raw` (Zero Torii: Recall `0/30 = 0.00%`, F1 `0.00%`, ROC `0.9998`, PR `0.9157`). | `ood_evaluation_results.csv` (đồng bộ với `report_assets/figure_ood_pr_roc_curve.png` và `fig23_loso_ood_matrix.png`). | `python scripts/evaluate_ood.py` |
| **4** | `ablation.png` | 300 DPI, PNG | Biểu đồ thanh ngang **True Retrain Ablation Study** trên `635,736` luồng Clean Test (hiển thị 4 chữ số thập phân): Baseline (`99.9954%`), Drop Both Ports (`99.6718%`, `-0.3236%`), Drop Categorical Group (`99.9917%`, `-0.0037%`), Drop Flow Volume (`99.9936%`, `-0.0017%`), Drop History (`99.9955%`, `+0.0002%`), Drop Duration (`99.9955%`, `+0.0002%`). | `ablation_study_results.csv` (huấn luyện lại LightGBM điều chuẩn hoàn toàn trên `2,542,956` dòng Train). | `python scripts/generate_slide_figures_task2.py` |
| **5** | `dashboard_demo.png` | Ảnh chụp thật, PNG | Ảnh chụp màn hình thực tế giao diện SOC Web Dashboard (cổng `:5000`) của Trạm gác AI NIDS Guardian Server ngay sau Run #3 chế độ Hybrid-L2 (hiển thị 28/28 chặn, 0% FP, phân lớp Multiclass 7 hành vi gồm `Okiru`, Blacklist IP và token `X-SOC-Token`). | Render thực tế từ Web UI qua Headless Edge WebDriver tại `http://127.0.0.1:5000`. | `python scripts/run_demo_and_capture.py` |
| **6** | `attacker_console.png` | Ảnh chụp thật, PNG | Ảnh chụp màn hình thực tế giao diện điều khiển tấn công Attacker Botnet Console (cổng `:9090`): bảng điều khiển phát động 5 kịch bản Red Team và theo dõi phản hồi từ Guardian Server. | Render thực tế từ Attacker Web Console qua Headless Edge WebDriver tại `http://127.0.0.1:9090`. | `python scripts/run_demo_and_capture.py` |
| **7** | `victim_portal.png` | Ảnh chụp thật, PNG | Ảnh chụp màn hình thực tế giao diện Thiết bị IoT Nạn nhân (`DUT-SmartCam-Pro-X1`, cổng `:8088`): hiển thị cảm biến camera, trạng thái kết nối qua Gateway, nút gửi telemetry hợp lệ và cảnh báo tấn công / trạng thái bảo vệ Fail-Closed. | Render thực tế từ Victim IoT Portal qua Headless Edge WebDriver tại `http://127.0.0.1:8088`. | `python scripts/run_demo_and_capture.py` |

*(Ngoài ra, thư mục `report_assets/` chứa đầy đủ 27 biểu đồ khoa học 300 DPI từ `fig1`–`fig24` cùng `figure_ablation_study.png`, `figure_multiclass_confusion_matrix.png`, `figure_ood_pr_roc_curve.png`.)*

---

## 2. BẢNG SỐ LIỆU ĐỐI SÁNH 5 MÔ HÌNH MACHINE LEARNING (FULL 635,736 CLEAN TEST SET)

Số liệu chuẩn từ `benchmark_results.csv` và `roc_auc_results.csv` (huấn luyện trên `2,542,956` dòng `train_23s.parquet` sạch nhiễu với quy trình chống rò rỉ dữ liệu: `StandardScaler` fit chỉ trên 9 cột số học, `OrdinalEncoder(-1)` fit chỉ trên Train; kiểm thử trên `635,736` dòng `test_23s.parquet`):

| Thuật Toán | Siêu Tham Số Chuẩn | Accuracy | Precision | Recall | F1-Score | ROC-AUC | PR-AUC | Train (s) | Infer (s) |
|---|---|---|---|---|---|---|---|---|---|
| **Logistic Regression** | `max_iter=200` | 99.25% | 99.37% | 99.85% | 99.61% | 0.962827 | 0.997111 | 23.78s | 0.108s |
| **Decision Tree** | `max_depth=12` | 99.84% | 99.84% | 99.99% | 99.92% | 0.999592 | 0.999967 | 17.81s | 0.103s |
| **Random Forest** | `n_estimators=25, max_depth=12` | 99.75% | 99.74% | 100.00% | 99.87% | 0.999920 | 0.999996 | 51.45s | 2.458s |
| **XGBoost (Hist)** | `n_estimators=100, max_depth=6, lr=0.1` | 99.97% | 99.98% | 99.99% | 99.99% | 0.999955 | 0.999998 | 34.95s | 1.535s |
| **LightGBM Regularized (Đề xuất)** | `n_estimators=250, max_depth=7, num_leaves=31, lr=0.08, colsample=0.7, reg_lambda=5.0` | **99.99%** | **99.99%** | **100.00%** | **99.9954%** | **0.999998** | **1.000000** | **45.24s** | **19.485s** |

- **Ma trận nhầm lẫn chuẩn (LightGBM trên 635,736 dòng Clean Test):** `TN = 29,579`, `FP = 41` (`FPR = 0.14%` [`0.1384%`], `TNR = 99.86%`), `FN = 15`, `TP = 606,101` (`Recall = 99.9975%`, `Precision = 99.9932%`).
- **Tốc độ suy luận LightGBM:** Batch ~`0.03065 ms/flow`; đơn luồng C++ Booster `0.1819 ms/flow` (`p95 = 0.1874 ms`).
- **Native TreeSHAP (`shap_feature_importance.csv`, 10k stratified) & Split Counts (`total=7,034`):**
  - `id.resp_p`: SHAP `1.3935` (`2,201` splits) | `id.orig_p`: SHAP `0.9372` (`1,299` splits) | `proto`: SHAP `0.6827` (`130` splits) | `orig_ip_bytes`: SHAP `0.5416` (`663` splits) | `orig_pkts`: SHAP `0.4344` (`411` splits) | `history`: SHAP `0.4063` (`522` splits) | `duration`: SHAP `0.3177` (`643` splits) | `conn_state`: SHAP `0.1298` (`416` splits).

---

## 3. THỐNG KÊ CHI TIẾT DIỄN TẬP LIVE DEMO 3 BÊN (`demo_results_summary.json`)

Kết quả đo lường khách quan qua 3 vòng reset sạch Blacklist cho mỗi chế độ (`LightGBM Trực tiếp [pred==1]` vs `ML + IP-Blacklist [không L2]` vs `Hybrid-L2`, kèm Guardian AI EMA `0.23–0.26 ms` và HTTP E2E `/api/inspect_flow` mean `5.971 ms`, `P95 = 16.254 ms`):

| Kịch Bản Diễn Tập | Số Luồng Gửi | ML Trực Tiếp (`pred==1`) | ML + IP-Blacklist (không L2) | Hybrid-L2 (ML + L2 + IP-Blacklist) | Đánh Giá Phòng Thủ |
|---|---|---|---|---|---|
| **0. Benign SmartHome Traffic** | 4 | 0 / 4 (**0.0%**) | 0 / 4 (**0.0%**) | 0 / 4 (**0.0%**) | **Hoàn hảo:** 0% Báo động giả (False Positive) ở cả 3 tầng |
| **1. Mirai Horizontal Port Scan (S0)** | 8 | 6 / 8 (**75.0%**) | 8 / 8 (**100.0%**) | 8 / 8 (**100.0%**) | ML bắt `6/8` luồng đầu; IP-Blacklist chặn thêm `2/8` luồng kế tiếp |
| **2. Telnet Credential Brute-Force** | 6 | 6 / 6 (**100.0%**) | 6 / 6 (**100.0%**) | 6 / 6 (**100.0%**) | **ML trực tiếp bắt trọn 100%** lưu lượng dò mật khẩu |
| **3. Torii C&C Reverse Shell** | 4 | 1 / 4 (**25.0%**) | 3 / 4 (**75.0%**) | 4 / 4 (**100.0%**) | ML bắt cổng `6667` (`1/4`), IP-Blacklist thêm `2/4`; **Hybrid-L2 bắt thêm cổng `4444` đầu tiên -> `4/4` (100%)** |
| **4. Hajime DDoS SYN Flood** | 10 | 10 / 10 (**100.0%**) | 10 / 10 (**100.0%**) | 10 / 10 (**100.0%**) | **ML trực tiếp bắt trọn 100%** đợt flood gói tin |
| **TỔNG LƯỢNG ĐỘC HẠI** | **28** | **23/28 (82.14%)** | **27/28 (96.4%)** | **28/28 (100.0%)** | Độ ổn định tuyệt đối qua cả 3 vòng reset sạch |
