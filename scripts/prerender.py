#!/usr/bin/env python3
"""data.json থেকে "আজকের পাঁচ খবর" সরাসরি index.html-এ লিখে দেয়,
যাতে গুগল JavaScript ছাড়াই শিরোনামগুলো পড়তে পারে।
ব্যবহার: python scripts/prerender.py data.json"""
import json, re, sys
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"
BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই",
          "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"]


def bn(n):
    return str(n).translate(BN)


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data.json"
    data = json.loads(src.read_text("utf-8"))
    top = data.get("trending", [])[:5]
    if not top:
        sys.exit("কোনো আলোচিত খবর নেই; index.html বদলানো হয়নি।")
    dt = datetime.fromisoformat(data["updated"]).astimezone(timezone(timedelta(hours=6)))
    date_bn = f"{bn(dt.day)} {MONTHS[dt.month - 1]} {bn(dt.year)}"

    rows = []
    for i, t in enumerate(top, 1):
        cat = t.get("cat")
        kick = f' <span class="snap-k">{escape(cat)}</span>' if cat and cat != "সাধারণ" else ""
        names = []
        for s in t.get("sources", [])[:6]:
            n = escape(s["name"])
            u = s.get("url", "")
            if u.startswith("http") and "news.google.com" not in u:
                names.append(f'<a href="{escape(u, quote=True)}" target="_blank" rel="noopener noreferrer">{n}</a>')
            else:
                names.append(n)
        cnt = t.get("count") or len(t.get("sources", []))
        rows.append(
            f'<li><h3>{escape(t["title"])}{kick}</h3>'
            f'<p>{bn(cnt)}টি সংবাদমাধ্যমে আলোচিত। পড়ুন: {" · ".join(names)}</p></li>'
        )

    block = (
        '<!--SNAP--><div id="snap" class="snap">'
        f'<p class="snap-d">{date_bn} · সকালের স্ন্যাপশট</p><ol>' + "".join(rows) + "</ol></div><!--/SNAP-->"
    )
    s = INDEX.read_text("utf-8")
    new, n = re.subn(r"<!--SNAP-->.*?<!--/SNAP-->", lambda m: block, s, flags=re.S)
    if n != 1:
        sys.exit("index.html-এ <!--SNAP--> চিহ্ন পাওয়া যায়নি।")
    if new != s:
        INDEX.write_text(new, "utf-8")
        print("index.html হালনাগাদ হয়েছে:", date_bn)
    else:
        print("কোনো পরিবর্তন নেই।")


if __name__ == "__main__":
    main()
