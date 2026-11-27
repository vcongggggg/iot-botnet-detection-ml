# BÁO CÁO ĐÁNH GIÁ NÂNG CAO MÔ HÌNH IoT-NIDS
## ĐA LỚP, TRUE RETRAIN ABLATION, KIỂM THỬ NGOÀI MIỀN (4-SCENARIO LOSO OOD), SHAP VÀ PR-AUC

- **Dự án:** Hệ thống Phát hiện & Phân loại Mã độc Botnet IoT (IoT-NIDS) dựa trên Học máy
- **Bộ dữ liệu chuẩn:** Stratosphere IoT-23 (Zeek / Bro Network Monitor — 5,696,295 luồng mạng)
- **Tập kiểm thử:** 1,139,259 luồng mạng (`test_set.csv` độc lập) + Fixed 50,000 Benign Hold-out Pool + 6,495 luồng OOD Torii thô (Capture 20-1 & 21-1)
- **Chuẩn huấn luyện:** Option A Canonical Anti-Leakage (`StandardScaler` fit chỉ trên 9 cột số học, `OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)` fit chỉ trên 3 cột phân loại của tập Train)
- **Mã nguồn và script kiểm chứng:** `scripts/evaluate_multiclass.py`, `scripts/evaluate_ablation.py`, `scripts/evaluate_ood.py`, `scripts/evaluate_shap.py`

---

## 1. TỔNG QUAN VÀ ĐỘNG LỰC NGHIÊN CỨU

Trong các nghiên cứu NIDS truyền thống, việc chia ngẫu nhiên dữ liệu (Random / Stratified Train/Test Split) thường tạo ra các chỉ số hiệu năng tổng thể rất cao (Accuracy > 99.99%) do:
1. **Lớp đa số áp đảo:** Lưu lượng tấn công quét cổng (`PortScan`) chiếm hơn 90% toàn bộ mẫu độc hại (`1,032,157 / 1,039,667` mẫu độc hại trong tập Test), làm lu mờ các họ mã độc nguy hiểm nhưng có lưu lượng thấp như Botnet Torii hoặc kết nối điều khiển C&C.
2. **Hiện tượng In-Distribution:** Cả tập Train và Test đều chứa các luồng phân tầng từ cùng các kịch bản thu thập, chưa trả lời được câu hỏi cốt lõi: *"Khi hệ thống gặp một biến thể họ mã độc hoàn toàn chưa từng xuất hiện trong tập huấn luyện (Leave-One-Scenario-Out / Out-of-Distribution), mô hình có nhận diện được không?"*
3. **Ảo tưởng ROC-AUC & Hạn chế thay thế giá trị 0 lúc suy luận:** Khi tỷ lệ lớp mất cân bằng cực đoan, ROC-AUC vẫn có thể đạt > 0.97 dù tỷ lệ bỏ sót mã độc (False Negative Rate) là 100%. Đồng thời, phép đánh giá cắt bỏ đặc trưng chuẩn phải là **True Retrain Ablation** (loại bỏ nhóm cột và huấn luyện lại mô hình hoàn toàn từ đầu) kết hợp với **Stratified Permutation Importance** và **Native TreeSHAP**, thay vì điền 0 giả tạo lúc suy luận.

Báo cáo này công bố các kết quả thực nghiệm khách quan, minh bạch 100% thu được từ việc chạy trực tiếp trên dữ liệu thật.

---

## 2. MỤC 1: PHÂN LOẠI ĐA LỚP & RECALL CHI TIẾT THEO TỪNG HỌ MÃ ĐỘC

### 2.1. Đánh giá khả năng phát hiện của Mô hình Nhị phân Hiện hành trên từng dạng hành vi
Khi áp dụng mô hình LightGBM nhị phân đã đóng gói (`iot_nids_bundle.joblib`) lên toàn bộ `1,139,259` luồng kiểm thử độc lập (`TN=99,511`, `FP=81`, `FN=13`, `TP=1,039,654`, `FPR=0.08%`, `Recall=99.9987%`, `Precision=99.9922%`, `F1=99.9955%`):

