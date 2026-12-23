"""Rules the repository keeps over its own text and its own source: no ticket-style identifier (a
capital letter, a hyphen and a number) in the agent, guard and batch packages, in their tests or in
the sentences of the proposal documents written for them (AC-33); no `Any` and no environment read
in those packages (AC-89); the proposal documents say what the code does (AC-88); and every
citation of a section or of an acceptance criterion points at a heading or a definition that
exists, every cited section being a heading of the document named (AC-97).

The type-checking half of AC-89 is a command (`mypy --strict`, with and without the extra), not a
test. The criteria are in `ACCEPTANCE.md` in this folder."""

import ast
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
SOURCE = BACKEND / "src" / "mra"
TESTS = BACKEND / "tests"


def find_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "docs" / "proposal" / "architecture.md").is_file():
            return parent
    raise AssertionError("the proposal documents were not found above this file")


ROOT = find_root()
DOCS = ROOT / "docs" / "proposal"
ARCHITECTURE = DOCS / "architecture.md"
CONTRACTS = DOCS / "agent-contracts.md"

PRODUCT_DIRS = [SOURCE / "agent", SOURCE / "guard", SOURCE / "batch"]
TEST_DIRS = [TESTS / "agent", TESTS / "guard", TESTS / "batch"]
CORE_TESTS = [
    TESTS / "core" / name
    for name in (
        "test_agent_params.py",
        "test_cash_day_orders.py",
        "test_net_under_contract.py",
        "test_order_comparisons.py",
        "test_policy_window_recipients.py",
        "test_scope_record_ids.py",
    )
]
TEXT_SUFFIXES = {".py", ".md"}

# built in pieces so that this file does not match the patterns it looks for
TICKET_ID = re.compile(r"\b[WXTUVGN]-\d+\b")
# citation forms the repository's documents do not use
UNUSED_CITATION = re.compile(
    r"design 1\." + r"\d+|design 1" + r",|section 7" + r", item \d+|design section \d+",
    re.IGNORECASE,
)
# a section number alone in parentheses, as in "(1.4)": it must name a heading of the architecture
BARE_SECTION = re.compile(r"\((\d+\.\d+)\)")
# words that name how the work was arranged and have no place in the checks or their documents
ARRANGEMENT_WORDS = re.compile(
    r"(?<!internal )\brev" + r"iew\b|\bworking[ -]" + r"(?:note|document)s?\b",
    re.IGNORECASE,
)
DESIGN_CITATION = re.compile(r"\bdesign (\d+(?:\.\d+)?(?:, \d+(?:\.\d+)?)*)", re.IGNORECASE)
CONTRACTS_CITATION = re.compile(r"\bagent-contracts (\d+(?:\.\d+)?(?:, \d+(?:\.\d+)?)*)")
NUMBERED_HEADING = re.compile(r"^#{2,4} (\d+(?:\.\d+)?)\.?\s", re.MULTILINE)
CRITERION_IN_TEXT = re.compile(r"\bAC-(\d+)\b")
CRITERION_IN_NAME = re.compile(r"\btest_ac(\d+)_")
ACCEPTANCE_NAME = re.compile(r"\bACCEPTANCE\w*\.md\b")


# --- the text the rules read ------------------------------------------------------------------


def text_files(folder: Path) -> list[Path]:
    return sorted(
        p
        for p in folder.rglob("*")
        if p.is_file() and p.suffix in TEXT_SUFFIXES and "__pycache__" not in p.parts
    )


def python_files(folders: list[Path]) -> list[Path]:
    return [p for folder in folders for p in text_files(folder) if p.suffix == ".py"]


def segment_of(path: Path, name: str) -> str:
    """The source of one top-level function or class of a module."""
    source = path.read_text(encoding="utf-8")
    for node in ast.parse(source).body:
        if isinstance(node, ast.FunctionDef | ast.ClassDef) and node.name == name:
            segment = ast.get_source_segment(source, node)
            assert segment is not None
            return segment
    raise AssertionError(f"{name} is not defined in {path.name}")


