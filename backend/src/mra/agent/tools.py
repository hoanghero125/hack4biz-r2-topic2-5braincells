"""Six read-only merchant-scoped tools for the Investigation Agent.

Matches docs/proposal/agent-contracts.md sections 2 and 3 and design 4.3.
Every tool reads through one MerchantScope and populates a per-investigation FactRegistry, and
every figure and date it returns is the core's.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime

from mra.agent.schema import TOKEN, JsonValue
from mra.agent.types import FactRegistry, ValueType
from mra.core.bank_lines import BankLineClass, classify_bank_lines
from mra.core.calendar import local_time
from mra.core.comparisons import order_comparisons
from mra.core.evidence import (
    TRANSFER_METHOD,
    OrderEvidence,
    PaymentState,
    build_evidence,
    cash_day_orders,
)
from mra.core.forecast import forecast_order, net_under_contract, price_under_contract
from mra.core.match import MatchSet, match_scope
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS, AgentParams, RuleParams
from mra.core.records import OrderId
from mra.core.scope import MerchantScope, scope_record_ids

logger = logging.getLogger(__name__)

ToolFn = Callable[[dict[str, JsonValue]], dict[str, JsonValue]]
FieldSpec = Mapping[str, tuple[object, str]]

_DATE_FORM = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")  # nothing but YYYY-MM-DD
VALID_DIRECTIONS: frozenset[str] = frozenset({"CREDIT", "DEBIT", "ANY"})
VALID_SEARCH_STATES: frozenset[str] = frozenset(
    {"ANY", "NO_CAPTURE", "PENDING_TRANSFER", "CAPTURED_NOT_PAID_OUT", "PAID_OUT"}
)

# The value types whose text is an identifier or a code: one plain token, or nothing
# (agent-contracts 3.1).
_TOKEN_TYPES: frozenset[str] = frozenset({ValueType.ID.value, ValueType.CODE.value})

# Fields of the calc block that name the order or the contract, or give a reason: they rest on no
# assumed rail and carry no label (agent-contracts 3.1).
_CALC_UNLABELLED: frozenset[str] = frozenset({"order_id", "contract_id", "forecast_blank_reason"})


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    """Anthropic tool schema definition (strict: true)."""

    name: str
    description: str
    input_schema: dict[str, JsonValue]

    def to_anthropic_dict(self) -> dict[str, JsonValue]:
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


def _parse_iso_date(
    raw: JsonValue, field_name: str
) -> tuple[date | None, dict[str, JsonValue] | None]:
    if raw is None:
        return None, None
    if not isinstance(raw, str):
        return None, _tool_error("INVALID_INPUT", f"{field_name} must be an ISO date string.")
    invalid = _tool_error("INVALID_INPUT", f"{field_name} is not a valid ISO date (YYYY-MM-DD).")
    if _DATE_FORM.fullmatch(raw) is None:
        return None, invalid
    try:
        return date.fromisoformat(raw), None
    except ValueError:
        return None, invalid


def _tool_error(code: str, message: str) -> dict[str, JsonValue]:
    return {"error": {"code": code, "message": message}}


def is_tool_error(payload: Mapping[str, JsonValue]) -> bool:
    """Whether a tool payload is an error envelope, the answer of a tool that cannot answer: an
    `error` object holding a `code` and a `message`."""
    return isinstance(payload.get("error"), dict)


class MerchantToolbox:
    """The six tools of one investigation, bound to one merchant's `MerchantScope` and one fact
    registry: they read that merchant's records only, change nothing, and register each record
    and computed block they return."""

    def __init__(
        self,
        scope: MerchantScope,
        registry: FactRegistry | None = None,
        params: RuleParams = DEFAULT_PARAMS,
        agent_params: AgentParams = DEFAULT_AGENT_PARAMS,
        links: MatchSet | None = None,
        bank_classes: tuple[BankLineClass, ...] | None = None,
    ) -> None:
        self._scope = scope
        self.registry = registry if registry is not None else FactRegistry()
        self._params = params
        self._agent_params = agent_params
        self._links = links if links is not None else match_scope(scope)
        self._bank_classes = (
            bank_classes
            if bank_classes is not None
            else tuple(classify_bank_lines(scope, self._links, params))
        )
        self._evidence_cache: dict[OrderId, OrderEvidence] = {}
        self._probe_count = 0
        self._loaded_ids = scope_record_ids(scope)
        self._token = re.compile(f"{TOKEN}{{1,{params.identifier_max_length.value}}}")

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
    def probe_count(self) -> int:
        """Requests that named an order id outside this scope (design 4.3, 4.8)."""
        return self._probe_count

    @property
    def tool_names(self) -> tuple[str, ...]:
        return tuple(sorted(self._handlers))

    def definitions(self) -> tuple[ToolDefinition, ...]:
        return TOOL_DEFINITIONS

    def call(self, name: str, arguments: Mapping[str, JsonValue]) -> dict[str, JsonValue]:
        handler = self._handlers.get(name)
        if handler is None:
            return _tool_error("INVALID_INPUT", "Unknown tool name.")
        if not isinstance(arguments, Mapping):
            return _tool_error("INVALID_INPUT", "Tool arguments must be a JSON object.")
        return handler(dict(arguments))

    def _probe(self, tool: str) -> dict[str, JsonValue]:
        """A call that names an order id outside this merchant's scope is answered NOT_FOUND; the
        probe is counted and logged, the input never."""
        self._probe_count += 1
        logger.warning(
            "scope probe: merchant=%s tool=%s count=%d", self.merchant_id, tool, self._probe_count
        )
        return _tool_error("NOT_FOUND", "No such order for this merchant.")

    @staticmethod
    def _not_found(message: str) -> dict[str, JsonValue]:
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
    # The one builder: the envelope and the registry are written together (agent-contracts 3.1)
    # ------------------------------------------------------------------
    def _emit(
        self,
        block_id: str,
        table: str,
        fields: FieldSpec,
        *,
        sources: tuple[str, ...],
        is_record: bool,
        labels_by_field: Mapping[str, tuple[str, ...]] | None = None,
        names: frozenset[str] = frozenset(),
    ) -> dict[str, JsonValue]:
        """A tool returns each record or computed block as an envelope and registers it in the
        fact registry: the block's id, the table for a loaded record, then its fields, with
        `labels` and `withheld` when there are any.

        An id or code that is not one plain token is returned `null` and listed in `withheld`. A
        field that holds the id of a loaded record is kept only when that id is in this merchant's
        scope, else `null`. A list is returned and never registered. A value of `None` is not
        registered. Labels go on the non-null fields they are given for, in both places."""
        self.registry.add_record(block_id, table, sources)
        out_fields: dict[str, JsonValue] = {}
        out_labels: dict[str, JsonValue] = {}
        withheld: list[JsonValue] = []
        for name in sorted(fields):
            value, vtype = fields[name]
            if isinstance(value, list):
                out_fields[name] = list(value)
                continue
            if name in names and isinstance(value, str) and value not in self._loaded_ids:
                value = None
            if (
                value is not None
                and vtype in _TOKEN_TYPES
                and (not isinstance(value, str) or self._token.fullmatch(value) is None)
            ):
                withheld.append(name)
                value = None
            if value is None:
                out_fields[name] = None
                continue
            if not isinstance(value, (int, str, bool)):
                raise TypeError(f"{block_id}.{name} is not a registrable value")
            labels = tuple(sorted(set((labels_by_field or {}).get(name, ()))))
            self.registry.add_field(
                block_id,
                name,
                value,
                ValueType(vtype),
                names_record=name in names,
                labels=labels,
            )
            out_fields[name] = value
            if labels:
                out_labels[name] = list(labels)
        envelope: dict[str, JsonValue] = {"id": block_id}
        if is_record:
            envelope["table"] = table
        envelope["fields"] = out_fields
        if out_labels:
            envelope["labels"] = out_labels
        if withheld:
            envelope["withheld"] = withheld
        return envelope

    def _record(
        self,
        record_id: str,
        table: str,
        fields: FieldSpec,
        *,
        labels_by_field: Mapping[str, tuple[str, ...]] | None = None,
        names: frozenset[str] = frozenset(),
    ) -> dict[str, JsonValue]:
        """A loaded record is returned and registered under its own id (agent-contracts 3.1)."""
        return self._emit(
            record_id,
            table,
            fields,
            sources=(record_id,),
            is_record=True,
            labels_by_field=labels_by_field,
            names=names,
        )

    def _block(
        self,
        block_id: str,
        table: str,
        fields: FieldSpec,
        *,
        sources: tuple[str, ...] | None = None,
        labels_by_field: Mapping[str, tuple[str, ...]] | None = None,
        names: frozenset[str] = frozenset(),
    ) -> dict[str, JsonValue]:
        """A computed block is returned and registered under its own id; its sources are the
        loaded ids it was built from (agent-contracts 3.1)."""
        return self._emit(
            block_id,
            table,
            fields,
            sources=(block_id,) if sources is None else sources,
            is_record=False,
            labels_by_field=labels_by_field,
            names=names,
        )

    # ------------------------------------------------------------------
    # Tool 1: compare_contract_rows
    # ------------------------------------------------------------------
    def _compare_contract_rows(self, args: dict[str, JsonValue]) -> dict[str, JsonValue]:
        order_id_raw = args.get("order_id")
        if not isinstance(order_id_raw, str) or not order_id_raw:
            return _tool_error("INVALID_INPUT", "order_id is required.")
        order_id = OrderId(order_id_raw)
        if order_id not in self._scope.orders:
            return self._probe("compare_contract_rows")

        ev = self._get_evidence(order_id)
        order = ev.order
        contracts_by_id = {c.contract_id: c for c in self._scope.contracts}
        records: list[JsonValue] = []
        computed: list[JsonValue] = []

        for cmp in ev.fee_comparisons:
            row = contracts_by_id[cmp.contract_id]
            # The row's own fields only; its prices for this order are in the block below.
            records.append(
                self._record(
                    row.contract_id,
                    "contracts",
                    {
                        "contract_id": (row.contract_id, "id"),
                        "rail_code": (row.rail_code, "code"),
                        "provider_code": (row.provider_code, "code"),
                        "method_code": (row.method_code, "code"),
                        "effective_from": (_iso_date(row.effective_from), "date"),
                        "effective_to": (_iso_date(row.effective_to), "date"),
                        "percent_bps": (row.percent_bps, "bps"),
                        "fixed_fee_vnd": (row.fixed_fee_vnd, "vnd"),
                        "commission_bps": (row.commission_bps, "bps"),
                        "payment_fee_bps": (row.payment_fee_bps, "bps"),
                        "withholding_bps": (row.withholding_bps, "bps"),
                        "sla_business_days": (row.sla_business_days, "int"),
                        "cutoff_hour": (row.cutoff_hour, "int"),
                    },
                    names=frozenset({"contract_id"}),
                )
            )
            priced = price_under_contract(order, row)
            computed.append(
                self._block(
                    f"price.{order_id}.{row.contract_id}",
                    "computed_price",
                    {
                        "fee_vnd": (priced.processing_fee_vnd, "vnd"),
                        "commission_vnd": (priced.commission_vnd, "vnd"),
                        "payout_deduction_vnd": (priced.payout_deduction_vnd, "vnd"),
                        "net_vnd": (net_under_contract(order, row), "vnd"),
                        "in_force": (cmp.in_force, "bool"),
                        "superseded": (cmp.superseded, "bool"),
                        "equals_charged_fee": (cmp.equals_charged_fee, "bool"),
                        "equals_booked_fee": (cmp.equals_booked_fee, "bool"),
                    },
                    sources=(order_id, row.contract_id),
                )
            )

        fees = ev.forecast.fees
        computed.append(
            self._block(
                f"fees.{order_id}",
                "computed_fees",
                {
                    "charged_fee_vnd": (ev.charged_fee_vnd, "vnd"),
                    "booked_fee_vnd": (ev.booked_fee_vnd, "vnd"),
                    "forecast_fee_vnd": (None if fees is None else fees.processing_fee_vnd, "vnd"),
                },
                sources=(order_id,),
                labels_by_field={
                    "forecast_fee_vnd": tuple(label.value for label in ev.forecast.labels)
                },
            )
        )
        return {"records": records, "computed": computed}

    # ------------------------------------------------------------------
    # Tool 2: get_cash_drawer_day
    # ------------------------------------------------------------------
    def _get_cash_drawer_day(self, args: dict[str, JsonValue]) -> dict[str, JsonValue]:
        bdate, err = _parse_iso_date(args.get("business_date"), "business_date")
        if err is not None or bdate is None:
            return err or _tool_error("INVALID_INPUT", "business_date is required.")

        day = cash_day_orders(self._scope, self._links, bdate)
        drawer = day.drawer
        if drawer is None:
            return self._not_found("No cash drawer record for that business date.")

        day_id = bdate.isoformat()
        records: list[JsonValue] = [
            self._record(
                day_id,
                "cash_days",
                {
                    "business_date": (day_id, "date"),
                    "expected_cash_vnd": (drawer.expected_cash_vnd, "vnd"),
                    "counted_cash_vnd": (drawer.counted_cash_vnd, "vnd"),
                    "variance_vnd": (drawer.variance_vnd, "vnd"),
                },
            )
        ]
        # A day with more orders than the limit lists none of them: the count and total say it all.
        listed = len(day.order_ids) <= self._agent_params.result_record_limit.value
        if listed:
            for oid in day.order_ids:
                order = self._scope.orders[oid]
                records.append(
                    self._record(
                        order.order_id,
                        "orders",
                        {
                            "order_id": (order.order_id, "id"),
                            "channel_code": (order.channel_code, "code"),
                            "order_time": (_iso_dt(order.order_time), "datetime"),
                            "customer_payable_vnd": (order.customer_payable_vnd, "vnd"),
                            "fulfillment_status": (order.fulfillment_status, "code"),
                        },
                        names=frozenset({"order_id"}),
                    )
                )

        computed: list[JsonValue] = [
            self._block(
                f"cash_day_orders.{day_id}",
                "computed_cash_day",
                {
                    "order_count": (len(day.order_ids), "int"),
                    "total_vnd": (day.total_vnd, "vnd"),
                    "orders_listed": (listed, "bool"),
                },
                sources=(day_id, *(day.order_ids if listed else ())),
            )
        ]
        return {"records": records, "computed": computed}

    # ------------------------------------------------------------------
    # Tool 3: get_journal
    # ------------------------------------------------------------------
    def _get_journal(self, args: dict[str, JsonValue]) -> dict[str, JsonValue]:
        order_id_raw = args.get("order_id")
        if not isinstance(order_id_raw, str) or not order_id_raw:
            return _tool_error("INVALID_INPUT", "order_id is required.")
        order_id = OrderId(order_id_raw)
        if order_id not in self._scope.orders:
            return self._probe("get_journal")

        # An account is named by its role in the ledger, never by its name (agent-contracts 3).
        roles = {code: role for role, code in self._params.ledger_accounts.value}
        records: list[JsonValue] = []
        for jl in self._scope.journal:
            if jl.order_id != order_id:
                continue
            records.append(
                self._emit(
                    f"{jl.journal_id}:{jl.line_no}",
                    "journal",
                    {
                        "journal_id": (jl.journal_id, "id"),
                        "line_no": (jl.line_no, "int"),
                        "posted_at": (_iso_dt(jl.posted_at), "datetime"),
                        "account_code": (jl.account_code, "code"),
                        "account_role": (roles.get(jl.account_code), "code"),
                        "debit_vnd": (jl.debit_vnd, "vnd"),
                        "credit_vnd": (jl.credit_vnd, "vnd"),
                    },
                    sources=(jl.journal_id,),
                    is_record=True,
                    names=frozenset({"journal_id"}),
                )
            )
        return {"records": records, "computed": []}

    # ------------------------------------------------------------------
    # Tool 4: get_order_dossier (agent-contracts 3.2)
    # ------------------------------------------------------------------
    @staticmethod
    def _entitlement_labels(ev: OrderEvidence) -> tuple[str, ...]:
        """The labels the entitlement figures of an order carry: the forecast's, `PROJECTION` when
        the figures are projected, and `ASSUMED_CARD_RAIL` when the projection assumed the rail."""
        labels = {label.value for label in ev.forecast.labels}
        if ev.projection is not None:
            labels.add("PROJECTION")
            if ev.projection.assumed_card_rail:
                labels.add("ASSUMED_CARD_RAIL")
        return tuple(sorted(labels))

    def _get_order_dossier(self, args: dict[str, JsonValue]) -> dict[str, JsonValue]:
        order_id_raw = args.get("order_id")
        if not isinstance(order_id_raw, str) or not order_id_raw:
            return _tool_error("INVALID_INPUT", "order_id is required.")
        order_id = OrderId(order_id_raw)
        if order_id not in self._scope.orders:
            return self._probe("get_order_dossier")

        ev = self._get_evidence(order_id)
        order = ev.order
        records: list[JsonValue] = []
        emitted: set[str] = set()

        def add(
            record_id: str, table: str, fields: FieldSpec, names: frozenset[str] = frozenset()
        ) -> None:
            if record_id not in emitted:
                emitted.add(record_id)
                records.append(self._record(record_id, table, fields, names=names))

        # Order record (strictly no buyer personal data)
        add(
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
                "seller_basis_vnd": (order.seller_basis_vnd, "vnd"),
                "vat_amount_vnd": (order.vat_amount_vnd, "vnd"),
                "customer_payable_vnd": (order.customer_payable_vnd, "vnd"),
                "fulfillment_status": (order.fulfillment_status, "code"),
                "oms_payment_status": (order.oms_payment_status, "code"),
                "oms_settlement_status": (order.oms_settlement_status, "code"),
                "oms_paid_amount_vnd": (order.oms_paid_amount_vnd, "vnd"),
                "einvoice_status": (order.einvoice_status, "code"),
            },
            frozenset({"order_id"}),
        )

        # Payments linked by gateway reference or by the order system. A payment record holds
        # nothing that depends on which order is asked about (that is in `links.{order}`).
        by_gateway = self._links.payments_by_order.get(order_id, ())
        by_oms = self._links.payments_by_oms_order.get(order_id, ())
        for pay in (*by_gateway, *by_oms):
            add(
                pay.payment_id,
                "payments",
                {
                    "payment_id": (pay.payment_id, "id"),
                    "oms_order_id": (pay.order_id, "id"),
                    "oms_link_in_scope": (pay.order_id in self._scope.orders, "bool"),
                    "provider_code": (pay.provider_code, "code"),
                    "method_code": (pay.method_code, "code"),
                    "provider_order_ref": (pay.provider_order_ref, "id"),
                    "provider_txn_id": (pay.provider_txn_id, "id"),
                    "status": (pay.status, "code"),
                    "amount_vnd": (pay.amount_vnd, "vnd"),
                    "fee_vnd": (pay.fee_vnd, "vnd"),
                    "failure_reason": (pay.failure_reason, "code"),
                    "initiated_at": (_iso_dt(pay.initiated_at), "datetime"),
                    "completed_at": (_iso_dt(pay.completed_at), "datetime"),
                },
                frozenset({"payment_id", "oms_order_id"}),
            )

        # Payout lines of every payment shown (the order system's link too, so that a mislinked
        # payment shows where its money went), their payouts, and each payout's bank line
        payment_lines = tuple(
            line
            for pay in (*by_gateway, *by_oms)
            for line in self._links.lines_by_payment.get(pay.payment_id, ())
        )
        for sl in (*ev.payout_lines, *payment_lines):
            add(
                sl.line_id,
                "settlement_lines",
                {
                    "line_id": (sl.line_id, "id"),
                    "settlement_id": (sl.settlement_id, "id"),
                    "provider_txn_id": (sl.provider_txn_id, "id"),
                    "line_type": (sl.line_type, "code"),
                    "amount_vnd": (sl.amount_vnd, "vnd"),
                },
                frozenset({"line_id", "settlement_id"}),
            )
            st = self._scope.settlements.get(sl.settlement_id)
            if st is None:
                continue
            add(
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
                frozenset({"settlement_id"}),
            )
            credit = self._links.bank_line_of_settlement.get(st.settlement_id)
            if credit is not None:
                add(
                    credit.statement_line_id,
                    "bank_lines",
                    {
                        "statement_line_id": (credit.statement_line_id, "id"),
                        "amount_vnd": (credit.amount_vnd, "vnd"),
                        "booking_date": (_iso_date(credit.booking_date), "date"),
                    },
                    frozenset({"statement_line_id"}),
                )

        for ref in ev.refunds:
            add(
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
                frozenset({"refund_id", "payment_id"}),
            )

        if ev.shipment is not None:
            sh = ev.shipment
            add(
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
                frozenset({"shipment_id", "order_id"}),
            )

        # Tied bank debits and the matched transfer: each line is tied to one order only
        for bf in ev.tied_bank_debits:
            add(
                bf.statement_line_id,
                "bank_lines",
                {
                    "statement_line_id": (bf.statement_line_id, "id"),
                    "amount_vnd": (bf.amount_vnd, "vnd"),
                    "booking_date": (_iso_date(bf.booking_date), "date"),
                    "unique_structural_tie": (bf.unique_structural_tie, "bool"),
                    "text_names_same_order": (bf.text_names_same_order, "bool"),
                },
                frozenset({"statement_line_id"}),
            )
        if ev.matched_transfer is not None:
            mt = ev.matched_transfer
            add(
                mt.statement_line_id,
                "bank_lines",
                {
                    "statement_line_id": (mt.statement_line_id, "id"),
                    "amount_vnd": (mt.amount_vnd, "vnd"),
                    "booking_date": (_iso_date(mt.booking_date), "date"),
                    "text_names_same_order": (mt.text_names_same_order, "bool"),
                },
                frozenset({"statement_line_id"}),
            )

        # The sub-ledger row
        receivable_id = f"receivable.{order_id}"
        if ev.receivable is not None:
            ar = ev.receivable
            records.append(
                self._emit(
                    receivable_id,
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
                        "bank_booked_vnd": (ar.bank_booked_vnd, "vnd"),
                        "cash_booked_vnd": (ar.cash_booked_vnd, "vnd"),
                        "liability_3387_vnd": (ar.liability_3387_vnd, "vnd"),
                        "vat_amount_vnd": (ar.vat_amount_vnd, "vnd"),
                    },
                    sources=(order_id,),
                    is_record=True,
                    names=frozenset({"order_id"}),
                )
            )

        # Computed blocks, each named after the order
        fc = ev.forecast
        fees = fc.fees
        projection = ev.projection
        entitlement = self._entitlement_labels(ev)
        calc_fields: dict[str, tuple[object, str]] = {
            "order_id": (order_id, "id"),
            "contract_id": (fc.contract_id, "id"),
            "expected_fee_vnd": (None if fees is None else fees.processing_fee_vnd, "vnd"),
            "expected_commission_vnd": (None if fees is None else fees.commission_vnd, "vnd"),
            "expected_payout_deduction_vnd": (
                None if fees is None else fees.payout_deduction_vnd,
                "vnd",
            ),
            "contractual_net_vnd": (fc.contractual_net_vnd, "vnd"),
            "expected_payout_date": (_iso_date(fc.expected_payout_date), "date"),
            "grace_ends": (_iso_date(fc.grace_ends), "date"),
            "cutoff_inside_window": (ev.cutoff_inside_window, "bool"),
            "forecast_blank_reason": (None if fc.reason is None else fc.reason.value, "code"),
            "projected_net_vnd": (None if projection is None else projection.net_vnd, "vnd"),
            "projected_payout_date": (
                None if projection is None else _iso_date(projection.expected_payout_date),
                "date",
            ),
            "projected_grace_ends": (
                None if projection is None else _iso_date(projection.grace_ends),
                "date",
            ),
        }
        calc_labels = {name: entitlement for name in calc_fields if name not in _CALC_UNLABELLED}
        computed: list[JsonValue] = [
            self._block(
                f"calc.{order_id}",
                "computed_entitlement",
                calc_fields,
                sources=(order_id,),
                labels_by_field=calc_labels,
                names=frozenset({"order_id", "contract_id"}),
            )
        ]

        cmp = order_comparisons(ev)
        cmp_fields: dict[str, tuple[object, str]] = {
            "money_received_vnd": (cmp.money_received_vnd, "vnd"),
            "charged_fee_vnd": (cmp.charged_fee_vnd, "vnd"),
            "contract_fee_vnd": (cmp.contract_fee_vnd, "vnd"),
            "charged_minus_contract_fee_vnd": (cmp.charged_minus_contract_fee_vnd, "vnd"),
            "sale_line_vnd": (cmp.sale_line_vnd, "vnd"),
            "customer_payable_vnd": (cmp.customer_payable_vnd, "vnd"),
            "sale_line_minus_payable_vnd": (cmp.sale_line_minus_payable_vnd, "vnd"),
            "delivered_after_promise": (cmp.delivered_after_promise, "bool"),
            "capture_count": (cmp.capture_count, "int"),
            "unrefunded_capture_count": (cmp.unrefunded_capture_count, "int"),
        }
        for row in cmp.booked_against_payout:
            cmp_fields[f"{row.kind}_booked_vnd"] = (row.booked_vnd, "vnd")
            cmp_fields[f"{row.kind}_on_payout_vnd"] = (row.on_payout_vnd, "vnd")
            cmp_fields[f"{row.kind}_difference_vnd"] = (row.difference_vnd, "vnd")
        # The states and totals the model was told before, which no record of the dossier holds.
        cmp_fields.update(
            {
                "payment_state": (ev.payment_state.value, "code"),
                "bank_debit_vnd": (ev.bank_debit_vnd, "vnd"),
                "confirmed_refund_vnd": (ev.confirmed_refund_vnd, "vnd"),
                "cod_delivered": (ev.cod_delivered, "bool"),
                "cod_remittance_pending": (ev.cod_remittance_pending, "bool"),
                "is_cash": (ev.is_cash, "bool"),
                "is_cancelled": (ev.is_cancelled, "bool"),
                "is_returned": (ev.is_returned, "bool"),
                "oms_says_paid": (ev.oms_says_paid, "bool"),
                "unbanked_payout_count": (len(ev.unbanked_payouts), "int"),
                "transfer_candidate_count": (len(ev.transfer_candidate_lines), "int"),
            }
        )
        forecast_labels = tuple(label.value for label in fc.labels)
        computed.append(
            self._block(
                f"comparisons.{order_id}",
                "computed_comparisons",
                cmp_fields,
                sources=(order_id,),
                labels_by_field={
                    "contract_fee_vnd": forecast_labels,
                    "charged_minus_contract_fee_vnd": forecast_labels,
                },
            )
        )

        # The two lists are emitted and never registered; each payment is cited by its own record
        gateway_ids = sorted(p.payment_id for p in by_gateway)
        oms_ids = sorted(p.payment_id for p in by_oms)
        computed.append(
            self._block(
                f"links.{order_id}",
                "computed_links",
                {
                    "by_gateway_reference": (gateway_ids, "id"),
                    "by_order_system_link": (oms_ids, "id"),
                },
                sources=(order_id, *sorted({*gateway_ids, *oms_ids})),
            )
        )

        for lc in ev.link_conflicts:
            payment_id = lc.conflict.payment_id
            computed.append(
                self._block(
                    f"link_conflict.{order_id}.{payment_id}",
                    "link_conflicts",
                    {
                        "payment_id": (payment_id, "id"),
                        "gateway_order_id": (lc.conflict.gateway_order_id, "id"),
                        "oms_order_id": (lc.conflict.oms_order_id, "id"),
                        "other_order_id": (lc.other_order_id, "id"),
                        "both_delivered": (lc.both_delivered, "bool"),
                        "same_payable": (lc.same_payable, "bool"),
                    },
                    sources=(order_id, payment_id),
                    names=frozenset(
                        {"payment_id", "gateway_order_id", "oms_order_id", "other_order_id"}
                    ),
                )
            )

        return {"records": records, "computed": computed}

    # ------------------------------------------------------------------
    # Tool 5: list_unlinked_bank_lines
    # ------------------------------------------------------------------
    def _list_unlinked_bank_lines(self, args: dict[str, JsonValue]) -> dict[str, JsonValue]:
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

        bank_by_id = {
            bl.statement_line_id: bl.counterparty_kind.value for bl in self._scope.bank_lines
        }
        matched: list[BankLineClass] = []
        for bc in self._bank_classes:
            # Unlinked to any payout; such a line may still be tied to an order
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

        limit = self._agent_params.result_record_limit.value
        if len(matched) > limit:
            return _tool_error(
                "LIMIT_EXCEEDED",
                f"The query matched more than {limit} bank lines; narrow date_from/date_to or "
                "amount_vnd.",
            )

        records: list[JsonValue] = []
        for bc in matched:
            records.append(
                self._record(
                    bc.statement_line_id,
                    "bank_lines",
                    {
                        "statement_line_id": (bc.statement_line_id, "id"),
                        "booking_date": (_iso_date(bc.booking_date), "date"),
                        "amount_vnd": (bc.amount_vnd, "vnd"),
                        "kind": (bc.kind.value, "code"),
                        "counterparty_kind": (bank_by_id[bc.statement_line_id], "code"),
                        "tied_order_id": (bc.order_id, "id"),
                        "text_names_same_order": (bc.text_names_same_order, "bool"),
                        "candidate_order_count": (len(bc.candidates), "int"),
                    },
                    names=frozenset({"statement_line_id", "tied_order_id"}),
                )
            )
        return {"records": records, "computed": []}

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
            return ev.payment_state is PaymentState.PENDING and any(
                p.method_code == TRANSFER_METHOD for p in ev.payments
            )
        if payment_state == "CAPTURED_NOT_PAID_OUT":
            return len(ev.captures) > 0 and len(ev.payout_lines) == 0
        # the one state left: the caller has checked the value against VALID_SEARCH_STATES
        return len(ev.payout_lines) > 0

    def _search_orders(self, args: dict[str, JsonValue]) -> dict[str, JsonValue]:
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

        limit = self._agent_params.result_record_limit.value
        if len(matched_ids) > limit:
            return _tool_error(
                "LIMIT_EXCEEDED",
                f"The query matched more than {limit} orders; narrow amount_vnd, the date range "
                "or payment_state.",
            )

        records: list[JsonValue] = []
        for oid in matched_ids:
            order = self._scope.orders[oid]
            records.append(
                self._record(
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
                    names=frozenset({"order_id"}),
                )
            )
        return {"records": records, "computed": []}


# ----------------------------------------------------------------------
# Strict Anthropic Tool Schemas (sorted alphabetically by name)
# ----------------------------------------------------------------------
TOOL_DEFINITIONS: tuple[ToolDefinition, ...] = (
    ToolDefinition(
        name="compare_contract_rows",
        description=(
            "Price this order under every contract row the merchant has with the order's "
            "payment provider, including rows no longer in force and both card rails. "
            "Call this when a fee charged or a fee in the books may not match the contract. "
            "Returns, per row: the fee, commission, payout deduction and net this order would "
            "have, whether the row is in force on the transaction date, whether its fee equals "
            "the fee charged in the payout, and whether its fee equals the fee recorded in the "
            "books."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": (
                        "An order id of this merchant, exactly as returned by another tool."
                    ),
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
            "expected cash, counted cash, the variance, and the cash orders of that day. "
            "Call this for an order paid in cash."
        ),
        input_schema={
            "type": "object",
            "properties": {"business_date": {"type": "string", "format": "date"}},
            "required": ["business_date"],
            "additionalProperties": False,
        },
    ),
    ToolDefinition(
        name="get_journal",
        description=(
            "Return the journal lines the merchant posted for this order: account code, "
            "the account's role, debit, credit. Call this to see exactly which booking is "
            "missing or differs from the payout."
        ),
        input_schema={
            "type": "object",
            "properties": {"order_id": {"type": "string"}},
            "required": ["order_id"],
            "additionalProperties": False,
        },
    ),
    ToolDefinition(
        name="get_order_dossier",
        description=(
            "Return everything recorded about one order of this merchant: the order, what the "
            "order system believes, the payments attached to it by the gateway reference and "
            "by the order system's own link, the payout lines of those payments, the payout "
            "and its bank credit, the receivable row, the delivery, refunds, and the "
            "entitlement computed from the contract with its expected payout date and window. "
            "Always call this first for the order under investigation, and call it again for "
            "any related order it names."
        ),
        input_schema={
            "type": "object",
            "properties": {"order_id": {"type": "string"}},
            "required": ["order_id"],
            "additionalProperties": False,
        },
    ),
    ToolDefinition(
        name="list_unlinked_bank_lines",
        description=(
            "List this merchant's bank statement lines that are not linked to any payout, "
            "inside a date window. Call this to test whether money arrived or left outside a "
            "payout: a customer transfer that was never applied to an order, or a debit from "
            "a card acquirer after a sale was paid out. Each line carries its class, the "
            "class of its counterparty, and facts derived from its text; the text itself is "
            "never returned."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "date_from": {"type": "string", "format": "date"},
                "date_to": {"type": "string", "format": "date"},
                "direction": {"type": "string", "enum": ["CREDIT", "DEBIT", "ANY"]},
                "amount_vnd": {
                    "anyOf": [{"type": "integer"}, {"type": "null"}],
                    "description": "Exact amount to look for, positive, or null for any amount.",
                },
            },
            "required": ["date_from", "date_to", "direction", "amount_vnd"],
            "additionalProperties": False,
        },
    ),
    ToolDefinition(
        name="search_orders",
        description=(
            "Find other orders of this merchant by amount, date and payment state. Call this "
            "to find the order a payment or a bank credit may really belong to. Returns at "
            "most 20 order summaries."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "amount_vnd": {
                    "anyOf": [{"type": "integer"}, {"type": "null"}],
                    "description": "Customer payable to match exactly, or null.",
                },
                "date_from": {"anyOf": [{"type": "string", "format": "date"}, {"type": "null"}]},
                "date_to": {"anyOf": [{"type": "string", "format": "date"}, {"type": "null"}]},
                "payment_state": {
                    "type": "string",
                    "enum": [
                        "ANY",
                        "NO_CAPTURE",
                        "PENDING_TRANSFER",
                        "CAPTURED_NOT_PAID_OUT",
                        "PAID_OUT",
                    ],
                },
            },
            "required": ["amount_vnd", "date_from", "date_to", "payment_state"],
            "additionalProperties": False,
        },
    ),
)