| Họ Mã Độc / Dạng Hành Vi | Số Mẫu Test | Dự Đoán Đúng | Tỷ Lệ Phát Hiện (Recall / TNR) | Bản Chất Kỹ Thuật |
|---|---|---|---|---|
| **Benign (Lưu lượng sạch)** | 99,592 | 99,511 | **99.92%** (TNR) | Tỷ lệ báo động giả (FPR) chỉ `0.08%` (`81 / 99,592`) |
| **PortScan (Quét cổng Mirai/Hajime)** | 1,032,157 | 1,032,154 | **100.00%** (`99.9997%`) | Nhận diện gần như tuyệt đối qua tổ hợp cổng đích và `history`/`proto` |
| **DDoS (Tấn công từ chối dịch vụ)** | 2,961 | 2,960 | **99.97%** | Nhận diện chính xác qua lưu lượng gói tin bùng nổ |
| **C&C (Generic Command & Control)** | 3,060 | 3,059 | **99.97%** | Phát hiện tốt các kết nối IRC / beaconing thông thường |
| **Attack / BruteForce (Telnet/SSH)** | 1,487 | 1,481 | **99.60%** | Nhận diện lưu lượng dò mật khẩu cổng 23/2222 |
| **Torii Botnet (C&C Reverse Shell)** | 2 | 0 | **0.00%** | **Bị bỏ sót ở mô hình nhị phân ML đơn lẻ (cần Hybrid L2)!** |

*Đánh giá theo kịch bản thực tế (`multiclass_evaluation_results.csv`):*
- `Hajime`: Recall = `397,485 / 397,485` (**100.00%**)
- `Hakai`: Recall = `1,601 / 1,601` (**100.00%**)
- `Mirai-48`: Recall = `500,148 / 500,151` (**100.00%** — `99.9994%`)
- `Mirai/Kenjiro`: Recall = `106,928 / 106,930` (**100.00%** — `99.9981%`)
- `Mirai-Var`: Recall = `4,337 / 4,339` (**99.9539%**)
- `Muhstik`: Recall = `29,155 / 29,159` (**99.99%**)
- `Benign-Pure1`: TNR = `88 / 88` (**100.00%**) | `Benign-Pure2`: TNR = `309 / 309` (**100.00%**) | `C&C/FileDownload`: TNR = `855 / 855` (**100.00%**)
- `Torii-1 & Torii-2`: Recall = `0 / 1` và `0 / 1` (**0.00%**)

### 2.2. Huấn luyện Mô hình Đa lớp Chuyên biệt (Multiclass LightGBM with Balanced Weights)
Để phân biệt rạch ròi 6 lớp hành vi và khắc phục mất cân bằng lớp cực đoan, mô hình Multiclass LightGBM (`iot_nids_multiclass_bundle.joblib`) được huấn luyện trên `4,557,036` luồng với trọng số cân bằng lớp (`sample_weight` nghịch đảo tần suất) và tích hợp trực tiếp vào `live_demo/ai_nids_guardian_server.py`:

| Lớp Hành Vi Tấn Công | Precision | Recall | F1-Score | Số Mẫu Test |
|---|---|---|---|---|
| **Attack / BruteForce** | 95.86% | 99.60% | **97.69%** | 1,487 |
| **Benign** | 99.97% | 99.94% | **99.96%** | 99,592 |
| **C&C (Generic)** | 84.33% | 96.70% | **90.09%** | 3,060 |
| **DDoS** | 100.00% | 99.97% | **99.98%** | 2,961 |
| **PortScan** | 99.99% | 99.94% | **99.97%** | 1,032,157 |
| **Torii (C&C)** | 100.00% | 100.00% | **100.00%** | 2 |
| **Macro Average** | **96.69%** | **99.36%** | **97.95%** | 1,139,259 |
| **Weighted Average** | **99.94%** | **99.94%** | **99.94%** | 1,139,259 |

- **Overall Accuracy (Multiclass 6-class):** `99.94%` (`1,138,519 / 1,139,259` luồng phân loại đúng lớp).
- *File dữ liệu chi tiết:* `multiclass_evaluation_results.csv`
- *Biểu đồ ma trận nhầm lẫn chuẩn hóa:* `report_assets/figure_multiclass_confusion_matrix.png`
- *Biểu đồ slide Per-Family Recall:* `figures_slide/per_family_recall.png`

---

## 3. MỤC 2: TRUE RETRAIN ABLATION STUDY, PERMUTATION IMPORTANCE & TREESHAP

