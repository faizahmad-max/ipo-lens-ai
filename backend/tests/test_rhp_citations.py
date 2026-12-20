from __future__ import annotations

from app.services.rhp_service import answer_rhp_question, index_prospectus_document


def test_rhp_indexing_red_flags_and_page_citations(db_session):
    sample_text = (
        "OBJECTS OF THE OFFER\n"
        "The Company proposes to utilize Net Proceeds of INR 450 Crore towards capacity expansion "
        "and repayment of borrowings. Offer for sale comprises INR 200 Crore.\n"
        "\n---PAGE---\n"
        "RISK FACTORS\n"
        "Top three customers accounted for 72% of revenue from operations in FY25. "
        "Outstanding litigation includes two tax proceedings aggregating INR 18 Crore.\n"
    ).encode("utf-8")

    doc = index_prospectus_document(
        db=db_session,
        file_bytes=sample_text,
        filename="sample_rhp.txt",
        title="Sample RHP Test Doc",
        doc_type="RHP",
    )
    assert doc.page_count == 2
    assert len(doc.extracted_summary["detected_red_flags"]) >= 2

    ans = answer_rhp_question(db_session, doc.id, "Why is the company raising money?")
    assert ans["answer_available"] is True
    assert any(c["page_number"] == 1 for c in ans["citations"])

    ans_missing = answer_rhp_question(db_session, doc.id, "What is the CEO's favorite cricket team?")
    assert ans_missing["answer_available"] is False
    assert ans_missing["citations"] == []
