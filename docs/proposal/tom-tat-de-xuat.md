# Tóm tắt đề xuất giải pháp

**Cập nhật 21/12/2026:** khách hàng mục tiêu nay là hộ kinh doanh và doanh nghiệp siêu nhỏ bán đa kênh (BRD mục 1.2); bản này giữ nguyên nội dung cũ.

Bản tóm tắt bằng tiếng Việt của [đề xuất giải pháp](proposal.md) (bản đầy đủ bằng tiếng Anh). Trạng thái ngày 18/12/2026: BRD bản 1.0 đã được product owner phê duyệt; phần nào đã xây, phần nào chưa được ghi ở [đề xuất giải pháp](proposal.md) bản tiếng Anh. Nhóm đã thống nhất đề xuất sản phẩm ngày 14/12/2026 ([đề xuất sản phẩm của nhóm](revia-de-xuat-nhom.md), được ưu tiên khi có điểm khác về sản phẩm).

## Chúng ta xây dựng gì

Tên sản phẩm: **REVIA** (Revenue Intelligence Assistant, chốt ngày 17/12/2026), dịch vụ đối soát và đảm bảo doanh thu ứng dụng AI dành cho doanh nghiệp bán lẻ đa kênh quy mô nhỏ và vừa (SME). Một sản phẩm web có AI agent. Với từng đơn hàng, sản phẩm tính số tiền người bán lẽ ra phải nhận và ngày tiền phải về, so với số thực nhận, rồi xếp mỗi chênh lệch vào một trong bốn loại:

| Loại | Nghĩa là | Việc cần làm |
|---|---|---|
| Chậm | Tiền còn trong hạn tiền về theo hợp đồng | Chờ, không làm gì |
| Mất hoặc có nguy cơ mất | Người bán đang thiếu tiền | Khiếu nại, có bằng chứng |
| Thừa | Người bán đang giữ tiền của khách | Hoàn lại |
| Sai lệch sổ sách | Tiền đúng, sổ sai | Điều chỉnh sổ |

Với mỗi chênh lệch, sản phẩm nêu nguyên nhân, số tiền, ai nên xử lý và cần ai duyệt. Sản phẩm chỉ đề xuất, không tự chuyển tiền và không tự ghi sổ.

## Phạm vi của vòng này

Vòng này nhóm làm ra 11 sản phẩm nộp nêu ở mục 14 của đề xuất đầy đủ: một MVP chạy được trên bộ dữ liệu của BTC, kèm mã nguồn, README và video, cùng các tài liệu kinh doanh và thiết kế. Đây là bản chứng minh ý tưởng khả thi về kỹ thuật và hợp lý về kinh doanh, chưa phải sản phẩm triển khai thật cho VPBank.