def parameter_block() -> str:
    """The block of `core/params.py` that holds the parameters of the agent and the checker."""
    source = (SOURCE / "core" / "params.py").read_text(encoding="utf-8")
    start = source.index("# --- The agent and the checker")
    return source[start:]


def product_texts() -> dict[str, str]:
    """Every file of the three packages and the core code written for them, by label."""
    texts = {
        str(p.relative_to(SOURCE)): p.read_text(encoding="utf-8")
        for folder in PRODUCT_DIRS
        for p in text_files(folder)
    }
    core = SOURCE / "core"
    for name in ("comparisons.py", "policy.py", "policy_types.py"):
        texts[f"core/{name}"] = (core / name).read_text(encoding="utf-8")
    texts["core/forecast.py net_under_contract"] = segment_of(
        core / "forecast.py", "net_under_contract"
    )
    texts["core/evidence.py CashDayOrders"] = segment_of(core / "evidence.py", "CashDayOrders")
    texts["core/evidence.py cash_day_orders"] = segment_of(core / "evidence.py", "cash_day_orders")
    texts["core/scope.py scope_record_ids"] = segment_of(core / "scope.py", "scope_record_ids")
    texts["core/params.py the agent block"] = parameter_block()
    return texts


def texts_of_the_tests() -> dict[str, str]:
    """Every file of the three test folders and the six core test files with their document."""
    files = [p for folder in TEST_DIRS for p in text_files(folder)]
    files += CORE_TESTS + [TESTS / "core" / "ACCEPTANCE_AGENT.md"]
    return {str(p.relative_to(TESTS)): p.read_text(encoding="utf-8") for p in files if p.is_file()}


def lines_matching(texts: dict[str, str], pattern: re.Pattern[str]) -> list[str]:
    found = []
    for label, text in texts.items():
        for number, line in enumerate(text.splitlines(), start=1):
            for match in pattern.finditer(line):
                found.append(f"{label}:{number}: {match.group(0)}")
    return found


# --- the sentences of the proposal documents --------------------------------------------------

Change = tuple[str, Path, tuple[str, ...], str]
# (row, document, text that must be gone, text that must be there)

