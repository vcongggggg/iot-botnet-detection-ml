# HƯỚNG DẪN CHI TIẾT KIẾN TRÚC & PIPELINE VẬN HÀNH HỆ THỐNG AI IoT-NIDS (NHÓM 4 - DUT)

Tài liệu này giải thích từng bước vận hành thực tế của toàn bộ dự án **IoT_NIDS_Pipeline** (Nhóm 4 — Nguyễn Công Minh & Ngô Văn Công, Trường Đại học Bách khoa - ĐHĐN): từ khâu thu thập log mạng thô, chia dữ liệu, trích xuất đặc trưng chống rò rỉ, huấn luyện 5 thuật toán + mô hình đa lớp, kiểm định khoa học (SHAP, Ablation, LOSO/OOD), cho tới luồng chạy trực tiếp của hệ thống Live Demo 3 bên và cầu nối Zeek `conn.log`.

---

## 1. Tổng quan Bài toán & Sơ đồ Kiến trúc Toàn trình

### 1.1. Mục tiêu 3 tầng của hệ thống

1. **Lớp L1 — Phát hiện Nhị phân tốc độ cao (Binary IPS):** Dùng `LightGBM` phân biệt lưu lượng hợp lệ (`Benign = 0`) và mã độc (`Malicious = 1`) với Accuracy **99.99%**, FPR trên Benign **0.08%**, độ trễ suy luận đơn luồng C++ Booster **0.0906 ms/flow** (trung bình 1.000 lần đo trong `notebooks/02_IoT23_Model_Evaluation_and_Testing.ipynb`, nhanh hơn ngưỡng `< 0.5 ms` yêu cầu cho IPS inline).
2. **Lớp Phân loại Hành vi chi tiết (Multiclass 6 lớp):** Khi L1 báo `Malicious`, gọi thêm `LightGBM Multiclass` nhận diện cụ thể 6 nhóm hành vi (`Attack/BruteForce`, `Benign`, `C&C (Generic)`, `DDoS`, `PortScan`, `Torii (C&C)`), đạt Accuracy **99.94%** và Macro F1 **97.95%**.
3. **Lớp L2 — Phòng thủ Lai 2 tầng (Hybrid-L2):** Bù đắp điểm mù của ML thuần khi gặp họ mã độc ẩn mình/tần suất thấp (OOD như `Torii C&C`) thông qua luật cổng C&C nhạy cảm và cửa sổ trượt quét cổng, đưa tỷ lệ chặn trong Live Demo lên **28/28 (100.0%)** với **0% báo động giả** trên Benign.

### 1.2. Sơ đồ luồng dữ liệu & điều khiển toàn dự án

```mermaid
flowchart TD
    subgraph S1["1. Thu thập & Chia dữ liệu"]
        A1["11 tệp Zeek .labeled (5,696,295 luồng, 23 cột)"] --> A2["scripts/build_combined_dataset.py -> IoT23_Diverse_Combined_1GB.csv"]
        A2 --> A3["scripts/split_iot23.py (Stratified 80/20, seed=42) -> train_set.csv & test_set.csv"]
        A3 --> A4["scripts/sample_test_flows.py -> sample_test_data/sample_test_flows_5000.csv"]
    end

    subgraph S2["2. Tiền xử lý & Huấn luyện (train_pipeline.py)"]
        A3 --> B1["nids_encoders.py: extract_features() (12 đặc trưng hành vi)"]
        B1 --> B2["train_binary_benchmark() (5 mô hình) -> benchmark_results.csv"]
        B1 --> B3["train_multiclass_model() (6 lớp, sample_weight nghịch đảo tần suất)"]
        B2 --> B4["iot_nids_bundle.joblib (LightGBM Binary + OrdinalEncoder + StandardScaler)"]
        B3 --> B5["iot_nids_multiclass_bundle.joblib (LightGBM 6-Class + LabelEncoder)"]
    end

    subgraph S3["3. Kiểm định Khoa học Nâng cao"]
        B4 --> C1["scripts/compute_roc.py -> roc_auc_results.csv + fig15"]
        B4 --> C2["scripts/evaluate_shap.py -> shap_feature_importance.csv + fig24"]
        B4 --> C3["scripts/evaluate_ablation.py -> ablation_study_results.csv + permutation_importance_results.csv"]
        B4 --> C4["scripts/evaluate_ood.py -> ood_evaluation_results.csv (4-Scenario LOSO & Torii OOD)"]
        B5 --> C5["scripts/evaluate_multiclass.py -> multiclass_evaluation_results.csv"]
    end

    subgraph S4["4. Live Demo 3 Bên & Cầu nối Zeek (live_demo/)"]
        D1["attacker_botnet_console.py (:9090) - 5 kịch bản tấn công & Benign"] -->|POST /api/inspect_flow| D2["ai_nids_guardian_server.py (:5000) - Binary + Multiclass + Hybrid-L2 + Blacklist"]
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

## 2. Bước 1: Thu thập & Hợp nhất Dữ liệu (`scripts/build_combined_dataset.py`)

### 2.1. Cấu trúc tệp Zeek `conn.log.labeled` gốc

Bộ dữ liệu **Stratosphere IoT-23** (CTU, 2020) ghi lại toàn bộ phiên kết nối mạng qua công cụ **Zeek (Bro)** dưới dạng tệp text phân tách bởi khoảng trắng/tab (bỏ qua các dòng comment `#`), gồm đúng **23 cột**:

`ts`, `uid`, `id.orig_h`, `id.orig_p`, `id.resp_h`, `id.resp_p`, `proto`, `service`, `duration`, `orig_bytes`, `resp_bytes`, `conn_state`, `local_orig`, `local_resp`, `missed_bytes`, `history`, `orig_pkts`, `orig_ip_bytes`, `resp_pkts`, `resp_ip_bytes`, `tunnel_parents`, `label`, `detailed-label`.

### 2.2. Danh sách 11 tệp nguồn `.labeled` đã hợp nhất

Script [build_combined_dataset.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/build_combined_dataset.py) đọc tuần tự 11 kịch bản thực tế đang lưu tại thư mục gốc (đã kiểm chứng bằng `--dry-run`):

