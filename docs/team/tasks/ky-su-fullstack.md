Working notes of the team, not part of the submission.

# Việc của vai trò: Kỹ sư fullstack (API, giao diện, luồng duyệt)

Các việc dưới đây đã có trên bảng việc BuildToLaunch, mỗi việc một mục, với đúng tiêu đề, mô tả, người phụ trách, ngày, nhãn và việc nhỏ ghi ở đây. Người phụ trách tự cập nhật trạng thái khi bắt đầu và khi xong. Quy ước chung ở [Hướng dẫn nhóm](../README.md).

Tổng cộng 21 việc. Ngày ghi theo dạng ngày/tháng, năm 2026.

| Mã | Tiêu đề | Bắt đầu | Hạn | Nhãn |
|---|---|---|---|---|
| ENG-01 | [ENG] Engine Phụ lục A: tiền phải nhận và ngày tiền về (đạt 50/50) (đồng phụ trách) | 11/12 | 11/12 | engine |
| FS-01 | [ENG-FS] Kết nối repo GitHub với Space và ghi lại quy tắc nhánh | 14/12 | 15/12 | vận hành |
| FS-12 | [ENG-FS] Chốt stack và dựng khung dự án | 14/12 | 15/12 | backend |
| FS-02 | [ENG-FS] Hợp đồng API và bản stub | 15/12 | 15/12 | backend |
| FS-13 | [ENG-FS] Quy tắc cho bốn tình huống demo: đối chiếu, nguyên nhân và số tiền chênh lệch | 15/12 | 15/12 | engine |
| FS-17 | [BA] Bản nháp BRD đầy đủ để BA và sản phẩm rà soát | 15/12 | 15/12 | tài liệu |
| FS-05 | [ENG-FS] Chuẩn bị API key Anthropic và hạn mức khoảng 150 USD | 14/12 | 16/12 | vận hành |
| FS-03 | [ENG-FS] Khung giao diện song ngữ và màn Đơn hàng | 15/12 | 16/12 | giao diện |
| FS-18 | [PD] Nghiên cứu thị trường bổ sung: SME bán lẻ đa kênh | 15/12 | 16/12 | tài liệu |
| FS-04 | [ENG-FS] Kho luồng duyệt: đề xuất, phê duyệt, chấp thuận, nhật ký kiểm toán | 16/12 | 16/12 | luồng duyệt |
| FS-19 | [ENG-FS] Chính sách hành động và bản nháp không AI | 16/12 | 16/12 | engine |
| FS-06 | [ENG-FS] Màn Hồ sơ đơn, Việc cần làm và Đang chờ | 16/12 | 17/12 | giao diện |
| FS-07 | [ENG-FS] Duyệt hai người, quyết định khi bằng chứng mâu thuẫn, chấp thuận trên màn hình | 17/12 | 17/12 | luồng duyệt |
| FS-14 | [ENG-FS] 16 nguyên nhân còn lại, phân loại dòng ngân hàng và tổng theo nguyên nhân | 17/12 | 18/12 | engine |
| FS-15 | [ENG-FS] Bộ dữ liệu mini cho kiểm thử tự động | 17/12 | 18/12 | kiểm thử |
| FS-09 | [ENG-FS] Tab Điều tra | 18/12 | 18/12 | giao diện |
| FS-16 | [ENG-FS] Bộ chỉ số Analyze và lệnh xuất bảng số liệu | 18/12 | 19/12 | engine |
| FS-08 | [ENG-FS] Màn Analyze: chỉ số theo merchant và kênh | 19/12 | 19/12 | giao diện |
| FS-10 | [ENG-FS] Màn Khuyến nghị kênh, phương án VPBank, màn ngân hàng và chấp thuận | 19/12 | 20/12 | giao diện |
| FS-11 | [ENG-FS] Tài liệu API (sinh từ mã) | 20/12 | 20/12 | tài liệu |
| ENG-02 | [ENG] Hoàn thiện, kiểm thử đầu-cuối, README và commit nộp bài (đồng phụ trách) | 20/12 | 21/12 | phát hành |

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

## FS-01 · [ENG-FS] Kết nối repo GitHub với Space và ghi lại quy tắc nhánh

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 14/12 · **Hạn:** 15/12 · **Nhãn:** vận hành

Mô tả trên bảng:

```text
Mục đích: Đồng bộ trạng thái công việc giữa GitHub và bảng việc của nhóm, và thống nhất quy ước đặt tên nhánh.
Kết quả bàn giao: Space được kết nối với repo hack4biz-r2-topic2-5braincells; mục 5 của hướng dẫn nhóm được cập nhật quy ước tên nhánh.
Tiêu chí nghiệm thu:
- Trang Cài đặt → GitHub của Space hiển thị repo đã kết nối.
- Một pull request thử vào nhánh develop, mở trên nhánh của một việc, làm việc đó chuyển sang "Đang làm".
- Kết quả của lần thử (có hoặc không chuyển trạng thái) được ghi vào hướng dẫn nhóm, mục 5.
- Định dạng tên nhánh do bảng cấp cho mỗi việc được ghi lại trong hướng dẫn nhóm.
Tài liệu tham khảo: docs/research/07-buildtolaunch.md.
```

## FS-12 · [ENG-FS] Chốt stack và dựng khung dự án

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 14/12 · **Hạn:** 15/12 · **Nhãn:** backend

Mô tả trên bảng:

```text
Mục đích: Cả nhóm dùng chung một bộ công nghệ và một khung dự án, để phần lõi và giao diện được phát triển song song.
Kết quả bàn giao: Stack được ghi trong đề xuất giải pháp (mục 11); khung backend (Python, FastAPI) và khung frontend (React, TypeScript, Vite) nằm trên nhánh develop, kèm lệnh cài đặt, kiểm thử và CI.
Tiêu chí nghiệm thu:
- Một bản clone mới chạy được npm run setup, npm test và npm run lint mà không có lỗi.
- CI chạy và đạt trên pull request của khung dự án.
- README ghi cách cài đặt và cách chạy.
Tài liệu tham khảo: docs/proposal/proposal.md mục 11; docs/proposal/architecture.md mục 10.
```

## FS-02 · [ENG-FS] Hợp đồng API và bản stub

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 15/12 · **Hạn:** 15/12 · **Nhãn:** backend

Mô tả trên bảng:

```text
Mục đích: Cho phép giao diện và phần lõi phát triển song song dựa trên một hợp đồng chung.
Kết quả bàn giao: Các route trả dữ liệu mẫu đúng cấu trúc và mã lỗi; tệp OpenAPI sinh từ mã; kiểu dữ liệu cho giao diện sinh tự động.
Tiêu chí nghiệm thu:
- Kiểm thử phát hiện lệch hợp đồng đạt.
- Giao diện gọi được stub mà không cần phần lõi.
Tài liệu tham khảo: docs/proposal/architecture.md mục 8.1 và 8.2.
```

## FS-13 · [ENG-FS] Quy tắc cho bốn tình huống demo: đối chiếu, nguyên nhân và số tiền chênh lệch

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 15/12 · **Hạn:** 15/12 · **Nhãn:** engine

Mô tả trên bảng:

```text
Mục đích: Bốn tình huống demo và tình huống biên có kết luận từ bộ quy tắc chung, làm nền cho API, màn hình và agent.
Kết quả bàn giao: Các bước đối chiếu, lập bằng chứng, xác định nguyên nhân và tính số tiền chênh lệch ở cấp đơn, chạy trên cả 2.400 đơn; quy tắc cho IN_TRANSIT, COD_NOT_REMITTED, DUPLICATE_CAPTURE, STALE_FEE_SCHEDULE và trường hợp gắn nhầm thanh toán (ORDER_MAPPING_ERROR); lệnh mra assess xuất mỗi đơn một dòng.
Tiêu chí nghiệm thu:
- Trên dữ liệu thật: IN_TRANSIT 220 đơn; COD_NOT_REMITTED 25 đơn, thiếu 19.657.460 ₫; DUPLICATE_CAPTURE 15 đơn, thừa 9.078.128 ₫; STALE_FEE_SCHEDULE 15 đơn, không thiếu tiền.
- ORD-00047 ra thiếu 418.460 ₫; ORD-00373 ra thừa 922.807 ₫; ORD-02186 ra đang trong hạn, không có hành động; ORD-02095 ra chênh 6.712 ₫ trên sổ và không thiếu tiền; cặp ORD-01482/ORD-01483 ra một phát hiện chung, chờ người quyết định.
- Không quy tắc nào dùng mã đơn, mã merchant, hay chỉ dựa vào nội dung mô tả.
- Đơn có chênh lệch nhưng chưa có quy tắc được đánh dấu "chưa rõ nguyên nhân" và không bị tính là khớp.
Tài liệu tham khảo: docs/proposal/architecture.md mục 3.3, 3.5, 3.6 và 8.4; docs/research/08-dataset-study.md; docs/research/04-demo-situations.md; issue GitHub #10: https://github.com/hoanghero125/hack4biz-r2-topic2-5braincells/issues/10.
```

