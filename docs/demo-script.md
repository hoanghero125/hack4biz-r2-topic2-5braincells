# Kịch bản video giới thiệu REVIA

Video giới thiệu sản phẩm cho chủ cửa hàng bán đa kênh. Mỗi cảnh trả lời một câu: REVIA giúp được gì cho bạn. Mọi màn hình là sản phẩm thật, mọi con số là dữ liệu của BTC.

- **Giọng đọc:** tổng hợp, tiếng Việt (Microsoft `vi-VN-HoaiMyNeural`, tốc độ +5%), kèm phụ đề tiếng Anh.
- **SCREEN:** script Playwright tự bấm trên app thật.
- **MOTION:** đồ họa chuyển động ở mở đầu, kết thúc và các thẻ đi kèm.

File này là nơi duy nhất giữ lời đọc và phụ đề. Công cụ dựng đọc ba dòng **Nhịp**, **Lời đọc**, **Phụ đề** của từng cảnh, đo giọng rồi tự tính thời điểm.

## Nguyên tắc lời đọc

1. Nói với chủ cửa hàng, gọi là "bạn", bằng từ họ dùng hằng ngày.
2. Mỗi câu là một việc sản phẩm làm được và đang hiện trên màn hình.
3. Không nói chuyện nội bộ: phiên bản, điểm kiểm thử, tên mô hình, số thứ tự tình huống của đề bài.
4. Không nói quá: điều gì sản phẩm chỉ gợi ý thì nói là gợi ý, việc gì con người làm thì nói là con người làm.

## Đề bài yêu cầu gì, video đáp ứng ở đâu

| Yêu cầu (đề bài mục 6, 7 và mục 8, dòng 11) | Cảnh |
|---|---|
| Dài 3 đến 5 phút | Cả video |
| Sản phẩm thật chạy từ commit nộp, có nêu mã commit | Mọi cảnh SCREEN; mã ở thẻ cuối C17 |
| ORD-00047 (MCH-018): tiền có rủi ro | C04 đến C06 |
| ORD-00373 (MCH-011): tiền của khách, có phê duyệt | C09 đến C11 |
| ORD-02186 (MCH-018): không mất tiền, không truy thu | C07 |
| ORD-02095 (MCH-030): tình huống đội chọn | C12 |
| Màn của doanh nghiệp, khuyến nghị kênh MCH-018 và MCH-011, kèm phương án VPBank | C03, C07, C13, C14, C15 |
| Sự đồng ý của chủ doanh nghiệp và màn của ngân hàng | C16 |
| AI có ích, đáng tin, xử lý được câu trả lời sai | C05, C08, C12 |
| Che dữ liệu cá nhân của người mua | Sản phẩm không nạp tên, số điện thoại, địa chỉ của người mua; nói ở C16 |

## Giọng đọc

Lời đọc viết số bằng chữ và phiên âm tên riêng để giọng đọc không đọc sai. Phụ đề viết bình thường.

| Trên màn hình, phụ đề | Lời đọc viết là |
|---|---|
| REVIA | Rê-vi-a |
| AI | ây-ai |
| COD | thu hộ |
| VPBank | Vê-pê-banh |
| VietQR | mã Việt-kiu-a |
| MoMo | Mô-Mô |
| Shopee, TikTok Shop | hai sàn |
| Mã đơn, mã doanh nghiệp, mã commit | không đọc, chỉ hiện trên hình |

Phụ đề tiếng Anh ghi tiền theo dạng `VND 1,853,890`. Một người nghe lại cả bản đọc trước khi nộp.

## Quy ước dựng

- Tên nút, tab, vùng dưới đây là tên truy cập (accessible name) của app; dùng `getByRole(...)` với đúng tên đó.
- **Chờ chữ, không chờ giờ.** Trước mỗi lần dừng, chờ con số cần thấy hiện ra.
- **Nhịp** ghi số giây im lặng trước và sau lời đọc.
- **Dấu kết luận** (MOTION): **ĐÒI** (C06), **CHỜ** (C07), **HOÀN TIỀN** (C10), **SỬA SỔ** (C12), cùng một kiểu, cùng một góc.
- **Thẻ góc** (MOTION): tên việc sản phẩm làm được, kèm mã đơn và mã doanh nghiệp để đối chiếu.
- Màu xanh REVIA `#024A3F`, nền chữ `#F3F7EC`, phông Lexend cho tiêu đề và Inter cho chữ thường.

