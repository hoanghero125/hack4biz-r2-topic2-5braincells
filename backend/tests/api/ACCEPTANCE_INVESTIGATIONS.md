# Stored investigations on the routes: acceptance criteria

The investigation route and the order detail serve what the workflow database holds of an
investigation run: the by-id read answers from the stored runs, an order's `latestInvestigation`
is the stored case of the current rule run, and `/api/meta` says the part is real. Each test names
its criterion by number in its name. The tests build the stored cases directly through the
workflow store (an agent actor of the merchant) in a database under the test's scratch folder;
no model is called. Numbers continue after `ACCEPTANCE_ROUTES.md` and `ACCEPTANCE.md` of this
folder.

- **AC-195 A stored run is served.** `GET /api/merchants/{id}/investigations/{investigationId}` for a stored live run whose case run is servable answers 200 with `status`, `source`, `startedAt`, `completedAt`, `modelServed`, `promptVersion` and `usage` as stored; `steps` holds the tool calls only, each with `toolName`, `recordIds`, `isError` and a null `summary`; `checkReport` holds the eleven rules C1 to C11 in order, each with `outcome`, `passed` and `message`; `result` holds `rootCause`, `confidence`, `summary` (the English explanation), `explanation`, `hypotheses` and `conclusionUnderAllHypotheses`; `references` holds the stored facts and one entry per finding fact of the case.
- **AC-196 No text without a servable run.** For a stored run that was rejected, a stored run that failed, and a run with a stored result whose latest case run is not servable, the route answers 200 with `result` null, `references` empty and the check outcomes of the run; a sentinel planted in the stored answer is absent from the body.
- **AC-197 Unknown ids.** The route answers 404 `NOT_FOUND` for an unknown id, an id with a space, an id stored only under another merchant (signed in as the own merchant's owner), and when no database file exists (the file is then still absent).
- **AC-198 Who may read.** Not signed in: 401. A user of another merchant: 403 `FORBIDDEN_MERCHANT`. Bank staff: 403. None of them creates the database file.
- **AC-199 The order's latest investigation.** `latestInvestigation` of an order whose latest case of the current run shows a live run is the reference of its last live run (`status`, `source` LIVE, `reused` as stored); when it shows the rules-only run it is that run's reference (`source` DETERMINISTIC); when the case shows no action or nothing, when there is no case, or when the case is of another run id, it is null. The id of a reference answers 200 on the by-id route.
- **AC-200 Agreement.** `agreement` is `AGREE`, `PARTIAL`, `DISAGREE` or `NO_OPINION` for those stored values, and `NOT_COMPARED` for the stored `NOT_RUN` and `FAILED`.
- **AC-201 Availability.** `GET /api/meta` over data reports `investigations` as `REAL` and every other part as before; in sample mode it reports `SAMPLE` as before.
- **AC-202 Sample mode.** Every sample investigation and order detail answers as before, the new fields at their defaults: `explanation` null, `hypotheses` empty, `conclusionUnderAllHypotheses` null, `references` empty, `recordIds` empty, `isError` false and `outcome` null.
- **AC-203 The contract.** The committed `docs/api/openapi.json` equals the generated document, `frontend/src/api/schema.ts` equals what the generator writes from it, and the only differences from the previous contract are the five new agreement and outcome values, the new schemas and fields of an investigation, and the documented responses of the investigation route (401, 403, 404, 422, no 501).
- **AC-204 Isolation and personal data.** With stored cases of two merchants in the database, the investigation answers and the order details of each merchant carry no identifier of the other and no personal field.
- **AC-205 A replaced owner stays fired.** The by-id route for a stored run whose owner the checker replaced answers with rule C7 fired (`passed` false) and the same body after the batch run is run again over the same orders.
