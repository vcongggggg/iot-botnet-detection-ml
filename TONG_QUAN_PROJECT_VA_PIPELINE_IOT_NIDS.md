# HƯỚNG DẪN CHI TIẾT KIẾN TRÚC & PIPELINE VẬN HÀNH HỆ THỐNG AI IoT-NIDS (NHÓM 4 - DUT)

Tài liệu này giải thích từng bước vận hành thực tế của toàn bộ dự án **IoT_NIDS_Pipeline** (Nhóm 4 — Nguyễn Công Minh & Ngô Văn Công, Trường Đại học Bách khoa - ĐHĐN) trên **nhánh mở rộng 23/23 kịch bản `feat/iot23-full-23-scenarios` (Phiên bản V2.2)**: từ khâu đọc streaming 23 tệp log mạng thô kèm Data Hygiene, chia dữ liệu `80/20`, trích xuất 12 đặc trưng chống rò rỉ, xử lý mất cân bằng `20.5:1`, huấn luyện 5 thuật toán + mô hình đa lớp 7 hành vi, kiểm định khoa học (SHAP, Ablation, 5-Scenario LOSO/OOD), cho tới Live Demo 3 bên và cầu nối Zeek `conn.log`. *(Phiên bản Baseline 11 kịch bản V1 vẫn được bảo toàn tại nhánh `main` commit `7f86fa0`.)*

---

## 1. Tổng quan Bài toán & Sơ đồ Kiến trúc Toàn trình

### 1.1. Mục tiêu 3 tầng của hệ thống (V2.2 — 23/23 Kịch bản)

1. **Lớp L1 — Phát hiện Nhị phân tốc độ cao (Binary IPS):** Dùng `LightGBM Regularized` phân biệt lưu lượng hợp lệ (`Benign = 0`) và mã độc (`Malicious = 1`) với Accuracy **`99.99%` (`99.9912%`)**, F1 **`99.9954%`**, ROC-AUC **`0.999998`**, PR-AUC **`1.000000`**, FPR trên Benign **`0.14%`** (`0.1384%`), độ trễ suy luận đơn luồng C++ Booster **`0.1819 ms/flow`** (`p95 = 0.1874 ms`, nhanh hơn ngưỡng `< 0.5 ms` cho IPS inline).
2. **Lớp Phân loại Hành vi chi tiết (Multiclass 7 lớp):** Khi L1 báo `Malicious`, gọi thêm `LightGBM Multiclass` nhận diện cụ thể **7 nhóm hành vi** (`Attack/BruteForce`, `Benign`, `C&C (Generic)`, `DDoS`, `Okiru`, `PortScan`, `Torii (C&C)`), đạt Accuracy **`99.98%`** và Macro F1 **`98.59%`**.
3. **Lớp L2 — Phòng thủ Lai 2 tầng (Hybrid-L2):** Bù đắp điểm mù của ML thuần khi gặp họ mã độc ẩn mình/tần suất thấp (`LOSO_Torii`) thông qua luật cổng C&C nhạy cảm (`4444/6667/8443`) và cửa sổ trượt quét cổng (`>= 5` cổng/60s), đưa tỷ lệ chặn trong Live Demo từ `23/28` (ML trực tiếp) -> `27/28` (ML + Blacklist) -> **`28/28 (100.0%)`** với **`0/4 (0.0% FP)`** trên Benign.

### 1.2. Sơ đồ luồng dữ liệu & điều khiển toàn dự án (23 Kịch bản V2.2)

