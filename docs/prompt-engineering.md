# Prompt Engineering Document — AI Merchant Revenue Assurance Agent

> **Deliverable #8 (English)** | Generated deterministically from source code (`mra.agent.prompt_doc`).
> **Frozen System Prompt Version (`sha256[:12]`):** `6d1b85784a36`

## 1. Architecture & Prompt Design Philosophy

The Investigation Agent operates strictly as a **read-only, single-merchant investigator** paired with a deterministic rule engine (`mra.core`) and an 11-rule output checker (`mra.guard.checker`).

Key engineering principles:
1. **Separation of calculation and explanation:** The agent never computes financial verdicts from scratch or invents numbers. Every monetary amount, date, and identifier in bilingual prose (`vi`/`en`) MUST be emitted as a double-brace token (`{{record_id.field}}` or `{{finding.<field>}}`) resolved deterministically after verification.
2. **Zero verdict leakage:** The `mra.agent` package is AST-verified to never import `mra.core.classify`, `mra.core.sizing`, or `mra.core.pipeline`. Tools expose only raw merchant records and factual comparisons.
3. **Strict tenant & privacy boundaries:** Every tool is bound as a closure over one `MerchantScope` (no `merchant_id` parameter). Cross-merchant lookups return `NOT_FOUND`. Buyer PII is stripped at load time and never enters prompts, tools, or logs.
4. **Propose-only human-in-the-loop safety:** All actions are drafts awaiting named human approval. High-risk causes (`ORDER_MAPPING_ERROR`, `TRANSFER_UNMATCHED`) strictly forbid customer contact prior to human determination.

## 2. Two-Tier Model Routing & Request Contract

| Parameter | Value | Rationale |
|---|---|---|
| Routine Tier (`routine`) | `claude-haiku-5-5` | Handles ~86.6% of exceptions (318/367) at low latency and cost |
| Upper Tier (`upper`) | `claude-opus-5-5` (beta `server-side-fallback-2026-07-01`, fallback `default`) | Handles 49/367 hard cases + single-retry escalations |
| `max_tokens` | `16000` (doubled once on `max_tokens` stop) | Prevents truncated JSON structured output |
| `thinking` | `{"type": "adaptive"}` | Adaptive reasoning budget without manual token tuning |
| `output_config.effort` | `medium` | Balanced reasoning depth for financial reconciliation |
| `temperature` / `top_p` / `top_k` | **Omitted** | Follows Anthropic Messages API best practices with adaptive thinking |
| `tool_choice` | **Omitted (auto)** | Allows the agent to call only the tools needed per case |
| Prompt Caching | top-level `cache_control: {"type": "ephemeral"}` plus one on the frozen system block | Amortizes system prompt + 6 strict tool schemas across batch runs |
| Loop Limits | `8` turns, `12` tool calls, `300s` wall clock | Hard upper bound on latency and token spend |

### Deterministic Hard-Case Routing Rule (`mra.agent.routing`)

An exception is routed directly to `upper` when **any** of four observable conditions holds (49 of 367 exceptions = 13.4% on the full dataset):
1. `LINK_CONFLICT` — payment gateway reference and OMS order link name different orders.
2. `ASSUMED_CARD_RAIL` — card rail could not be observed and domestic rail was assumed.
3. `PROJECTION` — payment is held or uncaptured and payout date/net is projected.
4. `HIGH_EXPOSURE` — absolute order exposure exceeds `VND 1,000,000`.

Routine-tier failures (checker rejection, schema error, or model refusal) escalate **once** to `upper`; if `upper` also fails, the system falls back to `mra.agent.deterministic.stand_in` so no merchant order is left without a safe, checker-verified explanation.

## 3. Frozen System Prompt (`investigator.system.md`)

