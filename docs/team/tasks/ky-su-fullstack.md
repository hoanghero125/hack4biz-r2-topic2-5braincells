# Việc của vai trò: Kỹ sư fullstack (API, giao diện, luồng duyệt)

Bảng việc trên BuildToLaunch đang trống. Hãy tạo đúng các việc dưới đây: mỗi việc một mục trên bảng, tiêu đề chép nguyên văn, phần "Mô tả" dán nguyên khối bốn dòng, các "Việc nhỏ" nhập vào ô Việc nhỏ. Quy ước chung ở [Hướng dẫn nhóm](../README.md).

Tổng cộng 13 việc. Ngày ghi theo dạng ngày/tháng, năm 2026.

| Mã | Tiêu đề | Bắt đầu | Hạn | Nhãn |
|---|---|---|---|---|
| FS-01 | [ENG-FS] Kết nối repo GitHub với Space và ghi lại quy tắc nhánh | 10/12 | 10/12 | vận hành |
| ENG-01 | [ENG] Engine Phụ lục A: tiền phải nhận và ngày tiền về (đạt 50/50) (đồng phụ trách) | 11/12 | 11/12 | engine |
| FS-02 | [ENG-FS] Hợp đồng API và bản stub | 12/12 | 12/12 | api |
| FS-03 | [ENG-FS] Khung giao diện song ngữ và màn Đơn hàng | 13/12 | 13/12 | giao diện |
| FS-05 | [ENG-FS] Chuẩn bị API key Anthropic và hạn mức khoảng 150 USD | 12/12 | 14/12 | vận hành |
| FS-04 | [ENG-FS] Kho luồng duyệt: đề xuất, phê duyệt, chấp thuận, nhật ký kiểm toán | 14/12 | 14/12 | luồng duyệt |
| FS-06 | [ENG-FS] Màn Hồ sơ đơn, Việc cần làm và Đang chờ | 15/12 | 15/12 | giao diện |
| FS-07 | [ENG-FS] Duyệt hai người, quyết định khi bằng chứng mâu thuẫn, chấp thuận trên màn hình | 16/12 | 16/12 | luồng duyệt |
| FS-08 | [ENG-FS] Màn Analyze: chỉ số theo merchant và kênh | 17/12 | 17/12 | giao diện |
| FS-09 | [ENG-FS] Tab Điều tra và chạy lại trực tiếp | 18/12 | 18/12 | giao diện |
| FS-10 | [ENG-FS] Màn Khuyến nghị kênh, phương án VPBank, màn ngân hàng và chấp thuận | 19/12 | 19/12 | giao diện |
| FS-11 | [ENG-FS] Tài liệu API (sinh từ mã) | 20/12 | 20/12 | tài liệu |
| ENG-02 | [ENG] Hoàn thiện, kiểm thử đầu-cuối, README và commit nộp bài (đồng phụ trách) | 20/12 | 21/12 | phát hành |

## FS-01 · [ENG-FS] Kết nối repo GitHub với Space và ghi lại quy tắc nhánh

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 10/12 · **Hạn:** 10/12 · **Nhãn:** vận hành

Dán vào ô Mô tả:

```text
Mục tiêu: Bảng việc tự đổi trạng thái theo pull request.
Đầu vào: Cài đặt → GitHub → Kết nối GitHub; docs/research/07-buildtolaunch.md.
Kết quả: Space nối với repo hack4biz-r2-topic2-5braincells; định dạng tên nhánh mà bảng cấp cho mỗi việc được ghi lại.
Xong khi: Mở một pull request thử trên nhánh của một việc thì việc đó chuyển sang "Đang làm"; đã ghi rõ vào hướng dẫn nhóm (mục 5) bảng có nhận pull request vào nhánh develop hay không, và định dạng tên nhánh.
```

## ENG-01 · [ENG] Engine Phụ lục A: tiền phải nhận và ngày tiền về (đạt 50/50)

- **Người phụ trách:** Kỹ sư fullstack và Kỹ sư AI và dữ liệu
- **Bắt đầu:** 11/12 · **Hạn:** 11/12 · **Nhãn:** engine

Dán vào ô Mô tả:

```text
Mục tiêu: Với mọi đơn: số tiền theo hợp đồng và ngày tiền về kỳ vọng, đúng Phụ lục A.
Đầu vào: docs/research/03-payout-rules.md; docs/proposal/architecture.md mục 3.1, 3.2 và 11 (hạng mục 1); research/dataset-study/scripts/ để tham khảo quy tắc, không chép cấu trúc.
Kết quả: Gói lõi gồm nạp dữ liệu, lịch làm việc, làm tròn và dự báo; một lệnh in kết quả đối chiếu với bộ luyện tập và ghi một dòng cho mỗi đơn; kiểm thử lịch và làm tròn chạy không cần dữ liệu; CI xanh.
Xong khi: Lệnh kiểm tra in 50/50 ở cả hai cột (số tiền và ngày); ORD-00047 ra 418.460 ₫ và ngày 14/09; ORD-02186 ra 120.990 ₫ và ngày 02/12; không có phép tính số thực trong phần lõi.
```

