# KỊCH BẢN THUYẾT TRÌNH TỪNG SLIDE (SLIDE 1 -> SLIDE 14)

**Đề tài:** Phát Hiện và Phân Loại Hành Vi Mã Độc Botnet Trên Thiết Bị IoT Sử Dụng Machine Learning  
**Học phần:** Kiểm thử Xâm nhập (Penetration Testing) — Khoa CNTT, ĐH Bách khoa - ĐH Đà Nẵng  
**Nhóm thực hiện (Nhóm 4):** Nguyễn Công Minh & Ngô Văn Công  
**Tổng thời lượng dự kiến:** ~8 đến 9 phút thuyết trình slide + 3 phút Demo trực tiếp  
**Ghi chú sử dụng:** Ngoài file này, bản tóm tắt ngắn gọn cho từng slide đã được nhúng sẵn trong khung **Speaker Notes (Presenter View)** của tệp `Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx`.

---

## Phần A — Mở Đầu & Giới Thiệu Nhóm (Slide 1)

### Slide 1 — Trang Bìa (`~20s`)
- **Mục tiêu:** Chào giảng viên/hội đồng, giới thiệu tên nhóm, đề tài và bố cục trình bày.
- **Lời thoại:**
  > Kính chào ThS. Nguyễn Thế Xuân Ly cùng các bạn. Hôm nay Nhóm 4 gồm Nguyễn Công Minh và Ngô Văn Công xin trình bày đồ án cuối kỳ học phần Kiểm thử Xâm nhập với đề tài **"Phát hiện và Phân loại Hành vi Mã độc Botnet trên thiết bị IoT sử dụng Machine Learning"**.
  >
  > Nhóm xây dựng hệ thống từ dữ liệu gần **5,7 triệu luồng mạng IoT-23**, thiết kế **kiến trúc phòng thủ lai 2 tầng**, và triển khai diễn tập tấn công — phòng thủ trực tiếp giữa **3 bên độc lập**. Bài trình bày hôm nay gồm 4 phần chính: bối cảnh & dữ liệu, kiến trúc hệ thống, kết quả thực nghiệm (gồm cả thử nghiệm mã độc chưa từng học), và cuối cùng là phần Demo thực chiến.

---

## Phần B — Bối Cảnh, Dữ Liệu & Tiền Xử Lý (Slide 2 -> Slide 4)

### Slide 2 — Đặt Vấn Đề & Mục Tiêu Đề Tài (`~45s`)
- **Mục tiêu:** Giải thích vì sao IDS truyền thống hụt hơi trước Botnet IoT và bài toán đặt ra yêu cầu gì.
- **Lời thoại:**
  > **[Chỉ tay vào Thẻ 01 & 02]** Hiện nay camera IP, router gia đình rất dễ bị biến thành mạng máy tính ma (**Botnet**) do hay giữ mật khẩu điều khiển từ xa (**Telnet**) mặc định. Các họ mã độc như **Mirai, Hajime** thì dò quét cổng ồ ạt, còn những dòng tinh vi như **Torii** lại liên lạc bí mật về máy chủ điều khiển (**C&C**) với tốc độ rất chậm và ít gói, trông giống hệt lưu lượng SmartHome bình thường.
  >
  > Các tường lửa viết luật chữ ký tĩnh theo kiểu **Snort hay Suricata** chỉ bắt được mẫu đã biết trước; hễ kẻ tấn công đổi cổng hay đổi mẫu gói là vượt mặt được ngay.
  >
  > **[Chỉ tay vào Thẻ 03 & 04]** Vì vậy khi đặt hệ thống chặn xâm nhập trực tiếp trong mạng, chúng em phải giải quyết đồng thời 2 yêu cầu: tốc độ xử lý **dưới 0,5 mili-giây mỗi luồng** để không làm nghẽn thiết bị nhúng, và **giảm tối đa báo động giả** để không chặn nhầm gói đồng bộ giờ (NTP) hay cảm biến (MQTT). Mục tiêu đồ án là xây dựng mô hình AI dùng **12 đặc trưng hành vi thuần** (bỏ địa chỉ IP phòng lab), kiểm chứng độ tin cậy khoa học, và chạy kiểm thử qua mô hình diễn tập 3 bên.

