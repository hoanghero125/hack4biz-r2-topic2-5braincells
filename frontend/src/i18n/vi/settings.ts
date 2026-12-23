export const settings = {
  title: 'Cài đặt',
  open: 'Cài đặt',
  close: 'Đóng cài đặt',
  theme: {
    label: 'Chế độ màu',
    help: 'Giao diện sáng, tối hoặc theo cài đặt của thiết bị.',
    options: { light: 'Sáng', dark: 'Tối', system: 'Theo hệ thống' },
  },
  textSize: {
    label: 'Cỡ chữ',
    help: 'Áp dụng cho chữ trên mọi màn hình.',
    options: { small: 'Nhỏ', default: 'Mặc định', large: 'Lớn', xlarge: 'Rất lớn' },
    sampleLabel: 'Xem thử',
    sampleText: 'Văn bản mẫu ở cỡ chữ đã chọn.',
  },
  language: {
    label: 'Ngôn ngữ giao diện',
    help: 'Áp dụng cho toàn bộ giao diện.',
  },
  reset: {
    label: 'Đặt lại mặc định',
    help: 'Đưa chế độ màu và cỡ chữ về mặc định. Ngôn ngữ giữ nguyên.',
    button: 'Đặt lại mặc định',
  },
  announce: {
    theme: 'Chế độ màu: {value}',
    textSize: 'Cỡ chữ: {value}',
    language: 'Ngôn ngữ: {value}',
    reset: 'Đã đặt lại chế độ màu và cỡ chữ về mặc định.',
  },
}
