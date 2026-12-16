#!/usr/bin/env python3
"""data.json থেকে স্ট্যাটিক HTML বানায়, যাতে গুগল JavaScript ছাড়াই পড়তে পারে:
  ১) index.html-এ "আজকের পাঁচ খবর"
  ২) বিষয়ভিত্তিক পাতা (rajniti.html, khela.html ...)
  ৩) sitemap.xml
ব্যবহার: python scripts/prerender.py data.json"""
import json, re, sys
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analysis  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"
SITE = "https://khoborersetu.xyz"
BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই",
          "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"]

# slug -> (ডেটার বিষয়-নাম, পাতার শিরোনাম, ভূমিকা)
TOPICS = {
    "rajniti": ("রাজনীতি", "রাজনীতির আজকের খবর",
                "সরকার, রাজনৈতিক দল, সংসদ, নির্বাচন ও জাতীয় ইস্যুতে দেশের পত্রিকা ও টিভি চ্যানেলগুলো আজ কী নিয়ে লিখছে, এক জায়গায় দেখুন। যে বিষয়ে যত বেশি সংবাদমাধ্যম লিখেছে, সেটি তত ওপরে।"),
    "orthoniti": ("অর্থনীতি", "অর্থনীতি ও বাজারের আজকের খবর",
                  "বাজেট, ব্যাংক, শেয়ারবাজার, দ্রব্যমূল্য, রপ্তানি ও ব্যবসা-বাণিজ্যের সাম্প্রতিক শিরোনাম। প্রতিটি শিরোনামে ক্লিক করলে আসল সংবাদমাধ্যমে গিয়ে পুরো খবর পড়তে পারবেন।"),
    "khela": ("খেলা", "খেলার আজকের খবর",
              "ক্রিকেট, ফুটবল ও অন্যান্য খেলার সর্বশেষ শিরোনাম। বাংলাদেশের ম্যাচ থেকে বিশ্বের বড় টুর্নামেন্ট পর্যন্ত, কোন খবর কতজন লিখছে তা দেখে নিন।"),
    "binodon": ("বিনোদন", "বিনোদনের আজকের খবর",
                "সিনেমা, নাটক, গান, তারকা ও সংস্কৃতি জগতের আজকের আলোচিত শিরোনাম, দেশের নামী সংবাদমাধ্যম থেকে বাছাই করে সাজানো।"),
    "antorjatik": ("আন্তর্জাতিক", "আন্তর্জাতিক খবর",
                   "বিশ্বের গুরুত্বপূর্ণ ঘটনা, যুদ্ধ, কূটনীতি ও বৈশ্বিক সংকট নিয়ে বাংলাদেশের সংবাদমাধ্যমে আজ যা আলোচিত হচ্ছে।"),
    "projukti": ("প্রযুক্তি", "প্রযুক্তির আজকের খবর",
                 "মোবাইল, ইন্টারনেট, কৃত্রিম বুদ্ধিমত্তা, স্টার্টআপ ও ডিজিটাল দুনিয়ার সাম্প্রতিক শিরোনাম এক পাতায়।"),
    "oporadh": ("অপরাধ ও দুর্ঘটনা", "অপরাধ ও দুর্ঘটনার আজকের খবর",
                "দেশজুড়ে ঘটে যাওয়া অপরাধ, সড়ক ও অন্যান্য দুর্ঘটনার সর্বশেষ শিরোনাম। বিস্তারিত জানতে আসল সংবাদমাধ্যমের লিংকে যান।"),
}


def bn(n):
    return str(n).translate(BN)


def src_links(sources, limit=6):
    out = []
    for s in sources[:limit]:
        n = escape(s["name"])
        u = s.get("url", "")
        if u.startswith("http") and "news.google.com" not in u:
            out.append(f'<a href="{escape(u, quote=True)}" target="_blank" rel="noopener noreferrer">{n}</a>')
        else:
            out.append(n)
    return " · ".join(out)


