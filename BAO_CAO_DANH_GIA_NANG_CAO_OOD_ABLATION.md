# BÁO CÁO ĐÁNH GIÁ NÂNG CAO MÔ HÌNH IoT-NIDS (23 SCENARIOS V2.2)
## ĐA LỚP 7 HÀNH VI, TRUE RETRAIN ABLATION, KIỂM THỬ NGOÀI MIỀN (5-SCENARIO LOSO OOD), SHAP VÀ PR-AUC

- **Dự án:** Hệ thống Phát hiện & Phân loại Mã độc Botnet IoT (IoT-NIDS) dựa trên Học máy (Nhánh `feat/iot23-full-23-scenarios`)
- **Bộ dữ liệu chuẩn:** Toàn bộ **23/23 kịch bản Stratosphere IoT-23** (`20` Malware + `3` Honeypots, `3,452,765` luồng thô -> Data Hygiene loại `274,073` dòng xung đột nhãn Port `23` `S0` Benign -> **`3,178,692` luồng sạch**: `2,542,956` Train / `635,736` Clean Test)
- **Tập kiểm thử:** `635,736` luồng mạng sạch (`data_23s/test_23s.parquet`) + `690,553` luồng chưa lọc (`test_23s_raw_unfiltered.parquet`) + Fixed `26,599` Benign Hold-out Pool + `6,495` luồng OOD Torii thô (Capture 20-1 & 21-1) + Legacy `test_set.csv` (`1,139,259` luồng)
- **Chuẩn huấn luyện:** Quy trình chống rò rỉ dữ liệu (`StandardScaler` fit chỉ trên 9 cột số học, `OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)` fit chỉ trên 3 cột phân loại của `train_23s`: `proto=3`, `conn_state=13`, `history=185`)
- **Cấu hình LightGBM Binary & Regularization:** `LGBMClassifier(n_estimators=250, max_depth=7, num_leaves=31, learning_rate=0.08, colsample_bytree=0.7, reg_lambda=5.0, random_state=42, n_jobs=-1, verbose=-1)`
- **Mã nguồn và script kiểm chứng:** `scripts/evaluate_23s_full.py`, `scripts/evaluate_multiclass.py`, `scripts/evaluate_ablation.py`, `scripts/evaluate_ood.py`, `scripts/evaluate_shap.py`

---

## 1. TỔNG QUAN VÀ ĐỘNG LỰC NGHIÊN CỨU

Khi mở rộng từ 11 kịch bản (`5.69M` dòng) lên **toàn bộ 23/23 kịch bản** Stratosphere IoT-23 (`3.178M` dòng sạch theo chiến lược lấy mẫu cân bằng trần `250,000` luồng/kịch bản lớn), bài toán đánh giá khoa học đặt ra 4 thách thức lớn hơn:
1. **Nhiễu xung đột nhãn (Label Conflict Noise):** Ở `Capture-35-1` và `Capture-43-1`, tồn tại `274,073` luồng quét cổng Telnet `23` (`proto=tcp`, `conn_state=S0`) bị gán nhãn `Benign`. Cần chứng minh tác động thật bằng số liệu trước và sau lọc nhiễu (`64.97%` FPR vs `0.14%` FPR).
2. **Mất cân bằng lớp `20.5:1` (`95.34%` Malicious / `4.66%` Benign) & Độ đa dạng 7 họ hành vi:** Khi bổ sung các capture mới (`36-1`, `7-1`, `17-1`, `33-1`, `43-1`), họ botnet **`Okiru`** chiếm `130,920` luồng trong Clean Test, nâng tổng số lớp phân loại chi tiết lên **7 lớp** (trong khi `Torii` chỉ còn `6` luồng Test).
3. **Chống quá khớp cổng Dịch vụ (`8088`):** Điều chuẩn bằng `colsample_bytree=0.7` và `reg_lambda=5.0` để triệt tiêu báo động giả trên HTTP cổng `8088` (`0/50` random seeds FP, xác suất Benign trong khoảng `0.1064–0.2882`).
4. **Kiểm định Không Rò Rỉ & Ngoài Miền (5-Scenario LOSO OOD + True Retrain Ablation):** Bổ sung `LOSO_Okiru` vào ma trận LOSO và kiểm chứng xem dữ liệu 23 kịch bản cải thiện tới đâu trước các biến thể Zero-Day (`Hakai`, `Mirai-Var`, `Muhstik`, `Okiru`, `Torii`).

