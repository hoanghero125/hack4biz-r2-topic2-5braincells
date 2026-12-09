# Việc của vai trò: Phân tích nghiệp vụ (BA: yêu cầu, BRD, use case)

Bảng việc trên BuildToLaunch đang trống. Hãy tạo đúng các việc dưới đây: mỗi việc một mục trên bảng, tiêu đề chép nguyên văn, phần "Mô tả" dán nguyên khối bốn dòng, các "Việc nhỏ" nhập vào ô Việc nhỏ. Quy ước chung ở [Hướng dẫn nhóm](../README.md).

Tổng cộng 8 việc. Ngày ghi theo dạng ngày/tháng, năm 2026.

| Mã | Tiêu đề | Bắt đầu | Hạn | Nhãn |
|---|---|---|---|---|
| BA-01 | [BA] Bảng truy vết yêu cầu (RTM) bản 1 | 10/12 | 11/12 | phân tích |
| BA-02 | [BA] BRD: các bên liên quan và nhu cầu người dùng | 12/12 | 13/12 | tài liệu |
| BA-03 | [BA] BRD: yêu cầu nghiệp vụ và mức ưu tiên | 13/12 | 14/12 | tài liệu |
| BA-04 | [BA] BRD: quy tắc nghiệp vụ và tham số | 14/12 | 14/12 | tài liệu |
| BA-05 | [BA] Use case và user story kèm tiêu chí chấp nhận | 12/12 | 15/12 | tài liệu |
| BA-06 | [BA] BRD: phạm vi MVP, loại trừ, giả định, rủi ro | 16/12 | 17/12 | tài liệu |
| BA-07 | [BA] Ghép BRD (.docx) hoàn chỉnh với số liệu đã chốt | 19/12 | 20/12 | tài liệu |
| BA-08 | [BA] RTM bản cuối và đối chiếu mọi tài liệu với bảng số liệu | 20/12 | 21/12 | kiểm tra |

## BA-01 · [BA] Bảng truy vết yêu cầu (RTM) bản 1

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 10/12 · **Hạn:** 11/12 · **Nhãn:** phân tích

Dán vào ô Mô tả:

```text
Mục tiêu: Không yêu cầu nào của đề bị bỏ sót.
Đầu vào: docs/research/01-assignment.md; docs/proposal/architecture.md mục 14.
Kết quả: Bảng: yêu cầu của đề (mục 6.2, 6.3, 6.4, 7 và 8) → tính năng → màn hình hoặc API → kiểm thử hoặc bằng chứng → người phụ trách.
Xong khi: Không dòng nào của Phần B bị trống; có dòng cho ca "không hành động, chờ" và cho bốn tình huống demo.
```

## BA-02 · [BA] BRD: các bên liên quan và nhu cầu người dùng

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 12/12 · **Hạn:** 13/12 · **Nhãn:** tài liệu

Dán vào ô Mô tả:

```text
Mục tiêu: Nêu rõ ai dùng sản phẩm và họ cần gì.
Đầu vào: Đề, mục 3; docs/proposal/proposal.md mục 5 và 6.
Kết quả: Mục Stakeholders and user needs của BRD, bằng tiếng Anh.
Xong khi: Có đủ năm nhóm trong đề; phân biệt người dùng với bên nhận khiếu nại (nhà cung cấp, sàn, hãng vận chuyển); nhu cầu của nhóm trọng tâm được viết cụ thể.
```

## BA-03 · [BA] BRD: yêu cầu nghiệp vụ và mức ưu tiên

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 13/12 · **Hạn:** 14/12 · **Nhãn:** tài liệu

Dán vào ô Mô tả:

```text
Mục tiêu: Mỗi yêu cầu truy được từ vấn đề tới tính năng của MVP.
Đầu vào: RTM (BA-01); bản chốt trọng tâm (PD-01).
Kết quả: Mục Business requirements and their priority của BRD, bằng tiếng Anh.
Xong khi: Mỗi yêu cầu có mã, nguồn gốc (vấn đề nào), mức ưu tiên và tính năng tương ứng; các biện pháp bảo vệ bắt buộc của mục 6.4 đều ở mức phải có.
```

## BA-04 · [BA] BRD: quy tắc nghiệp vụ và tham số

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 14/12 · **Hạn:** 14/12 · **Nhãn:** tài liệu

