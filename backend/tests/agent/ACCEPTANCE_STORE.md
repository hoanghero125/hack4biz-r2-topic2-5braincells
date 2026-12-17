# The investigation key and the documents of the store: acceptance criteria

The tests `test_investigation_key.py` and `test_store_documents.py` in this folder check these criteria; the numbers continue those of [`ACCEPTANCE.md`](ACCEPTANCE.md). The design is in [`docs/proposal/architecture.md`](../../../docs/proposal/architecture.md) (sections 2.1, 2.3, 4.5 and 8.2). The model is the scripted client of `loop_support.py` and the tools are the real ones over the mini data set, so no test reads a key or opens a socket.

- **AC-102 The key of an investigation.** `investigation_key(scope, order_id, tier, *, rule_params, agent_params)` returns the id `investigate` gives the same order on the same tier, without any request: when the run completes, when the model call fails with a rate-limit error, and for an order outside the scope. The id differs between the two tiers.
- **AC-103 The documents read as changed.** For each sentence of the proposal documents, the README, the requirements table and the use cases that this step changed (storing investigations, the command `mra agent run`, the stored tab), the new text is found once in its file and the old text, where there was one, is gone.