---

## 2. MỤC 1: PHÂN LOẠI ĐA LỚP 7 HÀNH VI & RECALL TỪNG HỌ MÃ ĐỘC

### 2.1. Hiệu năng Mô hình Nhị phân Hiện hành theo từng họ trên Clean Test 23 Kịch bản (`635,736` luồng)
Trên toàn bộ `635,736` luồng `test_23s.parquet` (`TN=29,579`, `FP=41`, `FN=15`, `TP=606,101`, `Accuracy=99.9912%`, `FPR=0.1384%` [`0.14%`], `Recall=99.9975%`, `Precision=99.9932%`, `F1=99.9954%`, `ROC-AUC=0.999998`, `PR-AUC=1.000000`):

| Họ Mã Độc / Dạng Hành Vi | Số Mẫu Test | Dự Đoán Đúng | Binary Recall / TNR | Bản Chất Kỹ Thuật |
|---|---|---|---|---|
| **Benign (Lưu lượng sạch)** | 29,620 | 29,579 | **99.86%** (TNR) | Tỷ lệ báo động giả (`FPR`) chỉ `0.14%` (`0.1384%`, `41/29,620`) |
| **PortScan (Mirai/Hajime/Kenjiro)** | 394,900 | 394,893 | **100.00%** (`99.9982%`) | Nhận diện gần như tuyệt đối qua tổ hợp cổng đích và `history`/`proto` |
| **Okiru (Họ mới ở 23 kịch bản)** | 130,920 | 130,920 | **100.00%** | Phát hiện trọn vẹn 100% lưu lượng quét & lây nhiễm ARC Botnet |
| **DDoS (Tấn công từ chối dịch vụ)** | 75,931 | 75,931 | **100.00%** | Nhận diện 100% qua lưu lượng gói SYN/UDP flood |
| **C&C (Generic Command & Control)** | 3,081 | 3,076 | **99.84%** | Phát hiện tốt các kết nối điều khiển chung |
| **Attack / BruteForce (Telnet/SSH)** | 1,278 | 1,277 | **99.92%** | Nhận diện chuẩn lưu lượng dò mật khẩu cổng 23/22 |
| **Torii Botnet (C&C Reverse Shell)** | 6 | 4 | **66.67%** | Cải thiện từ `0/2` (11s) lên `4/6` (23s), vẫn sót 2 luồng tại ngưỡng `0.5` -> cần `Hybrid-L2`! |

*Đối kiểm trên các tập phụ khác (`data_23s/evaluation_23s_summary.json`):*
- Trên 3 Honeypots sạch thuần (`4-1`, `5-1`, `7-1`): đạt **TNR = `99.23%`** (`98.89%`, `99.27%`, `100.00%`).
- Trên tập kiểm thử Legacy 11 kịch bản (`test_set.csv`, `1,139,259` dòng): đạt **Accuracy `99.9863%`**, **F1 `99.9925%`**, **ROC-AUC `0.999993`**, `FP=143`, `FN=13`.
- Trên tập thô chưa lọc Data Hygiene (`test_23s_raw_unfiltered.parquet`, `690,553` dòng): Accuracy tụt còn `92.05%`, FPR vọt lên `64.97%` (`54,858` FP) vì chứa `54,817` dòng nhiễu xung đột nhãn cổng `23 S0 Benign`.

### 2.2. Huấn luyện Mô hình Đa lớp 7 Hành vi (Multiclass LightGBM with Inverse-Frequency `sample_weight`)
Mô hình `iot_nids_multiclass_bundle.joblib` được huấn luyện trên `2,542,956` luồng sạch với trọng số phạt nghịch đảo tần suất cho **7 lớp** (`multiclass_evaluation_results.csv`):

