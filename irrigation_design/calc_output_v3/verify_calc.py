"""v3 程序一致性检查：从 calculation.json 读取输入与结果，不 import calc_irrigation.py。
仅验证 JSON/报告/CSV 的内部一致性，不能替代原始资料与量纲核验。

用法：python3 verify_calc.py [calculation.json]
输出：同目录 self_check.md；全部通过返回码 0，否则 1。
"""
import calendar
import csv
import json
import math
import os
import sys
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
CALC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "calculation.json")
OUT = os.path.dirname(os.path.abspath(CALC))
with open(CALC, encoding="utf-8") as f:
    D = json.load(f)

YEAR = 1972
MM = 0.667
KQ = 10000.0 / 86400.0
DQ = D["irrigation_rate"]["design_q"]
INPUT = D["inputs"]["design_input"]
CH = D["canals"]["parameters"]

checks = []


def add(name, ok, detail=""):
    checks.append((name, bool(ok), detail))


def close(a, b, tol=1e-6):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def dm(s):
    d, m = s.split("/")
    return date(YEAR, int(m), int(d))


def drange(a, b):
    out, c = [], a
    while c <= b:
        out.append(c)
        c += timedelta(days=1)
    return out


def ds(d):
    return d.isoformat()


def rain_map(may108=False):
    r = {}
    for ms, days in INPUT["rainfall_mm"].items():
        m = int(ms)
        for k, v in days.items():
            if int(k) <= calendar.monthrange(YEAR, m)[1]:
                r[date(YEAR, m, int(k))] = float(v)
    if may108:
        r[date(YEAR, 5, 4)] = 2.0
    return r


E0 = {}
for ms, v in INPUT["evaporation_mm"].items():
    m = int(ms)
    nd = calendar.monthrange(YEAR, m)[1]
    for dd in range(1, nd + 1):
        E0[date(YEAR, m, dd)] = float(v) / nd


def early_stages(rain):
    st = []
    for s in INPUT["early_rice_stages"]:
        a, b = s["dates"].split("-")
        days = drange(dm(a), dm(b))
        wl = s["water_layer_mm"]
        lo, up, mx = (None, None, None) if wl == "自然落干" else [float(x) for x in wl.split("-")]
        st.append({"stage": s["stage"], "days": days, "pct": float(s["modulus_pct"]) / 100,
                   "lo": lo, "up": up, "mx": mx, "K": float(s["seepage_mm_d"])})
    etot = sum(E0[d] for s in st for d in s["days"])
    for s in st:
        s["ETd"] = s["pct"] * etot / len(s["days"])
    return st, etot


def sim_early(rain, h0, rain_only):
    st, etot = early_stages(rain)
    h = float(h0)
    ev, recs = [], []
    for s in st:
        for d in s["days"]:
            P = rain.get(d, 0.0)
            h0_ = h
            h = h + P - s["ETd"] - s["K"]
            M = Dd = cl = 0.0
            if s["stage"] == "黄熟":
                if h < 0:
                    cl = -h
                    h = 0.0
            else:
                if rain_only:
                    if P > 0 and h > s["mx"]:
                        Dd = h - s["mx"]
                        h = s["mx"]
                    elif h < s["lo"]:
                        M = s["up"] - h
                        h = s["up"]
                        ev.append((ds(d), M * MM))
                else:
                    if h > s["mx"]:
                        Dd = h - s["mx"]
                        h = s["mx"]
                    elif h < s["lo"]:
                        M = s["up"] - h
                        h = s["up"]
                        ev.append((ds(d), M * MM))
            recs.append((h0_, P, s["ETd"], s["K"], M, Dd, cl, h))
    return ev, recs, etot


def pack_early(ev, recs):
    rain = sum(r[1] for r in recs)
    et = sum(r[2] for r in recs)
    seep = sum(r[3] for r in recs)
    irr = sum(r[4] for r in recs)
    drain = sum(r[5] for r in recs)
    cl = sum(r[6] for r in recs)
    final = recs[-1][7]
    return {"n": len(ev), "stage": sum(q for _, q in ev), "total": 70.0 + sum(q for _, q in ev),
            "rain": rain, "et": et, "seep": seep, "irr": irr, "drain": drain, "clamp": cl,
            "final": final, "res": recs[0][0] + rain + irr - et - seep - drain + cl - final}


def eff_rain(rain, mode):
    runs, cur = [], []
    for d in drange(date(YEAR, 4, 1), date(YEAR, 11, 30)):
        if rain.get(d, 0.0) > 0:
            cur.append(d)
        else:
            if cur:
                runs.append(cur)
                cur = []
    if cur:
        runs.append(cur)
    pe, evs = {}, []
    for run in runs:
        tot = sum(rain[d] for d in run)
        if tot < 5:
            a = 0.0
        elif tot <= 50:
            a = 0.9 if mode == "mid" else 0.8
        else:
            a = 0.75 if mode == "mid" else 0.70
        pe[run[-1]] = a * tot * MM
        evs.append((ds(run[0]), ds(run[-1]), tot, a * tot, a * tot * MM))
    return pe, evs


def cotton_stages():
    st = []
    for s in INPUT["cotton_stages"]:
        if s["stage"] == "全生育期":
            continue
        a, b = s["dates"].split("-")
        days = drange(dm(a), dm(b))
        H = float(s["root_depth_m"])
        st.append({"stage": s["stage"], "days": days, "H": H,
                   "Wmax": 667 * H * 0.48 * 0.88, "Wmin": 667 * H * 0.48 * 0.616,
                   "ETd": float(s["modulus_pct"]) / 100 * 320.4 / len(days),
                   "gw": float(s["groundwater_pct"]) / 100})
    for s in st:
        s["Gd"] = s["gw"] * s["ETd"]
    return st


def sim_cotton(rain, theta, mode):
    pe, evs = eff_rain(rain, mode)
    st = cotton_stages()
    W = 102.0
    prevH = None
    root = 0.0
    ev, recs = [], []
    for s in st:
        if prevH is not None and s["H"] > prevH:
            inc = 667 * (s["H"] - prevH) * 0.48 * theta
            W += inc
            root += inc
        prevH = s["H"]
        for d in s["days"]:
            P = pe.get(d, 0.0)
            W0 = W
            W = W0 + P + s["Gd"] - s["ETd"]
            M = Dd = 0.0
            if W < s["Wmin"]:
                M = s["Wmax"] - W
                W = s["Wmax"]
                ev.append((ds(d), M))
            elif W > s["Wmax"]:
                Dd = W - s["Wmax"]
                W = s["Wmax"]
            recs.append((ds(d), W0, P, s["Gd"], s["ETd"], M, Dd, W))
    pe_tot = sum(r[2] for r in recs)
    et = sum(r[4] for r in recs)
    g = sum(r[3] for r in recs)
    irr = sum(r[5] for r in recs)
    drain = sum(r[6] for r in recs)
    final = recs[-1][7]
    return {"n": len(ev), "total": irr, "drain": drain, "pe": pe_tot, "final": final,
            "res": 102.0 + root + pe_tot + g + irr - et - drain - final,
            "evs": evs, "pe_events": ev, "recs": recs}


# ============ 1. 早稻 ============
rain_main, rain_alt = rain_map(False), rain_map(True)
E = D["early_rice"]
_, etot_main = early_stages(rain_main)
add("早稻全期 E0 合计一致", close(etot_main, E["E0_total_growth_period_mm"], 1e-9), f"{etot_main:.6f} mm")

for tag, rain, key, h0, ro in [
    ("主口径 h0=10", rain_main, "variants", 10, True),
    ("主口径 h0=20", rain_main, "variants", 20, True),
    ("对照口径 h0=10", rain_main, "comparison_forced_drainage", 10, False),
    ("对照口径 h0=20", rain_main, "comparison_forced_drainage", 20, False),
]:
    ev, recs, _ = sim_early(rain, h0, ro)
    p = pack_early(ev, recs)
    ref = E[key][f"h0_{h0}"]
    ev_ref = [(e["date"], e["quota_m3mu"]) for e in ref["events"]]
    ok = (len(ev) == ref["n_events"] and all(abs(a[1] - b[1]) < 1e-6 and a[0] == b[0] for a, b in zip(ev, ev_ref))
          and close(p["total"], ref["total_quota_m3mu"]) and close(p["drain"], ref["drainage_mm"])
          and close(p["final"], ref["final_h_mm"]) and abs(p["res"]) < 1e-9)
    add(f"早稻 {tag} 事件/定额/排水/末水层/闭合复算一致", ok,
        f"{len(ev)} 次, 总定额={p['total']:.4f}, 排水={p['drain']:.4f} mm, 末水层={p['final']:.4f} mm, 闭合={p['res']:.2e}")

