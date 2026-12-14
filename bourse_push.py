#!/usr/bin/env python3
"""داده بورس را از TSETMC می‌گیرد و bourse.json را روی شاخه data می‌فرستد.
تست بدون ارسال:  python bourse_push.py --test
اجرا:            GH_TOKEN=... python bourse_push.py
"""
import base64, gzip, http.client, json, os, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

REPO = "irannerkh/irannerkh.github.io"
BASE = "https://cdn.tsetmc.com/api/"
HIST = "bourse_history.json"
TEHRAN = timezone(timedelta(hours=3, minutes=30))

def fetch(req):
    """تا ۳ بار تلاش؛ قطعی لحظه‌ای و خطای 502 کل چرخه را از بین نبرد"""
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
                return data
        except (OSError, http.client.HTTPException) as e:
            if i == 2 or (isinstance(e, urllib.error.HTTPError) and e.code < 500):
                raise
            time.sleep(5 * (i + 1))

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"})
    return fetch(req).decode("utf-8")

def fix(s):
    return s.replace("ي", "ی").replace("ك", "ک").strip()

def rows(path):
    j = json.loads(get(BASE + path))
    return next(v for v in j.values() if isinstance(v, list))

# کد صنعت TSETMC (فیلد csv دیده‌بان بازار)
SECTORS = dict(x.split(" ", 1) for x in (
    "01 زراعت|10 زغال سنگ|11 نفت و گاز|13 کانه‌های فلزی|"
    "14 سایر معادن|17 منسوجات|19 چرم|20 محصولات چوبی|"
    "21 محصولات کاغذی|22 انتشار و چاپ|23 فرآورده‌های نفتی|25 لاستیک و پلاستیک|"
    "27 فلزات اساسی|28 محصولات فلزی|29 ماشین‌آلات|31 دستگاه‌های برقی|"
    "32 وسایل ارتباطی|33 ابزار پزشکی|34 خودرو|35 سایر تجهیزات حمل‌ونقل|"
    "36 مبلمان|38 قند و شکر|39 چندرشته‌ای صنعتی|40 برق و گاز|"
    "42 غذایی|43 دارویی|44 شیمیایی|45 پیمانکاری صنعتی|"
    "46 تجارت عمده|47 خرده‌فروشی|49 کاشی و سرامیک|53 سیمان|"
    "54 کانی غیرفلزی|55 هتل و رستوران|56 سرمایه‌گذاری‌ها|57 بانک‌ها|"
    "58 سایر واسطه‌گری مالی|60 حمل‌ونقل|61 حمل‌ونقل آبی|64 مخابرات|"
    "65 واسطه‌گری مالی|66 بیمه و بازنشستگی|67 فعالیت‌های کمکی مالی|70 انبوه‌سازی و املاک|"
    "71 فعالیت‌های مهندسی|72 رایانه|73 اطلاعات و ارتباطات|74 خدمات فنی و مهندسی|"
    "90 هنر و سرگرمی"
).split("|"))

def collect():
    papers = "".join(f"&paperTypes%5B{i}%5D={i + 1}" for i in range(9))
    watch = rows("ClosingPrice/GetMarketWatch?market=0&industrialGroup=" + papers
                 + "&showTraded=false&withBestLimits=false&hEven=0&RefID=0")
    clients = {str(c["insCode"]): c for c in rows("ClientType/GetClientTypeAll")}
    out = {}
    for w in watch:
        k = str(w["insCode"])
        if w.get("yVal") not in (300, 303, 309) or k not in clients:
            continue
        close, last, count, vol, value, y = (
            float(w.get(n) or 0) for n in ("pcl", "pdv", "ztt", "qtj", "qtc", "py"))
        if not (vol and y) or w["lva"][-1].isdigit():
            continue
        c = clients[k]
        bc, sc, bv, sv, bnv, snv = (float(c.get(n) or 0) for n in (
            "buy_CountI", "sell_CountI", "buy_I_Volume", "sell_I_Volume",
            "buy_N_Volume", "sell_N_Volume"))
        buy_pc = bv / bc * close / 10 if bc else 0   # تومان
        sell_pc = sv / sc * close / 10 if sc else 0
        out[k] = {
            "s": fix(w["lva"]), "n": fix(w["lvc"]), "g": SECTORS.get(str(w.get("csv") or "").strip()), "p": last / 10, "c": close / 10,
            "ch": round((last - y) / y * 100, 2), "v": vol, "val": value / 10, "tr": count,
            "net": round((bv - sv) * close / 10),
            "pow": round(buy_pc / sell_pc, 2) if sell_pc else None,
            "bpc": round(buy_pc), "spc": round(sell_pc),
            "bc": bc, "sc": sc, "bv": bv, "sv": sv, "nbv": bnv, "nsv": snv,
        }
    return out

CACHE = "bourse_bars.json"