| Lớp Hành Vi Tấn Công (7 Lớp) | Precision | Recall | F1-Score | Số Mẫu Test |
|---|---|---|---|---|
| **Attack / BruteForce** | 98.75% | 99.22% | **98.99%** | 1,278 |
| **Benign** | 99.80% | 99.91% | **99.85%** | 29,620 |
| **C&C (Generic)** | 99.12% | 98.86% | **98.99%** | 3,081 |
| **DDoS** | 100.00% | 100.00% | **100.00%** | 75,931 |
| **Okiru** | 100.00% | 100.00% | **100.00%** | 130,920 |
| **PortScan** | 99.99% | 99.98% | **99.99%** | 394,900 |
| **Torii (C&C)** | 85.71% | 100.00% | **92.31%** | 6 |
| **Macro Average (7 Lớp)** | **97.60%** | **99.73%** | **98.59%** | 635,736 |
| **Weighted Average** | **99.98%** | **99.98%** | **99.98%** | 635,736 |

- **Overall Accuracy (Multiclass 7-class):** **`99.98%`** (`99.9780%`), Macro F1 = **`98.59%`** (`98.5894%`), vượt qua mốc `97.95%` của phiên bản 11 kịch bản nhờ `Torii` bắt trọn `6/6 (100.00%)` và `Okiru` đạt `100.00%`.

---

## 3. MỤC 2: TRUE RETRAIN ABLATION STUDY, PERMUTATION IMPORTANCE & TREESHAP

### 3.1. True Retrain Ablation Study (Loại bỏ nhóm đặc trưng và Huấn luyện lại hoàn toàn)
Mỗi kịch bản Ablation loại bỏ nhóm đặc trưng và huấn luyện lại hoàn toàn LightGBM điều chuẩn (`250 cây, max_depth=7, num_leaves=31, lr=0.08, colsample_bytree=0.7, reg_lambda=5.0`) trên `2,542,956` dòng Train, kiểm thử trên `635,736` dòng Clean Test (`ablation_study_results.csv`):

| Kịch bản Kiểm Thử (True Retrain Ablation) | Số Cột Còn Lại | Accuracy | Precision | Recall | F1-Score | PR-AUC | Biến Động F1 (Delta F1) |
|---|---|---|---|---|---|---|---|
| **Baseline (Full 12 Features)** | 12 | 99.9912% | 99.9932% | 99.9975% | **99.9954%** | **1.000000** | **0.0000%** |
| **Drop Both Ports (`id.resp_p` & `id.orig_p`)** | 10 | 99.3724% | 99.3904% | 99.9548% | **99.6718%** | **0.998579** | **-0.3236%** |
| **Drop Categorical Group (`proto`, `conn_state`, `history`)** | 9 | 99.9841% | 99.9860% | 99.9974% | **99.9917%** | **1.000000** | **-0.0037%** |
| **Drop Flow Volume (6 cột bytes & packets)** | 6 | 99.9879% | 99.9894% | 99.9979% | **99.9936%** | **1.000000** | **-0.0017%** |
| **Drop Connection History (`history`)** | 11 | 99.9915% | 99.9931% | 99.9980% | **99.9955%** | **1.000000** | **+0.0002%** |
| **Drop Flow Duration (`duration`)** | 11 | 99.9915% | 99.9934% | 99.9977% | **99.9955%** | **1.000000** | **+0.0002%** |

### 3.2. Stratified 50k Permutation Importance & Native TreeSHAP (10k Stratified Test)
- **Stratified 50,000 Permutation Importance (`permutation_importance_results.csv`):**
  1. `id.resp_p`: `0.035207` (± `0.000608`)
  2. `proto`: `0.003893` (± `0.000401`)
  3. `id.orig_p`: `0.003180` (± `0.000216`)
  4. `orig_ip_bytes`: `0.002973` (± `0.000189`)
  5. `conn_state`: `0.001640` (± `0.000028`)
  6. `history`: `0.000700` (± `0.000028`)
- **Native TreeSHAP (`shap_feature_importance.csv` — 10,000 mẫu phân tầng từ `test_23s`):**
  1. `id.resp_p`: `1.3935`
  2. `id.orig_p`: `0.9372`
  3. `proto`: `0.6827`
  4. `orig_ip_bytes`: `0.5416`
  5. `orig_pkts`: `0.4344`
  6. `history`: `0.4063`
  7. `duration`: `0.3177`
  8. `conn_state`: `0.1298`
  9. `resp_pkts`: `0.0275`
  10. `resp_ip_bytes`: `0.0090`
  11. `orig_bytes`: `0.0064`
  12. `resp_bytes`: `0.0027`
