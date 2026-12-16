# KỊCH BẢN THUYẾT TRÌNH TỪNG SLIDE (SLIDE 1 -> SLIDE 14)

**Đề tài:** Phát Hiện và Phân Loại Hành Vi Mã Độc Botnet Trên Thiết Bị IoT Sử Dụng Machine Learning  
**Học phần:** Kiểm thử Xâm nhập (Penetration Testing) — Khoa CNTT, ĐH Bách khoa - ĐH Đà Nẵng  
**Nhóm thực hiện (Nhóm 4):** Nguyễn Công Minh & Ngô Văn Công  
**Phiên bản dữ liệu:** V2.2 — Toàn bộ **23/23 kịch bản Stratosphere IoT-23** (nhánh `feat/iot23-full-23-scenarios`)  
**Tổng thời lượng dự kiến:** ~8 đến 9 phút thuyết trình slide + 3 phút Demo trực tiếp  
**Ghi chú sử dụng:** Ngoài file này, bản tóm tắt ngắn gọn cho từng slide đã được nhúng sẵn trong khung **Speaker Notes (Presenter View)** của tệp `Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx`.

---

## Phần A — Mở Đầu & Giới Thiệu Nhóm (Slide 1)

### Slide 1 — Trang Bìa (`~20s`)
- **Mục tiêu:** Chào giảng viên/hội đồng, giới thiệu tên nhóm, đề tài và bố cục trình bày.
- **Lời thoại:**
  > Kính chào ThS. Nguyễn Thế Xuân Ly cùng các bạn. Hôm nay Nhóm 4 gồm Nguyễn Công Minh và Ngô Văn Công xin trình bày đồ án cuối kỳ học phần Kiểm thử Xâm nhập với đề tài **"Phát hiện và Phân loại Hành vi Mã độc Botnet trên thiết bị IoT sử dụng Machine Learning"**.
  >
  > Trong phiên bản mở rộng mới nhất này, nhóm mở rộng huấn luyện trên **toàn bộ 23/23 kịch bản chuẩn quốc tế Stratosphere IoT-23** với hơn **3,17 triệu luồng mạng sạch nhiễu**, xây dựng **kiến trúc phòng thủ lai 2 tầng**, phân loại chi tiết **7 lớp hành vi** (bổ sung họ **Okiru**) và triển khai diễn tập tấn công — phòng thủ trực tiếp giữa **3 bên độc lập**. Bài trình bày hôm nay gồm 4 phần chính: bối cảnh & dữ liệu, kiến trúc hệ thống, kết quả thực nghiệm (gồm cả thử nghiệm mã độc chưa từng học), và cuối cùng là phần Demo thực chiến.

---

## Phần B — Bối Cảnh, Dữ Liệu & Tiền Xử Lý (Slide 2 -> Slide 4)

### Slide 2 — Đặt Vấn Đề & Mục Tiêu Đề Tài (`~45s`)
- **Mục tiêu:** Giải thích vì sao IDS truyền thống hụt hơi trước Botnet IoT và bài toán đặt ra yêu cầu gì.
- **Lời thoại:**
  > **[Chỉ tay vào Thẻ 01 & 02]** Hiện nay camera IP, router gia đình rất dễ bị biến thành mạng máy tính ma (**Botnet**) do hay giữ mật khẩu điều khiển từ xa (**Telnet**) mặc định. Các họ mã độc như **Mirai, Hajime, Okiru** thì dò quét cổng ồ ạt, còn những dòng tinh vi như **Torii** lại liên lạc bí mật về máy chủ điều khiển (**C&C**) với tốc độ rất chậm và ít gói, trông giống hệt lưu lượng SmartHome bình thường.
  >
  > Các tường lửa viết luật chữ ký tĩnh theo kiểu **Snort hay Suricata** chỉ bắt được mẫu đã biết trước; hễ kẻ tấn công đổi cổng hay đổi mẫu gói là vượt mặt được ngay.
  >
  > **[Chỉ tay vào Thẻ 03 & 04]** Vì vậy khi đặt hệ thống chặn xâm nhập trực tiếp trong mạng, chúng em phải giải quyết đồng thời 2 yêu cầu: tốc độ xử lý **dưới 0,5 mili-giây mỗi luồng** để không làm nghẽn thiết bị nhúng, và **giảm tối đa báo động giả** để không chặn nhầm gói đồng bộ giờ (NTP), cảm biến (MQTT) hay cổng quản trị thiết bị (`8088`). Mục tiêu đồ án là xây dựng mô hình AI dùng **12 đặc trưng hành vi thuần** (bỏ địa chỉ IP phòng lab), xử lý bài toán lệch dữ liệu `20,5:1`, kiểm chứng độ tin cậy khoa học qua 5-LOSO OOD và chạy kiểm thử qua mô hình diễn tập 3 bên.

