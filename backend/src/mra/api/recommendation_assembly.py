"""The channel recommendation of the rules as API content."""

from collections.abc import Mapping, Sequence
from types import MappingProxyType

from mra.api.measures_assembly import row_of
from mra.api.schemas import (
    AddMethod,
    BilingualText,
    ChannelVerdict,
    CoveredType,
    Figure,
    FigureCode,
    FigureStatus,
    LabelCode,
    NotRankedReason,
    ProviderFacts,
    Ratio,
    Recommendation,
    RecommendationSource,
    Verdict,
    VpbankBlock,
    VpbankFit,
    VpbankRanking,
)
from mra.core import recommend as core
from mra.core.measures import group_measures, half_days_text
from mra.core.params import RuleParams
from mra.core.recommend_text import Text
from mra.core.vpbank_labels import product_label_vi

CONTRACT_SOURCE = "Merchant contract"  # the source of a term the contract states
DATA_SOURCE = "Merchant data"  # the source of a figure computed from the orders and the statement
_CONTRACT_TERMS = frozenset({"SLA_CURRENT", "SLA_ALTERNATIVE", "CONTRACT_SETTLEMENT_DAYS"})


def _names(pairs: Mapping[str, tuple[str, str]]) -> Mapping[str, BilingualText]:
    return MappingProxyType({k: BilingualText(en=en, vi=vi) for k, (en, vi) in pairs.items()})


