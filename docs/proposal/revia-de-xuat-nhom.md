# REVIA: đề xuất sản phẩm của nhóm

**Cập nhật 21/12/2026:** khách hàng mục tiêu nay là hộ kinh doanh và doanh nghiệp siêu nhỏ bán đa kênh (BRD mục 1.2); bản này giữ nguyên nội dung cũ.

Ý tưởng sản phẩm trong bản này được cả nhóm thống nhất ngày 14/12/2026. Tên sản phẩm là REVIA (Revenue Intelligence Assistant), chốt ngày 17/12/2026. Trạng thái ngày 18/12/2026: BRD bản 1.0 đã được product owner phê duyệt; phần nào đã xây, phần nào chưa được ghi ở [đề xuất giải pháp](proposal.md) bản tiếng Anh. Đây là nguồn quyết định về khách hàng mục tiêu, người dùng, vấn đề và giải pháp. Phần thiết kế và kế hoạch thực hiện nằm ở [đề xuất giải pháp](proposal.md) và [tài liệu kiến trúc](architecture.md); khi hai bên khác nhau về sản phẩm, tài liệu này được ưu tiên.

## REVIA - AI-powered Collection Assurance Service

**Dịch vụ kiểm soát tiền thu hộ và đối soát doanh thu đa kênh ứng dụng AI dành cho SME.**

# **1. Target Customer & User Identification**

### **1.1. Mô hình kinh doanh của khách hàng mục tiêu**

Doanh nghiệp bán lẻ đa kênh (Omni Channel Retailer) kinh doanh thông qua website, mạng xã hội, sàn thương mại điện tử và có thể kết hợp cửa hàng vật lý.

Doanh nghiệp nhận tiền thông qua nhiều phương thức như COD, chuyển khoản, QR, thẻ và ví điện tử. Mỗi bên trung gian có chính sách phí, thời gian quyết toán và phương thức báo cáo riêng, dẫn đến sự phức tạp trong việc kiểm soát doanh thu thực nhận.

### **1.2. Xác định khách hàng và người dùng**

| Tiêu chí | Kết luận |
| ----- | ----- |
| Target Customer | Doanh nghiệp bán lẻ nhỏ và vừa (SME) kinh doanh đa kênh |
| Secondary Segment | Hộ kinh doanh có quy trình đối soát tương tự |
| Đặc điểm | Có kênh bán hàng trực tiếp online, sử dụng COD và nhiều nhà cung cấp thanh toán |
| Primary User | Kế toán hoặc nhân viên phụ trách đối soát doanh thu |
| Secondary User | Chủ doanh nghiệp, giám đốc hoặc quản lý tài chính |
| Business Stakeholder | VPBank |
| External Parties | Đơn vị vận chuyển, cổng thanh toán, sàn thương mại điện tử |
| Current Solutions | Excel, phần mềm quản lý bán hàng, phần mềm kế toán, báo cáo từ đối tác và sao kê ngân hàng |
| Core Need | Kiểm soát số tiền thực nhận, phát hiện chênh lệch và xác định cách xử lý phù hợp |

**→ Kết luận: Người dùng chính mà sản phẩm hướng tới là nhân viên kế toán phụ trách đối soát doanh thu tại các SME bán hàng đa kênh. Đây là đối tượng trực tiếp thực hiện công việc kiểm tra, xác minh và xử lý chênh lệch giữa nhiều nguồn dữ liệu.**

# **2. User Pain Points & Potential Solutions**

