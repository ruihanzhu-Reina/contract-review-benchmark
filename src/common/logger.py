"""Persist run files and time each API attempt, including failures."""
import json
import time
from contextlib import contextmanager


def encode(obj):
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(encode(obj))
    tmp.replace(path)


@contextmanager
def log_attempt(folder, name, attempt):
    start = time.monotonic()
    record = {"call": name, "attempt": attempt}
    try:
        yield record
    except Exception as err:
        record["error"] = str(err)
        raise
    finally:
        record["seconds"] = round(time.monotonic() - start, 3)
        with (folder / "calls.jsonl").open("ab") as stream:
            stream.write(encode(record) + b"\n")
