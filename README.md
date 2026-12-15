# IoT Botnet Detection & Classification System using Machine Learning (Stratosphere IoT-23)
> **Đồ án Cuối kỳ Học phần:** Kiểm thử Xâm nhập (Penetration Testing)  
> **Đơn vị đào tạo:** Khoa Công nghệ Thông tin — Trường Đại học Bách Khoa, Đại học Đà Nẵng  
> **Nhóm thực hiện:** Nhóm 4  
> - **Nguyễn Công Minh** — SĐT: `0825385889`  
> - **Ngô Văn Công** — SĐT: `0775745371`  
> **Repository:** `https://github.com/vcongggggg/iot-botnet-detection-ml`  

---

## 1. TỔNG QUAN ĐỀ TÀI

Hệ sinh thái Internet vạn vật (IoT) bùng nổ với hàng tỷ thiết bị camera IP, router thông minh, cảm biến công nghiệp nhưng thường có cấu hình phần cứng yếu và thiếu hụt cơ chế bảo mật cơ bản (mật khẩu mặc định cứng, mở dịch vụ Telnet/SSH không mã hóa). Điều này biến các thiết bị IoT thành mục tiêu lây nhiễm hàng đầu của các mạng máy tính ma (Botnet) nguy hiểm như **Mirai**, **Hajime**, và **Torii**.