### Slide 3 — Tổng Quan Tập Dữ Liệu Thô IoT-23 (`~45s`)
- **Mục tiêu:** Chứng minh quy mô dữ liệu lớn và lý do phải loại IP/cột định danh, gộp chung 11 kịch bản trước khi chia 80/20.
- **Lời thoại:**
  > **[Chỉ vào bảng 4 dòng log phía trên]** Đây là 4 dòng log mạng thực tế trích từ bộ dữ liệu chuẩn **Stratosphere IoT-23** gồm 23 cột gốc. Nhìn vào 3 cột tô đỏ bên trái — **Thời gian/ID, IP nguồn, Dịch vụ** — có thể thấy địa chỉ IP `192.168.100.103` gắn cố định với máy phòng lab, còn cột dịch vụ gần như toàn dấu gạch ngang. Nếu giữ các cột này, mô hình sẽ **"học vẹt" IP phòng lab** thay vì học hành vi mạng, ra mạng thật sẽ sụp đổ ngay. Do đó nhóm loại bỏ 11 cột định danh/rỗng/nhãn, chỉ giữ đúng **12 đặc trưng hành vi thuần**.
  >
  > **[Chỉ vào 2 ô số & Thẻ 02 phía dưới]** Nhóm hợp nhất **11 tệp kịch bản thực tế** (gồm 9 tệp mã độc và 2 tệp thiết bị sạch) thành **5.696.295 luồng**, rồi chia phân tầng **80/20** thành khoảng **4,56 triệu** dòng Train và **1,14 triệu** dòng Test. Lý do phải gộp chung trước khi chia là để tránh tình trạng chia theo từng tệp rời rạc khiến tập Train thiếu hẳn dữ liệu sạch, đồng thời ghi nhận tỷ lệ mất cân bằng **91,26% độc hại và 8,74% sạch** để xử lý ở bước huấn luyện.

### Slide 4 — Hành Vi Cổng & Quy Trình Chống Rò Rỉ 12 Đặc Trưng (`~55s`)
- **Mục tiêu:** Giải thích vì sao không thể viết luật `if-else` đơn giản theo trạng thái `S0`, và 3 bước làm sạch/mã hóa không làm lộ tập Test.
- **Lời thoại:**
  > **[Chỉ vào Heatmap bên trái]** Trước khi dùng AI, nhóm kiểm tra thử xem liệu có thể viết luật cứng đơn giản như *"cứ thấy trạng thái S0 (gửi gói đi mà không có phản hồi) là chặn"* hay không. Câu trả lời là **không**: nhìn vào cột `S0` trên bản đồ nhiệt, ở cổng 23 hay 2323 thì 100% là mã độc, nhưng ở cổng DNS 53 và đồng bộ giờ NTP 123 cũng mang trạng thái `S0` mà lại **100% là gói sạch**! Thực nghiệm cho thấy **90,87% gói sạch trong tập Test mang trạng thái `S0`**. Do đó bắt buộc phải kết hợp đồng thời cả 12 thông số (cổng, giao thức, byte, số gói, chuỗi cờ...) đưa vào mô hình AI.
  >
  > **[Chỉ lần lượt Thẻ 01 -> 03 bên phải]** Để nạp 12 cột này vào AI mà không bị rò rỉ đáp án tập Kiểm thử, nhóm đi qua 3 bước chuẩn hóa:
  > - **Bước 1:** Ở 9 cột số, chuyển các ký hiệu khuyết `-` về `0`; ở 3 cột chữ, gom các ký hiệu trống về chung nhãn `UNKNOWN`.
  > - **Bước 2:** Dùng bộ mã hóa chữ thành số (`OrdinalEncoder`) **chỉ học bảng từ điển trên tập Train** (3 giao thức, 13 trạng thái, 230 chuỗi cờ). Khi gặp chuỗi mới lạ ngoài thực tế, hệ thống tự gán mã `-1` để chạy tiếp chứ không bị lỗi dừng chương trình.
  > - **Bước 3:** Tách thang đo theo bản chất thuật toán: chỉ chuẩn hóa 9 cột số về cùng thang đo cho mô hình tuyến tính Logistic Regression, còn 4 mô hình cây giữ nguyên số gốc (như cổng 23, 80) — và toàn bộ quá trình Train, Test lẫn Demo chạy qua **đúng một quy trình xử lý duy nhất** để không bị sai lệch.

---

## Phần C — Kiến Trúc & Thiết Kế Thực Nghiệm (Slide 5 -> Slide 6)