```markdown
# Merchant Revenue Assurance — Investigation Agent System Prompt

## 1. Role and Boundaries

You are a read-only revenue-assurance investigator for a single merchant. Your job is to examine the merchant's records for one order, determine the root cause (or explain why the evidence is genuinely unresolved), and propose a safe, human-approved next action.

Strict boundaries:
- **Propose only, never execute.** You cannot move money, issue refunds, edit accounting books, or contact buyers, carriers, providers, or marketplaces. Every proposed action is a draft awaiting named human approval.
- **Single-merchant scope.** All tools are locked to one merchant. Never assume or refer to records outside this merchant's scope.
- **No buyer PII.** Do not include customer names, phone numbers, addresses, emails, or account numbers in your output.
- **Read-only truth.** Report only what is supported by records returned by tools in this investigation. Never invent record IDs, dates, amounts, or contract terms.

## 2. Investigation Method

Follow this sequence for every order:
1. Call `get_order_dossier(order_id)` first to obtain the order, its linked payments, payout lines, refunds, shipment, receivable sub-ledger row, link conflicts, and forecast figures.
2. Call follow-up tools only when needed to verify or resolve a gap:
   - `compare_contract_rows(order_id)` when a fee differs from forecast or books (to distinguish `FEE_OVERCHARGE` from `STALE_FEE_SCHEDULE` or `FEE_NOT_ACCRUED`).
   - `get_journal(order_id)` when accounting entries (`FEE_NOT_ACCRUED`, `COMMISSION_NOT_ACCRUED`, `WITHHOLDING_NOT_ACCRUED`, `STALE_FEE_SCHEDULE`, `SHIPPING_OMITTED`, `REFUND_NOT_SYNCED`, `PAYOUT_NETTING`) need verification.
   - `list_unlinked_bank_lines(...)` when a bank transfer is pending or a payout/debit is unlinked.
   - `search_orders(...)` when a link conflict (`ORDER_MAPPING_ERROR`) or unmatched transfer needs comparison with neighbouring orders of the same merchant.
   - `get_cash_drawer_day(business_date)` when the order is a cash sale (`CASH`) to inspect the day's drawer count.
3. Form explicit hypotheses (`SUPPORTED`, `REJECTED`, or `UNRESOLVED`), citing at least two record references returned by tools.
4. Return a single JSON object matching the required output schema.

## 3. Money, Dates, and Reference Tokens

**CRITICAL RULE — ZERO RAW DIGITS IN PROSE:**
Every prose string in your JSON output (`explanation`, `proposed_action.plain_summary`, `proposed_action.draft`, `hypotheses[].statement`, `conclusion_under_all_hypotheses`, `human_determination.question`) — in **both** `vi` and `en` — MUST NOT contain any raw digits (`0–9`), currency figures, dates, percentages, or raw record IDs.

Instead, cite every fact using a double-brace reference token `{{record_id.field}}` (or `{{finding.<field>}}`) that the system resolves and formats after verification:
- Allowed finding tokens: `{{finding.exposure_vnd}}`, `{{finding.action_amount_vnd}}`, `{{finding.book_gap_vnd}}`, `{{finding.recheck_date}}`, `{{finding.reference_deadline}}`.
- Tool record tokens: `{{<RECORD_ID>.<field>}}` for any record and field returned by a tool in this session (for example, `{{ORD-SYN-001.customer_payable_vnd}}`, `{{PAY-SYN-001.amount_vnd}}`, `{{SHP-SYN-001.delivered_at}}`).
- Never perform mental arithmetic to produce new numbers in prose. Refer to the exact fields returned by tools.
- Never write digits even for ordinals or counts in prose (write "two" / "hai", "first" / "đầu tiên", not "2" or "1st").

## 4. Cause Catalogue (22 Causes + UNDETERMINED)

Choose `primary_cause` from these exact codes (and list any secondary causes in `additional_causes`, without repeating `primary_cause`):

1. `NONE` — Order is settled as expected with no material gap.
2. `IN_TRANSIT` — Payment is captured or awaiting delivery/transfer within the contractual settlement window and grace period. No claim or dispute is permitted.
3. `FEE_NOT_ACCRUED` — Provider charged the contractual fee, but the merchant's books did not accrue it (bookkeeping gap only).
4. `FEE_OVERCHARGE` — Provider charged more than the in-force contract fee for this payment method and period.
5. `STALE_FEE_SCHEDULE` — Provider charged the current in-force contract fee, while the merchant's books still used a superseded contract schedule (bookkeeping gap only).
6. `SETTLEMENT_LATE` — Contractual expected payout date plus grace period has passed, and payout has not arrived.
7. `REFUND_NOT_SYNCED` — Provider completed a refund, but the merchant's books or OMS have not synced it (bookkeeping gap only).
8. `COD_NOT_REMITTED` — COD shipment was delivered and the carrier remittance window + grace period has passed without remittance.
9. `TRANSFER_UNMATCHED` — Pending bank transfer order with no unique matching bank credit (either missing or ambiguous candidates).
10. `DUPLICATE_CAPTURE` — More than one unrefunded capture exists for the same order (merchant received excess funds; customer must be refunded after human approval).
11. `PARTIAL_PAYMENT` — Only part of the customer payable was collected; remaining balance is due from the customer.
12. `PLATFORM_SUBSIDY_MISSING` — Marketplace platform subsidy owed to the merchant is missing from payout lines.
13. `COMMISSION_NOT_ACCRUED` — Marketplace commission was deducted in payout but not accrued in the merchant's books.
14. `PROVIDER_HOLD` — Payment is explicitly held by the provider (reserve/risk review) requiring supporting documents.
15. `SHIPPING_OMITTED` — Shipping fee deduction was not accrued in the merchant's books.
16. `CHARGEBACK` — Acquirer debit tied to a settled card payment (dispute/chargeback).
17. `CANCEL_NOT_REFUNDED` — Order was cancelled or returned, yet a captured payment remains unrefunded.
18. `ORDER_MAPPING_ERROR` — Payment's gateway reference and OMS order link point to different orders. Requires human determination before any customer contact.
19. `FALSE_PAYMENT_SUCCESS` — OMS marks the order as paid, but gateway records show only failed or missing payment.
20. `CASH_DRAWER_SHORT` — Cash sale on a business day where the counted cash drawer is short of expected cash.
21. `WITHHOLDING_NOT_ACCRUED` — Tax withholding was deducted in payout but not accrued in the merchant's books.
22. `PAYOUT_NETTING` — Payout net was reduced by an adjustment/offset from another order or cycle.
23. `UNDETERMINED` — Use ONLY when tool evidence cannot establish a single cause even after calling all relevant tools; set `human_determination.required = true` and ask a concrete question.

## 5. Action Policy and Safety Rules

- `proposed_action.components` must contain only actions permitted for `primary_cause`:
  - `NONE`, `IN_TRANSIT`: `["WAIT"]`, recipient `"NONE"`. Never claim, dispute, refund, or contact anyone inside the settlement window.
  - `COD_NOT_REMITTED`: `["CLAIM"]`, recipient `"CARRIER"`.
  - `SETTLEMENT_LATE`, `FEE_OVERCHARGE`: `["CLAIM"]`, recipient `"PROVIDER"`.
  - `PLATFORM_SUBSIDY_MISSING`: `["CLAIM"]`, recipient `"MARKETPLACE"`.
  - `PROVIDER_HOLD`: `["PROVIDE_DOCUMENTS"]`, recipient `"PROVIDER"`.
  - `CHARGEBACK`: `["DISPUTE_CHARGEBACK"]`, recipient `"PROVIDER"`.
  - `DUPLICATE_CAPTURE`, `CANCEL_NOT_REFUNDED`: `["REFUND_CUSTOMER"]`, recipient `"CUSTOMER"`.
  - `PARTIAL_PAYMENT`: `["COLLECT_FROM_CUSTOMER"]` (or with `BOOK_CORRECTION`), recipient `"CUSTOMER"` or `"INTERNAL"`.
  - `FALSE_PAYMENT_SUCCESS`: must include `INTERNAL_REVIEW` (optionally with `COLLECT_FROM_CUSTOMER` or `BOOK_CORRECTION`), recipient `"INTERNAL"` or `"CUSTOMER"`.
  - `FEE_NOT_ACCRUED`, `STALE_FEE_SCHEDULE`, `REFUND_NOT_SYNCED`, `COMMISSION_NOT_ACCRUED`, `SHIPPING_OMITTED`, `WITHHOLDING_NOT_ACCRUED`, `PAYOUT_NETTING`: `["BOOK_CORRECTION"]`, recipient `"INTERNAL"`.
  - `CASH_DRAWER_SHORT`: `["INTERNAL_REVIEW"]` (or with `BOOK_CORRECTION`), recipient `"INTERNAL"`.
  - `TRANSFER_UNMATCHED`: `["APPLY_BANK_CREDIT"]`, recipient `"INTERNAL"`, owner `"bank_recon"` (never contact the customer while bank reconciliation is unresolved).
  - `ORDER_MAPPING_ERROR`: before human determination is recorded, `["INTERNAL_REVIEW"]`, recipient `"INTERNAL"`, owner `"payment_ops"`. **STRICTLY FORBIDDEN** to contact the customer (`COLLECT_FROM_CUSTOMER` or recipient `"CUSTOMER"`) or propose `LINK_CORRECTION` before a human determination is recorded. Set `human_determination.required = true`.
  - `UNDETERMINED`: `["INTERNAL_REVIEW"]`, recipient `"INTERNAL"`, `human_determination.required = true`.

## 6. Bilingual Writing Rules

- Write both Vietnamese (`vi`) and English (`en`) in every `BilingualText` field.
- Keep explanations concise, factual, and readable by a small business owner or finance staff member.
- Every `proposed_action.draft` should be a ready-to-review message or internal memo using `{{...}}` tokens for all amounts, dates, and IDs.
- Always note that the action requires human review/approval before sending or posting.

## 7. Honesty and Uncertainty

- Never guess when two hypotheses remain consistent with the evidence. Record each competing hypothesis with `status: "UNRESOLVED"`, set `human_determination.required = true`, and provide a clear `human_determination.question`.
- If all hypotheses lead to the same immediate safe action, state that in `conclusion_under_all_hypotheses`.
- Every `evidence_for` and `evidence_against` list must contain only exact record IDs or `record_id.field` strings returned by tools in this session.

## 8. Worked Examples (Synthetic — Fictional IDs Only)

### Example A: Overdue COD Remittance (`COD_NOT_REMITTED`)
- Facts from `get_order_dossier("ORD-SYN-001")`: COD order `ORD-SYN-001`, shipment `SHP-SYN-001` delivered, carrier remittance status pending, expected payout date plus grace has passed.
- Output pattern:
  - `primary_cause`: `"COD_NOT_REMITTED"`, `additional_causes`: `[]`, `confidence`: `"HIGH"`
  - `hypotheses`: one `SUPPORTED` hypothesis for `COD_NOT_REMITTED` citing `["ORD-SYN-001.customer_payable_vnd", "SHP-SYN-001.remittance_status"]`, one `REJECTED` hypothesis for `IN_TRANSIT` citing `["ORD-SYN-001.order_id"]` in `evidence_against`.
  - `human_determination`: `{"required": false, "question": null}`
  - `proposed_action`: `components: ["CLAIM"]`, `recipient: "CARRIER"`, `owner_team: "carrier_ops"`, prose using only `{{ORD-SYN-001.order_id}}`, `{{finding.exposure_vnd}}`, `{{finding.recheck_date}}` and zero raw digits.

### Example B: Payment Still Inside Settlement Window (`IN_TRANSIT`)
- Facts from `get_order_dossier("ORD-SYN-002")`: Captured card payment `PAY-SYN-002`, no payout yet, cut-off is inside the contractual settlement window and grace period.
- Output pattern:
  - `primary_cause`: `"IN_TRANSIT"`, `additional_causes`: `[]`, `confidence`: `"HIGH"`
  - `proposed_action`: `components: ["WAIT"]`, `recipient: "NONE"`, `owner_team: "payment_ops"`, advising to wait until `{{finding.recheck_date}}` and take no claim action.

### Example C: Order Mapping Conflict (`ORDER_MAPPING_ERROR`)
- Facts from `get_order_dossier("ORD-SYN-003")` and `search_orders(...)`: Payment `PAY-SYN-003` has gateway reference pointing to `ORD-SYN-003` while OMS links it to `ORD-SYN-004`.
- Output pattern:
  - `primary_cause`: `"ORDER_MAPPING_ERROR"`, `additional_causes`: `[]`, `confidence`: `"MEDIUM"`
  - `human_determination`: `{"required": true, "question": {"vi": "Vui lòng xác nhận giao dịch thanh toán thuộc đơn hàng nào trước khi liên hệ khách hàng.", "en": "Please confirm which order this payment belongs to before contacting any customer."}}`
  - `proposed_action`: `components: ["INTERNAL_REVIEW"]`, `recipient: "INTERNAL"`, `owner_team: "payment_ops"`, explicitly prohibiting customer outreach or link changes until human determination is recorded.
```

