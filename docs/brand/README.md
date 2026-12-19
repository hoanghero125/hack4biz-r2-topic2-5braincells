# REVIA brand files

Masters of the REVIA logo, for documents, slides and the interface.

## Files

| File | What it is |
|---|---|
| `revia-symbol.svg` | The symbol alone: a ring open at one point, with an amber dot. |
| `revia-symbol-small.svg` | The symbol redrawn for 32 px and below. |
| `revia-symbol-on-dark.svg` | The symbol for a dark green background. |
| `revia-horizontal.svg` | Symbol and the lowercase wordmark "revia" side by side. The default lockup. |
| `revia-horizontal-on-dark.svg` | The horizontal lockup for a dark green background. |
| `revia-horizontal-one-colour.svg` | The horizontal lockup in one colour, for photos and coloured backgrounds. |
| `revia-stacked.svg` | Symbol above the wordmark. |
| `revia-wordmark.svg` | The wordmark alone. |
| `revia-app-icon.svg` | The symbol on a green square, for app icons. |
| `revia-horizontal.png` | The horizontal lockup as a 1400 px PNG (square canvas). |

The wordmark in every file is drawn as paths. Do not retype it in a font.

## Colours

The brand colours, and where the web app uses each one (tokens are in `frontend/src/index.css`).

| Name | Hex | Token | Use in the web app |
|---|---|---|---|
| REVIA green | `#024A3F` | `--color-brand` | The logo; order links; text of the selected side bar item; the selected segment of the language switch; hover of the primary button |
| Secondary green | `#23784B` | `--color-accent` | Primary and outline buttons, "See all" links, the focus ring, the bar before a page section title |
| Amber | `#F0A12E` | `--color-amber` | The dot in the logo; the dot before the counts in the side bar; the "needs action" segment of the orders ring. Never text, never a background |
| Amber text | `#82480E` | `--color-owed-text` | Text on the light amber `#FBF0DE` (`--color-owed-bg`): the "Còn thiếu" chip and labels of figures that rest on an assumption |
| Page | `#EDF5E8` | `--color-page` | Page background |
| Light | `#F3F7EC` | not a token | The ring and wordmark of the on-dark logo files; no screen of the web app uses it |
| Text | `#14201A` | `--color-text` | Body text; text of the book-error chip |
| Muted text | `#5B6B61` | `--color-muted` | Labels and notes |
| Book-error chip | `#CFD8D3` | `--color-flag-bg` | Fill of the "Sổ sai" chip, with dark text (11.5:1). Not red and not green |
| Red | `#B42318` | `--color-danger` | Error messages only |

### Dark theme

The web app has a dark palette beside this one (Settings, Colour mode). The values are in `docs/design/ui-mockup.md`, "Dark theme and text size", and in `frontend/src/index.css`. The brand colours move as follows; the logo on dark is `revia-horizontal-on-dark.svg`.

| Name | Light theme | Dark theme |
|---|---|---|
| REVIA green (`--color-brand`) | `#024A3F` | `#7FD4AD` (lifted to read on dark) |
| Secondary green (`--color-accent`) | `#23784B` | `#4FB585` |
| Amber | `#F0A12E` | `#F0A12E` (unchanged) |
| Amber text | `#82480E` on `#FBF0DE` | `#F4C47C` on `#3B2A11` |
| Page | `#EDF5E8` | `#0D1512` |
| Text | `#14201A` | `#E7F0EA` |
| Muted text | `#5B6B61` | `#A1B4A8` |
| Book-error chip | `#CFD8D3` with dark text | `#3D4D46` with light text |

Green is not used for a problem. A chip always carries its words.

## Type

| Role | Font |
|---|---|
| Logo | Lexend SemiBold, lowercase, outlined (use the files above) |
| Page titles, section and card titles, large figures | Lexend (the `h1` to `h3` headings and the figures marked `font-display`); the weight follows the heading, mostly semibold |
| Body text, tables, labels, the small label above a figure | Inter, with tabular figures for numbers |

Lexend is licensed under the SIL Open Font License 1.1 (copyright The Lexend Project Authors). It may be used, embedded and redistributed, including in documents and the web app, as long as the licence text travels with the font file. The web app keeps it in `frontend/src/assets/fonts/OFL-Lexend.txt`.

## Rules

- Clear space: at least the diameter of the amber dot on every side (about a sixth of the logo's height).
- Minimum size: 20 px high for the horizontal lockup, 16 px for the symbol. At 32 px and below use `revia-symbol-small.svg`.
- Backgrounds: white, light `#F3F7EC`, or REVIA green (use the `on-dark` files). On photos or other colours use the one-colour file.
- Do not change the dot colour, rotate or flip the ring, stretch the logo, add a shadow or outline, or set "revia" in another font beside the symbol.
- In running text and page titles the name is written in capitals: REVIA. Only the logo uses lowercase.

## Open

- No trademark search has been done. It is needed before commercial use.
- At 16 px the amber dot is about 3 px across.
