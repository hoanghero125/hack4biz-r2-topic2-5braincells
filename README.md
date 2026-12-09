# hack4biz-r2-topic2-5braincells

Team 5braincells' entry for **Hack4Biz Season 1, Round 2, Topic 2: AI Merchant Revenue Assurance Agent** (case sponsor: VPBank).

The challenge: use AI to help Vietnamese merchants know what they should have received, find and explain revenue leakage across collection channels, and act on it responsibly, while creating sustainable value for both merchants and their bank.

- **Status:** study and research. There is no product code yet.
- **Submission deadline:** 23:59, 23 December 2026.

## What is here

| Path | Contents |
|---|---|
| [`assignment/`](assignment/) | The official case study and, on your machine only, the organisers' data package and their guide to the BuildToLaunch platform |
| [`docs/research/`](docs/research/) | Study notes: the assignment, the dataset, the verified payout rules, the demo situations, the first scan of exceptions, the decisions made so far, and how the team works on BuildToLaunch |

## Start here

1. [`assignment/README.md`](assignment/README.md): what the organisers provided and which source wins when two disagree.
2. [`docs/research/README.md`](docs/research/README.md): the index of the study notes, in reading order.

## Putting the dataset in place

The data package is not committed to this repository. Each person places their own copy:

1. Get `H4B S1_Round 2_Topic 2_dataset.zip` from the organisers.
2. Unzip it into `assignment/dataset/`, so that this file exists:
   `assignment/dataset/ai-merchant-revenue-assurance/README.md`
3. Check your copy against the checksums in [`assignment/README.md`](assignment/README.md).

## Working agreement

- **Branches:** GitFlow. `develop` is the integration branch and `main` holds released code only. Work lands in `develop` through pull requests. A task that is on the team's BuildToLaunch board uses the branch name the board gives it, so the board follows the pull request; other work uses `feature/<short-slug>`. See [`docs/research/07-buildtolaunch.md`](docs/research/07-buildtolaunch.md).
- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/), for example `docs(research): add payout rule notes`.
- **Numbers:** every figure in a document must be reproducible from the data package or carry a dated outside source.
