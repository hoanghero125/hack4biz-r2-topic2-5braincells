# Việc của vai trò: Kỹ sư AI và dữ liệu (bộ quy tắc, agent, đánh giá)

Các việc dưới đây đã có trên bảng việc BuildToLaunch, mỗi việc một mục, với đúng tiêu đề, mô tả, người phụ trách, ngày, nhãn và việc nhỏ ghi ở đây. Người phụ trách tự cập nhật trạng thái khi bắt đầu và khi xong. Quy ước chung ở [Hướng dẫn nhóm](../README.md).

Tổng cộng 11 việc. Ngày ghi theo dạng ngày/tháng, năm 2026.

| Mã | Tiêu đề | Bắt đầu | Hạn | Nhãn |
|---|---|---|---|---|
| ENG-01 | [ENG] Engine Phụ lục A: tiền phải nhận và ngày tiền về (đạt 50/50) (đồng phụ trách) | 11/12 | 11/12 | engine |
| AI-01 | [ENG-AI] Bộ dữ liệu mini cho kiểm thử tự động | 15/12 | 15/12 | kiểm thử |
| AI-09 | [ENG-AI] Quy tắc nguyên nhân gốc cho bốn tình huống demo | 15/12 | 15/12 | engine |
| AI-02 | [ENG-AI] Khớp bản ghi, phân loại dòng ngân hàng, nguyên nhân gốc và số tiền chênh lệch | 15/12 | 16/12 | engine |
| AI-03 | [ENG-AI] Bộ chỉ số Analyze và lệnh xuất bảng số liệu | 17/12 | 17/12 | engine |
| AI-04 | [ENG-AI] Chính sách hành động, bản nháp không AI và bộ kiểm tra đầu ra | 17/12 | 18/12 | engine |
| AI-05 | [ENG-AI] Agent điều tra: công cụ, vòng lặp, prompt, chạy hàng loạt | 18/12 | 19/12 | agent |
| AI-07 | [ENG-AI] Khuyến nghị kênh và bảng điều khoản VPBank | 19/12 | 20/12 | engine |
| AI-06 | [ENG-AI] Bộ đánh giá agent so với bộ quy tắc và đóng băng bảng số liệu | 20/12 | 20/12 | agent |
| ENG-02 | [ENG] Hoàn thiện, kiểm thử đầu-cuối, README và commit nộp bài (đồng phụ trách) | 20/12 | 21/12 | phát hành |
| AI-08 | [ENG-AI] Prompt Engineering Document (sinh từ mã) | 21/12 | 21/12 | tài liệu |

## ENG-01 · [ENG] Engine Phụ lục A: tiền phải nhận và ngày tiền về (đạt 50/50)

- **Người phụ trách:** Kỹ sư fullstack và Kỹ sư AI và dữ liệu
- **Bắt đầu:** 11/12 · **Hạn:** 11/12 · **Nhãn:** engine

Mô tả trên bảng:

```text
Mục đích: Cung cấp bộ quy tắc tính toán theo Phụ lục A làm nền tảng số liệu cho toàn bộ sản phẩm.
Kết quả bàn giao: Gói mra gồm phần nạp dữ liệu, lịch ngày làm việc, quy tắc làm tròn và dự báo; một lệnh in kết quả đối chiếu với bộ luyện tập và ghi một dòng cho mỗi đơn; bộ kiểm thử tự động.
Tiêu chí nghiệm thu:
- Lệnh npm run check cho kết quả 50/50 ở cả hai cột (số tiền và ngày).
- ORD-00047 ra 418.460 ₫ và ngày 14/09; ORD-02186 ra 120.990 ₫ và ngày 02/12.
- Kiểm thử lịch và làm tròn chạy được mà không cần dữ liệu.
- CI xanh.
- Phần lõi không có phép tính số thực.
Tài liệu tham khảo: docs/research/03-payout-rules.md; docs/proposal/architecture.md mục 3.1, 3.2 và 11 (hạng mục 1); research/dataset-study/scripts/ để tham khảo quy tắc, không chép cấu trúc.
```

Việc nhỏ:

- Kỹ sư fullstack: tệp dự án, nạp dữ liệu, lệnh chạy, CI
- Kỹ sư AI và dữ liệu: lịch, làm tròn, dự báo và kiểm thử

## AI-01 · [ENG-AI] Bộ dữ liệu mini cho kiểm thử tự động

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 15/12 · **Hạn:** 15/12 · **Nhãn:** kiểm thử

Mô tả trên bảng:

