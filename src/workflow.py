"""Run strict review and model-answer capture through the same assessment pipeline."""
from collections import Counter
from json import JSONDecodeError

from .common.evidence_validator import full_review_questions, validate_evidence
from .common.fusion import comparison_pairs, consolidate, propose
from .common.parser import reference_targets
from .common.schemas import ANSWER, VERSIONED_REPORT, validate
from .rechecks import final_checks, finish_local


def checklist_tasks(rows, rules):
    for i in range(0, len(rules), 10):
        yield "checklist", {"paragraphs": rows, "rules": rules[i:i + 10]}


def findings(source, payload, answer, issues=None):
    """Validate each row once. Capture mode records rejected rows and preserves the raw call."""
    def reject(message):
        if issues is None:
            raise ValueError(message)
        issues.append(message)

    rows = answer.get("findings") if isinstance(answer, dict) else None
    if not isinstance(rows, list):
        reject("Expected an object with a findings array")
        return []
    expected = {r["rule_id"] for r in payload.get("rules", [])}
    counts = Counter(r["rule_id"] for r in rows if isinstance(r, dict) and isinstance(r.get("rule_id"), str))
    if source == "checklist" and set(counts) != expected:
        reject(f"Checklist coverage mismatch: missing={sorted(expected - counts.keys())}, unknown={sorted(counts.keys() - expected)}")
    accepted = []
    for pos, row in enumerate(rows, 1):
        try:
            validate(ANSWER, {"findings": [row]})
            if source == "checklist":
                if row["rule_id"] not in expected or counts[row["rule_id"]] != 1:
                    raise ValueError("Rule must belong to this batch and have one answer")
            elif row["rule_id"] is not None or row["status"] not in {"risk_detected", "needs_external_verification"}:
                raise ValueError("Invalid autonomous assessment")
            validate_evidence(source, payload, [row])
        except ValueError as exc:
            reject(f"Row {pos}: {exc}")
            continue
        accepted.append(row)
    return accepted


def review_contract(contract, tasks, ask, fuse, prompts, *, archive=False, lookup="none", frozen=None):
    candidates, questions, issues, unformatted = [], [], [], []
    if frozen is not None:
        candidates = [c for c in frozen["assessments"] if c["source"] in ("checklist", "full")]
        if any(c["candidate_id"] != f"C{i}" for i, c in enumerate(candidates, 1)):
            raise ValueError("冻结的清单与全文候选编号不连续")
        for field, target in (("validation_issues", issues), ("unformatted_answers", unformatted)):
            target.extend(x for x in frozen.get(field, []) if x["call"].endswith(("-checklist", "-full")))
    rows, local_trace = [], []
    references = {}
    for idx, (source, payload) in enumerate(tasks, 1):
        if source == "full":
            rows = payload["paragraphs"]
            references = reference_targets(rows)
        if frozen is not None and source in ("checklist", "full"):
            continue
        call = f"{contract}-{idx:03d}-{source}"
        prompt = prompts["base"] + "\n" + prompts[source]
        if source == "local" and "a" in lookup:
            prompt += "\n" + prompts["local_a"]
        answer = ask(prompt, payload, call)
        problems = [] if archive else None
        accepted = findings(source, payload, answer, problems)
        if source == "local":
            try:
                pending = full_review_questions(payload, answer)
                if "a" in lookup and pending:
                    accepted, pending, trace = finish_local(
                        payload, accepted, pending, rows, ask, prompts, call, findings)
                    local_trace.extend(trace)
                questions.extend(pending)
            except ValueError as exc:
                if not archive:
                    raise
                problems.append(str(exc))
        for row in accepted:
            candidates.append({**row, "candidate_id": f"C{len(candidates)+1}", "source": source})
        if problems:
            issues.append({"call": call, "messages": problems})
            unformatted.append({"call": call, "answer": answer})

    pairs = comparison_pairs(candidates, references) if fuse else []
    try:
        proposal = propose(contract, candidates, ask, prompts["fusion"], pairs, questions)
    except JSONDecodeError as exc:
        proposal = {"invalid_json": exc.doc}
    report = consolidate(candidates, proposal, contract, pairs, questions)
    report.update(lookup_mode=lookup, local_verifications=local_trace)
    if "b" in lookup:
        report["final_verifications"] = final_checks(report, rows, ask, prompts)
    if archive:
        report.update(validation_issues=issues, unformatted_answers=unformatted)
    validate(VERSIONED_REPORT, report)
    return report
