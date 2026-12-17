# REVIA overview deck

`REVIA-overview.pptx` is the Project Overview of the submission (deliverable 1): ten slides whose titles, figures and visuals follow [`docs/business/slide-storyline.md`](../slide-storyline.md). The speaker notes of each slide hold its supporting points and their sources. A script builds the deck, so that its figures stay in step with the business case.

## Rebuild

```
uv run --with python-pptx python docs/business/slides/build_deck.py
```

The script writes `docs/business/slides/REVIA-overview.pptx`. It also prints a text-fit check for every text box and flags any that overflow; it needs Liberation Sans or Arial installed for that check.

## What the slides show

- The diagrams come from `docs/diagrams/`. Slides 3, 5 and 8 show screens of the product from `docs/design/images/`: `shot-overview-en.png`, `shot-case-investigation-en.png` and `shot-channels-advice-en.png`, taken on the small invented data set.
- The figures are those frozen on 18 December 2026 (`docs/business/slide-storyline.md`); the model figures on slides 9 and 10 come from `docs/business/financial-model.xlsx` as recalculated on 17 December 2026. The deck carries no freeze marks.
