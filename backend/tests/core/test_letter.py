"""The letter of a proposal: an AI draft is used only when its amounts are the proposal's, and the
rules write a letter of their own for every cause that leaves the company. Amounts asserted here are
literals of the mini README's table."""

import re
from pathlib import Path

import pytest

from mra.core.letter import (
    EXTERNAL,
    LETTER_CAUSES,
    Bilingual,
    UsableDraft,
    addressed,
    letter_details,
    paid_by_customer,
    recipient_name,
    rules_letter,
    usable_draft,
)
from mra.core.loader import load_dataset
from mra.core.params import DEFAULT_CASE_FILE_PARAMS, DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.policy import ProposalPlan
from mra.core.policy_table import Recipient
from mra.proposals import decisions_of
from tests.api.route_support import MINI_ROOT

CLOSING_VI = "Nội dung này chờ người có thẩm quyền duyệt."
CLOSING_EN = "This message waits for a person's approval."
MONEY = {"T-1.amount_vnd": 519_000, "T-1.net_vnd": 509_866, "B-1.amount_vnd": -519_000}
KNOWN = {*MONEY, "T-1.order_id"}


def draft(vi: str, en: str | None = None) -> Bilingual:
    return Bilingual(f"{vi} {CLOSING_VI}", f"{vi if en is None else en} {CLOSING_EN}")


def used(
    text: Bilingual, recipient: Recipient = Recipient.PROVIDER, paid: frozenset[int] = frozenset()
) -> UsableDraft | None:
    return usable_draft(text, MONEY, KNOWN, 519_000, recipient, paid, DEFAULT_CASE_FILE_PARAMS)


# --- the amount gate ------------------------------------------------------------------------------


@pytest.mark.parametrize("cited", ["{{T-1.amount_vnd}}", "{{ B-1.amount_vnd }}"])
def test_a_draft_that_names_the_amount_is_used_whatever_the_sign_it_is_stored_with(
    cited: str,
) -> None:
    result = used(draft(f"Đơn {{{{T-1.order_id}}}}: {cited}."))
    assert result is not None
    assert result.written.vi.endswith(CLOSING_VI) and result.written.en.endswith(CLOSING_EN)
    assert result.approved.vi == result.approved.en == f"Đơn {{{{T-1.order_id}}}}: {cited}."


@pytest.mark.parametrize(
    "text",
    [
        "Hoàn {{T-1.net_vnd}}.",  # the net after the fee, not the refund
        "Hoàn tiền cho đơn {{T-1.order_id}}.",  # no amount at all
        "Hoàn {{T-1.amount_vnd}} theo {{T-9.unknown}}.",  # a reference nothing can fill
    ],
)
def test_a_draft_that_does_not_name_the_amount_is_not_used(text: str) -> None:
    assert used(draft(text)) is None


def test_both_languages_must_name_the_amount() -> None:
    assert used(draft("Hoàn {{T-1.amount_vnd}}.", "x")) is None
    assert used(draft("x", "Refund {{T-1.amount_vnd}}.")) is None


def test_a_letter_to_the_customer_names_no_figure_but_the_refund_and_what_they_paid() -> None:
    both = draft("Hoàn {{T-1.amount_vnd}}, trong đó thực nhận {{T-1.net_vnd}}.")
    assert used(both, Recipient.PROVIDER) is not None
    assert used(both, Recipient.CUSTOMER) is None
    assert used(both, Recipient.CUSTOMER, frozenset({509_866})) is not None


# --- the closing sentence -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("vi", "en"),
    list(
        zip(
            DEFAULT_CASE_FILE_PARAMS.letter_closings_vi.value,
            DEFAULT_CASE_FILE_PARAMS.letter_closings_en.value,
            strict=True,
        )
    ),
)
def test_each_listed_closing_is_taken_off_once_approved_and_kept_before(vi: str, en: str) -> None:
    body = "Hoàn {{T-1.amount_vnd}}."
    result = used(Bilingual(f"{body} {vi}", f"{body} {en}"))
    assert result is not None
    assert (result.written.vi, result.approved.vi) == (f"{body} {vi}", body)
    assert (result.written.en, result.approved.en) == (f"{body} {en}", body)


