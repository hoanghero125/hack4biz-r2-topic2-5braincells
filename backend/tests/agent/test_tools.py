"""Tests for all 6 merchant-scoped tools running on the mini fixture (no external dataset).

Covers W-1, W-5, W-6, W-21, W-25, W-35, X-10, X-12, X-19, X-28.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from mra.agent.tools import (
    MAX_LIST_LIMIT,
    TOOL_DEFINITIONS,
    MerchantToolbox,
    is_tool_error,
    scope_record_ids,
)
from mra.core.loader import Dataset, DatasetError, load_dataset
from mra.core.records import MerchantId

MINI_ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "mini"


def _load_mini() -> Dataset:
    """Load mini fixture directly (Linux CI) or via LF copy on Windows CRLF checkout."""
    try:
        return load_dataset(MINI_ROOT)
    except DatasetError:
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp)
            for src in MINI_ROOT.rglob("*"):
                rel = src.relative_to(MINI_ROOT)
                target = dst / rel
                if src.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    data = src.read_bytes().replace(b"\r\n", b"\n")
                    target.write_bytes(data)
            return load_dataset(dst)


def test_tool_definitions_match_contract_section_3() -> None:
    names = [td.name for td in TOOL_DEFINITIONS]
    assert names == sorted(names)
    assert len(names) == 6
    assert MAX_LIST_LIMIT == 20
    by_name = {td.name: td.to_anthropic_dict() for td in TOOL_DEFINITIONS}
    for d in by_name.values():
        assert d["strict"] is True
        assert d["input_schema"]["additionalProperties"] is False
        assert "merchant_id" not in d["input_schema"]["properties"]

    bank_props = by_name["list_unlinked_bank_lines"]["input_schema"]["properties"]
    assert bank_props["date_from"]["type"] == "string"
    assert bank_props["date_to"]["type"] == "string"
    assert bank_props["direction"]["enum"] == ["CREDIT", "DEBIT", "ANY"]

    search_props = by_name["search_orders"]["input_schema"]["properties"]
    assert search_props["payment_state"]["enum"] == [
        "ANY",
        "NO_CAPTURE",
        "PENDING_TRANSFER",
        "CAPTURED_NOT_PAID_OUT",
        "PAID_OUT",
    ]


def test_all_six_tools_on_mini_fixture() -> None:
    ds = _load_mini()
    mids = sorted(ds.merchant_ids())
    assert len(mids) >= 2
    scope0 = ds.scope(mids[0])
    scope1 = ds.scope(mids[1])
    tb = MerchantToolbox(scope0)

    # 1) get_order_dossier: works on own order, §3.1 envelope, no verdict leak
    own_oid = sorted(scope0.orders)[0]
    dossier = tb.call("get_order_dossier", {"order_id": own_oid})
    assert not is_tool_error(dossier)
    assert "fields" in dossier["records"][0] and "table" in dossier["records"][0]
    assert "fields" in dossier["computed"][0] and "table" not in dossier["computed"][0]
    raw = json.dumps(dossier)
    for forbidden in ("primary_cause", "exposure_vnd", "entitlement_vnd"):
        assert forbidden not in raw

    # 2) compare_contract_rows: returns commission/deduction/net/rail when rows exist
    for oid in sorted(scope0.orders):
        cmp = tb.call("compare_contract_rows", {"order_id": oid})
        assert not is_tool_error(cmp)
        if cmp["records"]:
            flds = cmp["records"][0]["fields"]
            assert "commission_vnd" in flds and "net_vnd" in flds and "rail_code" in flds
            break

    # 3) get_journal: includes account_name and receivables
    j = tb.call("get_journal", {"order_id": own_oid})
    assert not is_tool_error(j)
    assert any(c["id"] == f"{own_oid}:journal_summary" for c in j["computed"])

    # 4) get_cash_drawer_day (W-1 & W-21): non-zero cash matches engine & lists orders
    cash_checked = False
    for mid in mids:
        sc = ds.scope(mid)
        if not sc.cash_days:
            continue
        tb_cash = MerchantToolbox(sc)
        for cd in sc.cash_days:
            res = tb_cash.call(
                "get_cash_drawer_day", {"business_date": cd.business_date.isoformat()}
            )
            assert not is_tool_error(res)
            summary = res["computed"][0]["fields"]
            if summary["cash_order_count"] > 0:
                assert summary["day_cash_payments_vnd"] > 0
                assert any(r["table"] == "orders" for r in res["records"])
                cash_checked = True
                break
        if cash_checked:
            break
    assert cash_checked, "Expected at least one non-zero cash day in mini fixture"

    # 5) list_unlinked_bank_lines + W-35 reversed date window
    rev = tb.call(
        "list_unlinked_bank_lines",
        {
            "date_from": "2026-12-02",
            "date_to": "2026-09-01",
            "direction": "ANY",
            "amount_vnd": None,
        },
    )
    assert is_tool_error(rev) and rev["error"]["code"] == "INVALID_INPUT"

    bl = tb.call(
        "list_unlinked_bank_lines",
        {
            "date_from": "2026-09-01",
            "date_to": "2026-12-02",
            "direction": "ANY",
            "amount_vnd": None,
        },
    )
    assert not is_tool_error(bl) or bl["error"]["code"] == "LIMIT_EXCEEDED"

    # 6) search_orders + W-35 reversed date window + LIMIT_EXCEEDED
    s_rev = tb.call(
        "search_orders",
        {
            "amount_vnd": None,
            "date_from": "2026-12-02",
            "date_to": "2026-09-01",
            "payment_state": "ANY",
        },
    )
    assert is_tool_error(s_rev) and s_rev["error"]["code"] == "INVALID_INPUT"

    s_one = tb.call(
        "search_orders",
        {
            "amount_vnd": scope0.orders[own_oid].customer_payable_vnd,
            "date_from": None,
            "date_to": None,
            "payment_state": "ANY",
        },
    )
    assert not is_tool_error(s_one)
    assert any(r["id"] == own_oid for r in s_one["records"])

    # Cross-merchant isolation + X-12 not_found_count + X-19 bounded error message
    other_oid = sorted(scope1.orders)[0]
    before = tb.not_found_count
    err_other = tb.call("get_order_dossier", {"order_id": other_oid})
    err_fake = tb.call("get_order_dossier", {"order_id": "ORD-DOES-NOT-EXIST"})
    assert err_other == err_fake
    assert is_tool_error(err_other) and err_other["error"]["code"] == "NOT_FOUND"
    assert tb.not_found_count == before + 2

    huge_bad_date = tb.call("get_cash_drawer_day", {"business_date": "x" * 10_000})
    assert is_tool_error(huge_bad_date)
    assert len(huge_bad_date["error"]["message"]) < 200


def test_oms_link_outside_scope_never_leaks_other_merchant_id() -> None:
    """W-6: if a payment's OMS order_id points to another merchant, dossier must not return it."""
    ds = _load_mini()
    mids = sorted(ds.merchant_ids())
    scope0 = ds.scope(mids[0])
    scope1 = ds.scope(mids[1])
    other_oid = sorted(scope1.orders)[0]

    # Point the first payment of scope0 at scope1's order_id in memory
    first_pay = scope0.payments[0]
    tampered_pay = replace(first_pay, order_id=other_oid)
    tampered_scope = replace(scope0, payments=(tampered_pay, *scope0.payments[1:]))

    tb = MerchantToolbox(tampered_scope)
    # Find the gateway-linked order for tampered_pay
    target_oid = next(
        oid
        for oid, o in tampered_scope.orders.items()
        if o.channel_order_ref == tampered_pay.provider_order_ref
    )
    dossier = tb.call("get_order_dossier", {"order_id": target_oid})
    assert not is_tool_error(dossier)
    assert other_oid not in json.dumps(dossier)
    assert other_oid not in tb.registry.record_ids


