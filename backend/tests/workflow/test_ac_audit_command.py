"""AC-8: `mra audit verify`."""

import hashlib
import re
from pathlib import Path
from typing import Any, cast

import pytest

from mra.cli import main
from mra.workflow import ConsentDecision, ConsentPurpose, Decision
from tests.workflow.conftest import Env
from tests.workflow.support import (
    AGENT,
    MERCHANT_A,
    MERCHANT_B,
    OWNER_A,
    OWNER_B,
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


def merchants_head(env: Env) -> tuple[int, str]:
    """The position and hash of the last entry of MERCHANT_A's trail, after `populate`."""
    import mra.workflow as workflow

    populate(env)
    store = env.store()
    store.record_consent(
        MERCHANT_B, ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, "v1", OWNER_B
    )  # an event of another merchant, after A's
    last = list(cast(Any, workflow).merchant_trail(store.audit_events(MERCHANT_A)))[-1]
    store.close()
    return int(last.position), str(last.hash)


def test_ac8_verify_a_merchants_head_is_found_in_its_own_trail(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    position, digest = merchants_head(env)
    head = f"{position}:{digest}"

    code = main(
        ["audit", "verify", "--db", str(env.path), "--merchant", MERCHANT_A, "--expect", head]
    )

    out = capsys.readouterr().out
    assert code == 0, out
    assert out.startswith("AUDIT CHAIN OK") and head in out and "found" in out


def test_ac8_verify_a_position_beyond_the_merchants_trail_is_cut(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    position, digest = merchants_head(env)

    code = main(
        [
            "audit",
            "verify",
            "--db",
            str(env.path),
            "--merchant",
            MERCHANT_A,
            "--expect",
            f"{position + 1}:{digest}",
        ]
    )

    out = capsys.readouterr().out
    assert code == 1
    assert "BROKEN" in out and "cut" in out


def test_ac8_verify_a_wrong_hash_at_a_position_of_the_trail_is_changed(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    position, digest = merchants_head(env)
    wrong = "0" * 64 if digest != "0" * 64 else "1" * 64

    code = main(
        [
            "audit",
            "verify",
            "--db",
            str(env.path),
            "--merchant",
            MERCHANT_A,
            "--expect",
            f"{position}:{wrong}",
        ]
    )

    out = capsys.readouterr().out
    assert code == 1
    assert "BROKEN" in out and "changed" in out
    assert "cut" not in out


def test_ac8_verify_a_merchants_head_is_not_a_head_of_the_whole_database(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without `--merchant` the expectation stays global: the hash of event 2 is not the hash at
    position 1 of the database's chain."""
    populate(env)
    store = env.store()
    second_hash = store.audit_events(MERCHANT_A)[1].hash
    store.close()

    code = main(["audit", "verify", "--db", str(env.path), "--expect", f"1:{second_hash}"])

    assert code == 1
    assert "BROKEN" in capsys.readouterr().out


def digest_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_merchant(path: Path, head: str) -> int:
    return main(["audit", "verify", "--db", str(path), "--merchant", MERCHANT_A, "--expect", head])


def test_ac8_verifying_a_merchants_head_leaves_the_file_byte_for_byte_as_it_was(
    env: Env,
) -> None:
    position, digest = merchants_head(env)
    before = digest_of(env.path)

    assert verify_merchant(env.path, f"{position}:{digest}") == 0

    assert digest_of(env.path) == before


def test_ac8_verifying_a_merchants_head_does_not_restore_what_the_file_lacks(
    env: Env,
) -> None:
    """A table dropped from the file stays absent: the command reads, it never repairs."""
    position, digest = merchants_head(env)
    conn = raw_connect(env.path)
    try:
        conn.execute("DROP TABLE consents")
        conn.commit()
    finally:
        conn.close()
    before = digest_of(env.path)

    verify_merchant(env.path, f"{position}:{digest}")

    assert digest_of(env.path) == before
    conn = raw_connect(env.path)
    try:
        left = conn.execute("SELECT name FROM sqlite_master WHERE name LIKE 'consent%'").fetchall()
    finally:
        conn.close()
    assert left == []


def test_ac8_a_merchants_head_is_verified_on_a_file_that_cannot_be_written(env: Env) -> None:
    position, digest = merchants_head(env)
    env.path.chmod(0o444)
    try:
        assert verify_merchant(env.path, f"{position}:{digest}") == 0
    finally:
        env.path.chmod(0o600)


def test_ac8_a_merchant_without_an_expected_head_is_a_usage_error(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    merchants_head(env)
    before = digest_of(env.path)

    try:
        code = main(["audit", "verify", "--db", str(env.path), "--merchant", MERCHANT_A])
    except SystemExit as stop:  # the argument parser's own refusal
        code = int(stop.code or 0)

    captured = capsys.readouterr()
    assert code == 2
    assert "AUDIT CHAIN OK" not in captured.out + captured.err
    assert digest_of(env.path) == before