## Cảnh chi tiết

### C01 · MOTION · Đơn nào phải đòi?

**Nhịp:** trước 1,2; sau 1,2

**Hình:** nền trắng, logo REVIA nhỏ ở góc trên trái. Hai đơn thật của MCH-018 đặt cạnh nhau, tên dòng ở giữa. Dấu ✓ rơi vào hai cột cùng lúc, theo lời đọc. Câu hỏi hiện ở giữa khi giọng đọc hỏi.

| | ORD-00047 | ORD-02186 |
|---|---|---|
| Đặt đơn | 02/09/2026 | 21/11/2026 |
| Đã giao | 03/09/2026 ✓ | 22/11/2026 ✓ |
| Hãng vận chuyển đã thu tiền của khách | ✓ | ✓ |
| Tiền đã về tài khoản | Chưa | Chưa |
| Công nợ trong sổ | Còn mở | Còn mở |
| Số tiền | 418.460 ₫ | 120.990 ₫ |

**Lời đọc:** Hai đơn của cùng một cửa hàng. Đều đã giao, khách đều đã trả tiền, mà tiền vẫn chưa về tới bạn. Một đơn phải đòi ngay, một đơn chỉ cần chờ. Đơn nào phải đòi?

**Phụ đề:** Two orders from the same shop. Both delivered, both paid for by the buyer, and the money still has not reached you. One must be claimed now, the other only needs waiting. Which one do you claim?

### C02 · MOTION · REVIA làm gì cho bạn

**Nhịp:** trước 0,4; sau 1,4

**Hình:** mỗi chấm là một đơn của MCH-018. 59 đơn nằm lẫn lộn, rồi tách về 10 nguồn tiền, mỗi nguồn có số ngày nhận tiền và mức trừ riêng (bảng dưới). Tất cả chảy về logo REVIA, dòng "Trợ lý đảm bảo doanh thu". Ba ô lần lượt hiện: **Tính đúng** số tiền bạn phải nhận; **AI** tìm lý do còn thiếu; **Bạn duyệt** việc đã soạn sẵn. Dòng nhỏ ở chân hình: "Dữ liệu mô phỏng của cuộc thi, không phải biểu phí thật của các công ty."

| Nguồn | Số ngày trung vị để nhận tiền | Tỷ lệ khấu trừ tổng |
|---|---|---|
| MoMo | 1,5 ngày | trừ 1,23% |
| OnePay | 3 ngày | trừ 2,03% |
| VietQR | 1 ngày | miễn phí |
| Tiền mặt | thu tại quầy | |
| J&T Express | 9 ngày | trừ 7,85% |
| ZaloPay | 1,5 ngày | trừ 1,20% |
| VNPAY | 1,5 ngày | trừ 0,88% |
| GHN | 11 ngày | trừ 14,29% |
| Chuyển khoản | trong ngày | miễn phí |
| GHTK | chưa trả đơn nào | |

**Lời đọc:** Bán càng nhiều kênh, tiền về càng lắt nhắt, mỗi nơi một ngày, mỗi nơi một mức phí. Rê-vi-a tính sẵn từng đơn bạn phải nhận bao nhiêu. Đơn nào thiếu, ây-ai tìm lý do, việc cần làm được soạn sẵn. Bạn xem lại rồi duyệt.

**Phụ đề:** The more channels you sell on, the more scattered the money: each pays on its own day and takes its own fee. REVIA works out what you should receive for every order. When one falls short, AI finds the reason, and the next step is drafted for you. You read it over and approve.

### C03 · SCREEN · Mở ra là thấy

**Nhịp:** trước 1,2; sau 1,2

**Màn hình:** trang **Đăng nhập**: gõ `MCH-018`, bấm **Đăng nhập: Chủ doanh nghiệp, MCH-018**. Trang **Tổng quan đối soát**.

**Làm nổi bật:** thẻ **Thiếu hụt** (1.853.890 ₫), rồi vùng **Lịch thu tiền dự kiến**.

**Lời đọc:** Mở ra là thấy ngay cửa hàng này đang thu thiếu hơn một triệu tám. Đơn nào sắp được trả tiền, lịch ghi sẵn.

**Phụ đề:** Open it and you see at once that this shop has been underpaid by more than VND 1.8 million. Orders due to be paid soon are already on the calendar.

