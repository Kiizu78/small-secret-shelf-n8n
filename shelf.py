"""Small Secret Shelf. Offline by default. Python 3.10+ standard library."""
import argparse
import json
import os
import re
import sys
import urllib.request as web
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

PRODUCTS = {"price": ("product-price-watch", "0.02"),
            "tender": ("ted-it-tender-watch", "0.10")}


class NoRedirect(web.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def api(path, body=None):
    token = os.environ.get("APIFY_TOKEN", "").strip()
    require(token, "Set APIFY_TOKEN privately before using --live.")
    data = None if body is None else json.dumps(body).encode()
    request = web.Request("https://api.apify.com/v2/" + path, data=data,
                          headers={"Authorization": "Bearer " + token,
                                   "Content-Type": "application/json"})
    with web.build_opener(NoRedirect).open(request, timeout=80) as response:
        return json.load(response)


def fetch(kind, body):
    slug, cap = PRODUCTS[kind]
    run = api(f"actors/smallsecretshelf~{slug}/runs?waitForFinish=60&maxTotalChargeUsd={cap}", body)["data"]
    require(run["status"] == "SUCCEEDED", "Run incomplete. Inspect Apify before retrying.")
    store, dataset = run["defaultKeyValueStoreId"], run["defaultDatasetId"]
    require(all(re.fullmatch(r"[a-zA-Z0-9]+", x) for x in (store, dataset)), "Invalid run metadata.")
    summary = api(f"key-value-stores/{store}/records/OUTPUT")
    rows = api(f"datasets/{dataset}/items?format=json")
    count = summary["matches" if kind == "tender" else "returned"]
    require(isinstance(rows, list) and len(rows) == count, "Incomplete data. Inspect OUTPUT.")
    return rows, summary


def report(kind, rows, previous, urls):
    alerts = []
    if kind == "tender":
        seen = dict.fromkeys(previous.get("seen", []))
        for row in rows:
            key = row["changeId"]
            require(key and row["source"].startswith("https://ted.europa.eu/"), "Invalid TED change.")
            if key not in seen:
                alerts.append(row)
                seen[key] = None
        alerts.sort(key=lambda r: datetime.fromisoformat(r["newUtc"].replace("Z", "+00:00")))
        return alerts, {"seen": list(seen)[-1000:]}
    baseline = {u: r for u, r in previous.get("prices", {}).items() if u in urls}
    checked = set()
    for row in rows:
        url = row["sourceUrl"]
        require(url in urls and url not in checked, "Unexpected product URL.")
        checked.add(url)
        old = baseline.get(url)
        require(row["price"] is not None and row["currency"], "Invalid offer.")
        if old:
            require(row["currency"] == old["currency"] and row["previousPrice"] == old["price"],
                    "Baseline does not match the returned offer.")
            if float(row["delta"]) < 0 or row.get("stockChanged") is True:
                alerts.append(row)
        baseline[url] = row
    return alerts, {"prices": baseline}


def demo(kind):
    if kind == "tender":
        example = dict(changeId="sample", title="Fictional IT bid",
                       source="https://ted.europa.eu/", oldUtc="2030-01-15T10:00:00Z",
                       newUtc="2030-01-12T10:00:00Z", direction="shortened")
        return [example, example], {}, []
    url = "https://example.org/item"
    item = dict(sourceUrl=url, price="85", currency="EUR", previousPrice="100",
                delta=-15, stockChanged=True, availability="InStock")
    return [item], {"prices": {url: dict(price="100", currency="EUR")}}, [url]


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("kind", choices=PRODUCTS)
    parser.add_argument("--live", action="store_true", help="Start one billable Apify run")
    parser.add_argument("--country", choices=["ALL", "EST", "FIN", "LVA", "LTU"])
    parser.add_argument("--direction", choices=["shortened", "extended", "all"],
                        help="Tender changes to include. Defaults to shortened.")
    parser.add_argument("--url", action="append", default=[])
    parser.add_argument("--state", type=Path, help="Local history file for live runs")
    args = parser.parse_args()
    kind = args.kind
    require(kind == "tender" or not args.direction, "--direction applies only to tenders.")
    summary = {}
    if not args.live:
        require(not (args.state or args.url or args.country), "Demo takes only price or tender.")
        rows, prior, urls = demo(kind)
        if args.direction == "extended":
            for row in rows:
                row.update(oldUtc="2030-01-15T10:00:00Z", newUtc="2030-01-22T10:00:00Z",
                           direction="extended")
    else:
        path = args.state
        require(path is not None, "Choose a private history file with --state.")
        require(path.parent.is_dir() and not path.is_symlink(), "Invalid state location.")
        prior = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        require(not path.exists() or (prior.get("kind") == kind and prior.get("format") == "shelf-v1"), "Use a separate history for each tool.")
        urls = args.url
        if kind == "price":
            require(not args.country and 1 <= len(urls) <= 10 and len(set(urls)) == len(urls),
                    "Provide 1 to 10 distinct --url values for price.")
            for url in urls:
                parts = urlsplit(url)
                require(parts.scheme == "https" and parts.hostname and parts.username is None
                        and "?" not in url and "#" not in url, "Use public HTTPS links without credentials, queries or fragments.")
            old = prior.get("prices", {})
            body = dict(urls=urls, previous=[old[u] for u in urls if u in old], changesOnly=False)
        else:
            require(not urls, "Tender takes --country, not --url.")
            body = dict(country=args.country or "ALL", direction=args.direction or "shortened", upcomingOnly=True)
        rows, summary = fetch(kind, body)
    alerts, state = report(kind, rows, prior, urls)
    output = dict(mode="live" if args.live else "sample", tool=kind, rows=len(rows),
                  alertCount=len(alerts), alerts=alerts, coverage=summary)
    print(json.dumps(output, indent=2), flush=True)
    if args.live:
        import tempfile
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False, encoding="utf-8") as temp:
            json.dump(dict(kind=kind, format="shelf-v1", **state), temp)
        os.replace(temp.name, path)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(str(exc) if type(exc) is ValueError else type(exc).__name__, file=sys.stderr)
        print("Check Apify before retrying a live run. A charge may already have occurred.", file=sys.stderr)
        sys.exit(1)
