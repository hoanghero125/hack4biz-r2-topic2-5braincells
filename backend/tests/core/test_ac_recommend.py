"""The channel recommendation: the rules at their boundaries, the precedence and the tie-break, the
fact sheet, the re-pricing, the reasons, the completeness check and the isolation (AC-1, AC-4 to
AC-11, AC-17, AC-22, AC-24 to AC-25, AC-33, AC-35 to AC-43 of `ACCEPTANCE_RECOMMEND.md`).

The merchants are invented (`recommend_support.reco_world`): each one is built for one situation and
every expectation is worked out by hand from its amounts and the package's rounding rule
`(amount * bps + 5000) // 10000`. Nothing is computed by the module under test. The modules under
test are imported inside each test, so a missing module fails that test and no other.
"""

import ast
import dataclasses
import hashlib
import random
import re
from datetime import date, datetime
from typing import Any

import pytest

from mra.core.measures import Credits, merchant_measures, ratio_bps
from mra.core.params import DEFAULT_PARAMS, RuleParams, parameter_rows
from mra.core.pipeline import run_identity, run_merchant
from mra.core.recommend_text import PHRASES, render
from mra.core.records import PACKAGE_TZ
from tests.core.causes_support import mini_dataset
from tests.core.measures_support import mini_run, mini_scope
from tests.core.recommend_support import (
    A6,
    CUTOFF,
    FIGURE_CODES,
    P,
    block_of,
    candidates_of,
    case,
    cod_amounts,
    cod_fee,
    default_reference,
    evidence,
    fact_sheet_of,
    figure,
    net_of_cod,
    reco_world,
    recommend_params,
    reversed_scope,
    rules_of,
    sum_pct,
)
from tests.core.test_ac_money import CORE_DIR, core_sources

PRECEDENCE = (
    "NOT_ENOUGH_DATA_LOW_VOLUME",
    "DROP_SMALL_AND_COSTLY",
    "CHANGE_PROVIDER_COD_TO_PREPAID",
    "ADD_PREPAID_AT_CHECKOUT",
    "CHANGE_PROVIDER_FEWER_EXCEPTIONS",
    "ADD_ORDER_REFERENCE_QR",
    "CHANGE_PROVIDER_CHEAPER_RAIL",
    "KEEP_SOUND",
    "KEEP_NO_SUPPORTED_ALTERNATIVE",
)
KINDS = {
    "NOT_ENOUGH_DATA_LOW_VOLUME": "NOT_ENOUGH_DATA",
    "DROP_SMALL_AND_COSTLY": "DROP",
    "CHANGE_PROVIDER_COD_TO_PREPAID": "CHANGE_PROVIDER",
    "ADD_PREPAID_AT_CHECKOUT": "ADD",
    "CHANGE_PROVIDER_FEWER_EXCEPTIONS": "CHANGE_PROVIDER",
    "ADD_ORDER_REFERENCE_QR": "ADD",
    "CHANGE_PROVIDER_CHEAPER_RAIL": "CHANGE_PROVIDER",
    "KEEP_SOUND": "KEEP",
    "KEEP_NO_SUPPORTED_ALTERNATIVE": "KEEP",
    "ADD_SEPARATE_BUSINESS_ACCOUNT": "ADD",
    "ADD_PER_ORDER_QR_FOR_UNTIED_CREDITS": "ADD",
}
COD_RULES = {"CHANGE_PROVIDER_COD_TO_PREPAID", "ADD_PREPAID_AT_CHECKOUT"}
CHANNEL_EVIDENCE = (
    "SETTLED_ORDERS",
    "SHARE_OF_GROSS_SALES",
    "TOTAL_DEDUCTION_RATE",
    "CONTRACT_FEE_RATE",
    "ON_TIME_RATE",
    "MEDIAN_DAYS_TO_CASH",
    "MONEY_NOT_RIGHT_RATE",
    "ATTRIBUTABLE_EXCEPTIONS",
    "OPEN_OWED",
    "OPEN_HELD",
)


def bps(n: int, lang: str = "en") -> str:
    from mra.core.recommend_text import bps_text

    return str(bps_text(n, lang))


def vnd(n: int, lang: str = "en") -> str:
    from mra.core.recommend_text import vnd_text

    return str(vnd_text(n, lang))


def share_bps(part: int, whole: int) -> int:
    got = ratio_bps(part, whole)
    assert got is not None
    return got


def verdict(code: str, channel: str, **kw: Any) -> Any:
    return case(code).verdict(channel, **kw)


def chosen_rule(code: str, channel: str, **kw: Any) -> str:
    return str(verdict(code, channel, **kw).chosen.rule)


def holds(code: str, channel: str, rule: str, **kw: Any) -> bool:
    return rule in rules_of(candidates_of(case(code), channel, **kw))


def changed_sheet(
    code: str, channel: str, totals: dict[str, Any] | None = None, **fields: Any
) -> Any:
    """The channel's sheet with fields of the sheet or of its totals changed; the derived measures
    follow the changed totals."""
    from mra.core.measures import group_measures

    _, sheet = case(code).sheet(channel)
    if totals:
        new_totals = dataclasses.replace(sheet.totals, **totals)
        fields = {
            "totals": new_totals,
            "measures": group_measures(channel, new_totals, P),
            **fields,
        }
    return dataclasses.replace(sheet, **fields)


def holds_on(code: str, channel: str, rule: str, sheet: Any) -> bool:
    return rule in rules_of(candidates_of(case(code), channel, sheet=sheet))


# --- the module: version, enums, parameters (AC-35) -------------------------


def test_the_version_of_the_recommendation_is_recommend_2() -> None:
    from mra.core.recommend import RECOMMEND_VERSION

    assert RECOMMEND_VERSION == "recommend-2"


def test_the_rules_and_their_kinds() -> None:
    from mra.core.recommend import RULE_KIND, Rule, VerdictKind

    assert {str(r) for r in Rule} == set(KINDS)
    assert {str(k) for k in VerdictKind} == {
        "KEEP",
        "CHANGE_PROVIDER",
        "ADD",
        "DROP",
        "NOT_ENOUGH_DATA",
    }
    assert {str(r): str(k) for r, k in RULE_KIND.items()} == KINDS


def test_the_small_enums_have_the_members_of_the_design() -> None:
    from mra.core.recommend import AddMethod, NotRankedReason, Ranking

    assert {str(x) for x in AddMethod} == {
        "PREPAID_AT_CHECKOUT",
        "DYNAMIC_QR_PER_ORDER",
        "SEPARATE_BUSINESS_ACCOUNT",
    }
    assert {str(x) for x in Ranking} == {
        "VPBANK_CHEAPER",
        "VPBANK_COSTLIER",
        "NOT_DECIDED",
        "NOT_RANKED",
    }
    assert {str(x) for x in NotRankedReason} == {
        "NOT_DIRECT",
        "NOT_ALL_PRICED",
        "RESTS_ON_ASSUMPTION",
        "LOW_VOLUME",
        "MONTHLY_FEES_NOT_COMPUTED",
    }


def test_the_figure_codes_are_the_closed_list_of_the_design() -> None:
    from mra.core.recommend import FigureCode

    assert {str(c) for c in FigureCode} == FIGURE_CODES
    assert set(CHANNEL_EVIDENCE) <= FIGURE_CODES


RECOMMEND_DEFAULTS: dict[str, Any] = {
    "change_saving_min_bps": 50,
    "fewer_exceptions_min_orders": 2,
    "keep_on_time_min_bps": 9500,
    "drop_share_max_bps": 1500,
    "drop_deduction_min_bps": 2500,
    "drop_money_not_right_min_bps": 2000,
    "cod_share_min_bps": 2000,
    "cod_late_min_orders": 1,
    "reference_min_orders": 2,
    "add_account_min_vnd": 1,
}


@pytest.mark.parametrize("name", sorted(RECOMMEND_DEFAULTS))
def test_the_recommendation_parameters_have_the_values_of_the_design(name: str) -> None:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS, Kind

    param = getattr(DEFAULT_RECOMMEND_PARAMS, name)
    assert param.value == RECOMMEND_DEFAULTS[name]
    assert param.kind is Kind.OURS
    assert len(param.source) > 20  # a reason, not a placeholder


def test_the_recommendation_parameters_with_collection_values() -> None:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS as R

    assert set(R.prepaid_methods.value) == {"CARD", "EWALLET", "QR_GATEWAY", "TRANSFER", "VIETQR"}
    assert set(R.provider_attributable_causes.value) == {
        "SETTLEMENT_LATE",
        "COD_NOT_REMITTED",
        "PROVIDER_HOLD",
        "FEE_OVERCHARGE",
        "SHIPPING_OMITTED",
        "PAYOUT_NETTING",
        "CHARGEBACK",
    }
    assert set(R.reference_causes.value) == {"TRANSFER_UNMATCHED", "PARTIAL_PAYMENT"}
    assert tuple(str(x) for x in R.verdict_rule_precedence.value) == PRECEDENCE
    assert R.verdict_tie_break.value == "STAKE_THEN_RECORD_THEN_SLA_THEN_CODES"
    assert R.cod_alternative_choice.value == "LOWEST_COST_THEN_RECORD_THEN_SLA"
    assert R.vpbank_period_and_date_basis.value == "ORDER_LOCAL_DATE_FIRST_ORDER_TO_CUTOFF"
    assert R.vpbank_monthly_fee_months.value == "EVERY_CALENDAR_MONTH_THE_PERIOD_TOUCHES"
    assert R.vpbank_device_choice.value == "RANGE_OVER_DEVICES"
    assert {str(v) for v in R.vpbank_block_verdicts.value} == {"KEEP", "CHANGE_PROVIDER", "ADD"}


def test_the_recommendation_parameters_are_listed_with_kind_and_source() -> None:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS, Kind

    rows = parameter_rows(DEFAULT_RECOMMEND_PARAMS)
    keys = [row[0] for row in rows]
    assert keys == [f.name for f in dataclasses.fields(DEFAULT_RECOMMEND_PARAMS)]
    assert set(RECOMMEND_DEFAULTS) <= set(keys)
    assert len(keys) == len(set(keys))
    assert not set(keys) & {f.name for f in dataclasses.fields(DEFAULT_PARAMS)}  # no name clash
    for _key, text, kind, source in rows:
        assert text != "" and isinstance(kind, Kind) and source != ""
    binding = {row[0] for row in rows if row[2] is Kind.BINDING}
    assert binding == {"vpbank_block_verdicts"}


def test_the_recommendation_parameters_hold_no_float() -> None:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS

    def walk(value: Any) -> None:
        assert not isinstance(value, float)
        if isinstance(value, tuple | list | set | frozenset):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            for key, item in value.items():
                walk(key)
                walk(item)

    for f in dataclasses.fields(DEFAULT_RECOMMEND_PARAMS):
        walk(getattr(DEFAULT_RECOMMEND_PARAMS, f.name).value)


RULE_PARAMS_FIELDS = [
    "cutoff_date",
    "holidays",
    "grace_business_days",
    "rounding",
    "card_rail_fallback",
    "primary_precedence",
    "amount_tolerance_vnd",
    "mislinked_exposure_placement",
    "transfer_match_window_days",
    "dispute_handling_charge_vnd",
    "dispute_look_back_days",
    "hold_extra_days",
    "direct_sales_channels",
    "cash_reporting_convention",
    "second_approver_threshold_vnd",
    "refund_target_days",
    "recheck_days_after_grace",
    "complaint_window_days",
    "complaint_resolution_working_days",
    "complaint_compensation_working_days",
    "escrow_methods",
    "carrier_methods",
    "payment_provider_methods",
    "legal_clock_citation",
    "identifier_max_length",
    "ledger_accounts",
    "queue_levels",
    "queue_priority_by_level",
    "text_max_length",
    "integer_max_digits",
    "package_file_max_bytes",
    "business_days_max",
    "basis_points_max",
    "measure_min_sample_orders",
    "ageing_bucket_upper_days",
    "ageing_anchors",
    "ageing_fallback_anchor",
]


