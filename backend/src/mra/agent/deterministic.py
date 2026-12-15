"""Deterministic stand-in for investigations (architecture.md 2.2, 4.9; agent-contracts.md 7).

Produces the exact `InvestigationResult` schema from plain `StandInFacts` using bilingual
templates with double-brace references and zero raw digits.

Boundary rule: this module imports NOTHING from `mra.core.classify`, `mra.core.sizing`,
or `mra.core.pipeline`.
"""

from __future__ import annotations

from dataclasses import dataclass

from mra.agent.types import (
    ActionComponent,
    BilingualText,
    CauseCode,
    FactRegistry,
    HumanDetermination,
    Hypothesis,
    Investigation,
    InvestigationResult,
    InvestigationSource,
    InvestigationStatus,
    OwnerTeam,
    ProposedAction,
    Recipient,
    StandInFacts,
)
from mra.core.records import MerchantId, OrderId
from mra.core.scope import MerchantScope


@dataclass(frozen=True, slots=True)
class _CauseTemplate:
    components: tuple[ActionComponent, ...]
    recipient: Recipient
    owner_team: OwnerTeam
    alternative_cause: CauseCode
    explanation_vi: str
    explanation_en: str
    summary_vi: str
    summary_en: str
    draft_vi: str
    draft_en: str
    needs_determination: bool = False
    determination_question_vi: str | None = None
    determination_question_en: str | None = None
    all_hypotheses_vi: str | None = None
    all_hypotheses_en: str | None = None


