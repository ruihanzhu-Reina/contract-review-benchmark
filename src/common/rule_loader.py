"""Read CSV records and assign source-qualified rule IDs."""
import csv


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, strict=True))


def load_rules(files):
    rules = []
    for source in ("partnership", "normal"):
        seen = set()
        for row in read_csv(files[source]):
            rid = f"{source}-{int(row['序号']):03d}"
            if rid in seen or not row["风险点的名称"].strip() or None in row:
                raise ValueError(f"Invalid rule: {rid}")
            seen.add(rid)
            rules.append({"rule_id": rid, "source": source, "fields": row})
        if not seen:
            raise ValueError(f"Empty risk list: {source}")
    return rules
