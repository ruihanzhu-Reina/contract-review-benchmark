"""Execute a method's ordered tasks; each module owns its own validation rules."""
from collections import Counter

from .common.evidence_validator import validate_evidence
from .common.fusion import consolidate, propose
from .common.schemas import ANSWER, REPORT, validate


def checklist_tasks(rows, rules):
    for i in range(0, len(rules), 10):
        yield "checklist", {"paragraphs": rows, "rules": rules[i:i + 10]}


def findings(source, payload, answer):
    validate(ANSWER, answer)
    result = answer["findings"]
    if source == "checklist":
        expected = Counter(r["rule_id"] for r in payload["rules"])
        if Counter(r["rule_id"] for r in result) != expected:
            raise ValueError("Rule assessments missing, duplicated or out of batch")
    elif any(r["rule_id"] is not None or r["status"] not in {"risk_detected", "needs_external_verification"} for r in result):
        raise ValueError("Invalid autonomous assessment")
    validate_evidence(source, payload, result)
    return result


def review_contract(contract, tasks, ask, fuse, prompts):
    candidates = []
    for idx, (source, payload) in enumerate(tasks, 1):
        answer = ask(prompts["base"] + "\n" + prompts[source], payload, f"{contract}-{idx:03d}-{source}")
        for result in findings(source, payload, answer):
            candidates.append({**result, "source": source, "candidate_id": f"C{len(candidates)+1}"})
    proposal = propose(contract, candidates, ask, prompts["fusion"]) if fuse else {"merges": [], "conflicts": []}
    report = consolidate(candidates, proposal, contract)
    validate(REPORT, report)
    return report