```mermaid
flowchart TD
    subgraph S1["1. Streaming 23 Kịch bản & Data Hygiene"]
        A1["23 kịch bản Stratosphere IoT-23 trong tar.gz (20 Malware + 3 Honeypot)"] --> A2["scripts/build_23scenarios_dataset.py (Trần 250k/file lớn -> 3,452,765 thô)"]
        A2 --> A3["Data Hygiene: Loại 274,073 nhiễu TCP Port 23 S0 Benign (35-1 & 43-1) -> 3,178,692 sạch"]
        A3 --> A4["Stratified Split 80/20: train_23s (2,542,956 - 20.5:1) & test_23s (635,736) + test_23s_raw"]
    end

    subgraph S2["2. Tiền xử lý & Huấn luyện (train_pipeline.py --dataset-mode 23s)"]
        A4 --> B1["nids_encoders.py: extract_features() (12 đặc trưng hành vi thuần)"]
        B1 --> B2["train_binary_benchmark() (5 mô hình + Regularized LGBM) -> benchmark_results.csv"]
        B1 --> B3["train_multiclass_model() (7 lớp gồm Okiru, sample_weight nghịch đảo tần suất)"]
        B2 --> B4["iot_nids_bundle.joblib (LightGBM Binary + OrdinalEncoder(3/13/185) + StandardScaler(9,))"]
        B3 --> B5["iot_nids_multiclass_bundle.joblib (LightGBM 7-Class + LabelEncoder)"]
    end

    subgraph S3["3. Kiểm định Khoa học Nâng cao"]
        B4 --> C1["scripts/compute_roc.py -> roc_auc_results.csv + fig15"]
        B4 --> C2["scripts/evaluate_shap.py -> shap_feature_importance.csv + fig24"]
        B4 --> C3["scripts/evaluate_ablation.py -> ablation_study_results.csv + permutation_importance_results.csv"]
        B4 --> C4["scripts/evaluate_ood.py -> ood_evaluation_results.csv (5-Scenario LOSO & Torii Raw)"]
        B5 --> C5["scripts/evaluate_multiclass.py -> multiclass_evaluation_results.csv (7 lớp)"]
        B4 --> C6["scripts/evaluate_23s_full.py -> Legacy 1.14M, 3 Honeypot, Imbalance 20.5:1 & Port 8088 (0/50)"]
    end

    subgraph S4["4. Live Demo 3 Bên & Cầu nối Zeek (live_demo/)"]
        D1["attacker_botnet_console.py (:9090) & red_team (:9091) - 5 kịch bản"] -->|POST /api/inspect_flow| D2["ai_nids_guardian_server.py (:5000) - Binary + 7-Class + Hybrid-L2 + Blacklist"]
        D4["live_pcap_bridge.py - Theo dõi Zeek conn.log thực tế"] -->|POST /api/inspect_flow| D2
        D3["blue_team/iot_network_sensor.py (HTTP :8088 / Telnet :2323) - Fail-Closed"] -->|Kiểm tra trước khi phục vụ/đổi trạng thái| D2
        B4 --> D2
        B5 --> D2
        D2 -->|"ALLOW / BLOCK (403) / Fail-Closed (503)"| D3
    end

    subgraph S5["5. Kiểm thử & Tài liệu bàn giao"]
        E1["tests/test_nids_full_suite.py + test_blue_red_separation.py (36 PyTest)"]
        E2["test_quick_audit.py (5,000 mẫu mù + Provenance + Latency)"]
        E3["scripts/verify_report_numbers.py (7/7 kiểm tra khớp số liệu CSV/DOCX/PPTX/PDF/MD/Git)"]
    end

    S3 --> S5
    S4 --> S5
```

---

## 2. Bước 1: Thu thập 23 Kịch bản Streaming & Data Hygiene (`scripts/build_23scenarios_dataset.py`)

### 2.1. Cấu trúc tệp Zeek `conn.log.labeled` gốc
Bộ dữ liệu **Stratosphere IoT-23** (CTU, 2020) gồm đúng **23 cột**: `ts`, `uid`, `id.orig_h`, `id.orig_p`, `id.resp_h`, `id.resp_p`, `proto`, `service`, `duration`, `orig_bytes`, `resp_bytes`, `conn_state`, `local_orig`, `local_resp`, `missed_bytes`, `history`, `orig_pkts`, `orig_ip_bytes`, `resp_pkts`, `resp_ip_bytes`, `tunnel_parents`, `label`, `detailed-label`.

### 2.2. Chiến lược đọc Streaming Kịch bản B (Toàn bộ 23/23 kịch bản) & Data Hygiene
- Script [build_23scenarios_dataset.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/build_23scenarios_dataset.py) đọc streaming trực tiếp từ `iot_23_datasets_small.tar.gz` (không giải nén >20 GB ra ổ đĩa):
  - **Các tệp nhỏ (`<= ~45 MB`):** Đọc 100% số dòng (`CTU-IoT-Malware-Capture-3-1`, `34-1`, `8-1`, `42-1`, `20-1`, `21-1`, `44-1` và 3 Honeypots `4-1`, `5-1`, `7-1`).
  - **Các tệp lớn (lên tới `73.5M` dòng như `Capture-39-1`):** Áp dụng bước nhảy đều (**Stride Sampling**) lấy đúng trần **`250,000` dòng/kịch bản** để tránh các file DDoS/PortScan khổng lồ nuốt chửng các họ hiếm (`Torii`, `44-1`, `42-1`). Tổng cộng thu được **`3,452,765` luồng thô**.
