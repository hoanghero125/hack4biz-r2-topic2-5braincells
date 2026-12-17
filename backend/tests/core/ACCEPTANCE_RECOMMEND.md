# The channel recommendation, core and reference files: acceptance criteria

The tests named `test_ac_vpbank.py`, `test_ac_recommend.py` and `test_ac_recommend_data.py` in this folder check these criteria, with the shared builders in `recommend_support.py`. The criteria are AC-1 to AC-43, the numbering of this index (the rules are in `docs/proposal/architecture.md`, sections 7.1 to 7.3); this table lists those that the core and the reference files carry. The number of a criterion is the `N` of the `test_acN_` prefix of its tests. The routes, the contract, the rules page and the figures export (AC-26 to AC-32, AC-34, AC-30 and the API forms of AC-23 and AC-42) are in the API tests, and the gate and the assess hash of AC-35 are in the check script.

"Mini" tests run everywhere on small invented merchants written with the package builder (`recommend_support.reco_world`: one merchant per situation, each with the arithmetic beside its expectation) and on a small VPBank reference written in bytes. "Data" tests are in `test_ac_recommend_data.py`, carry the `data` marker and skip with a notice without the organisers' package; their counts are in `backend/tests/data_expectations.toml` (table `recommendation`) and the figures of MCH-018 and MCH-011 were counted on the package. Every expectation is a literal worked out by hand; none is computed by the code under test.

