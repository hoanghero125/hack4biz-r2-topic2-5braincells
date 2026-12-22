# REVIA overview deck

The Project Overview of the submission (deliverable 1): twelve slides, the cover and the closing slide included (the organisers allow at most twelve, counting both), whose claims, figures and visuals follow [`docs/business/slide-storyline.md`](../slide-storyline.md). Each slide cites its sources in small italics.

## The files

| File | What it is |
|---|---|
| `src/slide-01.html` to `src/slide-12.html`, `src/deck.css`, `src/charts.js` | The source: one HTML file per slide, the shared styles, and the charts drawn as SVG from the figures written in each slide |
| `REVIA-deck.pdf` | The deck as a vector PDF, fonts embedded, one page per slide |
| `REVIA-deck.pptx` | The deck for PowerPoint, the file handed in. Every text, shape, table and chart can be edited; only the product screens and the logos are pictures. The only font is Lexend, whose Regular and Bold are embedded whole: the deck opens the same, and can be edited, where Lexend is not installed. The slide's words are in its speaker notes |
| `images/` | Screens of the product used on slides 3, 5, 6, 7, 8 and 9, and `manifest.json`, which records for each one the page, the account and the area taken |
| `src/fonts/` | Lexend, the typeface, under the SIL Open Font License (`OFL-Lexend.txt`) |

## Rebuild

From the repository root, with the front end's packages installed (`npm run setup`):

```
uv run --no-project --with pypdf python docs/business/slides/build_deck.py                         # the PDF
uv run --no-project --with python-pptx --with pillow --with fonttools python docs/business/slides/build_pptx.py   # the PowerPoint file
```

`build_deck.py` renders each slide with headless Chromium (`render.mjs`, through the front end's Playwright) and joins the pages into `REVIA-deck.pdf`; a PNG per slide goes to `out/slides/`, which git ignores. It stops if a check fails: text under 20 px, text running over its box or out of its panel, a panel over 120 words, panels that overlap, or a screen shown smaller than its own size. `build_pptx.py` reads the position of everything on the same slides (`layout.mjs`) and rebuilds it as PowerPoint objects.

## Retake the screens

The screens show the organisers' data, mainly the orders and the merchants the case names (ORD-00047, ORD-00373, ORD-02186, and MCH-018) and the team's fourth order, ORD-02095; the overview also lists ORD-02286 and ORD-02323 of MCH-018. No buyer data can appear on them, because the loader keeps none of it. On the screens money is written the Vietnamese way, so 418.460 ₫ is VND 418,460.

`images/manifest.json` names the demo user, page and clip of each screen. To retake them, from the repository root:

1. Start the API on a copy of the store that holds the AI answers, with `MRA_DATA_DIR` set to the organisers' data package, and the web app that calls it (see [`docs/running.md`](../../running.md#front-end)).
2. Run `node docs/business/slides/capture.mjs <web app URL>`.

The script checks which data the address serves and stops if it is not the organisers'. It signs in as the demo user of each entry, opens the page and the tab, and saves the clip at twice the pixel density over the files in `images/`. It only reads: it approves, returns or changes nothing. Then rebuild the deck; the build stops if a screen is shown smaller than its own size, so its text stays readable.

## What the slides show

- Source ids in square brackets, such as [N03] or [S26], are those of Appendix H of the BRD (version 1.11); N06 and N08 are in `docs/research/11-market-sme-multichannel-sources.csv`.
- The diagrams of `docs/diagrams/` are redrawn in the deck's style on slides 3, 5 and 8, each with a pointer to its source, so that their text stays at 20 px or more.
- The figures are those frozen on 18 December 2026; the model figures on slides 10, 11 and 12 come from `docs/business/financial-model.xlsx` as recalculated on 22 December 2026, as do the cost figures on slide 8.
- On the slides, "BRD" is `docs/brd/brd.md`, the one BRD.