### Slide 3 — Tổng Quan Tập Dữ Liệu Thô & Data Hygiene 23 Kịch Bản (`~45s`)
- **Mục tiêu:** Chứng minh quy mô mở rộng toàn bộ 23 kịch bản, Data Hygiene loại nhiễu xung đột nhãn và lý do giữ tỷ lệ lệch tự nhiên.
- **Lời thoại:**
  > **[Chỉ vào bảng 4 dòng log phía trên]** Đây là log mạng thực tế trích từ bộ dữ liệu chuẩn **Stratosphere IoT-23** gồm 23 cột gốc. Nhóm loại bỏ hoàn toàn 11 cột định danh IP/UID/dịch vụ khuyết nhằm chống "học vẹt" IP phòng lab, chỉ giữ đúng **12 đặc trưng hành vi thuần**.
  >
  > **[Chỉ vào 2 ô số & Thẻ Data Hygiene phía dưới]** Từ bản nén gốc (20 kịch bản mã độc + 3 kịch bản Honeypot sạch), nhóm đọc streaming có giới hạn trần **250.000 dòng/kịch bản lớn** (Kịch bản B) thu được **3.452.765 luồng thô**. Đặc biệt, quá trình kiểm tra chất lượng (**Data Hygiene**) phát hiện **274.073 dòng nhiễu xung đột nhãn** ở `Capture-35-1` và `Capture-43-1` (gói TCP quét cổng Telnet `23` trạng thái `S0` nhưng lại bị gán nhầm là `Benign` — nếu giữ nguyên sẽ đẩy báo động giả tập test thô lên tới `64,97%`). Sau khi làm sạch minh bạch 274.073 dòng nhiễu này, hệ thống còn **3.178.692 luồng sạch**, chia phân tầng **80/20** thành **2.542.956 luồng Train** và **635.736 luồng Test độc lập** với tỷ lệ lệch tự nhiên **`20,5:1`** (`95,34%` độc hại / `4,66%` sạch).

### Slide 4 — Hành Vi Cổng & Quy Trình Chống Rò Rỉ 12 Đặc Trưng (`~55s`)
- **Mục tiêu:** Giải thích vì sao không thể viết luật `if-else` đơn giản theo trạng thái `S0`, và 3 bước làm sạch/mã hóa không làm lộ tập Test.
- **Lời thoại:**
  > **[Chỉ vào Heatmap bên trái]** Trước khi dùng AI, nhóm kiểm tra thử xem liệu có thể viết luật cứng đơn giản như *"cứ thấy trạng thái S0 (gửi gói đi mà không có phản hồi) là chặn"* hay không. Câu trả lời là **không**: nhìn vào cột `S0` trên bản đồ nhiệt toàn bộ `635.736` luồng Test 23 kịch bản, có tới **84,21% gói sạch** cũng mang trạng thái `S0` (chủ yếu ở cổng DNS `53` và đồng bộ giờ NTP `123`)! Do đó bắt buộc phải kết hợp đồng thời cả 12 thông số đưa vào mô hình AI.
  >
  > **[Chỉ lần lượt Thẻ 01 -> 03 bên phải]** Để nạp 12 cột này vào AI mà không bị rò rỉ đáp án tập Kiểm thử, nhóm đi qua 3 bước chuẩn hóa:
  > - **Bước 1:** Ở 9 cột số, chuyển các ký hiệu khuyết `-` về `0`; ở 3 cột chữ, gom các ký hiệu trống về chung nhãn `UNKNOWN`.
  > - **Bước 2:** Dùng bộ mã hóa chữ thành số (`OrdinalEncoder`) **chỉ học bảng từ điển trên tập Train 23 kịch bản** (`3` giao thức, `13` trạng thái, `185` chuỗi cờ `history`). Khi gặp chuỗi mới lạ ngoài thực tế, hệ thống tự gán mã `-1` để chạy tiếp chứ không bị lỗi dừng chương trình.
  > - **Bước 3:** Tách thang đo theo bản chất thuật toán: chỉ chuẩn hóa 9 cột số (`StandardScaler(9,)`) cho Logistic Regression, còn 4 mô hình cây giữ nguyên số gốc — và toàn bộ Train, Test lẫn Live Demo chạy qua **đúng một hàm `extract_features()` duy nhất**.

