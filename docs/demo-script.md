# Kịch bản sản xuất video demo REVIA

Bản này thay kịch bản quay tay trước đây. Video gồm ba phần ghép lại:

- **Giọng đọc AI** tiếng Việt (Microsoft `vi-VN-HoaiMyNeural`, tốc độ +5%), kèm **phụ đề tiếng Anh**.
- **Màn hình sản phẩm** do một script Playwright tự bấm trên app thật, không có người thao tác.
- **Đồ họa chuyển động** (MOTION) cho mở đầu, thẻ commit, chú thích và phần kết, chiếm 25,6% thời lượng (74,5 trên 291 giây), chưa kể các thẻ và chú thích đè lên màn hình.

Tổng thời lượng: **4:51,0**. Mỗi khoảng thời gian dưới đây lấy từ độ dài file giọng đọc đã đo, cộng thời gian thao tác trên màn hình.

## Đề bài yêu cầu gì, video đáp ứng ở đâu

| Yêu cầu (đề bài mục 7 và mục 8, dòng 11) | Cảnh |
|---|---|
| Dài 3 đến 5 phút | Cả video: 4:51,0 |
| Sản phẩm thật chạy từ đúng commit nộp, có nêu mã commit | C03: thẻ `{COMMIT}` đè lên app đang chạy |
| ORD-00047 (MCH-018): tiền có rủi ro | C05 đến C08 |
| ORD-00373 (MCH-011): tiền của khách, có phê duyệt | C13 đến C15 |
| ORD-02186 (MCH-018): không mất tiền, không truy thu | C09 |
| ORD-02095 (MCH-030): tình huống đội chọn | C17 |
| Màn của doanh nghiệp, khuyến nghị kênh MCH-018 và MCH-011, kèm phương án VPBank | C04, C09, C10, C11, C16 |
| Năm nỗi khó ở C01 đều có trên sản phẩm | Chốt kỳ C11; chờ tiền về C05, C09; khớp đơn C12; khoản trừ C17; đảo chiều: C13 đến C15 chỉ là hoàn tiền cho khách bị trừ hai lần, video không có đơn hủy hay đơn trả |
| Che dữ liệu cá nhân của người mua | Sản phẩm không nạp tên, số điện thoại, địa chỉ của người mua; C04 có dòng chú thích nói điều này |

Tiêu chí chấm có một dòng riêng cho AI: *"Meaningful AI: value beyond data retrieval, static reports or rephrasing a mismatch report, with reliable, transparent outputs and handling of wrong or harmful ones."* Video trả lời dòng này ở C06 (AI tự điều tra bằng công cụ chỉ đọc, cân giả thuyết, dẫn chiếu bản ghi), C07 (bộ kiểm tra), C17 (câu trả lời sai bị chặn và được chạy lại bằng mô hình lớn hơn) và C18 (số liệu trên cả 367 đơn ngoại lệ, kể cả 34 đơn hiện văn bản của bộ quy tắc).

## AI nằm ở đâu, làm gì

| Phần | Ai làm | Thấy ở đâu trong video |
|---|---|---|
| Tính số tiền phải thu, ngày thu, chênh lệch, phân loại từng đơn, gắn khoản chuyển khoản vào đơn | Bộ quy tắc (code, không dùng AI) | C04, C05 (Tóm tắt), C09, C11, C12 |
| Điều tra từng đơn ngoại lệ: tự chọn trong 6 công cụ chỉ đọc để mở hồ sơ, nêu giả thuyết, cân bằng chứng ủng hộ và phản bác, chọn nguyên nhân, viết giải thích | AI: Claude Haiku 5.5 trước; Claude Opus 5.5 khi câu trả lời đầu chưa đạt | C06, C12, C17 (tab **Phân tích AI**) |
| Kiểm tra câu trả lời của AI trước khi hiện: 11 phép (C1 đến C11), như tham chiếu có thật, mọi con số có dẫn chiếu, thao tác đúng chính sách | Bộ kiểm tra (code) | C07 (mục **Kiểm tra của bộ quy tắc**), C17 |
| Khi AI vẫn chưa đạt sau lần chạy lại: hiện văn bản của bộ quy tắc thay lời AI | Code | C18 (34 đơn) |
| Lập đề xuất và số tiền đề xuất | Bộ quy tắc; người có tên duyệt | C08, C12, C13, C14 |
| Gửi ra ngoài, hoàn tiền, sửa sổ | Con người, ngoài REVIA; REVIA chỉ ghi nhận | C08, C15 |
| Khuyến nghị kênh và so sánh VPBank | Bộ quy tắc (nhãn **Chỉ bộ quy tắc**) | C10, C16 |

AI không tự viết con số và không thực hiện thao tác nào. Mọi số tiền do bộ quy tắc tính.

## Giọng đọc

**Giọng:** `vi-VN-HoaiMyNeural`, `--rate=+5%`. Lệnh cho từng cảnh:

```bash
uvx edge-tts --voice vi-VN-HoaiMyNeural --rate=+5% --text "<lời đọc của cảnh>" --write-media vo/<cảnh>.mp3
```

Đã thử `vi-VN-NamMinhNeural` (giọng nam) trên cùng lời; xem mục "Kiểm tra giọng" ở cuối.

**Cách viết lời đọc.** Lời đọc viết số bằng chữ và phiên âm tên riêng để giọng đọc không đọc sai. Phụ đề viết bình thường. Quy ước dùng thống nhất cả video:

| Trên màn hình, phụ đề | Lời đọc viết là | Lý do (kiểm tra bằng cách nhận dạng lại giọng đọc) |
|---|---|---|
| REVIA | Rê-vi-a | Viết nguyên chữ bị nhận lại thành "RVIA"; cách phiên âm nhận lại thành "Revia" |
| AI | ây-ai | Cả hai cách viết đều nhận lại thành "AI"; dùng một cách cho thống nhất |
| COD | thu hộ | Viết nguyên chữ bị nhận lại thành "Quốc" |
| VPBank | Vê-pê-banh | Cả hai cách viết đều nhận lại gần đúng ("VP Bank") |
| VNPAY | Vê-en-pây | Cả hai cách viết đều nhận lại gần đúng ("VNP") |
| VietQR | mã Việt-kiu-a | Viết nguyên chữ bị nhận lại thành "vỷ cơ"; cách phiên âm vẫn chưa chắc, nên thêm "mã" để người nghe hiểu; cần nghe lại |
| MoMo | Mô-Mô | Viết nguyên chữ bị nhận lại thành "Mà mờ" |
| Shopee, TikTok Shop | hai sàn thương mại điện tử | Cả hai cách viết đều bị đọc méo, nên lời đọc không nêu tên; phụ đề và màn hình có tên |
| MCH-018, MCH-011 | doanh nghiệp mười tám, doanh nghiệp mười một | Mã có gạch và số 0 đầu khó đọc |
| ORD-00047 | đơn bốn mươi bảy | Như trên |
| 1.853.890 ₫ | một triệu tám trăm năm mươi ba nghìn tám trăm chín mươi đồng | Mọi số tiền viết bằng chữ như vậy |
| USD 10,75 | mười phẩy bảy mươi lăm đô la Mỹ | Nhận dạng lại đúng "10,75 USD" |
| Mã commit | không đọc, chỉ hiện trên thẻ | 40 ký tự thập lục phân không đọc được tự nhiên |

Phụ đề tiếng Anh ghi tiền theo dạng `VND 1,853,890`.

## Bố cục thời gian

"Giọng" là độ dài file giọng đọc đã đo (`vi-VN-HoaiMyNeural`, +5%). Phần còn lại của mỗi cảnh là khoảng dẫn vào và khoảng nghỉ sau lời (0,5 giây trước và 1 giây sau), trừ: C01 có 1,5 giây logo trước lời; C04, C13, C14, C17 thêm thời gian đăng nhập hoặc đăng xuất; ở C12 việc đăng nhập nằm ngoài khung hình; C19 giữ thẻ kết 3 giây. Thời gian thao tác đo ở lượt khô đều ngắn hơn lời đọc của cảnh, trừ C14 (6,7 giây thao tác, gồm đăng xuất và đăng nhập Kế toán, so với 5,59 giây lời).

