"""Resolve organic results that came back as a Google /goto redirect with no link.

    CLORO_API_KEY=... python3 resolve.py

POST /v1/monitor/google/goto costs 0 credits for paying customers. Results are
cached in resolved.json (redirectLink -> destination), which analyze.py reads.
"""
import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / "resolved.json"


def resolve(goto):
    req = urllib.request.Request(
        "https://api.cloro.dev/v1/monitor/google/goto",
        data=json.dumps({"url": goto}).encode(),
        headers={"Authorization": f"Bearer {os.environ['CLORO_API_KEY']}",
                 "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return goto, json.loads(r.read())["url"], int(r.headers.get("X-Credits-Charged") or 0)
    except Exception as e:
        return goto, None, 0


def main():
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    todo = set()
    for f in (HERE / "raw").glob("*/*.json"):
        for o in json.loads(f.read_text())["response"]["result"].get("organicResults", [])[:10]:
            if not o.get("link") and o.get("redirectLink") and o["redirectLink"] not in cache:
                todo.add(o["redirectLink"])
    print(f"{len(todo)} redirects to resolve")
    charged = 0
    with ThreadPoolExecutor(8) as ex:
        for goto, dest, c in ex.map(resolve, sorted(todo)):
            charged += c
            if dest:
                cache[goto] = dest
    CACHE.write_text(json.dumps(cache, indent=1))
    print(f"resolved {len(cache)} in cache, failed {sum(1 for g in todo if g not in cache)}, credits {charged}")


if __name__ == "__main__":
    main()
