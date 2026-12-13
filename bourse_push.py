#!/usr/bin/env python3
"""داده بورس را از TSETMC می‌گیرد و bourse.json را روی شاخه data می‌فرستد.
تست بدون ارسال:  python bourse_push.py --test
اجرا:            GH_TOKEN=... python bourse_push.py
"""
import base64, gzip, json, os, sys, time, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone

REPO = "irannerkh/irannerkh.github.io"
BASE = "http://old.tsetmc.com/tsev2/data/"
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

def collect():
    watch = get(BASE + "MarketWatchInit.aspx?h=0&r=0").split("@")[2]
    clients = {}
    for row in get(BASE + "ClientTypeAll.aspx").split(";"):
        f = row.split(",")
        if len(f) >= 9:
            clients[f[0]] = [float(x) for x in f[1:9]]
    out = {}
    for row in watch.split(";"):
        f = row.split(",")
        if len(f) < 23 or f[22] not in ("300", "303", "309") or f[0] not in clients:
            continue
        close, last, count, vol, value, y = (float(f[i] or 0) for i in (6, 7, 8, 9, 10, 13))
        # حقیقی/حقوقی: تعداد خرید، سپس حجم خرید، تعداد فروش، حجم فروش
        bc, _, bv, bnv, sc, _, sv, snv = clients[f[0]]
        if not (vol and y):
            continue
        buy_pc = bv / bc * close / 10 if bc else 0   # تومان
        sell_pc = sv / sc * close / 10 if sc else 0
        out[f[0]] = {
            "s": fix(f[2]), "n": fix(f[3]), "p": last / 10, "c": close / 10,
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
