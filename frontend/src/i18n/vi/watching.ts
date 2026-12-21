export const watching = {
  title: 'Các khoản phải thu',
  note: 'Chưa đến hạn: chưa tới hạn thanh toán theo hợp đồng, chưa cần xử lý. Quá hạn: đã qua hạn thanh toán mà chưa thu đủ (các đơn Thiếu hụt).',
  tableLabel: 'Các khoản phải thu',
  summary: {
    total: 'Tổng phải thu',
    inTerm: 'Phải thu chưa đến hạn',
    overdue: 'Phải thu quá hạn',
    count: '{n} đơn',
    countOne: '{n} đơn',
  },
  status: {
    inTerm: 'Chưa đến hạn',
    overdue: 'Quá hạn',
  },
  columns: {
    orderId: 'Mã đơn',
    status: 'Tình trạng',
    channel: 'Kênh',
    provider: 'Nhà cung cấp',
    stillDue: 'Số tiền phải thu',
    expected: 'Ngày thu dự kiến',
    grace: 'Hạn thanh toán',
    recheck: 'Ngày rà soát lại',
  },
  noDate: 'Chưa có ngày',
  empty: 'Không có khoản phải thu nào.',
  error: 'Không tải được các khoản phải thu.',
}
