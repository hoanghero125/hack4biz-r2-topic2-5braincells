# Kịch bản video demo REVIA (3 đến 5 phút)

Đề bài (mục 7 và mục 8, dòng 11) yêu cầu video quay **sản phẩm thật chạy từ đúng commit nộp, có nêu mã commit**, đi qua bốn tình huống, và có màn của doanh nghiệp cùng khuyến nghị kênh của MCH-018 và MCH-011, kèm phương án VPBank.

Tiêu chí chấm có một dòng riêng cho AI: *"Meaningful AI: value beyond data retrieval, static reports or rephrasing a mismatch report, with reliable, transparent outputs and handling of wrong or harmful ones."* Vì vậy kịch bản này chỉ rõ AI làm gì, ở màn nào và được kiểm soát ra sao.

Mọi con số dưới đây lấy từ bộ dữ liệu của BTC và từ kho `var/mra.sqlite3`, nơi đã lưu sẵn kết quả AI của cả 367 đơn ngoại lệ. Nếu màn hình hiện số khác, tin màn hình và báo lại để sửa kịch bản.

## AI nằm ở đâu, làm gì

| Phần | Ai làm | Thấy ở đâu |
|---|---|---|
| Tính số tiền phải thu, ngày thu, chênh lệch, phân loại từng đơn | Bộ quy tắc (code Python, không dùng AI) | Tóm tắt hồ sơ, Đơn hàng, Tổng quan |
| **Điều tra từng đơn ngoại lệ**: đọc hồ sơ bằng 6 công cụ chỉ đọc, nêu các giả thuyết, đối chiếu bằng chứng ủng hộ và phản bác, chọn nguyên nhân, nói khi nào cần người xác định, viết giải thích tiếng Việt và tiếng Anh | **AI**: Claude Haiku 5.5 trước, Claude Opus 5.5 khi câu trả lời đầu chưa đạt | Hồ sơ đơn → tab **Phân tích AI** |
| Kiểm tra câu trả lời của AI trước khi hiển thị: 11 quy tắc (tham chiếu có thật, không tự viết chữ số, hành động đúng chính sách…) | Bộ kiểm tra (code) | Phân tích AI → mục **Kiểm tra của bộ quy tắc** |
| Đề xuất thao tác và phê duyệt | Bộ quy tắc lập đề xuất; **người có tên** duyệt | Khung **Đề xuất** bên phải hồ sơ, màn Đề xuất và phê duyệt |
| Khuyến nghị kênh và phương án VPBank | Bộ quy tắc (nhãn **Chỉ bộ quy tắc**) | Phân tích kênh → Khuyến nghị |

Ba điểm nên nói trong video:

1. **AI không tự viết con số.** Mọi số tiền, ngày và mã trong lời giải thích là tham chiếu tới dữ liệu công cụ trả về. Bộ kiểm tra từ chối câu trả lời có chữ số tự viết hoặc tham chiếu không tồn tại.
2. **AI chỉ đề xuất.** Không có nút nào để AI hoàn tiền, khiếu nại hay sửa sổ. Thao tác làm thay đổi sổ sách cần hai người duyệt có tên.
3. **Khi AI sai hoặc chưa chắc, hệ thống biết và xử lý.**
   - Lần chạy đầu của mô hình nhỏ khớp với bộ quy tắc ở 335/360 đơn (93,06%).
   - Đơn chưa khớp, bị từ chối hoặc sai định dạng được chạy lại bằng mô hình lớn (140 đơn).
   - 34 đơn vẫn chưa đạt thì màn hình hiện văn bản của bộ quy tắc thay cho lời AI.
   - Chi phí cả 367 đơn: khoảng 10,75 USD.

## Chuẩn bị trước khi quay

1. Lấy đúng commit nộp: `git checkout r2-submission` (tag gắn khi chốt bản nộp).
2. Chép kho để việc bấm duyệt khi quay không ghi vào bản gốc: `cp var/mra.sqlite3 /tmp/demo.sqlite3`.
3. Mở hai terminal:
   - `MRA_DATA_DIR=<thư mục dữ liệu BTC> MRA_DB_PATH=/tmp/demo.sqlite3 npm run dev:api`
   - `npm run dev:web`, rồi mở `http://localhost:5173`.
4. Trình duyệt 1440×900 trở lên, chế độ sáng, cỡ chữ mặc định, tắt thông báo. Không quay thanh dấu trang hay các tab khác.
5. Dữ liệu cá nhân của người mua không được nạp vào sản phẩm, nên không cần che gì trên màn hình.

## Kịch bản

Lời thoại là gợi ý, đọc tự nhiên. Thời lượng cộng lại khoảng 4 phút 45 giây.

### 0:00–0:20 · Mở đầu và mã commit

- **Màn hình:** terminal chạy `git log -1 --format='%H %d'`, rồi `MRA_DATA_DIR=<thư mục dữ liệu BTC> npm run check`, dừng ở dòng `PRACTICE SET GATE: net 50 of 50, date 50 of 50`.
- **Lời:** "Đây là REVIA chạy từ commit `<đọc 7 ký tự đầu>`, trên bộ dữ liệu của BTC. Bộ quy tắc tính đúng cả 50 đơn mẫu về số tiền và ngày thu."