- **Quy tắc Data Hygiene minh bạch:** Kiểm tra chéo phát hiện `Capture-35-1` (`197,535` dòng) và `Capture-43-1` (`76,538` dòng) chứa **`274,073` dòng nhiễu xung đột nhãn** (gắn nhãn `Benign` cho gói `TCP` cổng `23` trạng thái `S0`, trong khi 3 bộ Honeypot sạch thật có `0` dòng cổng `23` và các capture còn lại gán gần `100%` Malicious cho đúng vector này). Sau khi loại bỏ `274,073` dòng nhiễu (nhưng giữ nguyên `Capture-33-1` để bảo toàn neo Benign cổng cao), thu được **`3,178,692` luồng sạch**.
  - `scripts/build_combined_dataset.py` và `IoT23_Diverse_Combined_1GB.csv`, `train_set.csv`, `test_set.csv` của bản 11 kịch bản V1 vẫn được giữ nguyên hoàn toàn không đụng chạm.

---

## 3. Bước 2: Chia tập Train / Test & Kiểm soát Mất cân bằng (`data_23s/`)

- **Chia phân tầng Stratified 80/20 (`SEED = 42`):**
  - **`data_23s/train_23s.parquet` (80%):** **`2,542,956` luồng sạch** (`2,424,455` Malicious — **`95.34%`** / `118,501` Benign — **`4.66%`**, tỷ lệ lệch **`20.5:1`**).
  - **`data_23s/test_23s.parquet` (20%):** **`635,736` luồng sạch** (`606,116` Malicious / `29,620` Benign).
  - **`data_23s/test_23s_raw_unfiltered.parquet`:** **`690,553` luồng chưa lọc Hygiene** (0% rò rỉ từ Train) để báo cáo song song tác động của nhiễu nhãn (`64.97%` FPR nếu không lọc vs `0.14%` sau lọc).
- **Xử lý mất cân bằng `20.5:1` (`data_23s/imbalance_comparison.json`):**
  - Thử nghiệm kiểm chứng 6 cấu hình chỉ ra: với **L1 Nhị phân**, **giữ phân phối tự nhiên + Threshold Tuning** đạt `99.9954%` F1 (`23/28` ML-direct -> `28/28` Hybrid-L2, `0/4` FP), cho phép chỉnh ngưỡng hậu kỳ (`0.75 / 0.90 / 0.95`) để hạ FPR xuống `0.09% / 0.06% / 0.04%` mà không phá vỡ quyết định thực tế như `class_weight='balanced'` (`ML=9/28, FP=1/4`) hay `cost-sensitive {0:3,1:1}` (`ML=7/28`).
  - Với **L1 Đa lớp 7 hành vi**, dùng `sample_weight` nghịch đảo tần suất để bảo vệ lớp siêu hiếm `Torii (C&C)` (`6/6` Recall).
- **Mẫu kiểm thử mù Git (`sample_test_data/sample_test_flows_5000.csv`):** Lưu 5,000 luồng phân tầng trực tiếp trên GitHub để mọi auditor chạy ngay `test_quick_audit.py`.

---

## 4. Bước 3: Tiền xử lý & Trích xuất 12 Đặc trưng ([nids_encoders.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/nids_encoders.py))

### 4.1. Vì sao loại bỏ 11 cột khỏi 23 cột Zeek gốc?
Loại bỏ hoàn toàn các cột định danh lab (`id.orig_h`, `id.resp_h`), siêu dữ liệu phiên (`ts`, `uid`, `tunnel_parents`), cột khuyết/phụ thuộc sensor (`service`, `local_orig`, `local_resp`, `missed_bytes`) và cột nhãn (`label`, `detailed-label`). Chỉ giữ **12 đặc trưng hành vi thuần (`ALL_FEATURES`)**:
- **9 Đặc trưng Số học (`NUMERIC_FEATURES`):** `id.orig_p`, `id.resp_p`, `duration`, `orig_bytes`, `resp_bytes`, `orig_pkts`, `orig_ip_bytes`, `resp_pkts`, `resp_ip_bytes`.
- **3 Đặc trưng Phân loại (`CATEGORICAL_FEATURES` trên `train_23s`):** `proto` (**3 lớp**), `conn_state` (**13 lớp**), `history` (**185 lớp**, `"UNKNOWN"` nằm ở chỉ số `176`).

