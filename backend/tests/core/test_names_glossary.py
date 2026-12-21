"""The Vietnamese AI texts are shown in accounting words: an English trade word becomes the word the
product uses, the phrase around it still reads, and a `{{reference}}` is never touched."""

import pytest

from mra.core.names import accounting_words


@pytest.mark.parametrize(
    ("stored", "shown"),
    [
        # the six words of the glossary
        ("Đơn chưa có payout nào.", "Đơn chưa có đợt chi trả nào."),
        ("Settlement chỉ có tiền bán.", "Kỳ quyết toán chỉ có tiền bán."),
        ("nhưng khoản net chưa về", "nhưng khoản thực nhận chưa về"),
        ("và tiền net {{BNK-1.amount_vnd}} đã về", "và tiền thực nhận {{BNK-1.amount_vnd}} đã về"),
        ("nên merchant đang giữ thừa", "nên doanh nghiệp đang giữ thừa"),
        ("Sổ và OMS vẫn ghi", "Sổ và hệ thống bán hàng vẫn ghi"),
        ("hồ sơ không ghi nhận hold nào", "hồ sơ không ghi nhận lệnh tạm giữ nào"),
        # the noun before the word is not said twice
        ("đợt payout này", "đợt chi trả này"),
        ("kỳ settlement {{STL-1.settlement_id}}", "kỳ quyết toán {{STL-1.settlement_id}}"),
        ("qua ngày payout dự kiến", "qua ngày chi trả dự kiến"),
        ("theo dòng payout", "theo dòng chi trả"),
        ("theo dòng settlement để đóng", "theo dòng quyết toán để đóng"),
        ("Tiền payout quá hạn", "Tiền chi trả quá hạn"),
        ("lý do hold nào", "lý do tạm giữ nào"),
        # `net` with no noun before it
        ("thành công, net theo hợp đồng là", "thành công, số thực nhận theo hợp đồng là"),
        ("đúng bằng net", "đúng bằng số thực nhận"),
        (
            "thừa {{finding.exposure_vnd}} net cần hoàn",
            "thừa {{finding.exposure_vnd}} thực nhận cần hoàn",
        ),
        # the other trade words found in the stored texts
        ("phần phí ship khách đã trả", "phần phí vận chuyển khách đã trả"),
        ("đối chiếu log POS với cổng", "đối chiếu nhật ký POS với cổng"),
        ("tiền về bank", "tiền về ngân hàng"),
        ("thuộc rail nội địa", "thuộc tuyến thanh toán nội địa"),
        ("thanh toán escrow {{PAY-1.payment_id}}", "thanh toán ký quỹ {{PAY-1.payment_id}}"),
        ("qua GrabFood escrow.", "qua ký quỹ GrabFood."),
        (
            "và sổ đã ghi bank {{receivable.O.bank_booked_vnd}}",
            "và sổ đã ghi tiền về ngân hàng {{receivable.O.bank_booked_vnd}}",
        ),
        ("khoản khấu trừ withholding theo", "khoản khấu trừ theo"),
        ("đảo doanh thu và VAT", "đảo doanh thu và thuế GTGT"),
        ("số tiền net phải nhận", "số tiền phải nhận"),
        # a sentence starts with a capital
        ("OMS ghi đã thu. Payout trễ.", "Hệ thống bán hàng ghi đã thu. Đợt chi trả trễ."),
    ],
)
def test_a_trade_word_is_shown_as_the_accounting_word(stored: str, shown: str) -> None:
    assert accounting_words(stored) == shown


@pytest.mark.parametrize(
    "text",
    [
        "{{payout.net}} và {{ORD-1.oms_paid_amount_vnd}}",
        "{{comparisons.ORD-1.withholding_on_payout_vnd}}",
        "Internet, ownership, netting, holder",
        "Hãng J&T Express chưa nộp tiền thu hộ",
    ],
)
def test_a_reference_and_part_of_a_word_are_left_as_they_are(text: str) -> None:
    assert accounting_words(text) == text