### 0:20–0:40 · Màn của doanh nghiệp MCH-018

- **Màn hình:** trang Đăng nhập → gõ `MCH-018` → Chủ doanh nghiệp. Trang Tổng quan đối soát.
- **Lời:** "Chủ cửa hàng Organic Góc Bếp mở REVIA và thấy ngay số tiền còn thiếu, các khoản thu thừa phải trả khách, đơn theo tình trạng và lịch thu tiền dự kiến."

### 0:40–1:40 · Tình huống 1: tiền có rủi ro, ORD-00047

- **Màn hình:**
  1. Việc cần làm → bấm `ORD-00047`.
  2. Tab **Tóm tắt**: nhãn Thiếu hụt, mốc thời gian.
  3. Tab **Bằng chứng**: các bản ghi đã dùng.
  4. Tab **Phân tích AI**: kết luận, "Độ tin cậy: Cao", "Cùng kết luận với bộ quy tắc", dòng "Mô hình claude-haiku-5-5".
  5. Cuộn tới **Giả thuyết**: bằng chứng ủng hộ. Bấm "Xem 2 giả thuyết bị bác bỏ".
  6. Cuộn tới **Kiểm tra của bộ quy tắc**: "Đạt 10/10 kiểm tra áp dụng".
- **Lời:**
  - "Đơn giao ngày 03/09, hãng JNT đã thu hộ 436.000 đồng nhưng chưa chuyển về. Theo hợp đồng, ngày thu dự kiến là 14/09, nên đến ngày dữ liệu chốt khoản này đã quá hạn."
  - "Đây là phần AI làm. AI không tóm tắt lại báo cáo: nó tự mở hồ sơ, đặt các giả thuyết, đối chiếu bằng chứng ủng hộ và phản bác, rồi bác bỏ hai giả thuyết không khớp."
  - "Mọi con số trong lời giải thích đều trỏ tới bản ghi thật, và câu trả lời phải qua bộ kiểm tra trước khi hiện ra."
- **Kết cảnh:** khung Đề xuất bên phải: "Khiếu nại hãng vận chuyển, 418.460 ₫, cần một người phê duyệt" → bấm **Duyệt** → xác nhận. Mở tab **Đề xuất**: khối **Tiến trình hồ sơ** đứng ở bước "Đã duyệt" → bấm biểu tượng **Xác nhận đã gửi** → xác nhận. Thanh bước chuyển sang "Đã gửi", dòng dưới ghi cách hồ sơ được đóng.
- **Lời:** "418.460 đồng là số còn lại sau khi trừ phí hãng. Hệ thống đề xuất, người có tên duyệt; REVIA không tự gửi gì ra ngoài: người dùng tự gửi rồi xác nhận đã gửi. Hồ sơ đòi tiền chỉ tự đóng khi sao kê có khoản ghi có đúng số tiền, từ đúng hãng, sau ngày gửi. Dữ liệu thử không có sao kê sau ngày chốt, nên hồ sơ dừng ở bước Đã gửi."

### 1:40–2:05 · Tình huống 3: không mất tiền, không truy thu, ORD-02186

- **Màn hình:** thanh bên → **Các khoản phải thu** → dòng `ORD-02186` (nhãn **Chưa đến hạn**): WEB · GHTK, 120.990 ₫, hạn thanh toán 03/12/2026, ngày rà soát lại 04/12/2026.
- **Lời:** "Đơn này cũng chưa có tiền về, nhưng vẫn trong hạn thanh toán của hợp đồng. REVIA không coi đây là khoản mất và không đề xuất truy thu; nó hẹn rà soát lại ngày 04/12. Đơn không phải ngoại lệ nên cũng không chạy AI: không tốn chi phí, không tạo việc thừa."

### 2:05–2:35 · Khuyến nghị kênh MCH-018 và phương án VPBank

- **Màn hình:**
  1. Phân tích kênh → tab **Khuyến nghị**. Chỉ vào nhãn "Chỉ bộ quy tắc".
  2. Thẻ WEB: "Đổi nhà cung cấp", "Đổi GHN, GHTK, JNT sang VIETQR". Mở "So sánh tham khảo với VPBank".
  3. Cuộn tới thẻ **Cả doanh nghiệp**: "Bổ sung phương thức thu", tách tài khoản kinh doanh.
  4. Thẻ POS: "Giữ nguyên" vì chưa đủ dữ liệu.
- **Lời:** "Thu hộ COD chiếm gần 29% doanh thu kênh web, và tiền nằm ở hãng vận chuyển chỉ được bảo vệ bằng hợp đồng. REVIA khuyên chuyển sang trả trước qua VietQR và so sánh với dịch vụ tương ứng của VPBank. Kênh nào chưa đủ dữ liệu thì giữ nguyên, không đoán."

### 2:35–3:25 · Tình huống 2: tiền của khách, ORD-00373 (MCH-011)