# The fixed name of each figure code, in both languages; the figure's label is the English one.
NAMES = _names(
    {
        "SETTLED_ORDERS": ("Settled orders", "Đơn đã quyết toán"),
        "SHARE_OF_GROSS_SALES": ("Share of gross sales", "Tỷ trọng doanh thu gộp"),
        "TOTAL_DEDUCTION_RATE": ("Total deduction rate", "Tỷ lệ khấu trừ tổng"),
        "CONTRACT_FEE_RATE": ("Contract fee rate", "Tỷ lệ phí theo hợp đồng"),
        "ON_TIME_RATE": ("Paid on time", "Tỷ lệ trả đúng hạn"),
        "MEDIAN_DAYS_TO_CASH": ("Median days to cash", "Số ngày trung vị để nhận tiền"),
        "MONEY_NOT_RIGHT_RATE": ("Orders where the money is not right", "Đơn có tiền chưa đúng"),
        "ATTRIBUTABLE_EXCEPTIONS": (
            "Exceptions the provider is responsible for",
            "Ngoại lệ thuộc trách nhiệm của nhà cung cấp",
        ),
        "OPEN_OWED": ("Open shortfall", "Thiếu hụt chưa xử lý"),
        "OPEN_HELD": ("Open overpayment", "Thu thừa chưa xử lý"),
        "COD_SHARE": ("Cash on delivery share of gross sales", "Tỷ trọng COD trong doanh thu gộp"),
        "COD_SAMPLE": ("COD orders in the on-time sample", "Đơn COD trong mẫu đúng hạn"),
        "COD_PAID_LATE": ("COD orders paid late", "Đơn COD trả muộn"),
        "COD_UNREMITTED": ("COD orders not remitted", "Đơn COD chưa được chuyển tiền"),
        "COD_OWED": ("COD shortfall", "Thiếu hụt tiền COD"),
        "COD_PRICED": ("COD orders priced", "Đơn COD đã tính phí"),
        "COD_NOT_PRICED": ("COD orders not priced", "Đơn COD chưa tính phí"),
        "CURRENT_CONTRACT_COST": (
            "Cost under the current contract",
            "Chi phí theo hợp đồng hiện tại",
        ),
        "ALTERNATIVE_CONTRACT_COST": (
            "Cost under the alternative's contract",
            "Chi phí theo hợp đồng của phương án thay thế",
        ),
        "FEE_CHANGE": ("Change in fees", "Thay đổi phí"),
        "ALTERNATIVE_SETTLED_ORDERS": (
            "Settled orders of the alternative",
            "Đơn đã quyết toán của phương án thay thế",
        ),
        "SLA_CURRENT": ("Payout term today", "Thời hạn chi trả hiện tại"),
        "SLA_ALTERNATIVE": ("Payout term of the alternative", "Thời hạn chi trả của phương án"),
        "ALTERNATIVE_EXCEPTIONS": (
            "Exceptions of the alternative",
            "Ngoại lệ của phương án thay thế",
        ),
        "UNAPPLIED_ORDERS": (
            "Transfers without an order code",
            "Chuyển khoản không ghi mã đơn",
        ),
        "SHORT_ORDERS": ("Orders paid in part", "Đơn thanh toán thiếu"),
        "REFERENCE_AMOUNT": (
            "Still owed on orders paid in part",
            "Số tiền còn thiếu của các đơn trả thiếu",
        ),
        "BUYER_ACCEPTANCE": ("Buyer acceptance", "Người mua có chấp nhận"),
        "OWNER_TOPUPS": ("Owner top-ups", "Chủ doanh nghiệp nạp tiền"),
        "OTHER_UNEXPLAINED_CREDITS": (
            "Other unexplained credits",
            "Khoản ghi có khác chưa giải thích",
        ),
        "UNTIED_CREDITS": (
            "Customer credits tied to no order",
            "Khoản ghi có từ khách chưa gắn được đơn",
        ),
        "UNTIED_CREDITS_AMOUNT": (
            "Amount of credits tied to no order",
            "Số tiền ghi có chưa gắn được đơn",
        ),
        "TOP_CHOICE_COST": (
            "Cost of the cheapest supported contracted option",
            "Chi phí của phương án rẻ nhất đã ký hợp đồng",
        ),
        "VPBANK_RATE": ("VPBank rate", "Mức phí VPBank"),
        "VPBANK_PER_TRANSACTION_FEE": ("VPBank fee per transaction", "Phí VPBank mỗi giao dịch"),
        "VPBANK_MONTHLY_FEE_TERM": ("VPBank monthly fee", "Phí tháng VPBank"),
        "VPBANK_FEES": ("VPBank fees on these orders", "Phí VPBank cho các đơn này"),
        "VPBANK_MONTHLY_FEES": ("VPBank monthly fees", "Phí tháng VPBank"),
        "VPBANK_DIFFERENCE": (
            "VPBank cost compared with the cheapest option (negative: VPBank is cheaper)",
            "Chi phí VPBank so với phương án rẻ nhất (số âm: VPBank rẻ hơn)",
        ),
        "VPBANK_NOT_PRICED": ("Orders VPBank cannot price", "Đơn VPBank chưa thể tính phí"),
        "CONTRACT_SETTLEMENT_DAYS": (
            "Contract settlement term",
            "Thời hạn quyết toán theo hợp đồng",
        ),
        "VPBANK_SETTLEMENT_TIME": ("VPBank settlement time", "Thời gian quyết toán của VPBank"),
        "VPBANK_RECONCILIATION_DATA": (
            "VPBank reconciliation data",
            "Dữ liệu đối soát của VPBank",
        ),
        "VPBANK_ELIGIBILITY": ("VPBank eligibility", "Điều kiện tham gia VPBank"),
    }
)


def _text(text: Text) -> BilingualText:
    return BilingualText(vi=text.vi, en=text.en)


def _ratio(pair: tuple[int, int] | None) -> Ratio | None:
    return None if pair is None else Ratio(numerator=pair[0], denominator=pair[1])


def _product_label(fig: core.Fig) -> BilingualText | None:
    if fig.product_text is None or fig.term_id is None:
        return None
    vi = product_label_vi(fig.term_id)
    return None if vi is None else BilingualText(vi=vi, en=fig.product_text)