### 4.2. Quy trình biến đổi chống rò rỉ dữ liệu & đồng bộ Train / Serve
1. Ép khuyết `"-"` / `"(empty)"` về `0.0` (`float32`) cho 9 cột số và `"UNKNOWN"` cho 3 cột chữ.
2. `OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)` **chỉ gọi `.fit()` trên `train_23s`**, bọc qua `SingleColOrdinalWrapper` để nhãn mới ngoài thực tế nhận `-1`.
3. `StandardScaler` **chỉ gọi `.fit()` trên 9 cột số của `train_23s`** (`assert scaler.mean_.shape == (9,)`), phục vụ nhánh `[scaled_9, enc_3]` cho Logistic Regression; 4 mô hình cây dùng `[raw_9, enc_3]`.
4. Toàn bộ script đánh giá và Live Guardian dùng chung một hàm `extract_features()` và `load_active_split()` tại `nids_encoders.py`.

---

## 5. Bước 4: Huấn luyện 5 Mô hình Nhị phân, Đa lớp 7 Hành vi & Đóng gói ([train_pipeline.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/train_pipeline.py))

### 5.1. Cấu hình siêu tham số & đối sánh 5 thuật toán Nhị phân (`635,736` Clean Test)

| Mô hình | Siêu tham số thực tế trong `train_pipeline.py` & `nids_encoders.py` | Đầu vào | Accuracy | F1-Score | ROC-AUC | PR-AUC | FPR | Train Time | Infer (635k) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| **Logistic Regression** | `max_iter=200, random_state=42` | `[scaled_9, enc_3]` | 99.25% | 99.61% | 0.962827 | 0.997111 | 12.96% | 23.78s | 0.108s |
| **Decision Tree** | `max_depth=12, random_state=42` | `[raw_9, enc_3]` | 99.84% | 99.92% | 0.999592 | 0.999967 | 3.31% | 17.81s | 0.103s |
| **Random Forest** | `n_estimators=25, max_depth=12, n_jobs=-1, random_state=42` | `[raw_9, enc_3]` | 99.75% | 99.87% | 0.999920 | 0.999996 | 5.24% | 51.45s | 2.458s |
| **XGBoost** | `n_estimators=100, max_depth=6, lr=0.1, eval_metric='logloss', tree_method='hist'` | `[raw_9, enc_3]` | 99.97% | 99.99% | 0.999955 | 0.999998 | 0.49% | 34.95s | 1.535s |
| **LightGBM (Triển khai)** | `n_estimators=250, max_depth=7, num_leaves=31, lr=0.08, colsample_bytree=0.7, reg_lambda=5.0` | `[raw_9, enc_3]` | **99.99%** (`99.9912%`) | **99.9954%** | **0.999998** | **1.000000** | **0.14%** | **45.24s** | 19.485s |

**Lý do chọn & điều chuẩn LightGBM:**
1. Dẫn đầu tuyệt đối F1 (`99.9954%`), ROC-AUC (`0.999998`), PR-AUC (`1.000000`), và giữ FPR thấp nhất (`0.14%` — `41/29,620` Benign; `FN=15`, `TP=606,101`).
2. `colsample_bytree=0.7` và `reg_lambda=5.0` khắc phục hoàn toàn hiện tượng quá khớp cổng `8088`: kiểm tra `50` random seeds giả lập traffic người dùng tới cổng `8088` đạt **`0/50` báo nhầm** (`prob = 0.1064–0.2882`), trong khi flood `:8080` vẫn đạt `0.9999`.
3. Suy luận đơn luồng qua **C++ Booster API (`num_threads=1`)** đạt **`0.1819 ms/flow`** (`p95 = 0.1874 ms`, nhanh hơn ngưỡng `0.5 ms`).

### 5.2. Mô hình Đa lớp 7 Hành vi (`train_multiclass_model`)
Bổ sung lớp **`Okiru`** từ `detailed-label` của các capture 23 kịch bản, dùng trọng số nghịch đảo tần suất `class_weights[cls] = total / (7 * count)` trên `LGBMClassifier(..., num_class=7)`. Kết quả trên `635,736` luồng Test ([multiclass_evaluation_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/multiclass_evaluation_results.csv)): Accuracy = **`99.98%`** (`99.9780%`), Macro F1 = **`98.59%`** (`98.5894%`), Macro Precision = `97.60%`, Macro Recall = `99.73%`.

