# KỊCH BẢN THUYẾT TRÌNH NGẮN GỌN (10 SLIDE CHÍNH + 4 PHỤ LỤC)

- **Slide đi kèm:** [Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx](file:///c:/Study/HocKy6/IoT_NIDS_Pipeline/Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx) & `.pdf` (`10` slide chính + `4` phụ lục = `14` trang)
- **Thời lượng:** **~6–7 phút** trình bày slide -> **chuyển thẳng sang Demo trực tiếp trên 2 máy**
- **Cách chia lượt nói gợi ý (đúng phân công):**
  - **Nguyễn Công Minh:** Slide `1` (chào), Slide `3` (bài toán), Slide `4` (heatmap & dữ liệu), thao tác Máy 2 (Red Team) khi Demo.
  - **Ngô Văn Công:** Slide `2` (mục lục), Slide `5` (kiến trúc 2 tầng), Slide `6–7` (chọn LightGBM & 7 hành vi), Slide `8–9` (mạng mới, `win60`, gói tin thật), Slide `10` (kết luận & dẫn vào Demo 2 máy), thao tác Máy 1 (Blue Team) khi Demo.

---

## LỜI THOẠI TỪNG SLIDE (`Slide 1 -> Slide 10`, ĐỌC TỰ NHIÊN LÀ ĐỦ)

### Slide 1 — Trang Bìa (`~20s` — Minh / Công)
> Kính chào TS. Nguyễn Năng Hùng Vân và các bạn. Hôm nay Nhóm 4 gồm Nguyễn Công Minh và Ngô Văn Công xin trình bày đề tài **Phát hiện và Phân loại Hành vi Botnet IoT bằng Machine Learning** trên đủ `23` kịch bản dữ liệu chuẩn **IoT-23**. Bài trình bày gọn trong `10` slide khoảng `6–7` phút, sau đó nhóm chuyển thẳng sang **demo trực tiếp trên 2 máy**.

### Slide 2 — Mục Lục (`~15s` — Công)
> Nội dung gồm `5` phần ngắn: bài toán & mục tiêu, dữ liệu & kiến trúc phòng thủ `2` tầng, chọn mô hình LightGBM & `7` hành vi, kiểm chứng thực tế trên mạng mới & gói tin thật, cuối cùng là kết luận và demo trực tiếp. Phần phụ lục ở cuối chỉ mở khi Thầy cô hỏi sâu.

### Slide 3 — Vì Sao Cần AI Để Phát Hiện Botnet IoT? (`~35s` — Minh)
> Camera và router gia đình hay giữ mật khẩu Telnet mặc định nên dễ nhiễm botnet. **Mirai, Okiru** quét cổng/DDoS; **Hajime** dùng P2P (không có DDoS); còn **Torii** giấu kênh điều khiển qua TCP `443` rất giống gói sạch.
>
> Tường lửa chữ ký cũ (Snort, Suricata) đổi cổng là dễ lọt. Nên mục tiêu của nhóm là AI chỉ học **`12` đặc trưng hành vi** (bỏ địa chỉ IP lab), chạy **dưới `0,5 ms/luồng`**, phân loại `7` hành vi rồi demo thẳng trên `2` máy.

### Slide 4 — Dữ Liệu 23 Kịch Bản & Cách Chống Học Vẹt (`~40s` — Minh)
> Nhìn hình bên trái: tới **`84,21%` gói sạch** cũng mang trạng thái **`S0`** (như DNS `53` và NTP `123`), nên không thể viết luật cứng "cứ `S0` là chặn".
>
> Nhóm lấy mẫu đủ `23` kịch bản (`3,45` triệu dòng thô -> lọc `274` nghìn dòng nhiễu cổng `23` -> còn **`3,18` triệu dòng sạch**, chia `80/20`). Sau đó bỏ hết IP/ID để khỏi học vẹt tên máy, và từ điển đổi chữ sang số **chỉ học trên tập Train** để không lộ đề thi.

### Slide 5 — Kiến Trúc Phòng Thủ Lai 2 Tầng (`~35s` — Công)
> Luồng mạng đi qua `3` bước:
> - **L1 (AI):** LightGBM phân loại Sạch/Độc dưới `0,5 ms`, đồng thời gọi tên `7` hành vi.
> - **L2 (Khóa IP & Luật):** luôn kiểm tra danh sách IP bị khóa trước; cộng thêm luật cổng đáng ngờ tự đặt (`4444/6667/8443`) và quét `>= 5` cổng trong `60` giây.
> - **Thiết bị IoT an toàn:** vi phạm thì trả `403` / cắt `TCP RST` (hoặc `iptables DROP` trong lab Docker); nếu trạm AI tắt thì tự khóa trả `503`.

### Slide 6 — So Sánh 5 Thuật Toán Trên 635.736 Luồng Test (`~35s` — Công)
> Nhóm thử `5` thuật toán trên cùng tập dữ liệu. **LightGBM (`250` cây)** được chọn vì báo giả thấp nhất **`0,14%`**, ít lỗi nhất (**`56` lỗi**: `41` báo giả, `15` bỏ sót), và suy luận `1` luồng qua lõi C++ chỉ **`0,18 ms`** (dưới mốc `0,5 ms`).
>
> Nhóm cũng nói thẳng `2` điều: chia ngẫu nhiên có **`83,89%` dòng Test trùng `12` cột với Train**; và nếu không lọc nhiễu thì báo giả trên tập thô là **`64,97%`**. Riêng `3` Honeypot sạch đạt **`99,23%`**.

### Slide 7 — Phân Loại 7 Hành Vi & Điểm Yếu Đổi Cổng (`~30s` — Công)
> Mô hình `7` lớp đạt đúng **`99,98%`**, Macro F1 **`98,59%`** (`Okiru` và `DDoS` đạt `100%`). Riêng **Torii** chỉ có `6` mẫu Test: đa lớp bắt **`6/6`**, còn nhị phân chỉ bắt **`4/6`**.
>
> Điểm yếu cần biết là mô hình dựa mạnh vào số cổng: kẻ tấn công đổi cổng đích sang `443` hoặc `8443` thì tỷ lệ lọt tăng **`10%–12,3%`**.

### Slide 8 — Chạy Trên File Mạng Mới & Thêm Trí Nhớ 60 Giây (`~40s` — Công)
> Khi tách rời hoàn toàn **`13` file học / `4` file thử / `6` file thi**, độ trùng `12` cột tụt từ **`83,89% -> 0,63%`**. Báo giả tăng lên **`6,32%`**, Macro F1 `7` lớp còn **`62,31%`** vì `2` lớp cực hiếm (`Attack`, `Torii`) về `0%`.
>
> Sau đó nhóm thêm **trí nhớ `60` giây (`win60`)**: đếm số luồng, số cổng, số IP đích trong `60` giây qua của từng IP nguồn. Kết quả báo giả giảm một nửa còn **`3,21%`**, và khả năng chống đổi cổng `8443` tăng lên **`99,4%`**.

### Slide 9 — Kiểm Chứng Gói Tin Thật & Giới Hạn Cần Biết (`~40s` — Công)
> Nhóm dựng mạng Docker bắt **`2.771` luồng Zeek thật** rồi nói thẳng kết quả: mô hình hiện tại **chưa đủ chạy sản xuất**. Nó bắt tốt dò mật khẩu Telnet (`100%`) và C&C (`61%`), nhưng sót `hping3`/`nmap` nên tỷ lệ bắt trúng chung chỉ **`8,8%`** (dù vẫn cao hơn `53,8k` luật Suricata ET Open vốn chỉ đạt `0,95%`).
>
> Nó cũng báo giả cao ở `SSH` và cổng web `8088` (`FPR 10,7%`). Và nếu khóa IP sau `1` lần vi phạm thì dễ bị kẻ xấu giả IP camera gây tự khóa mình (`Self-DoS`), nên cần cơ chế **`3` lần + danh sách tin cậy MAC/ARP**.

### Slide 10 — Tổng Kết & Chuyển Sang Demo Trên 2 Máy (`~25s` — Công & Minh)
> Tóm lại, nhóm đã hoàn tất trên đủ `23` kịch bản IoT-23 (`3,18M` luồng sạch), mô hình `7` hành vi dưới `0,2 ms/luồng`, vượt qua **`55/55` bài kiểm thử tự động**, và chỉ rõ trung thực những điểm yếu cần cải tiến tiếp (học thêm gói SSH/HTTP sạch, bật `win60` và `3-strike + allowlist MAC/ARP`).
>
> Em xin cảm ơn Thầy và các bạn đã lắng nghe — ngay bây giờ nhóm xin chuyển sang **demo trực tiếp trên 2 máy**.

---

## HƯỚNG DẪN CHUYỂN SANG DEMO TRỰC TIẾP 2 MÁY (KHÔNG CHIẾU TRÊN SLIDE)

- **Máy 1 (Blue Team):** chạy Guardian SOC (`:5000` hoặc `:5050` nếu Docker khác chiếm `:5000`) + SmartCam IoT (`:8088`) + Telnet (`:2323`), mở đúng các cổng nạn nhân trên Firewall, giữ đóng cổng SOC.
- **Máy 2 (Red Team):** trỏ `Target IP` sang IP LAN/Radmin của Máy 1 (chỉ bật `$env:RED_ALLOW_RADMIN_VPN = "1"` khi dùng Radmin `26.x.x.x`), chứng minh:
  1. Truy cập sạch (`200 OK`) -> không bị khóa.
  2. Quét cổng / dò mật khẩu (`nmap -sT` / `hydra` / Black-Box `:9091`) -> Máy 1 tự khóa IP.
  3. Truy cập lại bị chặn (`403` / `TCP RST`), và thử cổng SOC để thấy bị cô lập.
  4. Quản trị viên Máy 1 bấm `Unblock` (nhập `<SOC_ADMIN_TOKEN>`) -> Máy 2 vào lại bình thường.

---

## 4 SLIDE PHỤ LỤC (CHỈ MỞ KHI HỘI ĐỒNG HỎI SÂU)

- **`PL 1/4` (Trang 11):** hỏi về **mã độc chưa từng học (`5-LOSO`)** và **có nên xóa `274k` dòng nhiễu cổng `23` không?** *(Không lọc bỏ sót `11.006` tấn công; lọc xong Honeypot vẫn `99,23%`.)*
- **`PL 2/4` (Trang 12):** hỏi **mô hình nhìn cột nào (`SHAP`)** và **bỏ `2` cột cổng thì sao?** *(Lỗi tăng `56 -> ~3.990`, FPR vọt `12,55%`.)*
- **`PL 3/4` (Trang 13):** hỏi về **né tránh (`8443 -> 8444` tụt `35,7%`)** và **giả mạo IP gây tự khóa (`Self-DoS` `4` mức)**.
- **`PL 4/4` (Trang 14):** hỏi **log gốc IoT-23**, **siêu tham số LightGBM**, và **`6` lớp bảo mật (`55/55` PyTest)**.