Dán vào ô Mô tả:

```text
Mục tiêu: Mỗi quy tắc, dung sai và ngưỡng đều có giá trị và lý do.
Đầu vào: docs/proposal/proposal.md mục 8; docs/research/08-dataset-study.md phần Rule choices.
Kết quả: Mục Business rules and parameters của BRD, bằng tiếng Anh: 14 quy tắc riêng, dung sai, ngưỡng phê duyệt, thứ tự ưu tiên.
Xong khi: Mỗi dòng có giá trị và lý do hoặc nguồn; tách quy tắc bắt buộc của đề với quy tắc riêng của nhóm; mọi giá trị trùng với đề xuất giải pháp, mục 8. Việc đối chiếu với bảng tham số sinh từ mã thuộc BA-07.
```

## BA-05 · [BA] Use case và user story kèm tiêu chí chấp nhận

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 12/12 · **Hạn:** 15/12 · **Nhãn:** tài liệu

Dán vào ô Mô tả:

```text
Mục tiêu: Các tương tác chính được mô tả với tiêu chí kiểm chứng được.
Đầu vào: docs/proposal/proposal.md mục 6; đề, mục 8 (sản phẩm số 4).
Kết quả: Bộ use case và user story bằng tiếng Anh, có thể đặt trong BRD.
Xong khi: Có ít nhất: xem tiền đã về chưa; điều tra một ngoại lệ; duyệt một hành động (một người và hai người); ca "không hành động, chờ" (ORD-02186); ca bằng chứng mâu thuẫn; xem khuyến nghị kênh; ghi nhận chấp thuận. Mỗi story có tiêu chí chấp nhận.
```

## BA-06 · [BA] BRD: phạm vi MVP, loại trừ, giả định, rủi ro

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 16/12 · **Hạn:** 17/12 · **Nhãn:** tài liệu

Dán vào ô Mô tả:

```text
Mục tiêu: Nói rõ MVP làm gì, không làm gì và dựa trên giả định nào.
Đầu vào: docs/proposal/proposal.md mục 2, 9, 13 và 15; docs/proposal/architecture.md mục 12.
Kết quả: Mục MVP scope, exclusions, assumptions and risks của BRD, bằng tiếng Anh.
Xong khi: Có lý do cho từng loại trừ (ví dụ cho vay trên doanh thu đã xác minh là lộ trình, không thuộc MVP); các giả định về VPBank và về dữ liệu gửi cho nhà cung cấp mô hình được nêu rõ; mỗi rủi ro có cách xử lý.
```

## BA-07 · [BA] Ghép BRD (.docx) hoàn chỉnh với số liệu đã chốt

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 19/12 · **Hạn:** 20/12 · **Nhãn:** tài liệu

Dán vào ô Mô tả:

```text
Mục tiêu: Một tệp BRD đủ bảy nội dung của mục 8.1.
Đầu vào: Các mục của PD-03, PD-06, BA-02 đến BA-06; sơ đồ As-Is và To-Be (PM-04, PM-05); bảng số liệu sinh từ mã (đóng băng ngày 19/12; phần so sánh kênh bổ sung ngày 20/12).
Kết quả: Tệp BRD .docx bằng tiếng Anh (sản phẩm nộp số 2).
Xong khi: Đủ bảy nội dung; thuật ngữ thống nhất trong toàn tài liệu; mọi con số trùng với bảng số liệu.
```

## BA-08 · [BA] RTM bản cuối và đối chiếu mọi tài liệu với bảng số liệu

- **Người phụ trách:** Phân tích nghiệp vụ
- **Bắt đầu:** 20/12 · **Hạn:** 21/12 · **Nhãn:** kiểm tra

Dán vào ô Mô tả:

```text
Mục tiêu: Không tài liệu nào có con số khác với mã.
Đầu vào: docs/generated/ (bảng số liệu); BRD, slide, README, kịch bản video.
Kết quả: RTM cập nhật cột bằng chứng; danh sách các chỗ đã sửa.
Xong khi: Mọi con số trong BRD, slide, README và kịch bản video trùng với bảng số liệu; mỗi yêu cầu trong RTM có bằng chứng (màn hình, kiểm thử hoặc đoạn video).
```
