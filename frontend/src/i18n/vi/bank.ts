export const bank = {
  title: 'Doanh nghiệp',
  listLabel: 'Danh sách doanh nghiệp',
  summaryNote: 'Bản tóm tắt chỉ mở được với doanh nghiệp đã đồng ý chia sẻ.',
  empty: 'Chưa có doanh nghiệp nào để hiển thị.',
  notShared: 'Chưa đồng ý chia sẻ',
  summary: {
    title: 'Tóm tắt doanh nghiệp',
    back: 'Danh sách doanh nghiệp',
    context: 'Dữ liệu đến {date}',
    consent: 'Doanh nghiệp đã đồng ý chia sẻ ngày {date}. Bản tóm tắt chỉ gồm số liệu tổng và kết luận theo kênh.',
    // The lines under the four totals, about the business, for the bank's reader.
    cards: {
      earned: 'Doanh nghiệp phải nhận theo hợp đồng, cho các đơn đã đánh giá',
      received: 'Tiền doanh nghiệp đã ghi nhận cho các đơn này',
      owed: 'Tiền doanh nghiệp chưa nhận theo hợp đồng',
      held: 'Tiền của khách doanh nghiệp đang giữ, phải trả lại',
      heldNone: 'Doanh nghiệp không giữ tiền của khách',
    },
    cardTitles: { owed: 'Còn thiếu' },
    needsActionNote: 'số tiền ở Còn thiếu và Đang giữ hộ khách',
    verdicts: 'Kết luận theo kênh',
    noAdvice: 'Chưa có kết luận theo kênh cho doanh nghiệp này.',
    error: 'Không tải được bản tóm tắt.',
  },
}