- **LightGBM Split Counts (`iot_nids_bundle.joblib`, tổng `7,034` splits):** `id.resp_p = 2,201`, `id.orig_p = 1,299`, `orig_ip_bytes = 663`, `duration = 643`, `history = 522`, `conn_state = 416`, `orig_pkts = 411`, `resp_pkts = 243`, `orig_bytes = 223`, `resp_ip_bytes = 206`, `proto = 130`, `resp_bytes = 77`.

### Nhận xét Khoa học từ True Retrain Ablation, Permutation & SHAP:
1. **Phân bổ đóng góp đều đặn hơn nhờ `colsample_bytree=0.7`:** Khi so sánh với bản 11 kịch bản (`Drop Both Ports` giảm `-0.4400%` xuống `99.5554%`), mô hình V2 trên 23 kịch bản có độ giảm còn ít hơn (**`-0.3236%`** xuống **`99.6718%`**), đồng thời TreeSHAP ghi nhận cả `orig_ip_bytes` (`0.5416`), `orig_pkts` (`0.4344`), `history` (`0.4063`) và `duration` (`0.3177`) đều đóng góp thực chất.
2. **Bác bỏ giả thuyết lọc tĩnh theo `conn_state = S0`:** Biểu đồ `report_assets/fig18_port_connstate_heatmap.png` chứng minh trên toàn bộ `635,736` luồng Clean Test rằng **`84.21%`** lưu lượng `Benign` cũng mang trạng thái `S0` (chủ yếu UDP cổng `53`/`123`), do đó AI buộc phải kết hợp đa đặc trưng thay vì luật `if conn_state == 'S0'`.

---

## 4. MỤC 3: ĐÁNH GIÁ NGOÀI MIỀN (CLEAN 5-SCENARIO LOSO OOD) & ĐỐI CHỨNG TORII

### 4.1. Thiết lập Thí nghiệm Clean Leave-One-Scenario-Out (Zero Contamination)
- **Tập Train mỗi fold LOSO:** Lấy từ `train_23s` (`2,542,956` dòng) **loại bỏ 100%** mọi bản ghi thuộc họ/kịch bản đang kiểm thử (`held-out family`). Fresh `OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)` được `fit` CHỈ trên fold Train đó.
- **Fixed Benign Hold-out Pool (`26,599` mẫu):** Rút 100% từ `test_23s` (loại trừ kịch bản đang hold-out), đảm bảo **0% giao cắt** với bất kỳ fold Train nào.
- **5 kịch bản LOSO độc lập:** `Hakai`, `Muhstik`, `Mirai-Var`, `Torii`, và **`Okiru`** (họ mới lớn của 23 kịch bản).
- **Đối chứng Torii Raw (`Capture-20-1` + `21-1`, `6,495` luồng):** `30` luồng Torii C&C và `6,465` luồng Benign nền, đối sánh giữa `Deployed_Bundle_on_Torii_Raw` (overlap `24/30` Torii trong `train_23s`) và `Strict_OOD_on_Torii_Raw` (`0` mẫu Torii trong Train).

### 4.2. Bảng Kết quả Thực nghiệm 5-Scenario LOSO & Torii Raw (`ood_evaluation_results.csv`)

| Kịch Bản Kiểm Thử | Mẫu Train | Malicious / Benign Test | Accuracy | Precision | Recall | F1@0.5 | ROC-AUC | PR-AUC | FPR | FNR |
|---|---|---|---|---|---|---|---|---|---|---|
| **`LOSO_Hakai`** | 2,534,633 | 1,644 / 26,599 | 95.33% | 90.93% | 21.96% | **35.37%** | 0.9973 | **0.8969** | 0.135% | 78.04% |
| **`LOSO_Muhstik`** | 2,418,074 | 30,314 / 26,599 | 90.75% | 99.86% | 82.76% | **90.51%** | 0.9954 | **0.9956** | 0.132% | 17.24% |
| **`LOSO_Mirai-Var`** | 2,524,441 | 4,245 / 26,599 | 95.72% | 99.06% | 69.59% | **81.75%** | 0.9933 | **0.9627** | 0.105% | 30.41% |
| **`LOSO_Torii`** | 2,537,760 | 30 / 26,599 | 99.78% | 0.00% | 0.00% | **0.00%** | 0.9665 | **0.0626** | 0.109% | 100.00% |
| **`LOSO_Okiru`** | 2,019,568 | 130,920 / 26,599 | 58.26% | 99.94% | 49.81% | **66.48%** | 0.9983 | **0.9994** | 0.150% | 50.19% |
| **`Deployed_Bundle_on_Torii_Raw`** *(Overlap 24/30)* | 2,542,956 | 30 / 6,465 | 99.85% | 100.00% | **66.67%** (`20/30`) | **80.00%** | 1.0000 | **1.0000** | 0.00% | 33.33% |
| **`Strict_OOD_on_Torii_Raw`** *(Zero Torii)* | 2,537,760 | 30 / 6,465 | 99.54% | 0.00% | **0.00%** (`0/30`) | **0.00%** | 0.9998 | **0.9157** | 0.00% | 100.00% |

