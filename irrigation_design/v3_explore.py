"""v3 修正方案搜索试验：任务书 T 区间 + peak<=1.15*q设(0.571) + min>=0.35*q设 + 优先前移。"""
import json, math, random, sys, calendar
from datetime import date, timedelta

INP = json.load(open("/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/irrigation_design/design_input.json", encoding="utf-8"))
YEAR = 1972
MM = 0.667
K_Q = 10000.0 / 86400.0
ALPHA = {"早稻": 0.40, "中稻": 0.50, "双季晚稻": 0.55, "棉花": 0.25}
CROPS = ["早稻", "中稻", "双季晚稻", "棉花"]

RAIN = {}
for ms, days in INP["rainfall_mm"].items():
    m = int(ms); nd = calendar.monthrange(YEAR, m)[1]
    for ds, v in days.items():
        if int(ds) <= nd:
            RAIN[date(YEAR, m, int(ds))] = float(v)
E0M = {int(k): float(v) for k, v in INP["evaporation_mm"].items()}
E0 = {}
for m in range(4, 12):
    nd = calendar.monthrange(YEAR, m)[1]
    for d in range(1, nd + 1):
        E0[date(YEAR, m, d)] = E0M[m] / nd

def pd(s):
    dd, mm = s.split("/"); return date(YEAR, int(mm), int(dd))
def drange(a, b):
    o, c = [], a
    while c <= b: o.append(c); c += timedelta(1)
    return o

ES = []
for s in INP["early_rice_stages"]:
    d1, d2 = s["dates"].split("-"); days = drange(pd(d1), pd(d2))
    ES.append(dict(stage=s["stage"], days=days, pct=float(s["modulus_pct"]) / 100,
                   wl=s["water_layer_mm"], K=float(s["seepage_mm_d"])))
ETOT = sum(E0[d] for s in ES for d in s["days"])
for s in ES: s["ETd"] = s["pct"] * ETOT / len(s["days"])

def sim_early(h0, rain_only=True, rain_alt=False):
    def rain(d):
        if rain_alt and d == date(1972, 5, 4): return 2.0
        return RAIN.get(d, 0.0)
    h = h0; ev = []
    for s in ES:
        nat = s["stage"] == "黄熟"
        if not nat: lo, up, mx = map(float, s["wl"].split("-"))
        for d in s["days"]:
            P = rain(d); h = h + P - s["ETd"] - s["K"]
            if nat:
                if h < 0: h = 0.0
            else:
                if rain_only:
                    if P > 0 and h > mx: h = mx
                    elif h < lo: ev.append((d, (up - h) * MM)); h = up
                else:
                    if h > mx: h = mx
                    elif h < lo: ev.append((d, (up - h) * MM)); h = up
    return ev

# 棉花
CS = []
for s in INP["cotton_stages"]:
    if s["stage"] == "全生育期": continue
    d1, d2 = s["dates"].split("-"); days = drange(pd(d1), pd(d2))
    CS.append(dict(stage=s["stage"], days=days, pct=float(s["modulus_pct"]) / 100,
                   gw=float(s["groundwater_pct"]) / 100, H=float(s["root_depth_m"])))
CET = 2.67 * 120.0
for s in CS:
    s["ETd"] = s["pct"] * CET / len(s["days"])
    s["Wmax"] = 667 * s["H"] * 0.48 * 0.88
    s["Wmin"] = 667 * s["H"] * 0.48 * 0.616

def eff_rain(rain_alt=False):
    def rain(d):
        if rain_alt and d == date(1972, 5, 4): return 2.0
        return RAIN.get(d, 0.0)
    dates = sorted(d for d in set(RAIN) | {date(1972, 5, 4)} if date(YEAR, 4, 1) <= d <= date(YEAR, 11, 30))
    runs, cur = [], []
    for d in dates:
        if rain(d) > 0: cur.append(d)
        else:
            if cur: runs.append(cur); cur = []
    if cur: runs.append(cur)
    pe = {}
    for run in runs:
        tot = sum(rain(d) for d in run)
        a = 0.0 if tot < 5 else (0.9 if tot <= 50 else 0.75)
        pe[run[-1]] = a * tot * MM
    return pe

