# TỔNG QUAN DỰ ÁN & PIPELINE HỆ THỐNG AI IoT-NIDS (NHÓM 4 - DUT)

Tài liệu này cung cấp cái nhìn toàn diện, từ kiến trúc dữ liệu, pipeline huấn luyện chống rò rỉ dữ liệu, kết quả kiểm định khoa học cho tới mô hình triển khai Live Demo 3 bên và cầu nối Zeek `conn.log` của repository **IoT_NIDS_Pipeline**.

---

## 1. Tổng quan Dự án & Mục tiêu Bài toán

- **Tên đề tài:** Phát hiện & Phân loại Mã độc Botnet IoT (`Mirai`, `Hajime`, `Torii`, `Muhstik`, `Hakai`) bằng Học máy kết hợp Phòng thủ Lai 2 tầng (Hybrid-L2) và Demo SOC Thời gian thực.
- **Nhóm thực hiện:** Nhóm 4 — Nguyễn Công Minh & Ngô Văn Công (Trường Đại học Bách khoa - ĐHĐN / DUT).
- **Bộ dữ liệu gốc:** **Stratosphere IoT-23** gồm **5,696,295 luồng mạng Zeek** hợp nhất từ 11 kịch bản `.labeled` (9 kịch bản mã độc + 2 kịch bản honeypot sạch), chia phân tầng 80/20 thành **4,557,036 luồng Train** và **1,139,259 luồng Test**.
- **Bài toán giải quyết:**
  1. **Phân loại Nhị phân (Binary IPS):** Phân tách `Benign` (0) vs `Malicious` (1) với độ chính xác cực cao (**99.99%**, FPR trên Benign **0.08%**) và độ trễ suy luận đơn luồng dưới 0.5 ms (**0.0446 ms/flow** bằng LightGBM C++ Booster API) để kịp chặn gói tin inline.
  2. **Phân loại Đa lớp (Multiclass 6 hành vi):** Nhận diện cụ thể 6 nhóm (`Attack/BruteForce`, `Benign`, `C&C (Generic)`, `DDoS`, `PortScan`, `Torii (C&C)`), đạt Accuracy **99.94%** (`99.935%`) và Macro F1 **97.95%**.
  3. **Khắc phục điểm mù OOD / Zero-day bằng Hybrid-L2:** Thực nghiệm OOD/LOSO cho thấy mô hình ML thuần ở ngưỡng cứng 0.5 bỏ sót các luồng C&C ẩn danh/tần suất thấp (như Torii). Hệ thống kết hợp thêm **Tầng 2 (Hybrid-L2)** gồm luật cổng C&C nhạy cảm + cửa sổ trượt quét cổng và **Blacklist chặn trước** để đạt tỷ lệ chặn **28/28 (100%)** trong Live Demo mà vẫn giữ **0% cảnh báo giả** trên luồng sạch.

---

## 2. Sơ đồ Kiến trúc Tổng thể End-to-End Pipeline

