Working notes of the team, not part of the submission.

# Việc của vai trò: Phân tích nghiệp vụ (BA: yêu cầu, BRD, use case)

Các việc dưới đây đã có trên bảng việc BuildToLaunch, mỗi việc một mục, với đúng tiêu đề, mô tả, người phụ trách, ngày, nhãn và việc nhỏ ghi ở đây. Người phụ trách tự cập nhật trạng thái khi bắt đầu và khi xong. Quy ước chung ở [Hướng dẫn nhóm](../README.md).

Tổng cộng 8 việc. Ngày ghi theo dạng ngày/tháng, năm 2026.

| Mã | Tiêu đề | Bắt đầu | Hạn | Nhãn |
|---|---|---|---|---|
| BA-01 | [BA] Bảng truy vết yêu cầu (RTM) bản 1 | 15/12 | 15/12 | phân tích |
| BA-02 | [BA] BRD mục 2: rà soát các bên liên quan và nhu cầu người dùng | 15/12 | 16/12 | tài liệu |
| BA-03 | [BA] BRD mục 4: rà soát yêu cầu nghiệp vụ và mức ưu tiên | 16/12 | 17/12 | tài liệu |
| BA-04 | [BA] BRD mục 5: rà soát quy tắc nghiệp vụ và tham số | 17/12 | 17/12 | tài liệu |
| BA-05 | [BA] Use case và user story kèm tiêu chí chấp nhận | 16/12 | 18/12 | tài liệu |
| BA-06 | [BA] BRD mục 6: rà soát phạm vi MVP, loại trừ, giả định, rủi ro | 18/12 | 18/12 | tài liệu |
| BA-07 | [BA] Ghép BRD (.docx) hoàn chỉnh với số liệu đã chốt | 20/12 | 21/12 | tài liệu |
| BA-08 | [BA] RTM bản cuối và đối chiếu mọi tài liệu với bảng số liệu | 21/12 | 22/12 | kiểm tra |

## BA-01 · [BA] Bảng truy vết yêu cầu (RTM) bản 1

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 15/12 · **Hạn:** 15/12 · **Nhãn:** phân tích

Mô tả trên bảng:

```text
Mục đích: Không yêu cầu nào của đề bị bỏ sót.
Kết quả bàn giao: Bảng: yêu cầu của đề (mục 6.2, 6.3, 6.4, 7 và 8) → tính năng → màn hình hoặc API → kiểm thử hoặc bằng chứng → người phụ trách.
Tiêu chí nghiệm thu:
- Không dòng nào của Phần B bị trống.
- Có dòng cho ca "không hành động, chờ" và cho bốn tình huống demo.
- Mỗi tính năng F01 đến F16 có mã, tên và một câu định nghĩa, nằm trong cùng bảng hoặc một bảng kèm theo.
Tài liệu tham khảo: docs/research/01-assignment.md; docs/proposal/architecture.md mục 14; issue GitHub #9: https://github.com/hoanghero125/hack4biz-r2-topic2-5braincells/issues/9.
```

## BA-02 · [BA] BRD mục 2: rà soát các bên liên quan và nhu cầu người dùng

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 15/12 · **Hạn:** 16/12 · **Nhãn:** tài liệu

Mô tả trên bảng:

```text
Mục đích: Nêu rõ ai dùng sản phẩm và họ cần gì.
Kết quả bàn giao: Mục 2 của BRD (Stakeholders and user needs), bằng tiếng Anh, đã rà soát và hoàn thiện từ bản nháp.
Tiêu chí nghiệm thu:
- Có đủ năm nhóm trong đề.
- Phân biệt người dùng với bên nhận khiếu nại (nhà cung cấp, sàn, hãng vận chuyển).
- Mỗi nhu cầu của nhóm trọng tâm gắn với ít nhất một yêu cầu trong RTM (BA-01).
Tài liệu tham khảo: Bản nháp BRD (docs/brd/brd.md), mục 2; Đề, mục 3; docs/proposal/proposal.md mục 5 và 6; issue GitHub #18: https://github.com/hoanghero125/hack4biz-r2-topic2-5braincells/issues/18.
```

## BA-03 · [BA] BRD mục 4: rà soát yêu cầu nghiệp vụ và mức ưu tiên

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 16/12 · **Hạn:** 17/12 · **Nhãn:** tài liệu

Mô tả trên bảng:

```text
Mục đích: Mỗi yêu cầu truy được từ vấn đề tới tính năng của MVP.
Kết quả bàn giao: Mục 4 của BRD (Business requirements and their priority), bằng tiếng Anh, đã rà soát và hoàn thiện từ bản nháp.
Tiêu chí nghiệm thu:
- Mỗi yêu cầu có mã, nguồn gốc (vấn đề nào), mức ưu tiên và tính năng tương ứng.
- Các biện pháp bảo vệ bắt buộc của mục 6.4 đều ở mức phải có.
- Cột nhóm tính năng dùng mã F01 đến F16 theo danh sách của BA-01.
Tài liệu tham khảo: Bản nháp BRD (docs/brd/brd.md), mục 4; RTM (BA-01); bản chốt trọng tâm (PD-01).
```