```text
Mục đích: Bảo đảm CI chạy được dù dữ liệu của BTC không nằm trong repo.
Kết quả bàn giao: Bộ dữ liệu viết tay: mỗi nguyên nhân một đơn, các ca trông giống nhưng không phải, đơn có hai vấn đề, các mép lịch (ngày lễ 02/09, cuối tuần, sau giờ chốt trong ngày).
Tiêu chí nghiệm thu:
- Phần nạp dữ liệu đọc được bộ này.
- Các kiểm thử dùng bộ này chạy trên GitHub.
Tài liệu tham khảo: docs/proposal/architecture.md mục 9 và 11 (hạng mục 2); docs/research/08-dataset-study.md mục A.3 và A.5.
```

## AI-09 · [ENG-AI] Quy tắc nguyên nhân gốc cho bốn tình huống demo

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 15/12 · **Hạn:** 15/12 · **Nhãn:** engine

Mô tả trên bảng:

```text
Mục đích: Bốn tình huống demo có quy tắc xác định nguyên nhân, làm cơ sở cho backlog triển khai.
Kết quả bàn giao: Quy tắc cho COD_NOT_REMITTED, DUPLICATE_CAPTURE, IN_TRANSIT và STALE_FEE_SCHEDULE, viết từ các tình huống mẫu của đề bài: điều kiện nhận biết, bản ghi dùng làm bằng chứng và cách tính số tiền.
Tiêu chí nghiệm thu:
- Mỗi quy tắc cho đúng kết quả trên đơn mẫu của nó: ORD-00047, ORD-00373, ORD-02186 và ORD-02095.
- Không quy tắc nào đọc nội dung mô tả, dạng mã hay thứ tự dòng.
- Bốn quy tắc được viết xong trước 20:00 ngày 15/12.
Tài liệu tham khảo: docs/research/08-dataset-study.md; docs/research/04-demo-situations.md; research/dataset-study/scripts/; issue GitHub #10: https://github.com/hoanghero125/hack4biz-r2-topic2-5braincells/issues/10.
```

## AI-02 · [ENG-AI] Khớp bản ghi, phân loại dòng ngân hàng, nguyên nhân gốc và số tiền chênh lệch

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 15/12 · **Hạn:** 16/12 · **Nhãn:** engine

Mô tả trên bảng:

```text
Mục đích: Mỗi đơn có kết luận: khớp, đang trong hạn, hoặc ngoại lệ với nguyên nhân và số tiền.
Kết quả bàn giao: Phần khớp đơn với thanh toán (mã phía cổng được ưu tiên hơn liên kết của hệ thống bán hàng, tức OMS), dòng chi trả, dòng ngân hàng (phân loại theo đối tác, không theo nội dung) và sổ; mọi phát hiện trên một đơn được gộp về một nguyên nhân chính; số tiền chênh lệch được xác định ở cấp đơn.
Tiêu chí nghiệm thu:
- Trên dữ liệu thật: 1.813 đơn khớp, 220 đơn đang chờ (219 đơn còn trong hạn chi trả và 1 đơn COD chưa giao), 367 ngoại lệ.
- Người bán còn thiếu 62.569.719 ₫ và đang giữ thừa 17.436.254 ₫.
- Các đơn mẫu: ORD-00373 ra thừa 922.807 ₫; ORD-02095 ra nguyên nhân sổ dùng biểu phí cũ với 6.712 ₫ chênh trên sổ và không thiếu tiền; tình huống biên ORD-01482/ORD-01483 (hai mã định danh mâu thuẫn) được gắn nhãn bằng chứng mâu thuẫn, với 1.918.000 ₫ tạm tính.
- 20 trên 20 ví dụ mẫu kiểm tra được cho kết quả đúng.
- Không quy tắc nào đọc nội dung mô tả, dạng mã hay thứ tự dòng.
Tài liệu tham khảo: docs/research/08-dataset-study.md (A.3, B, D10 và phần Rule choices); docs/proposal/architecture.md mục 3.3 đến 3.7.
```

## AI-03 · [ENG-AI] Bộ chỉ số Analyze và lệnh xuất bảng số liệu

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 17/12 · **Hạn:** 17/12 · **Nhãn:** engine

Mô tả trên bảng:

```text
Mục đích: Cung cấp các chỉ số mà đề yêu cầu cho từng merchant và từng kênh.
Kết quả bàn giao: Tỷ lệ khớp, khấu trừ và phí thực tế, tốc độ tiền về, chênh lệch chưa xử lý, số tiền còn treo và tuổi nợ; một lệnh xuất bảng số liệu và bảng quy tắc, tham số ra docs/generated/ để BA và sản phẩm lấy số.
Tiêu chí nghiệm thu:
- Mỗi định nghĩa cho kết quả đúng với đáp án tính tay trên bộ dữ liệu mini.
- MCH-018 và MCH-011 có đủ chỉ số theo kênh.
- Chạy một lệnh ra đủ hai bảng trong docs/generated/.
Tài liệu tham khảo: docs/research/08-dataset-study.md mục F; docs/proposal/architecture.md mục 6.
```

