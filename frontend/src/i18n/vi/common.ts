import type { ErrorCode, Role } from '../../api/types'

export const common = {
  appName: 'Tiền Về',
  retry: 'Thử lại',
  emptyValue: '–',
  language: {
    label: 'Ngôn ngữ',
    vi: 'Tiếng Việt',
    en: 'English',
    switchToVi: 'Chuyển sang tiếng Việt',
    switchToEn: 'Switch to English',
  },
  currencyUnit: 'VND',
  unknownRole: 'Vai trò khác',
  roles: {
    MERCHANT_OWNER: 'Chủ doanh nghiệp',
    MERCHANT_ACCOUNTANT: 'Kế toán',
    SECOND_APPROVER: 'Người phê duyệt thứ hai',
    BANK_STAFF: 'Nhân viên ngân hàng',
  } satisfies Record<Role, string>,
  errors: {
    NOT_SIGNED_IN: 'Bạn chưa đăng nhập. Vui lòng chọn một người dùng để tiếp tục.',
    FORBIDDEN_MERCHANT: 'Bạn không có quyền mở dữ liệu của doanh nghiệp này.',
    CONSENT_REQUIRED: 'Doanh nghiệp chưa đồng ý chia sẻ dữ liệu này.',
    NOT_AN_APPROVER: 'Bạn không có quyền phê duyệt.',
    NOT_FOUND: 'Không tìm thấy dữ liệu được yêu cầu.',
    METHOD_NOT_ALLOWED: 'Thao tác này không được hỗ trợ.',
    INVALID_STATE: 'Thao tác này không còn phù hợp với trạng thái hiện tại.',
    SECOND_APPROVER_MUST_DIFFER: 'Người phê duyệt thứ hai phải khác người phê duyệt thứ nhất.',
    ALREADY_DECIDED: 'Đề xuất này đã được quyết định.',
    STALE_FINDING: 'Kết quả đã thay đổi. Vui lòng tải lại.',
    DETERMINATION_REQUIRED: 'Cần ghi nhận kết luận trước khi tiếp tục.',
    INVESTIGATION_IN_PROGRESS: 'Cuộc điều tra đang chạy. Vui lòng chờ.',
    VALIDATION_ERROR: 'Yêu cầu không hợp lệ. Vui lòng kiểm tra lại các lựa chọn.',
    INTERNAL: 'Hệ thống gặp lỗi. Vui lòng thử lại sau.',
  } satisfies Record<ErrorCode, string>,
}