| Lớp hành vi (7 lớp) | Số mẫu Test | Multiclass Precision | Multiclass Recall | Multiclass F1 | Binary @ 0.5 Recall / TNR |
| --- | ---: | ---: | ---: | ---: | --- |
| `Attack/BruteForce` | 1,278 | 98.75% | 99.22% (1,268) | 98.99% | Recall 99.92% (1,277/1,278) |
| `Benign` | 29,620 | 99.80% | 99.91% (29,593) | 99.85% | TNR 99.86% (29,579/29,620) |
| `C&C (Generic)` | 3,081 | 99.12% | 98.86% (3,046) | 98.99% | Recall 99.84% (3,076/3,081) |
| `DDoS` | 75,931 | 100.00% | 100.00% (75,931) | 100.00% | Recall 100.00% |
| `Okiru` | 130,920 | 100.00% | 100.00% (130,920) | 100.00% | Recall 100.00% |
| `PortScan` | 394,900 | 99.99% | 99.98% (394,832) | 99.99% | Recall 99.9982% |
| `Torii (C&C)` | 6 | 85.71% | 100.00% (6/6) | 92.31% | Recall **66.67%** (4/6) |

### 5.3. Cấu trúc 2 tệp đóng gói `.joblib` (23 Kịch bản)
- **`iot_nids_bundle.joblib`** (`SHA-256: BC6C33C20C51D43B4DC0B4F2C781606CF3AE7DFDEC3E6E115486C49BBB3AFC98`, `provenance['option'] = 'B-23s-Hygiene'`): chứa `model`, `encoders`, `ordinal_encoder`, `scaler` (9 cột), `features` (12), `provenance` (`dataset_mode='23s'`, `num_scenarios=23`, `train_rows=2542956`).
- **`iot_nids_multiclass_bundle.joblib`** (`SHA-256: FFD19140F3A70DF9EAFF45C3E0954058B696117785F97DE67F4AD6722853F4E0`): chứa model 7 lớp, `target_encoder`, `class_names` (7 lớp), `accuracy`, `macro_f1`.

---

## 6. Bước 5: Kiểm định Khoa học Nâng cao (5-LOSO OOD, Ablation, SHAP)

- **Native TreeSHAP (`10,000` stratified):** `id.resp_p = 1.3935`, `id.orig_p = 0.9372`, `proto = 0.6827`, `orig_ip_bytes = 0.5416`, `orig_pkts = 0.4344`, `history = 0.4063`, `duration = 0.3177`, `conn_state = 0.1298`.
- **Stratified 50k Permutation Importance:** `id.resp_p = 0.0352`, `proto = 0.0039`, `id.orig_p = 0.0032`, `orig_ip_bytes = 0.0030`.
- **True Retrain Ablation:** Bỏ cả 2 cổng F1 chỉ giảm `-0.3236%` xuống `99.6718%`. `fig18` chứng minh `84.21%` luồng Benign mang trạng thái `S0` (UDP 53/123).
- **Clean 5-Scenario LOSO OOD (`ood_evaluation_results.csv`, Fixed `26,599` Benign Hold-out Pool):**

| Kịch bản kiểm thử | Số dòng Train | Mẫu Test (Mal / Ben) | Recall (@ 0.5) | F1 (@ 0.5) | ROC-AUC | PR-AUC |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| `LOSO_Muhstik` | 2,418,074 | 30,314 / 26,599 | 82.76% | **90.51%** | 0.9954 | 0.9956 |
| `LOSO_Mirai-Var` | 2,524,441 | 4,245 / 26,599 | 69.59% | **81.75%** | 0.9933 | 0.9627 |
| `LOSO_Okiru` | 2,019,568 | 130,920 / 26,599 | 49.81% | **66.48%** | 0.9983 | 0.9994 |
| `LOSO_Hakai` | 2,534,633 | 1,644 / 26,599 | 21.96% | **35.37%** | 0.9973 | 0.8969 |
| `LOSO_Torii` *(0 Torii trong train)* | 2,537,760 | 30 / 26,599 | 0.00% (0/30) | **0.00%** | 0.9665 | 0.0626 |
| `Deployed_Bundle_on_Torii_Raw` *(Overlap 24/30)* | 2,542,956 | 30 / 6,465 | **66.67%** (20/30) | **80.00%** | 1.0000 | 1.0000 |
| `Strict_OOD_on_Torii_Raw` *(0 Torii trong train)* | 2,537,760 | 30 / 6,465 | 0.00% (0/30) | 0.00% | 0.9998 | 0.9157 |