### 3.1. True Retrain Ablation Study (Loại bỏ nhóm đặc trưng và Huấn luyện lại hoàn toàn)
Thay vì thay giá trị bằng `0` lúc suy luận, mỗi kịch bản Ablation loại bỏ hoàn toàn nhóm đặc trưng khỏi ma trận đầu vào và **huấn luyện lại một mô hình LightGBM mới hoàn toàn** trên toàn bộ `4,557,036` luồng Train, sau đó kiểm thử trên `1,139,259` luồng Test:

| Kịch bản Kiểm Thử (True Retrain Ablation) | Số Cột Còn Lại | Accuracy | Precision | Recall | F1-Score | PR-AUC | Biến Động F1 (Delta F1) |
|---|---|---|---|---|---|---|---|
| **Baseline (Full 12 Features)** | 12 | 99.9917% | 99.9922% | 99.9987% | **99.9955%** | **0.999999** | **0.0000%** |
| **Drop Both Ports (`id.resp_p` & `id.orig_p`)** | 10 | 99.1850% | 99.1180% | 99.9967% | **99.5554%** | **0.999258** | **-0.4400%** |
| **Drop Flow Volume (6 cột bytes & packets)** | 6 | 99.9867% | 99.9869% | 99.9985% | **99.9927%** | **0.999999** | **-0.0028%** |
| **Drop Categorical Group (`proto`, `conn_state`, `history`)** | 9 | 99.9900% | 99.9905% | 99.9986% | **99.9945%** | **0.999999** | **-0.0010%** |
| **Drop Connection History (`history`)** | 11 | 99.9912% | 99.9910% | 99.9994% | **99.9952%** | **0.999999** | **-0.0003%** |
| **Drop Flow Duration (`duration`)** | 11 | 99.9924% | 99.9926% | 99.9990% | **99.9958%** | **0.999999** | **+0.0003%** |

### 3.2. Stratified 50k Permutation Importance & Native TreeSHAP (10k Stratified Test)
Để đo đóng góp nội tại của từng đặc trưng trên mô hình Baseline đã đóng gói mà không bị sai lệch do dự phòng giữa các đặc trưng tương quan:
- **Stratified 50,000 Permutation Importance (`permutation_importance_results.csv`):**
  1. `id.resp_p`: `0.1320` (± `0.00025`)
  2. `proto`: `0.0190` (± `0.00021`)
  3. `orig_bytes`: `0.0062` (± `0.00008`)
  4. `history`: `0.0048` (± `0.00015`)
  5. `orig_ip_bytes`: `0.0032` (± `0.00012`)
  6. `id.orig_p`: `0.0009` | `conn_state`: `0.0008`
- **Native TreeSHAP (`shap_feature_importance.csv` — 10,000 mẫu phân tầng từ `test_set.csv`):**
  1. `id.resp_p`: `1.8130`
  2. `proto`: `1.7338`
  3. `orig_ip_bytes`: `0.4972`
  4. `history`: `0.4791`
  5. `id.orig_p`: `0.0481`
  6. `orig_bytes`: `0.0412`
  7. `duration`: `0.0317`
  8. `conn_state`: `0.0161`
  9. `orig_pkts`: `0.0122`
  10. `resp_pkts`: `0.0077`
  11. `resp_ip_bytes`: `0.0031`
  12. `resp_bytes`: `0.0009`
- **LightGBM Split Counts (`iot_nids_bundle.joblib`):** `id.resp_p = 1,522`, `id.orig_p = 281`, `conn_state = 217`, `duration = 207`, `orig_ip_bytes = 203`, `history = 180`, `proto = 87`.

### Nhận xét Khoa học từ True Retrain Ablation, Permutation & SHAP:
1. **Khả năng bù trừ chéo (Feature Redundancy) khi huấn luyện lại:** Ngay cả khi loại bỏ hoàn toàn cả hai cổng mạng (`id.resp_p` & `id.orig_p`), mô hình LightGBM huấn luyện lại vẫn đạt `F1 = 99.5554%` (`PR-AUC = 0.999258`, suy giảm chỉ `-0.4400%`). Điều này chứng minh mô hình học được cấu trúc hành vi gói tin (kích thước IP, giao thức `proto`, cờ TCP `history`, `conn_state`) thay vì lệ thuộc mù quáng vào cổng đích.
2. **Vai trò dẫn đầu nhất quán của `id.resp_p` và `proto`:** Cả 3 phương pháp độc lập (Split Count `1,522`, TreeSHAP `1.8130`, Permutation `0.1320`) đều khẳng định `id.resp_p` là đặc trưng quan trọng nhất, theo sau là `proto` (SHAP `1.7338`, Permutation `0.0190`), `orig_ip_bytes` (SHAP `0.4972`), và `history` (SHAP `0.4791`).
3. **Bác bỏ giả thuyết lọc tĩnh theo `conn_state = S0`:** Biểu đồ `report_assets/fig18_port_connstate_heatmap.png` chứng minh trên toàn bộ `1,139,259` luồng test rằng **90.87%** lưu lượng `Benign` cũng mang trạng thái `S0` (chủ yếu UDP cổng 53, 123 timeout). Do đó mô hình buộc phải phối hợp đa chiều `id.resp_p + proto + orig_ip_bytes + history`.