| STT | Tên tệp `.labeled` nguồn                    | Nhãn kịch bản (`scenario_tag`) | Dung lượng thô | Vai trò trong tập dữ liệu        |
| --- | ------------------------------------------------ | ----------------------------------- | ----------------- | ------------------------------------ |
| 1   | `Capture-48-1_Mirai.labeled`                   | `Mirai-48`                        | 507.11 MB         | Botnet Mirai quy mô lớn            |
| 2   | `CTU-IoT-Malware-Capture-9-1_conn.log.labeled` | `Hajime`                          | 947.44 MB         | Botnet Hajime (PortScan + DDoS)      |
| 3   | `CTU-IoT-Malware-Capture-1-1_conn.log.labeled` | `Mirai/Kenjiro`                   | 141.44 MB         | Biến thể Mirai/Kenjiro             |
| 4   | `CTU-IoT-Malware-Capture-3-1_conn.log.labeled` | `Muhstik`                         | 23.25 MB          | Botnet Muhstik (IoT Linux)           |
| 5   | `Capture-34-1_conn.log.labeled`                | `Mirai-Var`                       | 2.79 MB           | Biến thể Mirai (OOD test)          |
| 6   | `Capture-8-1_Hakai.labeled`                    | `Hakai`                           | 1.36 MB           | Botnet Hakai                         |
| 7   | `Capture-42-1_C&C.labeled`                     | `C&C/FileDownload`                | 0.56 MB           | Tải payload & C&C                   |
| 8   | `Capture-20-1_Torii.labeled`                   | `Torii-1`                         | 0.40 MB           | Kịch bản 1 của Torii C&C          |
| 9   | `Capture-21-1_Torii.labeled`                   | `Torii-2`                         | 0.41 MB           | Kịch bản 2 của Torii C&C          |
| 10  | `Honeypot-4-1_conn.log.labeled`                | `Benign-Pure1`                    | 0.06 MB           | Lưu lượng IoT sạch thuần túy 1 |
| 11  | `Honeypot-5-1_conn.log.labeled`                | `Benign-Pure2`                    | 0.17 MB           | Lưu lượng IoT sạch thuần túy 2 |

### 2.3. Cách `build_combined_dataset.py` xử lý

- Đọc từng tệp bằng `pd.read_csv(fpath, sep=r'\s+', comment='#', names=ZEEK_COLUMNS, low_memory=False)`.
- Gắn thêm cột `scenario_tag` (tên kịch bản để phục vụ đánh giá phân tách theo họ/LOSO) dựa trên 23 trường chuẩn `ZEEK_COLUMNS` dùng chung từ `nids_encoders.py`.
- Ghép toàn bộ qua `pd.concat(frames, ignore_index=True)` và xuất ra `IoT23_Diverse_Combined_1GB.csv` (**872.4 MB** nhị phân / ~914.8 MB hệ thập phân, **5,696,295 luồng**).
- Hỗ trợ cờ `--dry-run` để kiểm kê sự tồn tại và kích thước 11 tệp nguồn mà không ghi đè file 1 GB.
- **Vì sao hợp nhất 11 kịch bản thay vì lấy từng file lẻ:** Trong IoT-23, nhiều kịch bản mã độc gần như chỉ có lưu lượng tấn công hoặc chứa rất ít lưu lượng sạch. Hợp nhất 9 kịch bản mã độc đa dạng họ + 2 honeypot sạch giúp mô hình học đủ phổ hành vi thực tế và tránh mất cân bằng cực đoan theo từng capture.

---

## 3. Bước 2: Chia tập Train / Test & Trích mẫu Kiểm thử Mù

### 3.1. Chia tách dữ liệu 80/20 ([split_iot23.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/split_iot23.py))

- Đọc toàn bộ `IoT23_Diverse_Combined_1GB.csv` (**5,696,295 dòng**).
- Chuẩn hóa nhãn nhị phân `target_binary` qua helper thống nhất `binary_label()` trong `nids_encoders.py` (`0` = Benign / NaN / unknown, `1` = Malicious).
- Hỗ trợ `--mode temporal` (mặc định: sắp theo `ts` và giữ 80% đầu làm Train / 20% cuối làm Test trong từng `scenario_tag`, kiểm tra đủ `scenario_tag` ở hai phía) và `--mode stratified` (`random_state=42`):
  - **`train_set.csv` (739.7 MB — 80%):** **4,557,036 luồng** (`4,158,670` Malicious — 91.26% / `398,366` Benign — 8.74%).
  - **`test_set.csv` (184.9 MB — 20%):** **1,139,259 luồng** (`1,039,667` Malicious — 91.26% / `99,592` Benign — 8.74%).
- **Lưu ý bảo toàn artifact:** Hai tệp CSV lớn này nằm trong `.gitignore` (do giới hạn 100 MB/tệp của GitHub); mô hình `.joblib` hiện hành được huấn luyện cố định trên cặp Stratified `seed=42` ban đầu để giữ nguyên đối chiếu báo cáo.

### 3.2. Trích 5,000 mẫu kiểm thử mù ([sample_test_flows.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/sample_test_flows.py))

- Đọc toàn bộ `test_set.csv` và lấy mẫu phân tầng ngẫu nhiên (`random_state=42`): **4,000 luồng Malicious** + **1,000 luồng Benign**, xáo trộn ngẫu nhiên và lưu thành `sample_test_data/sample_test_flows_5000.csv` (~773 KB).
- **Mục đích:** Commit trực tiếp lên GitHub để bất kỳ ai clone repo về đều chạy ngay được [test_quick_audit.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/test_quick_audit.py) và [test_nids_full_suite.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/tests/test_nids_full_suite.py) trên dữ liệu hoàn toàn chưa từng xuất hiện trong lúc Train mà không phải tải file 194 MB.

---

## 4. Bước 3: Tiền xử lý & Trích xuất 12 Đặc trưng ([nids_encoders.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/nids_encoders.py))

### 4.1. Vì sao loại bỏ 11 cột khỏi 23 cột Zeek gốc?