def test_a_draft_that_waits_for_approval_in_other_words_is_not_used() -> None:
    body = "Hoàn {{T-1.amount_vnd}}."
    assert used(Bilingual(f"{body} Thư chờ giám đốc duyệt.", f"{body} {CLOSING_EN}")) is None
    assert used(Bilingual(f"{body} {CLOSING_VI}", f"{body} To be approved.")) is None


def test_a_draft_without_a_closing_is_used_as_it_is() -> None:
    result = used(Bilingual("Hoàn {{T-1.amount_vnd}}.", "Refund {{T-1.amount_vnd}}."))
    assert result is not None and result.written == result.approved


# --- the addressee --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("vi", "en"),
    [
        ("Kính gửi nhà cung cấp dịch vụ thanh toán, đề nghị", "To the payment provider: please"),
        ("Kính gửi MOMO: đề nghị", "Dear payment provider, please"),
    ],
)
def test_a_partner_is_addressed_by_its_name(vi: str, en: str) -> None:
    named = addressed(Bilingual(vi, en), Bilingual("MoMo", "MoMo"))
    assert named.vi in ("Kính gửi MoMo, đề nghị", "Kính gửi MoMo: đề nghị")
    assert named.en in ("To MoMo: please", "Dear MoMo, please")


def test_a_letter_that_opens_another_way_is_left_as_it_is() -> None:
    body = Bilingual("Đề nghị kiểm tra, kính gửi quý đơn vị.", "Please check: to the provider.")
    assert addressed(body, Bilingual("MoMo", "MoMo")) == body


# --- the rules' own letter ------------------------------------------------------------------------


def external_letters(
    root: Path,
) -> list[tuple[str, str, Recipient, int, Bilingual, dict[str, str]]]:
    """(order, cause, recipient, amount, letter, reference block) of every plan of the package
    that leaves the company."""
    dataset, found = load_dataset(root), []
    for merchant_id in dataset.merchant_ids():
        scope = dataset.scope(merchant_id)
        run = run_merchant(scope, DEFAULT_PARAMS)
        for order_id, plan in decisions_of(run, DEFAULT_PARAMS).items():
            if not isinstance(plan, ProposalPlan):
                continue
            for part in plan.components:
                kind = part.recipient_kind
                if kind not in EXTERNAL:
                    continue
                ev, amount = run.evidence[order_id], part.amount_vnd
                name = recipient_name(kind, part.recipient_ref, str(order_id))
                as_of = DEFAULT_PARAMS.cutoff_date.value
                letter = rules_letter(plan.cause_code, kind, name, amount, ev, as_of)
                rows = letter_details(plan.cause_code, kind, amount, ev, scope.settlements)
                block = {row.kind.value: row.text.vi for row in rows}
                found.append((str(order_id), plan.cause_code, kind, amount, letter, block))
    return found


def dong(amount_vnd: int) -> str:
    return f"{amount_vnd:,}".replace(",", ".") + " ₫"


