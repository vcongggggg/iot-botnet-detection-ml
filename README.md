# IoT Botnet Detection & Classification System using Machine Learning (Stratosphere IoT-23 — Full 23 Scenarios)
> **Đồ án Cuối kỳ Học phần:** Kiểm thử Xâm nhập (Penetration Testing)  
> **Đơn vị đào tạo:** Khoa Công nghệ Thông tin — Trường Đại học Bách Khoa, Đại học Đà Nẵng  
> **Nhóm thực hiện:** Nhóm 4  
> - **Nguyễn Công Minh** — SĐT: `0825385889`  
> - **Ngô Văn Công** — SĐT: `0775745371`  
> **Nhánh hiện tại:** `feat/iot23-full-23-scenarios` (Phiên bản V2.2 — Toàn bộ 23/23 kịch bản Stratosphere IoT-23; nhánh Baseline 11 kịch bản được giữ nguyên vẹn tại `main` commit `7f86fa0`)  
> **Repository:** `https://github.com/vcongggggg/iot-botnet-detection-ml`

---

## 1. TỔNG QUAN ĐỀ TÀI (PHIÊN BẢN V2.2 — 23/23 KỊCH BẢN)

Hệ sinh thái Internet vạn vật (IoT) bùng nổ với hàng tỷ thiết bị camera IP, router thông minh, cảm biến công nghiệp nhưng thường có cấu hình phần cứng yếu và thiếu cơ chế bảo mật cơ bản (mật khẩu mặc định cứng, mở dịch vụ Telnet/SSH không mã hóa). Điều này biến thiết bị IoT thành mục tiêu lây nhiễm của các mạng máy tính ma (Botnet) như **Mirai**, **Hajime**, **Okiru** và **Torii**.

