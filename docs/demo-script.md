# Kịch bản sản xuất video demo REVIA

Video ghép từ ba phần:

- **Giọng đọc tổng hợp** tiếng Việt (Microsoft `vi-VN-HoaiMyNeural`, tốc độ +5%), kèm **phụ đề tiếng Anh**.
- **Màn hình sản phẩm**: script Playwright tự bấm trên app thật, không có người thao tác.
- **Đồ họa chuyển động** (MOTION): mở đầu, thẻ commit, thẻ góc, dấu kết luận, thẻ kết.

File này là nơi duy nhất giữ lời đọc và phụ đề. Công cụ dựng đọc ba dòng **Nhịp**, **Lời đọc**, **Phụ đề** của từng cảnh, đo giọng rồi tự tính thời điểm.

## Đề bài yêu cầu gì, video đáp ứng ở đâu

| Yêu cầu (đề bài mục 7 và mục 8, dòng 11) | Cảnh |
|---|---|
| Dài 3 đến 5 phút | Cả video, mục tiêu 4:10 đến 4:30 |
| Sản phẩm thật chạy từ đúng commit nộp, có nêu mã commit | C03, C20 |
| ORD-00047 (MCH-018): tiền có rủi ro | C05 đến C08 |
| ORD-00373 (MCH-011): tiền của khách, có phê duyệt | C13 đến C15 |
| ORD-02186 (MCH-018): không mất tiền, không truy thu | C09 |
| ORD-02095 (MCH-030): tình huống đội chọn | C17 |
| Màn của doanh nghiệp, khuyến nghị kênh MCH-018 và MCH-011, kèm phương án VPBank | C04, C09, C10, C11, C16 |
| Sự đồng ý của chủ doanh nghiệp và màn của ngân hàng (đề bài mục 6.4) | C19 |
| Năm nỗi khó của BRD | Dải năm ô ở C02; chốt kỳ C11; chờ tiền về C05, C09; khớp đơn C12; khoản trừ C17; đảo chiều C13 đến C15 |
| Che dữ liệu cá nhân của người mua | Sản phẩm không nạp tên, số điện thoại, địa chỉ của người mua; C04 có dòng chú thích nói điều này |

Tiêu chí chấm có một dòng riêng cho AI: *"Meaningful AI: value beyond data retrieval, static reports or rephrasing a mismatch report, with reliable, transparent outputs and handling of wrong or harmful ones."* Video trả lời ở C06 (AI điều tra mà không biết kết luận của bộ quy tắc), C07 (bộ kiểm tra), C08 (lá thư gửi đi), C17 (câu trả lời bị chặn, xem được trong sản phẩm) và C18 (số liệu trên cả tập, gồm phép thử với đơn không có lỗi).

## AI nằm ở đâu, làm gì

| Phần | Ai làm | Thấy ở đâu trong video |
|---|---|---|
| Tính số tiền phải thu, ngày thu, chênh lệch, phân loại từng đơn, gắn khoản chuyển khoản vào đơn | Bộ quy tắc (code, không dùng AI) | C04, C05, C09, C11, C12 |
| Điều tra từng đơn ngoại lệ: tự chọn trong 6 công cụ chỉ đọc, nêu giả thuyết, cân bằng chứng, chọn nguyên nhân, viết giải thích và thư | AI: Claude Haiku 5.5 trước; Claude Opus 5.5 khi câu trả lời đầu chưa đạt | C06, C08, C17 |
| Kiểm tra câu trả lời của AI trước khi hiện: 11 phép (C1 đến C11) | Bộ kiểm tra (code) | C07, C17 |
| Lập đề xuất, số tiền đề xuất, khối số liệu của thư | Bộ quy tắc; người có tên duyệt | C08, C13, C14 |
| Gửi ra ngoài, hoàn tiền, sửa sổ | Con người, ngoài REVIA; REVIA chỉ ghi nhận | C08, C15 |
| Khuyến nghị kênh và so sánh VPBank | Bộ quy tắc (nhãn **Chỉ bộ quy tắc**) | C10, C16 |

AI không tự viết con số và không thực hiện thao tác nào.

## Giọng đọc

Lời đọc viết số bằng chữ và phiên âm tên riêng để giọng đọc không đọc sai. Phụ đề viết bình thường.

| Trên màn hình, phụ đề | Lời đọc viết là |
|---|---|
| REVIA | Rê-vi-a |
| AI | ây-ai |
| COD | thu hộ |
| VPBank | Vê-pê-banh |
| VNPAY | Vê-en-pây |
| VietQR | mã Việt-kiu-a |
| MoMo | Mô-Mô |
| Shopee, TikTok Shop | hai sàn (không nêu tên, vì cả hai cách viết đều bị đọc méo) |
| MCH-018 | doanh nghiệp mười tám |
| ORD-00047 | đơn bốn mươi bảy |
| Mã commit | không đọc, chỉ hiện trên thẻ |