def test_ac35_the_rule_parameters_are_the_fields_of_develop() -> None:
    assert [f.name for f in dataclasses.fields(RuleParams)] == RULE_PARAMS_FIELDS


def test_ac35_the_run_identity_with_default_parameters_is_the_one_of_develop() -> None:
    assert run_identity("abc123", DEFAULT_PARAMS) == "6d716563397dbb31"
    assert run_identity("", DEFAULT_PARAMS) == "4a49a0012efa3169"


def test_ac35_the_pipeline_module_is_unchanged() -> None:
    source = CORE_DIR / "pipeline.py"
    assert (
        hashlib.sha256(source.read_bytes()).hexdigest()
        == "b5cfd14857cc0c7d92ced03b4d93b83113c66389bb97bd427e14cfc1dbe6b45f"
    )


def test_ac35_the_recommendation_parameters_do_not_enter_the_run_identity() -> None:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS

    assert RuleParams.__dataclass_fields__.keys().isdisjoint(
        f.name for f in dataclasses.fields(DEFAULT_RECOMMEND_PARAMS)
    )
    assert run_identity("abc123", DEFAULT_PARAMS) == "6d716563397dbb31"


# --- AC-11: the new modules are under the no-float scan ------------------------------


@pytest.mark.parametrize("name", ["vpbank.py", "recommend.py", "recommend_text.py"])
def test_ac11_the_new_modules_are_scanned_and_hold_no_float_division_or_round(name: str) -> None:
    path = CORE_DIR / name
    assert path in core_sources()
    tree = ast.parse(path.read_text(encoding="utf-8"))
    problems: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            problems.append(f"float literal at line {node.lineno}")
        if isinstance(node, ast.BinOp | ast.AugAssign) and isinstance(node.op, ast.Div):
            problems.append(f"true division at line {node.lineno}")
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in {"float", "round"}
        ):
            problems.append(f"{node.func.id}() call at line {node.lineno}")
    assert problems == []


# --- text formatters (AC-36) ------------------------------------------------------------


def test_ac36_vnd_text_in_both_languages() -> None:
    assert vnd(1_723_585) == "1.723.585 ₫"
    assert vnd(1_723_585, "vi") == "1.723.585 ₫"
    assert vnd(0) == "0 ₫" and vnd(0, "vi") == "0 ₫"
    assert vnd(999) == "999 ₫" and vnd(1_000) == "1.000 ₫"
    assert vnd(1_000, "vi") == "1.000 ₫"
    assert vnd(80_000_000) == "80.000.000 ₫"


def test_ac36_bps_text_in_both_languages_and_with_a_sign() -> None:
    assert bps(88) == "0.88%" and bps(88, "vi") == "0,88%"
    assert bps(50) == "0.50%" and bps(50, "vi") == "0,50%"
    assert bps(0) == "0.00%" and bps(5) == "0.05%" and bps(100) == "1.00%"
    assert bps(12_345) == "123.45%" and bps(12_345, "vi") == "123,45%"
    assert bps(10_000) == "100.00%"
    assert bps(-88) == "-0.88%"
    assert bps(-88, "vi") == "-0,88%"
    assert bps(-5) == "-0.05%"


def test_ac36_days_text_is_the_half_day_text_of_the_measures() -> None:
    from mra.core.measures import half_days_text
    from mra.core.recommend_text import days_text

    for half in (0, 1, 2, 3, 4, 7, 20):
        assert days_text(half, "en") == half_days_text(half)


# --- the fact sheet (AC-24) ------------------------------------------------


def test_the_listed_channels_are_the_merchants_channels_and_those_of_its_orders_by_code() -> None:
    fs = fact_sheet_of(case("NE0"))
    assert [c.channel for c in fs.channels] == ["POS", "WEB"]  # WEB has no order
    web = fs.channels[1]
    assert web.totals.orders == 0 and web.totals.settled_orders == 0
    assert str(fs.merchant_id) == "MCH-NE0"


def test_the_period_runs_from_the_first_order_date_to_the_cutoff_date() -> None:
    assert fact_sheet_of(case("CD5")).period == (date(2026, 9, 8), CUTOFF)
    assert fact_sheet_of(case("BC02")).period == (date(2026, 9, 2), CUTOFF)
    assert fact_sheet_of(case("BCOC")).period == (date(2026, 10, 1), CUTOFF)


def test_gross_sales_count_the_basis_the_platform_subsidy_and_the_customers_shipping() -> None:
    """Order by order: seller basis + platform discount + shipping paid by the customer."""
    fs = fact_sheet_of(case("GRS"))
    pos, web = fs.channels
    assert pos.gross_sales_vnd == 3 * (90_000 + 5_000 + 7_000) + 3 * 50_000 == 456_000
    assert web.gross_sales_vnd == 5 * (200_000 + 3_000) == 1_015_000
    assert pos.share_bps == ratio_bps(456_000, 1_471_000)
    assert web.share_bps == ratio_bps(1_015_000, 1_471_000)
    assert pos.cod_gross_sales_vnd == 0 and web.cod_gross_sales_vnd == 0


def test_the_cod_figures_of_a_sheet() -> None:
    c = case("CD5")
    _, sheet = c.sheet("WEB")
    ghn_paid, ghn_unremitted, jnt_paid = cod_amounts(2, 1, 2)
    cod_gross = sum(ghn_paid + ghn_unremitted + jnt_paid)
    assert sheet.cod_gross_sales_vnd == cod_gross == 553_457
    assert sheet.gross_sales_vnd == cod_gross + 500_000
    assert sheet.cod_sample == 5  # 4 COD orders paid and 1 unpaid past grace
    assert sheet.totals.settled_orders == 9
    assert (sheet.unapplied_orders, sheet.short_orders, sheet.reference_vnd) == (0, 0, 0)
    assert sheet.share_bps == 10_000  # the only channel


def test_ac24_provider_facts_of_a_channel_with_carriers() -> None:
    c = case("CD5")
    _, sheet = c.sheet("WEB")
    assert [p.provider for p in sheet.providers] == ["GHN", "JNT", "VIETQR"]
    ghn, jnt, vietqr = sheet.providers
    ghn_paid, ghn_unremitted, _ = cod_amounts(2, 1, 2)
    assert ghn.method == "COD" and ghn.counterparty_risk is True
    assert ghn.provider_settled_orders == 2  # fewer than 5: the API marks it low volume
    assert ghn.totals.settled_orders == 2
    assert ghn.orders_per_payout == (3, 2)  # 3 orders, 2 payouts: the unremitted order has none
    assert (ghn.attributable_orders, ghn.attributable_owed_vnd) == (
        1,
        net_of_cod(ghn_unremitted[0]),
    )
    assert jnt.counterparty_risk is True and jnt.orders_per_payout == (2, 2)
    assert jnt.attributable_orders == 0 and jnt.attributable_owed_vnd == 0
    assert vietqr.method == "VIETQR" and vietqr.counterparty_risk is False
    assert vietqr.provider_settled_orders == 5 and vietqr.orders_per_payout == (5, 5)
    assert len(ghn.settled_order_ids) == 2
    assert tuple(sorted(ghn.settled_order_ids)) == ghn.settled_order_ids
    assert set(ghn.settled_order_ids) <= set(c.scope.orders)
    assert sum(len(p.settled_order_ids) for p in sheet.providers) == sheet.totals.settled_orders
    assert ghn_paid  # the orders exist


def test_ac24_a_provider_with_no_payout_has_no_orders_per_payout() -> None:
    _, sheet = case("NP").sheet("WEB")
    jnt = next(p for p in sheet.providers if p.provider == "JNT")
    assert jnt.orders_per_payout is None
    assert jnt.provider_settled_orders == 0
    assert jnt.counterparty_risk is True
    assert jnt.attributable_orders == 2
    assert jnt.attributable_owed_vnd == 2 * net_of_cod(100_000)
    assert jnt.settled_order_ids == ()


def test_ac24_provider_facts_are_merchant_wide_in_their_volume() -> None:
    """MoMo has 8 settled orders on the counter and none on the website: the website's cell has
    none, the provider has 8."""
    _, web = case("AP2").sheet("WEB")
    momo = next(p for p in web.providers if p.provider == "MOMO")
    assert momo.totals.settled_orders == 0
    assert momo.provider_settled_orders == 8
    assert momo.counterparty_risk is False


def test_the_reference_counts_of_a_sheet_come_from_the_primary_causes() -> None:
    """Part-paid orders and unapplied transfers, counted by the primary cause of each order."""
    _, sheet = case("RQ").sheet("POS")
    assert (sheet.unapplied_orders, sheet.short_orders) == (0, 2)
    assert sheet.reference_vnd == 2 * 60_000  # what the two orders are still owed
    for name in ("MCH-A", "MCH-C"):
        scope, run = mini_scope(name), mini_run(name)
        measures = merchant_measures(scope, run, P)
        from mra.core.params import DEFAULT_RECOMMEND_PARAMS
        from mra.core.recommend import fact_sheet

        fs = fact_sheet(scope, run, measures, P, DEFAULT_RECOMMEND_PARAMS)
        for sheet in fs.channels:
            primaries = [
                a.primary
                for o, a in run.assessments.items()
                if run.evidence[o].order.channel_code == sheet.channel
            ]
            assert sheet.unapplied_orders == primaries.count("TRANSFER_UNMATCHED")
            assert sheet.short_orders == primaries.count("PARTIAL_PAYMENT")
    web = next(c for c in fact_sheet_mini("MCH-A").channels if c.channel == "WEB")
    pos = next(c for c in fact_sheet_mini("MCH-C").channels if c.channel == "POS")
    assert web.short_orders == 1 and pos.unapplied_orders == 1


def fact_sheet_mini(name: str) -> Any:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS
    from mra.core.recommend import fact_sheet

    scope, run = mini_scope(name), mini_run(name)
    return fact_sheet(scope, run, merchant_measures(scope, run, P), P, DEFAULT_RECOMMEND_PARAMS)


# --- AC-5: not enough data ------------------------------------------------------------


def test_ac5_four_settled_orders_give_only_not_enough_data_and_five_do_not() -> None:
    four = candidates_of(case("NE4"), "POS")
    assert [str(c.rule) for c in four] == ["NOT_ENOUGH_DATA_LOW_VOLUME"]
    assert four[0].money_at_stake_vnd == 0
    five = rules_of(candidates_of(case("NE5"), "POS"))
    assert "NOT_ENOUGH_DATA_LOW_VOLUME" not in five
    assert five == {"KEEP_SOUND"}


def test_ac5_no_other_rule_is_evaluated_below_the_minimum_even_with_exceptions() -> None:
    cands = candidates_of(case("NE4L"), "POS")  # 4 settled orders, 2 late payments
    assert [str(c.rule) for c in cands] == ["NOT_ENOUGH_DATA_LOW_VOLUME"]
    v = verdict("NE4L", "POS")
    assert str(v.chosen.rule) == "NOT_ENOUGH_DATA_LOW_VOLUME"
    assert v.blocks == ()


def test_ac5_a_listed_channel_with_no_orders_is_not_enough_data() -> None:
    v = verdict("NE0", "WEB")
    assert str(v.chosen.rule) == "NOT_ENOUGH_DATA_LOW_VOLUME"
    assert v.blocks == ()
    assert v.reason.en == (
        "Not enough data on Website: no settled orders yet, below the minimum of 5 needed for a "
        "verdict. The figures are shown; no verdict is given."
    )
    assert v.reason.vi.startswith("Chưa đủ dữ liệu cho kênh Website: chưa có đơn nào đã quyết toán")
    assert evidence(v, "SETTLED_ORDERS").count == 0


