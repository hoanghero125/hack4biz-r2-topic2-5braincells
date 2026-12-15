"""Deterministic generator for the Prompt Engineering Document (Deliverable #8, AI-08).

Reads verbatim from:
- backend/src/mra/agent/prompts/investigator.system.md
- mra.agent.tools.TOOL_DEFINITIONS
- mra.agent.types.investigation_json_schema()
- mra.agent.investigator.TIERS & request parameters
- mra.guard.policy.ACTION_POLICIES

Running `generate_prompt_engineering_doc()` produces byte-identical output every time.
"""

from __future__ import annotations

import json
from pathlib import Path

from mra.agent.investigator import (
    DEFAULT_MAX_TOKENS,
    MAX_TOOL_CALLS,
    MAX_TURNS,
    OUTPUT_EFFORT,
    TIERS,
    WALL_CLOCK_SECONDS,
    load_system_prompt,
    prompt_version,
)
from mra.agent.routing import HIGH_EXPOSURE_THRESHOLD_VND
from mra.agent.tools import TOOL_DEFINITIONS
from mra.agent.types import ALLOWED_FINDING_REFS, investigation_json_schema
from mra.guard.checker import CHECK_RULES
from mra.guard.policy import default_action_policy

DEFAULT_DOC_PATH = Path(__file__).resolve().parents[4] / "docs" / "prompt-engineering.md"