Việc nhỏ:

- Kỹ sư fullstack: tệp dự án, nạp dữ liệu, lệnh chạy, CI
- Kỹ sư AI và dữ liệu: lịch, làm tròn, dự báo và kiểm thử

## FS-02 · [ENG-FS] Hợp đồng API và bản stub

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 12/12 · **Hạn:** 12/12 · **Nhãn:** api

Dán vào ô Mô tả:

```text
Mục tiêu: Giao diện và phần lõi làm song song được, dựa trên một hợp đồng chung.
Đầu vào: docs/proposal/architecture.md mục 8.1 và 8.2.
Kết quả: Mọi route trả dữ liệu mẫu đúng cấu trúc và đúng mã lỗi; tệp OpenAPI sinh từ mã; kiểu dữ liệu cho giao diện sinh tự động.
Xong khi: Kiểm thử phát hiện lệch hợp đồng đạt; giao diện gọi được stub mà không cần phần lõi.
```

## FS-03 · [ENG-FS] Khung giao diện song ngữ và màn Đơn hàng

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 13/12 · **Hạn:** 13/12 · **Nhãn:** giao diện

Dán vào ô Mô tả:

```text
Mục tiêu: Có khung giao diện để dựng các màn tiếp theo.
Đầu vào: Wireframe (PD-02); docs/proposal/architecture.md mục 8.3.
Kết quả: Bố cục, điều hướng, chuyển ngôn ngữ, đăng nhập demo, màn danh sách đơn.
Xong khi: Chuyển Việt/Anh được ở mọi chỗ; danh sách đơn phân trang và lọc được trên stub; thiếu một bản dịch thì bản build báo lỗi.
```

## FS-05 · [ENG-FS] Chuẩn bị API key Anthropic và hạn mức khoảng 150 USD

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 12/12 · **Hạn:** 14/12 · **Nhãn:** vận hành

Dán vào ô Mô tả:

```text
Mục tiêu: Có khóa API hoạt động trước 14/12 để phần agent bắt đầu đúng ngày 17/12.
Đầu vào: docs/proposal/proposal.md mục 11 (chi phí ước tính); docs/proposal/architecture.md mục 4.5; docs/research/10-model-cost.md.
Kết quả: Tài khoản Claude Console có khoảng 150 USD; khóa đặt trên máy của hai kỹ sư, không đưa vào repo.
Xong khi: Một lời gọi thử thành công; tệp .env không nằm trong git; cả hai kỹ sư chạy được.
```

## FS-04 · [ENG-FS] Kho luồng duyệt: đề xuất, phê duyệt, chấp thuận, nhật ký kiểm toán

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 14/12 · **Hạn:** 14/12 · **Nhãn:** luồng duyệt

Dán vào ô Mô tả:

```text
Mục tiêu: Mọi hành động chỉ là đề xuất và đều có người đứng tên phê duyệt.
Đầu vào: docs/proposal/architecture.md mục 5.
Kết quả: Bảng lưu đề xuất, phê duyệt, quyết định, chấp thuận và nhật ký kiểm toán chỉ ghi thêm.
Xong khi: Hành động trên 1.000.000 ₫ hoặc có sửa sổ sách cần hai người khác nhau; cùng một người duyệt lần hai bị từ chối; nhật ký không sửa, không xóa được.
```

## FS-06 · [ENG-FS] Màn Hồ sơ đơn, Việc cần làm và Đang chờ

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 15/12 · **Hạn:** 15/12 · **Nhãn:** giao diện

Dán vào ô Mô tả:

```text
Mục tiêu: Người bán thấy ngay việc nào cần làm, việc nào chỉ cần chờ.
Đầu vào: Wireframe (PD-02); docs/proposal/architecture.md mục 8.3 và 8.4.
Kết quả: Màn hồ sơ một đơn, danh sách việc cần làm xếp theo ưu tiên (tiền của khách trước), danh sách đang chờ.
Xong khi: Đi hết bốn tình huống và ca hai mã mâu thuẫn ở chế độ không AI; câu giải thích dễ hiểu hiện trước, chi tiết kế toán sau một lần bấm; đơn còn trong hạn nằm ở danh sách "Đang chờ" và không có nút hành động.
```

## FS-07 · [ENG-FS] Duyệt hai người, quyết định khi bằng chứng mâu thuẫn, chấp thuận trên màn hình

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 16/12 · **Hạn:** 16/12 · **Nhãn:** luồng duyệt

Dán vào ô Mô tả:

```text
Mục tiêu: Chạy trọn hành trình không cần AI: đây là nền của bài nộp.
Đầu vào: docs/proposal/architecture.md mục 5 và 8.3.
Kết quả: Luồng phê duyệt, bước quyết định của con người, bước chấp thuận và lịch sử trên giao diện.
Xong khi: Luồng hai người duyệt chạy được với hai tài khoản demo; ca bằng chứng mâu thuẫn bắt buộc có người quyết định trước khi tạo đề xuất; khi chưa có chấp thuận thì API từ chối yêu cầu xem của phía ngân hàng (có kiểm thử); lịch sử hiện bản ghi nguồn và tên người duyệt. Mốc 16/12: trọn hành trình không AI.
```

