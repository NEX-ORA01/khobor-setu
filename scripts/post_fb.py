#!/usr/bin/env python3
"""খবরসেতু: আলোচিত খবর থেকে ফটো কার্ড বানিয়ে ফেসবুক পেজে পোস্ট করে।
ব্যবহার:
  python scripts/post_fb.py --dry     # শুধু কার্ড বানাবে (cards/ ফোল্ডারে), পোস্ট করবে না
  python scripts/post_fb.py           # কার্ড বানিয়ে পেজে পোস্ট করবে
দরকারি Secrets: FB_PAGE_ID, FB_PAGE_TOKEN
কার্ডে অন্য সাইটের ছবি ব্যবহার করা হয় না (কপিরাইট ঝুঁকি এড়াতে); শুধু শিরোনাম + লোগো।"""
import io, json, os, sys, uuid, hashlib, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone, timedelta
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DATA_URL = os.environ.get("DATA_URL", "https://raw.githubusercontent.com/NEX-ORA01/khobor-setu/data/data.json")
SITE_URL = os.environ.get("SITE_URL") or "https://khoborersetu.xyz/"
SITE = SITE_URL.replace("https://", "").replace("http://", "").rstrip("/")
BRAND = "খবরের সেতু"  # কার্ডে ব্র্যান্ডের নাম; বদলাতে চাইলে এখানে
LOGO = ROOT / "assets" / "logo.png"
USE_PHOTO = os.environ.get("USE_PHOTO", "1") != "0"  # 0 দিলে শুধু লেখার কার্ড
STATE = ROOT / "posted.json"
OUT = ROOT / "cards"
GRAPH = "https://graph.facebook.com/v21.0"
W = H = 1080
BD = timezone(timedelta(hours=6))
BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
MONTHS = "জানুয়ারি ফেব্রুয়ারি মার্চ এপ্রিল মে জুন জুলাই আগস্ট সেপ্টেম্বর অক্টোবর নভেম্বর ডিসেম্বর".split()
BG, TEAL, GOLD, WHITE, SOFT = "#0B3B39", "#0F4C4A", "#E8A317", "#F6F8F7", "#B9D3CF"
CAT_COLOR = {"রাজনীতি": "#C0392B", "অর্থনীতি": "#2E86AB", "খেলা": "#27AE60", "বিনোদন": "#8E44AD",
             "আন্তর্জাতিক": "#D35400", "প্রযুক্তি": "#16A085", "অপরাধ ও দুর্ঘটনা": "#7F8C8D", "সাধারণ": "#E8A317"}
FONT_DIRS = ["/usr/share/fonts/truetype/noto", "/usr/share/fonts/opentype/noto", "/usr/share/fonts/truetype/lohit-bengali",
             "/usr/share/fonts/truetype/freefont", "/usr/share/fonts"]
FONT_NAMES = ["NotoSansBengali-Bold.ttf", "NotoSerifBengali-Bold.ttf", "NotoSansBengali[wdth,wght].ttf", "NotoSansBengali-Regular.ttf", "FreeSans.ttf"]


def find_font():
    if os.environ.get("BN_FONT"):
        return os.environ["BN_FONT"]
    for pat in ["NotoSansBengali-Bold.ttf", "NotoSansBengali*.ttf", "NotoSerifBengali-Bold.ttf", "NotoSerifBengali*.ttf", "FreeSans.ttf"]:
        for d in FONT_DIRS:
            for f in sorted(Path(d).rglob(pat)):
                return str(f)
    try:  # শেষ ভরসা: fontconfig
        import subprocess
        out = subprocess.run(["fc-match", "-f", "%{file}", "sans-serif:lang=bn:bold"], capture_output=True, text=True).stdout.strip()
        if out:
            return out
    except Exception:
        pass
    sys.exit("বাংলা ফন্ট পাওয়া যায়নি (fonts-noto-core ইনস্টল করুন)")


FONT = find_font()
def F(size):
    f = ImageFont.truetype(FONT, size, layout_engine=ImageFont.Layout.RAQM)
    try:
        f.set_variation_by_name("Bold")
    except Exception:
        pass
    return f