```mermaid
flowchart TD
    subgraph S1["1. Dữ liệu & Tiền xử lý Chống Rò rỉ"]
        A1["11 tệp Zeek .labeled (5,696,295 luồng)"] --> A2["scripts/build_combined_dataset.py -> IoT23_Diverse_Combined_1GB.csv"]
        A2 --> A3["scripts/split_iot23.py (80/20 Stratified) -> train_set.csv / test_set.csv"]
        A3 --> A4["nids_encoders.py: extract_features() (12 đặc trưng hành vi, OrdinalEncoder + StandardScaler fit trên Train)"]
    end

    subgraph S2["2. Huấn luyện & Đóng gói Model Bundles"]
        A4 --> B1["train_pipeline.py: Đối sánh 5 thuật toán Nhị phân + LightGBM Đa lớp 6 lớp"]
        B1 --> B2["iot_nids_bundle.joblib (LightGBM Binary + Encoder + Scaler)"]
        B1 --> B3["iot_nids_multiclass_bundle.joblib (LightGBM 6-Class + TargetEncoder)"]
    end

    subgraph S3["3. Kiểm định Khoa học & Định lượng"]
        B2 --> C1["scripts/compute_roc.py -> roc_auc_results.csv (ROC-AUC / PR-AUC)"]
        B2 --> C2["scripts/evaluate_shap.py -> shap_feature_importance.csv"]
        B2 --> C3["scripts/evaluate_ablation.py -> ablation_study_results.csv"]
        B2 --> C4["scripts/evaluate_ood.py -> ood_evaluation_results.csv (LOSO & Strict OOD)"]
        B3 --> C5["scripts/evaluate_multiclass.py -> multiclass_evaluation_results.csv"]
    end

    subgraph S4["4. Triển khai Live Demo 3 Bên & Zeek Bridge"]
        D1["Attacker Console (:9090) - 5 kịch bản (4 Benign + 28 Malicious)"] -->|POST /api/inspect_flow| D2["AI NIDS Guardian SOC (:5000)"]
        D4["live_pcap_bridge.py (Đọc Zeek conn.log thực tế)"] -->|POST /api/inspect_flow| D2
        D3["Victim IoT Server (HTTP :8088 / Telnet :2323)"] -->|Kiểm tra luồng trước khi xử lý| D2
        B2 --> D2
        B3 --> D2
        D2 -->|"ALLOW / BLOCK (403) / Fail-Closed (503)"| D3
    end

    subgraph S5["5. Kiểm thử Tự động & Xuất Báo cáo"]
        E1["tests/test_nids_full_suite.py (17 PyTest HTTP/Security/Latency)"]
        E2["test_quick_audit.py (5,000 mẫu + Provenance + Single-Flow Latency)"]
        E3["scripts/verify_report_numbers.py (7/7 kiểm tra nhất quán CSV/DOCX/PPTX/PDF/Git)"]
        E4["Bao_Cao_Cuoi_Ky (50 trang) & Slide_Thuyet_Trinh (14 slide)"]
    end

    S3 --> S5
    S4 --> S5
```

---

## 3. Bản đồ Cấu trúc Thư mục & Vai trò Tệp chính

### A. Lõi Pipeline & Model Đóng gói

- [nids_encoders.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/nids_encoders.py): Định nghĩa schema 12 đặc trưng chuẩn (`NUMERIC_FEATURES`, `CATEGORICAL_FEATURES`, `ALL_FEATURES`), lớp `SingleColOrdinalWrapper` và hàm dùng chung `extract_features()` cho cả lúc train, đánh giá và suy luận live.
- [train_pipeline.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/train_pipeline.py): Huấn luyện đối sánh 5 thuật toán Nhị phân (`Logistic Regression`, `Decision Tree`, `Random Forest`, `XGBoost`, `LightGBM`), huấn luyện `LightGBM Multiclass` 6 lớp, đo tốc độ và xuất [benchmark_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/benchmark_results.csv) cùng 2 bundle `.joblib`.
- `iot_nids_bundle.joblib`: Model LightGBM Nhị phân + `OrdinalEncoder` + `StandardScaler` + metadata provenance (`SHA-256: 92C163BCF97334EBC0358BCBF1E50FB6C2DD496EEA89DC25324F02299F8374F9`).
- `iot_nids_multiclass_bundle.joblib`: Model LightGBM Đa lớp 6 hành vi (`SHA-256: 8AD3992BE830D820A1CEFB30B69EF7CE05C9F5B0357317602E37703ECEDE68C0`).

### B. Script Xử lý Dữ liệu, Đánh giá Khoa học & Sinh Biểu đồ (`scripts/`)

- Dữ liệu: [build_combined_dataset.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/build_combined_dataset.py), [split_iot23.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/split_iot23.py), [sample_test_flows.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/sample_test_flows.py).
- Đánh giá định lượng: [compute_roc.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/compute_roc.py), [evaluate_multiclass.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/evaluate_multiclass.py), [evaluate_shap.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/evaluate_shap.py), [evaluate_ablation.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/evaluate_ablation.py), [evaluate_ood.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/evaluate_ood.py).
- Sinh hình 300-DPI & tự động hóa demo: [generate_benchmark_figures.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/generate_benchmark_figures.py), [generate_fig4.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/generate_fig4.py), [generate_fig6.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/generate_fig6.py), [generate_eda_figures.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/generate_eda_figures.py), [generate_advanced_eda.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/generate_advanced_eda.py), [generate_slide_figures_task2.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/generate_slide_figures_task2.py), [run_demo_and_capture.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/run_demo_and_capture.py).
- Tạo & kiểm định tài liệu: [build_full_docx_report.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/build_full_docx_report.py), [build_full_pptx_slides.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/build_full_pptx_slides.py), [verify_report_numbers.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/verify_report_numbers.py).

