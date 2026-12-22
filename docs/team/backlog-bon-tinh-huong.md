Working notes of the team, not part of the submission.

# Backlog triển khai bốn tình huống demo

Tài liệu cho buổi họp nhóm lúc 22:00 ngày 15/12/2026 (việc PM-13). Mã việc và tiêu đề lấy từ [tasks/all-tasks.csv](tasks/all-tasks.csv); cột trạng thái ghi tình hình sáng ngày 15/12. Sau buổi họp, các việc còn thiếu được đưa lên bảng theo mục 6 của [hướng dẫn nhóm](README.md).

## 1. Mục tiêu và hai mốc

Nhóm xây theo từng tình huống thay vì theo từng lớp cho cả 2.400 đơn. Một hành trình chạy được sớm là thứ mà video, bảng kiểm của giám khảo và các tài liệu đều cần.

| Mốc | Hạn | Kết quả |
|---|---|---|
| Mốc 1 | Cuối ngày 17/12 | Bốn tình huống demo và tình huống biên chạy trọn từ dữ liệu tới phê duyệt, chưa có AI |
| Mốc 2 | Cuối ngày 18/12 | Cùng hành trình đó, có AI điều tra và giải thích |

Sau hai mốc này, hành trình được mở rộng ra mọi đơn và mọi nguyên nhân trong ngày 18/12 và 19/12. Phần mở rộng nằm ngoài backlog này; các việc của nó là FS-14: [ENG-FS] 16 nguyên nhân còn lại, phân loại dòng ngân hàng và tổng theo nguyên nhân, FS-15: [ENG-FS] Bộ dữ liệu mini cho kiểm thử tự động và FS-16: [ENG-FS] Bộ chỉ số Analyze và lệnh xuất bảng số liệu.

## 2. Bốn tình huống và tình huống biên

Nội dung lấy từ mục 8.4 của [tài liệu kiến trúc](../proposal/architecture.md) và [ghi chú nghiên cứu 04](../research/04-demo-situations.md).

| Tình huống | Đơn và merchant | Người dùng thấy gì | Kết luận của bộ quy tắc | Hành động được đề xuất | Số người duyệt |
|---|---|---|---|---|---|
| 1. Tiền có nguy cơ mất | ORD-00047 (MCH-018) | Ngày lễ 02/09 làm lùi ngày bắt đầu tính; ngày tiền về dự kiến 14/09/2026; đã quá ân hạn; hãng vận chuyển đã thu COD nhưng chưa nộp; số tiền là số sau phí hãng vận chuyển | `COD_NOT_REMITTED`; thiếu 418.460 ₫ | Khiếu nại hãng vận chuyển | Một người (dưới ngưỡng, không đổi sổ) |
| 2. Tiền của khách | ORD-00373 (MCH-011) | Hai lần thu cách nhau ba phút, cả hai đã được chi trả; merchant đang giữ thừa; đồng hồ khiếu nại thanh toán kèm nguồn | `DUPLICATE_CAPTURE`; thừa 922.807 ₫ | Hoàn tiền cho khách và bút toán điều chỉnh | Hai người, vì có thay đổi sổ |
| 3. Không mất, không đòi | ORD-02186 (MCH-018) | Cùng giao diện với tình huống 1; tiền còn trong hạn; quy tắc của bộ kiểm tra cấm mọi hành động khác | `IN_TRANSIT`; dự kiến 02/12/2026, hết ân hạn 03/12/2026 | Không có hành động | Không có |
| 4. Sổ sai, tiền đúng | ORD-02095 (MCH-030, hộ kinh doanh) | Phí thu đúng theo dòng hợp đồng đang hiệu lực, sổ dùng mức phí cũ; lời giải thích kèm các dòng bút toán bên cạnh | `STALE_FEE_SCHEDULE`; chênh 6.712 ₫ trên sổ, không thiếu tiền | Điều chỉnh sổ nội bộ, không khiếu nại nhà cung cấp | Hai người (chủ và người duyệt thứ hai được chỉ định) |
| Tình huống biên: hai mã định danh mâu thuẫn | ORD-01482 / ORD-01483 (MCH-031) | Hai giả thuyết, mỗi giả thuyết có bằng chứng; kết luận đúng trong cả hai trường hợp; không gửi gì cho khách nào | Một phát hiện chung cho cả hai đơn, chờ người quyết định | Không gửi gì cho khách cho tới khi có người quyết định; sau đó sửa liên kết và sổ | Hai người, sau khi có quyết định |

