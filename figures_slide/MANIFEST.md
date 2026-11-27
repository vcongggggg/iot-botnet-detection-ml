# BẢNG KÊ KHAI DỮ LIỆU & HÌNH ẢNH TRÌNH CHIẾU SLIDE (MANIFEST)
## HỆ THỐNG PHÁT HIỆN XÂM NHẬP IoT-NIDS (STRATOSPHERE IoT-23 — OPTION A CANONICAL)

- **Mục đích:** Cung cấp đầy đủ số liệu thực nghiệm định lượng chuẩn hóa Option A và các biểu đồ khoa học độ phân giải cao (300 DPI, nền trắng, nhãn trục rõ ràng) phục vụ thiết kế bộ Slide thuyết trình đề tài (`Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx` / `.pdf`).
- **Cam kết chất lượng:** 100% hình ảnh và số liệu được sinh ra từ các lần chạy thật trên máy trạm cục bộ, không dùng số liệu ước lượng, không sử dụng file mẫu giả.

---

## 1. DANH MỤC 7 TẬP TIN HÌNH ẢNH TRONG THƯ MỤC `figures_slide/`

| STT | Tên Tập Tin | Độ Phân Giải / Định Dạng | Nội Dung Trực Quan Hóa | Nguồn Dữ Liệu Thực Nghiệm | Lệnh Tái Sinh Dữ Liệu |
|---|---|---|---|---|---|
| **1** | `demo_scenarios.png` | 3630 x 1994 (300 DPI, PNG) | Biểu đồ thanh ngang nhóm 3 cột đối sánh tỷ lệ phát hiện/chặn thực tế giữa **LightGBM Trực tiếp (ML Direct)**, **ML + IP-Blacklist (không L2)** và **Hybrid ML + L2 Heuristic** qua 3 vòng reset sạch Blacklist (mã hóa `OrdinalEncoder` fit trên Train): Benign (`0/4 = 0.0% FP` ở cả 3 tầng), Mirai Port Scan (ML trực tiếp `4/8 = 50.0%`; ML+IP-Blacklist `8/8 = 100.0%`; Hybrid-L2 `8/8 = 100.0%`), Credential Brute-Force (`6/6 = 100.0%`), Torii C&C (ML trực tiếp `1/4 = 25.0%`; ML+IP-Blacklist `3/4 = 75.0%`; Hybrid-L2 `4/4 = 100.0%`), Hajime DDoS (`10/10 = 100.0%`). | `demo_results_summary.json` (3 vòng chạy `--auto-demo` cho mỗi chế độ, có `X-SOC-Token` reset sạch trước mỗi vòng). | `python scripts/run_demo_and_capture.py` |
| **2** | `per_family_recall.png` | 3136 x 1620 (300 DPI, PNG) | Biểu đồ thanh ngang tỷ lệ phát hiện (Recall/TNR) chi tiết theo từng họ mã độc và dạng hành vi trên 1,139,259 luồng test: PortScan (`100.00%`, N=1,032,157), DDoS (`99.97%`, N=2,961), C&C Generic (`99.97%`, N=3,060), Attack/BruteForce (`99.60%`, N=1,487), Benign (`99.92%` TNR, N=99,592), Torii C&C (`0.00%`, N=2 bị bỏ sót ở ML nhị phân đơn -> Hybrid L2 xử lý). | `multiclass_evaluation_results.csv` sinh từ toàn bộ `test_set.csv`. | `python scripts/generate_slide_figures_task2.py` |
| **3** | `ood_results.png` | 4019 x 1648 (300 DPI, PNG) | Biểu đồ đường cong kép đối sánh ngoài miền (OOD) trên 6,495 luồng Botnet Torii thô (Capture 20-1 & 21-1: 30 Torii + 6,465 Benign): `Deployed_Bundle_on_Torii_Raw` (Overlap 28/30: Recall 11/30 = `36.67%`, F1 `53.66%`, ROC `1.0000`, PR `1.0000`) vs `Strict_OOD_on_Torii_Raw` (Zero Torii: Recall 0/30 = `0.00%`, F1 `0.00%`, ROC `0.9998`, PR `0.9432`). | `ood_evaluation_results.csv` (đồng bộ với `report_assets/figure_ood_pr_roc_curve.png` và `fig23_loso_ood_matrix.png`). | `python scripts/evaluate_ood.py` |
| **4** | `ablation.png` | 3193 x 1620 (300 DPI, PNG) | Biểu đồ thanh ngang **True Retrain Ablation Study** trên 1,139,259 luồng Test (hiển thị 4 chữ số thập phân): Baseline (`99.9955%`), Drop Both Ports (`99.5554%`, `-0.4400%`), Drop Flow Volume (`99.9927%`, `-0.0028%`), Drop Categorical Group (`99.9945%`, `-0.0010%`), Drop History (`99.9952%`, `-0.0003%`), Drop Duration (`99.9958%`, `+0.0003%`). | `ablation_study_results.csv` (huấn luyện lại LightGBM hoàn toàn cho từng kịch bản trên 4,557,036 dòng Train). | `python scripts/generate_slide_figures_task2.py` |
| **5** | `dashboard_demo.png` | 1748 x 920 (Ảnh chụp thật, PNG) | Ảnh chụp màn hình thực tế giao diện SOC Web Dashboard (cổng `:5000`) của Trạm gác AI NIDS Guardian Server ngay sau Run #3 chế độ Hybrid-L2 (hiển thị 28/28 chặn, 0% FP, phân lớp Multiclass 6 hành vi, Blacklist IP và token `X-SOC-Token`). | Render thực tế từ Web UI qua Headless Edge WebDriver tại `http://127.0.0.1:5000`. | `python scripts/run_demo_and_capture.py` |
| **6** | `attacker_console.png` | 1548 x 720 (Ảnh chụp thật, PNG) | Ảnh chụp màn hình thực tế giao diện điều khiển tấn công Attacker Botnet Console (cổng `:9090`): bảng điều khiển phát động 5 kịch bản Red Team và theo dõi phản hồi từ Guardian Server. | Render thực tế từ Attacker Web Console qua Headless Edge WebDriver tại `http://127.0.0.1:9090`. | `python scripts/run_demo_and_capture.py` |
| **7** | `victim_portal.png` | 1548 x 720 (Ảnh chụp thật, PNG) | Ảnh chụp màn hình thực tế giao diện Thiết bị IoT Nạn nhân (`DUT-SmartCam-Pro-X1`, cổng `:8088`): hiển thị cảm biến camera, trạng thái kết nối qua Gateway, nút gửi telemetry hợp lệ và cảnh báo tấn công / trạng thái bảo vệ Fail-Closed. | Render thực tế từ Victim IoT Portal qua Headless Edge WebDriver tại `http://127.0.0.1:8088`. | `python scripts/run_demo_and_capture.py` |