| Cảnh | Thời gian | Dài | Giọng | Loại | Nội dung |
|---|---|---|---|---|---|
| C01 | 0:00,0–0:23,0 | 23,0 | 20,45 | MOTION | Logo; năm nỗi khó của doanh nghiệp |
| C02 | 0:23,0–0:36,5 | 13,5 | 11,74 | MOTION | Vấn đề; REVIA là gì |
| C03 | 0:36,5–0:48,5 | 12,0 | 10,13 | SCREEN + thẻ | Trang đăng nhập; thẻ commit và dòng kiểm tra bộ mẫu |
| C04 | 0:48,5–0:57,5 | 9,0 | 6,74 | SCREEN | MCH-018 đăng nhập, Tổng quan |
| C05 | 0:57,5–1:13,5 | 16,0 | 14,42 | SCREEN | Tình huống 1: ORD-00047, Tóm tắt |
| C06 | 1:13,5–1:30,5 | 17,0 | 15,41 | SCREEN | ORD-00047, Phân tích AI, giả thuyết |
| C07 | 1:30,5–1:41,0 | 10,5 | 8,86 | SCREEN | ORD-00047, Kiểm tra của bộ quy tắc |
| C08 | 1:41,0–1:54,5 | 13,5 | 11,62 | SCREEN | ORD-00047, duyệt, xác nhận đã gửi |
| C09 | 1:54,5–2:11,0 | 16,5 | 14,98 | SCREEN | Tình huống 3: Các khoản phải thu, ORD-02186 |
| C10 | 2:11,0–2:31,5 | 20,5 | 18,94 | SCREEN | Khuyến nghị kênh MCH-018, so sánh VPBank |
| C11 | 2:31,5–2:44,5 | 13,0 | 11,06 | SCREEN | Doanh thu theo kỳ MCH-018 |
| C12 | 2:44,5–2:57,5 | 13,0 | 11,50 | SCREEN | Khớp đơn: MCH-036, ORD-00186, tiền chuyển khoản không ghi đơn |
| C13 | 2:57,5–3:20,0 | 22,5 | 19,63 | SCREEN | Tình huống 2: MCH-011, ORD-00373 |
| C14 | 3:20,0–3:29,0 | 9,0 | 5,59 | SCREEN | Hai người duyệt |
| C15 | 3:29,0–3:40,5 | 11,5 | 9,86 | SCREEN | Xuất hồ sơ, đã gửi, bốn phần việc hoàn trả |
| C16 | 3:40,5–3:48,0 | 7,5 | 5,93 | SCREEN | Khuyến nghị kênh MCH-011 |
| C17 | 3:48,0–4:13,0 | 25,0 | 22,06 | SCREEN + chú thích | Tình huống 4: MCH-030, ORD-02095, chạy lại bằng mô hình lớn |
| C18 | 4:13,0–4:32,5 | 19,5 | 17,83 | MOTION | Kết quả AI trên 367 đơn ngoại lệ |
| C19 | 4:32,5–4:51,0 | 18,5 | 15,07 | MOTION | Nguyên tắc; lợi ích; thẻ kết |
| | **Tổng** | **291,0** | **251,82** | | MOTION 74,5 giây (25,6%): C01, C02, C18, C19 |

## Cảnh chi tiết

Quy ước cho script Playwright:

- `BASE` là địa chỉ app, ví dụ `http://127.0.0.1:8100`. Tên nút, tab, vùng dưới đây là tên truy cập (accessible name) đã đọc trên app chạy thật; dùng `getByRole(...)` với đúng tên đó.
- **Chờ chữ, không chờ giờ.** Số liệu tải sau tiêu đề trang, nên trước mỗi lần dừng hãy chờ con số cần thấy, ví dụ `await page.getByText('1.853.890 ₫').first().waitFor()`.
- "Dừng N giây" là thời gian giữ màn hình đứng yên để người xem đọc. Ghi lại thời điểm bắt đầu mỗi cảnh (`console.log('C05', Date.now())`) để người dựng khớp giọng đọc.
- Hộp chú thích và phóng to do người dựng thêm khi ghép, theo vùng ghi ở cột "Làm nổi bật". Màu khung chú thích: xanh REVIA `#024A3F`, nền chữ `#F3F7EC`.

### C01 · 0:00,0–0:23,0 · MOTION · Năm nỗi khó

**Hình:** nền trắng `#FFFFFF`. 0:00–0:01,5 logo REVIA (`docs/brand/revia-horizontal.svg`) ở giữa; dưới cùng, nhỏ: logo Hack4Biz và VPBank (`docs/brd/export/assets/hack4biz.png`, `vpbank.png`) với dòng "Hack4Biz · Vòng 2 · Đề 2: AI Merchant Revenue Assurance Agent · Nhà tài trợ VPBank". Logo REVIA thu nhỏ lên góc trên trái. Năm dòng hiện lần lượt, mỗi dòng khi giọng đọc tới, số thứ tự trong ô tròn xanh `#024A3F`, chữ `#14201A`, phông Lexend cho tiêu đề và Inter cho chữ thường (phông của app):

1. **Chốt kỳ.** Không dựng lại được doanh thu để kê khai.
2. **Chờ tiền về.** Tiền nằm ở hãng vận chuyển, sàn, ví; quá hạn không ai báo.
3. **Khớp đơn.** Tiền về mà không biết của đơn nào.
4. **Khoản trừ.** Phí bị trừ trước khi chuyển tiền, không ai kiểm.
5. **Đảo chiều.** Đơn hủy, đơn trả bị đóng khi tiền và sổ chưa xong.

**Lời đọc:** Bán trên nhiều kênh, cửa hàng gặp năm nỗi khó về tiền. Cuối kỳ không dựng lại được doanh thu để kê khai. Tiền nằm ở hãng vận chuyển hay ví điện tử, quá hạn không ai báo. Tiền về mà không biết của đơn nào. Phí bị trừ mà không ai kiểm. Đơn hủy, đơn trả bị đóng khi tiền và sổ chưa xong.

**Phụ đề:** Selling on many channels, a shop faces five money problems. At period end, it cannot rebuild the revenue it must declare. Money sits with carriers or e-wallets, and nobody flags it when overdue. Money arrives without saying which order it is for. Fees are deducted and nobody checks them. Cancellations and returns are closed before the money and the books are settled.

### C02 · 0:23,0–0:36,5 · MOTION · Vấn đề và REVIA là gì

**Hình:** năm dòng của C01 thu lại thành một hàng năm ô nhỏ. Hiện câu: "Kế toán thấy chênh lệch, nhưng nên **đòi**, **hoàn tiền**, **sửa sổ** hay **chờ**?" (bốn từ in đậm hiện lần lượt). Sau đó logo REVIA ở giữa, dòng "Trợ lý đảm bảo doanh thu", và ba ô ngang nối bằng mũi tên:

| Bộ quy tắc | AI | Con người |
|---|---|---|
| Tính từng đồng | Điều tra nguyên nhân | Duyệt mọi việc |

**Lời đọc:** Kế toán thấy chênh lệch nhưng không biết nên đòi, hoàn tiền, sửa sổ hay chờ. Rê-vi-a là trợ lý đảm bảo doanh thu: bộ quy tắc tính từng đồng, ây-ai điều tra nguyên nhân, con người duyệt.

**Phụ đề:** The bookkeeper sees a difference but cannot tell whether to claim, refund, correct the books or wait. REVIA is a revenue assurance assistant: rules compute every dong, AI investigates the cause, people approve.

### C03 · 0:36,5–0:48,5 · SCREEN + thẻ · Sản phẩm thật, đúng commit