### Slide 5 — Kiến Trúc Phòng Thủ Lai 2 Tầng (`~45s`)
- **Mục tiêu:** Trình bày luồng đi khép kín của mô hình phòng thủ 3 tầng bảo vệ.
- **Lời thoại:**
  > **[Chỉ theo mũi tên trên sơ đồ khối ở giữa]** Đây là kiến trúc tổng thể của hệ thống gồm 3 bên độc lập: Red Team bắn gói tấn công, cảm biến mạng đo đặc trưng chuyển về **Trạm gác AI ở giữa**, và phía bên phải là Thiết bị IoT được bảo vệ.
  >
  > **[Chỉ 3 thẻ dưới đáy từ trái sang phải]** Cơ chế bảo vệ gồm 3 lớp nối tiếp:
  > - **Tầng L1 (AI):** Bộ phân loại nhị phân chấm điểm `Sạch/Độc` dưới 0,5 mili-giây; hễ phát hiện bất thường thì mô hình đa lớp 6 hành vi gắn nhãn chi tiết đây là `Quét cổng`, `DDoS`, `Dò mật khẩu` hay `C&C`.
  > - **Tầng L2 (`IP-Blacklist` & Luật `Hybrid-L2`):** Luôn kiểm tra danh sách đen **trước** khi xét gói — IP nào đã vi phạm thì mọi kết nối sau đều bị khóa cứng (kể cả cố gửi gói sạch để lách); đồng thời lớp luật `Hybrid-L2` bắt thêm các cổng C&C nhạy cảm (`4444, 6667, 8443`) và hành vi quét từ 5 cổng trở lên trong 60 giây.
  > - **Bảo vệ IoT Đóng Mặc Định:** Thiết bị IoT luôn hỏi Trạm gác AI trước khi phục vụ: nếu IP bị khóa thì chặn trả `403`, còn nếu Trạm gác AI bị mất kết nối thì thiết bị tự ngắt an toàn trả `503` chứ không mở cửa cho qua.

### Slide 6 — Cấu Hình 5 Thuật Toán & 4 Phép Kiểm Chứng (`~40s`)
- **Mục tiêu:** Cho thấy cấu hình so sánh công bằng giữa 5 mô hình, cách xử lý lớp cực hiếm (Torii 28 mẫu) và 4 tuyến kiểm định sắp báo cáo.
- **Lời thoại:**
  > **[Chỉ bảng bên trái]** Nhóm huấn luyện đối sánh **5 thuật toán** trên cùng **4.557.036 luồng Train**: từ mô hình tuyến tính Logistic Regression đến 4 mô hình cây (Decision Tree, Random Forest, XGBoost và LightGBM) với cấu hình công bằng và lưu trọn bộ mô hình + bộ mã hóa vào 2 tệp đóng gói để dùng lại trực tiếp khi demo.
  >
  > **[Chỉ Thẻ 02 & 03 bên phải]** Riêng ở bài toán **phân loại 6 hành vi**, dữ liệu lệch rất mạnh: nhóm quét cổng chiếm hàng triệu dòng trong khi mã độc điều khiển ngầm **Torii chỉ có đúng 28 luồng Train**, nên nhóm gán **trọng số phạt tỷ lệ nghịch** theo số mẫu để mô hình không bỏ qua lớp hiếm này. Sau khi train xong, mô hình được kiểm chứng qua **4 phép đo**: độ phân tách trên 1,14 triệu mẫu Test, đo đóng góp đặc trưng (SHAP), thử bỏ cột (Ablation), và thử giấu hẳn họ mã độc chưa từng học (Zero-Day / LOSO).

---

## Phần D — Kết Quả Thực Nghiệm & Kiểm Chứng Khoa Học (Slide 7 -> Slide 10)