---

## Phần C — Kiến Trúc & Thiết Kế Thực Nghiệm (Slide 5 -> Slide 6)

### Slide 5 — Kiến Trúc Phòng Thủ Lai 2 Tầng (`~45s`)
- **Mục tiêu:** Trình bày luồng đi khép kín của mô hình phòng thủ 3 tầng bảo vệ.
- **Lời thoại:**
  > **[Chỉ theo mũi tên trên sơ đồ khối ở giữa]** Đây là kiến trúc tổng thể của hệ thống gồm 3 bên độc lập: Red Team bắn gói tấn công, cảm biến mạng đo đặc trưng chuyển về **Trạm gác AI ở giữa**, và phía bên phải là Thiết bị IoT được bảo vệ.
  >
  > **[Chỉ 3 thẻ dưới đáy từ trái sang phải]** Cơ chế bảo vệ gồm 3 lớp nối tiếp:
  > - **Tầng L1 (AI):** Bộ phân loại nhị phân chấm điểm `Sạch/Độc` dưới `0,5 ms`; hễ phát hiện bất thường thì mô hình đa lớp **7 hành vi** gắn nhãn chi tiết đây là `Quét cổng`, `DDoS`, `Okiru`, `Dò mật khẩu` hay `C&C`.
  > - **Tầng L2 (`IP-Blacklist` & Luật `Hybrid-L2`):** Luôn kiểm tra danh sách đen **trước** khi xét gói — IP nào đã vi phạm thì mọi kết nối sau đều bị khóa cứng (kể cả cố gửi gói sạch để lách); đồng thời lớp luật `Hybrid-L2` bắt thêm các cổng C&C nhạy cảm (`4444, 6667, 8443`) và hành vi quét từ 5 cổng trở lên trong 60 giây.
  > - **Bảo vệ IoT Đóng Mặc Định:** Thiết bị IoT luôn hỏi Trạm gác AI trước khi phục vụ: nếu IP bị khóa thì chặn trả `403`, còn nếu Trạm gác AI bị mất kết nối thì thiết bị tự ngắt an toàn trả `503` chứ không mở cửa cho qua.

### Slide 6 — Cấu Hình 5 Thuật Toán, Regularization & Chiến Lược Dữ Liệu Lệch `20,5:1` (`~45s`)
- **Mục tiêu:** Trình bày cấu hình 5 mô hình, cách điều chuẩn LightGBM chống học vẹt cổng `8088`, và chiến lược xử lý lệch dữ liệu `20,5:1`.
- **Lời thoại:**
  > **[Chỉ bảng bên trái]** Nhóm huấn luyện đối sánh **5 thuật toán** trên cùng **2.542.956 luồng Train** sạch nhiễu của 23 kịch bản. Riêng LightGBM được cấu hình điều chuẩn chặt hơn (`250 cây`, `độ sâu 7`, `31 lá`, lấy mẫu `70% cột` mỗi cây với `colsample_bytree=0,7` và phạt `reg_lambda=5,0`). Nhờ vậy, khi kiểm tra chéo **50 hạt giống ngẫu nhiên** giả lập người dùng hợp lệ truy cập cổng Web IoT `8088`, tỷ lệ báo nhầm giảm về **0/50** (xác suất độc hại chỉ từ `0,1064` đến `0,2882`), trong khi vẫn bắt DDoS cổng `8080` ở mức `0,9999`.
  >
  > **[Chỉ Thẻ 02 & 03 bên phải]** Trước tình trạng lệch **`20,5:1`** (`95,34%` độc hại / `4,66%` sạch), nhóm không áp dụng `SMOTE` hay `class_weight='balanced'` mù quáng cho tầng L1 Nhị phân vì thực nghiệm chứng minh làm vậy khiến mô hình rơi rụng mạnh trên gói tấn công thực tế (`ML-Only` tụt từ `23/28` xuống `7/28` hoặc `9/28` và phát sinh `1/4` FP). Nhóm **giữ phân phối tự nhiên kèm hiệu chỉnh ngưỡng hậu kỳ (`Threshold Tuning`)** cho L1 Nhị phân, và dùng **`sample_weight` nghịch đảo tần suất** cho L1 Đa lớp **7 hành vi** để không bỏ sót lớp cực hiếm **Torii**.