def figure_of(fig: core.Fig) -> Figure:
    code = FigureCode(str(fig.code))
    name = NAMES[code.value]
    source = fig.source
    contract = str(fig.status) == "CONTRACT"
    return Figure(
        label=name.en,
        value_vnd=fig.vnd,
        value_bps=fig.bps,
        status=FigureStatus(str(fig.status)),
        source=(CONTRACT_SOURCE if code.value in _CONTRACT_TERMS else DATA_SOURCE)
        if contract
        else (None if source is None else source.title),
        code=code,
        caption=name,
        value_vnd_high=fig.vnd_high,
        value_bps_high=fig.bps_high,
        value_count=fig.count,
        value_business_days=fig.business_days,
        value_days=None if fig.half_days is None else half_days_text(fig.half_days),
        ratio=_ratio(fig.ratio),
        labels=[LabelCode(str(label)) for label in fig.labels],
        excludes_vat=fig.excludes_vat,
        term_id=fig.term_id,
        product_text=fig.product_text,
        product_label=_product_label(fig),
        source_url=None if source is None else source.url,
        effective_date=None if source is None else source.effective_date,
        retrieved_on=None if source is None else source.retrieved_on,
        priced_on=list(fig.priced_on),
    )


def block_of(block: core.Block) -> VpbankBlock:
    return VpbankBlock(
        service=block.service,
        fit=VpbankFit(str(block.fit)),
        comparison=[figure_of(f) for f in block.figures],
        better_if=block.better_if.en,
        covers=CoveredType(str(block.covers)),
        ranking=VpbankRanking(str(block.ranking)),
        not_ranked_reasons=[NotRankedReason(str(r)) for r in block.not_ranked],
        better_if_text=_text(block.better_if),
    )


def _providers(sheet: core.ChannelSheet | None, p: RuleParams) -> list[ProviderFacts]:
    if sheet is None:
        return []
    minimum = p.measure_min_sample_orders.value
    return [
        ProviderFacts(
            provider=pf.provider,
            method=pf.method,
            measures=row_of(group_measures(pf.provider, pf.totals, p), p, period_costs=False),
            provider_settled_orders=pf.provider_settled_orders,
            provider_low_volume=pf.provider_settled_orders < minimum,
            attributable_exceptions=pf.attributable_orders,
            attributable_owed_vnd=pf.attributable_owed_vnd,
            counterparty_risk=pf.counterparty_risk,
            orders_per_payout=_ratio(pf.orders_per_payout),
        )
        for pf in sheet.providers
    ]


def verdict_of(v: core.Verdict, sheet: core.ChannelSheet | None, p: RuleParams) -> ChannelVerdict:
    chosen = v.chosen
    blocks = [block_of(b) for b in v.blocks]
    return ChannelVerdict(
        channel=v.channel,
        provider=chosen.provider,
        verdict=Verdict(str(core.RULE_KIND[chosen.rule])),
        rule=str(chosen.rule),
        summary=v.reason.en,
        evidence=[figure_of(f) for f in chosen.evidence],
        vpbank=blocks[0] if blocks else None,
        reason=_text(v.reason),
        alternative_provider=chosen.alternative,
        moved_providers=list(chosen.moved_providers),
        add_method=None if chosen.add_method is None else AddMethod(str(chosen.add_method)),
        providers=_providers(sheet, p),
        vpbank_blocks=blocks,
    )


def recommendation_of(
    rec: core.MerchantRecommendation, sheets: Sequence[core.ChannelSheet], p: RuleParams
) -> Recommendation:
    """The recommendation as the API serves it; `sheets` are the fact sheet's channels, which hold
    the provider facts the verdicts do not carry."""
    by_channel = {s.channel: s for s in sheets}
    return Recommendation(
        merchant_id=str(rec.merchant_id),
        source=RecommendationSource.DETERMINISTIC,
        input_hash=rec.input_hash,
        generated_at=rec.as_of,
        verdicts=[verdict_of(v, by_channel.get(v.channel), p) for v in rec.verdicts],
        merchant_verdicts=[verdict_of(v, None, p) for v in rec.merchant_verdicts],
    )