| ID | Vấn đề người dùng gặp phải (Pain Point) | Nguyên nhân (Root Cause) | Hệ quả (Business Impact) | Đề xuất giải quyết (Potential Solution) |
| ----- | ----- | ----- | ----- | ----- |
| P01 | Mất nhiều thời gian tổng hợp và đối chiếu dữ liệu | Dữ liệu phân tán trên nhiều hệ thống, định dạng và mã tham chiếu khác nhau | Tăng khối lượng công việc, dễ bỏ sót giao dịch | Tập trung và tự động đối chiếu dữ liệu đa nguồn |
| P02 | Khó xác định chính xác số tiền đáng lẽ phải nhận | Mỗi đối tác có biểu phí, điều khoản và thời điểm áp dụng khác nhau | Khó phát hiện khoản khấu trừ sai hoặc thanh toán thiếu | Tự động tính số tiền thực nhận dự kiến theo hợp đồng |
| P03 | Khó phân biệt tiền đang về và tiền thực sự quá hạn | Mỗi kênh có lịch quyết toán, giờ chốt và thời gian ân hạn riêng | Khiếu nại sai hoặc bỏ sót khoản cần thu hồi | Tự động xác định ngày nhận tiền và phân loại trạng thái |
| P04 | Phát hiện chênh lệch nhưng khó xác định nguyên nhân | Thông tin giữa đơn hàng, thanh toán, ngân hàng và sổ kế toán có thể mâu thuẫn | Tốn thời gian điều tra, xử lý sai đối tượng | AI hỗ trợ điều tra chéo và giải thích nguyên nhân dựa trên bằng chứng |
| P05 | Khó xác định vấn đề nào cần xử lý trước | Thiếu cơ chế phân loại theo mức độ ảnh hưởng và trách nhiệm | Chậm hoàn tiền khách hàng, tăng rủi ro khiếu nại | Tự động phân loại và ưu tiên các trường hợp cần xử lý |
| P06 | Mất thời gian chuẩn bị phương án xử lý và bằng chứng | Nhân viên phải tự tìm kiếm chứng từ, xác định trách nhiệm và soạn yêu cầu | Kéo dài thời gian giải quyết, tăng chi phí vận hành | Đề xuất hành động kèm bằng chứng và người chịu trách nhiệm |
| P07 | Khó kiểm soát quá trình phê duyệt và theo dõi kết quả | Trao đổi qua nhiều công cụ, thiếu lịch sử xử lý tập trung | Dễ bỏ sót, xử lý trùng hoặc thực hiện sai thẩm quyền | Thiết lập quy trình phê duyệt và lưu vết xử lý |
| P08 | Khó đánh giá hiệu quả của từng kênh thu tiền | Thiếu thông tin so sánh tổng hợp về phí, tốc độ thanh toán và chênh lệch | Duy trì các kênh thu tiền kém hiệu quả | Phân tích và đề xuất phương án tối ưu kênh thanh toán |

# **3. Key Insights & Problem Synthesis**

| Nhóm vấn đề | Pain Points | Insight |
| ----- | ----- | ----- |
| Data Fragmentation - Dữ liệu phân tán | P01 | Người dùng gặp khó khăn khi xây dựng một cái nhìn thống nhất về dòng tiền từ nhiều hệ thống. |
| Revenue Visibility - Khả năng kiểm soát doanh thu | P02, P03 | Người dùng cần biết chính xác mình được nhận bao nhiêu tiền, khi nào và khoản nào thực sự bất thường. |
| Investigation & Resolution - Điều tra và xử lý | P04, P05, P06, P07 | Sau khi phát hiện chênh lệch, người dùng vẫn gặp khó khăn trong việc xác định nguyên nhân, mức độ ưu tiên và hành động phù hợp. |
| Channel Optimization - Tối ưu kênh thu tiền | P08 | Người dùng thiếu cơ sở dữ liệu tổng hợp để lựa chọn phương thức thu tiền hiệu quả hơn. |

*→ Góc độ của người dùng - kế toán: “Tôi có thể biết số tiền trong báo cáo đang chênh lệch, nhưng tôi vẫn phải mất nhiều thời gian để xác định tiền đang ở đâu, tại sao lại lệch, khoản nào thực sự cần xử lý và tôi nên làm gì tiếp theo.”*

### **Market Gap - Khoảng trống cần khai thác**