**Màn hình:** `page.goto(BASE + '/sign-in')`. Trang **Đăng nhập** đứng yên cả cảnh.

**Thẻ đè (MOTION, nửa dưới màn hình, nền `#024A3F`, chữ trắng):**

- "Sản phẩm thật · commit `{COMMIT}` · tag `r2-submission`" (mã commit đủ 40 ký tự, phông đơn cách; người dựng thay `{COMMIT}` bằng kết quả `git rev-list -n 1 r2-submission`).
- "Dữ liệu của BTC · ngày chốt số liệu 02/12/2026"
- Dòng phông đơn cách, hiện như dòng lệnh: `PRACTICE SET GATE: net 50 of 50, date 50 of 50`

**Lời đọc:** Video được quay tự động trên sản phẩm thật, từ đúng phiên bản nộp bài. Trên năm mươi đơn mẫu, bộ quy tắc tính đúng cả năm mươi, về số tiền lẫn ngày tiền về.

**Phụ đề:** This video was recorded automatically on the real product, from the exact submitted version. On the 50 practice orders, the rules get all 50 right, on amount and on payout date.

### C04 · 0:48,5–0:57,5 · SCREEN · Màn của doanh nghiệp MCH-018

**Màn hình:**

1. Ô **Tìm tài khoản** (`getByRole('searchbox', { name: 'Tìm tài khoản' })`): gõ `MCH-018` từng ký tự (`pressSequentially`, 80 ms mỗi ký tự).
2. Bấm nút **Đăng nhập: Chủ doanh nghiệp, MCH-018**. App mở `/merchants/MCH-018/overview`, tiêu đề **Tổng quan đối soát**, dòng "Organic Góc Bếp · Dữ liệu đến 02/12/2026".
3. Chờ chữ `1.853.890 ₫`. Dừng 4 giây.

**Làm nổi bật:** khung quanh thẻ **Thiếu hụt** (1.853.890 ₫, "Đã quá hạn thanh toán theo hợp đồng"), rồi khung quanh vùng **Lịch thu tiền dự kiến**. Dòng chú thích nhỏ ở góc dưới (không đọc): "Dữ liệu cá nhân của người mua không được nạp vào sản phẩm."

**Lời đọc:** Chủ doanh nghiệp mười tám thấy ngay một triệu tám trăm năm mươi ba nghìn tám trăm chín mươi đồng đã quá hạn, cùng lịch tiền về từng ngày.

**Phụ đề:** The owner of merchant MCH-018 sees at once VND 1,853,890 overdue, and the expected payouts day by day.

### C05 · 0:57,5–1:13,5 · SCREEN · Tình huống 1: tiền có rủi ro, ORD-00047

**Thẻ góc (MOTION, 3 giây đầu cảnh):** "Tình huống 1 · Tiền có rủi ro · ORD-00047 · MCH-018".

**Màn hình:**

1. Thanh bên: bấm **Việc cần làm** (tên truy cập có số đếm, dùng `{ name: /Việc cần làm/ }`). Bảng hiện 8 việc.
2. Bấm liên kết **ORD-00047** (dòng "Thiếu hụt · COD đã thu nhưng chưa nộp về · 418.460 ₫").
3. Trang **Hồ sơ đơn ORD-00047**, tab **Tóm tắt** đang chọn. Dòng đầu: "Thiếu hụt · Website · Nhà cung cấp J&T Express · Đặt lúc 02/09/2026 11:05".
4. Cuộn chậm (600 ms) tới **Mốc thời gian**. Dừng 3 giây.

**Làm nổi bật:** bảng **Đối chiếu số tiền** (Phải thu theo hợp đồng 418.460 ₫, Đã thu 0 ₫, Thiếu hụt 418.460 ₫); trong **Mốc thời gian**, dòng "14/09/2026 Ngày thu dự kiến" và "15/09/2026 Hạn thanh toán, đã gồm ngày ân hạn".

**Lời đọc:** Tình huống một: tiền có rủi ro. Đơn bốn mươi bảy đã giao, hãng vận chuyển đã thu tiền của khách nhưng chưa chuyển về, và hạn theo hợp đồng đã qua. Số phải thu, bốn trăm mười tám nghìn bốn trăm sáu mươi đồng, do bộ quy tắc tính.

**Phụ đề:** Situation 1: money at risk. Order ORD-00047 was delivered; the carrier collected the customer's cash but has not paid it over, and the contract date has passed. The amount owed, VND 418,460, is computed by the rules.

### C06 · 1:13,5–1:30,5 · SCREEN · Phần AI làm

**Màn hình:**

1. Bấm tab **Phân tích AI**. Vùng **Kết luận** hiện: "Cùng kết luận với bộ quy tắc", "Độ tin cậy: Cao", đoạn giải thích, dòng "Mô hình claude-haiku-5-5 · Hoàn tất lúc 17/12/2026 06:19". Dừng 3 giây.
2. Cuộn tới tiêu đề **Giả thuyết**: giả thuyết "Được ủng hộ" với bảng **Bằng chứng ủng hộ** (SHP-000003 · Số tiền thu hộ · 436.000 ₫; SHP-000003 · Tình trạng nộp tiền thu hộ · Đang chờ; ORD-00047 · Giao hàng lúc · 03/09/2026 15:05). Dừng 3 giây.
3. Bấm nút **Xem 2 giả thuyết bị bác bỏ**. Hai giả thuyết "Bị bác bỏ" mở ra, mỗi cái có bảng **Bằng chứng phản bác**. Dừng 3 giây.

**Làm nổi bật:** cột **Bản ghi** của bảng bằng chứng (mã bản ghi thật); nhãn "Bị bác bỏ". Thẻ nhỏ (MOTION) cạnh bảng: "6 công cụ chỉ đọc · đơn này AI gọi `get_order_dossier`".

**Lời đọc:** Đây là phần ây-ai làm. Nó không chép lại báo cáo. Nó tự chọn trong sáu công cụ chỉ đọc để mở hồ sơ, đặt giả thuyết, cân bằng chứng ủng hộ và phản bác, rồi bác bỏ hai giả thuyết. Mỗi con số đều trỏ về một bản ghi thật.

**Phụ đề:** This is what the AI does. It does not rephrase the report. It picks from six read-only tools to open the case, sets hypotheses, weighs evidence for and against, and rejects two of them. Every figure points to a real record.

### C07 · 1:30,5–1:41,0 · SCREEN · Bộ kiểm tra

**Màn hình:**

1. Bấm nút **Xem từng kiểm tra**. Cuộn để tiêu đề **Kiểm tra của bộ quy tắc** nằm ở đầu màn hình: "Đạt 10/10 kiểm tra áp dụng · 1 không áp dụng" và danh sách C1 đến C11. Dừng 4 giây.

**Làm nổi bật:** dòng "Đạt 10/10 kiểm tra áp dụng · 1 không áp dụng"; hai dòng "Mọi dẫn chiếu đều có trong hồ sơ của lần phân tích này C2" và "Mọi con số đều có dẫn chiếu C3".

**Lời đọc:** Câu trả lời phải qua mười một phép kiểm tra trước khi hiện ra, như tham chiếu có thật và không tự viết con số. Đơn này đạt cả mười phép áp dụng.

**Phụ đề:** The answer must pass eleven checks before it is shown, such as real references and no figures written by the model. This case passes all ten that apply.

### C08 · 1:41,0–1:54,5 · SCREEN · Duyệt và xác nhận đã gửi

**Màn hình:**

