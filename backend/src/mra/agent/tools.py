"""Six read-only merchant-scoped tools for the Investigation Agent.

Matches docs/proposal/agent-contracts.md section 2 & 3.
Strictly imports NO verdict/sizing/pipeline modules (no mra.core.classify, mra.core.sizing,
or mra.core.pipeline). Every tool reads through one MerchantScope and populates a
per-investigation FactRegistry.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from mra.agent.types import FactRegistry
from mra.core.bank_lines import BankLineClass, classify_bank_lines
from mra.core.calendar import local_time
from mra.core.evidence import OrderEvidence, build_evidence
from mra.core.forecast import forecast_order
from mra.core.match import MatchSet, match_scope
from mra.core.params import DEFAULT_PARAMS, RuleParams
from mra.core.records import OrderId
from mra.core.scope import MerchantScope

ToolFn = Callable[[dict[str, Any]], dict[str, Any]]

MAX_LIST_LIMIT = 20
VALID_DIRECTIONS: frozenset[str] = frozenset({"CREDIT", "DEBIT", "ANY"})
VALID_SEARCH_STATES: frozenset[str] = frozenset(
    {"ANY", "NO_CAPTURE", "PENDING_TRANSFER", "CAPTURED_NOT_PAID_OUT", "PAID_OUT"}
)


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    """Anthropic tool schema definition (strict: true)."""

    name: str
    description: str
    input_schema: dict[str, Any]

    def to_anthropic_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "strict": True,
            "input_schema": self.input_schema,
        }


def _iso_date(value: date | None) -> str | None:
    return None if value is None else value.isoformat()


def _iso_dt(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat()


def _parse_iso_date(raw: Any, field_name: str) -> tuple[date | None, dict[str, Any] | None]:
    if raw is None:
        return None, None
    if not isinstance(raw, str):
        return None, _tool_error("INVALID_INPUT", f"{field_name} must be an ISO date string.")
    try:
        return date.fromisoformat(raw), None
    except ValueError:
        return None, _tool_error("INVALID_INPUT", f"{field_name} is not a valid ISO date: {raw!r}")


def _tool_error(code: str, message: str) -> dict[str, Any]:
    return {"error": {"code": code, "message": message}}


def is_tool_error(payload: dict[str, Any]) -> bool:
    """Return True when a tool payload represents an error envelope."""
    return isinstance(payload.get("error"), dict)


def _register_record_entry(
    registry: FactRegistry,
    record_id: str,
    table: str,
    fields: dict[str, tuple[Any, str]],
) -> dict[str, Any]:
    """Register fields in FactRegistry and return §3.1 record envelope."""
    registry.register_record(record_id, table=table)
    field_map: dict[str, Any] = {}
    for field_name in sorted(fields):
        val, vtype = fields[field_name]
        field_map[field_name] = val
        if val is not None:
            registry.register_field(record_id, field_name, val, vtype, table=table)
    return {"id": record_id, "table": table, "fields": field_map}


def _register_computed_entry(
    registry: FactRegistry,
    comp_id: str,
    table: str,
    fields: dict[str, tuple[Any, str]],
) -> dict[str, Any]:
    """Register fields in FactRegistry and return §3.1 computed envelope."""
    registry.register_record(comp_id, table=table)
    field_map: dict[str, Any] = {}
    for field_name in sorted(fields):
        val, vtype = fields[field_name]
        field_map[field_name] = val
        if val is not None:
            registry.register_field(comp_id, field_name, val, vtype, table=table)
    return {"id": comp_id, "fields": field_map}


def _register_dict(
    registry: FactRegistry,
    record_id: str,
    table: str,
    fields: dict[str, tuple[Any, str]],
) -> dict[str, Any]:
    """Alias for record/computed envelope registration (keeps §3.1 shape)."""
    if table.startswith("computed_") or table == "link_conflicts":
        return _register_computed_entry(registry, record_id, table, fields)
    return _register_record_entry(registry, record_id, table, fields)


def scope_record_ids(scope: MerchantScope) -> frozenset[str]:
    """All record identifiers belonging to this merchant's scope (for C9)."""
    ids: set[str] = {scope.merchant.merchant_id}
    for oid in scope.orders:
        ids.add(oid)
        ids.add(f"AR-{oid}")
        ids.add(f"{oid}:facts")
        ids.add(f"{oid}:fee_compare")
        ids.add(f"{oid}:journal_summary")
        ids.add(f"calc.{oid}")
    for pay in scope.payments:
        ids.add(pay.payment_id)
        ids.add(f"CONFLICT-{pay.payment_id}")
    for sid in scope.settlements:
        ids.add(sid)
    for sl in scope.settlement_lines:
        ids.add(sl.line_id)
    for bl in scope.bank_lines:
        ids.add(bl.statement_line_id)
    for jl in scope.journal:
        ids.add(jl.journal_id)
        ids.add(f"{jl.journal_id}:{jl.line_no}")
    for sh in scope.shipments.values():
        ids.add(sh.shipment_id)
    for rf in scope.refunds:
        ids.add(rf.refund_id)
    for cd in scope.cash_days:
        ids.add(f"CASH-{cd.business_date.isoformat()}")
        ids.add(f"CASH-SUM-{cd.business_date.isoformat()}")
    for cr in scope.contracts:
        ids.add(cr.contract_id)
    return frozenset(ids)