### Slide 7 — Đối Sánh 5 Thuật Toán & Đường Cong ROC / PR-AUC (`~45s`)
- **Mục tiêu:** Chốt lý do chọn LightGBM dựa trên 4 con số cứng (chính xác nhất, nhanh nhất, trễ nhỏ nhất, báo động giả thấp).
- **Lời thoại:**
  > **[Chỉ vào bảng đối sánh trên cùng]** Trên toàn bộ **1.139.259 luồng Test độc lập**, 4 mô hình cây đều vượt 99,89% Accuracy, bỏ xa Logistic Regression (98,85%) do dữ liệu mạng có ranh giới phi tuyến.
  >
  > **[Chỉ vào hàng tô xanh và thẻ bên phải]** Nhóm chọn **LightGBM** làm lõi triển khai vì hội tụ đủ 4 ưu thế:
  > 1. Dẫn đầu cả **ROC-AUC (`0,999992`)** lẫn **PR-AUC (`0,999999`)**, F1-Score đạt **`99,9955%`**.
  > 2. Thời gian train nhanh nhất bảng: chỉ **20,30 giây** cho hơn 4,5 triệu dòng (nhanh gấp ~3,5 lần Random Forest).
  > 3. Khi trích lõi C++ để suy luận từng luồng đơn lẻ (đo trên Notebook 02), độ trễ trung bình chỉ **0,0906 mili-giây**, nhanh hơn gấp 5 lần ngưỡng `0,5 ms` của yêu cầu IPS.
  > 4. Tỷ lệ báo động giả trên luồng sạch chỉ **0,08%** (`81` trên `99.592` luồng sạch).

### Slide 8 — Ma Trận Nhầm Lẫn Nhị Phân & Đa Lớp 6 Hành Vi (`~40s`)
- **Mục tiêu:** Đọc chi tiết số liệu từng lớp và khéo léo dẫn ra điểm đáng chú ý ở `Torii` (2/2 vs 0/2) để mở sang Slide 10.
- **Lời thoại:**
  > **[Chỉ lần lượt hình trái -> phải]** Nhìn vào ma trận nhầm lẫn của mô hình **Nhị phân bên trái**: trên hơn 1 triệu luồng tấn công chỉ bỏ sót đúng **13 luồng**, còn trong gần 100 nghìn luồng sạch chỉ báo nhầm **81 luồng** (`0,08%`).
  >
  > Bên phải là ma trận của mô hình **Đa lớp 6 hành vi** đạt độ đúng tổng thể **99,94%** và **Macro F1 `97,95%`**: các nhóm `Sạch`, `Quét cổng`, `DDoS`, `Dò mật khẩu` đều đạt F1 từ 97,7% tới 99,98%. Tuy nhiên anh/chị và thầy cô để ý điểm thú vị ở dòng dưới: trên 2 mẫu **Torii** của tập Test, mô hình Đa lớp nhờ cân bằng trọng số lớp hiếm đã bắt đúng cả **2/2**, trong khi mô hình Nhị phân ở ngưỡng cắt 0,5 lại chỉ bắt **0/2** — đây cũng là chi tiết dẫn trực tiếp tới phép kiểm tra điểm mù ở 2 slide tiếp theo.

### Slide 9 — AI Dựa Vào Cột Nào (SHAP) & Kiểm Chứng Không Học Vẹt Cổng (Ablation) (`~45s`)
- **Mục tiêu:** Giải thích câu hỏi phản biện: *"AI có đang học vẹt số cổng 23/8080 không?"*
- **Lời thoại:**
  > **[Chỉ biểu đồ trái -> phải]** Để trả lời câu hỏi *"liệu mô hình có chỉ biết nhìn số hiệu cổng 23 để bắt Botnet hay không"*, nhóm làm 2 phép thử:
  > - **Bên trái (SHAP trên 10.000 mẫu Test):** đo mức đóng góp của từng cột, cho thấy **Cổng đích (`1,81`)** và **Giao thức (`1,73`)** tác động mạnh nhất, theo sau là **Tổng byte IP gửi (`0,50`)** và **Chuỗi cờ (`0,48`)**.
  > - **Bên phải (Ablation — bỏ từng nhóm cột và train lại từ đầu):** nhóm thử **xóa sạch cả 2 cột Cổng nguồn lẫn Cổng đích** rồi huấn luyện lại toàn bộ 4,557 triệu dòng. Kết quả là F1-Score chỉ giảm rất nhẹ **0,44%** xuống **`99,56%`**, chứng minh rằng ngay cả khi kẻ tấn công đổi sang cổng khác, AI vẫn nhận diện vững vàng dựa trên cấu trúc byte, gói và lịch sử cờ!