### C04 · SCREEN · Đòi khoản quá hạn, ORD-00047

**Nhịp:** trước 0,8; sau 1,4

**Màn hình:** **Việc cần làm**, liên kết **ORD-00047**. Tab **Tóm tắt**: bảng **Đối chiếu số tiền**, rồi bảng **Cách tính số phải thu** (411.000 + 25.000 − 17.540 = 418.460 ₫). Tab **Bằng chứng**: vận đơn và dòng "Chưa có khoản ghi có trên sao kê".

**Thẻ góc:** "Đòi khoản quá hạn · ORD-00047 · MCH-018".

**Làm nổi bật:** "Phải thu theo hợp đồng 418.460 ₫"; ba dòng cộng trừ theo lời đọc; "Đã thu 0 ₫"; dòng chưa có khoản ghi có, với ngày thu dự kiến 14/09/2026.

**Lời đọc:** Đơn này giao từ đầu tháng chín, khách đã trả tiền khi nhận hàng. Rê-vi-a lấy tiền hàng, cộng tiền ship, trừ phí, ra đúng số bạn phải nhận. Theo hợp đồng, tiền phải về ngày mười bốn tháng chín. Dò sang sao kê, gần tám mươi ngày sau hạn, vẫn chưa có đồng nào.

**Phụ đề:** This order was delivered in early September, and the buyer paid on delivery. REVIA takes the price of the goods, adds shipping, subtracts the fees, and gets exactly what you should receive. By contract, the money was due on 14 September. On the bank statement, almost 80 days later, nothing has come in.

### C05 · SCREEN · AI tìm ra tiền đang ở đâu

**Nhịp:** trước 0,6; sau 1,4

**Màn hình:** tab **Phân tích AI**, vùng **Kết luận**; cuộn tới **Giả thuyết** "Được ủng hộ" với bảng chứng từ; bấm **Xem 2 giả thuyết bị bác bỏ**; bấm **Xem từng kiểm tra**.

**Thẻ bên (MOTION):** "AI lần theo dòng tiền": Mở hồ sơ, Dò sao kê, Đọc sổ sách, đánh dấu theo lời đọc.

**Làm nổi bật:** Kết luận; bảng chứng từ; hai nhãn "Bị bác bỏ"; dòng "Đạt 10/10".

**Lời đọc:** Vậy tiền đang ở đâu? Ây-ai lần theo như một kế toán, mở hồ sơ, dò sao kê, đọc sổ sách, rồi kết luận hãng vận chuyển vẫn đang giữ. Khả năng nào không khớp, ây-ai loại đi và nói rõ vì sao. Câu trả lời nào thiếu chứng từ, Rê-vi-a không cho hiện.

**Phụ đề:** So where is the money? The AI follows it the way an accountant would, opening the file, searching the statement and reading the books, and concludes that the carrier still holds it. It rules out what does not fit and says why. If an answer lacks records, REVIA does not show it.

### C06 · SCREEN · Thư đòi tiền viết sẵn

**Nhịp:** trước 0,5; sau 3,6

**Màn hình:** tab **Đề xuất**, **Thư gửi J&T Express**. **Duyệt**, **Xác nhận duyệt**. **In hoặc lưu PDF**: trang thư khổ A4 hiện trên màn hình.

**Làm nổi bật:** "Nội dung do AI soạn"; mã vận đơn, số tiền, ngày thu dự kiến theo hợp đồng; trên trang in: tên người duyệt.

**Dấu kết luận:** ĐÒI.

**Lời đọc:** Ây-ai soạn sẵn thư đòi tiền. Mã vận đơn, số tiền, ngày phải trả lấy thẳng từ hồ sơ. Bạn đọc lại, bấm duyệt, rồi in ra gửi đi. Rê-vi-a không bao giờ tự gửi thay bạn.

**Phụ đề:** AI has drafted the claim letter. The waybill, the amount and the due date come straight from the case file. You read it through, approve it, then print it and send it. REVIA never sends anything on your behalf.

### C07 · SCREEN · Biết lúc nào nên chờ, ORD-02186

**Nhịp:** trước 0,6; sau 2,4

**Màn hình:** **Các khoản phải thu**: vùng **Ai đang giữ tiền của bạn**, rồi dòng `ORD-02186`. Bấm ORD-02186: đầu hồ sơ và khung **Đề xuất** "Không có việc cần làm".

