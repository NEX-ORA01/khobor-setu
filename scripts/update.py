#!/usr/bin/env python3
"""খবরসেতু: প্রতিটি সাইটের RSS থেকে শিরোনাম এনে আলোচিত বিষয় বের করে JSON লেখে।
ব্যবহার: python scripts/update.py [output.json]
শুধু শিরোনাম + লিংক রাখা হয়, খবরের বডি বা ছবি নয়।"""
import json, re, sys, html, urllib.request
from urllib.parse import urljoin, urlparse, quote
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (compatible; KhoborSetuBot/1.0)"
MAX_AGE = timedelta(hours=24)
PER_SITE, TOP_TRENDING, TOP_LATEST, TIMEOUT = 20, 40, 200, 10
PATHS = ("/feed", "/feed/", "/rss", "/rss.xml", "/feed.xml", "/index.xml", "/rss/feed", "/feeds/rss", "/atom.xml")
STOP = set("এবং এর এই করে হয়েছে জন্য থেকে নিয়ে পর আর না কী কি হবে দিল দিয়ে সঙ্গে সাথে বিরুদ্ধে আজ ঘটনায় কোনো তার তাদের একটি এক দুই যাচ্ছে হচ্ছে করছে বলে বলেছেন জানিয়েছেন the and for with from after over".split())
SUFFIX = ("গুলোর", "গুলো", "দের", "ের", "কে", "তে", "য়", "র", "ে")
CATS = {
    "খেলা": "ক্রিকেট ফুটবল টি-টুয়েন্টি টি-টোয়েন্টি ম্যাচ বিপিএল বিশ্বকাপ টেস্ট ওয়ানডে গোল মেসি রোনালদো শিরোপা টেনিস উইকেট ব্যাটার বোলার সিরিজ লিগ",
    "রাজনীতি": "সরকার নির্বাচন বিএনপি আওয়ামী জামায়াত সংসদ মন্ত্রী উপদেষ্টা রাজনীতি ভোট এনসিপি মিছিল সমাবেশ রাষ্ট্রপতি প্রধানমন্ত্রী হরতাল অবরোধ",
    "অর্থনীতি": "ডলার ব্যাংক বাজার দাম রপ্তানি আমদানি শেয়ার মূল্যস্ফীতি বাজেট বিনিয়োগ অর্থনীতি পুঁজিবাজার রিজার্ভ ঋণ শুল্ক জ্বালানি",
    "বিনোদন": "সিনেমা নাটক অভিনেত্রী অভিনেতা শিল্পী চলচ্চিত্র ওটিটি কনসার্ট বিনোদন তারকা গায়ক",
    "আন্তর্জাতিক": "যুক্তরাষ্ট্র ভারত চীন ইসরায়েল গাজা রাশিয়া ইউক্রেন ইরান পাকিস্তান ট্রাম্প জাতিসংঘ মিয়ানমার আন্তর্জাতিক নেপাল শ্রীলঙ্কা",
    "প্রযুক্তি": "প্রযুক্তি এআই মোবাইল স্মার্টফোন ইন্টারনেট অ্যাপ ফেসবুক গুগল সাইবার ডিজিটাল অ্যাপল স্যামসাং",
    "অপরাধ ও দুর্ঘটনা": "গ্রেপ্তার হত্যা নিহত আহত দুর্ঘটনা আগুন ধর্ষণ মামলা পুলিশ র‍্যাব লাশ ছুরিকাঘাত ডাকাত",
}
CATS = {k: v.split() for k, v in CATS.items()}