### C. Hệ thống Live Demo 3 Bên & Cầu nối Zeek (`live_demo/`)

- [ai_nids_guardian_server.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/live_demo/ai_nids_guardian_server.py): Trạm gác AI NIDS + Dashboard SOC (cổng `5000`).
- [victim_iot_server.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/live_demo/victim_iot_server.py): Thiết bị IoT giả lập SmartHome (HTTP `8088` + Telnet honeypot `2323`).
- [attacker_botnet_console.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/live_demo/attacker_botnet_console.py): Giao diện giả lập Botnet tấn công (cổng `9090`).
- [live_pcap_bridge.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/live_demo/live_pcap_bridge.py): Cầu nối đọc trực tiếp tệp Zeek `conn.log` thực tế đẩy sang Guardian.
- [start_demo_3_ben.bat](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/start_demo_3_ben.bat): Script bật đồng thời 3 server trên Windows.

### D. Bộ Tài liệu Bàn giao & Kiểm thử

- Báo cáo Word/PDF (50 trang): [Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx), [Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.pdf](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.pdf).
- Slide PowerPoint/PDF (14 slide): [Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx), [Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pdf](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pdf).
- Tài liệu kỹ thuật: [README.md](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/README.md), [HUONG_DAN_DEMO_VA_BAO_VE.md](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/HUONG_DAN_DEMO_VA_BAO_VE.md), [BAO_CAO_DANH_GIA_NANG_CAO_OOD_ABLATION.md](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/BAO_CAO_DANH_GIA_NANG_CAO_OOD_ABLATION.md), [AUDIT_CHECKLIST.md](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/AUDIT_CHECKLIST.md).
- Kiểm thử: [test_nids_full_suite.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/tests/test_nids_full_suite.py), [test_quick_audit.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/test_quick_audit.py).

---

## 4. Pipeline Dữ liệu, 12 Đặc trưng & Cơ chế Chống Rò rỉ

### 4.1. Nguồn dữ liệu (11 kịch bản IoT-23)

Toàn bộ tập dữ liệu được hợp nhất bởi [build_combined_dataset.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/build_combined_dataset.py) từ 11 tệp `.labeled`:

- **9 kịch bản mã độc:** `Mirai-48`, `Mirai/Kenjiro`, `Muhstik`, `Hajime`, `Torii-1` (`Capture-20-1`), `Torii-2` (`Capture-21-1`), `Hakai`, `Mirai-Var` (`Capture-34-1`), `C&C/FileDownload` (`Capture-42-1`).
- **2 kịch bản sạch:** `Benign-Pure1` (`Honeypot-4-1`), `Benign-Pure2` (`Honeypot-5-1`).
- **Chia dữ liệu:** [split_iot23.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/split_iot23.py) chia phân tầng (Stratified 80/20) thành **4,557,036 luồng Train** và **1,139,259 luồng Test**.

### 4.2. Danh sách đúng 12 Đặc trưng hành vi (`ALL_FEATURES`)

Để mô hình học **hành vi mạng thực chất** thay vì học vẹt địa chỉ IP phòng lab hay ID phiên kết nối, pipeline loại bỏ toàn bộ `ts`, `uid`, `id.orig_h`, `id.resp_h`, `service`, `local_orig`, `local_resp`, `missed_bytes`, `tunnel_parents` và chỉ giữ lại **12 đặc trưng**:

| Nhóm                                            | Số lượng | Tên đặc trưng trong Zeek `conn.log`                                                                                                      |
| ------------------------------------------------ | ----------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| **Số học (`NUMERIC_FEATURES`)**        | 9           | `id.orig_p`, `id.resp_p`, `duration`, `orig_bytes`, `resp_bytes`, `orig_pkts`, `orig_ip_bytes`, `resp_pkts`, `resp_ip_bytes` |
| **Phân loại (`CATEGORICAL_FEATURES`)** | 3           | `proto`, `conn_state`, `history`                                                                                                         |

### 4.3. Kiến trúc Chống Rò rỉ & Đồng bộ Train/Serve