Trên bộ dữ liệu của BTC, bộ quy tắc hiện báo: 220 đơn đang trên đường về; 25 đơn COD đã thu nhưng chưa nộp (còn nợ 19.657.460 ₫); 15 đơn bị thu hai lần (đang giữ hộ khách 9.078.128 ₫); 15 đơn mà sổ còn dùng mức phí cũ (không thiếu tiền); 8 thanh toán gắn nhầm đơn, liên quan 16 đơn; 133 đơn có chênh lệch nhưng chưa xác định nguyên nhân (thuộc 16 nguyên nhân còn lại); 238 đơn chưa được đánh giá (tiền mặt và chuyển khoản đang chờ).

## 3. Các lát cắt theo ngày

| Ngày | Việc và mã việc | Vai trò | Xong khi | Phụ thuộc |
|---|---|---|---|---|
| Đã xong | ENG-01: [ENG] Engine Phụ lục A: tiền phải nhận và ngày tiền về (đạt 50/50) | Kỹ sư fullstack + Kỹ sư AI và dữ liệu | `npm run check` ra 50/50 ở cả hai cột; ORD-00047 ra 418.460 ₫ và ngày 14/09; ORD-02186 ra 120.990 ₫ và ngày 02/12 | Không |
| Đã xong | FS-02: [ENG-FS] Hợp đồng API và bản stub | Kỹ sư fullstack | Kiểm thử phát hiện lệch hợp đồng đạt; giao diện gọi được stub mà không cần phần lõi | ENG-01 |
| Đã xong | FS-13: [ENG-FS] Quy tắc cho bốn tình huống demo: đối chiếu, nguyên nhân và số tiền chênh lệch | Kỹ sư fullstack | ORD-00047 ra thiếu 418.460 ₫; ORD-00373 ra thừa 922.807 ₫; ORD-02186 ra đang trong hạn, không có hành động; ORD-02095 ra chênh 6.712 ₫ trên sổ; cặp ORD-01482/ORD-01483 ra một phát hiện chung, chờ người quyết định | ENG-01 |
| 15/12 | FS-03: [ENG-FS] Khung giao diện song ngữ và màn Đơn hàng | Kỹ sư fullstack | Khung giao diện song ngữ và màn Đơn hàng chạy trên API thật; thiếu bản dịch thì bản build báo lỗi | FS-02, PD-02 |
| 16/12 | FS-04: [ENG-FS] Kho luồng duyệt: đề xuất, phê duyệt, chấp thuận, nhật ký kiểm toán | Kỹ sư fullstack | Hành động trên 1.000.000 ₫ hoặc có sửa sổ cần hai người khác nhau duyệt; nhật ký không sửa, không xóa được | FS-02 |
| 16/12 | FS-19: [ENG-FS] Chính sách hành động và bản nháp không AI | Kỹ sư fullstack | Mỗi tình huống ra đúng hành động và số người duyệt ở mục 2; cặp ORD-01482/ORD-01483 không tạo hành động tới khách trước khi có người quyết định | FS-13 |
| 16/12 | API trả kết quả thật của bộ quy tắc thay cho dữ liệu mẫu (bước đầu của FS-06) | Kỹ sư fullstack | Các điểm cuối của API trả phát hiện thật cho bốn tình huống và tình huống biên | FS-02, FS-13 |
| 16/12 | AI-04: [ENG-AI] Bộ kiểm tra đầu ra của agent (bắt đầu; hạn 17/12) | Kỹ sư AI và dữ liệu | Mỗi quy tắc của bộ kiểm tra có một đầu ra xấu bị chặn trong kiểm thử; bản nháp của FS-19 qua được bộ kiểm tra | FS-19 |
| 16/12 | AI-05: [ENG-AI] Agent điều tra: công cụ, vòng lặp, prompt, chạy hàng loạt (bắt đầu; hạn 19/12) | Kỹ sư AI và dữ liệu | Xem dòng 18/12 | FS-13 |
| 17/12 | FS-06: [ENG-FS] Màn Hồ sơ đơn, Việc cần làm và Đang chờ | Kỹ sư fullstack | Bốn tình huống và tình huống biên đi trọn trên dữ liệu thật ở chế độ không AI; đơn còn trong hạn nằm ở "Đang chờ" và không có nút hành động | FS-03, FS-04 (kho luồng duyệt), FS-13, FS-19 (màn Việc cần làm hiển thị các đề xuất do chính sách tạo ra) |
| 17/12 | FS-07: [ENG-FS] Duyệt hai người, quyết định khi bằng chứng mâu thuẫn, chấp thuận trên màn hình | Kỹ sư fullstack | Luồng hai người duyệt chạy được với hai tài khoản demo; thanh toán gắn nhầm đơn bắt buộc có người quyết định trước khi tạo đề xuất | FS-04, FS-06 |
| 17/12 | **Mốc 1** | Cả nhóm | Bốn tình huống và tình huống biên chạy trọn, không cần AI | FS-06, FS-07 |
| 18/12 | AI-05: [ENG-AI] Agent điều tra: công cụ, vòng lặp, prompt, chạy hàng loạt: agent điều tra bốn tình huống và tình huống biên trên dữ liệu thật | Kỹ sư AI và dữ liệu | Agent điều tra được bốn tình huống và tình huống biên trên dữ liệu thật; phần còn lại của việc (hạn 19/12) là lượt chạy đầy đủ | AI-04, FS-13 |
| 18/12 | FS-09: [ENG-FS] Tab Điều tra | Kỹ sư fullstack | Tab hiển thị giả thuyết, bằng chứng, kết quả kiểm tra và mức đồng thuận, đọc từ bản điều tra đã lưu | AI-05, FS-06 |
| 18/12 | **Mốc 2** | Cả nhóm | Cùng hành trình, có AI điều tra | AI-05, FS-09 |