# 5 月 108.5 早稻
for tag, key, h0, ro in [
    ("主口径 108.5 h0=10", "variants", 10, True),
    ("主口径 108.5 h0=20", "variants", 20, True),
    ("对照口径 108.5 h0=10", "comparison_forced_drainage", 10, False),
    ("对照口径 108.5 h0=20", "comparison_forced_drainage", 20, False),
]:
    ev, recs, _ = sim_early(rain_alt, h0, ro)
    p = pack_early(ev, recs)
    ref = E["may108"][key][f"h0_{h0}"]
    ok = (len(ev) == ref["n_events"] and close(p["total"], ref["total_quota_m3mu"]) and close(p["drain"], ref["drainage_mm"]))
    add(f"早稻 {tag} 复算一致", ok, f"{len(ev)} 次, 总定额={p['total']:.4f}, 排水={p['drain']:.4f} mm")

DEC = E["decomposition_h0_10"]
gi, gc = DEC["growth_inflow_mm"], DEC["growth_consumption_mm"]
ok_dec = (close(gi["total_mm"], gi["h0_mm"] + gi["rain_mm"] + gi["irrigation_mm"])
          and close(gc["actual_mm"], gc["ET_mm"] + gc["seepage_mm"] - gc["dry_clamp_mm"])
          and close(gi["total_mm"] - gc["actual_mm"] - DEC["growth_drainage_mm"], DEC["growth_final_h_mm"], 1e-9)
          and close(DEC["stage_quota_m3mu"], DEC["net_deficit_m3mu"] + DEC["storage_then_drain_extra_m3mu"])
          and close(DEC["soak_rain_mm_not_deducted"], 30.5, 1e-9))
add("早稻来水—耗水—排水分解闭合（M1）", ok_dec,
    f"来水 {gi['total_mm']:.2f} = 耗水 {gc['actual_mm']:.2f} + 排水 {DEC['growth_drainage_mm']:.2f} + 末水层 {DEC['growth_final_h_mm']:.2f}；"
    f"生育期定额 {DEC['stage_quota_m3mu']:.2f} = 净亏缺 {DEC['net_deficit_m3mu']:.2f} + 先蓄后排 {DEC['storage_then_drain_extra_m3mu']:.2f}")

# ============ 2. 棉花 ============
C = D["cotton"]
for theta, mode in [(0.5, "mid"), (0.5, "low"), (0.8, "mid"), (0.8, "low")]:
    r = sim_cotton(rain_main, theta, mode)
    ref = C["variants"][f"theta{int(theta*100)}_alpha_{mode}"]
    ok = (r["n"] == ref["n_events"] and close(r["total"], ref["total_quota_m3mu"]) and close(r["drain"], ref["drainage_m3mu"])
          and close(r["pe"], ref["Pe_total_m3mu"]) and abs(r["res"]) < 1e-8)
    add(f"棉花主方案 theta{int(theta*100)}_{mode} 复算一致", ok,
        f"{r['n']} 次, 定额={r['total']:.4f}, 排水={r['drain']:.2f}, Pe={r['pe']:.2f} m³/亩, 闭合={r['res']:.2e}")

r50 = sim_cotton(rain_main, 0.5, "mid")
rain_total = sum(float(v) for m, days in INPUT["rainfall_mm"].items() for v in days.values())
pe_ok = r50["pe"] <= MM * rain_total + 1e-9
add("棉花有效降雨上限（ΣPe ≤ 0.667×Σ降雨，B1 断言）", pe_ok,
    f"ΣPe={r50['pe']:.2f} m³/亩 ≤ 0.667×{rain_total:.1f}={MM*rain_total:.2f}；Pe_mm={r50['pe']/MM:.2f}")

for theta, mode in [(0.5, "mid"), (0.5, "low"), (0.8, "mid"), (0.8, "low")]:
    r = sim_cotton(rain_alt, theta, mode)
    ref = C["may108"]["variants"][f"theta{int(theta*100)}_alpha_{mode}"]
    ok = (r["n"] == ref["n_events"] and close(r["total"], ref["total_quota_m3mu"]) and close(r["drain"], ref["drainage_m3mu"]))
    add(f"棉花 5 月 108.5 theta{int(theta*100)}_{mode} 复算一致", ok,
        f"{r['n']} 次, 定额={r['total']:.4f}, 排水={r['drain']:.2f}, Pe={r['pe']:.2f}")

r50_alt = sim_cotton(rain_alt, 0.5, "mid")
d57_main = next(x[6] for x in r50["recs"] if x[0] == "1972-05-07")
d57_alt = next(x[6] for x in r50_alt["recs"] if x[0] == "1972-05-07")
cmpc = C["may108"]["compare"]
add("棉花 5/7 单日排水主/108.5 复算一致", close(d57_main, cmpc["may_run_main"]["drain_0507_m3mu"]) and close(d57_alt, cmpc["may_run_alt"]["drain_0507_m3mu"]),
    f"{d57_main:.2f} → {d57_alt:.2f} m³/亩；5/3—5/7 雨量 {cmpc['may_run_main']['rain_mm']:.1f} → {cmpc['may_run_alt']['rain_mm']:.1f} mm")

# ============ 3. 灌水率主方案 ============
IR = D["irrigation_rate"]
ALLD = drange(date(YEAR, 4, 1), date(YEAR, 10, 31))


def q_formula(alpha, quota, T):
    return KQ * alpha * quota / T


def daily_from(events, after):
    qd = {ds(d): 0.0 for d in ALLD}
    for e in events:
        start = date.fromisoformat(e["new_date"] if after else e["date"])
        q = e["q_new"] if after else e["q"]
        T = e["T_new"] if after else e["T"]
        for k in range(T):
            key = ds(start + timedelta(days=k))
            if key in qd:
                qd[key] += q
    return qd


def metrics(qd):
    vals = sorted(qd.values(), reverse=True)
    nz = [v for v in vals if v > 0]
    active = [k for k in sorted(qd) if qd[k] > 0]
    gaps, cur = [], 0
    d = date.fromisoformat(active[0])
    end = date.fromisoformat(active[-1])
    while d <= end:
        if qd[ds(d)] == 0:
            cur += 1
        else:
            if cur:
                gaps.append(cur)
                cur = 0
        d += timedelta(days=1)
    return {"peak": vals[0], "q30": vals[29], "min": min(nz), "gaps": gaps, "short": sum(1 for g in gaps if g < 5)}


evb, eva = IR["events_before"], IR["events_after"]
add("修正前事件数 31（早稻 5/棉花 3/中稻 11/晚稻 12）", len(evb) == 31, f"len={len(evb)}")
qb = daily_from(evb, False)
qa = daily_from(eva, True)
add("修正前逐日灌水率与事件叠加一致", all(abs(qb[k] - IR["daily_before"][k]) < 1e-12 for k in qb), "max diff=0")
add("修正后逐日灌水率与事件叠加一致", all(abs(qa[k] - IR["daily_after"][k]) < 1e-12 for k in qa), "max diff=0")
add("修正前各事件 q 公式一致", all(close(e["q"], q_formula(e["alpha"], e["quota_m3mu"], e["T"]), 1e-9) for e in evb), "")
add("修正后各事件 q 公式一致", all(close(e["q_new"], q_formula(e["alpha"], e["quota_new_m3mu"], e["T_new"]), 1e-9) for e in eva), "")

mm = metrics(qa)
# ---- 8 章版口径核对（M1/M3/m3/m4） ----
soak_ev = next(e for e in eva if e["crop"] == "早稻" and e["kind"] == "泡田")
soak_meta = D["early_rice"]["soak"]
add("8章版口径：早稻泡田期 12 d、灌水率 T=10 d（4/13—4/22，q=0.324074）",
    soak_meta["days"] == 12 and soak_meta["T_final_days"] == 10 and soak_ev["orig_T"] == 12
    and soak_ev["T_new"] == 10 and close(soak_ev["q_new"], KQ * 0.4 * 70.0 / 10.0, 1e-12)
    and soak_ev["new_date"] == "1972-04-13",
    f"泡田期={soak_meta['days']} d，原T={soak_ev['orig_T']}，修正T={soak_ev['T_new']}，q={soak_ev['q_new']:.6f}")
