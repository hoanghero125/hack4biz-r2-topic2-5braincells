# Việc của vai trò: Kỹ sư AI và dữ liệu (bộ quy tắc, agent, đánh giá)

Bảng việc trên BuildToLaunch đang trống. Hãy tạo đúng các việc dưới đây: mỗi việc một mục trên bảng, tiêu đề chép nguyên văn, phần "Mô tả" dán nguyên khối bốn dòng, các "Việc nhỏ" nhập vào ô Việc nhỏ. Quy ước chung ở [Hướng dẫn nhóm](../README.md).

Tổng cộng 10 việc. Ngày ghi theo dạng ngày/tháng, năm 2026.

| Mã | Tiêu đề | Bắt đầu | Hạn | Nhãn |
|---|---|---|---|---|
| ENG-01 | [ENG] Engine Phụ lục A: tiền phải nhận và ngày tiền về (đạt 50/50) (đồng phụ trách) | 11/12 | 11/12 | engine |
| AI-01 | [ENG-AI] Bộ dữ liệu mini cho kiểm thử tự động | 12/12 | 12/12 | kiểm thử |
| AI-02 | [ENG-AI] Khớp bản ghi, phân loại dòng ngân hàng, nguyên nhân gốc và số tiền chênh lệch | 13/12 | 14/12 | engine |
| AI-03 | [ENG-AI] Bộ chỉ số Analyze và lệnh xuất bảng số liệu | 15/12 | 15/12 | engine |
| AI-04 | [ENG-AI] Chính sách hành động, bản nháp không AI và bộ kiểm tra đầu ra | 15/12 | 16/12 | engine |
| AI-05 | [ENG-AI] Agent điều tra: công cụ, vòng lặp, prompt, chạy hàng loạt | 17/12 | 18/12 | agent |
| AI-06 | [ENG-AI] Bộ đánh giá agent so với bộ quy tắc và đóng băng bảng số liệu | 19/12 | 19/12 | agent |
| AI-07 | [ENG-AI] Khuyến nghị kênh và bảng điều khoản VPBank | 20/12 | 20/12 | engine |
| ENG-02 | [ENG] Hoàn thiện, kiểm thử đầu-cuối, README và commit nộp bài (đồng phụ trách) | 20/12 | 21/12 | phát hành |
| AI-08 | [ENG-AI] Prompt Engineering Document (sinh từ mã) | 21/12 | 21/12 | tài liệu |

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

## AI-01 · [ENG-AI] Bộ dữ liệu mini cho kiểm thử tự động

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 12/12 · **Hạn:** 12/12 · **Nhãn:** kiểm thử

Dán vào ô Mô tả:

```text
Mục tiêu: CI chạy được dù dữ liệu của BTC không nằm trong repo.
Đầu vào: docs/proposal/architecture.md mục 9 và 11 (hạng mục 2); docs/research/08-dataset-study.md mục A.3 và A.5.
Kết quả: Bộ dữ liệu viết tay: mỗi nguyên nhân một đơn, các ca trông giống nhưng không phải, đơn có hai vấn đề, các mép lịch (ngày lễ 02/09, cuối tuần, sau giờ chốt trong ngày).
Xong khi: Phần nạp dữ liệu đọc được; các kiểm thử dùng bộ này chạy trên GitHub.
```

## AI-02 · [ENG-AI] Khớp bản ghi, phân loại dòng ngân hàng, nguyên nhân gốc và số tiền chênh lệch

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 13/12 · **Hạn:** 14/12 · **Nhãn:** engine

Dán vào ô Mô tả:

```text
Mục tiêu: Mỗi đơn có kết luận: khớp, đang trong hạn, hay ngoại lệ với nguyên nhân và số tiền.
Đầu vào: docs/research/08-dataset-study.md (A.3, B, D10 và phần Rule choices); docs/proposal/architecture.md mục 3.3 đến 3.7.
Kết quả: Khớp đơn với thanh toán (mã phía cổng được ưu tiên hơn liên kết của hệ thống bán hàng, tức OMS), dòng chi trả, dòng ngân hàng (phân loại theo đối tác, không theo nội dung) và sổ; giữ mọi phát hiện trên một đơn với một nguyên nhân chính; xác định số tiền chênh lệch ở cấp đơn.
Xong khi: Trên dữ liệu thật: 1.813 đơn khớp, 220 đơn đang chờ (219 đơn còn trong hạn chi trả và 1 đơn COD chưa giao), 367 ngoại lệ; người bán còn thiếu 62.569.719 ₫ và đang giữ thừa 17.436.254 ₫; ORD-00373 ra thừa 922.807 ₫; ORD-02095 ra nguyên nhân sổ dùng biểu phí cũ với 6.712 ₫ chênh trên sổ và không thiếu tiền; cặp ORD-01482/ORD-01483 ra bằng chứng mâu thuẫn với 1.918.000 ₫ tạm tính; 20 trên 20 ví dụ mẫu kiểm tra được đều đúng; không quy tắc nào đọc nội dung mô tả, dạng mã hay thứ tự dòng.
```

