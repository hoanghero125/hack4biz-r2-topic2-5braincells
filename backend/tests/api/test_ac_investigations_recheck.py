"""A stored run whose owner the checker replaced is served as it was first checked (AC-205), also
after the batch run is run again. The criteria are in `ACCEPTANCE_INVESTIGATIONS.md` in this folder.

The cases are made by the batch run over the mini data set with a scripted client, into the
database the app uses; nothing calls a model."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI

from tests.api.investigation_support import investigation_url
from tests.api.route_support import MINI_C, client_of
from tests.batch.run_support import OrderClient, answer_with, batch, merchant_id, open_store
from tests.workflow.investigation_support import counts

ORDER = "ORD-0043"


def test_ac205_a_replaced_owner_is_served_as_fired_after_a_second_run(
    mini_app: FastAPI, mini_db: Path
) -> None:
    assert merchant_id() == MINI_C
    store = open_store(mini_db.parent)
    answers = {ORDER: answer_with(ORDER, owner="store_ops")}
    first = batch(store, [ORDER], OrderClient(answers=answers))
    investigation_id = first.outcomes[0].case.live_runs[0].investigation.investigation_id
    url = investigation_url(MINI_C, investigation_id)
    served = client_of(mini_app, "MERCHANT_OWNER", MINI_C).get(url)
    assert served.status_code == 200
    before = counts(mini_db)

    batch(store, [ORDER], OrderClient(forbid=True))
    assert counts(mini_db) == before

    again = client_of(mini_app, "MERCHANT_OWNER", MINI_C).get(url)
    assert again.status_code == 200
    assert again.json() == served.json()
    report = {entry["rule"]: entry for entry in again.json()["checkReport"]}
    assert (report["C7"]["outcome"], report["C7"]["passed"]) == ("FIRED", False)
    assert report["C7"]["message"] is not None
    assert [r["rule"] for r in report.values() if not r["passed"]] == ["C7"]