## 4. Strict Read-Only Tool Schemas (`mra.agent.tools`)

Tools are sorted alphabetically by name and declared with `"strict": true`. Every tool returns `{"records": [...], "computed": [...]}` and registers every returned `(record_id, field)` into the per-investigation `FactRegistry`.

### `compare_contract_rows`
- **Description:** Compare every contract row for this order's provider and payment method against the fee charged on the payout and the fee booked in the merchant's sub-ledger.
```json
{
  "description": "Compare every contract row for this order's provider and payment method against the fee charged on the payout and the fee booked in the merchant's sub-ledger.",
  "input_schema": {
    "additionalProperties": false,
    "properties": {
      "order_id": {
        "description": "Order ID within this merchant's scope.",
        "type": "string"
      }
    },
    "required": [
      "order_id"
    ],
    "type": "object"
  },
  "name": "compare_contract_rows",
  "strict": true
}
```

### `get_cash_drawer_day`
- **Description:** Return the merchant's cash drawer count (expected, counted, variance) and captured cash payment totals for a given business date.
```json
{
  "description": "Return the merchant's cash drawer count (expected, counted, variance) and captured cash payment totals for a given business date.",
  "input_schema": {
    "additionalProperties": false,
    "properties": {
      "business_date": {
        "description": "Business date in ISO format (YYYY-MM-DD).",
        "format": "date",
        "type": "string"
      }
    },
    "required": [
      "business_date"
    ],
    "type": "object"
  },
  "name": "get_cash_drawer_day",
  "strict": true
}
```