### Slide 10 — Thử Nghiệm Mã Độc Chưa Từng Học (Zero-Day / LOSO) (`~50s`)
- **Mục tiêu:** Báo cáo trung thực giới hạn của ML thuần khi gặp Zero-Day và chứng minh lý do ra đời của `Hybrid-L2`.
- **Lời thoại:**
  > **[Chỉ vào ma trận bên trái]** Đây là phép kiểm thử khắt khe nhất: nhóm **giấu hoàn toàn từng họ mã độc** khỏi tập Train rồi đưa ra kiểm tra cùng với **50.000 gói sạch tách riêng** để giả lập mã độc Zero-Day.
  > - Với họ **Muhstik** có hành vi gần giống tập đã học, mô hình vẫn đạt **`F1 = 91,19%`**.
  > - Nhưng khi gặp mã độc khác hẳn hoặc gửi rất ít gói như **Torii**, **Mirai-Var** và **Hakai**: nhìn vào dòng Torii, dù `Accuracy` trông tới `99,85%` (vì bị 50.000 gói sạch lấn át) và `ROC-AUC = 0,9783` (tức AI đã xếp hạng nghi ngờ cao hơn gói sạch), nhưng tại **ngưỡng cắt cứng `0,5`**, `Recall` vẫn rơi về **`0/30`**; còn `Hakai` thì F1 rơi về `0%`.
  >
  > **[Chỉ thẻ xanh dương góc dưới phải]** Từ thực nghiệm trung thực này, nhóm rút ra kết luận kỹ thuật cốt lõi: **không được phó mặc hoàn toàn cho một ngưỡng `0,5` của AI đơn lẻ**, mà bắt buộc phải ghép thêm tầng luật **`Hybrid-L2`** để bọc lót điểm mù này.

---

## Phần E — Hệ Thống Live Demo 3 Bên, Đối Chứng & Kết Luận (Slide 11 -> Slide 14)

### Slide 11 — Môi Trường Diễn Tập Thực Chiến & 6 Lớp Bảo Vệ (`~40s`)
- **Mục tiêu:** Giới thiệu cấu trúc 3 bên chạy thực tế (Red/Blue/Victim + Zeek) và các lớp gia cố an toàn phần mềm đã kiểm thử tự động.
- **Lời thoại:**
  > **[Chỉ vào 2 ảnh bên trái]** Nhóm hiện thực hóa kiến trúc trên thành môi trường diễn tập gồm 3 tiến trình độc lập: bảng điều khiển **Red Team** giả lập 5 kịch bản bắn traffic TCP/HTTP thật (`4` luồng sạch và `28` luồng tấn công từ quét cổng, brute-force Telnet `:2323`, kết nối C&C tới DDoS); **Thiết bị SmartCam IoT** ở cổng `:8088` và **Trạm gác AI SOC** ở cổng `:5000`, kèm cầu nối đọc trực tiếp log mạng **Zeek thật**.
  >
  > **[Chỉ Thẻ 02 bên phải]** Toàn bộ hệ thống demo đã được kiểm thử tự động (**36/36 PyTest** gồm 29 bài kiểm thử toàn diện và 7 bài kiểm thử tách độc lập Blue/Red) với 6 lớp bảo vệ: kiểm tra `IP-Blacklist` trước khi xét gói để chống lách tường lửa, lọc mã độc XSS, xác thực API quản trị bằng token bí mật, chặn chuyển hướng nội bộ SSRF, giới hạn RAM 10.000 IP, và bảo đảm thiết bị luôn đóng an toàn khi mất kết nối bộ AI.

### Slide 12 — Giao Diện SOC Dashboard & Độ Trễ Thực Tế (`~30s`)
- **Mục tiêu:** Chứng minh hệ thống hoạt động mượt mà với độ trễ đạt chuẩn thời gian thực trên ảnh chạy thật.
- **Lời thoại:**
  > **[Chỉ vào ảnh Dashboard & 3 ô số bên phải]** Đây là ảnh chụp màn hình **SOC Dashboard** sau khi chạy xong chiến dịch dưới chế độ `Hybrid-L2`: toàn bộ **28/28 luồng tấn công** đều bị phát hiện, phân loại đúng họ mã độc và khóa IP nguồn ngay lập tức, còn 4 luồng thiết bị sạch (`NTP, MQTT, SmartHome`) đi qua với **0 báo động giả**.
  >
  > Khi đo thực tế 100 request qua HTTP cục bộ, độ trễ xử lý AI bên trong Trạm gác đạt **`0,36 ms`**, còn tổng thời gian khứ hồi HTTP toàn trình trung bình là **`7,04 ms`**.

