#!/usr/bin/env python3
"""analysis/*.txt ফাইল থেকে "আজকের বিশ্লেষণ" পাতা বানায়:
  bishleshon.html            (সব লেখার তালিকা)
  bishleshon/<নাম>.html      (প্রতিটি লেখা)
  index.html-এর ওপরে সর্বশেষ লেখার কার্ড, আর sitemap.xml
ব্যবহার: python scripts/analysis.py"""
import json, re, sys
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "analysis"
OUT = ROOT / "bishleshon"
SITE = "https://khoborersetu.xyz"
NAME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-([a-z0-9][a-z0-9-]*)$")
CAT2SLUG = {"রাজনীতি": "rajniti", "অর্থনীতি": "orthoniti", "খেলা": "khela", "বিনোদন": "binodon",
            "আন্তর্জাতিক": "antorjatik", "প্রযুক্তি": "projukti", "অপরাধ ও দুর্ঘটনা": "oporadh"}


def parse(path):
    stem = path.stem
    m = NAME_RE.match(stem)
    if not m:
        print(f"⚠ বাদ: {path.name} — নাম হতে হবে 2026-12-17-short-name.txt ধাঁচে (ইংরেজি ছোট অক্ষর)")
        return None
    try:
        datetime.strptime(m.group(1), "%Y-%m-%d")
    except ValueError:
        print(f"⚠ বাদ: {path.name} — তারিখ ঠিক নেই")
        return None
    raw = path.read_text("utf-8").replace("\r\n", "\n")
    raw = re.split(r"\n# নিয়ম", raw)[0]
    if "\n---\n" not in "\n" + raw:
        print(f"⚠ বাদ: {path.name} — মাথা আর লেখার মাঝে --- লাইন নেই")
        return None
    head, body = re.split(r"(?m)^---\s*$", raw, maxsplit=1)
    meta = {}
    for line in head.strip().split("\n"):
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    if not meta.get("শিরোনাম") or not meta.get("সারাংশ") or not body.strip():
        print(f"⚠ বাদ: {path.name} — শিরোনাম, সারাংশ বা লেখা খালি")
        return None
    words = len(body.split())
    if words < 120:
        print(f"ℹ {path.name}: লেখা মাত্র {words} শব্দ; ১৫০+ শব্দ হলে ভালো")
    return {"date": m.group(1), "slug": stem, "title": meta["শিরোনাম"], "summary": meta["সারাংশ"],
            "cat": meta.get("বিষয়", ""), "body": body.strip()}


def list_posts():
    if not SRC.is_dir():
        return []
    posts = [p for p in (parse(f) for f in sorted(SRC.glob("*.txt")) if not f.name.startswith("_")) if p]
    return sorted(posts, key=lambda p: p["slug"], reverse=True)


def inline(s):
    s = escape(s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)",
               r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>', s)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)


def render_body(text):
    out = []
    for b in re.split(r"\n\s*\n", text):
        b = b.strip()
        if not b:
            continue
        lines = b.split("\n")
        if b.startswith("## "):
            out.append(f"<h2>{inline(b[3:].strip())}</h2>")
        elif all(l.startswith("- ") for l in lines):
            out.append("<ul>" + "".join(f"<li>{inline(l[2:])}</li>" for l in lines) + "</ul>")
        else:
            out.append(f"<p>{inline(' '.join(l.strip() for l in lines))}</p>")
    return "\n".join(out)


def date_bn(d):
    import prerender as P
    y, mo, da = map(int, d.split("-"))
    return f"{P.bn(da)} {P.MONTHS[mo - 1]} {P.bn(y)}"


def page(path_url, title, desc, main_html, ld, robots=""):
    import prerender as P
    url = SITE + path_url
    return f'''<!doctype html>
<html lang="bn">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(desc, quote=True)}">
{robots}<link rel="icon" href="/logo.svg" type="image/svg+xml">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article">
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
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
{P.head_tail()}</head>
<body>
<header class="top">
  <div class="wrap top-in">
    <a class="brand" href="/">
      <img src="/logo.svg" alt="" width="44" height="44">
      <span><b>খবরসেতু</b><small>দেশ আজ যা নিয়ে কথা বলছে, এক পাতায়</small></span>
    </a>
  </div>
</header>
{main_html}
{P.footer_html()}
<script>document.getElementById("yr").textContent=new Date().getFullYear().toLocaleString("bn-BD",{{useGrouping:false}})</script>
</body>
</html>
'''