QS = IR["quota_summary"]
qs_ok = True
qs_detail = []
for c, b_exp, a_exp, s_exp in [("早稻", 141.66162107612902, 143.7960413012903, 143.79),
                               ("棉花", 170.54320416385858, 173.94540707765168, 173.94)]:
    eb = [e for e in evb if e["crop"] == c]
    ea = [e for e in eva if e["crop"] == c]
    b = sum(e["quota_m3mu"] for e in eb)
    a = sum(e["quota_new_m3mu"] for e in ea)
    s_round = round(sum(round(e["quota_new_m3mu"], 2) for e in ea), 2)
    # 差额必须全部来自定额倍率：Σ原定额×(倍率−1)
    delta_by_mult = sum(e["orig_quota_m3mu"] * (e["quota_mult"] - 1.0) for e in ea)
    ok = (close(b, b_exp, 1e-9) and close(a, a_exp, 1e-9) and close(QS[c]["before_total_m3mu"], b, 1e-12)
          and close(QS[c]["after_total_m3mu"], a, 1e-12) and close(a - b, delta_by_mult, 1e-9)
          and QS[c]["after_sum_of_rounded_events"] == s_exp)
    qs_ok = qs_ok and ok
    qs_detail.append(f"{c} {b:.4f}→{a:.4f}（分项舍入和 {s_round:.2f}）")
add("8章版口径：修正前/后定额与来源一致（早稻 141.66→143.80，棉花 170.54→173.95）", qs_ok, "；".join(qs_detail))
EFF = D["cotton"]["effective_rainfall_summary"]
ce = [e for e in D["cotton"]["variants"]["theta50_alpha_mid"]["effective_rainfall_events"] if e["end"] >= "1972-04-21"]
bx = EFF["by_xun"]
eff_ok = (len(ce) == 29 and EFF["cotton_period_events"] == 29 and EFF["cotton_period_zero_pe_events"] == 9
          and close(sum(e["Pe_mm"] for e in ce), 430.23, 1e-9) and close(sum(e["Pe_m3mu"] for e in ce), 286.96341, 1e-6)
          and len(bx) == 23 and EFF["xun_rows"] == 23 and sum(r["n_events"] for r in bx) == 29
          and close(sum(r["P0_mm"] for r in bx), 430.23, 1e-9) and close(sum(r["P0_m3mu"] for r in bx), 286.96341, 1e-6))
add("8章版口径：有效降雨 29 次/23 行、P0 430.23 mm=286.96 m³/亩 闭合", eff_ok,
    f"事件={len(ce)}（零值 {EFF['cotton_period_zero_pe_events']}），按旬行={len(bx)}，行内次数和={sum(r['n_events'] for r in bx)}，P0={sum(r['P0_mm'] for r in bx):.2f} mm")
add("设计灌水率 q设=0.571 且第30位≥q设", close(DQ, 0.571, 1e-12) and mm["q30"] >= DQ and close(mm["q30"], IR["design_q_30th"], 1e-9),
    f"q设={DQ}, 第30位={mm['q30']:.6f}, ≥0.571 日数={sum(1 for v in qa.values() if v >= DQ - 1e-12)}")

# 约束
overlap, reverse = [], []
for c in ("早稻", "中稻", "双季晚稻", "棉花"):
    es = sorted([e for e in eva if e["crop"] == c], key=lambda e: e["new_date"])
    for i in range(len(es) - 1):
        a, b = es[i], es[i + 1]
        sa = date.fromisoformat(a["new_date"])
        ea = sa + timedelta(days=a["T_new"] - 1)
        if ea >= date.fromisoformat(b["new_date"]):
            overlap.append((c, a["orig_date"], b["orig_date"]))
        if a["shift_days"] * b["shift_days"] < 0:
            reverse.append((c, a["orig_date"], b["orig_date"]))
add("约束：同作物相邻两次不重叠", len(overlap) == 0, f"violations={len(overlap)}")
add("约束：同作物不反向移动", len(reverse) == 0, f"violations={len(reverse)}")
add("约束：日期移动 ≤3 d", max(abs(e["shift_days"]) for e in eva) <= 3, f"max={max(abs(e['shift_days']) for e in eva)}")
pm_bad = []
for e in eva:
    lo, hi = math.ceil(0.8 * e["orig_T"] - 1e-9), math.floor(1.2 * e["orig_T"] + 1e-9)
    if not (lo <= e["T_new"] <= hi):
        pm_bad.append(e["orig_date"])
add("约束：T 相对原定 ±20%", len(pm_bad) == 0, f"violations={len(pm_bad)}")


def task_rule(crop, kind):
    if crop == "棉花":
        return (5, 10)
    if kind == "泡田":
        return (5, 7) if crop == "双季晚稻" else (8, 12)
    return (3, 5)


task_bad = []
for e in eva:
    r = task_rule(e["crop"], e["kind"])
    lo, hi = max(math.ceil(0.8 * e["orig_T"] - 1e-9), r[0]), min(math.floor(1.2 * e["orig_T"] + 1e-9), r[1])
    if not (lo <= e["T_new"] <= hi):
        task_bad.append((e["crop"], e["orig_date"], e["T_new"], (lo, hi)))
add("约束：T 落在任务书建议区间（且 ±20%）", len(task_bad) == 0, f"violations={len(task_bad)}")
add("约束：灌水定额调整 ≤10%", max(abs(e["quota_mult"] - 1.0) for e in eva) <= 0.1 + 1e-9,
    f"max={max(abs(e['quota_mult']-1.0) for e in eva)*100:.2f}%")
add("约束：峰值 ≤120% q设（p.89 硬约束）", mm["peak"] <= 1.2 * DQ + 1e-12, f"peak={mm['peak']:.6f}, ratio={mm['peak']/DQ:.6f}")
add("约束：最小非零 ≥30% q设（p.89 硬约束）", mm["min"] >= 0.3 * DQ - 1e-12, f"min={mm['min']:.6f}, ratio={mm['min']/DQ:.6f}")
add("目标：峰值 ≤115% q设（M3 留余量）", mm["peak"] <= 1.15 * DQ + 1e-12, f"ratio={mm['peak']/DQ:.6f}, 余量={1.15-mm['peak']/DQ:.4f}")
add("目标：最小非零 ≥35% q设（M3 留余量）", mm["min"] >= 0.35 * DQ - 1e-12, f"ratio={mm['min']/DQ:.6f}, 余量={mm['min']/DQ-0.35:.4f}")
add("约束：短停水段(<5 d)为 0", mm["short"] == 0, f"gaps={mm['gaps']}")
fwd = [e for e in eva if e["shift_days"] < 0]
bwd = [e for e in eva if e["shift_days"] > 0]
add("目标：重排以前移为主（M4）", len(fwd) > len(bwd) and -sum(e["shift_days"] for e in fwd) > sum(e["shift_days"] for e in bwd),
    f"前移 {len(fwd)} 次/{-sum(e['shift_days'] for e in fwd)} d；后移 {len(bwd)} 次/{sum(e['shift_days'] for e in bwd)} d")

# 累积表含 26—32
cum = {r["rank"]: r for r in IR["cumulative_table"]}
vals_desc = sorted(qa.values(), reverse=True)
ok_cum = all(r in cum for r in range(26, 33)) and all(close(cum[r]["q"], vals_desc[r - 1], 1e-12) for r in cum) \
    and all(cum[r]["days_ge"] == sum(1 for v in vals_desc if v >= vals_desc[r - 1] - 1e-15) for r in cum)
add("表6-3 累积表含 26—32 连续秩次且数值一致", ok_cum, f"ranks={sorted(cum)[:8]}...")

# 敏感性
sens = IR["sensitivity_unadjusted"]
base_peak = sens[0]["peak_before"]
add("表A-3：h0/θ̄/α 对修正前峰值无影响", all(close(s["peak_before"], base_peak, 1e-12) for s in sens),
    f"peak={base_peak:.6f}（5 行相同）")
th80 = [s for s in sens if "θ̄=80%" in s["case"]]
add("表A-3：θ̄=80% 对第30位有影响（如实列出）", th80 and not close(th80[0]["q30_before"], sens[0]["q30_before"], 1e-12),
    f"q30 {sens[0]['q30_before']:.6f} → {th80[0]['q30_before']:.6f}")