1. **Không fit trên Test:** Chỉ 1 đối tượng `OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)` duy nhất được fit trên `train_set.csv`.
2. **Dùng chung 1 hàm tiền xử lý:** Toàn bộ pipeline huấn luyện, đánh giá và kiểm chứng gọi chung `extract_features()` trong [nids_encoders.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/nids_encoders.py):
   - Giá trị số bị thiếu / `-` / `(empty)` được ép về `0.0` qua `pd.to_numeric(..., errors="coerce").fillna(0.0)`.
   - Giá trị phân loại bị thiếu (`-`, `(empty)`, `""`) được chuẩn hóa về `"UNKNOWN"` trước khi tra bảng mã (ví dụ trong bundle đã train, `history="UNKNOWN"` mang chỉ số `218`; nhãn chưa từng thấy được ánh xạ sang `-1`).
   - Tại server live (`ai_nids_guardian_server.py`), logic `_safe_int()` và chuẩn hóa `"-"` / `"(empty)"` / `""` -> `"UNKNOWN"` được áp dụng giống hệt, loại bỏ hoàn toàn train/serve skew.
3. **Tách nhánh Scaling hợp lý:** `StandardScaler` chỉ fit trên 9 cột số học (`scaler_shape = [9]`):
   - **Logistic Regression:** nhận `[scaled_9, encoded_3]`.
   - **4 mô hình cây (Decision Tree, Random Forest, XGBoost, LightGBM):** nhận `[raw_9, encoded_3]` để bảo toàn ngưỡng phân chia tự nhiên (giá trị bytes/ports nguyên gốc).
4. **Provenance đóng gói cứng trong Bundle:** Hai tệp `.joblib` lưu kèm `SingleColOrdinalWrapper` (tương thích ngược cho các module gọi `.classes_`/`.transform`) và metadata `provenance` ghi nhận thông số huấn luyện (`train_rows: 4557036`, `test_rows: 1139259`, cấu hình encoder và kích thước scaler).

---

## 5. Kết quả Huấn luyện & Đối sánh Mô hình

### 5.1. Đối sánh 5 Mô hình Nhị phân (1,139,259 luồng Test)

Số liệu chính xác từ [benchmark_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/benchmark_results.csv) và [roc_auc_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/roc_auc_results.csv):

| Mô hình                          | Accuracy                    | Precision        | Recall            | F1-Score                      | ROC-AUC            | PR-AUC             | Train Time       | Batch Infer (1.14M) |
| ---------------------------------- | --------------------------- | ---------------- | ----------------- | ----------------------------- | ------------------ | ------------------ | ---------------- | ------------------- |
| **Logistic Regression**      | 98.85% (0.988457)           | 99.30%           | 99.44%            | 99.37%                        | 0.992799           | 0.998782           | 77.98s           | 0.09s               |
| **Decision Tree**            | 99.99% (0.999925)           | 99.99%           | 100.00%           | 100.00%                       | 0.999772           | 0.999956           | 55.93s           | 0.14s               |
| **Random Forest**            | 99.89% (0.998945)           | 99.89%           | 99.99%            | 99.94%                        | 0.999969           | 0.999997           | 70.61s           | 0.66s               |
| **XGBoost**                  | 99.98% (0.999767)           | 99.98%           | 99.999%           | 99.99%                        | 0.999949           | 0.999995           | 27.58s           | 1.01s               |
| **LightGBM (Được chọn)** | **99.99%** (0.999917) | **99.99%** | **99.999%** | **99.9955%** (0.999955) | **0.999992** | **0.999999** | **20.30s** | 1.52s               |

**Vì sao chọn LightGBM:**

- Đạt **ROC-AUC = 0.999992** và **PR-AUC = 0.999999** cao nhất toàn bảng, huấn luyện nhanh nhất (**20.30s** trên 4.557 triệu dòng).
- Trên 99,592 luồng Benign của tập Test, tỷ lệ báo động giả (FPR) chỉ là **0.08%** (`81/99,592`, tức Specificity = **99.92%**).
- Khi suy luận đơn luồng qua LightGBM C++ Booster API (`num_threads=1`) trên 5,000 mẫu audit (`test_quick_audit.py`), độ trễ trung bình đạt **0.0446 ms/flow** (nhanh hơn 10 lần so với ngưỡng yêu cầu `< 0.5 ms`).

### 5.2. Phân tích từng họ Mã độc & Mô hình Đa lớp 6 Hành vi

Số liệu từ [multiclass_evaluation_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/multiclass_evaluation_results.csv):