def sim_cotton(theta=0.5, rain_alt=False):
    pe = eff_rain(rain_alt); W = 102.0; ev = []; prevH = None
    for s in CS:
        if prevH is not None and s["H"] > prevH:
            W += 667 * (s["H"] - prevH) * 0.48 * theta
        prevH = s["H"]
        for d in s["days"]:
            P = pe.get(d, 0.0); G = s["gw"] * s["ETd"]
            W = W + P + G - s["ETd"]
            if W < s["Wmin"]:
                ev.append((d, s["Wmax"] - W)); W = s["Wmax"]
            elif W > s["Wmax"]:
                W = s["Wmax"]
    return ev

def build_events(rain_alt=False, rain_only=True):
    ev = [dict(crop="早稻", kind="泡田", date=date(1972, 4, 13), quota=70.0, T=12)]
    for d, m in sim_early(10.0, rain_only, rain_alt):
        ev.append(dict(crop="早稻", kind="生育期", date=d, quota=m, T=5))
    for d, m in sim_cotton(0.5, rain_alt):
        ev.append(dict(crop="棉花", kind="生育期", date=d, quota=m, T=10))
    for r in INP["middle_rice_schedule"]:
        d = pd(r["date"]); q = float(r["quota"])
        if "泡田" in r["order"]: ev.append(dict(crop="中稻", kind="泡田", date=d, quota=q, T=10))
        else: ev.append(dict(crop="中稻", kind="生育期", date=d, quota=q, T=5))
    late = sorted(INP["late_rice_schedule"], key=lambda r: pd(r["date"]))
    ld = [pd(r["date"]) for r in late]
    for i, r in enumerate(late):
        d = ld[i]; q = float(r["quota"])
        if "泡田" in r["order"]: ev.append(dict(crop="双季晚稻", kind="泡田", date=d, quota=q, T=7))
        else:
            gap = (ld[i + 1] - d).days if i + 1 < len(ld) else 999
            ev.append(dict(crop="双季晚稻", kind="生育期", date=d, quota=q, T=5 if gap >= 5 else 4))
    for e in ev:
        e["alpha"] = ALPHA[e["crop"]]
        e["q"] = K_Q * e["alpha"] * e["quota"] / e["T"]
    ev.sort(key=lambda e: (e["date"], CROPS.index(e["crop"]), e["kind"]))
    return ev

def T_range(e):
    T = e["T"]
    lo = max(1, math.ceil(0.8 * T - 1e-9)); hi = math.floor(1.2 * T + 1e-9)
    if e["crop"] == "棉花":
        rule = (5, 10)
    elif e["kind"] == "泡田":
        rule = (5, 7) if e["crop"] == "双季晚稻" else (8, 12)
    else:
        rule = (3, 5)
    lo = max(lo, rule[0]); hi = min(hi, rule[1])
    return lo, hi

START, END = date(1972, 4, 1), date(1972, 10, 31)
ALL_DAYS = drange(START, END)

def make_state(events):
    st = []
    for e in events:
        lo, hi = T_range(e)
        st.append(dict(crop=e["crop"], kind=e["kind"], date=e["date"], quota=e["quota"],
                       alpha=e["alpha"], T=e["T"], lo=lo, hi=hi,
                       shift=0, Tnew=e["T"], mult=1.0))
    return st

def same_crop_viol(st):
    v = 0
    for c in CROPS:
        es = sorted([e for e in st if e["crop"] == c], key=lambda e: e["date"])
        for i in range(len(es) - 1):
            if es[i]["shift"] * es[i + 1]["shift"] < 0: v += 1
        for i, a in enumerate(es):
            s = a["date"] + timedelta(days=a["shift"])
            end = s + timedelta(days=int(a["Tnew"]) - 1)
            if i + 1 < len(es):
                sb = es[i + 1]["date"] + timedelta(days=es[i + 1]["shift"])
                if end >= sb: v += 1
    return v

def daily_q(st):
    qd = {}
    for e in st:
        s = e["date"] + timedelta(days=e["shift"])
        q = K_Q * e["alpha"] * e["quota"] * e["mult"] / e["Tnew"]
        for k in range(int(e["Tnew"])):
            dd = s + timedelta(days=k)
            qd[dd] = qd.get(dd, 0.0) + q
    return qd