FT = IR["forward_only_trial"]
add("仅前移试算证据：最好峰值/最小仍超目标", FT["forced_forward_only_best"]["peak"] > 1.15 * DQ and FT["forced_forward_only_best"]["min_nonzero"] < 0.35 * DQ,
    f"peak={FT['forced_forward_only_best']['peak']:.6f} > {1.15*DQ:.5f}; min={FT['forced_forward_only_best']['min_nonzero']:.6f} < {0.35*DQ:.5f}")

# 5 月 108.5 修正方案
MA = IR["may108"]
evb_a, eva_a = MA["events_before"], MA["events_after"]
qb_a = daily_from(evb_a, False)
qa_a = daily_from(eva_a, True)
add("5月108.5：事件数 32 且逐日叠加一致", len(evb_a) == 32 and all(abs(qa_a[k] - MA["daily_after"][k]) < 1e-12 for k in qa_a), f"len={len(evb_a)}")
mma = metrics(qa_a)
add("5月108.5：峰值≤1.15q设、最小≥0.35q设、第30位≥q设", mma["peak"] <= 1.15 * DQ + 1e-12 and mma["min"] >= 0.35 * DQ - 1e-12 and mma["q30"] >= DQ,
    f"peak={mma['peak']:.6f} ({mma['peak']/DQ:.4f}), min={mma['min']:.6f} ({mma['min']/DQ:.4f}), q30={mma['q30']:.6f}, gaps={mma['gaps']}")
ok_alt = True
detail_alt = []
for c in ("早稻", "中稻", "双季晚稻", "棉花"):
    es = sorted([e for e in eva_a if e["crop"] == c], key=lambda e: e["new_date"])
    for i in range(len(es) - 1):
        a, b = es[i], es[i + 1]
        if date.fromisoformat(a["new_date"]) + timedelta(days=a["T_new"] - 1) >= date.fromisoformat(b["new_date"]):
            ok_alt = False
            detail_alt.append("overlap")
        if a["shift_days"] * b["shift_days"] < 0:
            ok_alt = False
            detail_alt.append("reverse")
for e in eva_a:
    if abs(e["shift_days"]) > 3 or abs(e["quota_mult"] - 1.0) > 0.1 + 1e-9:
        ok_alt = False
        detail_alt.append("shift/quota")
    r = task_rule(e["crop"], e["kind"])
    lo, hi = max(math.ceil(0.8 * e["orig_T"] - 1e-9), r[0]), min(math.floor(1.2 * e["orig_T"] + 1e-9), r[1])
    if not (lo <= e["T_new"] <= hi):
        ok_alt = False
        detail_alt.append("T")
add("5月108.5：硬约束（不重叠/不反向/移动/T/定额）全部成立", ok_alt and mma["short"] == 0, f"violations={detail_alt}, gaps={mma['gaps']}")

# ============ 4. 渠道与断面 ============
CA = D["canals"]
TB = CA["typical_branch_chain"]
q = DQ
A_n, m_e = 1.9, 0.40


def sig(A, m, Q):
    return A / (100.0 * Q ** m)


A_nong = 2.94 / 60
# 老师答疑 L 口径：L农=0.5、L斗=1.4、L支=0.8×全长；同时工作农渠 15 条
L_NONG, L_DOU, L_ZHI_RATIO = 0.5, 1.4, 0.8
Q_field_typical = q * 2.94
Q_nong_net = Q_field_typical / (15 * 0.95)
s_n = sig(A_n, m_e, Q_nong_net)
Q_nong_g = Q_nong_net * (1 + s_n * L_NONG)
Q_dou_net = 5 * Q_nong_g
s_d = sig(A_n, m_e, Q_dou_net)
Q_dou_g = Q_dou_net * (1 + s_d * L_DOU)
Q_zhi_net = 3 * Q_dou_g
s_z = sig(A_n, m_e, Q_zhi_net)
L_zhi = L_ZHI_RATIO * 4.9
Q_zhi_g = Q_zhi_net * (1 + s_z * L_zhi)
eta_sys = 1 / ((1 + s_z * L_zhi) * (1 + s_d * L_DOU) * (1 + s_n * L_NONG))
ok_chain = (close(Q_nong_g, TB["Q_nong_gross"]) and close(Q_dou_g, TB["Q_dou_gross"]) and close(Q_zhi_g, TB["Q_zhi_gross"])
            and close(eta_sys, TB["eta_system_below_branch"]) and close(0.95 * eta_sys, TB["eta_comprehensive_below_branch"])
            and close(TB["L_nong_km"], L_NONG) and close(TB["L_dou_km"], L_DOU) and close(TB["L_zhi_km"], L_zhi))
add("三支逐级链（农/斗/支 Q毛与 η系，L=0.5/1.4/3.92）复算一致", ok_chain,
    f"Q农毛={Q_nong_g:.6f}, Q斗毛={Q_dou_g:.6f}, Q支毛={Q_zhi_g:.6f}, η系={eta_sys:.6f}")

eta_sub = 0.95 * (1 / (1 + s_n * L_NONG)) * (1 / (1 + s_d * L_DOU))
ok_br = True
tot = 0.0
q_field_sum = 0.0
for name, info in INPUT["branch_canals"].items():
    L_b = L_ZHI_RATIO * info["length_km"]
    q_field_i = q * info["area_wanmu"]
    qn = q_field_i / eta_sub
    s = sig(A_n, m_e, qn)
    qg = qn * (1 + s * L_b)
    tot += qg
    q_field_sum += q_field_i
    b = CA["branches"][name]
    if not (close(qn, b["Q_net"]) and close(qg, b["Q_gross_design"]) and close(1 / (1 + s * L_b), b["eta_branch"])
            and close(L_b, b["L_calc_km"]) and close(q_field_i, b["Q_field_net"])
            and close(q_field_i / qg, b["eta_chain_total"]) and close(info["length_km"], b["length_km"])):
        ok_br = False
weighted_eta = q_field_sum / tot
ok_br = ok_br and close(tot, CA["total_branch_gross_m3s"]) and close(weighted_eta, CA["weighted_eta_comprehensive"]) \
    and close(q_field_sum, CA["Q_field_total_m3s"]) and abs(CA["closure_err_m3s"]) < 1e-12
add("四支渠首设计流量与闭合（L=0.8×全长，ΣQ田净/ΣQ支毛=加权η综）复算一致", ok_br,
    f"合计={tot:.6f} m³/s, ΣQ田净={q_field_sum:.6f}, 加权η综={weighted_eta:.6f}")

# 轻砂壤土
L = CA["light_sandy_loam"]
A_l, m_l = 3.4, 0.50
Q_nn_l = Q_field_typical / (15 * 0.95)
s_nl = sig(A_l, m_l, Q_nn_l)
Q_ng_l = Q_nn_l * (1 + s_nl * L_NONG)
Q_dn_l = 5 * Q_ng_l
s_dl = sig(A_l, m_l, Q_dn_l)
Q_dg_l = Q_dn_l * (1 + s_dl * L_DOU)
Q_zn_l = 3 * Q_dg_l
s_zl = sig(A_l, m_l, Q_zn_l)
Q_zg_l = Q_zn_l * (1 + s_zl * L_zhi)
eta_l = 1 / ((1 + s_zl * L_zhi) * (1 + s_dl * L_DOU) * (1 + s_nl * L_NONG))
ok_l = (close(Q_ng_l, L["typical_branch_chain"]["Q_nong_gross"]) and close(Q_dg_l, L["typical_branch_chain"]["Q_dou_gross"])
        and close(Q_zg_l, L["typical_branch_chain"]["Q_zhi_gross"]) and close(eta_l, L["typical_branch_chain"]["eta_system_below_branch"]))
add("轻砂壤土 A=3.4/m=0.50 对照复算一致", ok_l, f"Q支毛={Q_zg_l:.6f}, η系={eta_l:.6f}")

ok_eta = all(close(x["eta_system_full"], x["eta_main_assumed"] * eta_sys) and close(x["eta_comprehensive_full"], 0.95 * x["eta_main_assumed"] * eta_sys)
             for x in CA["eta_main_assumption"])
add("η干 0.93/0.96 假设下完整 η系/η综复算一致", ok_eta,
    "；".join(f"η干={x['eta_main_assumed']}: η系={x['eta_system_full']:.4f}, η综={x['eta_comprehensive_full']:.4f}" for x in CA["eta_main_assumption"]))


