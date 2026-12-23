# Agent contracts

Status: as built, 18 December 2026; parts not built are marked.

Companion to section 4 of [`architecture.md`](architecture.md), the design behind the [solution proposal](proposal.md). This is what the agent code is built to, what the checker tests against, and the source of the prompt engineering document. Model ids, prices and parameter rules were taken from Anthropic's published reference on 10 December 2026.

## 1. Request shape

One shape for every turn of an investigation, on either tier. Nothing in it changes between turns of a conversation except `messages`, which only grows. The tier is fixed before the conversation starts and never changes inside one: every case starts on the routine tier, and the upper tier runs only as the one re-run of design 4.6 (the routing rule of design 4.1 is not built).

```python
TIERS = {
    # every case starts here
    "routine": {"model": "claude-haiku-5-5"},
    # the one re-run of a routine case that failed a check or did not agree; a declined request is retried on another model by the API
    "upper": {"model": "claude-opus-5-5", "betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"},
}

# the beta endpoint only on the upper tier, which sets betas; the routine tier calls client.messages.create
response = client.beta.messages.create(
    **TIERS[tier],
    max_tokens=16000,                                   # thinking counts toward this
    thinking={"type": "adaptive"},                      # always on for the upper model, on by default for the routine one
    output_config={
        "effort": "medium",                             # set explicitly; it is the default of both models
        "format": {"type": "json_schema", "schema": INVESTIGATION_SCHEMA},
    },
    cache_control={"type": "ephemeral"},                # automatic caching of the growing tail
    system=[{
        "type": "text",
        "text": SYSTEM_PROMPT,                          # frozen text, no date, no merchant, no random value
        "cache_control": {"type": "ephemeral"},         # explicit breakpoint: caches tools and system together
    }],
    tools=TOOLS,                                        # sorted by name, each with "strict": True
    messages=messages,
)
```

| Rule | Reason |
|---|---|
| No `temperature`, `top_p` or `top_k` | The model rejects them |
| No `tool_choice` other than the default `auto` | Forced tool use is rejected by `claude-opus-5-5`, and the two tiers send the same request apart from the upper tier's `betas` and `fallbacks`. The prompt says to start with `get_order_dossier`; the loop checks that a tool was called and re-asks once if not |
| No `thinking: {"type": "disabled"}` and no thinking budget | `claude-opus-5-5` rejects both, and both models reject a thinking budget. Effort is the control |
| Check `stop_reason` before reading content | `refusal` and `max_tokens` are handled before anything is parsed or any tool is run |
| Read content blocks by `type`, never by position | A response can begin with thinking blocks whose text is empty |
| Append `response.content` to `messages` unchanged, then all tool results in one user message | The model's reasoning blocks are valid only when the earlier conversation is byte-identical; splitting tool results across messages degrades parallel tool use |
| Record the tier, `response.model`, the message id and `response.usage` on every turn | The serving model can differ after a fallback on the upper tier; cost and cache checks come from `usage` |
| Client: `anthropic.Anthropic()` with no arguments; no SDK retries (`max_retries=0`); request timeout 180 seconds | The command requires `ANTHROPIC_API_KEY`; a rate limit or overload fails the case, and the next `mra agent run` runs it again (design 4.8) |

**Verified by the pass of 17 December 2026:** structured output and strict tools are accepted by both models, and the upper tier's fallback parameters are accepted with them on the beta endpoint. All 367 routine runs and all 140 upper-tier runs were served by the model asked (`docs/generated/agent-eval.md`, "The model that served each tier").