## FS-17 · [BA] Bản nháp BRD đầy đủ để BA và sản phẩm rà soát

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 15/12 · **Hạn:** 15/12 · **Nhãn:** tài liệu

Mô tả trên bảng:

```text
Mục đích: BA và thành viên sản phẩm có một bản BRD đủ bảy nội dung để rà soát và hoàn thiện, thay vì viết từ đầu.
Kết quả bàn giao: Tệp docs/brd/brd.md bằng tiếng Anh, đủ bảy nội dung theo thứ tự của đề, kèm phụ lục thuật ngữ, nguồn tham chiếu và danh sách các điểm cần nhóm quyết định.
Tiêu chí nghiệm thu:
- Mỗi con số có nguồn ngay trong câu hoặc dòng chứa nó.
- Ba loại thông tin được tách rõ: nghiên cứu thị trường có nguồn và ngày; quan sát từ dữ liệu của BTC; giả định.
- Mỗi yêu cầu bắt buộc ở mục 6, 6.3, 6.4 và 7 của đề có một dòng trong bảng yêu cầu, kèm mức ưu tiên.
- Mọi con số trong bản nháp đã được một người khác đối chiếu với tài liệu nguồn.
Tài liệu tham khảo: Đề, mục 8.1; docs/proposal/revia-de-xuat-nhom.md; docs/proposal/proposal.md; docs/proposal/architecture.md mục 14; docs/research/08-dataset-study.md; docs/research/09-market-research.md.
```

## FS-05 · [ENG-FS] Chuẩn bị API key Anthropic và hạn mức khoảng 150 USD

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 14/12 · **Hạn:** 16/12 · **Nhãn:** vận hành

Mô tả trên bảng:

```text
Mục đích: Có khóa API hoạt động để phần agent bắt đầu từ ngày 16/12.
Kết quả bàn giao: Tài khoản Claude Console có khoảng 150 USD; khóa API đặt trên máy của hai kỹ sư, không đưa vào repo.
Tiêu chí nghiệm thu:
- Tệp .env không nằm trong git.
- Lời gọi thử thành công trên máy của cả hai kỹ sư.
Tài liệu tham khảo: docs/proposal/proposal.md mục 11 (chi phí ước tính); docs/proposal/architecture.md mục 4.5; docs/research/10-model-cost.md; issue GitHub #13: https://github.com/hoanghero125/hack4biz-r2-topic2-5braincells/issues/13.
```

## FS-03 · [ENG-FS] Khung giao diện song ngữ và màn Đơn hàng

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 15/12 · **Hạn:** 16/12 · **Nhãn:** giao diện

Mô tả trên bảng:

```text
Mục đích: Có khung giao diện làm nền để dựng các màn tiếp theo.
Kết quả bàn giao: Bố cục, điều hướng, chuyển ngôn ngữ, đăng nhập demo và màn danh sách đơn.
Tiêu chí nghiệm thu:
- Chuyển ngôn ngữ Việt/Anh hoạt động ở mọi vị trí hiển thị văn bản.
- Danh sách đơn phân trang, sắp xếp và lọc được trên API thật, ở cả chế độ dữ liệu mẫu và chế độ dữ liệu của BTC.
- Bản build báo lỗi khi thiếu một bản dịch.
Tài liệu tham khảo: Wireframe (PD-02); docs/proposal/architecture.md mục 8.3.
```

## FS-18 · [PD] Nghiên cứu thị trường bổ sung: SME bán lẻ đa kênh

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 15/12 · **Hạn:** 16/12 · **Nhãn:** tài liệu

Mô tả trên bảng:

```text
Mục đích: Phần thị trường của BRD và slide có bằng chứng cho đúng nhóm khách hàng nhóm đã chốt ngày 14/12.
Kết quả bàn giao: Ghi chú docs/research/11-market-sme-multichannel.md và tệp nguồn đi kèm: định nghĩa và quy mô SME bán lẻ, mức độ bán đa kênh, cách thu tiền và chu kỳ trả tiền của từng kênh, nhân sự kế toán và công cụ đối soát đang dùng, các giải pháp hiện có, quy định liên quan.
Tiêu chí nghiệm thu:
- Mỗi dữ kiện có nguồn, ngày công bố và ngày truy cập; nguồn đã được mở và đọc, không dựa vào phần tóm tắt của công cụ tìm kiếm.
- Câu hỏi nào không tìm được nguồn thì được ghi rõ là khoảng trống.
- Có mục riêng cho các phát hiện đi ngược với lựa chọn của nhóm.
Tài liệu tham khảo: docs/proposal/revia-de-xuat-nhom.md; docs/research/09-market-research.md và tệp nguồn đi kèm.
```

## FS-04 · [ENG-FS] Kho luồng duyệt: đề xuất, phê duyệt, chấp thuận, nhật ký kiểm toán

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 16/12 · **Hạn:** 16/12 · **Nhãn:** luồng duyệt

Mô tả trên bảng:

```text
Mục đích: Bảo đảm mọi hành động chỉ là đề xuất và đều có người đứng tên phê duyệt.
Kết quả bàn giao: Bảng lưu đề xuất, phê duyệt, quyết định, chấp thuận và nhật ký kiểm toán chỉ ghi thêm.
Tiêu chí nghiệm thu:
- Hành động trên 1.000.000 ₫ hoặc có sửa sổ sách cần hai người khác nhau phê duyệt.
- Lần phê duyệt thứ hai do cùng một người bị từ chối.
- Nhật ký không sửa, không xóa được.
Tài liệu tham khảo: docs/proposal/architecture.md mục 5.
```

## FS-19 · [ENG-FS] Chính sách hành động và bản nháp không AI

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 16/12 · **Hạn:** 16/12 · **Nhãn:** engine

Mô tả trên bảng:

```text
Mục đích: Mỗi nguyên nhân có hành động hợp lệ, số người duyệt cần có và một bản nháp đề xuất không cần AI, để bốn tình huống demo chạy trọn trước khi agent sẵn sàng.
Kết quả bàn giao: Bảng hành động hợp lệ cho từng nguyên nhân (ai nhận, có thay đổi sổ hay không, cần một hay hai người duyệt); bản nháp đề xuất không AI bằng tiếng Việt và tiếng Anh, lấy số từ bản ghi. Áp dụng trước cho các nguyên nhân của bốn tình huống demo; các nguyên nhân còn lại được bổ sung cùng FS-14.
Tiêu chí nghiệm thu:
- ORD-00047: khiếu nại hãng vận chuyển, một người duyệt.
- ORD-00373: hoàn tiền cho khách và bút toán điều chỉnh, hai người duyệt.
- ORD-02186: không hành động nào được tạo.
- ORD-02095: điều chỉnh sổ nội bộ, hai người duyệt, không khiếu nại nhà cung cấp.
- Cặp ORD-01482/ORD-01483: không hành động nào tới khách hàng được tạo trước khi có người quyết định.
Tài liệu tham khảo: docs/proposal/architecture.md mục 3.5, 4.9, 5.1, 5.2 và 8.4; docs/proposal/proposal.md mục 8 và 9.
```

## FS-06 · [ENG-FS] Màn Hồ sơ đơn, Việc cần làm và Đang chờ

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 16/12 · **Hạn:** 17/12 · **Nhãn:** giao diện

Mô tả trên bảng:

```text
Mục đích: Người bán nhìn thấy ngay việc nào cần làm và việc nào chỉ cần chờ.
Kết quả bàn giao: Màn hồ sơ một đơn; danh sách việc cần làm xếp theo ưu tiên (tiền của khách trước); danh sách đang chờ.
Tiêu chí nghiệm thu:
- Bốn tình huống demo và tình huống biên chạy trọn từ đầu đến cuối ở chế độ không AI.
- Câu nêu kết luận hiển thị cùng bằng chứng và bút toán, đặt cạnh nhau, không phải bấm để mở.
- Đơn còn trong hạn nằm ở danh sách "Đang chờ" và không có nút hành động.
- Đến hết ngày 17/12, bốn tình huống demo và tình huống biên đi được trọn trên dữ liệu thật ở chế độ không AI.
Tài liệu tham khảo: Wireframe (PD-02); docs/proposal/architecture.md mục 8.3 và 8.4.
```