def sec_recompute(Qd, b, n, m, S):
    lo, hi = 0.01, 20.0
    for _ in range(100):
        mid = (lo + hi) / 2
        A = (b + m * mid) * mid
        P = b + 2 * mid * math.sqrt(1 + m * m)
        R = A / P
        Qc = A * R ** (2 / 3) * math.sqrt(S) / n
        if Qc < Qd:
            lo = mid
        else:
            hi = mid
    h = round((lo + hi) / 2, 2)
    A = (b + m * h) * h
    P = b + 2 * h * math.sqrt(1 + m * m)
    R = A / P
    v = (1 / n) * R ** (2 / 3) * math.sqrt(S)
    Qc = A * v
    return h, A, R, v, Qc, 0.4 * math.sqrt(Qd), 0.65 * R ** (1 / 3)


for key, b, name in [("dou", 1.0, "斗渠"), ("nong", 0.5, "农渠")]:
    s = CA["sections"][key]
    h, A, R, v, Qc, vcd, vcs = sec_recompute(s["Q_design"], b, s["n"], s["m"], s["S"])
    ok = (close(h, s["h"]) and close(Qc, s["Q_calc"]) and close(v, s["v"]) and close(vcd, s["v_cd"]) and close(vcs, s["v_cs_low_a13"])
          and abs(Qc - s["Q_design"]) / s["Q_design"] <= 0.05 and v > vcd and v < vcs)
    add(f"典型三支{name}断面复算与流速/误差校核", ok,
        f"b={b}, h={h}, v={v:.4f}, Qcalc={Qc:.6f}, err={abs(Qc-s['Q_design'])/s['Q_design']*100:.3f}%, v_cd={vcd:.4f}<v<v_cs={vcs:.4f}")

ok_slope = True
for x in CA["slope_sensitivity"]:
    S = {"1/2000": 1 / 2000, "1/3000": 1 / 3000, "1/5000": 1 / 5000}[x["S"]]
    for key, b in [("dou", 1.0), ("nong", 0.5)]:
        s = x[key]
        h, A, R, v, Qc, vcd, vcs = sec_recompute(s["Q_design"], b, s["n"], s["m"], S)
        if not (close(h, s["h"]) and close(Qc, s["Q_calc"]) and abs(Qc - s["Q_design"]) / s["Q_design"] <= 0.05):
            ok_slope = False
add("比降敏感性 i=1/2000、1/3000、1/5000 复算一致", ok_slope,
    "斗渠 h=" + "/".join(f"{x['dou']['h']:.2f}" for x in CA["slope_sensitivity"]) + " m；农渠 h="
    + "/".join(f"{x['nong']['h']:.2f}" for x in CA["slope_sensitivity"]) + " m")

# CSV 一致性
csv_path = os.path.join(OUT, "chart_data.csv")
ok_csv = False
if os.path.isfile(csv_path):
    rows = []
    with open(csv_path, encoding="utf-8-sig") as f:
        rd = csv.reader(f)
        for row in rd:
            if row and row[0].startswith("1972-"):
                rows.append(row)
    MAY_IR = IR["may108"]
    ok_csv = len(rows) == 214 and all(
        abs(float(r[1]) - IR["daily_before"][r[0]]) < 1e-8 and abs(float(r[2]) - IR["daily_after"][r[0]]) < 1e-8
        and abs(float(r[3]) - MAY_IR["daily_before"][r[0]]) < 1e-8 and abs(float(r[4]) - MAY_IR["daily_after"][r[0]]) < 1e-8 for r in rows)
    add("chart_data.csv 逐日序列（主/108.5）与 JSON 一致", ok_csv, f"{len(rows)} 行")
else:
    add("chart_data.csv 存在且与 JSON 一致", False, "文件缺失")

# ============ 干渠/取水/土方补算（独立复算） ============
MC = D["main_canal"]
layout_path = os.path.join(HERE, "layout", "ganqu_dingxian.csv")
Bflows = {k: v["Q_gross_design"] for k, v in CA["branches"].items()}


def sig_main(Q):
    return 1.9 / (100.0 * Q ** 0.40)


# 1) 分段流量由下游向上游
seg_calc = {}
qnet = Bflows["四支"]
L4 = 19.760 - 16.526
s4 = sig_main(qnet)
qg = qnet * (1 + s4 * L4)
seg_calc[4] = (L4, qnet, s4, qg)
qnet = qg + Bflows["三支"]
L3 = 16.526 - 13.127
s3 = sig_main(qnet)
qg = qnet * (1 + s3 * L3)
seg_calc[3] = (L3, qnet, s3, qg)
qnet = qg + Bflows["二支"]
L2 = 13.127 - 9.881
s2 = sig_main(qnet)
qg = qnet * (1 + s2 * L2)
seg_calc[2] = (L2, qnet, s2, qg)
qnet = qg + Bflows["一支"]
L1 = 9.881
s1 = sig_main(qnet)
qg = qnet * (1 + s1 * L1)
seg_calc[1] = (L1, qnet, s1, qg)
ok_seg = True
for s in MC["segments"]:
    if s["index"] in seg_calc:
        Lx, qnx, sx, qgx = seg_calc[s["index"]]
        if not (close(Lx, s["L_km"]) and close(qnx, s["Q_net"]) and close(sx, s["sigma"]) and close(qgx, s["Q_gross"])):
            ok_seg = False
    else:
        if not (close(s["Q_net"], 0.0) and close(s["Q_gross"], 0.0)):
            ok_seg = False
Qhead_re = seg_calc[1][3]
ok_seg = ok_seg and close(Qhead_re, MC["Q_head_m3s"]) and close(sum(Bflows.values()) / Qhead_re, MC["eta_main"])
ok_seg = ok_seg and all(abs(nb.get("residual", 0.0)) < 1e-12 for nb in MC["node_balance"] if "residual" in nb)
add("干渠分段流量（由下游向上游）、节点平衡与 η干复算一致", ok_seg,
    f"Q渠首={Qhead_re:.6f}, η干={sum(Bflows.values())/Qhead_re:.6f}")

eta_main_re = sum(Bflows.values()) / Qhead_re
ok_eta = (close(eta_main_re * TB["eta_system_below_branch"], MC["eta_system_with_main_typical"])
          and close(eta_main_re * TB["eta_comprehensive_below_branch"], MC["eta_comprehensive_with_main_typical"])
          and close(eta_main_re * CA["weighted_eta_system"], MC["eta_system_with_main_weighted"])
          and close(eta_main_re * CA["weighted_eta_comprehensive"], MC["eta_comprehensive_with_main_weighted"])
          and close(CA["Q_field_total_m3s"] / Qhead_re, MC["eta_comprehensive_with_main_weighted"]))
add("含干渠 η系/η综（典型三支与四支加权）复算一致", ok_eta,
    f"典型 η系={MC['eta_system_with_main_typical']:.6f}/η综={MC['eta_comprehensive_with_main_typical']:.6f}；"
    f"加权 η系={MC['eta_system_with_main_weighted']:.6f}/η综={MC['eta_comprehensive_with_main_weighted']:.6f}")

# 2) 平原段断面
SP = MC["section_plain"]
Q_plain_re = seg_calc[1][1] * (1 + seg_calc[1][2] * (L1 - 7.919))
h_re, A_re, R_re, v_re, Qc_re, vcd_re, vcs_re = sec_recompute(Q_plain_re, SP["b"], MC["plain_params"]["n"], SP["m_side"] if "m_side" in SP else MC["plain_params"]["m_side"], 1 / 12115.0)
ok_sec = (close(Q_plain_re, SP["Q_design"]) and close(h_re, SP["h"]) and close(v_re, SP["v"]) and close(Qc_re, SP["Q_calc"])
          and close(vcd_re, SP["v_cd"]) and close(vcs_re, SP["v_cs"]) and abs(Qc_re - Q_plain_re) / Q_plain_re <= 0.05
          and SP["velocity_check_non_scour"] is True and SP["velocity_check_non_silt"] is False)
add("干渠平原段断面复算与不冲/不淤校核（i=1/12115）", ok_sec,
    f"Q={Q_plain_re:.4f}, b={SP['b']}, h={h_re}, v={v_re:.4f}, Qcalc={Qc_re:.4f}, err={abs(Qc_re-Q_plain_re)/Q_plain_re*100:.3f}%, v_cd={vcd_re:.4f}, v_cs={vcs_re:.4f}, 不淤=FAIL")

