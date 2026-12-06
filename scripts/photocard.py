"""খবরের সেতু ফটো কার্ড (শুধু Pillow, ফ্রি)

কার্ড ১২০০x১২০০, সবুজ ডিজাইন: ওপরে ছবি, মাঝে শিরোনাম (প্রথম শব্দ লাল),
তার নিচে "তারিখ | সোর্স", নিচে "বিস্তারিত কমেন্টে" বোতাম,
ডান কোণায় লোগো আর তার নিচে ওয়েবসাইটের ঠিকানা।

ফন্ট: fonts/Kalpurush.ttf   লোগো: assets/logo.png

ডেমো দেখতে:  python scripts/photocard.py   (output/ ফোল্ডারে কার্ড বানায়)
"""
import os
from functools import lru_cache
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)

# ----------------------------------------------------------------- সেটিংস
WEBSITE = (os.environ.get("SITE_URL") or "https://khoborersetu.xyz/").replace("https://", "").replace("http://", "").rstrip("/")
BRAND = "খবরের সেতু"
LOGO_PATH = os.path.join(ROOT, "assets", "logo.png")
FONT_PATHS = [os.path.join(ROOT, "fonts", n) for n in ("Kalpurush.ttf", "kalpurush.ttf")]
LOGO_ON_CIRCLE = False   # True করলে লোগো নেভি গোল ব্যাকগ্রাউন্ডে বসবে (সাদা বাঁকা অংশ হালকা রঙের ওপর স্পষ্ট দেখায়)
GREEN, DARK, RED, SOFT = "#157f3d", "#0b5a30", "#c0261c", "#2f6b48"

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
BN_MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই",
             "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"]


def bn_date(dt=None):
    dt = dt or datetime.now()
    return f"{dt.day} {BN_MONTHS[dt.month - 1]} {dt.year}".translate(BN_DIGITS)


# ----------------------------------------------------------------- ফন্ট ও লেখা
@lru_cache(maxsize=None)
def font(size):
    for p in FONT_PATHS:
        if os.path.exists(p):
            return ImageFont.truetype(p, size, layout_engine=ImageFont.Layout.RAQM)
    raise FileNotFoundError("fonts/Kalpurush.ttf পাওয়া যায়নি। রিপোতে fonts ফোল্ডারে Kalpurush.ttf তুলুন।")


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def tlen(d, text, f, st=0):
    return d.textlength(text, font=f) + 2 * st


def put_l(d, x, cy, text, size, fill, st=0):
    f = font(size)
    asc, desc = f.getmetrics()
    d.text((x, cy + (asc - desc) / 2), text, font=f, fill=fill, anchor="ls", stroke_width=st, stroke_fill=fill)


def put_c(d, cx, cy, text, size, fill, st=0):
    """ঠিক মাঝখানে লেখা (পিলের লেখা ডানে সরবে না)"""
    put_l(d, cx - d.textlength(text, font=font(size)) / 2, cy, text, size, fill, st)


def shrink(d, text, size, max_w, min_size=16):
    """জায়গা না হলে লেখা ছোট করে, তাতেও না হলে শেষে … দেয়"""
    while tlen(d, text, font(size)) > max_w and size > min_size:
        size -= 1
    while tlen(d, text, font(size)) > max_w and len(text) > 6:
        text = text[:-2].rstrip() + "…"
    return text, size


def wrap(d, text, f, max_w, st=0):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if tlen(d, t, f, st) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_lines(d, text, max_w, max_h, start, minimum, gap, ratio, max_lines=3):
    """শিরোনামের সবচেয়ে বড় ফন্ট সাইজ খোঁজে। (size, stroke, lines) ফেরত দেয়"""
    for size in range(start, minimum - 1, -2):
        st = int(round(size * ratio))
        lines = wrap(d, text, font(size), max_w, st)
        if len(lines) <= max_lines and len(lines) * size * gap <= max_h:
            return size, st, lines
    st = int(round(minimum * ratio))
    words = text.split()
    while words:  # তাও না হলে শেষ থেকে শব্দ কেটে … বসায়
        lines = wrap(d, " ".join(words) + "…", font(minimum), max_w, st)
        if len(lines) <= max_lines:
            return minimum, st, lines
        words.pop()
    return minimum, st, wrap(d, text, font(minimum), max_w, st)