---

## Phần D — Kết Quả Thực Nghiệm & Kiểm Chứng Khoa Học (Slide 7 -> Slide 10)

### Slide 7 — Đối Sánh 5 Thuật Toán & Đường Cong ROC / PR-AUC (`~45s`)
- **Mục tiêu:** Chốt lý do chọn LightGBM dựa trên 4 con số cứng (chính xác nhất, ROC/PR-AUC cao nhất, trễ nhỏ nhất, báo động giả thấp).
- **Lời thoại:**
  > **[Chỉ vào bảng đối sánh trên cùng]** Trên toàn bộ **635.736 luồng Test độc lập** của 23 kịch bản, cả 4 mô hình cây đều vượt `99,75%` Accuracy, bỏ xa Logistic Regression (`99,25%`, FPR `12,96%`) do dữ liệu mạng có ranh giới phi tuyến.
  >
  > **[Chỉ vào hàng tô xanh và thẻ bên phải]** Nhóm chọn **LightGBM** làm lõi triển khai vì hội tụ đủ 4 ưu thế:
  > 1. Dẫn đầu tuyệt đối cả **ROC-AUC (`0,999998`)** lẫn **PR-AUC (`1,000000`)**, Accuracy **`99,9912%`** và F1-Score **`99,9954%`**.
  > 2. Thời gian train toàn bộ `2,54` triệu dòng hợp lý: **`45,24 giây`** (nhanh hơn Random Forest `51,45s`).
  > 3. Khi trích lõi C++ để suy luận từng luồng đơn lẻ, độ trễ trung bình chỉ **`0,1819 mili-giây`** (`P95 = 0,1874 ms`), nhanh hơn gấp ~2,7 lần giới hạn `0,5 ms` của IPS inline.
  > 4. Tỷ lệ báo động giả trên luồng sạch chỉ **`0,14%`** (`0,1384%`, `41/29.620`), và khi đối kiểm chéo trên tập cũ `1,14M` vẫn giữ vững `99,9863%` Accuracy (`F1 = 99,9925%`), cũng như **`99,23%` TNR** trên 3 Honeypot thuần sạch.

### Slide 8 — Ma Trận Nhầm Lẫn Nhị Phân & Đa Lớp 7 Hành Vi (`~40s`)
- **Mục tiêu:** Đọc chi tiết số liệu từng lớp (kể cả họ mới `Okiru` 130.920 mẫu) và `Torii` (6/6 vs 4/6).
- **Lời thoại:**
  > **[Chỉ lần lượt hình trái -> phải]** Nhìn vào ma trận nhầm lẫn của mô hình **Nhị phân bên trái**: trên `606.116` luồng tấn công chỉ bỏ sót đúng **15 luồng** (`TP = 606.101`, `Recall = 99,9975%`), còn trong `29.620` luồng sạch chỉ báo nhầm **41 luồng** (`TN = 29.579`, `TNR = 99,86%`, `FPR = 0,14%`).
  >
  > Bên phải là ma trận của mô hình **Đa lớp 7 hành vi** đạt độ đúng tổng thể **`99,98%`** và **Macro F1 `98,59%`**: nổi bật là họ mới **`Okiru` (`130.920` mẫu)** và **`DDoS` (`75.931` mẫu)** đều đạt **`100,00%` F1**, `PortScan` đạt `99,99%`, `Attack/BruteForce` và `C&C (Generic)` cùng đạt `98,99%`. Đặc biệt trên `6` mẫu **Torii** của tập Test, mô hình Đa lớp nhờ cân bằng trọng số đã bắt đúng cả **`6/6` (`Recall 100%`, `F1 92,31%`)**, trong khi mô hình Nhị phân ở ngưỡng `0,5` bắt `4/6` (`66,67%`).

