"""Compare related assessments and apply independent, evidence-backed decisions."""
from collections import Counter, defaultdict
from itertools import combinations

from .schemas import DECISION, QUESTION_LINK, validate

ACTIONABLE = {"risk_detected", "needs_external_verification"}


def comparison_pairs(candidates, references):
    """Location is a discovery hint. Negative answers need a shared issue as well."""
    by_key = defaultdict(list)
    cited = defaultdict(set)
    for row in candidates:
        cid = row["candidate_id"]
        subject = "".join(row["subject"].split()).casefold()
        for field in ("obligation", "risk_name"):
            value = "".join(row[field].split()).casefold()
            by_key[(field, subject, value)].append(cid)
        if row["rule_id"]:
            by_key[("rule", row["rule_id"])].append(cid)
        if row["status"] in ACTIONABLE:
            by_key[("topic", subject, row["risk_category"].strip())].append(cid)
            positions = {e["paragraph_id"] for e in row["evidence"]}
            for pid in positions:
                by_key[("paragraph", pid)].append(cid)
                cited[pid].add(cid)
    pairs = {tuple(sorted(pair)) for ids in by_key.values() for pair in combinations(ids, 2)}
    for origin, destinations in references.items():
        for dest in destinations:
            pairs.update(tuple(sorted((a, b))) for a in cited[origin] for b in cited[dest] if a != b)
    positive = {r["candidate_id"] for r in candidates if r["status"] in ACTIONABLE}
    return sorted(pair for pair in pairs if positive.intersection(pair))


def propose(contract, candidates, ask, prompt, pairs, questions):
    evidence_ids = {r["candidate_id"] for r in candidates
                    if r["source"] in {"full", "checklist"} and r["evidence"]} if questions else set()
    if not pairs and not evidence_ids:
        return {"merges": [], "conflicts": []}
    ids = {cid for pair in pairs for cid in pair}
    payload = {"candidates": [r for r in candidates if r["candidate_id"] in ids or r["candidate_id"] in evidence_ids],
               "comparison_pairs": pairs}
    if evidence_ids:
        payload.update(full_review_questions=questions, full_evidence_candidates=sorted(evidence_ids))
    return ask(prompt, payload, f"{contract}-fusion")


def group_errors(merge_ids, lookup):
    """Check all memberships before accepting any group; order cannot pick a winner."""
    uses = Counter(cid for ids in merge_ids for cid in set(ids))
    errors = []
    for ids in merge_ids:
        if len(set(ids)) != len(ids) or len(ids) < 2 or not set(ids) <= lookup.keys():
            errors.append("成员编号缺失、重复或不存在")
        elif any(uses[cid] > 1 for cid in ids):
            errors.append("同一成员被多个合并组占用")
        elif len({lookup[cid]["status"] for cid in ids}) != 1:
            errors.append("成员的判断状态不同")
        elif lookup[ids[0]]["status"] not in ACTIONABLE:
            errors.append("该组没有可报告的风险或外部核实事项")
        else:
            errors.append(None)
    return errors


def consolidate(candidates, proposal, contract_id, pairs, questions=()):
    lookup = {r["candidate_id"]: r for r in candidates}
    allowed = {frozenset(pair) for pair in pairs}
    issues, merges, conflicts = [], [], []
    usable = isinstance(proposal, dict) and all(isinstance(proposal.get(k), list) for k in ("merges", "conflicts"))
    if not usable:
        issues.append({"reason": "融合回复缺少有效的 merges 或 conflicts 数组", "proposal": proposal})
    else:
        entries = proposal["merges"]
        memberships = [e["members"] if isinstance(e, dict) and isinstance(e.get("members"), list)
                       and all(isinstance(i, str) for i in e["members"]) else [] for e in entries]
        errors = group_errors(memberships, lookup)
        for field in ("conflicts", "merges"):
            for index, entry in enumerate(proposal[field]):
                try:
                    validate(DECISION[field], entry)
                    ids = entry["members"]
                    if field == "merges" and errors[index]:
                        raise ValueError(errors[index])
                    if not all(frozenset(pair) in allowed for pair in combinations(ids, 2)):
                        raise ValueError("组内存在未获比较依据的成员对")
                    if field == "conflicts":
                        conflicts.append(entry)
                    else:
                        if entry["primary"] not in ids:
                            raise ValueError("主述必须来自本组")
                        if any(len(set(ids) & set(c["members"])) >= 2 for c in conflicts):
                            raise ValueError("同一对判断同时被列为冲突与合并")
                        merges.append(entry)
                except ValueError as exc:
                    issues.append({"field": field, "entry": entry, "reason": str(exc)})

    reviewed = [{**q, "answers": []} for q in questions]
    if usable and reviewed:
        answers = proposal.get("question_links", [])
        if not isinstance(answers, list):
            issues.append({"reason": "question_links 应为数组", "entry": answers})
        else:
            for answer in answers:
                try:
                    validate(QUESTION_LINK, answer)
                    candidate = lookup.get(answer["candidate_id"])
                    if answer["index"] > len(reviewed) or not candidate or not candidate["evidence"] or candidate["source"] == "local":
                        raise ValueError("全文问题须关联已核引文的全文或清单意见")
                    reviewed[answer["index"] - 1]["answers"].append(answer)
                except ValueError as exc:
                    issues.append({"reason": str(exc), "entry": answer})

    grouped = {cid for group in merges for cid in group["members"]}
    groups = merges + [{"primary": cid, "members": [cid], "reason": None} for cid, row in lookup.items()
                       if cid not in grouped and row["status"] in ACTIONABLE]
    findings = []
    for group in sorted(groups, key=lambda g: min(int(i[1:]) for i in g["members"])):
        members = [lookup[cid] for cid in group["members"]]
        primary = lookup[group["primary"]]
        evidence = {(e["paragraph_id"], e["quote"]) for m in members for e in m["evidence"]}
        severities = {m["severity"] for m in members}
        findings.append({**primary, "finding_id": f"{contract_id}-R{len(findings)+1:03d}",
                         "contract_id": contract_id, "candidate_ids": group["members"],
                         "merge_reason": group["reason"],
                         "severity": primary["severity"] if len(severities) == 1 else "unspecified",
                         "severity_disputed": len(severities) > 1,
                         "evidence": [{"paragraph_id": p, "quote": q} for p, q in sorted(evidence)],
                         "rule_ids": sorted({m["rule_id"] for m in members if m["rule_id"]}),
                         "source": sorted({m["source"] for m in members}),
                         "conflicts": [c["members"] for c in conflicts if set(c["members"]).intersection(group["members"])]})
    requested = bool(pairs or (questions and any(r["source"] != "local" and r["evidence"] for r in candidates)))
    state = "incomplete" if not usable else "partial" if issues else "complete" if requested else "not_required"
    return {"format_version": 2, "contract_id": contract_id, "assessments": candidates, "findings": findings,
            "conflicts": [c["members"] for c in conflicts], "conflict_decisions": conflicts,
            "fusion_status": state, "fusion_issues": issues, "full_review_questions": reviewed}