## AI-04 · [ENG-AI] Chính sách hành động, bản nháp không AI và bộ kiểm tra đầu ra

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 17/12 · **Hạn:** 18/12 · **Nhãn:** engine

Mô tả trên bảng:

```text
Mục đích: Không đầu ra sai hoặc có hại nào đến được người dùng.
Kết quả bàn giao: Bảng hành động hợp lệ cho từng nguyên nhân; bản nháp không AI cho mọi ngoại lệ; bộ kiểm tra từ chối đầu ra có con số tự gõ (agent chỉ được viết tham chiếu tới bản ghi), gọi tiền đang chờ là mất, đề xuất hành động sai nguyên nhân, trích bản ghi của merchant khác, hoặc lộ dữ liệu người mua.
Tiêu chí nghiệm thu:
- Mỗi quy tắc của bộ kiểm tra có một đầu ra xấu bị chặn trong kiểm thử.
- Mọi ngoại lệ có bản nháp qua được bộ kiểm tra.
Tài liệu tham khảo: docs/proposal/architecture.md mục 4.7 và 4.9; docs/proposal/proposal.md mục 7 và 8.
```

## AI-05 · [ENG-AI] Agent điều tra: công cụ, vòng lặp, prompt, chạy hàng loạt

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 18/12 · **Hạn:** 19/12 · **Nhãn:** agent

Mô tả trên bảng:

```text
Mục đích: AI tự điều tra từng ngoại lệ, độc lập với bộ quy tắc.
Kết quả bàn giao: Sáu công cụ chỉ đọc gắn với một merchant; vòng lặp trên Messages API; quy tắc định tuyến chọn mô hình: claude-haiku-5-5 cho ca thông thường, claude-opus-5-5 cho ca khó và cho ca thông thường không qua được kiểm tra; agent viết tham chiếu chứ không viết con số; đầu ra có cấu trúc; có cache prompt; có phương án khi mô hình từ chối; danh sách 467 ca đánh giá (367 ngoại lệ và 100 đơn đối chứng: 50 đơn đang chờ, 50 đơn khớp) được chọn xong trước lượt chạy tối 19/12; phương án cắt giảm khi thiếu thời gian: bỏ cơ chế tự chạy lại (ca thông thường không qua kiểm tra chuyển cho người xử lý kèm bản nháp theo quy tắc).
Tiêu chí nghiệm thu:
- Chạy thử 5 ca trên mỗi mô hình, lượng cache đọc lớn hơn 0.
- Số token đo được của 20 ca đầu tiên thay cho số ước tính trong ghi chú 10.
- Trên dữ liệu thật, quy tắc định tuyến đánh dấu 49 trên 367 ngoại lệ là ca khó.
- Một ca thông thường bị bộ kiểm tra từ chối được chạy lại đúng một lần trên mô hình mạnh.
- Prompt không chứa nguyên nhân, số tiền của bộ quy tắc, tên, số điện thoại hay nội dung tự do.
- Lượt chạy đầy đủ đầu tiên (467 ca trên mỗi mô hình trong hai mô hình claude-haiku-5-5 và claude-opus-5-5) được khởi chạy trong tối 19/12.
Tài liệu tham khảo: docs/proposal/architecture.md mục 4; docs/proposal/agent-contracts.md; docs/research/10-model-cost.md.
```

## AI-07 · [ENG-AI] Khuyến nghị kênh và bảng điều khoản VPBank

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 19/12 · **Hạn:** 20/12 · **Nhãn:** engine

Mô tả trên bảng:

```text
Mục đích: Khuyến nghị kênh dựa trên số liệu, với phương án VPBank có nguồn rõ ràng.
Kết quả bàn giao: Kết luận cho từng kênh từ các chỉ số; phần nạp bảng điều khoản VPBank, trong đó mỗi dòng có nguồn, ngày và trạng thái "đã công bố" hoặc "giả định"; phần so sánh kênh được bổ sung vào bảng số liệu.
Tiêu chí nghiệm thu:
- Tính lại phí theo biểu phí VPBank trùng với tính tay.
- Dòng "đã công bố" thiếu nguồn bị từ chối khi nạp.
- Có kiểm thử xác nhận không giá trị nào trong bảng điều khoản VPBank được lấy từ hợp đồng sandbox.
- Có kiểm thử cho thấy khi phí công bố của VPBank cao hơn phí hiện tại thì VPBank không được xếp đầu.
- Phần so sánh kênh của MCH-018 và MCH-011 được thêm vào docs/generated/ trước 15:00 ngày 20/12, trước thời điểm đóng băng cuối ngày 20/12 (AI-06), và báo cho BA, sản phẩm và PM.
- Không phần nào khác của bảng số liệu thay đổi.
Tài liệu tham khảo: docs/proposal/architecture.md mục 7; các dòng điều khoản VPBank do thành viên sản phẩm chuẩn bị (PD-09).
```

