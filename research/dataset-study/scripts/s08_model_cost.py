"""Section I: what the AI costs to run, per exception and per merchant, for each choice of model.

Run: python3 -I s08_model_cost.py <dataset path>

Three kinds of number are kept apart and labelled in the output:
  MEASURED   counted from the data package by the same classification as s01
  PUBLISHED  list prices from the vendor's pricing page, read 10 December 2026
  ESTIMATE   token counts per case, taken from the design; to be replaced by measured usage
"""
import os, sys, statistics, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import *

D = entry(__file__)
recs = build(D)
R = list(recs.values())
EX = [r for r in R if r["primary"] not in ("NONE", "IN_TRANSIT")]

# ---------------------------------------------------------------- PUBLISHED prices, USD per million tokens
# https://platform.claude.com/docs/en/about-claude/pricing (read 10 December 2026). Haiku: the tier for prompts up to 100,000 tokens.
PRICE = {
    "claude-opus-5-5":   dict(inp=4.00, out=20.00, cache_read=0.20),
    "claude-sonnet-5-5": dict(inp=2.00, out=10.00, cache_read=0.10),
    "claude-haiku-5-5":  dict(inp=0.10, out=0.50,  cache_read=0.01),
}
BATCH = 0.5            # PUBLISHED: the batch interface bills every token at half price
VND_PER_USD = 26_000   # ASSUMPTION: rounded from Vietcombank's selling rate of 26,010 on 27 November 2026, as listed by stockbiz.vn

# ---------------------------------------------------------------- ESTIMATE: tokens per job (from the design, section 4.5)
PREFIX, REQUESTS, TAIL_IN, OUT = 8_000, 3, 6_250, 3_000     # one investigation: tool loop of three requests
ADV_PREFIX, ADV_IN, ADV_OUT = 4_000, 3_000, 3_500            # one channel advice per merchant
ONE_PREFIX, ONE_IN, ONE_OUT = 6_000, 2_350, 2_000            # one request with the records supplied up front


def investigation(model):
    p = PRICE[model]
    return (REQUESTS * PREFIX * p["cache_read"] + TAIL_IN * p["inp"] + OUT * p["out"]) / 1e6


def advice(model):
    p = PRICE[model]
    return (ADV_PREFIX * p["cache_read"] + ADV_IN * p["inp"] + ADV_OUT * p["out"]) / 1e6


def one_request_batched(model):
    p = PRICE[model]   # priced without a cache hit: cache hits inside a batch are not guaranteed
    return BATCH * ((ONE_PREFIX + ONE_IN) * p["inp"] + ONE_OUT * p["out"]) / 1e6


def usd(x, d=4):
    return f"${x:,.{d}f}"


def vnd(x):
    return f"{round(x * VND_PER_USD):,}"


print("\n== I1. MEASURED: the workload in the data package ==")
times = sorted(r["o"]["order_time"] for r in R)
d0, d1 = date.fromisoformat(times[0][:10]), date.fromisoformat(times[-1][:10])
days = (d1 - d0).days + 1
payable = [i(r["o"]["customer_payable_vnd"]) for r in R]
by_m = collections.Counter(r["o"]["merchant_id"] for r in R)
ex_m = collections.Counter(r["o"]["merchant_id"] for r in EX)
waiting = sum(1 for r in R if r["primary"] == "IN_TRANSIT")
clean = sum(1 for r in R if r["primary"] == "NONE")
AOV = statistics.mean(payable)
RATE = len(EX) / len(R)
table([
    ["orders", len(R)], ["merchants", len(by_m)], ["days covered", f"{days} ({d0} to {d1})"],
    ["orders per merchant", f"{min(by_m.values())} to {max(by_m.values())}"],
    ["order value, mean (VND)", f"{round(AOV):,}"], ["order value, median (VND)", f"{round(statistics.median(payable)):,}"],
    ["clean, no model call", clean], ["waiting, no model call", waiting],
    ["exceptions, one investigation each", len(EX)], ["exceptions as a share of orders", f"{RATE:.1%}"],
    ["exceptions per merchant", f"{min(ex_m.values())} to {max(ex_m.values())}"],
], ["measure", "value"])

print("\n== I2. MEASURED: exceptions a rule can mark as hard before any model call ==")
amount = {r["oid"]: abs(sum(r["hits"].values())) for r in EX}
conflict = {r["oid"] for r in EX if r["primary"] == "ORDER_MAPPING_ERROR"}
assumed = {r["oid"] for r in EX if r.get("assumed_rail")}
projected = {r["oid"] for r in EX if r["primary"] == "PROVIDER_HOLD"}
large = {o for o, v in amount.items() if v > 1_000_000}
HARD = conflict | assumed | projected | large
table([
    ["two identifiers point at different orders", len(conflict)],
    ["card rail had to be assumed", len(assumed)],
    ["amount rests on a projected date (held payment)", len(projected)],
    ["more than VND 1,000,000 at stake (exposure)", len(large)],
    ["any of the four", len(HARD)],
    ["share of exceptions", f"{len(HARD) / len(EX):.1%}"],
    ["routine: none of the four", len(EX) - len(HARD)],
], ["signal", "orders"])
HARD_SHARE = len(HARD) / len(EX)
groups = collections.Counter((r["o"]["merchant_id"], r["primary"]) for r in EX)
print(f"\nRepeated patterns: the {len(EX)} exceptions form {len(groups)} groups of (merchant, cause). "
      f"With about {round(statistics.mean(by_m.values()))} orders per merchant the sample is too thin for grouping to save calls; it is not used below.")