| Nhóm cột bị loại                         | Tên cột cụ thể                                            | Lý do kỹ thuật                                                                                                                                                                                                                                      |
| -------------------------------------------- | ------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Định danh địa chỉ lab                   | `id.orig_h`, `id.resp_h`                                  | Trong dữ liệu thu thập tại phòng lab CTU, IP nguồn/đích gắn chết với máy bị nhiễm hoặc C&C cố định. Giữ IP khiến mô hình học vẹt địa chỉ máy thay vì hành vi, sụp đổ ngay khi đổi sang mạng thật hoặc Live Demo. |
| Siêu dữ liệu phiên                       | `ts`, `uid`, `tunnel_parents`                           | `ts` (timestamp) và `uid` (ID kết nối duy nhất) là định danh theo thời điểm chạy lab, không có giá trị tổng quát hóa sang luồng mới.                                                                                           |
| Cột khuyết dày đặc / phụ thuộc sensor | `service`, `local_orig`, `local_resp`, `missed_bytes` | Trong IoT-23, `service`, `local_orig`, `local_resp` phần lớn mang giá trị khuyết `-` (rỗng), dễ trở thành dấu hiệu rò rỉ gián tiếp theo kịch bản capture thay vì đặc trưng giao thức thực chất.                        |
| Cột nhãn & tag nguồn                      | `label`, `detailed-label` (và `scenario_tag`)          | Chỉ dùng làm ground truth (`y` nhị phân hoặc 6 lớp hành vi), tuyệt đối không đưa vào vector đầu vào `X`.                                                                                                                         |

### 4.2. Chi tiết 12 Đặc trưng Hành vi được giữ lại (`ALL_FEATURES`)

#### A. 9 Đặc trưng Số học (`NUMERIC_FEATURES`)

1. `id.orig_p` — Cổng nguồn: Botnet thường mở hàng loạt cổng nguồn cao ngẫu nhiên hoặc cố định theo từng vòng lặp quét.
2. `id.resp_p` — Cổng đích: Phân biệt dịch vụ hợp lệ (`123` NTP, `1883` MQTT, `8088` HTTP) với cổng mục tiêu phổ biến (`23`/`2323` Telnet, `22` SSH, `5555` ADB, `4444`/`6667`/`8443` C&C).
3. `duration` — Thời lượng kết nối (giây): Port Scan/SYN Flood có `duration` rất ngắn (`0.0s`); phiên C&C duy trì kênh điều khiển dài hơn.
4. `orig_bytes` — Số byte payload chiều gửi (Originator -> Responder): Port Scan `S0` gửi `0` byte payload; Brute-Force gửi vài chục byte thử mật khẩu.
5. `resp_bytes` — Số byte payload chiều nhận: Kết nối không phản hồi (`S0`) có `resp_bytes = 0`; kết nối Web/API hợp lệ thường có phản hồi lớn hơn chiều gửi.
6. `orig_pkts` — Tổng số gói tin chiều gửi: Phân biệt quét cổng `1` gói SYN (`orig_pkts = 1`), Brute-Force (`4–7` gói) và DDoS Flood (số gói lớn dồn dập).
7. `orig_ip_bytes` — Tổng kích thước mức IP chiều gửi (gồm cả header IP/TCP/UDP): Phân biệt gói TCP SYN rỗng 60 byte (`orig_pkts=1, orig_bytes=0, orig_ip_bytes=60`) với gói truyền dữ liệu.
8. `resp_pkts` — Tổng số gói tin chiều nhận: Bằng `0` khi cổng đích đóng/không trả lời (`S0`), khác `0` khi bắt tay 3 bước thành công (`SF`).
9. `resp_ip_bytes` — Tổng kích thước mức IP chiều nhận: Bổ trợ phản ánh độ đối xứng của phiên giao tiếp.

#### B. 3 Đặc trưng Phân loại (`CATEGORICAL_FEATURES`)

1. `proto` (**3 lớp** trên Train): Giao thức tầng giao vận (`tcp`, `udp`, `icmp`).
2. `conn_state` (**13 lớp** trên Train): Trạng thái tóm tắt kết nối của Zeek (`S0`: chỉ gửi SYN không thấy SYN-ACK; `SF`: mở và đóng phiên bình thường; `REJ`: bị từ chối; `RSTO`/`RSTR`: ngắt kết nối bằng RST).
3. `history` (**230 lớp** trên Train): Chuỗi ký tự lịch sử cờ gói tin theo thời gian (`S`: chỉ có SYN đi ra; `ShADadFf`: bắt tay đầy đủ + truyền dữ liệu 2 chiều + đóng FIN; `ShADar`: ngắt giữa chừng bằng RST; `Dd`: UDP 2 chiều; `"UNKNOWN"` nằm tại chỉ số `218`).

### 4.3. Quy trình biến đổi chống rò rỉ dữ liệu & đồng bộ Train / Serve

1. **Xử lý giá trị khuyết Zeek (`-`, `(empty)`, `""`):**
   - Với 9 cột số: `pd.to_numeric(df[col], errors='coerce').fillna(0.0)` rồi ép `np.float32`. Mọi dấu `-` hoặc `(empty)` đều thành `0.0`.
   - Với 3 cột phân loại: `df[col].fillna('UNKNOWN').astype(str).replace({'-': 'UNKNOWN', '(empty)': 'UNKNOWN', '': 'UNKNOWN'})`.
2. **Mã hóa phân loại không rò rỉ:**
   - Trong `prepare_features()` của [train_pipeline.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/train_pipeline.py), khởi tạo `OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)` và **chỉ gọi `.fit()` trên `train_df`**.
   - Bọc từng cột bằng `SingleColOrdinalWrapper` (lưu `.classes_` và mapping dict trong bundle) để các script cũ hoặc server live tra cứu từng cột trực tiếp với fallback `-1` khi gặp chuỗi mới ngoài tập Train (không crash như `LabelEncoder`).
3. **Chuẩn hóa số học tách nhánh theo thuật toán:**
   - `StandardScaler` **chỉ gọi `.fit()` trên 9 cột số học của `train_df`**, có kiểm tra cứng `assert scaler.mean_.shape == (9,)`.
   - **Logistic Regression** nhận ma trận `[scaled_9, encoded_3]` (vì mô hình tuyến tính cần các biến số cùng thang đo).
   - **4 mô hình cây (Decision Tree, Random Forest, XGBoost, LightGBM)** nhận ma trận `[raw_9, encoded_3]` dạng `np.float32` để cây quyết định cắt ngưỡng trực tiếp trên giá trị thật (như cổng `23`, `60 bytes`).
