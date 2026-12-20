export const watching = {
  title: 'Phải thu trong hạn',
  note: 'Các khoản phải thu dưới đây chưa đến hạn thanh toán theo hợp đồng nên chưa cần xử lý.',
  tableLabel: 'Các khoản phải thu trong hạn',
  columns: {
    orderId: 'Mã đơn',
    channel: 'Kênh',
    provider: 'Nhà cung cấp',
    stillDue: 'Số tiền phải thu',
    expected: 'Ngày thu dự kiến',
    grace: 'Hạn thanh toán',
    recheck: 'Ngày rà soát lại',
  },
  noDate: 'Chưa có ngày',
  empty: 'Không có khoản phải thu nào trong hạn.',
  error: 'Không tải được các khoản phải thu trong hạn.',
}