Phụ đề tiếng Anh ghi tiền theo dạng `VND 1,853,890`. Một người nghe lại cả bản đọc trước khi nộp, chú ý chữ "mã Việt-kiu-a".

## Quy ước dựng

- `BASE` là địa chỉ app. Tên nút, tab, vùng dưới đây là tên truy cập (accessible name); dùng `getByRole(...)` với đúng tên đó.
- **Chờ chữ, không chờ giờ.** Trước mỗi lần dừng hãy chờ con số cần thấy, ví dụ `await page.getByText('1.853.890 ₫').first().waitFor()`.
- **Nhịp** ghi số giây im lặng trước và sau lời đọc.
- **Dấu kết luận** (MOTION): bốn chữ cùng một kiểu, đóng ở cùng một góc, giữ khoảng 2 giây không có lời: **ĐÒI** (C08), **CHỜ** (C09), **HOÀN TIỀN** (C14), **SỬA SỔ** (C17).
- **Thẻ góc** (MOTION, 3 giây) mở đầu mỗi tình huống.
- Khung chú thích: xanh REVIA `#024A3F`, nền chữ `#F3F7EC`, phông Lexend cho tiêu đề và Inter cho chữ thường.
- Đoạn đăng xuất, đăng nhập giữa các doanh nghiệp cắt bằng chuyển cảnh 0,5 giây; chỉ giữ lại tên tài khoản vừa chọn.

## Cảnh chi tiết

### C01 · MOTION · Đơn nào phải đòi?

**Nhịp:** trước 1,2; sau 1,2

**Hình:** nền trắng. Logo REVIA hiện nhỏ ở góc trên trái. Hai dòng đặt cạnh nhau, dữ liệu thật của MCH-018:

| | ORD-00047 | ORD-02186 |
|---|---|---|
| Đặt đơn | 02/09/2026 | 21/11/2026 |
| Đã giao | 03/09/2026 ✓ | 22/11/2026 ✓ |
| Hãng vận chuyển đã thu tiền của khách | ✓ | ✓ |
| Tiền đã về tài khoản | Chưa | Chưa |
| Công nợ trong sổ | Còn mở | Còn mở |
| Số tiền | 418.460 ₫ | 120.990 ₫ |

Mỗi dấu ✓ rơi vào hai cột cùng một lúc, theo lời đọc. Ngày luôn hiện rõ. Câu hỏi "Đơn nào phải đòi?" hiện ở giữa khi giọng đọc hỏi. Không nói "sổ sách giống hệt nhau": trạng thái giống nhau, ngày và số tiền thì khác.

**Lời đọc:** Hai đơn của cùng một cửa hàng. Cùng đã giao, cùng đã thu tiền của khách, tiền đều chưa về. Một đơn phải đòi ngay, một đơn chỉ cần chờ. Đơn nào phải đòi?

**Phụ đề:** Two orders from the same shop. Both delivered, both paid by the buyer, and neither payout has arrived. One must be claimed now, the other only needs waiting. Which one must be claimed?

### C02 · MOTION · REVIA là gì

**Nhịp:** trước 0,4; sau 3,6

**Hình:** số lớn "220 trong 451" với dòng "khoản phải thu còn mở chỉ cần chờ, không phải đòi" (dữ liệu của BTC, ngày chốt 02/12/2026). Tiếp theo logo REVIA, dòng "Trợ lý đảm bảo doanh thu" và ba ô: **Bộ quy tắc** tính từng đồng, **AI** điều tra nguyên nhân, **Con người** duyệt. Hết lời đọc, một dải năm ô hiện trong 3,5 giây, không có tiếng: "Chốt kỳ · Chờ tiền về · Khớp đơn · Khoản trừ · Đảo chiều", tiêu đề "Năm nỗi khó về tiền của cửa hàng bán đa kênh".

**Lời đọc:** Đề bài có bốn trăm năm mươi mốt khoản phải thu còn mở, hai trăm hai mươi khoản chỉ cần chờ. Rê-vi-a tách hai loại đó: bộ quy tắc tính từng đồng, ây-ai điều tra nguyên nhân, con người duyệt.

**Phụ đề:** The case data has 451 open receivables, and 220 of them only need waiting. REVIA tells the two apart: rules compute every dong, AI investigates the cause, people approve.

### C03 · SCREEN + thẻ · Sản phẩm thật, đúng commit

**Nhịp:** trước 0,4; sau 0,8

**Màn hình:** `page.goto(BASE + '/sign-in')`. Trang **Đăng nhập** đứng yên cả cảnh.

**Thẻ đè (MOTION, nửa dưới màn hình, nền `#024A3F`, chữ trắng):**