*File dữ liệu chi tiết:* `ablation_study_results.csv`, `permutation_importance_results.csv`, `shap_feature_importance.csv`
*Biểu đồ trực quan:* `report_assets/figure_ablation_study.png`, `report_assets/fig24_shap_summary.png`, `figures_slide/ablation.png`

---

## 4. MỤC 3: ĐÁNH GIÁ NGOÀI MIỀN (CLEAN 4-SCENARIO LOSO OOD) & ĐỐI CHỨNG TORII

### 4.1. Thiết lập Thí nghiệm Clean Leave-One-Scenario-Out (Zero Contamination)
Để đo lường trung thực khả năng khái quát hóa khi gặp họ mã độc chưa từng thấy (Zero-Day / OOD) mà hoàn toàn không có rò rỉ giữa Train và Test:
- **Tập Train mỗi fold LOSO:** Lấy từ `train_set.csv` (`4,557,036` dòng) **loại bỏ 100%** mọi bản ghi thuộc kịch bản đang kiểm thử (held-out family). Fresh `OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)` được `fit` CHỈ trên tập Train của fold đó.
- **Fixed Benign Hold-out Pool (`50,000` mẫu):** Rút 100% từ `test_set.csv` (loại trừ Torii, `random_state=42`), đảm bảo **0% giao cắt** với bất kỳ fold Train nào.
- **4 kịch bản LOSO độc lập:** `Hakai`, `Muhstik`, `Mirai-Var`, `Torii`.
- **Đối chứng Torii Raw (`Capture-20-1_Torii.labeled` + `Capture-21-1_Torii.labeled`, `6,495` luồng):** Gồm `30` luồng Torii C&C độc hại và `6,465` luồng Benign nền, so sánh giữa `Deployed_Bundle_on_Torii_Raw` (có hạn chế trùng lặp `28/30` mẫu Torii trong `train_set.csv`) và `Strict_OOD_on_Torii_Raw` (`0` mẫu Torii trong Train).

### 4.2. Bảng Kết quả Thực nghiệm 4-Scenario LOSO & Torii Raw (`ood_evaluation_results.csv`)

| Kịch Bản Kiểm Thử | Mẫu Train | Malicious / Benign Test | Accuracy | Precision | Recall | F1@0.5 | ROC-AUC | PR-AUC | FPR | FNR |
|---|---|---|---|---|---|---|---|---|---|---|
| **`LOSO_Hakai`** | 4,548,655 | 1,601 / 50,000 | 96.85% | 0.00% | 0.00% | **0.00%** | 0.00004 | **0.0202** | 0.054% | 100.00% |
| **`LOSO_Muhstik`** | 4,437,068 | 29,159 / 50,000 | 93.97% | 98.76% | 84.70% | **91.19%** | 0.9595 | **0.9480** | 0.62% | 15.30% |
| **`LOSO_Mirai-Var`** | 4,538,607 | 4,339 / 50,000 | 91.98% | 35.59% | 0.48% | **0.95%** | 0.8187 | **0.2840** | 0.076% | 99.52% |
| **`LOSO_Torii`** | 4,551,801 | 30 / 50,000 | 99.85% | 0.00% | 0.00% | **0.00%** | 0.9783 | **0.0191** | 0.09% | 100.00% |
| **`Deployed_Bundle_on_Torii_Raw`** *(Overlap 28/30)* | 4,557,036 | 30 / 6,465 | 99.71% | 100.00% | **36.67%** (`11/30`) | **53.66%** | 1.0000 | **1.0000** | 0.00% | 63.33% |
| **`Strict_OOD_on_Torii_Raw`** *(Zero Torii)* | 4,551,801 | 30 / 6,465 | 99.54% | 0.00% | **0.00%** (`0/30`) | **0.00%** | 0.9998 | **0.9432** | 0.00% | 100.00% |

