# BÁO CÁO KỸ THUẬT V2.2 — MỞ RỘNG TOÀN BỘ 23 KỊCH BẢN STRATOSPHERE IoT-23, DATA HYGIENE, ĐIỀU CHUẨN LIGHTGBM & XỬ LÝ MẤT CÂN BẰNG `20.5:1`

- **Nhánh Git triển khai:** `main` (đã merge từ `feat/iot23-full-23-scenarios` qua PR #1 và `feat/minh-23s-eda-shap-redteam-qa` qua PR #2)
- **Nguyên tắc cô lập an toàn:** Toàn bộ hệ thống Baseline 11 kịch bản V1 (`main`, `fix/iot-ponytail-001`, `train_set.csv`, `test_set.csv`, `IoT23_Diverse_Combined_1GB.csv`) được **giữ nguyên vẹn 100%** không ghi đè. Khi cần quay về V1: `git checkout main`.
- **Nguồn dữ liệu kiểm chứng:** `data_23s/scenario_inventory_23.csv`, `data_23s/hygiene_audit.json`, `data_23s/evaluation_23s_summary.json`, `data_23s/imbalance_comparison.json`.

---

## 1. CHIẾN LƯỢC KỊCH BẢN B & KIỂM KÊ TOÀN BỘ 23/23 KỊCH BẢN

Khi mở rộng từ 11 kịch bản (`5.69M` dòng) lên **đủ 23/23 kịch bản** trong tệp nén `iot_23_datasets_small.tar.gz` (~8.8 GB nén -> >100 triệu dòng thô nếu giải nén hết), việc gộp thẳng toàn bộ sẽ khiến 5 capture khổng lồ (`39-1`, `43-1`, `17-1`, `33-1`, `52-1` — mỗi file từ 19M đến 73M dòng) đè bẹp hoàn toàn các họ botnet tinh vi (`Torii` 30 luồng độc hại, `Capture-44-1` 237 luồng, 3 Honeypots sạch 1,956 luồng).

Do đó, [scripts/build_23scenarios_dataset.py](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/scripts/build_23scenarios_dataset.py) thực hiện **Chiến lược Kịch bản B (Streaming Stratified Cap)**:
- Đọc streaming trực tiếp từng entry trong `.tar.gz`, **không giải nén >20 GB ra ổ đĩa**.
- Giữ **100% số dòng** cho các file nhỏ (`<= ~45 MB`).
- Lấy mẫu sải bước đều (**Stride Sampling**) với trần tối đa **`250,000` dòng/kịch bản** cho các capture khổng lồ (13 capture lớn, tổng ước tính ~313 triệu dòng thô trước khi sải bước; bảng kê chi tiết 23 capture trong `data_23s/scenario_inventory_23.csv`).
- Tổng dữ liệu thu sau bước Streaming đạt **`3,452,765` luồng thô** trên đủ **23/23 kịch bản** (`20` kịch bản mã độc + `3` Honeypot sạch, bổ sung thêm họ mới **`Okiru`** và nhiều biến thể DDoS/C&C mới).

---

## 2. PHÁT HIỆN & XỬ LÝ DATA HYGIENE (`274,073` DÒNG NHIỄU XUNG ĐỘT NHÃN)

Trong bước chạy thử nghiệm đầu tiên trên 23 kịch bản, khi đánh giá chéo mô hình phát hiện nghịch lý: tỷ lệ báo động giả (`FPR`) vọt lên cao bất thường dù độ chính xác trên 3 Honeypots sạch đạt >99%. Kiểm tra phân bố `label` theo từng capture phát hiện **lỗi nhiễu xung đột nhãn (Label Conflict Noise)** tại đúng 2 capture mới:
- **`CTU-IoT-Malware-Capture-35-1` (Mirai):** `197,535` luồng `TCP` quét cổng Telnet `id.resp_p = 23` trạng thái `S0` nhưng trong file gốc lại bị gắn nhãn `Benign` (`-`).
- **`CTU-IoT-Malware-Capture-43-1` (Mirai/Okiru):** `76,538` luồng `TCP` quét cổng `id.resp_p = 23` trạng thái `S0` bị gắn nhãn `Benign` (`-`).
- **Bằng chứng khẳng định là nhiễu:**
  1. Cả **3 bộ Honeypot Benign thật (`4-1`, `5-1`, `7-1`)** có đúng **`0` dòng** `TCP Port 23 S0 Benign`.
  2. Các capture chuẩn như `Capture-1-1` và `Capture-9-1` gán gần **`100%` Malicious** cho cùng vector đặc trưng (`TCP`, `id.resp_p = 23`, `conn_state = S0`, `history = S`).
  3. Capture `33-1` (`6,389` dòng Benign cổng cao khác) được **giữ nguyên** để không làm mất neo Benign hợp lệ trên các cổng khác.

Sau khi áp dụng 1 quy tắc Data Hygiene minh bạch (loại tổng cộng **`274,073` dòng nhiễu** = `219,256` dòng ở Train + `54,817` dòng ở Test):
- **Tập sạch (`clean_3.178M`):** `3,178,692` luồng (`train_23s.parquet` = **`2,542,956`**, `test_23s.parquet` = **`635,736`**).
- **Đối chứng minh bạch (`data_23s/evaluation_23s_summary.json`):**
  - Trên **`test_23s.parquet` (635,736 sạch nhiễu):** Accuracy **`99.9912%`**, F1 **`99.9954%`**, ROC-AUC **`0.999998`**, PR-AUC **`1.000000`**, **`FPR = 0.1384%` (`41 / 29,620`)**, `FN = 15`.
  - Trên **`test_23s_raw_unfiltered.parquet` (690,553 chưa lọc):** Accuracy rơi xuống **`92.05%`**, `FPR = 64.97%` (`54,858` FP — trong đó `54,817` chính là các gói tấn công Port `23 S0` bị gắn nhầm `Benign` mà AI đã bắt đúng).
  - Trên **3 Honeypots sạch thuần (`4-1`, `5-1`, `7-1`):** TNR đạt **`99.23%`**.

---

## 3. ĐIỀU CHUẨN LIGHTGBM KHẮC PHỤC LỖI BÁO NHẦM CỔNG `8088` (`0/50` SEEDS)

Sau khi huấn luyện lại trên 23 kịch bản, khi kiểm tra lại kịch bản Live Demo lưu lượng hợp lệ (`benign_traffic` cổng HTTP `8088` của `DUT-SmartCam-Pro-X1`), mô hình LightGBM cấu hình cũ (`max_depth=6, colsample_bytree=1.0, reg_lambda=0.0`) bị quá khớp vào một số nhánh cổng HTTP -> gây báo nhầm ngẫu nhiên tùy thuộc `random_state` của lưu lượng giả lập.

**Giải pháp kỹ thuật (`nids_encoders.py`):**
Cấu hình LightGBM Binary mới được điều chuẩn với `LGBMClassifier(n_estimators=250, max_depth=7, num_leaves=31, learning_rate=0.08, colsample_bytree=0.7, reg_lambda=5.0, random_state=42, n_jobs=-1, verbose=-1)`:
- `colsample_bytree=0.7`: ép mỗi cây chỉ được chọn 70% tập cột khi rẽ nhánh, giảm phụ thuộc đơn lẻ vào `id.resp_p` và `orig_ip_bytes`.
- `reg_lambda=5.0`: phạt L2 mạnh các trọng số lá cực đoan cho các mẫu hiếm.
- **Kết quả xác minh độc lập (`50` hạt giống ngẫu nhiên cổng `8088`):**
  - **`0 / 50` (0.00%)** luồng HTTP `8088` sạch bị gắn nhầm (`P(mal)` dao động ổn định từ `0.1064` đến `0.2882`, dưới rất xa ngưỡng `0.5`).
  - Luồng Telemetry giả lập thực tế của Sensor `8088`: `P(mal) = 0.1056` (An toàn `Benign`).
  - Luồng DDoS SYN Flood cổng `8080`: `P(mal) = 0.9999` (Bắt chuẩn `Malicious`).

---

## 4. PHÂN TÍCH & THỰC NGHIỆM CHIẾN LƯỢC DỮ LIỆU LỆCH `20.5:1`

Trên tập `train_23s` sau làm sạch: **`2,424,455` luồng Malicious (`95.34%`)** so với **`118,501` luồng Benign (`4.66%`)** -> tỷ lệ mất cân bằng **`20.46:1` (~`20.5:1`)** (nghiêm trọng gấp đôi mức `10.4:1` ở bản 11 kịch bản).

### 4.1. Ảnh hưởng nếu không xử lý đúng cách
1. **Dùng Accuracy làm thước đo:** Mô hình chỉ cần đoán toàn bộ là `Malicious` cũng đạt `95.34%` Accuracy — che giấu hoàn toàn các báo động giả trên Benign hoặc lỗi bỏ sót lớp thiểu số (`Torii` chỉ có `6` dòng Test trong `635,736` dòng).
2. **Dùng kỹ thuật ép cân bằng mù quáng (`SMOTE` / `class_weight='balanced'`) cho bài toán Nhị phân:** Trong bài toán NIDS, lớp Malicious gồm tới hơn 10 kiểu hành vi phân mảnh hoàn toàn khác nhau, trong khi lớp Benign tập trung quanh một số giao thức chuẩn. Khi gán `class_weight='balanced'` (`~20.5x` phạt cho Benign), thuật toán bị kéo ranh giới quá sâu sang phía Benign -> trên dữ liệu mạng thực tế (`Live Demo 32 luồng`), nhiều gói tấn công thật (như Mirai Scan / C&C) rơi xuống dưới ngưỡng `0.5`!

### 4.2. Thực nghiệm đối chứng 6 phương pháp (`data_23s/imbalance_comparison.json`)

| Phương Pháp Xử Lý Dữ Liệu Lệch | 23s Clean Acc | 23s F1 | 23s FPR | 23s FP / FN | Legacy 1.14M F1 | Demo ML-Direct | Demo Hybrid-L2 | Demo Benign FP | Đánh Giá Thực Chiến |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **1. Natural Prior + Threshold `0.50` (Đề xuất)** | **99.9912%** | **99.9954%** | **0.1384%** | `41 / 15` | **99.9925%** | **23 / 28** | **28 / 28** | **0 / 4** | **Tối ưu cân bằng tổng thể & bắt trọn Live Demo** |
| **2. Natural Prior + Threshold `0.75`** | 99.9909% | 99.9952% | 0.0945% | `28 / 30` | 99.9923% | — | — | — | Giảm 31.7% FP (`41 -> 28`) mà không cần train lại |
| **3. Natural Prior + Threshold `0.90`** | 99.9844% | 99.9918% | 0.0608% | `18 / 81` | 99.9901% | — | — | — | Giảm mạnh FPR xuống `0.06%`, FN tăng lên `81` |
| **4. Natural Prior + Threshold `0.95`** | 99.9750% | 99.9869% | 0.0405% | `12 / 147` | 99.9804% | — | — | — | Siêu chặt FPR (`0.04%`), đánh đổi `147` FN |
| **5. Soft Cost-Sensitive `{0:3, 1:1}`** | 99.9918% | 99.9957% | 0.0743% | `22 / 30` | 99.9928% | **7 / 28** | 15 / 28 | 0 / 4 | Rơi mạnh khả năng bắt ML thực tế (`23 -> 7/28`) |
| **6. Full `class_weight='balanced'`** | 99.9858% | 99.9926% | 0.0608% | `18 / 72` | 99.9879% | **9 / 28** | 22 / 28 | **1 / 4** | Vừa sụt bắt tấn công (`9/28`) vừa dính `1/4` FP |

**Kết luận chiến lược chuẩn nhất cho bài toán 2 lớp & 7 lớp:**
- **Tầng L1 Nhị phân:** **Giữ phân phối tự nhiên (không dùng `SMOTE` hay `class_weight='balanced'`) + Hiệu chỉnh ngưỡng hậu kỳ (`Threshold Tuning`)**, đặt ngưỡng mặc định `0.50` cho độ nhạy cao nhất trên Live Demo (`23/28 ML -> 28/28 Hybrid-L2, 0/4 FP`), đồng thời đánh giá chất lượng bằng bộ chỉ số kháng lệch **PR-AUC (`1.000000`)**, **FPR (`0.14%`)**, **F1-Score (`99.9954%`)**. Khi triển khai trong môi trường ưu tiên tuyệt đối tránh khóa nhầm, quản trị viên chỉ cần nâng ngưỡng lên `0.75–0.90` để kéo FPR về `0.06–0.09%`.
- **Tầng L1 Đa lớp 7 hành vi (`iot_nids_multiclass_bundle.joblib`):** Bắt buộc dùng **`sample_weight` tỷ lệ nghịch tần suất lớp** vì trong nội bộ 7 lớp có sự chênh lệch tới hàng chục nghìn lần giữa `PortScan` (`~1.58M` Train) và `Torii` (`24` Train). Nhờ vậy mô hình 7 lớp đạt **Macro F1 `98.59%`**, bắt đúng **`6/6 (100.00%)`** mẫu `Torii` và **`130,920/130,920 (100.00%)`** mẫu `Okiru`.

---

## 5. ĐỐI SÁNH TỔNG THỂ PHIÊN BẢN V1 (11 KỊCH BẢN) VS V2.2 (23 KỊCH BẢN)

| Hạng mục Đánh giá | Phiên bản V1 (11 Kịch bản — nhánh cũ) | Phiên bản V2.2 (23 Kịch bản — `main`) | Nhận Xét Chuyên Môn |
|---|---|---|---|
| **Độ phủ IoT-23** | 11/23 kịch bản (`9` Mal + `2` Honeypot) | **23/23 kịch bản (`20` Mal + `3` Honeypot)** | Phủ 100% họ botnet chuẩn IoT-23 (thêm `Okiru`, `44-1`, `7-1`...) |
| **Quy mô tập Train / Test sạch** | `4,557,036` / `1,139,259` | **`2,542,956` / `635,736`** (sau loại `274,073` nhiễu) | Cân bằng giữa các kịch bản nhờ trần `250k`, sạch xung đột nhãn |
| **Tỷ lệ lệch Mal : Ben** | `10.4 : 1` (`91.26%` / `8.74%`) | **`20.5 : 1` (`95.34%` / `4.66%`)** | Thực nghiệm chứng minh Natural + Threshold vượt `balanced` |
| **LightGBM Acc / F1 / ROC / PR** | `99.9917%` / `99.9955%` / `0.999992` / `0.999999` | **`99.9912%` / `99.9954%` / `0.999998` / `1.000000`** | Nâng ROC-AUC lên `0.999998`, PR-AUC lên `1.000000` |
| **FPR trên Clean Test** | `0.08%` (`81/99,592`) | **`0.14%` (`41/29,620`)** | Ổn định; trên 3 Honeypot đạt `99.23%` TNR |
| **Độ trễ đơn luồng C++ Booster** | `0.0906 ms/flow` | **`0.1819 ms/flow` (`p95 = 0.1874 ms`)** | Do tăng 250 cây để chống overfit `8088`, vẫn nhanh gấp ~2.7x ngưỡng `0.5 ms` |
| **Ổn định cổng `8088` (50 seeds)** | Không có biến thể 23s nhiễu | **`0/50` FP (`prob 0.1064–0.2882`)** | Triệt tiêu hoàn toàn báo nhầm cổng quản trị `8088` |
| **Multiclass** | 6 lớp (Macro F1 `97.95%`) | **7 lớp có `Okiru` (Macro F1 `98.59%`, Acc `99.98%`)** | `Torii` giữ 100% Recall (`6/6`), `Okiru` đạt `100.00%` |
| **LOSO `Mirai-Var` & `Hakai`** | `0.95%` (`Mirai-Var`), `0.00%` (`Hakai`) | **`81.75%` (`Mirai-Var`), `35.37%` (`Hakai`), `66.48%` (`Okiru`)** | Nhảy vọt khái quát hóa ngoài miền nhờ đa dạng 23 kịch bản |
| **Ablation Drop Both Ports** | `99.5554%` (`-0.4400%`) | **`99.6718%` (`-0.3236%`)** | Ít lệ thuộc cổng hơn, tận dụng đa dạng hành vi hơn |
| **Live Demo 32 luồng** | `21/28` ML -> `27/28` -> `28/28` Hybrid (`0/4` FP) | **`23/28` ML -> `27/28` -> `28/28` Hybrid (`0/4` FP)** | ML trực tiếp tự bắt tốt hơn trên Mirai (`6/8`), E2E giảm còn `5.97 ms` |