_TEMPLATES: dict[CauseCode, _CauseTemplate] = {
    "NONE": _CauseTemplate(
        components=("WAIT",),
        recipient="NONE",
        owner_team="merchant_finance",
        alternative_cause="IN_TRANSIT",
        explanation_vi=(
            "Đơn hàng {{order_ref}} đã khớp hoàn toàn giữa chứng từ thanh toán, quyết toán và sổ "
            "sách."
        ),
        explanation_en=(
            "Order {{order_ref}} reconciles completely across payment, payout, and accounting "
            "records."
        ),
        summary_vi="Không cần hành động cho đơn {{order_ref}}.",
        summary_en="No action is required for order {{order_ref}}.",
        draft_vi="Đơn {{order_ref}} đã khớp đầy đủ, không cần xử lý thêm.",
        draft_en="Order {{order_ref}} is fully matched; no further action is needed.",
    ),
    "IN_TRANSIT": _CauseTemplate(
        components=("WAIT",),
        recipient="NONE",
        owner_team="merchant_finance",
        alternative_cause="SETTLEMENT_LATE",
        explanation_vi=(
            "Đơn {{order_ref}} vẫn đang trong hạn quyết toán theo hợp đồng và chưa đến ngày kiểm "
            "tra lại "
            "{{finding.recheck_date}}."
        ),
        explanation_en=(
            "Order {{order_ref}} remains inside its contractual payout window prior to the "
            "re-check date "
            "{{finding.recheck_date}}."
        ),
        summary_vi=(
            "Tiếp tục theo dõi đơn {{order_ref}} đến ngày {{finding.recheck_date}}, chưa cần xử lý."
        ),
        summary_en=(
            "Continue monitoring order {{order_ref}} until {{finding.recheck_date}}; no action is "
            "needed."
        ),
        draft_vi=(
            "Đơn {{order_ref}} đang trong chu kỳ quyết toán bình thường. Dự kiến kiểm tra lại vào "
            "ngày "
            "{{finding.recheck_date}}."
        ),
        draft_en=(
            "Order {{order_ref}} is within its normal settlement cycle. Scheduled re-check date: "
            "{{finding.recheck_date}}."
        ),
    ),
    "FEE_NOT_ACCRUED": _CauseTemplate(
        components=("BOOK_CORRECTION",),
        recipient="INTERNAL",
        owner_team="merchant_finance",
        alternative_cause="FEE_OVERCHARGE",
        explanation_vi=(
            "Phí thanh toán trên quyết toán của đơn {{order_ref}} đúng hợp đồng và tiền net đã về "
            "đủ, "
            "nhưng sổ sách chưa hạch toán khoản phí {{finding.book_gap_vnd}}."
        ),
        explanation_en=(
            "The payout fee for order {{order_ref}} matches the contract and net funds arrived, "
            "but the books have not accrued the fee of {{finding.book_gap_vnd}}."
        ),
        summary_vi=(
            "Hạch toán bổ sung chi phí cổng cho đơn {{order_ref}} số tiền {{finding.book_gap_vnd}}."
        ),
        summary_en=(
            "Book the missing gateway fee of {{finding.book_gap_vnd}} for order {{order_ref}}."
        ),
        draft_vi=(
            "Đề xuất bút toán điều chỉnh cho đơn {{order_ref}}: ghi nhận chi phí cổng "
            "{{finding.book_gap_vnd}} "
            "và cấn trừ công nợ tương ứng. Không gửi khiếu nại nhà cung cấp."
        ),
        draft_en=(
            "Proposed journal correction for order {{order_ref}}: accrue gateway fee of "
            "{{finding.book_gap_vnd}} "
            "and clear the open receivable. Do not file a provider claim."
        ),
    ),
    "FEE_OVERCHARGE": _CauseTemplate(
        components=("CLAIM",),
        recipient="PROVIDER",
        owner_team="payment_ops",
        alternative_cause="STALE_FEE_SCHEDULE",
        explanation_vi=(
            "Đơn {{order_ref}} bị thu phí thực tế cao hơn biểu phí hợp đồng còn hiệu lực, "
            "phát sinh phần chênh lệch cần truy đòi {{finding.exposure_vnd}}."
        ),
        explanation_en=(
            "Order {{order_ref}} was charged a fee above the effective contract schedule, "
            "creating a claimable shortfall of {{finding.exposure_vnd}}."
        ),
        summary_vi=(
            "Gửi yêu cầu hoàn phần phí thu vượt {{finding.exposure_vnd}} cho đơn {{order_ref}}."
        ),
        summary_en=(
            "Submit a claim for the overcharged fee of {{finding.exposure_vnd}} on order "
            "{{order_ref}}."
        ),
        draft_vi=(
            "Kính gửi đối tác thanh toán, đơn {{order_ref}} bị khấu trừ phí vượt biểu phí hợp đồng "
            "hiệu lực. "
            "Đề nghị kiểm tra và hoàn lại phần chênh lệch {{finding.exposure_vnd}}."
        ),
        draft_en=(
            "Dear payment provider, order {{order_ref}} was deducted a fee exceeding the active "
            "contract rate. "
            "Please review and refund the excess fee of {{finding.exposure_vnd}}."
        ),
    ),
    "STALE_FEE_SCHEDULE": _CauseTemplate(
        components=("BOOK_CORRECTION",),
        recipient="INTERNAL",
        owner_team="merchant_finance",
        alternative_cause="FEE_OVERCHARGE",
        explanation_vi=(
            "Quyết toán của đơn {{order_ref}} áp dụng đúng biểu phí mới theo hợp đồng hiệu lực, "
            "nhưng sổ nội bộ vẫn tính theo biểu phí cũ nên còn lệch sổ {{finding.book_gap_vnd}}."
        ),
        explanation_en=(
            "The payout for order {{order_ref}} applied the updated contract schedule correctly, "
            "while internal books used the prior rate, leaving a book gap of "
            "{{finding.book_gap_vnd}}."
        ),
        summary_vi=(
            "Cập nhật biểu phí nội bộ và hạch toán bổ sung {{finding.book_gap_vnd}} cho đơn "
            "{{order_ref}}."
        ),
        summary_en=(
            "Update the internal fee table and book the difference of {{finding.book_gap_vnd}} for "
            "order {{order_ref}}."
        ),
        draft_vi=(
            "Đề xuất điều chỉnh sổ sách cho đơn {{order_ref}}: cập nhật theo biểu phí hiệu lực và "
            "ghi nhận "
            "chênh lệch {{finding.book_gap_vnd}}. Không khiếu nại nhà cung cấp."
        ),
        draft_en=(
            "Proposed internal book adjustment for order {{order_ref}}: align with the effective "
            "fee schedule "
            "and record the {{finding.book_gap_vnd}} difference. Do not raise a provider claim."
        ),
    ),
    "SETTLEMENT_LATE": _CauseTemplate(
        components=("CLAIM",),
        recipient="PROVIDER",
        owner_team="payment_ops",
        alternative_cause="IN_TRANSIT",
        explanation_vi=(
            "Giao dịch của đơn {{order_ref}} đã thu thành công nhưng đã quá hạn quyết toán và ngày "
            "ân hạn, "
            "chưa có tiền về với số tiền rủi ro {{finding.exposure_vnd}}."
        ),
        explanation_en=(
            "Payment for order {{order_ref}} succeeded but passed its expected payout date and "
            "grace window "
            "with no settlement received, leaving {{finding.exposure_vnd}} at risk."
        ),
        summary_vi=(
            "Mở tra soát nhà cung cấp cho khoản quyết toán quá hạn {{finding.exposure_vnd}} của "
            "đơn {{order_ref}}."
        ),
        summary_en=(
            "Open a provider trace for the overdue payout of {{finding.exposure_vnd}} on order "
            "{{order_ref}}."
        ),
        draft_vi=(
            "Kính gửi nhà cung cấp, đơn {{order_ref}} đã thanh toán thành công nhưng quá hạn quyết "
            "toán theo hợp đồng. "
            "Đề nghị tra soát và chuyển trả số tiền net {{finding.exposure_vnd}}."
        ),
        draft_en=(
            "Dear provider, order {{order_ref}} was captured successfully and is past its "
            "contractual settlement window. "
            "Please investigate and remit the net amount of {{finding.exposure_vnd}}."
        ),
    ),
    "REFUND_NOT_SYNCED": _CauseTemplate(
        components=("BOOK_CORRECTION",),
        recipient="INTERNAL",
        owner_team="merchant_finance",
        alternative_cause="CANCEL_NOT_REFUNDED",
        explanation_vi=(
            "Nhà cung cấp đã hoàn tiền cho khách và khấu trừ trên quyết toán của đơn "
            "{{order_ref}}, "
            "nhưng hệ thống đơn và sổ sách chưa ghi giảm doanh thu."
        ),
        explanation_en=(
            "The provider completed a customer refund and deducted it from payout for order "
            "{{order_ref}}, "
            "but the order system and books have not reversed the sale."
        ),
        summary_vi="Ghi nhận bút toán hoàn tiền và giảm doanh thu cho đơn {{order_ref}}.",
        summary_en="Record the refund reversal and reduce booked revenue for order {{order_ref}}.",
        draft_vi=(
            "Đề xuất điều chỉnh sổ sách cho đơn {{order_ref}}: hạch toán giao dịch hoàn tiền đã "
            "xác nhận "
            "và điều chỉnh giảm doanh thu, thuế tương ứng."
        ),
        draft_en=(
            "Proposed book correction for order {{order_ref}}: record the confirmed provider "
            "refund "
            "and reverse the corresponding revenue and VAT entries."
        ),
    ),
    "COD_NOT_REMITTED": _CauseTemplate(
        components=("CLAIM",),
        recipient="CARRIER",
        owner_team="carrier_ops",
        alternative_cause="IN_TRANSIT",
        explanation_vi=(
            "Đơn thu hộ COD {{order_ref}} đã giao thành công và hãng vận chuyển đã thu tiền, "
            "nhưng đã quá hạn nộp tiền với số tiền net cần truy đòi {{finding.exposure_vnd}}."
        ),
        explanation_en=(
            "COD order {{order_ref}} was delivered and collected by the carrier, "
            "but remittance is overdue with a claimable net amount of {{finding.exposure_vnd}}."
        ),
        summary_vi=(
            "Gửi yêu cầu đối soát và đòi tiền COD quá hạn {{finding.exposure_vnd}} cho đơn "
            "{{order_ref}}."
        ),
        summary_en=(
            "Submit an overdue COD remittance claim of {{finding.exposure_vnd}} for order "
            "{{order_ref}}."
        ),
        draft_vi=(
            "Kính gửi đơn vị vận chuyển, vận đơn của đơn {{order_ref}} đã giao thành công nhưng "
            "chưa nộp tiền COD "
            "quá thời hạn hợp đồng. Đề nghị cung cấp bảng kê và chuyển trả số tiền net "
            "{{finding.exposure_vnd}}."
        ),
        draft_en=(
            "Dear carrier, the shipment for order {{order_ref}} was delivered and collected but "
            "remains unremitted "
            "past the contractual SLA. Please provide the remittance statement and settle "
            "{{finding.exposure_vnd}}."
        ),
    ),
    "TRANSFER_UNMATCHED": _CauseTemplate(
        components=("APPLY_BANK_CREDIT",),
        recipient="INTERNAL",
        owner_team="bank_recon",
        alternative_cause="SETTLEMENT_LATE",
        explanation_vi=(
            "Tiền chuyển khoản cho đơn {{order_ref}} đã vào tài khoản ngân hàng nhưng nội dung "
            "thiếu mã đơn, "
            "cần đối ứng báo có thay vì liên hệ lại khách hàng."
        ),
        explanation_en=(
            "The bank transfer for order {{order_ref}} arrived in the merchant account without an "
            "order reference; "
            "it requires internal credit application rather than contacting the buyer."
        ),
        summary_vi="Đối ứng báo có ngân hàng vào công nợ đơn {{order_ref}} trong sổ nội bộ.",
        summary_en="Apply the unmatched bank credit internally to clear order {{order_ref}}.",
        draft_vi=(
            "Đề xuất hạch toán đối ứng báo có ngân hàng cho đơn {{order_ref}} và đóng công nợ phải "
            "thu. "
            "Không liên hệ khách hàng."
        ),
        draft_en=(
            "Proposed internal reconciliation: apply the matching bank credit to order "
            "{{order_ref}} "
            "and close the open receivable. Do not contact the buyer."
        ),
    ),
    "DUPLICATE_CAPTURE": _CauseTemplate(
        components=("REFUND_CUSTOMER", "BOOK_CORRECTION"),
        recipient="CUSTOMER",
        owner_team="payment_ops",
        alternative_cause="CANCEL_NOT_REFUNDED",
        explanation_vi=(
            "Đơn {{order_ref}} bị ghi nhận thu tiền trùng lặp, khiến cửa hàng đang giữ thừa tiền "
            "của khách "
            "với số tiền {{finding.exposure_vnd}}."
        ),
        explanation_en=(
            "Order {{order_ref}} has duplicate successful captures, leaving excess customer funds "
            "of "
            "{{finding.exposure_vnd}} held by the merchant."
        ),
        summary_vi=(
            "Ưu tiên hoàn trả khoản thu trùng {{finding.action_amount_vnd}} cho khách và hạch toán "
            "điều chỉnh đơn {{order_ref}}."
        ),
        summary_en=(
            "Prioritise refunding the duplicate capture of {{finding.action_amount_vnd}} and "
            "adjust the books for order {{order_ref}}."
        ),
        draft_vi=(
            "Đề xuất hoàn tiền giao dịch thu trùng cho đơn {{order_ref}} số tiền "
            "{{finding.action_amount_vnd}} "
            "(cần phê duyệt có định danh trước khi thực hiện) và ghi nhận bút toán phải trả tương "
            "ứng."
        ),
        draft_en=(
            "Proposed refund of the duplicate capture on order {{order_ref}} for "
            "{{finding.action_amount_vnd}} "
            "(subject to named human approval before execution) together with the offsetting "
            "liability booking."
        ),
    ),
    "PARTIAL_PAYMENT": _CauseTemplate(
        components=("COLLECT_FROM_CUSTOMER",),
        recipient="CUSTOMER",
        owner_team="merchant_finance",
        alternative_cause="FEE_OVERCHARGE",
        explanation_vi=(
            "Đơn {{order_ref}} đã giao nhưng số tiền khách thanh toán còn thiếu so với giá trị "
            "phải thu, "
            "phần thiếu hiện là {{finding.exposure_vnd}}."
        ),
        explanation_en=(
            "Order {{order_ref}} was delivered with only a partial payment received, "
            "leaving an unpaid balance of {{finding.exposure_vnd}}."
        ),
        summary_vi=(
            "Đối chiếu và thu bổ sung phần còn thiếu {{finding.exposure_vnd}} cho đơn "
            "{{order_ref}}."
        ),
        summary_en=(
            "Follow up to collect the remaining balance of {{finding.exposure_vnd}} on order "
            "{{order_ref}}."
        ),
        draft_vi=(
            "Đề xuất liên hệ khách hàng xác nhận và thanh toán phần còn thiếu "
            "{{finding.exposure_vnd}} "
            "của đơn {{order_ref}} sau khi được phê duyệt."
        ),
        draft_en=(
            "Proposed customer follow-up to confirm and settle the remaining unpaid balance of "
            "{{finding.exposure_vnd}} for order {{order_ref}} upon approval."
        ),
    ),
    "PLATFORM_SUBSIDY_MISSING": _CauseTemplate(
        components=("BOOK_CORRECTION",),
        recipient="INTERNAL",
        owner_team="merchant_finance",
        alternative_cause="COMMISSION_NOT_ACCRUED",
        explanation_vi=(
            "Quyết toán của đơn {{order_ref}} đã bao gồm khoản trợ giá sàn, nhưng sổ sách chưa ghi "
            "nhận "
            "doanh thu trợ giá nên phát sinh chênh lệch sổ {{finding.book_gap_vnd}}."
        ),
        explanation_en=(
            "The payout for order {{order_ref}} included the platform subsidy, but the books "
            "omitted it, "
            "leaving a bookkeeping gap of {{finding.book_gap_vnd}}."
        ),
        summary_vi=(
            "Hạch toán bổ sung doanh thu trợ giá sàn {{finding.book_gap_vnd}} cho đơn "
            "{{order_ref}}."
        ),
        summary_en=(
            "Record the missing platform subsidy revenue of {{finding.book_gap_vnd}} for order "
            "{{order_ref}}."
        ),
        draft_vi=(
            "Đề xuất bút toán điều chỉnh cho đơn {{order_ref}}: ghi nhận doanh thu trợ giá sàn "
            "{{finding.book_gap_vnd}} và kết chuyển số dư treo tương ứng."
        ),
        draft_en=(
            "Proposed book correction for order {{order_ref}}: recognise platform subsidy revenue "
            "of "
            "{{finding.book_gap_vnd}} and clear the deferred balance."
        ),
    ),
    "COMMISSION_NOT_ACCRUED": _CauseTemplate(
        components=("BOOK_CORRECTION",),
        recipient="INTERNAL",
        owner_team="merchant_finance",
        alternative_cause="FEE_OVERCHARGE",
        explanation_vi=(
            "Quyết toán sàn cho đơn {{order_ref}} đã trừ hoa hồng đúng hợp đồng, nhưng sổ kế toán "
            "chưa hạch toán "
            "nên còn treo công nợ {{finding.book_gap_vnd}}."
        ),
        explanation_en=(
            "The marketplace payout for order {{order_ref}} deducted contractual commission "
            "correctly, "
            "but the books did not accrue it, leaving {{finding.book_gap_vnd}} open."
        ),
        summary_vi=(
            "Hạch toán chi phí hoa hồng sàn {{finding.book_gap_vnd}} và đóng công nợ đơn "
            "{{order_ref}}."
        ),
        summary_en=(
            "Accrue marketplace commission of {{finding.book_gap_vnd}} and close the receivable on "
            "order {{order_ref}}."
        ),
        draft_vi=(
            "Đề xuất bút toán nội bộ cho đơn {{order_ref}}: ghi nhận hoa hồng sàn "
            "{{finding.book_gap_vnd}} "
            "theo dòng quyết toán. Không gửi khiếu nại sàn."
        ),
        draft_en=(
            "Proposed internal journal entry for order {{order_ref}}: accrue marketplace "
            "commission of "
            "{{finding.book_gap_vnd}} per the payout line. Do not file a marketplace claim."
        ),
    ),
    "PROVIDER_HOLD": _CauseTemplate(
        components=("PROVIDE_DOCUMENTS",),
        recipient="PROVIDER",
        owner_team="payment_ops",
        alternative_cause="SETTLEMENT_LATE",
        explanation_vi=(
            "Giao dịch của đơn {{order_ref}} đang bị nhà cung cấp tạm giữ quá hạn ân hạn với giá "
            "trị dự kiến "
            "{{finding.exposure_vnd}}."
        ),
        explanation_en=(
            "Funds for order {{order_ref}} are held by the provider past the grace window with a "
            "projected "
            "exposure of {{finding.exposure_vnd}}."
        ),
        summary_vi=(
            "Bổ sung chứng từ giải tỏa tạm giữ cho khoản {{finding.exposure_vnd}} của đơn "
            "{{order_ref}}."
        ),
        summary_en=(
            "Submit supporting documents to release the held payout of {{finding.exposure_vnd}} on "
            "order {{order_ref}}."
        ),
        draft_vi=(
            "Kính gửi nhà cung cấp, đề nghị cung cấp danh mục chứng từ cần thiết để giải tỏa khoản "
            "tạm giữ "
            "{{finding.exposure_vnd}} của đơn {{order_ref}}."
        ),
        draft_en=(
            "Dear provider, please advise on the required documentation to release the held amount "
            "of "
            "{{finding.exposure_vnd}} for order {{order_ref}}."
        ),
    ),
    "SHIPPING_OMITTED": _CauseTemplate(
        components=("CLAIM",),
        recipient="PROVIDER",
        owner_team="payment_ops",
        alternative_cause="FEE_OVERCHARGE",
        explanation_vi=(
            "Khách đã thanh toán đầy đủ phí vận chuyển cho đơn {{order_ref}}, nhưng dòng quyết "
            "toán thiếu khoản "
            "phí vận chuyển {{finding.exposure_vnd}}."
        ),
        explanation_en=(
            "The customer paid shipping in full for order {{order_ref}}, but the payout omitted "
            "the shipping "
            "amount of {{finding.exposure_vnd}}."
        ),
        summary_vi=(
            "Khiếu nại nhà cung cấp trả bổ sung phần phí vận chuyển bị thiếu "
            "{{finding.exposure_vnd}} của đơn {{order_ref}}."
        ),
        summary_en=(
            "Claim the omitted shipping amount of {{finding.exposure_vnd}} from the provider for "
            "order {{order_ref}}."
        ),
        draft_vi=(
            "Kính gửi nhà cung cấp, dòng quyết toán của đơn {{order_ref}} thiếu khoản phí vận "
            "chuyển khách đã trả "
            "là {{finding.exposure_vnd}}. Đề nghị đối chiếu và chi trả bổ sung."
        ),
        draft_en=(
            "Dear provider, the settlement line for order {{order_ref}} omitted customer shipping "
            "of "
            "{{finding.exposure_vnd}}. Please verify and remit the missing amount."
        ),
    ),
    "CHARGEBACK": _CauseTemplate(
        components=("DISPUTE_CHARGEBACK", "BOOK_CORRECTION"),
        recipient="PROVIDER",
        owner_team="payment_ops",
        alternative_cause="REFUND_NOT_SYNCED",
        explanation_vi=(
            "Đơn {{order_ref}} phát sinh khoản ghi nợ tranh chấp thẻ ngoài quyết toán với tổng giá "
            "trị "
            "{{finding.exposure_vnd}}, sổ sách chưa ghi nhận."
        ),
        explanation_en=(
            "Order {{order_ref}} incurred an acquirer chargeback debit of {{finding.exposure_vnd}} "
            "that has not yet been recorded in the books."
        ),
        summary_vi=(
            "Lập hồ sơ phản hồi tranh chấp thẻ và hạch toán dự phòng {{finding.exposure_vnd}} cho "
            "đơn {{order_ref}}."
        ),
        summary_en=(
            "Prepare chargeback dispute evidence and book a provision of {{finding.exposure_vnd}} "
            "for order {{order_ref}}."
        ),
        draft_vi=(
            "Đề xuất tập hợp hóa đơn và bằng chứng giao hàng để gửi phản hồi tranh chấp thẻ cho "
            "đơn {{order_ref}} "
            "đúng thời hạn, đồng thời hạch toán khoản ghi nợ {{finding.exposure_vnd}}."
        ),
        draft_en=(
            "Proposed chargeback response package with invoice and delivery proof for order "
            "{{order_ref}} "
            "within the scheme deadline, alongside booking the {{finding.exposure_vnd}} debit."
        ),
    ),
    "CANCEL_NOT_REFUNDED": _CauseTemplate(
        components=("REFUND_CUSTOMER", "BOOK_CORRECTION"),
        recipient="CUSTOMER",
        owner_team="merchant_finance",
        alternative_cause="REFUND_NOT_SYNCED",
        explanation_vi=(
            "Đơn {{order_ref}} đã hủy nhưng cửa hàng vẫn đang giữ tiền đã thu của khách với số "
            "tiền "
            "{{finding.exposure_vnd}} và chưa có giao dịch hoàn."
        ),
        explanation_en=(
            "Order {{order_ref}} was cancelled while captured customer funds of "
            "{{finding.exposure_vnd}} "
            "remain unrefunded."
        ),
        summary_vi=(
            "Ưu tiên đề xuất hoàn tiền {{finding.action_amount_vnd}} cho khách và điều chỉnh sổ "
            "đơn {{order_ref}}."
        ),
        summary_en=(
            "Prioritise proposing a refund of {{finding.action_amount_vnd}} to the customer and "
            "adjust books for order {{order_ref}}."
        ),
        draft_vi=(
            "Đề xuất hoàn tiền cho đơn đã hủy {{order_ref}} số tiền {{finding.action_amount_vnd}} "
            "sau khi được "
            "phê duyệt có định danh, kèm bút toán giảm doanh thu."
        ),
        draft_en=(
            "Proposed customer refund for cancelled order {{order_ref}} of "
            "{{finding.action_amount_vnd}} "
            "following named approval, together with the revenue reversal entry."
        ),
    ),
    "ORDER_MAPPING_ERROR": _CauseTemplate(
        components=("INTERNAL_REVIEW",),
        recipient="INTERNAL",
        owner_team="payment_ops",
        alternative_cause="FALSE_PAYMENT_SUCCESS",
        explanation_vi=(
            "Mã đơn trên hệ thống bán hàng và mã tham chiếu phía cổng thanh toán cho đơn "
            "{{order_ref}} mâu thuẫn nhau; "
            "cần người xác nhận nội bộ trước khi đề xuất bất kỳ hành động nào."
        ),
        explanation_en=(
            "The order system link and gateway reference disagree for order {{order_ref}}; "
            "human determination is required before any external action is proposed."
        ),
        summary_vi=(
            "Kiểm tra nội bộ xung đột mã đơn cho {{order_ref}}; không gửi thông báo tới khách hàng."
        ),
        summary_en=(
            "Perform internal review of the conflicting order identifiers for {{order_ref}}; do "
            "not contact either customer."
        ),
        draft_vi=(
            "Đề xuất rà soát nội bộ xung đột liên kết mã đơn cho {{order_ref}} với số tiền liên "
            "quan "
            "{{finding.exposure_vnd}}. Chờ người có thẩm quyền xác nhận liên kết đúng trước khi "
            "sửa sổ."
        ),
        draft_en=(
            "Proposed internal review of the order-link conflict on {{order_ref}} involving "
            "{{finding.exposure_vnd}}. "
            "Await named human determination before any link or book correction."
        ),
        needs_determination=True,
        determination_question_vi=(
            "Vui lòng xác nhận liên kết đúng giữa mã tham chiếu cổng thanh toán và mã đơn nội bộ "
            "cho đơn {{order_ref}}."
        ),
        determination_question_en=(
            "Please confirm whether the gateway reference or the order-system link governs order "
            "{{order_ref}}."
        ),
        all_hypotheses_vi=(
            "Bất kể liên kết nào đúng, chỉ có một giao dịch thanh toán hợp lệ và một đơn còn chưa "
            "thu; không gửi thông báo cho khách hàng trước khi xác nhận."
        ),
        all_hypotheses_en=(
            "Under either hypothesis, only one payment arrived and one sale remains unpaid; "
            "nothing is sent to either customer until confirmed."
        ),
    ),
    "FALSE_PAYMENT_SUCCESS": _CauseTemplate(
        components=("INTERNAL_REVIEW",),
        recipient="INTERNAL",
        owner_team="payment_ops",
        alternative_cause="SETTLEMENT_LATE",
        explanation_vi=(
            "Hệ thống bán hàng đánh dấu đơn {{order_ref}} đã thanh toán nhưng không có giao dịch "
            "thành công "
            "tại cổng thanh toán và không có báo có, phát sinh rủi ro {{finding.exposure_vnd}}."
        ),
        explanation_en=(
            "The order system marked order {{order_ref}} as paid, but no successful gateway "
            "capture or bank "
            "credit exists, leaving {{finding.exposure_vnd}} at risk."
        ),
        summary_vi=(
            "Đối chiếu nhật ký thiết bị và cổng thanh toán cho đơn {{order_ref}} số tiền "
            "{{finding.exposure_vnd}}."
        ),
        summary_en=(
            "Reconcile terminal logs with the payment gateway for {{finding.exposure_vnd}} on "
            "order {{order_ref}}."
        ),
        draft_vi=(
            "Đề xuất rà soát nội bộ nhật ký thu tiền và cổng thanh toán cho đơn {{order_ref}} với "
            "khoản chênh lệch "
            "{{finding.exposure_vnd}} trước khi quyết định bước tiếp theo."
        ),
        draft_en=(
            "Proposed internal review of terminal and gateway logs for order {{order_ref}} "
            "covering "
            "{{finding.exposure_vnd}} before deciding next steps."
        ),
    ),
    "CASH_DRAWER_SHORT": _CauseTemplate(
        components=("INTERNAL_REVIEW",),
        recipient="INTERNAL",
        owner_team="store_ops",
        alternative_cause="FALSE_PAYMENT_SUCCESS",
        explanation_vi=(
            "Biên bản kiểm quỹ cuối ngày ghi nhận thiếu tiền mặt so với tổng thu trên máy bán "
            "hàng; "
            "theo quy ước báo cáo, khoản thiếu {{finding.exposure_vnd}} được hiển thị tại đơn "
            "{{order_ref}}."
        ),
        explanation_en=(
            "The end-of-day cash count recorded a drawer shortage versus POS cash receipts; "
            "by reporting convention the {{finding.exposure_vnd}} shortage is shown on order "
            "{{order_ref}}."
        ),
        summary_vi=(
            "Kiểm tra ca thu ngân đối với khoản thiếu quỹ {{finding.exposure_vnd}} gắn trên đơn "
            "{{order_ref}}."
        ),
        summary_en=(
            "Review the cashier shift for the {{finding.exposure_vnd}} drawer shortage reported on "
            "order {{order_ref}}."
        ),
        draft_vi=(
            "Đề xuất đối chiếu biên bản kiểm quỹ và ca thu ngân cho khoản thiếu tiền mặt "
            "{{finding.exposure_vnd}} "
            "được phản ánh trên đơn {{order_ref}}."
        ),
        draft_en=(
            "Proposed shift review of the daily cash count for the {{finding.exposure_vnd}} "
            "shortage "
            "reported against order {{order_ref}}."
        ),
    ),
    "WITHHOLDING_NOT_ACCRUED": _CauseTemplate(
        components=("BOOK_CORRECTION",),
        recipient="INTERNAL",
        owner_team="merchant_finance",
        alternative_cause="FEE_OVERCHARGE",
        explanation_vi=(
            "Quyết toán sàn cho đơn {{order_ref}} đã khấu trừ khoản giữ lại theo hợp đồng mô "
            "phỏng, "
            "nhưng sổ sách chưa hạch toán nên còn lệch sổ {{finding.book_gap_vnd}}."
        ),
        explanation_en=(
            "The marketplace payout for order {{order_ref}} deducted the contractual withholding "
            "term, "
            "but the books did not record it, leaving {{finding.book_gap_vnd}} open."
        ),
        summary_vi=(
            "Hạch toán bổ sung khoản khấu trừ trên quyết toán {{finding.book_gap_vnd}} cho đơn "
            "{{order_ref}}."
        ),
        summary_en=(
            "Book the payout withholding deduction of {{finding.book_gap_vnd}} for order "
            "{{order_ref}}."
        ),
        draft_vi=(
            "Đề xuất bút toán điều chỉnh cho đơn {{order_ref}}: ghi nhận khoản khấu trừ trên quyết "
            "toán "
            "{{finding.book_gap_vnd}} và đóng công nợ tương ứng."
        ),
        draft_en=(
            "Proposed journal adjustment for order {{order_ref}}: record the payout withholding "
            "deduction "
            "of {{finding.book_gap_vnd}} and clear the open receivable."
        ),
    ),
    "PAYOUT_NETTING": _CauseTemplate(
        components=("CLAIM",),
        recipient="MARKETPLACE",
        owner_team="marketplace_ops",
        alternative_cause="COMMISSION_NOT_ACCRUED",
        explanation_vi=(
            "Quyết toán sàn đã trừ khoản phạt {{finding.exposure_vnd}} trên đơn {{order_ref}} dù "
            "thời điểm "
            "giao hàng thực tế không vượt quá mốc cam kết."
        ),
        explanation_en=(
            "The marketplace payout deducted a penalty of {{finding.exposure_vnd}} on order "
            "{{order_ref}} "
            "even though actual delivery met the promised deadline."
        ),
        summary_vi=(
            "Khiếu nại sàn hoàn lại khoản phạt giao trễ sai {{finding.exposure_vnd}} cho đơn "
            "{{order_ref}}."
        ),
        summary_en=(
            "Claim a refund of the wrongful late-delivery penalty of {{finding.exposure_vnd}} on "
            "order {{order_ref}}."
        ),
        draft_vi=(
            "Kính gửi sàn thương mại điện tử, đơn {{order_ref}} đã giao đúng hạn cam kết nhưng bị "
            "trừ phạt "
            "{{finding.exposure_vnd}}. Đề nghị kiểm tra mốc giao hàng và hoàn lại khoản phạt."
        ),
        draft_en=(
            "Dear marketplace, order {{order_ref}} was delivered on or before its promised "
            "deadline yet "
            "incurred a {{finding.exposure_vnd}} penalty. Please review timestamps and refund the "
            "deduction."
        ),
    ),
    "UNDETERMINED": _CauseTemplate(
        components=("INTERNAL_REVIEW",),
        recipient="INTERNAL",
        owner_team="merchant_finance",
        alternative_cause="NONE",
        explanation_vi=(
            "Chứng từ hiện có cho đơn {{order_ref}} chưa đủ để tự động kết luận nguyên nhân; cần "
            "nhân sự kiểm tra."
        ),
        explanation_en=(
            "Available records for order {{order_ref}} do not conclusively settle the cause; human "
            "review is required."
        ),
        summary_vi="Chuyển đơn {{order_ref}} sang nhân sự kiểm tra thủ công.",
        summary_en="Route order {{order_ref}} to a human reviewer.",
        draft_vi="Đề xuất kiểm tra thủ công toàn bộ chứng từ liên quan đến đơn {{order_ref}}.",
        draft_en="Proposed manual review of all supporting records for order {{order_ref}}.",
        needs_determination=True,
        determination_question_vi=(
            "Vui lòng xác nhận nguyên nhân và hướng xử lý cho đơn {{order_ref}}."
        ),
        determination_question_en=(
            "Please determine the cause and appropriate next step for order {{order_ref}}."
        ),
    ),
}