## AI-03 · [ENG-AI] Bộ chỉ số Analyze và lệnh xuất bảng số liệu

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 15/12 · **Hạn:** 15/12 · **Nhãn:** engine

Dán vào ô Mô tả:

```text
Mục tiêu: Các chỉ số mà đề yêu cầu cho từng merchant và từng kênh.
Đầu vào: docs/research/08-dataset-study.md mục F; docs/proposal/architecture.md mục 6.
Kết quả: Tỷ lệ khớp, khấu trừ và phí thực tế, tốc độ tiền về, chênh lệch chưa xử lý, số tiền còn treo và tuổi nợ; một lệnh xuất bảng số liệu và bảng quy tắc, tham số ra docs/generated/ để BA và sản phẩm lấy số.
Xong khi: Mỗi định nghĩa cho kết quả đúng với đáp án tính tay trên bộ dữ liệu mini; MCH-018 và MCH-011 có đủ chỉ số theo kênh; chạy một lệnh ra đủ hai bảng trong docs/generated/.
```

## AI-04 · [ENG-AI] Chính sách hành động, bản nháp không AI và bộ kiểm tra đầu ra

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 15/12 · **Hạn:** 16/12 · **Nhãn:** engine

Dán vào ô Mô tả:

```text
Mục tiêu: Không đầu ra sai hay có hại nào tới được người dùng.
Đầu vào: docs/proposal/architecture.md mục 4.7 và 4.9; docs/proposal/proposal.md mục 7 và 8.
Kết quả: Bảng hành động hợp lệ cho từng nguyên nhân; bản nháp không AI cho mọi ngoại lệ; bộ kiểm tra từ chối đầu ra có con số tự gõ (agent chỉ được viết tham chiếu tới bản ghi), gọi tiền đang chờ là mất, đề xuất hành động sai nguyên nhân, trích bản ghi của merchant khác, hoặc lộ dữ liệu người mua.
Xong khi: Mỗi quy tắc của bộ kiểm tra có một đầu ra xấu bị chặn trong kiểm thử; mọi ngoại lệ có bản nháp qua được bộ kiểm tra.
```

## AI-05 · [ENG-AI] Agent điều tra: công cụ, vòng lặp, prompt, chạy hàng loạt

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 17/12 · **Hạn:** 18/12 · **Nhãn:** agent

Dán vào ô Mô tả:

```text
Mục tiêu: AI tự điều tra từng ngoại lệ, độc lập với bộ quy tắc.
Đầu vào: docs/proposal/architecture.md mục 4; docs/proposal/agent-contracts.md; docs/research/10-model-cost.md.
Kết quả: Sáu công cụ chỉ đọc gắn với một merchant; vòng lặp trên Messages API; quy tắc định tuyến chọn mô hình: claude-haiku-5-5 cho ca thông thường, claude-opus-5-5 cho ca khó và cho ca thông thường không qua được kiểm tra; agent viết tham chiếu chứ không viết con số; đầu ra có cấu trúc; có cache prompt; có phương án khi mô hình từ chối; danh sách 467 ca đánh giá (367 ngoại lệ và 100 đơn đối chứng: 50 đơn đang chờ, 50 đơn khớp) được chọn xong trước lượt chạy tối 18/12.
Xong khi: Chạy thử 5 ca trên mỗi mô hình có lượng cache đọc lớn hơn 0; trên dữ liệu thật quy tắc định tuyến đánh dấu 49 trên 367 ngoại lệ là ca khó; một ca thông thường bị bộ kiểm tra từ chối thì được chạy lại đúng một lần trên mô hình mạnh; số token đo được của 20 ca đầu thay cho ước tính trong ghi chú 10; agent không được cho biết nguyên nhân hay số tiền của bộ quy tắc; tên, số điện thoại và nội dung tự do không vào prompt; lượt chạy đầy đủ đầu tiên đã được khởi chạy trong tối 18/12 và chạy qua đêm: cả 467 ca trên từng mô hình. Nếu thiếu thời gian thì bỏ mô hình thứ ba (claude-sonnet-5-5) trước, rồi đến việc tự chạy lại; khi đó ca thông thường không qua được kiểm tra sẽ chuyển cho người xử lý kèm bản nháp theo quy tắc.
```

