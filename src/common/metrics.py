"""Score one contract against independently reviewed Gold and explicit matches."""
from collections import defaultdict
from statistics import mean


def ratio(a, b):
    return a / b if b else None


def evidence_positions(evidence, paragraphs):
    """Use Unicode code-point offsets. Repeated quotes require an explicit start."""
    positions = set()
    for cite in evidence:
        pid, quote = cite["paragraph_id"], cite["quote"]
        text = paragraphs[pid]
        if not quote:
            raise ValueError(f"Empty quote in paragraph {pid}")
        start = cite.get("start")
        if start is None:
            start = text.find(quote)
            if start < 0 or text.find(quote, start + 1) >= 0:
                raise ValueError(f"Missing or ambiguous quote in paragraph {pid}; supply start")
        if type(start) is not int or start < 0 or not text.startswith(quote, start):
            raise ValueError(f"Invalid evidence offset in paragraph {pid}")
        positions.update((pid, offset) for offset in range(start, start + len(quote)))
    return positions


def indexed(rows, key):
    result = {r[key]: r for r in rows}
    if len(result) != len(rows):
        raise ValueError(f"Duplicate {key}")
    return result


def score_contract(report, gold, alignment, paragraphs):
    """Alignment pairs express human-reviewed semantic equivalence, including duplicates."""
    cid = report["contract_id"]
    if cid != gold["contract_id"] or cid != alignment["contract_id"]:
        raise ValueError("Contract IDs do not agree")
    predicted = indexed([r for r in report["findings"] if r["status"] == "risk_detected"], "finding_id")
    reference = indexed(gold["risks"], "gold_id")
    by_gold, by_prediction = defaultdict(set), defaultdict(set)
    for pred_id, gold_id in alignment["pairs"]:
        if pred_id not in predicted or gold_id not in reference or gold_id in by_prediction[pred_id]:
            raise ValueError("Invalid or repeated reviewed alignment")
        by_gold[gold_id].add(pred_id)
        by_prediction[pred_id].add(gold_id)

    # Maximum one-to-one matching prevents duplicated or over-merged findings
    # from inflating detection scores. Stable ID order resolves matching ties.
    owner = {}
    def assign(gold_id, visited):
        for pred_id in sorted(by_gold[gold_id] - visited):
            if pred_id in visited:
                continue
            visited.add(pred_id)
            if pred_id not in owner or assign(owner[pred_id], visited):
                owner[pred_id] = gold_id
                return True
        return False

    for gold_id in sorted(reference):
        assign(gold_id, set())
    npred, ngold, tp = len(predicted), len(reference), len(owner)
    gold_spans = {k: evidence_positions(v["evidence"], paragraphs) for k, v in reference.items()}
    pred_spans = {k: evidence_positions(v["evidence"], paragraphs) for k, v in predicted.items()}
    overlap = sum(len(pred_spans[p] & gold_spans[g]) for p, g in owner.items())
    size = sum(map(len, gold_spans.values())) + sum(map(len, pred_spans.values()))
    multi = {g for g, span in gold_spans.items() if len({pid for pid, _ in span}) >= 2}
    retrieved = set()
    for p, g in owner.items():
        required = {pid for pid, _ in gold_spans[g]}
        supported = {pid for pid, _ in pred_spans[p] & gold_spans[g]}
        if g in multi and required <= supported:
            retrieved.add(g)
    return {
        "contract_id": cid, "tp": tp, "fp": npred - tp, "fn": ngold - tp,
        "precision": ratio(tp, npred), "recall": ratio(tp, ngold), "f1": ratio(2*tp, npred+ngold),
        "risk_coverage": ratio(sum(bool(by_gold[g]) for g in reference), ngold),
        "span_f1": ratio(2*overlap, size), "span_jaccard": ratio(overlap, size-overlap),
        "multi_paragraph_recall": ratio(len(retrieved), len(multi)),
        "duplicate_gold_rate": ratio(sum(len(by_gold[g]) > 1 for g in reference), ngold),
        "overmerge_rate": ratio(sum(len(by_prediction[p]) > 1 for p in predicted), npred),
        "conflict_rate": ratio(sum(bool(p["conflicts"]) for p in report["findings"]), len(report["findings"])),
    }


def macro_average(scores):
    """Undefined per-contract ratios are excluded; undefined across all returns null."""
    if not scores:
        raise ValueError("No contracts to aggregate")
    keys = [k for k in scores[0] if k not in {"contract_id", "tp", "fp", "fn"}]
    result = {}
    for key in keys:
        values = [s[key] for s in scores if s[key] is not None]
        result[key] = mean(values) if values else None
    return result