Khoảng trống đề xuất tập trung khai thác nằm ở khả năng:

- Xác định chính xác quyền lợi tài chính của merchant theo hợp đồng.
- Điều tra nguyên nhân chênh lệch xuyên suốt nhiều nguồn dữ liệu.
- Chuyển kết quả điều tra thành quyết định xử lý có căn cứ.
- Kiểm soát việc thực hiện và phê duyệt các quyết định đó.

# **4. Final Problem Statement**

- Các doanh nghiệp bán lẻ nhỏ và vừa kinh doanh đa kênh gặp khó khăn trong việc kiểm soát doanh thu thực nhận do dữ liệu giao dịch phân tán, điều khoản thanh toán phức tạp và sự khác biệt giữa các hệ thống.

- Người phụ trách đối soát phải dành nhiều thời gian để xác định số tiền và thời điểm đáng lẽ được nhận, phân biệt các khoản chậm thanh toán với nguy cơ thất thoát, điều tra nguyên nhân và lựa chọn hành động xử lý phù hợp.

→ Điều này làm gia tăng chi phí vận hành, nguy cơ thất thoát doanh thu, sai sót trong xử lý tiền của khách hàng và hạn chế khả năng tối ưu dòng tiền của doanh nghiệp.

# **5. Proposed Solution - Đề xuất giải pháp tổng thể**

### **How Might We?** Làm thế nào để giúp các doanh nghiệp SME bán hàng đa kênh kiểm soát chính xác doanh thu thực nhận, phát hiện và giải thích các khoản chênh lệch, đồng thời đưa ra quyết định xử lý kịp thời, an toàn và có căn cứ?

### **Solution Proposal: REVIA - AI-powered Revenue Assurance Service**

REVIA là gì?

- REVIA là dịch vụ đối soát và đảm bảo doanh thu ứng dụng AI dành cho doanh nghiệp bán lẻ đa kênh.
- REVIA kết nối và đối chiếu dữ liệu từ các hệ thống bán hàng, thanh toán, vận chuyển, ngân hàng và kế toán để xác định số tiền doanh nghiệp đáng lẽ được nhận, phát hiện các khoản chênh lệch và hỗ trợ điều tra nguyên nhân.
- REVIA đề xuất hành động xử lý phù hợp kèm bằng chứng, trách nhiệm và cơ chế phê duyệt của con người. Đồng thời, dữ liệu đối soát được sử dụng để đánh giá hiệu quả các kênh thu tiền và hỗ trợ merchant lựa chọn giải pháp thanh toán phù hợp, bao gồm các dịch vụ của VPBank.
1. Mô tả chi tiết

![Luồng giải pháp: nạp dữ liệu, dự báo, đối chiếu, điều tra nguyên nhân, đề xuất và phê duyệt, phân tích kênh](images/revia-luong-giai-phap.png)

1. Dữ liệu
- Connector giả lập: phần mềm bán hàng, sàn, cổng thanh toán, ví, đơn vị vận chuyển, phần mềm kế toán
- Upload từ file: dữ liệu VPBank và ngân hàng khác
2. Forecast
- Bước 1. Tìm giao dịch tiền của đơn. Ghép thanh toán vào đơn bằng mã tham chiếu của cổng. Theo yêu cầu của đề, nếu không có giao dịch thành công thì không tạo số tiền và ngày dự kiến.
- Bước 2. Chọn dòng hợp đồng đang có hiệu lực tại ngày giao dịch, theo người bán và đối tác. Ví dụ MOMO đổi phí từ ngày 15/10, nên đơn trước và sau ngày đó dùng hai mức phí khác nhau.
- Bước 3: tính tiền được nhận

```text
cơ sở người bán = giá niêm yết − giảm giá của shop
khách trả  = cơ sở − trợ giá sàn + ship khách trả
phí xử lý = % phí × khách trả (+ % phí thanh toán của sàn) + phí cố định hoa hồng, khấu trừ = % × cơ sở người bán
TIỀN ĐƯỢC NHẬN  = cơ sở + trợ giá sàn + ship khách trả − phí xử lý − hoa hồng − khấu trừ − ship shop chịu
```