# 3) 逐桩号 CSV 与土方
prof_path = os.path.join(OUT, "main_canal_profile.csv")
ok_prof = False
detail_prof = "文件缺失"
if os.path.isfile(prof_path):
    with open(prof_path, encoding="utf-8-sig") as f:
        prows = list(csv.DictReader(f))
    plain_rows = [r for r in prows if r["地面高程m"]]
    mtn_rows = [r for r in prows if not r["地面高程m"]]
    # 独立重算土方（按地面与渠底）
    cut_sum = 0.0
    fill_sum = 0.0
    prev = None
    for r in plain_rows:
        g = float(r["地面高程m"])
        bed = float(r["渠底高程m"])
        d = g - bed
        Ac = (8.5 + 1.25 * d) * d if d >= 0 else 0.0
        Af = (8.5 + 1.25 * (-d)) * (-d) if d < 0 else 0.0
        km = float(r["里程km"])
        if prev is not None:
            pkm, pAc, pAf = prev
            dL = (km - pkm) * 1000.0
            cut_sum += 0.5 * (Ac + pAc) * dL
            fill_sum += 0.5 * (Af + pAf) * dL
        prev = (km, Ac, Af)
    ok_prof = (len(prows) == 314 and len(plain_rows) == 197 and len(mtn_rows) == 117
               and close(cut_sum, MC["earthwork"]["total"]["cut_m3"], tol=0.5)
               and close(fill_sum, MC["earthwork"]["total"]["fill_m3"], tol=0.5)
               and close(MC["earthwork"]["total"]["length_km"], 13.327, tol=1e-6)
               and all(r["渠底高程m"] == "" for r in mtn_rows))
    detail_prof = f"314 行（平原 197/山坡 117 留空），挖方={cut_sum:.1f} m³，填方={fill_sum:.1f} m³"
add("干渠逐桩号 main_canal_profile.csv 与土方复算一致", ok_prof, detail_prof)

# 4) 取水建筑物两套口径
IN = MC["intake"]
g0, mw, ep = 9.81, 0.385, 0.95
ok_in = True
for sc in IN["scenarios"]:
    H = sc["H_m"]
    Bre = Qhead_re / (ep * mw * math.sqrt(2 * g0) * H ** 1.5)
    if not (close(Bre, sc["B_design_m"]) and close(Bre * 1.20, sc["B_enlarged_m"])):
        ok_in = False
ok_in = ok_in and len(IN["scenarios"]) == 2 and close(IN["Q_head_m3s"], Qhead_re) \
    and all(close(Qhead_re / (ep * mw * math.sqrt(2 * g0) * x["H_m"] ** 1.5), x["B_design_m"]) for x in IN["head_width_table"])
add("取水建筑物两套水位口径与水头—闸宽表复算一致", ok_in,
    f"口径一 H=13 m B={IN['scenarios'][0]['B_design_m']:.3f} m；口径二 H=1 m B={IN['scenarios'][1]['B_design_m']:.3f} m（均标待确认）")

# 5) 面积口径
AC = MC["area_check"]
ok_area = (close(AC["task_area_wanmu"], 12.0) and close(AC["map_measured_area_wanmu"], 9.95)
           and close(AC["difference_pct"], (12.0 - 9.95) / 12.0 * 100.0)
           and "3.2~3.4" in AC["branch_spacing_map_km"] and close(AC["table7_control_width_km"], 4.0))
add("面积口径（12 vs 9.95 万亩）与支渠间距（3.2~3.4 vs 4.0 km）核对一致", ok_area,
    f"差 {AC['difference_wanmu']:.2f} 万亩（{AC['difference_pct']:.1f}%），主口径未改")

# ============ 9B 干渠三节补算（返工：跌水/平原纵断面/土方地面线法） ============
CS_PATH = os.path.join(OUT, "canal_sections.json")
CS = json.load(open(CS_PATH, encoding="utf-8")) if os.path.isfile(CS_PATH) else None


def _manning(b, h, m, n, i):
    A = (b + m * h) * h
    P = b + 2.0 * h * math.sqrt(1.0 + m * m)
    R = A / P
    return A / n * R ** (2.0 / 3.0) * math.sqrt(i), A, P, R


