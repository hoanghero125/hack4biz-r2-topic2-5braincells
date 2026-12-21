# REVIA overview deck

The Project Overview of the submission (deliverable 1): twelve slides, the cover and the closing slide included (the organisers allow at most twelve, counting both), whose claims, figures and visuals follow [`docs/business/slide-storyline.md`](../slide-storyline.md). Each slide cites its sources in small italics.

## The files

| File | What it is |
|---|---|
| `src/slide-01.html` to `src/slide-12.html`, `src/deck.css`, `src/charts.js` | The source: one HTML file per slide, the shared styles, and the charts drawn as SVG from the figures written in each slide |
| `REVIA-deck.pdf` | The deck as a vector PDF, fonts embedded, one page per slide |
| `REVIA-deck.pptx` | The same deck for PowerPoint. **It is not editable text:** every slide is one full-size picture, rendered at twice the slide size (3840 × 2160) so that it stays sharp when zoomed or projected, and the slide's text is in its speaker notes. To change a slide, edit its HTML and rebuild |
| `REVIA-deck-editable.pptx` | The deck rebuilt from native PowerPoint text boxes, shapes, tables and bar marks, grouped by panel, with the speaker notes; only the product screens and the logo are pictures. Rebuild it with `build_editable.py` (same command as below), which reads the laid-out slides through `layout.mjs` |
| `images/` | Screens of the product used on slides 3, 5, 6, 7, 8 and 9, and `manifest.json`, which records for each one the page, the account and the area taken |
| `src/fonts/` | Lexend, the typeface, under the SIL Open Font License (`OFL-Lexend.txt`) |

## Rebuild

From the repository root, with the front end's packages installed (`npm run setup`):

```
uv run --no-project --with python-pptx --with pypdf python docs/business/slides/build_deck.py
```

The script renders each slide with headless Chromium (`render.mjs`, through the front end's Playwright), writes `REVIA-deck.pdf` and `REVIA-deck.pptx` here and a PNG per slide to `out/slides/`, which git ignores. It stops without building if a check fails: text under 20 px, text running over its box or out of its panel, a panel over 120 words, panels that overlap, or a screen shown smaller than its own size. Pass another folder as the first argument to put the PNGs there.

## Retake the screens

The screens show the product as it stood on 22 December 2026, on the small invented data set in `backend/tests/fixtures/mini`, never on the organisers' data (the rule of [`docs/design/README.md`](../../design/README.md)). They show what the product looks like; the case's own figures are written on the slides as text, with their sources. On the screens money is written the Vietnamese way, so 383.000 ₫ is VND 383,000.

To retake them, from the repository root:

1. Make a new store for the invented data set: `uv run --project backend mra proposals create --data backend/tests/fixtures/mini --db <store>`, then store the rules-only stand-in investigations with the `STAND_IN` script of `frontend/e2e-docs/screens.spec.ts` (`uv run --project backend python -c "<STAND_IN>" backend/tests/fixtures/mini <store>`).
2. Start the API on that store with no model key, so the product runs in its labelled rules-only mode: `MRA_DATA_DIR=backend/tests/fixtures/mini MRA_DB_PATH=<store> uv run --project backend mra serve --port 8000`, and the web app (see [`docs/running.md`](../../running.md#front-end)).
3. Run `node docs/business/slides/capture.mjs http://localhost:5173`.

The script refuses an API that does not serve the invented businesses MCH-A, MCH-B and MCH-C. It signs in as the demo user each entry of `images/manifest.json` names, opens the page and the tab, and saves the clip at twice the pixel density over the files in `images/`. It only reads: it approves, rejects or changes nothing. Then rebuild the deck; the build stops if a screen is shown smaller than its own size, so its text stays readable.

## What the slides show

- Source ids in square brackets, such as [N03] or [S26], are those of Appendix H of the BRD (version 1.8); N06, N08 and N31 are in `docs/research/11-market-sme-multichannel-sources.csv`.
- The diagrams of `docs/diagrams/` are redrawn in the deck's style on slides 3, 5 and 8, each with a pointer to its source, so that their text stays at 20 px or more.
- The figures are those frozen on 18 December 2026; the model figures on slides 10, 11 and 12 come from `docs/business/financial-model.xlsx` as recalculated on 17 December 2026.
- On the slides, "BRD" is `docs/brd/brd.md`, the one BRD.