### Slide 9 — AI Dựa Vào Cột Nào (SHAP) & Kiểm Chứng Không Học Vẹt Cổng (Ablation) (`~45s`)
- **Mục tiêu:** Giải thích câu hỏi phản biện: *"AI có đang học vẹt số cổng không?"*
- **Lời thoại:**
  > **[Chỉ biểu đồ trái -> phải]** Để trả lời câu hỏi *"liệu mô hình có chỉ biết nhìn số hiệu cổng để bắt Botnet hay không"*, nhóm làm 2 phép thử trên hệ thống 23 kịch bản:
  > - **Bên trái (TreeSHAP trên 10.000 mẫu Test):** đo mức đóng góp của từng cột, cho thấy **Cổng đích `id.resp_p` (`1,3935`)** và **Cổng nguồn `id.orig_p` (`0,9372`)** dẫn đầu, tiếp nối đồng đều bởi **`proto` (`0,6827`)**, **`orig_ip_bytes` (`0,5416`)**, **`orig_pkts` (`0,4344`)** và **`history` (`0,4063`)** — phản ánh mô hình đã tận dụng đa dạng tín hiệu hành vi hơn hẳn bản 11 kịch bản nhờ `colsample_bytree=0,7`.
  > - **Bên phải (True Retrain Ablation — bỏ từng nhóm cột và train lại từ đầu):** khi **xóa sạch cả 2 cột Cổng nguồn lẫn Cổng đích** rồi huấn luyện lại trên `2,54` triệu dòng, F1-Score chỉ giảm rất nhẹ **`-0,3236%`** xuống **`99,6718%`** (vững hơn cả mức `-0,4400%` ở bản 11 kịch bản), chứng minh AI nắm vững cấu trúc gói tin bất kể đổi cổng!

### Slide 10 — Thử Nghiệm Mã Độc Chưa Từng Học (Zero-Day / 5-Scenario LOSO) (`~50s`)
- **Mục tiêu:** Cho thấy sự nhảy vọt khi mở rộng sang 23 kịch bản trên LOSO Hakai/Mirai-Var/Okiru, đồng thời chỉ rõ điểm mù còn lại ở `LOSO_Torii`.
- **Lời thoại:**
  > **[Chỉ vào ma trận bên trái]** Ở bài kiểm tra khắc nghiệt giấu hẳn từng họ mã độc khỏi tập Train (cùng `26.599` luồng sạch tách riêng từ tập Test):
  > - Nhờ đa dạng dữ liệu từ 23 kịch bản, khả năng khái quát hóa ngoài miền tăng vọt: **`LOSO_Muhstik` đạt `F1 = 90,51%`**, **`LOSO_Mirai-Var` nhảy từ `0,95%` lên `81,75%`**, **`LOSO_Hakai` tăng từ `0%` lên `35,37%`** (`PR-AUC = 0,8969`), và họ mới **`LOSO_Okiru` đạt `66,48%`** (`PR-AUC = 0,9994`).
  > - Tuy nhiên, khi giấu hoàn toàn họ C&C ẩn danh **`LOSO_Torii`**, dù `ROC-AUC = 0,9665`, tại ngưỡng cứng `0,5` mô hình vẫn **`0/30` (`F1 = 0,00%`, `PR-AUC = 0,0626`)**; trên đối chứng Torii thô mô hình đóng gói bắt `20/30 (66,67%)` nhưng Strict OOD vẫn `0/30`.
  >
  > **[Chỉ thẻ xanh dương góc dưới phải]** Thực nghiệm khẳng định lại nguyên lý thiết kế: **dữ liệu 23 kịch bản giúp giảm mạnh điểm mù nhưng không thay thế được tầng luật `Hybrid-L2`** để bọc lót các kết nối C&C Zero-Day siêu ít gói.

---

## Phần E — Hệ Thống Live Demo 3 Bên, Đối Chứng & Kết Luận (Slide 11 -> Slide 14)

