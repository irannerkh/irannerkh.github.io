#!/usr/bin/env python3
# هشدار توزیع سهم: داده TSETMC -> risk.json -> شاخه data
import json, os, time, base64, urllib.request
from concurrent.futures import ThreadPoolExecutor

API = "https://cdn.tsetmc.com/api/"
REPO = "irannerkh/irannerkh.github.io"
TOP = 150  # پرمعامله‌ترین نمادها

def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except Exception:
            if i == 2: raise
            time.sleep(2)

avg = lambda a: sum(a) / len(a) if a else 0

def analyze(s):
    try:
        ins = s["insCode"]
        p = sorted(get(f"{API}ClosingPrice/GetClosingPriceDailyList/{ins}/0")["closingPriceDaily"], key=lambda x: x["dEven"])
        p = [x for x in p if x["qTotTran5J"] > 0][-90:]
        c = sorted(get(f"{API}ClientType/GetClientTypeHistory/{ins}")["clientType"], key=lambda x: x["recDate"])
        if len(p) < 30 or len(c) < 5 or c[-1]["recDate"] != p[-1]["dEven"]:
            return None
        d, c5 = p[-1], c[-5:]
        close = [x["pClosing"] for x in p]
        score, why = 0, []
        def add(n, t):
            nonlocal score
            score += n; why.append(t)
        near_top = close[-1] >= 0.85 * max(close[-60:])
        run = close[-1] / close[-30] - 1
        if near_top and run > 0.3: add(15, "رشد تند و نزدیک سقف")
        vr = d["qTotTran5J"] / (avg([x["qTotTran5J"] for x in p[-21:-1]]) or 1)
        day = d["pClosing"] / d["priceYesterday"] - 1
        if near_top and vr > 2 and day < 0.01: add(20, f"حجم {vr:.1f} برابر بدون رشد قیمت")
        out = sum(1 for x in c5 if x["sell_I_Volume"] > x["buy_I_Volume"])
        if out >= 3: add(20, f"خروج پول حقیقی در {out} روز از ۵ روز")
        bv = sum(x["buy_I_Volume"] for x in c5); bc = sum(x["buy_I_Count"] for x in c5)
        sv = sum(x["sell_I_Volume"] for x in c5); sc = sum(x["sell_I_Count"] for x in c5)
        if bv and bc and sv and sc and (sv / sc) > 1.3 * (bv / bc):
            add(20, "فروشنده‌های درشت، خریدارهای خرد")
        lg_sell = sum(x["sell_N_Volume"] - x["buy_N_Volume"] for x in c5)
        if near_top and lg_sell > 0.1 * sum(x["qTotTran5J"] for x in p[-5:]):
            add(15, "فروش سنگین حقوقی")
        if d["pDrCotVal"] < 0.98 * d["pClosing"]: add(10, "آخرین قیمت زیر پایانی")
        return {"s": s["lva"], "score": min(score, 100), "why": why,
                "below": close[-1] < avg(close[-20:]), "down": day < 0,
                "out": d and c[-1]["sell_I_Volume"] > c[-1]["buy_I_Volume"], "date": d["dEven"]}
    except Exception as e:
        print("خطا", s.get("lva"), type(e).__name__, e)

def push(data):
    token = open(os.path.expanduser("~/.gh_token")).read().strip()
    url = f"https://api.github.com/repos/{REPO}/contents/risk.json"
    h = {"Authorization": "Bearer " + token, "User-Agent": "risk"}
    body = {"message": "risk", "branch": "data",
            "content": base64.b64encode(json.dumps(data, ensure_ascii=False).encode()).decode()}
    try:
        with urllib.request.urlopen(urllib.request.Request(url + "?ref=data", headers=h), timeout=20) as r:
            body["sha"] = json.load(r)["sha"]
    except urllib.error.HTTPError as e:
        if e.code != 404: raise
    urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), h, method="PUT"), timeout=30)

def main():
    q = "&".join(f"paperTypes%5B{i}%5D={t}" for i, t in enumerate((1, 2)))
    mw = get(f"{API}ClosingPrice/GetMarketWatch?market=0&{q}&withBestLimits=false")["marketwatch"]
    mw = sorted(mw, key=lambda x: x.get("qtc", 0), reverse=True)[:TOP]
    with ThreadPoolExecutor(5) as ex:
        rows = [r for r in ex.map(analyze, mw) if r]
    if len(rows) < 50:
        raise SystemExit(f"فقط {len(rows)} نماد خوانده شد؛ چیزی منتشر نشد.")
    pct = lambda k: round(100 * sum(bool(r[k]) for r in rows) / len(rows))
    risky = sum(r["score"] >= 50 for r in rows)
    m = {"down": pct("down"), "below": pct("below"), "out": pct("out"),
         "risky": round(100 * risky / len(rows))}
    m["score"] = min(100, round(.25 * m["down"] + .3 * m["below"] + .3 * m["out"] + .6 * m["risky"]))
    push({"date": max(r["date"] for r in rows), "count": len(rows), "market": m,
          "rows": sorted([r for r in rows if r["score"] >= 40], key=lambda r: -r["score"])})
    print("منتشر شد:", m)

if __name__ == "__main__":
    main()