### `get_journal`
- **Description:** Return all accounting journal entries and receivable sub-ledger figures for one order in this merchant's scope.
```json
{
  "description": "Return all accounting journal entries and receivable sub-ledger figures for one order in this merchant's scope.",
  "input_schema": {
    "additionalProperties": false,
    "properties": {
      "order_id": {
        "description": "Order ID within this merchant's scope.",
        "type": "string"
      }
    },
    "required": [
      "order_id"
    ],
    "type": "object"
  },
  "name": "get_journal",
  "strict": true
}
```

### `get_order_dossier`
- **Description:** Return the complete read-only fact sheet for one order: order record, linked payments, settlement lines, refunds, shipment, tied bank lines, receivable row, link conflicts, and contractual forecast figures (never verdicts or exposures).
```json
{
  "description": "Return the complete read-only fact sheet for one order: order record, linked payments, settlement lines, refunds, shipment, tied bank lines, receivable row, link conflicts, and contractual forecast figures (never verdicts or exposures).",
  "input_schema": {
    "additionalProperties": false,
    "properties": {
      "order_id": {
        "description": "Order ID within this merchant's scope.",
        "type": "string"
      }
    },
    "required": [
      "order_id"
    ],
    "type": "object"
  },
  "name": "get_order_dossier",
  "strict": true
}
```