def test_ac5_the_boundary_is_the_settled_orders_of_the_sheet() -> None:
    low = changed_sheet("SND", "POS", {"settled_orders": 4})
    ok = changed_sheet("SND", "POS", {"settled_orders": 5})
    assert rules_of(candidates_of(case("SND"), "POS", sheet=low)) == {"NOT_ENOUGH_DATA_LOW_VOLUME"}
    assert "NOT_ENOUGH_DATA_LOW_VOLUME" not in rules_of(candidates_of(case("SND"), "POS", sheet=ok))


def test_ac5_not_enough_data_comes_before_drop_even_when_drop_would_hold() -> None:
    low = changed_sheet("SND", "POS", {"settled_orders": 4}, share_bps=100)
    totals = {
        "settled_orders": 4,
        "gross_receivable_vnd": 1_000_000,
        "deductions_taken_on_settled_vnd": 900_000,
    }
    low = changed_sheet("SND", "POS", totals, share_bps=100)
    assert rules_of(candidates_of(case("SND"), "POS", sheet=low)) == {"NOT_ENOUGH_DATA_LOW_VOLUME"}


def test_ac36_the_not_enough_data_reason_in_both_languages() -> None:
    v = verdict("NE4", "POS")
    assert v.reason.en == (
        "Not enough data on POS: only 4 settled orders, below the minimum of 5 needed for a "
        "verdict. "
        "The figures are shown; no verdict is given."
    )
    assert v.reason.vi == (
        "Chưa đủ dữ liệu cho kênh POS: mới có 4 đơn đã quyết toán, dưới mức tối thiểu 5 đơn để "
        "kết luận. "
        "Số liệu vẫn được hiển thị; không đưa ra kết luận."
    )


# --- AC-4: every threshold at its boundary --------------------------------------------


BOUNDARIES: list[tuple[str, str, dict[str, Any], str, bool]] = [
    ("CV66", "POS", {"change_saving_min_bps": 87}, "CHANGE_PROVIDER_CHEAPER_RAIL", True),
    ("CV66", "POS", {"change_saving_min_bps": 88}, "CHANGE_PROVIDER_CHEAPER_RAIL", False),
    ("FW2", "POS", {"fewer_exceptions_min_orders": 2}, "CHANGE_PROVIDER_FEWER_EXCEPTIONS", True),
    ("FW2", "POS", {"fewer_exceptions_min_orders": 3}, "CHANGE_PROVIDER_FEWER_EXCEPTIONS", False),
    ("FW1", "POS", {"fewer_exceptions_min_orders": 1}, "CHANGE_PROVIDER_FEWER_EXCEPTIONS", True),
    ("CD5", "WEB", {"cod_late_min_orders": 1}, "CHANGE_PROVIDER_COD_TO_PREPAID", True),
    ("CD5", "WEB", {"cod_late_min_orders": 2}, "CHANGE_PROVIDER_COD_TO_PREPAID", False),
    ("AP1", "WEB", {"cod_late_min_orders": 1}, "ADD_PREPAID_AT_CHECKOUT", True),
    ("AP1", "WEB", {"cod_late_min_orders": 2}, "ADD_PREPAID_AT_CHECKOUT", False),
    ("RQ", "POS", {"reference_min_orders": 2}, "ADD_ORDER_REFERENCE_QR", True),
    ("RQ", "POS", {"reference_min_orders": 3}, "ADD_ORDER_REFERENCE_QR", False),
    ("RQ1", "POS", {"reference_min_orders": 1}, "ADD_ORDER_REFERENCE_QR", True),
    ("RQ1", "POS", {"reference_min_orders": 2}, "ADD_ORDER_REFERENCE_QR", False),
    # The share of a channel in the gross sales: 741 bps (800,000 of 10,800,000); strict below.
    ("DRP", "SHOPEE", {"drop_share_max_bps": 741}, "DROP_SMALL_AND_COSTLY", False),
    ("DRP", "SHOPEE", {"drop_share_max_bps": 742}, "DROP_SMALL_AND_COSTLY", True),
    # The money not right: 3 of 8 due orders, 3,750 bps; strict above.
    ("DRP", "SHOPEE", {"drop_money_not_right_min_bps": 3750}, "DROP_SMALL_AND_COSTLY", False),
    ("DRP", "SHOPEE", {"drop_money_not_right_min_bps": 3749}, "DROP_SMALL_AND_COSTLY", True),
    # The COD share of CD5 is 553,457 of 1,053,457: 5,254 bps; at or above.
    ("CD5", "WEB", {"cod_share_min_bps": 5254}, "CHANGE_PROVIDER_COD_TO_PREPAID", True),
    ("CD5", "WEB", {"cod_share_min_bps": 5255}, "CHANGE_PROVIDER_COD_TO_PREPAID", False),
    ("SND", "POS", {"keep_on_time_min_bps": 10_000}, "KEEP_SOUND", True),
]


@pytest.mark.parametrize(
    ("code", "channel", "values", "rule", "expected"),
    BOUNDARIES,
    ids=[f"{c}-{ch}-{next(iter(v))}-{next(iter(v.values()))}" for c, ch, v, _, _ in BOUNDARIES],
)
def test_ac4_a_parameter_at_its_boundary(
    code: str, channel: str, values: dict[str, Any], rule: str, expected: bool
) -> None:
    assert holds(code, channel, rule, r=recommend_params(**values)) is expected


def test_ac4_the_cod_share_boundary_is_the_ratio_of_the_two_gross_sales() -> None:
    assert ratio_bps(553_457, 1_053_457) == 5254
    below = changed_sheet("CD5", "WEB", cod_gross_sales_vnd=1_999, gross_sales_vnd=10_000)
    at = changed_sheet("CD5", "WEB", cod_gross_sales_vnd=2_000, gross_sales_vnd=10_000)
    rule = "CHANGE_PROVIDER_COD_TO_PREPAID"
    assert not holds_on("CD5", "WEB", rule, below)
    assert not holds_on("CD5", "WEB", "ADD_PREPAID_AT_CHECKOUT", below)
    assert holds_on("CD5", "WEB", rule, at)


def test_ac4_drop_needs_a_small_share_and_a_costly_channel_each_at_its_edge() -> None:
    rule = "DROP_SMALL_AND_COSTLY"
    costly = {"gross_receivable_vnd": 1_000_000, "deductions_taken_on_settled_vnd": 250_100}
    edge = {"gross_receivable_vnd": 1_000_000, "deductions_taken_on_settled_vnd": 250_000}
    assert holds_on("SND", "POS", rule, changed_sheet("SND", "POS", costly, share_bps=1499))
    assert not holds_on("SND", "POS", rule, changed_sheet("SND", "POS", costly, share_bps=1500))
    assert not holds_on("SND", "POS", rule, changed_sheet("SND", "POS", edge, share_bps=1499))
    assert not holds_on("SND", "POS", rule, changed_sheet("SND", "POS", None, share_bps=1499))


def test_ac4_drop_by_money_not_right_is_strictly_above_a_fifth_of_the_due_orders() -> None:
    rule = "DROP_SMALL_AND_COSTLY"
    base = {"orders": 100, "in_transit_orders": 0, "not_assessed_orders": 0}
    at = changed_sheet("SND", "POS", {**base, "money_matched_orders": 80}, share_bps=100)
    over = changed_sheet("SND", "POS", {**base, "money_matched_orders": 79}, share_bps=100)
    assert not holds_on("SND", "POS", rule, at)  # 20 of 100: 2,000 bps
    assert holds_on("SND", "POS", rule, over)  # 21 of 100
    one_bad = {
        "orders": 5,
        "in_transit_orders": 0,
        "not_assessed_orders": 0,
        "money_matched_orders": 4,
    }
    assert not holds_on("SND", "POS", rule, changed_sheet("SND", "POS", one_bad, share_bps=100))


def test_ac4_the_drop_stake_is_what_the_channel_earned() -> None:
    sheet = changed_sheet(
        "SND",
        "POS",
        {
            "orders": 100,
            "in_transit_orders": 0,
            "not_assessed_orders": 0,
            "money_matched_orders": 70,
        },
        share_bps=100,
    )
    drop = next(
        c for c in candidates_of(case("SND"), "POS", sheet=sheet) if str(c.rule).startswith("DROP")
    )
    assert drop.money_at_stake_vnd == sheet.totals.earned.total_vnd


def test_ac4_keep_sound_needs_the_on_time_rate_at_or_above_the_threshold() -> None:
    rule = "KEEP_SOUND"
    at = {"paid_days": ((1, 10_000),), "paid_on_time": 9_500, "unpaid_past_grace": 0}
    below = {"paid_days": ((1, 10_000),), "paid_on_time": 9_499, "unpaid_past_grace": 0}
    assert holds_on("SND", "POS", rule, changed_sheet("SND", "POS", at))
    assert not holds_on("SND", "POS", rule, changed_sheet("SND", "POS", below))
    assert holds_on(
        "SND", "POS", "KEEP_NO_SUPPORTED_ALTERNATIVE", changed_sheet("SND", "POS", below)
    )
    assert not holds_on(
        "SND", "POS", "KEEP_NO_SUPPORTED_ALTERNATIVE", changed_sheet("SND", "POS", at)
    )


@pytest.mark.parametrize(
    ("unapplied", "short", "expected"),
    [(0, 0, False), (1, 0, False), (0, 1, False), (1, 1, True), (2, 0, True), (0, 2, True)],
)
def test_ac4_the_reference_qr_needs_two_unapplied_or_short_orders_together(
    unapplied: int, short: int, expected: bool
) -> None:
    sheet = changed_sheet("SND", "POS", unapplied_orders=unapplied, short_orders=short)
    assert holds_on("SND", "POS", "ADD_ORDER_REFERENCE_QR", sheet) is expected


def test_ac4_the_reference_qr_rule_names_the_method_and_quotes_the_amount() -> None:
    sheet = changed_sheet("SND", "POS", unapplied_orders=2, short_orders=1, reference_vnd=71_000)
    cand = next(
        c
        for c in candidates_of(case("SND"), "POS", sheet=sheet)
        if str(c.rule).endswith("REFERENCE_QR")
    )
    assert str(cand.add_method) == "DYNAMIC_QR_PER_ORDER"
    assert cand.provider is None and cand.alternative is None and cand.moved_providers == ()
    assert cand.money_at_stake_vnd == 71_000
    assert evidence_of(cand, "UNAPPLIED_ORDERS").count == 2
    assert evidence_of(cand, "SHORT_ORDERS").count == 1
    assert evidence_of(cand, "REFERENCE_AMOUNT").vnd == 71_000
    assert str(evidence_of(cand, "BUYER_ACCEPTANCE").status) == "ASSUMPTION"


def evidence_of(candidate: Any, code: str) -> Any:
    found = [f for f in candidate.evidence if str(f.code) == code]
    assert len(found) <= 1
    return found[0] if found else None


# --- the cheaper rail, AC-6, AC-10 ----------------------------------------------


