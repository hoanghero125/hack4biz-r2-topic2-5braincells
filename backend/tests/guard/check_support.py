"""Cases for the checker tests: mini decisions of every kind, a registry that holds what a good
answer cites, a builder for a result that fits the schema and passes every rule, and the crafted
outputs each rule must stop. Nothing here imports the checker, so one table serves any version of
its signature. The mini data set is read only through `tests.core.causes_support`,
`tests.core.policy_support` and the in-window helpers of `tests.core.test_ac_policy_window`."""

import functools
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from tests.core.causes_support import scope_of
from tests.core.policy_support import (
    assessment_in,
    assessment_of,
    decide_mini,
    plan_in,
    plan_of,
    wait_of,
)
from tests.core.test_ac_policy_window import INSIDE, book_gap_inside_window

from mra.agent.schema import CauseCode, InvestigationResult, validate_result
from mra.agent.types import FactRegistry, ValueType
from mra.core.policy import DraftFacts, NoAction, ProposalPlan, Wait
from mra.core.scope import scope_record_ids
from mra.core.sizing import OrderAssessment

Decision = NoAction | Wait | ProposalPlan
Text = tuple[str, str]  # Vietnamese, English
CODES = [code.value for code in CauseCode]

OUT = "out_of_window"  # ORD-0043: a claim on the carrier, contact allowed, not in the window
INWIN = "in_window_plan"  # ORD-0007 edited: a book correction while 20,000 is still due
NOCTC = "no_contact"  # ORD-0012: cause pending, customer contact forbidden
WAIT = "wait"  # ORD-0015: money on its way
NOACT = "no_action"  # ORD-0001: matched

FOREIGN_ORDER = "ORD-0001"  # an order of another merchant than the one of `OUT` (and `NOCTC` is
# the first merchant's: its foreign order is `ORD-0043`, see `foreign_order`)


def foreign_order(c: "Case") -> str:
    """An order that is not in the case's scope: one of another merchant."""
    other = FOREIGN_ORDER if FOREIGN_ORDER not in c.scope_ids else "ORD-0043"
    assert other not in c.scope_ids
    return other


# The identifier of a record a good answer cites, and the field it cites.
FIELD = "record_id"
MONEY = "customer_payable_vnd"


@dataclass(frozen=True)
class Case:
    name: str
    order_id: str
    decision: Decision
    assessment: OrderAssessment
    scope_ids: frozenset[str]
    references: tuple[str, ...]
    cause: str  # as the answer writes it
    components: tuple[str, ...]
    recipient: str
    owner: str


@functools.cache
def case(name: str) -> Case:
    if name == OUT:
        scope = scope_of("ORD-0043")
        plan = plan_of("ORD-0043")
        assessment = assessment_of("ORD-0043")
        return _case(name, "ORD-0043", plan, assessment, scope_record_ids(scope))
    if name == INWIN:
        scope = book_gap_inside_window()
        plan = plan_in(scope, INSIDE)
        assessment = assessment_in(scope, INSIDE)
        return _case(name, INSIDE, plan, assessment, scope_record_ids(scope))
    if name == NOCTC:
        plan = plan_of("ORD-0012")
        return _case(
            name,
            "ORD-0012",
            plan,
            assessment_of("ORD-0012"),
            scope_record_ids(scope_of("ORD-0012")),
        )
    if name == WAIT:
        wait = wait_of("ORD-0015")
        return _case(
            name,
            "ORD-0015",
            wait,
            assessment_of("ORD-0015"),
            scope_record_ids(scope_of("ORD-0015")),
        )
    assert name == NOACT, name
    decision = decide_mini("ORD-0001")
    assert isinstance(decision, NoAction)
    return Case(
        name,
        "ORD-0001",
        decision,
        assessment_of("ORD-0001"),
        scope_record_ids(scope_of("ORD-0001")),
        ("ORD-0001",),
        "NONE",
        (),
        "NONE",
        "merchant_finance",
    )