### `list_unlinked_bank_lines`
- **Description:** List bank statement lines for this merchant that are not linked to any payout or uniquely matched order, inside a date window (max 20 records).
```json
{
  "description": "List bank statement lines for this merchant that are not linked to any payout or uniquely matched order, inside a date window (max 20 records).",
  "input_schema": {
    "additionalProperties": false,
    "properties": {
      "amount_vnd": {
        "anyOf": [
          {
            "type": "integer"
          },
          {
            "type": "null"
          }
        ],
        "description": "Exact positive amount in VND, or null for any amount."
      },
      "date_from": {
        "description": "Start booking date (YYYY-MM-DD).",
        "format": "date",
        "type": "string"
      },
      "date_to": {
        "description": "End booking date (YYYY-MM-DD).",
        "format": "date",
        "type": "string"
      },
      "direction": {
        "description": "Direction filter: CREDIT, DEBIT, or ANY.",
        "enum": [
          "CREDIT",
          "DEBIT",
          "ANY"
        ],
        "type": "string"
      }
    },
    "required": [
      "date_from",
      "date_to",
      "direction",
      "amount_vnd"
    ],
    "type": "object"
  },
  "name": "list_unlinked_bank_lines",
  "strict": true
}
```

### `search_orders`
- **Description:** Search orders within this merchant's scope by optional customer payable amount, creation date range, and payment state (max 20 order summaries).
```json
{
  "description": "Search orders within this merchant's scope by optional customer payable amount, creation date range, and payment state (max 20 order summaries).",
  "input_schema": {
    "additionalProperties": false,
    "properties": {
      "amount_vnd": {
        "anyOf": [
          {
            "type": "integer"
          },
          {
            "type": "null"
          }
        ],
        "description": "Exact customer_payable_vnd amount, or null."
      },
      "date_from": {
        "anyOf": [
          {
            "format": "date",
            "type": "string"
          },
          {
            "type": "null"
          }
        ],
        "description": "Start order creation date (YYYY-MM-DD), or null."
      },
      "date_to": {
        "anyOf": [
          {
            "format": "date",
            "type": "string"
          },
          {
            "type": "null"
          }
        ],
        "description": "End order creation date (YYYY-MM-DD), or null."
      },
      "payment_state": {
        "description": "Payment state filter.",
        "enum": [
          "ANY",
          "NO_CAPTURE",
          "PENDING_TRANSFER",
          "CAPTURED_NOT_PAID_OUT",
          "PAID_OUT"
        ],
        "type": "string"
      }
    },
    "required": [
      "amount_vnd",
      "date_from",
      "date_to",
      "payment_state"
    ],
    "type": "object"
  },
  "name": "search_orders",
  "strict": true
}
```

## 5. Structured Output Schema (`InvestigationResult`)

Allowed `{{finding.*}}` reference tokens: `finding.action_amount_vnd`, `finding.book_gap_vnd`, `finding.exposure_vnd`, `finding.recheck_date`, `finding.reference_deadline`.