- **Màn hình:**
  1. Mở tài khoản ở góc dưới thanh bên → **Đăng xuất** → Đăng xuất. Đăng nhập `MCH-011` → Chủ doanh nghiệp.
  2. Việc cần làm → `ORD-00373`, tab **Tóm tắt**: nhãn Thu thừa; phải thu theo hợp đồng 922.807 ₫, đã thu 1.845.614 ₫, thu thừa phải trả khách 922.807 ₫.
  3. Mở nhanh tab **Phân tích AI**.
  4. Khung Đề xuất: "Hoàn tiền khách hàng, 931.000 ₫", dòng "Thao tác này làm thay đổi sổ sách, nên cần hai người phê duyệt có tên." Bấm **Duyệt**: trạng thái còn chờ người thứ hai.
  5. Đăng xuất → đăng nhập Kế toán của MCH-011 → Đề xuất và phê duyệt → duyệt `ORD-00373`.
  6. Mở lại hồ sơ → **Xuất hồ sơ**.
  7. Tab **Đề xuất** → **Xác nhận đã gửi**. Khối **Bốn phần việc hoàn trả** hiện ra; bấm **Đánh dấu đã xong** ở "Hoàn tiền cho khách hàng, đúng một lần". Biểu tượng **Đóng hồ sơ** vẫn mờ, chú thích "còn phần việc hoàn trả chưa xong".
- **Lời:** "Khách bị VNPAY thu hai lần cùng một khoản 931.000 đồng. Phần thu thừa là tiền của khách, không phải doanh thu, và không bao giờ được bù trừ với khoản còn thiếu. Hoàn tiền làm thay đổi sổ sách nên cần hai người khác nhau duyệt; chỉ khi đủ hai người, hồ sơ mới được xuất để gửi đi. Hồ sơ hoàn trả chỉ đóng khi đủ bốn việc: hoàn tiền cho khách đúng một lần, thu hồi phí, điều chỉnh sổ và trả lời bồi hoàn, mỗi việc ghi rõ ai làm, lúc nào."

### 3:25–3:40 · Khuyến nghị kênh MCH-011

- **Màn hình:** Phân tích kênh → Khuyến nghị: WEB "Đổi nhà cung cấp" kèm so sánh VPBank; SHOPEE và TIKTOK "Giữ nguyên".
- **Lời:** "Với Denim Dust Studio, REVIA khuyên đổi nhà cung cấp cho kênh web và giữ hai sàn."

### 3:40–4:25 · Tình huống 4 do đội chọn: khi AI sai, và khi bằng chứng mâu thuẫn

- **Màn hình (a):**
  1. Đăng nhập `MCH-030` → Việc cần làm → `ORD-02095` → tab Phân tích AI.
  2. Chỉ vào "Mô hình claude-opus-5-5" và kết luận: MoMo thu phí 25.170 ₫ đúng hợp đồng mới CTR-0343, sổ vẫn ghi 18.458 ₫ theo CTR-0342 đã hết hiệu lực, chênh 6.712 ₫.
- **Lời (a):** "Ở đơn này, câu trả lời đầu của mô hình nhỏ bị bộ kiểm tra từ chối, nên hệ thống tự chạy lại bằng mô hình lớn. Kết luận: tiền về đúng, sổ sai. REVIA đề xuất điều chỉnh sổ, không khiếu nại nhà cung cấp."
- **Màn hình (b):**
  1. Đăng nhập `MCH-031` → `ORD-01482`. Nhãn "Chờ quyết định".
  2. Tab Phân tích AI: "Độ tin cậy: Trung bình", hai giả thuyết đều "Chưa xác định".
  3. Khung **Cần quyết định**: ba lựa chọn, ghi chú bắt buộc.
- **Lời (b):** "Một khoản thanh toán 1.918.000 đồng: cổng thanh toán gắn vào đơn 01483, hệ thống bán hàng gắn vào đơn 01482. AI không đoán: nó hạ độ tin cậy, trình bày cả hai giả thuyết và chỉ rõ người cần quyết định điều gì. Trước khi có quyết định, không ai được liên hệ khách và không có đề xuất nào được lập."

### 4:25–4:45 · Kết

- **Màn hình:** Tổng quan, hoặc slide số liệu AI.
- **Lời:** "REVIA chạy trên cả 2.400 đơn. AI điều tra 367 đơn ngoại lệ với chi phí khoảng 11 USD; lần chạy đầu khớp bộ quy tắc ở 93% số đơn có câu trả lời, phần còn lại được kiểm tra, chạy lại hoặc thay bằng văn bản của bộ quy tắc. AI giải thích và đề xuất; số liệu do bộ quy tắc tính; tiền và sổ sách chỉ thay đổi khi người có tên duyệt."

## Kiểm tra sau khi quay

- Mã commit đọc trong video trùng với mã ghi trên form nộp.
- Đủ bốn tình huống, có màn Tổng quan và Khuyến nghị kênh của MCH-018 và MCH-011, có phương án VPBank.
- Không lộ tab trình duyệt, thông báo hay đường dẫn máy cá nhân.
- Dài từ 3 đến 5 phút.