## AI-06 · [ENG-AI] Bộ đánh giá agent so với bộ quy tắc và đóng băng bảng số liệu

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 20/12 · **Hạn:** 20/12 · **Nhãn:** agent

Mô tả trên bảng:

```text
Mục đích: Có một con số về mức đồng thuận giữa AI và bộ quy tắc để nêu trong README và video, trình bày đúng là mức khớp với bộ quy tắc chứ không phải độ chính xác tuyệt đối.
Kết quả bàn giao: Báo cáo: tỷ lệ đồng thuận giữa agent và bộ quy tắc theo từng nguyên nhân và theo từng mô hình (chạy một lần cả 467 ca trên claude-haiku-5-5 và claude-opus-5-5; chỉ thêm claude-sonnet-5-5 nếu còn thời gian); chi phí và thời gian mỗi ca; tỷ lệ ca thông thường phải chạy lại; bảng định tuyến chốt theo kết quả đo; số đơn đang chờ bị đề xuất hành động (mục tiêu là 0); 100 đơn đối chứng (50 đơn đang chờ và 50 đơn khớp); bảng số liệu bản đóng băng cho tài liệu.
Tiêu chí nghiệm thu:
- Bộ đáp án chuẩn đạt 100%, phương án "không làm gì" bị đánh trượt.
- Lượt chạy đầy đủ khởi chạy tối 19/12 đã hoàn tất và ghi ra báo cáo.
- Kết quả định tuyến được ghép từ các lượt chạy đã lưu, không gọi thêm mô hình.
- Bảng định tuyến chốt theo ba điều kiện cho từng nguyên nhân: mô hình nhỏ khớp với bộ quy tắc bằng claude-opus-5-5 hoặc chỉ kém một ca, không đề xuất hành động cho đơn đang chờ, và qua bộ kiểm tra không kém.
- Chi phí đo được cho mỗi ngoại lệ được ghi cạnh con số ước tính 0,022 USD.
- Bảng số liệu trong docs/generated/ được đóng băng một lần vào cuối ngày 20/12, đã gồm phần so sánh kênh do AI-07 bổ sung trước 15:00 ngày 20/12, và thông báo cho BA, sản phẩm và PM.
Tài liệu tham khảo: docs/proposal/architecture.md mục 4.10; docs/research/10-model-cost.md, mục What is measured next.
```

## ENG-02 · [ENG] Hoàn thiện, kiểm thử đầu-cuối, README và commit nộp bài

- **Người phụ trách:** Kỹ sư fullstack và Kỹ sư AI và dữ liệu
- **Bắt đầu:** 20/12 · **Hạn:** 21/12 · **Nhãn:** phát hành

Mô tả trên bảng:

```text
Mục đích: Có một commit nộp bài mà giám khảo chạy được từ README.
Kết quả bàn giao: README gồm cài đặt, giả định, giới hạn và mục Testing (bốn tình huống, hai góc nhìn merchant, các tình huống biên) với các bảng số liệu sinh từ mã; kiểm thử đầu-cuối; pull request phát hành và tag.
Tiêu chí nghiệm thu:
- Một bản clone mới, sau khi đặt bộ dữ liệu của BTC vào đúng chỗ, chạy được bằng ba lệnh trong README mà không cần API key.
- Kiểm thử đầu-cuối đạt trên commit phát hành.
- Commit phát hành được gắn tag, và mã commit trong README trùng với tag đó.
Tài liệu tham khảo: docs/proposal/architecture.md mục 9, 10 và 11; đề, mục 8 (sản phẩm số 9 và 10).
```

Việc nhỏ:

- Kỹ sư fullstack: nối màn Khuyến nghị kênh với phần khuyến nghị thật (20/12), kiểm thử đầu-cuối, hướng dẫn cài đặt, phát hành
- Kỹ sư AI và dữ liệu: mục Testing, lượt đánh giá cuối trên commit phát hành

## AI-08 · [ENG-AI] Prompt Engineering Document (sinh từ mã)

- **Người phụ trách:** Kỹ sư AI và dữ liệu
- **Bắt đầu:** 21/12 · **Hạn:** 21/12 · **Nhãn:** tài liệu

Mô tả trên bảng:

```text
Mục đích: Tài liệu prompt khớp đúng với mã, vì sẽ được đối chiếu với agent ở vòng Hackathon.
Kết quả bàn giao: Tài liệu tiếng Anh (sản phẩm nộp số 8): mô hình và tham số, system prompt, ví dụ, guardrail, tình huống biên.
Tiêu chí nghiệm thu:
- Phần chính được sinh từ mã.
- Sinh lại khi mã không đổi thì tài liệu không đổi.
Tài liệu tham khảo: Prompt và tham số trong mã.
```