- "Sản phẩm thật · commit `{COMMIT}` · tag `r2-submission`" (đủ 40 ký tự, phông đơn cách; thay `{COMMIT}` bằng kết quả `git rev-list -n 1 r2-submission`).
- "Dữ liệu của BTC · ngày chốt số liệu 02/12/2026"
- Dòng phông đơn cách, hiện như dòng lệnh: `PRACTICE SET GATE: net 50 of 50, date 50 of 50`

**Lời đọc:** Đây là sản phẩm thật, chạy từ đúng phiên bản nộp bài. Trên năm mươi đơn mẫu, cả số tiền lẫn ngày tiền về đều đúng năm mươi trên năm mươi.

**Phụ đề:** This is the real product, running from the exact version we submitted. On the 50 practice orders, both the amount and the payout date are right 50 out of 50.

### C04 · SCREEN · Màn của doanh nghiệp MCH-018

**Nhịp:** trước 1,2; sau 1,2

**Màn hình:**

1. Ô **Tìm tài khoản** (`getByRole('searchbox', { name: 'Tìm tài khoản' })`): gõ `MCH-018` từng ký tự (80 ms mỗi ký tự).
2. Bấm **Đăng nhập: Chủ doanh nghiệp, MCH-018**. Trang **Tổng quan đối soát**, dòng "Organic Góc Bếp · Dữ liệu đến 02/12/2026".
3. Chờ `1.853.890 ₫`.

**Làm nổi bật:** thẻ **Thiếu hụt** (1.853.890 ₫), rồi vùng **Lịch thu tiền dự kiến**. Dòng chú thích nhỏ, không đọc: "Dữ liệu cá nhân của người mua không được nạp vào sản phẩm."

**Lời đọc:** Chủ doanh nghiệp mười tám thấy ngay mình còn thiếu một triệu tám trăm năm mươi ba nghìn tám trăm chín mươi đồng so với hợp đồng, và lịch tiền về từng ngày.

**Phụ đề:** The owner of merchant MCH-018 sees at once a shortfall of VND 1,853,890 against the contracts, and the expected payouts day by day.

### C05 · SCREEN · Tình huống 1: tiền có rủi ro, ORD-00047

**Nhịp:** trước 0,8; sau 1,6

**Thẻ góc:** "Tình huống 1 · Tiền có rủi ro · ORD-00047 · MCH-018".

**Màn hình:**

1. Thanh bên: **Việc cần làm** (`{ name: /Việc cần làm/ }`), bấm liên kết **ORD-00047**.
2. Tab **Tóm tắt**: bảng **Đối chiếu số tiền** (Phải thu theo hợp đồng 418.460 ₫, Đã thu 0 ₫). Dừng 3 giây.
3. Cuộn xuống bảng **Cách tính số phải thu**: 411.000 + 25.000 − 17.540 = 418.460 ₫, phí `1,5% × 436.000 ₫ + 11.000 ₫`, hợp đồng CTR-0211. Dừng 4 giây.
4. Tab **Bằng chứng**: đơn hàng, thanh toán, vận đơn, bút toán với thời điểm và số tiền; dòng cuối "Chưa có khoản ghi có trên sao kê". Dừng 4 giây.

**Làm nổi bật:** ở Tóm tắt, "Phải thu theo hợp đồng 418.460 ₫", rồi ba dòng cộng trừ và tổng của **Cách tính số phải thu**; ở Bằng chứng, dòng vận đơn (436.000 ₫) và dòng "Chưa có khoản ghi có trên sao kê".

**Lời đọc:** Tình huống một: tiền có rủi ro. Đơn bốn mươi bảy đã giao, hãng vận chuyển đã thu tiền của khách, đáng lẽ phải chuyển về từ giữa tháng chín. Số phải thu tính từ hợp đồng: tiền hàng, cộng phí vận chuyển, trừ phí thanh toán. Phần bằng chứng chỉ rõ: sao kê chưa có khoản nào.

**Phụ đề:** Situation 1: money at risk. Order ORD-00047 was delivered, the carrier collected the buyer's cash and should have paid it over in mid-September. The amount due comes from the contract: goods, plus shipping, less the payment fee. The evidence shows it plainly: no credit on the bank statement.

### C06 · SCREEN · AI điều tra

**Nhịp:** trước 0,5; sau 1,2

**Màn hình:**

1. Tab **Phân tích AI**, vùng **Kết luận**. Dừng 3 giây.
2. Cuộn tới **Giả thuyết**: giả thuyết "Được ủng hộ" với bảng **Bằng chứng ủng hộ**. Dừng 3 giây.
3. Bấm **Xem 2 giả thuyết bị bác bỏ**. Dừng 3 giây.

