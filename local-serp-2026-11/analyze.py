"""Overlap analysis of the cached SERPs in raw/. No API calls.

    python3 analyze.py

Writes pairs.csv (one row per compared pair) and summary.json, and prints the
tables used in story.md.

Overlap of two lists = shared items / the longer list. The local pack is
compared by Google place id (title when there is none), the top 10 by
normalised URL, and also by domain.
"""
import csv
import itertools
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"


def norm_url(u):
    s = urlsplit(u)
    host = s.netloc.lower().removeprefix("www.")
    path = s.path.rstrip("/")
    return host + path + (("?" + s.query) if s.query else "")


def domain(u):
    return urlsplit(u).netloc.lower().removeprefix("www.")


def load():
    # Organic results that came back as a /goto redirect only are resolved by resolve.py.
    resolved = json.loads((HERE / "resolved.json").read_text())
    rows = {}
    for f in sorted(RAW.glob("*/*.json")):
        d = json.loads(f.read_text())
        req, res = d["request"], d["response"]["result"]
        links = [o.get("link") or resolved.get(o.get("redirectLink", "")) for o in res.get("organicResults", [])[:10]]
        links = [u for u in links if u]
        pack = res.get("localResults") or []
        key = (d["set"], req["query"], req.get("location"), req["device"])
        rows[key] = {
            "urls": [norm_url(u) for u in links],
            "domains": [domain(u) for u in links],
            "pack": [p.get("placeId") or p["title"].lower() for p in pack],
            "pack_titles": [p["title"] for p in pack],
            "pack_addr": [p.get("address", "") for p in pack],
        }
    return rows


def ov(a, b):
    a, b = list(dict.fromkeys(a)), list(dict.fromkeys(b))
    if not a and not b:
        return None
    return len(set(a) & set(b)) / max(len(a), len(b))


def compare(kind, ka, kb, A, B, out):
    rec = {
        "kind": kind,
        "a": " | ".join(str(x) for x in ka),
        "b": " | ".join(str(x) for x in kb),
        "query": ka[1],
        "device": ka[3],
        "url_overlap": ov(A["urls"], B["urls"]),
        "domain_overlap": ov(A["domains"], B["domains"]),
        "pack_overlap": ov(A["pack"], B["pack"]) if A["pack"] and B["pack"] else None,
        "pack_a": len(A["pack"]),
        "pack_b": len(B["pack"]),
    }
    out.append(rec)


def main():
    R = load()
    pairs = []
    sets = defaultdict(dict)
    for k, v in R.items():
        sets[k[0]][k[1:]] = v

    # 1. city vs city, run A, same query and device
    A = sets["A"]
    queries = sorted({k[0] for k in A})
    cities = sorted({k[1] for k in A})
    for q, d in itertools.product(queries, ["desktop", "mobile"]):
        for c1, c2 in itertools.combinations(cities, 2):
            compare("city_vs_city", ("A", q, c1, d), ("A", q, c2, d), A[(q, c1, d)], A[(q, c2, d)], pairs)
    # 2. desktop vs mobile, run A, same query and city
    for q, c in itertools.product(queries, cities):
        compare("desktop_vs_mobile", ("A", q, c, "desktop"), ("A", q, c, "mobile"), A[(q, c, "desktop")], A[(q, c, "mobile")], pairs)
    # 3. run A vs run B, same request
    for k in A:
        compare("repeat_same_request", ("A",) + k, ("B",) + k, A[k], sets["B"][k], pairs)
    # 4. inside New York: Manhattan, Brooklyn, Jersey City, and the city-level "New York"
    N = sets["N"]
    nyc = sorted({k[1] for k in N})
    for q in queries:
        group = {loc: N[(q, loc, "desktop")] for loc in nyc}
        group["New York,New York,United States"] = A[(q, "New York,New York,United States", "desktop")]
        for l1, l2 in itertools.combinations(sorted(group), 2):
            compare("nyc_area", ("N", q, l1, "desktop"), ("N", q, l2, "desktop"), group[l1], group[l2], pairs)
    # 5. country only vs each city, same device
    C = sets["C"]
    for q, d in itertools.product(queries, ["desktop", "mobile"]):
        for c in cities:
            compare("country_vs_city", ("C", q, None, d), ("A", q, c, d), C[(q, None, d)], A[(q, c, d)], pairs)

    with open(HERE / "pairs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(pairs[0].keys()))
        w.writeheader()
        w.writerows(pairs)

    def agg(rows, field):
        vals = [r[field] for r in rows if r[field] is not None]
        return (round(100 * mean(vals)), len(vals)) if vals else (None, 0)

    summary = {}
    print("kind | pairs | top-10 URL overlap % | top-10 domain overlap % | local pack overlap % (pairs with a pack on both sides)")
    for kind in ["repeat_same_request", "desktop_vs_mobile", "nyc_area", "city_vs_city", "country_vs_city"]:
        rows = [p for p in pairs if p["kind"] == kind]
        u, d_, pk = agg(rows, "url_overlap"), agg(rows, "domain_overlap"), agg(rows, "pack_overlap")
        summary[kind] = {"pairs": len(rows), "url": u, "domain": d_, "pack": pk}
        print(f"{kind} | {len(rows)} | {u[0]} | {d_[0]} | {pk[0]} ({pk[1]})")

    print("\nper query, city_vs_city (both devices) | URL % | domain % | pack %")
    for q in queries:
        rows = [p for p in pairs if p["kind"] == "city_vs_city" and p["query"] == q]
        print(q, agg(rows, "url_overlap")[0], agg(rows, "domain_overlap")[0], agg(rows, "pack_overlap"))
        summary.setdefault("per_query_city", {})[q] = {
            "url": agg(rows, "url_overlap")[0], "domain": agg(rows, "domain_overlap")[0], "pack": agg(rows, "pack_overlap")}

    print("\nper query, desktop_vs_mobile | URL % | domain % | pack %")
    for q in queries:
        rows = [p for p in pairs if p["kind"] == "desktop_vs_mobile" and p["query"] == q]
        print(q, agg(rows, "url_overlap")[0], agg(rows, "domain_overlap")[0], agg(rows, "pack_overlap"))

    print("\nper query, repeat_same_request | URL % | pack %")
    for q in queries:
        rows = [p for p in pairs if p["kind"] == "repeat_same_request" and p["query"] == q]
        print(q, agg(rows, "url_overlap")[0], agg(rows, "pack_overlap"))

    print("\nlocal pack presence, share of responses with localResults")
    for s in ["A", "B", "N", "C"]:
        for dev in ["desktop", "mobile"]:
            rs = [v for k, v in sets[s].items() if k[2] == dev]
            if rs:
                print(s, dev, sum(1 for v in rs if v["pack"]), "/", len(rs))
    print("\npack presence by query (run A, both devices)")
    for q in queries:
        rs = [v for k, v in A.items() if k[0] == q]
        print(q, sum(1 for v in rs if v["pack"]), "/", len(rs))

    print("\ncountry-only (no location) local pack addresses")
    for k, v in sorted(C.items()):
        print(k, list(zip(v["pack_titles"], v["pack_addr"])))

    (HERE / "summary.json").write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
