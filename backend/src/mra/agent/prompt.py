"""The system prompt (agent-contracts 5).

The file `prompts/investigator.system.md` holds parts 1 to 3 and 6 to 8 and two marker lines. Part 4
is rendered from the loaded catalogue and part 5 from the policy table, so no cause, component or
recipient is written out twice. The version is the hash of the text sent.
"""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from mra.agent.schema import NO_RECIPIENT, CauseCode
from mra.core.params import DEFAULT_AGENT_PARAMS, AgentParams
from mra.core.policy_table import CHASING, HOLDER, POLICY_TABLE, Action, PolicyRow, Recipient
from mra.core.records import RootCause

PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "investigator.system.md"
MARKER_CAUSES = "<!-- part 4: causes -->"
MARKER_POLICY = "<!-- part 5: action policy -->"
PROPOSED = "Proposed by this product:"

# The policy's rows that are not catalogue codes (design 4.7): the review of an order no cause
# explains, which the model names `UNDETERMINED`, and an order that was not assessed.
_PENDING = "CAUSE_PENDING"
_NOT_ASSESSED = "NOT_ASSESSED"

# Who a component goes to when the row says "whoever holds the money" (design 4.7).
_HOLDER_TEXT = (
    "whoever holds the money: the carrier for cash on delivery, the marketplace for its escrow, "
    "the payment provider otherwise"
)

_DEFAULT_ACTION_RULE = (
    "Where the catalogue's default action and the product's actions differ, "
    "the product's actions apply."
)
_PROVISION_RULE = (
    "A provision is not one of the product's actions: never propose one, and never promise or "
    "recommend one in any text; for a chargeback the actions are the dispute and the book entry."
)


@dataclass(frozen=True, slots=True)
class SystemPrompt:
    text: str
    version: str  # the first `prompt_version_hex_length` hex characters of sha256(text)


def _names(actions: Sequence[Action]) -> str:
    return ", ".join(action.value for action in actions)


def render_catalogue(catalogue: Sequence[RootCause]) -> str:
    """Part 4: each row as loaded (code, name, definition, default action, owner), the default
    action followed by what this product proposes for the cause (agent-contracts 5)."""
    lines: list[str] = []
    for row in catalogue:
        policy = POLICY_TABLE.get(row.root_cause_code)
        proposed = "no component" if policy is None else _names(policy.default)
        owner = f" Owner: {row.default_owner}." if row.default_owner else ""
        lines.append(
            f"- {row.root_cause_code} | {row.name_vi} | {row.definition_vi} | "
            f"Default action: {row.default_action_vi} | {PROPOSED} {proposed}.{owner}"
        )
    pending = POLICY_TABLE[_PENDING]
    lines.append(
        f"- {CauseCode.UNDETERMINED.value} | the evidence does not settle the cause | "
        f"{PROPOSED} {_names(pending.default)}. Owner: {pending.owner_team}."
    )
    return "\n".join(lines)


def _recipient(recipient: Recipient | str) -> str:
    return _HOLDER_TEXT if recipient == HOLDER else str(recipient)


def _policy_line(code: str, row: PolicyRow) -> str:
    name = CauseCode.UNDETERMINED.value if code == _PENDING else code
    owner = f"owner {row.owner_team}" if row.owner_team else "owner as in part 4"
    if row.allowed == (Action.WAIT,):
        return f"- {name}: component {Action.WAIT.value} only; recipient {NO_RECIPIENT}; {owner}."
    parts = [f"components, in this order: {_names(row.default)}"]
    also = [a for a in row.allowed if a not in row.default]
    if also:
        parts.append(f"may also include {_names(also)}")
    if row.required != row.default and row.required:
        parts.append(f"must include {_names(row.required)}")
    if row.one_of:
        parts.append(f"at least one of {_names(row.one_of)}")
    parts.append(
        "recipient: "
        + "; ".join(
            f"{a.value} to {_recipient(row.recipients[a])}"
            for a in row.allowed
            if a is not Action.WAIT
        )
    )
    if row.never:
        every_other = set(row.never) == set(Action) - {Action.WAIT}
        parts.append("never " + ("every other component" if every_other else _names(row.never)))
    parts.append(owner)
    if row.customer_contact_forbidden:
        parts.append("no message to any customer")
    return f"- {name}: " + "; ".join(parts) + "."


def render_policy() -> str:
    """Part 5: the action policy from `POLICY_TABLE`, `CHASING` and the holder rule
    (agent-contracts 5)."""
    wait_owner = next(r.owner_team for r in POLICY_TABLE.values() if r.default == (Action.WAIT,))
    rules = [
        "Customer money comes first, and the first component you list is the one the policy "
        "requires first.",
        "The recipient you name is the recipient of the first component.",
        _DEFAULT_ACTION_RULE,
        _PROVISION_RULE,
        "A difference in the books is corrected in the books and is never claimed from a provider.",
        "A bank credit with no order reference is applied and never collected again.",
        "When two identifiers disagree about which order was paid, nothing is sent to either "
        "customer.",
        "Inside the settlement window, no component of "
        f"{_names(sorted(CHASING))} may appear, whatever the cause: money inside the window is on "
        "its way and nothing is chased.",
        "An order with nothing to do, such as a matched order, has no component and the recipient "
        f"{NO_RECIPIENT}; name {wait_owner} as its owner.",
    ]
    causes = [
        _policy_line(code, row) for code, row in POLICY_TABLE.items() if code != _NOT_ASSESSED
    ]
    return "\n".join([*rules, "", *causes])


def system_prompt(
    catalogue: Sequence[RootCause], agent_params: AgentParams = DEFAULT_AGENT_PARAMS
) -> SystemPrompt:
    """The system prompt: the text sent to the model and its version, the first
    `prompt_version_hex_length` hex characters of the SHA-256 of exactly that text
    (agent-contracts 5)."""
    text = (
        PROMPT_PATH.read_text(encoding="utf-8")
        .replace(MARKER_CAUSES, render_catalogue(catalogue))
        .replace(MARKER_POLICY, render_policy())
    )
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return SystemPrompt(text, digest[: agent_params.prompt_version_hex_length.value])