Đề tài này xây dựng giải pháp phòng vệ mạng cấp độ cổng biên (**AI NIDS/IPS**):
1. **Huấn luyện & Đánh giá trên 100% dữ liệu lớn (Big Data ML):** Xử lý toàn bộ **5.696.295 bản ghi** luồng mạng Zeek Conn-Log của bộ dữ liệu quốc tế **Stratosphere IoT-23** (Đại học Kỹ thuật Séc - CTU), có script tái lập từ raw `.labeled` logs (`scripts/build_combined_dataset.py`).
2. **Quy trình chuẩn chống Data Leakage:** Áp dụng chia tách phân tầng **Stratified Train-Test Split 80/20** (`4.557.036` dòng Train / `1.139.259` dòng Test độc lập). `OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)` và `StandardScaler` (`scaler.mean_.shape == (9,)`) **chỉ được `fit` trên tập Train** và `transform` sang tập Test.
3. **Thực nghiệm đối sánh 5 thuật toán Machine Learning + Đa lớp 6 hành vi:** Logistic Regression, Decision Tree, Random Forest, XGBoost và **LightGBM** (đạt **Accuracy 99.99%**, **F1-Score 99.9955%**, **ROC-AUC 0.999992**, **PR-AUC 0.999999**, độ trễ batch ~`0.00134 ms/flow`, đơn luồng C++ Booster `0.0906 ms/flow` — trung bình 1.000 lần đo trong Notebook `02_IoT23_Model_Evaluation_and_Testing.ipynb`), kèm mô hình **Multiclass LightGBM (6 lớp)** đạt Macro F1 `97.95%` và Overall Accuracy `99.94%`.
4. **Đánh giá Khoa học Nâng cao (Explainability, True Retrain Ablation & Clean LOSO OOD):** Giải thích bằng **Native TreeSHAP** (10k stratified), **Stratified 50k Permutation Importance**, **True Retrain Ablation** và **Clean 4-Scenario LOSO OOD** (`ood_evaluation_results.csv`).
5. **Hệ thống Giả lập Tấn công - Phòng thủ 3 Bên Thời gian thực (Live 3-Tier Testbed + Hybrid-L2):**
   - **Bên 1: Kẻ tấn công (Red Team Botnet Console - Cổng 9090):** Phát động 5 kịch bản (Benign SmartHome, Mirai Port Scan, Telnet Brute-Force, Torii C&C, Hajime DDoS Flood) hoặc dùng công cụ Kali Linux (`nmap`, `hydra`, `hping3`).
   - **Lưu ý cổng console (ponytail round-2 #7):** console canonical cho demo 3 bên là `live_demo/attacker_botnet_console.py` (cổng **9090**); các số đã công bố **21/28 (ML-direct), 27/28 (hệ thống), 28/28 (Hybrid)** đều đo bằng console này. Console Black-Box `red_team/blackbox_attacker.py` chạy ở cổng **9091**.
   - **Bên 2: Trạm gác AI NIDS (Admin SOC Dashboard - Cổng 5000):** Tích hợp LightGBM Binary + Multiclass 6 lớp + **Hybrid-L2** (C&C port `4444/6667/8443` & Sliding Window `>= 5` port/60s), tự động khóa IP qua **IPS Auto-Block** và bảo vệ endpoint `/api/admin/*` bằng header `X-SOC-Token`.
   - **Bên 3: Thiết bị IoT Nạn nhân (Victim Smart Camera - Cổng 8088 & Telnet 2323):** Giả lập camera `DUT-SmartCam-Pro-X1`, sinh lưu lượng hợp lệ và thực thi chặn **Fail-Closed** (HTTP 403/503).
   - **Zeek Real-time Bridge (`live_demo/live_pcap_bridge.py`):** Cầu nối đọc luồng `conn.log` (`tail -f` / `--dry-run`) đẩy thẳng vào `/api/inspect_flow`.

---

## 2. KIẾN TRÚC HỆ THỐNG VÀ DANH MỤC HÌNH ẢNH KHOA HỌC (300 DPI)

### 2.1. Biểu đồ chính trong `report_assets/` (27 hình 300 DPI)
- `fig1_system_architecture.png`: Kiến trúc tổng thể hệ thống phòng vệ AI NIDS và giả lập 3 bên.
- `fig2_class_distribution.png`: Phân bố nhãn lớp Benign (`8,74%`) và Malicious (`91,26%`) trên `5.696.295` bản ghi.
- `fig3_conn_state_analysis.png`: Phân tích khám phá dữ liệu (EDA): Phân bố trạng thái kết nối Zeek (`S0`, `SF`...).
- `fig4_feature_importance.png`: Mức độ đóng góp đặc trưng theo Split Count trong LightGBM (`id.resp_p = 1,522`, `id.orig_p = 281`, `conn_state = 217`, `duration = 207`, `orig_ip_bytes = 203`, `history = 180`, `proto = 87`).
- `fig5_model_benchmark.png`: Biểu đồ đối sánh hiệu năng (Accuracy, Precision, Recall, F1) 5 mô hình ML.
- `fig6_confusion_matrix.png`: Ma trận nhầm lẫn của LightGBM trên `1.139.259` dòng kiểm thử độc lập (`TN=99,511`, `FP=81`, `FN=13`, `TP=1,039,654`, `FPR=0.08%`).
- `fig7_traffic_asymmetry.png`: Phân tích bất đối xứng lưu lượng mạng (`orig_pkts` vs `resp_pkts`).
- `fig8_live_soc_simulation.png`: Kết quả thực nghiệm hệ thống giả lập 3 bên theo thời gian thực.
- `fig09_protocol_distribution.png` – `fig14_botnet_family_breakdown.png`: Phân bố giao thức, top cổng đích, thời lượng, dung lượng byte, số gói tin và cơ cấu họ Botnet.
- `fig15_roc_curves.png`: Đường cong ROC và chỉ số ROC-AUC / PR-AUC đối sánh thực tế cả 5 mô hình ML trên Full `1,139,259` Test Set (`LightGBM = 0.999992 / 0.999999`, `Random Forest = 0.999969 / 0.999997`, `XGBoost = 0.999949 / 0.999995`, `Decision Tree = 0.999772 / 0.999956`, `Logistic Regression = 0.992799 / 0.998782`).
- `fig16_time_comparison.png`: Đối sánh thời gian huấn luyện (`Train_Time_s`) và thời gian suy luận (`Inference_Time_s`) 5 mô hình ML.
- `fig17_correlation_mi_eda.png`: Ma trận tương quan Pearson 9 đặc trưng số học và Mutual Information Score trên mẫu phân tầng `100,000` luồng Train.
- `fig18_port_connstate_heatmap.png`: Heatmap Tỷ lệ độc hại theo `id.resp_p` x `conn_state` trên toàn bộ `1,139,259` dòng Test (chứng minh **S0 Benign thật = 90.87%** do UDP 53/123 timeout, bác bỏ việc lọc tĩnh bằng S0).
- `fig19_attack_class_profiles.png`: Hồ sơ 6 lớp hành vi trên toàn bộ `4.55M` luồng Train (thang `symlog`).
- `fig20_missing_pattern_eda.png`: Tỷ lệ giá trị khuyết `'-'` trên toàn bộ `4.55M` luồng Train (`service`, `local_orig`, `local_resp` khuyết >99% nên bị loại bỏ).
- `fig21_scenario_sublabel_matrix.png`: Ma trận `11 scenario_tag x 11 detailed-label` trên toàn bộ `5,696,295` bản ghi.
- `fig22_threshold_tuning_pr.png`: Đường cong đánh đổi ngưỡng (`0.01` – `0.95`, bao phủ vùng `< 0.047`) trên `100,000` mẫu validation phân tầng (*validation split lấy từ train (in-sample với deployed bundle)*).
- `fig23_loso_ood_matrix.png`: Ma trận kết quả Clean 4-Scenario LOSO OOD (`Hakai`, `Muhstik`, `Mirai-Var`, `Torii`) trên Fixed `50,000` Benign Hold-out Pool.
- `fig24_shap_summary.png`: Xếp hạng Mean Absolute SHAP Value (`|SHAP|`) bằng Native TreeSHAP trên `10,000` mẫu Test phân tầng.
- `figure_multiclass_confusion_matrix.png`, `figure_ablation_study.png`, `figure_ood_pr_roc_curve.png`: Các biểu đồ đánh giá nâng cao cho Báo cáo & Slide.

### 2.2. Hình ảnh trình chiếu trong `figures_slide/` (7 ảnh + `MANIFEST.md`)
- `demo_scenarios.png`, `per_family_recall.png`, `ood_results.png`, `ablation.png`, `dashboard_demo.png`, `attacker_console.png`, `victim_portal.png`.

---

## 3. KẾT QUẢ ĐỐI SÁNH 5 MÔ HÌNH MACHINE LEARNING (FULL 1,139,259 TEST SET)

Số liệu chuẩn từ `benchmark_results.csv` và `roc_auc_results.csv` (huấn luyện trên `4,557,036` dòng, kiểm thử trên toàn bộ `1,139,259` dòng):

| TT | Mô hình Học máy | Accuracy | Precision | Recall | F1-Score | ROC-AUC | PR-AUC | Train (s) | Infer (s) | Đánh giá Kỹ thuật |
| :-: | :--- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :--- |
| 1 | **Logistic Regression** (`max_iter=200`) | `98.85%` | `99.30%` | `99.44%` | `99.37%` | `0.992799` | `0.998782` | `77.98s` | `0.091s` | Tuyến tính, bỏ sót luồng C&C phi tuyến |
| 2 | **Decision Tree** (`max_depth=12`) | `99.99%` | `99.99%` | `100.00%` | `99.9959%` | `0.999772` | `0.999956` | `55.93s` | `0.140s` | Độ chính xác rất cao nhưng cây đơn dễ Overfit |
| 3 | **Random Forest** (`n_est=25, depth=12`) | `99.89%` | `99.89%` | `100.00%` | `99.94%` | `0.999969` | `0.999997` | `70.61s` | `0.662s` | Ổn định nhưng thời gian huấn luyện chậm |
| 4 | **XGBoost** (`n_est=100, depth=6, lr=0.1`) | `99.98%` | `99.98%` | `100.00%` | `99.99%` | `0.999949` | `0.999995` | `27.58s` | `1.009s` | Hiệu năng cao, tốc độ huấn luyện khá nhanh |
| 5 | **LightGBM (Đề xuất)** (`n_est=100, depth=6, lr=0.1`) | **`99.99%`** | **`99.99%`** | **`100.00%`** | **`99.9955%`** | **`0.999992`** | **`0.999999`** | **`20.30s`** | **`1.525s`** | **Train nhanh nhất (20.30s), ROC/PR-AUC cao nhất, chống quá khớp vượt trội** |

### Kết quả chi tiết trên 1.139.259 dòng Test độc lập & Live Demo:
- **True Positives (TP):** `1,039,654 / 1,039,667` luồng độc hại được phát hiện (Recall = **`99.9987%`**, Precision = **`99.9922%`**, **FN = 13** luồng).
- **True Negatives (TN):** `99,511 / 99,592` luồng hợp lệ được phân loại đúng (**FP = 81** luồng, FPR = **`0.08%`**, TNR = **`99.92%`**).
- **Tốc độ suy luận (Inference Latency):**
  - Đo batch trên `1,139,259` dòng test: `1.525s` (~**`0.00134 ms/luồng`**).
  - Đo đơn luồng qua **C++ Booster API (`num_threads=1`)**: **`0.0906 ms/luồng`** (trung bình 1.000 lần đo trong `notebooks/02_IoT23_Model_Evaluation_and_Testing.ipynb`; < ngưỡng `0.5 ms` trong `test_quick_audit.py`).
  - Thực chiến qua Guardian Live Server (`demo_results_summary.json`): Guardian AI EMA **`0.56–0.63 ms/luồng`**, HTTP End-to-End `/api/inspect_flow` mean **`9.72 ms`** (P95 **`26.67 ms`**).
- **Hiệu năng Live 3-Tier Demo (3 vòng reset Blacklist sạch — `demo_results_summary.json`):**
  - **ML trực tiếp (LightGBM, `pred==1`):** Bắt **`21/28 (75.0%)`** (`Benign 0/4 = 0.0% FP`, `Mirai Scan 4/8 = 50.0%`, `Telnet Brute-Force 6/6 = 100.0%`, `Torii C&C 1/4 = 25.0%` tại cổng `6667`, `Hajime DDoS 10/10 = 100.0%`).
  - **Hệ thống (`ML + IP-Blacklist`, không L2):** Chặn **`27/28 (96.4%)`** (`21` ML + `6` luồng bị chặn thêm qua IP-Blacklist gồm `4` Mirai + `2` Torii sau luồng đầu tiên; `Torii C&C: 3/4 = 75.0%`), `0/4 (0.0% FP)` trên Benign.
  - **Hệ thống Hybrid-L2:** Chặn **`28/28 (100.0%)`** (`21` ML + `1` L2-only trên luồng Torii cổng `4444` đầu tiên + `6` IP-Blacklist; `Torii C&C: 4/4 = 100.0%`), `0/4 (0.0% FP)` trên Benign.
  - *Công bố minh bạch về profile Torii demo:* Việc mức hệ thống không L2 cải thiện `24/28 -> 27/28` khi KHÔNG retrain hoàn toàn do sửa kịch bản Torii giả lập sang hành vi thực tế (`SF`, `ShADadFf`, phiên dài thay cho `S0`/1-gói mâu thuẫn), không phải mô hình ML tự mạnh lên; năng lực khoa học thật trên Torii vẫn đo qua OOD (`11/30` Deployed Overlap, `0/30` Strict OOD).

---

## 4. HƯỚNG DẪN CHẠY NHANH KIỂM ĐỊNH & DEMO

### 4.1. Lệnh Kiểm định Nhanh cho Reviewer / Auditor Agent:
```bash
python test_quick_audit.py
```
Lệnh này kiểm tra toàn bộ artifact, metadata nguồn gốc huấn luyện (`scaler.mean_.shape == (9,)`), single-flow latency (`< 0.5 ms` trên C++ Booster), và kiểm thử mù trên `sample_test_data/sample_test_flows_5000.csv`. Chạy đầy đủ bộ kiểm thử tự động **36/36 PyTest** (`29` full-suite + `7` tách Blue/Red) bằng: `python -m pytest tests/test_nids_full_suite.py tests/test_blue_red_separation.py -v`.

### 4.2. Khởi chạy Hệ thống Demo Blue Team & Red Team (1 Máy hoặc 2 Máy Windows):
Mở 2 cửa sổ PowerShell tại thư mục gốc dự án:
```powershell
# Cửa sổ 1 — Blue Team (Admin SOC :5000 Loopback + Inline IoT Sensor :8088 / Telnet :2323):
$env:SOC_ADMIN_TOKEN = "nhom4-soc-2026"
.\blue_team\start_blue_team.bat

# Cửa sổ 2 — Red Team Black-Box Console (:9091, bảo vệ /api/launch bằng RED_CONSOLE_TOKEN):
$env:RED_CONSOLE_TOKEN = "red-token-2026"
.\red_team\start_red_team.bat
```
Hệ thống tự động bật các dịch vụ và mở 3 tab trình duyệt:
1. **Admin SOC Dashboard (`:5000`, loopback-only):** `http://127.0.0.1:5000`
2. **Inline IoT Sensor & Victim Portal (`:8088` & Telnet `:2323`):** `http://127.0.0.1:8088`
3. **Red Team Black-Box Console (`:9091`):** `http://127.0.0.1:9091` *(console canonical đo số liệu `21/28 -> 28/28` là `live_demo/attacker_botnet_console.py` trên cổng `:9090`)*

Xem chi tiết kịch bản 4 bước bảo vệ, cách chạy 2 laptop qua LAN/Wi-Fi, và **chế độ tách 2 module độc lập Strict Black-Box (`blue_team/` vs `red_team/`)** tại: [HUONG_DAN_DEMO_VA_BAO_VE.md](HUONG_DAN_DEMO_VA_BAO_VE.md).

### 4.3. Chế độ Tách 2 Module Độc Lập (2 Máy Strict Black-Box):
- **Máy 1 (`blue_team/`):** `blue_team/start_blue_team.bat` chạy Guardian SOC cô lập trên `127.0.0.1:5000` và Inline TCP/UDP Sensor trên `0.0.0.0` (HTTP `:8088`, Telnet `:2323`, cảm biến `:2222/:5555/:7547/:8080/:37215/:4444/:6667/:8443` & UDP `:1230`).
- **Máy 2 (`red_team/`):** Copy độc lập thư mục `red_team/` (100% Python stdlib, zero dependency), thiết lập `$env:RED_CONSOLE_TOKEN` và chạy `red_team/start_red_team.bat` (cổng `:9091`) để tấn công TCP/HTTP thật kiểu Black-Box vào IP Máy 1.

---

## 5. CẤU TRÚC THƯ MỤC DỰ ÁN

```text
├── train_pipeline.py                            # Pipeline huấn luyện chống rò rỉ (Train 5 ML + Binary & Multiclass bundles)
├── nids_encoders.py                             # Helper đóng gói OrdinalEncoder an toàn
├── test_quick_audit.py                          # Script tự động audit toàn bộ hệ thống & đo latency C++ Booster
├── Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx     # Báo cáo Word chuẩn 100% FORM_BAOCAO.pptx
├── Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx  # Slide PowerPoint Widescreen 16:9 (14 slides)
├── Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pdf   # Bản xuất PDF chất lượng cao của bộ Slide
├── BAO_CAO_DANH_GIA_NANG_CAO_OOD_ABLATION.md    # Báo cáo Multiclass, True Retrain Ablation, SHAP & 4-Scenario LOSO OOD
├── HUONG_DAN_DEMO_VA_BAO_VE.md                  # Sổ tay Demo 3 bên & Kịch bản trả lời phản biện
├── AUDIT_CHECKLIST.md                           # Hướng dẫn và tiêu chí kiểm toán cho Auditor Agent
├── benchmark_results.csv                        # Kết quả benchmark định lượng 5 mô hình (Full 1,139,259 Test)
├── roc_auc_results.csv                          # Kết quả ROC-AUC & PR-AUC của 5 mô hình (Full 1,139,259 Test)
├── multiclass_evaluation_results.csv            # Kết quả Per-Family Binary & Multiclass 6-class
├── ablation_study_results.csv                   # Kết quả True Retrain Ablation Study
├── permutation_importance_results.csv           # Kết quả Stratified 50k Permutation Importance
├── shap_feature_importance.csv                  # Kết quả Native TreeSHAP (10k stratified test)
├── ood_evaluation_results.csv                   # Kết quả Clean 4-Scenario LOSO OOD & Torii Raw
├── demo_results_summary.json                    # Số liệu đo đạc Live Demo 3 bên (ML-Only vs Hybrid-L2 & E2E latency)
├── iot_nids_bundle.joblib                       # Model LightGBM Binary đóng gói kèm Encoders/Scaler(9,)
├── iot_nids_multiclass_bundle.joblib            # Model LightGBM Multiclass 6 lớp hành vi
├── KICH_BAN_THUYET_TRINH_IOT_NIDS.md            # Kịch bản thuyết trình từng slide (Slide 1 -> 14) & Q&A
├── scripts/                                     # Các script tái lập dữ liệu, đánh giá nâng cao & vẽ biểu đồ 300 DPI
│   ├── build_combined_dataset.py                # Tái lập IoT23_Diverse_Combined_1GB.csv từ 11 file .labeled gốc
│   ├── split_iot23.py                           # Phân chia Temporal / Stratified 80/20 từ dữ liệu gốc
│   ├── sample_test_flows.py                     # Trích xuất 5.000 luồng test kiểm thử mù (stratified toàn tệp)
│   ├── compute_roc.py                           # Tính toán ROC/PR-AUC và vẽ fig15
│   ├── evaluate_multiclass.py                   # Đánh giá Per-Family & Multiclass 6 lớp
│   ├── evaluate_ablation.py                     # True Retrain Ablation & Stratified 50k Permutation Importance
│   ├── evaluate_ood.py                          # Clean 4-Scenario LOSO OOD & Torii Raw
│   ├── evaluate_shap.py                         # Native TreeSHAP (10k stratified) & vẽ fig24
│   ├── generate_core_figures.py                 # Tái tạo 5 biểu đồ cốt lõi (fig1, fig2, fig3, fig7, fig8)
│   ├── generate_eda_figures.py                  # Sinh 6 biểu đồ EDA cơ bản (fig09..fig14)
│   ├── generate_benchmark_figures.py            # Sinh biểu đồ benchmark 5 mô hình (fig5, fig16)
│   ├── generate_fig4.py                         # Sinh fig4_feature_importance.png từ bundle
│   ├── generate_fig6.py                         # Sinh fig6_confusion_matrix.png trên 1.14M dòng Test
│   ├── generate_advanced_eda.py                 # Sinh 6 biểu đồ EDA nâng cao (fig17..fig22)
│   ├── generate_slide_figures_task2.py          # Đồng bộ biểu đồ trình chiếu figures_slide/
│   ├── run_demo_and_capture.py                  # Tự động chạy Live Demo 2 chế độ & chụp ảnh UI thật
│   ├── build_full_docx_report.py                # Sinh báo cáo Word (--export-pdf để xuất PDF 55 trang qua Word COM)
│   ├── build_full_pptx_slides.py                # Sinh Slide PowerPoint 14 trang (xuất PDF qua PowerPoint COM)
│   └── verify_report_numbers.py                 # Kiểm tra tính nhất quán số liệu toàn dự án
├── docs/                                        # Tài liệu học phần: Đề cương & Bảng đăng ký
├── sample_test_data/                            # Dữ liệu mẫu phục vụ audit độc lập (5.000 flows)
├── report_assets/                               # 27 biểu đồ khoa học chuẩn in ấn 300 DPI
├── figures_slide/                               # 7 hình ảnh/biểu đồ slide thực tế + MANIFEST.md
└── live_demo/                                   # Mã nguồn Hệ thống Giả lập 3 Phân hệ & Zeek Bridge
    ├── ssrf_guard.py                            # Bộ kiểm tra SSRF dùng chung & chặn HTTP redirect
    ├── attacker_botnet_console.py               # Bên 1: Kẻ tấn công Red Team Console (:9090)
    ├── ai_nids_guardian_server.py               # Bên 2: Trạm gác AI NIDS / Admin SOC (:5000)
    ├── victim_iot_server.py                     # Helper render_iot_portal_html() dùng chung cho blue_team/iot_network_sensor.py
    └── live_pcap_bridge.py                      # Cầu nối đọc Zeek conn.log thời gian thực
├── blue_team/                                   # Module Máy 1: Guardian Loopback + Real TCP/UDP Sensor
│   ├── guardian_soc.py                          # Cô lập Admin SOC trên 127.0.0.1:5000
│   ├── iot_network_sensor.py                    # Inline Sensor đo luồng thật & chặn HTTP 403 / TCP RST
│   ├── start_blue_team.bat                      # Script khởi chạy Blue Team trên Máy 1
│   └── README.md                                # Hướng dẫn triển khai Máy 1 & mở Firewall LAN
└── red_team/                                    # Module Máy 2: 100% Standalone Strict Black-Box
    ├── blackbox_attacker.py                     # Console & CLI thuần stdlib tấn công TCP/HTTP thật
    ├── start_red_team.bat                       # Script khởi chạy Red Team trên Máy 2
    └── README.md                                # Hướng dẫn copy độc lập & lệnh nmap/curl/nc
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