def test_ac10_a_cheaper_rail_is_re_priced_order_by_order_under_the_two_rows() -> None:
    v = verdict("CV66", "POS")
    saving = sum_pct(A6, 88)  # VNPAY: each order's 88 bps rounded on its own; VietQR costs 0
    assert saving == sum(pct_ for pct_ in ((a * 88 + 5000) // 10000 for a in A6))
    c = v.chosen
    assert str(c.rule) == "CHANGE_PROVIDER_CHEAPER_RAIL"
    assert (c.provider, c.alternative, c.moved_providers, c.add_method) == (
        "VNPAY",
        "VIETQR",
        (),
        None,
    )
    assert c.money_at_stake_vnd == saving
    assert evidence(v, "CURRENT_CONTRACT_COST").vnd == saving
    assert evidence(v, "ALTERNATIVE_CONTRACT_COST").vnd == 0
    assert evidence(v, "FEE_CHANGE").vnd == -saving  # alternative minus current
    assert str(evidence(v, "FEE_CHANGE").status) == "CONTRACT"
    assert evidence(v, "SLA_CURRENT").business_days == 1
    assert evidence(v, "SLA_ALTERNATIVE").business_days == 1
    assert evidence(v, "ALTERNATIVE_SETTLED_ORDERS").count == 6
    assert evidence(v, "ALTERNATIVE_EXCEPTIONS").count == 0
    assert str(evidence(v, "BUYER_ACCEPTANCE").status) == "ASSUMPTION"
    assert evidence(v, "BUYER_ACCEPTANCE").vnd is None


def test_ac10_the_saving_is_measured_in_bps_of_the_amount_moved() -> None:
    saving = sum_pct(A6, 88)
    assert ratio_bps(saving, sum(A6)) == 88
    assert holds("CV66", "POS", "CHANGE_PROVIDER_CHEAPER_RAIL")


def test_ac10_the_cheaper_rail_reason_names_the_saving_and_the_assumption() -> None:
    v = verdict("CV66", "POS")
    saving = sum_pct(A6, 88)
    text = v.reason.en
    assert text.startswith(
        "On POS, move VNPAY payments to VietQR. Under the business's contracts in force on "
    )
    assert (
        f", this period's 6 settled VNPAY orders would have cost {vnd(saving)} less "
        f"({bps(88)} of the amount paid). That buyers will pay with VietQR is an assumption."
    ) in text
    assert "payout term" not in text  # the terms are both 1 business day: no SLA clause (AC-41)
    # Added (demo wording): the contract date is written dd/MM/yyyy, as every date shown
    day = DEFAULT_PARAMS.cutoff_date.value
    assert f"in force on {day.day:02d}/{day.month:02d}/{day.year}," in text
    assert day.isoformat() not in text
    vi = v.reason.vi
    assert vi.startswith("Trên kênh POS, chuyển thanh toán VNPAY sang VietQR.")
    assert (
        f"6 đơn VNPAY đã quyết toán trong kỳ sẽ tốn ít hơn {vnd(saving, 'vi')} ({bps(88, 'vi')}"
        in vi
    )


@pytest.mark.parametrize(
    ("code", "expected"),
    [("CV66", True), ("CV55", True), ("CV46", False), ("CV64", False)],
)
def test_ac6_both_providers_of_a_cheaper_rail_need_five_settled_orders(
    code: str, expected: bool
) -> None:
    assert holds(code, "POS", "CHANGE_PROVIDER_CHEAPER_RAIL") is expected


def test_ac6_a_current_provider_with_four_settled_orders_is_kept_with_a_clause_that_says_so() -> (
    None
):
    v = verdict("CV46", "POS")
    assert str(v.chosen.rule) == "KEEP_NO_SUPPORTED_ALTERNATIVE"
    assert "CHEAPER_CURRENT_FEW" in v.chosen.clauses
    assert v.reason.en.startswith("Keep POS for now; the data supports no move.")
    assert (
        f"A contracted rail would cost {bps(88)} less on VNPAY payments, "
        "but VNPAY has only 4 settled orders, below the minimum of 5 needed to compare."
    ) in v.reason.en
    assert v.reason.vi.startswith("Tạm giữ kênh POS; dữ liệu chưa đủ cơ sở cho một thay đổi.")


def test_ac6_an_alternative_with_four_settled_orders_is_kept_with_a_clause_that_says_so() -> None:
    v = verdict("CV64", "POS")
    assert str(v.chosen.rule) == "KEEP_NO_SUPPORTED_ALTERNATIVE"
    assert "CHEAPER_ALTERNATIVE_FEW" in v.chosen.clauses
    assert (
        f"A contracted rail would cost {bps(88)} less on VNPAY payments, "
        "but no cheaper provider reaches the minimum of 5 settled orders needed to compare."
    ) in v.reason.en


@pytest.mark.parametrize(
    ("code", "saving_bps", "rule"),
    [("CS50", 50, "KEEP_SOUND"), ("CS51", 51, "CHANGE_PROVIDER_CHEAPER_RAIL")],
)
def test_ac4_the_saving_must_be_more_than_fifty_bps_of_the_amount_moved(
    code: str, saving_bps: int, rule: str
) -> None:
    moved = sum(100_000 for _ in range(5))
    saving = 5 * ((100_000 * saving_bps + 5000) // 10000)
    assert ratio_bps(saving, moved) == saving_bps
    assert chosen_rule(code, "POS") == rule


# --- the fewer exceptions -----------------------------------------------------


def test_ac10_fewer_exceptions_moves_the_payments_with_a_signed_fee_change() -> None:
    v = verdict("FW2", "POS")
    c = v.chosen
    owed = sum(a - (a * 88 + 5000) // 10000 for a in (90_000, 70_000))
    assert owed == 158_592
    assert str(c.rule) == "CHANGE_PROVIDER_FEWER_EXCEPTIONS"
    assert (c.provider, c.alternative, c.moved_providers) == ("VNPAY", "VIETQR", ())
    assert c.money_at_stake_vnd == owed  # p's owed money on the channel
    assert evidence(v, "ATTRIBUTABLE_EXCEPTIONS").count == 2
    assert evidence(v, "ATTRIBUTABLE_EXCEPTIONS").vnd == owed
    assert evidence(v, "ALTERNATIVE_SETTLED_ORDERS").count == 6
    assert evidence(v, "ALTERNATIVE_EXCEPTIONS").count == 0
    assert evidence(v, "FEE_CHANGE").vnd == -sum_pct(A6, 88)
    assert [str(x.rule) for x in v.candidates] == [
        "CHANGE_PROVIDER_FEWER_EXCEPTIONS",
        "CHANGE_PROVIDER_CHEAPER_RAIL",
        "KEEP_NO_SUPPORTED_ALTERNATIVE",
    ]
    assert v.decided_by_code is False


def test_ac36_the_fewer_exceptions_reason_with_its_clause_and_the_also_supported_suffix() -> None:
    v = verdict("FW2", "POS")
    text = v.reason.en
    lower = vnd(sum_pct(A6, 88))
    head = (
        "On POS, move VNPAY payments to VietQR. VNPAY has 2 provider-caused money exceptions on "
        "this channel; VietQR has none over 6 settled orders. Under the business's contracts the "
        "fees on "
        f"these orders would be {lower} lower. That buyers will pay with VietQR is an assumption."
    )
    assert text.startswith(head)
    owed_clause = f"{vnd(158_592)} of it is still owed."
    suffix = "The rules also support: move to a cheaper rail."
    assert text.index(head) < text.index(owed_clause) < text.index(suffix)
    assert text.endswith(suffix)
    vi = v.reason.vi
    assert f"sẽ thấp hơn {vnd(sum_pct(A6, 88), 'vi')}" in vi
    assert f"Trong đó {vnd(158_592, 'vi')} vẫn chưa được trả." in vi
    assert "Các quy tắc cũng ủng hộ:" in vi


@pytest.mark.parametrize(
    ("code", "expected"),
    [("FW2", True), ("FW1", False), ("FWQ", False), ("FWQ4", False)],
)
def test_ac4_the_fewer_exceptions_rule_needs_two_exceptions_and_a_clean_enough_alternative(
    code: str, expected: bool
) -> None:
    """FW1: one exception. FWQ: the alternative has an exception of its own on another channel.
    FWQ4: the alternative has only 4 settled orders."""
    assert holds(code, "POS", "CHANGE_PROVIDER_FEWER_EXCEPTIONS") is expected


def test_ac6_a_provider_with_few_settled_orders_is_never_named_in_a_cheaper_candidate() -> None:
    for code in ("CV46", "CV64", "FWQ4"):
        for cand in candidates_of(case(code), "POS"):
            if str(cand.rule) in (
                "CHANGE_PROVIDER_CHEAPER_RAIL",
                "CHANGE_PROVIDER_FEWER_EXCEPTIONS",
            ):
                raise AssertionError((code, cand))


def test_ac36_a_fee_change_of_plus_one_zero_and_minus_one_is_worded_by_direction() -> None:
    for code, change, en, vi in (
        ("PENHI", 1, "would be 1 ₫ higher.", "sẽ cao hơn 1 ₫"),
        ("PENLO", -1, "would be 1 ₫ lower.", "sẽ thấp hơn 1 ₫"),
        ("PENEQ", 0, "would be unchanged.", "sẽ không đổi"),
    ):
        v = verdict(code, "POS")
        assert str(v.chosen.rule) == "CHANGE_PROVIDER_FEWER_EXCEPTIONS", code
        assert evidence(v, "FEE_CHANGE").vnd == change, code
        assert en in v.reason.en, code
        assert vi in v.reason.vi, code


def test_ac36_the_fee_change_of_a_dearer_alternative_is_higher() -> None:
    v = verdict("FWH", "POS")
    assert str(v.chosen.rule) == "CHANGE_PROVIDER_FEWER_EXCEPTIONS"
    change = sum_pct(A6, 120) - sum_pct(A6, 88)
    assert change > 0
    assert evidence(v, "FEE_CHANGE").vnd == change
    assert f"would be {vnd(change)} higher." in v.reason.en
    assert f"sẽ cao hơn {vnd(change, 'vi')}" in v.reason.vi


def test_ac41_a_cheaper_or_fewer_verdict_has_an_sla_clause_only_when_the_terms_differ() -> None:
    same = verdict("FW2", "POS")  # VNPAY 1 day, VIETQR 1 day
    assert "payout term" not in same.reason.en
    differs = verdict("PENEQ", "POS")  # VIETQR 1 day, ALTPAY 2 days
    assert "The payout term goes from 1 to 2 business days." in differs.reason.en
    assert "Thời hạn trả tiền đổi từ 1 sang 2 ngày làm việc." in differs.reason.vi
    assert evidence(differs, "SLA_CURRENT").business_days == 1
    assert evidence(differs, "SLA_ALTERNATIVE").business_days == 2


# --- AC-25: rows in force, rows for an unknown rail ------------------------------------


def test_ac25_rows_in_force_on_a_day() -> None:
    from mra.core.recommend import rows_in_force

    scope = case("CDT").scope
    assert len(rows_in_force(scope, "GHN", date(2026, 10, 15))) == 1
    two = rows_in_force(scope, "GHN", CUTOFF)
    assert sorted(r.percent_bps for r in two) == [150, 200]
    assert rows_in_force(scope, "NO_SUCH_PROVIDER", CUTOFF) == ()
    ended = case("AR0").scope
    assert rows_in_force(ended, "VIETQR", CUTOFF) == ()
    assert len(rows_in_force(ended, "VIETQR", date(2026, 10, 31))) == 1


def test_ac25_an_alternative_with_no_row_or_two_rows_gives_no_cheaper_or_fewer_candidate() -> None:
    for code in ("AR0", "AR2"):
        found = rules_of(candidates_of(case(code), "POS"))
        assert "CHANGE_PROVIDER_CHEAPER_RAIL" not in found, code
        assert "CHANGE_PROVIDER_FEWER_EXCEPTIONS" not in found, code
    # The same shapes with one row in force: both rules hold.
    assert holds("FW2", "POS", "CHANGE_PROVIDER_FEWER_EXCEPTIONS")
    assert holds("CS51", "POS", "CHANGE_PROVIDER_CHEAPER_RAIL")


def test_ac25_the_row_for_an_unknown_card_rail_is_the_domestic_row_and_is_assumed() -> None:
    from mra.core.recommend import row_for_unknown_rail

    row, assumed = row_for_unknown_rail(case("CDC").scope, "ONEPAY", CUTOFF)
    assert row is not None and row.rail_code == "CARD_DOM" and row.percent_bps == 176
    assert assumed is True


def test_ac25_a_single_row_is_used_as_it_is_and_no_or_several_other_rows_give_none() -> None:
    from mra.core.recommend import row_for_unknown_rail

    row, assumed = row_for_unknown_rail(case("CD5").scope, "VIETQR", CUTOFF)
    assert row is not None and row.provider_code == "VIETQR" and not assumed
    row, assumed = row_for_unknown_rail(case("CDT").scope, "GHN", CUTOFF)
    assert row is None and not assumed  # two rows, neither international
    row, assumed = row_for_unknown_rail(case("AR0").scope, "VIETQR", CUTOFF)
    assert row is None and not assumed  # no row in force at the cut-off
    row, assumed = row_for_unknown_rail(case("CD5").scope, "NO_SUCH_PROVIDER", CUTOFF)
    assert row is None and not assumed


# --- cash on delivery, AC-6, AC-38, AC-39 -----------------------------------------


def test_ac6_a_pool_of_four_orders_due_gives_no_cod_rule_and_five_does() -> None:
    four = rules_of(candidates_of(case("CD4"), "WEB"))
    five = rules_of(candidates_of(case("CD5"), "WEB"))
    assert not four & COD_RULES
    assert "CHANGE_PROVIDER_COD_TO_PREPAID" in five
    # Each carrier has fewer than five settled orders in both pools.
    for code in ("CD4", "CD5"):
        _, sheet = case(code).sheet("WEB")
        assert all(p.provider_settled_orders < 5 for p in sheet.providers if p.method == "COD")


def test_ac6_the_cod_move_lists_every_carrier_whatever_its_volume() -> None:
    c = verdict("CD5", "WEB").chosen
    assert str(c.rule) == "CHANGE_PROVIDER_COD_TO_PREPAID"
    assert c.provider is None
    assert c.alternative == "VIETQR"
    assert c.moved_providers == ("GHN", "JNT")
    assert c.add_method is None


def test_ac6_a_single_carrier_is_not_gated_by_its_own_volume() -> None:
    c = verdict("CD1", "WEB").chosen
    assert str(c.rule) == "CHANGE_PROVIDER_COD_TO_PREPAID"
    assert c.moved_providers == ("GHN",)
    _, sheet = case("CD1").sheet("WEB")
    assert next(p for p in sheet.providers if p.provider == "GHN").provider_settled_orders == 4


def test_ac6_a_cod_alternative_with_few_settled_orders_is_never_chosen() -> None:
    """VNPAY is cheaper than MoMo but has only 4 settled orders: the move goes to MoMo."""
    v = verdict("CDN", "WEB")
    assert str(v.chosen.rule) == "CHANGE_PROVIDER_COD_TO_PREPAID"
    assert v.chosen.alternative == "MOMO"


def test_ac10_the_cod_move_is_re_priced_by_hand() -> None:
    v = verdict("CD5", "WEB")
    ghn_paid, ghn_unremitted, jnt_paid = cod_amounts(2, 1, 2)
    priced = ghn_paid + jnt_paid  # the settled COD orders
    current = sum(cod_fee(a) for a in priced)
    assert current == sum_pct(priced, 150) + 4 * 11_000
    c = v.chosen
    assert c.money_at_stake_vnd == net_of_cod(ghn_unremitted[0])
    assert evidence(v, "COD_PRICED").count == 4
    assert evidence(v, "COD_NOT_PRICED").count == 0
    assert (
        evidence(v, "CURRENT_CONTRACT_COST").vnd,
        evidence(v, "CURRENT_CONTRACT_COST").count,
    ) == (current, 4)
    assert evidence(v, "ALTERNATIVE_CONTRACT_COST").vnd == 0
    assert evidence(v, "FEE_CHANGE").vnd == -current
    assert evidence(v, "ALTERNATIVE_SETTLED_ORDERS").count == 5
    assert evidence(v, "ALTERNATIVE_CONTRACT_COST").labels == ()
    assert evidence(v, "FEE_CHANGE").labels == ()


def test_ac10_the_delivery_cost_is_unchanged_so_a_move_saves_the_fixed_fee_of_each_order() -> None:
    """COD to MoMo: 150 bps is paid again on the same payable; what is avoided is the 11,000."""
    v = verdict("CDN", "WEB")
    assert v.chosen.alternative == "MOMO"
    assert evidence(v, "COD_PRICED").count == 4
    assert evidence(v, "FEE_CHANGE").vnd == -4 * 11_000


def test_the_cod_evidence_of_a_move() -> None:
    v = verdict("CD5", "WEB")
    ghn_paid, ghn_unremitted, jnt_paid = cod_amounts(2, 1, 2)
    gross = sum(ghn_paid + ghn_unremitted + jnt_paid)
    assert evidence(v, "COD_SHARE").bps == ratio_bps(gross, gross + 500_000)
    assert evidence(v, "COD_SHARE").ratio == (gross, gross + 500_000)
    assert evidence(v, "COD_SAMPLE").count == 5
    assert evidence(v, "COD_PAID_LATE").count == 0
    assert evidence(v, "COD_UNREMITTED").count == 1
    assert evidence(v, "COD_OWED").vnd == net_of_cod(ghn_unremitted[0])
    assert evidence(v, "SETTLED_ORDERS").count == 9


def test_the_channel_evidence_comes_first_and_in_the_order_of_the_design() -> None:
    v = verdict("CD5", "WEB")
    codes = [str(f.code) for f in v.chosen.evidence]
    assert tuple(codes[: len(CHANNEL_EVIDENCE)]) == CHANNEL_EVIDENCE
    assert len(codes) == len(set(codes))
    assert codes[-1] == "BUYER_ACCEPTANCE" or "BUYER_ACCEPTANCE" in codes
    keep = [str(f.code) for f in verdict("SND", "POS").chosen.evidence]
    assert tuple(keep) == CHANNEL_EVIDENCE  # a keep has no extra figure and no buyer acceptance
    assert all(str(f.status) == "CONTRACT" for f in verdict("SND", "POS").chosen.evidence)


def test_ac36_the_cod_reason_is_the_head_and_the_clauses_whose_conditions_hold() -> None:
    v = verdict("CD5", "WEB")
    ghn_paid, ghn_unremitted, jnt_paid = cod_amounts(2, 1, 2)
    gross = sum(ghn_paid + ghn_unremitted + jnt_paid)
    share = bps(share_bps(gross, gross + 500_000))
    current = sum(cod_fee(a) for a in ghn_paid + jnt_paid)
    head = (
        "On Website, offer cash-on-delivery buyers VietQR, which this channel already takes. "
        f"Cash on delivery is {share} of the channel's gross sales. A carrier holding COD money is "
        "not a licensed payment intermediary, so that money is protected only by its contract. "
        "That buyers will pay before delivery is an assumption."
    )
    unremitted = (
        f"1 COD order is past due and not remitted ({vnd(net_of_cod(ghn_unremitted[0]))} owed)."
    )
    fees = (
        f"Under the business's contracts, this period's 4 priced COD orders would have cost "
        f"{vnd(current)} "
        "less on VietQR: the carrier's COD fee is avoided and delivery cost is unchanged."
    )
    text = v.reason.en
    assert text.startswith(head)
    assert text.index(head) < text.index(unremitted) < text.index(fees)
    assert "arrived after the contract date" not in text  # no COD remittance came late
    assert "could not be priced" not in text
    assert "domestic card rate" not in text
    assert "The rules also support" not in text
    vi = v.reason.vi
    assert vi.startswith(
        "Trên kênh Website, mời khách đang trả tiền khi nhận hàng chuyển sang VietQR, "
        "phương thức kênh đã dùng."
    )
    assert f"có phí thấp hơn {vnd(current, 'vi')} nếu trả qua VietQR" in vi


# The prepaid provider the move goes to: the cost on the priced orders, then the record, then the
# payout term, then the code.


@pytest.mark.parametrize(
    ("code", "alternative", "why"),
    [
        ("CAC", "VIETQR", "cost first: VietQR costs 0 although MoMo has the cleaner record"),
        ("CAR", "ALTPAY", "equal cost: the lower not-right rate wins over the shorter term"),
        ("CAS", "VIETQR", "equal cost and record: the shorter payout term"),
        ("CAK", "ALPHA", "everything equal: the code, in code-point order"),
    ],
)
def test_the_cod_alternative_is_chosen_by_cost_then_record_then_term_then_code(
    code: str, alternative: str, why: str
) -> None:
    c = verdict(code, "WEB").chosen
    assert str(c.rule) == "CHANGE_PROVIDER_COD_TO_PREPAID", why
    assert c.alternative == alternative, why


def test_the_not_right_rate_of_the_alternative_is_kept_as_a_pair() -> None:
    assert verdict("CAR", "WEB").chosen.alt_not_right == (0, 5)  # ALTPAY: 5 due, none not right
    assert verdict("CAR", "WEB").chosen.alt_sla == 2
    assert verdict("CAS", "WEB").chosen.alt_sla == 1


def test_ac38_a_cod_move_to_a_card_provider_carries_the_assumed_rail_everywhere() -> None:
    v = verdict("CDC", "WEB")
    c = v.chosen
    assert str(c.rule) == "CHANGE_PROVIDER_COD_TO_PREPAID" and c.alternative == "ONEPAY"
    ghn_paid, _, jnt_paid = cod_amounts(2, 1, 2)
    priced = ghn_paid + jnt_paid
    current = sum(cod_fee(a) for a in priced)
    alternative = sum_pct(priced, 176)  # the domestic row: 176 bps, no fixed fee
    assert evidence(v, "CURRENT_CONTRACT_COST").vnd == current
    assert evidence(v, "ALTERNATIVE_CONTRACT_COST").vnd == alternative
    assert evidence(v, "FEE_CHANGE").vnd == alternative - current
    assert "ASSUMED_CARD_RAIL" not in {str(x) for x in evidence(v, "CURRENT_CONTRACT_COST").labels}
    for code in ("ALTERNATIVE_CONTRACT_COST", "FEE_CHANGE"):
        assert "ASSUMED_CARD_RAIL" in {str(x) for x in evidence(v, code).labels}, code
    assert (
        "OnePay is priced at its domestic card rate; whether buyers' cards are domestic is assumed."
    ) in v.reason.en
    assert "Phí OnePay được tính theo mức thẻ nội địa" in v.reason.vi
    card = block_of(v, "EcomPay", "CARD")
    assert str(figure(card, "VPBANK_FEES").status) == "ASSUMPTION"
    assert "ASSUMED_CARD_RAIL" in {str(x) for x in figure(card, "TOP_CHOICE_COST").labels}


def test_ac38_a_move_to_a_single_row_provider_carries_none_of_it() -> None:
    v = verdict("CD5", "WEB")
    assert "domestic card rate" not in v.reason.en
    for f in v.chosen.evidence:
        assert "ASSUMED_CARD_RAIL" not in {str(x) for x in f.labels}, f.code


def test_ac36_a_cod_fee_clause_with_no_change_says_the_same() -> None:
    v = verdict("CDF", "WEB")  # the carrier charges nothing, and VIETQR charges nothing
    assert str(v.chosen.rule) == "CHANGE_PROVIDER_COD_TO_PREPAID"
    assert evidence(v, "COD_PRICED").count == 4
    assert evidence(v, "CURRENT_CONTRACT_COST").vnd == 0
    assert evidence(v, "FEE_CHANGE").vnd == 0
    text = v.reason.en
    assert "this period's 4 priced COD orders would have cost the same on VietQR" in text
    assert "would have cost unchanged" not in text
    assert "would have cost 0 ₫" not in text


def test_ac39_carrier_orders_with_two_rows_in_force_are_left_out_and_counted() -> None:
    v = verdict("CDT", "WEB")
    assert str(v.chosen.rule) == "CHANGE_PROVIDER_COD_TO_PREPAID"
    _, _, jnt_paid = cod_amounts(2, 1, 2)
    current = sum(cod_fee(a) for a in jnt_paid)  # only JNT's orders are priced
    assert evidence(v, "COD_NOT_PRICED").count == 2  # GHN's two settled orders
    assert evidence(v, "COD_PRICED").count == 2
    assert evidence(v, "CURRENT_CONTRACT_COST").vnd == current
    assert evidence(v, "FEE_CHANGE").vnd == -current
    text = v.reason.en
    assert (
        "2 COD orders could not be priced because their carrier's contract in force is missing "
        "or ambiguous; they are left out of this comparison."
    ) in text
    assert "this period's 2 priced COD orders would have cost" in text
    assert "COD_NOT_PRICED" in v.chosen.clauses


def test_ac39_with_no_carrier_priced_the_fee_clause_is_absent_and_the_record_chooses() -> None:
    v = verdict("CDZ", "WEB")
    assert str(v.chosen.rule) == "CHANGE_PROVIDER_COD_TO_PREPAID"
    assert evidence(v, "COD_PRICED").count == 0
    assert evidence(v, "COD_NOT_PRICED").count == 4
    assert "priced COD orders would have cost" not in v.reason.en
    assert "4 COD orders could not be priced" in v.reason.en
    # Every eligible provider costs 0 on no order: VietQR has an exception, AltPay does not.
    assert v.chosen.alternative == "ALTPAY"


# --- add payment at checkout (AC-41, AC-43) ----------------------------------------


def test_the_add_prepaid_rule_names_the_method_and_no_provider() -> None:
    v = verdict("AP1", "WEB")
    c = v.chosen
    assert str(c.rule) == "ADD_PREPAID_AT_CHECKOUT"
    assert str(c.add_method) == "PREPAID_AT_CHECKOUT"
    assert c.provider is None and c.alternative is None and c.moved_providers == ()
    _, unremitted, _ = cod_amounts(4, 1, 0)
    assert c.money_at_stake_vnd == net_of_cod(unremitted[0]) == 87_500
    assert str(c.rule) in {"ADD_PREPAID_AT_CHECKOUT"} and not rules_of(v.candidates) & {
        "CHANGE_PROVIDER_COD_TO_PREPAID"
    }


def test_ac41_a_channel_with_no_prepaid_method_is_told_to_add_payment_at_checkout() -> None:
    v = verdict("AP1", "WEB")
    ghn_paid, ghn_unremitted, _ = cod_amounts(4, 1, 0)
    gross = sum(ghn_paid + ghn_unremitted)
    head = (
        "On Website, add payment at checkout. "
        f"Cash on delivery is {bps(share_bps(gross, gross))} of the channel's gross sales. "
        "A carrier holding COD money is not a licensed payment intermediary. "
        "That buyers will pay before delivery is an assumption."
    )
    assert v.reason.en.startswith(head)
    assert "make paying at checkout the default" not in v.reason.en
    assert v.reason.vi.startswith("Trên kênh Website, thêm thanh toán khi đặt hàng.")


def test_ac43_prepaid_methods_with_too_few_settled_orders_get_the_too_few_head() -> None:
    v = verdict("AP3", "WEB")  # MoMo takes the channel with 3 settled orders in all
    assert str(v.chosen.rule) == "ADD_PREPAID_AT_CHECKOUT"
    text = v.reason.en
    assert text.startswith(
        "On Website, make paying at checkout the default for buyers who now pay cash on delivery."
    )
    assert (
        "The prepaid methods this channel already takes have too few settled orders to compare "
        "(each below the minimum of 5, across all the business's channels)."
    ) in text
    assert "add payment at checkout" not in text.lower()
    assert "None of the prepaid methods" not in text
    assert (
        "(mỗi phương thức dưới mức tối thiểu 5 đơn, tính trên tất cả các kênh của doanh nghiệp)"
        in v.reason.vi
    )


def test_ac43_a_prepaid_method_with_no_settled_order_on_the_channel_gets_the_neutral_head() -> None:
    """MoMo takes Website with a payment that was never paid out and has 8 settled orders on POS."""
    v = verdict("AP2", "WEB")
    assert str(v.chosen.rule) == "ADD_PREPAID_AT_CHECKOUT"
    text = v.reason.en
    assert text.startswith(
        "On Website, make paying at checkout the default for buyers who now pay cash on delivery."
    )
    assert (
        "None of the prepaid methods this channel already takes can be compared on the "
        "contracts and orders of the business."
    ) in text
    assert "too few settled orders" not in text
    assert "add payment at checkout" not in text.lower()
    assert "Chưa so sánh được phương thức trả trước nào kênh đang nhận" in v.reason.vi


def test_the_unremitted_cod_clause_follows_the_head_of_an_add_prepaid_reason() -> None:
    v = verdict("AP1", "WEB")
    _, unremitted, _ = cod_amounts(4, 1, 0)
    clause = f"1 COD order is past due and not remitted ({vnd(net_of_cod(unremitted[0]))} owed)."
    assert clause in v.reason.en


# --- the keep rules and their clauses ------------------------------------------------


def test_ac36_keep_sound_in_both_languages() -> None:
    v = verdict("SND", "POS")
    assert str(v.chosen.rule) == "KEEP_SOUND"
    assert v.candidates == (v.chosen,)
    assert v.reason.en == (
        "Keep POS. Over 6 settled orders there is no provider-caused money exception, 6 of the "
        "6 orders due for payout were paid on time, and no contracted rail of the same kind "
        f"would have cost more than {bps(50)} less."
    )
    assert v.reason.vi == (
        "Giữ kênh POS. Trên 6 đơn đã quyết toán, không có sai lệch tiền do nhà cung cấp, 6 trên 6 "
        "đơn đến hạn chi trả được trả đúng hạn, và không có kênh thanh toán cùng loại "
        "đã ký hợp đồng "
        f"nào rẻ hơn quá {bps(50, 'vi')}."
    )
    assert v.chosen.money_at_stake_vnd == 0 and v.chosen.clauses == ()


def test_ac36_keep_with_an_exception_and_a_late_payout_has_both_clauses() -> None:
    v = verdict("KEX", "POS")
    assert str(v.chosen.rule) == "KEEP_NO_SUPPORTED_ALTERNATIVE"
    text = v.reason.en
    assert text.startswith("Keep POS for now; the data supports no move.")
    exceptions = f"It has 1 provider-caused money exception ({vnd(75_000)} owed)."
    late = f"6 of the 7 orders due for payout were paid on time, below the minimum of {bps(9_500)}."
    assert text.index("Keep POS for now") < text.index(exceptions) < text.index(late)
    assert set(v.chosen.clauses) == {"EXCEPTIONS", "LATE"}
    assert "It has 0 " not in text  # no clause for a count of zero


def test_ac36_a_keep_no_supported_alternative_always_has_a_clause() -> None:
    for code in ("KEX", "CV46", "CV64"):
        assert verdict(code, "POS").chosen.clauses, code


# --- the reference QR (AC-41) -------------------------------------------------


def test_the_reference_qr_verdict_of_two_part_paid_orders() -> None:
    v = verdict("RQ", "POS")
    c = v.chosen
    assert str(c.rule) == "ADD_ORDER_REFERENCE_QR"
    assert str(c.add_method) == "DYNAMIC_QR_PER_ORDER"
    assert c.money_at_stake_vnd == 120_000
    text = v.reason.en
    assert text.startswith(
        "On POS, add a QR code per order that fixes the amount and the order reference. "
        "That buyers will use it is an assumption."
    )
    assert "This period 2 orders were paid in part." in text
    assert "without an order code" not in text  # no clause for a count of 0 (AC-41)
    assert "120,000" not in text  # the amount is not quoted in the reason
    assert set(c.clauses) == {"SHORT"}
    assert "Trong kỳ có 2 đơn được trả thiếu." in v.reason.vi
    assert evidence(v, "SHORT_ORDERS").count == 2 and evidence(v, "UNAPPLIED_ORDERS").count == 0


def test_a_transfer_without_an_order_code_is_named_as_the_cause_is() -> None:
    sheet = changed_sheet("SND", "POS", unapplied_orders=2, short_orders=0, reference_vnd=0)
    cand = next(
        c
        for c in candidates_of(case("SND"), "POS", sheet=sheet)
        if str(c.rule).endswith("REFERENCE_QR")
    )
    assert cand.clauses == ("UNAPPLIED",)
    said = PHRASES["UNAPPLIED"]
    assert said.vi == "Trong kỳ có {n} khoản chuyển khoản không ghi mã đơn."
    assert said.en == "This period {n} transfer{n_s} came without an order code."


def test_a_single_part_paid_order_is_not_a_pattern() -> None:
    assert not holds("RQ1", "POS", "ADD_ORDER_REFERENCE_QR")


# --- DROP ---------------------------------------------------------------------------


def test_ac36_the_drop_verdict_of_a_small_channel_with_money_not_right() -> None:
    v = verdict("DRP", "SHOPEE")
    assert str(v.chosen.rule) == "DROP_SMALL_AND_COSTLY"
    assert v.blocks == ()
    fs, sheet = case("DRP").sheet("SHOPEE")
    assert sheet.share_bps == ratio_bps(800_000, 10_800_000) == 741
    assert v.chosen.money_at_stake_vnd == sheet.totals.earned.total_vnd
    tdr = sheet.measures.total_deduction_rate.bps
    assert v.reason.en.startswith(
        f"Consider dropping Shopee. It brings {bps(741)} of the business's gross sales; {bps(tdr)} "
        f"of its "
        "gross is deducted and 3 of its 8 due orders have money that is not right."
    )
    assert v.reason.vi.startswith("Cân nhắc dừng kênh Shopee. Kênh chỉ chiếm")
    assert evidence(v, "SHARE_OF_GROSS_SALES").bps == 741
    assert evidence(v, "MONEY_NOT_RIGHT_RATE").ratio == (3, 8)
    assert evidence(v, "MONEY_NOT_RIGHT_RATE").bps == 3750
    assert str(verdict("DRP", "POS").chosen.rule) != "DROP_SMALL_AND_COSTLY"


# --- the precedence and the tie-break (AC-7, AC-17) -----------------------------------


def make(rule: str, **kw: Any) -> Any:
    from mra.core.recommend import Candidate, Rule

    return Candidate(rule=Rule(rule), channel="POS", **kw)


def choose(cands: list[Any], r: Any = None) -> tuple[Any, bool]:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS
    from mra.core.recommend import choose as choose_

    chosen: tuple[Any, bool] = choose_(cands, r or DEFAULT_RECOMMEND_PARAMS)
    return chosen


def test_ac7_choose_returns_the_first_rule_of_the_precedence_among_those_given() -> None:
    cands = [make(rule) for rule in PRECEDENCE]
    for first in range(len(PRECEDENCE)):
        chosen, by_code = choose(cands[first:])
        assert str(chosen.rule) == PRECEDENCE[first]
        assert by_code is False


def test_ac7_the_order_of_the_given_candidates_does_not_matter() -> None:
    cands = [make(rule) for rule in PRECEDENCE]
    rng = random.Random(7)
    for _ in range(25):
        rng.shuffle(cands)
        subset = cands[: rng.randint(1, len(cands))]
        expected = min(subset, key=lambda c: PRECEDENCE.index(str(c.rule)))
        assert choose(subset)[0] == expected
        assert choose(list(reversed(subset)))[0] == expected


def test_ac7_a_permuted_precedence_parameter_permutes_the_result() -> None:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS

    given = DEFAULT_RECOMMEND_PARAMS.verdict_rule_precedence.value
    cands = [make(rule) for rule in PRECEDENCE]
    reverse = recommend_params(verdict_rule_precedence=tuple(reversed(given)))
    assert str(choose(cands, reverse)[0].rule) == "KEEP_NO_SUPPORTED_ALTERNATIVE"
    assert str(choose(cands[:3], reverse)[0].rule) == "CHANGE_PROVIDER_COD_TO_PREPAID"
    rotated = recommend_params(verdict_rule_precedence=(*given[3:], *given[:3]))
    assert str(choose(cands, rotated)[0].rule) == PRECEDENCE[3]


def test_ac17_within_a_rule_the_larger_stake_wins() -> None:
    small = make(
        "CHANGE_PROVIDER_CHEAPER_RAIL", provider="A", alternative="B", money_at_stake_vnd=100
    )
    large = make(
        "CHANGE_PROVIDER_CHEAPER_RAIL", provider="C", alternative="D", money_at_stake_vnd=200
    )
    for order in ([small, large], [large, small]):
        chosen, by_code = choose(order)
        assert chosen == large and by_code is False


def tied(**kw: Any) -> Any:
    base: dict[str, Any] = {
        "provider": "P",
        "alternative": "Q",
        "money_at_stake_vnd": 100,
        "alt_not_right": (1, 3),
        "alt_sla": 1,
    }
    return make("CHANGE_PROVIDER_FEWER_EXCEPTIONS", **{**base, **kw})


def test_ac17_with_equal_stakes_the_lower_not_right_rate_wins_compared_exactly() -> None:
    worse = tied(provider="A", alt_not_right=(1, 3))  # 0.33333...
    better = tied(provider="B", alt_not_right=(3_333, 10_000))  # 0.3333, lower by 1/30000
    for order in ([worse, better], [better, worse]):
        chosen, by_code = choose(order)
        assert chosen == better and by_code is False
    clear = tied(provider="C", alt_not_right=(0, 7))
    assert choose([worse, clear])[0] == clear


def test_ac17_equal_rates_written_differently_tie_and_the_shorter_term_decides() -> None:
    slow = tied(provider="A", alt_not_right=(1, 3), alt_sla=5)
    quick = tied(provider="B", alt_not_right=(2, 6), alt_sla=2)
    for order in ([slow, quick], [quick, slow]):
        chosen, by_code = choose(order)
        assert chosen == quick and by_code is False


def test_ac17_the_codes_decide_last_and_say_so() -> None:
    a = tied(provider="ABE", alternative="Z")
    b = tied(provider="ZED", alternative="A")
    for order in ([a, b], [b, a]):
        chosen, by_code = choose(order)
        assert chosen == a and by_code is True
    same_provider_x = tied(provider="P", alternative="X")
    same_provider_y = tied(provider="P", alternative="Y")
    for order in ([same_provider_y, same_provider_x], [same_provider_x, same_provider_y]):
        chosen, by_code = choose(order)
        assert chosen == same_provider_x and by_code is True


def test_ac17_the_codes_are_compared_in_code_point_order() -> None:
    upper = tied(provider="Z")
    lower = tied(provider="a")
    chosen, by_code = choose([lower, upper])
    assert chosen == upper and by_code is True


def test_ac17_a_single_candidate_or_candidates_of_different_rules_are_not_decided_by_code() -> None:
    only = tied()
    assert choose([only]) == (only, False)
    cheaper = make("CHANGE_PROVIDER_CHEAPER_RAIL", provider="A", alternative="B")
    assert choose([cheaper, tied()]) == (tied(), False)


def test_ac17_no_verdict_of_the_invented_merchants_is_decided_by_code() -> None:
    for code in reco_world().merchant_ids():
        rec = case(str(code).removeprefix("MCH-")).recommend()
        assert all(v.decided_by_code is False for v in rec.verdicts), code


# --- recommend: one verdict per listed channel (AC-1, AC-22, AC-37) ----------------------


def listed(code: str) -> list[str]:
    scope = case(code).scope
    return sorted(set(scope.merchant.channels) | {o.channel_code for o in scope.orders.values()})


def test_ac1_every_merchant_of_the_world_has_one_verdict_per_listed_channel() -> None:
    from mra.core.recommend import RULE_KIND

    for mid in reco_world().merchant_ids():
        code = str(mid).removeprefix("MCH-")
        rec = case(code).recommend()
        assert [v.channel for v in rec.verdicts] == listed(code), code
        assert str(rec.merchant_id) == str(mid)
        for v in rec.verdicts:
            assert str(RULE_KIND[v.chosen.rule]) == KINDS[str(v.chosen.rule)]
            assert v.chosen in v.candidates
            held = [str(c.rule) for c in v.candidates]
            assert held == sorted(held, key=PRECEDENCE.index), (code, v.channel)
            assert str(v.chosen.rule) == held[0], (code, v.channel)
            assert v.reason.en and v.reason.vi
        assert rec.merchant_verdicts == ()  # no owner top-up and no other credit


def test_ac1_a_verdict_with_blocks_is_a_keep_a_change_or_an_add_only() -> None:
    for mid in reco_world().merchant_ids():
        rec = case(str(mid).removeprefix("MCH-")).recommend()
        for v in rec.verdicts:
            kind = KINDS[str(v.chosen.rule)]
            if kind in ("DROP", "NOT_ENOUGH_DATA"):
                assert v.blocks == ()
            elif kind != "KEEP" or v.channel:
                assert isinstance(v.blocks, tuple)


def test_ac22_a_cod_move_puts_the_moved_orders_in_the_block_of_the_alternatives_type_only() -> None:
    v = verdict("CDQ", "WEB")
    assert str(v.chosen.rule) == "CHANGE_PROVIDER_COD_TO_PREPAID"
    covers = [str(b.covers) for b in v.blocks]
    assert sorted(covers) == ["QR_GATEWAY", "VIETQR"]  # no block for COD
    settled = case("CDQ").m.by_channel["WEB"].settled_orders
    counts = {str(b.covers): block_orders(b) for b in v.blocks}
    assert counts == {"QR_GATEWAY": 6, "VIETQR": 6 + 4}  # 6 own and 4 settled COD orders moved
    assert sum(counts.values()) == settled == 16


def block_orders(block: Any) -> int:
    priced = figure(block, "TOP_CHOICE_COST")
    unpriced = figure(block, "VPBANK_NOT_PRICED")
    return (priced.count if priced and priced.count else 0) + (
        unpriced.count if unpriced and unpriced.count else 0
    )


def test_ac22_not_enough_data_drop_and_merchant_verdicts_have_no_block() -> None:
    assert verdict("NE4", "POS").blocks == ()
    assert verdict("DRP", "SHOPEE").blocks == ()
    rec = mini_recommendation("MCH-B")
    assert rec.merchant_verdicts
    assert all(v.blocks == () for v in rec.merchant_verdicts)


def test_ac22_the_first_block_is_what_the_api_calls_the_block_of_the_verdict() -> None:
    v = verdict("CV66", "POS")
    assert v.blocks  # the API's `vpbank` is the first of `vpbankBlocks`: there is a first one
    keys = [(b.service, str(b.fit), str(b.covers)) for b in v.blocks]
    assert keys == sorted(keys)


def mini_recommendation(name: str) -> Any:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS
    from mra.core.recommend import recommend
    from mra.core.vpbank import packaged_reference

    scope, run = mini_scope(name), mini_run(name)
    return recommend(
        scope,
        run,
        merchant_measures(scope, run, P),
        run_identity(mini_dataset().manifest_digest, P),
        packaged_reference(),
        P,
        DEFAULT_RECOMMEND_PARAMS,
    )


def test_ac37_a_complete_recommendation_passes_the_check() -> None:
    from mra.core.recommend import check_complete

    rec = case("NE0").recommend()
    check_complete(rec, ["POS", "WEB"])
    check_complete(rec, ["WEB", "POS"])  # the order of the listed channels is not the point


def test_ac37_a_missing_channel_raises() -> None:
    from mra.core.recommend import IncompleteRecommendation, check_complete

    rec = case("NE0").recommend()
    short = dataclasses.replace(rec, verdicts=rec.verdicts[:1])
    with pytest.raises(IncompleteRecommendation):
        check_complete(short, ["POS", "WEB"])
    with pytest.raises(IncompleteRecommendation):
        check_complete(dataclasses.replace(rec, verdicts=()), ["POS", "WEB"])


def test_ac37_an_extra_channel_raises() -> None:
    from mra.core.recommend import IncompleteRecommendation, check_complete

    rec = case("NE0").recommend()
    with pytest.raises(IncompleteRecommendation):
        check_complete(rec, ["POS"])  # WEB is not listed
    extra = dataclasses.replace(rec.verdicts[0], channel="NOT_A_CHANNEL")
    with pytest.raises(IncompleteRecommendation):
        check_complete(dataclasses.replace(rec, verdicts=(*rec.verdicts, extra)), ["POS", "WEB"])


def test_ac37_two_verdicts_for_one_channel_raise() -> None:
    from mra.core.recommend import IncompleteRecommendation, check_complete

    rec = case("NE0").recommend()
    twice = dataclasses.replace(rec, verdicts=(*rec.verdicts, rec.verdicts[0]))
    with pytest.raises(IncompleteRecommendation):
        check_complete(twice, ["POS", "WEB"])


# --- the merchant-level rule --------------------------------------------------------


def test_the_separate_account_rule_on_owner_top_ups_and_other_credits() -> None:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS
    from mra.core.recommend import merchant_candidates

    fs = fact_sheet_mini("MCH-B")
    assert fs.credits.owner_topups_vnd == 5_000_000
    found = merchant_candidates(fs, DEFAULT_RECOMMEND_PARAMS)
    assert [str(c.rule) for c in found] == ["ADD_SEPARATE_BUSINESS_ACCOUNT"]
    cand = found[0]
    assert cand.channel == "ALL" and str(cand.add_method) == "SEPARATE_BUSINESS_ACCOUNT"
    assert cand.provider is None and cand.alternative is None
    assert evidence_of(cand, "OWNER_TOPUPS").vnd == 5_000_000
    assert evidence_of(cand, "OTHER_UNEXPLAINED_CREDITS").vnd == fs.credits.other_credits_vnd
    assert [str(f.code) for f in cand.evidence] == ["OWNER_TOPUPS", "OTHER_UNEXPLAINED_CREDITS"]


@pytest.mark.parametrize(
    ("topups", "other", "interest", "expected"),
    [
        (0, 0, 0, False),
        (0, 0, 9_000_000, False),
        (1, 0, 0, True),
        (0, 1, 0, True),
        (400, 600, 0, True),
    ],
)
def test_the_separate_account_rule_needs_a_credit_and_ignores_bank_interest(
    topups: int, other: int, interest: int, expected: bool
) -> None:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS
    from mra.core.recommend import merchant_candidates

    fs = dataclasses.replace(
        fact_sheet_mini("MCH-A"),
        credits=Credits(0, 0, 0, interest, topups, other),
    )
    assert bool(merchant_candidates(fs, DEFAULT_RECOMMEND_PARAMS)) is expected


def test_the_separate_account_threshold_is_a_parameter() -> None:
    from mra.core.recommend import merchant_candidates

    fs = fact_sheet_mini("MCH-B")
    assert merchant_candidates(fs, recommend_params(add_account_min_vnd=5_000_000))
    assert not merchant_candidates(fs, recommend_params(add_account_min_vnd=5_000_001))


def test_the_separate_account_verdict_is_merchant_level_with_its_reason() -> None:
    rec = mini_recommendation("MCH-B")
    assert [(v.channel, str(v.chosen.rule)) for v in rec.merchant_verdicts] == [
        ("ALL", "ADD_SEPARATE_BUSINESS_ACCOUNT")
    ]
    assert all(v.channel != "ALL" for v in rec.verdicts)
    v = rec.merchant_verdicts[0]
    assert v.candidates == (v.chosen,) and v.blocks == ()
    # Changed (demo wording): MCH-B has no other credits, so the reason leaves out a clause about
    # nothing ("0 ₫ in other credits of unclear origin")
    assert v.chosen.evidence[1].vnd == 0
    assert v.reason.en == (
        "Open a separate account for the business. This period the sales account received "
        f"{vnd(5_000_000)} in owner top-ups; keeping them apart makes sales easier to reconcile "
        "and to verify."
    )
    assert v.reason.vi == (
        "Mở tài khoản riêng cho hoạt động kinh doanh. Trong kỳ, tài khoản nhận tiền bán hàng có "
        f"{vnd(5_000_000, 'vi')} tiền chủ nạp vào; tách riêng giúp đối soát và xác minh doanh thu "
        "dễ hơn."
    )
    assert mini_recommendation("MCH-A").merchant_verdicts == ()  # interest only


@pytest.mark.parametrize(
    ("key", "present", "absent"),
    [
        ("ADD_SEPARATE_BUSINESS_ACCOUNT", ("1 ₫ in owner top-ups", "2 ₫ in other"), ()),
        ("ADD_SEPARATE_BUSINESS_ACCOUNT_TOPUPS", ("1 ₫ in owner top-ups",), ("other", "2 ₫")),
        ("ADD_SEPARATE_BUSINESS_ACCOUNT_OTHER", ("2 ₫ in credits of unclear origin",), ("top-up",)),
    ],
)
def test_the_separate_account_reason_names_only_the_amounts_it_has(
    key: str, present: tuple[str, ...], absent: tuple[str, ...]
) -> None:
    text = render(key, lambda lang: {"topups": vnd(1, lang), "other": vnd(2, lang)})
    for part in present:
        assert part in text.en
    for part in absent:
        assert part not in text.en
    assert ("1 ₫" in text.vi) == ("1 ₫" in text.en) and ("2 ₫" in text.vi) == ("2 ₫" in text.en)


# --- determinism, the input hash, the time stamp (AC-8, AC-9) ---------------------------


@pytest.mark.parametrize("code", ["CD5", "CV66", "CDQ", "FW2", "BO"])
def test_ac8_reversing_the_inputs_gives_an_equal_recommendation(code: str) -> None:
    from mra.core.measures import merchant_measures as measures_of
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS
    from mra.core.recommend import recommend
    from mra.core.vpbank import packaged_reference

    c = case(code)
    rev = reversed_scope(c.scope)
    assert list(rev.orders) == list(reversed(list(c.scope.orders)))  # the fixture really reverses
    run = run_merchant(rev, P)
    got = recommend(
        rev,
        run,
        measures_of(rev, run, P),
        c.run_id,
        packaged_reference(),
        P,
        DEFAULT_RECOMMEND_PARAMS,
    )
    assert got == c.recommend()


@pytest.mark.parametrize("code", ["CD5", "CV66"])
def test_ac8_the_pipeline_result_does_not_depend_on_the_order_of_the_inputs(code: str) -> None:
    c = case(code)
    run = run_merchant(reversed_scope(c.scope), P)
    assert dict(run.assessments) == dict(c.run.assessments)


def test_ac9_two_builds_are_equal_and_the_time_stamp_is_the_cutoff_day_end() -> None:
    first, second = case("CD5").recommend(), case("CD5").recommend()
    assert first == second
    assert first.as_of == datetime(2026, 12, 2, 23, 59, 59, tzinfo=PACKAGE_TZ)
    assert first.as_of.isoformat() == "2026-12-02T23:59:59+07:00"


def test_ac9_the_input_hash_follows_its_inputs() -> None:
    from mra.core.vpbank import load_vpbank_reference
    from tests.core.recommend_support import reference_bytes

    c = case("CD5")
    rec = c.recommend()
    assert re.fullmatch(r"[0-9a-f]{64}", rec.input_hash)
    assert c.recommend().input_hash == rec.input_hash
    # the run id
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS
    from mra.core.recommend import recommend
    from mra.core.vpbank import packaged_reference

    other_run = recommend(
        c.scope, c.run, c.m, "another-run-id", packaged_reference(), P, DEFAULT_RECOMMEND_PARAMS
    )
    assert other_run.input_hash != rec.input_hash
    # the recommendation parameters
    assert c.recommend(r=recommend_params(change_saving_min_bps=51)).input_hash != rec.input_hash
    # the reference files
    changed = load_vpbank_reference(
        *reference_bytes(terms={"T01": {"value_min": "31", "value_max": "31"}})
    )
    assert c.recommend(ref=changed).input_hash != rec.input_hash
    assert c.recommend(ref=default_reference()).input_hash != rec.input_hash
    # the merchant
    assert case("CD4").recommend().input_hash != rec.input_hash


def test_ac9_the_hash_does_not_depend_on_what_a_verdict_says() -> None:
    """Same inputs, same hash: two different merchants with one hash would be a bug."""
    hashes = {
        case(str(m).removeprefix("MCH-")).recommend().input_hash
        for m in reco_world().merchant_ids()
    }
    assert len(hashes) == len(list(reco_world().merchant_ids()))


# --- AC-40, AC-42: the top choice of a block -----------------------------------------------


def test_ac40_a_holding_cheaper_candidate_that_was_not_chosen_still_prices_the_block() -> None:
    v = verdict("CDQ", "WEB")
    assert str(v.chosen.rule) == "CHANGE_PROVIDER_COD_TO_PREPAID"
    assert "CHANGE_PROVIDER_CHEAPER_RAIL" in rules_of(v.candidates)
    gateway = block_of(v, "MerchantQR", "QR_GATEWAY")
    cost = figure(gateway, "TOP_CHOICE_COST")
    assert (cost.vnd, cost.count, cost.priced_on) == (
        0,
        6,
        ("VIETQR",),
    )  # VNPAY orders at VietQR's row
    assert str(cost.status) == "CONTRACT"


def test_ac40_without_a_cheaper_candidate_the_orders_are_priced_under_their_own_row() -> None:
    v = verdict("CDN", "WEB")
    assert "CHANGE_PROVIDER_CHEAPER_RAIL" not in rules_of(v.candidates)
    gateway = block_of(v, "MerchantQR", "QR_GATEWAY")
    cost = figure(gateway, "TOP_CHOICE_COST")
    assert (cost.vnd, cost.count, cost.priced_on) == (sum_pct(A6[:4], 88), 4, ("VNPAY",))


def test_ac42_a_block_priced_on_another_providers_row_says_so() -> None:
    v = verdict("CDQ", "WEB")
    gateway = block_of(v, "MerchantQR", "QR_GATEWAY")
    today = sum_pct(A6, 88)
    current = figure(gateway, "CURRENT_CONTRACT_COST")
    assert (current.vnd, current.count, current.priced_on) == (today, 6, ("VNPAY",))
    en = gateway.better_if.en
    assert (
        "Better for these orders only if it pays out within 1 business day, as the cheapest "
        "supported contracted option (VietQR) does, and saves more tracing work than its fee "
        "costs; VPBank does not publish a settlement time."
    ) in en
    assert (
        "It cannot be cheaper for these orders: the cheapest supported contracted option "
        "(VietQR) costs nothing on them; at today's contract "
        f"rates these orders cost {vnd(today)} (fees exclude VAT)."
    ) in en
    assert "Cheaper only if" not in en and f"below {bps(0)}" not in en
    assert f"thấp hơn {bps(0, 'vi')}" not in gateway.better_if.vi
    assert "as the current contract does" not in en
    assert "your cost today" not in en
    assert "Figures for comparison only; this is not an offer." in en


def test_ac42_the_block_of_moved_cod_orders_names_every_current_provider_and_the_option() -> None:
    v = verdict("CDQ", "WEB")
    vietqr = block_of(v, "MerchantQR", "VIETQR")
    ghn_paid, _, jnt_paid = cod_amounts(2, 1, 2)
    today = sum(cod_fee(a) for a in ghn_paid + jnt_paid)  # VietQR's own orders cost 0
    current = figure(vietqr, "CURRENT_CONTRACT_COST")
    assert current.vnd == today
    assert current.priced_on == ("GHN", "JNT", "VIETQR")  # sorted
    assert figure(vietqr, "TOP_CHOICE_COST").priced_on == ("VIETQR",)
    assert "(VietQR) does" in vietqr.better_if.en
    assert "as the current contract does" not in vietqr.better_if.en


def test_ac42_a_block_priced_only_on_its_own_rows_has_no_current_cost_and_the_plain_form() -> None:
    v = verdict("CDN", "WEB")
    gateway = block_of(v, "MerchantQR", "QR_GATEWAY")
    assert figure(gateway, "CURRENT_CONTRACT_COST") is None
    assert "as the current contract does" in gateway.better_if.en
    assert "cheapest supported contracted option" not in gateway.better_if.en
    assert "VPBank không công bố thời gian quyết toán." in gateway.better_if.vi


def test_ac42_the_option_form_in_vietnamese_names_the_provider_too() -> None:
    gateway = block_of(verdict("CDQ", "WEB"), "MerchantQR", "QR_GATEWAY")
    assert "(VietQR)" in gateway.better_if.vi
    assert "phương án rẻ nhất đã ký hợp đồng" in gateway.better_if.vi


# --- AC-33: nothing of another merchant -----------------------------------------------------


def walk_strings(value: Any) -> Any:
    if isinstance(value, str):
        yield value
    elif dataclasses.is_dataclass(value) and not isinstance(value, type):
        for f in dataclasses.fields(value):
            yield from walk_strings(getattr(value, f.name))
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from walk_strings(k)
            yield from walk_strings(v)
    elif isinstance(value, tuple | list | set | frozenset):
        for item in value:
            yield from walk_strings(item)


def test_ac33_a_recommendation_holds_no_identifier_of_another_merchant() -> None:
    other = case("OTH")
    foreign = {str(other.merchant_id), *(str(o) for o in other.scope.orders)}
    for code in ("CD5", "CV66", "CDQ", "OTH"):
        c = case(code)
        mine = {str(c.merchant_id), *(str(o) for o in c.scope.orders)}
        rec = c.recommend()
        strings = set(walk_strings(rec))
        assert strings & foreign <= mine, code
        if code != "OTH":
            assert not strings & foreign, code
    fs = fact_sheet_of(case("CD5"))
    for sheet in fs.channels:
        for p in sheet.providers:
            assert set(p.settled_order_ids) <= set(case("CD5").scope.orders)


def test_ac33_a_reason_holds_codes_and_amounts_and_no_free_text_of_the_package() -> None:
    free_text = (
        "Demo shop",
        "Demo business",
        "Demo item",
        "Demo city",
        "OWNER ACCOUNT",
        "Invented",
    )
    for mid in reco_world().merchant_ids():
        rec = case(str(mid).removeprefix("MCH-")).recommend()
        for v in (*rec.verdicts, *rec.merchant_verdicts):
            for text in walk_strings(v):
                assert not any(piece in text for piece in free_text), (mid, v.channel, text)