- **Tổng hợp Multiclass (1,139,259 luồng Test):** Accuracy = **99.94%** (`99.935%`), Macro F1 = **97.95%**.
- **Chi tiết 6 lớp (theo thứ tự alphabet của `target_encoder.classes_`):**

| Lớp hành vi         | Số mẫu Test | Precision | Recall             | F1-Score | Ghi chú đối sánh với Binary (ngưỡng 0.5) |
| --------------------- | ------------- | --------- | ------------------ | -------- | ----------------------------------------------- |
| `Attack/BruteForce` | 1,487         | 95.86%    | 99.60% (1,481)     | 97.69%   | Binary Recall 99.60% (1,481/1,487)              |
| `Benign`            | 99,592        | 99.97%    | 99.94% (99,534)    | 99.96%   | Binary Specificity 99.92% (99,511/99,592)       |
| `C&C (Generic)`     | 3,060         | 84.33%    | 96.70% (2,959)     | 90.09%   | Binary Recall 99.97% (3,059/3,060)              |
| `DDoS`              | 2,961         | 100.00%   | 99.97% (2,960)     | 99.98%   | Binary Recall 99.97% (2,960/2,961)              |
| `PortScan`          | 1,032,157     | 99.99%    | 99.94% (1,031,583) | 99.97%   | Binary Recall 99.9997%                          |
| `Torii (C&C)`       | 2             | 100.00%   | 100.00% (2/2)      | 100.00%  | Binary @ 0.5 chỉ đạt **0/2 (0.0%)**    |

---

## 6. Kiểm định Khoa học — SHAP, Ablation & OOD / LOSO

### 6.1. Giải thích Mô hình (SHAP & Permutation Importance)

Từ [shap_feature_importance.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/shap_feature_importance.csv) và [permutation_importance_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/permutation_importance_results.csv), 4 đặc trưng quyết định mạnh nhất là:

1. `id.resp_p` (Cổng đích): Mean |SHAP| = **1.8130**, Permutation = **0.1320**
2. `proto` (Giao thức): Mean |SHAP| = **1.7338**, Permutation = **0.0190**
3. `orig_ip_bytes`: Mean |SHAP| = **0.4972**, Permutation = **0.0032**
4. `history` (Chuỗi cờ TCP/UDP Zeek): Mean |SHAP| = **0.4791**, Permutation = **0.0048**

### 6.2. Ablation Study (Kiểm chứng độ phụ thuộc Port)

Từ [ablation_study_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/ablation_study_results.csv):

- **Baseline (12 đặc trưng):** F1 = `0.999955` (`99.9955%`), PR-AUC = `0.999999`.
- **Drop Both Ports (`id.resp_p`, `id.orig_p`):** F1 = `0.995554` (`99.56%`), chỉ giảm **-0.440%** (`-0.44%`), PR-AUC giữ `0.999258`. Chứng minh khi mã độc đổi cổng lạ, LightGBM vẫn nhận diện tốt qua tổ hợp `proto`, `history`, `orig_bytes`/`orig_ip_bytes`.
- Các nhóm bỏ riêng lẻ khác (`Flow Volume`, `Categorical Group`, `history`, `duration`) chỉ làm F1 biến động trong khoảng `-0.0028%` đến `+0.0003%`.

### 6.3. Đánh giá OOD & LOSO (Leave-One-Scenario-Out)

Từ [ood_evaluation_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/ood_evaluation_results.csv) (báo cáo minh bạch cả kết quả tốt lẫn giới hạn):

| Kịch bản OOD / LOSO                                              | Train Rows | Malicious Test | Recall (@ 0.5)           | F1 (@ 0.5)       | ROC-AUC           | PR-AUC |
| ------------------------------------------------------------------ | ---------- | -------------- | ------------------------ | ---------------- | ----------------- | ------ |
| `LOSO_Muhstik`                                                   | 4,437,068  | 29,159         | 84.70%                   | **91.19%** | 0.9595            | 0.9480 |
| `LOSO_Torii` (0 Torii train)                                     | 4,551,801  | 30             | 0.00% (0/30)             | 0.00%            | **0.9783**  | 0.0191 |
| `LOSO_Mirai-Var`                                                 | 4,538,607  | 4,339          | 0.48% (21/4,339)         | 0.95%            | 0.8187            | 0.2840 |
| `LOSO_Hakai`                                                     | 4,548,655  | 1,601          | 0.00% (0/1,601)          | 0.00%            | **0.00004** | 0.0202 |
| `Deployed_Bundle_on_Torii_Raw` *(có 28/30 Torii trong train)* | 4,557,036  | 30             | **36.67%** (11/30) | 53.66%           | 1.0000            | 1.0000 |
| `Strict_OOD_on_Torii_Raw` *(0 Torii train)*                    | 4,551,801  | 30             | 0.00% (0/30)             | 0.00%            | **0.9998**  | 0.9432 |