**Làm nổi bật:** cột **Bản ghi**; nhãn "Bị bác bỏ". Thẻ nhỏ (MOTION) hiện lần lượt ba công cụ AI đã gọi ở đơn này: `get_order_dossier` (hồ sơ đơn), `list_unlinked_bank_lines` (khoản ghi có chưa gắn đơn), `get_journal` (bút toán).

**Lời đọc:** Ây-ai không được cho biết kết luận của bộ quy tắc. Ở đơn này, nó tự mở hồ sơ, tìm trong sao kê các khoản chưa gắn đơn, đọc sổ, rồi bác bỏ hai giả thuyết. Mỗi con số đều trỏ về một bản ghi thật.

**Phụ đề:** The AI is not told what the rules concluded. On this order it opened the case file, searched the statement for credits with no order, read the journal, and rejected two hypotheses. Every figure points to a real record.

### C07 · SCREEN · Bộ kiểm tra

**Nhịp:** trước 0,4; sau 1,8

**Màn hình:** bấm **Xem từng kiểm tra**; tiêu đề **Kiểm tra của bộ quy tắc** ở đầu màn hình, "Đạt 10/10 kiểm tra áp dụng · 1 không áp dụng".

**Làm nổi bật:** dòng "Đạt 10/10"; hai dòng C2 (mọi dẫn chiếu đều có trong hồ sơ) và C3 (mọi con số đều có dẫn chiếu).

**Lời đọc:** Trước khi hiện ra, câu trả lời phải qua mười một phép kiểm tra.

**Phụ đề:** Before it is shown, the answer must pass eleven checks.

### C08 · SCREEN · Duyệt, và lá thư gửi hãng vận chuyển

**Nhịp:** trước 0,5; sau 4,2

**Màn hình:**

1. Tab **Đề xuất**: lá thư **Thư gửi J&T Express**, bảng thông tin (vận đơn, 436.000 − 17.540 = 418.460 ₫, hạn thanh toán). Dừng 3 giây.
2. Bấm **Duyệt**, hộp **Duyệt đề xuất này?**, bấm **Xác nhận duyệt**. Trạng thái chuyển "Đã duyệt".
3. Bấm **In hoặc lưu PDF**: hiện trang thư khổ A4 (bản PDF của đúng thao tác này, đặt lên màn hình). Dừng 3 giây.

**Làm nổi bật:** số vận đơn, số tiền, tên người duyệt trên thư; câu "REVIA không tự gửi thư này ra ngoài."

**Dấu kết luận:** ĐÒI.

**Lời đọc:** Người duyệt đọc đúng lá thư sẽ gửi: vận đơn nào, bao nhiêu tiền, hạn ngày nào. Duyệt xong thì in ra hoặc lưu lại. Rê-vi-a không tự gửi gì ra ngoài.

**Phụ đề:** The approver reads the very letter that will go out: which waybill, how much, due when. Once approved, it can be printed or saved. REVIA sends nothing by itself.

### C09 · SCREEN · Tình huống 3: không mất tiền, không truy thu, ORD-02186

**Nhịp:** trước 0,6; sau 2,6

**Thẻ góc:** "Tình huống 3 · Không mất tiền, không truy thu · ORD-02186 · MCH-018".

**Màn hình:**

1. Thanh bên: **Các khoản phải thu**. Vùng **Ai đang giữ tiền của bạn**. Dừng 2 giây.
2. Bảng bên dưới, dòng `ORD-02186`: "Chưa đến hạn · Website · Giao Hàng Tiết Kiệm · 120.990 ₫ · 02/12/2026 · 03/12/2026 Rà soát 04/12/2026". Dừng 3 giây.

**Làm nổi bật:** nhãn "Chưa đến hạn" và ô "Rà soát 04/12/2026".

**Dấu kết luận:** CHỜ.

**Lời đọc:** Tình huống ba: cũng trạng thái đó, nhưng đơn này còn trong hạn. Rê-vi-a không đòi, chỉ hẹn ngày xem lại.

**Phụ đề:** Situation 3: the same statuses, but this order is still inside its payment term. REVIA does not chase it, it only sets a date to look again.

### C10 · SCREEN · Khuyến nghị kênh MCH-018 và phương án VPBank

**Nhịp:** trước 0,5; sau 1,2

**Màn hình:**

1. Thanh bên: **Phân tích kênh**, tab **Khuyến nghị**. Ba thẻ: **POS** "Giữ nguyên", **Website** "Đổi nhà cung cấp", **Cả doanh nghiệp** "Tách tài khoản kinh doanh". Dừng 3 giây.
2. Trong thẻ **Website**, bấm **So sánh tham khảo với VPBank · 5 dịch vụ**, cuộn tới vùng **MerchantQR**, "Loại thanh toán: VietQR". Dừng 4 giây.

