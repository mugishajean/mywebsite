"""Polite Wikimedia Commons client: search, licence info, download.

    python3 tools/commons.py search "Kumasi 1874" "Benin 1897"
    python3 tools/commons.py info "File:Example.jpg"
    python3 tools/commons.py get "File:Example.jpg" assets/pd/ep01/name.jpg [--width 2560]

Wikimedia's robot policy (https://w.wiki/4wJS) asks automated clients to send
a User-Agent with contact details and to keep request rates low. Set
ATLAS_NOIR_CONTACT to the channel's contact email or URL; without it requests
still work but are throttled hard. The client spaces requests, honours
Retry-After on 429, and caches API responses on disk.

Only files whose licence is public domain or CC0 are downloaded unless
--allow-by is passed (CC BY / BY-SA then require on-screen attribution, which
the ledger records).
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "commons"
API = "https://commons.wikimedia.org/w/api.php"
CONTACT = os.environ.get("ATLAS_NOIR_CONTACT", "").strip()
UA = "AtlasNoirAssetFetcher/0.2 (educational documentary channel" + (f"; {CONTACT}" if CONTACT else "") + ")"
MIN_GAP = 2.5 if CONTACT else 6.0
_last = [0.0]
PD_OK = re.compile(r"^(public domain|pd|cc0|cc-zero|no restrictions)", re.I)


def _get(url, binary=False, tries=4):
    for attempt in range(tries):
        wait = MIN_GAP - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=90)
            data = r.read()
            return data if binary else json.loads(data)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < tries - 1:
                ra = int(e.headers.get("Retry-After", "60") or 60)
                ra = min(ra, 120)
                print(f"  429: waiting {ra}s (set ATLAS_NOIR_CONTACT to reduce throttling)", file=sys.stderr)
                time.sleep(ra)
                continue
            raise
    raise RuntimeError("unreachable")


def api(params):
    params = {**params, "format": "json"}
    key = hashlib.sha1(json.dumps(params, sort_keys=True).encode()).hexdigest()
    f = CACHE / f"{key}.json"
    if f.exists():
        return json.loads(f.read_text())
    data = _get(API + "?" + urllib.parse.urlencode(params))
    CACHE.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data))
    return data


def search(q, n=12):
    r = api({"action": "query", "list": "search", "srnamespace": 6, "srlimit": n, "srsearch": q})
    return [x["title"] for x in r["query"]["search"]]


def info(titles, width=None):
    p = {"action": "query", "prop": "imageinfo", "iiprop": "url|size|extmetadata", "titles": "|".join(titles)}
    if width:
        p["iiurlwidth"] = width
    out = []
    for pg in api(p)["query"]["pages"].values():
        if "imageinfo" not in pg:
            continue
        ii = pg["imageinfo"][0]
        m = ii.get("extmetadata", {})
        g = lambda k: re.sub(r"\s+", " ", re.sub("<[^>]+>", "", (m.get(k, {}) or {}).get("value", ""))).strip()
        out.append({"title": pg["title"], "w": ii["width"], "h": ii["height"], "url": ii["url"].split("?")[0],
                    "thumb": (ii.get("thumburl") or "").split("?")[0], "licence": g("LicenseShortName"),
                    "artist": g("Artist")[:120], "date": g("DateTimeOriginal")[:60], "credit": g("Credit")[:160],
                    "desc": g("ImageDescription")[:200]})
    return out


STANDARD_WIDTHS = (500, 960, 1280, 1920, 3840)  # thumbnail steps Wikimedia serves cheaply (https://w.wiki/GHai)


def get(title, dst, width=1920, allow_by=False):
    if (ROOT / dst).exists():
        print(f"exists, skipping {dst}")
        return
    width = min((w for w in STANDARD_WIDTHS if w >= width), default=3840)
    meta0 = info([title])
    if meta0 and meta0[0]["w"] <= width:
        # Originals are throttled hardest; take the largest standard thumbnail below the original.
        width = max((w for w in STANDARD_WIDTHS if w < meta0[0]["w"]), default=500)
    meta = info([title], width=width)
    if not meta:
        raise SystemExit(f"not found: {title}")
    m = meta[0]
    if not PD_OK.match(m["licence"]) and not allow_by:
        raise SystemExit(f"licence '{m['licence']}' is not PD/CC0 for {title}; pass --allow-by to accept with attribution")
    url = m["thumb"] if (m["thumb"] and m["w"] > width) else m["url"]
    data = _get(url, binary=True)
    dst = ROOT / dst
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)
    side = dst.with_suffix(dst.suffix + ".json")
    side.write_text(json.dumps({**m, "fetched": url, "local": str(dst.relative_to(ROOT))}, indent=1))
    print(f"saved {dst.relative_to(ROOT)} ({len(data) // 1024} KB) licence={m['licence']}")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    if cmd == "search":
        for q in args:
            print("==", q)
            for t in search(q):
                print("  ", t)
    elif cmd == "info":
        for m in info(args):
            print(json.dumps(m, ensure_ascii=False, indent=1))
    elif cmd == "get":
        w = 1920
        allow = "--allow-by" in args
        if "--width" in args:
            w = int(args[args.index("--width") + 1])
        get(args[0], args[1], w, allow)