CHANGES: list[Change] = [
    (
        "D1",
        ARCHITECTURE,
        (
            "def investigate(scope: MerchantScope, order_id: OrderId, mode: AgentMode)"
            " -> Investigation",
        ),
        "def investigate(scope: MerchantScope, order_id: OrderId, tier: Tier, *,"
        " client: ModelClient) -> Investigation   # one tier; the checker, the re-run and the"
        " stand-in are the caller's"
        " (mra.batch)",
    ),
    (
        "D2",
        ARCHITECTURE,
        (
            "def check(result: InvestigationResult, registry: FactRegistry, assessment: "
            "OrderAssessment, policy: ActionPolicy) -> CheckReport",
        ),
        "def check(result: InvestigationResult | None, registry: FactRegistry, decision: "
        "NoAction | Wait | ProposalPlan, *, scope_record_ids: frozenset[str]) -> CheckReport",
    ),
    (
        "D3",
        ARCHITECTURE,
        (
            "| C8 Personal data | The text contains a clear value of a sensitive field of this case"
            " | Reject |",
            "| C8 Personal data | The text contains an e-mail address, an @handle, a web address,"
            " markup or a formula (no clear personal value is loaded to compare with; digits are"
            " C3's) | Reject |",
        ),
        "| C8 Personal data | The text contains an e-mail address, an @handle, a web address,"
        " markup or a formula, or a character outside the letters, punctuation and spaces a"
        " message needs (no clear personal value is loaded to compare with; digits are C3's)"
        " | Reject |",
    ),
    (
        "D4",
        ARCHITECTURE,
        (
            "The server knows the clear values for the case and rejects any agent text that"
            " contains one (section 4.7)",
        ),
        "The checker rejects agent text that carries an e-mail address, a handle, a web address or"
        " markup (section 4.7, C8)",
    ),
    (
        "D5",
        ARCHITECTURE,
        (
            "| The model sees pseudonyms | Where the agent needs to know that two records share a"
            " payer, a tool returns `payer_ref`, a keyed hash shortened to six characters, stable"
            " within a run |",
        ),
        "| The model sees no payer | No tool returns a payer or buyer value, not even a"
        " pseudonym: the loader keeps none |",
    ),
    (
        "D6",
        ARCHITECTURE,
        ("counterparty class, pseudonymous payer reference, amount, date, derived text facts",),
        "class, counterparty class, amount, date, derived text facts",
    ),
    (
        "D7",
        ARCHITECTURE,
        ("300 seconds per case",),
        "180 seconds per request, 300 seconds per investigation, at most 8 model turns and 12 tool"
        " calls",
    ),
    (
        "D8",
        ARCHITECTURE,
        ("| Call a model |",),
        "| Call a model, or import from mra.agent anything but the result shape and its types |",
    ),
    (
        "D9",
        ARCHITECTURE,
        (
            "The input hash covers the order's evidence sheet and the rules version, so after a"
            " rule change only the cases whose evidence changed are paid for again.",
            "The input hash covers the system text and the order's dossier, both computed before"
            " the first request, so after a rule change only the cases whose evidence changed are"
            " paid for again.",
            "The input hash covers the system text and the first message, which holds the order's"
            " dossier, both computed before the first request, so after a rule change only the"
            " cases whose evidence changed are paid for again.",
        ),
        "The input hash covers the system text, the first message and the order's dossier, all"
        " computed before the first request, so after a rule change only the cases whose evidence"
        " changed are paid for again.",
    ),
    (
        "D10",
        CONTRACTS,
        ("seller basis, customer payable, e-invoice status; `buyer_ref`",),
        "seller basis, customer payable, VAT, e-invoice status |",
    ),
    (
        "D11",
        CONTRACTS,
        ("fee shown, failure or hold reason code, `payer_ref`",),
        "fee shown, failure or hold reason code |",
    ),
    (
        "D14",
        CONTRACTS,
        ("account code, account name, debit, credit",),
        "account code, the account's role, debit, credit",
    ),
    (
        "D15",
        CONTRACTS,
        ("20 records for a search, one order for a dossier",),
        "20 records for a search or a list of bank lines, one order for a dossier; a cash day lists"
        " its orders only up to 20",
    ),
    (
        "D13",
        CONTRACTS,
        (),
        "A record may also carry `labels` (field to label codes, such as `ASSUMED_CARD_RAIL`) and"
        " `withheld` (fields whose loaded value is not one plain token, returned as null);"
        " neither is a field. A loaded record carries only fields that are the same whichever"
        " order is asked about; a value relative to one order, such as which payments are linked"
        " to it or a contract row's prices for it, is a computed block whose id names the order.",
    ),
    (
        "D16 and D27, the final sentence",
        CONTRACTS,
        (
            "is the prompt, verbatim.",
            "of the SHA-256 of the file and is stored on every investigation.",
        ),
        "The file `agent/prompts/investigator.system.md` is the prompt, with part 4 rendered from"
        " the loaded catalogue and part 5 from the policy table. Its version is the first twelve"
        " characters of the SHA-256 of the text sent and is carried by every investigation"
        " and stored with every live one.",
    ),
    (
        "D17",
        ARCHITECTURE,
        (
            "Starting every investigation: calling the agent and the checker, and storing the"
            " result through the workflow store",
            "and agreement to its caller and stores nothing yet (section 4.5)",
        ),
        "Running one case (the agent, the checker, the agreement, at most one re-run on the upper"
        " tier and the rules-only stand-in), and running a chosen set of cases, storing each"
        " through the workflow store as it finishes (section 4.5)",
    ),
    (
        "D18",
        ARCHITECTURE,
        (
            "The batch run calls the agent, then the checker, then stores the investigation, the"
            " check report and the agreement through the workflow store.",
            "are a later step (section 4.5).",
        ),
        "The batch run calls the agent, then the checker; the command `mra agent run` stores each"
        " finished case, with its investigations, check reports and agreement, through the"
        " workflow store (section 4.5).",
    ),
    (
        "D19",
        ARCHITECTURE,
        (
            "Transcripts, proposals and audit events are stored with their merchant and served"
            " only through scoped routes.",
            "investigations and their transcripts will be too, once they are stored",
        ),
        "Proposals, investigations with their steps, and audit events are stored with their"
        " merchant and served only through scoped routes (section 4.5).",
    ),
    (
        "D20",
        ARCHITECTURE,
        ("tool result and stored transcript produced",),
        "every JSON payload, tool result and transcript produced for merchant A",
    ),
    (
        "D21",
        ARCHITECTURE,
        ("it stores nothing. The rest of this paragraph",),
        "`run_case` in `mra.batch` runs one case and returns its investigations, check reports and"
        " agreement; `run_batch` runs a chosen set and stores each case.",
    ),
    (
        "D22",
        ARCHITECTURE,
        (
            "The batch run honours the SDK's automatic retries, is resumable, and takes the"
            " concurrency as an option, so a low limit lengthens the run and breaks nothing.",
        ),
        "The batch run makes no SDK retry (section 4.8) and takes the concurrency as an option."
        " It stores each case as it finishes, so it is resumable: a case a limit stopped is shown"
        " rules-only and run again by the next run of the command, and a run stops starting cases"
        " after three such cases in a row. A low limit lengthens the run and breaks nothing.",
    ),
    (
        "D23",
        ARCHITECTURE,
        ("Both runs are stored.", "and stored with it once cases are stored"),
        "Both runs are kept in the case's record and stored with it (section 4.5).",
    ),
    (
        "D24",
        ARCHITECTURE,
        (
            "| Rate limit, overload | The SDK retries; the batch run backs off and continues |",
            "a later pass runs it again with a backoff that honours `retry-after`",
        ),
        '| Rate limit, overload | SDK error; no retry inside the investigation | Failed, "Rules'
        ' only"; the next run of `mra agent run` runs it again, and a run stops starting cases'
        " after three such cases in a row; the service's `retry-after` is not read (section 4.5) |",
    ),
    (
        "D25",
        ARCHITECTURE,
        (
            "A recorded run can be moved between machines with `mra agent export`",
            "Once runs are stored (section 4.5), a recorded run can be moved",
        ),
        "Runs are stored in the workflow database (section 4.5); moving a recorded run between"
        " machines (`mra agent export`, `mra agent import`) is not built, and a recorded run is"
        " not committed, because it is derived from the organisers' data.",
    ),
    (
        "D26",
        ARCHITECTURE,
        (
            "the investigation tab reads the stored investigation.",
            "the investigation tab is to read the stored investigation, which is not stored yet",
        ),
        "The live re-run from the screen is cut; the investigation tab reads the stored"
        " investigation (section 4.5).",
    ),
    (
        "D28",
        ARCHITECTURE,
        (
            "Two entry points sit on top of these packages: the API, and the batch run,"
            " `mra.batch`, started by the command `mra agent run` in `cli.py`, which starts every"
            " investigation and imports agent, guard, workflow and core.",
            "to be started by the command `mra agent run` in `cli.py` (a later step, section 4.5)"
            " and imports agent, guard, workflow and core.",
            "and the workflow store once it stores cases;",
        ),
        "Three entry points sit on top of these packages: the API; the batch run, `mra.batch`,"
        " which imports agent, guard and core, and the workflow store;",
    ),
    (
        "D29",
        ARCHITECTURE,
        (
            "| C2 References | A reference is not in this investigation's fact registry or the"
            " finding's allowed set | Reject |",
        ),
        "| C2 References | A reference is not in this investigation's fact registry or the"
        " finding's allowed set, or a brace is left once references are removed | Reject |",
    ),
    (
        "D30",
        ARCHITECTURE,
        (
            "| C5 Action policy | An action component is not allowed by the core's action policy"
            " for the order, or a required component is missing (table below, as C4 narrows it"
            " inside the window) | Reject |",
        ),
        "| C5 Action policy | An action component is not allowed by the core's action policy for"
        " the order, a required component is missing, the first component is not the one the"
        " policy requires first, the recipient is not the first component's, or a plan is"
        " answered with no component (table below, as C4 narrows it inside the window)"
        " | Reject |",
    ),
    (
        "D31",
        ARCHITECTURE,
        (
            "| C10 Evidence | Fewer than two resolvable evidence references on a supported"
            " hypothesis | Person |",
        ),
        "| C10 Evidence | Fewer than two hypotheses, or fewer than two resolvable evidence"
        " references on a supported hypothesis; not applied to the answer that nothing is wrong"
        " | Accepted; recorded as `ROUTE_TO_PERSON`, which sends nothing to a person (only the"
        " rules' plan does, section 5.2) |",
    ),
    (
        "D32",
        ARCHITECTURE,
        (
            "| C11 Wording lint | On in-window cases, words for loss; on no-contact cases, words"
            " for collecting from the customer (a short list per language) | The agent's text is"
            " replaced by the deterministic draft, warning recorded |",
        ),
        "| C11 Wording lint | On in-window cases, words for loss; on no-contact cases, words for"
        " collecting from the customer; on every case, words that propose a provision (a short"
        " list per language) | The agent's text is replaced by the deterministic draft, warning"
        " recorded |",
    ),
    (
        "D33",
        CONTRACTS,
        (
            "When two identifiers disagree about which order was paid, nothing is sent to either"
            " customer |",
        ),
        "When two identifiers disagree about which order was paid, nothing is sent to either"
        " customer. The recipient named is the first component's |",
    ),
    (
        "D34",
        ARCHITECTURE,
        (
            "| Truncated | `stop_reason` is `max_tokens` | One retry with a doubled limit, then"
            " failed |",
        ),
        "| Truncated | `stop_reason` is `max_tokens` | One retry with a doubled limit, cut to what"
        " the investigation's output ceiling leaves (no retry if that is less than the first"
        " limit), then failed |",
    ),
    (
        "D35",
        CONTRACTS,
        (
            "| Retry on `max_tokens` | Once, with `max_tokens` doubled | Then `FAILED`, class"
            " `TRUNCATED` |",
        ),
        "| Retry on `max_tokens` | Once, with `max_tokens` doubled, cut to what the output ceiling"
        " of the investigation leaves; no retry if that is less than the first limit | Then"
        " `FAILED`, class `TRUNCATED`, or `BUDGET` when no retry fits |",
    ),
]


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def normal(text: str) -> str:
    return " ".join(text.split())