def bars(k):
    """کندل‌های روزانه با تعدیل افزایش سرمایه و سود: [پایانی، بیشترین، کمترین، حجم]"""
    raw = rows(f"ClosingPrice/GetClosingPriceDailyList/{k}/120")
    out, factor, newer = [], 1.0, None
    for d in sorted(raw, key=lambda d: d["dEven"], reverse=True):
        if not d["qTotTran5J"]:
            continue
        if newer and d["pClosing"]:
            factor *= newer["priceYesterday"] / d["pClosing"] if newer["priceYesterday"] else 1
        out.append([d["pClosing"] * factor / 10, d["priceMax"] * factor / 10,
                    d["priceMin"] * factor / 10, d["qTotTran5J"], d["dEven"]])
        newer = d
    return out[::-1]

def load_bars(keys):
    today = datetime.now(TEHRAN).strftime("%Y-%m-%d")
    try:
        cache = json.load(open(CACHE))
    except (OSError, ValueError):
        cache = {}
    if cache.get("date") != today:
        cache = {"date": today, "bars": {}}
    missing = [k for k in keys if k not in cache["bars"]]
    if missing:
        print("دریافت تاریخچه", len(missing), "نماد (چند دقیقه)")
        def one(k):
            try:
                return k, bars(k)
            except Exception:
                return k, None
        with ThreadPoolExecutor(4) as pool:
            cache["bars"].update({k: b for k, b in pool.map(one, missing) if b is not None})
        save(CACHE, cache)
    return cache["bars"]

def ema(x, n):
    out = [x[0]]
    for v in x[1:]:
        out.append(out[-1] + 2 / (n + 1) * (v - out[-1]))
    return out

def rsi(x, n=14):
    gain = loss = 0
    out = [50]
    for i in range(1, len(x)):
        d = x[i] - x[i - 1]
        step = min(i, n)
        gain += (max(d, 0) - gain) / step
        loss += (max(-d, 0) - loss) / step
        out.append(100 - 100 / (1 + gain / loss) if loss else 100)
    return out

def swing_low(b, price):
    """آخرین کف نوسانی زیر قیمت: کمترین قیمت بین ۵ روز قبل و ۵ روز بعد"""
    for i in range(len(b) - 6, 4, -1):
        if b[i][2] <= price and b[i][2] == min(x[2] for x in b[i - 5:i + 6]):
            return round(b[i][2])
    return None

def technicals(stocks):
    history = load_bars(list(stocks))
    today = int(datetime.now(TEHRAN).strftime("%Y%m%d"))
    for k, s in stocks.items():
        b = history.get(k) or []
        past = [x for x in b if x[4] < today]  # کندل ناقص امروز کنار می‌رود
        if past and past[-1][3] == s["v"]:     # روز تعطیل: دیده‌بان همان روز قبل است
            past = past[:-1]
        s["vr"] = None
        if len(past) < 30:
            continue
        s["vavg"] = round(sum(x[3] for x in past[-30:]) / 30)
        s["vr"] = round(s["v"] / s["vavg"], 2)
        if len(past) < 50:
            continue
        full = past + [[s["c"], s["c"], s["c"], s["v"]]]
        close = [x[0] for x in full]
        r = rsi(close)
        line = [a - c for a, c in zip(ema(close, 12), ema(close, 26))]
        hist = [a - c for a, c in zip(line, ema(line, 9))]
        n = len(close)
        new = min(range(n - 10, n), key=close.__getitem__)
        old = min(range(n - 40, n - 10), key=close.__getitem__)
        s["sup"] = round(min(x[2] for x in past[-60:]))
        s["res"] = round(max(x[1] for x in past[-20:]))
        s["swing"] = swing_low(past[-60:], s["c"])
        s["rsi"] = round(r[-1])
        s["macd"] = hist[-1] > hist[-2]
        s["div"] = close[new] < close[old] and r[new] > r[old] + 3
        s["ma10"] = round(sum(close[-10:]) / 10)
        s["ma20"] = round(sum(close[-20:]) / 20)
        s["ma50"] = round(sum(close[-50:]) / 50)
        s["ch5"] = round((close[-1] / close[-6] - 1) * 100, 1)

def save(path, obj):
    """نوشتن امن: اگر وسط کار برنامه بسته شود فایل خراب نمی‌شود"""
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(path + ".tmp", path)

def add_history(stocks):
    try:
        hist = json.load(open(HIST))
    except (OSError, ValueError):
        hist = {}
    now = datetime.now(TEHRAN)
    today = now.strftime("%Y-%m-%d")
    snap = {k: [s["v"], s["net"]] for k, s in stocks.items()}
    past = sorted(d for d in hist if d < today)
    # پنجشنبه و جمعه یا روز تعطیل (داده تکراری) ذخیره نمی‌شود
    repeated = past and sum(x[0] for x in hist[past[-1]].values()) == sum(x[0] for x in snap.values())
    if now.weekday() not in (3, 4) and now.hour >= 9 and not repeated:
        hist[today] = snap
        hist = {d: hist[d] for d in sorted(hist)[-31:]}
        save(HIST, hist)
    for k, s in stocks.items():
        days = [hist[d][k] for d in past if k in hist[d]][-30:]
        s["days"] = len(days)
        streak = 0
        for _, net in [*days, [s["v"], s["net"]]][::-1]:
            if net <= 0:
                break
            streak += 1
        s["st"] = streak