### Slide 11 — Môi Trường Diễn Tập Thực Chiến & 6 Lớp Bảo Vệ (`~40s`)
- **Mục tiêu:** Giới thiệu cấu trúc 3 bên chạy thực tế (Red/Blue/Victim + Zeek) và 36/36 PyTest tự động.
- **Lời thoại:**
  > **[Chỉ vào 2 ảnh bên trái]** Nhóm hiện thực hóa kiến trúc trên thành môi trường diễn tập gồm 3 tiến trình độc lập: bảng điều khiển **Red Team** giả lập 5 kịch bản bắn traffic TCP/HTTP thật (`4` luồng sạch và `28` luồng tấn công); **Thiết bị SmartCam IoT** ở cổng `:8088` / `:2323` và **Trạm gác AI SOC** ở cổng `:5000`, kèm cầu nối đọc trực tiếp log **Zeek thật**.
  >
  > **[Chỉ Thẻ 02 bên phải]** Toàn bộ hệ thống đã vượt qua **`36/36 PyTest`** (`29` bài test toàn diện + `7` bài kiểm thử tách module `blue_team/` và `red_team/`) với 6 lớp gia cố an toàn phần mềm: `IP-Blacklist` kiểm trước mọi luồng, chống XSS, xác thực `X-SOC-Token`, chặn SSRF, giới hạn RAM 10.000 IP và cơ chế đóng an toàn Fail-Closed.

### Slide 12 — Giao Diện SOC Dashboard & Độ Trễ Thực Tế (`~30s`)
- **Mục tiêu:** Chứng minh hệ thống 23 kịch bản chạy mượt mà với độ trễ siêu thấp và 0 báo động giả.
- **Lời thoại:**
  > **[Chỉ vào ảnh Dashboard & 3 ô số bên phải]** Đây là ảnh chụp màn hình **SOC Dashboard** thực tế sau khi nạp mô hình LightGBM 23 kịch bản dưới chế độ `Hybrid-L2`: toàn bộ **`28/28` luồng tấn công** đều bị chặn sạch và gắn nhãn đúng từ bộ phân lớp **7 hành vi**, còn `4` luồng thiết bị sạch (`NTP, MQTT, SmartHome` cổng `8088/443`) đi qua trơn tru với **0 báo động giả**.
  >
  > Khi đo thực tế 100 request HTTP cục bộ, độ trễ AI Guardian đạt **`0,23–0,26 ms`**, còn độ trễ khứ hồi HTTP toàn trình trung bình là **`5,97 ms`** (`P95 = 16,25 ms`).

### Slide 13 — Đối Chứng Đóng Góp Từng Lớp: ML-Only vs Hybrid-L2 (`~40s`)
- **Mục tiêu:** Tổng kết định lượng bước tiến `23/28 -> 27/28 -> 28/28` trên bản 23 kịch bản.
- **Lời thoại:**
  > **[Chỉ bảng và biểu đồ bên trái]** Đo lặp lại 3 vòng sau khi xóa sạch Blacklist giữa mỗi vòng:
  > - Ở tầng **ML trực tiếp (`L1` thuần)**, mô hình 23 kịch bản đã cải thiện khả năng tự phát hiện từ `21/28` (bản 11 kịch bản) lên **`23/28 (82,14%)`** — bắt trọn BruteForce (`6/6`), Hajime (`10/10`), **Mirai (`6/8`)** và `1/4` Torii, đồng thời giữ `0/4` FP.
  > - Khi bật thêm **`IP-Blacklist`**, 4 luồng tái kết nối sau khi IP lộ bị khóa cứng giúp đạt **`27/28 (96,4%)`**.
  > - Cuối cùng khi bật **`Hybrid-L2`**, luật tầng 2 bắt gọn gói Torii C&C cổng `4444` đầu tiên, nâng tỷ lệ chặn lên **`28/28 (100,0%)`** với **0/4 báo động giả**.