| | Nội dung |
|---|---|
| **Trong phạm vi** | Trọn hành trình trên bộ dữ liệu: phân tích, dự báo, đánh giá, khuyến nghị và hành động có phê duyệt. Với mỗi đơn: số tiền phải nhận và ngày tiền về, loại chênh lệch, nguyên nhân và số tiền liên quan. AI agent điều tra từng ngoại lệ và giải thích, có bộ kiểm tra đầu ra. Mỗi đề xuất hành động luôn mang bản nháp của bộ quy tắc; agent cũng soạn một bản nháp, bản này được bộ kiểm tra rà nhưng không hiển thị. Các màn hình đã xây, theo thứ tự đánh số ở BRD mục 4 và mục 8.3 của tài liệu kiến trúc: Đăng nhập, Tổng quan, Đơn hàng, Hồ sơ ca, Việc cần làm, Đề xuất và phê duyệt, Đang về, Phân tích kênh; với nhân viên ngân hàng: Doanh nghiệp và Tóm tắt doanh nghiệp. Luồng duyệt một người và hai người, nhật ký kiểm toán, bước chấp thuận của người bán. Khuyến nghị kênh kèm phương án VPBank. Bốn tình huống demo và tình huống biên. 11 sản phẩm nộp |
| **Ngoài phạm vi** | Màn hình tổng quan danh mục merchant của ngân hàng và việc chạy lại điều tra trực tiếp (cắt từ 14/12 để bù thời gian đã mất; vẫn giữ danh sách doanh nghiệp và trang tóm tắt của từng doanh nghiệp, chỉ mở khi doanh nghiệp đó chấp thuận, và kết quả điều tra đã lưu). Thực thi: sản phẩm không chuyển tiền, không ghi sổ, không gửi gì cho nhà cung cấp hay khách hàng. Kết nối thật với ngân hàng, cổng thanh toán, sàn, hãng vận chuyển hay phần mềm kế toán: MVP đọc bộ dữ liệu của BTC. Tải tệp sao kê ngân hàng lên: có trong ý tưởng sản phẩm của nhóm, nhưng MVP đọc các dòng sao kê từ bộ dữ liệu của BTC, còn việc tải tệp thuộc lộ trình phát triển sau. Người bán thật và dữ liệu cá nhân thật. Cho vay dựa trên doanh thu đã xác minh (thuộc lộ trình phát triển sau). Ứng dụng di động. Gộp các khoản khiếu nại nhỏ thành một hồ sơ theo nhà cung cấp (thuộc lộ trình phát triển sau) |
| **Chưa xây** | Ô hỏi đáp bằng ngôn ngữ thường ngày, màn hình liệt kê quy tắc và phương pháp |
| **Trọng tâm, không phải giới hạn** | Sản phẩm và phần trình bày hướng tới doanh nghiệp bán lẻ SME kinh doanh đa kênh, với hộ kinh doanh là nhóm khách hàng thứ cấp. Đơn từ mọi kênh trong bộ dữ liệu vẫn được xử lý |

Thứ tự cắt giảm khi thiếu thời gian và những phần không bao giờ cắt nằm ở mục 13 của đề xuất đầy đủ.

## Cho ai

Nhóm đã thống nhất ý tưởng sản phẩm ngày 14/12/2026: khách hàng mục tiêu là doanh nghiệp bán lẻ nhỏ và vừa (SME) kinh doanh đa kênh, gồm website và mạng xã hội của chính mình, sàn thương mại điện tử, và có thể cả cửa hàng vật lý. Doanh nghiệp thu tiền bằng COD, chuyển khoản, QR, thẻ và ví điện tử qua nhiều nhà cung cấp. Nhóm khách hàng thứ cấp là hộ kinh doanh có quy trình đối soát tương tự.

Người dùng chính là kế toán hoặc nhân viên phụ trách đối soát doanh thu; người dùng thứ cấp là chủ doanh nghiệp, giám đốc hoặc quản lý tài chính. Bên liên quan kinh doanh là VPBank; các bên bên ngoài gồm đơn vị vận chuyển, cổng thanh toán và sàn thương mại điện tử.

Lý do: đây là kết luận của đề xuất sản phẩm của nhóm. Dữ liệu cho thấy ngoại lệ xuất hiện ở mọi nhóm kênh; VPBank báo cáo khoảng 200.000 khách hàng SME, và khách hàng mục tiêu nằm trong nhóm này, nhưng chưa biết bao nhiêu trong số đó bán lẻ đa kênh; đề bài liệt kê kế toán của merchant là một nhóm người dùng, với nhu cầu đối soát các kênh, sửa sổ và chuẩn bị hồ sơ khiếu nại (ghi chú nghiên cứu 01). Từ người dùng chính là kế toán, thiết kế đi đến ba điều: chi tiết bút toán được hiển thị trực tiếp cạnh kết luận, kế toán chuẩn bị đề xuất, và lượt duyệt thứ hai thường do chủ doanh nghiệp hoặc quản lý tài chính thực hiện. Đây là các quyết định thiết kế suy ra từ người dùng đã thống nhất, nhóm cần xác nhận; tài liệu của nhóm không nêu chúng. Trước đó nhóm hướng tới người bán nhỏ không có kế toán, trước hết là hộ kinh doanh, bán qua kênh online riêng; nhóm này nay là nhóm thứ cấp.

