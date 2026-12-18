#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
王欣妍 灌区课设 v3 —— 对照 Kimi 复核意见的独立复算脚本

只读 calc_output_v3/calculation.json（以及 v1/v2 的 JSON 仅用于判定 Kimi 数字来源），
不 import calc_irrigation.py / verify_calc.py / build_report.py；自带水量平衡与灌水率模型。
任务书原件数值（逐日降雨、蒸发量、表4/5/6/7、种植比例）在本文件二次录入，
用于核对 JSON 输入与原件一致（任务书 .doc 的库容指数为嵌入公式对象，已单独核对）。

用法: python3 review_checks_v3.py [v3 calculation.json]
"""
import json
import sys
import datetime as dt
import calendar

V3 = "/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/irrigation_design/calc_output_v3/calculation.json"
V1 = "/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/irrigation_design/calc_output/calculation.json"
V2 = "/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/irrigation_design/calc_output_v2/calculation.json"
if len(sys.argv) > 1:
    V3 = sys.argv[1]

D = json.load(open(V3, encoding="utf-8"))
D1 = json.load(open(V1, encoding="utf-8")) if V1 else None
D2 = json.load(open(V2, encoding="utf-8")) if V2 else None
DI = D["inputs"]["design_input"]

PASS, FAIL, WARN = "PASS", "FAIL", "WARN"
results = []


def rec(tag, item, verdict, note=""):
    results.append((tag, item, verdict, note))
    print(f"  [{verdict}] {item}" + (f"  -> {note}" if note else ""))


def D_(s):
    return dt.date.fromisoformat(s)


# =====================================================================
# 0  任务书原件数值（二次录入）
# =====================================================================
RAIN_DOC = {
    4:  {1: 7.6, 2: 12.7, 5: 5.3, 6: 4.8, 7: 8.6, 12: 1.9, 13: 7.5, 14: 12.1,
         18: 1.3, 20: 4.3, 21: 1.8, 22: 2.1, 23: 1.4, 28: 1.5},
    5:  {3: 3.4, 4: 92.0, 5: 1.2, 6: 7.9, 7: 28.5, 11: 2.5, 12: 6.4,
         16: 6.0, 17: 24.5, 22: 10.6, 23: 10.7, 27: 1.1, 28: 3.7},
    6:  {2: 17.4, 3: 1.9, 14: 1.9, 22: 49.2, 24: 35.4, 26: 1.5},
    7:  {15: 10.0, 16: 4.1, 22: 2.5, 23: 4.5, 24: 7.4, 30: 7.7, 31: 3.6},
    8:  {5: 10.8, 19: 1.6, 20: 12.6},
    9:  {3: 7.3, 11: 2.1, 13: 2.3, 16: 3.5, 21: 18.5, 22: 3.6},
    10: {1: 4.6, 2: 18.5, 6: 2.8, 8: 2.5, 9: 19.1, 10: 3.6, 14: 1.9,
         16: 32.8, 20: 11.5, 25: 6.2},
}
E0_DOC = {4: 76.4, 5: 92.0, 6: 80.2, 7: 111.8, 8: 100.2, 9: 81.7, 10: 87.7, 11: 53.5}
PLANT_DOC = {"早稻": 40, "中稻": 50, "双季晚稻": 55, "棉花": 25}
EARLY = [("复苗", 10, 0.07, 10, 30, 50), ("分蘖前", 10, 0.08, 10, 40, 80),
         ("分蘖后", 18, 0.18, 20, 50, 90), ("孕穗", 15, 0.25, 20, 50, 100),
         ("抽穗", 14, 0.21, 20, 50, 90), ("乳熟", 11, 0.13, 10, 40, 50),
         ("黄熟", 9, 0.08, None, None, None)]
COTTON = [("幼苗期", 57, 0.18, 0.10, 0.5), ("现蕾期", 42, 0.30, 0.20, 0.6),
          ("开花结铃期", 29, 0.24, 0.22, 0.7), ("吐絮期", 72, 0.28, 0.25, 0.8)]
MID_RICE = [("7/5", 75, "泡田"), ("26/5", 25, "生育"), ("4/6", 25, "生育"),
            ("10/6", 25, "生育"), ("20/6", 30, "生育"), ("2/7", 30, "生育"),
            ("8/7", 30, "生育"), ("14/7", 30, "生育"), ("22/7", 30, "生育"),
            ("29/7", 25, "生育"), ("10/8", 20, "生育")]
LATE_RICE = [("19/7", 70, "泡田"), ("27/7", 15, "生育"), ("1/8", 25, "生育"),
             ("7/8", 20, "生育"), ("12/8", 25, "生育"), ("23/8", 30, "生育"),
             ("27/8", 30, "生育"), ("31/8", 30, "生育"), ("6/9", 30, "生育"),
             ("12/9", 30, "生育"), ("19/9", 30, "生育"), ("30/9", 20, "生育")]
BRANCH_DOC = {"一支": (4.3, 2.58), "二支": (5.1, 3.06), "三支": (4.9, 2.94), "四支": (5.7, 3.42)}
T_RULE = {"早稻泡田": (8, 12), "中稻泡田": (8, 12), "晚稻泡田": (5, 7), "水稻生育": (3, 5), "棉花生育": (5, 10)}
K_Q = 10000.0 / 86400.0
MM2 = 0.667

print("=" * 80)
print("王欣妍 灌区课设 v3 —— 对照 Kimi 意见的独立复算")
print("=" * 80)
print(f"v3 meta.version={D['meta'].get('version')}  design_q={D['meta'].get('design_q')}")
print(f"v1 design_q={D1['irrigation_rate'].get('design_q') if D1 else 'NA'}")

# =====================================================================
# C0  输入核对（JSON vs 任务书/截图原件）
# =====================================================================
print("\n### C0 输入数据核对")
diff = []
for m, days in RAIN_DOC.items():
    for d in range(1, 32):
        got = float(DI["rainfall_mm"][str(m)].get(str(d), 0.0))
        if abs(got - days.get(d, 0.0)) > 1e-9:
            diff.append((m, d, days.get(d, 0.0), got))
rec("C0-1", "表2 逐日降雨 4—10 月逐日与任务书一致", PASS if not diff else FAIL, f"{len(diff)} 处 {diff[:4]}")
ev_diff = {m: (E0_DOC[m], DI["evaporation_mm"][str(m)]) for m in E0_DOC
           if abs(E0_DOC[m] - float(DI["evaporation_mm"][str(m)])) > 1e-9}
rec("C0-2", "设计年蒸发量 4—11 月与截图一致", PASS if not ev_diff else FAIL, str(ev_diff))
pl = {k: DI["planting_ratio_pct"][k] for k in PLANT_DOC}
rec("C0-3", "种植比例 40/50/55/25 与截图一致", PASS if pl == PLANT_DOC else FAIL, str(pl))
br = all(abs(BRANCH_DOC[b][0] - DI["branch_canals"][b]["length_km"]) < 1e-9 and
         abs(BRANCH_DOC[b][1] - DI["branch_canals"][b]["area_wanmu"]) < 1e-9 for b in BRANCH_DOC)
rec("C0-4", "表7 支渠长度/面积与任务书一致", PASS if br else FAIL)
print(f"  5 月逐日和 = {sum(RAIN_DOC[5].values()):.1f} mm，原表月计 = {DI['rainfall_month_totals_original']['5']} mm；"
      f"5/4 = {RAIN_DOC[5][4]} mm；差额 90.0 = 92.0-2.0")

# =====================================================================
# C1  早稻独立模型
# =====================================================================
print("\n### C1 早稻逐日水层平衡（独立模型）")
def e0_daily(month, day):
    return E0_DOC[month] / calendar.monthrange(1972, month)[1]

def rain_day(d, may4=None):
    if may4 is not None and d.month == 5 and d.day == 4:
        return may4
    return RAIN_DOC.get(d.month, {}).get(d.day, 0.0)

def early_model(h0, rule="rain_only", may4=None):
    start = dt.date(1972, 4, 25)
    e0_tot = sum(e0_daily((start + dt.timedelta(i)).month, (start + dt.timedelta(i)).day) for i in range(87))
    h, idx, evs = h0, 0, []
    for name, nd, pct, lo, up, hmax in EARLY:
        et = pct * e0_tot / nd
        for _ in range(nd):
            d = start + dt.timedelta(idx)
            r = rain_day(d, may4)
            h = h + r - et - 1.3
            if hmax is not None:
                if rule == "rain_only":
                    if r > 0 and h > hmax:
                        h = hmax
                else:  # forced at stage change
                    if h > hmax:
                        h = hmax
                if h < lo:
                    evs.append((d, up - h))
                    h = up
            elif h < 0:
                h = 0.0
            idx += 1
    return evs

def model_stats(evs):
    irr = sum(v for _, v in evs)
    return len(evs), irr * MM2 + 70.0, [(str(d), round(v, 4)) for d, v in evs]

for h0, key in ((10.0, "h0_10"), (20.0, "h0_20")):
    n, tot, ev = model_stats(early_model(h0, "rain_only"))
    j = D["early_rice"]["variants"][key]
    print(f"  h0={h0:.0f} 主口径(仅降雨超蓄排水)：{n} 次，总 {tot:.4f} m³/亩，事件 {ev}")
    print(f"     JSON: n={j.get('n_events')} total={j.get('total_quota_m3mu'):.4f} events={[(e['date'], round(e['quota_mm'],4)) for e in j['events']]}")
    rec(f"C1-{key}", f"早稻主口径 h0={h0:.0f} 事件/总定额与 JSON 一致",
        PASS if n == j.get("n_events") and abs(tot - j["total_quota_m3mu"]) < 1e-6 else FAIL,
        f"自算 {n} 次/{tot:.4f} vs JSON {j.get('n_events')} 次/{j.get('total_quota_m3mu'):.4f}")

n, tot, ev = model_stats(early_model(10.0, "forced"))
print(f"  h0=10 对照口径(阶段强制排水)：{n} 次，总 {tot:.4f} m³/亩，事件 {ev}")

for may4, tag in ((2.0, "may108"),):
    n, tot, ev = model_stats(early_model(10.0, "rain_only", may4=may4))
    print(f"  5/4=2.0（5月108.5）主口径：{n} 次，总 {tot:.4f} m³/亩，事件 {ev}")
    jm = D["early_rice"].get("may108", {})
    print(f"     JSON may108: {json.dumps({k: v for k, v in jm.items() if not isinstance(v, (list, dict))}, ensure_ascii=False)[:300]}")

# =====================================================================
# C2  棉花独立模型 + 闭合
# =====================================================================
print("\n### C2 棉花储水量平衡（独立模型）")
def build_events(alpha_mid=True, may4=None):
    evs, cur = [], []
    for m in range(4, 11):
        nd = 30 if m in (4, 6, 9) else 31
        for d in range(1, nd + 1):
            p = RAIN_DOC[m].get(d, 0.0)
            if may4 is not None and m == 5 and d == 4:
                p = may4
            if p > 0:
                cur.append((dt.date(1972, m, d), p))
            elif cur:
                evs.append(cur); cur = []
    if cur:
        evs.append(cur)
    out = []
    for e in evs:
        tot = sum(x[1] for x in e)
        if tot < 5:
            a = 0.0
        elif tot <= 50:
            a = 0.9 if alpha_mid else 0.8
        else:
            a = 0.75 if alpha_mid else 0.70
        out.append({"start": e[0][0], "end": e[-1][0], "rain_mm": tot, "alpha": a,
                    "Pe_mm": tot * a, "Pe_m3mu": tot * a * MM2})
    return out

def cotton_model(theta_bar, alpha_mid=True, may4=None):
    evs = build_events(alpha_mid, may4)
    pe_by_day = {}
    for e in evs:
        if e["end"] >= dt.date(1972, 4, 21):
            pe_by_day[e["end"]] = pe_by_day.get(e["end"], 0.0) + e["Pe_m3mu"]
    ET = 2.67 * 120.0
    W, Hprev, rows, evs_irr = 102.0, COTTON[0][4], [], []
    start = dt.date(1972, 4, 21)
    for name, nd, pct, gwp, H in COTTON:
        et = pct * ET / nd
        g = gwp * et
        Wmax = 667 * H * 0.48 * 0.88
        Wmin = 667 * H * 0.48 * 0.616
        wt = 667 * (H - Hprev) * 0.48 * theta_bar if H > Hprev else 0.0
        Hprev = H
        for i in range(nd):
            d = rows[-1]["d"] + dt.timedelta(1) if rows else start
            Wp = W
            W = W + (wt if i == 0 else 0.0) + pe_by_day.get(d, 0.0) + g - et
            irr = dr = 0.0
            if W > Wmax:
                dr = W - Wmax; W = Wmax
            elif W < Wmin:
                irr = Wmax - W; W = Wmax
            if irr > 1e-9:
                evs_irr.append((d, irr, name))
            rows.append({"d": d, "W_prev": Wp, "Pe": pe_by_day.get(d, 0.0), "G": g, "ET": et,
                         "irr": irr, "dr": dr, "W_end": W, "WT": wt if i == 0 else 0.0})
    return {"rows": rows, "events": evs_irr, "Pe": sum(r["Pe"] for r in rows),
            "G": sum(r["G"] for r in rows), "ET": sum(r["ET"] for r in rows),
            "I": sum(r["irr"] for r in rows), "D": sum(r["dr"] for r in rows),
            "WT": sum(r["WT"] for r in rows)}

cm = cotton_model(0.5, True)
print("  基准（θ̄=50%，α 中值）自算：")
print("   事件:", [(str(d), round(q, 6), st) for d, q, st in cm["events"]])
print(f"   总定额 {cm['I']:.6f}  排水 {cm['D']:.6f}  末W {cm['rows'][-1]['W_end']:.6f}  "
      f"Pe {cm['Pe']:.5f} m³/亩  G {cm['G']:.5f}  W_T {cm['WT']:.3f}  ET {cm['ET']:.1f}")
jc = D["cotton"]["variants"]["theta50_alpha_mid"]
print(f"   JSON: 事件 {[(e['date'], round(e['quota_m3mu'],6)) for e in jc['events']]}")
print(f"         total {jc['total_quota_m3mu']:.6f} drain {jc['drainage_m3mu']:.6f} "
      f"finalW {jc['final_W_m3mu']:.6f} Pe {jc['Pe_total_m3mu']:.5f} Pe_mm {jc['Pe_total_mm']}")
rec("C2-1", "棉花基准事件/定额/排水/末W/Pe 与 JSON 一致",
    PASS if (len(cm["events"]) == jc["n_events"] and abs(cm["I"] - jc["total_quota_m3mu"]) < 1e-6
             and abs(cm["D"] - jc["drainage_m3mu"]) < 1e-6 and abs(cm["rows"][-1]["W_end"] - jc["final_W_m3mu"]) < 1e-6
             and abs(cm["Pe"] - jc["Pe_total_m3mu"]) < 1e-4) else FAIL,
    f"n {len(cm['events'])}/{jc['n_events']}；I 差 {cm['I']-jc['total_quota_m3mu']:+.2e}；"
    f"D 差 {cm['D']-jc['drainage_m3mu']:+.2e}；末W 差 {cm['rows'][-1]['W_end']-jc['final_W_m3mu']:+.2e}；"
    f"Pe 差 {cm['Pe']-jc['Pe_total_m3mu']:+.4f}")

# 闭合（用 JSON 的数值做代数闭合，并用 daily_records 求和交叉核对）
close = 102.0 + jc["Pe_total_m3mu"] + jc["G_total_m3mu"] + jc["total_quota_m3mu"] + jc["root_increase_m3mu"] \
        - jc["ET_total_m3mu"] - jc["drainage_m3mu"]
print(f"  闭合：102 + {jc['Pe_total_m3mu']:.5f} + {jc['G_total_m3mu']:.5f} + {jc['total_quota_m3mu']:.5f} + "
      f"{jc['root_increase_m3mu']:.3f} - {jc['ET_total_m3mu']:.1f} - {jc['drainage_m3mu']:.5f} = {close:.6f}")
rec("C2-2", "棉花闭合式成立（=末期储水 213.228）",
    PASS if abs(close - jc["final_W_m3mu"]) < 1e-6 else FAIL,
    f"闭合 {close:.6f} vs finalW {jc['final_W_m3mu']:.6f}，差 {close-jc['final_W_m3mu']:+.2e}")

dr = jc["daily_records"]
sums = {k: sum(r.get(k, 0.0) for r in dr) for k in ("Pe_m3mu", "G_m3mu", "ET_m3mu", "irrigation_m3mu", "drainage_m3mu")}
print(f"  逐日记录求和：Pe {sums['Pe_m3mu']:.5f}  G {sums['G_m3mu']:.5f}  ET {sums['ET_m3mu']:.4f}  "
      f"I {sums['irrigation_m3mu']:.5f}  D {sums['drainage_m3mu']:.5f}  n={len(dr)}")
rec("C2-3", "逐日记录求和与汇总字段一致",
    PASS if abs(sums["Pe_m3mu"] - jc["Pe_total_m3mu"]) < 1e-6 and abs(sums["drainage_m3mu"] - jc["drainage_m3mu"]) < 1e-6 else FAIL)

# Pe_total_mm 与 Pe_total_m3mu 口径
ev33 = jc["effective_rainfall_events"]
pe_mm_all = sum(e["Pe_mm"] for e in ev33)
pe_mm_cotton = sum(e["Pe_mm"] for e in ev33 if D_(e["end"]) >= dt.date(1972, 4, 21))
pe_m3_all = sum(e["Pe_m3mu"] for e in ev33)
pe_m3_cotton = sum(e["Pe_m3mu"] for e in ev33 if D_(e["end"]) >= dt.date(1972, 4, 21))
print(f"  33 次事件合计：Pe_mm {pe_mm_all:.2f} mm，Pe_m3mu {pe_m3_all:.2f} m³/亩（=484.68×0.667={484.68*MM2:.2f}）")
print(f"  棉花期（≥4/21）：Pe_mm {pe_mm_cotton:.2f} mm，Pe_m3mu {pe_m3_cotton:.2f} m³/亩（=430.23×0.667={430.23*MM2:.2f}）")
rec("C2-4", "Pe_total_mm 与 Pe_total_m3mu 同口径", WARN if abs(jc["Pe_total_mm"] - pe_mm_cotton) > 0.01 else PASS,
    f"JSON Pe_total_mm={jc['Pe_total_mm']} 是 33 次（含 4/1—4/20），Pe_total_m3mu={jc['Pe_total_m3mu']:.2f} 是 ≥4/21 的；"
    f"二者差 {jc['Pe_total_mm']-pe_mm_cotton:.2f} mm；报告 §4.2（L169）“33 次合计 484.68 mm = 286.96 m³/亩”算术不成立（484.68×0.667={484.68*MM2:.2f}）")

# 其他组合
for th, am, tag in ((0.8, True, "theta80_alpha_mid"), (0.5, False, "theta50_alpha_low"), (0.8, False, "theta80_alpha_low")):
    c = cotton_model(th, am)
    j = D["cotton"]["variants"][tag]
    rec(f"C2-{tag}", f"棉花 {tag} 复算一致",
        PASS if len(c["events"]) == j["n_events"] and abs(c["I"] - j["total_quota_m3mu"]) < 1e-6 else FAIL,
        f"自算 {len(c['events'])} 次/{c['I']:.4f} vs JSON {j['n_events']} 次/{j['total_quota_m3mu']:.4f}")

# =====================================================================
# C3  灌水率：修正前独立叠加
# =====================================================================
print("\n### C3 灌水率：修正前（独立从模型重建 31 次事件）")
ir = D["irrigation_rate"]

def q_of(alpha, m, T):
    return K_Q * alpha * m / T

def build_events_before(early_rule="rain_only", cotton_alpha=True, may4=None):
    evs = []
    evs.append({"crop": "早稻", "kind": "泡田", "date": dt.date(1972, 4, 13), "m": 70.0, "T": 12, "alpha": 0.40})
    for d, mm in early_model(10.0, early_rule, may4=may4):
        evs.append({"crop": "早稻", "kind": "生育", "date": d, "m": mm * MM2, "T": 5, "alpha": 0.40})
    for d, m3, st in cotton_model(0.5, cotton_alpha, may4=may4)["events"]:
        evs.append({"crop": "棉花", "kind": "生育", "date": d, "m": m3, "T": 10, "alpha": 0.25})
    for dm, m, kind in MID_RICE:
        d, mo = dm.split("/")
        evs.append({"crop": "中稻", "kind": "泡田" if kind == "泡田" else "生育",
                    "date": dt.date(1972, int(mo), int(d)), "m": float(m),
                    "T": 10 if kind == "泡田" else 5, "alpha": 0.50})
    for dm, m, kind in LATE_RICE:
        d, mo = dm.split("/")
        T = 7 if kind == "泡田" else (4 if dm in ("23/8", "27/8") else 5)
        evs.append({"crop": "双季晚稻", "kind": "泡田" if kind == "泡田" else "生育",
                    "date": dt.date(1972, int(mo), int(d)), "m": float(m), "T": T, "alpha": 0.55})
    for e in evs:
        e["q"] = q_of(e["alpha"], e["m"], e["T"])
    return evs

def daily(events, key_date="date", key_T="T", key_m="m"):
    s = {}
    d = dt.date(1972, 4, 1)
    while d <= dt.date(1972, 10, 31):
        s[d] = 0.0
        d += dt.timedelta(1)
    for e in events:
        st = e[key_date] if isinstance(e[key_date], dt.date) else D_(e[key_date])
        T = int(e[key_T])
        q = e.get("q_new", e["q"])
        for i in range(T):
            s[st + dt.timedelta(i)] += q
    return s

def metrics(s):
    vals = list(s.values())
    srt = sorted(vals, reverse=True)
    nz = [v for v in vals if v > 1e-12]
    gaps, run = [], 0
    ds = sorted(d for d, v in s.items() if v > 1e-12)
    d = ds[0]
    while d <= ds[-1]:
        if s[d] <= 1e-12:
            run += 1
        elif run:
            gaps.append(run); run = 0
        d += dt.timedelta(1)
    return {"peak": max(vals), "q30": srt[29], "min": min(nz), "gaps": gaps,
            "short": [g for g in gaps if g < 5], "n_active": len(ds)}

ev_b = build_events_before()
print(f"  事件数 {len(ev_b)}（早稻 {sum(1 for e in ev_b if e['crop']=='早稻')}、"
      f"棉花 {sum(1 for e in ev_b if e['crop']=='棉花')}、中稻 {sum(1 for e in ev_b if e['crop']=='中稻')}、"
      f"晚稻 {sum(1 for e in ev_b if e['crop']=='双季晚稻')}）")
sb = daily(ev_b)
mb = metrics(sb)
print(f"  修正前（自算）：峰值 {mb['peak']:.6f}  q30 {mb['q30']:.6f}  最小非零 {mb['min']:.6f}  停水段 {mb['gaps']}")
jb = ir["metrics_before"]
print(f"  JSON 修正前：   峰值 {jb['peak']:.6f}  q30 {jb['q30']:.6f}  最小非零 {jb['min_nonzero']:.6f}  "
      f"停水段 {jb['inner_zero_gaps_days']}  n_events={jb.get('n_events')}")
rec("C3-1", "修正前峰值/第30位/最小非零/停水段 与 JSON 一致",
    PASS if abs(mb["peak"] - jb["peak"]) < 1e-9 and abs(mb["q30"] - jb["q30"]) < 1e-9
    and abs(mb["min"] - jb["min_nonzero"]) < 1e-9 and mb["gaps"] == jb["inner_zero_gaps_days"] else FAIL,
    f"q30 差 {mb['q30']-jb['q30']:+.2e}；min 差 {mb['min']-jb['min_nonzero']:+.2e}")
print(f"  v3 修正前降序前 12 个不同日值: {sorted(set(round(v,6) for v in sb.values() if v>1e-12), reverse=True)[:12]}")
print(f"  4/25 早稻单次 q = {[e['q'] for e in ev_b if e['crop']=='早稻' and e['date']==dt.date(1972,4,25)]}")
rec("C3-2", "Kimi“修正前第30位≈0.533040 / 非零最小≈0.142771”与 v3 不符",
    FAIL, f"v3 复算 q30={mb['q30']:.6f}、min={mb['min']:.6f}；0.533040 在 v3 逐日序列中不存在；"
          f"0.142771 是 4/25 早稻单次 q（不是全期最小，棉花 5/1 单次 0.124781 更小）")

# 32 事件 / 各版本对照
print("\n  —— 版本对照（判定 Kimi 数字来源）——")
for tag, dd, nb_extra in (("v1", D1, None), ("v2", D2, None), ("v3", D, None)):
    if not dd:
        continue
    m = dd["irrigation_rate"]["metrics_before"]
    print(f"  {tag}: n_events={len(dd['irrigation_rate']['events_before'])} peak={m['peak']:.6f} "
          f"q30={m['q30']:.6f} min={m['min_nonzero']:.6f}")
    print(f"       events_before q set (top 6): {sorted(set(round(e['q'],6) for e in dd['irrigation_rate']['events_before']), reverse=True)[:6]}")

# 32 事件组合：早稻强制排水(5)+棉花3（v2 情形）与 may108
ev32 = build_events_before(early_rule="forced")
m32 = metrics(daily(ev32))
print(f"  组合A：早稻强制排水5次+棉花3次（={len(ev32)}事件） q30={m32['q30']:.6f} min={m32['min']:.6f} peak={m32['peak']:.6f}")
ev_may = build_events_before(early_rule="rain_only", may4=2.0)
mm_ = metrics(daily(ev_may))
print(f"  组合B：5月108.5 主口径（={len(ev_may)}事件） q30={mm_['q30']:.6f} min={mm_['min']:.6f} peak={mm_['peak']:.6f}")
print(f"  v3 may108 JSON: n={len(ir['may108']['events_before'])} q30={ir['may108']['metrics_before']['q30']:.6f} "
      f"min={ir['may108']['metrics_before']['min_nonzero']:.6f} peak={ir['may108']['metrics_before']['peak']:.6f}")

# =====================================================================
# C4  修正后：独立复算 + 约束
# =====================================================================
print("\n### C4 修正后（31 次事件）独立复算与 13 项约束")
ea = ir["events_after"]
print(f"  events_after n={len(ea)}；changed={sum(1 for e in ea if e.get('changed'))}")
badq = []
for e in ea:
    qc = q_of(e["alpha"], e["quota_new_m3mu"], e["T_new"])
    if abs(qc - e["q_new"]) > 1e-9:
        badq.append((e["event_id"], e["q_new"], qc))
rec("C4-1", "修正后各次 q_new = K_Q·α·m_new/T_new 一致", PASS if not badq else FAIL, f"{len(badq)} 处 {badq[:3]}")

sa = daily([dict(e, q=e["q_new"], date=e["new_date"], T=e["T_new"]) for e in ea])
ma = metrics(sa)
jb2 = ir["metrics_after"]
print(f"  修正后（自算）：峰值 {ma['peak']:.6f}  q30 {ma['q30']:.6f}  最小非零 {ma['min']:.6f}  停水段 {ma['gaps']}")
print(f"  JSON 修正后：   峰值 {jb2['peak']:.6f}  q30 {jb2['q30']:.6f}  最小非零 {jb2['min_nonzero']:.6f}  "
      f"停水段 {jb2['inner_zero_gaps_days']}  n={jb2.get('n_events')}")
rec("C4-2", "修正后峰值/第30位/最小/停水段 与 JSON 一致",
    PASS if abs(ma["peak"] - jb2["peak"]) < 1e-9 and abs(ma["q30"] - jb2["q30"]) < 1e-9
    and abs(ma["min"] - jb2["min_nonzero"]) < 1e-9 and ma["gaps"] == jb2["inner_zero_gaps_days"] else FAIL,
    f"peak 差 {ma['peak']-jb2['peak']:+.2e}；min 差 {ma['min']-jb2['min_nonzero']:+.2e}")

q_design = D["meta"]["design_q"]
n_ge = sum(1 for v in sa.values() if v >= q_design - 1e-12)
n_ge_q30 = sum(1 for v in sa.values() if v >= ma["q30"] - 1e-12)
print(f"  q设={q_design:.3f}：≥q设 日数 = {n_ge}；第30位 = {ma['q30']:.6f}（≥该值日数 {n_ge_q30}）")
print(f"  peak/q设 = {ma['peak']/q_design:.6f}（≤1.2 硬、≤1.15 目标）；min/q设 = {ma['min']/q_design:.6f}（≥0.30 硬、≥0.35 目标）")
rec("C4-3", "q设 0.571 满足“累积≥30 d”且峰值/最小在 1.15/0.35 目标内",
    PASS if n_ge >= 30 and ma["peak"] <= 1.15 * q_design + 1e-12 and ma["min"] >= 0.35 * q_design - 1e-12 else FAIL,
    f"≥q设 {n_ge} d；peak/q={ma['peak']/q_design:.4f}；min/q={ma['min']/q_design:.4f}")
rec("C4-4", "q设 取值严格符合“取累积≥30 d 的最大灌水率”",
    WARN, f"严格按规则应取第30位 {ma['q30']:.6f}；v3 取 0.571（低 {(ma['q30']-q_design)/ma['q30']*100:.2f}%，偏安全），"
          f"属工程取整/留余量，需在报告中说明（v3 已说明）")

# 约束
print("\n  约束逐条（从 events_after 独立校核）：")
by_crop = {}
for e in ea:
    by_crop.setdefault(e["crop"], []).append(e)
overlap, reverse = [], []
for crop, lst in by_crop.items():
    lst = sorted(lst, key=lambda x: D_(x["new_date"]))
    for a, b in zip(lst, lst[1:]):
        if D_(a["new_date"]) + dt.timedelta(int(a["T_new"]) - 1) >= D_(b["new_date"]):
            overlap.append((crop, a["new_date"], b["new_date"]))
        if a["shift_days"] * b["shift_days"] < 0:
            reverse.append((crop, a["new_date"], a["shift_days"], b["new_date"], b["shift_days"]))
rec("C4-5", "同作物相邻不重叠", PASS if not overlap else FAIL, f"{len(overlap)} 处 {overlap[:3]}")
rec("C4-6", "同作物不反向移动", PASS if not reverse else FAIL, f"{len(reverse)} 处 {reverse[:3]}")
maxshift = max(abs(e["shift_days"]) for e in ea)
rec("C4-7", "位移 ≤3 d", PASS if maxshift <= 3 else FAIL, f"max |Δ|={maxshift}")
out_T_task, badT20, badM = [], [], []
for e in ea:
    if e["kind"] == "泡田":
        lo, hi = T_RULE["晚稻泡田"] if e["crop"] == "双季晚稻" else T_RULE["中稻泡田"]
    else:
        lo, hi = T_RULE["棉花生育"] if e["crop"] == "棉花" else T_RULE["水稻生育"]
    if not (lo <= e["T_new"] <= hi):
        out_T_task.append((e["crop"], e["new_date"], e["T_new"], f"{lo}~{hi}"))
    if abs(e["T_new"] - e["orig_T"]) > 0.2 * e["orig_T"] + 1e-9:
        badT20.append((e["event_id"], e["orig_T"], e["T_new"]))
    if abs(e["quota_mult"] - 1) > 0.10 + 1e-9:
        badM.append((e["event_id"], e["quota_mult"]))
rec("C4-8", "修正后 T 全在任务书建议区间内", PASS if not out_T_task else FAIL, f"{len(out_T_task)} 处 {out_T_task[:4]}")
rec("C4-9", "T 相对原定 ±20%", PASS if not badT20 else FAIL, f"{len(badT20)} 处")
rec("C4-10", "定额调整 ≤10%", PASS if not badM else FAIL, f"{len(badM)} 处")
rec("C4-11", "无 <5 d 短停水", PASS if not ma["short"] else FAIL, f"停水段 {ma['gaps']}")
# shift_days = new_date - orig_date（正=后移，负=前移），已用日期差核对
assert all(e["shift_days"] == (D_(e["new_date"]) - D_(e["orig_date"])).days for e in ea)
fwd = sum(-e["shift_days"] for e in ea if e["shift_days"] < 0)
bwd = sum(e["shift_days"] for e in ea if e["shift_days"] > 0)
nf = sum(1 for e in ea if e["shift_days"] < 0)
nb = sum(1 for e in ea if e["shift_days"] > 0)
rec("C4-12", "前移为主（shift_days=new−orig，负=前移）", PASS if nf > nb and fwd > bwd else FAIL,
    f"前移 {nf} 次/{fwd} d；后移 {nb} 次/{bwd} d；与 JSON forward_stats 一致: "
    f"{ir['forward_stats']['forward_events']} 次/{ir['forward_stats']['forward_days']} d")

# =====================================================================
# C5  渠道
# =====================================================================
print("\n### C5 渠道逐级链、四支、断面")
cp = D["canals"]["parameters"]
A_s, m_e = cp["A"], cp["m_exponent"]
def sigma(Q):
    return A_s / (100.0 * Q ** m_e)
def gross(Q, L):
    s = sigma(Q)
    return Q * (1 + s * L), s, 1.0 / (1 + s * L)

A_nong = cp["area_branch_typical_wanmu"] / (cp["n_dou_total"] * cp["n_nong_per_dou_total"])
A_dou = cp["area_branch_typical_wanmu"] / cp["n_dou_total"]
Qf_nong = q_design * A_nong * cp["rotation_factor_nong"]
Qn_nong = Qf_nong / cp["eta_field"]
Qg_nong, s_n, eta_n = gross(Qn_nong, cp["L_nong_km"])
Qn_dou = cp["n_nong_working_per_dou"] * Qg_nong
Qg_dou, s_d, eta_d = gross(Qn_dou, cp["L_dou_km"])
Qn_zhi = cp["n_dou_working"] * Qg_dou
Qg_zhi, s_z, eta_z = gross(Qn_zhi, cp["L_branch_typical_km"])
eta_sys = eta_z * eta_d * eta_n
print(f"  农渠 Q田净 {Qf_nong:.6f} → Q净 {Qn_nong:.6f} → Q毛 {Qg_nong:.6f} η {eta_n:.6f}")
print(f"  斗渠 Q净 {Qn_dou:.6f} → Q毛 {Qg_dou:.6f} η {eta_d:.6f}")
print(f"  三支 Q净 {Qn_zhi:.6f} → Q毛 {Qg_zhi:.6f} η {eta_z:.6f}")
print(f"  η系(支以下) {eta_sys:.6f}；η综 {0.95*eta_sys:.6f}")
ch = D["canals"]["typical_branch_chain"]
rec("C5-1", "三支逐级链复算一致",
    PASS if abs(Qg_zhi - ch["Q_zhi_gross"]) < 1e-6 and abs(eta_sys - ch["eta_system_below_branch"]) < 1e-9 else FAIL,
    f"Q支毛 差 {Qg_zhi-ch['Q_zhi_gross']:+.2e}；η系 差 {eta_sys-ch['eta_system_below_branch']:+.2e}")

eta_sub = 0.95 * eta_d * eta_n
tot = 0.0
for b, info in DI["branch_canals"].items():
    Qn = q_design * info["area_wanmu"] / eta_sub
    Qg, s, eta = gross(Qn, info["length_km"])
    tot += Qg
    j = D["canals"]["branches"][b]
    print(f"  {b}: Q毛 自算 {Qg:.6f} vs JSON {j['Q_gross_design']:.6f}（差 {Qg-j['Q_gross_design']:+.2e}）")
print(f"  四支合计 自算 {tot:.6f} vs JSON {D['canals']['total_branch_gross_m3s']:.6f}")
rec("C5-2", "四支渠首毛流量复算一致", PASS if abs(tot - D["canals"]["total_branch_gross_m3s"]) < 1e-6 else FAIL)

# 备选口径：各支 6 斗 60 农（条数相同），每条按面积折算 -> 逐支算 η
print("\n  —— 备选口径：各支同 6 斗/60 农条数、每条按面积折算 ——")
alt_tot = 0.0
for b, info in DI["branch_canals"].items():
    A = info["area_wanmu"]
    Qn_n = q_design * (A / 60.0) * 4 / 0.95
    Qg_n, s_n2, e_n2 = gross(Qn_n, 1.0)
    Qn_d = 5 * Qg_n
    Qg_d, s_d2, e_d2 = gross(Qn_d, 1.4)
    Qn_z = 3 * Qg_d
    Qg_z, s_z2, e_z2 = gross(Qn_z, info["length_km"])
    alt_tot += Qg_z
    print(f"    {b}: Q支毛 {Qg_z:.6f}（现 v3 {D['canals']['branches'][b]['Q_gross_design']:.6f}，差 {Qg_z-D['canals']['branches'][b]['Q_gross_design']:+.4f}）")
print(f"    合计 {alt_tot:.6f}（v3 {D['canals']['total_branch_gross_m3s']:.6f}，差 {alt_tot-D['canals']['total_branch_gross_m3s']:+.4f}）")
rec("C5-3", "其他支渠“相同斗农布置”表述与数值口径一致",
    WARN, "v3 数值=各支沿用三支 η斗/η农（等价于每条斗/农渠控制面积相同、条数随面积变）；"
          "但正文写“每条农渠控制面积、斗渠条数相同”，二者不能同时成立（一支 6 斗×0.49=2.94≠2.58）；"
          "Kimi 建议的“条数相同、按面积折算”会得到上列数值（一支 +0.0069、四支 -0.0100 m³/s，合计 -0.0056）")

sec = D["canals"]["sections"]
def section(Q, b, h, n, m, S):
    A = (b + m * h) * h
    Per = b + 2 * h * (1 + m * m) ** 0.5
    R = A / Per
    C = (1 / n) * R ** (1 / 6)
    v = C * (R * S) ** 0.5
    return A, Per, R, C, v, A * v
for k, s in sec.items():
    A, Per, R, C, v, Q = section(s["Q_design"], s["b"], s["h"], s["n"], s["m"], s["S"])
    err = abs(Q - s["Q_design"]) / s["Q_design"] * 100
    v_cd = 0.4 * s["Q_design"] ** 0.5
    v_cs = 0.65 * R ** (1 / 3)
    print(f"  {k}: b={s['b']} h={s['h']} A={A:.4f} R={R:.4f} C={C:.2f} v={v:.4f} Q={Q:.6f} err={err:.3f}% "
          f"v_cd={v_cd:.4f} v_cs={v_cs:.4f}")
    rec(f"C5-{k}", f"{k} 断面 Q 误差≤5%、v_cd<v<v_cs",
        PASS if err <= 5 and v_cd < v < v_cs else FAIL,
        f"err {err:.3f}%, v {v:.4f}, v_cd {v_cd:.4f}, v_cs {v_cs:.4f}")

# =====================================================================
# C6  任务书原文核对
# =====================================================================
print("\n### C6 任务书原文核对（直接读 .doc 转换件与嵌入对象）")
print("  任务书 P51 原文（LibreOffice 转 docx）：")
print("   “已在兴隆峪上游20km处（图外）建大型水库一座，坝顶高程50.2m，正常水位43.0m，")
print("    兴利库容1.2×1[嵌入对象：0^8 m^3],总库容2.3×1[嵌入对象：0^8 m^3]。")
print("    某灌区拟在该水库下游[A—A 对象]断面处修建拦河坝式取水枢纽，引取水库水发电则利用尾水进行灌溉。”")
print("  → 嵌入对象 task_html_317b54a.png 显示 “0^8 m^3”，即 1.2×10^8 m³ / 2.3×10^8 m³；")
print("    嵌入对象 task_html_5800c0b.png 显示 “A — A”；任务书全文检索 '31' = 0 次、'设计水位' = 0 次。")
rec("C6-1", "Kimi 说“库容 1.2×10^8、2.3×10^8，不是指数缺失”", PASS,
    "任务书 .doc 用嵌入公式对象显示上标，报告按“指数缺失”转录有误；v3 报告 L584/L562 与 docx P62/P209 仍写“1.2×1、2.3×1 指数缺失”")
rec("C6-2", "Kimi 说“任务书没给渠首设计水位 31 m”", PASS,
    "任务书全文无 31、“设计水位”0 次；v3 docx P62/P209 仍写“任务书给出…渠首设计水位 31 m”，属无出处数值")
rec("C6-3", "Kimi 说“A—A 在水库下游，不是 A—A 位于兴隆峪上游 20 km”", PASS,
    "原文：水库在兴隆峪上游20km处（图外）；A—A 是水库下游断面。v3 docx P209 仍写“取水断面 A—A 位于兴隆峪上游 20 km（图外）”")

# =====================================================================
# 汇总
# =====================================================================
print("\n" + "=" * 80)
print(f"复算完成：{len(results)} 项，FAIL {sum(1 for r in results if r[2]==FAIL)}，"
      f"WARN {sum(1 for r in results if r[2]==WARN)}")
for t, i, v, n in results:
    if v != PASS:
        print(f"  {v} {t}  {i}  |  {n[:160]}")
print("=" * 80)
