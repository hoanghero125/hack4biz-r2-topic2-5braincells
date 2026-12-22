# Research scripts

The scripts behind the [dataset study](../docs/research/08-dataset-study.md), which shows how each cause of a payment difference looks in the organisers' data. The study is the text to read; the scripts let you reproduce its figures.

| Where | What it is |
|---|---|
| [`dataset-study/scripts/`](dataset-study/scripts/) | Eight scripts that read the data package and print the figures. [Their README](dataset-study/scripts/README.md) says what each one prints |
| [08-dataset-study.md](../docs/research/08-dataset-study.md) | The findings. A mark such as `[s01, A1]` beside a table names the script and the section of its output |
| [10-model-cost.md](../docs/research/10-model-cost.md) | The estimate of the AI's running cost, printed by `s08_model_cost.py` |

The scripts use only Python's standard library and share no code with the product in [`backend/`](../backend/).

## Run a script

From the repository root, with the data package [in place](../docs/running.md#put-the-data-package-in-place):

```bash
python3 -I -B research/dataset-study/scripts/s01_classify.py assignment/dataset/ai-merchant-revenue-assurance
```

Each script first computes the 50 orders of the organisers' practice set. It prints `PRACTICE SET GATE: net 50 of 50, date 50 of 50`, or stops if one of them is wrong.