- **Kết luận khoa học quan trọng:** Với họ cực hiếm như `Torii` (chỉ có 30 luồng trên 5.69M dòng) hay `Hakai`, mô hình thuần ML có thể phân tách tốt về thứ hạng xác suất (`ROC-AUC = 0.9783 - 0.9998`), nhưng nếu chỉ dùng ngưỡng cố định `0.5` sẽ bị rớt Recall (`0/30` ở Strict OOD hoặc `11/30` trên bundle triển khai). Đây chính là lý do trực tiếp dẫn tới kiến trúc **Phòng thủ Lai 2 tầng (Hybrid-L2)** ở phần Live Demo.

---

## 7. Kiến trúc Live Demo 3 Bên, Phòng thủ Lai 2 Tầng & Hardening Bảo mật

### 7.1. Mô hình 3 Bên + Cầu nối Zeek

1. **Bên 1 — Attacker Botnet Console ([attacker_botnet_console.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/live_demo/attacker_botnet_console.py), port `9090`):**
   - Gồm 5 kịch bản (tổng 4 Benign + 28 Malicious flows): `Benign SmartHome Traffic` (4), `Mirai Port Scan S0` (8), `Credential Brute-Force` (6), `Torii C&C Reverse Shell` (4), `Hajime DDoS SYN Flood` (10).
   - Bảo vệ `_validate_guardian_url()` chống SSRF: chỉ cho phép `http`/`https` tới `localhost`, host cấu hình hoặc IP LAN private/loopback, từ chối IP metadata `169.254.*` và IP ngoài.
2. **Bên 2 — AI NIDS Guardian SOC ([ai_nids_guardian_server.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/live_demo/ai_nids_guardian_server.py), port `5000`):**
   - Chạy `ThreadingHTTPServer`, nạp **Binary LightGBM Booster** (`num_threads=1`) + **Multiclass 6 lớp** + **Hybrid-L2** + **Blacklist Gate**.
   - **Thứ tự xử lý chuẩn IPS chống bypass:**
     1. Kiểm tra `src_ip` trong `blocked_ips` trước — đã bị khóa thì chặn ngay lập tức (không bị gói tin giả Benign đánh lừa).
     2. Chạy tầng **L1 (LightGBM Binary)**; nếu `pred == 1`, gọi tiếp **Multiclass 6 lớp** để gắn nhãn hành vi chi tiết.
     3. Nếu bật **Hybrid-L2**, kiểm tra thêm:
        - **Luật L2.1:** Cổng C&C nhạy cảm (`4444`, `6667`, `8443`) -> bắt gọn Torii C&C mà L1 ở ngưỡng `0.5` bỏ sót.
        - **Luật L2.2:** Cửa sổ trượt `ip_port_history` phát hiện quét `>= 5` cổng đích phân biệt trong 60 giây.
3. **Bên 3 — Victim IoT Device ([victim_iot_server.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/live_demo/victim_iot_server.py), HTTP `8088` + Telnet `2323`):**
   - Thiết kế **Fail-Closed**: cả `GET /` và `POST /api/user_action/*` đều gửi luồng qua `forward_flow_to_guardian()` **trước khi** phục vụ trang hay thay đổi `device_state`.
   - Trả **HTTP 403** nếu `BLOCK`, trả **HTTP 503** (`DEGRADED_ALERT`) nếu Guardian mất kết nối, trả **HTTP 404** cho POST path sai.
4. **Cầu nối thực tế — Zeek Bridge ([live_pcap_bridge.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/live_demo/live_pcap_bridge.py)):**
   - Theo dõi `conn.log` theo thời gian thực, xử lý an toàn các trường `"-"`/`"(empty)"` qua `_clean_num()`, tự phục hồi nếu Guardian tạm khởi động lại.

### 7.2. Hardening Bảo mật & Quản lý Bộ nhớ (Đã kiểm chứng bằng PyTest)

