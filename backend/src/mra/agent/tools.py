"""Six read-only merchant-scoped tools for the Investigation Agent.

Matches docs/proposal/agent-contracts.md sections 2 and 3.
Strictly imports NO verdict/sizing/pipeline/guard/workflow modules.
Every tool reads through one MerchantScope and populates a per-investigation FactRegistry.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from mra.agent.types import FactRegistry
from mra.core.bank_lines import BankLineClass, classify_bank_lines
from mra.core.calendar import local_time
from mra.core.evidence import CASH_METHOD, TRANSFER_METHOD, OrderEvidence, build_evidence
from mra.core.forecast import CAPTURE_STATUS, forecast_order, price_under_contract
from mra.core.match import MatchSet, match_scope
from mra.core.params import DEFAULT_PARAMS, RuleParams
from mra.core.records import OrderId
from mra.core.scope import MerchantScope

ToolFn = Callable[[dict[str, Any]], dict[str, Any]]

MAX_LIST_LIMIT = 20
MAX_CODE_LEN = 64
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


def _clean_code(value: str | None) -> str | None:
    """Sanitize short code/status strings from loaded records (X-10)."""
    if value is None:
        return None
    cleaned = "".join(ch for ch in value if ch.isprintable() and ch not in "\r\n\t").strip()
    return cleaned[:MAX_CODE_LEN]


def _parse_iso_date(raw: Any, field_name: str) -> tuple[date | None, dict[str, Any] | None]:
    if raw is None:
        return None, None
    if not isinstance(raw, str):
        return None, _tool_error("INVALID_INPUT", f"{field_name} must be an ISO date string.")
    try:
        return date.fromisoformat(raw), None
    except ValueError:
        return None, _tool_error(
            "INVALID_INPUT", f"{field_name} is not a valid ISO date (YYYY-MM-DD)."
        )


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
    *,
    labels_by_field: dict[str, tuple[str, ...]] | None = None,
) -> dict[str, Any]:
    """Register fields in FactRegistry and return section 3.1 record envelope."""
    registry.register_record(record_id, table=table)
    field_map: dict[str, Any] = {}
    for field_name in sorted(fields):
        val, vtype = fields[field_name]
        if vtype == "code" and isinstance(val, str):
            val = _clean_code(val)
        field_map[field_name] = val
        if val is not None:
            lbls = () if labels_by_field is None else labels_by_field.get(field_name, ())
            registry.register_field(record_id, field_name, val, vtype, table=table, labels=lbls)
    return {"id": record_id, "table": table, "fields": field_map}


def _register_computed_entry(
    registry: FactRegistry,
    comp_id: str,
    table: str,
    fields: dict[str, tuple[Any, str]],
    *,
    labels_by_field: dict[str, tuple[str, ...]] | None = None,
) -> dict[str, Any]:
    """Register fields in FactRegistry and return section 3.1 computed envelope."""
    registry.register_record(comp_id, table=table)
    field_map: dict[str, Any] = {}
    for field_name in sorted(fields):
        val, vtype = fields[field_name]
        if vtype == "code" and isinstance(val, str):
            val = _clean_code(val)
        field_map[field_name] = val
        if val is not None:
            lbls = () if labels_by_field is None else labels_by_field.get(field_name, ())
            registry.register_field(comp_id, field_name, val, vtype, table=table, labels=lbls)
    return {"id": comp_id, "fields": field_map}


def scope_record_ids(scope: MerchantScope) -> frozenset[str]:
    """All record identifiers belonging to this merchant's scope (for C9, X-28)."""
    ids: set[str] = {
        scope.merchant.merchant_id,
        "search_orders:summary",
        "unlinked_bank_lines:summary",
    }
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
        self._not_found_count = 0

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
    def not_found_count(self) -> int:
        """Number of NOT_FOUND responses recorded on this toolbox (X-12 scope probe audit)."""
        return self._not_found_count

    @property
    def tool_names(self) -> tuple[str, ...]:
        return tuple(sorted(self._handlers))

    def definitions(self) -> tuple[ToolDefinition, ...]:
        return TOOL_DEFINITIONS

    def call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        handler = self._handlers.get(name)
        if handler is None:
            return _tool_error("INVALID_INPUT", "Unknown tool name.")
        if not isinstance(arguments, dict):
            return _tool_error("INVALID_INPUT", "Tool arguments must be a JSON object.")
        return handler(arguments)

    def _not_found(self, message: str) -> dict[str, Any]:
        self._not_found_count += 1
        return _tool_error("NOT_FOUND", message)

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
            return self._not_found("No such order for this merchant.")

        ev = self._get_evidence(order_id)
        order = ev.order
        contracts_by_id = {c.contract_id: c for c in self._scope.contracts}
        records: list[dict[str, Any]] = []

        for cmp in ev.fee_comparisons:
            row = contracts_by_id.get(cmp.contract_id)
            if row is not None:
                fb = price_under_contract(order, row)
                commission_vnd: int | None = fb.commission_vnd
                payout_ded_vnd: int | None = fb.payout_deduction_vnd
                net_vnd: int | None = (
                    order.customer_payable_vnd
                    - fb.processing_fee_vnd
                    - fb.commission_vnd
                    - fb.payout_deduction_vnd
                )
                rail_code: str | None = row.rail_code
            else:
                commission_vnd = None
                payout_ded_vnd = None
                net_vnd = None
                rail_code = None

            records.append(
                _register_record_entry(
                    self.registry,
                    cmp.contract_id,
                    "contracts",
                    {
                        "contract_id": (cmp.contract_id, "id"),
                        "rail_code": (rail_code, "code"),
                        "fee_vnd": (cmp.fee_vnd, "vnd"),
                        "commission_vnd": (commission_vnd, "vnd"),
                        "payout_deduction_vnd": (payout_ded_vnd, "vnd"),
                        "net_vnd": (net_vnd, "vnd"),
                        "effective_from": (_iso_date(cmp.effective_from), "date"),
                        "effective_to": (_iso_date(cmp.effective_to), "date"),
                        "in_force": (cmp.in_force, "bool"),
                        "superseded": (cmp.superseded, "bool"),
                        "equals_charged_fee": (cmp.equals_charged_fee, "bool"),
                        "equals_booked_fee": (cmp.equals_booked_fee, "bool"),
                    },
                )
            )

        entitlement_labels = tuple(lbl.value for lbl in ev.forecast.labels)
        computed = [
            _register_computed_entry(
                self.registry,
                f"{order_id}:fee_compare",
                "computed_fee_comparison",
                {
                    "order_id": (order_id, "id"),
                    "charged_fee_vnd": (ev.charged_fee_vnd, "vnd"),
                    "booked_fee_vnd": (ev.booked_fee_vnd, "vnd"),
                    "forecast_fee_vnd": (
                        None if ev.forecast.fees is None else ev.forecast.fees.processing_fee_vnd,
                        "vnd",
                    ),
                    "entitlement_labels": (list(entitlement_labels), "code"),
                    "contract_row_count": (len(ev.fee_comparisons), "int"),
                },
                labels_by_field={"forecast_fee_vnd": entitlement_labels},
            )
        ]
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
            return self._not_found("No cash drawer record for that business date.")

        records: list[dict[str, Any]] = []
        for idx, cd in enumerate(matching, start=1):
            rec_id = (
                f"CASH-{bdate.isoformat()}"
                if len(matching) == 1
                else f"CASH-{bdate.isoformat()}-{idx}"
            )
            records.append(
                _register_record_entry(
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

        # W-1 & W-21: list cash orders of this business day and use engine's CashDayFact
        day_cash_order_ids: list[OrderId] = []
        for pay in self._scope.payments:
            if (
                pay.method_code == CASH_METHOD
                and pay.status == CAPTURE_STATUS
                and local_time(pay.completed_at or pay.initiated_at).date() == bdate
            ):
                oid = self._links.order_of_payment.get(pay.payment_id)
                if oid is not None and oid not in day_cash_order_ids:
                    day_cash_order_ids.append(oid)
        day_cash_order_ids.sort()

        day_cash_total_vnd = 0
        for oid in day_cash_order_ids:
            ev = self._get_evidence(oid)
            if ev.cash_day is not None:
                day_cash_total_vnd = ev.cash_day.day_cash_payments_vnd
            order = self._scope.orders[oid]
            records.append(
                _register_record_entry(
                    self.registry,
                    order.order_id,
                    "orders",
                    {
                        "order_id": (order.order_id, "id"),
                        "channel_code": (order.channel_code, "code"),
                        "order_time": (_iso_dt(order.order_time), "datetime"),
                        "customer_payable_vnd": (order.customer_payable_vnd, "vnd"),
                        "fulfillment_status": (order.fulfillment_status, "code"),
                    },
                )
            )

        computed = [
            _register_computed_entry(
                self.registry,
                f"CASH-SUM-{bdate.isoformat()}",
                "computed_cash_day",
                {
                    "business_date": (_iso_date(bdate), "date"),
                    "cash_order_count": (len(day_cash_order_ids), "int"),
                    "day_cash_payments_vnd": (day_cash_total_vnd, "vnd"),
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
            return self._not_found("No such order for this merchant.")

        account_names = {a.account_code: a.account_name for a in self._scope.reference.accounts}
        lines = [jl for jl in self._scope.journal if jl.order_id == order_id]
        records: list[dict[str, Any]] = []
        for jl in lines:
            rec_id = f"{jl.journal_id}:{jl.line_no}"
            records.append(
                _register_record_entry(
                    self.registry,
                    rec_id,
                    "journal",
                    {
                        "journal_id": (jl.journal_id, "id"),
                        "line_no": (jl.line_no, "int"),
                        "posted_at": (_iso_dt(jl.posted_at), "datetime"),
                        "order_id": (jl.order_id, "id"),
                        "account_code": (jl.account_code, "code"),
                        "account_name": (account_names.get(jl.account_code), "code"),
                        "debit_vnd": (jl.debit_vnd, "vnd"),
                        "credit_vnd": (jl.credit_vnd, "vnd"),
                    },
                )
            )

        rec_row = self._scope.receivables.get(order_id)
        computed: list[dict[str, Any]] = []
        if rec_row is not None:
            computed.append(
                _register_computed_entry(
                    self.registry,
                    f"AR-{order_id}",
                    "receivables",
                    {
                        "order_id": (order_id, "id"),
                        "invoice_ar_vnd": (rec_row.invoice_ar_vnd, "vnd"),
                        "fee_booked_vnd": (rec_row.fee_booked_vnd, "vnd"),
                        "commission_booked_vnd": (rec_row.commission_booked_vnd, "vnd"),
                        "withholding_booked_vnd": (rec_row.withholding_booked_vnd, "vnd"),
                        "shipping_expense_booked_vnd": (
                            rec_row.shipping_expense_booked_vnd,
                            "vnd",
                        ),
                        "open_ar_vnd": (rec_row.open_ar_vnd, "vnd"),
                        "revenue_511_vnd": (rec_row.revenue_511_vnd, "vnd"),
                        "vat_amount_vnd": (rec_row.vat_amount_vnd, "vnd"),
                        "liability_3387_vnd": (rec_row.liability_3387_vnd, "vnd"),
                    },
                )
            )
        computed.append(
            _register_computed_entry(
                self.registry,
                f"{order_id}:journal_summary",
                "computed_journal_summary",
                {
                    "order_id": (order_id, "id"),
                    "entry_count": (len(lines), "int"),
                },
            )
        )
        return {"records": records, "computed": computed}

    # ------------------------------------------------------------------
    # Tool 4: get_order_dossier
    # ------------------------------------------------------------------
    def _payment_fields(self, pay: Any) -> dict[str, tuple[Any, str]]:
        """Build payment record fields without ever exposing out-of-scope order IDs (W-6)."""
        oms_in_scope = pay.order_id in self._scope.orders
        return {
            "payment_id": (pay.payment_id, "id"),
            "oms_order_id": (pay.order_id if oms_in_scope else None, "id"),
            "oms_link_in_scope": (oms_in_scope, "bool"),
            "provider_code": (pay.provider_code, "code"),
            "method_code": (pay.method_code, "code"),
            "provider_order_ref": (pay.provider_order_ref, "id"),
            "provider_txn_id": (pay.provider_txn_id, "id"),
            "status": (pay.status, "code"),
            "amount_vnd": (pay.amount_vnd, "vnd"),
            "initiated_at": (_iso_dt(pay.initiated_at), "datetime"),
            "completed_at": (_iso_dt(pay.completed_at), "datetime"),
        }

    def _get_order_dossier(self, args: dict[str, Any]) -> dict[str, Any]:
        order_id_raw = args.get("order_id")
        if not isinstance(order_id_raw, str) or not order_id_raw:
            return _tool_error("INVALID_INPUT", "order_id is required.")
        order_id = OrderId(order_id_raw)
        if order_id not in self._scope.orders:
            return self._not_found("No such order for this merchant.")

        ev = self._get_evidence(order_id)
        order = ev.order
        records: list[dict[str, Any]] = []

        # Order record (strictly no buyer PII; includes cancelled_at & einvoice_status per W-21)
        records.append(
            _register_record_entry(
                self.registry,
                order.order_id,
                "orders",
                {
                    "order_id": (order.order_id, "id"),
                    "channel_code": (order.channel_code, "code"),
                    "channel_order_ref": (order.channel_order_ref, "id"),
                    "order_time": (_iso_dt(order.order_time), "datetime"),
                    "delivered_at": (_iso_dt(order.delivered_at), "datetime"),
                    "cancelled_at": (_iso_dt(order.cancelled_at), "datetime"),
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
                    "oms_paid_amount_vnd": (order.oms_paid_amount_vnd, "vnd"),
                    "einvoice_status": (order.einvoice_status, "code"),
                },
            )
        )

        # Linked payments (gateway-linked + OMS-linked)
        seen_payments: set[str] = set()
        for pay in (*ev.payments, *self._links.payments_by_oms_order.get(order_id, ())):
            if pay.payment_id in seen_payments:
                continue
            seen_payments.add(pay.payment_id)
            records.append(
                _register_record_entry(
                    self.registry, pay.payment_id, "payments", self._payment_fields(pay)
                )
            )

        # Settlement lines & parent settlements
        seen_settlements: set[str] = set()
        for sl in ev.payout_lines:
            records.append(
                _register_record_entry(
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
                    _register_record_entry(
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
                _register_record_entry(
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
                _register_record_entry(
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
                _register_record_entry(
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
                _register_record_entry(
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
                _register_record_entry(
                    self.registry,
                    f"AR-{order_id}",
                    "receivables",
                    {
                        "order_id": (order_id, "id"),
                        "invoice_ar_vnd": (ar.invoice_ar_vnd, "vnd"),
                        "fee_booked_vnd": (ar.fee_booked_vnd, "vnd"),
                        "commission_booked_vnd": (ar.commission_booked_vnd, "vnd"),
                        "withholding_booked_vnd": (ar.withholding_booked_vnd, "vnd"),
                        "shipping_expense_booked_vnd": (ar.shipping_expense_booked_vnd, "vnd"),
                        "open_ar_vnd": (ar.open_ar_vnd, "vnd"),
                        "revenue_511_vnd": (ar.revenue_511_vnd, "vnd"),
                    },
                )
            )

        # W-5: carry entitlement labels (ASSUMED_CARD_RAIL, PROJECTION) on both payload & registry
        fc = ev.forecast
        lbl_list: list[str] = [lbl.value for lbl in fc.labels]
        if ev.projection is not None:
            if "PROJECTION" not in lbl_list:
                lbl_list.append("PROJECTION")
            if ev.projection.assumed_card_rail and "ASSUMED_CARD_RAIL" not in lbl_list:
                lbl_list.append("ASSUMED_CARD_RAIL")
        entitlement_labels = tuple(lbl_list)

        labelled_fields = {
            fname: entitlement_labels
            for fname in (
                "contractual_net_vnd",
                "expected_fee_vnd",
                "expected_commission_vnd",
                "expected_payout_date",
                "projected_net_vnd",
                "projected_payout_date",
            )
        }

        computed: list[dict[str, Any]] = [
            _register_computed_entry(
                self.registry,
                f"{order_id}:facts",
                "computed_order_facts",
                {
                    "order_id": (order_id, "id"),
                    "payment_state": (ev.payment_state.value, "code"),
                    "cutoff_date": (_iso_date(self._params.cutoff_date.value), "date"),
                    "cutoff_inside_window": (ev.cutoff_inside_window, "bool"),
                    "entitlement_labels": (list(entitlement_labels), "code"),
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
                labels_by_field=labelled_fields,
            )
        ]

        # Link conflicts as facts (guaranteed in-scope by core/match.py)
        for lc in ev.link_conflicts:
            computed.append(
                _register_computed_entry(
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
        if date_from > date_to:
            return _tool_error("INVALID_INPUT", "date_from must not be after date_to.")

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
            # Unlinked to any payout (may still be tied to an order, per W-21)
            if bc.settlement_id is not None:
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

        records: list[dict[str, Any]] = []
        for bc in matched:
            raw_bl = bank_by_id.get(bc.statement_line_id)
            records.append(
                _register_record_entry(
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
                        "tied_order_id": (bc.order_id, "id"),
                        "text_names_same_order": (bc.text_names_same_order, "bool"),
                        "candidate_order_count": (len(bc.candidates), "int"),
                    },
                )
            )

        computed = [
            _register_computed_entry(
                self.registry,
                "unlinked_bank_lines:summary",
                "computed_bank_search",
                {
                    "total_matches": (len(matched), "int"),
                    "returned_count": (len(matched), "int"),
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
                p.method_code == TRANSFER_METHOD for p in ev.payments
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
        if date_from is not None and date_to is not None and date_from > date_to:
            return _tool_error("INVALID_INPUT", "date_from must not be after date_to.")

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

        records: list[dict[str, Any]] = []
        for oid in matched_ids:
            order = self._scope.orders[oid]
            records.append(
                _register_record_entry(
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
            _register_computed_entry(
                self.registry,
                "search_orders:summary",
                "computed_order_search",
                {
                    "total_matches": (len(matched_ids), "int"),
                    "returned_count": (len(matched_ids), "int"),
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
            "Price this order under every contract row the merchant has with the order's "
            "payment provider, including rows no longer in force and both card rails. "
            "Returns fee, commission, payout deduction, net, in-force status, and comparisons "
            "against charged and booked fees."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "An order id of this merchant.",
                }
            },
            "required": ["order_id"],
            "additionalProperties": False,
        },
    ),
    ToolDefinition(
        name="get_cash_drawer_day",
        description=(
            "Return the end-of-day cash count of this merchant for one business date: "
            "expected cash, counted cash, variance, and the cash orders of that day."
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
            "Return the journal lines the merchant posted for this order (account code, "
            "account name, debit, credit) and the receivable sub-ledger row."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "An order id of this merchant.",
                }
            },
            "required": ["order_id"],
            "additionalProperties": False,
        },
    ),
    ToolDefinition(
        name="get_order_dossier",
        description=(
            "Return everything recorded about one order of this merchant: order, payments, "
            "payout lines, payout, receivable, shipment, refunds, link conflicts, and "
            "contractual entitlement with labels (never verdicts or exposures)."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "An order id of this merchant.",
                }
            },
            "required": ["order_id"],
            "additionalProperties": False,
        },
    ),
    ToolDefinition(
        name="list_unlinked_bank_lines",
        description=(
            "List this merchant's bank statement lines not linked to any payout inside a "
            "date window (max 20 records). Free-text descriptions are never returned."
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
            "Find other orders of this merchant by amount, date range and payment state "
            "(max 20 order summaries)."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "amount_vnd": {
                    "anyOf": [{"type": "integer"}, {"type": "null"}],
                    "description": "Exact customer payable to match, or null.",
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
