"""Verify citation location and exact text in the input for this call."""


def validate_evidence(source, payload, assessments):
    target = {p["paragraph_id"]: p["text"] for p in payload["paragraphs"]}
    available = {p["paragraph_id"]: p["text"] for p in payload.get("context", [])}
    available.update(target)
    for assessment in assessments:
        evidence = assessment["evidence"]
        if assessment["status"] == "risk_detected" and assessment["basis"] == "text" and not evidence:
            raise ValueError("Text-based risk requires a citation")
        for cite in evidence:
            pid = cite["paragraph_id"]
            if type(pid) is not int or pid not in available or cite["quote"] not in available[pid]:
                raise ValueError("Unverifiable paragraph citation")
        if source == "local" and evidence and not any(e["paragraph_id"] in target for e in evidence):
            raise ValueError("Local finding cites only neighboring context")