print("\n== I3. PUBLISHED prices and ESTIMATE of cost per job ==")
table([[m, p["inp"], p["out"], p["cache_read"], usd(investigation(m)), usd(advice(m)), usd(one_request_batched(m))] for m, p in PRICE.items()],
      ["model", "input", "output", "cache read", "one investigation", "one channel advice", "one request, batched"])
print(f"Tokens per investigation (ESTIMATE): {REQUESTS} requests, shared prefix {PREFIX:,} read from cache each time, "
      f"{TAIL_IN:,} other input, {OUT:,} output including thinking.")
O, S, H = (investigation(m) for m in PRICE)
print(f"Opus costs {O / H:.0f} times Haiku and {O / S:.1f} times Sonnet per investigation.")
print(f"Supplying the records up front and batching would bring a Haiku case from {usd(H)} to {usd(one_request_batched('claude-haiku-5-5'))}: "
      f"a saving of {usd(H - one_request_batched('claude-haiku-5-5'))} per case, not worth a second code path.")

print("\n== I4. ESTIMATE: cost per exception under each design ==")


def routed(upper, rerun):
    """Routine cases run on Haiku; hard cases, and the share of routine cases that fail a check, run on the upper model."""
    routine = 1 - HARD_SHARE
    return routine * H + (HARD_SHARE + routine * rerun) * investigation(upper)


DESIGNS = [
    ("A. Opus on every exception (the first design)", O),
    ("B. Sonnet on every exception", S),
    ("C. Haiku on every exception", H),
    ("D. Routed: Haiku, hard cases on Opus, 10% re-run", routed("claude-opus-5-5", 0.10)),
    ("E. Routed: Haiku, hard cases on Sonnet, 10% re-run", routed("claude-sonnet-5-5", 0.10)),
]
table([[n, usd(c), f"{c / O:.0%}", usd(c * len(EX), 2), usd(c * (len(EX) + 100), 2)] for n, c in DESIGNS],
      ["design", "per exception", "of design A", f"all {len(EX)} exceptions", "evaluation pass (467)"])
print("\nSensitivity of design D to the share of routine cases that must be run again on the upper model:")
table([[f"{x:.0%}", f"{HARD_SHARE + (1 - HARD_SHARE) * x:.1%}", usd(routed('claude-opus-5-5', x)), f"{routed('claude-opus-5-5', x) / O:.0%}",
        usd(routed('claude-sonnet-5-5', x)), f"{routed('claude-sonnet-5-5', x) / O:.0%}"] for x in (0, 0.05, 0.10, 0.20, 0.30, 0.50)],
      ["re-run share", "cases on the upper model", "upper = Opus", "of A", "upper = Sonnet", "of A"])
d = routed("claude-opus-5-5", 0.10)
print(f"In design D the upper model is {(HARD_SHARE + (1 - HARD_SHARE) * 0.10) * O / d:.0%} of the spend: the escalation share and the upper model decide the bill, the routine tier does not.")

print("\n== I5. ESTIMATE: cost per merchant per year ==")
print(f"Orders per year = yearly revenue / mean order value ({round(AOV):,} VND, MEASURED). Revenue cases are the business case's low, base and high.")
print("Exception rate: 15.3% is this package's rate, which was built to contain exceptions; 5% and 2% are ASSUMPTIONS for real trading.")
rows = []
for label, revenue in (("low", 600e6), ("base", 1_200e6), ("high", 2_400e6)):
    orders = revenue / AOV
    for rate in (0.02, 0.05, RATE):
        n = orders * rate
        rows.append([label, f"{round(orders):,}", f"{rate:.1%}", round(n)] + [f"{usd(n * c + 12 * advice('claude-haiku-5-5' if k else 'claude-opus-5-5'), 2)} / {vnd(n * c + 12 * advice('claude-haiku-5-5' if k else 'claude-opus-5-5'))}"
                                                                           for k, c in enumerate((O, d, routed('claude-sonnet-5-5', 0.10), H))])
table(rows, ["revenue case", "orders a year", "exception rate", "exceptions", "A all Opus (USD / VND)", "D routed, Opus", "E routed, Sonnet", "C all Haiku"])
print("Each figure includes twelve channel advices a year: on Opus in design A, on Haiku in the others.")
base_n = 1_200e6 / AOV * 0.05
print(f"\nBase case (VND 1.2 billion a year, 5% exceptions = {round(base_n)} a year): design A {vnd(base_n * O + 12 * advice('claude-opus-5-5'))} VND, "
      f"design D {vnd(base_n * d + 12 * advice('claude-haiku-5-5'))} VND, against a variable cost of VND 200,000 per active merchant in the business case.")

print("\n== I6. ESTIMATE: what the build itself spends ==")
routine_n, hard_n = len(EX) - len(HARD), len(HARD)
plan = [
    ("prompt work on Haiku: 25 runs of a 40-case subset", 25 * 40 * H),
    ("prompt work on the upper model: 10 runs of 20 hard cases, Opus", 10 * 20 * O),
    ("comparison, once: all 467 cases on each of the three models", 467 * (O + S + H)),
    ("one routed pass of 467 on the release commit (design D)", 467 * d),
    ("reserve: three more routed passes if the prompt changes", 3 * 467 * d),
    ("channel advice: 3 passes of 40 merchants on Haiku", 3 * 40 * advice("claude-haiku-5-5")),
    ("questions, live re-runs, video takes: allowance", 15.0),
]
table([[n, usd(c, 2)] for n, c in plan] + [["total", usd(sum(c for _, c in plan), 2)]], ["item", "cost"])
print(f"The first design budgeted $287.49 for the same period.")