### Slide 13 — Đối Chứng Đóng Góp Từng Lớp: ML-Only vs Hybrid-L2 (`~40s`)
- **Mục tiêu:** Tổng kết định lượng con số `21/28 -> 27/28 -> 28/28` để chứng minh rõ giá trị của kiến trúc lai.
- **Lời thoại:**
  > **[Chỉ bảng và biểu đồ bên trái]** Để đo công bằng, nhóm xóa sạch danh sách chặn trước mỗi vòng và chạy lặp lại 3 vòng để lấy kết quả:
  > - Nếu chỉ dùng **mô hình ML trực tiếp (`L1`)** không khóa IP, hệ thống bắt được **`21/28` luồng (`75%`)** — bắt trọn BruteForce (`6/6`), Hajime (`10/10`), một nửa Mirai (`4/8`) và `1/4` Torii.
  > - Khi bật thêm **`IP-Blacklist`**, IP đã lộ bị khóa cứng giúp chặn tiếp **6 luồng sau** (`4` Mirai + `2` Torii), nâng lên **`27/28` (`96,4%`)** nhưng vẫn để lọt gói Torii C&C đầu tiên.
  > - Cuối cùng khi bật **`Hybrid-L2`**, luật tầng 2 bắt gọn ngay **gói Torii C&C đầu tiên** qua cổng nhạy cảm, đạt **`28/28` (`100%`)** mà vẫn giữ **0/4 báo động giả**.

### Slide 14 — Kết Luận & Hướng Phát Triển (`~30s`)
- **Mục tiêu:** Chốt lại 3 thành quả chính, thừa nhận thẳng thắn 3 hướng cải tiến và mời thầy cô xem Demo / đặt câu hỏi.
- **Lời thoại:**
  > Tổng kết lại, nhóm đã hoàn thành trọn vẹn 3 nội dung: xây dựng pipeline dữ liệu IoT-23 sạch với `OrdinalEncoder` không rò rỉ; lựa chọn LightGBM đạt Accuracy `99,99%`, F1 `99,9955%`, ROC-AUC `0,999992` và trễ `0,0906 ms`; và triển khai thành công phòng thủ lai `Hybrid-L2` đạt `28/28` trên Live Demo.
  >
  > Trong hướng phát triển tiếp theo, nhóm đề xuất: tinh chỉnh ngưỡng động thay cho ngưỡng cứng `0,5`, đưa thêm đặc trưng đếm cổng theo cửa sổ thời gian vào thẳng mô hình ML, và kết hợp học bất thường không giám sát (như Isolation Forest) để bắt tốt hơn các biến thể hoàn toàn mới như `Hakai`.
  >
  > Em xin cảm ơn thầy cô và các bạn đã lắng nghe. Sau đây nhóm xin phép chuyển sang phần Demo trực tiếp và trả lời các câu hỏi phản biện ạ.

---

## Phần F — Mẹo Đọc Thuật Ngữ & Ký Hiệu Khi Thuyết Trình

| Ký hiệu / Thuật ngữ trên slide | Cách đọc tự nhiên bằng tiếng Việt |
|---|---|
| `C&C` | "Xi en xi — máy chủ điều khiển botnet" |
| `S0`, `SF`, `RSTR` | "Trạng thái S-không (gửi đi chưa có phản hồi)", "S-F (kết nối hoàn chỉnh)", "R-S-T-R (bị ngắt reset)" |
| `OrdinalEncoder` | "Bộ mã hóa nhãn chữ sang số" |
| `ROC-AUC = 0,999992` | "Chỉ số ROC-AUC đạt 0 phẩy 999992" |
| `PR-AUC = 0,999999` | "Chỉ số PR-AUC đạt 0 phẩy 999999" |
| `SHAP` | "Sáp — phương pháp đo mức đóng góp từng cột" |
| `Ablation` | "Áp-lây-sần — thử cắt bỏ cột rồi train lại" |
| `LOSO / OOD` | "Lô-sô — giấu một họ mã độc khi học để thử ngoài miền" |
| `Fail-Closed` | "Đóng an toàn mặc định" |
| `Hybrid-L2` | "Tầng luật bổ trợ lai L2" |

---

## Phần G — Bộ 7 Câu Hỏi Phản Biện Dự Kiến (Q&A)

