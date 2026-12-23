# Submission package

The documents handed in to the organisers, in one zip named by their rule, `5 braincells_Round 2_Deliverables.zip`. The zip also holds the two business flow diagrams as PNG, the use cases as Word, and `5 braincells_Links.docx` with the links of the submission.

| No. | File in the zip | Built from |
|---|---|---|
| 1 | `5 braincells_Project Overview.pptx`, in PDF here: [`5 braincells_Project Overview.pdf`](5%20braincells_Project%20Overview.pdf) | The team's final slides, made in Canva from the content of [`docs/business/slides/`](../business/slides/README.md); `build.py` still packs the earlier design |
| 2 | `5 braincells_BRD.docx` | [`REVIA-BRD-v1.15.docx`](../brd/REVIA-BRD-v1.15.docx), see [`docs/brd/`](../brd/README.md) |
| 3 | `5 braincells_Business Flow.pdf`, `5 braincells_Business Flow_As-Is.png` and `5 braincells_Business Flow_To-Be.png`; the version with enlarged parts is here: [`5 braincells_Business Flow Diagram.pdf`](5%20braincells_Business%20Flow%20Diagram.pdf) | [`src/business-flow.md`](src/business-flow.md) and the BPMN diagrams of [`docs/diagrams/`](../diagrams/README.md) |
| 4 | `5 braincells_Use Cases & User Stories.docx` and [`.pdf`](5%20braincells_Use%20Cases%20%26%20User%20Stories.pdf) | [`REVIA-use-cases-v1.5.docx`](../requirements/REVIA-use-cases-v1.5.docx), printed by Word; see [`docs/requirements/`](../requirements/README.md#after-an-edit-of-the-use-cases) |
| 5 | [`5 braincells_Wireframe_UI_Mockup.pdf`](5%20braincells_Wireframe%20UI%20Mockup.pdf) | The team's final PDF, which has more wireframes than its source [`ui-mockup.md`](../design/ui-mockup.md); a rebuild would replace it |
| 6 | [`5 braincells_Sequence Diagram.pdf`](5%20braincells_Sequence%20Diagram.pdf) | [`src/sequence-diagram.md`](src/sequence-diagram.md) and the panels of [`docs/diagrams/`](../diagrams/README.md) |
| 7 | [`5 braincells_API Specification.pdf`](5%20braincells_API%20Specification.pdf) | [`docs/api/README.md`](../api/README.md) and, for the appendix of fields, [`openapi.json`](../api/openapi.json) |
| 8 | [`5 braincells_Prompt Engineering Documents.pdf`](5%20braincells_Prompt%20Engineering%20Documents.pdf) | [`src/prompt-engineering.md`](src/prompt-engineering.md), the [prompt document written from the code](../generated/prompt-engineering.generated.md) and the [seven cases](../generated/agent-cases.md) |

The source code, the README and the demo video (deliverables 9 to 11) are linked from the [README](../../README.md#deliverables). Links inside the PDFs open the repository at the tag `r2-submission`.

## Rebuild

From the repository root, with the front end's packages (`npm run setup`) and Playwright's Chromium (`npx playwright install chromium` in `frontend/`):

```
uv run --no-project --with pypandoc-binary --with pypdf python docs/submission/build.py
```

It writes the PDFs of rows 3 and 5 to 8 here and a zip to `out/submission/`, which git ignores. The zip handed in was put together from the team's final files, so it differs from that one. Name one document to build only that: `flow`, `mockup`, `sequence`, `api`, `prompt` or `zip`.

[`build.py`](build.py) turns the Markdown into pages, [`style.css`](style.css) sets their look, and [`print.mjs`](print.mjs) prints them with Chromium. A document is changed in its source, never in the PDF.
