"""Every VPBank term has a Vietnamese product text next to its English one (display only)."""

from mra.core.vpbank import packaged_reference
from mra.core.vpbank_labels import product_label_vi


def test_every_term_has_a_vietnamese_label_that_is_not_the_english_text() -> None:
    for term_id, term in packaged_reference().terms.items():
        label = product_label_vi(term_id)
        assert label, term_id
        assert label != term.applies_to, term_id


def test_a_term_id_with_no_label_has_none() -> None:
    assert product_label_vi("T99") is None
