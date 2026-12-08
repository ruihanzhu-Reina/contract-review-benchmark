"""Load a frozen discovery/fusion report for a B-only pass."""
import json
from pathlib import Path

from .common.schemas import VERSIONED_REPORT, validate
from .manifest import digest


def load_replay(path, fingerprint, mode):
    path = Path(path).resolve()
    data = path.read_bytes()
    report = json.loads(data)
    validate(VERSIONED_REPORT, report)
    cid = report["contract_id"]
    checksum = digest(data)
    run = path.parent / "run.json"
    if run.is_file():
        meta = json.loads(run.read_bytes())
        if (meta["state"] != "complete" or meta["method"] not in ("optimized-v3", "v4")
                or meta["manifest_sha256"] != fingerprint or cid not in meta["contracts"]
                or path.name != f"{cid}-report.json"):
            raise ValueError("重放需要同版数据、已完成的 V3 或 V4 运行")
        prior_mode = meta.get("lookup_mode", "none")
        if report.get("lookup_mode", "none") != prior_mode:
            raise ValueError("原报告与运行记录的回查模式不一致")
    else:
        index = path.parent.parent / "manifest.json"
        if not index.is_file():
            raise ValueError("重放需要原运行的 run.json 或公开复跑归档的 manifest.json")
        entries = json.loads(index.read_bytes())
        if not isinstance(entries, list) or not any(
            row.get("contract") == cid and row.get("method") == "optimized-v3"
            and row.get("current", {}).get("manifest_sha256") == fingerprint
            and row.get("current", {}).get("sha256") == checksum for row in entries
        ):
            raise ValueError("原报告哈希或本地数据指纹与发布记录不一致")
        prior_mode = "none"
    if (prior_mode, mode) not in {("none", "a"), ("none", "b"), ("none", "ab"), ("a", "ab")}:
        raise ValueError("重放需要无回查底稿，或在 A 底稿上仅追加 B")
    return report, checksum