# --- AC-88: the documents say what the code does -----------------------------------------------


@pytest.mark.parametrize(
    ("document", "gone", "there"),
    [pytest.param(d, g, t, id=row) for row, d, g, t in CHANGES],
)
def test_ac88_each_changed_sentence_reads_as_its_after_text(
    document: Path, gone: tuple[str, ...], there: str
) -> None:
    text = normal(read(document))
    assert normal(there) in text, f"missing in {document.name}: {there[:90]}"
    for old in gone:
        assert normal(old) not in text, f"still in {document.name}: {old[:90]}"


def test_ac88_the_guard_depends_on_the_agent_in_the_module_diagram() -> None:
    text = read(ARCHITECTURE)
    assert re.search(r"^[ \t]*guard --> core\n[ \t]*guard --> agent$", text, re.MULTILINE)


def test_ac88_the_row_of_the_payer_evidence_is_gone() -> None:
    lines = read(CONTRACTS).splitlines()
    assert not [line for line in lines if line.startswith("| `payer_evidence`")]


def test_ac88_no_payer_or_buyer_reference_is_left_in_the_dossier_rows() -> None:
    text = read(CONTRACTS)
    assert "`payer_ref`" not in text
    assert "`buyer_ref`" not in text


# --- AC-33: no ticket-style identifier ---------------------------------------------------------


