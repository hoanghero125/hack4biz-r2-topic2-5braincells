"""AC-8: `mra audit verify`."""

import re
from pathlib import Path

import pytest

from mra.cli import main
from mra.workflow import ConsentDecision, ConsentPurpose, Decision
from tests.workflow.conftest import Env
from tests.workflow.support import (
    AGENT,
    MERCHANT_A,
    OWNER_A,
    count_rows,
    drop_all_triggers,
    new_proposal,
    raw_connect,
)


def populate(env: Env) -> int:
    """Write a few events, close the store and return how many events the file holds."""
    store = env.store()
    created = store.create_proposal(MERCHANT_A, new_proposal(), AGENT)
    store.decide(MERCHANT_A, created.proposal_id, OWNER_A, Decision.APPROVE)
    store.record_consent(
        MERCHANT_A, ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, "v1", OWNER_A
    )
    store.close()
    return count_rows(env.path, "audit_events")


def test_ac8_verify_prints_ok_and_returns_zero_on_a_good_file(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    total = populate(env)
    code = main(["audit", "verify", "--db", str(env.path)])
    out = capsys.readouterr().out
    assert code == 0
    assert f"AUDIT CHAIN OK: {total} events" in out


def test_ac8_verify_on_a_file_with_no_events_reports_zero_events(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.store().close()
    code = main(["audit", "verify", "--db", str(env.path)])
    assert code == 0
    assert "AUDIT CHAIN OK: 0 events" in capsys.readouterr().out


def test_ac8_verify_prints_broken_and_returns_one_on_a_tampered_file(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    populate(env)
    drop_all_triggers(env.path)
    conn = raw_connect(env.path)
    try:
        conn.execute("UPDATE audit_events SET payload = '{\"tampered\":true}' WHERE sequence = 2")
    finally:
        conn.close()
    code = main(["audit", "verify", "--db", str(env.path)])
    out = capsys.readouterr().out
    assert code == 1
    assert re.search(r"AUDIT CHAIN BROKEN at sequence 2: \S", out), out
    assert "AUDIT CHAIN OK" not in out


def test_ac8_verify_on_a_missing_path_returns_two_and_creates_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "nowhere" / "mra.sqlite3"
    code = main(["audit", "verify", "--db", str(target)])
    captured = capsys.readouterr()
    assert code == 2
    assert f"no workflow database at {target}" in captured.out + captured.err
    assert not target.exists()
    assert not target.parent.exists()


def test_ac8_verify_without_db_uses_mra_db_path(
    env: Env, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    total = populate(env)
    monkeypatch.setenv("MRA_DB_PATH", str(env.path))
    code = main(["audit", "verify"])
    assert code == 0
    assert f"AUDIT CHAIN OK: {total} events" in capsys.readouterr().out