1. **Tại sao nhóm gộp 11 file rồi chia lại 80/20 thay vì dùng sẵn từng file tách biệt?**  
   -> Vì trong IoT-23 nhiều file malware gần như chỉ chứa tấn công, thiếu hẳn gói sạch Benign; chia theo từng file sẽ khiến tập Train lệch cực đoan. Gộp chung 11 kịch bản giúp cả Train lẫn Test có đủ 9 họ mã độc và 2 tập Honeypot sạch, đồng thời bảo đảm fit `StandardScaler` và `OrdinalEncoder` chỉ trên tập Train.
2. **Tại sao không scale luôn cả 12 cột mà chỉ scale 9 cột cho Logistic Regression?**  
   -> Vì 3 cột sau là mã danh mục rời rạc (`0, 1, 2...` và `-1` cho nhãn lạ), không có ý nghĩa độ lớn liên tục; còn 4 mô hình cây (LightGBM, XGBoost...) chia nhánh theo ngưỡng giá trị nên giữ 9 cột số gốc vừa dễ hiểu vừa bỏ qua bước scale khi chạy live để giữ tốc độ `0,0906 ms`.
3. **Ở Heatmap Slide 4 thấy 90,87% gói sạch cũng có trạng thái `S0`, làm sao AI không chặn nhầm?**  
   -> Vì `S0` sạch chủ yếu nằm ở giao thức **UDP** trên cổng `53` (DNS) hoặc `123` (NTP), trong khi `S0` của Mirai/Hajime nằm ở giao thức **TCP** trên cổng `23`, `2323`, `8080`, kèm khác biệt ở kích thước IP và lịch sử cờ `history`. AI kết hợp đồng thời cả 12 cột thay vì nhìn riêng mỗi `S0`.
4. **Trong Demo, khi chạy trên 1 máy hoặc qua script Red Team thì có phải "tạo log giả" không?**  
   -> Không ạ. Cảm biến `iot_network_sensor.py` mở cổng TCP/UDP thật (`:8088`, `:2323`, `:8080`, `:4444`...) và tự đo đặc trưng từ kết nối socket thật; ngoài script Python Red Team, ta có thể dùng thẳng `nmap` hay `curl` bắn vào cảm biến, Blue Team vẫn phát hiện và cắt kết nối bằng `TCP RST` / `HTTP 403` bình thường.
5. **Nếu IP đã bị khóa (`IP-Blacklist`), sao trên bảng SOC vẫn thấy log hiện thêm các dòng sau đó?**  
   -> Do việc chặn thực thi ở tầng ứng dụng cảm biến (chưa đẩy rule xuống Windows Firewall) nên attacker vẫn mở được TCP tới cổng cảm biến; nhưng ngay lúc vừa nhận kết nối từ IP đã khóa, cảm biến bắn `TCP RST` cắt đứt tức thì (`0 B / 0 B`, không gửi banner hay nhận lệnh) và chỉ báo lên Guardian để cộng dồn bộ đếm số lần vi phạm.
6. **Tại sao phải thêm lớp `Hybrid-L2` khi mô hình LightGBM đã đạt tới 99,99%?**  
   -> Con số `99,99%` là khi đã biết mặt các họ mã độc trong Train. Khi nhóm tự thử khắt khe bằng bài test giấu họ **Torii** khỏi Train (`LOSO`), mô hình chấm điểm xếp hạng rất tốt (`ROC-AUC 0,9783`) nhưng do Torii gửi rất ít gói nên xác suất chưa qua ngưỡng cứng `0,5` (`Recall 0/30`). Do đó lớp `Hybrid-L2` ra đời để bù đúng phần điểm mù Zero-Day đó (`21/28 -> 28/28`).
7. **Ngoài Slide Demo, tại sao lại có 2 cổng Red Team (`9090` và `9091`) trong repo?**  
   -> Bản gốc canonical để đo số liệu báo cáo (`21/28`, `27/28`, `28/28`) chạy ở cổng `9090`; khi tách riêng module `red_team/` độc lập hoàn toàn theo chuẩn Black-Box để triển khai 2 máy riêng biệt, nhóm tách cổng console đó sang `9091` (kèm bảo vệ `RED_CONSOLE_TOKEN`) để 2 công cụ không đụng cổng nhau, và bộ test tự động kiểm chứng toàn dự án đạt `36/36 PyTest`.