4. **Một hàm trích xuất duy nhất (`extract_features`):**
   - Toàn bộ script kiểm định (`compute_roc.py`, `evaluate_multiclass.py`, `evaluate_shap.py`, `evaluate_ablation.py`, `evaluate_ood.py`, `generate_fig6.py`, `test_quick_audit.py`) và `train_pipeline.py` (trên tập Test) đều gọi chung `extract_features(df, ordinal_encoder, scaler=None)` tại [nids_encoders.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/nids_encoders.py), đảm bảo logic tiền xử lý đồng nhất 100% giữa lúc train và lúc suy luận.

---

## 5. Bước 4: Huấn luyện 5 Mô hình Nhị phân, Đa lớp 6 Hành vi & Đóng gói ([train_pipeline.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/train_pipeline.py))

### 5.1. Cấu hình siêu tham số & đối sánh 5 thuật toán Nhị phân

Hàm `train_binary_benchmark()` huấn luyện lần lượt 5 mô hình trên **4,557,036 luồng Train** và đo toàn bộ chỉ số trên **1,139,259 luồng Test** (số liệu xuất tại [benchmark_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/benchmark_results.csv) và [roc_auc_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/roc_auc_results.csv)):

| Mô hình                        | Siêu tham số thực tế trong `train_pipeline.py`                                                             | Đầu vào            | Accuracy                    | F1-Score                      | ROC-AUC            | PR-AUC             | Train Time       | Batch Infer (1.14M) |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------------- | --------------------- | --------------------------- | ----------------------------- | ------------------ | ------------------ | ---------------- | ------------------- |
| **Logistic Regression**    | `max_iter=200, random_state=42`                                                                                | `[scaled_9, enc_3]` | 98.85% (0.988457)           | 99.37%                        | 0.992799           | 0.998782           | 77.98s           | 0.09s               |
| **Decision Tree**          | `max_depth=12, random_state=42`                                                                                | `[raw_9, enc_3]`    | 99.99% (0.999925)           | 100.00% (0.999959)            | 0.999772           | 0.999956           | 55.93s           | 0.14s               |
| **Random Forest**          | `n_estimators=25, max_depth=12, n_jobs=-1, random_state=42`                                                    | `[raw_9, enc_3]`    | 99.89% (0.998945)           | 99.94%                        | 0.999969           | 0.999997           | 70.61s           | 0.66s               |
| **XGBoost**                | `n_estimators=100, max_depth=6, lr=0.1, eval_metric='logloss', tree_method='hist', n_jobs=-1, random_state=42` | `[raw_9, enc_3]`    | 99.98% (0.999767)           | 99.99%                        | 0.999949           | 0.999995           | 27.58s           | 1.01s               |
| **LightGBM (Triển khai)** | `n_estimators=100, max_depth=6, lr=0.1, n_jobs=-1, random_state=42`                                            | `[raw_9, enc_3]`    | **99.99%** (0.999917) | **99.9955%** (0.999955) | **0.999992** | **0.999999** | **20.30s** | 1.52s               |

**Lý do chọn LightGBM làm mô hình triển khai chính:**

1. Dẫn đầu cả **ROC-AUC (0.999992)** lẫn **PR-AUC (0.999999)** trên tập Test 1.14 triệu dòng, đồng thời thời gian huấn luyện nhanh nhất (**20.30s**).
2. Độ chính xác trên lớp Benign: FPR chỉ **0.08%** (`81/99,592` mẫu bị nhầm; Specificity = **99.92%**).
3. Suy luận đơn luồng qua LightGBM C++ Booster API (`model.booster_.predict(X, num_threads=1)`) tránh overhead khởi tạo OpenMP theo từng gói tin, đạt **0.0906 ms/flow** (trung bình 1.000 lần đo trong Notebook `02_IoT23_Model_Evaluation_and_Testing.ipynb`).

### 5.2. Mô hình Đa lớp 6 Hành vi (`train_multiclass_model`)

- **Cách gán 6 nhãn (`vectorize_attack_classes`):** Kiểm tra theo thứ tự ưu tiên từ cụ thể đến tổng quát dựa trên `label`, `detailed-label`, `scenario_tag`:
  `Benign` (khi `label` chứa `'benign'` hoặc `detailed-label == '-'` và không chứa `'malicious'`) -> `Torii (C&C)` (khi `scenario_tag`/`detailed-label` chứa `'Torii'`) -> `C&C (Generic)` -> `DDoS` -> `PortScan` -> `Attack/BruteForce` -> mặc định `'Other_Malicious'` (được ghi đếm riêng và loại trước bước `transform` nếu có).
- **Xử lý mất cân bằng cực đoan bằng `sample_weight`:** Trong tập Train có tới hàng triệu luồng PortScan nhưng chỉ có **28 luồng `Torii (C&C)`**. Code tính trọng số nghịch đảo tần suất cho từng lớp: `class_weights[cls] = total_samples / (6 * count)` và truyền `sample_weight` vào `LGBMClassifier(n_estimators=100, max_depth=6, learning_rate=0.1, objective='multiclass', num_class=6, random_state=42)`.
- **Kết quả trên 1,139,259 luồng Test ([multiclass_evaluation_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/multiclass_evaluation_results.csv)):** Accuracy = **99.94%** (`99.935%`), Macro F1 = **97.95%**.

| Lớp hành vi (thứ tự `target_encoder.classes_`) | Số mẫu Test | Multiclass Precision | Multiclass Recall  | Multiclass F1 | Binary @ 0.5 Recall / TNR    |
| ---------------------------------------------------- | ------------- | -------------------- | ------------------ | ------------- | ---------------------------- |
| `Attack/BruteForce`                                | 1,487         | 95.86%               | 99.60% (1,481)     | 97.69%        | Recall 99.60% (1,481/1,487)  |
| `Benign`                                           | 99,592        | 99.97%               | 99.94% (99,534)    | 99.96%        | TNR 99.92% (99,511/99,592)   |
| `C&C (Generic)`                                    | 3,060         | 84.33%               | 96.70% (2,959)     | 90.09%        | Recall 99.97% (3,059/3,060)  |
| `DDoS`                                             | 2,961         | 100.00%              | 99.97% (2,960)     | 99.98%        | Recall 99.97% (2,960/2,961)  |
| `PortScan`                                         | 1,032,157     | 99.99%               | 99.94% (1,031,583) | 99.97%        | Recall 99.9997%              |
| `Torii (C&C)`                                      | 2             | 100.00%              | 100.00% (2/2)      | 100.00%       | Recall **0.00%** (0/2) |

