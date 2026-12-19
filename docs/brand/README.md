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

| Name | Hex | Use |
|---|---|---|
| REVIA green | `#024A3F` | Logo, primary button, selected item, dark backgrounds |
| Secondary green | `#23784B` | Links; matched, received, approved |
| Amber | `#F0A12E` | The dot in the logo; the mark for "needs action". Never as text on white. |
| Amber text | `#82480E` | Text on the light amber background `#FBF0DE` |
| Light | `#F3F7EC` | Page background; ring and text on green |
| Text | `#14201A` | Body text |
| Muted text | `#5B6B61` | Labels and notes |
| Red | `#B42318` | Errors and overdue only |

One accent colour per screen. Green is not used for a problem.

## Type

| Role | Font |
|---|---|
| Logo | Lexend SemiBold, lowercase, outlined (use the files above) |
| Page, section and card titles, large figures | Lexend SemiBold |
| Body text, tables, labels | Inter, with tabular figures for numbers |

Lexend is licensed under the SIL Open Font License 1.1 (copyright The Lexend Project Authors). It may be used, embedded and redistributed, including in documents and the web app, as long as the licence text travels with the font file. The web app keeps it in `frontend/src/assets/fonts/OFL-Lexend.txt`.

## Rules

- Clear space: at least the diameter of the amber dot on every side.
- Minimum size: 20 px high for the horizontal lockup, 16 px for the symbol. At 32 px and below use `revia-symbol-small.svg`.
- Backgrounds: white, light `#F3F7EC`, or REVIA green (use the `on-dark` files). On photos or other colours use the one-colour file.
- Do not change the dot colour, rotate or flip the ring, stretch the logo, add a shadow or outline, or set "revia" in another font beside the symbol.
- In running text and page titles the name is written in capitals: REVIA. Only the logo uses lowercase.

## Open

- No trademark search has been done. It is needed before commercial use.
- At 16 px the amber dot is about 3 px across.
