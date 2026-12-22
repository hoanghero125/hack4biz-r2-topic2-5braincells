Working notes of the team, not part of the submission.

# Hướng dẫn làm việc của nhóm trên BuildToLaunch

Tài liệu này là cách cả nhóm dùng BuildToLaunch trong Vòng 2.

Vì sao cần làm cẩn thận: Space của nhóm thuộc tổ chức Hack4Biz, nên các cố vấn của ban tổ chức (BTC) đọc được toàn bộ việc, cập nhật và retro của nhóm.

Các tên nút và tên ô trong tài liệu này được chép từ nền tảng ngày 10/12/2026.

## 1. Bốn việc BTC yêu cầu

1. Đăng cập nhật ít nhất hai lần mỗi tuần.
2. Giữ bảng việc đúng với thực tế.
3. Viết retro mỗi tuần.
4. Bấm "Nhờ Hack4Biz giúp" ngay khi bị vướng.

## 2. Vai trò trong nhóm

| Vai trò | Phụ trách | Tờ việc |
|---|---|---|
| Quản lý dự án (PM) | Space và bảng việc, mục tiêu tuần, cập nhật, retro, sơ đồ luồng As-Is và To-Be (khớp mục 3 của BRD), sơ đồ tuần tự, câu hỏi cho BTC, backlog bốn tình huống demo, video, rà soát và nộp bài | [tasks/pm.md](tasks/pm.md) |
| Kỹ sư fullstack (chủ repo) | API, giao diện, luồng phê duyệt và nhật ký, tab điều tra, tài liệu API; từ 14/12 còn phụ trách bộ quy tắc tính toán: đối chiếu, nguyên nhân và số tiền chênh lệch, chính sách hành động và bản nháp không AI, bộ chỉ số và lệnh xuất bảng số liệu, bộ dữ liệu mini cho kiểm thử; viết bản nháp đầu tiên của BRD và ghi chú thị trường SME để chủ từng phần hoàn thiện; chủ repo | [tasks/ky-su-fullstack.md](tasks/ky-su-fullstack.md) |
| Kỹ sư AI và dữ liệu | Bộ kiểm tra đầu ra, agent điều tra, đánh giá, khuyến nghị kênh, tài liệu prompt | [tasks/ky-su-ai-du-lieu.md](tasks/ky-su-ai-du-lieu.md) |
| Sản phẩm và marketing | Đề xuất sản phẩm và nhóm người dùng (chốt ngày 14/12), wireframe bản đầu và bản cuối, mục 1 và mục 7 của BRD (rà soát và hoàn thiện từ bản nháp), bảng điều khoản VPBank, mô hình tài chính, slide | [tasks/san-pham-marketing.md](tasks/san-pham-marketing.md) |
| Phân tích nghiệp vụ (BA) | Bảng truy vết yêu cầu kèm danh sách tính năng F01 đến F16, mục 2, 4, 5 và 6 của BRD (rà soát và hoàn thiện từ bản nháp) và ghép BRD, use case và user story, đối chiếu số liệu | [tasks/ba.md](tasks/ba.md) |

Toàn bộ các việc (57 việc tính đến 15/12) nằm trong một tệp: [tasks/all-tasks.csv](tasks/all-tasks.csv).

## 3. Thiết lập Space (làm một lần, ngày 14/12, theo đúng thứ tự)

| # | Việc | Ai làm | Ở đâu |
|---|---|---|---|
| 1 | Điền ô "Một câu giới thiệu": nhóm làm gì, cho ai. Bấm "Lưu thay đổi" | PM | Cài đặt → Chung |
| 2 | Đặt mảng phụ trách cho cả 5 thành viên, đúng với bảng vai trò ở mục 2 | PM | Tab Thành viên → nút "Sửa mảng phụ trách", hoặc "+ Chọn mảng phụ trách" với thành viên chưa có mảng |
| 3 | Kiểm tra có 1 đến 2 Quản lý ngoài Chủ Space | PM | Tab Thành viên |
| 4 | Bấm "Từ chối" cho từng việc trong mục "Beamy đề xuất 4 việc, chờ bạn duyệt". Không bấm "Chấp nhận cả 4" hay "Thêm cả 4" | PM | Tab Việc → chế độ xem Bảng |
| 5 | Đặt mục tiêu tuần 1 (câu chữ ở mục 6) | PM | Tab Việc → khung Mục tiêu → "Đặt mục tiêu" |
| 6 | Kết nối repo GitHub của nhóm với Space | Kỹ sư fullstack | Cài đặt → GitHub → "Kết nối GitHub" |

