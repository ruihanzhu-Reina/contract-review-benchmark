"""Archive one completed DeepSeek report for every contract and experiment method."""
import argparse
import json
import tempfile
from pathlib import Path

from src.common.schemas import REPORT, validate
from src.manifest import digest, load_files

METHODS = ("baseline-v1", "baseline-v2", "optimized-v3")
CONTRACTS = ("H1", "H2", "H3", "H4", "H5")


def archive_reports(data, runs, output):
    _, version = load_files(data)
    fingerprint = digest((data / "manifest.csv").read_bytes())
    reports = {}
    if output.exists():
        raise FileExistsError(f"Choose a new archive directory: {output}")
    for meta_path in sorted(runs.glob("*/*/run.json")):
        meta = json.loads(meta_path.read_bytes())
        method = meta.get("method")
        if (method not in METHODS or meta.get("state") != "complete"
                or meta.get("manifest_sha256") != fingerprint or meta.get("data_version") != version):
            continue
        for cid in meta["contracts"]:
            if cid not in CONTRACTS:
                continue
            if (method, cid) in reports:
                raise ValueError(f"Multiple completed runs for {method}/{cid}; select a single cohort")
            raw = (meta_path.parent / f"{cid}-report.json").read_bytes()
            report = json.loads(raw)
            validate(REPORT, report)
            if report["contract_id"] != cid:
                raise ValueError(f"Contract ID mismatch: {meta_path.parent}/{cid}-report.json")
            reports[method, cid] = (raw, meta, meta_path.parent.name)
    missing = [f"{m}/{c}" for m in METHODS for c in CONTRACTS if (m, c) not in reports]
    if missing:
        raise ValueError("Missing reports: " + ", ".join(missing))

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "reports"
        stage.mkdir()
        entries = []
        for method in METHODS:
            (stage / method).mkdir()
            for cid in CONTRACTS:
                raw, meta, run_id = reports[method, cid]
                path = Path(method) / f"{cid}-report.json"
                (stage / path).write_bytes(raw)
                entries.append({"contract": cid, "method": method, "file": path.as_posix(),
                                "sha256": digest(raw), "run_id": run_id, "code_commit": meta["code_commit"],
                                "model_requested": meta["config"]["model"], "prompt_sha256": meta["prompt_sha256"]})
        index = {"data_version": version, "manifest_sha256": fingerprint, "reports": entries}
        (stage / "manifest.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
        stage.rename(output)
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "runs", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    entries = archive_reports(args.data, args.runs, args.output)
    print(f"Archived {len(entries)} reports to {args.output.resolve()}")


if __name__ == "__main__":
    main()