**Thẻ góc:** "Chưa đến hạn thì chờ · ORD-02186 · MCH-018".

**Làm nổi bật:** bảng người đang giữ tiền; nhãn "Chưa đến hạn"; "Dữ liệu đến 02/12/2026"; "trong hạn thanh toán đến 03/12/2026"; "Không có việc cần làm"; "rà soát lại ngày 04/12/2026".

**Dấu kết luận:** CHỜ.

**Lời đọc:** Ai đang giữ tiền của bạn, giữ bao nhiêu, bao giờ phải trả, xem một trang là rõ. Còn đơn thứ hai thì sao? Tiền cũng chưa về, nhưng hạn là mùng ba tháng mười hai, mà số liệu mới chốt đến mùng hai. Đòi lúc này chỉ mất lòng đối tác. Cứ chờ, Rê-vi-a đã hẹn sẵn ngày xem lại.

**Phụ đề:** Who is holding your money, how much, and when it is due: one page shows it all. And the second order? The money has not come in either, but the deadline is 3 December, and the figures here stop at 2 December. Claiming now would only annoy your partner. Just wait, REVIA has already set the day to look again.

### C08 · SCREEN · Tiền về, biết của đơn nào, ORD-00186 (MCH-036)

**Nhịp:** trước 1,0; sau 1,6

**Màn hình:** đăng nhập **Chủ doanh nghiệp, MCH-036** ngoài khung hình. **Việc cần làm**, **ORD-00186**, tab **Phân tích AI**.

**Thẻ góc:** "Tiền về, biết của đơn nào · ORD-00186 · MCH-036".

**Làm nổi bật:** "734.000 ₫ vào ngân hàng ngày 08/09/2026"; câu nói đây là ứng viên duy nhất; "Đơn khác cũng khớp: 0".

**Lời đọc:** Khách chuyển khoản mà quên ghi mã đơn? Rê-vi-a đối chiếu số tiền và ngày chuyển, tìm ra đúng một đơn khớp. Đủ hai người duyệt mới được ghi sổ.

**Phụ đề:** A customer paid by transfer and forgot the order code? REVIA checks the amount and the date, and finds the one order that fits. It is booked only after two people approve.

### C09 · SCREEN · Tiền của khách, trả lại khách, ORD-00373 (MCH-011)

**Nhịp:** trước 1,0; sau 1,4

**Màn hình:** đăng nhập **Chủ doanh nghiệp, MCH-011** ngoài khung hình. **Việc cần làm**, **ORD-00373**, tab **Bằng chứng**: hai giao dịch VNPAY 931.000 ₫. Tab **Tóm tắt**, **Đối chiếu số tiền**.

**Thẻ góc:** "Tiền của khách, trả lại khách · ORD-00373 · MCH-011".

**Làm nổi bật:** hai dòng 931.000 ₫; "Phải hoàn trả khách 931.000 ₫".

**Lời đọc:** Cũng có khi tiền về nhiều hơn số phải nhận. Đơn này, khách bị trừ tiền hai lần, mà hồ sơ chưa có khoản hoàn nào. Rê-vi-a không tính khoản thừa vào doanh thu, mà nhắc bạn trả lại khách đủ chín trăm ba mươi mốt nghìn đồng.

**Phụ đề:** Sometimes more money comes in than it should. On this order, the customer was charged twice, and the records show no refund. REVIA keeps the extra out of your revenue and tells you to pay the customer back the full VND 931,000.

### C10 · SCREEN · Hai người duyệt

**Nhịp:** trước 0,5; sau 3,0

**Màn hình:** khung **Đề xuất**: **Duyệt**, **Xác nhận duyệt**, "Chờ người duyệt thứ hai". Đăng nhập **Kế toán, MCH-011**; **Đề xuất và phê duyệt**; duyệt đề xuất của đơn ORD-00373.

**Làm nổi bật:** "1/2", rồi hai dòng người duyệt.

**Dấu kết luận:** HOÀN TIỀN.

**Lời đọc:** Khoản hoàn này làm thay đổi sổ sách, nên cần cả chủ cửa hàng và kế toán cùng duyệt. Không ai quyết một mình.

**Phụ đề:** This refund changes the books, so both the owner and the accountant must approve it. Nobody decides alone.

### C11 · SCREEN · Theo đến khi xong việc

**Nhịp:** trước 0,6; sau 2,2