Câu giới thiệu gợi ý: "5 braincells xây dựng REVIA, một AI agent giúp các doanh nghiệp bán lẻ đa kênh quy mô nhỏ và vừa (SME) biết tiền từng đơn đã về đủ chưa, vì sao lệch và cần làm gì, cho Hack4Biz Vòng 2, Chủ đề 2 (VPBank)."

Ô "Tính vào mục tiêu tuần này" của mỗi việc bị khóa khi tuần chưa có mục tiêu. Sau bước 5, mỗi người mở các việc có hạn trong tuần của mình và đánh dấu ô đó.

## 4. Việc trên bảng, và cách thêm việc mới

Các việc trong các tờ việc đã được nhập lên bảng, mỗi việc có sẵn mô tả, người phụ trách, ngày bắt đầu, hạn, nhãn và việc nhỏ. Mỗi thành viên bấm **Của tôi** ở tab Việc để xem việc của mình, đọc lại mô tả, và báo PM nếu có điểm chưa đúng.

### Khi cần một người khác làm việc gì đó

Ngoài việc trên bảng, tạo thêm một issue trên GitHub và giao cho đúng người.

- Tiêu đề issue dùng cùng thẻ vai trò như việc trên bảng, viết bằng tiếng Việt.
- Nội dung ghi việc cần làm, vì sao cần, hạn và tiêu chí xong.
- Issue ghi đường dẫn tới việc trên bảng; việc trên bảng ghi số và địa chỉ issue ở dòng "Tài liệu tham khảo".
- Đóng issue không tự chuyển trạng thái việc trên bảng. Người phụ trách cập nhật cả hai nơi.

### Thêm một việc mới

Chỉ thêm việc khi phát sinh việc chưa có trong tờ việc, và báo PM trước.

1. Bấm **Việc mới**, nhập tiêu đề vào ô "Việc mới", bấm **Thêm**.
2. Mở việc vừa tạo (hộp "Sửa việc").
3. Điền các ô theo bảng dưới đây, rồi bấm **Lưu việc**.

| Ô trên BuildToLaunch | Điền gì |
|---|---|
| Tiêu đề | Bắt đầu bằng thẻ vai trò trong ngoặc vuông ([PM], [ENG-FS], [ENG-AI], [ENG], [PD], [BA]), sau đó là việc cần làm |
| Mô tả | Bốn phần theo quy tắc bên dưới |
| Người phụ trách | Đánh dấu "Giao cho" đúng người làm. Việc do hai người cùng làm thì đánh dấu cả hai. Không giao cho Beamy |
| Ngày bắt đầu và Hạn | Hạn là ngày việc phải xong |
| Nhãn | Gõ nhãn rồi nhấn **Enter** để nhãn hiện thành thẻ. Chỉ gõ mà không nhấn Enter thì nhãn không được lưu. Một số từ được nền tảng đổi sang nhãn có sẵn, ví dụ `api` thành `backend` |
| Việc nhỏ | Gõ từng việc nhỏ vào ô "Thêm việc nhỏ" rồi nhấn Enter |
| Tính vào mục tiêu tuần này | Đánh dấu cho các việc có hạn trong tuần hiện tại. Ô này chỉ dùng được khi tuần đã có mục tiêu |

### Quy tắc viết mô tả

Mô tả phải rõ ràng, đúng trọng tâm và đọc được như một phần của kế hoạch dự án. Mỗi mô tả có bốn phần, theo đúng thứ tự:

```text
Mục đích: việc này phục vụ điều gì trong dự án. Một câu, không lặp lại tiêu đề.
Kết quả bàn giao: sản phẩm cụ thể phải có khi xong (tệp, màn hình, bảng, tài liệu).
Tiêu chí nghiệm thu:
- mỗi dòng là một điều kiểm tra được về kết quả
- nêu con số, lệnh chạy hoặc điều kiện cụ thể
Tài liệu tham khảo: đường dẫn và số mục cần đọc.
```

- **Tiêu chí nghiệm thu nêu trạng thái kiểm tra được.** Không kể lại cách công cụ vốn hoạt động, không lặp lại kết quả bàn giao. Mỗi việc có từ hai đến sáu tiêu chí; mỗi tiêu chí chỉ nêu một điều kiện.
- **Viết câu đầy đủ, giọng trung tính.** Không dùng lời nói thường ngày, không nối nhiều ý bằng dấu chấm phẩy.
- **Con số chép từ bảng số liệu,** không gõ theo trí nhớ.

Quy tắc chung:

- **Một việc, một kết quả.** Không gộp nhiều việc vào một mục.
- **Không đổi tiêu đề của việc đã có.** Tiêu đề thống nhất giúp cả nhóm và cố vấn tìm việc nhanh.
- **Nếu thấy không kịp hạn,** báo PM trước hạn ít nhất một ngày và ghi lý do vào phần bình luận của việc.
- **Tài liệu nộp bài viết bằng tiếng Anh.** Tiêu đề và mô tả việc viết bằng tiếng Việt.
- **Không dùng nút "Nhập việc" để nhập hàng loạt.** Nút này chỉ nhận ba cột: Tiêu đề, Ghi chú, Trạng thái.

## 5. Vòng đời của một việc

Bảng có bốn cột trạng thái. Để đổi trạng thái, mở chế độ xem **Bảng** và bấm nút "Chuyển sang …" trên thẻ của việc đó.

| Trạng thái | Nghĩa là | Ai chuyển |
|---|---|---|
| Chưa bắt đầu | Đã lên kế hoạch, chưa làm | Mặc định khi tạo |
| Đang làm | Đã bắt đầu | Người phụ trách |
| Chờ duyệt | Đã có kết quả, cần một người khác xem | Người phụ trách |
| Hoàn thành | Đạt đủ các dòng trong "Tiêu chí nghiệm thu" của mô tả | Người xem lại |

Việc có code:

1. Việc phải có trên bảng **trước** khi bắt đầu làm.
2. Dùng đúng tên nhánh của việc đó trên bảng. Tên nhánh được đặt bằng nút **Gợi ý** và lưu cùng việc; nhánh trên GitHub phải trùng khớp chính xác. Ngày 14/12 chưa tìm thấy nút này trong biểu mẫu việc, nên chưa đọc được tên nhánh của việc.
3. Pull request trỏ vào nhánh `develop`.
4. Mọi pull request vào `develop` do kỹ sư fullstack, chủ repo, xem và merge. Pull request được merge khi các kiểm tra tự động đạt.

Cách bảng theo dõi pull request, theo hướng dẫn của nền tảng (đọc ngày 14/12/2026, sau khi Space đã kết nối với repo):

- Push và pull request hiện trong hoạt động của repo. Chỉ push thì không đổi trạng thái việc.
- Mở pull request trên nhánh của việc thì việc chuyển sang "Đang làm" với nhãn "PR đang mở". Merge thì việc chuyển sang "Hoàn thành" với nhãn "Đã merge" và không chuyển ngược lại.
- Nếu tên nhánh không khớp, nền tảng không đồng bộ và không báo lỗi.
- Pull request có nhánh không khớp việc nào sẽ hiện thành một việc đã hoàn thành riêng, đặt tên theo pull request ("PR #n: tiêu đề pull request"). Vì vậy trên bảng có các tiêu đề tiếng Anh. Những mục này được đổi tên theo quy ước tiêu đề tiếng Việt của nhóm (mục 4).

