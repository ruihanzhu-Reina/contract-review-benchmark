"""Verify the versioned local file manifest."""
import hashlib
from pathlib import Path

from .common.rule_loader import read_csv


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_files(root):
    root = Path(root).resolve()
    entries = read_csv(root / "manifest.csv")
    files = {}
    versions = set()
    for entry in entries:
        item = entry["item_id"]
        path = (root / entry["file_path"]).resolve()
        if not path.is_relative_to(root) or item in files:
            raise ValueError(f"Invalid manifest entry: {item}")
        if digest(path.read_bytes()) != entry["sha256"]:
            raise ValueError(f"Hash mismatch: {item}")
        files[item] = path
        versions.add(entry["data_version"])
    if len(versions) != 1 or not {"partnership", "normal"} <= files.keys():
        raise ValueError("Expected one dataset version and both rule lists")
    return files, versions.pop()