- **Xác thực SOC:** Các API `/api/admin/*` yêu cầu header `X-SOC-Token` so khớp bằng `hmac.compare_digest`. Token không bị nhúng vào mã nguồn HTML `/` (người quản trị nhập qua ô `socTokenInput`) và không còn header `Access-Control-Allow-Origin: *`.
- **Chống Stored XSS:** Toàn bộ bảng log/blacklist trên Dashboard SOC đi qua `escapeHtml()`.
- **Chống tràn RAM:** `MAX_TRACKED_IPS = 10000` giới hạn kích thước cả `blocked_ips` (`_cap_blocked_ips()`) lẫn `ip_port_history` (tỉa bản ghi quá 60s và cắt cap).

### 7.3. Kết quả Thực nghiệm Live Demo (`demo_results_summary.json` — trung bình 3 vòng reset sạch Blacklist)

- **Độ trễ HTTP E2E `/api/inspect_flow` (100 reqs):** Mean = **9.716 ms**, P95 = **26.674 ms** (EMA suy luận thuần trên Guardian: **0.56–0.63 ms**).

| Chế độ           | ML Phát hiện trực tiếp | Tỷ lệ Chặn Hệ thống | Đóng góp từng tầng                                          | Báo động giả (Benign) |
| ------------------- | -------------------------- | ------------------------ | ---------------------------------------------------------------- | ------------------------- |
| **ML-Only**   | **21/28 (75.0%)**    | **27/28 (96.4%)**  | 21 ML trực tiếp + 6 Gate-reblock (lọt 1/4 Torii)              | **0/4 (0.0%)**      |
| **Hybrid-L2** | **21/28 (75.0%)**    | **28/28 (100.0%)** | 21 ML trực tiếp + **1 L2-only (Torii)** + 6 Gate-reblock | **0/4 (0.0%)**      |

---

## 8. Kiểm thử, Quy trình Xác minh & Lệnh Chạy nhanh

### 8.1. Trạng thái Xác minh Hiện tại (Toàn bộ đều PASS)

- **PyTest Suite (`tests/test_nids_full_suite.py`):** **17/17 PASSED** (đo độ trễ `< 0.5 ms`, anti-leakage, chống bypass blacklist, double-count, `X-SOC-Token`, Hybrid-L2, Stored XSS, không lộ token HTML & không wildcard CORS, Zeek `"-"` -> `"UNKNOWN"`, Victim POST Fail-Closed `503`/`403`/`404`, SSRF validator, và giới hạn `MAX_TRACKED_IPS`).
- **Quick Audit (`test_quick_audit.py`):** **PASS** (5,000 mẫu kiểm chứng Accuracy `100.0000%`, single-flow latency `0.0446 ms/flow`).
- **Kiểm định nhất quán báo cáo (`scripts/verify_report_numbers.py --check-git-clean`):** **7/7 PASS 100%** (khớp số liệu xuyên suốt CSV, JSON, 2 bundle `.joblib`, DOCX 50 trang, PPTX 14 slide, PDF, Markdown, Guardian Server và Git clean).

### 8.2. Lệnh PowerShell thao tác nhanh

```powershell
# 1. Di chuyển vào thư mục project
cd c:\Study\HocKy6\IoT_NIDS_Pipeline

# 2. Chạy bộ kiểm thử bảo mật & kiến trúc (17 tests)
python -m pytest tests/test_nids_full_suite.py -v --junitxml=tests/pytest_results.xml

# 3. Chạy kiểm toán nhanh model & provenance
python test_quick_audit.py

# 4. Kiểm định tính nhất quán toàn bộ báo cáo, slide, CSV và bundle
python scripts/verify_report_numbers.py --check-git-clean

# 5. Kiểm thử parser Zeek conn.log và danh sách 11 nguồn .labeled (không ghi đè dữ liệu)
python live_demo/live_pcap_bridge.py --dry-run
python scripts/build_combined_dataset.py --dry-run

# 6. Khởi chạy hệ thống Live Demo 3 bên (Attacker :9090 | Guardian :5000 | Victim :8088)
.\start_demo_3_ben.bat
```

> **Lưu ý môi trường Proxy:** Nếu terminal có bật biến `HTTP_PROXY`/`HTTPS_PROXY`, cần đảm bảo `NO_PROXY=127.0.0.1,localhost` khi gọi `urllib` giữa các server cục bộ trên loopback.