Pull request đã merge vào `develop` có hiện trên bảng (thành việc riêng khi tên nhánh không khớp); việc tự chuyển trạng thái theo nhánh của việc sẽ được kiểm tra với pull request đầu tiên trên nhánh của một việc. Kỹ sư fullstack kiểm tra và ghi kết quả vào mục này. Cho đến lúc đó, mỗi người tự chuyển trạng thái bằng tay.

Việc tài liệu: đặt tệp vào Dumper, gắn tệp vào việc bằng nút "Gắn từ Dumper", chuyển việc sang "Chờ duyệt" và nhắn người xem lại.

Bản nháp đầy đủ của BRD nằm ở `docs/brd/brd.md`. Mỗi người rà soát các mục của mình. Bản gốc là file Word trong `docs/brd/`; khi cần sửa, sửa trong Word rồi gửi cho kỹ sư fullstack để đưa vào repo.

## 6. Nhịp làm việc

### Mục tiêu tuần

| Tuần | Đặt ngày | Mục tiêu |
|---|---|---|
| 1 (đến 13/12) | 10/12 | Chốt đề xuất giải pháp; engine Phụ lục A đạt 50/50; wireframe và khung BRD xong |
| 2 (14–20/12) | 14/12 | Bốn tình huống demo và tình huống biên chạy trọn không cần AI vào 17/12 và có AI vào 18/12; mọi đơn được phân loại và lượt chạy agent đầy đủ đầu tiên bắt đầu vào tối 19/12; BRD và slide có bản nháp đầy đủ |
| 3 (21–23/12) | 21/12 | Chốt commit nộp bài ngày 21/12, quay video ngày 22/12, nộp trước 15:00 ngày 23/12 |

Nền tảng cho ghim tối đa 3 việc chính của tuần lên đầu danh sách. PM ghim ba việc gắn với mục tiêu tuần.

### Cập nhật: thứ Ba và thứ Sáu

PM đăng ở tab Cập nhật vào các ngày 15/12, 18/12 và 22/12. Mỗi thành viên gửi PM phần của mình trước 18:00 ngày đăng. Mẫu:

```text
Cập nhật ngày …/12

Đã xong: <việc và kết quả, kèm tên việc hoặc pull request>
Đang làm: <việc và hạn>
Vướng mắc: <vướng gì, cần ai giúp; ghi "không có" nếu không vướng>
Mốc tiếp theo: <mốc và ngày>
```

### Retro: cuối mỗi tuần

PM ghi ba cột của mục "Retro hằng tuần" ở cuối tab Việc vào các ngày 14/12 (cho tuần 1), 20/12 và 23/12, sau khi hỏi ý cả nhóm.

| Cột | Ghi gì |
|---|---|
| Bớt lại | Điều làm chậm nhóm trong tuần, nêu cụ thể |
| Làm nhiều hơn | Điều đã giúp nhóm đi nhanh hoặc đúng hơn |
| Giữ nguyên | Điều đang ổn, không cần đổi |

Mỗi cột ít nhất một ý, gắn với một việc hoặc một con số.

### Workshop giữa vòng

Thứ Hai 14/12. Nền tảng ghi 19:00 và giờ còn chờ BTC xác nhận. Vào trang Hack4Biz → thẻ Round 2 → "Mở". Cả 5 người bấm "Tôi tham gia" trước buổi và "Điểm danh" khi buổi bắt đầu.

## 7. Khi bị vướng

- Bấm **Nhờ Hack4Biz giúp** trong khung "Đang gặp vướng mắc?" ở tab Việc. Chọn "Một vướng mắc" khi có việc đang chặn nhóm, hoặc "Một yêu cầu" khi nhóm cần thêm thông tin. Viết một đến hai câu, nêu rõ cần gì và trước ngày nào.
- **Nền tảng không gửi thông báo khi có người trả lời.** Người hỏi phải mở lại trang để xem. PM kiểm tra mỗi ngày một lần.
- Hỏi sớm. Đừng chờ đến khi việc đã trễ.
- Nhóm chưa biết nút này có phải kênh hỏi đáp chính thức của BTC hay không. PM hỏi luôn điều đó trong lần gửi đầu tiên.