Trên nhánh `feat/iot23-full-23-scenarios`, đề tài nâng cấp hệ thống phòng vệ mạng cấp độ cổng biên (**AI NIDS/IPS**) lên **100% phổ 23/23 kịch bản của Stratosphere IoT-23** (`20` kịch bản mã độc + `3` Honeypot sạch):
1. **Dữ liệu 23 Kịch bản Streaming (Kịch bản B + Data Hygiene):** [build_23scenarios_dataset.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/build_23scenarios_dataset.py) đọc streaming trực tiếp từ tệp nén `iot_23_datasets_small.tar.gz` với trần **250.000 dòng/kịch bản lớn** (`3.452.765` luồng thô), áp dụng 1 quy tắc **Data Hygiene** minh bạch loại bỏ **274.073 dòng nhiễu xung đột nhãn** (TCP Port `23` trạng thái `S0` bị gán nhầm `Benign` trong `Capture-35-1` và `Capture-43-1`, giữ nguyên `Capture-33-1` để bảo toàn neo Benign cổng cao), thu được **3.178.692 luồng sạch**.
2. **Quy trình chuẩn chống Data Leakage & Xử lý Mất cân bằng (`20.5:1`):** Chia phân tầng **Stratified Train-Test Split 80/20** (`2.542.956` dòng Train: `95.34%` Malicious / `4.66%` Benign; `635.736` dòng Clean Test + lưu song song `690.553` dòng Raw Unfiltered Test). `OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)` (`proto=3`, `conn_state=13`, `history=185`) và `StandardScaler` (`scaler.mean_.shape == (9,)`) **chỉ được `fit` trên tập Train**. Giữ phân phối tự nhiên + Threshold Tuning cho mô hình Nhị phân, và dùng trọng số nghịch đảo tần suất cho Đa lớp 7 hành vi (`data_23s/imbalance_comparison.json`).
3. **Đối sánh 5 Thuật toán ML + Đa lớp 7 Hành vi (bổ sung `Okiru`):** LightGBM điều chuẩn (`n_estimators=250, max_depth=7, num_leaves=31, lr=0.08, colsample_bytree=0.7, reg_lambda=5.0`) triệt tiêu **0/50** báo nhầm ngẫu nhiên trên cổng HTTP `8088`, đạt **Accuracy 99.99% (99.9912%)**, **F1-Score 99.9954%**, **ROC-AUC 0.999998**, **PR-AUC 1.000000**, độ trễ đơn luồng C++ Booster **0.1819 ms/flow** (`p95 = 0.1874 ms`), kèm **Multiclass LightGBM (7 lớp)** đạt Macro F1 **98.59%** và Overall Accuracy **99.98%** (`Okiru` F1 `100.00%`, `Torii` Recall `6/6 = 100.00%`).
4. **Đánh giá Khoa học Nâng cao:** Native TreeSHAP (10k stratified), Stratified 50k Permutation Importance, True Retrain Ablation (`Drop Both Ports` giảm chỉ `-0.3236%` xuống `99.6718%`), Clean **5-Scenario LOSO OOD** (`Hakai`, `Muhstik`, `Mirai-Var`, `Torii`, `Okiru`) và đối chứng ngược trên tập Test cũ `1.14M` (`99.9863%` Acc, `99.9925%` F1) + 3 Honeypot (`99.23%` TNR).
5. **Hệ thống Giả lập Tấn công - Phòng thủ 3 Bên (Live 3-Tier Testbed + Hybrid-L2):**
   - **Bên 1 (`live_demo/attacker_botnet_console.py` — `:9090` / `red_team/blackbox_attacker.py` — `:9091`):** Phát động 5 kịch bản (Benign SmartHome, Mirai Port Scan, Telnet Brute-Force, Torii C&C, Hajime DDoS Flood). Console canonical đo số liệu `23/28 -> 27/28 -> 28/28` là cổng `9090`.
   - **Bên 2 (`live_demo/ai_nids_guardian_server.py` / `blue_team/guardian_soc.py` — `:5000`):** Nạp LightGBM Binary + Multiclass 7 lớp + **Hybrid-L2** (cổng C&C `4444/6667/8443` & Sliding Window `>= 5` port/60s), khóa IP tự động qua **IPS Auto-Block** và bảo vệ `/api/admin/*` bằng header `X-SOC-Token`.
   - **Bên 3 (`blue_team/iot_network_sensor.py` — HTTP `:8088` & Telnet `:2323`):** Camera `DUT-SmartCam-Pro-X1`, sinh telemetry sạch và thực thi chặn **Fail-Closed** (`403`/`503`).
   - **Zeek Bridge (`live_demo/live_pcap_bridge.py`):** Đọc `conn.log` thời gian thực (`--dry-run` / `tail -f`) đẩy vào `/api/inspect_flow`.

---

## 2. KIẾN TRÚC HỆ THỐNG VÀ DANH MỤC HÌNH ẢNH KHOA HỌC (300 DPI)