def test_ac33_no_ticket_style_identifier_in_a_comment_string_or_name_of_the_product_files() -> None:
    assert lines_matching(product_texts(), TICKET_ID) == []


def test_ac33_no_ticket_style_identifier_in_the_test_folders() -> None:
    assert lines_matching(texts_of_the_tests(), TICKET_ID) == []


def test_ac33_no_ticket_style_identifier_in_the_sentences_changed_in_the_documents() -> None:
    sentences = {row: there for row, _, _, there in CHANGES}
    assert lines_matching(sentences, TICKET_ID) == []


def arrangement_files() -> dict[str, str]:
    """This module and the acceptance documents of the three test folders and of the agent's
    parameters (the other documents of the core use the word for a routing outcome)."""
    paths = [Path(__file__).resolve()]
    paths += [folder / "ACCEPTANCE.md" for folder in TEST_DIRS]
    paths.append(TESTS / "core" / "ACCEPTANCE_AGENT.md")
    return {str(p.relative_to(TESTS)): read(p) for p in paths}


def test_ac33_the_repository_checks_and_their_documents_use_repository_terms_only() -> None:
    files = arrangement_files()
    assert {"agent/test_repo_rules.py", "agent/ACCEPTANCE.md", "guard/ACCEPTANCE.md"} <= set(files)
    assert lines_matching(files, ARRANGEMENT_WORDS) == []