**Màn hình:** hồ sơ ORD-00373: **Xác nhận đã gửi**; khối **Bốn phần việc hoàn trả**; đánh dấu xong phần hoàn tiền; rê chuột lên **Đóng hồ sơ** (đang mờ).

**Làm nổi bật:** bốn dòng phần việc, theo lời đọc.

**Lời đọc:** Duyệt xong, Rê-vi-a theo tiếp bốn việc: trả tiền cho khách, đòi lại phí, sửa sổ, trả lời tra soát. Chưa xong đủ bốn việc, hồ sơ chưa đóng được.

**Phụ đề:** After approval, REVIA follows four jobs: refund the customer, recover the fee, correct the books, answer the dispute. Until all four are settled, the case cannot be closed.

### C12 · SCREEN · Phí lệch, biết sửa ở đâu, ORD-02095 (MCH-030)

**Nhịp:** trước 1,2; sau 2,8

**Màn hình:** đăng nhập **Chủ doanh nghiệp, MCH-030** ngoài khung hình. **Việc cần làm**, **ORD-02095**. Tab **Phân tích AI**, khối **Các lần chạy**. Tab **Tóm tắt**, bảng **Đối chiếu sổ sách**. Khung **Đề xuất**: "Điều chỉnh sổ · 6.712 ₫".

**Thẻ góc:** "Phí lệch, biết sửa ở đâu · ORD-02095 · MCH-030".

**Làm nổi bật:** lần chạy bị chặn và lý do; phí đã bị trừ 25.170 ₫; đã ghi trên sổ 18.458 ₫; "Điều chỉnh sổ".

**Dấu kết luận:** SỬA SỔ.

**Lời đọc:** Ví Mô-Mô trừ phí cao hơn mức ghi trong sổ. Khiếu nại chứ? Khoan đã. Câu trả lời đầu của ây-ai dẫn chứng từ không có trong hồ sơ nên bị chặn. Lần hai đủ căn cứ: Mô-Mô thu đúng theo hợp đồng mới, còn sổ vẫn ghi mức phí cũ. Chỉ cần sửa sổ.

**Phụ đề:** MoMo took a higher fee than the books show. File a complaint? Not so fast. The AI's first answer cited records that are not in the file, so it was blocked. The second one holds up: MoMo charged the rate in the new contract, while the books still use the old one. Just correct the books.

### C13 · SCREEN · Chốt doanh thu cuối kỳ

**Nhịp:** trước 0,8; sau 1,4

**Màn hình:** đăng nhập lại **Chủ doanh nghiệp, MCH-018** ngoài khung hình. **Doanh thu theo kỳ**: bảng theo kênh, nút **Tải bảng cho Excel**, dòng "Tiền chủ cửa hàng chuyển vào · 80.000.000 ₫".

**Thẻ góc:** "Chốt doanh thu cuối kỳ · MCH-018".

**Làm nổi bật:** cột từng kênh; nút tải; dòng 80.000.000 ₫.

**Lời đọc:** Cuối kỳ, doanh thu từng kênh tách sẵn, kế toán tải về rà lại. Tám mươi triệu đồng bạn tự nạp vào tài khoản cũng được để riêng, không lẫn vào tiền bán hàng.

**Phụ đề:** At the end of the period, revenue is already split by channel, ready for your accountant to check. The VND 80,000,000 you put in yourself stays apart from your sales.

### C14 · SCREEN · Chọn cách thu tiền có lợi hơn, và phương án VPBank

**Nhịp:** trước 0,5; sau 2,0

**Màn hình:** **Phân tích kênh**, tab **Khuyến nghị**, thẻ **Website** "Đổi nhà cung cấp", rồi khung **Dịch vụ VPBank gần nhất: MerchantQR** trên cùng thẻ.

**Thẻ góc:** "So sánh tham khảo: không phải lời chào bán hay cam kết của VPBank."

**Làm nổi bật:** "Thu hộ COD chiếm 28,75% doanh thu gộp của kênh"; số đơn COD quá hạn chưa được chuyển tiền; 92.570 ₫, 0 ₫ và 5.139 ₫; "VPBank chỉ tốt hơn nếu tiền về trong 1 ngày làm việc".

