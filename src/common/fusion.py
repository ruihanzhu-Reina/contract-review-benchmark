"""Build fusion proposals and retain all source assessments."""
def propose(contract, candidates, ask, prompt):
    if len({c["source"] for c in candidates}) < 2:
        return {"merges": [], "conflicts": []}
    return ask(prompt, {"candidates": candidates}, f"{contract}-fusion")


def consolidate(candidates, proposal, contract_id):
    lookup = {r["candidate_id"]: r for r in candidates}
    merged = set()
    groups = []
    for field in ("merges", "conflicts"):
        if not isinstance(proposal[field], list):
            raise ValueError(f"Expected {field} array")
        for ids in proposal[field]:
            if not isinstance(ids, list) or len(set(ids)) < 2 or len(ids) != len(set(ids)) or not set(ids) <= lookup.keys():
                raise ValueError("Invalid fusion references")
            if field == "merges":
                if merged.intersection(ids) or len({lookup[i]["status"] for i in ids}) != 1:
                    raise ValueError("Overlapping merge or status conflict")
                merged.update(ids)
                groups.append(ids)
    groups.extend([i] for i in lookup if i not in merged)
    reports = []
    for ids in sorted(groups, key=lambda group: min(int(i[1:]) for i in group)):
        members = [lookup[i] for i in ids]
        first = members[0]
        if first["status"] in {"not_detected", "not_applicable"}:
            continue
        evidence = []
        for member in members:
            for pair in member["evidence"]:
                if pair not in evidence:
                    evidence.append(pair)
        reports.append({**first, "contract_id": contract_id, "finding_id": f"{contract_id}-R{len(reports)+1:03d}",
                        "source": sorted({m["source"] for m in members}), "evidence": evidence,
                        "rule_ids": sorted({m["rule_id"] for m in members if m["rule_id"]}),
                        "candidate_ids": ids, "conflicts": [g for g in proposal["conflicts"] if set(g).intersection(ids)]})
    return {"contract_id": contract_id, "findings": reports, "conflicts": proposal["conflicts"], "assessments": candidates}
