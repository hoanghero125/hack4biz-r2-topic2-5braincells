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

Slides 3, 5 and 6 show the small invented data set in `backend/tests/fixtures/mini`. Slides 7, 8 and 9 show the case's own orders and merchants, because the judges look for exactly those: ORD-00047, ORD-00373, ORD-02186 and ORD-02095, and the channel advice for MCH-018. No buyer data can appear on them, because the loader does not read it. On the screens money is written the Vietnamese way, so 383.000 ₫ is VND 383,000.

`images/manifest.json` names the data set, demo user, page and clip of each screen. To retake them, from the repository root:

1. **Invented data.** Make a new store: `uv run --project backend mra proposals create --data backend/tests/fixtures/mini --db <store>`, then store the rules-only investigations with the `STAND_IN` script of `frontend/e2e-docs/screens.spec.ts` (`uv run --project backend python -c "<STAND_IN>" backend/tests/fixtures/mini <store>`). Start the API on it (`MRA_DATA_DIR=backend/tests/fixtures/mini MRA_DB_PATH=<store> uv run --project backend mra serve --port 8000`) and a web app that calls it (see [`docs/running.md`](../../running.md#front-end)).
2. **The case's data.** Start a second API on a copy of the store that holds the AI answers, with `MRA_DATA_DIR` set to the organisers' data package, and a second web app that calls it.
3. Run `node docs/business/slides/capture.mjs --mini <web app URL> --case <web app URL>`. With one address only, the screens of the other data set stay as they are.

The script checks which data each address serves and stops if it is not the one named. It signs in as the demo user of each entry, opens the page and the tab, and saves the clip at twice the pixel density over the files in `images/`. It only reads: it approves, returns or changes nothing. Then rebuild the deck; the build stops if a screen is shown smaller than its own size, so its text stays readable.

## What the slides show

- Source ids in square brackets, such as [N03] or [S26], are those of Appendix H of the BRD (version 1.9); N06, N08 and N31 are in `docs/research/11-market-sme-multichannel-sources.csv`.
- The diagrams of `docs/diagrams/` are redrawn in the deck's style on slides 3, 5 and 8, each with a pointer to its source, so that their text stays at 20 px or more.
- The figures are those frozen on 18 December 2026; the model figures on slides 10, 11 and 12 come from `docs/business/financial-model.xlsx` as recalculated on 17 December 2026.
- On the slides, "BRD" is `docs/brd/brd.md`, the one BRD.