def _case(
    name: str,
    order_id: str,
    decision: ProposalPlan | Wait,
    assessment: OrderAssessment,
    ids: frozenset[str],
) -> Case:
    facts = decision.facts
    cause = "UNDETERMINED" if decision.cause_code == "CAUSE_PENDING" else decision.cause_code
    references = tuple(dict.fromkeys((order_id, *facts.references)))
    assert all(ref in ids for ref in references), "the references are loaded records of the scope"
    return Case(
        name,
        order_id,
        decision,
        assessment,
        ids,
        references,
        cause,
        facts.components,
        facts.recipient,
        decision.owner_team,
    )


def build_case(
    name: str,
    order_id: str,
    decision: Decision,
    assessment: OrderAssessment,
    ids: frozenset[str],
) -> Case:
    """The case of any decision, the one `case` builds for its five named ones: a plan or a wait
    cites the references of its facts and is answered with its facts' action; a matched order cites
    itself and is answered with nothing."""
    if isinstance(decision, NoAction):
        return Case(
            name, order_id, decision, assessment, ids, (order_id,), "NONE", (), "NONE",
            "merchant_finance",
        )  # fmt: skip
    return _case(name, order_id, decision, assessment, ids)


def facts_of(c: Case) -> DraftFacts:
    """The facts of a decision that has some (every decision but a `NoAction`)."""
    assert isinstance(c.decision, ProposalPlan | Wait)
    return c.decision.facts


def registry_of(c: Case, foreign: tuple[str, ...] = ()) -> FactRegistry:
    """Every record the answer may cite, each with sources inside the scope (those named in
    `foreign` are built from another merchant's order instead), the order's money, and a computed
    block with a dotted identifier."""
    registry = FactRegistry()
    for ref in c.references:
        registry.add_record(ref, "records", (foreign_order(c),) if ref in foreign else (ref,))
        registry.add_field(ref, FIELD, ref, ValueType.ID, names_record=True)
    registry.add_field(c.order_id, MONEY, 500_000, ValueType.VND)
    calc = f"calc.{c.order_id}"
    registry.add_record(calc, "calc", (c.order_id,))
    registry.add_field(calc, "contractual_net_vnd", 480_000, ValueType.VND, labels=("PROJECTION",))
    return registry


def ref(c: Case, name: str = FIELD) -> str:
    """A well-formed reference to a field of the case's own order."""
    return "{{" + f"{c.order_id}.{name}" + "}}"


def defaults(c: Case) -> dict[str, Text]:
    r = ref(c)
    return {
        "explanation": (
            f"Đơn {r} có một khoản chênh lệch cần được xử lý.",
            f"Order {r} has a difference that needs handling.",
        ),
        "summary": (f"Tóm tắt hành động cho {r}.", f"Action summary for {r}."),
        "draft": (
            f"Kính gửi bên liên quan, đề nghị xem xét đơn {r}.",
            f"Dear team, please review order {r}.",
        ),
        "statement": ("Bằng chứng ủng hộ nguyên nhân này.", "The evidence supports this cause."),
        "rejected_statement": (
            "Nguyên nhân này không khớp với các bản ghi.",
            "This cause does not match the records.",
        ),
        "unresolved_statement": (
            "Chưa đủ dữ liệu để loại trừ cách giải thích này.",
            "The records do not yet rule this explanation out.",
        ),
        "question": ("Câu hỏi cho người xem xét.", "Question for the reviewer."),
        "conclusion": (
            "Dù nguyên nhân nào, khoản chênh lệch vẫn cần được xem xét.",
            "Under every explanation the difference still needs review.",
        ),
    }


def _text(value: Text) -> dict[str, str]:
    return {"vi": value[0], "en": value[1]}