def generate_prompt_engineering_doc() -> str:
    """Build the complete English Prompt Engineering Document directly from code."""
    system_prompt = load_system_prompt().strip()
    p_ver = prompt_version()
    schema_json = json.dumps(investigation_json_schema(), indent=2, sort_keys=True)

    lines: list[str] = [
        "# Prompt Engineering Document — AI Merchant Revenue Assurance Agent",
        "",
        "> **Deliverable #8 (English)** | Generated deterministically from source code "
        "(`mra.agent.prompt_doc`).",
        f"> **Frozen System Prompt Version (`sha256[:12]`):** `{p_ver}`",
        "",
        "## 1. Architecture & Prompt Design Philosophy",
        "",
        "The Investigation Agent operates strictly as a **read-only, single-merchant "
        "investigator** paired with a deterministic rule engine (`mra.core`) and an 11-rule "
        "output checker (`mra.guard.checker`).",
        "",
        "Key engineering principles:",
        "1. **Separation of calculation and explanation:** The agent never computes financial "
        "verdicts from scratch or invents numbers. Every monetary amount, date, and identifier in "
        "bilingual prose (`vi`/`en`) MUST be emitted as a double-brace token "
        "(`{{record_id.field}}` or `{{finding.<field>}}`) resolved deterministically after "
        "verification.",
        "2. **Zero verdict leakage:** The `mra.agent` package is AST-verified to never import "
        "`mra.core.classify`, `mra.core.sizing`, or `mra.core.pipeline`. Tools expose only raw "
        "merchant records and factual comparisons.",
        "3. **Strict tenant & privacy boundaries:** Every tool is bound as a closure over one "
        "`MerchantScope` (no `merchant_id` parameter). Cross-merchant lookups return `NOT_FOUND`. "
        "Buyer PII is stripped at load time and never enters prompts, tools, or logs.",
        "4. **Propose-only human-in-the-loop safety:** All actions are drafts awaiting named "
        "human approval. High-risk causes (`ORDER_MAPPING_ERROR`, `TRANSFER_UNMATCHED`) strictly "
        "forbid customer contact prior to human determination.",
        "",
        "## 2. Two-Tier Model Routing & Request Contract",
        "",
        "| Parameter | Value | Rationale |",
        "|---|---|---|",
        f"| Routine Tier (`routine`) | `{TIERS['routine']['model']}` | Handles ~86.6% of "
        "exceptions (318/367) at low latency and cost |",
        f"| Upper Tier (`upper`) | `{TIERS['upper']['model']}` (beta "
        f"`{', '.join(TIERS['upper'].get('betas', []))}`, fallback "
        f"`{TIERS['upper'].get('fallbacks')}`) | Handles 49/367 hard cases + single-retry "
        "escalations |",
        f"| `max_tokens` | `{DEFAULT_MAX_TOKENS}` (doubled once on `max_tokens` stop) | Prevents "
        "truncated JSON structured output |",
        '| `thinking` | `{"type": "adaptive"}` | Adaptive reasoning budget without manual token '
        "tuning |",
        f"| `output_config.effort` | `{OUTPUT_EFFORT}` | Balanced reasoning depth for financial "
        "reconciliation |",
        "| `temperature` / `top_p` / `top_k` | **Omitted** | Follows Anthropic Messages API best "
        "practices with adaptive thinking |",
        "| `tool_choice` | **Omitted (auto)** | Allows the agent to call only the tools needed "
        "per case |",
        '| Prompt Caching | top-level `cache_control: {"type": "ephemeral"}` plus one on '
        "the frozen system block | Amortizes system prompt + 6 strict tool schemas across "
        "batch runs |",
        f"| Loop Limits | `{MAX_TURNS}` turns, `{MAX_TOOL_CALLS}` tool calls, "
        f"`{int(WALL_CLOCK_SECONDS)}s` wall clock | Hard upper bound on latency and token spend |",
        "",
        "### Deterministic Hard-Case Routing Rule (`mra.agent.routing`)",
        "",
        "An exception is routed directly to `upper` when **any** of four observable conditions "
        "holds (49 of 367 exceptions = 13.4% on the full dataset):",
        "1. `LINK_CONFLICT` — payment gateway reference and OMS order link name different orders.",
        "2. `ASSUMED_CARD_RAIL` — card rail could not be observed and domestic rail was assumed.",
        "3. `PROJECTION` — payment is held or uncaptured and payout date/net is projected.",
        "4. `HIGH_EXPOSURE` — absolute order exposure exceeds `VND "
        f"{HIGH_EXPOSURE_THRESHOLD_VND:,}`.",
        "",
        "Routine-tier failures (checker rejection, schema error, or model refusal) escalate "
        "**once** to `upper`; if `upper` also fails, the system falls back to "
        "`mra.agent.deterministic.stand_in` so no merchant order is left without a safe, "
        "checker-verified explanation.",
        "",
        "## 3. Frozen System Prompt (`investigator.system.md`)",
        "",
        "```markdown",
        system_prompt,
        "```",
        "",
        "## 4. Strict Read-Only Tool Schemas (`mra.agent.tools`)",
        "",
        'Tools are sorted alphabetically by name and declared with `"strict": true`. Every tool '
        'returns `{"records": [...], "computed": [...]}` and registers every returned `(record_id, '
        "field)` into the per-investigation `FactRegistry`.",
        "",
    ]

    for td in sorted(TOOL_DEFINITIONS, key=lambda t: t.name):
        lines.extend(
            [
                f"### `{td.name}`",
                f"- **Description:** {td.description}",
                "```json",
                json.dumps(td.to_anthropic_dict(), indent=2, sort_keys=True),
                "```",
                "",
            ]
        )

    lines.extend(
        [
            "## 5. Structured Output Schema (`InvestigationResult`)",
            "",
            f"Allowed `{{{{finding.*}}}}` reference tokens: "
            f"{', '.join(f'`{r}`' for r in sorted(ALLOWED_FINDING_REFS))}.",
            "",
            "```json",
            schema_json,
            "```",
            "",
            "## 6. Deterministic Guardrails (`C1–C11`) & Action Policy",
            "",
            "Every model output must pass all 11 deterministic checks in `mra.guard.checker` "
            "before being shown to a user:",
            "",
            "| Rule | Name | Rejects when | Result |",
            "|---|---|---|---|",
            *[f"| `{r}` | {n} | {w} | {o} |" for r, n, w, o in CHECK_RULES],
            "",
            "### Action Policy Matrix (`mra.guard.policy`)",
            "",
            "| Cause Code | Allowed | Required | Forbidden | Recipients | Owner | "
            "No customer contact |",
            "|---|---|---|---|---|---|---|",
        ]
    )

    policy = default_action_policy()
    for cause_code in sorted(policy.rules):
        pol = policy.rules[cause_code]

        def _j(items: frozenset[str]) -> str:
            return ", ".join(sorted(items)) or "-"

        lines.append(
            f"| `{cause_code}` | {_j(pol.allowed_components)} | {_j(pol.required_components)} "
            f"| {_j(pol.forbidden_components)} | {_j(pol.allowed_recipients)} "
            f"| `{pol.default_owner}` | {'Yes' if pol.forbids_customer_contact else 'No'} |"
        )

    lines.extend(
        [
            "",
            "## 7. Edge Cases & Failure-Mode Handling",
            "",
            '- **Cross-merchant ID access:** Returns `{"is_error": true, "error_code": '
            '"NOT_FOUND"}` without revealing whether the ID exists for another tenant.',
            "- **Token limit (`max_tokens`):** Retries once with doubled `max_tokens` (`32,000`) "
            "before failing.",
            "- **Model refusal (`refusal`):** Immediately marks the attempt failed and escalates "
            "once to `upper` (or falls back to `deterministic.stand_in`).",
            "- **Tool-call cap (`12` calls) / turn cap (`8` turns) / wall clock (`300s`):** "
            "Enforced deterministically in the loop; excess tool calls receive `LIMIT_EXCEEDED`.",
            "- **In-window suppression (`IN_TRANSIT`):** System prompt + `C4`/`C11` guardrails "
            "guarantee zero premature claim or dispute drafts inside the contractual settlement + "
            "grace window.",
            "- **Order mapping conflict (`ORDER_MAPPING_ERROR`):** Requires human determination "
            "(`C10` routes to a person) and blocks customer outreach (`C6`) until a human "
            "confirms which order owns the payment.",
            "",
        ]
    )

    return "\n".join(lines)


def write_prompt_engineering_doc(path: Path | None = None) -> Path:
    """Write the generated Prompt Engineering Document to disk."""
    target = path if path is not None else DEFAULT_DOC_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(generate_prompt_engineering_doc(), encoding="utf-8")
    return target