### 2.1. Biểu đồ & Sơ đồ chính trong `report_assets/` (29 hình 300 DPI)
- `fig1_system_architecture.png`: Kiến trúc tổng thể hệ thống phòng vệ AI NIDS 23 kịch bản và giả lập 3 bên (thiết kế SVG 300 DPI qua `scripts/generate_diagrams.py`).
- `fig1_2_ml_pipeline_steps.png`: Quy trình 6 bước thu thập 23 kịch bản, Data Hygiene, chia Stratified 80/20, trích xuất 12 đặc trưng & kiểm định đa chiều.
- `fig3_5_live_defense_flow.png`: Lưu đồ xử lý luồng mạng thời gian thực 4 bước trong AI Guardian (`:5000`) & cơ chế đóng an toàn Fail-Closed (`503`).
- `fig2_class_distribution.png`: Phân bố nhãn lớp Benign (`4,66%`) và Malicious (`95,34%`, tỷ lệ `20,5:1`) trên `3.178.692` luồng sạch.
- `fig3_conn_state_analysis.png`: Phân tích khám phá dữ liệu (EDA): Phân bố trạng thái kết nối Zeek (`S0`, `SF`...).
- `fig4_feature_importance.png`: Số lần chia nhánh theo đặc trưng trong LightGBM (`id.resp_p = 2,201`, `id.orig_p = 1,299`, `orig_ip_bytes = 663`, `duration = 643`, `history = 522`, `conn_state = 416`, `orig_pkts = 411`, `proto = 130`).
- `fig5_model_benchmark.png`: Biểu đồ đối sánh hiệu năng (Accuracy, Precision, Recall, F1) 5 mô hình ML trên `635.736` luồng Test.
- `fig6_confusion_matrix.png`: Ma trận nhầm lẫn của LightGBM trên `635.736` dòng Clean Test (`TN=29,579`, `FP=41`, `FN=15`, `TP=606,101`, `FPR=0.14%`).
- `fig7_traffic_asymmetry.png`: Phân tích bất đối xứng lưu lượng mạng (`orig_pkts` vs `resp_pkts`).
- `fig8_live_soc_simulation.png`: Kết quả thực nghiệm hệ thống giả lập 3 bên theo thời gian thực.
- `fig09_protocol_distribution.png` – `fig14_botnet_family_breakdown.png`: Phân bố giao thức, top cổng đích, thời lượng, dung lượng byte, số gói tin và cơ cấu 23 kịch bản (gồm `Okiru`).
- `fig15_roc_curves.png`: Đường cong ROC và ROC-AUC / PR-AUC 5 mô hình ML trên Full `635,736` Clean Test (`LightGBM = 0.999998 / 1.000000`, `XGBoost = 0.999955 / 0.999998`, `Random Forest = 0.999920 / 0.999996`, `Decision Tree = 0.999592 / 0.999967`, `Logistic Regression = 0.962827 / 0.997111`).
- `fig16_time_comparison.png`: Đối sánh thời gian huấn luyện (`Train_Time_s`) và thời gian suy luận (`Inference_Time_s`) 5 mô hình ML.
- `fig17_correlation_mi_eda.png`: Ma trận tương quan Pearson 9 đặc trưng số học và Mutual Information Score trên mẫu phân tầng `100,000` luồng Train.
- `fig18_port_connstate_heatmap.png`: Heatmap Tỷ lệ độc hại theo `id.resp_p` x `conn_state` trên toàn bộ `635,736` dòng Test (chứng minh **S0 Benign thật = 84.21%** do UDP 53/123, bác bỏ lọc tĩnh bằng S0).
- `fig19_attack_class_profiles.png`: Hồ sơ 7 lớp hành vi (gồm `Okiru`) trên toàn bộ `2.54M` luồng Train (thang `symlog`).
- `fig20_missing_pattern_eda.png`: Phân tích độ phức tạp dữ liệu khuyết/không xác định trên `2.54M` luồng Train.
- `fig21_scenario_sublabel_matrix.png`: Ma trận `23 scenario_tag x detailed-label` trên toàn bộ `3,178,692` bản ghi sạch.
- `fig22_threshold_tuning_pr.png`: Đường cong đánh đổi ngưỡng (`0.01` – `0.95`) trên `100,000` mẫu validation phân tầng.
- `fig23_loso_ood_matrix.png`: Ma trận kết quả Clean **5-Scenario LOSO OOD** (`Hakai`, `Muhstik`, `Mirai-Var`, `Torii`, `Okiru`) trên Fixed `26,599` Benign Hold-out Pool.
- `fig24_shap_summary.png`: Xếp hạng Mean Absolute SHAP Value (`|SHAP|`) bằng Native TreeSHAP trên `10,000` mẫu Test phân tầng (`id.resp_p = 1.3935`, `id.orig_p = 0.9372`, `proto = 0.6827`, `orig_ip_bytes = 0.5416`).
- `figure_multiclass_confusion_matrix.png`, `figure_ablation_study.png`, `figure_ood_pr_roc_curve.png`: Các biểu đồ đánh giá nâng cao cho Báo cáo & Slide.

### 2.2. Hình ảnh trình chiếu trong `figures_slide/` (7 ảnh + `MANIFEST.md`)
- `demo_scenarios.png`, `per_family_recall.png`, `ood_results.png`, `ablation.png`, `dashboard_demo.png`, `attacker_console.png`, `victim_portal.png`.

---

## 3. KẾT QUẢ ĐỐI SÁNH 5 MÔ HÌNH MACHINE LEARNING (FULL 635,736 CLEAN TEST SET)

