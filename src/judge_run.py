"""Archive first-pass model answers for qualitative review, including validation failures."""
from .common.evidence_validator import validate_evidence
from .common.fusion import consolidate, propose
from .common.schemas import ANSWER, REPORT, validate
from .workflow import findings


def capture_contract(contract, tasks, ask, fuse, prompts):
    candidates = []
    issues = []
    unformatted = []
    for index, (source, payload) in enumerate(tasks, 1):
        call = f"{contract}-{index:03d}-{source}"
        answer = ask(prompts["base"] + "\n" + prompts[source], payload, call)
        try:
            findings(source, payload, answer)
        except (ValueError, KeyError, TypeError) as error:
            issues.append({"call": call, "message": str(error)})
        rows = answer.get("findings") if isinstance(answer, dict) else None
        if not isinstance(rows, list):
            unformatted.append({"call": call, "answer": answer})
            continue
        for row in rows:
            try:
                validate(ANSWER, {"findings": [row]})
            except ValueError as error:
                unformatted.append({"call": call, "answer": row, "message": str(error)})
                continue
            candidate = {**row, "source": source, "candidate_id": f"C{len(candidates) + 1}"}
            try:
                validate_evidence(source, payload, [row])
            except ValueError as error:
                issues.append({"call": call, "candidate_id": candidate["candidate_id"], "message": str(error)})
            candidates.append(candidate)
    empty = {"merges": [], "conflicts": []}
    proposal = propose(contract, candidates, ask, prompts["fusion"]) if fuse else empty
    try:
        report = consolidate(candidates, proposal, contract)
    except (ValueError, TypeError, KeyError, IndexError) as error:
        issues.append({"call": f"{contract}-fusion", "message": str(error),
                       "outcome": "invalid proposal; candidates preserved individually", "proposal": proposal})
        report = consolidate(candidates, empty, contract)
    validate(REPORT, report)
    return {**report, "validation_issues": issues, "unformatted_answers": unformatted}