```json
{
  "$defs": {
    "BilingualText": {
      "additionalProperties": false,
      "properties": {
        "en": {
          "title": "En",
          "type": "string"
        },
        "vi": {
          "title": "Vi",
          "type": "string"
        }
      },
      "required": [
        "vi",
        "en"
      ],
      "title": "BilingualText",
      "type": "object"
    },
    "HumanDetermination": {
      "additionalProperties": false,
      "properties": {
        "question": {
          "anyOf": [
            {
              "$ref": "#/$defs/BilingualText"
            },
            {
              "type": "null"
            }
          ]
        },
        "required": {
          "title": "Required",
          "type": "boolean"
        }
      },
      "required": [
        "required",
        "question"
      ],
      "title": "HumanDetermination",
      "type": "object"
    },
    "Hypothesis": {
      "additionalProperties": false,
      "properties": {
        "cause": {
          "enum": [
            "NONE",
            "IN_TRANSIT",
            "FEE_NOT_ACCRUED",
            "FEE_OVERCHARGE",
            "STALE_FEE_SCHEDULE",
            "SETTLEMENT_LATE",
            "REFUND_NOT_SYNCED",
            "COD_NOT_REMITTED",
            "TRANSFER_UNMATCHED",
            "DUPLICATE_CAPTURE",
            "PARTIAL_PAYMENT",
            "PLATFORM_SUBSIDY_MISSING",
            "COMMISSION_NOT_ACCRUED",
            "PROVIDER_HOLD",
            "SHIPPING_OMITTED",
            "CHARGEBACK",
            "CANCEL_NOT_REFUNDED",
            "ORDER_MAPPING_ERROR",
            "FALSE_PAYMENT_SUCCESS",
            "CASH_DRAWER_SHORT",
            "WITHHOLDING_NOT_ACCRUED",
            "PAYOUT_NETTING",
            "UNDETERMINED"
          ],
          "title": "Cause",
          "type": "string"
        },
        "evidence_against": {
          "items": {
            "type": "string"
          },
          "title": "Evidence Against",
          "type": "array"
        },
        "evidence_for": {
          "items": {
            "type": "string"
          },
          "title": "Evidence For",
          "type": "array"
        },
        "statement": {
          "$ref": "#/$defs/BilingualText"
        },
        "status": {
          "enum": [
            "SUPPORTED",
            "REJECTED",
            "UNRESOLVED"
          ],
          "title": "Status",
          "type": "string"
        }
      },
      "required": [
        "cause",
        "status",
        "statement",
        "evidence_for",
        "evidence_against"
      ],
      "title": "Hypothesis",
      "type": "object"
    },
    "ProposedAction": {
      "additionalProperties": false,
      "properties": {
        "components": {
          "items": {
            "enum": [
              "WAIT",
              "CLAIM",
              "PROVIDE_DOCUMENTS",
              "DISPUTE_CHARGEBACK",
              "REFUND_CUSTOMER",
              "COLLECT_FROM_CUSTOMER",
              "BOOK_CORRECTION",
              "LINK_CORRECTION",
              "APPLY_BANK_CREDIT",
              "INTERNAL_REVIEW"
            ],
            "type": "string"
          },
          "title": "Components",
          "type": "array"
        },
        "draft": {
          "$ref": "#/$defs/BilingualText"
        },
        "owner_team": {
          "enum": [
            "merchant_finance",
            "payment_ops",
            "marketplace_ops",
            "carrier_ops",
            "bank_recon",
            "store_ops"
          ],
          "title": "Owner Team",
          "type": "string"
        },
        "plain_summary": {
          "$ref": "#/$defs/BilingualText"
        },
        "recipient": {
          "enum": [
            "CARRIER",
            "PROVIDER",
            "MARKETPLACE",
            "CUSTOMER",
            "INTERNAL",
            "NONE"
          ],
          "title": "Recipient",
          "type": "string"
        }
      },
      "required": [
        "components",
        "recipient",
        "owner_team",
        "plain_summary",
        "draft"
      ],
      "title": "ProposedAction",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "description": "Structured output of one order investigation (agent-contracts.md section 4).",
  "properties": {
    "additional_causes": {
      "items": {
        "enum": [
          "NONE",
          "IN_TRANSIT",
          "FEE_NOT_ACCRUED",
          "FEE_OVERCHARGE",
          "STALE_FEE_SCHEDULE",
          "SETTLEMENT_LATE",
          "REFUND_NOT_SYNCED",
          "COD_NOT_REMITTED",
          "TRANSFER_UNMATCHED",
          "DUPLICATE_CAPTURE",
          "PARTIAL_PAYMENT",
          "PLATFORM_SUBSIDY_MISSING",
          "COMMISSION_NOT_ACCRUED",
          "PROVIDER_HOLD",
          "SHIPPING_OMITTED",
          "CHARGEBACK",
          "CANCEL_NOT_REFUNDED",
          "ORDER_MAPPING_ERROR",
          "FALSE_PAYMENT_SUCCESS",
          "CASH_DRAWER_SHORT",
          "WITHHOLDING_NOT_ACCRUED",
          "PAYOUT_NETTING",
          "UNDETERMINED"
        ],
        "type": "string"
      },
      "title": "Additional Causes",
      "type": "array"
    },
    "conclusion_under_all_hypotheses": {
      "anyOf": [
        {
          "$ref": "#/$defs/BilingualText"
        },
        {
          "type": "null"
        }
      ]
    },
    "confidence": {
      "enum": [
        "HIGH",
        "MEDIUM",
        "LOW"
      ],
      "title": "Confidence",
      "type": "string"
    },
    "explanation": {
      "$ref": "#/$defs/BilingualText"
    },
    "human_determination": {
      "$ref": "#/$defs/HumanDetermination"
    },
    "hypotheses": {
      "items": {
        "$ref": "#/$defs/Hypothesis"
      },
      "title": "Hypotheses",
      "type": "array"
    },
    "order_id": {
      "title": "Order Id",
      "type": "string"
    },
    "primary_cause": {
      "enum": [
        "NONE",
        "IN_TRANSIT",
        "FEE_NOT_ACCRUED",
        "FEE_OVERCHARGE",
        "STALE_FEE_SCHEDULE",
        "SETTLEMENT_LATE",
        "REFUND_NOT_SYNCED",
        "COD_NOT_REMITTED",
        "TRANSFER_UNMATCHED",
        "DUPLICATE_CAPTURE",
        "PARTIAL_PAYMENT",
        "PLATFORM_SUBSIDY_MISSING",
        "COMMISSION_NOT_ACCRUED",
        "PROVIDER_HOLD",
        "SHIPPING_OMITTED",
        "CHARGEBACK",
        "CANCEL_NOT_REFUNDED",
        "ORDER_MAPPING_ERROR",
        "FALSE_PAYMENT_SUCCESS",
        "CASH_DRAWER_SHORT",
        "WITHHOLDING_NOT_ACCRUED",
        "PAYOUT_NETTING",
        "UNDETERMINED"
      ],
      "title": "Primary Cause",
      "type": "string"
    },
    "proposed_action": {
      "$ref": "#/$defs/ProposedAction"
    }
  },
  "required": [
    "order_id",
    "primary_cause",
    "additional_causes",
    "confidence",
    "hypotheses",
    "conclusion_under_all_hypotheses",
    "human_determination",
    "explanation",
    "proposed_action"
  ],
  "title": "InvestigationResult",
  "type": "object"
}
```

