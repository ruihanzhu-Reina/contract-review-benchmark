"""Local plan by default. Live calls require --live and a DeepSeek API key."""
import argparse
import json
import os
import subprocess
import time
import uuid
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .dataset import digest, load_files, load_rules, paragraphs
from .review import BASE, FUSE, INSTRUCTIONS, consolidate, findings, plan


def encode(obj):
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(encode(obj))
    tmp.replace(path)


def complete(system, payload, config, key, folder, name):
    request = {**config, "messages": [{"role":"system","content":system},
                                      {"role":"user","content":encode(payload).decode("utf-8")}]}
    save(folder / f"{name}-request.json", request)
    req = Request("https://api.deepseek.com/chat/completions", data=encode(request),
                  headers={"Authorization": f"Bearer {key}", "Content-Type":"application/json"})
    for attempt in range(1, 4):
        start = time.monotonic()
        log = {"call":name, "attempt":attempt}
        try:
            with urlopen(req, timeout=120) as conn:
                body = json.load(conn)
            save(folder / f"{name}-{attempt}-response.json", body)
            log.update(usage=body.get("usage"), model=body.get("model"))
            choice = body["choices"][0]
            if choice["finish_reason"] != "stop":
                raise ValueError(f"Incomplete response: {choice['finish_reason']}")
            return json.loads(choice["message"]["content"])
        except (HTTPError, URLError, TimeoutError, ValueError, KeyError, IndexError) as err:
            log["error"] = str(err)
            if attempt == 3 or isinstance(err, HTTPError) and err.code not in {408,429,500,502,503,504}:
                raise
        finally:
            log["seconds"] = round(time.monotonic() - start, 3)
            with (folder / "calls.jsonl").open("ab") as stream:
                stream.write(encode(log) + b"\n")
        time.sleep(2 ** (attempt-1))


def review_contract(contract, tasks, ask, fuse):
    candidates = []
    for idx, (source, payload) in enumerate(tasks, 1):
        answer = ask(BASE + "\n" + INSTRUCTIONS[source], payload, f"{contract}-{idx:03d}-{source}")
        for result in findings(source, payload, answer):
            candidates.append({**result, "source":source, "candidate_id":f"C{len(candidates)+1}"})
    proposal = {"merges":[], "conflicts":[]}
    if fuse and len({c["source"] for c in candidates}) > 1:
        # Keep negative checklist decisions in scope for conflict detection.
        proposal = ask(FUSE, {"candidates": candidates}, f"{contract}-fusion")
    return consolidate(candidates, proposal, contract)


def run(method, paths):
    parser = argparse.ArgumentParser(description=method)
    parser.add_argument("--data", required=True, type=Path, help="Local dataset containing manifest.csv")
    parser.add_argument("--contract", help="Single contract ID, e.g. H1 (default: all)")
    parser.add_argument("--live", action="store_true", help="Send data to DeepSeek")
    parser.add_argument("--model", default=os.environ.get("DEEPSEEK_MODEL"))
    parser.add_argument("--temperature", type=float, default=0.0)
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
    tasks = {item:list(plan(paths, paragraphs(files[item]), rules)) for item in selected}
    counts = {item:dict(Counter(source for source, _ in steps)) for item, steps in tasks.items()}
    print(json.dumps({"method":method, "data_version":version, "rules":len(rules),
                      "discovery_calls":counts, "mode":"live" if args.live else "offline"}, ensure_ascii=False))
    if not args.live:
        return
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not args.model or not key:
        parser.error("Live runs require --model (or DEEPSEEK_MODEL) and DEEPSEEK_API_KEY")
    if not 0 <= args.temperature <= 2:
        parser.error("Temperature must be in [0,2]")
    folder = root.parent / "runs" / method / uuid.uuid4().hex
    folder.mkdir(parents=True)
    config = {"model":args.model, "temperature":args.temperature, "thinking":{"type":"disabled"},
              "max_tokens":8192, "response_format":{"type":"json_object"}}
    commit = subprocess.check_output(["git","-C", str(Path(__file__).resolve().parents[1]),
                                      "rev-parse","HEAD"], text=True).strip()
    meta = {"method":method, "code_commit":commit, "data_version":version, "contracts":selected,
            "manifest_sha256":digest((root/"manifest.csv").read_bytes()),
            "prompt_sha256":digest(encode([BASE, INSTRUCTIONS, FUSE])), "config":config}
    save(folder/"run.json", {**meta, "state":"running"})
    print(folder)
    try:
        for item, steps in tasks.items():
            def ask(system, payload, name):
                return complete(system, payload, config, key, folder, name)
            report = review_contract(item, steps, ask, len(paths) > 1)
            save(folder / f"{item}-report.json", report)
    except Exception as err:
        save(folder/"run.json", {**meta, "state":"failed", "error":str(err)})
        raise
    save(folder/"run.json", {**meta, "state":"complete"})
