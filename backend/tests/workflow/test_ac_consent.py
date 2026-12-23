"""AC-7: consent for the two purposes."""

import pytest

from mra.workflow import (
    AuditEventType,
    ConsentDecision,
    ConsentPurpose,
    ConsentStatus,
    InvalidInput,
    Role,
    SubjectType,
)
from tests.workflow.conftest import Env
from tests.workflow.support import MERCHANT_A, MERCHANT_B, OWNER_A, OWNER_B, n_events

PURPOSES = [ConsentPurpose.BANK_ADVISORY, ConsentPurpose.FINANCING_PRECHECK]


def test_ac7_the_two_purposes_exist() -> None:
    assert {p.value for p in ConsentPurpose} == {"BANK_ADVISORY", "FINANCING_PRECHECK"}


@pytest.mark.parametrize("purpose", PURPOSES)
def test_ac7_nothing_asked_means_not_asked_and_not_active(
    env: Env, purpose: ConsentPurpose
) -> None:
    store = env.store()
    status = store.consent_status(MERCHANT_A, purpose)
    assert status.status is ConsentStatus.NOT_ASKED
    assert status.merchant_id == MERCHANT_A
    assert status.purpose is purpose
    assert status.user_id is None
    assert status.display_name is None
    assert status.text_version is None
    assert status.recorded_at is None
    assert store.has_active_consent(MERCHANT_A, purpose) is False


@pytest.mark.parametrize("purpose", PURPOSES)
def test_ac7_a_grant_stores_user_time_and_text_version(env: Env, purpose: ConsentPurpose) -> None:
    store = env.store()
    granted = store.record_consent(MERCHANT_A, purpose, ConsentDecision.GRANT, "terms-v3", OWNER_A)
    assert granted.status is ConsentStatus.GRANTED
    assert granted.user_id == OWNER_A.actor_id
    assert granted.display_name == "Owner A"
    assert granted.text_version == "terms-v3"
    assert granted.recorded_at == env.clock.now
    assert store.consent_status(MERCHANT_A, purpose) == granted
    assert store.has_active_consent(MERCHANT_A, purpose) is True


@pytest.mark.parametrize("purpose", PURPOSES)
def test_ac7_a_withdrawal_stores_user_time_and_text_version_and_ends_the_consent(
    env: Env, purpose: ConsentPurpose
) -> None:
    store = env.store()
    store.record_consent(MERCHANT_A, purpose, ConsentDecision.GRANT, "terms-v3", OWNER_A)
    env.clock.advance()
    withdrawn = store.record_consent(
        MERCHANT_A, purpose, ConsentDecision.WITHDRAW, "terms-v4", OWNER_A
    )
    assert withdrawn.status is ConsentStatus.WITHDRAWN
    assert withdrawn.user_id == OWNER_A.actor_id
    assert withdrawn.text_version == "terms-v4"
    assert withdrawn.recorded_at == env.clock.now
    assert store.consent_status(MERCHANT_A, purpose) == withdrawn
    assert store.has_active_consent(MERCHANT_A, purpose) is False


def test_ac7_a_grant_after_a_withdrawal_is_active_again(env: Env) -> None:
    store = env.store()
    purpose = ConsentPurpose.BANK_ADVISORY
    store.record_consent(MERCHANT_A, purpose, ConsentDecision.GRANT, "v1", OWNER_A)
    store.record_consent(MERCHANT_A, purpose, ConsentDecision.WITHDRAW, "v1", OWNER_A)
    store.record_consent(MERCHANT_A, purpose, ConsentDecision.GRANT, "v2", OWNER_A)
    assert store.has_active_consent(MERCHANT_A, purpose) is True
    assert store.consent_status(MERCHANT_A, purpose).text_version == "v2"


def test_ac7_purposes_are_independent(env: Env) -> None:
    store = env.store()
    store.record_consent(
        MERCHANT_A, ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, "v1", OWNER_A
    )
    assert store.has_active_consent(MERCHANT_A, ConsentPurpose.BANK_ADVISORY) is True
    assert store.has_active_consent(MERCHANT_A, ConsentPurpose.FINANCING_PRECHECK) is False
    assert (
        store.consent_status(MERCHANT_A, ConsentPurpose.FINANCING_PRECHECK).status
        is ConsentStatus.NOT_ASKED
    )


def test_ac7_list_consents_gives_one_per_purpose_in_enum_order(env: Env) -> None:
    store = env.store()
    listed = store.list_consents(MERCHANT_A)
    assert [c.purpose for c in listed] == list(ConsentPurpose)
    assert all(c.status is ConsentStatus.NOT_ASKED for c in listed)

    store.record_consent(
        MERCHANT_A, ConsentPurpose.FINANCING_PRECHECK, ConsentDecision.GRANT, "v1", OWNER_A
    )
    store.record_consent(
        MERCHANT_A, ConsentPurpose.FINANCING_PRECHECK, ConsentDecision.WITHDRAW, "v1", OWNER_A
    )
    store.record_consent(
        MERCHANT_A, ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, "v1", OWNER_A
    )
    listed = store.list_consents(MERCHANT_A)
    assert len(listed) == 2
    assert [c.purpose for c in listed] == list(ConsentPurpose)
    assert [c.status for c in listed] == [ConsentStatus.GRANTED, ConsentStatus.WITHDRAWN]


@pytest.mark.parametrize(
    ("decision", "event_type"),
    [
        (ConsentDecision.GRANT, AuditEventType.CONSENT_GRANTED),
        (ConsentDecision.WITHDRAW, AuditEventType.CONSENT_WITHDRAWN),
    ],
)
def test_ac7_each_decision_writes_one_event(
    env: Env, decision: ConsentDecision, event_type: AuditEventType
) -> None:
    store = env.store()
    purpose = ConsentPurpose.FINANCING_PRECHECK
    before = n_events(store)
    store.record_consent(MERCHANT_A, purpose, decision, "v1", OWNER_A)
    events = store.audit_events(MERCHANT_A)
    assert len(events) == before + 1
    event = events[-1]
    assert event.event_type is event_type
    assert event.subject_type is SubjectType.CONSENT
    assert event.subject_id == purpose.value
    assert event.actor_id == OWNER_A.actor_id
    assert event.actor_role is Role.MERCHANT_OWNER
    assert event.merchant_id == MERCHANT_A


def test_ac7_an_empty_text_version_is_refused_and_nothing_changes(env: Env) -> None:
    store = env.store()
    purpose = ConsentPurpose.BANK_ADVISORY
    with pytest.raises(InvalidInput):
        store.record_consent(MERCHANT_A, purpose, ConsentDecision.GRANT, "", OWNER_A)
    assert store.has_active_consent(MERCHANT_A, purpose) is False
    assert store.consent_status(MERCHANT_A, purpose).status is ConsentStatus.NOT_ASKED
    assert n_events(store) == 0


def test_ac7_consent_of_one_merchant_is_not_the_consent_of_another(env: Env) -> None:
    store = env.store()
    purpose = ConsentPurpose.BANK_ADVISORY
    store.record_consent(MERCHANT_B, purpose, ConsentDecision.GRANT, "v1", OWNER_B)
    assert store.has_active_consent(MERCHANT_A, purpose) is False
    assert store.has_active_consent(MERCHANT_B, purpose) is True
