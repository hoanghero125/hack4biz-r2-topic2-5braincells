"""The fixed phrases of the channel recommendation and the integer formatters they use
(architecture 7.1, reasons).

A reason is a head sentence plus the clauses whose conditions hold, each a phrase below with its
placeholders filled from figures of the candidate or the sheet. No phrase carries free text from
the data package: only codes (channel, provider, rule) and amounts. Amounts are formatted from
integers, never from a float.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from mra.core.measures import half_days_text
from mra.core.names import display_name


@dataclass(frozen=True, slots=True)
class Text:
    vi: str
    en: str


Lang = str  # "en" or "vi"


def _grouped(n: int, separator: str) -> str:
    digits = str(abs(n))
    head = len(digits) % 3 or 3
    parts = [digits[:head]] + [digits[i : i + 3] for i in range(head, len(digits), 3)]
    return ("-" if n < 0 else "") + separator.join(parts)


def vnd_text(n: int, lang: Lang) -> str:
    """Whole VND as the web app prints it in both languages: `1.723.585 ₫`."""
    return f"{_grouped(n, '.')} ₫"


def bps_text(n: int, lang: Lang) -> str:
    """Basis points as a percentage with two decimals: 88 is `0.88%` or `0,88%`; a negative
    number is the text of its magnitude with a minus sign in front."""
    if n < 0:
        return "-" + bps_text(-n, lang)
    point = "," if lang == "vi" else "."
    return f"{n // 100}{point}{n % 100:02d}%"


def days_text(half_days: int, lang: Lang) -> str:
    """Twice a median, as the measures write it ("1.5"); Vietnamese uses a decimal comma."""
    text = half_days_text(half_days)
    return text.replace(".", ",") if lang == "vi" else text


def direction_text(
    change: int,
    lang: Lang,
    words: tuple[str, str] = ("higher", "lower"),
    zero: str = "unchanged",
) -> str:
    """A signed difference (alternative minus current) by its direction, in English the first of
    `words` when it is positive and the second when it is negative, or `zero` when there is no
    change. The amount is the magnitude."""
    if change == 0:
        return "không đổi" if lang == "vi" else zero
    if lang == "vi":
        return f"{'cao' if change > 0 else 'thấp'} hơn {vnd_text(abs(change), lang)}"
    return f"{vnd_text(abs(change), lang)} {words[0] if change > 0 else words[1]}"


PHRASES: Mapping[str, Text] = {
    "NOT_ENOUGH_DATA_LOW_VOLUME": Text(
        vi="Chưa đủ dữ liệu cho kênh {channel}: mới có {settled} đơn đã quyết toán, dưới mức "
        "tối thiểu {min} đơn để kết luận. "
        "Số liệu vẫn được hiển thị; không đưa ra kết luận.",
        en="Not enough data on {channel}: only {settled} settled order{settled_s}, below the "
        "minimum of {min} needed for a verdict. "
        "The figures are shown; no verdict is given.",
    ),
    "NOT_ENOUGH_DATA_NO_ORDERS": Text(
        vi="Chưa đủ dữ liệu cho kênh {channel}: chưa có đơn nào đã quyết toán, dưới mức tối "
        "thiểu {min} đơn để kết luận. Số liệu vẫn được hiển thị; không đưa ra kết luận.",
        en="Not enough data on {channel}: no settled orders yet, below the minimum of {min} "
        "needed for a verdict. The figures are shown; no verdict is given.",
    ),
    "DROP_SMALL_AND_COSTLY": Text(
        vi="Cân nhắc dừng kênh {channel}. Kênh chỉ chiếm {share} doanh thu gộp của doanh nghiệp; "
        "{tdr} doanh thu gộp của kênh bị khấu trừ và {nr_num} trên {nr_den} đơn đến hạn có "
        "tiền chưa đúng.",
        en="Consider dropping {channel}. It brings {share} of the business's gross sales; {tdr} of "
        "its "
        "gross is deducted and {nr_num} of its {nr_den} due orders have money that is not right.",
    ),
    "CHANGE_PROVIDER_COD_TO_PREPAID": Text(
        vi="Trên kênh {channel}, mời khách đang trả tiền khi nhận hàng chuyển sang "
        "{alternative}, phương thức kênh đã dùng. Thu hộ COD chiếm {cod_share} doanh thu gộp "
        "của kênh. Đơn vị vận chuyển giữ tiền COD không phải tổ chức trung gian thanh toán "
        "được cấp phép, nên khoản tiền này chỉ được bảo vệ bằng hợp đồng. Việc khách chấp "
        "nhận trả trước là giả định.",
        en="On {channel}, offer cash-on-delivery buyers {alternative}, which this channel "
        "already takes. Cash on delivery is {cod_share} of the channel's gross sales. A "
        "carrier holding COD money is not a licensed payment intermediary, so that money is "
        "protected only by its contract. That buyers will pay before delivery is an "
        "assumption.",
    ),
    "COD_LATE": Text(
        vi="{n} khoản COD về sau ngày hợp đồng quy định.",
        en="{n} COD remittance{n_s} arrived after the contract date.",
    ),
    "COD_UNREMITTED": Text(
        vi="{n} đơn COD đã quá hạn mà chưa được chuyển tiền (thiếu hụt {owed}).",
        en="{n} COD order{n_s} {n_are} past due and not remitted ({owed} owed).",
    ),
    "COD_FEES": Text(
        vi="Theo hợp đồng của doanh nghiệp, {n} đơn COD được tính phí trong kỳ sẽ có phí "
        "{fee_change} "
        "nếu trả qua {alternative}: không còn phí thu hộ của đơn vị vận chuyển, chi phí giao "
        "hàng không đổi.",
        en="Under the business's contracts, this period's {n} priced COD order{n_s} would have "
        "cost "
        "{fee_change} on {alternative}: the carrier's COD fee is avoided and delivery cost is "
        "unchanged.",
    ),
    "COD_FEES_ASSUMED_RAIL": Text(
        vi="Phí {alternative} được tính theo mức thẻ nội địa; việc thẻ của khách là thẻ nội "
        "địa là giả định.",
        en="{alternative} is priced at its domestic card rate; whether buyers' cards are "
        "domestic is assumed.",
    ),
    "COD_NOT_PRICED": Text(
        vi="{n} đơn COD không tính được phí vì hợp đồng đang hiệu lực của đơn vị vận chuyển "
        "bị thiếu hoặc không rõ; các đơn này không được đưa vào so sánh.",
        en="{n} COD orders could not be priced because their carrier's contract in force is "
        "missing or ambiguous; they are left out of this comparison.",
    ),
    "ADD_PREPAID_NONE": Text(
        vi="Trên kênh {channel}, thêm thanh toán khi đặt hàng. Thu hộ COD chiếm {cod_share} "
        "doanh thu gộp của kênh. Đơn vị vận chuyển giữ tiền COD không phải tổ chức trung gian "
        "thanh toán được cấp phép. Việc khách chấp nhận trả trước là giả định.",
        en="On {channel}, add payment at checkout. Cash on delivery is {cod_share} of the "
        "channel's gross sales. A carrier holding COD money is not a licensed payment "
        "intermediary. That buyers will pay before delivery is an assumption.",
    ),
    "ADD_PREPAID_TOO_FEW": Text(
        vi="Trên kênh {channel}, đặt thanh toán khi đặt hàng làm cách mặc định cho khách đang "
        "trả tiền khi nhận hàng. Thu hộ COD chiếm {cod_share} doanh thu gộp của kênh. Đơn vị "
        "vận chuyển giữ tiền COD không phải tổ chức trung gian thanh toán được cấp phép. Các "
        "phương thức trả trước kênh đang nhận có quá ít đơn đã quyết toán để so sánh (mỗi "
        "phương thức dưới mức tối thiểu {min} đơn, tính trên tất cả các kênh của doanh nghiệp). "
        "Việc "
        "khách chấp nhận trả "
        "trước là giả định.",
        en="On {channel}, make paying at checkout the default for buyers who now pay cash on "
        "delivery. Cash on delivery is {cod_share} of the channel's gross sales. A carrier "
        "holding COD money is not a licensed payment intermediary. The prepaid methods this "
        "channel already takes have too few settled orders to compare (each below the minimum "
        "of {min}, across all the business's channels). That buyers will pay before delivery is an "
        "assumption.",
    ),
    "ADD_PREPAID_NEUTRAL": Text(
        vi="Trên kênh {channel}, đặt thanh toán khi đặt hàng làm cách mặc định cho khách đang "
        "trả tiền khi nhận hàng. Thu hộ COD chiếm {cod_share} doanh thu gộp của kênh. Đơn vị "
        "vận chuyển giữ tiền COD không phải tổ chức trung gian thanh toán được cấp phép. Chưa "
        "so sánh được phương thức trả trước nào kênh đang nhận dựa trên hợp đồng và đơn hàng "
        "của doanh nghiệp. Việc khách chấp nhận trả trước là giả định.",
        en="On {channel}, make paying at checkout the default for buyers who now pay cash on "
        "delivery. Cash on delivery is {cod_share} of the channel's gross sales. A carrier "
        "holding COD money is not a licensed payment intermediary. None of the prepaid "
        "methods this channel already takes can be compared on the contracts and orders of the "
        "business. "
        "That buyers will pay before delivery is an assumption.",
    ),
    "CHANGE_PROVIDER_FEWER_EXCEPTIONS": Text(
        vi="Trên kênh {channel}, chuyển thanh toán {provider} sang {alternative}. {provider} "
        "có {exceptions} sai lệch tiền do nhà cung cấp trên kênh này; {alternative} không có "
        "sai lệch nào trên {alt_settled} đơn đã quyết toán. Theo hợp đồng của doanh nghiệp, phí "
        "trên "
        "các đơn này sẽ {fee_change}. Việc khách chấp nhận trả bằng {alternative} là giả định.",
        en="On {channel}, move {provider} payments to {alternative}. {provider} has "
        "{exceptions} provider-caused money exception{exceptions_s} on this channel; "
        "{alternative} has none over {alt_settled} settled order{alt_settled_s}. Under the "
        "business's "
        "contracts the fees on these orders would be {fee_change}. That buyers will pay with "
        "{alternative} is an assumption.",
    ),
    "OWED": Text(
        vi="Trong đó {owed} vẫn chưa được trả.",
        en="{owed} of it is still owed.",
    ),
    "ADD_ORDER_REFERENCE_QR": Text(
        vi="Trên kênh {channel}, thêm mã QR riêng cho từng đơn, cố định số tiền và mã đơn. "
        "Việc khách dùng mã QR này là giả định.",
        en="On {channel}, add a QR code per order that fixes the amount and the order "
        "reference. That buyers will use it is an assumption.",
    ),
    "UNAPPLIED": Text(
        vi="Trong kỳ có {n} khoản chuyển khoản không ghi mã đơn.",
        en="This period {n} transfer{n_s} came without an order code.",
    ),
    "SHORT": Text(
        vi="Trong kỳ có {n} đơn được trả thiếu.",
        en="This period {n} order{n_s} {n_was} paid in part.",
    ),
    "CHANGE_PROVIDER_CHEAPER_RAIL": Text(
        vi="Trên kênh {channel}, chuyển thanh toán {provider} sang {alternative}. Theo hợp "
        "đồng của doanh nghiệp có hiệu lực ngày {cutoff}, {orders} đơn {provider} đã quyết toán "
        "trong "
        "kỳ sẽ tốn ít hơn {saving} ({saving_pct} số tiền khách trả). Việc khách chấp nhận trả "
        "bằng {alternative} là giả định.",
        en="On {channel}, move {provider} payments to {alternative}. Under the business's "
        "contracts in "
        "force on {cutoff}, this period's {orders} settled {provider} order{orders_s} would "
        "have cost {saving} less ({saving_pct} of the amount paid). That buyers will pay with "
        "{alternative} is an assumption.",
    ),
    "SLA_CHANGES": Text(
        vi="Thời hạn trả tiền đổi từ {sla_current} sang {sla_alternative} ngày làm việc.",
        en="The payout term goes from {sla_current} to {sla_alternative} business "
        "day{sla_alternative_s}.",
    ),
    "KEEP_SOUND": Text(
        vi="Giữ kênh {channel}. Trên {settled} đơn đã quyết toán, không có sai lệch tiền do "
        "nhà cung cấp, {ot_num} trên {ot_den} đơn đến hạn chi trả được trả đúng hạn, và không "
        "có kênh thanh toán cùng loại đã ký hợp đồng nào rẻ hơn quá {threshold}.",
        en="Keep {channel}. Over {settled} settled order{settled_s} there is no provider-caused "
        "money exception, {ot_num} of the {ot_den} orders due for payout were paid on time, and no "
        "contracted rail of the same kind would have cost more than {threshold} less.",
    ),
    "KEEP_NO_SUPPORTED_ALTERNATIVE": Text(
        vi="Tạm giữ kênh {channel}; dữ liệu chưa đủ cơ sở cho một thay đổi.",
        en="Keep {channel} for now; the data supports no move.",
    ),
    "EXCEPTIONS": Text(
        vi="Kênh có {n} sai lệch tiền do nhà cung cấp (thiếu hụt {owed}).",
        en="It has {n} provider-caused money exception{n_s} ({owed} owed).",
    ),
    "LATE": Text(
        vi="{ot_num} trên {ot_den} đơn đến hạn chi trả được trả đúng hạn, dưới mức tối thiểu "
        "{min_pct}.",
        en="{ot_num} of the {ot_den} orders due for payout were paid on time, below the minimum "
        "of {min_pct}.",
    ),
    "CHEAPER_CURRENT_FEW": Text(
        vi="Có kênh thanh toán đã ký hợp đồng rẻ hơn {saving_pct} cho các khoản {provider}, "
        "nhưng {provider} mới có {n} đơn đã quyết toán, dưới mức tối thiểu {min} đơn để so "
        "sánh.",
        en="A contracted rail would cost {saving_pct} less on {provider} payments, but "
        "{provider} has only {n} settled order{n_s}, below the minimum of {min} needed to "
        "compare.",
    ),
    "CHEAPER_ALTERNATIVE_FEW": Text(
        vi="Có kênh thanh toán đã ký hợp đồng rẻ hơn {saving_pct} cho các khoản {provider}, "
        "nhưng không nhà cung cấp rẻ hơn nào đạt mức tối thiểu {min} đơn đã quyết toán để so "
        "sánh.",
        en="A contracted rail would cost {saving_pct} less on {provider} payments, but no "
        "cheaper provider reaches the minimum of {min} settled orders needed to compare.",
    ),
    "ADD_SEPARATE_BUSINESS_ACCOUNT": Text(
        vi="Mở tài khoản riêng cho hoạt động kinh doanh. Trong kỳ, tài khoản nhận tiền bán "
        "hàng có {topups} tiền chủ nạp vào và {other} khoản ghi có khác chưa rõ nguồn; tách "
        "riêng giúp đối soát và xác minh doanh thu dễ hơn.",
        en="Open a separate account for the business. This period the sales account received "
        "{topups} in owner top-ups and {other} in other credits of unclear origin; keeping "
        "them apart makes sales easier to reconcile and to verify.",
    ),
    # The same advice when one of the two amounts is zero: a clause about nothing is left out.
    "ADD_SEPARATE_BUSINESS_ACCOUNT_TOPUPS": Text(
        vi="Mở tài khoản riêng cho hoạt động kinh doanh. Trong kỳ, tài khoản nhận tiền bán "
        "hàng có {topups} tiền chủ nạp vào; tách riêng giúp đối soát và xác minh doanh thu dễ "
        "hơn.",
        en="Open a separate account for the business. This period the sales account received "
        "{topups} in owner top-ups; keeping them apart makes sales easier to reconcile and to "
        "verify.",
    ),
    "ADD_SEPARATE_BUSINESS_ACCOUNT_OTHER": Text(
        vi="Mở tài khoản riêng cho hoạt động kinh doanh. Trong kỳ, tài khoản nhận tiền bán "
        "hàng có {other} khoản ghi có khác chưa rõ nguồn; tách riêng giúp đối soát và xác "
        "minh doanh thu dễ hơn.",
        en="Open a separate account for the business. This period the sales account received "
        "{other} in credits of unclear origin; keeping them apart makes sales easier to "
        "reconcile and to verify.",
    ),
    "ADD_PER_ORDER_QR_FOR_UNTIED_CREDITS": Text(
        vi="Thêm mã QR hoặc tài khoản định danh riêng cho từng đơn, cố định số tiền và mã đơn. "
        "Trong kỳ có {n} khoản ghi có từ khách, tổng {amount}, không gắn được vào đơn nào theo "
        "số tiền và ngày. Khi mỗi đơn có mã hoặc tài khoản riêng, khoản ghi có mang tham chiếu "
        "của đơn và kế toán không phải dò sao kê. Đổi lại, khách phải quét mã hoặc chuyển đúng "
        "vào tài khoản của từng đơn thay vì chuyển vào tài khoản chung; mã QR của VPBank có phí "
        "công bố (xem so sánh bên dưới), còn phí tài khoản định danh chưa có trong biểu phí "
        "tham chiếu. Việc tham chiếu của đơn có quay lại trong sao kê và việc khách chấp nhận "
        "cách trả này là giả định.",
        en="Add a QR code or a dedicated account per order, fixing the amount and the order "
        "reference. This period {n} transfer{n_s} from customers, {amount} in all, could not be "
        "applied to any order by amount and date. With a code or an account for each order, the "
        "credit carries the order's reference and the accountant does not search the statement. "
        "The trade-off is that buyers must scan the code or pay into that order's own account "
        "instead of the shared one; VPBank's QR carries a published fee (see the comparison "
        "below), while a dedicated account's fee is not in the reference schedule. That the "
        "order reference returns in the statement and that buyers will pay this way are "
        "assumptions.",
    ),
    "SUFFIX": Text(
        vi="Các quy tắc cũng ủng hộ: {rules}.",
        en="The rules also support: {rules}.",
    ),
    "SETTLES_PLAIN": Text(
        vi="Chỉ tốt hơn cho các đơn này nếu tiền về trong {T} ngày làm việc như hợp đồng hiện "
        "tại{saves}; VPBank không công bố thời gian quyết toán.",
        en="Better for these orders only if it pays out within {T} business day{T_s}, as the "
        "current "
        "contract does{saves}; VPBank does not publish a settlement time.",
    ),
    "SETTLES_OPTION": Text(
        vi="Chỉ tốt hơn cho các đơn này nếu tiền về trong {T} ngày làm việc như phương án rẻ "
        "nhất đã ký hợp đồng được dữ liệu ủng hộ ({option}){saves}; VPBank không công bố thời "
        "gian quyết toán.",
        en="Better for these orders only if it pays out within {T} business day{T_s}, as the "
        "cheapest supported contracted option ({option}) does{saves}; VPBank does not publish a "
        "settlement time.",
    ),
    "SETTLES_SAME_DAY_PLAIN": Text(
        vi="Chỉ tốt hơn cho các đơn này nếu tiền về ngay trong ngày làm việc như hợp đồng hiện "
        "tại{saves}; VPBank không công bố thời gian quyết toán.",
        en="Better for these orders only if it pays out the same business day, as the current "
        "contract "
        "does{saves}; VPBank does not publish a settlement time.",
    ),
    "SETTLES_SAME_DAY_OPTION": Text(
        vi="Chỉ tốt hơn cho các đơn này nếu tiền về ngay trong ngày làm việc như phương án rẻ "
        "nhất đã ký hợp đồng được dữ liệu ủng hộ ({option}){saves}; VPBank không công bố thời "
        "gian quyết toán.",
        en="Better for these orders only if it pays out the same business day, as the cheapest "
        "supported contracted option ({option}) does{saves}; VPBank does not publish a "
        "settlement time.",
    ),
    # Fills `{saves}` above where the orders cost nothing today: a paid service then has to earn
    # its fee in tracing work besides paying out as fast.
    "SAVES_TRACING": Text(
        vi=", và tiết kiệm công truy vết lớn hơn phần phí phải trả",
        en=", and saves more tracing work than its fee costs",
    ),
    "CANNOT_BE_CHEAPER_PLAIN": Text(
        vi="Không thể rẻ hơn cho các đơn này: hiện tại các đơn này không tốn phí (phí chưa gồm "
        "VAT).",
        en="It cannot be cheaper for these orders: they cost nothing today (fees exclude VAT).",
    ),
    "CANNOT_BE_CHEAPER_OPTION": Text(
        vi="Không thể rẻ hơn cho các đơn này: phương án rẻ nhất đã ký hợp đồng được dữ liệu ủng "
        "hộ ({option}) không tốn phí cho các đơn này; theo hợp đồng hiện tại, các đơn này tốn "
        "{C} (phí chưa gồm VAT).",
        en="It cannot be cheaper for these orders: the cheapest supported contracted option "
        "({option}) costs nothing on them; at today's contract rates these orders cost {C} "
        "(fees exclude VAT).",
    ),
    "CHEAPER_IF_PLAIN": Text(
        vi="Chỉ rẻ hơn nếu tổng phí thấp hơn {B} giá trị các đơn này, mức chi phí hiện tại của "
        "doanh nghiệp (phí chưa gồm VAT).",
        en="Cheaper only if the total it charges stays below {B} of these orders, today's "
        "cost (fees exclude VAT).",
    ),
    "CHEAPER_IF_OPTION": Text(
        vi="Chỉ rẻ hơn nếu tổng phí thấp hơn {B} giá trị các đơn này, là chi phí của phương án "
        "rẻ nhất đã ký hợp đồng được dữ liệu ủng hộ ({option}) cho các đơn này; theo hợp đồng "
        "hiện tại, các đơn này tốn {C} (phí chưa gồm VAT).",
        en="Cheaper only if the total it charges stays below {B} of these orders, the cost of "
        "the cheapest supported contracted option ({option}) on these orders; at today's "
        "contract rates these orders cost {C} (fees exclude VAT).",
    ),
    "ADJACENT": Text(
        vi="VPBank không có dịch vụ thay thế sàn; EcomPay phục vụ khách mà doanh nghiệp chuyển về "
        "website "
        "riêng.",
        en="Nothing at VPBank replaces a marketplace; EcomPay serves buyers the business moves to "
        "its "
        "own website.",
    ),
    "NOT_OFFER": Text(
        vi="Số liệu chỉ để so sánh, không phải đề nghị cung cấp dịch vụ.",
        en="Figures for comparison only; this is not an offer.",
    ),
}

RULE_SHORT_NAMES: Mapping[str, Text] = {
    "CHANGE_PROVIDER_COD_TO_PREPAID": Text(
        vi="chuyển khách COD sang phương thức trả trước",
        en="move COD buyers to a prepaid method",
    ),
    "ADD_PREPAID_AT_CHECKOUT": Text(
        vi="thêm thanh toán khi đặt hàng", en="add payment at checkout"
    ),
    "CHANGE_PROVIDER_FEWER_EXCEPTIONS": Text(
        vi="chuyển sang nhà cung cấp ít sai lệch hơn",
        en="move to a provider with fewer exceptions",
    ),
    "ADD_ORDER_REFERENCE_QR": Text(vi="thêm mã QR cho từng đơn", en="add a QR per order"),
    "CHANGE_PROVIDER_CHEAPER_RAIL": Text(
        vi="chuyển sang kênh thanh toán rẻ hơn", en="move to a cheaper rail"
    ),
    "DROP_SMALL_AND_COSTLY": Text(vi="dừng kênh", en="drop the channel"),
}


# The placeholders that hold channel or provider codes; a sentence shows their names instead.
_NAMED = ("channel", "provider", "alternative", "option")


def render(key: str, values: Callable[[Lang], Mapping[str, str]]) -> Text:
    """The phrase `key` in both languages; `values(lang)` gives the placeholders of one language
    (an amount is formatted per language; a channel or provider code is written by its name)."""
    phrase = PHRASES[key]
    return Text(
        vi=phrase.vi.format(**_named(values("vi"), "vi")),
        en=phrase.en.format(**_english(_named(values("en"), "en"))),
    )


def _named(values: Mapping[str, str], lang: Lang) -> dict[str, str]:
    """The placeholders with each code of a `_NAMED` one (a list is joined by ", ") replaced by
    its name in `lang`."""
    out = dict(values)
    for name in _NAMED:
        if out.get(name):
            out[name] = ", ".join(display_name(code, lang) for code in out[name].split(", "))
    return out


def _english(values: Mapping[str, str]) -> dict[str, str]:
    """The placeholders plus, for each count, the endings that agree with it in English: `{n_s}`
    is "" for one and "s" otherwise, `{n_are}` is "is" or "are", `{n_has}` is "has" or "have"."""
    out = dict(values)
    for name, value in values.items():
        if value.isdigit():
            one = value == "1"
            out[f"{name}_s"] = "" if one else "s"
            out[f"{name}_are"] = "is" if one else "are"
            out[f"{name}_has"] = "has" if one else "have"
            out[f"{name}_was"] = "was" if one else "were"
    return out


def join(parts: list[Text]) -> Text:
    """Sentences of a reason, one after the other."""
    return Text(vi=" ".join(p.vi for p in parts), en=" ".join(p.en for p in parts))