**Làm nổi bật:** "Thu hộ COD chiếm 28,75% doanh thu gộp của kênh"; hai số 92.570 ₫ (chi phí hiện tại) và 5.139 ₫ (phí VPBank cho cùng các đơn); câu "đây không phải lời chào bán hay cam kết của VPBank".

**Lời đọc:** Từ đó ra khuyến nghị kênh. Tiền thu hộ chiếm gần hai mươi chín phần trăm doanh thu website. Rê-vi-a khuyên chuyển sang trả trước bằng mã Việt-kiu-a, và đặt cạnh phương án của Vê-pê-banh: rẻ hơn thu hộ, nhưng đắt hơn mã đang có. Nói thẳng cả hai.

**Phụ đề:** This leads to channel advice. Cash on delivery is almost 29% of website revenue. REVIA advises moving to prepayment by VietQR and sets VPBank's option beside it: cheaper than cash on delivery, dearer than the QR already in use. It says both.

### C11 · SCREEN · Doanh thu theo kỳ

**Nhịp:** trước 0,5; sau 1,4

**Màn hình:**

1. Thanh bên: **Doanh thu theo kỳ**. Chờ `13.225.000 ₫`. Dừng 3 giây. Rê chuột lên nút **Tải bảng cho Excel**, dừng 1 giây, không bấm.
2. Cuộn tới **Khoản ghi có ngoài bán hàng**, dòng "Tiền chủ cửa hàng chuyển vào · 80.000.000 ₫". Dừng 3 giây.

**Làm nổi bật:** cột **Tất cả kênh**; thẻ phép cộng (MOTION): "10.435.640 + 253.601 − 830.000 + 1.511.869 + 1.853.890 = 13.225.000"; dòng 80.000.000 ₫.

**Lời đọc:** Cuối kỳ, doanh thu được dựng lại từ tiền đã nhận, tách từng kênh, tải về được để kê khai. Tám mươi triệu đồng chủ cửa hàng tự nạp vào được tách riêng.

**Phụ đề:** At period end, revenue is rebuilt from the money received, channel by channel, and can be saved for the declaration. The VND 80,000,000 the owner paid in is kept apart.

### C12 · SCREEN · Khớp đơn: chuyển khoản không ghi mã đơn, ORD-00186 (MCH-036)

**Nhịp:** trước 1,2; sau 1,8

**Thẻ góc:** "Khớp đơn · Tiền về mà không biết của đơn nào · ORD-00186 · MCH-036".

**Màn hình:** (đăng nhập **Chủ doanh nghiệp, MCH-036** ngoài khung hình) **Việc cần làm**, liên kết **ORD-00186**, tab **Phân tích AI**: vùng **Kết luận**, rồi cuộn tới giả thuyết "Được ủng hộ". Dừng 4 giây.

**Làm nổi bật:** ở Kết luận, "734.000 ₫" và "08/09/2026"; ở giả thuyết, câu nói việc gắn đơn dựa trên số tiền, thời điểm và ứng viên duy nhất, và dòng "Đơn khác cũng khớp: 0".

**Vì sao là ứng viên duy nhất (cho người dựng, không đọc):** bộ quy tắc gắn một khoản khách chuyển vào một đơn chờ chuyển khoản khi cùng số tiền và ngày ghi có từ 0 đến 3 ngày sau lúc tạo thanh toán, và chỉ khi đơn đó và khoản đó là ứng viên duy nhất của nhau (`backend/src/mra/core/bank_lines.py`, `_match_transfers`; `core/params.py`, `transfer_match_window_days`). Bộ quy tắc không đọc nội dung chuyển khoản.

**Lời đọc:** Có khoản chuyển khoản không ghi mã đơn. Rê-vi-a gắn được, vì chỉ một khoản khớp cả số tiền lẫn ngày.

**Phụ đề:** Some transfers carry no order code. REVIA can still tie this one, because only one credit fits both the amount and the date.

### C13 · SCREEN · Tình huống 2: tiền của khách, ORD-00373 (MCH-011)

**Nhịp:** trước 1,0; sau 1,4

**Thẻ góc:** "Tình huống 2 · Tiền của khách · ORD-00373 · MCH-011".

**Màn hình:** (đăng nhập **Chủ doanh nghiệp, MCH-011** ngoài khung hình)

1. **Việc cần làm**, liên kết **ORD-00373**, tab **Bằng chứng**: hai giao dịch VNPAY 931.000 ₫ đứng cạnh nhau. Dừng 3 giây.
2. Tab **Tóm tắt**, bảng **Đối chiếu số tiền**. Dừng 4 giây.

**Làm nổi bật:** hai dòng 931.000 ₫ ở Bằng chứng; "Phải hoàn trả khách 931.000 ₫" ở Tóm tắt.