Điểm yếu cần nói thẳng trong BRD: chưa có nguồn nào đếm nhóm SME bán lẻ đa kênh (chỉ nêu được mức trần, không nêu được quy mô), chưa có nghiên cứu Việt Nam nào đo thời gian đối soát, và ngân hàng không nhìn thấy tiền COD. Vì thế nhóm không giới thiệu sản phẩm như một dịch vụ phụ thuộc vào việc ngân hàng đã nắm dòng tiền thu của merchant. Nhóm giới thiệu nó như cách để VPBank thu hút merchant và hiểu merchant hơn: sản phẩm đối soát mọi dữ liệu merchant đưa vào, chỉ ra mỗi kênh thật sự tốn bao nhiêu và tiền về nhanh hay chậm, rồi khuyến nghị chuyển dòng tiền thu sang những kênh mà ngân hàng nhìn thấy được.

Bằng chứng thị trường cho nhóm khách hàng này nằm ở ghi chú nghiên cứu 11 (ngày 15/12, 39 nguồn). BRD (`docs/brd/brd.md`) ghi rõ bằng chứng chưa chứng minh được điều gì ở mục 1.2, và nêu người dùng chính ở mục 1.2 và 2.1.

## Vì sao có thể thắng

1. **Số đúng và kiểm chứng được.** Cách đọc Phụ lục A của nhóm tái lập được 50/50 đơn luyện tập, trong đó một đơn thẻ không xác định được là nội địa hay quốc tế được để trống, giống bộ luyện tập. Việc phân loại 2.400 đơn đã được làm hai lần bằng hai phần logic viết riêng, và hai kết quả khớp nhau từng đơn (ghi chú nghiên cứu 08).
2. **Không báo động giả.** 220 đơn chỉ đang chờ. Coi tiền đang trên đường về là thất thoát là một trong ba lỗi bị trừ điểm nặng.
3. **AI dùng đúng chỗ và bị kiểm soát.** Bộ quy tắc tính mọi con số. AI tự điều tra từng ngoại lệ mà không được biết kết luận của bộ quy tắc, rồi hai bên được so với nhau: khớp nghĩa là bằng chứng đã được đọc hai lần; lệch thì ca được chạy lại một lần trên mô hình mạnh hơn, nếu vẫn lệch thì kết luận của bộ quy tắc được giữ cùng bản nháp theo quy tắc. Ca chỉ chuyển cho người khi bộ quy tắc yêu cầu, chẳng hạn khi bằng chứng mâu thuẫn. Tỷ lệ khớp đo mức đồng thuận với bộ quy tắc, không phải độ chính xác tuyệt đối. Một bộ kiểm tra chặn mọi đầu ra của AI có con số tự gõ hoặc gọi tiền đang chờ là mất.
4. **Trung thực về VPBank.** VPBank có công bố biểu phí chấp nhận thanh toán (hiệu lực 01/08/2026), nên phần so sánh dùng số thật có nguồn và ngày. Những gì VPBank chưa công bố được ghi là giả định.

## Kết quả nghiên cứu dữ liệu

| Nhóm | Số đơn | Số tiền (₫) |
|---|---:|---:|
| Khớp | 1.813 | 0 |
| Đang chờ, không cần làm gì | 220 | 0 |
| Ngoại lệ | 367 | Người bán còn thiếu 62.569.719; đang giữ thừa của khách 17.436.254 |

Trong số tiền còn thiếu có ba phần phải ghi nhãn: 7.419.000 là tạm tính (8 cặp đơn gắn nhầm thanh toán, chờ người xác nhận), 10.560.034 là dự kiến (thanh toán bị giữ, theo quy tắc riêng của nhóm) và 85.128 dựa trên giả định rằng thẻ là thẻ nội địa.

## Bốn tình huống demo