def get(url, limit=3_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "bn,en;q=0.8",
                                               "Accept": "application/rss+xml, application/xml, text/xml, text/html;q=0.8, */*;q=0.5"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read(limit)


def discover(home):
    page = get(home, 600_000).decode("utf-8", "ignore")
    for tag in re.findall(r"<link\b[^>]*>", page, re.I):
        if re.search(r'type=["\']application/(rss|atom)\+xml', tag, re.I):
            m = re.search(r'href=["\']([^"\']+)', tag, re.I)
            if m:
                return urljoin(home, html.unescape(m.group(1)))
    return None


def gnews_url(site_url):
    p = urlparse(site_url)
    q = quote(f"site:{p.netloc.removeprefix('www.')}{p.path.rstrip('/')} when:1d")
    return f"https://news.google.com/rss/search?q={q}&hl=bn&gl=BD&ceid=BD:bn"


def candidates(site):
    """ক্রম: নিজের দেওয়া RSS → সাইটে খুঁজে পাওয়া RSS → সাধারণ পাথ → Google News (ব্যাকআপ)"""
    if site.get("rss"):
        yield site["rss"]
    p = urlparse(site["url"])
    reachable = True
    try:
        found = discover(site["url"])
    except Exception:
        found, reachable = None, False
    if found:
        yield found
    if reachable:
        for path in PATHS:
            yield f"{p.scheme}://{p.netloc}{path}"
    if site.get("gnews", True):
        yield gnews_url(site["url"])


def local(tag):
    return tag.rsplit("}", 1)[-1]


IMG_RE = re.compile(r'<img\b[^>]*?\bsrc=["\']([^"\']+)', re.I)
OG_RE = re.compile(r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]*>', re.I)


def ok_img(u):
    u = (u or "").strip()
    if u.startswith("//"):
        u = "https:" + u
    if u.startswith("http://"):
        u = "https://" + u[7:]
    return u if u.startswith("https://") else None


def find_image(el):
    """ফিডের আইটেম থেকে ছবির লিংক (media/enclosure/description-এর img)"""
    for c in el.iter():
        n, url = local(c.tag), c.get("url")
        if n in ("content", "thumbnail") and url and "image" in (c.get("type") or c.get("medium") or "image"):
            return ok_img(url)
        if n == "enclosure" and url and (c.get("type") or "").startswith("image"):
            return ok_img(url)
    for c in el:
        if local(c.tag) in ("description", "encoded", "summary", "content") and c.text:
            m = IMG_RE.search(html.unescape(c.text))
            if m:
                return ok_img(m.group(1))
    return None


def og_image(url):
    try:
        page = get(url, 400_000).decode("utf-8", "ignore")
    except Exception:
        return None
    for tag in OG_RE.findall(page):
        m = re.search(r'content=["\']([^"\']+)', tag, re.I)
        if m:
            return ok_img(urljoin(url, html.unescape(m.group(1))))
    return None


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
            f["img"] = find_image(el)
            out.append(f)
    return out


def fetch_site(site):
    items, used, err = [], None, "RSS পাওয়া যায়নি"
    for url in candidates(site):
        try:
            items = parse_feed(get(url))
        except Exception as e:
            err = type(e).__name__
            continue
        if items:
            used = url
            break
    if not items:
        return site, [], err, False
    gn = used.startswith("https://news.google.com/")
    now, res = datetime.now(timezone.utc), []
    for f in items:
        t = parse_time(f.get("time"))
        if t and (now - t > MAX_AGE or t - now > timedelta(hours=1)):
            continue
        title = re.sub(r"\s+-\s+[^-]{2,40}$", "", f["title"]) if gn else f["title"]
        res.append({"source": site["name"], "type": site.get("type", "portal"), "title": title,
                    "url": f["link"], "time": t.isoformat() if t else None,
                    "img": None if gn or site.get("images") is False else f.get("img")})
    res.sort(key=lambda x: x["time"] or "", reverse=True)
    return site, res[:PER_SITE], None, gn


def categorize(text):
    best, score = "সাধারণ", 0
    for cat, words in CATS.items():
        s = sum(text.count(w) for w in words)
        if s > score:
            best, score = cat, s
    return best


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
        pic = next((m for m in srcs if m.get("img")), None)
        rows.append({"title": title, "count": len(srcs),
                     "img": {"url": pic["img"], "name": pic["source"], "link": pic["url"]} if pic else None, "cat": categorize(" ".join(m["title"] for m in srcs)),
                     "time": max((m["time"] or "" for m in srcs)) or None,
                     "sources": [{"name": m["source"], "type": m["type"], "url": m["url"], "title": m["title"]} for m in srcs]})
    rows.sort(key=lambda r: (r["count"], r["time"] or ""), reverse=True)
    return rows[:TOP_TRENDING]


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data.json"
    sites = json.loads((ROOT / "feeds.json").read_text("utf-8"))
    with ThreadPoolExecutor(12) as ex:
        results = list(ex.map(fetch_site, sites))
    items, failed, backup = [], [], []
    for site, res, err, gn in results:
        items += res
        if err:
            failed.append({"name": site["name"], "why": err})
            print(f"✗ {site['name']}: {err}")
        else:
            if gn:
                backup.append(site["name"])
            print(f"✓ {site['name']}: {len(res)}টি{' (Google News ব্যাকআপ)' if gn else ''}")
    if not items:
        sys.exit("কোনো সাইট থেকেই খবর আসেনি; পুরনো ডেটা রাখা হলো।")
    rows = trending(items)
    noimg = {s["name"] for s in sites if s.get("images") is False}
    for row in rows[:5]:
        if row["img"]:
            continue
        for s in row["sources"][:4]:
            if s["name"] in noimg or s["url"].startswith("https://news.google.com/"):
                continue
            u = og_image(s["url"])
            if u:
                row["img"] = {"url": u, "name": s["name"], "link": s["url"]}
                break
    latest = [{**{k: v for k, v in i.items() if k not in ("tk", "img")}, "cat": categorize(i["title"])}
              for i in sorted(items, key=lambda x: x["time"] or "", reverse=True)[:TOP_LATEST]]
    data = {"updated": datetime.now(timezone.utc).isoformat(),
            "sites": [{"name": s["name"], "url": s["url"], "type": s.get("type", "portal")} for s in sites],
            "trending": rows, "latest": latest,
            "stats": {"ok": len(sites) - len(failed), "total": len(sites), "failed": failed, "backup": backup}}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"সম্পন্ন: {len(data['trending'])}টি আলোচিত বিষয়, {len(latest)}টি সর্বশেষ, {len(sites) - len(failed)}/{len(sites)} সাইট চালু")


if __name__ == "__main__":
    main()