### Slide 14 — Kết Luận & Hướng Phát Triển (`~30s`)
- **Mục tiêu:** Chốt lại thành quả phiên bản V2.2 (23 kịch bản), bài học rút ra và mời hội đồng đặt câu hỏi.
- **Lời thoại:**
  > Tổng kết lại, trên nhánh nâng cấp **23/23 kịch bản Stratosphere IoT-23**, nhóm đã xử lý triệt để `274.073` dòng nhiễu xung đột nhãn (Data Hygiene), điều chuẩn LightGBM triệt tiêu `0/50` lỗi chặn nhầm cổng `8088`, đạt Accuracy **`99,9912%`**, F1 **`99,9954%`**, ROC-AUC **`0,999998`**, độ trễ **`0,1819 ms`**, phân loại **7 hành vi** (`Macro F1 = 98,59%`, có **Okiru**) và đạt **`28/28` (0% FP)** trên Live Demo với nhánh dự phòng `main` (11 kịch bản) vẫn giữ nguyên an toàn.
  >
  > Hướng phát triển tiếp theo là kết hợp ngưỡng động theo ngữ cảnh thiết bị, tích hợp đặc trưng đếm cổng theo cửa sổ thời gian vào vector ML và bổ sung mô hình học bất thường cho các Zero-Day dạng Torii. Em xin trân trọng cảm ơn thầy cô và các bạn đã lắng nghe!

---

## Phần F — Mẹo Đọc Thuật Ngữ & Ký Hiệu Khi Thuyết Trình

| Ký hiệu / Thuật ngữ trên slide | Cách đọc tự nhiên bằng tiếng Việt |
|---|---|
| `Data Hygiene` | "Làm sạch nhiễu xung đột nhãn" |
| `C&C` | "Xi en xi — máy chủ điều khiển botnet" |
| `S0`, `SF`, `RSTR` | "Trạng thái S-không (gửi đi chưa có phản hồi)", "S-F (kết nối hoàn chỉnh)", "R-S-T-R (bị ngắt reset)" |
| `OrdinalEncoder` | "Bộ mã hóa nhãn chữ sang số" |
| `ROC-AUC = 0,999998` | "Chỉ số ROC-AUC đạt 0 phẩy 999998" |
| `PR-AUC = 1,000000` | "Chỉ số PR-AUC đạt xấp xỉ 1,000000" |
| `SHAP` | "Sáp — phương pháp đo mức đóng góp từng cột" |
| `Ablation` | "Áp-lây-sần — thử cắt bỏ cột rồi train lại" |
| `LOSO / OOD` | "Lô-sô — giấu một họ mã độc khi học để thử ngoài miền" |
| `Okiru` | "Ô-ki-ru — biến thể botnet IoT tấn công bộ định tuyến ARC" |
| `Fail-Closed` | "Đóng an toàn mặc định" |
| `Hybrid-L2` | "Tầng luật bổ trợ lai L2" |

---

## Phần G — Bộ 8 Câu Hỏi Phản Biện Dự Kiến (Q&A)

1. **Tại sao khi mở rộng lên 23 kịch bản nhóm lại phải áp dụng quy tắc Data Hygiene loại 274.073 dòng?**  
   -> Vì trong `Capture-35-1` (`197.535` dòng) và `Capture-43-1` (`76.538` dòng), tồn tại `274.073` luồng TCP tới cổng `23` (Telnet) trạng thái `S0` nhưng lại mang nhãn gốc `Benign`. Trong khi đó, 3 bộ Honeypot sạch hoàn toàn (`4-1, 5-1, 7-1`) có `0` dòng cổng `23`, và các capture khác gán gần `100%` Malicious cho đúng vector đặc trưng này. Nếu giữ lại sẽ gây mâu thuẫn nhãn khiến FPR trên tập test thô vọt lên `64,97%`; sau khi làm sạch, FPR giảm còn `0,14%` và trên 3 Honeypot vẫn đạt `99,23%` TNR.
2. **Dữ liệu 23 kịch bản bị lệch `20,5:1` (`95,34%` Malicious / `4,66%` Benign), sao nhóm không dùng `class_weight='balanced'` hay SMOTE cho bộ nhị phân?**  
   -> Nhóm đã chạy thực nghiệm đối chứng cả 6 phương án (`imbalance_comparison.json`). Kết quả cho thấy ở bài toán nhị phân, lớp Malicious cực đa dạng trong khi Benign tập trung; dùng `class_weight='balanced'` hay `cost-sensitive {0:3, 1:1}` làm trọng số phạt chệch hướng khiến hiệu năng bắt gói tấn công thực tế trên Live Demo sụt mạnh (từ `23/28` xuống `7/28` hoặc `9/28` và phát sinh `1/4` FP). Giữ phân phối tự nhiên + hiệu chỉnh ngưỡng `Threshold Tuning` cho phép tùy biến FPR (`0,14%` ở `0,5` xuống `0,04%` ở `0,95`) mà vẫn đạt `23/28` ML và `28/28` Hybrid-L2 (`0/4` FP). Riêng mô hình Đa lớp **7 hành vi** bắt buộc dùng `sample_weight` nghịch đảo tần suất nên bắt trọn **Torii `6/6`**.