#### Giải phẫu Thực nghiệm Hiện tượng `LOSO_Hakai` (`ROC-AUC = 0.00004`, `FNR = 100.00%`)
Để lý giải cơ chế khiến `LOSO_Hakai` đạt `ROC-AUC = 0.00004` (`PR-AUC = 0.0202`, `FNR = 100.00%`) — thấp hơn cả ngưỡng ngẫu nhiên `0.5` — nhóm đã kiểm tra trực tiếp phân phối dữ liệu đầu vào, phân phối xác suất `P(mal)` và giá trị Signed TreeSHAP của fold `LOSO_Hakai`:
- **Tính đồng nhất tuyệt đối về cổng và kích thước gói của Hakai:** Toàn bộ `1,601 / 1,601 (100.00%)` luồng Hakai độc hại trong `test_set.csv` đều nhắm duy nhất cổng `id.resp_p = 50` (`proto = tcp`, `conn_state = S0`, `history = S`, `orig_ip_bytes = 60` trên `1,196` mẫu hoặc `180` trên `405` mẫu, `orig_pkts = 1` trên `1,196` mẫu hoặc `3` trên `405` mẫu).
- **Không do `unknown (-1)` mà do nghịch đảo nhãn tại cổng `50`:** Tỷ lệ category `unknown (-1)` là `0.00%` ở cả `proto`, `conn_state`, `history` và `0.00%` cổng `id.resp_p` chưa xuất hiện trong fold train; tuy nhiên trong `fold_tr` (`4,548,655` dòng), cổng `id.resp_p = 50` chỉ xuất hiện `5` lần và **`0/5 (0.00%)` mang nhãn Malicious (`100%` Benign)**.
- **Phân phối xác suất `P(mal)` tách biệt hoàn toàn về phía âm:** `1,601 / 1,601 (100%)` luồng Hakai rơi trọn vào bin `[0, 1e-5)` (toàn bộ phân vị từ min đến max đều `< 1e-5`), trong khi trên Benign Hold-out (`N = 50,000`) chỉ có `4/50,000` mẫu rơi vào `[0, 1e-5)` (`39,146` mẫu trong `[1e-5, 1e-4)`, `9,328` mẫu trong `[1e-4, 1e-3)`, `1,187` mẫu trong `[1e-3, 1e-2)`, trung vị = `0.000036`).
- **Định lượng bằng Signed TreeSHAP (`base_value = +9.6777`):** Trung bình đóng góp SHAP trên tập Hakai cho thấy `id.resp_p = -19.6929` và `orig_ip_bytes = -5.1986` kéo xác suất dự đoán của Hakai xuống thấp hơn **99.996%** tập Benign, trực tiếp giải thích kết quả `ROC-AUC = 0.00004`, `PR-AUC = 0.0202`, `FNR = 100.00%`.

### 4.3. Phân tích Bản chất Hiện tượng OOD và Vai trò của Hybrid-L2:
1. **Sự phân hóa giữa họ đồng dạng và họ hoàn toàn mới:**
   - Với `LOSO_Muhstik`, các hành vi quét/lây nhiễm có độ tương đồng cấu trúc cao với Mirai/Hajime nên ngay cả khi loại bỏ hoàn toàn Muhstik khỏi Train, mô hình vẫn khái quát hóa đạt `F1 = 91.19%` (`Recall = 84.70%`, `PR-AUC = 0.9480`).
   - Ngược lại, với các biến thể có chữ ký cổng/hành vi dịch chuyển mạnh (`LOSO_Hakai`: `F1 = 0.00%`, `PR-AUC = 0.0202`; `LOSO_Mirai-Var`: `F1 = 0.95%`, `PR-AUC = 0.2840`; `LOSO_Torii`: `F1 = 0.00%`, `PR-AUC = 0.0191`), mô hình Supervised LightGBM thuần túy bị bỏ sót gần như hoàn toàn ở ngưỡng mặc định `0.5`.
