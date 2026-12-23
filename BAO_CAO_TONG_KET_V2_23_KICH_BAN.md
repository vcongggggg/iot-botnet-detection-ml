# BÁO CÁO TỔNG KẾT CHI TIẾT: NÂNG CẤP HỆ THỐNG AI IoT-NIDS LÊN TOÀN BỘ 23 KỊCH BẢN STRATOSPHERE IoT-23 (V2.2)

- **Đề tài:** Phát hiện và Phân loại Hành vi Mã độc Botnet trên thiết bị IoT (Mirai, Hajime, Okiru, Torii) sử dụng Machine Learning
- **Nhóm thực hiện:** Nhóm 4 — Nguyễn Công Minh (`102230306`) & Ngô Văn Công (`102230284`)
- **Nhánh Git phát triển:** `main` (đã merge `feat/iot23-full-23-scenarios` và PR #2 của Minh)
- **Bảo toàn phiên bản cũ (V1 — 11 kịch bản):** Toàn bộ nhánh `main` và `fix/iot-ponytail-001` giữ nguyên 100% tại commit `7f86fa0`; các tệp `train_set.csv`, `test_set.csv`, `IoT23_Diverse_Combined_1GB.csv` không bị ghi đè (`git checkout main` để quay về ngay bất kỳ lúc nào).

---

## 1. TỔNG QUAN QUÁ TRÌNH TRIỂN KHAI TỪ A -> Z

1. **Mở rộng 23/23 kịch bản theo Chiến lược B (`scripts/build_23scenarios_dataset.py`):**
   - Đọc streaming trực tiếp tệp nén `iot_23_datasets_small.tar.gz` (`20` kịch bản mã độc + `3` Honeypot sạch, tổng ước tính ~`325,31` triệu dòng thô).
   - Giữ `100%` các capture nhỏ (`<= ~45 MB`), áp dụng sải bước đều (**Stride Sampling**, trần `250.000` dòng/capture lớn) để tránh 5 file khổng lồ (`39-1, 43-1, 17-1, 33-1, 52-1`) nuốt chửng lớp hiếm như `Torii` -> thu được **`3.452.765` luồng thô**.
2. **Phát hiện & Xử lý Data Hygiene (`274.073` dòng nhiễu xung đột nhãn):**
   - Trong `Capture-35-1` (`197.535` dòng) và `Capture-43-1` (`76.538` dòng), tồn tại **`274.073` luồng `TCP` quét cổng `23` trạng thái `S0`** nhưng lại bị gán nhãn gốc `Benign`.
   - Đối chứng: 3 bộ Honeypot Benign thật (`4-1, 5-1, 7-1`) có đúng `0` dòng cổng `23`, còn `Capture-1-1` / `9-1` gán gần `100%` Malicious cho cùng vector đặc trưng này.
   - Sau khi lọc bỏ minh bạch `274.073` nhiễu (giữ nguyên `Capture-33-1` để bảo toàn neo Benign cổng cao), thu được **`3.178.692` luồng sạch**:
     - `data_23s/train_23s.parquet` (80%): **`2.542.956` luồng** (`2.424.455` Malicious = **`95,34%`** | `118.501` Benign = **`4,66%`**, tỷ lệ lệch **`20,5:1`**).
     - `data_23s/test_23s.parquet` (20%): **`635.736` luồng sạch** (`606.116` Malicious | `29.620` Benign).
     - `data_23s/test_23s_raw_unfiltered.parquet`: **`690.553` luồng chưa lọc** (nếu không lọc Hygiene, FPR vọt lên **`64,97%`** với `FP=54.858`).
3. **Chống Rò rỉ Dữ liệu (`nids_encoders.py`):**
   - Loại bỏ `11` cột định danh/rỗng (`id.orig_h, id.resp_h, ts, uid, service...`), giữ **`12` đặc trưng hành vi thuần** (9 số + 3 phân loại).
   - `OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)` (`proto=3`, `conn_state=13`, `history=185`, `'UNKNOWN'` ở chỉ số `176`) và `StandardScaler(9,)` chỉ `.fit()` duy nhất trên `train_23s`.
4. **Điều chuẩn LightGBM Triệt tiêu Lỗi Báo Nhầm Cổng `8088` (`0/50` seeds):**
   - Cấu hình `LGBMClassifier(n_estimators=250, max_depth=7, num_leaves=31, learning_rate=0.08, colsample_bytree=0.7, reg_lambda=5.0, random_state=42)` chống lệ thuộc cục bộ vào cổng HTTP.
   - Kiểm tra `50` hạt giống ngẫu nhiên lưu lượng sạch vào cổng `8088`: **`0/50` (0,00%) bị báo nhầm** (`P(mal)` trong `0,1064–0,2882`; `sensor_8088 = 0,1056`), trong khi vẫn bắt DDoS cổng `8080` ở mức `0,9999`.

---

## 2. ĐỐI SÁNH 5 THUẬT TOÁN TRÊN `635.736` LUỒNG CLEAN TEST & V1 VS V2.2

| Thuật toán | Accuracy | Precision | Recall | F1-Score | ROC-AUC | PR-AUC | FPR | Train (s) | Infer (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Logistic Regression | 99,25% | 99,37% | 99,85% | 99,61% | 0,962827 | 0,997111 | 12,96% | 23,78s | 0,108s |
| Decision Tree | 99,84% | 99,84% | 99,99% | 99,92% | 0,999592 | 0,999967 | 3,31% | 17,81s | 0,103s |
| Random Forest | 99,75% | 99,74% | 100,00% | 99,87% | 0,999920 | 0,999996 | 5,24% | 51,45s | 2,458s |
| XGBoost | 99,97% | 99,98% | 99,99% | 99,99% | 0,999955 | 0,999998 | 0,49% | 34,95s | 1,535s |
| **LightGBM (Đề xuất)** | **99,9912%** | **99,9932%** | **99,9975%** | **99,9954%** | **0,999998** | **1,000000** | **0,14%** (`41/29.620`) | **45,24s** | 19,485s |

- **Độ trễ đơn luồng C++ Booster:** **`0,1819 ms`** (`P95 = 0,1874 ms`, nhanh hơn ngưỡng `< 0,5 ms`).
- **Kiểm tra chéo diện rộng:**
  - Tập Test 11 kịch bản V1 (`test_set.csv`, `1,14M`): **`99,9863%` Acc / `99,9925%` F1 / `0,999993` ROC-AUC**.
  - 3 Honeypots sạch thuần (`4-1, 5-1, 7-1`): **`99,23%` TNR**.

---

## 3. PHÂN TÍCH & GIẢI PHÁP BÀI TOÁN DỮ LIỆU LỆCH `20,5:1` (`data_23s/imbalance_comparison.json`)

- **Hiện trạng:** `95,34%` Malicious vs `4,66%` Benign (tỷ lệ **`20,5:1`**). Lớp Malicious rất phân mảnh (>10 hành vi), trong khi Benign tập trung hơn.
- **Kết quả thực nghiệm đối chứng 6 phương án:**

| Phương án | 23s F1 | 23s FPR | FP / FN | Demo ML-Direct | Demo Hybrid-L2 | Demo Benign FP | Đánh giá |
| --- | ---: | ---: | :---: | :---: | :---: | :---: | --- |
| **1. Natural + Threshold 0,50 (Chọn)** | **99,9954%** | **0,1384%** | `41 / 15` | **23 / 28** | **28 / 28** | **0 / 4** | **Tối ưu thực chiến & Test** |
| **2. Natural + Threshold 0,75** | 99,9952% | 0,0945% | `28 / 30` | — | — | — | Giảm ~32% FP không cần train lại |
| **3. Natural + Threshold 0,90** | 99,9918% | 0,0608% | `18 / 81` | — | — | — | FPR siêu thấp `0,06%` |
| **4. Natural + Threshold 0,95** | 99,9869% | 0,0405% | `12 / 147` | — | — | — | Chặt tối đa FP (`12`), đánh đổi FN |
| **5. Soft Cost `{0:3, 1:1}`** | 99,9957% | 0,0743% | `22 / 30` | **7 / 28** | 15 / 28 | 0 / 4 | Rơi mạnh khả năng bắt trên Demo |
| **6. Full `class_weight='balanced'`** | 99,9926% | 0,0608% | `18 / 72` | **9 / 28** | 22 / 28 | **1 / 4** | Vừa sụt Demo vừa dính `1/4` FP |

- **Kết luận chuẩn nhất:** Giữ phân phối tự nhiên + **Threshold Tuning** (`0,5` mặc định, hoặc `0,75–0,90` tùy ngữ cảnh) cho **L1 Nhị phân**; áp dụng **`sample_weight` nghịch đảo tần suất** cho **L1 Đa lớp 7 hành vi** để bảo vệ lớp siêu hiếm `Torii`.

---

## 4. ĐA LỚP 7 HÀNH VI, KIỂM ĐỊNH NÂNG CAO & LIVE DEMO 3 BÊN

- **Multiclass 7 lớp (thêm họ mới `Okiru`):** Overall Accuracy **`99,98%`** (`99,9780%`), Macro F1 **`98,59%`** (`98,5894%`). `Okiru` (`130.920` mẫu) và `DDoS` (`75.931`) đạt **`100,00%` F1**; **`Torii` đạt `6/6 = 100,00%` Recall** (`F1 = 92,31%`).
- **TreeSHAP & True Retrain Ablation:** SHAP dẫn đầu là `id.resp_p` (`1,3935`), `id.orig_p` (`0,9372`), `proto` (`0,6827`), `orig_ip_bytes` (`0,5416`); khi xóa cả 2 cột cổng và train lại từ đầu, F1 chỉ giảm **`-0,3236%`** xuống `99,6718%`. Heatmap `fig18` xác nhận **`84,21%`** gói sạch mang trạng thái `S0` (UDP `53/123`).
- **Clean 5-Scenario LOSO OOD (`26.599` Benign Hold-out):**
  - Đa dạng 23 kịch bản kéo **`LOSO_Mirai-Var` nhảy từ `0,95%` -> `81,75%`**, **`LOSO_Hakai` tăng từ `0,00%` -> `35,37%`** (`PR-AUC = 0,8969`), **`LOSO_Muhstik = 90,51%`**, **`LOSO_Okiru = 66,48%`** (`PR-AUC = 0,9994`).
  - Riêng **`LOSO_Torii`** vẫn `0/30` tại ngưỡng `0,5` (`ROC = 0,9665`, `Strict_OOD_on_Torii_Raw = 0/30`) -> khẳng định vai trò bắt buộc của `Hybrid-L2`.
- **Live Demo 3 Bên (`demo_results_summary.json` — 3 vòng reset sạch):**
  - **ML Trực tiếp:** **`23/28 (82,14%)`** (nâng từ `21/28` ở V1; Mirai `6/8`, BruteForce `6/6`, Torii `1/4`, Hajime `10/10`, Benign `0/4` FP).
  - **ML + IP-Blacklist:** **`27/28 (96,4%)`**.
  - **Hybrid-L2:** **`28/28 (100,0%)`** với **`0/4` FP**. Độ trễ Guardian AI EMA **`0,23–0,26 ms`**, HTTP E2E mean **`5,971 ms`** (`P95 = 16,254 ms`).

---

## 5. ĐỒNG BỘ TÀI LIỆU, SƠ ĐỒ MỚI & KIỂM ĐỊNH TOÀN DỰ ÁN

- **3 Sơ đồ HTML/SVG mới (nền trắng 300 DPI qua Headless Edge):**
  - `report_assets/fig1_system_architecture.png`: Kiến trúc 2 tầng 3 bên mới (`Hình 1.1` & `Slide 5`).
  - `report_assets/fig1_2_ml_pipeline_steps.png`: Quy trình 6 bước dữ liệu 23s, Data Hygiene & huấn luyện (`Hình 1.2` DOCX).
  - `report_assets/fig3_5_live_defense_flow.png`: Lưu đồ xử lý luồng thời gian thực & Fail-Closed `503` (`Hình 3.5` DOCX).
- **Toàn bộ deliverables đã cập nhật & đồng bộ 100%:**
  - `Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx` & `.pdf` (**56 trang**, 48 caption hội tụ, **29 ảnh** `report_assets/`).
  - `Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx` & `.pdf` (**14 slide**).
  - `01_IoT23_EDA_and_Training.ipynb` & `02_IoT23_Model_Evaluation_and_Testing.ipynb` (đã chạy toàn bộ không lỗi).
  - Tất cả 9 file Markdown (0 LaTeX): `README.md`, `BAO_CAO_23_KICH_BAN_V2.md`, `BAO_CAO_DANH_GIA_NANG_CAO_OOD_ABLATION.md`, `TONG_QUAN_PROJECT_VA_PIPELINE_IOT_NIDS.md`, `KICH_BAN_THUYET_TRINH_IOT_NIDS.md`, `HUONG_DAN_DEMO_VA_BAO_VE.md`, `AUDIT_CHECKLIST.md`, `figures_slide/MANIFEST.md`, và `TONG_HOP_TASK_NGO_VAN_CONG.md` (trình tự 6 giai đoạn từ đầu tới cuối).
- **Kiểm định tự động:**
  - `pytest`: **44/44 PASSED** (`29` full-suite + `7` tách Blue/Red + `8` `test_minh_features.py`).
  - `test_quick_audit.py`: **PASS**.
  - `scripts/verify_report_numbers.py --check-git-clean`: **7/7 PASS 100%**.
- **Rollback nhanh về V1 (11 kịch bản):** `git checkout main` (nhánh `main` chưa bị chạm vào, giữ nguyên tại `7f86fa0`).
