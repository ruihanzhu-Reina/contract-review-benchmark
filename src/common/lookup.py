"""Bounded lexical retrieval and verification against text visible in this call."""

from .schemas import EVIDENCE, array, validate
from jsonschema import Draft202012Validator

CITATIONS = Draft202012Validator(array(EVIDENCE))
MAX_HITS = 4
MAX_CHECKS = 5


def retrieve(rows, terms, visible=()):
    """Rank literal phrases and show the matching passage, including its original offset."""
    if not isinstance(terms, list) or not 1 <= len(terms) <= 5:
        raise ValueError("检索词须为一至五个短语")
    if any(not isinstance(term, str) or not 1 <= len(term.strip()) <= 80 for term in terms):
        raise ValueError("检索词须为非空短语且不超过80字")
    terms = sorted({term.strip() for term in terms}, key=len, reverse=True)
    ranked = []
    for row in rows:
        if row.get("contents"):
            continue
        passage = row["text"]
        pid = row["paragraph_id"]
        # Mask only previously supplied spans, so another part of a long paragraph is searchable.
        masked = list(passage)
        for part in visible:
            if part["paragraph_id"] == pid:
                start = part.get("start", 0)
                masked[start:start + len(part["text"])] = " " * len(part["text"])
        searchable = "".join(masked)
        hits = [(term, searchable.find(term)) for term in terms if term in searchable]
        if hits:
            score = sum(len(term) for term, _ in hits)
            start = max(0, hits[0][1] - 200)
            ranked.append((-score, pid, {"paragraph_id": pid, "start": start, "text": passage[start:start+800]}))
    return [item for _, _, item in sorted(ranked, key=lambda x: x[:2])[:MAX_HITS]]


def checked_resolution(value, visible):
    if not isinstance(value, dict) or value.get("status") not in ("answered", "unresolved"):
        raise ValueError("核验状态无效")
    answer = value.get("answer")
    evidence = value.get("evidence")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("核验结论为空")
    validate(CITATIONS, evidence)
    if value["status"] == "answered" and not evidence:
        raise ValueError("已答结论需要原文引文")
    for cite in evidence:
        if not any(row["paragraph_id"] == cite["paragraph_id"] and cite["quote"] in row["text"] for row in visible):
            raise ValueError("核验引文不在本次提供的原文中")
    return {"status": value["status"], "answer": answer, "evidence": evidence}


def references_read(rows):
    return [{"paragraph_id": r["paragraph_id"], "start": r.get("start", 0),
             "end": r.get("start", 0) + len(r["text"])} for r in rows]


def unanswered(reason):
    return {"status": "unresolved", "answer": reason, "evidence": []}