def test_ac33_the_pattern_of_the_check_above_does_catch_the_words_it_is_for() -> None:
    caught = ["a" + " rev" + "iew", "Rev" + "iew", "working " + "note", "working-" + "documents"]
    for text in caught:
        assert ARRANGEMENT_WORDS.search(text), text
    for text in (
        "INTERNAL_" + "REV" + "IEW",
        "an internal " + "rev" + "iew",
        "previewed",
        "a network",
    ):
        assert ARRANGEMENT_WORDS.search(text) is None, text


def test_ac33_no_test_name_carries_a_ticket_style_identifier_or_decision_and_a_number() -> None:
    offenders = []
    for path in python_files(TEST_DIRS) + CORE_TESTS:
        for node in ast.walk(ast.parse(read(path))):
            if not isinstance(node, ast.FunctionDef | ast.ClassDef):
                continue
            words = node.name.lower().split("_")
            for i, word in enumerate(words):
                if re.fullmatch(r"[wxtuvgn]\d+", word):
                    offenders.append(f"{path.name}: {node.name}")
                if word == "decision" and i + 1 < len(words) and words[i + 1][:1].isdigit():
                    offenders.append(f"{path.name}: {node.name}")
    assert offenders == []


# --- AC-89: no Any, no environment read ---------------------------------------------------------


def violations_of_the_typing_and_environment_rules(path: Path) -> Iterator[str]:
    for node in ast.walk(ast.parse(read(path))):
        where = f"{path.relative_to(SOURCE)}:{getattr(node, 'lineno', 0)}"
        if isinstance(node, ast.Name) and node.id in ("Any", "getenv", "environ"):
            yield f"{where}: {node.id}"
        if isinstance(node, ast.Attribute) and node.attr in ("Any", "getenv", "environ"):
            yield f"{where}: {node.attr}"
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name in ("Any", "getenv", "environ"):
                    yield f"{where}: import {alias.name}"
        if isinstance(node, ast.Constant) and node.value == "Any":
            yield f"{where}: the string Any"


def test_ac89_no_any_and_no_environment_read_in_the_agent_guard_and_batch_packages() -> None:
    found = [
        v
        for p in python_files(PRODUCT_DIRS)
        for v in violations_of_the_typing_and_environment_rules(p)
    ]
    assert found == []


# --- AC-97: citations -----------------------------------------------------------------------


def headings(document: Path) -> set[str]:
    return set(NUMBERED_HEADING.findall(read(document)))