---

## 7. Bước 6: Vận hành Hệ thống Live Demo 3 Bên & Hybrid-L2 (`demo_results_summary.json`)

```mermaid
sequenceDiagram
    participant Attacker as "Bên 1: Attacker Console (:9090)"
    participant Zeek as "Zeek Bridge (live_pcap_bridge.py)"
    participant Guardian as "Bên 2: AI NIDS Guardian SOC (:5000)"
    participant Victim as "Bên 3: Victim IoT Server (:8088 / :2323)"

    Attacker->>Victim: "Kết nối TCP Telnet :2323 (khi tấn công Brute-Force)"
    Attacker->>Guardian: "POST /api/inspect_flow (JSON 12 đặc trưng + src_ip)"
    Zeek->>Guardian: "POST /api/inspect_flow (parse dòng conn.log thực tế)"
    Note over Guardian: "1. Check Blacklist trước -> 2. LightGBM Binary -> 3. Hybrid-L2 -> 4. Multiclass 7 lớp"
    Guardian-->>Attacker: "JSON Verdict (ALLOW / BLOCK + behavior + latency_ms)"

    Victim->>Guardian: "Mọi GET / và POST /api/user_action/* phải hỏi Guardian TRƯỚC"
    alt "Guardian trả BLOCK"
        Guardian-->>Victim: "action=BLOCK"
        Victim-->>Victim: "Không đổi device_state, trả HTTP 403"
    else "Guardian tắt / timeout"
        Victim-->>Victim: "Fail-Closed: không đổi device_state, trả HTTP 503 (DEGRADED_ALERT)"
    else "Guardian trả ALLOW"
        Guardian-->>Victim: "action=ALLOW"
        Victim-->>Victim: "Thực thi lệnh IoT & trả HTTP 200"
    end
```

- **Độ trễ HTTP E2E `/api/inspect_flow` (100 reqs):** Mean = **`5.971 ms`**, P95 = **`16.254 ms`** (Guardian AI EMA: **`0.23–0.26 ms`**).
- **Chế độ `ML-Only`:** ML phát hiện trực tiếp **`23/28 (82.14%)`** (Mirai `6/8`, BruteForce `6/6`, Torii `1/4`, Hajime `10/10`); qua Blacklist chặn thêm `4` luồng tái kết nối -> tổng **`27/28 (96.4%)`**, Benign FP **`0/4 (0.0%)`**.
- **Chế độ `Hybrid-L2`:** `23` ML + `1` L2-only (Torii cổng `4444` đầu tiên) + `4` gate_reblocked -> chặn **`28/28 (100.0%)`**, Benign FP **`0/4 (0.0%)`**.

---

## 8. Bước 7 & 8: Xuất Bản Tài Liệu, Kiểm Thử Tự Động & Lệnh Tái Lập

- [build_full_docx_report.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/build_full_docx_report.py) & [build_full_pptx_slides.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/build_full_pptx_slides.py): Dựng [Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx) (**55 trang PDF**, 48 caption hội tụ chính xác) và [Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx) (**14 slide PDF**).
- **36/36 PyTest PASSED** (`tests/test_nids_full_suite.py` + `tests/test_blue_red_separation.py`), `python test_quick_audit.py` **PASS**, và `python scripts/verify_report_numbers.py --check-git-clean` **7/7 PASS 100%**.

```powershell
cd c:\Study\HocKy6\IoT_NIDS_Pipeline

# Chạy toàn bộ quy trình kiểm chứng trên nhánh 23s:
python -m pytest tests/test_nids_full_suite.py tests/test_blue_red_separation.py -v --junitxml=tests/pytest_results.xml
python test_quick_audit.py
python scripts/verify_report_numbers.py --check-git-clean

# Khởi chạy Live Demo Blue Team (:5000/:8088/:2323) & Red Team Black-Box (:9091):
$env:SOC_ADMIN_TOKEN = "nhom4-soc-2026"; .\blue_team\start_blue_team.bat
$env:RED_CONSOLE_TOKEN = "red-token-2026"; .\red_team\start_red_team.bat
```