**Lời đọc:** Tình huống hai: tiền của khách. Vê-en-pây trừ khách hai lần, mỗi lần chín trăm ba mươi mốt nghìn đồng. Đây không phải doanh thu, và phải hoàn đủ cho khách trước.

**Phụ đề:** Situation 2: customer money. VNPAY charged the buyer twice, VND 931,000 each time. This is not revenue, and the buyer must be refunded in full first.

### C14 · SCREEN · Hai người duyệt

**Nhịp:** trước 0,5; sau 3,6

**Màn hình:**

1. Khung **Đề xuất**: **Duyệt**, **Xác nhận duyệt**. "Chờ người duyệt thứ hai".
2. (đăng nhập **Kế toán, MCH-011**, giữ tên tài khoản 0,5 giây) **Đề xuất và phê duyệt**, nút **Duyệt đề xuất của đơn ORD-00373**, **Xác nhận duyệt**. Hai dòng người duyệt.

**Làm nổi bật:** "1/2", rồi hai dòng tên người duyệt.

**Dấu kết luận:** HOÀN TIỀN.

**Lời đọc:** Hoàn tiền làm đổi sổ sách, nên cần hai người duyệt: chủ doanh nghiệp, rồi kế toán.

**Phụ đề:** A refund changes the books, so two people must approve: the owner, then the accountant.

### C15 · SCREEN · Bốn phần việc hoàn trả

**Nhịp:** trước 0,6; sau 2,8

**Màn hình:**

1. Hồ sơ ORD-00373, tab **Đề xuất**: **Xác nhận đã gửi**, xác nhận trong hộp. Khối **Bốn phần việc hoàn trả** hiện ra.
2. **Đánh dấu đã xong: Hoàn tiền cho khách hàng, đúng một lần**, **Ghi nhận**. Dòng đó ghi tên người làm và thời điểm.
3. Rê chuột lên **Đóng hồ sơ** (đang mờ, còn phần việc chưa xong). Dừng 1,5 giây.

**Làm nổi bật:** bốn dòng phần việc; nút **Đóng hồ sơ** mờ.

**Lời đọc:** Hồ sơ chỉ đóng khi xong cả bốn việc: hoàn tiền đúng một lần, thu hồi phí, sửa sổ, và trả lời tra soát.

**Phụ đề:** The case closes only when all four legs are done: refund exactly once, recover the fees, correct the books, answer the dispute.

### C16 · SCREEN · Khuyến nghị kênh MCH-011

**Nhịp:** trước 1,0; sau 1,6

**Màn hình:** **Phân tích kênh**, tab **Khuyến nghị**. Ba thẻ: **Shopee** "Giữ nguyên", **TikTok Shop** "Giữ nguyên", **Website** "Đổi nhà cung cấp", có "So sánh tham khảo với VPBank".

**Làm nổi bật:** ba nhãn kết luận; "Thu hộ COD chiếm 23,53% doanh thu gộp của kênh".

**Lời đọc:** Doanh nghiệp này giữ nguyên hai sàn, chỉ chuyển website sang trả trước.

**Phụ đề:** This merchant keeps Shopee and TikTok Shop as they are and moves only its website to prepayment.

### C17 · SCREEN · Tình huống 4 do đội chọn: khi câu trả lời AI không đạt kiểm tra, ORD-02095 (MCH-030)

**Nhịp:** trước 1,2; sau 2,8

**Thẻ góc:** "Tình huống 4 (đội chọn) · Khi câu trả lời AI không đạt kiểm tra · ORD-02095 · MCH-030".

**Màn hình:** (đăng nhập **Chủ doanh nghiệp, MCH-030** ngoài khung hình)

1. **Việc cần làm**, liên kết **ORD-02095**, tab **Phân tích AI**, khối **Các lần chạy**: lần 1 `claude-haiku-5-5` không đạt, 7 dẫn chiếu không có trong hồ sơ; lần 2 `claude-opus-5-5` đạt, được hiển thị. Dừng 5 giây.
2. Tab **Tóm tắt**, bảng **Đối chiếu sổ sách**: phí đã bị trừ 25.170 ₫ (`1,5% × 1.678.000 ₫`, hợp đồng CTR-0343 đang áp dụng); đã ghi trên sổ 18.458 ₫ (`1,1% × 1.678.000 ₫`, hợp đồng CTR-0342 đã hết hiệu lực); sổ còn ghi thiếu 6.712 ₫. Dừng 5 giây.
3. Khung **Đề xuất**: "Điều chỉnh sổ · 6.712 ₫".

**Làm nổi bật:** dòng lần 1 và lý do bị từ chối; hai số phí; "Điều chỉnh sổ". Không nói mô hình nhỏ chọn sai nguyên nhân: nó chọn đúng, và bị từ chối vì dẫn chiếu.