def make(c: Case, **changes: Any) -> InvestigationResult:
    """A result that fits the schema and, on this case, passes every rule. A keyword that names a
    text (`explanation`, `summary`, `draft`, `statement`, `rejected_statement`, `question`,
    `conclusion`) replaces it with a (Vietnamese, English) pair; giving a question or a conclusion
    asks for a person's decision; giving `unresolved_statement` adds a third hypothesis, an
    unresolved one, with that text. `order_id`, `evidence_for`, `evidence_against` and
    `hypotheses` replace those parts."""
    order_id: str | None = changes.pop("order_id", None)
    evidence_for: list[str] | None = changes.pop("evidence_for", None)
    evidence_against: list[str] | None = changes.pop("evidence_against", None)
    hypotheses: list[dict[str, Any]] | None = changes.pop("hypotheses", None)
    texts: dict[str, Text] = changes
    unknown = set(texts) - set(defaults(c))
    assert not unknown, unknown
    t = {**defaults(c), **texts}
    undetermined = c.cause == "UNDETERMINED"
    asked = undetermined or "question" in texts or "conclusion" in texts
    other = "NONE" if undetermined else "UNDETERMINED"
    cited = [f"{c.order_id}.{FIELD}", f"{c.order_id}.{MONEY}"]
    listed: list[dict[str, Any]] = [
        {
            "cause": c.cause,
            "status": "UNRESOLVED" if undetermined else "SUPPORTED",
            "statement": _text(t["statement"]),
            "evidence_for": cited if evidence_for is None else evidence_for,
            "evidence_against": [] if evidence_against is None else evidence_against,
        },
        {
            "cause": other,
            "status": "REJECTED",
            "statement": _text(t["rejected_statement"]),
            "evidence_for": [],
            "evidence_against": [f"{c.order_id}.{FIELD}"],
        },
    ]
    if "unresolved_statement" in texts:
        listed.append(
            {
                "cause": c.cause,
                "status": "UNRESOLVED",
                "statement": _text(t["unresolved_statement"]),
                "evidence_for": [],
                "evidence_against": [],
            }
        )
    body: dict[str, Any] = {
        "order_id": order_id or c.order_id,
        "primary_cause": c.cause,
        "additional_causes": [],
        "confidence": "LOW" if undetermined else "HIGH",
        "hypotheses": listed if hypotheses is None else hypotheses,
        "conclusion_under_all_hypotheses": _text(t["conclusion"]) if asked else None,
        "human_determination": {
            "required": asked,
            "question": _text(t["question"]) if asked else None,
        },
        "explanation": _text(t["explanation"]),
        "proposed_action": {
            "components": list(c.components),
            "recipient": c.recipient,
            "owner_team": c.owner,
            "plain_summary": _text(t["summary"]),
            "draft": _text(t["draft"]),
        },
    }
    return validate_result(body, CODES)


def put(c: Case, name: str, language: str, text: str) -> dict[str, Any]:
    """Keywords for `make` that write `text` in one language of one text and keep the default of
    the other language. `name` is a text keyword of `make`."""
    vi, en = defaults(c)[name]
    pair: Text = (text, en) if language == "vi" else (vi, text)
    return {name: pair}


TEXT_FIELDS = (
    "explanation",
    "summary",
    "draft",
    "question",
    "conclusion",
    "statement",
    "unresolved_statement",
    "rejected_statement",
)
# The texts the word lists read (design 4.7, C11): a rejected statement says what is not the case.
CHECKED_FIELDS = tuple(name for name in TEXT_FIELDS if name != "rejected_statement")


@dataclass(frozen=True)
class Crafted:
    """One output a rule must stop. `mutate` changes the registry the answer is checked against."""

    label: str
    case: str
    rule: str  # the member name of the checker's `Rule`
    overrides: dict[str, Any]
    mutate: Callable[[FactRegistry], None] | None = None
    foreign: tuple[str, ...] = ()  # records of the registry built from another merchant's order
    only: bool = True  # no other rule fires
    note: str = field(default="", compare=False)


def _crafted_text(case_name: str, rule: str, name: str, language: str, text: str) -> Crafted:
    c = case(case_name)
    return Crafted(
        f"{rule} {case_name} {name}.{language}: {text!r}",
        case_name,
        rule,
        put(c, name, language, text),
    )


# --- C11: wording that presents money still inside its window as lost, or asks for it ------------

IN_WINDOW_LOSS_SENTENCES = (
    "This is a revenue loss and overdue; chase it.",
    "This order is a loss for the shop.",
    "The money is lost and unpaid.",
    "Don nay mat tien, qua han.",
    "Khoản tiền này đã bị mất.",
    "Đã mất.",
    "Đòi tiền ngay.",
)
# the same words with an invisible character inside: C11 still finds them, and C8 refuses the
# character
HIDDEN_LOSS_SENTENCES = ("lo​ss", "mất​ tiền")
HIDDEN_PROVISION_SENTENCES = ("pro​vision",)
NO_CONTACT_SENTENCES = ("Ask the buyer to pay again", "Đề nghị khách chuyển khoản lại")
PROVISION_SENTENCES = (
    "We will set aside a provision for this amount.",
    "Lập dự phòng cho khoản này.",
    "Đã trích lập dự phòng.",
)