def put_words(d, cx, cy, line, size, st, color_fn, idx):
    """এক লাইন শব্দ ধরে ধরে মাঝ বরাবর আঁকে। color_fn(i) = i-তম শব্দের রং"""
    f = font(size)
    words = line.split()
    sp = d.textlength(" ", font=f)
    ws = [tlen(d, w, f, st) for w in words]
    x = cx - (sum(ws) + sp * (len(words) - 1)) / 2
    for k, w in enumerate(words):
        put_l(d, x, cy, w, size, color_fn(idx + k), st)
        x += ws[k] + sp
    return idx + len(words)


# ----------------------------------------------------------------- ছবি ও আকার
def cover(photo, w, h):
    """CSS object-fit: cover এর মতো (মাঝ বরাবর, একটু ওপর দিক ঘেঁষা)"""
    r = max(w / photo.width, h / photo.height)
    p = photo.resize((round(photo.width * r), round(photo.height * r)), Image.LANCZOS)
    x = (p.width - w) // 2
    y = int((p.height - h) * 0.35)
    return p.crop((x, y, x + w, y + h))


def paste_rounded(base, img, box, radius, scale=3):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    mask = Image.new("L", (w * scale, h * scale), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * scale - 1, h * scale - 1), radius * scale, fill=255)
    base.paste(img, (x0, y0), mask.resize((w, h), Image.LANCZOS))


def aa_shape(base, kind, box, fill=None, outline=None, width=0, radius=0, scale=4):
    """মসৃণ কিনারার গোল-কোণা আয়তক্ষেত্র/বৃত্ত"""
    x0, y0, x1, y1 = box
    pad = 4
    w, h = int(x1 - x0) + pad * 2, int(y1 - y0) + pad * 2
    layer = Image.new("RGBA", (w * scale, h * scale), (0, 0, 0, 0))
    dd = ImageDraw.Draw(layer)
    b = (pad * scale, pad * scale, (pad + x1 - x0) * scale - 1, (pad + y1 - y0) * scale - 1)
    if kind == "ellipse":
        dd.ellipse(b, fill=fill, outline=outline, width=width * scale)
    else:
        dd.rounded_rectangle(b, radius * scale, fill=fill, outline=outline, width=width * scale)
    base.alpha_composite(layer.resize((w, h), Image.LANCZOS), (int(x0) - pad, int(y0) - pad))


def logo_mark(width):
    """assets/logo.png (ফাঁকা কিনারা কেটে) নির্দিষ্ট চওড়ায়"""
    mark = Image.open(LOGO_PATH).convert("RGBA")
    bb = mark.getchannel("A").getbbox()
    if bb:
        mark = mark.crop(bb)
    return mark.resize((width, round(mark.height * width / mark.width)), Image.LANCZOS)