Năm câu hỏi cần gửi BTC ngay (việc PM-03):

1. Với các thanh toán bị gắn nhầm đơn, tên người trả khớp với đơn mà hệ thống bán hàng đã gắn, còn mã phía cổng thanh toán lại chỉ sang đơn khác. Có nên tiếp tục tin mã phía cổng không?
2. Với đơn thẻ không xác định được là thẻ nội địa hay quốc tế, Phụ lục A nói tính theo phí nội địa nhưng bộ luyện tập để trống số tiền. Cách nào đúng?
3. Thanh toán đang bị giữ hoặc trả thiếu không có ngày tiền về trong bộ luyện tập. Nhóm có được dùng ngày dự kiến tự đặt không?
4. Hạn nộp chính xác và định dạng nộp sẽ được công bố ở đâu?
5. Bản ghi các làm rõ (clarifications log) được công bố ở đâu, và đã có nội dung nào chưa?

## 8. Dumper: lưu gì ở đây

- Ghi chú các buổi họp và buổi workshop.
- Bản ghi câu trả lời của BTC.
- Các tệp tài liệu đang soạn (BRD, slide, sơ đồ) khi cần cả nhóm xem.

Không lưu ở đây: khóa API, mật khẩu, và bộ dữ liệu của BTC.

## 9. Những điều không làm

- Không để việc ở "Đang làm" khi chưa bắt đầu, và không chuyển sang "Hoàn thành" khi chưa đạt đủ tiêu chí nghiệm thu.
- Không chấp nhận hàng loạt các việc do Beamy đề xuất.
- Không đăng tên, số điện thoại của người mua hay số tài khoản từ bộ dữ liệu lên bất kỳ đâu trên nền tảng.
- Không gõ số liệu vào tài liệu theo trí nhớ. Số liệu lấy từ bảng số liệu sinh từ mã.

## 10. Các mốc chính

| Ngày | Mốc |
|---|---|
| 10/12 | Duyệt đề xuất giải pháp; cả 51 việc có trên bảng |
| 11/12 | Engine Phụ lục A đạt 50/50 |
| 14/12 | Đề xuất sản phẩm được nhóm thống nhất; hợp đồng API cố định; có API key; thiết lập Space; kế hoạch được xếp lại ngày; workshop giữa vòng |
| 15/12 | Bản nháp BRD sẵn sàng để rà soát; họp nhóm 22:00 với backlog bốn tình huống |
| 16/12 | Sơ đồ luồng To-Be và wireframe xong; BRD mục 2 rà soát xong |
| 17/12 | Bốn tình huống và tình huống biên chạy trọn từ dữ liệu tới phê duyệt, chưa có AI; sơ đồ tuần tự; BRD mục 1, 4 và 5 rà soát xong |
| 18/12 | Cùng hành trình có AI điều tra; tổng số khớp trên mọi đơn; use case và user story xong; BRD mục 6 và 7 rà soát xong |
| 19/12 | Mọi đơn được phân loại; lượt chạy agent đầy đủ đầu tiên bắt đầu vào buổi tối |
| 20/12 | Ngừng thêm tính năng; bảng số liệu đóng băng vào cuối ngày, phần so sánh kênh được bổ sung trước 15:00; tài liệu API |
| 21/12 | Commit nộp bài; BRD và slide bản cuối; wireframe bản cuối |
| 22/12 | Đối chiếu mọi tài liệu với bảng số liệu; quay video |
| 23/12 | Nộp trước 15:00; hạn chót 23:59 |

Chi tiết về giải pháp nằm ở [đề xuất giải pháp](../proposal/proposal.md) (tiếng Anh) và [bản tóm tắt tiếng Việt](../proposal/tom-tat-de-xuat.md).