3. **Tại sao bản V2 tăng `n_estimators=250, max_depth=7, colsample_bytree=0,7, reg_lambda=5,0` thay vì giữ `max_depth=6` cũ?**  
   -> Khi mới gộp 23 kịch bản với cấu hình cũ (`colsample_bytree=1,0`), cây dễ dựa quá mức vào vài cặp đặc trưng cổng/kích thước khiến traffic Web sạch vào cổng `8088` thỉnh thoảng bị chấm nhầm xác suất cao ở một số random seed. Thêm `colsample_bytree=0,7` (mỗi cây chỉ xét 70% cột) và `reg_lambda=5,0` buộc mô hình học đều các đặc trưng hành vi, kết quả kiểm tra `50` hạt giống ngẫu nhiên cổng `8088` đạt **`0/50` báo nhầm** (xác suất `0,1064–0,2882`), đồng thời giữ độ trễ `0,1819 ms`.
4. **Ở Heatmap Slide 4 thấy `84,21%` gói sạch có trạng thái `S0`, làm sao AI không chặn nhầm?**  
   -> Vì `S0` sạch chủ yếu nằm ở giao thức **UDP** trên cổng `53` (DNS) hoặc `123` (NTP), trong khi `S0` của Mirai/Hajime/Okiru nằm ở giao thức **TCP** trên cổng `23`, `2323`, `8080`, `37215`, kèm khác biệt rõ rệt về kích thước IP (`orig_ip_bytes`) và chuỗi cờ `history`.
5. **Trong Demo, khi chạy trên 1 máy hoặc qua script Red Team thì có phải "tạo log giả" không?**  
   -> Không ạ. Cảm biến `blue_team/iot_network_sensor.py` mở cổng TCP/UDP thật (`:8088`, `:2323`, `:8080`, `:4444`...) và tự đo đặc trưng từ kết nối socket thật; ngoài script Python Red Team, có thể dùng thẳng `nmap` hay `curl` bắn vào cảm biến, Blue Team vẫn phát hiện và cắt kết nối bằng `TCP RST` / `HTTP 403` bình thường.
6. **Nếu IP đã bị khóa (`IP-Blacklist`), sao trên bảng SOC vẫn thấy log hiện thêm các dòng sau đó?**  
   -> Do việc chặn thực thi ở tầng ứng dụng cảm biến (chưa đẩy rule xuống Windows Firewall) nên attacker vẫn mở được TCP tới cổng cảm biến; nhưng ngay lúc vừa nhận kết nối từ IP đã khóa, cảm biến bắn `TCP RST` cắt đứt tức thì (`0 B / 0 B`) và chỉ báo lên Guardian để cộng dồn bộ đếm số lần vi phạm.
7. **Tại sao phải thêm lớp `Hybrid-L2` khi bản 23 kịch bản đã đạt `99,9912%` Accuracy và tăng mạnh LOSO?**  
   -> Dù bản 23 kịch bản đã kéo `LOSO_Mirai-Var` lên `81,75%` và `LOSO_Hakai` lên `35,37%`, với dòng C&C siêu kín như `LOSO_Torii`, mô hình thuần ML vẫn `0/30` ở ngưỡng `0,5` dù `ROC-AUC = 0,9665`. Lớp `Hybrid-L2` bọc lót đúng điểm mù đó (`23/28 -> 28/28`, `0/4` FP).
8. **Nếu hệ thống phòng vệ cần quay về bản Baseline 11 kịch bản đã nghiệm thu trước đó thì xử lý ra sao?**  
   -> Toàn bộ phiên bản Baseline 11 kịch bản V1 vẫn nguyên vẹn 100% trên nhánh `main` (commit `7f86fa0`) cùng các file `train_set.csv`, `test_set.csv`, `IoT23_Diverse_Combined_1GB.csv` không hề bị ghi đè; chỉ cần `git checkout main` là quay về cấu hình cũ ngay lập tức.