Số liệu chuẩn từ [benchmark_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/benchmark_results.csv) và [roc_auc_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/roc_auc_results.csv) (huấn luyện trên `2,542,956` dòng, kiểm thử trên `635,736` dòng sạch):

| TT | Mô hình Học máy | Accuracy | Precision | Recall | F1-Score | ROC-AUC | PR-AUC | Train (s) | Infer (s) | Đánh giá Kỹ thuật |
| :-: | :--- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :--- |
| 1 | **Logistic Regression** (`max_iter=200`) | `99.25%` | `99.37%` | `99.85%` | `99.61%` | `0.962827` | `0.997111` | `23.78s` | `0.108s` | Tuyến tính, FPR cao (`12.96%`, FP=`3,840`) |
| 2 | **Decision Tree** (`max_depth=12`) | `99.84%` | `99.84%` | `99.99%` | `99.92%` | `0.999592` | `0.999967` | `17.81s` | `0.103s` | FPR còn `3.31%` (`FP=980`), cây đơn kém khái quát |
| 3 | **Random Forest** (`n_est=25, depth=12`) | `99.75%` | `99.74%` | `100.00%` | `99.87%` | `0.999920` | `0.999996` | `51.45s` | `2.458s` | FPR `5.24%` (`FP=1,551`), train chậm nhất |
| 4 | **XGBoost** (`n_est=100, depth=6, lr=0.1`) | `99.97%` | `99.98%` | `99.99%` | `99.99%` | `0.999955` | `0.999998` | `34.95s` | `1.535s` | Hiệu năng cao, FPR `0.49%` (`FP=144`) |
| 5 | **LightGBM (Đề xuất)** (`250 cây, depth=7, colsample=0.7, reg_lambda=5.0`) | **`99.99%`** | **`99.99%`** | **`100.00%`** | **`99.9954%`** | **`0.999998`** | **`1.000000`** | **`45.24s`** | `19.485s` | **F1/ROC/PR-AUC cao nhất, FPR thấp nhất (`0.14%`), chống học vẹt cổng `8088` (`0/50`)** |

### Kết quả chi tiết trên 635.736 dòng Test sạch & Live Demo:
- **True Positives (TP):** `606,101 / 606,116` luồng độc hại được phát hiện (Recall = **`99.9975%`**, Precision = **`99.9932%`**, **FN = 15** luồng).
- **True Negatives (TN):** `29,579 / 29,620` luồng hợp lệ được phân loại đúng (**FP = 41** luồng, FPR = **`0.14%`** (`0.1384%`), TNR = **`99.86%`**).
- **Độ trễ suy luận đơn luồng C++ Booster (`num_threads=1`):** **`0.1819 ms/luồng`** (`P95 = 0.1874 ms`, đo 1.000 lần tại `data_23s/evaluation_23s_summary.json`; < ngưỡng `0.5 ms` trong `test_quick_audit.py`). Batch 635k dòng mất `19.485s` (`~0.03065 ms/luồng`).
- **Hiệu năng Live 3-Tier Demo (3 vòng reset Blacklist sạch — `demo_results_summary.json`):**
  - Guardian AI EMA: **`0.23–0.26 ms/luồng`**, HTTP End-to-End `/api/inspect_flow` mean **`5.971 ms`** (`P95 = 16.254 ms`).
  - **ML trực tiếp (LightGBM, `pred==1`):** Bắt **`23/28 (82.14%)`** (`Benign 0/4 = 0.0% FP`, `Mirai Scan 6/8 = 75.0%`, `Telnet Brute-Force 6/6 = 100.0%`, `Torii C&C 1/4 = 25.0%`, `Hajime DDoS 10/10 = 100.0%`).
  - **Hệ thống (`ML + IP-Blacklist`, không L2):** Chặn **`27/28 (96.4%)`** (`23` ML + `4` luồng bị chặn thêm qua IP-Blacklist gồm `2` Mirai + `2` Torii; `Torii C&C: 3/4 = 75.0%`), `0/4 (0.0% FP)` trên Benign.
  - **Hệ thống Hybrid-L2:** Chặn **`28/28 (100.0%)`** (`23` ML + `1` L2-only trên luồng Torii cổng `4444` đầu tiên + `4` IP-Blacklist; `Torii C&C: 4/4 = 100.0%`), `0/4 (0.0% FP)` trên Benign.