Other jobs (as designed; neither is built: the channel verdicts are the rules', and there is no questions route):

| Job | Differences from the shape above |
|---|---|
| Channel recommendation | No tools. The merchant's fact sheet is the user message. `format` is the recommendation schema. Effort `medium` |
| Questions | Tools `get_order_dossier`, `search_orders` plus two read-only tools over findings and measures. Effort `low`. Output schema: an answer in one language with references |

## 2. Limits of one investigation

| Limit | Value | On reaching it |
|---|---|---|
| Model turns | 8 | Status `FAILED`, class `BUDGET` |
| Tool calls | 12 | Same |
| Wall clock | 300 seconds | Status `FAILED`, class `TIMEOUT` |
| Size of one tool result | 20 records for a search or a list of bank lines, one order for a dossier; a cash day lists its orders only up to 20 | `LIMIT_EXCEEDED` returned to the model |
| Retry on `max_tokens` | Once, with `max_tokens` doubled, cut to what the output ceiling of the investigation leaves; no retry if that is less than the first limit | Then `FAILED`, class `TRUNCATED`, or `BUDGET` when no retry fits |

## 3. Tools

All tools are read-only and are built per investigation as closures over one merchant's scope. None has a merchant parameter. Every optional input is required and nullable, so the schemas are strict. Results are JSON with keys sorted.

```json
[
  {
    "name": "compare_contract_rows",
    "description": "Price this order under every contract row the merchant has with the order's payment provider, including rows no longer in force and both card rails. Call this when a fee charged or a fee in the books may not match the contract. Returns, per row: the fee, commission, payout deduction and net this order would have, whether the row is in force on the transaction date, whether its fee equals the fee charged in the payout, and whether its fee equals the fee recorded in the books.",
    "strict": true,
    "input_schema": {
      "type": "object",
      "properties": {
        "order_id": {"type": "string", "description": "An order id of this merchant, exactly as returned by another tool."}
      },
      "required": ["order_id"],
      "additionalProperties": false
    }
  },
  {
    "name": "get_cash_drawer_day",
    "description": "Return the end-of-day cash count of this merchant for one business date: expected cash, counted cash, the variance, and the cash orders of that day. Call this for an order paid in cash.",
    "strict": true,
    "input_schema": {
      "type": "object",
      "properties": {
        "business_date": {"type": "string", "format": "date"}
      },
      "required": ["business_date"],
      "additionalProperties": false
    }
  },
  {
    "name": "get_journal",
    "description": "Return the journal lines the merchant posted for this order: account code, the account's role, debit, credit. Call this to see exactly which booking is missing or differs from the payout.",
    "strict": true,
    "input_schema": {
      "type": "object",
      "properties": {
        "order_id": {"type": "string"}
      },
      "required": ["order_id"],
      "additionalProperties": false
    }
  },
  {
    "name": "get_order_dossier",
    "description": "Return everything recorded about one order of this merchant: the order, what the order system believes, the payments attached to it by the gateway reference and by the order system's own link, the payout lines of those payments, the payout and its bank credit, the receivable row, the delivery, refunds, and the entitlement computed from the contract with its expected payout date and window. Always call this first for the order under investigation, and call it again for any related order it names.",
    "strict": true,
    "input_schema": {
      "type": "object",
      "properties": {
        "order_id": {"type": "string"}
      },
      "required": ["order_id"],
      "additionalProperties": false
    }
  },
  {
    "name": "list_unlinked_bank_lines",
    "description": "List this merchant's bank statement lines that are not linked to any payout, inside a date window. Call this to test whether money arrived or left outside a payout: a customer transfer that was never applied to an order, or a debit from a card acquirer after a sale was paid out. Each line carries its class, the class of its counterparty, and facts derived from its text; the text itself is never returned.",
    "strict": true,
    "input_schema": {
      "type": "object",
      "properties": {
        "date_from": {"type": "string", "format": "date"},
        "date_to": {"type": "string", "format": "date"},
        "direction": {"type": "string", "enum": ["CREDIT", "DEBIT", "ANY"]},
        "amount_vnd": {"anyOf": [{"type": "integer"}, {"type": "null"}], "description": "Exact amount to look for, positive, or null for any amount."}
      },
      "required": ["date_from", "date_to", "direction", "amount_vnd"],
      "additionalProperties": false
    }
  },
  {
    "name": "search_orders",
    "description": "Find other orders of this merchant by amount, date and payment state. Call this to find the order a payment or a bank credit may really belong to. Returns at most 20 order summaries.",
    "strict": true,
    "input_schema": {
      "type": "object",
      "properties": {
        "amount_vnd": {"anyOf": [{"type": "integer"}, {"type": "null"}], "description": "Customer payable to match exactly, or null."},
        "date_from": {"anyOf": [{"type": "string", "format": "date"}, {"type": "null"}]},
        "date_to": {"anyOf": [{"type": "string", "format": "date"}, {"type": "null"}]},
        "payment_state": {"type": "string", "enum": ["ANY", "NO_CAPTURE", "PENDING_TRANSFER", "CAPTURED_NOT_PAID_OUT", "PAID_OUT"]}
      },
      "required": ["amount_vnd", "date_from", "date_to", "payment_state"],
      "additionalProperties": false
    }
  }
]
```

### 3.1 Result envelope

```json
{
  "records": [
    {"id": "PAY-000045", "table": "payments", "fields": {"amount_vnd": 436000, "status": "collected_by_carrier", "provider_code": "JNT"}}
  ],
  "computed": [
    {"id": "calc.ORD-00047", "fields": {"contractual_net_vnd": 418460, "expected_payout_date": "2026-09-14", "grace_ends": "2026-09-15", "cutoff_inside_window": false}}
  ]
}
```

Every `(id, field)` pair that leaves a tool is entered in the investigation's fact registry with its value and type (`vnd`, `date`, `datetime`, `int`, `bps`, `code`, `bool`, `id`). A reference in the agent's text is `{{id.field}}`, or `{{id}}` for the record itself. A record may also carry `labels` (field to label codes, such as `ASSUMED_CARD_RAIL`) and `withheld` (fields whose loaded value is not one plain token, returned as null); neither is a field. A loaded record carries only fields that are the same whichever order is asked about; a value relative to one order, such as which payments are linked to it or a contract row's prices for it, is a computed block whose id names the order. The order identifiers in the example are illustrative; none is fixed in the code or the prompt.

Errors are returned as a tool result with `is_error: true`:

```json
{"error": {"code": "NOT_FOUND", "message": "No such order for this merchant."}}
```

Codes: `NOT_FOUND` (also for anything outside the merchant), `INVALID_INPUT`, `LIMIT_EXCEEDED`.

### 3.2 What the dossier contains

| Block | Fields | Notes |
|---|---|---|
| `order` | Channel, order time, fulfilment status, promise and delivery times, cancellation time, GMV, discounts, shipping amounts, seller basis, customer payable, VAT, e-invoice status | No name, phone or note |
| `order_system_belief` | Payment status, settlement status, amount it says was paid | Labelled as a belief |
| `payments_by_gateway_reference` | Per payment: provider, method, status, initiated and completed times, amount, fee shown, failure or hold reason code | |
| `payments_by_order_system_link` | The same for payments the order system attached to this order | When the two lists differ: `link_conflict: true` and `related_order_ids` |
| `payout_lines` | Per payment: line type, amount, the payout it sits in | Lines are joined by transaction id |
| `payout` and `bank_line` | Payout date, net, bank reference; the bank line's date and amount | |
| `receivable` | Invoice amount, VAT, revenue, fee, commission, withholding and shipping booked, bank and cash booked, open receivable, balance on 3387 | |
| `shipment` | Carrier, COD amount, carrier fee, expected remittance date, remittance status, delivery time | COD only |
| `refunds` | Status, amount, completion time | |
| `entitlement` | Contract row in force, fee breakdown, contractual net, expected payout date, last day of grace, whether the cut-off is inside the window, labels (`ASSUMED_CARD_RAIL`, `PROJECTION`), or the reason there is no figure | Computed by the core |
| `comparisons` | Money received in payouts; fee charged against the contract fee; sale line against customer payable; each booked amount against its payout line; delivered against promised; counts of captures | Differences are precomputed so the model never subtracts |

Never in a tool result: the core's cause for the order, its exposure, its entitlement basis, or its priority.

## 4. Output of an investigation

Field names are snake case inside the agent; the API maps them to camel case. Every `text` object is `{"vi": string, "en": string}` and may contain references but no digits.

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["order_id", "primary_cause", "additional_causes", "confidence", "hypotheses",
               "conclusion_under_all_hypotheses", "human_determination", "explanation", "proposed_action"],
  "properties": {
    "order_id": {"type": "string"},
    "primary_cause": {"$ref": "#/$defs/cause"},
    "additional_causes": {"type": "array", "items": {"$ref": "#/$defs/cause"}},
    "confidence": {"type": "string", "enum": ["HIGH", "MEDIUM", "LOW"]},
    "hypotheses": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["cause", "status", "statement", "evidence_for", "evidence_against"],
        "properties": {
          "cause": {"$ref": "#/$defs/cause"},
          "status": {"type": "string", "enum": ["SUPPORTED", "REJECTED", "UNRESOLVED"]},
          "statement": {"$ref": "#/$defs/text"},
          "evidence_for": {"type": "array", "items": {"type": "string"}},
          "evidence_against": {"type": "array", "items": {"type": "string"}}
        }
      }
    },
    "conclusion_under_all_hypotheses": {"anyOf": [{"$ref": "#/$defs/text"}, {"type": "null"}]},
    "human_determination": {
      "type": "object",
      "additionalProperties": false,
      "required": ["required", "question"],
      "properties": {
        "required": {"type": "boolean"},
        "question": {"anyOf": [{"$ref": "#/$defs/text"}, {"type": "null"}]}
      }
    },
    "explanation": {"$ref": "#/$defs/text"},
    "proposed_action": {
      "type": "object",
      "additionalProperties": false,
      "required": ["components", "recipient", "owner_team", "plain_summary", "draft"],
      "properties": {
        "components": {
          "type": "array",
          "items": {"type": "string", "enum": ["WAIT", "CLAIM", "PROVIDE_DOCUMENTS", "DISPUTE_CHARGEBACK", "REFUND_CUSTOMER",
                                              "COLLECT_FROM_CUSTOMER", "BOOK_CORRECTION", "LINK_CORRECTION",
                                              "APPLY_BANK_CREDIT", "INTERNAL_REVIEW"]}
        },
        "recipient": {"type": "string", "enum": ["CARRIER", "PROVIDER", "MARKETPLACE", "CUSTOMER", "INTERNAL", "NONE"]},
        "owner_team": {"type": "string", "enum": ["merchant_finance", "payment_ops", "marketplace_ops", "carrier_ops", "bank_recon", "store_ops"]},
        "plain_summary": {"$ref": "#/$defs/text"},
        "draft": {"$ref": "#/$defs/text"}
      }
    }
  },
  "$defs": {
    "cause": {"type": "string", "enum": ["NONE", "IN_TRANSIT", "FEE_NOT_ACCRUED", "FEE_OVERCHARGE", "STALE_FEE_SCHEDULE",
              "SETTLEMENT_LATE", "REFUND_NOT_SYNCED", "COD_NOT_REMITTED", "TRANSFER_UNMATCHED", "DUPLICATE_CAPTURE",
              "PARTIAL_PAYMENT", "PLATFORM_SUBSIDY_MISSING", "COMMISSION_NOT_ACCRUED", "PROVIDER_HOLD", "SHIPPING_OMITTED",
              "CHARGEBACK", "CANCEL_NOT_REFUNDED", "ORDER_MAPPING_ERROR", "FALSE_PAYMENT_SUCCESS", "CASH_DRAWER_SHORT",
              "WITHHOLDING_NOT_ACCRUED", "PAYOUT_NETTING", "UNDETERMINED"]},
    "text": {
      "type": "object",
      "additionalProperties": false,
      "required": ["vi", "en"],
      "properties": {"vi": {"type": "string"}, "en": {"type": "string"}}
    }
  }
}
```

The list of causes is generated from `reference/root_causes.csv` at start-up, with `UNDETERMINED` added; it is written out here for reading. The output has no field for the amount at stake, the number of approvers or any execution step: those come from the core.

| Field | Meaning | Checked by |
|---|---|---|
| `primary_cause`, `additional_causes` | The agent's reading | Agreement |
| `hypotheses` | Every explanation tested, with the references that support and contradict it. At least the chosen cause and one alternative | C2, C10 |
| `conclusion_under_all_hypotheses` | What is true whichever unresolved hypothesis holds. Required when evidence conflicts | Shown on the AI analysis tab |
| `human_determination` | The question the agent would put to a person. Its text is checked; it routes nothing (only the rules' plan sends a finding to a person) | C2, C3, C8, C11 |
| `explanation` | Two or three sentences the owner or finance manager can read when approving | C2, C3, C8, C11 |
| `plain_summary` | The proposed action in one plain sentence | Same; checked, not served by the API |
| `draft` | The agent's text for the recipient: a claim, a refund proposal, a journal correction in words | Same; checked, and served as the text of the proposal's letter when it cites the proposal's amount; otherwise the letter carries the rules' draft |
| `components`, `recipient`, `owner_team` | The action in structured form | C4, C5, C6, C7 |

References allowed that the model has not seen: `{{finding.exposure_vnd}}`, `{{finding.action_amount_vnd}}`, `{{finding.book_gap_vnd}}`, `{{finding.recheck_date}}`, `{{finding.reference_deadline}}`. They resolve from the core's finding when the text is rendered.

## 5. System prompt, outline

The file `agent/prompts/investigator.system.md` is the prompt, with part 4 rendered from the loaded catalogue and part 5 from the policy table. Its version is the first twelve characters of the SHA-256 of the text sent and is carried by every investigation and stored with every live one. The prompt engineering document is generated from this file, the tool definitions, the output schema and the request parameters, and a test fails when the committed document differs.

| Part | Content |
|---|---|
| 1. Role | You investigate one order of one Vietnamese merchant for differences between what the merchant was entitled to and what the payment, payout, bank and book records show. You propose; a named person approves; you never execute a refund, a claim, a chargeback response, a journal entry or a write-off |
| 2. Method | Start with the dossier. State the explanations that could fit. Test each with a tool where the dossier does not settle it. Say which evidence supports and which contradicts each one. Choose the cause the evidence supports. If the evidence conflicts, do not choose by guessing: say what is true under every remaining explanation and what a person must confirm |
| 3. Reading money and dates | Every amount and date comes from a tool. Do not add, subtract or count days; the comparisons are computed for you. Money whose cut-off is inside the window is on its way: it is not a loss and nothing is chased |
| 4. The causes | The 22 entries of the catalogue with their definitions and default actions, in Vietnamese as published, plus `UNDETERMINED` |
| 5. Action policy | The table in section 4.7 of [`architecture.md`](architecture.md). Customer money comes first. A difference in the books is corrected in the books and is never claimed from a provider. A bank credit with no order reference is applied, never collected again. When two identifiers disagree about which order was paid, nothing is sent to either customer. The recipient named is the first component's |
| 6. Writing | Vietnamese and English. Plain words first; the owner or finance manager, who approves, must understand the explanation and the summary, and the accountant must be able to check them against the entries. Write no digits: every amount, date, count and identifier is a reference in double braces to a field a tool returned. Do not write a number in words. Do not name a person |
| 7. Honesty | Use `UNDETERMINED` and low confidence when the evidence does not settle the cause. Never invent a record or a reference |
| 8. Examples | Three worked investigations from the synthetic test fixture: one overdue carrier remittance, one book difference with the money right, one pair with conflicting identifiers |

## 6. Output of a channel recommendation (as designed; not built)

| Field | Content |
|---|---|
| `summary` | Text in both languages |
| `channels[]` | Per channel and provider: `verdict` (`KEEP`, `CHANGE_PROVIDER`, `ADD`, `DROP`, `NOT_ENOUGH_DATA`), `candidate_id` (must be one of the candidates the core supplied), `reason` (text with references), `evidence` (references) |
| `vpbank_alternatives[]` | Per non-VPBank verdict: `service` (from the mapping), `comparison` (text with references to the terms table and the merchant's figures), `what_would_make_it_better` (text using the core's break-even references) |
| `priority_order` | Candidate ids in the order the merchant should act |

The model never states a status. As designed, the badge on each figure (contract, published with its date and source, or assumption) was to be rendered from the registry entry the reference points to; as built, the badges come from the status the rules' recommendation carries.

## 7. Deterministic stand-in

`agent/deterministic.py` produces the same investigation schema from the core's finding: the primary cause is the core's, the hypotheses are the cause and its documented near-misses, the texts are templates per cause in both languages with the same references. It is the content of the rules-only answer and the replacement text when the checker rejects or replaces the agent's text (the oracle of design 4.10 is not built). Its `source` is `DETERMINISTIC` and the screen says so.