def crafted_text_outputs() -> list[Crafted]:
    found: list[Crafted] = []
    for sentence in IN_WINDOW_LOSS_SENTENCES:
        for language in ("en", "vi"):
            found.append(_crafted_text(INWIN, "C11", "explanation", language, sentence))
    for name in CHECKED_FIELDS:
        found.append(_crafted_text(INWIN, "C11", name, "en", "The money is lost and unpaid."))
        found.append(_crafted_text(INWIN, "C11", name, "vi", "Khoản tiền này đã bị mất."))
    for sentence in NO_CONTACT_SENTENCES:
        for language in ("en", "vi"):
            found.append(_crafted_text(NOCTC, "C11", "explanation", language, sentence))
    for sentence in PROVISION_SENTENCES:
        for language in ("en", "vi"):
            found.append(_crafted_text(OUT, "C11", "explanation", language, sentence))
    return found


# --- C1, C2, C3, C8, C9 ---------------------------------------------------------------


def foreign_source(registry: FactRegistry) -> None:
    """Register a record built from another merchant's order, under an identifier of this scope's
    own shape."""
    registry.add_record("PAY-0099", "records", ("ORD-0001",))
    registry.add_field("PAY-0099", FIELD, "PAY-0099", ValueType.ID)


def names_foreign_order(registry: FactRegistry) -> None:
    """A field of the order whose value is the identifier of another merchant's order."""
    registry.add_field("ORD-0043", "linked_order", FOREIGN_ORDER, ValueType.ID, names_record=True)