## BA-04 · [BA] BRD mục 5: rà soát quy tắc nghiệp vụ và tham số

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 17/12 · **Hạn:** 17/12 · **Nhãn:** tài liệu

Mô tả trên bảng:

```text
Mục đích: Mỗi quy tắc, dung sai và ngưỡng đều có giá trị và lý do.
Kết quả bàn giao: Mục 5 của BRD (Business rules and parameters), bằng tiếng Anh, đã rà soát và hoàn thiện từ bản nháp.
Tiêu chí nghiệm thu:
- Mỗi dòng có giá trị và lý do hoặc nguồn.
- Quy tắc bắt buộc của đề được tách khỏi quy tắc riêng của nhóm.
- Mọi giá trị trùng với đề xuất giải pháp, mục 8.
Tài liệu tham khảo: Bản nháp BRD (docs/brd/brd.md), mục 5; docs/proposal/proposal.md mục 8; docs/research/08-dataset-study.md phần Rule choices.
```

## BA-05 · [BA] Use case và user story kèm tiêu chí chấp nhận

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 16/12 · **Hạn:** 18/12 · **Nhãn:** tài liệu

Mô tả trên bảng:

```text
Mục đích: Các tương tác chính được mô tả với tiêu chí kiểm chứng được.
Kết quả bàn giao: Bộ use case và user story bằng tiếng Anh, có thể đặt trong BRD.
Tiêu chí nghiệm thu:
- Bộ có ít nhất các trường hợp: xem tiền đã về chưa; điều tra một ngoại lệ; duyệt một hành động (một người và hai người); ca "không hành động, chờ" (ORD-02186); tình huống biên; xem khuyến nghị kênh; ghi nhận chấp thuận.
- Mỗi story có tiêu chí chấp nhận.
Tài liệu tham khảo: docs/proposal/proposal.md mục 6; đề, mục 8 (sản phẩm số 4).
```

## BA-06 · [BA] BRD mục 6: rà soát phạm vi MVP, loại trừ, giả định, rủi ro

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 18/12 · **Hạn:** 18/12 · **Nhãn:** tài liệu

Mô tả trên bảng:

```text
Mục đích: Nói rõ MVP làm gì, không làm gì và dựa trên giả định nào.
Kết quả bàn giao: Mục 6 của BRD (MVP scope, exclusions, assumptions and risks), bằng tiếng Anh, đã rà soát và hoàn thiện từ bản nháp.
Tiêu chí nghiệm thu:
- Mỗi loại trừ có lý do (ví dụ cho vay trên doanh thu đã xác minh là lộ trình, không thuộc MVP).
- Các giả định về VPBank và về dữ liệu gửi cho nhà cung cấp mô hình được nêu rõ.
- Mỗi rủi ro có cách xử lý.
Tài liệu tham khảo: Bản nháp BRD (docs/brd/brd.md), mục 6; docs/proposal/proposal.md mục 2, 9, 13 và 15; docs/proposal/architecture.md mục 12.
```

## BA-07 · [BA] Ghép BRD (.docx) hoàn chỉnh với số liệu đã chốt

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 20/12 · **Hạn:** 21/12 · **Nhãn:** tài liệu

Mô tả trên bảng:

```text
Mục đích: Có một tệp BRD đủ bảy nội dung của mục 8.1.
Kết quả bàn giao: Tệp BRD .docx bằng tiếng Anh (sản phẩm nộp số 2), bản cuối ngày 21/12.
Tiêu chí nghiệm thu:
- BRD có đủ bảy nội dung.
- Mỗi khái niệm chỉ có một tên trong toàn tài liệu, khớp với mục "Words used here" của đề xuất giải pháp.
- Mọi con số trùng với bảng số liệu.
Tài liệu tham khảo: Bản nháp BRD (docs/brd/brd.md) sau khi các mục đã được rà soát ở PD-03, PD-06 và BA-02 đến BA-06; sơ đồ As-Is và To-Be (PM-04, PM-05); bảng số liệu sinh từ mã (đóng băng một lần vào cuối ngày 20/12, phần so sánh kênh được bổ sung trước 15:00 ngày 20/12).
```

## BA-08 · [BA] RTM bản cuối và đối chiếu mọi tài liệu với bảng số liệu

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 21/12 · **Hạn:** 22/12 · **Nhãn:** kiểm tra

Mô tả trên bảng:

```text
Mục đích: Không tài liệu nào có con số khác với mã.
Kết quả bàn giao: RTM cập nhật cột bằng chứng; danh sách các chỗ đã sửa; việc đối chiếu chạy trong ngày 21/12 và 22/12.
Tiêu chí nghiệm thu:
- Mọi con số trong BRD, slide, README và kịch bản video trùng với bảng số liệu.
- Mỗi yêu cầu trong RTM có bằng chứng (màn hình, kiểm thử hoặc đoạn video).
Tài liệu tham khảo: docs/generated/ (bảng số liệu); BRD, slide, README, kịch bản video.
```