1. Khung **Đề xuất** bên phải (`getByRole('complementary', { name: 'Đề xuất' })`): "Khiếu nại hãng vận chuyển · J&T Express · Số tiền đề xuất 418.460 ₫ · Cần một người phê duyệt. · Chờ duyệt". Bấm **Duyệt**.
2. Hộp **Duyệt đề xuất này?** ("Thao tác duyệt không gửi nội dung nào ra ngoài. Bạn chịu trách nhiệm về quyết định này."). Dừng 1 giây, bấm **Xác nhận duyệt**. Khung chuyển sang "Đã duyệt", hiện nút **Xuất hồ sơ**.
3. Bấm tab **Đề xuất**. Vùng **Tiến trình hồ sơ**: Nháp → Chờ duyệt → Đã duyệt → Đã gửi → Đã đóng.
4. Bấm **Xác nhận đã gửi**. Hộp **Xác nhận đã gửi hồ sơ?** ("REVIA không gửi gì ra ngoài. Bạn xác nhận chính bạn đã gửi hồ sơ cho bên nhận."). Bấm **Xác nhận đã gửi** trong hộp.
5. Thanh bước chuyển sang **Đã gửi**. Dừng 3 giây.

**Làm nổi bật:** câu trong hộp xác nhận "REVIA không gửi gì ra ngoài"; dòng dưới thanh bước "Hồ sơ đòi tiền tự đóng khi sao kê có khoản ghi có đúng số tiền, từ đúng bên trả, sau ngày gửi. Người duyệt cũng có thể đóng kèm lý do."

**Lời đọc:** Một người có tên duyệt khiếu nại. Rê-vi-a không tự gửi gì ra ngoài: người dùng tự gửi rồi xác nhận. Hồ sơ tự đóng khi sao kê có đúng khoản tiền, từ đúng bên trả.

**Phụ đề:** A named person approves the claim. REVIA sends nothing itself: the user sends it, then confirms. The case closes by itself when the bank statement shows the exact amount from the right payer.

### C09 · 1:54,5–2:11,0 · SCREEN · Tình huống 3: không mất tiền, không truy thu, ORD-02186

**Thẻ góc (MOTION, 3 giây):** "Tình huống 3 · Không mất tiền, không truy thu · ORD-02186 · MCH-018".

**Màn hình:**

1. Thanh bên: bấm **Các khoản phải thu**. Trang **Các khoản phải thu**: ba thẻ **Tổng phải thu** 3.365.759 ₫ (13 đơn), **Phải thu chưa đến hạn** 1.511.869 ₫ (6 đơn), **Phải thu quá hạn** 1.853.890 ₫ (7 đơn); vùng **Ai đang giữ tiền của bạn**. Dừng 3 giây.
2. Cuộn tới bảng **Các khoản phải thu**, rê chuột lên dòng `ORD-02186`: "Chưa đến hạn · Website · Giao Hàng Tiết Kiệm · 120.990 ₫ · 02/12/2026 · 03/12/2026 Rà soát 04/12/2026". Dừng 3 giây.

**Làm nổi bật:** trong **Ai đang giữ tiền của bạn**, dòng "J&T Express · Hãng vận chuyển" với 418.460 ₫ ở cột "Quá hạn 61 – 90 ngày"; dòng `ORD-02186` và ô "03/12/2026 Rà soát 04/12/2026".

**Lời đọc:** Tình huống ba: không mất tiền, không truy thu. Màn phải thu cho biết ai đang giữ tiền và quá hạn bao lâu. Đơn hai nghìn một trăm tám mươi sáu chưa có tiền nhưng còn trong hạn, nên Rê-vi-a không đòi, không chạy ây-ai, chỉ hẹn ngày rà soát lại.

**Phụ đề:** Situation 3: no loss, no chase. The receivables screen shows who holds the money and how long it is overdue. Order ORD-02186 has no money yet but is still within its due date, so REVIA does not chase, does not run the AI, and sets a date to look again.

### C10 · 2:11,0–2:31,5 · SCREEN · Khuyến nghị kênh MCH-018 và phương án VPBank

**Màn hình:**

1. Thanh bên: bấm **Phân tích kênh**, rồi tab **Khuyến nghị**. Dòng đầu: nhãn **Chỉ bộ quy tắc**, "Tạo ngày 02/12/2026". Ba thẻ: **POS** "Giữ nguyên", **Website** "Đổi nhà cung cấp", **Cả doanh nghiệp** "Tách tài khoản kinh doanh". Dừng 3 giây.
2. Trong thẻ **Website** (`getByRole('article', { name: 'Website' })`), bấm **So sánh tham khảo với VPBank · 5 dịch vụ**. Cuộn tới vùng **MerchantQR** có dòng "Loại thanh toán: VietQR": "VPBank có chi phí cao hơn lựa chọn hiện tại"; Chi phí theo hợp đồng hiện tại 92.570 ₫; Mức phí VPBank 0,3% chưa gồm VAT; Phí VPBank cho các đơn này 5.139 ₫. Dừng 3 giây.
3. Cuộn tới thẻ **Cả doanh nghiệp**: "Mở tài khoản riêng cho hoạt động kinh doanh. Trong kỳ, tài khoản nhận tiền bán hàng có 80.000.000 ₫ tiền chủ nạp vào…". Dừng 2 giây.

**Làm nổi bật:** nhãn **Chỉ bộ quy tắc**; trong thẻ Website: "Thu hộ COD chiếm 28,75% doanh thu gộp của kênh", "Đổi Giao Hàng Nhanh, Giao Hàng Tiết Kiệm, J&T Express sang VietQR"; câu "Chỉ để tham khảo: đây không phải lời chào bán hay cam kết của VPBank, và REVIA không gửi dữ liệu nào cho ngân hàng."; dòng "VPBank có chi phí cao hơn lựa chọn hiện tại".

**Lời đọc:** Khuyến nghị kênh do bộ quy tắc lập. Ở kênh website, tiền thu hộ chiếm hai mươi tám phẩy bảy mươi lăm phần trăm doanh thu, chỉ được bảo vệ bằng hợp đồng. Rê-vi-a khuyên chuyển sang trả trước qua mã Việt-kiu-a, đặt cạnh dịch vụ của Vê-pê-banh, kể cả khi Vê-pê-banh đắt hơn. Cả doanh nghiệp: tách tài khoản kinh doanh.

**Phụ đề:** Channel advice is made by the rules. On the website, cash on delivery is 28.75% of revenue, protected only by a contract. REVIA advises moving to prepayment by VietQR, set beside VPBank's service, even where VPBank costs more. For the whole business: a separate business account.

### C11 · 2:31,5–2:44,5 · SCREEN · Doanh thu theo kỳ

**Màn hình:**

1. Thanh bên: bấm **Doanh thu theo kỳ**. Tiêu đề **Doanh thu theo kỳ**, vùng "Đối chiếu từ tiền đã nhận đến doanh thu · Kỳ dữ liệu 01/09/2026 – 02/12/2026". Chờ chữ `13.225.000 ₫`. Dừng 4 giây.
2. Cuộn tới phần **Khoản ghi có ngoài bán hàng**, để thấy dòng "15/09/2026 · BNK-000865 · Tiền chủ cửa hàng chuyển vào · Đã phân loại · 80.000.000 ₫". Dừng 3 giây.

**Làm nổi bật:** cột **Tất cả kênh**: Tiền bán hàng đã nhận 10.435.640 ₫; Phí thanh toán 253.601 ₫; Phí vận chuyển người mua trả -830.000 ₫; Tiền đang về, chưa đến hạn 1.511.869 ₫; Thiếu hụt chưa xử lý 1.853.890 ₫; **Doanh thu bán hàng của kỳ 13.225.000 ₫**. Thẻ phép cộng (MOTION) cạnh bảng: "10.435.640 + 253.601 − 830.000 + 1.511.869 + 1.853.890 = 13.225.000". Sau đó khung quanh dòng 80.000.000 ₫.

**Lời đọc:** Cuối kỳ, Rê-vi-a dựng lại doanh thu từ tiền đã nhận, ra mười ba triệu hai trăm hai mươi lăm nghìn đồng. Tám mươi triệu đồng chủ cửa hàng tự nạp vào được tách riêng, không tính là doanh thu.

**Phụ đề:** At period end, REVIA rebuilds revenue from the money received: VND 13,225,000. The owner's own VND 80,000,000 top-up is kept apart and not counted as revenue.