**Lời đọc:** Kênh nào đang làm bạn tốn tiền, Rê-vi-a chỉ ra luôn. Website này có gần ba mươi phần trăm doanh thu là thu hộ, vừa mất phí, vừa có hai đơn quá hạn chưa được trả tiền. Nên mời khách trả trước bằng mã Việt-kiu-a. Những đơn này đang mất hơn chín mươi nghìn tiền phí, bằng mã thì miễn phí, qua Vê-pê-banh chừng năm nghìn. Vê-pê-banh chỉ tốt hơn nếu tiền về trong một ngày làm việc, mà thời gian này ngân hàng chưa công bố.

**Phụ đề:** REVIA also shows which channel is costing you money. On this website, almost 30% of sales are cash on delivery, which costs fees, and two overdue orders still have not been paid over. So offer buyers prepayment by VietQR. These orders now cost over VND 90,000 in fees; by QR they are free, by VPBank about VND 5,000. VPBank is the better choice only if it pays within one business day, a time it has not published.

### C15 · SCREEN · Kênh nào giữ, kênh nào đổi (MCH-011)

**Nhịp:** trước 0,9; sau 1,6

**Màn hình:** tài khoản **Kế toán, MCH-011**. **Tổng quan đối soát**: thẻ **Thiếu hụt** và **Thu thừa đã về tài khoản**. **Phân tích kênh**, tab **Khuyến nghị**: **Shopee** và **TikTok Shop** "Giữ nguyên", **Website** "Đổi nhà cung cấp", khung **Dịch vụ VPBank gần nhất: MerchantQR**.

**Thẻ góc:** "Hai khoản để riêng, không bù trừ · MCH-011".

**Làm nổi bật:** 1.838.585 ₫ và 1.720.047 ₫; ba nhãn kết luận; 107.030 ₫, 30.774 ₫, 0 ₫.

**Lời đọc:** Cửa hàng này thu thiếu hơn một triệu tám, lại thu thừa của khách hơn một triệu bảy. Hai khoản để riêng, không bù qua bù lại. Hai sàn giữ nguyên. Website cũng nên chuyển thu hộ sang trả trước: những đơn này mất hơn một trăm nghìn tiền phí, qua Vê-pê-banh chừng ba mươi nghìn, bằng mã đang dùng thì miễn phí.

**Phụ đề:** This shop is short by over VND 1.8 million, and took over VND 1.7 million too much from customers. The two are never offset. Keep both marketplaces. On the website, move cash on delivery to prepayment too: these orders cost over VND 100,000 in fees, about VND 30,000 by VPBank, and nothing by the QR code already in use.

### C16 · SCREEN · Ngân hàng chỉ xem khi bạn đồng ý

**Nhịp:** trước 1,2; sau 1,6

**Màn hình:** đăng nhập **Chủ doanh nghiệp, MCH-018** ngoài khung hình. **Phân tích kênh**, tab **Chia sẻ với ngân hàng**, **Đồng ý chia sẻ: Tư vấn kênh thanh toán**. Đăng nhập tài khoản ngân hàng, mở Organic Góc Bếp: **Tóm tắt doanh nghiệp**, **Kết luận theo kênh**.

**Thẻ góc:** "REVIA không nạp tên, số điện thoại hay địa chỉ của người mua."

**Làm nổi bật:** "Đang chia sẻ"; các số tổng; **Kết luận theo kênh**.

**Lời đọc:** Muốn Vê-pê-banh tư vấn? Bạn đồng ý thì ngân hàng mới xem được, rút lại lúc nào cũng được. Họ thấy tổng đã thu, còn thiếu và lời khuyên từng kênh. Họ không thấy từng đơn hay thông tin khách.

**Phụ đề:** Want advice from VPBank? The bank can look only after you agree, and you can withdraw at any time. It sees what you have collected in total, what is still missing, and the advice for each channel. It does not see individual orders or customer details.

### C17 · MOTION · Đơn này đòi, đơn này chờ

**Nhịp:** trước 0,6; sau 3,4

**Hình:** hai đơn của C01 trở lại đúng vị trí cũ. Dấu **ĐÒI** đóng lên ORD-00047, dấu **CHỜ** đóng lên ORD-02186, đúng lúc giọng đọc nói. Sau đó logo REVIA ở giữa, dòng "Trợ lý đảm bảo doanh thu", logo Hack4Biz và VPBank, dòng "Hack4Biz · Vòng 2 · Đề 2 · 5 braincells". Dòng nhỏ "Dữ liệu trong video là dữ liệu mô phỏng do Ban tổ chức cung cấp." Mã commit một dòng nhỏ ở cuối, không đọc.

