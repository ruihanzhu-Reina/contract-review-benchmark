"""From the repository root: python -m scripts.evaluate --help."""
import argparse
import json
from pathlib import Path

from src.common.metrics import indexed, macro_average, score_contract
from src.common.parser import paragraphs
from src.common.schemas import REPORT, validate
from src.manifest import load_files


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main():
    parser = argparse.ArgumentParser(description="Score reports using independent Gold and reviewed ID matches")
    for option in ("data", "run", "gold", "alignment"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    files, version = load_files(args.data)
    meta = read(args.run / "run.json")
    from hashlib import sha256
    fingerprint = sha256((args.data / "manifest.csv").read_bytes()).hexdigest()
    if meta["state"] != "complete" or meta["data_version"] != version or meta["manifest_sha256"] != fingerprint:
        parser.error("Completed run and matching dataset required")
    gold = indexed(read(args.gold), "contract_id")
    matches = indexed(read(args.alignment), "contract_id")
    scores = []
    for cid in meta["contracts"]:
        report = read(args.run / f"{cid}-report.json")
        validate(REPORT, report)
        rows = {r["paragraph_id"]: r["text"] for r in paragraphs(files[cid])}
        scores.append(score_contract(report, gold[cid], matches[cid], rows))
    print(json.dumps({"per_contract":scores, "macro":macro_average(scores)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
