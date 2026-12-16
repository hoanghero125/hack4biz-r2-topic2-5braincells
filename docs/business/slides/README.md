# REVIA overview deck (draft)

`REVIA-overview-draft.pptx` is the draft of the Project Overview slides, built by a script so that its figures stay in step with the business case.

## Rebuild

```
uv run --with python-pptx python docs/business/slides/build_deck.py
```

The script reads the diagrams from `docs/diagrams/` and writes `docs/business/slides/REVIA-overview-draft.pptx`. It also prints a text-fit check for every text box and flags any that overflow; it needs Liberation Sans or Arial installed for that check.

## What is still placeholder

- Slides 3, 5 and 8 carry placeholders where a screen of the product will go: no capture exists yet.
- Every model figure on slides 9 and 10 is marked with a dagger and "to be frozen 20 Dec"; the figures come from `docs/business/financial-model.xlsx` and must be re-read from its Summary sheet before the freeze.
- Colours, fonts and layout are a plain working style, not the final design.

## Who finishes it

The deck is a draft for the product role to restyle and complete. The words and figures follow `docs/business/slide-storyline.md`; the speaker notes of each slide hold the supporting points and their sources.
