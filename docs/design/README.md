# Design: wireframes and UI mockup

Deliverable 5 of the case: what each screen of REVIA looks like and how a person moves through it. Open [`ui-mockup.md`](ui-mockup.md); this folder holds the pictures it shows.

| What | Where |
|---|---|
| The document: design direction, the screens with their wireframes and screenshots, the four situations and the edge case step by step | [`ui-mockup.md`](ui-mockup.md) |
| The product designer's mockup of the Overview, reduced in resolution | [`images/mockup-overview.png`](images/mockup-overview.png) |
| The 14 wireframes, in grey boxes and labels, with no real figure | Files starting with `wf-`, for example [`images/wf-overview.svg`](images/wf-overview.svg) |
| The screenshots of the running product, English (and Vietnamese for the Overview and the Case summary) | Files starting with `shot-`, for example [`images/shot-overview-en.png`](images/shot-overview-en.png) and [`images/shot-overview-vi.png`](images/shot-overview-vi.png) |
| The journey steps of the four situations and the edge case | Files starting with `journey-`, for example [`images/journey-1-overview.png`](images/journey-1-overview.png) |

The screenshots in this folder show a small invented data set, `backend/tests/fixtures/mini`. Each is 1440 pixels wide, 900 to 1350 high and under 400 KB; the letter of Journey 1 is cut out on its own. For the product on the organisers' data, see the two pictures in [`docs/images/`](../images/README.md) and the [slides](../business/slides/README.md).

## Retaking the screenshots

From the repository root:

```bash
npm --prefix frontend run shots:docs
```

The command starts the API and the web app on the invented data, signs in as its invented users and takes every screenshot and journey step. It works on a new temporary store that is removed at the end, so every retake gives the same pictures. The AI analysis in these pictures is the rules-only text, because no model is asked. The steps are in [`screens.spec.ts`](../../frontend/e2e-docs/screens.spec.ts).

It needs:

- `npm run setup`, and Chromium for Playwright (`npx playwright install chromium` in `frontend/`)
- ports 8000 and 5173 free

It needs no data package and no model key. The wireframes are not made by the command: edit the SVG files.
