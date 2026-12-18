"""v2 灌水率修正方案搜索（读取 calc_output_v2/calculation.json 的修正前事件）。

在教材 p.89 硬约束内离散搜索：位移 ±3 d、T ±20% 内整数天、定额 0.90~1.10；
固定关键结构（早晚稻泡田、中稻 7/22 避峰），输出 CORRECTIONS 字典与指标。
"""
import json, math, random, sys
from datetime import date, timedelta

CALC = sys.argv[1] if len(sys.argv) > 1 else \
    "/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/irrigation_design/calc_output_v2/calculation.json"
with open(CALC, encoding="utf-8") as f:
    D = json.load(f)
IR = D["irrigation_rate"]
K_Q = D["meta"]["constants"]["K_Q"]
CROPS = ["早稻", "中稻", "双季晚稻", "棉花"]
EVENTS = IR["events_before"]

def T_options(T):
    lo = max(1, math.ceil(0.8 * T - 1e-9)); hi = math.floor(1.2 * T + 1e-9)
    return list(range(lo, hi + 1))

def make_state():
    st = []
    for e in EVENTS:
        st.append({"crop": e["crop"], "kind": e["kind"], "date": date.fromisoformat(e["date"]),
                   "quota": e["quota_m3mu"], "alpha": e["alpha"], "T": e["T"],
                   "shift": 0, "Tnew": e["T"], "mult": 1.0, "locked": False})
    # 关键结构锁定
    for e in st:
        if e["crop"] == "早稻" and e["kind"] == "泡田":
            e["locked"] = True
        if e["crop"] == "中稻" and e["kind"] == "泡田":
            e["locked"] = True
        if e["crop"] == "双季晚稻" and e["kind"] == "泡田":
            e["locked"] = True; e["Tnew"] = 6; e["mult"] = 0.9
        if e["crop"] == "中稻" and e["date"] == date(1972, 7, 22):
            e["locked"] = True; e["shift"] = 3; e["Tnew"] = 4
    return st

def check_same_crop(st):
    viol = 0
    for c in CROPS:
        es = sorted([e for e in st if e["crop"] == c], key=lambda e: e["date"])
        for i in range(len(es) - 1):
            if es[i]["shift"] * es[i + 1]["shift"] < 0:
                viol += 1
        for i, a in enumerate(es):
            s = a["date"] + timedelta(days=a["shift"])
            end = s + timedelta(days=int(a["Tnew"]) - 1)
            if i + 1 < len(es):
                sb = es[i + 1]["date"] + timedelta(days=es[i + 1]["shift"])
                if end >= sb:
                    viol += 1
    return viol

START, END = date(1972, 4, 1), date(1972, 10, 31)
ALL_DAYS = []
d = START
while d <= END:
    ALL_DAYS.append(d); d += timedelta(days=1)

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
        if qd.get(d, 0.0) == 0:
            cur += 1
        else:
            if cur:
                inner.append(cur); cur = 0
    short = [g for g in inner if g < 5]
    return dict(q30=q30, peak=peak, ratio=peak / q30, minnz=minnz, minratio=minnz / q30,
                short=len(short), gaps=inner)

def cost(st, m):
    pen = 0.0
    if m["ratio"] > 1.2:
        pen += 50 * (m["ratio"] - 1.2)
    if m["minratio"] < 0.3:
        pen += 50 * (0.3 - m["minratio"])
    pen += 20 * m["short"]
    for e in st:
        if e["locked"]:
            continue
        pen += 0.03 * abs(e["shift"]) + 0.05 * max(0, e["shift"])
        pen += 0.03 * abs(e["Tnew"] - e["T"])
        pen += 0.10 * abs(e["mult"] - 1.0) / 0.1
    return pen + 0.1 * m["ratio"]

random.seed(int(sys.argv[2]) if len(sys.argv) > 2 else 2029)
best = None
for restart in range(50):
    st = make_state()
    for _ in range(120):
        e = random.choice([x for x in st if not x["locked"]])
        old = (e["shift"], e["Tnew"], e["mult"])
        r = random.random()
        if r < 0.5: e["shift"] = max(-3, min(3, e["shift"] + random.choice([-1, 1])))
        elif r < 0.8: e["Tnew"] = random.choice(T_options(e["T"]))
        else: e["mult"] = random.choice([0.9, 0.95, 1.0, 1.05, 1.1])
        if check_same_crop(st) > 0:
            e["shift"], e["Tnew"], e["mult"] = old
    m = metrics(st); cur = cost(st, m)
    for it in range(5000):
        e = random.choice([x for x in st if not x["locked"]])
        old = (e["shift"], e["Tnew"], e["mult"])
        r = random.random()
        if r < 0.5: e["shift"] = max(-3, min(3, e["shift"] + random.choice([-1, 1])))
        elif r < 0.8: e["Tnew"] = random.choice(T_options(e["T"]))
        else: e["mult"] = random.choice([0.9, 0.95, 1.0, 1.05, 1.1])
        if check_same_crop(st) > 0:
            e["shift"], e["Tnew"], e["mult"] = old
            continue
        m = metrics(st); sc = cost(st, m)
        Temp = max(0.003, 0.04 * (1 - it / 5000))
        if sc <= cur or random.random() < math.exp((cur - sc) / Temp):
            cur = sc
            if best is None or sc < best[0]:
                best = (sc, m, [dict(x) for x in st])
        else:
            e["shift"], e["Tnew"], e["mult"] = old

sc, m, st = best
print("cost", round(sc, 4))
print("metrics", {k: (round(v, 6) if isinstance(v, float) else v) for k, v in m.items() if k != "gaps"})
print("gaps", m["gaps"])
print("CORRECTIONS = {")
for e in st:
    if e["locked"]:
        continue
    if e["shift"] != 0 or e["Tnew"] != e["T"] or e["mult"] != 1.0:
        print(f'    ("{e["crop"]}", "{e["date"].isoformat()}"): ({e["shift"]:+d}, {e["Tnew"]}, {e["mult"]}),  # {e["kind"]}')
print("}")
print("locked:")
for e in st:
    if e["locked"]:
        print(f'    ("{e["crop"]}", "{e["date"].isoformat()}"): ({e["shift"]:+d}, {e["Tnew"]}, {e["mult"]}),  # {e["kind"]} locked')
# 输出修正后逐日段
qd = daily_q(st)
cur = None
for d in ALL_DAYS:
    v = qd.get(d, 0.0)
    if cur is None or abs(v - cur[2]) > 1e-9:
        if cur: print(f"  {cur[0].month}/{cur[0].day}~{cur[1].month}/{cur[1].day}: {cur[2]:.6f} ({cur[3]}d)")
        cur = [d, d, v, 1]
    else:
        cur[1] = d; cur[3] += 1
if cur: print(f"  {cur[0].month}/{cur[0].day}~{cur[1].month}/{cur[1].day}: {cur[2]:.6f} ({cur[3]}d)")