### 4.3. Bước nhảy vọt từ 11 Kịch bản lên 23 Kịch bản và Vai trò Bắt buộc của `Hybrid-L2`
1. **Đa dạng 23 kịch bản giúp nâng mạnh khái quát hóa ngoài miền (OOD):**
   - `LOSO_Mirai-Var` tăng vọt từ `0.95%` (V1 11s) lên **`81.75%`** (`PR-AUC = 0.9627`).
   - `LOSO_Hakai` tăng từ `0.00%` (`ROC = 0.00004` trên 11s vì chỉ có `5` dòng Benign cổng `50` ở Train) lên **`35.37%`** (`ROC-AUC = 0.9973`, `PR-AUC = 0.8969`).
   - Họ mới `LOSO_Okiru` đạt ngay **`66.48%`** (`PR-AUC = 0.9994`) dù chưa từng xuất hiện trong tập Train của fold đó.
2. **Điểm mù còn tồn tại trên `LOSO_Torii` (`0/30` tại ngưỡng `0.5`):** Dù `ROC-AUC = 0.9665` (và `0.9998` trên `Strict_OOD_on_Torii_Raw`), vì `Torii` chỉ gửi kết nối C&C ẩn danh rất ít gói và mang cấu trúc giống lưu lượng hợp lệ nên xác suất nằm dưới ngưỡng `0.5` (`PR-AUC = 0.0626`).
3. **Vai trò kết hợp của `Hybrid-L2` trên Live Demo (`demo_results_summary.json`):**
   - **ML trực tiếp (LightGBM, `pred==1`):** Phát hiện **`23/28 (82.14%)`** (`Benign 0/4 = 0.0% FP`, `Mirai Scan 6/8 = 75.0%`, `Telnet Brute-Force 6/6 = 100.0%`, `Torii C&C 1/4 = 25.0%`, `Hajime DDoS 10/10 = 100.0%`).
   - **Hệ thống (`ML + IP-Blacklist`, không L2):** Chặn **`27/28 (96.4%)`** (`23` ML + `4` gate_reblocked).
   - **Hệ thống Hybrid-L2:** Chặn **`28/28 (100.0%)`** (`23` ML + `1` L2-only trên luồng Torii cổng `4444` đầu tiên + `4` gate_reblocked; `Torii 4/4`, `Benign 0/4 = 0.0% FP`). Guardian AI EMA `0.23–0.26 ms`, HTTP E2E mean `5.971 ms` (`P95 = 16.254 ms`).

---

## 5. HƯỚNG DẪN TÁI LẬP TOÀN BỘ KẾT QUẢ THỰC NGHIỆM (23 SCENARIOS)

```powershell
# 1. Xây dựng tập 23 kịch bản sạch nhiễu (Parquet)
python scripts/build_23scenarios_dataset.py

# 2. Huấn luyện 5 mô hình Nhị phân & Đa lớp 7 hành vi trên 23s
python train_pipeline.py --dataset-mode 23s

# 3. Đánh giá tổng hợp 23s, kiểm tra chéo Legacy 1.14M, Honeypot & mất cân bằng 20.5:1
python scripts/evaluate_23s_full.py

# 4. Bộ đánh giá khoa học nâng cao (ROC, Multiclass 7 lớp, Ablation, 5-LOSO OOD, TreeSHAP)
python scripts/compute_roc.py
python scripts/evaluate_multiclass.py
python scripts/evaluate_ablation.py
python scripts/evaluate_ood.py
python scripts/evaluate_shap.py
```
