# The references an answer cites: acceptance criteria

The test `test_cited_references.py` in this folder checks this criterion; the number continues those of [`ACCEPTANCE.md`](ACCEPTANCE.md). The design is in [`docs/proposal/architecture.md`](../../../docs/proposal/architecture.md) (sections 2.2, 4.5 and 4.7).

- **AC-105 The cited references.** `cited_references(result)` lists every reference the answer cites, with where, in every checked text and in every evidence list: the list that C2 reads, resolved references included. A reference planted in any one of them appears; the references C2 reports as unresolved are a subset of it; the function takes the result alone.
