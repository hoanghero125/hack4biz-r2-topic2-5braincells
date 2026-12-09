"""Match links on hand-built records."""

from mra.core.match import match_scope
from mra.core.records import OrderId
from tests.core.test_ac_forecast import make_contract, make_order, make_payment, make_scope


def test_references_are_compared_after_trimming() -> None:
    order = make_order("O-1", "REF-1", channel_order_ref_raw=" REF-1 ")
    pay = make_payment("P-1", "O-9", " REF-1", provider_order_ref="REF-1")
    links = match_scope(make_scope([order], [pay], [make_contract()]))
    assert [p.payment_id for p in links.payments_by_order[OrderId("O-1")]] == ["P-1"]
    assert links.order_of_payment[pay.payment_id] == "O-1"


def test_a_payment_with_an_unknown_reference_links_to_no_order() -> None:
    pay = make_payment("P-1", "O-1", "OTHER")
    links = match_scope(make_scope([make_order("O-1", "REF-1")], [pay], [make_contract()]))
    assert not links.payments_by_order
    assert not links.order_of_payment


def test_orders_sharing_a_reference_attach_no_payment_and_are_listed() -> None:
    first = make_order("O-1", "DUPREF")
    second = make_order("O-2", " DUPREF ", channel_order_ref="DUPREF")
    pay = make_payment("P-1", "O-1", "DUPREF")
    links = match_scope(make_scope([first, second], [pay], [make_contract()]))
    assert not links.payments_by_order
    assert not links.order_of_payment
    assert links.unattached == (pay,)
    assert links.shared_reference_orders == {OrderId("O-1"), OrderId("O-2")}


def test_a_payment_with_an_unknown_reference_is_listed_as_unattached() -> None:
    pay = make_payment("P-1", "O-1", "OTHER")
    links = match_scope(make_scope([make_order("O-1", "REF-1")], [pay], [make_contract()]))
    assert links.unattached == (pay,)
    assert not links.shared_reference_orders


def test_an_attached_payment_is_not_unattached() -> None:
    pay = make_payment("P-1", "O-1", "REF-1")
    links = match_scope(make_scope([make_order("O-1", "REF-1")], [pay], [make_contract()]))
    assert links.unattached == ()


def test_a_blank_reference_links_a_payment_to_no_order() -> None:
    order = make_order("O-1", "", channel_order_ref_raw="  ")
    pay = make_payment("P-1", "O-1", " ", provider_order_ref="")
    links = match_scope(make_scope([order], [pay], [make_contract()]))
    assert not links.payments_by_order
    assert not links.order_of_payment
    assert links.unattached == (pay,)


def test_orders_with_blank_references_do_not_share_a_reference() -> None:
    first = make_order("O-1", "")
    second = make_order("O-2", " ", channel_order_ref="")
    links = match_scope(make_scope([first, second], [], [make_contract()]))
    assert not links.shared_reference_orders