**Lời đọc:** Đơn này, đòi. Đơn này, chờ. Có Rê-vi-a, bạn biết tiền của mình đang ở đâu và phải làm gì tiếp.

**Phụ đề:** This one: claim. This one: wait. With REVIA, you know where your money is and what to do next.

## Chuẩn bị trước khi quay

1. **Đúng commit nộp.** Dùng worktree riêng ở tag `r2-submission`. Mã ở thẻ cuối phải trùng mã ghi trên form nộp.
2. **Mỗi lần quay một bản sao kho mới**, vì script bấm duyệt và ghi vào kho.
3. **Chạy app từ bản dựng chính thức**, không có `ANTHROPIC_API_KEY`: video chỉ đọc kết quả AI đã lưu, không gọi mô hình.
4. **Playwright:** Chromium, khung 1440 × 720, `locale: 'vi-VN'`, `timezoneId: 'Asia/Ho_Chi_Minh'`, giao diện sáng. Mỗi lần quay một context mới.
5. **Chạy khô trước:** kiểm tra từng chữ ở mục "Làm nổi bật" có trên màn hình. Chữ nào không có thì dừng, không quay.

## Kiểm tra sau khi quay

- Đủ bốn tình huống, màn Tổng quan, khuyến nghị kênh của MCH-018 và MCH-011, so sánh VPBank, sự đồng ý chia sẻ và màn của ngân hàng.
- Mọi con số trên màn hình và trong phụ đề trùng bảng "Nguồn của từng con số".
- Mỗi lời nói rơi vào lúc vùng được nhắc đang nổi bật.
- Không lộ đường dẫn máy cá nhân, thông báo hệ thống hay dữ liệu cá nhân.
- Tổng thời lượng từ 3:00 đến 4:55.

## Nguồn của từng con số

| Con số | Cảnh | Nguồn |
|---|---|---|
| ORD-00047: đặt 02/09/2026, giao 03/09/2026, 418.460 ₫; ORD-02186: đặt 21/11/2026, giao 22/11/2026, 120.990 ₫ | C01, C17 | Hồ sơ hai đơn, MCH-018 |
| 59 đơn; số ngày và mức trừ của 10 nguồn | C02 | Phân tích kênh MCH-018, tab Chỉ số, nhóm theo nhà cung cấp |
| 1.853.890 ₫ ("hơn một triệu tám") | C03 | Tổng quan MCH-018, thẻ Thiếu hụt |
| 411.000 + 25.000 − 17.540 = 418.460 ₫; đến hạn 14/09/2026 | C02, C04, C06 | Hồ sơ ORD-00047, Tóm tắt, Bằng chứng, thư |
| Đạt 10/10 kiểm tra áp dụng | C05 | Phân tích AI của ORD-00047 |
| 79 ngày ("gần tám mươi ngày") | C04 | Các khoản phải thu MCH-018, dòng ORD-00047 |
| 120.990 ₫; chốt số liệu 02/12/2026; hạn 03/12/2026; rà soát 04/12/2026 | C07 | Hồ sơ ORD-02186, đầu hồ sơ và khung Đề xuất |
| 734.000 ₫, 08/09/2026 | C08 | Hồ sơ ORD-00186, MCH-036 |
| 931.000 ₫ hai lần; hoàn 931.000 ₫ | C09, C10 | Hồ sơ ORD-00373, Bằng chứng và Tóm tắt |
| 25.170 ₫, 18.458 ₫, 6.712 ₫; CTR-0343, CTR-0342 | C12 | Hồ sơ ORD-02095, Tóm tắt |
| 80.000.000 ₫ | C13 | Doanh thu theo kỳ MCH-018 |
| 28,75% ("gần ba mươi phần trăm"); 2 đơn COD quá hạn chưa được chuyển tiền; 92.570 ₫; 0 ₫; 5.139 ₫; 1 ngày làm việc | C14 | Khuyến nghị MCH-018, thẻ Website, khung Dịch vụ VPBank gần nhất |
| 1.838.585 ₫; 1.720.047 ₫ | C15 | Tổng quan MCH-011 |
| 107.030 ₫; 30.774 ₫; 0 ₫ | C15 | Khuyến nghị MCH-011, thẻ Website, khung Dịch vụ VPBank gần nhất |