*(Ngoài ra, thư mục `report_assets/` chứa đầy đủ 27 biểu đồ khoa học 300 DPI từ `fig1`–`fig24` cùng `figure_ablation_study.png`, `figure_multiclass_confusion_matrix.png`, `figure_ood_pr_roc_curve.png`.)*

---

## 2. BẢNG SỐ LIỆU ĐỐI SÁNH 5 MÔ HÌNH MACHINE LEARNING (FULL 1,139,259 TEST SET)

Số liệu chuẩn từ `benchmark_results.csv` và `roc_auc_results.csv` (huấn luyện trên toàn bộ `4,557,036` dòng `train_set.csv` với quy trình Anti-Leakage Option A: `StandardScaler` fit chỉ trên 9 cột số học, `OrdinalEncoder(-1)` fit chỉ trên Train; kiểm thử trên toàn bộ `1,139,259` dòng `test_set.csv`):

| Thuật Toán | Siêu Tham Số Chuẩn | Accuracy | Precision | Recall | F1-Score | ROC-AUC | PR-AUC | Train (s) | Infer (s) |
|---|---|---|---|---|---|---|---|---|---|
| **Logistic Regression** | `max_iter=200` | 98.85% | 99.30% | 99.44% | 99.37% | 0.992799 | 0.998782 | 77.98s | 0.091s |
| **Decision Tree** | `max_depth=12` | 99.99% | 99.99% | 100.00% | 99.9959% | 0.999772 | 0.999956 | 55.93s | 0.140s |
| **Random Forest** | `n_estimators=25, max_depth=12` | 99.89% | 99.89% | 100.00% | 99.94% | 0.999969 | 0.999997 | 70.61s | 0.662s |
| **XGBoost (Hist)** | `n_estimators=100, max_depth=6, lr=0.1` | 99.98% | 99.98% | 100.00% | 99.99% | 0.999949 | 0.999995 | 27.58s | 1.009s |
| **LightGBM (Đề xuất)** | `n_estimators=100, max_depth=6, lr=0.1` | **99.99%** | **99.99%** | **100.00%** | **99.9955%** | **0.999992** | **0.999999** | **20.30s** | **1.525s** |