## 4. Theo từng tình huống: các lớp cần có

Mỗi ô ghi mã việc phụ trách lớp đó cho tình huống ở cột. Ký hiệu "–" nghĩa là tình huống đó không có phần việc ở lớp này.

| Lớp | 1. ORD-00047 | 2. ORD-00373 | 3. ORD-02186 | 4. ORD-02095 | Biên: ORD-01482 / ORD-01483 | Trạng thái ngày 15/12 |
|---|---|---|---|---|---|---|
| Nạp dữ liệu | ENG-01 | ENG-01 | ENG-01 | ENG-01 | ENG-01 | Đã xong |
| Dự báo | ENG-01 | ENG-01 | ENG-01 | ENG-01 | ENG-01 | Đã xong |
| Đối chiếu | FS-13 | FS-13 | FS-13 | FS-13 | FS-13 | Đã xong (đã vào nhánh `develop`) |
| Nguyên nhân và số tiền | FS-13 | FS-13 | FS-13 | FS-13 | FS-13 | Đã xong (đã vào nhánh `develop`) |
| Đề xuất và bản nháp | FS-19 | FS-19 | FS-19 (không có hành động) | FS-19 | FS-19 | Chưa bắt đầu (từ 16/12) |
| Phê duyệt | FS-04, FS-07 (một người) | FS-04, FS-07 (hai người) | – | FS-04, FS-07 (hai người) | FS-04, FS-07 (quyết định, rồi hai người) | Chưa bắt đầu (FS-04 từ 16/12, FS-07 từ 17/12) |
| Nhật ký | FS-04 | FS-04 | FS-04 | FS-04 | FS-04 | Chưa bắt đầu (từ 16/12) |
| Màn hình | FS-02, FS-03, FS-06, FS-07 | FS-02, FS-03, FS-06, FS-07 | FS-02, FS-03, FS-06 | FS-02, FS-03, FS-06, FS-07 | FS-02, FS-03, FS-06, FS-07 | Hợp đồng API đã xong; khung giao diện FS-03 đang làm; FS-06 và FS-07 chưa bắt đầu |
| AI điều tra | AI-04, AI-05, FS-09 | AI-04, AI-05, FS-09 | AI-04, AI-05, FS-09 | AI-04, AI-05, FS-09 | AI-04, AI-05, FS-09 | Chưa bắt đầu (từ 16/12) |

Tóm lại, sáng ngày 15/12 engine, hợp đồng API và quy tắc cho bốn tình huống (FS-13) đã xong; khung giao diện (FS-03) đang làm; các lớp còn lại chưa bắt đầu.

## 5. Tài liệu đi cùng các mốc này

