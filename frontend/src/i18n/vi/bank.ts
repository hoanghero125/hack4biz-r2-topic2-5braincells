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
      earned: 'Doanh nghiệp phải thu theo hợp đồng, cho các đơn đã đánh giá',
      received: 'Khoản doanh nghiệp đã thu cho các đơn này',
      owed: 'Chưa thu đủ so với hợp đồng',
      held: 'Số phải hoàn khách ghi trong từng đề xuất, gồm cả phí',
      heldNone: 'Không có khoản thu thừa',
    },
    cardTitles: { owed: 'Thiếu hụt' },
    needsActionNote: 'gồm Thiếu hụt, Thu thừa và Sai lệch sổ sách',
    verdicts: 'Kết luận theo kênh',
    noAdvice: 'Chưa có kết luận theo kênh cho doanh nghiệp này.',
    error: 'Không tải được bản tóm tắt.',
  },
}