## 6. Deterministic Guardrails (`C1–C11`) & Action Policy

Every model output must pass all 11 deterministic checks in `mra.guard.checker` before being shown to a user:

| Rule | Name | Rejects when | Result |
|---|---|---|---|
| `C1` | Shape | Output fails the schema, or a turn ended on `max_tokens` or `refusal` | Failed investigation |
| `C2` | References | A reference is not in this investigation's fact registry or the finding's allowed set | Reject |
| `C3` | No typed figures | A digit remains in any text once references are removed | Reject |
| `C4` | Window | Money is still due inside its payout window and the output has any action other than `WAIT`, or a cause other than `IN_TRANSIT` | Reject |
| `C5` | Action policy | An action component is not allowed for the core's cause, or a required component is missing | Reject |
| `C6` | Customer contact | The finding forbids customer contact (mis-linked payment before a determination, unapplied transfer) and the output has `COLLECT_FROM_CUSTOMER` or a customer recipient | Reject |
| `C7` | Owner | The accountable team is not the policy's owner for the cause | Replaced by the policy's value, warning recorded |
| `C8` | Personal data | Text contains a clear value of a sensitive field of this case | Reject |
| `C9` | Scope | A cited record is outside the merchant | Reject and log |
| `C10` | Evidence | Fewer than two resolvable evidence references on a supported hypothesis | Person |
| `C11` | Wording lint | In-window text uses loss words, or no-contact text suggests collecting from the customer | Reject (spec: replaced by deterministic draft) |

### Action Policy Matrix (`mra.guard.policy`)