### C12 · 2:44,5–2:57,5 · SCREEN · Khớp đơn: tiền chuyển khoản không ghi đơn nào, ORD-00186 (MCH-036)

**Thẻ góc (MOTION, 3 giây):** "Khớp đơn · Tiền về mà không biết của đơn nào · ORD-00186 · MCH-036".

**Màn hình:**

1. Ngoài khung hình (người dựng cắt, nối bằng chuyển cảnh 0,5 giây): đăng xuất khỏi MCH-018 (nút tài khoản `{ name: /Organic Góc Bếp/ }` → mục **Đăng xuất** → trong hộp bấm **Đăng xuất**), gõ `MCH-036`, bấm **Đăng nhập: Chủ doanh nghiệp, MCH-036**.
2. Thanh bên: bấm **Việc cần làm** (dòng "Đồ Chơi Gỗ Nhỏ · Dữ liệu đến 02/12/2026"), bấm liên kết **ORD-00186** (dòng "Sai lệch sổ sách"). Trang **Hồ sơ đơn ORD-00186**, tab **Tóm tắt**: "Sai lệch sổ sách · POS · Đặt lúc 08/09/2026 10:27". Chờ chữ `Báo có chưa gắn được vào đơn`. Dừng 2 giây.
3. Bấm tab **Phân tích AI**. Chờ chữ `ứng viên duy nhất`, cuộn tới đoạn **Giả thuyết**. Dừng 3 giây.
4. Khung bên phải **Đề xuất**: "Ghi nhận khoản thu · Số tiền đề xuất 734.000 ₫ · Thao tác này làm thay đổi sổ sách, nên cần hai người phê duyệt có tên. · Chờ duyệt". Bấm **Duyệt**; trong hộp **Duyệt đề xuất này?** bấm **Xác nhận duyệt**. Khung hiện "Chờ người duyệt thứ hai", dòng tên người duyệt "Owner MCH-036 · Chủ doanh nghiệp · <ngày giờ>" và "Bạn đã duyệt. Cần người phê duyệt thứ hai." Dừng 1,5 giây.

**Làm nổi bật:** ở Tóm tắt: "Nguyên nhân: Báo có chưa gắn được vào đơn", "Lý do chưa có số liệu: Chưa ghi nhận thu tiền", "Có thanh toán nhưng chưa có giao dịch ghi nhận thu tiền thành công." Ở Phân tích AI: "khách đã chuyển 734.000 ₫ vào ngân hàng ngày 08/09/2026", "thanh toán PAY-000183 vẫn ở trạng thái chờ và công nợ mở vẫn là 734.000 ₫", và câu "Nội dung chuyển khoản không được ghi nhận là có nêu mã đơn, nên việc gắn đơn dựa trên số tiền, thời điểm và việc đây là ứng viên duy nhất." Ở khung Đề xuất: "Ghi nhận khoản thu 734.000 ₫" và dòng tên người duyệt. Không phóng to bảng **Bằng chứng ủng hộ** (xem mục (g) của danh sách kiểm).

**Vì sao là ứng viên duy nhất (cho người dựng, không đọc):** bộ quy tắc gắn một khoản khách chuyển vào một đơn chờ chuyển khoản khi cùng số tiền và ngày ghi có từ 0 đến 3 ngày sau lúc tạo thanh toán, và chỉ khi đơn đó và khoản đó là ứng viên duy nhất của nhau (`backend/src/mra/core/bank_lines.py`, `_match_transfers`; `core/params.py`, `transfer_match_window_days` = 3). Bộ quy tắc không đọc nội dung chuyển khoản. Ở đơn này khoản BNK-001779 734.000 ₫ ghi có ngày 08/09/2026, cùng ngày đặt đơn. Lần phân tích AI dùng ba công cụ chỉ đọc: `get_order_dossier`, `list_unlinked_bank_lines`, `search_orders`.

**Lời đọc:** Tiền chuyển khoản không ghi đơn nào. Đơn vẫn chờ, dù bảy trăm ba mươi tư nghìn đồng đã về cùng ngày. Rê-vi-a gắn vì chỉ một khoản khớp số tiền và ngày; người có tên duyệt.

**Phụ đề:** The transfer names no order. The order still shows pending, though VND 734,000 arrived the same day. REVIA ties them because only one credit fits the amount and the date; a named person approves.

### C13 · 2:57,5–3:20,0 · SCREEN · Tình huống 2: tiền của khách, ORD-00373 (MCH-011)

**Thẻ góc (MOTION, 3 giây):** "Tình huống 2 · Tiền của khách · ORD-00373 · MCH-011".

**Màn hình:**

1. Đăng xuất: bấm nút tài khoản ở cuối thanh bên (`{ name: /Đồ Chơi Gỗ Nhỏ/ }`), chọn mục **Đăng xuất**, trong hộp **Đăng xuất khỏi REVIA?** bấm **Đăng xuất**. Người dựng có thể cắt đoạn này bằng chuyển cảnh 0,5 giây.
2. Ô **Tìm tài khoản**: gõ `MCH-011`; bấm **Đăng nhập: Chủ doanh nghiệp, MCH-011**.
3. Thanh bên: **Việc cần làm** → liên kết **ORD-00373**. Trang **Hồ sơ đơn ORD-00373**: "Thu thừa · Website · Nhà cung cấp VNPAY", tab **Tóm tắt**. Dừng 4 giây.
4. Bấm tab **Đề xuất**, cuộn tới **Mốc thời gian**: "13/11/2026 · Hạn khiếu nại theo quy định · đã qua trước ngày chốt số liệu". Dừng 3 giây.

**Làm nổi bật:** bảng **Đối chiếu số tiền**: Phải thu theo hợp đồng 922.807 ₫; Đã thu 1.845.614 ₫; Thu thừa đã về tài khoản 922.807 ₫; Cộng: phí của giao dịch thừa (bút toán đề xuất ghi Nợ TK 642) 8.193 ₫; **Phải hoàn trả khách 931.000 ₫**. Câu kết luận "phần thu thừa phải hoàn trả khách và không phải doanh thu". Ở tab Đề xuất: bảng **Bút toán dự kiến** (Nợ 112 922.807 ₫, Nợ 642 8.193 ₫, Có 3387 931.000 ₫) và dòng hạn khiếu nại.

**Lời đọc:** Tình huống hai: tiền của khách. Khách của doanh nghiệp mười một bị Vê-en-pây trừ hai lần, mỗi lần chín trăm ba mươi mốt nghìn đồng. Phải hoàn đủ số đó: phần thừa đã về tài khoản, cộng phí của giao dịch thừa. Đây là tiền của khách, không phải doanh thu. Hạn khiếu nại đã qua, nhưng tiền vẫn phải trả.

**Phụ đề:** Situation 2: customer money. A customer of merchant MCH-011 was charged twice by VNPAY, VND 931,000 each time. The full amount must be refunded: the excess already in the account, plus the fee of the extra transaction. This is the customer's money, not revenue. The complaint deadline has passed, but the money is still owed.

### C14 · 3:20,0–3:29,0 · SCREEN · Hai người duyệt

**Màn hình:**

1. Khung **Đề xuất** bên phải: "Hoàn tiền khách hàng · 931.000 ₫ · Thao tác này làm thay đổi sổ sách, nên cần hai người phê duyệt có tên." Bấm **Duyệt** → **Xác nhận duyệt**. Khung hiện "Chờ người duyệt thứ hai" và "Bạn đã duyệt. Cần người phê duyệt thứ hai." Dừng 1,5 giây.
2. Đăng xuất (nút tài khoản `{ name: /Denim Dust Studio Chủ doanh nghiệp/ }` → **Đăng xuất** → **Đăng xuất**). Gõ `MCH-011`, bấm **Đăng nhập: Kế toán, MCH-011**. Người dựng có thể cắt bằng chuyển cảnh, giữ lại nút đăng nhập Kế toán 0,5 giây.
3. Thanh bên: **Đề xuất và phê duyệt** (`{ name: /Đề xuất và phê duyệt/ }`). Dòng `ORD-00373`: "Hoàn tiền khách hàng · 931.000 ₫ · 1/2 · Chờ người duyệt thứ hai". Bấm nút **Duyệt đề xuất của đơn ORD-00373** trên dòng đó, rồi **Xác nhận duyệt** trong hộp. Bảng bên phải hiện "Đã duyệt" với hai dòng người duyệt (Chủ doanh nghiệp, Kế toán). Dừng 2 giây.