## FS-08 · [ENG-FS] Màn Analyze: chỉ số theo merchant và kênh

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 17/12 · **Hạn:** 17/12 · **Nhãn:** giao diện

Dán vào ô Mô tả:

```text
Mục tiêu: Hai góc nhìn merchant mà đề yêu cầu.
Đầu vào: Bộ chỉ số (AI-03); docs/proposal/architecture.md mục 6.
Kết quả: Màn tổng quan cho từng merchant, theo từng kênh.
Xong khi: MCH-018 và MCH-011 hiện đủ: tỷ lệ khớp, khấu trừ và phí thực tế, tốc độ tiền về, chênh lệch chưa xử lý, số tiền còn treo theo tuổi nợ; doanh thu bán hàng tách khỏi các khoản ghi có không phải bán hàng.
```

## FS-09 · [ENG-FS] Tab Điều tra và chạy lại trực tiếp

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 18/12 · **Hạn:** 18/12 · **Nhãn:** giao diện

Dán vào ô Mô tả:

```text
Mục tiêu: Cho thấy AI lập luận thế nào và có khớp với bộ quy tắc không.
Đầu vào: Agent (AI-05); docs/proposal/architecture.md mục 4.6.
Kết quả: Tab Điều tra trong hồ sơ đơn.
Xong khi: Hiện các giả thuyết, bằng chứng có liên kết tới bản ghi, kết quả của bộ kiểm tra và mức đồng thuận giữa quy tắc và AI; chạy lại trực tiếp thì từng bước hiện dần.
```

## FS-10 · [ENG-FS] Màn Khuyến nghị kênh, phương án VPBank, màn ngân hàng và chấp thuận

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 19/12 · **Hạn:** 19/12 · **Nhãn:** giao diện

Dán vào ô Mô tả:

```text
Mục tiêu: Khuyến nghị kênh cho từng merchant, trung thực về VPBank.
Đầu vào: Khuyến nghị kênh (AI-07); docs/proposal/proposal.md mục 10; docs/proposal/architecture.md mục 7.
Kết quả: Màn khuyến nghị, khối so sánh VPBank, màn dành cho nhân viên ngân hàng, bước chấp thuận.
Xong khi: Mỗi kênh có kết luận giữ, đổi nhà cung cấp, thêm hoặc bỏ; mỗi con số của VPBank có nhãn "đã công bố" hoặc "giả định"; nút nhờ VPBank báo giá mở bước chấp thuận trước; màn ngân hàng bị khóa khi merchant chưa chấp thuận. Việc này xong khi các màn chạy đúng trên dữ liệu stub theo hợp đồng API; nối với phần khuyến nghị thật thuộc ENG-02.
```

## FS-11 · [ENG-FS] Tài liệu API (sinh từ mã)

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 20/12 · **Hạn:** 20/12 · **Nhãn:** tài liệu

Dán vào ô Mô tả:

```text
Mục tiêu: Tài liệu API luôn khớp với mã.
Đầu vào: Tệp OpenAPI sinh từ mã.
Kết quả: API Specification bằng tiếng Anh (sản phẩm nộp số 7): đầu vào, đầu ra, lỗi.
Xong khi: Mọi route có đủ ba phần đầu vào, đầu ra và lỗi; sinh lại từ mã cho ra cùng kết quả.
```

## ENG-02 · [ENG] Hoàn thiện, kiểm thử đầu-cuối, README và commit nộp bài

- **Người phụ trách:** Kỹ sư fullstack và Kỹ sư AI và dữ liệu
- **Bắt đầu:** 20/12 · **Hạn:** 21/12 · **Nhãn:** phát hành

Dán vào ô Mô tả:

```text
Mục tiêu: Một commit nộp bài mà giám khảo chạy được từ README.
Đầu vào: docs/proposal/architecture.md mục 9, 10 và 11; đề, mục 8 (sản phẩm số 9 và 10).
Kết quả: README gồm cài đặt, giả định, giới hạn và mục Testing (bốn tình huống, hai góc nhìn merchant, các tình huống biên), với các bảng số liệu sinh từ mã; kiểm thử đầu-cuối; pull request phát hành và tag.
Xong khi: Một bản clone mới, sau khi đặt bộ dữ liệu của BTC vào đúng chỗ, chạy được bằng ba lệnh trong README, không cần API key; kiểm thử đầu-cuối đạt trên commit phát hành; mã commit ghi trong README; sau thời điểm này chỉ sửa lỗi.
```

Việc nhỏ:

- Kỹ sư fullstack: nối màn Khuyến nghị kênh với phần khuyến nghị thật (20/12), kiểm thử đầu-cuối, hướng dẫn cài đặt, phát hành
- Kỹ sư AI và dữ liệu: mục Testing, lượt đánh giá cuối trên commit phát hành
