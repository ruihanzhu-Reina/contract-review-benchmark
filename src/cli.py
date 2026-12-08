"""CLI and run lifecycle. Method modules supply the ordered task generator."""
import argparse
import json
import os
import subprocess
import uuid
from collections import Counter
from pathlib import Path

from .common.llm_client import complete
from .common.logger import encode, save
from .common.parser import paragraphs
from .common.rule_loader import load_rules
from .judge_run import capture_contract
from .manifest import digest, load_files
from .workflow import review_contract
from .rechecks import final_checks
from .replay import load_replay
from .common.schemas import VERSIONED_REPORT, validate


def load_prompts(root):
    return {p.stem: p.read_text(encoding="utf-8").rstrip("\n") for p in (root / "prompts").glob("*.txt")}


def run(method, plan, fuse):
    root_dir = Path(__file__).resolve().parents[1]
    defaults = json.loads((root_dir / "configs/deepseek.json").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=method)
    parser.add_argument("--data", required=True, type=Path, help="Local dataset containing manifest.csv")
    parser.add_argument("--contract", help="Single contract ID, e.g. H1 (default: all)")
    parser.add_argument("--lookup", choices=("none", "a", "b", "ab"), default="ab",
                        help="A: local lookup; B: verification before publication (default: ab)")
    parser.add_argument("--replay-report", type=Path, help="Reuse a compatible V3 or V4 source report")
    parser.add_argument("--live", action="store_true", help="Send data to DeepSeek")
    parser.add_argument("--model", default=os.environ.get("DEEPSEEK_MODEL"))
    parser.add_argument("--temperature", type=float, default=defaults['temperature'])
    parser.add_argument("--save-reports", "--for-judge", dest="for_judge", action="store_true",
                        help="Save each contract report, including unverified model output")
    args = parser.parse_args()
    root = args.data.resolve()
    files, version = load_files(root)
    rules = load_rules(files)
    selected = [k for k in files if files[k].suffix.lower() == ".docx"]
    if args.contract:
        if args.contract not in selected:
            parser.error("Unknown contract ID")
        selected = [args.contract]
    if not selected:
        parser.error("No contracts found")
    fingerprint = digest((root / "manifest.csv").read_bytes())
    frozen, checksum = None, None
    if args.replay_report:
        frozen, checksum = load_replay(args.replay_report, fingerprint, args.lookup)
        if frozen["contract_id"] not in selected:
            parser.error("Replay report does not match the selected contract")
        selected = [frozen["contract_id"]]
    documents = {item: paragraphs(files[item]) for item in selected}
    redo_local = frozen is not None and "a" in args.lookup and frozen.get("lookup_mode", "none") == "none"
    tasks = {item: list(plan(rows, rules)) if frozen is None or redo_local else []
             for item, rows in documents.items()}
    counts = {item: dict(Counter(source for source, _ in steps if not redo_local or source == "local"))
              for item, steps in tasks.items()}
    local_targets = {
        item: [{"targets": payload["targets"],
                "context_ids": [row["paragraph_id"] for row in payload["context"]],
                "unresolved_references": payload["unresolved_references"]}
               for source, payload in steps if source == "local"]
        for item, steps in tasks.items()
    }
    print(json.dumps({"method":method, "data_version":version, "rules":len(rules),
                      "discovery_calls":counts, "local_tasks":local_targets, "lookup_mode": args.lookup,
                      "replay_sha256": checksum,
                      "mode":"live" if args.live else "offline"}, ensure_ascii=False))
    if not args.live:
        return
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not args.model or not key:
        parser.error("Live runs require --model (or DEEPSEEK_MODEL) and DEEPSEEK_API_KEY")
    if not 0 <= args.temperature <= 2:
        parser.error("Temperature must be in [0,2]")
    folder = root.parent / "runs" / method / uuid.uuid4().hex
    folder.mkdir(parents=True)
    prompts = load_prompts(root_dir)
    config = {**defaults, "model": args.model, "temperature": args.temperature}
    commit = subprocess.check_output(["git","-C", str(root_dir),
                                      "rev-parse","HEAD"], text=True).strip()
    meta = {"evaluation_capture": args.for_judge, "method":method, "code_commit":commit, "data_version":version, "contracts":selected,
            "manifest_sha256":fingerprint, "lookup_mode":args.lookup, "replay_sha256":checksum,
            "prompt_sha256":digest(encode(dict(sorted(prompts.items())))), "config":config}
    save(folder/"run.json", {**meta, "state":"running"})
    print(folder)
    try:
        for item, steps in tasks.items():
            def ask(system, payload, name):
                return complete(system, payload, config, key, folder, name)
            reviewer = capture_contract if args.for_judge else review_contract
            if frozen is None or redo_local:
                report = reviewer(item, steps, ask, fuse, prompts, lookup=args.lookup, frozen=frozen)
                if redo_local:
                    report["replay_sha256"] = checksum
            else:
                report = frozen
                report["final_verifications"] = final_checks(report, documents[item], ask, prompts)
                report.update(lookup_mode=args.lookup, replay_sha256=checksum)
                validate(VERSIONED_REPORT, report)
            save(folder / f"{item}-report.json", report)
    except Exception as err:
        save(folder/"run.json", {**meta, "state":"failed", "error":str(err)})
        raise
    save(folder/"run.json", {**meta, "state":"complete"})