def update_home(data, date_bn):
    top = data["trending"][:5]
    rows = []
    for t in top:
        cat = t.get("cat")
        kick = f' <span class="snap-k">{escape(cat)}</span>' if cat and cat != "সাধারণ" else ""
        cnt = t.get("count") or len(t["sources"])
        rows.append(f'<li><h3>{escape(t["title"])}{kick}</h3>'
                    f'<p>{bn(cnt)}টি সংবাদমাধ্যমে আলোচিত। পড়ুন: {src_links(t["sources"])}</p></li>')
    block = ('<!--SNAP--><div id="snap" class="snap">'
             f'<p class="snap-d">{date_bn} · সকালের স্ন্যাপশট</p><ol>' + "".join(rows) + "</ol></div><!--/SNAP-->")
    s = INDEX.read_text("utf-8")
    new, n = re.subn(r"<!--SNAP-->.*?<!--/SNAP-->", lambda m: block, s, flags=re.S)
    if n != 1:
        sys.exit("index.html-এ <!--SNAP--> চিহ্ন পাওয়া যায়নি।")
    if new != s:
        INDEX.write_text(new, "utf-8")


def head_tail():
    """index.html-এর হেড থেকে Analytics ও AdSense কোড তুলে আনে।"""
    s = INDEX.read_text("utf-8")
    m = re.search(r"<!-- Google Analytics -->.*?(?=</head>)", s, re.S)
    return m.group(0) if m else ""


def footer_html():
    s = INDEX.read_text("utf-8")
    m = re.search(r"<footer.*?</footer>", s, re.S)
    return m.group(0) if m else ""


def topic_page(slug, data, date_bn, tail, footer):
    cat, h1, intro = TOPICS[slug]
    trend = [t for t in data["trending"] if t.get("cat") == cat][:10]
    latest = [i for i in data["latest"] if i.get("cat") == cat][:30]
    url = f"{SITE}/{slug}"
    title = f"{h1} — খবরসেতু"
    desc = intro[:150].rstrip() + ("…" if len(intro) > 150 else "")
    robots = "" if (len(trend) + len(latest)) >= 3 else '<meta name="robots" content="noindex,follow">\n'

    nav = "".join(
        f'<a href="/{k}"' + (' aria-current="page"' if k == slug else "") + f">{escape(v[0])}</a>"
        for k, v in TOPICS.items())
    tr = "".join(
        f'<li><h3>{escape(t["title"])}</h3><p>{bn(t.get("count") or len(t["sources"]))}টি সংবাদমাধ্যমে আলোচিত। '
        f'পড়ুন: {src_links(t["sources"])}</p></li>' for t in trend)
    la = "".join(
        f'<li><a href="{escape(i["url"], quote=True)}" target="_blank" rel="noopener noreferrer">{escape(i["title"])}</a>'
        f' <small>{escape(i["source"])}</small></li>' for i in latest if i.get("url", "").startswith("http"))
    body_trend = f'<h2>এই বিষয়ে সবচেয়ে আলোচিত</h2><ol class="tlist">{tr}</ol>' if tr else ""
    body_latest = f'<h2>সর্বশেষ শিরোনাম</h2><ul class="tfeed">{la}</ul>' if la else ""
    if not (tr or la):
        body_trend = "<p>এই মুহূর্তে এই বিষয়ে কোনো শিরোনাম পাওয়া যায়নি। একটু পরে আবার দেখুন।</p>"

    ld = json.dumps({"@context": "https://schema.org", "@type": "CollectionPage", "name": h1, "url": url,
                     "inLanguage": "bn", "isPartOf": {"@type": "WebSite", "name": "খবরসেতু", "url": SITE + "/"}},
                    ensure_ascii=False)
    return f'''<!doctype html>
<html lang="bn">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(desc, quote=True)}">
{robots}<link rel="icon" href="/logo.svg" type="image/svg+xml">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="খবরসেতু">
<meta property="og:title" content="{escape(title, quote=True)}">
<meta property="og:description" content="{escape(desc, quote=True)}">
<meta property="og:url" content="{url}">
<meta property="og:locale" content="bn_BD">
<meta property="og:image" content="{SITE}/assets/logo.png">
<meta name="twitter:card" content="summary">
<meta name="theme-color" content="#0b5d3b">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Bengali:wght@400;500;700;800&family=Noto+Serif+Bengali:wght@600;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/style.css">
<script type="application/ld+json">{ld}</script>
{tail}</head>
<body>
<header class="top">
  <div class="wrap top-in">
    <a class="brand" href="/">
      <img src="/logo.svg" alt="" width="44" height="44">
      <span><b>খবরসেতু</b><small>দেশ আজ যা নিয়ে কথা বলছে, এক পাতায়</small></span>
    </a>
  </div>
</header>
<main class="wrap tpage">
  <p class="crumb"><a href="/">প্রথম পাতা</a> › {escape(cat)}</p>
  <h1>{escape(h1)}</h1>
  <p class="lead">{escape(intro)}</p>
  <p class="tdate">{date_bn} · সকালের স্ন্যাপশট। সর্বশেষ খবর দেখতে <a href="/">প্রথম পাতায়</a> যান।</p>
  <nav class="tnav" aria-label="বিষয়">{nav}</nav>
  {body_trend}
  {body_latest}
  <p class="tnote">খবরসেতু খবর প্রকাশ করে না; শুধু শিরোনাম ও আসল সংবাদমাধ্যমের লিংক দেখায়। পুরো খবরের স্বত্ব সংশ্লিষ্ট সংবাদমাধ্যমের।</p>
</main>
{footer}
<script>document.getElementById("yr").textContent=new Date().getFullYear().toLocaleString("bn-BD",{{useGrouping:false}})</script>
</body>
</html>
'''