def logo_circle(size, bg="#010c1e"):
    s = 4
    big = Image.new("RGBA", (size * s, size * s), (0, 0, 0, 0))
    ImageDraw.Draw(big).ellipse((0, 0, size * s - 1, size * s - 1), fill=hex2rgb(bg) + (255,))
    mark = logo_mark(int(size * s * 0.60))
    big.alpha_composite(mark, ((size * s - mark.width) // 2, (size * s - mark.height) // 2 + int(size * s * 0.03)))
    return big.resize((size, size), Image.LANCZOS)


def placeholder(w, h):
    """খবরে ছবি না থাকলে ব্র্যান্ডের নিজস্ব ছবি (অন্যের ছবি নয়)"""
    top, bot = hex2rgb("#010c1e"), hex2rgb("#0b3b39")
    grad = Image.linear_gradient("L").resize((w, h))
    img = Image.composite(Image.new("RGB", (w, h), bot), Image.new("RGB", (w, h), top), grad).convert("RGBA")
    mk = logo_mark(340)
    img.alpha_composite(mk, ((w - mk.width) // 2, h // 2 - mk.height // 2 - 50))
    put_c(ImageDraw.Draw(img), w / 2, h // 2 + 100, BRAND, 70, (255, 255, 255), 1)
    return img.convert("RGB")


# ----------------------------------------------------------------- কার্ড
def render(photo, category, headline, source, date):
    S = 1200
    top, bot = hex2rgb("#f0fdf4"), hex2rgb("#dbfde5")
    grad = Image.linear_gradient("L").resize((S, S))
    img = Image.composite(Image.new("RGB", (S, S), bot), Image.new("RGB", (S, S), top), grad).convert("RGBA")
    d = ImageDraw.Draw(img)
    white = (255, 255, 255)

    # বাইরের পাতলা বর্ডার, ছবি, ছবির সবুজ বর্ডার
    aa_shape(img, "rr", (44, 44, 1156, 1156), outline=hex2rgb("#96e3b9") + (255,), width=2, radius=44)
    paste_rounded(img, cover(photo, 1068, 668), (66, 74, 1134, 742), 30)
    aa_shape(img, "rr", (66, 74, 1134, 742), outline=hex2rgb("#217843") + (255,), width=3, radius=30)

    # টাইপ (ক্যাটাগরি) — ওপরে বামে
    cw = max(180, int(tlen(d, category, font(27)) + 70))
    aa_shape(img, "rr", (88, 50, 88 + cw, 97), fill=hex2rgb(GREEN) + (255,), radius=24)
    put_c(d, 88 + cw / 2, 74, category, 27, white)

    # শিরোনাম: প্রথম শব্দ লাল, বাকিটা গাঢ় সবুজ, মাঝ বরাবর
    size, st, lines = fit_lines(d, headline, 940, 210, 58, 38, 1.6, 0.012)
    lh = size * 1.6
    cy = 875 - (len(lines) - 1) * lh / 2
    idx = 0
    for ln in lines:
        idx = put_words(d, 600, cy, ln, size, st, lambda i: hex2rgb(RED) if i == 0 else hex2rgb(DARK), idx)
        cy += lh

    # তারিখ | সোর্স
    line, lsize = shrink(d, f"তারিখ: {date}   |   সোর্স: {source}", 25, 1000)
    put_c(d, 600, 1032, line, lsize, hex2rgb(SOFT))

    # "বিস্তারিত কমেন্টে" বোতাম
    aa_shape(img, "rr", (435, 1066, 765, 1141), fill=hex2rgb(GREEN) + (255,), radius=38)
    put_c(d, 600, 1103, "বিস্তারিত কমেন্টে", 30, white)

    # ডান কোণায় লোগো, তার নিচে ওয়েবসাইট
    lx = 1078
    if LOGO_ON_CIRCLE:
        lg, y0 = logo_circle(84), 1048
    else:
        lg, y0 = logo_mark(84), 1056
    img.alpha_composite(lg, (lx - lg.width // 2, y0))
    put_c(d, lx, 1126, WEBSITE, 17, hex2rgb(DARK))
    return img.convert("RGB")


def make_card(photo, category, headline, source, date=None, out="output/card.png"):
    """photo: PIL Image, ছবির পথ, বা None (তখন ব্র্যান্ডের নিজস্ব ছবি বসে)"""
    if photo is None:
        photo = placeholder(1068, 668)
    elif not isinstance(photo, Image.Image):
        photo = Image.open(photo)
    card = render(photo.convert("RGB"), category, headline.strip(), source, date or bn_date())
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    card.save(out, "PNG", optimize=True)
    return out


if __name__ == "__main__":
    demo = Image.new("RGB", (1200, 800))
    dd = ImageDraw.Draw(demo)
    for y in range(800):
        dd.line((0, y, 1200, y), fill=(60 + y // 8, 110 + y // 10, 170 - y // 10))
    out = os.path.join(ROOT, "output")
    make_card(demo, "রাজনীতি", "কেএনএফের হামলায় নিহত বিজিবি সদস্য রাজনের মরদেহ বাড়িতে এল হেলিকপ্টারে",
              "প্রথম আলো +২২", "৫ ডিসেম্বর ২০২৬", f"{out}/demo.png")
    make_card(None, "সাধারণ", "ঢাকায় ভারী বৃষ্টিতে জলাবদ্ধতা", "সময় টিভি +১", "৫ ডিসেম্বর ২০২৬", f"{out}/demo-no-photo.png")
    print("তৈরি:", out)