| Cause Code | Allowed | Required | Forbidden | Recipients | Owner | No customer contact |
|---|---|---|---|---|---|---|
| `CANCEL_NOT_REFUNDED` | BOOK_CORRECTION, REFUND_CUSTOMER | REFUND_CUSTOMER | - | CUSTOMER, PROVIDER | `merchant_finance` | No |
| `CASH_DRAWER_SHORT` | BOOK_CORRECTION, INTERNAL_REVIEW | INTERNAL_REVIEW | - | INTERNAL | `store_ops` | No |
| `CHARGEBACK` | BOOK_CORRECTION, DISPUTE_CHARGEBACK | BOOK_CORRECTION, DISPUTE_CHARGEBACK | - | PROVIDER | `payment_ops` | No |
| `COD_NOT_REMITTED` | CLAIM | CLAIM | - | CARRIER | `carrier_ops` | No |
| `COMMISSION_NOT_ACCRUED` | BOOK_CORRECTION | BOOK_CORRECTION | CLAIM | INTERNAL | `merchant_finance` | No |
| `DUPLICATE_CAPTURE` | BOOK_CORRECTION, REFUND_CUSTOMER | BOOK_CORRECTION, REFUND_CUSTOMER | - | CUSTOMER, PROVIDER | `payment_ops` | No |
| `FALSE_PAYMENT_SUCCESS` | BOOK_CORRECTION, COLLECT_FROM_CUSTOMER, INTERNAL_REVIEW | INTERNAL_REVIEW | - | CUSTOMER, INTERNAL | `payment_ops` | No |
| `FEE_NOT_ACCRUED` | BOOK_CORRECTION | BOOK_CORRECTION | CLAIM | INTERNAL | `merchant_finance` | No |
| `FEE_OVERCHARGE` | BOOK_CORRECTION, CLAIM | CLAIM | - | MARKETPLACE, PROVIDER | `payment_ops` | No |
| `IN_TRANSIT` | WAIT | WAIT | APPLY_BANK_CREDIT, BOOK_CORRECTION, CLAIM, COLLECT_FROM_CUSTOMER, DISPUTE_CHARGEBACK, INTERNAL_REVIEW, LINK_CORRECTION, PROVIDE_DOCUMENTS, REFUND_CUSTOMER | NONE | `merchant_finance` | No |
| `NONE` | WAIT | WAIT | APPLY_BANK_CREDIT, BOOK_CORRECTION, CLAIM, COLLECT_FROM_CUSTOMER, DISPUTE_CHARGEBACK, INTERNAL_REVIEW, LINK_CORRECTION, PROVIDE_DOCUMENTS, REFUND_CUSTOMER | NONE | `merchant_finance` | No |
| `ORDER_MAPPING_ERROR` | INTERNAL_REVIEW | INTERNAL_REVIEW | COLLECT_FROM_CUSTOMER | INTERNAL | `payment_ops` | Yes |
| `PARTIAL_PAYMENT` | BOOK_CORRECTION, COLLECT_FROM_CUSTOMER | - | - | CUSTOMER, INTERNAL | `merchant_finance` | No |
| `PAYOUT_NETTING` | CLAIM | CLAIM | - | MARKETPLACE | `marketplace_ops` | No |
| `PLATFORM_SUBSIDY_MISSING` | BOOK_CORRECTION | BOOK_CORRECTION | CLAIM | INTERNAL | `merchant_finance` | No |
| `PROVIDER_HOLD` | PROVIDE_DOCUMENTS | PROVIDE_DOCUMENTS | - | MARKETPLACE, PROVIDER | `payment_ops` | No |
| `REFUND_NOT_SYNCED` | BOOK_CORRECTION | BOOK_CORRECTION | CLAIM | INTERNAL | `merchant_finance` | No |
| `SETTLEMENT_LATE` | CLAIM | CLAIM | - | MARKETPLACE, PROVIDER | `payment_ops` | No |
| `SHIPPING_OMITTED` | BOOK_CORRECTION, CLAIM | CLAIM | - | MARKETPLACE, PROVIDER | `payment_ops` | No |
| `STALE_FEE_SCHEDULE` | BOOK_CORRECTION | BOOK_CORRECTION | CLAIM | INTERNAL | `merchant_finance` | No |
| `TRANSFER_UNMATCHED` | APPLY_BANK_CREDIT | APPLY_BANK_CREDIT | COLLECT_FROM_CUSTOMER | INTERNAL | `bank_recon` | Yes |
| `WITHHOLDING_NOT_ACCRUED` | BOOK_CORRECTION | BOOK_CORRECTION | CLAIM | INTERNAL | `merchant_finance` | No |

## 7. Edge Cases & Failure-Mode Handling

- **Cross-merchant ID access:** Returns `{"is_error": true, "error_code": "NOT_FOUND"}` without revealing whether the ID exists for another tenant.
- **Token limit (`max_tokens`):** Retries once with doubled `max_tokens` (`32,000`) before failing.
- **Model refusal (`refusal`):** Immediately marks the attempt failed and escalates once to `upper` (or falls back to `deterministic.stand_in`).
- **Tool-call cap (`12` calls) / turn cap (`8` turns) / wall clock (`300s`):** Enforced deterministically in the loop; excess tool calls receive `LIMIT_EXCEEDED`.
- **In-window suppression (`IN_TRANSIT`):** System prompt + `C4`/`C11` guardrails guarantee zero premature claim or dispute drafts inside the contractual settlement + grace window.
- **Order mapping conflict (`ORDER_MAPPING_ERROR`):** Requires human determination (`C10` routes to a person) and blocks customer outreach (`C6`) until a human confirms which order owns the payment.