| # | Đơn | Loại | Sản phẩm kết luận |
|---|---|---|---|
| 1 | ORD-00047 (bắt buộc) | Có nguy cơ mất | Hãng vận chuyển đã thu COD, quá hạn chưa nộp. Khiếu nại 418.460 ₫ sau phí. Một người duyệt |
| 2 | ORD-00373 (bắt buộc) | Thừa, tiền của khách | Khách bị trừ hai lần 931.000 ₫. Đề xuất hoàn 931.000 ₫, ưu tiên cao nhất. Hai người duyệt vì có sửa sổ |
| 3 | ORD-02186 (bắt buộc) | Chậm | COD còn trong hạn (dự kiến 02/12, ân hạn đến 03/12). Không làm gì, xem lại sau 03/12 |
| 4 | ORD-02095 (nhóm chọn) | Sai lệch sổ sách | Hộ kinh doanh (nhóm khách hàng thứ cấp), website riêng. MoMo thu đúng phí mới, sổ vẫn ghi phí cũ. Điều chỉnh sổ, không khiếu nại MoMo. Hai người duyệt |

Tình huống biên tiêu biểu: ORD-01482 và ORD-01483, một thanh toán mà hệ thống bán hàng và cổng thanh toán gắn vào hai đơn khác nhau. Sản phẩm nêu rõ bằng chứng mâu thuẫn, chuyển cho người quyết định và không đề xuất liên hệ khách nào trước khi có xác nhận.

## Công nghệ

Python và FastAPI cho phần lõi, agent và API; tiền là số nguyên VND; React cho giao diện song ngữ Việt và Anh; mô hình Claude qua API của Anthropic, chi phí ước tính khoảng 150 USD đến hạn nộp. Sản phẩm vẫn chạy trọn hành trình khi không có API key: mọi con số và đề xuất đến từ bộ quy tắc, mọi màn hình báo trợ lý AI đang tắt khi chưa có lượt điều tra nào do mô hình viết, và ca chưa có lượt điều tra nào ghi rõ là chưa có điều tra AI.

## Chi phí AI khi vận hành

Sản phẩm bán cho SME thì phải rẻ khi chạy. Nhóm đã tính chi phí cho từng chỗ sản phẩm gọi mô hình, dựa trên số lượng thật trong bộ dữ liệu và bảng giá công bố của nhà cung cấp (ghi chú nghiên cứu 10).

| Việc | Tỷ trọng | Mô hình | Chi phí ước tính |
|---|---|---|---|
| Đơn khớp và đơn đang chờ | 85% số đơn | Không gọi mô hình, chỉ dùng quy tắc | 0 |
| Ngoại lệ thông thường | 87% số ngoại lệ | `claude-haiku-5-5`, mô hình nhỏ nhất | 0,0024 USD mỗi ca |
| Ngoại lệ khó, và ca thông thường không qua được kiểm tra | 13% theo quy tắc, cộng khoảng 10% số ca thông thường giả định phải chạy lại: tổng cộng khoảng 22% số ngoại lệ (theo thiết kế; quy tắc chọn ca khó chưa xây) | `claude-opus-5-5` | 0,090 USD mỗi ca |

Tính ra khoảng 0,022 USD cho mỗi ngoại lệ, bằng 24% so với phương án dùng mô hình mạnh nhất cho mọi ca. Với một merchant ở kịch bản cơ sở (doanh thu 1,2 tỷ ₫ mỗi năm, 5% số đơn có ngoại lệ), chi phí AI khoảng 2 USD mỗi năm, tức khoảng 54.000 ₫, thay vì khoảng 244.000 ₫.

Đây là ước tính trước khi xây. Lượt chạy ngày 17/12 trên 367 ngoại lệ đã đo được: 10,75 USD, tức 0,0293 USD mỗi ngoại lệ (ước tính 0,022 USD), khoảng 72.000 ₫ mỗi merchant mỗi năm ở kịch bản cơ sở. Mọi ca bắt đầu trên `claude-haiku-5-5`; 140 trên 367 ca (38,15%) được chạy lại một lần trên `claude-opus-5-5`. Quy tắc chọn ca khó và phép so sánh các mô hình chưa được xây (`docs/generated/agent-eval.md`).