def post_html(p):
    cat = p["cat"]
    topic = (f' · <a href="/{CAT2SLUG[cat]}">{escape(cat)}</a>' if cat in CAT2SLUG else "")
    main = f'''<main class="wrap tpage post">
  <p class="crumb"><a href="/">প্রথম পাতা</a> › <a href="/bishleshon">আজকের বিশ্লেষণ</a></p>
  <h1>{escape(p["title"])}</h1>
  <p class="tdate"><time datetime="{p["date"]}">{date_bn(p["date"])}</time> · খবরসেতু সম্পাদকীয়{topic}</p>
  <p class="lead">{escape(p["summary"])}</p>
  <article class="body">
{render_body(p["body"])}
  </article>
  <p class="tnote"><a href="/bishleshon">← সব বিশ্লেষণ</a> · <a href="/">আজকের সর্বশেষ খবর</a></p>
</main>'''
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": p["title"],
          "description": p["summary"], "datePublished": p["date"], "inLanguage": "bn",
          "author": {"@type": "Organization", "name": "খবরসেতু সম্পাদকীয়"},
          "publisher": {"@type": "Organization", "name": "খবরসেতু", "url": SITE + "/"},
          "mainEntityOfPage": f"{SITE}/bishleshon/{p['slug']}"}
    return page(f"/bishleshon/{p['slug']}", p["title"] + " — খবরসেতু", p["summary"], main, ld)


def index_html(posts):
    items = "".join(
        f'<li><a href="/bishleshon/{p["slug"]}"><b>{escape(p["title"])}</b></a>'
        f'<small>{date_bn(p["date"])}</small><span>{escape(p["summary"])}</span></li>' for p in posts[:100])
    body = f'<ul class="alist">{items}</ul>' if posts else "<p>প্রথম বিশ্লেষণ খুব শিগগিরই আসছে।</p>"
    main = f'''<main class="wrap tpage">
  <p class="crumb"><a href="/">প্রথম পাতা</a> › আজকের বিশ্লেষণ</p>
  <h1>আজকের বিশ্লেষণ</h1>
  <p class="lead">কোন খবর কেন আলোচিত হচ্ছে, কোন সংবাদমাধ্যম বিষয়টা কীভাবে তুলে ধরছে, আর এর পেছনের প্রসঙ্গ কী, খবরসেতুর সম্পাদকীয় ডেস্কের সেই পর্যবেক্ষণ এখানে পাবেন।</p>
  {body}
</main>'''
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "আজকের বিশ্লেষণ",
          "url": SITE + "/bishleshon", "inLanguage": "bn"}
    desc = "খবরসেতুর সম্পাদকীয় ডেস্কের দৈনিক বিশ্লেষণ: কোন খবর কেন আলোচিত, কে কীভাবে লিখছে।"
    return page("/bishleshon", "আজকের বিশ্লেষণ — খবরসেতু", desc, main, ld, "" if posts else '<meta name="robots" content="noindex,follow">\n')


def update_teaser(posts):
    idx = ROOT / "index.html"
    s = idx.read_text("utf-8")
    if "<!--ANA-->" not in s:
        print("ℹ index.html-এ <!--ANA--> চিহ্ন নেই; কার্ড বসানো হয়নি")
        return
    if posts:
        p = posts[0]
        block = (f'<!--ANA--><aside class="wrap ana"><a href="/bishleshon/{p["slug"]}"><small>আজকের বিশ্লেষণ · '
                 f'{date_bn(p["date"])}</small><b>{escape(p["title"])}</b><span>{escape(p["summary"])}</span></a></aside><!--/ANA-->')
    else:
        block = "<!--ANA--><!--/ANA-->"
    new = re.sub(r"<!--ANA-->.*?<!--/ANA-->", lambda m: block, s, flags=re.S)
    if new != s:
        idx.write_text(new, "utf-8")


def build_all():
    posts = list_posts()
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.html"):
        old.unlink()
    for p in posts:
        (OUT / f"{p['slug']}.html").write_text(post_html(p), "utf-8")
    (ROOT / "bishleshon.html").write_text(index_html(posts), "utf-8")
    update_teaser(posts)
    print(f"বিশ্লেষণ: {len(posts)}টি লেখা বানানো হয়েছে")
    return posts


if __name__ == "__main__":
    import prerender as P
    build_all()
    P.write_sitemap(None)
