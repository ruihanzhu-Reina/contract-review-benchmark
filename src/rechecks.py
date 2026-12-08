"""Apply the two independent V4 checks without sharing discovery outputs between routes."""
from .common.lookup import (MAX_CHECKS, checked_resolution, references_read, retrieve,
                            unanswered)


def finish_local(payload, draft, questions, rows, ask, prompts, call, validate_findings):
    """Read at most four new passages per question, then finalize this packet once."""
    visible = payload["paragraphs"] + payload.get("context", [])
    extra, trace = {}, []
    for question in questions:
        terms = question.get("keywords")
        try:
            hits = retrieve(rows, terms, visible)
            reason = "未找到额外匹配段落"
        except ValueError as exc:
            hits, reason = [], str(exc)
        for hit in hits:
            extra[hit["paragraph_id"], hit["start"]] = hit
        trace.append({"call": call, "question": question, "read": references_read(hits),
                      "resolution": unanswered(reason)})
    if not extra:
        return draft, questions, trace

    packet = {**payload, "context": [*payload.get("context", []), *extra.values()]}
    try:
        answer = ask(prompts["base"] + "\n" + prompts["local"] + "\n" + prompts["local_finalize"],
                     {**packet, "draft": draft, "questions": questions}, call + "-finalize")
        resolutions = answer.get("resolutions") if isinstance(answer, dict) else None
        if not isinstance(resolutions, list) or len(resolutions) != len(questions):
            raise ValueError("每个原问题须恰有一个核验结果")
        results = [checked_resolution(r, visible + list(extra.values())) for r in resolutions]
        revised = validate_findings("local", packet, answer)
    except ValueError as exc:
        for record in trace:
            record["resolution"] = unanswered(str(exc))
        return draft, questions, trace
    remaining = []
    for record, result in zip(trace, results):
        record["resolution"] = result
        if result["status"] == "unresolved":
            remaining.append(record["question"])
    return revised, remaining, trace


def check_scope(check, candidates, conflicts, questions):
    if not isinstance(check, dict):
        raise ValueError("复核请求须为对象")
    kind, index, ids = check.get("kind"), check.get("index"), check.get("members")
    if not isinstance(ids, list) or any(not isinstance(cid, str) or cid not in candidates for cid in ids):
        raise ValueError("复核请求引用了未知候选")
    if not all(isinstance(check.get(k), str) and check[k].strip() for k in ("question", "reason")):
        raise ValueError("复核须说明问题和原因")
    cites = [e for cid in ids for e in candidates[cid]["evidence"]]
    question = None
    if kind == "question":
        if type(index) is not int or not 1 <= index <= len(questions):
            raise ValueError("问题序号无效")
        question = questions[index-1]
        if question["answers"] or question.get("verification", {}).get("status") == "answered":
            raise ValueError("已有候选答案")
        cites.append(question)
        key = (kind, index)
    elif kind == "conflict":
        if not any(set(ids) == set(c["members"]) for c in conflicts):
            raise ValueError("未登记该候选冲突")
        key = (kind, tuple(sorted(ids)))
    elif kind == "cross_clause" and len({c["paragraph_id"] for c in cites}) >= 2:
        key = (kind, tuple(sorted(ids)), check["question"].strip())
    else:
        raise ValueError("缺少跨条款依据或复核类型无效")
    return key, ids, question, cites


def apply_updates(raw, result, related, findings, ids):
    updates = raw.get("finding_updates", [])
    if not isinstance(updates, list) or (updates and result["status"] != "answered"):
        raise ValueError("修订发现需要已核答案")
    touched = set()
    for update in updates:
        fid = update.get("finding_id") if isinstance(update, dict) else None
        if not isinstance(fid, str) or fid not in related or fid in touched or not set(related[fid]["candidate_ids"]) <= set(ids):
            raise ValueError("修订须覆盖相关发现的全部成员且不得重复")
        touched.add(fid)
        if update.get("action") == "revise":
            if not all(isinstance(update.get(k), str) and update[k].strip() for k in ("reasoning", "suggestion")):
                raise ValueError("修订须给出理由和建议")
        elif update.get("action") != "withdraw":
            raise ValueError("修订动作无效")
    # Validate the whole decision before changing any finding.
    for update in updates:
        fid = update["finding_id"]
        finding = findings[fid]
        if update["action"] == "withdraw":
            del findings[fid]
        else:
            finding.update(reasoning=update["reasoning"], suggestion=update["suggestion"])
            for evidence in result["evidence"]:
                if evidence not in finding["evidence"]:
                    finding["evidence"].append(evidence)
    return updates


def final_checks(report, rows, ask, prompts):
    """First compare existing evidence. Only a selected, well-formed search reads more text."""
    questions = report["full_review_questions"]
    candidates = {c["candidate_id"]: c for c in report["assessments"]}
    findings = {f["finding_id"]: f for f in report["findings"]}
    conflicts = report["conflict_decisions"]
    trace = []
    if not (findings or conflicts or questions):
        return trace
    contract = report["contract_id"]
    summaries = [{"finding_id": fid, "members": f["candidate_ids"], "risk_name": f["risk_name"]}
                 for fid, f in findings.items()]
    prompt = prompts["final_checks"]
    try:
        reply = ask(prompt, {"candidates": list(candidates.values()), "findings": summaries,
                             "conflicts": conflicts, "questions": questions,
                             "local_verifications": report.get("local_verifications", [])}, contract + "-B-select")
        checks = reply.get("checks") if isinstance(reply, dict) else None
        if not isinstance(checks, list):
            raise ValueError("定稿复核回复缺少 checks 数组")
    except ValueError as exc:
        return [{"resolution": unanswered(str(exc))}]

    seen = set()
    for i, check in enumerate(checks[:MAX_CHECKS], 1):
        audit = {"request": check, "read": []}
        trace.append(audit)
        try:
            key, ids, question, cites = check_scope(check, candidates, conflicts, questions)
            local_checks = report.get("local_verifications", [])
            origins = check.get("local_ids", [])
            if not isinstance(origins, list) or any(type(n) is not int or not 1 <= n <= len(local_checks) for n in origins):
                raise ValueError("局部核验编号无效")
            for n in origins:
                cites.extend(local_checks[n-1]["resolution"]["evidence"])
            if key in seen:
                raise ValueError("同一问题已处理")
            seen.add(key)
            existing = [{"paragraph_id": e["paragraph_id"], "text": e["quote"]} for e in cites]
            related = {fid: f for fid, f in findings.items() if set(ids).intersection(f["candidate_ids"])}
            if check.get("action") == "reuse":
                raw = check.get("resolution")
                visible = existing
            elif check.get("action") == "search":
                hits = retrieve(rows, check.get("keywords"))
                audit["read"] = references_read(hits)
                if not hits:
                    raw = unanswered("未找到匹配段落，保留未决")
                else:
                    raw = ask(prompt + "\n" + prompts["verify"],
                              {"question": check["question"], "original_question": question,
                               "existing_evidence": existing, "paragraphs": hits,
                               "related_findings": list(related.values())}, f"{contract}-B-{i:03d}")
                visible = existing + hits
            else:
                raise ValueError("复核动作无效")
            result = checked_resolution(raw, visible)
            updates = apply_updates(raw, result, related, findings, ids)
            audit.update(resolution=result, finding_updates=updates)
            for fid in related:
                if fid in findings:
                    findings[fid].setdefault("verification_ids", []).append(i)
            if question is not None:
                question["verification"] = result
        except ValueError as exc:
            audit["resolution"] = unanswered(str(exc))
    report["findings"] = list(findings.values())
    return trace