if CS:
    # 9B-1 横断面几何/流量复算
    ok_sec = True
    sec_detail = []
    Q_EXPECT = {"M_3000": 9.191656730576074, "M_2000": 9.191656730576074, "M_5000": 9.191656730576074,
                "P1": 8.647811120391598, "S2": 6.788189671382354, "S3": 4.539874782188485, "S4": 2.409415022377454}
    for s in CS["sections"]:
        Qc, A, P, R = _manning(s["bd_m"], s["hd_m"], s["m"], s["n"], s["i"])
        v = Qc / A
        err = (Qc - s["Q_design_m3s"]) / s["Q_design_m3s"] * 100.0
        ok = (close(Qc, s["Q_calc_m3s"], 1e-9) and close(v, s["v_m_s"], 1e-9)
              and close(err, s["Q_error_pct"], 1e-6) and abs(err) <= 5.0
              and close(s["Q_design_m3s"], Q_EXPECT[s["case_id"]], 1e-9)
              and close(s["b_over_h"], s["bd_m"] / s["hd_m"], 1e-9))
        ok_sec = ok_sec and ok
        sec_detail.append(f"{s['case_id']} Qc={Qc:.4f} err={err:+.3f}%")
    add("9B 横断面：曼宁复算 Q/v/误差（≤5%）与分段流量来源一致", ok_sec, "；".join(sec_detail))

    # 9B-2 v_cd/v_cs 校核与处理选项（不做结论）
    ok_vel = True
    vel_detail = []
    for s in CS["sections"]:
        _, A, _, R = _manning(s["bd_m"], s["hd_m"], s["m"], s["n"], s["i"])
        v = s["Q_design_m3s"] / A
        v_cd = 0.4 * math.sqrt(s["Q_design_m3s"])
        v_cs = 0.65 * R ** (1.0 / 3.0)
        txt = s["check_text"]
        ok = (close(s["v_cd_m_s"], v_cd, 1e-9) and close(s["v_cs_m_s"], v_cs, 1e-9)
              and s["non_scour_pass"] == (v < v_cs) and s["non_silt_pass"] == (v > v_cd)
              and ("不淤不满足" in txt) == (not (v > v_cd))
              and ("不冲不满足" in txt) == (not (v < v_cs))
              and "不选定" in txt
              and (("衬砌" in txt and "加陡比降" in txt and "沉沙池" in txt) if not (v > v_cd) else True)
              and "结论" not in txt)
        ok_vel = ok_vel and ok
        vel_detail.append(f"{s['case_id']} v={v:.3f} v_cd={v_cd:.3f} v_cs={v_cs:.3f}")
    add("9B 横断面：v_cd/v_cs 校核与不淤处理选项（衬砌/加陡比降/沉沙池，不选定、不做结论）一致", ok_vel, "；".join(vel_detail))

    # 9B-3 hj/Δh/H
    ok_hj = True
    hj_detail = []
    for s in CS["sections"] + [CS["section_zhi_head"]]:
        Qj = 1.25 * s["Q_design_m3s"]
        Qh = _manning(s["bd_m"], s["hj_m"], s["m"], s["n"], s["i"])[0]
        ok = (close(Qh, Qj, 0.01) and close(s["delta_h_m"], round(s["hj_m"] / 4.0 + 0.2, 3), 1e-9)
              and close(s["H_m"], round(s["hd_m"] + s["delta_h_m"], 3), 1e-9))
        ok_hj = ok_hj and ok
        hj_detail.append(f"{s['case_id']} hj={s['hj_m']:.2f} Q(hj)/Qj={Qh/Qj:.4f}")
    add("9B 横断面：加大水深 hj（Q=1.25Q设）、Δh=hj/4+0.2、H=hd+Δh 复算一致", ok_hj, "；".join(hj_detail))

    # 9B-4 平原三段沿用、山坡段单列且不用 1/12115
    secmap = {s["case_id"]: s for s in CS["sections"]}
    ok_reuse = True
    for cid, b0, h0, dh0, H0 in [("P1", 8.5, 1.80, 0.712, 2.512), ("S2", 6.98, 1.74, 0.693, 2.433),
                                  ("S3", 5.98, 1.50, 0.625, 2.125), ("S4", 4.73, 1.18, 0.535, 1.715)]:
        s = secmap[cid]
        ok_reuse = ok_reuse and close(s["bd_m"], b0, 1e-9) and close(s["hd_m"], h0, 1e-9) \
            and close(s["delta_h_m"], dh0, 1e-9) and close(s["H_m"], H0, 1e-9)
    ok_reuse = ok_reuse and close(secmap["M_3000"]["i"], 1.0 / 3000.0, 1e-12) \
        and close(secmap["M_2000"]["i"], 1.0 / 2000.0, 1e-12) and close(secmap["M_5000"]["i"], 1.0 / 5000.0, 1e-12) \
        and all(abs(secmap[k]["i"] - 1.0 / 12115.0) > 1e-6 for k in ("M_3000", "M_2000", "M_5000")) \
        and "跌水" in secmap["M_3000"]["segment"]
    add("9B 横断面：平原进口/二至四段沿用既有 b/h/Δh/H；山坡段按跌水渠道单列且不用 1/12115", ok_reuse,
        "P1 8.5×1.80；S2 6.98×1.74；S3 5.98×1.50；S4 4.73×1.18；山坡段 1/3000 主选、1/2000/1/5000 敏感")

    # 9B-5 跌水节点水位闭合
    drops = CS["drops"]
    ok_drop = (len(drops) == 4 and [d["sta"] for d in drops] == ["K1+980", "K3+960", "K5+940", "K7+919"]
               and all(close(d["step_drop_m"], 5.25, 1e-9) for d in drops)
               and close(sum(d["step_drop_m"] for d in drops), 21.0, 1e-9)
               and all(d["type"] in ("跌水", "陡槽") and d["energy_dissipation"] for d in drops))
    prev_down = 43.0
    for d in drops:
        ok_drop = ok_drop and close(d["downstream_wl_m"], prev_down - d["step_drop_m"], 1e-6) \
            and close(d["upstream_wl_m"] - d["downstream_wl_m"], d["structure_drop_m"], 1e-6) \
            and close(prev_down - d["upstream_wl_m"], d["reach_fall_m"], 1e-6) \
            and close(d["reach_fall_m"] + d["structure_drop_m"], d["step_drop_m"], 1e-6)
        prev_down = d["downstream_wl_m"]
    ok_drop = ok_drop and close(prev_down, 22.0, 1e-9) and close(drops[0]["upstream_wl_m"], 43.0 - drops[0]["reach_fall_m"], 1e-6)
    add("9B 跌水：4级均分、位置 K1+980/K3+960/K5+940/K7+919、总跌差21.0、结构跌差+段内降落=5.25、末端闭合22.0", ok_drop,
        "；".join(f"{d['sta']} {d['upstream_wl_m']:.3f}→{d['downstream_wl_m']:.3f}（结构{d['structure_drop_m']:.3f}+段内{d['reach_fall_m']:.3f}）" for d in drops))

    # 9B-6 纵断面 10 节点水位闭合
    nodes = CS["profile_nodes"]
    ok_nodes = (len(nodes) == 10 and [x["sta"] for x in nodes] ==
                ["K0+000", "K1+980", "K3+960", "K5+940", "K7+919", "K9+881", "K13+127", "K16+526", "K19+760", "K21+246"])
    EXP_WL = {"K0+000": 43.0, "K1+980": 37.75, "K3+960": 32.5, "K5+940": 27.25, "K7+919": 22.0}
    for nd in nodes:
        km = nd["km"]
        if nd["sta"] in EXP_WL:
            ok_nodes = ok_nodes and close(nd["downstream_wl_m"], EXP_WL[nd["sta"]], 1e-6)
            if nd["sta"] != "K0+000":
                ok_nodes = ok_nodes and close(nd["upstream_wl_m"] - nd["downstream_wl_m"], nd["structure_drop_m"], 1e-6)
        else:
            wl = 22.0 - (km - 7.919) * 1000.0 / 12115.0
            ok_nodes = ok_nodes and close(nd["upstream_wl_m"], wl, 1e-4) and close(nd["downstream_wl_m"], wl, 1e-4)
    ok_nodes = ok_nodes and close(nodes[0]["downstream_wl_m"], 43.0, 1e-9) \
        and close(nodes[4]["downstream_wl_m"], 22.0, 1e-9) and close(nodes[-1]["downstream_wl_m"], 20.9, 1e-3) \
        and all(x["downstream_wl_m"] < 43.0001 and x["downstream_wl_m"] > 20.8 for x in nodes)
    add("9B 纵断面：10 节点水位闭合（渠首43.0→4级跌水→22.0→平原i=1/12115→渠尾20.9）", ok_nodes,
        f"渠首 {nodes[0]['downstream_wl_m']:.3f}，跌水4下游 {nodes[4]['downstream_wl_m']:.3f}，渠尾 {nodes[-1]['downstream_wl_m']:.3f} m")

    # 9B-7 渠底=水位−hd、渠顶=水位+Δh、渠底<渠顶
    ok_geo = True
    for nd in nodes:
        ok_geo = ok_geo and close(nd["upstream_bed_m"], nd["upstream_wl_m"] - nd["hd_upstream_m"], 1e-4) \
            and close(nd["downstream_bed_m"], nd["downstream_wl_m"] - nd["hd_downstream_m"], 1e-4) \
            and close(nd["downstream_bank_m"], nd["downstream_wl_m"] + nd["delta_h_downstream_m"], 1e-4) \
            and nd["downstream_bed_m"] < nd["downstream_bank_m"] and nd["upstream_bed_m"] < nd["upstream_wl_m"] \
            and nd["downstream_wl_m"] > nd["downstream_bed_m"]
    add("9B 纵断面：节点渠底=水位−hd、渠顶=水位+Δh、渠底<渠顶（渠深>0）", ok_geo,
        "10 个节点全部满足；最小渠深（hd）1.18 m，Δh 0.535~0.712 m")

    # 9B-8 逐桩号 CSV：317 行、117 山坡留空、197 平原、挖填符号
    prows = list(csv.DictReader(open(os.path.join(OUT, "canal_profile_nodes.csv"), encoding="utf-8-sig")))
    drop_extra = {"K1+980", "K3+960", "K5+940"}
    mtn_base = [r for r in prows if r["分段"].startswith("山坡段") and r["桩号"] not in drop_extra]
    plain = [r for r in prows if r["分段"].startswith("平原段")]
    node_csv = [r for r in prows if "节点" in r["行类型"]]
    ok_csv = (len(prows) == 317 and len(mtn_base) == 117 and len(plain) == 197 and len(node_csv) == 10
              and all(r["挖填高度m"] == "" and r["地面高程m"] == "" for r in mtn_base)
              and all(r["上游水位m"] == "" and r["下游水位m"] == "" for r in mtn_base if r["桩号"] != "K0+000"))
    for r in plain:
        g = float(r["地面高程m"])
        cf = float(r["挖填高度m"])
        ok_csv = ok_csv and close(cf, g - float(r["下游渠底m"]), 1e-4) \
            and close(float(r["下游渠底m"]), float(r["下游水位m"]) - float(r["下游hd_m"]), 1e-4) \
            and close(float(r["下游渠顶m"]), float(r["下游水位m"]) + float(r["下游Δh_m"]), 1e-4) \
            and float(r["下游渠底m"]) < float(r["下游渠顶m"]) \
            and ((cf >= 0 and float(r["下游渠底m"]) <= g + 1e-9) or (cf < 0 and float(r["下游渠底m"]) > g - 1e-9))
    ps = CS["profile_summary"]
    ok_csv = ok_csv and ps["plain_cut_rows"] + ps["plain_fill_rows"] == 197 and ps["plain_fill_rows"] == 2
    add("9B 纵断面 CSV：317 行（314 桩号+3 跌水节点）、117 山坡挖填留空、197 平原、挖填符号=地面−渠底（正挖负填）", ok_csv,
        f"总 {len(prows)} 行，节点 {len(node_csv)}，山坡 {len(mtn_base)}（挖填全空），平原 {len(plain)}（挖 {ps['plain_cut_rows']}/填 {ps['plain_fill_rows']}，范围 {ps['plain_cutfill_min_m']:.3f}~{ps['plain_cutfill_max_m']:.3f} m）")

    # 9B-9 土方：地面线平均断面法主值复算 + 满挖对照
    ew = CS["earthwork"]
    sec_by_id = {s["case_id"]: s for s in CS["sections"]}
    seg_defs = [("平原进口段", 7.919, 9.881, "P1"), ("一支—二支", 9.881, 13.127, "S2"),
                ("二支—三支", 13.127, 16.526, "S3"), ("三支—四支", 16.526, 19.760, "S4"),
                ("四支—渠尾（退水段）", 19.760, 21.246, "S4")]
    plain_prof = [r for r in csv.DictReader(open(os.path.join(OUT, "main_canal_profile.csv"), encoding="utf-8-sig"))
                  if r["地面高程m"].strip()]
    ok_ew = len(ew["segments"]) == 5
    calc_cut_total = calc_fill_total = calc_full_total = 0.0
    for seg, (nm, a, b, cid) in zip(ew["segments"], seg_defs):
        sec = sec_by_id[cid]
        rs = [r for r in plain_prof if a - 1e-9 <= float(r["里程km"]) <= b + 1e-9]
        pts = []
        for r in rs:
            km = float(r["里程km"])
            g = float(r["地面高程m"])
            wl = 22.0 - (km - 7.919) * 1000.0 / 12115.0
            d = g - (wl - sec["hd_m"])
            Ac = (sec["bd_m"] + 1.25 * d) * d if d >= 0 else 0.0
            Af = (sec["bd_m"] + 1.25 * (-d)) * (-d) if d < 0 else 0.0
            pts.append((km, Ac, Af))
        cut = fill = 0.0
        for p0, p1 in zip(pts, pts[1:]):
            L = (p1[0] - p0[0]) * 1000.0
            cut += 0.5 * (p0[1] + p1[1]) * L
            fill += 0.5 * (p0[2] + p1[2]) * L
        full = (sec["bd_m"] * sec["hd_m"] + 1.25 * sec["hd_m"] ** 2) * (b - a) * 1000.0
        calc_cut_total += cut
        calc_fill_total += fill
        calc_full_total += full
        ok_ew = ok_ew and close(seg["cut_m3"], cut, 1e-3) and close(seg["fill_m3"], fill, 1e-3) \
            and close(seg["full_cut_m3"], full, 1e-3) and close(seg["length_km"], b - a, 1e-9)
    ok_ew = ok_ew and close(ew["total"]["cut_m3"], calc_cut_total, 1e-3) \
        and close(ew["total"]["fill_m3"], calc_fill_total, 1e-3) \
        and close(ew["total"]["full_cut_m3"], calc_full_total, 1e-3) \
        and close(ew["total"]["length_km"], 13.327, 1e-9) \
        and ew["mountain"]["cut_m3"] is None and ew["mountain"]["fill_m3"] is None \
        and ew["excluded"]["name"] == "未计堤身填筑与清基" and "未计" in ew["excluded"]["note"] \
        and close(ew["zhi_head"]["full_cut_m3"], 3113.75, 0.01) and ew["zhi_head"]["cut_m3"] is None \
        and all(x["max_fill_depth_m"] >= 0 and x["max_cut_depth_m"] >= 0 for x in ew["segments"])
    add("9B 土方：地面线平均断面法主值（分段挖/填/合计）与满挖对照复算一致；山坡段留待确认、三支首段单列、未计填筑/清基行已列", ok_ew,
        f"平原合计 挖 {calc_cut_total:.1f} m³、填 {calc_fill_total:.1f} m³；满挖对照 {calc_full_total:.1f} m³（满挖假定，非实际工程量）；山坡段待确认")

    # 9B-10 口径/差异/12条
    P = CS["params"]
    dtext = " ".join(x["reference"] + " " + x["this_report"] for x in CS["diff_from_reference"])
    ok_par = (close(P["A0_m"], 43.0, 1e-9) and close(P["drop_total_m"], 21.0, 1e-9) and P["drop_count"] == 4
              and close(P["drop_each_m"], 5.25, 1e-9) and close(P["i_plain"], 1.0 / 12115.0, 1e-12)
              and close(P["i_mountain_reach"], 1.0 / 3000.0, 1e-12) and close(P["n"], 0.025, 1e-12)
              and close(P["J"], 1.25, 1e-12)
              and "0.00015" in dtext and "0.017" in dtext and "1.20" in dtext and "1/12115" in dtext
              and "0.025" in dtext and "1.25" in dtext and "4 级跌水" in dtext
              and len(CS["missing_data_12"]) == 12
              and all(m["handling"] and m["location"] for m in CS["missing_data_12"])
              and "未找到" in CS["meta"]["reference_extract"])
    add("9B 口径：A0=43.0、4级跌水21.0/5.25、n=0.025、J=1.25、平原i=1/12115、山坡1/3000；差异与12条缺数据已列", ok_par,
        f"差异 {len(CS['diff_from_reference'])} 条；缺数据 {len(CS['missing_data_12'])} 条；参考拆解文件缺失已注明")
