"""Archive one completed DeepSeek report for every contract and experiment method."""
import argparse
import json
import shutil
import tempfile
from pathlib import Path

from src.common.rule_loader import read_csv
from src.manifest import digest

METHODS = ("baseline-v1", "baseline-v2", "optimized-v3")


def archive_reports(data, runs, output, lookup=None):
    methods = ("v4",) if lookup else METHODS
    manifest = data / "manifest.csv"
    contracts = [row["item_id"] for row in read_csv(manifest)
                 if Path(row["file_path"]).suffix.lower() == ".docx"]
    if not contracts:
        raise ValueError("No contracts in the dataset manifest")
    fingerprint = digest(manifest.read_bytes())
    reports = {}
    if output.exists():
        raise FileExistsError(f"Choose a new archive directory: {output}")
    for meta_path in sorted(runs.glob("*/*/run.json")):
        meta = json.loads(meta_path.read_bytes())
        method = meta.get("method")
        if (method not in methods or meta.get("state") != "complete"
                or (lookup and meta.get("lookup_mode") != lookup)
                or meta.get("manifest_sha256") != fingerprint):
            continue
        for cid in meta["contracts"]:
            if cid not in contracts:
                continue
            if (method, cid) in reports:
                raise ValueError(f"Multiple completed runs for {method}/{cid}; select a single cohort")
            reports[method, cid] = (meta_path.parent / f"{cid}-report.json", meta)
    missing = [f"{m}/{c}" for m in methods for c in contracts if (m, c) not in reports]
    if missing:
        raise ValueError("Missing reports: " + ", ".join(missing))

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "reports"
        stage.mkdir()
        entries = []
        for method in methods:
            (stage / method).mkdir()
            for cid in contracts:
                source, meta = reports[method, cid]
                path = Path(method) / f"{cid}-report.json"
                shutil.copyfile(source, stage / path)
                entries.append({"contract": cid, "method": method, "file": path.as_posix(),
                                "run_id": source.parent.name, "code_commit": meta["code_commit"],
                                "model_requested": meta["config"]["model"], "prompt_sha256": meta["prompt_sha256"]})
        index = {"manifest_sha256": fingerprint, "reports": entries}
        if lookup:
            index["lookup_mode"] = lookup
        (stage / "manifest.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
        stage.rename(output)
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "runs", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--lookup", choices=("none", "a", "b", "ab"), help="Archive one V4 cohort")
    args = parser.parse_args()
    entries = archive_reports(args.data, args.runs, args.output, args.lookup)
    print(f"Archived {len(entries)} reports to {args.output.resolve()}")


if __name__ == "__main__":
    main()
