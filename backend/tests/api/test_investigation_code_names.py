"""A provider or channel code in the AI's stored text is served as its name; the store is not
changed and nothing else in the text moves."""

from copy import deepcopy

from mra.api.investigations import _result

STORED = {
    "primary_cause": "COD_NOT_REMITTED",
    "confidence": "HIGH",
    "explanation": {
        "en": "Carrier JNT has not paid {{SHP-000003.cod_amount_vnd}}.",
        "vi": "Hãng JNT chưa chuyển {{SHP-000003.cod_amount_vnd}}; kênh TIKTOK.",
    },
    "hypotheses": [
        {
            "cause": "COD_NOT_REMITTED",
            "status": "SUPPORTED",
            "statement": {"en": "Ask GHTK.", "vi": "Hỏi GHTK, không phải GHTKX."},
            "evidence_for": [],
            "evidence_against": [],
        }
    ],
    "conclusion_under_all_hypotheses": None,
}


def test_codes_in_the_ai_text_are_served_as_names_and_the_store_is_untouched() -> None:
    stored = deepcopy(STORED)
    result = _result(stored)
    assert result.explanation is not None
    assert (
        result.explanation.vi
        == "Hãng J&T Express chưa chuyển {{SHP-000003.cod_amount_vnd}}; kênh TikTok Shop."
    )
    assert (
        result.explanation.en == "Carrier J&T Express has not paid {{SHP-000003.cod_amount_vnd}}."
    )
    assert result.hypotheses[0].statement.vi == "Hỏi Giao Hàng Tiết Kiệm, không phải GHTKX."
    assert result.hypotheses[0].statement.en == "Ask Giao Hàng Tiết Kiệm."
    assert stored == STORED