### 5.3. Cấu trúc 2 tệp đóng gói `.joblib`

- **`iot_nids_bundle.joblib`** (`SHA-256: 92C163BCF97334EBC0358BCBF1E50FB6C2DD496EEA89DC25324F02299F8374F9`):
  - Chứa các khóa: `model` (`LGBMClassifier` Binary), `encoders` (dict 3 `SingleColOrdinalWrapper`), `ordinal_encoder` (`OrdinalEncoder`), `scaler` (`StandardScaler` 9 cột), `features` (`ALL_FEATURES`), `numeric_cols`, `categorical_cols`, `provenance`.
- **`iot_nids_multiclass_bundle.joblib`** (`SHA-256: 8AD3992BE830D820A1CEFB30B69EF7CE05C9F5B0357317602E37703ECEDE68C0`):
  - Chứa toàn bộ khóa trên cộng thêm `target_encoder` (`LabelEncoder` 6 lớp), `class_names`, `accuracy`, `macro_f1`.

---

## 6. Bước 5: Kiểm định Khoa học Nâng cao (Chi tiết từng Script Đánh giá)

| Script                                                                                            | Dữ liệu & Phương pháp                                                                                                                                                                                                                                                                                                                                                                                                                              | Kết quả đầu ra chính & Ý nghĩa                                                                                                                                                                                                                                                                                                                                                                                 |
| ------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [compute_roc.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/compute_roc.py)                 | Nạp `usecols=ALL_FEATURES+['label']` của `test_set.csv` (1.14M) và `train_set.csv` (4.557M); lấy trực tiếp LightGBM từ bundle và chạy đối chứng 4 mô hình còn lại để tính xác suất `predict_proba` chính xác tới 6 chữ số thập phân.                                                                                                                                                                                | Xuất [roc_auc_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/roc_auc_results.csv) (LightGBM ROC-AUC `0.999992`, PR-AUC `0.999999`) + `report_assets/fig15_roc_curves.png`.                                                                                                                                                                                                                              |
| [evaluate_multiclass.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/evaluate_multiclass.py) | Nạp cả 2 bundle và `test_set.csv`. Phần 1 đo Recall từng họ/từng kịch bản của Binary model (không gán giả Precision=1.0). Phần 2 đo Precision/Recall/F1 từng lớp của Multiclass 6 lớp.                                                                                                                                                                                                                                            | Xuất [multiclass_evaluation_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/multiclass_evaluation_results.csv) + `report_assets/figure_multiclass_confusion_matrix.png`.                                                                                                                                                                                                                                     |
| [evaluate_shap.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/evaluate_shap.py)             | Lấy mẫu phân tầng **10,000 luồng** từ toàn bộ `test_set.csv` (`random_state=42`), gọi Native TreeSHAP qua `booster.predict(X_sample, pred_contrib=True)` và tính trung bình tuyệt đối đóng góp log-odds.                                                                                                                                                                                                                  | Xuất [shap_feature_importance.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/shap_feature_importance.csv) + `report_assets/fig24_shap_summary.png`. Top 4: `id.resp_p` (1.8130), `proto` (1.7338), `orig_ip_bytes` (0.4972), `history` (0.4791).                                                                                                                                                            |
| [evaluate_ablation.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/evaluate_ablation.py)     | (1) Permutation Importance trên 50,000 mẫu phân tầng Test (`n_repeats=3`); (2) Huấn luyện lại LightGBM thật trên 4.557M dòng Train khi loại bỏ từng nhóm đặc trưng để kiểm chứng độ bền.                                                                                                                                                                                                                                      | Xuất [permutation_importance_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/permutation_importance_results.csv), [ablation_study_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/ablation_study_results.csv) + `figure_ablation_study.png`. Khi bỏ cả 2 Port, F1 chỉ giảm `-0.440%` (từ `0.999955` xuống `0.995554`), chứng minh mô hình không phụ thuộc mù quáng vào số cổng. |
| [evaluate_ood.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/evaluate_ood.py)               | Kiểm thử Leave-One-Scenario-Out trên 4 họ (`Hakai`, `Muhstik`, `Mirai-Var`, `Torii`): mỗi fold **chỉ train trên `train_set.csv` trừ họ hold-out**, fit mới hoàn toàn `OrdinalEncoder` trên fold train, và test cùng **Fixed Benign Hold-out Pool 50,000 mẫu** lấy 100% từ `test_set.csv` (0% trùng lặp). Đồng thời kiểm chứng trên toàn bộ 6,495 luồng Torii thô (`Capture-20-1` & `21-1`). | Xuất [ood_evaluation_results.csv](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/ood_evaluation_results.csv) + `fig23_loso_ood_matrix.png`, `ood_results.png`. Xem bảng số liệu chi tiết bên dưới.                                                                                                                                                                                                              |

### Kết quả OOD / LOSO từ `ood_evaluation_results.csv`