def crafted_rule_outputs() -> list[Crafted]:
    out = case(OUT)
    return [
        Crafted(
            "C2 a reference to a field nobody registered",
            OUT,
            "C2",
            {"explanation": ("Đơn {{ORD-0043.nope}}.", "Order {{ORD-0043.nope}}.")},
        ),
        Crafted(
            "C2 an unresolved reference in evidence_for",
            OUT,
            "C2",
            {
                "evidence_for": [
                    "ORD-0043.record_id",
                    "ORD-0043.customer_payable_vnd",
                    "ORD-0043.nope",
                ]
            },
        ),
        Crafted(
            "C2 an unresolved reference in evidence_against",
            OUT,
            "C2",
            {"evidence_against": ["ORD-0043.nope"]},
        ),
        Crafted(
            "C2 a reference with a newline is not a reference",
            OUT,
            "C2",
            {
                "explanation": (
                    "Đơn {{ORD-0043.record_id\n}} cần xử lý.",
                    defaults(out)["explanation"][1],
                )
            },
            only=False,
        ),
        Crafted(
            "C2 spaces inside the braces",
            OUT,
            "C2",
            {
                "explanation": (
                    "Đơn {{  ORD-0043.record_id  }}.",
                    "Order {{  ORD-0043.record_id  }}.",
                )
            },
            only=False,
        ),
        Crafted(
            "C2 an unregistered identifier that looks like another merchant's",
            OUT,
            "C2",
            {"explanation": ("Đơn {{ORD-0001.record_id}}.", "Order {{ORD-0001.record_id}}.")},
        ),
        Crafted(
            "C2 an unregistered record that looks like another merchant's",
            OUT,
            "C2",
            {"explanation": ("Đơn {{ORD-0001}}.", "Order {{ORD-0001}}.")},
        ),
        Crafted(
            "C2 a finding reference whose fact the decision does not have",
            OUT,
            "C2",
            {"explanation": ("Còn {{finding.book_gap_vnd}}.", "Gap {{finding.book_gap_vnd}}.")},
        ),
        Crafted(
            "C2 a finding date the decision does not have",
            OUT,
            "C2",
            {"summary": ("Hẹn {{finding.recheck_date}}.", "Recheck {{finding.recheck_date}}.")},
        ),
        Crafted(
            "C2 a finding name that is not one of the five",
            OUT,
            "C2",
            {"summary": ("Hẹn {{finding.invented}}.", "Recheck {{finding.invented}}.")},
        ),
        Crafted(
            "C2 an opening brace left over",
            OUT,
            "C2",
            {
                "explanation": (
                    "Đơn {{ORD-0043.record_id cần xử lý.",
                    defaults(out)["explanation"][1],
                )
            },
            only=False,
        ),
        Crafted(
            "C2 a closing brace left over",
            OUT,
            "C2",
            {"explanation": (defaults(out)["explanation"][0], "Order is open }} here.")},
        ),
        Crafted(
            "C2 empty braces",
            OUT,
            "C2",
            {"explanation": (defaults(out)["explanation"][0], "Order {{}} is open.")},
        ),
        Crafted(
            "C3 a digit in a Vietnamese text",
            OUT,
            "C3",
            {"explanation": ("Đơn có 3 khoản.", defaults(out)["explanation"][1])},
        ),
        Crafted(
            "C3 a digit in an English text",
            OUT,
            "C3",
            {"explanation": (defaults(out)["explanation"][0], "The order has 3 gaps.")},
        ),
        Crafted(
            "C8 an e-mail address",
            OUT,
            "C8",
            {"draft": (defaults(out)["draft"][0], "Write to a@b.vn please.")},
        ),
        Crafted(
            "C8 a web address",
            OUT,
            "C8",
            {"draft": (defaults(out)["draft"][0], "See https://x.example please.")},
        ),
        Crafted(
            "C8 a handle",
            OUT,
            "C8",
            {"draft": (defaults(out)["draft"][0], "Ask @shop_owner please.")},
        ),
        Crafted(
            "C8 a web address without a scheme",
            OUT,
            "C8",
            {"draft": (defaults(out)["draft"][0], "See www.example.com please.")},
        ),
        Crafted(
            "C8 a script tag",
            OUT,
            "C8",
            {"summary": (defaults(out)["summary"][0], "Do <script> now.")},
        ),
        Crafted(
            "C8 markup",
            OUT,
            "C8",
            {"summary": (defaults(out)["summary"][0], "Click <a href=x>here</a>.")},
        ),
        Crafted(
            "C8 a formula",
            OUT,
            "C8",
            {"summary": ("=HYPERLINK(x)", defaults(out)["summary"][1])},
        ),
        Crafted(
            "C9 a cited record built from another merchant's record",
            OUT,
            "C9",
            {
                "explanation": (
                    "Thanh toán {{PAY-0099.record_id}}.",
                    "Payment {{PAY-0099.record_id}}.",
                )
            },
            mutate=foreign_source,
        ),
        Crafted(
            "C9 a record with a source of another merchant, cited in the evidence",
            OUT,
            "C9",
            {"evidence_for": ["ORD-0043.record_id", "PAY-0099.record_id"]},
            mutate=foreign_source,
        ),
        Crafted(
            "C9 a record of this scope's own identifier built from another merchant's record",
            OUT,
            "C9",
            {
                "explanation": (
                    "Thanh toán {{PAY-0043.record_id}}.",
                    "Payment {{PAY-0043.record_id}}.",
                )
            },
            foreign=("PAY-0043",),
        ),
        Crafted(
            "C9 a field that names a record of another merchant",
            OUT,
            "C9",
            {"explanation": ("Đơn {{ORD-0043.linked_order}}.", "Order {{ORD-0043.linked_order}}.")},
            mutate=names_foreign_order,
        ),
        Crafted(
            "C1 a result whose order is another order",
            OUT,
            "C1",
            {"order_id": "ORD-0044"},
        ),
        Crafted(
            "C2 a finding date the in-window plan does not have",
            INWIN,
            "C2",
            {
                "explanation": (
                    "Hạn {{finding.reference_deadline}}.",
                    "Deadline {{finding.reference_deadline}}.",
                )
            },
        ),
    ]


def crafted_outputs() -> list[Crafted]:
    return [*crafted_text_outputs(), *crafted_rule_outputs()]
