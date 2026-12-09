# Dataset study scripts

Standard library only (`csv`, `re`, `statistics`, `unicodedata`, `datetime`, `collections`). Run each script from the repository root, passing the dataset folder as the only argument:

```text
python3 -I -B research/dataset-study/scripts/<script>.py assignment/dataset/ai-merchant-revenue-assurance
```

Every script prints the practice-set gate first (`PRACTICE SET GATE: net 50 of 50, date 50 of 50`) and stops if it is not 50 of 50 on both columns. Output is deterministic. No script prints a customer name, payer name, phone number or account number; where a payer is compared with a customer the script prints only booleans.

| Script | What it prints |
|---|---|
| `s01_classify.py` | A0 the sizing rules against the 21 worked examples (20 testable reproduce; SAMPLE-19 is not testable); A1 per-code counts and exposure, totals before and after the mapping-error rule, the assumed-rail share of FEE_OVERCHARGE; A2 three examples per code; A3 near-misses; B1 overlaps, B1b the overlap test with every signal computed on its own and what each precedence rule could hide; B2 differences that fit no code; B3 the bucket distribution (sums to 2,400); B4 comparison with note 05 |
| `s02_books.py` | C0 ledger and payout integrity; C1 the normal journal by family; C2 books against settlement lines per bucket; C3 account 3387; C4 open receivables (legitimate or error) and the 136 exception orders without one; C5 the bank-to-books bridge; C6 refund, chargeback, false success and cash in the books |
| `s03_patterns.py` | D1 penalties against delivery times; D2 chargebacks and the structural tie; D3 customer transfers (structured classification, one-to-one matching, the ORD-00367 case); D4 cash; D5 refunds; D6 held payments; D7 partial and failed payments; D8 non-sales lines and adjustments; D9 e-invoices (VAT never reversed on refunded and on cancelled orders); D10 whitespace references and the wrong-order pairs with payer-versus-customer booleans |
| `s04_settlement.py` | E1 settlement date against expected date per provider; E2 orders paid late; E3 the in-transit set |
| `s05_measures.py` | F1 the Analyze measures for MCH-018 and MCH-011 by channel; F2 one line per merchant, by family and by business type; F3 contract fee against effective fee |
| `s06_demo_candidates.py` | G1 household merchants; G2 the candidate pool; G3 full record trails for six candidates, including ORD-02095 and the pair ORD-01482 / ORD-01483; G4 reserves |
| `s07_surprises.py` | H1 document claims checked against the data; H2 the SLA clock; H3 rule sensitivity; H4 the practice set and the fixed orders; H5 the undetermined card rail; H6 other observations |
| `s08_model_cost.py` | I1 the workload; I2 exceptions a rule marks as hard; I3 prices and cost per job for three models; I4 cost per exception under five designs; I5 cost per merchant per year; I6 what the build spends. Prices and token estimates are constants at the top of the file |

Modules, not run directly: `common.py` (loader, calendar, contract lookup, the practice-set gate), `engine.py` (per-order signature tests, structured bank-line classification, transfer matching, ungated signals), `scan_replica.py` (a copy of the labelling behind note 05, used only to list where it differs).