| Kịch bản kiểm thử                                              | Số dòng Train | Mẫu Test (Mal / Ben) | Recall (@ 0.5)           | F1 (@ 0.5)       | ROC-AUC          | PR-AUC |
| ------------------------------------------------------------------ | --------------- | --------------------- | ------------------------ | ---------------- | ---------------- | ------ |
| `LOSO_Muhstik`                                                   | 4,437,068       | 29,159 / 50,000       | 84.70%                   | **91.19%** | 0.9595           | 0.9480 |
| `LOSO_Torii` *(0 Torii trong train)*                           | 4,551,801       | 30 / 50,000           | 0.00% (0/30)             | 0.00%            | **0.9783** | 0.0191 |
| `LOSO_Mirai-Var`                                                 | 4,538,607       | 4,339 / 50,000        | 0.48% (21/4,339)         | 0.95%            | 0.8187           | 0.2840 |
| `LOSO_Hakai`                                                     | 4,548,655       | 1,601 / 50,000        | 0.00% (0/1,601)          | 0.00%            | 0.00004          | 0.0202 |
| `Deployed_Bundle_on_Torii_Raw` *(có 28/30 Torii trong train)* | 4,557,036       | 30 / 6,465            | **36.67%** (11/30) | 53.66%           | 1.0000           | 1.0000 |
| `Strict_OOD_on_Torii_Raw` *(0 Torii trong train)*              | 4,551,801       | 30 / 6,465            | 0.00% (0/30)             | 0.00%            | **0.9998** | 0.9432 |

**Kết nối kiến trúc:** Các chỉ số OOD/LOSO trên cho thấy khi gặp họ C&C ẩn danh cực hiếm như Torii (chỉ 30 luồng trong 5.69M bản ghi), mô hình ML thuần dù xếp hạng xác suất rất tốt (`ROC-AUC = 0.9783 - 0.9998`) vẫn có xác suất thô dưới ngưỡng cứng `0.5` và lọt gói. Đó là cơ sở khoa học để thiết kế thêm tầng **Hybrid-L2** tại Guardian Server.

---

## 7. Bước 6: Vận hành Hệ thống Live Demo 3 Bên, Hybrid-L2 & Cầu nối Zeek (`live_demo/`)

### 7.1. Luồng tương tác giữa 4 tiến trình

