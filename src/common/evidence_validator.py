"""Validate exact quotations within the part of the contract visible to this call."""
from .schemas import QUESTION, validate


def validate_evidence(source, payload, assessments):
    target = payload["paragraphs"]
    available = target + payload.get("context", [])
    for assessment in assessments:
        evidence = assessment["evidence"]
        if assessment["status"] == "risk_detected" and assessment["basis"] == "text" and not evidence:
            raise ValueError("Text-based risk requires a citation")
        for cite in evidence:
            if not any(r["paragraph_id"] == cite["paragraph_id"] and cite["quote"] in r["text"] for r in available):
                raise ValueError("Unverifiable paragraph citation")
        if source == "local":
            if assessment.get("scope") != "target_clause":
                raise ValueError("Local assertions must be confined to the target clause")
            if not any(e["paragraph_id"] == r["paragraph_id"] and e["quote"] in r["text"]
                       for e in evidence for r in target):
                raise ValueError("Local findings require a quotation from the target")


def full_review_questions(payload, answer):
    items = answer.get("full_review_questions", []) if isinstance(answer, dict) else None
    if not isinstance(items, list):
        raise ValueError("Expected an array of full-contract questions")
    for item in items:
        validate(QUESTION, item)
        if not any(r["paragraph_id"] == item["paragraph_id"] and item["quote"] in r["text"]
                   for r in payload["paragraphs"]):
            raise ValueError("Question does not cite its target")
    return items
