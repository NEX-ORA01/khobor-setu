#!/usr/bin/env python3
"""খবরের সেতু: আলোচিত খবর থেকে ফটো কার্ড বানিয়ে ফেসবুক পেজে পোস্ট করে।
ব্যবহার:
  python scripts/post_fb.py --dry     # শুধু কার্ড বানাবে (cards/ ফোল্ডারে), পোস্ট করবে না
  python scripts/post_fb.py           # কার্ড বানিয়ে পেজে পোস্ট করবে
দরকারি Secrets: FB_PAGE_ID, FB_PAGE_TOKEN
কার্ডের ডিজাইন scripts/photocard.py-তে, ফন্ট fonts/Kalpurush.ttf।
খবরে ছবি না পেলে কার্ডে ব্র্যান্ডের নিজস্ব ছবি বসে।"""
import io, json, os, sys, uuid, hashlib, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone, timedelta
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import photocard

ROOT = Path(__file__).resolve().parent.parent
DATA_URL = os.environ.get("DATA_URL", "https://raw.githubusercontent.com/NEX-ORA01/khobor-setu/data/data.json")
SITE_URL = os.environ.get("SITE_URL") or "https://khoborersetu.xyz/"
USE_PHOTO = os.environ.get("USE_PHOTO", "1") != "0"  # 0 দিলে সব কার্ডে ব্র্যান্ডের নিজস্ব ছবি
STATE = ROOT / "posted.json"
# বাংলাদেশ সময়ে রাত ১২টা থেকে সকাল ৭টা পর্যন্ত পোস্ট বন্ধ (QUIET_START/QUIET_END দিয়ে বদলানো যায়)
QUIET_START = int(os.environ.get("QUIET_START", "0"))
QUIET_END = int(os.environ.get("QUIET_END", "7"))
MIN_GAP = timedelta(minutes=int(os.environ.get("MIN_GAP_MIN", "25")))  # দু'বার ট্রিগার হলেও ডবল পোস্ট ঠেকায়
FORCE = os.environ.get("FORCE") == "1"
OUT = ROOT / "cards"
GRAPH = "https://graph.facebook.com/v21.0"
BD = timezone(timedelta(hours=6))
BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
MONTHS = "জানুয়ারি ফেব্রুয়ারি মার্চ এপ্রিল মে জুন জুলাই আগস্ট সেপ্টেম্বর অক্টোবর নভেম্বর ডিসেম্বর".split()


def bn_date(dt):
    d = dt.astimezone(BD)
    return f"{str(d.day).translate(BN_DIGITS)} {MONTHS[d.month - 1]} {str(d.year).translate(BN_DIGITS)}"


def fetch_photo(url):
    """সোর্স সাইট থেকে ছবি নামায়; ব্যর্থ হলে None (তখন ব্র্যান্ডের ছবি বসবে)"""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (KhoborerSetuBot)", "Referer": url})
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read(8_000_000)
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        return im if min(im.size) >= 300 else None
    except Exception as e:
        print("ছবি নামানো যায়নি:", e)
        return None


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
    if not dry and not FORCE:
        now_bd = datetime.now(BD)
        if QUIET_START <= now_bd.hour < QUIET_END:
            print(f"এখন বাংলাদেশ সময় {now_bd:%H:%M}: রাত {QUIET_START}টা–সকাল {QUIET_END}টা পোস্ট বন্ধ, তাই কিছু করা হলো না।")
            return
        try:
            last = datetime.fromisoformat(state.get("last", ""))
            if datetime.now(timezone.utc) - last < MIN_GAP:
                print("শেষ পোস্টের পর ২৫ মিনিট হয়নি, এবার বাদ।")
                return
        except ValueError:
            pass
    key, item = pick(data, set(state["posted"]))
    if not item:
        print("পোস্ট করার মতো নতুন খবর নেই।")
        return
    OUT.mkdir(exist_ok=True)
    png = OUT / f"{key}.png"
    photo = fetch_photo(photo_of(item)) if (USE_PHOTO and photo_of(item)) else None
    if photo:
        i = item["img"]
        if isinstance(i, dict) and i.get("name"):  # ছবি যে সাইটের, সেই সোর্সকেই প্রথমে দেখাই
            item["sources"].sort(key=lambda x: x["name"] != i["name"])
    names = [x["name"] for x in item["sources"]]
    src = names[0] + (f" +{str(len(names) - 1).translate(BN_DIGITS)}" if len(names) > 1 else "")
    t = datetime.fromisoformat(item["time"]) if item.get("time") else datetime.now(timezone.utc)
    # ছবি না পেলে photocard নিজেই ব্র্যান্ডের ছবি বসায়
    photocard.make_card(photo, item.get("cat") or "সাধারণ", item["title"], src, bn_date(t), str(png))
    print("কার্ড তৈরি:", png)
    if dry:
        return
    names = ", ".join(x["name"] for x in item["sources"][:3])
    cat = (item.get("cat") or "খবর").replace(" ", "_").replace("ও", "ও")
    caption = (f"{item['title']}\n\n"
               f"সোর্স: {names}\n"
               f"বিস্তারিত প্রথম কমেন্টে\n\n"
               f"#khoborersetu   #{cat}")
    src_url = (item["sources"][0].get("url") or "").strip()  # ছবি/শিরোনাম যে মাধ্যমের, তার আসল খবরের লিংক
    token, page_id = os.environ.get("FB_PAGE_TOKEN"), os.environ.get("FB_PAGE_ID")
    if not token or not page_id:
        sys.exit("FB_PAGE_ID বা FB_PAGE_TOKEN সেট করা নেই। রিপো → Settings → Secrets and variables → Actions-এ দুটো যোগ করুন "
                 "(অথবা টেস্টের জন্য Run workflow-এ 'dry' টিক দিন)।")
    token = page_token_from(page_id, token)
    res = post_photo(page_id, token, png, caption)
    print("পোস্ট হয়েছে:", res)
    pid = res.get("post_id") or res.get("id")
    comment = (f"এক মিনিটে জেনে নিন, দেশ এখন কী নিয়ে কথা বলছে: {SITE_URL}\n\n"
               f"{item['title']}\n{src_url or SITE_URL}")
    if pid:
        print("কমেন্ট:", post_comment(pid, token, comment))
    state["posted"] = (state["posted"] + [key])[-500:]
    state["last"] = datetime.now(timezone.utc).isoformat()
    STATE.write_text(json.dumps(state, ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    main()