def citations_without_a_heading(texts: dict[str, str]) -> list[str]:
    known = {"design": headings(ARCHITECTURE), "agent-contracts": headings(CONTRACTS)}
    patterns = (("design", DESIGN_CITATION), ("agent-contracts", CONTRACTS_CITATION))
    bad = []
    for label, text in texts.items():
        for number, line in enumerate(text.splitlines(), start=1):
            for kind, pattern in patterns:
                for match in pattern.finditer(line):
                    for section in match.group(1).split(", "):
                        if section not in known[kind]:
                            bad.append(f"{label}:{number}: {kind} {section}")
    return bad


def test_ac97_the_document_headings_are_read() -> None:
    assert {"2.1", "2.2", "4.7", "9"} <= headings(ARCHITECTURE)
    assert {"3.1", "4", "5", "7"} <= headings(CONTRACTS)


def test_ac97_every_section_cited_in_the_product_files_is_a_heading_of_its_document() -> None:
    assert citations_without_a_heading(product_texts()) == []


def test_ac97_every_section_cited_in_the_tests_is_a_heading_of_its_document() -> None:
    assert citations_without_a_heading(texts_of_the_tests()) == []


def test_ac97_the_product_files_use_no_citation_form_the_repository_documents_do_not_use() -> None:
    assert lines_matching(product_texts(), UNUSED_CITATION) == []


def test_ac97_the_tests_use_no_citation_form_the_repository_documents_do_not_use() -> None:
    assert lines_matching(texts_of_the_tests(), UNUSED_CITATION) == []


def bare_sections_without_a_heading(texts: dict[str, str]) -> list[str]:
    """A section number alone in parentheses must be a heading of the architecture document."""
    known = headings(ARCHITECTURE)
    return [
        f"{label}:{number}: ({match.group(1)})"
        for label, text in texts.items()
        for number, line in enumerate(text.splitlines(), start=1)
        for match in BARE_SECTION.finditer(line)
        if match.group(1) not in known
    ]


def test_ac97_every_bare_section_number_in_parentheses_in_a_product_file_is_a_heading() -> None:
    assert bare_sections_without_a_heading(product_texts()) == []


def test_ac97_the_bare_number_check_does_find_a_number_that_is_not_a_heading() -> None:
    found = bare_sections_without_a_heading(
        {"one": "the owner of the wait row (1.4).", "two": "see (4.7) and (1.1) and (0.5)"}
    )
    assert found == ["one:1: (1.4)", "two:1: (0.5)"]


def test_ac97_no_product_file_cites_an_acceptance_number() -> None:
    assert lines_matching(product_texts(), re.compile(r"\bAC-\d")) == []


def defined_criteria(document: Path) -> set[int]:
    """The numbers of the criteria a document lists, as list items or as table rows."""
    pattern = re.compile(r"^\s*(?:[-*]|\|)\s*\*{0,2}AC-(\d+)\b", re.MULTILINE)
    return {int(n) for n in pattern.findall(read(document))}


def used_criteria(path: Path) -> set[int]:
    text = read(path)
    return {int(n) for n in CRITERION_IN_TEXT.findall(text) + CRITERION_IN_NAME.findall(text)}


def document_named_by(path: Path) -> Path | None:
    docstring = ast.get_docstring(ast.parse(read(path))) or ""
    named = ACCEPTANCE_NAME.search(docstring)
    if named:
        return path.parent / named.group(0)
    if path.parent in TEST_DIRS:
        return path.parent / "ACCEPTANCE.md"
    return None


def test_ac97_each_core_test_module_names_its_acceptance_document() -> None:
    for path in CORE_TESTS:
        document = document_named_by(path)
        assert document is not None and document.is_file(), path.name


def test_ac97_every_acceptance_number_a_test_file_uses_is_defined_in_its_document() -> None:
    problems = []
    for path in python_files(TEST_DIRS) + CORE_TESTS:
        used = used_criteria(path)
        if not used:
            continue
        document = document_named_by(path)
        if document is None or not document.is_file():
            problems.append(f"{path.name}: no acceptance document")
            continue
        missing = sorted(used - defined_criteria(document))
        if missing:
            problems.append(f"{path.name}: {missing} not in {document.name}")
    assert problems == []