---

## 4. HƯỚNG DẪN CHẠY NHANH KIỂM ĐỊNH, DEMO & ROLLBACK

### 4.1. Lệnh Kiểm định Nhanh cho Reviewer / Auditor Agent:
```powershell
python test_quick_audit.py
python -m pytest tests/test_nids_full_suite.py tests/test_blue_red_separation.py -v --junitxml=tests/pytest_results.xml
python scripts/verify_report_numbers.py --check-git-clean
```

### 4.2. Khởi chạy Hệ thống Demo Blue Team & Red Team (1 Máy hoặc 2 Máy Windows):
```powershell
# Cửa sổ 1 — Blue Team (Admin SOC :5000 Loopback + Inline IoT Sensor :8088 / Telnet :2323):
$env:SOC_ADMIN_TOKEN = "nhom4-soc-2026"
.\blue_team\start_blue_team.bat

# Cửa sổ 2 — Red Team Black-Box Console (:9091, bảo vệ /api/launch bằng RED_CONSOLE_TOKEN):
$env:RED_CONSOLE_TOKEN = "red-token-2026"
.\red_team\start_red_team.bat
```
- Trở về nhánh Baseline 11 kịch bản đã nghiệm thu (`7f86fa0`, giữ nguyên `train_set.csv`/`test_set.csv`): `git checkout main`.
- Xem chi tiết hướng dẫn Demo và Q&A tại [HUONG_DAN_DEMO_VA_BAO_VE.md](HUONG_DAN_DEMO_VA_BAO_VE.md) và báo cáo kỹ thuật V2 tại [BAO_CAO_23_KICH_BAN_V2.md](BAO_CAO_23_KICH_BAN_V2.md).

---

## 5. CẤU TRÚC THƯ MỤC DỰ ÁN

