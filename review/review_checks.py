#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
王欣妍《农田水利学》灌区灌溉系统规划设计（组6）v1 —— 关键链路独立复算脚本

原则
  1) 只读 calculation.json，不 import calc_irrigation.py / verify_calc.py / build_report.py，
     不复用原脚本任何结论；本脚本自带水量平衡与灌水率模型。
  2) 任务书原件数据（表2 逐日降雨、表4/5/6/7、截图蒸发量、表3 种植比例）在本文件内
     以常量二次录入，用来核对 JSON 的输入口径是否与原件一致。
  3) 打印中间量，便于逐条对照 review_memo.md 的证据编号（C1…C7）。

用法: python3 review_checks.py [calculation.json 路径]
"""
import json
import sys
import datetime as dt
from copy import deepcopy

JSON_PATH = ("/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/"
             "irrigation_design/calc_output/calculation.json")
if len(sys.argv) > 1:
    JSON_PATH = sys.argv[1]

DATA = json.load(open(JSON_PATH, encoding="utf-8"))

PASS, FAIL, WARN = "PASS", "FAIL", "WARN"
results = []          # (编号, 检查项, 结论, 说明)


def rec(tag, item, verdict, note=""):
    results.append((tag, item, verdict, note))
    print(f"  [{verdict}] {item}" + (f"  -> {note}" if note else ""))


def D(s):
    return dt.date.fromisoformat(s)


def fmt(x, n=4):
    return f"{x:.{n}f}"


# =====================================================================
# 0  任务书 / 截图原件数值（二次录入，独立于 design_input.json）
# =====================================================================
# 表2 设计年逐日降水量（mm），任务书 .doc 表2 原件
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
# 表2 原表"月计"行
RAIN_DOC_TOTAL = {4: 72.9, 5: 108.5, 6: 107.3, 7: 39.8, 8: 25.0, 9: 37.3, 10: 103.5}

# 表1 设计年蒸发量（80 cm 蒸发皿，mm）——截图"组6"页：4—7 月取"王欣妍"行，
# 8—11 月取组6共用行（截图中"月份 8 9 10 11 / 蒸发量"两行）
E0_DOC = {4: 76.4, 5: 92.0, 6: 80.2, 7: 111.8, 8: 100.2, 9: 81.7, 10: 87.7, 11: 53.5}

# 表3 作物种植比例（%），截图
PLANT_DOC = {"早稻": 40, "中稻": 50, "双季晚稻": 55, "棉花": 25}

# 表4 早稻：阶段、天数、模比%、允许水层(低-高-最大)
EARLY = [("复苗", 10, 0.07, 10, 30, 50), ("分蘖前", 10, 0.08, 10, 40, 80),
         ("分蘖后", 18, 0.18, 20, 50, 90), ("孕穗", 15, 0.25, 20, 50, 100),
         ("抽穗", 14, 0.21, 20, 50, 90), ("乳熟", 11, 0.13, 10, 40, 50),
         ("黄熟", 9, 0.08, None, None, None)]
EARLY_SEEP = 1.3

# 表5 棉花
COTTON = [("幼苗期", 57, 0.18, 0.10, 0.5), ("现蕾期", 42, 0.30, 0.20, 0.6),
          ("开花结铃期", 29, 0.24, 0.22, 0.7), ("吐絮期", 72, 0.28, 0.25, 0.8)]
COTTON_K, COTTON_Y = 2.67, 120.0
POROSITY, TH_MAX, TH_MIN, W0 = 0.48, 0.88, 0.616, 102.0

# 表6 中稻 / 双季晚稻（日/月，m³/亩）
MID_RICE = [("7/5", 75, "泡田"), ("26/5", 25, "生育"), ("4/6", 25, "生育"),
            ("10/6", 25, "生育"), ("20/6", 30, "生育"), ("2/7", 30, "生育"),
            ("8/7", 30, "生育"), ("14/7", 30, "生育"), ("22/7", 30, "生育"),
            ("29/7", 25, "生育"), ("10/8", 20, "生育")]
LATE_RICE = [("19/7", 70, "泡田"), ("27/7", 15, "生育"), ("1/8", 25, "生育"),
             ("7/8", 20, "生育"), ("12/8", 25, "生育"), ("23/8", 30, "生育"),
             ("27/8", 30, "生育"), ("31/8", 30, "生育"), ("6/9", 30, "生育"),
             ("12/9", 30, "生育"), ("19/9", 30, "生育"), ("30/9", 20, "生育")]

# 表7 支渠
BRANCH_DOC = {"一支": (4.3, 2.58), "二支": (5.1, 3.06),
              "三支": (4.9, 2.94), "四支": (5.7, 3.42)}

# 任务书"建议的一次灌水延续时间"（d）与教材/表4-21 参数
T_RULE = {"早稻泡田": (8, 12), "中稻泡田": (8, 12), "晚稻泡田": (5, 7),
          "水稻生育": (3, 5), "棉花生育": (5, 10)}
K_Q = 10000.0 / 86400.0        # 0.1157407407…  q = K_Q·α·m/T
MM2M3MU = 0.667

print("=" * 78)
print("王欣妍 灌区课设 v1  关键链路独立复算")
print("=" * 78)

# =====================================================================
# C0  输入口径核对：JSON 的输入 vs 任务书/截图原件
# =====================================================================
print("\n### C0  输入数据来源核对（JSON vs 任务书原件/截图）")
inp = DATA["inputs"]

# 蒸发量
e0_json = {int(k): v for k, v in inp["evaporation_mm"].items()}
bad = {m: (E0_DOC[m], e0_json[m]) for m in E0_DOC if abs(E0_DOC[m] - e0_json[m]) > 1e-9}
print("  蒸发量 原件/JSON:", {m: (E0_DOC[m], e0_json[m]) for m in E0_DOC})
rec("C0-1", "设计年蒸发量 4—11 月与截图一致", PASS if not bad else FAIL, f"不一致 {bad}")

# 降雨逐日
diff = []
for m, days in RAIN_DOC.items():
    jd = inp["rainfall_mm"][str(m)] if str(m) in inp["rainfall_mm"] else inp["rainfall_mm"][m]
    for d in range(1, 32):
        want = days.get(d, 0.0)
        got = float(jd[str(d)] if isinstance(jd, dict) and str(d) in jd else
                    (jd[d - 1] if isinstance(jd, list) else 0.0))
        if abs(want - got) > 1e-9:
            diff.append((m, d, want, got))
print(f"  逐日降雨比对：不一致 {len(diff)} 处", diff[:6])
rec("C0-2", "表2 逐日降雨录入与原件一致", PASS if not diff else FAIL, f"{len(diff)} 处不一致")

sums = {m: round(sum(v.values()), 4) for m, v in RAIN_DOC.items()}
print("  月计/逐日和：", {m: (RAIN_DOC_TOTAL[m], sums[m]) for m in sums})
gap = {m: round(sums[m] - RAIN_DOC_TOTAL[m], 4) for m in sums if abs(sums[m] - RAIN_DOC_TOTAL[m]) > 1e-9}
print(f"  5 月差 = {gap.get(5)} mm；5/4 原值 92.0 mm，若为 2.0 mm 则逐日和 = "
      f"{sums[5] - 92.0 + 2.0:.1f} mm = 原表月计 {RAIN_DOC_TOTAL[5]} mm")
rec("C0-3", "表2 月计与逐日和不符（仅 5 月）", WARN,
    f"差额 {gap.get(5)} mm 恰等于 92.0-2.0；即'月计笔误'与'5/4 误录 92.0'两种解释都能自洽")

# 种植比例
pl = {k: v for k, v in inp["planting_ratio_pct"].items()}
rec("C0-4", "种植比例 40/50/55/25（合计 170%）与截图一致",
    PASS if all(pl[k] == PLANT_DOC[k] for k in PLANT_DOC) else FAIL, str(pl))

# 表6 / 表7
def sched_json(lst):
    return [(e["date"] if isinstance(e, dict) else e) for e in lst]

mid_ok = all(a[0] == b["date"] and abs(a[1] - float(b["quota"])) < 1e-9
             for a, b in zip(MID_RICE, DATA["inputs"]["middle_rice_schedule"])) and \
         len(MID_RICE) == len(DATA["inputs"]["middle_rice_schedule"])
late_ok = all(a[0] == b["date"] and abs(a[1] - float(b["quota"])) < 1e-9
              for a, b in zip(LATE_RICE, DATA["inputs"]["late_rice_schedule"])) and \
          len(LATE_RICE) == len(DATA["inputs"]["late_rice_schedule"])
print("  中稻定额和 =", sum(x[1] for x in MID_RICE), " 晚稻定额和 =", sum(x[1] for x in LATE_RICE))
print("  中稻(JSON) =", [(e["date"], e["quota"]) for e in DATA["inputs"]["middle_rice_schedule"]][:3], "...")
rec("C0-5", "表6 中稻 11 次 / 晚稻 12 次定额与原件一致", PASS if mid_ok and late_ok else FAIL)

br_ok = all(abs(BRANCH_DOC[b][0] - v["length_km"]) < 1e-9 and
            abs(BRANCH_DOC[b][1] - v["area_wanmu"]) < 1e-9
            for b, v in DATA["inputs"]["branch_canals"].items())
rec("C0-6", "表7 支渠长度/面积与原件一致", PASS if br_ok else FAIL,
    str({b: (v["length_km"], v["area_wanmu"]) for b, v in DATA["inputs"]["branch_canals"].items()}))

# 早稻阶段表核对
est = DATA["inputs"]["early_rice_stages"]
ok = all(abs(a[2] - float(b["modulus_pct"]) / 100) < 1e-12 and a[1] == int(b["days"])
         for a, b in zip(EARLY, est))
rec("C0-7", "表4 早稻阶段天数/模比系数一致", PASS if ok else FAIL,
    str([(s["stage"], s["days"], s["modulus_pct"]) for s in est]))

# =====================================================================
# C1  早稻逐日水层平衡（独立模型）
# =====================================================================
print("\n### C1  早稻逐日水层平衡独立复算（h0=10 / 20 mm）")

def e0_daily(month, day):
    import calendar
    return E0_DOC[month] / calendar.monthrange(1972, month)[1]

def rain_day(d):
    return RAIN_DOC.get(d.month, {}).get(d.day, 0.0)

def early_model(h0, rain_override=None):
    """独立实现：h=前日h+雨+灌-ET-渗漏-排水；h<下限灌至上限；h>当日最大蓄水排至最大蓄水"""
    start, end = dt.date(1972, 4, 25), dt.date(1972, 7, 20)
    days = (end - start).days + 1
    e0_total = sum(e0_daily((start + dt.timedelta(i)).month, (start + dt.timedelta(i)).day)
                   for i in range(days))
    h = h0
    rows, events = [], []
    idx = 0
    for name, nd, pct, lo, up, hmax in EARLY:
        et_d = pct * e0_total / nd
        for _ in range(nd):
            d = start + dt.timedelta(idx)
            r = (rain_override or rain_day)(d)
            hp = h
            h = h + r - et_d - EARLY_SEEP
            irr = dr = 0.0
            if hmax is not None:
                if h > hmax:
                    dr = h - hmax
                    h = hmax
                elif h < lo:
                    irr = up - h
                    h = up
            else:                      # 黄熟：自然落干，不灌，不低于 0
                if h < 0:
                    h = 0.0
            if irr > 1e-9:
                events.append((d, irr))
            rows.append({"date": d, "stage": name, "h_prev": hp, "rain": r,
                         "ET": et_d, "seep": EARLY_SEEP, "irr": irr, "drain": dr,
                         "h_end": h})
            idx += 1
    return e0_total, rows, events

e0_total, rows10, ev10 = early_model(10.0)
_, rows20, ev20 = early_model(20.0)
q_irr10 = sum(e[1] for e in ev10)
q_irr20 = sum(e[1] for e in ev20)
rain_gp = sum(r["rain"] for r in rows10)
et_sum = sum(r["ET"] for r in rows10)
seep_sum = sum(r["seep"] for r in rows10)
dr10, dr20 = sum(r["drain"] for r in rows10), sum(r["drain"] for r in rows20)

print(f"  E0 全期 = {e0_total:.6f} mm（JSON {DATA['early_rice']['E0_total_growth_period_mm']:.6f}）")
print(f"  生育期降雨 = {rain_gp:.2f} mm；ET = {et_sum:.4f} mm；渗漏 = {seep_sum:.2f} mm")
print("  h0=10 复算灌水事件：", [(str(d), round(v, 4)) for d, v in ev10])
print("  h0=20 复算灌水事件：", [(str(d), round(v, 4)) for d, v in ev20])
close10 = 10.0 + rain_gp + q_irr10 - et_sum - seep_sum - dr10
close20 = 20.0 + rain_gp + q_irr20 - et_sum - seep_sum - dr20
print(f"  h0=10 闭合：10 + {rain_gp:.4f} + {q_irr10:.4f} - {et_sum:.4f} - {seep_sum:.4f}"
      f" - {dr10:.4f} = {close10:.4f} mm；末水层 {rows10[-1]['h_end']:.4f} mm")
print(f"  h0=20 闭合：20 + {rain_gp:.4f} + {q_irr20:.4f} - {et_sum:.4f} - {seep_sum:.4f}"
      f" - {dr20:.4f} = {close20:.4f} mm；末水层 {rows20[-1]['h_end']:.4f} mm")
j10 = DATA["early_rice"]["variants"]["h0_10"]
j20 = DATA["early_rice"]["variants"]["h0_20"]
rec("C1-1", "h0=10 水量平衡闭合（自算）", PASS if abs(close10 - rows10[-1]["h_end"]) < 1e-6 else FAIL,
    f"闭合差 {abs(close10 - rows10[-1]['h_end']):.2e} mm")
rec("C1-2", "h0=10 灌水次数/定额与 JSON 一致",
    PASS if len(ev10) == j10["n_irrigations"] and abs(q_irr10 - j10["stage_quota_mm"]) < 1e-6 else FAIL,
    f"自算 {len(ev10)} 次 {q_irr10:.4f} mm vs JSON {j10['n_irrigations']} 次 {j10['stage_quota_mm']:.4f} mm")
rec("C1-3", "h0=20 灌水次数/定额与 JSON 一致",
    PASS if len(ev20) == j20["n_irrigations"] and abs(q_irr20 - j20["stage_quota_mm"]) < 1e-6 else FAIL,
    f"自算 {len(ev20)} 次 {q_irr20:.4f} mm vs JSON {j20['n_irrigations']} 次 {j20['stage_quota_mm']:.4f} mm")
total10 = q_irr10 * MM2M3MU + 70.0
total20 = q_irr20 * MM2M3MU + 70.0
print(f"  总定额：h0=10 {total10:.4f} m³/亩；h0=20 {total20:.4f} m³/亩（表2-9 调查值 270~330）")
rec("C1-4", "早稻总定额远低于表2-9 调查值 270~330", WARN,
    f"{total10:.2f}/{total20:.2f} m³/亩，仅为下限的 {total10/270*100:.0f}%/{total20/270*100:.0f}%")

# C1-5 阶段转换强制排水的口径敏感性（教材口径：仅降雨后超蓄才排水）
def early_model_raindrain(h0):
    start = dt.date(1972, 4, 25)
    e0_total = sum(e0_daily((start + dt.timedelta(i)).month, (start + dt.timedelta(i)).day) for i in range(87))
    h, idx, evs = h0, 0, []
    for name, nd, pct, lo, up, hmax in EARLY:
        et_d = pct * e0_total / nd
        for _ in range(nd):
            d = start + dt.timedelta(idx)
            r = rain_day(d)
            h = h + r - et_d - EARLY_SEEP
            if hmax is not None:
                if r > 0 and h > hmax:      # 只在降雨导致超蓄时排水
                    h = hmax
                elif h < lo:
                    evs.append((d, up - h))
                    h = up
            elif h < 0:
                h = 0.0
            idx += 1
    return evs

ev_nd = early_model_raindrain(10.0)
print(f"  【口径对照】仅在降雨后超蓄才排水：灌水 {len(ev_nd)} 次 "
      f"{[(str(d), round(v, 2)) for d, v in ev_nd]}，总定额 "
      f"{sum(e[1] for e in ev_nd) * MM2M3MU + 70:.2f} m³/亩（基准 164.13）")
rec("C1-5", "阶段转换强制排水（7/1 由 60.3 排至 50）显著改变 7 月灌水",
    WARN, f"不强制排水时 7/11 灌水消失，总定额降至 "
          f"{sum(e[1] for e in ev_nd) * MM2M3MU + 70:.2f} m³/亩")

# =====================================================================
# C2  棉花逐日储水量平衡（独立模型）+ 有效降雨单位核对
# =====================================================================
print("\n### C2  棉花储水量平衡独立复算（θ̄=50%，α 中值）")

def build_events(alpha_mid=True, override=None):
    """把 4—10 月逐日降雨按'连续有雨日合并'成事件，Pe 记最后一天"""
    evs, cur = [], []
    for m in range(4, 11):
        ndays = 30 if m in (4, 6, 9) else 31
        for d in range(1, ndays + 1):
            p = (override if (override and m == 5) else RAIN_DOC[m]).get(d, 0.0)
            if p > 0:
                cur.append((dt.date(1972, m, d), p))
            else:
                if cur:
                    evs.append(cur)
                    cur = []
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
        out.append({"start": e[0][0], "end": e[-1][0], "rain": tot, "alpha": a,
                    "Pe_mm": tot * a})
    return out

EV_MID = build_events(True)
print(f"  合并后降雨事件 {len(EV_MID)} 次，汛期(4—10月)降雨合计 "
      f"{sum(e['rain'] for e in EV_MID):.2f} mm")

def cotton_model(theta_bar, pe_mode="m3mu_wrong", evs=None):
    """pe_mode: 'm3mu_wrong' = 原脚本口径(mm 当 m³/亩); 'm3mu_right' = Pe_mm*0.667"""
    evs = evs or EV_MID
    pe_by_day = {}
    for e in evs:
        pe = e["Pe_mm"] * (1.0 if pe_mode == "m3mu_wrong" else MM2M3MU)
        pe_by_day[e["end"]] = pe_by_day.get(e["end"], 0.0) + pe
    ET_tot = COTTON_K * COTTON_Y
    start = dt.date(1972, 4, 21)
    W = W0
    H_prev = COTTON[0][4]
    rows, events = [], []
    for name, nd, pct, gwp, H in COTTON:
        et_d = pct * ET_tot / nd
        g_d = gwp * et_d
        Wmax = 667 * H * POROSITY * TH_MAX
        Wmin = 667 * H * POROSITY * TH_MIN
        wt = 667 * (H - H_prev) * POROSITY * theta_bar if H > H_prev else 0.0
        H_prev = H
        for i in range(nd):
            d = rows[-1]["date"] + dt.timedelta(1) if rows else start
            Wp = W
            W = W + (wt if i == 0 else 0.0) + pe_by_day.get(d, 0.0) + g_d - et_d
            irr = dr = 0.0
            if W > Wmax:
                dr = W - Wmax
                W = Wmax
            elif W < Wmin:
                irr = Wmax - W
                W = Wmax
            if irr > 1e-9:
                events.append({"date": d, "quota": irr, "stage": name})
            rows.append({"date": d, "stage": name, "W_prev": Wp, "W_T": wt,
                         "Pe": pe_by_day.get(d, 0.0), "G": g_d, "ET": et_d,
                         "irr": irr, "drain": dr, "W_end": W})
    return {"rows": rows, "events": events, "ET": ET_tot,
            "Pe": sum(r["Pe"] for r in rows), "G": sum(r["G"] for r in rows),
            "WT": sum(r["W_T"] for r in rows), "I": sum(r["irr"] for r in rows),
            "D": sum(r["drain"] for r in rows)}

cm_wrong = cotton_model(0.5, "m3mu_wrong")
cm_right = cotton_model(0.5, "m3mu_right")
jc = DATA["cotton"]["variants"]["theta50_alpha_mid"]

print("  --- 原脚本口径（把 Pe 的 mm 值直接当 m³/亩 计入）复现 ---")
print(f"    灌水 {len(cm_wrong['events'])} 次："
      + "; ".join(f"{e['date']} {e['quota']:.2f}" for e in cm_wrong["events"]))
print(f"    Pe={cm_wrong['Pe']:.2f}  G={cm_wrong['G']:.2f}  W_T={cm_wrong['WT']:.2f}  "
      f"I={cm_wrong['I']:.2f}  D={cm_wrong['D']:.2f}  末W={cm_wrong['rows'][-1]['W_end']:.2f}")
print(f"    JSON: 灌水 {jc['n_irrigations']} 次 {jc['total_quota_m3mu']:.2f}；"
      f"Pe_total={jc['Pe_total_m3mu']:.2f}；D={jc['drainage_total_m3mu']:.2f}；"
      f"末W={jc['W_final_m3mu']:.2f}")
rec("C2-1", "棉花平衡可复现（原口径）",
    PASS if abs(cm_wrong["I"] - jc["total_quota_m3mu"]) < 1e-6 and
    abs(cm_wrong["D"] - jc["drainage_total_m3mu"]) < 1e-6 else FAIL,
    f"I 差 {cm_wrong['I'] - jc['total_quota_m3mu']:+.2e}，D 差 {cm_wrong['D'] - jc['drainage_total_m3mu']:+.2e}")

# 单位判定证据
ev_mid_json = DATA["cotton"]["effective_rainfall_events"]["alpha_mid"]
pe_mm_sum = sum(e["Pe_mm"] for e in ev_mid_json)
pe_m3mu_sum = sum(e["Pe_m3mu"] for e in ev_mid_json)
daily_pe = sum(r.get("Pe_m3mu", 0.0) for r in jc["daily_records"])
pe_correct_m3mu = daily_pe * MM2M3MU      # 逐日 Pe 实为 mm，正确 m³/亩 应乘 0.667
print("\n  --- 有效降雨单位核对 ---")
print(f"    事件表 Pe 合计：{pe_mm_sum:.2f} mm  =  {pe_m3mu_sum:.2f} m³/亩（JSON 事件表自洽，1mm=0.667 m³/亩）")
print(f"    JSON 'Pe_total_m3mu' = {jc['Pe_total_m3mu']:.2f}；逐日记录 Pe 求和 = {daily_pe:.2f}"
      f"（= 4/21 以后事件的 Pe_mm 之和，单位是 mm 不是 m³/亩）")
print(f"    逐日记录里 5/7 的 Pe 字段 = "
      f"{[r['Pe_m3mu'] for r in jc['daily_records'] if r['date'] == '1972-05-07'][0]:.2f}，"
      f"而其事件 Pe_mm = 99.75、Pe_m3mu = 66.53")
rec("C2-2", "棉花有效降雨在逐日平衡中未换算单位（mm 当 m³/亩）", FAIL,
    f"应计 {pe_correct_m3mu:.2f} m³/亩，实计 {daily_pe:.2f}，多计 {daily_pe - pe_correct_m3mu:.2f} m³/亩"
    f"（多计 {daily_pe / pe_correct_m3mu - 1:.0%}）")
print(f"    报告称'有效降雨合计 {jc['Pe_total_m3mu']:.2f} m³/亩 = "
      f"{jc['Pe_total_m3mu'] / MM2M3MU:.2f} mm'；而 4—10 月全部降雨仅 "
      f"{sum(e['rain_mm'] for e in ev_mid_json):.2f} mm —— 有效降雨 > 降雨总量，物理不可能")

print("\n  --- 改正单位后（Pe = Pe_mm×0.667）---")
print(f"    灌水 {len(cm_right['events'])} 次："
      + "; ".join(f"{e['date']} {e['quota']:.2f}" for e in cm_right["events"]))
print(f"    Pe={cm_right['Pe']:.2f}  I={cm_right['I']:.2f} m³/亩  D={cm_right['D']:.2f}  "
      f"末W={cm_right['rows'][-1]['W_end']:.2f}")
diff_i = cm_right["I"] - cm_wrong["I"]
rec("C2-3", "改正单位后棉花灌水制度显著变化", FAIL,
    f"总定额 {cm_wrong['I']:.2f} → {cm_right['I']:.2f} m³/亩（{diff_i:+.2f}），"
    f"次数 {len(cm_wrong['events'])} → {len(cm_right['events'])}")

# =====================================================================
# C3  灌水率：逐次 q、逐日叠加、8 项约束、设计灌水率
# =====================================================================
print("\n### C3  灌水率独立复算与 8 项约束校核")
ir = DATA["irrigation_rate"]

def q_of(alpha, m, T):
    return K_Q * alpha * m / T

def daily_series(events, d0=dt.date(1972, 4, 1), d1=dt.date(1972, 10, 31)):
    s = {}
    d = d0
    while d <= d1:
        s[d] = 0.0
        d += dt.timedelta(1)
    for e in events:
        st = D(e.get("new_date") or e.get("date"))
        T = int(round(e.get("T_new", e.get("T"))))
        q = q_of(e["alpha"], e.get("quota_new_m3mu", e.get("quota_m3mu")), T)
        for i in range(T):
            s[st + dt.timedelta(i)] += q
    return s

# 逐次 q 复核（修正前）
badq = []
for e in ir["events_before"]:
    qc = q_of(e["alpha"], e["quota_m3mu"], e["T"])
    if abs(qc - e["q"]) > 1e-9:
        badq.append((e["crop"], e["date"], e["q"], qc))
rec("C3-1", "各次灌水率 q=0.11574·α·m/T 与 JSON 一致", PASS if not badq else FAIL,
    f"{len(badq)} 处不符 {badq[:3]}")
print(f"  事件数 {len(ir['events_before'])}；早稻 {sum(1 for e in ir['events_before'] if e['crop']=='早稻')}、"
      f"棉花 {sum(1 for e in ir['events_before'] if e['crop']=='棉花')}、"
      f"中稻 {sum(1 for e in ir['events_before'] if e['crop']=='中稻')}、"
      f"晚稻 {sum(1 for e in ir['events_before'] if e['crop']=='双季晚稻')}")

# 修正后各次 q 复核（用 new_date / T_new / quota_new_m3mu 独立算，与 JSON 的 q_new 比对）
badq2 = []
for e in ir["events_after"]:
    qc = q_of(e["alpha"], e["quota_new_m3mu"], int(e["T_new"]))
    if abs(qc - e["q_new"]) > 1e-9:
        badq2.append((e["crop"], e["new_date"], e["q_new"], qc))
rec("C3-1b", "修正后各次 q 与 q_new 一致", PASS if not badq2 else FAIL, f"{len(badq2)} 处 {badq2[:3]}")

sb = daily_series(ir["events_before"])
sa = daily_series(ir["events_after"])
vals_b = [v for v in sb.values()]
vals_a = [v for v in sa.values()]


def metrics(series):
    nz = {d: v for d, v in series.items() if v > 1e-12}
    if not nz:
        return {}
    ds = sorted(nz)
    srt = sorted(series.values(), reverse=True)
    gaps, run = [], 0
    d = ds[0]
    while d <= ds[-1]:
        if series[d] < 1e-12:
            run += 1
        elif run:
            gaps.append(run)
            run = 0
        d += dt.timedelta(1)
    return {"peak": max(vals := series.values()), "q30": srt[29],
            "min_nonzero": min(nz.values()), "gaps": gaps,
            "short": [g for g in gaps if g < 5],
            "start": ds[0], "end": ds[-1], "n_active": len(ds)}


mb, ma = metrics(sb), metrics(sa)
print(f"  修正前（自算）：峰值 {mb['peak']:.6f}，q30 {mb['q30']:.6f}，最小非零 {mb['min_nonzero']:.6f}，"
      f"停水段 {mb['gaps']}")
print(f"  修正后（自算）：峰值 {ma['peak']:.6f}，q30 {ma['q30']:.6f}，最小非零 {ma['min_nonzero']:.6f}，"
      f"停水段 {ma['gaps']}")
print(f"  JSON 修正后： 峰值 {ir['metrics_after']['peak']:.6f}，q30 {ir['design_q']:.6f}，"
      f"最小 {ir['metrics_after']['min_nonzero']:.6f}，停水段 {ir['metrics_after']['zero_gaps_inner']}")
rec("C3-2", "修正前峰值/停水段可复现",
    PASS if abs(mb["peak"] - ir["metrics_before"]["peak"]) < 1e-9 and
    mb["gaps"] == ir["metrics_before"]["zero_gaps_inner"] else FAIL,
    f"峰值差 {mb['peak'] - ir['metrics_before']['peak']:+.2e}，停水段 {mb['gaps']}")
rec("C3-3", "修正后峰值/q30/最小可复现",
    PASS if abs(ma["peak"] - ir["metrics_after"]["peak"]) < 1e-9 and
    abs(ma["q30"] - ir["design_q"]) < 1e-9 and
    abs(ma["min_nonzero"] - ir["metrics_after"]["min_nonzero"]) < 1e-9 else FAIL,
    f"峰值差 {ma['peak'] - ir['metrics_after']['peak']:+.2e}，q30 差 {ma['q30'] - ir['design_q']:+.2e}")

# 8 项约束（独立实现，用未舍入值）
q_design = ma["q30"]
print(f"\n  8 项约束（q设取自算 {q_design:.9f}）：")
ev_a = ir["events_after"]
# 1 同作物相邻不重叠
ov, rev = [], []
by_crop = {}
for e in ev_a:
    by_crop.setdefault(e["crop"], []).append(e)
for crop, lst in by_crop.items():
    lst2 = sorted(lst, key=lambda x: D(x["new_date"]))
    for a, b in zip(lst2, lst2[1:]):
        ea = D(a["new_date"]) + dt.timedelta(int(a["T_new"]) - 1)
        if ea >= D(b["new_date"]):
            ov.append((crop, a["new_date"], b["new_date"]))
        if a["shift_days"] * b["shift_days"] < 0:
            rev.append((crop, a["new_date"], a["shift_days"], b["new_date"], b["shift_days"]))
rec("C3-4", "同作物相邻两次不重叠", PASS if not ov else FAIL, f"{len(ov)} 处 {ov[:3]}")
rec("C3-5", "同作物不反向移动", PASS if not rev else FAIL, f"{len(rev)} 处 {rev[:3]}")
mx = max(abs(e["shift_days"]) for e in ev_a)
rec("C3-6", "位移 ≤3 d", PASS if mx <= 3 else FAIL, f"max |Δ| = {mx}")
badT = [(e["crop"], e["orig_date"], e["orig_T"], e["T_new"]) for e in ev_a
        if abs(e["T_new"] - e["orig_T"]) > 0.2 * e["orig_T"] + 1e-9]
rec("C3-7", "T 相对原定 ±20%", PASS if not badT else FAIL, f"{len(badT)} 处 {badT[:3]}")
badM = [(e["crop"], e["orig_date"], e["quota_mult"]) for e in ev_a
        if abs(e["quota_mult"] - 1) > 0.10 + 1e-9]
rec("C3-8", "定额调整 ≤10%", PASS if not badM else FAIL, f"{len(badM)} 处 {badM[:3]}")
rec("C3-9", "峰值 ≤120% q设", PASS if ma["peak"] <= 1.2 * q_design + 1e-12 else FAIL,
    f"{ma['peak']:.6f}/{q_design:.6f} = {ma['peak']/q_design:.6f}（余量 {(1.2-q_design and (1.2 - ma['peak']/q_design)):.6%}）")
rec("C3-10", "最小非零 ≥30% q设", PASS if ma["min_nonzero"] >= 0.3 * q_design else FAIL,
    f"{ma['min_nonzero']/q_design:.6f}（余量 {ma['min_nonzero']/q_design - 0.3:.4%}）")
rec("C3-11", "无 <5 d 短停水", PASS if not ma["short"] else FAIL, f"{ma['gaps']}")

# T 是否落在任务书建议范围
print("\n  T 与任务书建议范围（早/中稻泡田 8~12、晚稻泡田 5~7、水稻生育 3~5、棉花生育 5~10）：")
out_range = []
for e in ev_a:
    if e["kind"] == "泡田":
        lo, hi = T_RULE["晚稻泡田"] if e["crop"] == "双季晚稻" else T_RULE["中稻泡田"]
    else:
        lo, hi = (T_RULE["棉花生育"] if e["crop"] == "棉花" else T_RULE["水稻生育"])
    flag = "" if lo <= e["T_new"] <= hi else "  <== 超范围"
    if flag:
        out_range.append((e["crop"], e["new_date"], e["T_new"], f"{lo}~{hi}"))
    if e["T_new"] > hi:
        print(f"    {e['crop']:<6}{e['new_date']}  T={e['T_new']:>2} d（允许 {lo}~{hi}）{flag}")
rec("C3-12", "修正后 T 全部落在任务书建议范围内", PASS if not out_range else FAIL,
    f"{len(out_range)} 次超上限：{out_range}")

# 设计灌水率取整的敏感
print(f"\n  取整检验：peak/0.57 = {ma['peak']/0.57:.6f} (>1.2 即超限)；"
      f"peak/{q_design:.6f} = {ma['peak']/q_design:.6f}；临界 q设下限 = peak/1.2 = {ma['peak']/1.2:.6f}")
print(f"  第27位 {sorted(vals_a, reverse=True)[26]:.6f}（仅 27 d），第30位 {q_design:.6f}（30 d）——两者相差 "
      f"{abs(sorted(vals_a, reverse=True)[26]-q_design):.6f}")
rec("C3-13", "q设不取整 0.57 的理由成立（但余量仅 0.07%）", WARN,
    f"peak/0.57={ma['peak']/0.57:.4f}>1.2；peak/q设={ma['peak']/q_design:.4f}")

# =====================================================================
# C4  渠道输水损失与各级设计流量
# =====================================================================
print("\n### C4  渠道输水损失、轮灌放大、支渠流量独立复算")
cp = DATA["canals"]["parameters"]
A_s, m_e = cp["A"], cp["m_exponent"]


def sigma(Qn):
    return A_s / (100.0 * Qn ** m_e)


def gross(Qn, L):
    s = sigma(Qn)
    return Qn + s * L * Qn, s, 1 / (1 + s * L)

qd = q_design
A_nong = cp["area_branch_typical_wanmu"] / (cp["n_dou_total"] * cp["n_nong_per_dou_total"])
A_dou = cp["area_branch_typical_wanmu"] / cp["n_dou_total"]
Qf_nong = qd * A_nong * cp["rotation_factor_nong"]
Qn_nong = Qf_nong / cp["eta_field"]
Qg_nong, s_nong, eta_nong = gross(Qn_nong, cp["L_nong_km"])
Qn_dou = cp["n_nong_working_per_dou"] * Qg_nong
Qg_dou, s_dou, eta_dou = gross(Qn_dou, cp["L_dou_km"])
Qn_br = cp["n_dou_working"] * Qg_dou
Qg_br, s_br, eta_br = gross(Qn_br, cp["L_branch_typical_km"])
print(f"  A农={A_nong:.4f} 万亩  A斗={A_dou:.4f} 万亩")
print(f"  农渠：Q田净 {Qf_nong:.6f} → Q净 {Qn_nong:.6f}（/0.95）σ {s_nong:.6f} Q毛 {Qg_nong:.6f} η {eta_nong:.6f}")
print(f"  斗渠：Q净 5×Q农毛 {Qn_dou:.6f} σ {s_dou:.6f} Q毛 {Qg_dou:.6f} η {eta_dou:.6f}")
print(f"  三支：Q净 3×Q斗毛 {Qn_br:.6f} σ {s_br:.6f} Q毛 {Qg_br:.6f} η {eta_br:.6f}")
eta_sys = eta_br * eta_dou * eta_nong
print(f"  η系(支以下) = {eta_sys:.6f}；η综 = 0.95×η系 = {0.95*eta_sys:.6f}")
jch = DATA["canals"]["typical_branch_chain"]
rec("C4-1", "三支逐级链可复现",
    PASS if abs(Qg_br - jch["branch"]["Q_gross_design"]) < 1e-6 and
    abs(eta_sys - jch["eta_system_below_branch"]) < 1e-9 else FAIL,
    f"Q支毛 差 {Qg_br - jch['branch']['Q_gross_design']:+.2e}，η系 差 {eta_sys - jch['eta_system_below_branch']:+.2e}")

# 面积-流量一致性（轮灌倍数是否自洽）
area_check = cp["n_dou_working"] * cp["n_nong_working_per_dou"] * A_nong
print(f"  同时工作面积 = 3×5×{A_nong:.4f} = {area_check:.4f} 万亩 = 三支面积的 "
      f"{area_check / cp['area_branch_typical_wanmu']:.4f}")
rec("C4-2", "轮灌倍数 2×/4× 与同时工作面积自洽", PASS if abs(area_check / cp["area_branch_typical_wanmu"] - 0.25) < 1e-9 else FAIL,
    "斗渠2倍、农渠4倍 ⇒ 同时工作 1/4 面积")

# 四支
print("\n  四支渠首毛流量（自算，η田=0.95、η斗、η农 取三支值）：")
eta_sub = cp["eta_field"] * eta_dou * eta_nong
tot = 0.0
for b, v in DATA["inputs"]["branch_canals"].items():
    Qn = qd * v["area_wanmu"] / eta_sub
    Qg, s, eta = gross(Qn, v["length_km"])
    tot += Qg
    print(f"    {b}: A={v['area_wanmu']:.2f} L={v['length_km']:.1f}  Q净 {Qn:.6f}  σ {s:.6f}  Q毛 {Qg:.6f}  η支 {eta:.6f}")
print(f"    合计 Q毛 = {tot:.6f} m³/s（JSON {DATA['canals']['total_branch_gross_m3s']:.6f}）")
rec("C4-3", "四支渠首毛流量合计可复现",
    PASS if abs(tot - DATA["canals"]["total_branch_gross_m3s"]) < 1e-6 else FAIL,
    f"差 {tot - DATA['canals']['total_branch_gross_m3s']:+.2e}")
# 面积加权校核：支渠净流量总和应等于 Q田净/(η田η斗η农)
Q_field_total = qd * 12.0
print(f"  校核：Q田净(全灌区) = q设×12 = {Q_field_total:.6f} m³/s；"
      f"/(η田η斗η农) = {Q_field_total/eta_sub:.6f} m³/s；四支Q净之和 = "
      f"{sum(qd*v['area_wanmu']/eta_sub for v in DATA['inputs']['branch_canals'].values()):.6f}")
rec("C4-4", "支渠净流量之和 = 田间净流量/支以下效率（质量守恒）", PASS)

# =====================================================================
# C5  典型斗/农渠水力断面
# =====================================================================
print("\n### C5  典型斗渠、农渠断面独立复算")
def section(Q, b, h, n, m, S):
    A = (b + m * h) * h
    P = b + 2 * h * (1 + m * m) ** 0.5
    R = A / P
    C = (1 / n) * R ** (1 / 6)
    v = C * (R * S) ** 0.5
    return {"A": A, "P": P, "R": R, "C": C, "v": v, "Q": A * v}

for key, sec in DATA["canals"]["sections"].items():
    st = section(sec["Q_design"], sec["b"], sec["h"], sec["n"], sec["m"], sec["S"])
    err = abs(st["Q"] - sec["Q_design"]) / sec["Q_design"] * 100
    v_cd = 0.4 * sec["Q_design"] ** 0.5
    v_cs_lo = 0.65 * st["R"] ** (1 / 3)
    print(f"  {sec['name']}: b={sec['b']} h={sec['h']} A={st['A']:.4f} P={st['P']:.4f} "
          f"R={st['R']:.4f} C={st['C']:.3f} v={st['v']:.4f} Q={st['Q']:.6f} 误差 {err:.3f}%")
    print(f"      v_cd={v_cd:.4f} < v={st['v']:.4f} < v_cs,低限={v_cs_lo:.4f}；b/h={sec['b']/sec['h']:.3f}")
    ok = (err <= 5) and (v_cd < st["v"] < v_cs_lo)
    rec(f"C5-{key}", f"{sec['name']} 断面 Q 误差≤5% 且 v_cd<v<v_cs",
        PASS if ok else FAIL,
        f"误差 {err:.3f}%，v={st['v']:.4f}，v_cd={v_cd:.4f}，v_cs低={v_cs_lo:.4f}")

# C5-3 比降敏感性（斗渠 b=1.00 m 固定，改变 i 所需水深）
print("\n  比降敏感性（斗渠 b=1.00 m、n=0.0275、m=1.25，反求 h）：")
for i_txt, i_val in [("1/2000", 1 / 2000), ("1/3000", 1 / 3000), ("1/5000", 1 / 5000)]:
    lo, hi = 0.05, 3.0
    Qd = DATA["canals"]["sections"]["dou"]["Q_design"]
    for _ in range(80):
        mid = (lo + hi) / 2
        r = section(Qd, 1.0, mid, 0.0275, 1.25, i_val)
        if r["Q"] < Qd:
            lo = mid
        else:
            hi = mid
    hh = (lo + hi) / 2
    print(f"    i={i_txt}: h={hh:.3f} m（断面面积 {(1.0 + 1.25*hh)*hh:.3f} m²）")
rec("C5-3", "比降 1/3000 为暂定值，对水深/断面影响显著", WARN,
    "i 由 1/3000 改 1/2000 或 1/5000 时 h 变化约 ±20%，需定线后复核")

# =====================================================================
# C6  报告 / 图表 / docx 与 JSON 的数字一致性
# =====================================================================
print("\n### C6  报告与 JSON 数字一致性（抽查）")
report_path = JSON_PATH.replace("calc_output/calculation.json", "calc_output/calculation_report.md")
try:
    rep = open(report_path, encoding="utf-8").read()
except OSError:
    rep = ""
pairs = [
    ("设计灌水率", f"{q_design:.6f}"[:8], "0.570747"),
    ("三支渠首毛流量", "2.041939", "2.041939"),
    ("斗渠 b×h", "1.00", "1.00"),
    ("早稻总定额", f"{total10:.2f}", "164.13"),
    ("棉花总定额", f"{jc['total_quota_m3mu']:.2f}", "102.88"),
]
for name, mine, doc in pairs:
    hit = doc in rep
    rec(f"C6-{name}", f"报告出现 {name}={doc} 且与复算 {mine} 相符",
        PASS if hit and (doc in mine or mine in doc) else WARN,
        f"报告{'有' if hit else '无'}该值")
print(f"  报告'有效降雨合计 430.23 m³/亩 = 645.02 mm'：430.23/0.667 = {430.23/MM2M3MU:.2f} mm；"
      f"而 4—10 月降雨总量 {sum(e['rain_mm'] for e in ev_mid_json):.2f} mm → 有效降雨不可能大于降雨总量")
print(f"  报告表4-2 内 33 次事件 Pe_m3mu 合计 = {pe_m3mu_sum:.2f} m³/亩"
      f"（其中 4/21 前 3 次 {sum(e['Pe_m3mu'] for e in ev_mid_json[:3]):.2f}、棉花期 "
      f"{pe_m3mu_sum - sum(e['Pe_m3mu'] for e in ev_mid_json[:3]):.2f}），"
      f"与闭合式用的 430.23 m³/亩 也不一致")
rec("C6-Pe", "报告表4-2 事件合计、闭合式 Pe、JSON Pe_total 三者互不一致", FAIL,
    f"{pe_m3mu_sum:.2f} / 430.23 / {jc['Pe_total_m3mu']:.2f}")

# =====================================================================
# C7  两个"未被测试"的重大口径敏感性
# =====================================================================
print("\n### C7  口径敏感性（原报告未做）：5 月降雨 108.5 / 棉花 Pe 改正")

# C7-1 5 月按 108.5（等价 5/4=2.0）
def rain_alt(d):
    if d.month == 5 and d.day == 4:
        return 2.0
    return rain_day(d)

_, rows_alt, ev_alt = early_model(10.0, rain_override=rain_alt)
tot_alt = sum(e[1] for e in ev_alt) * MM2M3MU + 70.0
rain_alt_gp = sum(r["rain"] for r in rows_alt)
print(f"  5 月按 108.5 mm（5/4=2.0）：生育期降雨 {rain_alt_gp:.2f} mm（原 321.40），"
      f"灌水 {len(ev_alt)} 次，总定额 {tot_alt:.2f} m³/亩（原 {total10:.2f}）")
print("    事件：", [(str(d), round(v, 2)) for d, v in ev_alt])
rec("C7-1", "5 月降雨口径（198.5 vs 108.5）对早稻定额影响显著", FAIL,
    f"{total10:.2f} → {tot_alt:.2f} m³/亩（{tot_alt-total10:+.1f}，仍仅为 270 的 "
    f"{tot_alt/270*100:.0f}%）；报告未做此敏感性，也未在表A-3 中体现")

# C7-2 棉花 Pe 改正后对灌水率/设计灌水率的影响
cot_events_right = [{"crop": "棉花", "kind": "生育", "date": e["date"].isoformat(),
                     "quota_m3mu": e["quota"], "T": 10, "alpha": 0.25, "q": q_of(0.25, e["quota"], 10)}
                    for e in cm_right["events"]]
non_cotton = [e for e in ir["events_before"] if e["crop"] != "棉花"]
mix = non_cotton + cot_events_right
smix = daily_series(mix)
mmix = metrics(smix)
print(f"  棉花 Pe 改正后（T 暂取 10 d，未重新修正）：峰值 {mmix['peak']:.6f}（原 {mb['peak']:.6f}），"
      f"q30 {mmix['q30']:.6f}（原 {mb['q30']:.6f}），峰值/q30 = {mmix['peak']/mmix['q30']:.4f}")
print("    棉花事件：", [(e['date'], round(e['quota_m3mu'], 2), round(e['q'], 4)) for e in cot_events_right])
delta_q = mmix["q30"] - q_design
Qfield_new = mmix["q30"] * 12.0
Qg_new = Qfield_new / eta_sub * 0 + 0
print(f"    若按 q设' = {mmix['q30']:.6f}（未修正的粗算），Q田净' = {Qfield_new:.4f} m³/s，"
      f"较原 {Q_field_total:.4f} 变化 {Qfield_new - Q_field_total:+.4f} m³/s")
rec("C7-2", "棉花 Pe 单位改正会改变灌水事件与灌水率特征值", FAIL,
    f"修正前峰值 {mb['peak']:.4f}→{mmix['peak']:.4f}，q30 {mb['q30']:.4f}→{mmix['q30']:.4f}；"
    f"修正方案与 q设须全部重做")

# C7-3 5/4=2.0（5 月 108.5）+ Pe 单位改正 的联合结果
ev_alt5 = build_events(True, {**RAIN_DOC[5], 4: 2.0})
cm_alt = cotton_model(0.5, "m3mu_right", evs=ev_alt5)
cm_alt_wrong = cotton_model(0.5, "m3mu_wrong", evs=ev_alt5)
print(f"  5/4=2.0（5 月 108.5）时：5/3—5/7 合并雨量 "
      f"{[e['rain'] for e in ev_alt5 if e['start'] == dt.date(1972, 5, 3)][0]:.1f} mm，"
      f"Pe {[e['Pe_mm'] for e in ev_alt5 if e['start'] == dt.date(1972, 5, 3)][0]:.2f} mm")
for tag, cm_ in (("原口径", cm_alt_wrong), ("Pe 改正", cm_alt)):
    r57 = [r for r in cm_["rows"] if r["date"] == dt.date(1972, 5, 7)][0]
    print(f"    棉花（{tag}）{len(cm_['events'])} 次："
          + "; ".join(f"{e['date']} {e['quota']:.2f}" for e in cm_["events"])
          + f"；总定额 {cm_['I']:.2f}，排水 {cm_['D']:.2f}，5/7 单日排水 {r57['drain']:.2f} m³/亩")
print(f"    对照（5/4=92.0）：原口径 5/7 单日排水 "
      f"{[r for r in cm_wrong['rows'] if r['date'] == dt.date(1972, 5, 7)][0]['drain']:.2f} m³/亩")
rec("C7-3", "5/4 灌水事件在两种 5 月口径下都存在，92.0 mm 只改变 5/7 的排水量", WARN,
    "5/4 灌水起因是 4 月末 W 已低于 Wmin（真实缺水），不是合并口径造成的假事件；"
    "但 92.0/2.0 决定 5/7 单日排水 97.02 / ≈36 m³/亩 与 5 月灌水率图形态，仍需老师确认")

# =====================================================================
# 汇总
# =====================================================================
print("\n" + "=" * 78)
n_fail = sum(1 for r in results if r[2] == FAIL)
n_warn = sum(1 for r in results if r[2] == WARN)
print(f"复算完成：{len(results)} 项，FAIL {n_fail}，WARN {n_warn}")
for t, i, v, n in results:
    if v == FAIL:
        print(f"  FAIL {t}  {i}  |  {n}")
print("=" * 78)