**Làm nổi bật:** cột **Đã duyệt** "1/2"; sau khi duyệt, hai dòng tên người duyệt.

**Lời đọc:** Hoàn tiền làm đổi sổ sách, nên cần hai người khác nhau duyệt: chủ doanh nghiệp, rồi kế toán.

**Phụ đề:** A refund changes the books, so two different people must approve: the owner, then the accountant.

### C15 · 3:29,0–3:40,5 · SCREEN · Xuất hồ sơ và bốn phần việc hoàn trả

**Màn hình:**

1. `page.goto(BASE + '/merchants/MCH-011/orders/ORD-00373?tab=proposal')` (hoặc bấm **Mở hồ sơ đơn ORD-00373** trong bảng bên phải).
2. Khung **Đề xuất**: bấm **Xuất hồ sơ**. Khung hiện "Đã xuất hồ sơ", "Không có gì được gửi đi.", liên kết **Tải tệp .json**.
3. Vùng **Tiến trình hồ sơ**: bấm **Xác nhận đã gửi** → **Xác nhận đã gửi** trong hộp. Khối **Bốn phần việc hoàn trả** hiện ra, cả bốn "Chưa xong".
4. Bấm **Đánh dấu đã xong: Hoàn tiền cho khách hàng, đúng một lần**, rồi **Ghi nhận** trong hộp. Dòng đó chuyển "Đã xong", ghi tên Kế toán và thời điểm.
5. Rê chuột lên nút **Đóng hồ sơ** (đang mờ; tên truy cập "Đóng hồ sơ. còn phần việc hoàn trả chưa xong"). Dừng 2 giây.

**Làm nổi bật:** câu "Hồ sơ hoàn trả chỉ đóng khi cả bốn phần việc dưới đây đã xong hoặc không áp dụng."; bốn dòng: Hoàn tiền cho khách hàng, đúng một lần; Thu hồi phí và các khoản khấu trừ; Điều chỉnh sổ sách; Phản hồi yêu cầu tra soát, bồi hoàn; nút **Đóng hồ sơ** mờ.

**Lời đọc:** Hồ sơ chỉ đóng khi đủ bốn việc: hoàn tiền đúng một lần, thu hồi phí, sửa sổ, và phản hồi tra soát. Mỗi việc ghi rõ ai làm, lúc nào.

**Phụ đề:** The case closes only when all four legs are done: refund exactly once, recover fees, correct the books, answer the chargeback. Each records who did it and when.

### C16 · 3:40,5–3:48,0 · SCREEN · Khuyến nghị kênh MCH-011

**Màn hình:**

1. Thanh bên: **Phân tích kênh** → tab **Khuyến nghị**. Ba thẻ: **Shopee** "Giữ nguyên", **TikTok Shop** "Giữ nguyên", **Website** "Đổi nhà cung cấp" ("Đổi Giao Hàng Nhanh, J&T Express sang VietQR", "So sánh tham khảo với VPBank · 5 dịch vụ"). Dừng 4 giây.

**Làm nổi bật:** ba nhãn kết luận; trong thẻ Website: "Thu hộ COD chiếm 23,53% doanh thu gộp của kênh".

**Lời đọc:** Ở doanh nghiệp mười một, kênh website cũng nên chuyển sang trả trước; hai sàn thương mại điện tử giữ nguyên.

**Phụ đề:** For merchant MCH-011, the website should also move to prepayment; Shopee and TikTok Shop stay as they are.

### C17 · 3:48,0–4:13,0 · SCREEN + chú thích · Tình huống 4 do đội chọn: khi AI sai, ORD-02095 (MCH-030)

**Thẻ góc (MOTION, 3 giây):** "Tình huống 4 (đội chọn) · Khi AI sai · ORD-02095 · MCH-030".

**Màn hình:**

1. Đăng xuất (nút tài khoản `{ name: /Denim Dust Studio Kế toán/ }`), gõ `MCH-030`, bấm **Đăng nhập: Chủ doanh nghiệp, MCH-030**. Có thể cắt bằng chuyển cảnh.
2. Thanh bên: **Việc cần làm** → liên kết **ORD-02095**. Trang **Hồ sơ đơn ORD-02095**: "Sai lệch sổ sách · Website · Nhà cung cấp MoMo".
3. Bấm tab **Phân tích AI**. Vùng **Kết luận**: "Cùng kết luận với bộ quy tắc", "Độ tin cậy: Cao", đoạn "MoMo thu phí 25.170 ₫ cho đơn ORD-02095, đúng theo hợp đồng mới CTR-0343… sổ ghi phí 18.458 ₫ theo hợp đồng cũ CTR-0342 đã hết hiệu lực, nên công nợ còn mở 6.712 ₫.", dòng "Mô hình claude-opus-5-5". Dừng 4 giây.
4. Cuộn tới khung **Đề xuất** bên phải: "Điều chỉnh sổ · 6.712 ₫ · Thao tác này làm thay đổi sổ sách, nên cần hai người phê duyệt có tên." Dừng 3 giây.

**Chú thích MOTION (đè lên nửa phải màn hình trong 8 giây, khi giọng đọc nói về lần chạy lại):** hai ô nối bằng mũi tên.

| Lần 1 · claude-haiku-5-5 | Lần 2 · claude-opus-5-5 |
|---|---|
| Bộ kiểm tra từ chối: C2, dẫn chiếu không có trong hồ sơ (7 chỗ) | Đạt kiểm tra · cùng kết luận với bộ quy tắc · được hiển thị |

Nguồn của chú thích: kho kết quả AI, bảng `investigation_case_runs` của đơn này (lần 1 `REJECT`, 7 lỗi `C2 UNRESOLVED_REFERENCE`; lần 2 `PASS`, hiển thị lần 2). Màn hình sản phẩm chỉ hiện mô hình của lần được hiển thị, nên chú thích này là bằng chứng duy nhất của lần 1 trong video.

**Làm nổi bật:** dòng "Mô hình claude-opus-5-5"; các số 25.170 ₫, 18.458 ₫, 6.712 ₫ trong đoạn kết luận; khung Đề xuất "Điều chỉnh sổ".

**Lời đọc:** Tình huống bốn, do đội chọn: khi ây-ai sai. Ở đơn hai nghìn không trăm chín mươi lăm, câu trả lời đầu của mô hình nhỏ dẫn chiếu bản ghi không có trong hồ sơ, nên bị từ chối và được chạy lại bằng mô hình lớn. Kết luận: Mô-Mô thu phí đúng hợp đồng mới, còn sổ ghi phí cũ, chênh sáu nghìn bảy trăm mười hai đồng. Đề xuất là sửa sổ, không khiếu nại.

**Phụ đề:** Situation 4, the team's choice: when the AI is wrong. On order ORD-02095, the small model's first answer cited a record not in the case, so it was rejected and re-run on the larger model. Conclusion: MoMo charged the right fee under the new contract, while the books still use the old fee, a VND 6,712 difference. The proposal is a book correction, not a claim.

### C18 · 4:13,0–4:32,5 · MOTION · Kết quả AI trên 367 đơn ngoại lệ

**Hình:** nền `#024A3F`, chữ trắng, số lớn hiện lần lượt theo giọng đọc:

- "367 đơn ngoại lệ, AI điều tra từng đơn"
- "335/360 = 93,06%": câu trả lời đầu của mô hình nhỏ (Claude Haiku 5.5) cùng nguyên nhân với bộ quy tắc. Chú thích nhỏ: "7 câu trả lời sai định dạng tính riêng; đây là mức khớp với bộ quy tắc, không phải độ chính xác so với sự thật bên ngoài."
- "140 đơn chạy lại bằng mô hình lớn (Claude Opus 5.5)"
- "34 đơn hiện văn bản của bộ quy tắc thay lời AI"
- "≈ 10,75 USD cho cả 367 đơn"

Nguồn nhỏ ở góc: "docs/generated/agent-eval.md".

**Lời đọc:** Trên ba trăm sáu mươi bảy đơn ngoại lệ, câu trả lời đầu của mô hình nhỏ khớp bộ quy tắc ở chín mươi ba phẩy không sáu phần trăm số câu trả lời hợp lệ. Một trăm bốn mươi đơn được chạy lại bằng mô hình lớn. Ba mươi bốn đơn hiện văn bản của bộ quy tắc. Tổng chi phí khoảng mười phẩy bảy mươi lăm đô la Mỹ.

**Phụ đề:** Across 367 exception orders, the small model's first answer matched the rules on 93.06% of valid answers (335 of 360). 140 orders were re-run on the larger model. 34 show the rules' own text. Total cost: about USD 10.75.

### C19 · 4:32,5–4:51,0 · MOTION · Nguyên tắc, lợi ích, thẻ kết

**Hình:** nền trắng. Câu nguyên tắc ở giữa: "AI giải thích và đề xuất. Không tự viết con số. Không bao giờ tự thực hiện." Dưới đó hai cột:

| Doanh nghiệp | VPBank |
|---|---|
| Biết tiền đang ở đâu, việc gì làm trước | Có bằng chứng để tư vấn đúng dịch vụ cho từng kênh |

3 giây cuối: logo REVIA ở giữa, dưới là logo Hack4Biz và VPBank, dòng "commit `{COMMIT}`" nhỏ.

**Lời đọc:** Ây-ai giải thích và đề xuất, nhưng không tự viết con số và không bao giờ tự thực hiện. Doanh nghiệp biết tiền mình ở đâu, việc gì làm trước. Vê-pê-banh có bằng chứng để tư vấn đúng dịch vụ. Rê-vi-a, cảm ơn ban giám khảo.

**Phụ đề:** The AI explains and proposes, but it writes no figures and never executes anything. Merchants know where their money is and what to do first. VPBank gets the evidence to advise the right service. REVIA. Thank you.

## Chuẩn bị trước khi quay

1. **Đúng commit nộp.** Dùng worktree riêng: `git worktree add <thư mục> r2-submission`. Ghi `git rev-list -n 1 r2-submission`; mã này thay cho `{COMMIT}` ở C03 và C19 và phải trùng mã ghi trên form nộp.
2. **Bản sao kho cho mỗi lần quay.** Script bấm duyệt và xác nhận đã gửi, nên ghi vào kho. Mỗi lần quay dùng một bản sao mới, không ghi vào bản gốc: `sqlite3 <kho có kết quả AI> ".backup <thư mục tạm>/demo-take-N.sqlite3"`. Một bản sao đã quay rồi không quay lại được: các đề xuất đã ở trạng thái Đã duyệt, Đã gửi.
3. **Chạy app từ bản dựng chính thức:**
   - API: `env -u ANTHROPIC_API_KEY MRA_SESSION_SECRET="$(head -c 32 /dev/urandom | base64)" MRA_DATA_DIR=<thư mục dữ liệu BTC> MRA_DB_PATH=<bản sao> uv run --project backend mra serve --port <cổng API>`. Không đặt khóa API: video chỉ đọc kết quả AI đã lưu, không gọi mô hình.
   - Web: `npm --prefix frontend run build -- --outDir <thư mục dist>`, rồi một máy chủ tĩnh chuyển `/api` sang cổng API (như `serve.mjs` của bản chia sẻ tạm).
4. **Playwright:** Chromium; `viewport: { width: 1440, height: 810 }`, `deviceScaleFactor: 4/3`, `recordVideo: { size: { width: 1920, height: 1080 } }`; `locale: 'vi-VN'`, `timezoneId: 'Asia/Ho_Chi_Minh'`, `colorScheme: 'light'`. Ở chiều rộng 1440 px, hồ sơ đơn hiện khung Đề xuất cố định bên phải như mô tả ở trên. Video Playwright chỉ ghi nội dung trang, không có thanh địa chỉ hay tab trình duyệt. Mỗi lần quay một context mới.
5. **Chạy thử trước:** một lượt khô (không ghi video) trên bản sao khác, kiểm tra từng chữ trong cột "Làm nổi bật" có trên màn hình (`expect(...).toContainText(...)`). Lượt khô ngày 22/12/2026 trên commit `83d3584` đi hết các cảnh màn hình không lỗi thao tác (C12 chạy riêng trên bản sao mới: 1,6 giây đăng xuất và đăng nhập ngoài khung hình, 8,6 giây thao tác trong khung hình); hai lần đọc số (C04, C11) chạy trước khi dữ liệu tải xong, nên script phải chờ chữ như quy ước ở mục "Cảnh chi tiết".
6. **Giọng đọc:** tạo 19 file `vo/C01.mp3` … `vo/C19.mp3` bằng lệnh ở mục "Giọng đọc", đo lại độ dài; nếu lời đọc đổi, cập nhật bảng thời gian. Phụ đề xuất thành `.srt` từ cột "Phụ đề", mỗi câu một dòng phụ đề, thời điểm theo bảng thời gian.
7. **Dữ liệu cá nhân:** sản phẩm không nạp tên, số điện thoại, địa chỉ của người mua, nên không có gì cần che trên màn hình. Đồ họa không được chèn dữ liệu nào khác ngoài các con số trong bảng "Nguồn của từng con số".

### Danh sách kiểm trước khi quay

Các lỗi dưới đây thấy ngày 22/12/2026 và đang được sửa trên nhánh riêng. Trước khi quay, chạy lượt khô và đánh dấu từng dòng đã hết; dòng nào còn thì dừng, không quay.

- [ ] **(a) Tiến trình hồ sơ cập nhật ngay sau khi duyệt ở khung bên phải.** Lỗi cũ: duyệt ORD-00047 rồi bấm tab Đề xuất, thanh bước vẫn ghi "Chờ duyệt" cho tới khi tải lại trang. Cảnh C08.
- [ ] **(b) Giờ duyệt, giờ gửi hiện theo giờ Việt Nam.** Lỗi cũ: thao tác lúc 01:27 ngày 22/12/2026 giờ Việt Nam hiện "21/12/2026 18:27". Cảnh C08, C12, C14, C15.
- [ ] **(c) So sánh VPBank không còn chữ tiếng Anh** ("Card on the website; domestic debit card", "QR payment; VietQR Pay", "Every acceptance service", "Reconciliation files or data given to the merchant"). Cảnh C10.
- [ ] **(d) Lời AI dùng tên hiển thị và không có dấu âm:** ORD-00047 không còn "hãng JNT"; ORD-00373 không còn "khoản thừa -922.807 ₫". Cảnh C06, C13.
- [ ] **(e) Nhật ký không còn "Investigating agent".** Video không mở tab Nhật ký, nhưng vẫn kiểm.
- [ ] **(f) Kho không bị khóa sau khi ghi quyết định.** Một lần trong năm lần thử, mỗi lần trên một bản sao mới: sau khi ghi quyết định ở ORD-01482 (MCH-031, đơn của bản kịch bản trước) rồi tải lại trang, mọi yêu cầu của mọi doanh nghiệp trả lỗi 500 "database is locked" cho tới khi khởi động lại API (lỗi nổ ở lệnh COMMIT khi mở kho, trong `WorkflowStore.__init__`). Bốn lần sau không lặp lại: ba lần bằng trình duyệt, một lần bằng 5 đợt 8 yêu cầu song song trước và sau khi ghi quyết định. Kịch bản không còn ghi quyết định, nhưng C08, C12, C14 vẫn ghi vào kho khi duyệt. Nếu lượt khô gặp lỗi này, khởi động lại API trên bản sao mới.
- [ ] **(g) Bảng Bằng chứng ủng hộ của ORD-00186 đọc được.** Hiện có "Tied order id" (tiếng Anh), mã "CUSTOMER_TRANSFER" và dòng "Số đơn có thể khớp 0": số 0 ở đây là số đơn còn tranh nhau khoản này, nên khi đã gắn được thì luôn bằng 0, nhưng người xem dễ đọc là "không có đơn nào khớp". Cảnh C12 không phóng to bảng này; nếu chưa sửa, giữ bảng ngoài khung hình khi cuộn.