## FS-07 · [ENG-FS] Duyệt hai người, quyết định khi bằng chứng mâu thuẫn, chấp thuận trên màn hình

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 17/12 · **Hạn:** 17/12 · **Nhãn:** luồng duyệt

Mô tả trên bảng:

```text
Mục đích: Chạy trọn hành trình không cần AI, làm nền cho bài nộp.
Kết quả bàn giao: Luồng phê duyệt, bước quyết định của con người, bước chấp thuận và lịch sử trên giao diện.
Tiêu chí nghiệm thu:
- Luồng hai người duyệt chạy được với hai tài khoản demo.
- Đến hết ngày 17/12, bốn tình huống demo và tình huống biên chạy được trọn ở chế độ không AI, kể cả bước duyệt hai người.
- Mọi thanh toán gắn nhầm đơn (bằng chứng mâu thuẫn, kể cả tình huống biên) bắt buộc có người quyết định trước khi tạo đề xuất.
- Khi chưa có chấp thuận, API từ chối yêu cầu xem của phía ngân hàng (có kiểm thử).
- Lịch sử hiển thị bản ghi nguồn và tên người duyệt.
Tài liệu tham khảo: docs/proposal/architecture.md mục 5 và 8.3.
```

## FS-14 · [ENG-FS] 16 nguyên nhân còn lại, phân loại dòng ngân hàng và tổng theo nguyên nhân

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 17/12 · **Hạn:** 18/12 · **Nhãn:** engine

Mô tả trên bảng:

```text
Mục đích: Mỗi đơn có kết luận: khớp, đang trong hạn, hoặc ngoại lệ với nguyên nhân và số tiền.
Kết quả bàn giao: Mười sáu nguyên nhân còn lại trong danh mục được bổ sung vào bộ quy tắc của bốn tình huống demo (FS-13); dòng ngân hàng được phân loại theo đối tác, không theo nội dung; mọi phát hiện trên một đơn được gộp về một nguyên nhân chính; tổng theo từng nguyên nhân nằm trong một tệp đối chiếu duy nhất.
Tiêu chí nghiệm thu:
- Trên dữ liệu thật: 1.813 đơn khớp, 220 đơn đang chờ (219 đơn còn trong hạn chi trả và 1 đơn COD chưa giao), 367 ngoại lệ.
- Người bán còn thiếu 62.569.719 ₫ và đang giữ thừa 17.436.254 ₫.
- Các đơn mẫu: ORD-00373 ra thừa 922.807 ₫; ORD-02095 ra nguyên nhân sổ dùng biểu phí cũ với 6.712 ₫ chênh trên sổ và không thiếu tiền; tình huống biên ORD-01482/ORD-01483 (hai mã định danh mâu thuẫn) được gắn nhãn bằng chứng mâu thuẫn, với 1.918.000 ₫ tạm tính.
- 20 trên 20 ví dụ mẫu kiểm tra được cho kết quả đúng.
- Không quy tắc nào đọc nội dung mô tả, dạng mã hay thứ tự dòng.
Tài liệu tham khảo: docs/research/08-dataset-study.md (A.3, B, D10 và phần Rule choices); docs/proposal/architecture.md mục 3.3 đến 3.7.
```

## FS-15 · [ENG-FS] Bộ dữ liệu mini cho kiểm thử tự động

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 17/12 · **Hạn:** 18/12 · **Nhãn:** kiểm thử

Mô tả trên bảng:

```text
Mục đích: Bảo đảm CI chạy được dù dữ liệu của BTC không nằm trong repo.
Kết quả bàn giao: Bộ dữ liệu viết tay: mỗi nguyên nhân một đơn, các ca trông giống nhưng không phải, đơn có hai vấn đề, các mép lịch (ngày lễ 02/09, cuối tuần, sau giờ chốt trong ngày).
Tiêu chí nghiệm thu:
- Phần nạp dữ liệu đọc được bộ này.
- Các kiểm thử dùng bộ này chạy trên GitHub.
Tài liệu tham khảo: docs/proposal/architecture.md mục 9 và 11 (hạng mục 2); docs/research/08-dataset-study.md mục A.3 và A.5.
```