| Tài liệu | Việc | Vai trò | Gắn với hành trình này |
|---|---|---|---|
| Wireframe | PD-02: [PD] Wireframe sáu màn hình chính | Sản phẩm và marketing | Các màn hình của bốn tình huống |
| Use case và user story | BA-05: [BA] Use case và user story kèm tiêu chí chấp nhận | Phân tích nghiệp vụ | Có ca "không hành động, chờ", chính là tình huống 3 |
| Sơ đồ To-Be | PM-05: [PM] Sơ đồ luồng nghiệp vụ To-Be: AI làm gì, người duyệt ở đâu | Quản lý dự án | Theo đúng hành trình ở mục 2 |
| Sơ đồ tuần tự | PM-12: [PM] Sơ đồ tuần tự (Sequence diagram) | Quản lý dự án | Theo đúng hành trình ở mục 2 |
| Kịch bản video | PM-09: [PM] Kịch bản video demo 3–5 phút | Quản lý dự án | Dựng trên bốn tình huống và tình huống biên |

## 6. Các điểm cần chốt trong buổi họp 22:00 ngày 15/12

**Cần nhóm chốt**

1. **Danh sách tính năng F01 đến F16** với mã, tên và định nghĩa (issue GitHub số 9).
2. **Cách gọi người dùng chính:** "kế toán phụ trách đối soát" hay "người làm sổ sách" (kế toán, chủ doanh nghiệp hoặc dịch vụ kế toán thuê ngoài). Bằng chứng nằm ở BRD mục 1.2 và mục 1.4 (trước đây là điểm C25 của Phụ lục C, đã được gỡ ngày 21/12/2026), và ở [ghi chú nghiên cứu 11](../research/11-market-sme-multichannel.md).

**Đã chốt, báo để nhóm biết**

3. **Ai review pull request:** mọi pull request vào `develop` do kỹ sư fullstack, chủ repo, xem và merge, khi các kiểm tra tự động đạt (quyết định D-31).
4. **Tải tệp sao kê ngân hàng lên:** không xây trong vòng này. Dữ liệu ngân hàng lấy từ bộ dữ liệu của BTC, còn tính năng tải tệp chuyển sang lộ trình phát triển sau (quyết định D-30, xem [06-decisions.md](../research/06-decisions.md)).
5. **Thứ tự ưu tiên giữa các nguyên nhân khi một đơn có nhiều phát hiện:** `ORDER_MAPPING_ERROR`, `DUPLICATE_CAPTURE`, `COD_NOT_REMITTED`, `STALE_FEE_SCHEDULE`, `IN_TRANSIT`; các mã còn lại vào đúng vị trí khi được xây (quyết định D-29).
6. **Khoảng ngày khớp một khoản chuyển khoản với đơn:** chưa chọn giá trị (2 hay 3 ngày); sẽ chọn bằng cách đo trên dữ liệu khi xây quy tắc này, và nằm ở điểm C17 trong Phụ lục C của BRD (Phụ lục C đã được gỡ ngày 21/12/2026; xem lịch sử git của `docs/brd/brd.md`).

## 7. Rủi ro và thứ tự cắt

Từ 15/12 đến 20/12 hai kỹ sư kín lịch, không còn ngày dự phòng. Những chỗ không còn chút dư nào:

- Phía fullstack nay gánh cả bộ quy tắc tính toán lẫn các màn hình. Mỗi phần là một hàng việc; hai phần chạy song song được chỉ vì chúng nằm ở các thư mục khác nhau.
- Ngày 17/12 dựa vào bốn việc phải xong trong hai ngày: kho luồng duyệt, chính sách hành động và bản nháp, kết quả thật của bộ quy tắc phía sau API, và ba màn hình.
- Lượt chạy agent đầy đủ đầu tiên vào tối 19/12 cần mọi ngoại lệ đã được phân loại trước chiều hôm đó. Nếu 16 nguyên nhân còn lại bị trễ, lượt chạy chỉ bao gồm các nguyên nhân đã có, và báo cáo ghi rõ là những nguyên nhân nào.
- Bảng số liệu đóng băng một lần, vào cuối ngày 20/12. Nếu đổi một nguyên nhân hay một quy tắc sau đó, phải sinh lại mọi tài liệu.

Thứ tự cắt khi thiếu thời gian: biểu đồ; lời khuyên kênh do AI viết cho các merchant ngoài các merchant demo; việc tự động chạy lại ca thông thường trên mô hình mạnh hơn. Thứ tự này không đổi, chỉ thêm một trường hợp: nếu đến tối 19/12 chưa xong 16 nguyên nhân còn lại, các màn hình kênh được dựng trên những chỉ số đã có và kết quả đánh giá agent chỉ báo cáo cho các nguyên nhân đã triển khai.