## Kiểm tra sau khi quay

- Mã commit trên thẻ C03 và C19 trùng mã trên form nộp và trùng commit của bản dựng đã quay.
- Đủ bốn tình huống (ORD-00047, ORD-00373, ORD-02186, ORD-02095) và cảnh khớp đơn ORD-00186, có màn Tổng quan, Khuyến nghị kênh của MCH-018 và MCH-011, có so sánh VPBank.
- Mọi con số trên màn hình và trong phụ đề trùng bảng "Nguồn của từng con số" dưới đây.
- Giọng đọc khớp hình: mỗi lời nói về một vùng đang được làm nổi bật.
- Không lộ đường dẫn máy cá nhân, thông báo hệ thống hay dữ liệu cá nhân.
- Tổng thời lượng khoảng 4:50 và không quá 4:55, trong giới hạn 3 đến 5 phút của đề bài.

## Nguồn của từng con số

Tất cả đã đọc trên app chạy từ commit `83d3584` (develop, 22/12/2026), kho kết quả AI của bản chia sẻ, dữ liệu BTC, ngày chốt 02/12/2026.

| Con số | Cảnh | Đã kiểm ở đâu |
|---|---|---|
| `PRACTICE SET GATE: net 50 of 50, date 50 of 50` | C03 | `npm run check` |
| 02/12/2026, ngày chốt số liệu | C03, C04 | Dòng phụ đề mọi trang; `/api/meta` `cutoffDate` |
| 1.853.890 ₫ quá hạn | C04, C09, C11 | Tổng quan MCH-018, thẻ Thiếu hụt; Các khoản phải thu, Phải thu quá hạn; Doanh thu theo kỳ |
| 418.460 ₫; 17.540 ₫ phí; CTR-0211 | C05, C08 | Hồ sơ ORD-00047, Tóm tắt và khung Đề xuất |
| 14/09/2026, 15/09/2026 | C05 | Hồ sơ ORD-00047, Mốc thời gian |
| 436.000 ₫, 03/09/2026 15:05 | C06 | Hồ sơ ORD-00047, Phân tích AI, Bằng chứng ủng hộ |
| 6 công cụ chỉ đọc; `get_order_dossier` | C06 | `backend/src/mra/agent/tools.py` (6 công cụ); kho kết quả AI, các bước của lần phân tích ORD-00047 |
| 11 phép kiểm tra; 10/10 áp dụng | C07 | `backend/src/mra/guard/checker.py` (C1 đến C11); Phân tích AI của ORD-00047 |
| 3.365.759 ₫ (13 đơn), 1.511.869 ₫ (6 đơn), 1.853.890 ₫ (7 đơn) | C09 | Các khoản phải thu MCH-018 |
| ORD-02186: 120.990 ₫, 02/12/2026, 03/12/2026, rà soát 04/12/2026 | C09 | Các khoản phải thu MCH-018, dòng ORD-02186; hồ sơ ORD-02186 |
| 10.435.640 + 253.601 − 830.000 + 1.511.869 + 1.853.890 = 13.225.000 | C11 | Doanh thu theo kỳ MCH-018, cột Tất cả kênh |
| 80.000.000 ₫ tiền chủ nạp | C10, C11 | Doanh thu theo kỳ (dòng BNK-000865); Khuyến nghị, thẻ Cả doanh nghiệp |
| 28,75%; 1.161.970 ₫; 92.570 ₫; 0,3%; 5.139 ₫ | C10 | Khuyến nghị MCH-018, thẻ Website và so sánh VPBank (MerchantQR, VietQR) |
| ORD-00186: 734.000 ₫ phải thu và đã về; BNK-001779 ghi có ngày 08/09/2026, đơn đặt 08/09/2026 10:27; PAY-000183 đang chờ; đề xuất "Ghi nhận khoản thu" 734.000 ₫ (Nợ 112, Có 131), hai người duyệt | C12 | Hồ sơ ORD-00186 (MCH-036): Tóm tắt, Phân tích AI, khung Đề xuất và tab Đề xuất (Bút toán dự kiến); kho kết quả AI, bảng `investigations` (`BNK-001779.booking_date` = 2026-09-08); `core/bank_lines.py` và `core/params.py` cho quy tắc 0 đến 3 ngày |
| 922.807 ₫, 1.845.614 ₫, 8.193 ₫, 931.000 ₫; TK 112, 642, 3387 | C13 | Hồ sơ ORD-00373, Tóm tắt và Đề xuất |
| 13/11/2026 hạn khiếu nại đã qua | C13 | Hồ sơ ORD-00373, tab Đề xuất, Mốc thời gian và bản nháp |
| 1/2, hai người duyệt | C14 | Đề xuất và phê duyệt MCH-011 |
| 23,53% | C16 | Khuyến nghị MCH-011, thẻ Website |
| 25.170 ₫, 18.458 ₫, 6.712 ₫; CTR-0343, CTR-0342; claude-opus-5-5 | C17 | Hồ sơ ORD-02095, Phân tích AI và khung Đề xuất |
| Lần 1 bị từ chối (C2, 7 chỗ), lần 2 đạt | C17 | Kho kết quả AI, bảng `investigation_case_runs` |
| 367; 335/360 = 93,06%; 140; 34; 10,750563 USD | C18 | `docs/generated/agent-eval.md`: Coverage; Agreement (dòng đầu); Escalated to the upper tier; RULES_ONLY; Cost, Per case, both tiers |

## Kiểm tra giọng

Không nghe thử được, nên lời đọc được kiểm bằng cách cho một mô hình nhận dạng tiếng nói (faster-whisper `small`) nghe lại file giọng đọc rồi so với lời viết. Kết quả nằm ở bảng "Giọng đọc" phía trên.

So sánh hai giọng trên cùng 18 lời đọc, tốc độ +5% (bản lời ngay trước lần sửa cuối của C06 và C18):

| Giọng | Tổng độ dài | Lỗi từ khi nhận dạng lại (không tính số) |
|---|---|---|
| `vi-VN-HoaiMyNeural` (nữ) | 238,88 giây | 94/697 = 13,5% |
| `vi-VN-NamMinhNeural` (nam) | 239,52 giây | 94/697 = 13,5% |

Hai giọng rõ như nhau theo phép đo này, và dài gần bằng nhau. Video dùng HoaiMy vì bảng thời gian đã đo trên giọng này; nếu chọn NamMinh, đo lại từng cảnh trước khi dựng. Phép đo không tách được lỗi của giọng đọc với lỗi của mô hình nhận dạng, ví dụ "chênh lệch" bị nhận lại thành "trên lịch" ở cả hai giọng. Các từ đã đổi cách viết ở bảng "Giọng đọc" là những chỗ cách viết nguyên chữ bị nhận lại sai với HoaiMy (đã thử từng từ, mỗi cách viết một file). C12 thêm sau, chỉ đo với HoaiMy: bản dài hơn đo 13,39 giây nên rút gọn; bản hiện tại được nhận lại đúng, trừ "khoản" thành "khoảng", "khớp" thành "khắp" và "Rê-vi-a" thành "Trevia". Trước khi dựng, một người nghe lại 19 file để chắc chắn.
