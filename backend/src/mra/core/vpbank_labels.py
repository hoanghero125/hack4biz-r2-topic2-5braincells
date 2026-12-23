"""The Vietnamese words for the product text of each VPBank term.

`vpbank_terms.csv` keeps the `applies_to` text in English; the web app shows it in the language
the reader chose. Each term's Vietnamese label sits here by term id, next to the English text it
renders, the same pairing as the names in `names.py`. The label is display text only: no fee,
figure or rule reads it, and the reference file's digest does not cover it.
"""

from collections.abc import Mapping

_VI: Mapping[str, str] = {
    "T01": "Thanh toán QR; VietQR Pay",
    "T02": "Thanh toán QR; VietQR Global",
    "T03": "Thanh toán QR bằng thẻ quốc tế; thẻ phát hành tại Việt Nam",
    "T04": "Thanh toán QR bằng thẻ quốc tế; thẻ phát hành ở nước ngoài",
    "T05": "Thẻ tại quầy; thẻ ghi nợ nội địa",
    "T06": "Thẻ tại quầy; thẻ thuộc tổ chức thẻ quốc tế phát hành tại Việt Nam",
    "T07": "Thẻ tại quầy; thẻ thuộc tổ chức thẻ quốc tế phát hành ở nước ngoài",
    "T08": "Thẻ tại quầy; thuê máy POS 3G",
    "T09": "Thẻ tại quầy; thuê máy SmartPOS",
    "T10": "Thẻ tại quầy; phí duy trì softPOS",
    "T11": "Thẻ trên website; thẻ ghi nợ nội địa",
    "T12": "Cổng thanh toán website; cổng nội địa",
    "T13": "Cổng thanh toán website; cổng nội địa",
    "T14": "Thẻ trên website; thẻ quốc tế phát hành tại Việt Nam",
    "T15": "Thẻ trên website; thẻ quốc tế phát hành ở nước ngoài",
    "T16": "Cổng thanh toán website; cổng quốc tế",
    "T17": "Cổng thanh toán website; cổng quốc tế, tính theo mỗi mã đơn vị chấp nhận thanh toán",
    "T18": "Mọi dịch vụ chấp nhận thanh toán",
    "T19": "Tệp hoặc dữ liệu đối soát gửi cho đơn vị chấp nhận thanh toán",
    "T20": "Mã QR cho từng đơn, có mã tham chiếu đơn hàng trả về trong sao kê hoặc tệp",
}


def product_label_vi(term_id: str) -> str | None:
    """The Vietnamese product text of a term; none for a term id this table does not know."""
    return _VI.get(term_id)
