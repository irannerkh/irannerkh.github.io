#!/usr/bin/env python3
"""داده بورس را از TSETMC می‌گیرد و bourse.json را روی شاخه data می‌فرستد.
تست بدون ارسال:  python bourse_push.py --test
اجرا:            GH_TOKEN=... python bourse_push.py
"""
import base64, gzip, json, os, sys, time, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone

REPO = "irannerkh/irannerkh.github.io"
BASE = "https://cdn.tsetmc.com/api/"
HIST = "bourse_history.json"
TEHRAN = timezone(timedelta(hours=3, minutes=30))

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
    return data.decode("utf-8")

def fix(s):
    return s.replace("ي", "ی").replace("ك", "ک").strip()

def rows(path):
    j = json.loads(get(BASE + path))
    return next(v for v in j.values() if isinstance(v, list))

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
        if not (vol and y):
            continue
        c = clients[k]
        bc, sc, bv, sv, bnv, snv = (float(c.get(n) or 0) for n in (
            "buy_CountI", "sell_CountI", "buy_I_Volume", "sell_I_Volume",
            "buy_N_Volume", "sell_N_Volume"))
        buy_pc = bv / bc * close / 10 if bc else 0   # تومان
        sell_pc = sv / sc * close / 10 if sc else 0
        out[k] = {
            "s": fix(w["lva"]), "n": fix(w["lvc"]), "p": last / 10, "c": close / 10,
            "ch": round((last - y) / y * 100, 2), "v": vol, "val": value / 10, "tr": count,
            "net": round((bv - sv) * close / 10),
            "pow": round(buy_pc / sell_pc, 2) if sell_pc else None,
            "bpc": round(buy_pc), "spc": round(sell_pc),
            "bc": bc, "sc": sc, "bv": bv, "sv": sv, "nbv": bnv, "nsv": snv,
        }
    return out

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
        json.dump(hist, open(HIST, "w"))
    for k, s in stocks.items():
        days = [hist[d][k] for d in past if k in hist[d]][-30:]
        s["days"] = len(days)
        s["vr"] = round(s["v"] / (sum(x[0] for x in days) / len(days)), 2) if len(days) >= 5 else None
        streak = 0
        for _, net in [*days, [s["v"], s["net"]]][::-1]:
            if net <= 0:
                break
            streak += 1
        s["st"] = streak

def push(payload):
    api = f"https://api.github.com/repos/{REPO}/contents/bourse.json"
    head = {"Authorization": "Bearer " + os.environ["GH_TOKEN"], "User-Agent": "bourse-push"}
    sha = None
    try:
        with urllib.request.urlopen(urllib.request.Request(api + "?ref=data", headers=head), timeout=30) as r:
            sha = json.load(r)["sha"]
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    body = {"message": "bourse", "branch": "data", "content": base64.b64encode(payload.encode()).decode()}
    if sha:
        body["sha"] = sha
    urllib.request.urlopen(urllib.request.Request(api, json.dumps(body).encode(), head, method="PUT"), timeout=60)

while True:
    try:
        stocks = collect()
        if not stocks:
            raise RuntimeError("داده‌ای دریافت نشد")
        if "--test" in sys.argv:
            print(len(stocks), "نماد")
            for s in sorted(stocks.values(), key=lambda s: -s["val"])[:5]:
                print(s["s"], s["p"], s["ch"], s["net"], s["pow"])
            break
        add_history(stocks)
        push(json.dumps({"updated": datetime.now(TEHRAN).isoformat(timespec="seconds"),
                         "stocks": list(stocks.values())}, ensure_ascii=False, separators=(",", ":")))
        print("ارسال شد:", len(stocks), datetime.now(TEHRAN).strftime("%H:%M"))
    except Exception as e:
        print("خطا:", e)
        if "--test" in sys.argv:
            break
    time.sleep(300)
