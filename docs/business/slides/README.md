# REVIA overview deck

The Project Overview of the submission (deliverable 1): ten slides, the cover included, whose claims, figures and visuals follow [`docs/business/slide-storyline.md`](../slide-storyline.md). Each slide cites its sources in small italics.

## The files

| File | What it is |
|---|---|
| `src/slide-01.html` to `src/slide-10.html`, `src/deck.css`, `src/charts.js` | The source: one HTML file per slide, the shared styles, and the charts drawn as SVG from the figures written in each slide |
| `REVIA-deck.pdf` | The deck as a vector PDF, fonts embedded, one page per slide |
| `REVIA-deck.pptx` | The same deck for PowerPoint. **It is not editable text:** every slide is one full-size picture, and the slide's text is in its speaker notes. To change a slide, edit its HTML and rebuild |
| `images/` | Screens of the product used on slides 3, 5, 6, 7 and 8, and `manifest.json`, which records for each one the page, the account and the area taken |
| `src/fonts/` | Lexend, the typeface, under the SIL Open Font License (`OFL-Lexend.txt`) |

## Rebuild

From the repository root, with the front end's packages installed (`npm run setup`):

```
uv run --no-project --with python-pptx --with pypdf python docs/business/slides/build_deck.py
```

The script renders each slide with headless Chromium (`render.mjs`, through the front end's Playwright), writes `REVIA-deck.pdf` and `REVIA-deck.pptx` here and a PNG per slide to `out/slides/`, which git ignores. It stops without building if a check fails: text under 20 px, text running over its box or out of its panel, a panel over 120 words, or panels that overlap. Pass another folder as the first argument to put the PNGs there.

## Retake the screens

The screens are placeholders of the product as it stood on 19 December 2026, on the organisers' data. To retake them, start the product (see [`docs/running.md`](../../running.md#front-end)) and run:

```
node docs/business/slides/capture.mjs http://localhost:5173
```

It signs in as the account each entry of `images/manifest.json` names, opens the page and saves the same area at twice the pixel density, over the files in `images/`. It only reads: it approves, rejects or changes nothing. Then rebuild the deck. A screen shows no order or merchant identifier that the committed documents do not already show.

## What the slides show

- The diagrams of `docs/diagrams/` are redrawn in the deck's style on slides 3, 5 and 7, each with a pointer to its source, so that their text stays at 20 px or more.
- The figures are those frozen on 18 December 2026; the model figures on slides 9 and 10 come from `docs/business/financial-model.xlsx` as recalculated on 17 December 2026.
- On the slides, "BRD" is the submission edition, `docs/brd/brd-submission.md`, and "detailed BRD" is `docs/brd/brd.md`.