```mermaid
sequenceDiagram
    participant Attacker as "Bên 1: Attacker Console (:9090)"
    participant Zeek as "Zeek Bridge (live_pcap_bridge.py)"
    participant Guardian as "Bên 2: AI NIDS Guardian SOC (:5000)"
    participant Victim as "Bên 3: Victim IoT Server (:8088 / :2323)"

    Attacker->>Victim: "Kết nối TCP Telnet :2323 (khi tấn công Brute-Force)"
    Attacker->>Guardian: "POST /api/inspect_flow (JSON 12 đặc trưng + src_ip)"
    Zeek->>Guardian: "POST /api/inspect_flow (parse dòng conn.log thực tế)"
    Note over Guardian: "1. Check Blacklist trước -> 2. LightGBM Binary -> 3. Hybrid-L2 -> 4. Multiclass 6 lớp"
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

### 7.2. Đường đi của 1 luồng mạng bên trong `ai_nids_guardian_server.py` (`inspect_single_flow`)

Mỗi JSON gửi tới `POST /api/inspect_flow` được hàm `inspect_single_flow(flow_dict)` xử lý tuần tự theo đúng 7 bước:

1. **Làm sạch & dựng vector 12 chiều:** Trích `src_ip`, `id.resp_p` (qua `_safe_int`, xử lý an toàn `"-"`/`"(empty)"` -> `0`). Hỗ trợ cả `src_port` lẫn `id.orig_p`. Với 3 cột phân loại, đổi `"-"` / `"(empty)"` / `""` thành `"UNKNOWN"` rồi tra trực tiếp `encoder_maps[col].get(raw_str, -1)`.
2. **Suy luận L1 (Binary Booster):** Chạy `booster.predict(X_arr, num_threads=1)[0]` để lấy `prob_malicious`, tính `pred = 1` nếu `>= 0.5`.
3. **Kiểm tra L2 (Hybrid-L2 khi được bật):**
   - **Luật L2.1 (Cổng C&C nhạy cảm):** Bắt ngay nếu `id.resp_p` thuộc `[4444, 6667, 8443]`.
   - **Luật L2.2 (Cửa sổ trượt quét cổng):** Ghi `(now_ts, dst_p)` vào `ip_port_history[src_ip]`, xóa các mục quá `60.0` giây, kích hoạt cảnh báo nếu số cổng đích phân biệt `>= 5`. Khi vượt `MAX_TRACKED_IPS = 10000`, tự động dọn IP hết hạn hoặc cắt bớt IP cũ để chống tràn RAM.
4. **Phân loại hành vi chi tiết:** Nếu `pred == 1` và có `multi_booster`, chạy tiếp LightGBM Multiclass 6 lớp; nếu Multiclass lỗi hoặc chỉ L2 kích hoạt thì dùng fallback `classify_botnet_behavior()`.
5. **Quyết định IPS & Blacklist Gate dưới `soc_lock`:**
   - **Kiểm tra `src_ip in soc_state["blocked_ips"]` TRƯỚC TIÊN:** Nếu IP đã nằm trong Blacklist thì **luôn luôn `BLOCK`** và tăng `blocked_requests` + `blocked_ips[src_ip]["count"]` đúng 1 lần — triệt tiêu lỗ hổng gửi gói Benign giả danh để lách khóa và lỗi double-count.
   - Nếu IP chưa khóa nhưng bị L1 hoặc Hybrid-L2 phát hiện và `auto_block_enabled = True`: thêm IP vào `blocked_ips` (sau `_cap_blocked_ips()` giữ giới hạn `MAX_TRACKED_IPS = 10000`) và trả `BLOCK`.
6. **Cập nhật thống kê Dashboard:** Tính độ trễ trung bình trượt EMA (`0.85 * old + 0.15 * elapsed_ms`), chèn đầu danh sách `flow_logs` (giữ tối đa 120 dòng gần nhất).
7. **Bảo mật Web SOC & API quản trị:**
   - Mọi `/api/admin/*` (`toggle_autoblock`, `toggle_l2`, `block_ip`, `unblock_ip`, `clear_logs`, `export_csv`) bắt buộc kiểm tra header `X-SOC-Token` bằng `hmac.compare_digest` (token bắt buộc đặt qua biến môi trường `SOC_ADMIN_TOKEN`).
   - Không nhúng token vào mã HTML trả về trên `GET /` (admin nhập vào ô `<input type="password" id="socTokenInput">`, lưu `sessionStorage`), không trả header `Access-Control-Allow-Origin: *`, và escape toàn bộ chuỗi hiển thị trên UI bằng `escapeHtml()` để chống Stored XSS.

### 7.3. Chức năng cụ thể của 3 thành phần còn lại trong `live_demo/`

- **[attacker_botnet_console.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/live_demo/attacker_botnet_console.py) (cổng `9090`):**
  - Chạy Web UI hoặc chế độ tự động `--auto-demo` cho 5 kịch bản (tổng 4 Benign + 28 Malicious flows):
    1. `benign_traffic` (**4 flows**): 4 cổng `[443, 123, 53, 8088]` (`udp` `Dd` cho `53/123`; `tcp` `SF` `ShADadFf` cho `443/8088`).
    2. `mirai_port_scan` (**8 flows**): quét 8 cổng `[23, 2323, 22, 80, 5555, 8080, 7547, 37215]`, trạng thái `S0`, `history="S"`, `orig_bytes=0`, `orig_ip_bytes=60`.
    3. `mirai_bruteforce` (**6 flows**): thử 6 cặp tài khoản Telnet cổng `2323` (`RSTO`, `ShADar`) **kèm mở kết nối socket TCP thật** tới cổng `2323` của Victim và gửi payload `root\r\nvizxv\r\n`.
    4. `torii_cnc` (**4 flows**): beaconing phiên dài (`2.5–12.0s`), payload nhỏ qua 4 luồng trên `[4444, 6667, 4444, 8443]`, `conn_state="SF"`, `history="ShADadFf"`.
    5. `hajime_ddos` (**10 flows**): SYN flood dồn dập (`orig_pkts=120`, `orig_bytes=0`, `orig_ip_bytes=4800`, `conn_state="S0"`, `history="S"`).
  - Bảo vệ SSRF bằng [ssrf_guard.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/live_demo/ssrf_guard.py): chỉ chấp nhận `http`/`https` tới `localhost` hoặc IP LAN private (resolve DNS cho host cấu hình), chặn userinfo/unspecified/reserved/multicast/link-local và HTTP redirect.
- **[blue_team/iot_network_sensor.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/blue_team/iot_network_sensor.py) & [live_demo/victim_iot_server.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/live_demo/victim_iot_server.py) (HTTP `8088` + Telnet `2323` + Decoy/UDP `1230`):**
  - `iot_network_sensor.py` (sử dụng hàm `render_iot_portal_html()` dùng chung từ `victim_iot_server.py`) lắng nghe socket TCP/UDP thật đa luồng (giới hạn `Semaphore(64)`), đọc đăng nhập Telnet với deadline `5.0s`, tự đo đặc trưng luồng gửi về Guardian `:5000` và cắt `TCP RST` ngay lập tức trước khi ghi log đối với IP đã nằm trong Blacklist.
  - Mọi `GET /`, `/index.html` và `POST /api/user_action` (`{sync_ntp, send_mqtt, toggle_lock}`) đều kiểm tra với Guardian theo chế độ Fail-Closed (`403` khi bị chặn, `503` khi mất kết nối NIDS); các đường dẫn GET lạ trả `404`.
- **[red_team/blackbox_attacker.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/red_team/blackbox_attacker.py) (cổng `9091` — 100% Standalone Black-Box):**
  - Module tách độc lập chỉ dùng thư viện chuẩn Python (zero dependency, không gọi `:5000`), phát động 6 kịch bản probe TCP/HTTP thật; `/api/launch` yêu cầu biến môi trường `RED_CONSOLE_TOKEN` (`X-Red-Console-Token`).
- **[live_pcap_bridge.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/live_demo/live_pcap_bridge.py):**
  - Bộ parse `conn.log` Zeek theo thời gian thực (mặc định `seek-to-end`, hỗ trợ `--from-start` và tự mở lại khi đổi inode/truncate), chỉ cho phép đích `localhost`/IP literal qua `ssrf_guard`, tự cập nhật schema theo dòng `#fields`, chuyển đổi trường số khuyết `"-"`/`"(empty)"` bằng `_clean_num()`. Hỗ trợ `--dry-run`.

### 7.4. Kết quả đo thực tế của Live Demo (`demo_results_summary.json`)

Chạy tự động qua [run_demo_and_capture.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/run_demo_and_capture.py) (3 vòng liên tiếp cho mỗi chế độ, **reset sạch Blacklist và log giữa mỗi vòng** bằng `/api/admin/clear_logs`):

- **Độ trễ HTTP E2E `/api/inspect_flow` (100 reqs):** Mean = **9.716 ms**, P95 = **26.674 ms** (EMA suy luận ML trên Guardian: **0.56–0.63 ms**).
- **Chế độ `ML-Only`:** ML phát hiện trực tiếp **21/28 (75.0%)**; nhờ Blacklist chặn thêm 6 luồng tái kết nối từ IP đã lộ -> tổng chặn **27/28 (96.4%)** (lọt `1/4` luồng đầu của Torii C&C); Benign bị chặn nhầm **0/4 (0.0%)**.
- **Chế độ `Hybrid-L2`:** ML trực tiếp **21/28** + L2 bắt luồng Torii đầu (`1/28`) + Gate reblock (`6/28`) -> chặn **28/28 (100.0%)**, Benign bị chặn nhầm **0/4 (0.0%)**.

---

## 8. Bước 7: Vai trò các Script Biểu đồ, Báo cáo & Kiểm thử Tự động

### 8.1. Nhóm Script sinh biểu đồ & tạo tài liệu (`scripts/`)

- [generate_eda_figures.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/generate_eda_figures.py): Sinh loạt hình EDA bổ sung (`fig09`–`fig15`) từ dữ liệu thật `train_set.csv`/`test_set.csv`.
- [generate_advanced_eda.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/generate_advanced_eda.py): Sinh 6 biểu đồ EDA chuyên sâu (`fig17`–`fig22`) như phân bố thời lượng, tương quan đặc trưng và quét ngưỡng phát hiện.
- [generate_fig4.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/generate_fig4.py), [generate_fig6.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/generate_fig6.py): Đọc trực tiếp `iot_nids_bundle.joblib` và `test_set.csv` để vẽ `fig4_feature_importance.png` (LightGBM gain/split) và `fig6_confusion_matrix.png` (1,139,259 luồng Test).
- [generate_benchmark_figures.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/generate_benchmark_figures.py), [generate_slide_figures_task2.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/generate_slide_figures_task2.py): Vẽ `fig5_model_benchmark.png`, `fig16_time_comparison.png`, `per_family_recall.png`, `ablation.png` (300 DPI) từ các file CSV kết quả.
- [run_demo_and_capture.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/run_demo_and_capture.py): Tự động khởi chạy 3 server, reset sạch blacklist giữa từng vòng đo, đo HTTP E2E latency, chụp ảnh màn hình Dashboard/Attacker/Victim bằng Edge Selenium, vẽ `demo_scenarios.png` và ghi `demo_results_summary.json`.
- [build_full_docx_report.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/build_full_docx_report.py) & [build_full_pptx_slides.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/build_full_pptx_slides.py): Dựng [Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx) (55 trang PDF) và [Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx) (14 slide).

### 8.2. Ba tuyến Kiểm thử & Xác minh Tự động

1. **[tests/test_nids_full_suite.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/tests/test_nids_full_suite.py) + [tests/test_blue_red_separation.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/tests/test_blue_red_separation.py) — 36/36 PyTest PASSED (29 full-suite + 7 tách Blue/Red):**
   - *Latency (2 test):* Đo suy luận đơn luồng LightGBM `< 0.5 ms` và toàn trình `inspect_single_flow`.
   - *Anti-Leakage & Bundle (3 test):* Cấu trúc 12 đặc trưng trong bundle, `scaler.mean_.shape == (9,)` vô điều kiện, ánh xạ lớp đã biết trên `OrdinalEncoder`.
   - *Live Demo, Bảo mật & Regression (20 test):* Chống bypass blacklist, chống double-count, xác thực `X-SOC-Token` & bắt buộc biến môi trường `SOC_ADMIN_TOKEN`, Hybrid-L2 (`l2_triggered_count == 1`, 4 luồng đầu sliding-window `False`), Victim Fail-Closed & `act` whitelist/body drain & Telnet honeypot đa luồng, Attacker `/api/launch`/resilience/`ssrf_guard`, Guardian `1e999`/`400`/`413`/normalized IP/`MAX_PORTS_PER_IP`, cầu nối `live_pcap_bridge`, `binary_label` & temporal split.
2. **[test_quick_audit.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/test_quick_audit.py) — PASS:**
   - Kiểm tra đồng bộ 5 phần: tài liệu báo cáo/slide/biểu đồ, bundle & provenance (`scaler(9,)` + Multiclass 6 lớp), chạy thực nghiệm 5,000 mẫu mù (Accuracy **>= 99.9%**, F1/ROC-AUC tính lại từ `predict_proba`, single-flow C++ Booster mean & p95 `< 0.5 ms` — chuẩn repo-wide `0.0906 ms/flow` theo Notebook 02), script tái lập và cấu trúc Demo 3 bên.
3. **[verify_report_numbers.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/verify_report_numbers.py) (`--check-git-clean`) — 7/7 PASS 100%:**
   - Đối soát chéo không để sót số liệu cũ giữa 7 file CSV + JSON summary, 2 bundle `.joblib`, file DOCX + XML, file PPTX, 2 file PDF, các tài liệu Markdown + Guardian Server và trạng thái sạch của Git.

---

## 9. Bước 8: Thứ tự Chạy Toàn Bộ Pipeline & Lệnh Thao tác Nhanh

### 9.1. Chạy tái lập toàn bộ từ dữ liệu thô (khi có đủ 11 tệp `.labeled`)

```powershell
cd c:\Study\HocKy6\IoT_NIDS_Pipeline

# Bước 1: Hợp nhất 11 kịch bản Zeek .labeled -> IoT23_Diverse_Combined_1GB.csv (~5.69M dòng)
python scripts/build_combined_dataset.py

# Bước 2: Chia Stratified 80/20 -> train_set.csv (4.557M) & test_set.csv (1.139M)
python scripts/split_iot23.py
python scripts/sample_test_flows.py

# Bước 3 & 4: Tiền xử lý 12 đặc trưng, huấn luyện 5 Binary + Multiclass 6 lớp, xuất .joblib & benchmark_results.csv
python train_pipeline.py

# Bước 5: Chạy bộ đánh giá khoa học & sinh biểu đồ báo cáo
python scripts/compute_roc.py
python scripts/evaluate_multiclass.py
python scripts/evaluate_shap.py
python scripts/evaluate_ablation.py
python scripts/evaluate_ood.py
```

### 9.2. Lệnh kiểm tra nhanh, kiểm thử & chạy Demo hàng ngày (không cần dữ liệu gốc 900 MB)

```powershell
cd c:\Study\HocKy6\IoT_NIDS_Pipeline

# 1. Chạy toàn bộ 36 bài kiểm thử PyTest (29 full-suite + 7 tách Blue/Red & an toàn batch cmd.exe)
python -m pytest tests/test_nids_full_suite.py tests/test_blue_red_separation.py -v --junitxml=tests/pytest_results.xml

# 2. Chạy kiểm toán nhanh trên 5,000 mẫu mù có sẵn trong repo
python test_quick_audit.py

# 3. Kiểm định nhất quán toàn bộ báo cáo, slide, CSV, bundle và Git
python scripts/verify_report_numbers.py --check-git-clean

# 4. Kiểm thử cầu nối Zeek và kiểm kê danh sách 11 file nguồn ở chế độ không ghi đè
python live_demo/live_pcap_bridge.py --dry-run
python scripts/build_combined_dataset.py --dry-run

# 5. Khởi chạy Live Demo Blue Team (:5000/:8088/:2323) & Red Team Black-Box (:9091)
$env:SOC_ADMIN_TOKEN = "nhom4-soc-2026"; .\blue_team\start_blue_team.bat
$env:RED_CONSOLE_TOKEN = "red-token-2026"; .\red_team\start_red_team.bat
```

> **Lưu ý khi chạy Demo qua mạng hoặc máy có Proxy:** Nếu biến môi trường `HTTP_PROXY`/`HTTPS_PROXY` đang bật, hãy thêm `NO_PROXY=127.0.0.1,localhost` để lưu lượng kiểm tra cục bộ giữa 3 server không đi qua proxy.