**Dấu kết luận:** SỬA SỔ.

**Lời đọc:** Tình huống bốn, do đội chọn: khi câu trả lời của ây-ai không đạt. Lần đầu, mô hình nhỏ dẫn chiếu những bản ghi không có trong hồ sơ, nên bị chặn. Mô hình lớn chạy lại và đạt. Kết luận: Mô-Mô thu phí đúng hợp đồng mới, còn sổ vẫn ghi theo hợp đồng cũ. Sửa sổ, không khiếu nại.

**Phụ đề:** Situation 4, the team's choice: when the AI's answer fails the checks. The small model first cited records that are not in the case, so it was stopped. The larger model ran again and passed. Conclusion: MoMo charged the fee of the new contract, and the books still use the old one. Correct the books, do not claim.

### C18 · MOTION · Kết quả AI trên cả tập dữ liệu

**Nhịp:** trước 0,5; sau 1,2

**Hình:** nền `#024A3F`, chữ trắng. Số lớn "141 trong 507", dòng "lần chạy AI bị bộ kiểm tra chặn; không câu nào tới người dùng". Hai dòng nhỏ: "89 lần dẫn chiếu bản ghi ngoài hồ sơ · 43 lần tự viết con số". Khi giọng đọc sang câu sau: số lớn "0 trong 320", dòng "đơn không có lỗi bị AI đề nghị đòi tiền". Dòng nhỏ cuối: "Câu trả lời đầu tiên khớp bộ quy tắc: 335 trên 360 (93,06%) · chi phí 10,75 USD cho 367 đơn". Nguồn ở góc: "docs/generated/agent-eval.md, agent-controls.md".

**Lời đọc:** Trên cả ba trăm sáu mươi bảy đơn ngoại lệ, một trăm bốn mươi mốt câu trả lời của ây-ai đã bị chặn, không câu nào tới người dùng. Đội còn thử ngược lại, với ba trăm hai mươi đơn không có lỗi: ây-ai không đòi nhầm đơn nào.

**Phụ đề:** Across all 367 exception orders, 141 AI answers were stopped, and none of them reached a user. The team also tested the other way round, on 320 orders with nothing wrong: the AI claimed on none of them.

### C19 · SCREEN · Chủ doanh nghiệp đồng ý, ngân hàng mới thấy

**Nhịp:** trước 1,4; sau 1,6

**Màn hình:**

1. (đăng nhập **Chủ doanh nghiệp, MCH-018** ngoài khung hình) **Phân tích kênh**, tab **Chia sẻ với ngân hàng**, bấm **Đồng ý chia sẻ: Tư vấn kênh thanh toán**, xác nhận trong hộp. Trạng thái "Đang chia sẻ".
2. (đăng nhập tài khoản ngân hàng, giữ tên tài khoản 0,5 giây) Trang **Doanh nghiệp**: danh sách có một doanh nghiệp, Organic Góc Bếp. Dừng 1,5 giây.
3. Mở doanh nghiệp đó: trang **Tóm tắt doanh nghiệp**, bốn số tổng và **Kết luận theo kênh**. Dừng 4 giây.

**Làm nổi bật:** nhãn "Đang chia sẻ"; dòng "Doanh nghiệp đã đồng ý chia sẻ ngày …"; bảng **Kết luận theo kênh**.

**Lời đọc:** Ngân hàng chỉ thấy dữ liệu khi chủ doanh nghiệp đồng ý. Đồng ý rồi, nhân viên Vê-pê-banh mới mở được bản tóm tắt: số liệu tổng và khuyến nghị từng kênh, không có đơn hàng, không có thông tin khách.

**Phụ đề:** The bank sees data only when the owner agrees. Only then can VPBank staff open the summary: totals and advice per channel, with no orders and no customer details.

### C20 · MOTION · Hai đơn, hai câu trả lời

**Nhịp:** trước 0,4; sau 2,0

**Hình:** nền trắng, hai dòng của C01 trở lại đúng vị trí cũ. Dấu **ĐÒI** đóng lên ORD-00047, dấu **CHỜ** đóng lên ORD-02186. Sau đó logo REVIA ở giữa, logo Hack4Biz và VPBank ở dưới, dòng "Hack4Biz · Vòng 2 · Đề 2 · 5 braincells" và "commit `{COMMIT}`" nhỏ.

**Lời đọc:** Đơn nào đòi, đơn nào chờ. Rê-vi-a trả lời, kèm bằng chứng.

**Phụ đề:** Which order to claim, which to leave waiting. REVIA answers, with the evidence.

## Chuẩn bị trước khi quay