def test_assumed_card_rail_label_preserved_in_dossier_and_registry() -> None:
    """W-5: entitlement labels travel in dossier output and FactRegistry entries."""
    ds = _load_mini()
    for mid in sorted(ds.merchant_ids()):
        sc = ds.scope(mid)
        tb = MerchantToolbox(sc)
        for oid in sorted(sc.orders):
            dossier = tb.call("get_order_dossier", {"order_id": oid})
            facts = dossier["computed"][0]["fields"]
            if "ASSUMED_CARD_RAIL" in facts["entitlement_labels"]:
                assert "ASSUMED_CARD_RAIL" in tb.registry.labels_for(
                    f"{oid}:facts", "contractual_net_vnd"
                )
                return


def test_scope_record_ids_includes_summary_ids() -> None:
    """X-28: summary records must be in scope_record_ids so C9 never false-positives."""
    ds = _load_mini()
    sc = ds.scope(MerchantId(sorted(ds.merchant_ids())[0]))
    ids = scope_record_ids(sc)
    assert "search_orders:summary" in ids
    assert "unlinked_bank_lines:summary" in ids


def test_tools_module_imports_no_forbidden_packages() -> None:
    code = (
        "import sys, mra.agent.tools; "
        "bad = [m for m in sys.modules if m.startswith(("
        "'mra.guard', 'mra.workflow', 'mra.core.classify', 'mra.core.sizing', 'mra.core.pipeline'"
        "))]; "
        "assert not bad, bad"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