| AC | Criterion | Tests |
|---|---|---|
| AC-1 | One verdict per listed channel for every merchant, each rule mapped to its kind; the merchant verdicts hold only the separate-account rule on channel `ALL` | `test_ac_recommend_data.py` (`test_ac1_*`, `test_ac3_*`), `test_ac_recommend.py` (`test_ac1_*`, `test_the_separate_account_*`) |
| AC-2 | Counts by kind and by rule, the dropped channels | `test_ac_recommend_data.py` (`test_ac2_*`) |
| AC-3 | The figures of MCH-018 and MCH-011, channel by channel | `test_ac_recommend_data.py` (`test_ac3_*`, `test_mch_018_*`, `test_mch_011_*`) |
| AC-4 | Each threshold at its boundary on a hand-built sheet | `test_ac_recommend.py` (`test_ac4_*`) |
| AC-5 | Four settled orders give only not-enough-data and no block; five do not; a listed channel without orders too | `test_ac_recommend.py` (`test_ac5_*`) |
| AC-6 | A provider with fewer than five settled orders is never named in a cheaper or fewer-exceptions verdict or as a COD alternative; a COD move lists every carrier; the pool gate | `test_ac_recommend.py` (`test_ac6_*`) |
| AC-7 | `choose` returns the first rule of the precedence; a permuted parameter permutes the result | `test_ac_recommend.py` (`test_ac7_*`) |
| AC-8 | Reversing contracts, payments, settlements and orders gives an equal recommendation | `test_ac_recommend.py` (`test_ac8_*`) |
| AC-9 | Two builds are equal; the input hash follows its inputs; the time stamp is the cut-off day end | `test_ac_recommend.py` (`test_ac9_*`) |
| AC-10 | Re-pricing by hand under the two rows; the fee change signed; the COD move priced on its priced orders | `test_ac_recommend.py` (`test_ac10_*`) |
| AC-11 | The new core files are among the files the no-float scan reads and hold no float, division or `round` | `test_ac_recommend.py` (`test_ac11_*`) |
| AC-12 | Doubling the contract fees moves no `VPBANK_*` figure but the difference; `mra.core.vpbank` imports none of the data modules | `test_ac_vpbank.py` (`test_ac12_*`) |
| AC-13 | The loader and one refusal test per rule of the loader (architecture section 7.2) | `test_ac_vpbank.py` (`test_ac13_*`) |
| AC-14 | Statuses of a block: domestic card, international, assumed rail, substitute, weakest of the inputs | `test_ac_vpbank.py` (`test_ac14_*`), `test_ac_recommend_data.py` (`test_ac40_every_block_status_*`) |
| AC-15 | Ranking: assumption, published, straddling range, costlier, unpriced order, low volume, not direct; the blocks of the package by ranking | `test_ac_vpbank.py` (`test_ac15_*`), `test_ac_recommend_data.py` (`test_ac15_*`) |
| AC-16 | A range gives a low and a high and no midpoint | `test_ac_vpbank.py` (`test_ac16_*`) |
| AC-17 | The tie-break by stake, by not-right rate compared exactly, by payout term, by code, with `decided_by_code`; none of the package's verdicts is decided by code | `test_ac_recommend.py` (`test_ac17_*`), `test_ac_recommend_data.py` (`test_ac17_*`) |
| AC-18 | Monthly fees: at and below the waiver, four whole months from 2 September, three from 1 October, the device range, a term charged once | `test_ac_vpbank.py` (`test_ac18_*`) |
| AC-19 | The packaged terms file is byte-identical to the one in `docs/business/` | `test_ac_vpbank.py` (`test_ac19_*`) |
| AC-20 | Every (channel, covered type, rail) reachable on the package has a service-map row: the packaged map equals the rows listed in the tests (`backend/src/mra/reference/vpbank_service_map.csv`) and the lookup falls back as designed (the package-wide reachability is covered by the blocks of the data tests) | `test_ac_vpbank.py` (`test_the_packaged_service_map_*`, `test_service_row_*`) |
| AC-21 | The documents CSV differs from develop in three code columns only | `test_ac_vpbank.py` (`test_ac21_*`) |
| AC-22 | Each covered order is in exactly one block; moved orders only in the alternative's type; drop, not-enough-data and merchant verdicts have no block | `test_ac_vpbank.py` (`test_ac22_*`), `test_ac_recommend.py` (`test_ac22_*`) |
| AC-23 | A rate figure carries its term, status, dates, source and the VAT note (core form) | `test_ac_vpbank.py` (`test_ac23_*`), `test_ac_recommend_data.py` (`test_ac23_*`) |
| AC-24 | Provider facts: orders per payout, counterparty risk, merchant-wide settled orders | `test_ac_recommend.py` (`test_ac24_*`), `test_ac_recommend_data.py` (`test_ac24_*`) |
| AC-25 | Rows in force, none or two rows give no candidate, the domestic row for an unknown card rail | `test_ac_recommend.py` (`test_ac25_*`) |
| AC-33 | No identifier of another merchant in a recommendation (core part) | `test_ac_recommend.py` (`test_ac33_*`) |
| AC-35 | `run_identity` with default parameters, `RuleParams` field names and `pipeline.py` unchanged from develop (the gate and the assess hash are the check script's) | `test_ac_recommend.py` (`test_ac35_*`) |
| AC-36 | Reasons in both languages: the keep and not-enough-data wording, heads and clauses, the formatters | `test_ac_recommend.py` (`test_ac36_*`), `test_ac_recommend_data.py` (`test_ac36_*`) |
| AC-37 | `check_complete` raises for a missing, an extra or a repeated channel | `test_ac_recommend.py` (`test_ac37_*`) |
| AC-38 | A COD move to a card provider carries the assumed rail label on the alternative cost, the fee change and the block | `test_ac_recommend.py` (`test_ac38_*`), `test_ac_recommend_data.py` (`test_ac38_*`) |
| AC-39 | A carrier with two rows in force leaves its COD orders unpriced and counted; none on the package | `test_ac_recommend.py` (`test_ac39_*`), `test_ac_recommend_data.py` (`test_ac39_*`) |
| AC-40 | A holding cheaper candidate that was not chosen still prices the block's top choice | `test_ac_recommend.py` (`test_ac40_*`) |
| AC-41 | Reason wording: no SLA clause when the terms are equal, no clause for a count of 0, the add-payment head | `test_ac_recommend.py` (`test_ac41_*`) |
| AC-42 | A block priced on another provider's row says so: the option form of the text and `CURRENT_CONTRACT_COST`; the "cannot be cheaper" and "costs nothing" phrases follow a cost of VND 0, not a cost that merely rounds to 0 bps (`test_a_cost_above_zero_that_rounds_to_zero_bps_*` in `test_ac_vpbank.py`) | `test_ac_recommend.py` (`test_ac42_*`), `test_ac_recommend_data.py` (`test_ac42_*`) |
| AC-43 | The three heads of the add-payment-at-checkout verdict | `test_ac_recommend.py` (`test_ac43_*`), `test_ac_recommend_data.py` (`test_ac43_*`) |

## The routes, the contract and the generated tables

These are in `backend/tests/api/test_ac_routes_recommendation.py` (API; mini tests run on the mini data set in engine mode and on the sample, data tests carry the `data` marker) and `backend/tests/core/test_ac_recommend_figures.py` (generated tables). The existing tests that change with the feature are listed in AC-32.

| AC | Criterion | Tests |
|---|---|---|
| AC-20 | Package-wide: over all 40 merchants, the priced and unpriced orders of the blocks of every verdict with blocks add up to the channel's settled orders, so no order is left without a service-map row | `test_ac_routes_recommendation.py` (`test_ac20_*`) |
| AC-23, AC-42 (API form) | MCH-018 POS VietQR block with its rate figure, source, VAT note, the assumed settlement time and the bilingual text; MCH-007 POS gateway block in the option form with `pricedOn`; the 29 option-form blocks and the 295 blocks | `test_ac_routes_recommendation.py` (`test_ac23_*`, `test_ac42_*`) |
| AC-26 | Engine mode: the owner's 200 with source `DETERMINISTIC`, the generated-at stamp, one verdict per listed channel, the merchant verdict; 401 and 403 as today; the sample unchanged | `test_ac_routes_recommendation.py` (`test_ac26_*`) |
| AC-27 | The bank summary carries the recommendation of the GET with `merchantVerdicts` emptied: the channel verdicts and VPBank blocks only, and no trace of the merchant-level advice (its rule, reason, top-up and other-credit amounts) in the response, on the mini merchants and on MCH-009, MCH-018, MCH-027 and MCH-036; the merchant's own route keeps the advice; without consent 403 `CONSENT_REQUIRED` | `test_ac_routes_recommendation.py` (`test_ac27_*`), `test_ac_not_available.py` (`test_ac148_only_after_*`), `test_ac_routes_measures.py` (`test_ac16_*`) |
| AC-28 | Regenerate is 501 in both modes; the availability of the recommendation is `REAL` in engine mode and `SAMPLE` in sample mode | `test_ac_routes_recommendation.py` (`test_ac28_*`), `test_ac_routes_meta.py`, `test_ac_engine.py` (`test_ac7_meta_says_the_source_is_the_engine`) |
| AC-29 | `rules.md` and the rules route list the rule rows then the recommendation rows, with kind and source, under the version line | `test_ac_recommend_figures.py` (`test_ac29_*`), `test_ac_routes_recommendation.py` (`test_ac29_*`), `test_ac_figures.py` (`test_ac13_the_rules_file_*`, `test_ac14_the_rules_route_*`), `test_ac_routes_reference.py` (`test_ac15_*`) |
| AC-30 | `figures.md` section 9: one row per merchant and channel, the kind counts of a merchant sum to its listed channels, the ALL rows equal the expected counts | `test_ac_recommend_figures.py` (`test_ac30_*`) |
| AC-31 | The generated contract holds the new fields, schemas and enums with the stated types and defaults, and the docstrings; the operations are as before | `test_ac_routes_recommendation.py` (`test_ac31_*`), and the drift tests of `test_ac_openapi.py` |
| AC-32 | The existing tests that change: the 501 list, the bank summary, the availability, the header rows, the section headings, the rules rows and the rules route, the defaulted fields and the new enums of the contract (`test_ac142_the_new_fields_*`, `test_ac141_the_new_enums_*`) | `test_ac_not_available.py`, `test_ac_routes_meta.py`, `test_ac_engine.py`, `test_ac_routes_measures.py`, `test_ac_figures.py`, `test_ac_routes_reference.py`, `test_ac_routes_contract.py` |
| AC-33 | No other merchant's identifier and no personal key or value in an answer, on the mini data set and on the package | `test_ac_routes_recommendation.py` (`test_ac33_*`) |
| AC-34 | No `VpbankBlock`, `Recommendation`, `ChannelVerdict` or `ProviderFacts` is reachable from `Proposal`, `ProposalPage`, `ExportPack` or `ApprovalResult` | `test_ac_routes_recommendation.py` (`test_ac34_*`) |