## AI-06 · [ENG-AI] Bộ đánh giá agent so với bộ quy tắc và đóng băng bảng số liệu

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 19/12 · **Hạn:** 19/12 · **Nhãn:** agent

Dán vào ô Mô tả:

```text
Mục tiêu: Mức đồng thuận giữa AI và bộ quy tắc là một con số nêu được trong README và video. Đây là mức khớp với bộ quy tắc, không phải độ chính xác tuyệt đối.
Đầu vào: docs/proposal/architecture.md mục 4.10; docs/research/10-model-cost.md, mục What is measured next.
Kết quả: Báo cáo: tỷ lệ đồng thuận giữa agent và bộ quy tắc theo từng nguyên nhân và theo từng mô hình (chạy một lần cả 467 ca trên claude-haiku-5-5, claude-sonnet-5-5 và claude-opus-5-5); chi phí và thời gian mỗi ca; tỷ lệ ca thông thường phải chạy lại; bảng định tuyến chốt theo kết quả đo; số đơn đang chờ bị đề xuất hành động (mục tiêu là 0); 100 đơn đối chứng (50 đơn đang chờ và 50 đơn khớp); bảng số liệu bản đóng băng cho tài liệu.
Xong khi: Bộ đáp án chuẩn đạt 100%, phương án "không làm gì" bị đánh trượt; lượt chạy đầy đủ khởi chạy tối 18/12 đã hoàn tất và ghi ra báo cáo; bảng định tuyến chốt theo ba điều kiện cho từng nguyên nhân: mô hình nhỏ khớp với bộ quy tắc bằng claude-opus-5-5 hoặc chỉ kém một ca, không đề xuất hành động cho đơn đang chờ, và qua bộ kiểm tra không kém; kết quả định tuyến được ghép từ các lượt chạy đã lưu, không gọi thêm mô hình; chi phí đo được cho mỗi ngoại lệ được ghi cạnh con số ước tính 0,022 USD; bảng số liệu trong docs/generated/ được đóng băng và báo cho BA, sản phẩm và PM trong ngày 19/12. Riêng phần so sánh kênh do AI-07 bổ sung ngày 20/12.
```

## AI-07 · [ENG-AI] Khuyến nghị kênh và bảng điều khoản VPBank

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 20/12 · **Hạn:** 20/12 · **Nhãn:** engine

Dán vào ô Mô tả:

```text
Mục tiêu: Khuyến nghị kênh dựa trên số liệu, với phương án VPBank có nguồn rõ ràng.
Đầu vào: docs/proposal/architecture.md mục 7; các dòng điều khoản VPBank do thành viên sản phẩm chuẩn bị (PD-09).
Kết quả: Kết luận cho từng kênh từ các chỉ số; phần nạp bảng điều khoản VPBank, trong đó mỗi dòng có nguồn, ngày và trạng thái "đã công bố" hoặc "giả định"; phần so sánh kênh được bổ sung vào bảng số liệu.
Xong khi: Tính lại phí theo biểu phí VPBank trùng với tính tay; dòng "đã công bố" thiếu nguồn bị từ chối khi nạp; phí trong hợp đồng sandbox không bao giờ được dùng làm phí VPBank; có kiểm thử cho thấy khi phí công bố của VPBank cao hơn phí hiện tại thì VPBank không được xếp đầu; phần so sánh kênh của MCH-018 và MCH-011 được thêm vào docs/generated/ trước 15:00 ngày 20/12 và báo cho BA, sản phẩm và PM; không phần nào khác của bảng số liệu thay đổi.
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

## AI-08 · [ENG-AI] Prompt Engineering Document (sinh từ mã)

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 21/12 · **Hạn:** 21/12 · **Nhãn:** tài liệu

Dán vào ô Mô tả:

```text
Mục tiêu: Tài liệu prompt khớp đúng với mã, vì sẽ bị đối chiếu với agent ở vòng Hackathon.
Đầu vào: Prompt và tham số trong mã.
Kết quả: Tài liệu tiếng Anh (sản phẩm nộp số 8): mô hình và tham số, system prompt, ví dụ, guardrail, tình huống biên.
Xong khi: Phần chính sinh từ mã; sinh lại mà mã không đổi thì tài liệu không đổi.
```
