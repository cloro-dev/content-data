"""Fetch the Google SERPs for the local SERP experiment through cloro's API.

Set CLORO_API_KEY to your cloro API key, then run:
    python3 fetch.py [--set A|B|N|C|all] [--dry-run]

To run the experiment again, move raw/ away first. Every response is cached in raw/<set>/<slug>.json with the request, the
credits charged and the fetch time. A cached job is never fetched again.

Sets:
  A  5 queries x 5 cities x 2 devices (run 1)
  B  the same 50 jobs again (run 2, the run-to-run noise baseline)
  N  5 queries x 3 places in and next to New York City, desktop
  C  5 queries, country only (no location), 2 devices
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
URL = "https://api.cloro.dev/v1/monitor/google"

QUERIES = ["dentist near me", "plumber", "coffee shop", "pizza near me", "personal injury lawyer"]
CITIES = [
    "New York,New York,United States",
    "Chicago,Illinois,United States",
    "Houston,Texas,United States",
    "Denver,Colorado,United States",
    "Seattle,Washington,United States",
]
NYC = [
    "Manhattan,New York,United States",
    "Brooklyn,New York,United States",
    "Jersey City,New Jersey,United States",
]
DEVICES = ["desktop", "mobile"]


def jobs(which):
    out = []
    if which in ("A", "all"):
        out += [("A", q, c, d) for q in QUERIES for c in CITIES for d in DEVICES]
    if which in ("B", "all"):
        out += [("B", q, c, d) for q in QUERIES for c in CITIES for d in DEVICES]
    if which in ("N", "all"):
        out += [("N", q, c, "desktop") for q in QUERIES for c in NYC]
    if which in ("C", "all"):
        out += [("C", q, None, d) for q in QUERIES for d in DEVICES]
    return out


def slug(query, location, device):
    loc = location.split(",")[0] if location else "US-country"
    return re.sub(r"[^a-z0-9]+", "-", f"{query} {loc} {device}".lower()).strip("-")


def path_for(job):
    s, q, loc, dev = job
    return RAW / s / f"{slug(q, loc, dev)}.json"


def fetch(job):
    s, q, loc, dev = job
    p = path_for(job)
    if p.exists():
        return p, "cached", 0
    body = {"query": q, "country": "US", "device": dev}
    if loc:
        body["location"] = loc
    req = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {os.environ['CLORO_API_KEY']}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=240) as r:
                charged = int(r.headers.get("X-Credits-Charged") or 0)
                data = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            msg = e.read()[:300]
            if e.code == 402:
                sys.exit(f"402 insufficient credits on {p.name}: {msg}")
            if attempt == 2:
                return p, f"error {e.code} {msg}", 0
            time.sleep(5)
        except Exception as e:  # timeout, connection reset
            if attempt == 2:
                return p, f"error {e}", 0
            time.sleep(5)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "set": s,
        "request": body,
        "credits_charged": charged,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "response": data,
    }))
    return p, "fetched", charged


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="all")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    js = jobs(a.set)
    todo = [j for j in js if not path_for(j).exists()]
    print(f"{len(js)} jobs, {len(js) - len(todo)} cached, {len(todo)} to fetch, "
          f"predicted {3 * len(todo)} credits")
    if a.dry_run:
        return
    total = 0
    with ThreadPoolExecutor(a.workers) as ex:
        for p, status, charged in ex.map(fetch, todo):
            total += charged
            print(f"{status:8} {charged:>2} {p.relative_to(HERE)}")
    print(f"credits charged this run: {total}")


if __name__ == "__main__":
    main()