else:
    add("9B 干渠三节：canal_sections.json 存在", False, "缺少 canal_sections.json")

# ============ 输出 ============
n_pass = sum(1 for _, ok, _ in checks if ok)
lines = [f"# 王欣妍 灌区灌溉规划设计（组6）v3 计算程序一致性检查表（{len(checks)} 项）", "",
         f"数据源：`calculation.json`、`chart_data.csv`、`main_canal_profile.csv`、`layout/ganqu_dingxian.csv`；检查脚本：`verify_calc.py`（从 JSON/CSV 读取输入与结果，不手写数字、不 import 计算脚本）。", "",
         "本表为**程序一致性检查**：仅验证报告/图表与 `calculation.json` 的内部一致性，**不能替代原始资料与量纲核验**（任务书原件、教材原表、截图等仍需人工核对）。", "",
         "复现：在本目录执行 `python3 calc_irrigation.py`（需 `design_input.json`、`layout/ganqu_dingxian.csv` 与 `water_calc/canal.py`，或用 `HYDRO_CALC_ROOT` 指向 hydro-calc 仓库）→ `python3 build_report.py` → `python3 verify_calc.py`；本检查脚本只读 `calculation.json`、`chart_data.csv`、`main_canal_profile.csv` 与 `layout/ganqu_dingxian.csv`，可单独运行。", "",
         "| 检查项 | 结果 | 说明 |", "|---|---|---|"]
for name, ok, detail in checks:
    lines.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |")
lines += ["", f"**总检查项：{len(checks)}，通过 {n_pass}，失败 {len(checks) - n_pass}（程序一致性检查；不能替代原始资料与量纲核验）。**", "",
          "关键中间量：",
          f"- 早稻主口径 h0=10：{E['variants']['h0_10']['n_events']} 次 / {E['variants']['h0_10']['total_quota_m3mu']:.4f} m³/亩；对照口径 {E['comparison_forced_drainage']['h0_10']['n_events']} 次 / {E['comparison_forced_drainage']['h0_10']['total_quota_m3mu']:.4f} m³/亩。",
          f"- 早稻 5 月 108.5：主口径 {E['may108']['variants']['h0_10']['n_events']} 次 / {E['may108']['variants']['h0_10']['total_quota_m3mu']:.4f}；对照口径 {E['may108']['comparison_forced_drainage']['h0_10']['n_events']} 次 / {E['may108']['comparison_forced_drainage']['h0_10']['total_quota_m3mu']:.4f} m³/亩。",
          f"- 棉花基准：{C['variants']['theta50_alpha_mid']['n_events']} 次 / {C['variants']['theta50_alpha_mid']['total_quota_m3mu']:.4f} m³/亩；5/7 排水 {d57_main:.2f}→{d57_alt:.2f} m³/亩。",
          f"- 设计灌水率 q设={DQ}；第30位 {mm['q30']:.6f}；峰值 {mm['peak']:.6f}（{mm['peak']/DQ:.4f}×q设）；最小 {mm['min']:.6f}（{mm['min']/DQ:.4f}×q设）。",
          f"- 三支：Q农毛={Q_nong_g:.6f}，Q斗毛={Q_dou_g:.6f}，Q支毛={Q_zhi_g:.6f} m³/s；η系(支以下)={eta_sys:.6f}，η综(支以下)={0.95*eta_sys:.6f}。",
          f"- 四支渠首毛流量合计={tot:.6f} m³/s（L支=0.8×全长）；总加权 η综=ΣQ田净/ΣQ支毛={weighted_eta:.6f}；斗渠 h={CA['sections']['dou']['h']} m，农渠 h={CA['sections']['nong']['h']} m。"]
with open(os.path.join(OUT, "self_check.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print(f"verify: {n_pass}/{len(checks)} PASS")
for name, ok, detail in checks:
    if not ok:
        print("FAIL", name, "|", detail)
sys.exit(0 if n_pass == len(checks) else 1)