- Bước 4: Tính ngày tiền về:
+ Lấy thời điểm giao dịch thành công. Với COD thì lấy thời điểm đặt đơn.
+ Nếu thời điểm đó rơi vào ngày nghỉ, hoặc sau giờ chốt của hợp đồng, thì lùi sang ngày làm việc kế tiếp.
+ Cộng SLA của đối tác, tính bằng ngày làm việc. COD luôn là 7 ngày.
+ Cộng thêm 1 ngày ân hạn. Chỉ sau mốc này đơn mới bị coi là quá hạn.

Expected output: Mỗi đơn có ba trường là tiền dự kiến, ngày dự kiến, và **lý do** dẫn đến hai con số đó (dòng hợp đồng nào, mốc thời gian nào, có lùi qua giờ chốt hay ngày nghỉ không). Bước đối chiếu (F06, F07) dùng ba trường này để xếp đơn vào khớp, đang chờ hoặc quá hạn. Phần lý do cũng là audit trail mà đề bắt buộc.

3. Evaluate
- Tính năng 06,07,09
- Ghép bản ghi theo một chuỗi khóa, tính tiền đã nhận từng đơn, so với kết quả dự báo, gán trạng thái cho mỗi đơn (khớp, đang chờ, ngoại lệ - là 1 trong 4 loại đề hỏi)
- Lưu toàn bộ bản ghi đã dùng cho mỗi kết luận. Danh sách ngoại lệ (F08), bước điều tra (F09) và audit trail (F12) đều đọc lại từ đây.
4. Recommend

Đề xuất kênh cho mỗi người bán: giữ, đổi nhà cung cấp, thêm hoặc bỏ (F15)
Quy tắc đánh giá/chấm điểm từng nhà cung cấp

* Chi phí: phí thực tế, và có vượt hợp đồng không.
* Tốc độ: số ngày tiền về.
* Độ tin cậy: tỷ lệ ngoại lệ, tiền đang rủi ro.
* Rủi ro đối tác: đơn vị vận chuyển không phải trung gian thanh toán có giấy phép, nên tiền COD chỉ được hợp đồng bảo vệ (Phụ lục C).
* Gánh nặng đối soát: tiền về theo cục hay theo từng đơn.

Theo thiết kế, AI viết lời khuyên trên các con số quy tắc đã tính và nêu được đánh đổi; theo tài liệu 10, việc này dùng model nhỏ, mỗi người bán chạy một lần mỗi tháng. Bản MVP chưa xây phần AI này: mỗi lời khuyên kênh do bộ quy tắc đưa ra, kèm quy tắc đã sinh ra nó (BRD 1.0, mục 3.2, BP-02).

Với mỗi đề xuất có dùng dịch vụ không phải của VPBank, hệ thống đặt dịch vụ VPBank gần nhất bên cạnh: MerchantQR, POS/SmartPOS, SoftPOS hoặc EcomPay. Phải nêu cả hai điều: VPBank kém hơn ở đâu, và điều kiện nào thì VPBank tốt hơn. Quy tắc số liệu:

* **Phí:** dùng biểu phí VPBank công bố, hiệu lực 1/8/2026 (tài liệu 09, quyết định D-18). Ví dụ VietQR Pay 0,3%; POS/SoftPOS thẻ ghi nợ nội địa 0,7%; EcomPay nội địa 0,7% cộng 1.500 đồng mỗi giao dịch.
* **Thời gian quyết toán:** VPBank không công bố, nên phải gắn nhãn giả định.
* **Không bao giờ** dùng phí của hợp đồng sandbox cho VPBank.
* **Thứ hạng phải trung thực.** Xếp VPBank đứng đầu thì cũng phải có bằng chứng như mọi dịch vụ khác.