def write_sitemap(day):
    """day=None হলে আগের sitemap-এর lastmod রেখে দেয়।"""
    sm = ROOT / "sitemap.xml"
    old = dict(re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>", sm.read_text("utf-8"))) if sm.exists() else {}
    posts = analysis.list_posts()
    urls = [("/", "hourly", "1.0", day)] + [(f"/{k}", "daily", "0.8", day) for k in TOPICS]
    if posts:
        urls.append(("/bishleshon", "daily", "0.8", posts[0]["date"]))
        urls += [(f"/bishleshon/{p['slug']}", "monthly", "0.7", p["date"]) for p in posts]
    urls += [(f"/{p}", "yearly", "0.4", None) for p in ("about", "contact", "privacy", "terms")]
    x = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    for u, cf, pr, lm in urls:
        lm = lm or old.get(SITE + u)
        tag = f"<lastmod>{lm}</lastmod>" if lm else ""
        x += f"  <url><loc>{SITE}{u}</loc>{tag}<changefreq>{cf}</changefreq><priority>{pr}</priority></url>\n"
    sm.write_text(x + "</urlset>\n", "utf-8")


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data.json"
    data = json.loads(src.read_text("utf-8"))
    if not data.get("trending"):
        sys.exit("কোনো আলোচিত খবর নেই; কিছু বদলানো হয়নি।")
    dt = datetime.fromisoformat(data["updated"]).astimezone(timezone(timedelta(hours=6)))
    date_bn = f"{bn(dt.day)} {MONTHS[dt.month - 1]} {bn(dt.year)}"
    update_home(data, date_bn)
    tail, footer = head_tail(), footer_html()
    for slug in TOPICS:
        (ROOT / f"{slug}.html").write_text(topic_page(slug, data, date_bn, tail, footer), "utf-8")
    analysis.build_all()
    write_sitemap(dt.strftime("%Y-%m-%d"))
    print("হালনাগাদ শেষ:", date_bn, "—", len(TOPICS), "টি বিষয়ের পাতা")


if __name__ == "__main__":
    main()