```text
├── train_pipeline.py                            # Pipeline huấn luyện chống rò rỉ (hỗ trợ --dataset-mode 23s / 11s)
├── nids_encoders.py                             # Helper đóng gói OrdinalEncoder, load_active_split & LightGBM specs
├── test_quick_audit.py                          # Script tự động audit toàn bộ hệ thống & đo latency C++ Booster
├── Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx     # Báo cáo Word chuẩn PBL6 ĐHBK-ĐHĐN
├── Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.pdf      # Bản xuất PDF Báo cáo (55 trang)
├── Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx  # Slide PowerPoint Widescreen 16:9 (14 slides)
├── Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pdf   # Bản xuất PDF của bộ Slide (14 trang)
├── BAO_CAO_23_KICH_BAN_V2.md                    # Báo cáo V2: 23 kịch bản, Data Hygiene, Port 8088 & Lệch dữ liệu 20.5:1
├── BAO_CAO_DANH_GIA_NANG_CAO_OOD_ABLATION.md    # Báo cáo Multiclass 7 lớp, Ablation, SHAP & 5-Scenario LOSO OOD
├── TONG_QUAN_PROJECT_VA_PIPELINE_IOT_NIDS.md    # Tài liệu kiến trúc toàn trình (Bước 1 -> Bước 8)
├── HUONG_DAN_DEMO_VA_BAO_VE.md                  # Sổ tay Demo 3 bên & Kịch bản trả lời phản biện
├── AUDIT_CHECKLIST.md                           # Hướng dẫn và tiêu chí kiểm toán cho Auditor Agent
├── KICH_BAN_THUYET_TRINH_IOT_NIDS.md            # Kịch bản thuyết trình từng slide (Slide 1 -> 14) & Q&A
├── data_23s/                                    # Metadata kiểm toán 23 kịch bản (hygiene_audit, inventory, imbalance, summary)
├── benchmark_results.csv                        # Kết quả benchmark định lượng 5 mô hình (635,736 Clean Test)
├── roc_auc_results.csv                          # Kết quả ROC-AUC & PR-AUC của 5 mô hình (635,736 Clean Test)
├── multiclass_evaluation_results.csv            # Kết quả Per-Family Binary & Multiclass 7-class (gồm Okiru)
├── ablation_study_results.csv                   # Kết quả True Retrain Ablation Study
├── permutation_importance_results.csv           # Kết quả Stratified 50k Permutation Importance
├── shap_feature_importance.csv                  # Kết quả Native TreeSHAP (10k stratified test)
├── ood_evaluation_results.csv                   # Kết quả Clean 5-Scenario LOSO OOD & Torii Raw
├── demo_results_summary.json                    # Số liệu đo đạc Live Demo 3 bên (23/28 -> 28/28 & E2E latency)
├── iot_nids_bundle.joblib                       # Model LightGBM Binary (23 kịch bản) kèm Encoders/Scaler(9,)
├── iot_nids_multiclass_bundle.joblib            # Model LightGBM Multiclass 7 lớp hành vi (có Okiru)
├── scripts/
│   ├── build_23scenarios_dataset.py             # Đọc streaming 23/23 kịch bản + Data Hygiene (3.178M dòng sạch)
│   ├── evaluate_23s_full.py                     # Đánh giá tổng hợp 23s, kiểm tra chéo Legacy 1.14M, 3 Honeypot & bài toán lệch 20.5:1
│   ├── build_combined_dataset.py / split_iot23.py # Script tái lập tập 11 kịch bản V1 (giữ nguyên cho nhánh main)
│   ├── compute_roc.py / evaluate_multiclass.py / evaluate_ablation.py / evaluate_ood.py / evaluate_shap.py
│   ├── generate_core_figures.py / generate_diagrams.py / generate_eda_figures.py / generate_benchmark_figures.py / generate_advanced_eda.py
│   ├── generate_fig4.py / generate_fig6.py / generate_slide_figures_task2.py / run_demo_and_capture.py
│   ├── build_full_docx_report.py / build_full_pptx_slides.py / verify_report_numbers.py
├── report_assets/                               # 29 biểu đồ & sơ đồ khoa học chuẩn in ấn 300 DPI
├── figures_slide/                               # 7 hình ảnh/biểu đồ slide thực tế + MANIFEST.md
├── live_demo/                                   # Hệ thống Giả lập 3 Phân hệ, SSRF Guard & Zeek Bridge
├── blue_team/                                   # Module Máy 1: Guardian Loopback (:5000) + Real TCP/UDP Sensor (:8088/:2323)
└── red_team/                                    # Module Máy 2: 100% Standalone Strict Black-Box (:9091)
```

---

## 6. TÀI LIỆU THAM KHẢO CHÍNH THỐNG
[1] S. Garcia, A. Parmisano, and M. J. Erquiaga, "IoT-23: A labeled dataset with malicious and benign IoT network traffic," Stratosphere Laboratory, CTU in Prague, 2020.  
[2] M. Antonakakis et al., "Understanding the Mirai Botnet," USENIX Security 17, pp. 1093–1110, 2017.  
[3] G. Ke et al., "LightGBM: A Highly Efficient Gradient Boosting Decision Tree," NeurIPS 30, pp. 3146–3154, 2017.  
[4] T. Chen and C. Guestrin, "XGBoost: A Scalable Tree Boosting System," ACM KDD '16, pp. 785–794, 2016.  
[5] S. Edwards and I. Profetis, "Hajime: Analysis of a decentralized internet worm for IoT devices," Rapidity Networks, 2016.  
[6] J. Kroustek, V. Iliushin, A. Shirokova, J. Neduchal, and M. Hron, "Torii botnet - Not another Mirai variant," Avast Blog, Sept. 2018. https://blog.avast.com/new-torii-botnet-threat-research  
[7] V. Paxson, "Bro: A system for detecting network intruders in real-time," Computer Networks, vol. 31, pp. 2435–2463, 1999.  
[8] L. Breiman, "Random Forests," Machine Learning, vol. 45, no. 1, pp. 5–32, 2001.  
[9] Y. Meidan et al., "N-BaIoT: Network-Based Detection of IoT Botnet Attacks Using Deep Autoencoders," IEEE Pervasive Computing, 2018.  
[10] N. Koroniotis et al., "Towards the development of realistic botnet dataset in the Internet of Things: Bot-IoT dataset," FGCS, 2019.