class MerchantToolbox:
    """Binds all 6 read-only tools as closures over one MerchantScope + FactRegistry."""

    def __init__(
        self,
        scope: MerchantScope,
        registry: FactRegistry | None = None,
        params: RuleParams = DEFAULT_PARAMS,
        links: MatchSet | None = None,
        bank_classes: tuple[BankLineClass, ...] | None = None,
    ) -> None:
        self._scope = scope
        self.registry = registry if registry is not None else FactRegistry()
        self._params = params
        self._links = links if links is not None else match_scope(scope)
        self._bank_classes = (
            bank_classes
            if bank_classes is not None
            else tuple(classify_bank_lines(scope, self._links, params))
        )
        self._evidence_cache: dict[OrderId, OrderEvidence] = {}

        # Sorted alphabetically by tool name (agent-contracts.md section 1)
        self._handlers: dict[str, ToolFn] = {
            "compare_contract_rows": self._compare_contract_rows,
            "get_cash_drawer_day": self._get_cash_drawer_day,
            "get_journal": self._get_journal,
            "get_order_dossier": self._get_order_dossier,
            "list_unlinked_bank_lines": self._list_unlinked_bank_lines,
            "search_orders": self._search_orders,
        }

    @property
    def merchant_id(self) -> str:
        return self._scope.merchant.merchant_id

    @property
    def tool_names(self) -> tuple[str, ...]:
        return tuple(sorted(self._handlers))

    def definitions(self) -> tuple[ToolDefinition, ...]:
        return TOOL_DEFINITIONS

    def call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        handler = self._handlers.get(name)
        if handler is None:
            return _tool_error("INVALID_INPUT", f"Unknown tool: {name}")
        if not isinstance(arguments, dict):
            return _tool_error("INVALID_INPUT", "Tool arguments must be a JSON object.")
        return handler(arguments)

    def _get_evidence(self, order_id: OrderId) -> OrderEvidence:
        cached = self._evidence_cache.get(order_id)
        if cached is not None:
            return cached
        fc = forecast_order(self._scope, order_id, self._links, self._params)
        ev = build_evidence(
            self._scope, order_id, fc, self._links, self._bank_classes, self._params
        )
        self._evidence_cache[order_id] = ev
        return ev

    # ------------------------------------------------------------------
    # Tool 1: compare_contract_rows
    # ------------------------------------------------------------------
    def _compare_contract_rows(self, args: dict[str, Any]) -> dict[str, Any]:
        order_id_raw = args.get("order_id")
        if not isinstance(order_id_raw, str) or not order_id_raw:
            return _tool_error("INVALID_INPUT", "order_id is required.")
        order_id = OrderId(order_id_raw)
        if order_id not in self._scope.orders:
            return _tool_error("NOT_FOUND", "Order not found in merchant scope.")

        ev = self._get_evidence(order_id)
        records: list[dict[str, Any]] = []
        computed: list[dict[str, Any]] = []

        for cmp in ev.fee_comparisons:
            rec = _register_dict(
                self.registry,
                cmp.contract_id,
                "contracts",
                {
                    "contract_id": (cmp.contract_id, "id"),
                    "fee_vnd": (cmp.fee_vnd, "vnd"),
                    "effective_from": (_iso_date(cmp.effective_from), "date"),
                    "effective_to": (_iso_date(cmp.effective_to), "date"),
                    "in_force": (cmp.in_force, "bool"),
                    "superseded": (cmp.superseded, "bool"),
                    "equals_charged_fee": (cmp.equals_charged_fee, "bool"),
                    "equals_booked_fee": (cmp.equals_booked_fee, "bool"),
                },
            )
            records.append(rec)

        comp_id = f"{order_id}:fee_compare"
        computed.append(
            _register_dict(
                self.registry,
                comp_id,
                "computed_fee_comparison",
                {
                    "order_id": (order_id, "id"),
                    "charged_fee_vnd": (ev.charged_fee_vnd, "vnd"),
                    "booked_fee_vnd": (ev.booked_fee_vnd, "vnd"),
                    "forecast_fee_vnd": (
                        None if ev.forecast.fees is None else ev.forecast.fees.processing_fee_vnd,
                        "vnd",
                    ),
                    "contract_row_count": (len(ev.fee_comparisons), "int"),
                },
            )
        )
        return {"records": records, "computed": computed}

    # ------------------------------------------------------------------
    # Tool 2: get_cash_drawer_day
    # ------------------------------------------------------------------
    def _get_cash_drawer_day(self, args: dict[str, Any]) -> dict[str, Any]:
        bdate, err = _parse_iso_date(args.get("business_date"), "business_date")
        if err is not None or bdate is None:
            return err or _tool_error("INVALID_INPUT", "business_date is required.")

        matching = [cd for cd in self._scope.cash_days if cd.business_date == bdate]
        if not matching:
            return _tool_error("NOT_FOUND", "No cash drawer record for that business date.")

        records: list[dict[str, Any]] = []
        for idx, cd in enumerate(matching, start=1):
            rec_id = (
                f"CASH-{bdate.isoformat()}"
                if len(matching) == 1
                else f"CASH-{bdate.isoformat()}-{idx}"
            )
            records.append(
                _register_dict(
                    self.registry,
                    rec_id,
                    "cash_days",
                    {
                        "business_date": (_iso_date(cd.business_date), "date"),
                        "expected_cash_vnd": (cd.expected_cash_vnd, "vnd"),
                        "counted_cash_vnd": (cd.counted_cash_vnd, "vnd"),
                        "variance_vnd": (cd.variance_vnd, "vnd"),
                    },
                )
            )

        day_cash_payments = [
            p
            for p in self._scope.payments
            if p.method_code == "CASH"
            and p.status == "captured"
            and local_time(p.completed_at or p.initiated_at).date() == bdate
        ]
        computed = [
            _register_dict(
                self.registry,
                f"CASH-SUM-{bdate.isoformat()}",
                "computed_cash_day",
                {
                    "business_date": (_iso_date(bdate), "date"),
                    "captured_cash_payment_count": (len(day_cash_payments), "int"),
                    "captured_cash_total_vnd": (
                        sum(p.amount_vnd for p in day_cash_payments),
                        "vnd",
                    ),
                },
            )
        ]
        return {"records": records, "computed": computed}

    # ------------------------------------------------------------------
    # Tool 3: get_journal
    # ------------------------------------------------------------------
    def _get_journal(self, args: dict[str, Any]) -> dict[str, Any]:
        order_id_raw = args.get("order_id")
        if not isinstance(order_id_raw, str) or not order_id_raw:
            return _tool_error("INVALID_INPUT", "order_id is required.")
        order_id = OrderId(order_id_raw)
        if order_id not in self._scope.orders:
            return _tool_error("NOT_FOUND", "Order not found in merchant scope.")

        lines = [jl for jl in self._scope.journal if jl.order_id == order_id]
        records: list[dict[str, Any]] = []
        total_debit = 0
        total_credit = 0
        for jl in lines:
            total_debit += jl.debit_vnd
            total_credit += jl.credit_vnd
            rec_id = f"{jl.journal_id}:{jl.line_no}"
            records.append(
                _register_dict(
                    self.registry,
                    rec_id,
                    "journal",
                    {
                        "journal_id": (jl.journal_id, "id"),
                        "line_no": (jl.line_no, "int"),
                        "posted_at": (_iso_dt(jl.posted_at), "datetime"),
                        "order_id": (jl.order_id, "id"),
                        "account_code": (jl.account_code, "code"),
                        "debit_vnd": (jl.debit_vnd, "vnd"),
                        "credit_vnd": (jl.credit_vnd, "vnd"),
                    },
                )
            )

        rec_row = self._scope.receivables.get(order_id)
        computed: list[dict[str, Any]] = []
        if rec_row is not None:
            computed.append(
                _register_dict(
                    self.registry,
                    f"AR-{order_id}",
                    "receivables",
                    {
                        "order_id": (order_id, "id"),
                        "invoice_ar_vnd": (rec_row.invoice_ar_vnd, "vnd"),
                        "fee_booked_vnd": (rec_row.fee_booked_vnd, "vnd"),
                        "commission_booked_vnd": (rec_row.commission_booked_vnd, "vnd"),
                        "withholding_booked_vnd": (rec_row.withholding_booked_vnd, "vnd"),
                        "open_ar_vnd": (rec_row.open_ar_vnd, "vnd"),
                        "revenue_511_vnd": (rec_row.revenue_511_vnd, "vnd"),
                        "vat_amount_vnd": (rec_row.vat_amount_vnd, "vnd"),
                        "liability_3387_vnd": (rec_row.liability_3387_vnd, "vnd"),
                    },
                )
            )
        computed.append(
            _register_dict(
                self.registry,
                f"{order_id}:journal_summary",
                "computed_journal_summary",
                {
                    "order_id": (order_id, "id"),
                    "entry_count": (len(lines), "int"),
                    "total_debit_vnd": (total_debit, "vnd"),
                    "total_credit_vnd": (total_credit, "vnd"),
                },
            )
        )
        return {"records": records, "computed": computed}

    # ------------------------------------------------------------------
    # Tool 4: get_order_dossier
    # ------------------------------------------------------------------
    def _get_order_dossier(self, args: dict[str, Any]) -> dict[str, Any]:
        order_id_raw = args.get("order_id")
        if not isinstance(order_id_raw, str) or not order_id_raw:
            return _tool_error("INVALID_INPUT", "order_id is required.")
        order_id = OrderId(order_id_raw)
        if order_id not in self._scope.orders:
            return _tool_error("NOT_FOUND", "Order not found in merchant scope.")

        ev = self._get_evidence(order_id)
        order = ev.order
        records: list[dict[str, Any]] = []

        # Order record (strictly no buyer PII)
        records.append(
            _register_dict(
                self.registry,
                order.order_id,
                "orders",
                {
                    "order_id": (order.order_id, "id"),
                    "channel_code": (order.channel_code, "code"),
                    "channel_order_ref": (order.channel_order_ref, "id"),
                    "order_time": (_iso_dt(order.order_time), "datetime"),
                    "delivered_at": (_iso_dt(order.delivered_at), "datetime"),
                    "promise_deliver_by": (_iso_dt(order.promise_deliver_by), "datetime"),
                    "gmv_vnd": (order.gmv_vnd, "vnd"),
                    "discount_merchant_vnd": (order.discount_merchant_vnd, "vnd"),
                    "discount_platform_vnd": (order.discount_platform_vnd, "vnd"),
                    "shipping_customer_vnd": (order.shipping_customer_vnd, "vnd"),
                    "shipping_merchant_vnd": (order.shipping_merchant_vnd, "vnd"),
                    "customer_payable_vnd": (order.customer_payable_vnd, "vnd"),
                    "fulfillment_status": (order.fulfillment_status, "code"),
                    "oms_payment_status": (order.oms_payment_status, "code"),
                    "oms_settlement_status": (order.oms_settlement_status, "code"),
                },
            )
        )

        # Linked payments (gateway-linked)
        seen_payments: set[str] = set()
        for pay in ev.payments:
            seen_payments.add(pay.payment_id)
            records.append(
                _register_dict(
                    self.registry,
                    pay.payment_id,
                    "payments",
                    {
                        "payment_id": (pay.payment_id, "id"),
                        "oms_order_id": (pay.order_id, "id"),
                        "provider_code": (pay.provider_code, "code"),
                        "method_code": (pay.method_code, "code"),
                        "provider_order_ref": (pay.provider_order_ref, "id"),
                        "provider_txn_id": (pay.provider_txn_id, "id"),
                        "status": (pay.status, "code"),
                        "amount_vnd": (pay.amount_vnd, "vnd"),
                        "initiated_at": (_iso_dt(pay.initiated_at), "datetime"),
                        "completed_at": (_iso_dt(pay.completed_at), "datetime"),
                    },
                )
            )

        # Also surface OMS-linked payments if they differ (for ORDER_MAPPING_ERROR evidence)
        for pay in self._links.payments_by_oms_order.get(order_id, ()):
            if pay.payment_id in seen_payments:
                continue
            seen_payments.add(pay.payment_id)
            records.append(
                _register_dict(
                    self.registry,
                    pay.payment_id,
                    "payments",
                    {
                        "payment_id": (pay.payment_id, "id"),
                        "oms_order_id": (pay.order_id, "id"),
                        "provider_code": (pay.provider_code, "code"),
                        "method_code": (pay.method_code, "code"),
                        "provider_order_ref": (pay.provider_order_ref, "id"),
                        "status": (pay.status, "code"),
                        "amount_vnd": (pay.amount_vnd, "vnd"),
                        "initiated_at": (_iso_dt(pay.initiated_at), "datetime"),
                        "completed_at": (_iso_dt(pay.completed_at), "datetime"),
                    },
                )
            )

        # Settlement lines & parent settlements
        seen_settlements: set[str] = set()
        for sl in ev.payout_lines:
            records.append(
                _register_dict(
                    self.registry,
                    sl.line_id,
                    "settlement_lines",
                    {
                        "line_id": (sl.line_id, "id"),
                        "settlement_id": (sl.settlement_id, "id"),
                        "provider_txn_id": (sl.provider_txn_id, "id"),
                        "line_type": (sl.line_type, "code"),
                        "amount_vnd": (sl.amount_vnd, "vnd"),
                    },
                )
            )
            if (
                sl.settlement_id not in seen_settlements
                and sl.settlement_id in self._scope.settlements
            ):
                seen_settlements.add(sl.settlement_id)
                st = self._scope.settlements[sl.settlement_id]
                records.append(
                    _register_dict(
                        self.registry,
                        st.settlement_id,
                        "settlements",
                        {
                            "settlement_id": (st.settlement_id, "id"),
                            "provider_code": (st.provider_code, "code"),
                            "settlement_date": (_iso_date(st.settlement_date), "date"),
                            "status": (st.status, "code"),
                            "gross_credit_vnd": (st.gross_credit_vnd, "vnd"),
                            "gross_debit_vnd": (st.gross_debit_vnd, "vnd"),
                            "net_vnd": (st.net_vnd, "vnd"),
                            "bank_reference": (st.bank_reference, "id"),
                        },
                    )
                )

        # Refunds
        for ref in ev.refunds:
            records.append(
                _register_dict(
                    self.registry,
                    ref.refund_id,
                    "refunds",
                    {
                        "refund_id": (ref.refund_id, "id"),
                        "payment_id": (ref.payment_id, "id"),
                        "status": (ref.status, "code"),
                        "amount_vnd": (ref.amount_vnd, "vnd"),
                        "reason_code": (ref.reason_code, "code"),
                        "requested_at": (_iso_dt(ref.requested_at), "datetime"),
                        "completed_at": (_iso_dt(ref.completed_at), "datetime"),
                    },
                )
            )

        # Shipment
        if ev.shipment is not None:
            sh = ev.shipment
            records.append(
                _register_dict(
                    self.registry,
                    sh.shipment_id,
                    "shipments",
                    {
                        "shipment_id": (sh.shipment_id, "id"),
                        "order_id": (sh.order_id, "id"),
                        "carrier": (sh.carrier, "code"),
                        "delivered_at": (_iso_dt(sh.delivered_at), "datetime"),
                        "cod_amount_vnd": (sh.cod_amount_vnd, "vnd"),
                        "carrier_fee_vnd": (sh.carrier_fee_vnd, "vnd"),
                        "expected_remit_date": (_iso_date(sh.expected_remit_date), "date"),
                        "remittance_status": (sh.remittance_status, "code"),
                    },
                )
            )

        # Tied bank debits / matched transfer
        for bf in ev.tied_bank_debits:
            records.append(
                _register_dict(
                    self.registry,
                    bf.statement_line_id,
                    "bank_lines",
                    {
                        "statement_line_id": (bf.statement_line_id, "id"),
                        "amount_vnd": (bf.amount_vnd, "vnd"),
                        "booking_date": (_iso_date(bf.booking_date), "date"),
                        "unique_structural_tie": (bf.unique_structural_tie, "bool"),
                        "text_names_same_order": (bf.text_names_same_order, "bool"),
                    },
                )
            )
        if ev.matched_transfer is not None:
            mt = ev.matched_transfer
            records.append(
                _register_dict(
                    self.registry,
                    mt.statement_line_id,
                    "bank_lines",
                    {
                        "statement_line_id": (mt.statement_line_id, "id"),
                        "amount_vnd": (mt.amount_vnd, "vnd"),
                        "booking_date": (_iso_date(mt.booking_date), "date"),
                        "text_names_same_order": (mt.text_names_same_order, "bool"),
                    },
                )
            )

        # Receivable summary
        if ev.receivable is not None:
            ar = ev.receivable
            records.append(
                _register_dict(
                    self.registry,
                    f"AR-{order_id}",
                    "receivables",
                    {
                        "order_id": (order_id, "id"),
                        "invoice_ar_vnd": (ar.invoice_ar_vnd, "vnd"),
                        "fee_booked_vnd": (ar.fee_booked_vnd, "vnd"),
                        "commission_booked_vnd": (ar.commission_booked_vnd, "vnd"),
                        "withholding_booked_vnd": (ar.withholding_booked_vnd, "vnd"),
                        "open_ar_vnd": (ar.open_ar_vnd, "vnd"),
                        "revenue_511_vnd": (ar.revenue_511_vnd, "vnd"),
                    },
                )
            )

        # Computed facts ONLY (never cause_code, exposure_vnd, priority, or verdict!)
        fc = ev.forecast
        computed: list[dict[str, Any]] = [
            _register_dict(
                self.registry,
                f"{order_id}:facts",
                "computed_order_facts",
                {
                    "order_id": (order_id, "id"),
                    "payment_state": (ev.payment_state.value, "code"),
                    "cutoff_date": (_iso_date(self._params.cutoff_date.value), "date"),
                    "cutoff_inside_window": (ev.cutoff_inside_window, "bool"),
                    "contractual_net_vnd": (fc.contractual_net_vnd, "vnd"),
                    "expected_fee_vnd": (
                        None if fc.fees is None else fc.fees.processing_fee_vnd,
                        "vnd",
                    ),
                    "expected_commission_vnd": (
                        None if fc.fees is None else fc.fees.commission_vnd,
                        "vnd",
                    ),
                    "expected_payout_date": (_iso_date(fc.expected_payout_date), "date"),
                    "grace_ends": (_iso_date(fc.grace_ends), "date"),
                    "forecast_blank_reason": (
                        None if fc.reason is None else fc.reason.value,
                        "code",
                    ),
                    "projected_net_vnd": (
                        None if ev.projection is None else ev.projection.net_vnd,
                        "vnd",
                    ),
                    "projected_payout_date": (
                        None
                        if ev.projection is None
                        else _iso_date(ev.projection.expected_payout_date),
                        "date",
                    ),
                    "projected_grace_ends": (
                        None if ev.projection is None else _iso_date(ev.projection.grace_ends),
                        "date",
                    ),
                    "money_received_vnd": (ev.money_received_vnd, "vnd"),
                    "bank_debit_vnd": (ev.bank_debit_vnd, "vnd"),
                    "confirmed_refund_vnd": (ev.confirmed_refund_vnd, "vnd"),
                    "charged_fee_vnd": (ev.charged_fee_vnd, "vnd"),
                    "booked_fee_vnd": (ev.booked_fee_vnd, "vnd"),
                    "book_open_receivable_vnd": (ev.book_open_receivable_vnd, "vnd"),
                    "cod_delivered": (ev.cod_delivered, "bool"),
                    "cod_remittance_pending": (ev.cod_remittance_pending, "bool"),
                    "is_cash": (ev.is_cash, "bool"),
                    "is_cancelled": (ev.is_cancelled, "bool"),
                    "is_returned": (ev.is_returned, "bool"),
                    "oms_says_paid": (ev.oms_says_paid, "bool"),
                    "unrefunded_capture_count": (len(ev.unrefunded_captures), "int"),
                    "link_conflict_count": (len(ev.link_conflicts), "int"),
                    "unbanked_payout_count": (len(ev.unbanked_payouts), "int"),
                    "transfer_candidate_count": (len(ev.transfer_candidate_lines), "int"),
                },
            )
        ]

        # Link conflicts as facts
        for lc in ev.link_conflicts:
            computed.append(
                _register_dict(
                    self.registry,
                    f"CONFLICT-{lc.conflict.payment_id}",
                    "link_conflicts",
                    {
                        "payment_id": (lc.conflict.payment_id, "id"),
                        "gateway_order_id": (lc.conflict.gateway_order_id, "id"),
                        "oms_order_id": (lc.conflict.oms_order_id, "id"),
                        "other_order_id": (lc.other_order_id, "id"),
                        "both_delivered": (lc.both_delivered, "bool"),
                        "same_payable": (lc.same_payable, "bool"),
                    },
                )
            )

        return {"records": records, "computed": computed}

    # ------------------------------------------------------------------
    # Tool 5: list_unlinked_bank_lines
    # ------------------------------------------------------------------
    def _list_unlinked_bank_lines(self, args: dict[str, Any]) -> dict[str, Any]:
        date_from, err1 = _parse_iso_date(args.get("date_from"), "date_from")
        if err1 is not None or date_from is None:
            return err1 or _tool_error("INVALID_INPUT", "date_from is required (YYYY-MM-DD).")
        date_to, err2 = _parse_iso_date(args.get("date_to"), "date_to")
        if err2 is not None or date_to is None:
            return err2 or _tool_error("INVALID_INPUT", "date_to is required (YYYY-MM-DD).")

        direction = args.get("direction")
        if not isinstance(direction, str) or direction not in VALID_DIRECTIONS:
            return _tool_error("INVALID_INPUT", "direction must be 'CREDIT', 'DEBIT', or 'ANY'.")

        amount_vnd = args.get("amount_vnd")
        if amount_vnd is not None and (
            not isinstance(amount_vnd, int) or isinstance(amount_vnd, bool)
        ):
            return _tool_error("INVALID_INPUT", "amount_vnd must be an integer or null.")

        bank_by_id = {bl.statement_line_id: bl for bl in self._scope.bank_lines}
        matched: list[BankLineClass] = []
        for bc in self._bank_classes:
            # Unlinked means no settlement_id and no unique order_id
            if bc.settlement_id is not None or bc.order_id is not None:
                continue
            if bc.booking_date < date_from or bc.booking_date > date_to:
                continue
            if direction == "CREDIT" and bc.amount_vnd <= 0:
                continue
            if direction == "DEBIT" and bc.amount_vnd >= 0:
                continue
            if amount_vnd is not None and abs(bc.amount_vnd) != abs(amount_vnd):
                continue
            matched.append(bc)

        if len(matched) > MAX_LIST_LIMIT:
            return _tool_error(
                "LIMIT_EXCEEDED",
                f"Query matched {len(matched)} bank lines (limit {MAX_LIST_LIMIT}); "
                "narrow date_from/date_to or amount_vnd.",
            )
        shown = matched

        records: list[dict[str, Any]] = []
        for bc in shown:
            raw_bl = bank_by_id.get(bc.statement_line_id)
            records.append(
                _register_dict(
                    self.registry,
                    bc.statement_line_id,
                    "bank_lines",
                    {
                        "statement_line_id": (bc.statement_line_id, "id"),
                        "booking_date": (_iso_date(bc.booking_date), "date"),
                        "amount_vnd": (bc.amount_vnd, "vnd"),
                        "kind": (bc.kind.value, "code"),
                        "counterparty_kind": (
                            None if raw_bl is None else raw_bl.counterparty_kind.value,
                            "code",
                        ),
                        "candidate_order_count": (len(bc.candidates), "int"),
                    },
                )
            )

        computed = [
            _register_dict(
                self.registry,
                "unlinked_bank_lines:summary",
                "computed_bank_search",
                {
                    "total_matches": (len(matched), "int"),
                    "returned_count": (len(shown), "int"),
                    "truncated": (False, "bool"),
                },
            )
        ]
        return {"records": records, "computed": computed}

    # ------------------------------------------------------------------
    # Tool 6: search_orders
    # ------------------------------------------------------------------
    @staticmethod
    def _matches_search_state(ev: OrderEvidence, payment_state: str) -> bool:
        if payment_state == "ANY":
            return True
        if payment_state == "NO_CAPTURE":
            return len(ev.captures) == 0
        if payment_state == "PENDING_TRANSFER":
            return ev.payment_state.value == "PENDING" and any(
                p.method_code == "TRANSFER" for p in ev.payments
            )
        if payment_state == "CAPTURED_NOT_PAID_OUT":
            return len(ev.captures) > 0 and len(ev.payout_lines) == 0
        if payment_state == "PAID_OUT":
            return len(ev.payout_lines) > 0
        return False

    def _search_orders(self, args: dict[str, Any]) -> dict[str, Any]:
        date_from, err1 = _parse_iso_date(args.get("date_from"), "date_from")
        if err1 is not None:
            return err1
        date_to, err2 = _parse_iso_date(args.get("date_to"), "date_to")
        if err2 is not None:
            return err2

        amount_vnd = args.get("amount_vnd")
        if amount_vnd is not None and (
            not isinstance(amount_vnd, int) or isinstance(amount_vnd, bool)
        ):
            return _tool_error("INVALID_INPUT", "amount_vnd must be an integer or null.")

        payment_state = args.get("payment_state")
        if not isinstance(payment_state, str) or payment_state not in VALID_SEARCH_STATES:
            return _tool_error(
                "INVALID_INPUT",
                "payment_state must be one of ANY, NO_CAPTURE, PENDING_TRANSFER, "
                "CAPTURED_NOT_PAID_OUT, PAID_OUT.",
            )

        matched_ids: list[OrderId] = []
        for oid in sorted(self._scope.orders):
            order = self._scope.orders[oid]
            odate = local_time(order.order_time).date()
            if date_from is not None and odate < date_from:
                continue
            if date_to is not None and odate > date_to:
                continue
            if amount_vnd is not None and order.customer_payable_vnd != amount_vnd:
                continue
            if payment_state != "ANY":
                ev = self._get_evidence(oid)
                if not self._matches_search_state(ev, payment_state):
                    continue
            matched_ids.append(oid)

        if len(matched_ids) > MAX_LIST_LIMIT:
            return _tool_error(
                "LIMIT_EXCEEDED",
                f"Query matched {len(matched_ids)} orders (limit {MAX_LIST_LIMIT}); "
                "narrow amount_vnd, date range, or payment_state.",
            )
        shown = matched_ids

        records: list[dict[str, Any]] = []
        for oid in shown:
            order = self._scope.orders[oid]
            records.append(
                _register_dict(
                    self.registry,
                    order.order_id,
                    "orders",
                    {
                        "order_id": (order.order_id, "id"),
                        "channel_code": (order.channel_code, "code"),
                        "order_time": (_iso_dt(order.order_time), "datetime"),
                        "customer_payable_vnd": (order.customer_payable_vnd, "vnd"),
                        "fulfillment_status": (order.fulfillment_status, "code"),
                        "oms_payment_status": (order.oms_payment_status, "code"),
                    },
                )
            )

        computed = [
            _register_dict(
                self.registry,
                "search_orders:summary",
                "computed_order_search",
                {
                    "total_matches": (len(matched_ids), "int"),
                    "returned_count": (len(shown), "int"),
                    "truncated": (False, "bool"),
                },
            )
        ]
        return {"records": records, "computed": computed}