## FS-09 · [ENG-FS] Tab Điều tra

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 18/12 · **Hạn:** 18/12 · **Nhãn:** giao diện

Mô tả trên bảng:

```text
Mục đích: Cho thấy AI lập luận như thế nào và có khớp với bộ quy tắc hay không.
Kết quả bàn giao: Tab Điều tra trong hồ sơ đơn, hiển thị bản điều tra đã lưu; việc chạy lại trực tiếp đã được cắt khỏi kế hoạch từ 14/12.
Tiêu chí nghiệm thu:
- Tab hiển thị các giả thuyết, bằng chứng có liên kết tới bản ghi, kết quả của bộ kiểm tra và mức đồng thuận giữa bộ quy tắc và AI.
- Tab đọc kết quả từ bản điều tra đã lưu, không gọi mô hình khi mở.
Tài liệu tham khảo: Agent (AI-05); docs/proposal/architecture.md mục 4.6.
```

## FS-16 · [ENG-FS] Bộ chỉ số Analyze và lệnh xuất bảng số liệu

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 18/12 · **Hạn:** 19/12 · **Nhãn:** engine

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

## FS-08 · [ENG-FS] Màn Analyze: chỉ số theo merchant và kênh

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 19/12 · **Hạn:** 19/12 · **Nhãn:** giao diện

Mô tả trên bảng:

```text
Mục đích: Cung cấp hai góc nhìn merchant mà đề yêu cầu.
Kết quả bàn giao: Màn tổng quan cho từng merchant, theo từng kênh.
Tiêu chí nghiệm thu:
- MCH-018 và MCH-011 hiển thị đủ: tỷ lệ khớp, khấu trừ và phí thực tế, tốc độ tiền về, chênh lệch chưa xử lý, số tiền còn treo theo tuổi nợ.
- Doanh thu bán hàng được tách khỏi các khoản ghi có không phải bán hàng.
Tài liệu tham khảo: Bộ chỉ số (FS-16); docs/proposal/architecture.md mục 6.
```

## FS-10 · [ENG-FS] Màn Khuyến nghị kênh, phương án VPBank, màn ngân hàng và chấp thuận

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 19/12 · **Hạn:** 20/12 · **Nhãn:** giao diện

Mô tả trên bảng:

```text
Mục đích: Đưa ra khuyến nghị kênh cho từng merchant, trung thực về phương án VPBank.
Kết quả bàn giao: Màn khuyến nghị; khối so sánh VPBank; màn ngân hàng gồm một trang cho một merchant, bị khóa cho đến khi merchant chấp thuận (không có màn danh mục nhiều merchant); bước chấp thuận (việc nối với phần khuyến nghị thật thuộc ENG-02).
Tiêu chí nghiệm thu:
- Mỗi kênh có kết luận giữ, đổi nhà cung cấp, thêm hoặc bỏ.
- Mỗi con số của VPBank có nhãn "đã công bố" hoặc "giả định".
- Nút nhờ VPBank báo giá mở bước chấp thuận trước khi gửi.
- Màn ngân hàng chỉ có một trang cho một merchant và bị khóa khi merchant chưa chấp thuận.
- Các màn chạy đúng trên dữ liệu stub theo hợp đồng API.
Tài liệu tham khảo: Khuyến nghị kênh (AI-07); docs/proposal/proposal.md mục 10; docs/proposal/architecture.md mục 7.
```

## FS-11 · [ENG-FS] Tài liệu API (sinh từ mã)

- **Người phụ trách:** Kỹ sư fullstack
- **Bắt đầu:** 20/12 · **Hạn:** 20/12 · **Nhãn:** tài liệu

Mô tả trên bảng:

```text
Mục đích: Tài liệu API luôn khớp với mã.
Kết quả bàn giao: API Specification bằng tiếng Anh (sản phẩm nộp số 7): đầu vào, đầu ra, lỗi.
Tiêu chí nghiệm thu:
- Mọi route có đủ ba phần đầu vào, đầu ra và lỗi.
- Sinh lại từ mã cho ra cùng kết quả.
Tài liệu tham khảo: Tệp OpenAPI sinh từ mã.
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