1. **Đúng commit nộp.** Dùng worktree riêng: `git worktree add <thư mục> r2-submission`. Mã `git rev-list -n 1 r2-submission` thay cho `{COMMIT}` ở C03 và C20, và phải trùng mã ghi trên form nộp.
2. **Mỗi lần quay một bản sao kho mới**, vì script bấm duyệt và ghi vào kho: `sqlite3 <kho có kết quả AI> ".backup <thư mục tạm>/demo-take-N.sqlite3"`.
3. **Chạy app từ bản dựng chính thức.** API: `env -u ANTHROPIC_API_KEY MRA_SESSION_SECRET=<ngẫu nhiên> MRA_DATA_DIR=<thư mục dữ liệu BTC> MRA_DB_PATH=<bản sao> uv run --project backend mra serve --port <cổng API>`. Video chỉ đọc kết quả AI đã lưu, không gọi mô hình. Web: `npm --prefix frontend run build -- --outDir <thư mục dist>`, rồi một máy chủ tĩnh chuyển `/api` sang cổng API.
4. **Playwright:** Chromium, khung 1440 × 810, ghi 1920 × 1080, `locale: 'vi-VN'`, `timezoneId: 'Asia/Ho_Chi_Minh'`, `colorScheme: 'light'`. Mỗi lần quay một context mới.
5. **Chạy khô trước:** một lượt không ghi hình trên bản sao khác, kiểm tra từng chữ ở mục "Làm nổi bật" có trên màn hình. Chữ nào không có thì dừng, không quay.
6. **Dữ liệu cá nhân:** sản phẩm không nạp tên, số điện thoại, địa chỉ của người mua, nên không có gì phải che. Đồ họa chỉ dùng các con số trong bảng dưới đây.

## Kiểm tra sau khi quay

- Mã commit ở C03 và C20 trùng mã trên form nộp và trùng commit của bản dựng đã quay.
- Đủ bốn tình huống, màn Tổng quan, khuyến nghị kênh của MCH-018 và MCH-011, so sánh VPBank, sự đồng ý chia sẻ và màn của ngân hàng.
- Mọi con số trên màn hình và trong phụ đề trùng bảng "Nguồn của từng con số".
- Mỗi lời nói rơi vào lúc vùng được nhắc đang nổi bật.
- Không lộ đường dẫn máy cá nhân, thông báo hệ thống hay dữ liệu cá nhân.
- Tổng thời lượng không quá 4:55.

## Nguồn của từng con số

| Con số | Cảnh | Nguồn |
|---|---|---|
| ORD-00047: đặt 02/09/2026, giao 03/09/2026, 418.460 ₫; ORD-02186: đặt 21/11/2026, giao 22/11/2026, 120.990 ₫ | C01, C20 | Hồ sơ hai đơn, MCH-018 |
| 220 trong 451 | C02 | `docs/research/08-dataset-study.md`; BRD Phụ lục, bảng quan sát dữ liệu |
| `PRACTICE SET GATE: net 50 of 50, date 50 of 50` | C03 | `npm run check` |
| 1.853.890 ₫ | C04 | Tổng quan MCH-018, thẻ Thiếu hụt |
| 436.000 − 17.540 = 418.460 ₫; 14/09/2026, 15/09/2026 | C05, C08 | Hồ sơ ORD-00047, Tóm tắt, Bằng chứng, thư |
| Ba công cụ đã gọi | C06 | Kho kết quả AI, các bước của lần phân tích ORD-00047 |
| 11 phép kiểm tra; 10/10 áp dụng | C07 | `backend/src/mra/guard/checker.py`; Phân tích AI của ORD-00047 |
| 120.990 ₫; 02/12/2026, 03/12/2026, rà soát 04/12/2026 | C09 | Các khoản phải thu MCH-018, dòng ORD-02186 |
| 28,75%; 92.570 ₫; 5.139 ₫; 0,3% | C10 | Khuyến nghị MCH-018, thẻ Website, MerchantQR |
| 10.435.640 + 253.601 − 830.000 + 1.511.869 + 1.853.890 = 13.225.000; 80.000.000 ₫ | C11 | Doanh thu theo kỳ MCH-018 |
| 734.000 ₫, 08/09/2026 | C12 | Hồ sơ ORD-00186, MCH-036 |
| 931.000 ₫ hai lần; hoàn 931.000 ₫ | C13, C14 | Hồ sơ ORD-00373, Bằng chứng và Tóm tắt |
| 23,53% | C16 | Khuyến nghị MCH-011, thẻ Website |
| 7 dẫn chiếu; 25.170 ₫, 18.458 ₫, 6.712 ₫; CTR-0343, CTR-0342 | C17 | Hồ sơ ORD-02095, Phân tích AI |
| 141 trong 507; 89; 43; 335 trên 360 = 93,06%; 10,75 USD; 367 | C18 | `docs/generated/agent-eval.md` |
| 0 trong 320 | C18 | `docs/generated/agent-controls.md` |