def _fill(template: str, order_id: str) -> str:
    return template.replace("{{order_ref}}", f"{{{{{order_id}}}}}")


def build_stand_in_registry(order_id: str, facts: StandInFacts) -> FactRegistry:
    """Build a minimal FactRegistry containing the order and every reference in StandInFacts."""
    reg = FactRegistry()
    reg.register_record(order_id, table="sales_orders")
    for ref in facts.references:
        if "." in ref:
            rec_id, field_name = ref.split(".", 1)
            reg.register_field(rec_id, field_name, value=ref, value_type="id")
        else:
            reg.register_record(ref)
    for key, val in facts.amounts.items():
        reg.register_field(f"calc.{order_id}", key, value=val, value_type="vnd")
    for key, dval in facts.dates.items():
        reg.register_field(f"calc.{order_id}", key, value=dval.isoformat(), value_type="date")
    return reg


def stand_in(
    scope: MerchantScope | MerchantId,
    order_id: OrderId | str,
    facts: StandInFacts,
) -> Investigation:
    """Produce a deterministic Investigation matching the agent output schema."""
    merchant_id = (
        str(scope.merchant.merchant_id) if isinstance(scope, MerchantScope) else str(scope)
    )
    oid = str(order_id)
    tpl = _TEMPLATES[facts.cause_code]
    registry = build_stand_in_registry(oid, facts)

    components = tpl.components
    recipient = facts.recipient_override or tpl.recipient
    owner_team = facts.owner_override or tpl.owner_team
    if facts.cause_code == "ORDER_MAPPING_ERROR" and facts.determination_recorded:
        components = ("LINK_CORRECTION", "BOOK_CORRECTION")

    # Ensure at least two resolvable evidence references on the supported hypothesis
    ev_refs: list[str] = [oid]
    for ref in facts.references:
        if ref not in ev_refs:
            ev_refs.append(ref)
    if len(ev_refs) < 2:
        fallback_ref = (
            "finding.recheck_date"
            if facts.cause_code in ("IN_TRANSIT", "NONE")
            else "finding.exposure_vnd"
        )
        ev_refs.append(fallback_ref)

    supported_hyp = Hypothesis(
        cause=facts.cause_code,
        status="SUPPORTED",
        statement=BilingualText(
            vi=_fill(tpl.explanation_vi, oid),
            en=_fill(tpl.explanation_en, oid),
        ),
        evidence_for=tuple(ev_refs),
        evidence_against=(),
    )
    rejected_hyp = Hypothesis(
        cause=tpl.alternative_cause,
        status="REJECTED",
        statement=BilingualText(
            vi=(
                f"Loại trừ giả thuyết thay thế cho đơn {{{{{oid}}}}} dựa trên đối chiếu chứng từ "
                "hiện có."
            ),
            en=(
                f"Alternative hypothesis for order {{{{{oid}}}}} is ruled out by the matched "
                "records."
            ),
        ),
        evidence_for=(),
        evidence_against=(ev_refs[0],),
    )

    determination = HumanDetermination(
        required=tpl.needs_determination and not facts.determination_recorded,
        question=(
            BilingualText(
                vi=_fill(tpl.determination_question_vi, oid),
                en=_fill(tpl.determination_question_en, oid),
            )
            if (
                tpl.needs_determination
                and not facts.determination_recorded
                and tpl.determination_question_vi is not None
                and tpl.determination_question_en is not None
            )
            else None
        ),
    )
    all_hyp_text = (
        BilingualText(
            vi=_fill(tpl.all_hypotheses_vi, oid),
            en=_fill(tpl.all_hypotheses_en, oid),
        )
        if tpl.all_hypotheses_vi is not None and tpl.all_hypotheses_en is not None
        else None
    )

    result = InvestigationResult(
        order_id=oid,
        primary_cause=facts.cause_code,
        additional_causes=(),
        confidence="LOW" if facts.cause_code == "UNDETERMINED" else "HIGH",
        hypotheses=(supported_hyp, rejected_hyp),
        conclusion_under_all_hypotheses=all_hyp_text,
        human_determination=determination,
        explanation=BilingualText(
            vi=_fill(tpl.explanation_vi, oid),
            en=_fill(tpl.explanation_en, oid),
        ),
        proposed_action=ProposedAction(
            components=components,
            recipient=recipient,
            owner_team=owner_team,
            plain_summary=BilingualText(
                vi=_fill(tpl.summary_vi, oid),
                en=_fill(tpl.summary_en, oid),
            ),
            draft=BilingualText(
                vi=_fill(tpl.draft_vi, oid),
                en=_fill(tpl.draft_en, oid),
            ),
        ),
    )

    return Investigation(
        order_id=oid,
        merchant_id=merchant_id,
        source=InvestigationSource.DETERMINISTIC,
        status=InvestigationStatus.COMPLETED,
        result=result,
        stop_reason="end_turn",
        registry=registry,
    )
