#!/usr/bin/env python3
"""
gold_funds_push.py — ورود و خروج پول حقیقی صندوق‌های طلای بورس (TSETMC)
خروجی: gold-funds.json روی شاخه‌ی data مخزن irannerkh/irannerkh.github.io

اجرا در Termux:
    python gold_funds_push.py            # یک‌بار
    python gold_funds_push.py --loop 10  # هر ۱۰ دقیقه

توکن گیت‌هاب از ~/.gh_token خوانده می‌شود (مثل bourse_push.py).
"""
import base64
import collections
import datetime
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.request

REPO = "irannerkh/irannerkh.github.io"
BRANCH = "data"
OUT = "gold-funds.json"
TOKEN_FILE = os.path.expanduser("~/.gh_token")
UA = "Mozilla/5.0"

# نمادهایی که «طلا» در نام کاملشان نیست ولی صندوق طلا هستند.
# بعد از اولین اجرا لیست چاپ‌شده را وارسی کنید و اگر صندوقی جا افتاده بود، اینجا اضافه کنید.
SEED = {"عیار", "مثقال", "کهربا", "گوهر", "لوتوس", "نفیس", "آلتون",
        "جواهر", "زرفام", "طلا", "ناب"}

def _watch_urls():
    base = "https://cdn.tsetmc.com/api/ClosingPrice/GetMarketWatch?market=0&industrialGroup="
    tail = "&showTraded=false&withBestLimits=false&hEven=0&RefID=0"
    raw = "&".join("paperTypes[{}]={}".format(i, i + 1) for i in range(9))
    enc = raw.replace("[", "%5B").replace("]", "%5D")
    # اولی دقیقاً همان آدرسی است که bourse_push.py استفاده می‌کند
    return [base + "&" + enc + tail, base + "&" + raw + tail, base + "&" + enc]


MARKET_WATCH_URLS = _watch_urls()
CLIENT_TYPE = "https://cdn.tsetmc.com/api/ClientType/GetClientTypeAll"
# آخرین روز معاملاتی هر نماد (وقتی امروز معامله‌ای نبوده)
INFO_URL = "https://cdn.tsetmc.com/api/ClosingPrice/GetClosingPriceInfo/{}"
CLIENT_ONE_URL = "https://cdn.tsetmc.com/api/ClientType/GetClientType/{}/1/0"
FALLBACK_SHOWN = []


def norm(s):
    return (str(s or "").replace("ي", "ی").replace("ك", "ک")
            .replace("\u200c", " ").strip())


def pick(d, *names):
    for n in names:
        if d.get(n) is not None:
            return d[n]
    return None


def num(v):
    if isinstance(v, str):
        v = v.replace(",", "").replace("\u066c", "").replace("\u066b", ".").strip()
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def first_pos(row, *names):
    """اولین فیلد عددیِ بزرگ‌تر از صفر"""
    for n in names:
        v = num(row.get(n))
        if v and v > 0:
            return v
    return None


