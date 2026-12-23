# Requirements

What people do with REVIA, how each story is accepted, and the proof that every requirement of the case is met or named as open.

| File | What it answers |
|---|---|
| [REVIA-use-cases-v1.5.docx](REVIA-use-cases-v1.5.docx) | Deliverable 4 as edited in Word, the master. Its PDF is in [`docs/submission/`](../submission/README.md) |
| [use-cases.md](use-cases.md) | The same text for reading here: 13 use cases and 54 user stories with acceptance criteria. The "no action, wait" case the organisers ask for is [UC-07](use-cases.md#uc-07-no-action-wait). The last table gives the state and the tests of each story |
| [rtm.md](rtm.md) | The requirements traceability matrix: one row for each requirement of the case, with the BRD requirement, the screen or API route, the test or document that proves it, and its state |

## Follow one requirement

An id leads from the pain to the test: pain (`PP`) → business requirement (`BR`) → user story (`US`) → matrix row (`RTM`) → test.

| Step | Example |
|---|---|
| Pain, [BRD section 1.3](../brd/brd.md#13-key-pain-points-and-supporting-evidence) | PP02: no single view shows which money is overdue |
| Requirement, [BRD section 4.2](../brd/brd.md#42-functional-business-requirements) | BR-33: at least one "no action, wait" case, with the date to check again |
| Story, [use-cases.md](use-cases.md) | US-31 in UC-07, on order ORD-02186 |
| Matrix row, [rtm.md](rtm.md) | RTM-35 |
| Test | `test_ac10_situation_3_no_action_wait_and_look_again_on_4_december` in [`test_ac_policy_data.py`](../../backend/tests/core/test_ac_policy_data.py) |

The links from each pain to its requirements and rows are in [section 4 of the matrix](rtm.md#4-from-problems-to-rows).

## After an edit of the use cases

Edit [REVIA-use-cases-v1.5.docx](REVIA-use-cases-v1.5.docx) in Word, then run from the repository root, in WSL with Word on Windows:

```bash
docs/brd/export/update_contents.sh docs/requirements/REVIA-use-cases-v1.5.docx
mv docs/requirements/REVIA-use-cases-v1.5.pdf "docs/submission/5 braincells_Use Cases & User Stories.pdf"
uv run --no-project --with pypandoc-binary python docs/requirements/to_markdown.py docs/requirements/REVIA-use-cases-v1.5.docx
```

The first line updates the page numbers and saves the PDF. The last, [`to_markdown.py`](to_markdown.py), rewrites `use-cases.md` and keeps its table of tests.