SIGNALS = "bourse_signals.json"
FEE = 1.25  # کارمزد تقریبی خرید و فروش، درصد

def clamp(x):
    return max(0, min(1, x))

def score(s):
    p = (20 * clamp(s["net"] / s["val"] / .3) + 15 * clamp(((s["pow"] or 0) - 1) / 2)
         + (15 * clamp((s["vr"] - 1) / 2) if s["net"] > 0 and s["vr"] else 0) + 15 * clamp(s["st"] / 5))
    if s.get("sup"):
        p += (5 * ((s["c"] > s["ma20"]) + s["macd"] + s["div"] + (30 <= s["rsi"] <= 55))
              + 15 * clamp(1 - (s["c"] - s["sup"]) / s["sup"] / .1))
    return int(p + .5)

def reasons(s):
    tests = [(s["net"] > 0, "ورود پول حقیقی"), ((s["pow"] or 0) > 1, "برتری خریدار"),
             ((s["vr"] or 0) >= 1.2, "افزایش حجم"), (s.get("div"), "واگرایی مثبت RSI"),
             (s.get("macd"), "بهبود MACD"), (s["c"] > s.get("ma10", s["c"]), "بالاتر از میانگین ۱۰ روزه")]
    return [t for ok, t in tests if ok]

def evaluate(sig, b):
    """ورود: قیمت پایانی اولین روز معاملاتی بعد از سیگنال. بازده خالص پس از کارمزد"""
    now = datetime.now(TEHRAN)
    today = int(now.strftime("%Y%m%d"))
    # تا قبل از ساعت ۱۳ کندل امروز هنوز کامل نیست
    after = [x for x in b if x[4] > sig["d"] and (x[4] < today or now.hour >= 13)]
    if not after:
        return
    c, high, low = after[0][:3]
    before = [x for x in b if x[4] <= sig["d"]]
    # قیمت ثابت و مثبت یعنی صف خرید قفل بوده و خرید ممکن نبوده است
    if high == low and before and c > before[-1][0] * 1.015:
        sig["locked"] = True
        return
    sig["ret"] = {str(n): round((after[n][0] / c - 1) * 100 - FEE, 2) for n in (3, 5, 10, 20) if len(after) > n}

def signals(stocks):
    try:
        data = json.load(open(SIGNALS))
    except FileNotFoundError:
        data = {"checked": "", "list": []}
    now = datetime.now(TEHRAN)
    today = int(now.strftime("%Y%m%d"))
    traded = os.path.exists(HIST) and now.strftime("%Y-%m-%d") in json.load(open(HIST))
    if traded and now.hour >= 13 and all(x["d"] != today for x in data["list"]):
        good = [(score(s), k, s) for k, s in stocks.items() if s["val"] >= 5e9 and s["net"] > 0]
        for sc, k, s in sorted(good, key=lambda x: -x[0])[:5]:
            if sc < 60:
                break
            data["list"].append({"d": today, "time": now.strftime("%H:%M"), "k": k, "score": sc,
                                 "why": reasons(s), "ret": {}, **{n: s.get(n) for n in (
                                     "s", "c", "ch", "net", "pow", "vr", "sup", "res", "rsi")}})
    stamp = now.strftime("%Y-%m-%d-") + ("pm" if now.hour >= 13 else "am")
    if data["checked"] != stamp:
        for sig in data["list"]:
            if "20" not in sig["ret"] and not sig.get("locked"):
                try:
                    evaluate(sig, bars(sig["k"]))
                except Exception as e:
                    print("خطای ارزیابی", sig["s"], e)
        data["checked"] = stamp
    save(SIGNALS, data)
    return data["list"]

def push(payload):
    api = f"https://api.github.com/repos/{REPO}/contents/bourse.json"
    head = {"Authorization": "Bearer " + os.environ["GH_TOKEN"], "User-Agent": "bourse-push"}
    sha = None
    try:
        sha = json.loads(fetch(urllib.request.Request(api + "?ref=data", headers=head)))["sha"]
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    body = {"message": "bourse", "branch": "data", "content": base64.b64encode(payload.encode()).decode()}
    if sha:
        body["sha"] = sha
    fetch(urllib.request.Request(api, json.dumps(body).encode(), head, method="PUT"))

while True:
    try:
        stocks = collect()
        if not stocks:
            raise RuntimeError("داده‌ای دریافت نشد")
        if "--test" in sys.argv:
            print(len(stocks), "نماد")
            print("دارای صنعت:", sum(1 for s in stocks.values() if s["g"]))
            for s in sorted(stocks.values(), key=lambda s: -s["val"])[:5]:
                print(s["s"], s["p"], s["ch"], s["net"], s["pow"])
            break
        technicals(stocks)
        add_history(stocks)
        push(json.dumps({"updated": datetime.now(TEHRAN).isoformat(timespec="seconds"),
                         "stocks": list(stocks.values()), "signals": signals(stocks)}, ensure_ascii=False, separators=(",", ":")))
        print("ارسال شد:", len(stocks), datetime.now(TEHRAN).strftime("%H:%M"))
    except Exception as e:
        print("خطا:", e)
        if "--test" in sys.argv:
            break
    time.sleep(300)
