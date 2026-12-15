#!/usr/bin/env python3
# آزمایش امتیاز risk_push روی سال‌های ۹۹ و ۱۴۰۰
import risk_push as rp

real = rp.get
START, END, STEP, AHEAD = 20200321, 20210320, 5, 40  # سال ۱۳۹۹

def test(s):
    ins = s["insCode"]
    try:
        p = sorted(real(f"{rp.API}ClosingPrice/GetClosingPriceDailyList/{ins}/0")["closingPriceDaily"], key=lambda x: x["dEven"])
        p = [x for x in p if x["qTotTran5J"] > 0]
        c = sorted(real(f"{rp.API}ClientType/GetClientTypeHistory/{ins}")["clientType"], key=lambda x: x["recDate"])
    except Exception as e:
        print("خطا", s.get("lva"), e); return []
    out = []
    for i in range(30, len(p) - AHEAD, STEP):
        day = p[i]["dEven"]
        if not START <= day <= END: continue
        ph, ch = p[:i + 1], [x for x in c if x["recDate"] <= day]
        rp.get = lambda url: {"closingPriceDaily": ph} if "Closing" in url else {"clientType": ch}
        r = rp.analyze(s)
        if not r: continue
        value, low = 1.0, 1.0  # بازده تعدیل‌شده در روزهای بعد
        for x in p[i + 1:i + 1 + AHEAD]:
            value *= x["pClosing"] / x["priceYesterday"]
            low = min(low, value)
        out.append((r["score"], low <= 0.8, value - 1))
    return out

def report(name, a):
    if not a: return print(name, ": نمونه‌ای نیست")
    print(f"{name}: {len(a)} نمونه | ریزش ۲۰٪ یا بیشتر: {100*sum(x[1] for x in a)/len(a):.0f}% | میانگین بازده: {100*sum(x[2] for x in a)/len(a):.1f}%")

q = "&".join(f"paperTypes%5B{i}%5D={t}" for i, t in enumerate((1, 2)))
mw = real(f"{rp.API}ClosingPrice/GetMarketWatch?market=0&{q}&withBestLimits=false")["marketwatch"]
mw = sorted(mw, key=lambda x: x.get("qtc", 0), reverse=True)[:rp.TOP]
data = [x for s in mw for x in test(s)]
report("همه روزها", data)
report("امتیاز زیر ۴۰", [x for x in data if x[0] < 40])
report("امتیاز ۴۰ تا ۶۴", [x for x in data if 40 <= x[0] < 65])
report("امتیاز ۶۵ به بالا", [x for x in data if x[0] >= 65])