def bn_date(dt):
    d = dt.astimezone(BD)
    return f"{str(d.day).translate(BN_DIGITS)} {MONTHS[d.month - 1]} {str(d.year).translate(BN_DIGITS)}"


def wrap(draw, text, font, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_headline(draw, title, width, max_h):
    for size in range(78, 40, -4):
        f = F(size)
        lines = wrap(draw, title, f, width)
        lh = int(size * 1.45)
        if len(lines) * lh <= max_h:
            return f, lines, lh
    f = F(40)
    lh = 58
    lines = wrap(draw, title, f, width)[: max_h // lh]
    lines[-1] = lines[-1].rstrip(" ,।") + "…"
    return f, lines, lh


def logo_img(size):
    """আপনার আপলোড করা লোগো (assets/logo.png) নেভি গোল ব্যাকগ্রাউন্ডে"""
    s = 4
    big = Image.new("RGBA", (size * s, size * s), (0, 0, 0, 0))
    ImageDraw.Draw(big).ellipse((0, 0, size * s - 1, size * s - 1), fill="#050B2A")
    mark = Image.open(LOGO).convert("RGBA")
    w = int(size * s * 0.62)
    mark = mark.resize((w, int(mark.height * w / mark.width)), Image.LANCZOS)
    big.alpha_composite(mark, ((size * s - mark.width) // 2, (size * s - mark.height) // 2 + int(size * s * 0.03)))
    return big.resize((size, size), Image.LANCZOS)


def make_card(item, path):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for y in range(H):  # হালকা গ্রেডিয়েন্ট
        k = y / H
        d.line((0, y, W, y), fill=(int(11 + 6 * k), int(59 - 12 * k), int(57 - 12 * k)))
    d.rectangle((0, 0, 16, H), fill=GOLD)
    pad = 70
    # ওপরে: লোগো + নাম
    img.paste(logo_img(110), (pad, 56), logo_img(110))
    d.text((pad + 135, 66), BRAND, font=F(62), fill=WHITE)
    d.text((pad + 137, 138), "সব খবর, এক সেতুতে", font=F(26), fill=SOFT)
    # টাইপ (ক্যাটাগরি)
    cat = item.get("cat") or "সাধারণ"
    cf = F(38)
    tw = int(d.textlength(cat, font=cf))
    cx = pad
    cy = 250
    d.rounded_rectangle((cx, cy, cx + tw + 60, cy + 70), 35, fill=CAT_COLOR.get(cat, GOLD))
    d.text((cx + 30, cy + 8), cat, font=cf, fill=WHITE)
    # শিরোনাম
    f, lines, lh = fit_headline(d, item["title"], W - 2 * pad, 560)
    y = 370 + max(0, (560 - len(lines) * lh) // 2)
    for ln in lines:
        d.text((pad, y), ln, font=f, fill=WHITE)
        y += lh
    # নিচে: তারিখ + সোর্স
    d.line((pad, 905, W - pad, 905), fill=GOLD, width=3)
    names = [s["name"] for s in item["sources"]]
    src = ", ".join(names[:2]) + (f" +{str(len(names) - 2).translate(BN_DIGITS)}" if len(names) > 2 else "")
    t = datetime.fromisoformat(item["time"]) if item.get("time") else datetime.now(timezone.utc)
    d.text((pad, 930), f"তারিখ: {bn_date(t)}", font=F(36), fill=WHITE)
    sf = F(34)
    stext = f"সোর্স: {src}"
    while d.textlength(stext, font=sf) > W - 2 * pad and len(stext) > 12:
        stext = stext[:-2]
    d.text((pad, 990), stext, font=sf, fill=GOLD)
    d.text((W - pad - d.textlength(SITE, font=F(30)), 1000), SITE, font=F(30), fill=SOFT)
    img.save(path, "PNG", optimize=True)


INK, MUTED, CREAM, LINE = "#1A1A1A", "#6B6455", "#F4EEDF", "#D6CDB6"


def fetch_photo(url):
    """সোর্স সাইট থেকে ছবি নামায়; ব্যর্থ হলে None (তখন লেখার কার্ড হবে)"""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (KhoborerSetuBot)", "Referer": url})
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read(8_000_000)
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        return im if min(im.size) >= 300 else None
    except Exception as e:
        print("ছবি নামানো যায়নি:", e)
        return None


def cover(im, w, h, focus_y=0.4):
    r = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1), Image.LANCZOS)
    x = (im.width - w) // 2
    y = int((im.height - h) * focus_y)
    return im.crop((x, y, x + w, y + h))


def make_photo_card(item, photo, path):
    img = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(img)
    m = 44
    ph_w, ph_h = W - 2 * m, 540
    pic = cover(photo, ph_w, ph_h)
    mask = Image.new("L", (ph_w, ph_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, ph_w - 1, ph_h - 1), 26, fill=255)
    img.paste(pic, (m, m), mask)
    # ওপরে বামে: লোগো + নাম (সাদা পিল)
    bf = F(38)
    bw = int(d.textlength(BRAND, font=bf))
    d.rounded_rectangle((m + 20, m + 20, m + 20 + 84 + bw + 36, m + 20 + 84), 42, fill="white")
    lg = logo_img(68)
    img.paste(lg, (m + 20 + 8, m + 20 + 8), lg)
    d.text((m + 20 + 92, m + 20 + 14), BRAND, font=bf, fill=INK)
    # ওপরে ডানে: টাইপ (ক্যাটাগরি)
    cat = item.get("cat") or "সাধারণ"
    accent = CAT_COLOR.get(cat, "#C0392B")
    if accent == GOLD:
        accent = "#C0392B"
    cf = F(34)
    cw = int(d.textlength(cat, font=cf))
    x2 = m + ph_w - 20
    d.rounded_rectangle((x2 - cw - 52, m + 20, x2, m + 20 + 64), 32, fill=accent)
    d.text((x2 - cw - 26, m + 20 + 8), cat, font=cf, fill="white")
    # শিরোনাম (প্রথম ২ শব্দ রঙিন)
    f, lines, lh = fit_headline(d, item["title"], W - 2 * m - 20, 270)
    y = 625 + max(0, (270 - len(lines) * lh) // 2)
    sp = d.textlength(" ", font=f)
    n = 0
    for ln in lines:
        x = m + 10
        for w in ln.split():
            d.text((x, y), w, font=f, fill=accent if n < 2 else INK)
            x += d.textlength(w, font=f) + sp
            n += 1
        y += lh
    # নিচে: তারিখ + সোর্স
    d.line((m, 925, W - m, 925), fill=LINE, width=3)
    t = datetime.fromisoformat(item["time"]) if item.get("time") else datetime.now(timezone.utc)
    ff = F(32)
    dtxt = f"তারিখ: {bn_date(t)}"
    d.text((m + 10, 950), dtxt, font=ff, fill=INK)
    names = [x["name"] for x in item["sources"]]
    stext = f"সোর্স: {names[0]}" + (f" +{str(len(names) - 1).translate(BN_DIGITS)}" if len(names) > 1 else "")
    room = W - 2 * m - 20 - d.textlength(dtxt, font=ff) - 30
    while d.textlength(stext, font=ff) > room and len(stext) > 10:
        stext = stext[:-2]
    d.text((W - m - 10 - d.textlength(stext, font=ff), 950), stext, font=ff, fill=accent)
    sf = F(26)
    d.text(((W - d.textlength(SITE, font=sf)) / 2, 1003), SITE, font=sf, fill=MUTED)
    img.save(path, "PNG", optimize=True)


def photo_of(item):
    i = item.get("img")
    return (i.get("url") if isinstance(i, dict) else i) or None


def pick(data, posted):
    now = datetime.now(timezone.utc)
    pool = [r for r in data.get("trending", [])] + [
        {"title": i["title"], "cat": i.get("cat"), "time": i.get("time"), "count": 1, "img": i.get("img"),
         "sources": [{"name": i["source"], "url": i["url"], "type": i["type"], "title": i["title"]}]}
        for i in data.get("latest", [])]
    fresh = []
    for r in pool:
        key = hashlib.sha1(r["title"].encode()).hexdigest()[:16]
        if key in posted:
            continue
        if r.get("time") and now - datetime.fromisoformat(r["time"]) > timedelta(hours=12):
            continue
        fresh.append((key, r))
    if USE_PHOTO:  # ছবিওয়ালা খবর আগে
        for key, r in fresh:
            if photo_of(r):
                return key, r
    return fresh[0] if fresh else (None, None)


def post_photo(page_id, token, png, caption):
    b = uuid.uuid4().hex
    parts = []
    for k, v in (("caption", caption), ("access_token", token), ("published", "true")):
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(f'--{b}\r\nContent-Disposition: form-data; name="source"; filename="card.png"\r\nContent-Type: image/png\r\n\r\n'.encode()
                 + Path(png).read_bytes() + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    req = urllib.request.Request(f"{GRAPH}/{page_id}/photos", data=b"".join(parts),
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"Facebook ত্রুটি {e.code}: {e.read().decode('utf-8', 'ignore')}")


def page_token_from(page_id, token):
    """User Token দিলে তা থেকে পেজের নিজের টোকেন বের করে নেয়; Page Token দিলে সেটাই থাকে"""
    try:
        url = f"{GRAPH}/{page_id}?" + urllib.parse.urlencode({"fields": "access_token", "access_token": token})
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.loads(r.read()).get("access_token") or token
    except Exception as e:
        print("পেজ টোকেন আলাদা করা যায়নি, দেওয়া টোকেনই ব্যবহার হচ্ছে:", e)
        return token


def post_comment(post_id, token, text):
    data = urllib.parse.urlencode({"message": text, "access_token": token}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{GRAPH}/{post_id}/comments", data=data), timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        print(f"কমেন্ট করা যায়নি ({e.code}):", e.read().decode("utf-8", "ignore"))


def main():
    dry = "--dry" in sys.argv
    src = os.environ.get("DATA_FILE")
    raw = Path(src).read_bytes() if src else urllib.request.urlopen(DATA_URL, timeout=30).read()
    data = json.loads(raw)
    try:  # ফাইল না থাকলে, খালি বা নষ্ট হলে নতুন তালিকা দিয়ে শুরু
        state = json.loads(STATE.read_text("utf-8"))
        if not isinstance(state.get("posted"), list):
            raise ValueError
    except Exception:
        state = {"posted": []}
    key, item = pick(data, set(state["posted"]))
    if not item:
        print("পোস্ট করার মতো নতুন খবর নেই।")
        return
    OUT.mkdir(exist_ok=True)
    png = OUT / f"{key}.png"
    photo = fetch_photo(photo_of(item)) if (USE_PHOTO and photo_of(item)) else None
    if photo:
        i = item["img"]
        if isinstance(i, dict) and i.get("name"):  # ছবির সোর্সকেই প্রথমে দেখাই
            item["sources"].sort(key=lambda x: x["name"] != i["name"])
        make_photo_card(item, photo, png)
    else:
        make_card(item, png)
    print("কার্ড তৈরি:", png)
    if dry:
        return
    names = ", ".join(x["name"] for x in item["sources"][:3])
    cat = (item.get("cat") or "খবর").replace(" ", "_").replace("ও", "ও")
    caption = (f"{item['title']}\n\n📰 সোর্স: {names}\n🌐 আরও খবর পড়তে প্রথম কমেন্টের লিংকে ক্লিক করুন 👇\n\n"
               f"#খবরের_সেতু #{cat}")
    token, page_id = os.environ.get("FB_PAGE_TOKEN"), os.environ.get("FB_PAGE_ID")
    if not token or not page_id:
        sys.exit("FB_PAGE_ID বা FB_PAGE_TOKEN সেট করা নেই। রিপো → Settings → Secrets and variables → Actions-এ দুটো যোগ করুন "
                 "(অথবা টেস্টের জন্য Run workflow-এ 'dry' টিক দিন)।")
    token = page_token_from(page_id, token)
    res = post_photo(page_id, token, png, caption)
    print("পোস্ট হয়েছে:", res)
    pid = res.get("post_id") or res.get("id")
    if pid:
        print("কমেন্ট:", post_comment(pid, token, f"📲 সব সর্বশেষ খবর এক জায়গায়: {SITE_URL}"))
    state["posted"] = (state["posted"] + [key])[-500:]
    STATE.write_text(json.dumps(state, ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    main()