def metrics(st):
    qd = daily_q(st)
    vals = sorted([qd.get(d, 0.0) for d in ALL_DAYS], reverse=True)
    q30, peak = vals[29], vals[0]
    nz = [qd[d] for d in ALL_DAYS if qd.get(d, 0.0) > 0]
    minnz = min(nz)
    first = next(i for i, d in enumerate(ALL_DAYS) if qd.get(d, 0.0) > 0)
    last = len(ALL_DAYS) - 1 - next(i for i, d in enumerate(reversed(ALL_DAYS)) if qd.get(d, 0.0) > 0)
    inner, cur = [], 0
    for d in ALL_DAYS[first:last + 1]:
        if qd.get(d, 0.0) == 0: cur += 1
        else:
            if cur: inner.append(cur); cur = 0
    if cur: inner.append(cur)
    return dict(q30=q30, peak=peak, minnz=minnz, short=sum(1 for g in inner if g < 5), gaps=inner)

QS = 0.571
def cost(st, m, w_shift=1.0):
    pen = 0.0
    if m["peak"] > 1.15 * QS: pen += 3000 * (m["peak"] - 1.15 * QS)
    if m["minnz"] < 0.35 * QS: pen += 1000 * (0.35 * QS - m["minnz"])
    if m["q30"] < QS: pen += 1000 * (QS - m["q30"])
    if m["q30"] > 0.5725: pen += 300 * (m["q30"] - 0.5725)
    pen += 50 * m["short"]
    pen += 400 * same_crop_viol(st)
    for e in st:
        pen += 0.02 * abs(e["shift"]) + w_shift * 0.15 * max(0, e["shift"]) - 0.03 * max(0, -e["shift"])
        pen += 0.02 * abs(e["Tnew"] - e["T"])
        pen += 0.05 * abs(e["mult"] - 1.0) / 0.1
    return pen + 0.5 * m["peak"]

def search(events, seed=1, restarts=40, iters=6000, w_shift=1.0, freeze=None):
    random.seed(seed)
    best = None
    for _ in range(restarts):
        st = make_state(events)
        for _ in range(80):
            e = random.choice(st)
            old = (e["shift"], e["Tnew"], e["mult"])
            r = random.random()
            if r < 0.5: e["shift"] = max(-3, min(3, e["shift"] + random.choice([-1, 1])))
            elif r < 0.8: e["Tnew"] = random.randint(e["lo"], e["hi"])
            else: e["mult"] = random.choice([0.9, 0.95, 1.0, 1.05, 1.1])
        m = metrics(st); cur = cost(st, m, w_shift)
        for it in range(iters):
            e = random.choice(st)
            old = (e["shift"], e["Tnew"], e["mult"])
            r = random.random()
            if r < 0.5: e["shift"] = max(-3, min(3, e["shift"] + random.choice([-1, 1])))
            elif r < 0.8: e["Tnew"] = random.randint(e["lo"], e["hi"])
            else: e["mult"] = random.choice([0.9, 0.95, 1.0, 1.05, 1.1])
            m = metrics(st); sc = cost(st, m, w_shift)
            Temp = max(0.002, 0.05 * (1 - it / iters))
            if sc <= cur or random.random() < math.exp((cur - sc) / Temp):
                cur = sc
                if best is None or sc < best[0]:
                    best = (sc, m, [dict(x) for x in st])
            else:
                e["shift"], e["Tnew"], e["mult"] = old
    return best

if __name__ == "__main__":
    ev = build_events()
    print("events", len(ev))
    for e in ev:
        print(f"{e['crop']:<6}{e['kind']:<4}{e['date']} T={e['T']} m={e['quota']:.3f} q={e['q']:.5f} T_range={T_range(e)}")
    for w in (1.0, 3.0, 10.0):
        best = search(ev, seed=7, restarts=int(sys.argv[1]) if len(sys.argv) > 1 else 12, iters=4000, w_shift=w)
        sc, m, st = best
        pos = [(e["date"], e["shift"]) for e in st if e["shift"] > 0]
        neg = [(e["date"], e["shift"]) for e in st if e["shift"] < 0]
        print(f"\nw_shift={w} cost={sc:.4f} peak={m['peak']:.6f} (ratio {m['peak']/QS:.4f}) q30={m['q30']:.6f} min={m['minnz']:.6f} (ratio {m['minnz']/QS:.4f}) gaps={m['gaps']}")
        print("  +shift", pos, " -shift", neg)
        print("  changed:")
        for e in st:
            if e["shift"] or e["Tnew"] != e["T"] or e["mult"] != 1.0:
                print(f"    {e['crop']:<6}{e['kind']:<4}{e['date']} shift={e['shift']:+d} T {e['T']}->{e['Tnew']} mult={e['mult']}")