def assert_a_letter_that_can_be_sent(
    order: str, cause: str, kind: Recipient, amount: int, letter: Bilingual, block: dict[str, str]
) -> None:
    for text in (letter.vi, letter.en):
        assert dong(amount) in text, order
        assert "{{" not in text and "None" not in text and "  " not in text, order
        # the records' own ids are ours, not the recipient's
        assert not re.search(r"\b(?:PAY|SHP|BNK|RFD)-", text), order
    assert "duyệt" not in letter.vi and "approv" not in letter.en, order
    if kind is Recipient.CUSTOMER:
        assert letter.vi.startswith("Kính gửi Quý khách,"), order
        assert not {"PAYOUT", "CONTRACT", "DUE_DATE"} & set(block), order
    assert block["ORDER"] == order and block["AMOUNT"] == dong(amount)
    if "CALCULATION" in block:
        # the figures of the line, added up here with their signs, give the amount
        left, right = block["CALCULATION"].split(" = ")
        total = 0
        for sign, digits in re.findall(r"(^|− |\+ )([\d.]+) ₫", left):
            total += int(digits.replace(".", "")) * (-1 if sign == "− " else 1)
        assert right == dong(amount) == dong(total), order
        # a payment that a platform subsidy tops up says so: the net can be more than was paid
        if cause in ("SETTLEMENT_LATE", "PROVIDER_HOLD"):
            subsidised = "trợ giá của sàn" in left
            assert ("trợ giá của sàn" in letter.vi) == subsidised, order
            assert ("platform subsidy" in letter.en) == subsidised, order


def test_the_mini_package_gives_a_letter_for_every_cause_that_leaves_the_company() -> None:
    letters = external_letters(MINI_ROOT)
    assert {cause for _, cause, *_ in letters} == LETTER_CAUSES
    for row in letters:
        assert_a_letter_that_can_be_sent(*row)


def test_the_claim_on_a_carrier_names_the_waybill_the_dates_and_the_net() -> None:
    (row,) = [x for x in external_letters(MINI_ROOT) if x[0] == "ORD-0043"]
    _, _, kind, amount, letter, block = row
    assert (kind, amount) == (Recipient.CARRIER, 383_000)
    assert letter.vi.startswith("Kính gửi J&T Express,\n\nVận đơn TRK-0001 của đơn hàng C-WEB-0001")
    assert "đến hạn chuyển về ngày 17/09/2026" in letter.vi
    assert "was due to us on 17/09/2026" in letter.en
    assert block == {
        "ORDER": "ORD-0043",
        "CHANNEL_ORDER": "C-WEB-0001",
        "WAYBILL": "TRK-0001",
        "CALCULATION": ("400.000 ₫ (tiền thu hộ) − 17.000 ₫ (phí của hãng vận chuyển) = 383.000 ₫"),
        "AMOUNT": "383.000 ₫",
        "DUE_DATE": "17/09/2026",
        "CONTRACT": "K-0012",
    }


def test_a_double_charge_names_the_later_payment_as_the_one_to_refund() -> None:
    (row,) = [x for x in external_letters(MINI_ROOT) if x[0] == "ORD-0008"]
    block = row[-1]
    assert block["REFUND_TRANSACTION"] == "TXN-0009" and "TRANSACTION" not in block


def test_a_customer_is_named_only_by_the_order() -> None:
    name = recipient_name(Recipient.CUSTOMER, None, "ORD-0008")
    assert name == Bilingual("khách hàng của đơn ORD-0008", "the customer of order ORD-0008")
    assert recipient_name(Recipient.CARRIER, "JNT", "ORD-0043").vi == "J&T Express"


def test_what_the_customer_paid_is_every_capture_and_part_payment() -> None:
    dataset = load_dataset(MINI_ROOT)
    evidence = {
        str(order): ev
        for m in dataset.merchant_ids()
        for order, ev in run_merchant(dataset.scope(m), DEFAULT_PARAMS).evidence.items()
    }
    assert paid_by_customer(evidence["ORD-0008"]) == {300_000}
    assert paid_by_customer(evidence["ORD-0013"]) == {140_000}


@pytest.mark.data
def test_every_external_proposal_of_the_package_has_a_letter_that_can_be_sent(
    data_root: Path,
) -> None:
    letters = external_letters(data_root)
    assert len(letters) == 173
    for row in letters:
        assert_a_letter_that_can_be_sent(*row)
    assert sum("CALCULATION" in row[-1] for row in letters) == 132
    (cod,) = [row for row in letters if row[0] == "ORD-00047"]
    assert cod[-1]["CALCULATION"].endswith("= 418.460 ₫") and cod[-1]["DUE_DATE"] == "14/09/2026"