- **Ma trận nhầm lẫn chuẩn (LightGBM trên 1,139,259 dòng Test):** `TN = 99,511`, `FP = 81` (`FPR = 0.08%`, `TNR = 99.92%`), `FN = 13`, `TP = 1,039,654` (`Recall = 99.9987%`, `Precision = 99.9922%`).
- **Tốc độ suy luận LightGBM:** Batch ~`0.00134 ms/flow`; đơn luồng C++ Booster `0.1232 ms/flow`.
- **Native TreeSHAP (`shap_feature_importance.csv`, 10k stratified) & Split Counts:**
  - `id.resp_p`: SHAP `1.8130` (`1,522` splits) | `proto`: SHAP `1.7338` (`87` splits) | `orig_ip_bytes`: SHAP `0.4972` (`203` splits) | `history`: SHAP `0.4791` (`180` splits) | `id.orig_p`: SHAP `0.0481` (`281` splits) | `duration`: SHAP `0.0317` (`207` splits) | `conn_state`: SHAP `0.0161` (`217` splits).

---

## 3. THỐNG KÊ CHI TIẾT DIỄN TẬP LIVE DEMO 3 BÊN (`demo_results_summary.json`)

Kết quả đo lường khách quan qua 3 vòng reset sạch Blacklist cho mỗi chế độ (`LightGBM Trực tiếp [pred==1]` vs `ML + IP-Blacklist [không L2]` vs `Hybrid-L2`, kèm đo trễ tách biệt Guardian AI EMA `0.56–0.63 ms` [dao động `0.33–0.63 ms`] và HTTP E2E `/api/inspect_flow` mean `9.72 ms`, `P95 = 26.67 ms`):

| Kịch Bản Diễn Tập | Số Luồng Gửi | ML Trực Tiếp (`pred==1`) | ML + IP-Blacklist (không L2) | Hybrid-L2 (ML + L2 + IP-Blacklist) | Đánh Giá Phòng Thủ |
|---|---|---|---|---|---|
| **0. Benign SmartHome Traffic** | 4 | 0 / 4 (**0.0%**) | 0 / 4 (**0.0%**) | 0 / 4 (**0.0%**) | **Hoàn hảo:** 0% Báo động giả (False Positive) ở cả 3 tầng |
| **1. Mirai Horizontal Port Scan (S0)** | 8 | 4 / 8 (**50.0%**) | 8 / 8 (**100.0%**) | 8 / 8 (**100.0%**) | ML bắt `4/8` luồng đầu; IP-Blacklist chặn thêm `4/8` luồng kế tiếp |
| **2. Telnet Credential Brute-Force** | 6 | 6 / 6 (**100.0%**) | 6 / 6 (**100.0%**) | 6 / 6 (**100.0%**) | **ML trực tiếp bắt trọn 100%** lưu lượng dò mật khẩu |
| **3. Torii C&C Reverse Shell** | 4 | 1 / 4 (**25.0%**) | 3 / 4 (**75.0%**) | 4 / 4 (**100.0%**) | ML bắt cổng `6667` (`1/4`), IP-Blacklist thêm `2/4`; **Hybrid-L2 bắt thêm cổng `4444` đầu tiên -> `4/4` (100%)** |
| **4. Hajime DDoS SYN Flood** | 10 | 10 / 10 (**100.0%**) | 10 / 10 (**100.0%**) | 10 / 10 (**100.0%**) | **ML trực tiếp bắt trọn 100%** đợt flood gói tin |
| **TỔNG LƯỢNG ĐỘC HẠI** | **28** | **21/28 (75.0%)** | **27/28 (96.4%)** | **28/28 (100.0%)** | Độ ổn định tuyệt đối qua cả 3 vòng reset sạch |

> **Công bố minh bạch về profile Torii demo:** Sự cải thiện ở mức hệ thống không L2 (`24/28 -> 27/28`) khi KHÔNG retrain hoàn toàn bắt nguồn từ việc sửa kịch bản Torii giả lập sang hành vi thực tế (`SF`, `ShADadFf`, phiên dài thay cho `S0`/1-gói mâu thuẫn), không phải mô hình ML tự mạnh lên; năng lực khoa học thật trên Torii vẫn đo qua OOD (`11/30` Deployed Overlap, `0/30` Strict OOD).
