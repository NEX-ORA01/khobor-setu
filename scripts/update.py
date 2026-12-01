#!/usr/bin/env python3
"""খবরসেতু: প্রতিটি সাইটের RSS থেকে শিরোনাম এনে আলোচিত বিষয় বের করে JSON লেখে।
ব্যবহার: python scripts/update.py [output.json]
শুধু শিরোনাম + লিংক রাখা হয়, খবরের বডি বা ছবি নয়।"""
import json, re, sys, html, urllib.request
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (compatible; KhoborSetuBot/1.0)"
MAX_AGE = timedelta(hours=24)
PER_SITE, TOP_TRENDING, TOP_LATEST = 20, 30, 150
STOP = set("এবং এর এই করে হয়েছে জন্য থেকে নিয়ে পর আর না কী কি হবে দিল দিয়ে সঙ্গে সাথে বিরুদ্ধে আজ ঘটনায় কোনো তার তাদের একটি এক দুই যাচ্ছে হচ্ছে করছে বলে বলেছেন জানিয়েছেন the and for with from after over".split())
SUFFIX = ("গুলোর", "গুলো", "দের", "ের", "কে", "তে", "য়", "র", "ে")


def get(url, limit=3_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, text/html;q=0.8, */*;q=0.5"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read(limit)


def discover(home):
    page = get(home, 600_000).decode("utf-8", "ignore")
    for tag in re.findall(r"<link\b[^>]*>", page, re.I):
        if re.search(r'type=["\']application/(rss|atom)\+xml', tag, re.I):
            m = re.search(r'href=["\']([^"\']+)', tag, re.I)
            if m:
                return urljoin(home, html.unescape(m.group(1)))
    return None


def local(tag):
    return tag.rsplit("}", 1)[-1]


def clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(s or ""))).strip()


def parse_time(s):
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s.strip())
    except Exception:
        try:
            d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        except Exception:
            return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def parse_feed(raw):
    out = []
    for el in ET.fromstring(raw).iter():
        if local(el.tag) not in ("item", "entry"):
            continue
        f = {}
        for c in el:
            n = local(c.tag)
            if n == "title":
                f["title"] = clean(c.text)
            elif n == "link":
                f.setdefault("link", (c.get("href") or c.text or "").strip())
            elif n in ("pubDate", "published", "updated", "date"):
                f.setdefault("time", c.text)
        if f.get("title") and re.match(r"https?://", f.get("link", "")):
            out.append(f)
    return out


def fetch_site(site):
    try:
        feed = site.get("rss") or discover(site["url"])
        if not feed:
            return site, [], "RSS পাওয়া যায়নি"
        items = parse_feed(get(feed))
    except Exception as e:
        return site, [], f"{type(e).__name__}: {e}"
    now, res = datetime.now(timezone.utc), []
    for f in items:
        t = parse_time(f.get("time"))
        if t and (now - t > MAX_AGE or t - now > timedelta(hours=1)):
            continue
        res.append({"source": site["name"], "type": site.get("type", "portal"), "title": f["title"],
                    "url": f["link"], "time": t.isoformat() if t else None})
    res.sort(key=lambda x: x["time"] or "", reverse=True)
    return site, res[:PER_SITE], None


def tokens(title):
    out = set()
    for w in re.findall(r"[\u0980-\u09FF]+|[A-Za-z0-9]+", title.lower()):
        for suf in SUFFIX:
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                w = w[: -len(suf)]
                break
        if len(w) >= 3 and w not in STOP:
            out.add(w)
    return out


def cluster(items):
    groups = []
    for it in items:
        it["tk"] = tokens(it["title"])
        if len(it["tk"]) < 2:
            continue
        for g in groups:
            if any(len(it["tk"] & m["tk"]) >= 2 and len(it["tk"] & m["tk"]) / len(it["tk"] | m["tk"]) >= 0.3 for m in g):
                g.append(it)
                break
        else:
            groups.append([it])
    return groups


def trending(items):
    rows = []
    for g in cluster(items):
        by_src = {}
        for m in sorted(g, key=lambda x: x["time"] or "", reverse=True):
            by_src.setdefault(m["source"], m)
        if len(by_src) < 2:
            continue
        srcs = list(by_src.values())
        title = min((m["title"] for m in srcs), key=lambda t: (len(t) < 15, len(t)))
        rows.append({"title": title, "count": len(srcs), "time": max((m["time"] or "" for m in srcs)) or None,
                     "sources": [{"name": m["source"], "type": m["type"], "url": m["url"], "title": m["title"]} for m in srcs]})
    rows.sort(key=lambda r: (r["count"], r["time"] or ""), reverse=True)
    return rows[:TOP_TRENDING]


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data.json"
    sites = json.loads((ROOT / "feeds.json").read_text("utf-8"))
    with ThreadPoolExecutor(12) as ex:
        results = list(ex.map(fetch_site, sites))
    items, failed = [], []
    for site, res, err in results:
        items += res
        if err:
            failed.append(site["name"])
            print(f"✗ {site['name']}: {err}")
        else:
            print(f"✓ {site['name']}: {len(res)}টি")
    if not items:
        sys.exit("কোনো সাইট থেকেই খবর আসেনি; পুরনো ডেটা রাখা হলো।")
    latest = [{k: v for k, v in i.items() if k != "tk"} for i in sorted(items, key=lambda x: x["time"] or "", reverse=True)[:TOP_LATEST]]
    data = {"updated": datetime.now(timezone.utc).isoformat(),
            "sites": [{"name": s["name"], "url": s["url"], "type": s.get("type", "portal")} for s in sites],
            "trending": trending(items), "latest": latest,
            "stats": {"ok": len(sites) - len(failed), "total": len(sites)}}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"সম্পন্ন: {len(data['trending'])}টি আলোচিত বিষয়, {len(latest)}টি সর্বশেষ")


if __name__ == "__main__":
    main()
