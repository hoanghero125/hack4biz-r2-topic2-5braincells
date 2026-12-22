# Design: wireframes and UI mockup

Deliverable 5 of the case. The document is [`ui-mockup.md`](ui-mockup.md). This folder holds what it shows.

| What | Where |
|---|---|
| The document: design direction, a wireframe and a screenshot per screen, the four situations and the edge case step by step | [`ui-mockup.md`](ui-mockup.md) |
| The product designer's mockup of the Overview, reduced in resolution | [`images/mockup-overview.png`](images/mockup-overview.png) |
| The wireframes, one SVG per screen, drawn by hand in grey boxes and labels, with no real figure | Files starting with `wf-`, for example [`images/wf-overview.svg`](images/wf-overview.svg) |
| The screenshots of the running product, English (and Vietnamese for the Overview and the Case summary) | Files starting with `shot-`, for example [`images/shot-overview-en.png`](images/shot-overview-en.png) and [`images/shot-overview-vi.png`](images/shot-overview-vi.png) |
| The journey steps of the four situations and the edge case | Files starting with `journey-`, for example [`images/journey-1-overview.png`](images/journey-1-overview.png) |

The screenshots in this folder come from the small invented data set in `backend/tests/fixtures/mini`. The README, two pictures of `ui-mockup.md` (the AI at work on ORD-02095 and ORD-00047, kept in `docs/images/`) and the slides of the deck show the organisers' data instead, without buyer data ([`docs/business/slides/README.md`](../business/slides/README.md#retake-the-screens)). Each screenshot in this folder is 1440 × 900 at scale 1 and under 400 KB.

## Retaking the screenshots

From the repository root:

```
npm --prefix frontend run shots:docs
```

This runs `frontend/e2e-docs/screens.spec.ts` with `frontend/playwright.docs.config.ts`. It starts the API on port 8000 in engine mode over the invented data set, with a new store in a private temporary folder that is removed at the end, creates the proposals on it, stores the rules-only stand-in investigation of every exception order (written by the backend's case runner with no model client, so no model is asked), starts the web app on port 5173 and takes every picture, signing in only as the invented users of MCH-A, MCH-B and MCH-C. The journeys approve and export on that new store, so every retake gives the same pictures.

Needs: `uv sync` in `backend/`, `npm install` in `frontend/`, Chromium for Playwright (`npx playwright install chromium` in `frontend/`), and ports 8000 and 5173 free. No data package and no model key are needed. The wireframes are not made by the command: edit the SVG files.