2. **Cái bẫy ROC-AUC trên dữ liệu mất cân bằng cực đoan:**
   - Ở `LOSO_Torii`, `ROC-AUC` đạt tới **0.9783** (và `0.9998` trên `Strict_OOD_on_Torii_Raw`) dù `Recall = 0.00%` (`0/30`). Lý do là `50,000` mẫu Benign áp đảo tuyệt đối khiến `PR-AUC = 0.0191` mới phản ánh đúng sự thất bại của mô hình khi tách 30 luồng Torii giữa 50k luồng nền.
   - Đồng thời, kết quả `Deployed_Bundle_on_Torii_Raw` (`Recall = 11/30 = 36.67%`, `F1 = 53.66%`) được công bố minh bạch kèm ghi chú **OOD Overlap Limitation** (`28/30` mẫu Torii có mặt trong `train_set.csv` do Stratified 80/20).
3. **Luận cứ khoa học bảo vệ kiến trúc Phòng thủ Đa tầng (Hybrid ML + L2 Heuristic):**
   - Việc công bố trung thực giới hạn OOD là đóng góp học thuật cốt lõi, chứng minh **Supervised ML đơn lẻ không đủ để bắt Zero-Day C&C**.
   - Trong hệ thống triển khai thực tế (`ai_nids_guardian_server.py`, số liệu `demo_results_summary.json`):
     * **ML trực tiếp (LightGBM, `pred==1`):** Phát hiện `21/28 (75.0%)` luồng độc hại (`Benign 0/4 = 0.0% FP`, `Mirai Scan 4/8 = 50.0%`, `Telnet Brute-Force 6/6 = 100.0%`, `Torii C&C 1/4 = 25.0%` tại cổng `6667`, `Hajime DDoS 10/10 = 100.0%`).
     * **Hệ thống (`ML + IP-Blacklist`, không L2):** Chặn `27/28 (96.4%)` (`21` luồng bắt trực tiếp bởi ML + `6` luồng bị chặn thêm qua cổng khóa IP-Blacklist gồm `4` Mirai + `2` Torii sau luồng đầu tiên; `Benign 0/4 = 0.0% FP`).
     * **Hệ thống Hybrid-L2:** Chặn **`28/28 (100.0%)`** (`21` ML + `1` L2-only trên luồng Torii cổng `4444` đầu tiên + `6` IP-Blacklist; `Torii 4/4 = 100.0%`, `Benign 0/4 = 0.0% FP`). Độ trễ Guardian AI EMA `0.56–0.63 ms` (dao động `0.33–0.63 ms`), HTTP E2E `/api/inspect_flow` mean `9.72 ms` (`P95 = 26.67 ms`).
     * *Công bố minh bạch về profile Torii demo:* Việc mức hệ thống không L2 tăng từ `24/28 -> 27/28` khi KHÔNG retrain hoàn toàn là do sửa kịch bản Torii giả lập sang hành vi thực tế (`SF`, `ShADadFf`, phiên dài thay cho `S0`/1-gói mâu thuẫn), không phải mô hình ML tự mạnh lên; năng lực khoa học thật trên Torii vẫn đo qua OOD (`11/30` Deployed Overlap, `0/30` Strict OOD).

*File dữ liệu chi tiết:* `ood_evaluation_results.csv`
*Biểu đồ đối sánh:* `report_assets/fig23_loso_ood_matrix.png`, `report_assets/figure_ood_pr_roc_curve.png`, `figures_slide/ood_results.png`

---

## 5. HƯỚNG DẪN TÁI LẬP TOÀN BỘ KẾT QUẢ THỰC NGHIỆM

Toàn bộ các con số và biểu đồ trong báo cáo này đều có thể tái tạo bằng các lệnh độc lập sau:

```bash
# 1. Đánh giá đa lớp & Recall chi tiết từng họ mã độc
python scripts/evaluate_multiclass.py

# 2. True Retrain Ablation Study & Stratified 50k Permutation Importance
python scripts/evaluate_ablation.py

# 3. Đánh giá ngoài miền Clean 4-Scenario LOSO OOD & Torii Raw
python scripts/evaluate_ood.py

# 4. Native TreeSHAP trên 10,000 mẫu phân tầng
python scripts/evaluate_shap.py

# 5. Phân tích EDA chuyên sâu (fig17..fig22)
python scripts/generate_advanced_eda.py
```

Mọi dữ liệu đầu ra được ghi nhận vào các file CSV tương ứng và các biểu đồ đồ họa độ phân giải cao (300 DPI) tại `report_assets/` và `figures_slide/`.
