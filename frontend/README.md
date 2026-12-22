# REVIA web app

A business owner and an accountant use this app to follow the money of each order, decide on exceptions and approve actions. Bank staff use it to see a summary of a business that agreed to share one. It is written in TypeScript with React, Vite and Tailwind CSS, and reads its data from the [REVIA API](../docs/api/README.md). Pictures of every screen are in [ui-mockup.md](../docs/design/ui-mockup.md).

## Screens

Addresses that do not start with `/` come after `/merchants/<merchantId>/`. The routes are in [`src/App.tsx`](src/App.tsx).

| Screen | Address | What a user does there |
|---|---|---|
| [Sign in](src/screens/SignIn.tsx) | `/sign-in` | Picks a demo user; there is no password |
| [Overview](src/screens/overview/OverviewScreen.tsx) | `overview` | Sees what is due, received, short and in excess, orders by status, and expected receipts by day |
| [Orders](src/screens/Orders.tsx) | `orders` | Filters and sorts every order, and opens its details beside the list |
| [Case file](src/screens/case/CaseScreen.tsx) | `orders/<orderId>` | Reads the evidence and the AI analysis, decides, approves, prints the letter, and follows the case to its close |
| [To do](src/screens/work/WorkScreen.tsx) | `work` | Works through the exceptions that wait for a person |
| [Proposals](src/screens/proposals/ProposalsScreen.tsx) | `proposals` | Approves or returns proposed actions, and sees the cases still open |
| [Receivables](src/screens/watching/WatchingScreen.tsx) | `watching` | Sees who holds the money, what is not yet due and what is overdue |
| [Untied credits](src/screens/credits/CreditsScreen.tsx) | `credits` | Ties a customer's transfer to one of the suggested orders, or marks that none fits |
| [Period revenue](src/screens/period/PeriodRevenueScreen.tsx) | `period-revenue` | Follows the money received to the sales revenue of the period, by channel, and downloads the table for Excel |
| [Channel analysis](src/screens/channels/ChannelsScreen.tsx) | `channels` | Compares channels and reads the advice beside the closest VPBank service. The owner agrees to share with the bank here, or withdraws |
| [Businesses](src/screens/Bank.tsx) | `/bank` | Bank staff open the [summary](src/screens/bank/BankSummary.tsx) of a business that agreed to share |

## Languages and themes

The app opens in Vietnamese. Settings, in the account menu, switches it to English. Settings also offers a light theme, a dark theme or the device's own, and four text sizes. The browser remembers these choices.

## Folders of `src/`

| Folder or file | Contents |
|---|---|
| [`screens/`](src/screens/) | One folder or file per screen; [`shared/`](src/screens/shared/) holds the parts several screens use |
| [`components/`](src/components/) | Building blocks: table, tabs, dialog, button, money |
| [`layout/`](src/layout/) | The frame around a screen: side bar, page header, account menu |
| [`api/`](src/api/) | The API client, the types generated from the API description, and local sample data |
| [`i18n/`](src/i18n/) | Every text in Vietnamese and in English; a test keeps the two in step |
| [`index.css`](src/index.css), [`appearance.ts`](src/appearance.ts) | The colours of both themes, and the theme and text-size settings |
| [`acceptance/`](src/acceptance/) | Unit tests by feature. Other unit tests sit beside the code they check |

## Run it

From the repository root, after `npm run setup`:

```bash
npm run dev:api                          # terminal 1: the API on http://127.0.0.1:8000
npm run dev:web                          # terminal 2: the web app on http://localhost:5173
npm --prefix frontend run dev:fixtures   # or the web app alone, on local sample data
npm run build                            # production build in frontend/dist
npm --prefix frontend run test:smoke     # start both and click through them (free ports 8000 and 5173 first)
```

The API serves sample data until `MRA_DATA_DIR` names the organisers' data package; [running.md](../docs/running.md) gives the steps. After a change to the API, `npm run gen:api` rewrites the types in `src/api/schema.ts`.

## Tests

All but the unit tests drive a real browser. Install it once with `npx playwright install chromium` in `frontend/`.

| Suite | Command | What it checks |
|---|---|---|
| Unit | `npm --prefix frontend test` | Screens, components and texts, with no server |
| Layout | `npm --prefix frontend run test:layout` | Layout, motion and accessibility at laptop, desktop and phone sizes, on local sample data ([`e2e/`](e2e/)) |
| Smoke | `npm --prefix frontend run test:smoke` | The web app on the real API. With `MRA_DATA_DIR` and `MRA_DB_PATH` set to the mini data set and a new file, it also walks orders that mirror the demonstration situations ([`e2e-smoke/`](e2e-smoke/)) |
| Walk | `npm --prefix frontend run test:walk` | The four demonstration situations, the edge case and the two merchant views on the organisers' data. It needs the package and a store made on it, and is skipped without them ([`e2e-walk/`](e2e-walk/)) |
| Docs screenshots | `npm --prefix frontend run shots:docs` | Retakes the pictures in `docs/design/images/` on the mini data set ([`e2e-docs/`](e2e-docs/)) |

The variables each suite takes are in [running.md](../docs/running.md#front-end).