def get(url, tries=3):
    err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
                return json.loads(data.decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(2 * (i + 1))
    raise RuntimeError("دریافت ناموفق از {}: {}".format(url, err))


def first_list(j):
    return next((v for v in j.values() if isinstance(v, list)), [])


def first_dict(j):
    for v in j.values():
        if isinstance(v, dict):
            return v
        if isinstance(v, list) and v and isinstance(v[0], dict):
            return v[0]
    return {}


def build():
    watch, last = [], None
    for u in MARKET_WATCH_URLS:
        try:
            watch = first_list(get(u, tries=2))
            if watch:
                break
        except RuntimeError as e:
            last = e
    if not watch:
        raise RuntimeError("دیده‌بان بازار دریافت نشد: {}".format(last))
    clients = first_list(get(CLIENT_TYPE))
    by_code = {str(c.get("insCode")): c for c in clients}

    if not watch:
        raise RuntimeError("لیست دیده‌بان بازار خالی است (ساختار پاسخ TSETMC عوض شده؟)")

    funds, skipped = [], []
    etf_rows = 0
    matched = []
    dates = []
    for row in watch:
        sym = norm(pick(row, "lVal18AFC", "lva"))
        name = norm(pick(row, "lVal30", "lvc"))
        alltxt = norm(" ".join(v for v in row.values() if isinstance(v, str)))
        if "صندوق" in alltxt:
            etf_rows += 1
        if "صندوق" not in alltxt or not ("طلا" in alltxt or sym in SEED or name in SEED):
            continue
        if name and sym and len(name) < len(sym):   # نماد کوتاه‌تر از نام کامل است
            sym, name = name, sym

        matched.append((sym, row.get("pClosing"), row.get("pDrCotVal"), row.get("py"),
                        row.get("qTotCap"), row.get("qTotTran5J"), row.get("zTotTran"),
                        row.get("dEven"), row.get("hEven")))
        price = first_pos(row, "pClosing", "pDrCotVal", "pcl", "yClose", "py")
        prev = first_pos(row, "py", "yClose", "priceYesterday")
        vol = first_pos(row, "qTotTran5J")
        value = first_pos(row, "qTotCap")           # ریال
        if not value and vol and price:
            value = vol * price
        code = str(row.get("insCode"))
        ct = by_code.get(code)
        tdate = num(row.get("dEven"))
        if not value or value <= 0:
            # امروز معامله نشده: آخرین روز معاملاتی را از صفحه‌ی خود نماد می‌گیریم
            try:
                info = first_dict(get(INFO_URL.format(code), tries=2))
                ct = first_dict(get(CLIENT_ONE_URL.format(code), tries=2))
            except RuntimeError:
                skipped.append(sym + "(خطا)")
                continue
            if not FALLBACK_SHOWN:
                print("فیلدهای آخرین روز:", sorted(info.keys())[:30], "|", sorted(ct.keys()))
                FALLBACK_SHOWN.append(1)
            price = first_pos(info, "pClosing", "pDrCotVal")
            prev = first_pos(info, "priceYesterday", "yClose", "py")
            vol = first_pos(info, "qTotTran5J")
            value = first_pos(info, "qTotCap")
            if not value and vol and price:
                value = vol * price
            tdate = num(info.get("dEven"))
        if not price or not value or value <= 0:
            continue                                # آن روز هم معامله نشده
        if not ct:
            skipped.append(sym)
            continue
        if tdate:
            dates.append(int(tdate))

        buy_i, sell_i = num(ct.get("buy_I_Volume")), num(ct.get("sell_I_Volume"))
        if buy_i is None or sell_i is None:
            skipped.append(sym)
            continue

        if value / 10 / 1e9 < 0.1:                  # معاملات ناچیز: عدد بی‌معنی می‌دهد
            skipped.append(sym + "(کم‌معامله)")
            continue
        net_rial = (buy_i - sell_i) * price         # خالص خرید حقیقی‌ها
        funds.append({
            "symbol": sym,
            "name": name,
            "price": int(price),
            "ch": (round((price - prev) / prev * 100, 2)
                   if prev and abs(price - prev) / prev < 0.3 else None),
            "value": round(value / 10 / 1e9, 2),    # میلیارد تومان
            "net": round(net_rial / 10 / 1e9, 2),   # میلیارد تومان
            "vol": int(vol) if vol else None,
        })

    if not funds:
        print("--- عیب‌یابی ---")
        print("ردیف‌های دیده‌بان:", len(watch), "| ردیف‌های حقیقی/حقوقی:", len(clients),
              "| ردیف‌های دارای «صندوق»:", etf_rows)
        print("بدون داده‌ی حقیقی/حقوقی:", "، ".join(skipped) or "-")
        for r in watch[:3]:
            print("نمونه:", repr(r.get("lva")), "|", repr(r.get("lvc")))
        shown = 0
        for r in watch:
            t = norm(" ".join(v for v in r.values() if isinstance(v, str)))
            if "طلا" in t and shown < 6:
                print("شامل طلا:", repr(r.get("lva")), "|", repr(r.get("lvc")))
                shown += 1
        if clients:
            print("فیلدهای حقیقی/حقوقی:", sorted(clients[0].keys()))
        print("صندوق‌های طلای تطبیق‌یافته:", len(matched))
        print("نماد | pClosing | pDrCotVal | py | qTotCap | حجم | تعداد معامله | تاریخ | ساعت")
        for m in matched[:10]:
            print(" | ".join(str(x) for x in m))
        raise RuntimeError("هیچ صندوق طلایی پیدا نشد (خروجی بالا را بفرستید)")

    funds.sort(key=lambda f: f["net"], reverse=True)
    return {
        "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "unit": "billion_toman",
        "date": collections.Counter(dates).most_common(1)[0][0] if dates else None,
        "funds": funds,
    }, skipped


def push(text):
    token = os.environ.get("GH_TOKEN", "").strip()
    if not token:
        try:
            token = open(TOKEN_FILE, encoding="utf-8").read().strip()
        except OSError:
            raise RuntimeError("توکن پیدا نشد: نه GH_TOKEN تنظیم شده نه فایل " + TOKEN_FILE)
    api = "https://api.github.com/repos/{}/contents/{}".format(REPO, OUT)
    head = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
            "User-Agent": "irannerkh-gold-funds"}
    sha = None
    try:
        req = urllib.request.Request(api + "?ref=" + BRANCH, headers=head)
        with urllib.request.urlopen(req, timeout=30) as r:
            sha = json.load(r)["sha"]
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    body = {"message": "gold funds flow", "branch": BRANCH,
            "content": base64.b64encode(text.encode("utf-8")).decode("ascii")}
    if sha:
        body["sha"] = sha
    req = urllib.request.Request(api, data=json.dumps(body).encode("utf-8"), method="PUT",
                                 headers=dict(head, **{"Content-Type": "application/json"}))
    with urllib.request.urlopen(req, timeout=30) as r:
        r.read()


def run_once():
    data, skipped = build()
    print("صندوق‌های پیدا‌شده ({}) | تاریخ معاملات: {}".format(len(data["funds"]), data.get("date")))
    for f in data["funds"]:
        print("  {:<8} ch={:>6}%  value={:>8} net={:>8}  | {}".format(
            f["symbol"], f["ch"], f["value"], f["net"], f["name"]))
    if skipped:
        print("بدون داده‌ی حقیقی/حقوقی (رد شد):", "، ".join(skipped))
    push(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    print("pushed", data["updated"])


if __name__ == "__main__":
    minutes = None
    if "--loop" in sys.argv:
        i = sys.argv.index("--loop")
        minutes = float(sys.argv[i + 1]) if len(sys.argv) > i + 1 else 10
    while True:
        try:
            run_once()
        except Exception as e:  # noqa: BLE001
            print("خطا:", e, file=sys.stderr)
            if minutes is None:
                sys.exit(1)
        if minutes is None:
            break
        time.sleep(minutes * 60)
