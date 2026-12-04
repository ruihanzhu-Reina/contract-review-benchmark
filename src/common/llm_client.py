"""DeepSeek JSON completions. Authentication is confined to the HTTP header."""
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .logger import encode, log_attempt, save


def complete(system, payload, config, key, folder, name):
    request = {**config, "messages": [
        {"role": "system", "content": system},
        {"role": "user", "content": encode(payload).decode("utf-8")},
    ]}
    save(folder / f"{name}-request.json", request)
    req = Request("https://api.deepseek.com/chat/completions", data=encode(request),
                  headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    for attempt in range(1, 4):
        try:
            with log_attempt(folder, name, attempt) as log:
                with urlopen(req, timeout=120) as conn:
                    body = json.load(conn)
                save(folder / f"{name}-{attempt}-response.json", body)
                log.update(usage=body.get("usage"), model=body.get("model"))
                choice = body["choices"][0]
                if choice["finish_reason"] != "stop":
                    raise ValueError(f"Incomplete response: {choice['finish_reason']}")
                return json.loads(choice["message"]["content"])
        except (HTTPError, URLError, TimeoutError, ValueError, KeyError, IndexError) as err:
            if attempt == 3 or isinstance(err, HTTPError) and err.code not in {408, 429, 500, 502, 503, 504}:
                raise
            time.sleep(2 ** (attempt - 1))