# ----------------------------------------------------------------------
# Strict Anthropic Tool Schemas (sorted alphabetically by name)
# ----------------------------------------------------------------------
TOOL_DEFINITIONS: tuple[ToolDefinition, ...] = (
    ToolDefinition(
        name="compare_contract_rows",
        description=(
            "Compare every contract row for this order's provider and payment method against "
            "the fee charged on the payout and the fee booked in the merchant's sub-ledger."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "Order ID within this merchant's scope.",
                }
            },
            "required": ["order_id"],
            "additionalProperties": False,
        },
    ),
    ToolDefinition(
        name="get_cash_drawer_day",
        description=(
            "Return the merchant's cash drawer count (expected, counted, variance) and "
            "captured cash payment totals for a given business date."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "business_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Business date in ISO format (YYYY-MM-DD).",
                }
            },
            "required": ["business_date"],
            "additionalProperties": False,
        },
    ),
    ToolDefinition(
        name="get_journal",
        description=(
            "Return all accounting journal entries and receivable sub-ledger figures for one "
            "order in this merchant's scope."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "Order ID within this merchant's scope.",
                }
            },
            "required": ["order_id"],
            "additionalProperties": False,
        },
    ),
    ToolDefinition(
        name="get_order_dossier",
        description=(
            "Return the complete read-only fact sheet for one order: order record, linked "
            "payments, settlement lines, refunds, shipment, tied bank lines, receivable row, "
            "link conflicts, and contractual forecast figures (never verdicts or exposures)."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "Order ID within this merchant's scope.",
                }
            },
            "required": ["order_id"],
            "additionalProperties": False,
        },
    ),
    ToolDefinition(
        name="list_unlinked_bank_lines",
        description=(
            "List bank statement lines for this merchant that are not linked to any payout "
            "or uniquely matched order, inside a date window (max 20 records)."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "date_from": {
                    "type": "string",
                    "format": "date",
                    "description": "Start booking date (YYYY-MM-DD).",
                },
                "date_to": {
                    "type": "string",
                    "format": "date",
                    "description": "End booking date (YYYY-MM-DD).",
                },
                "direction": {
                    "type": "string",
                    "enum": ["CREDIT", "DEBIT", "ANY"],
                    "description": "Direction filter: CREDIT, DEBIT, or ANY.",
                },
                "amount_vnd": {
                    "anyOf": [{"type": "integer"}, {"type": "null"}],
                    "description": "Exact positive amount in VND, or null for any amount.",
                },
            },
            "required": ["date_from", "date_to", "direction", "amount_vnd"],
            "additionalProperties": False,
        },
    ),
    ToolDefinition(
        name="search_orders",
        description=(
            "Search orders within this merchant's scope by optional customer payable amount, "
            "creation date range, and payment state (max 20 order summaries)."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "amount_vnd": {
                    "anyOf": [{"type": "integer"}, {"type": "null"}],
                    "description": "Exact customer_payable_vnd amount, or null.",
                },
                "date_from": {
                    "anyOf": [{"type": "string", "format": "date"}, {"type": "null"}],
                    "description": "Start order creation date (YYYY-MM-DD), or null.",
                },
                "date_to": {
                    "anyOf": [{"type": "string", "format": "date"}, {"type": "null"}],
                    "description": "End order creation date (YYYY-MM-DD), or null.",
                },
                "payment_state": {
                    "type": "string",
                    "enum": [
                        "ANY",
                        "NO_CAPTURE",
                        "PENDING_TRANSFER",
                        "CAPTURED_NOT_PAID_OUT",
                        "PAID_OUT",
                    ],
                    "description": "Payment state filter.",
                },
            },
            "required": ["amount_vnd", "date_from", "date_to", "payment_state"],
            "additionalProperties": False,
        },
    ),
)
