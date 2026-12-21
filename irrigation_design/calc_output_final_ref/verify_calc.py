"""王欣妍灌区课程设计（宋振阳组4最终版框架）独立复算与对拍脚本。

仅用 Python 标准库；从 calc_base_data.json 的基础数据出发，独立重算
早稻 ET/制度、棉花 ET/有效降雨/制度、灌水率与 q设、支渠/干渠流量、
干渠横断面、纵断面与土方，并与 calculation.json、CSV、Markdown 逐项对拍。

用法：python3 verify_calc.py
"""
import calendar
import csv
import json
import math
import os
import sys
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
YEAR = 1972
MM2M3MU = 0.667

B = json.load(open(os.path.join(HERE, "calc_base_data.json"), encoding="utf-8"))
D = json.load(open(os.path.join(HERE, "calculation.json"), encoding="utf-8"))

PASS = 0
FAIL = 0
FAILS = []


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"PASS {PASS + FAIL:02d}  {name}")
    else:
        FAIL += 1
        FAILS.append(name)
        print(f"FAIL {PASS + FAIL:02d}  {name}  {detail}")


def close(a, b, tol=1e-6):
    if a is None or b is None:
        return a is b
    return abs(a - b) <= tol


def drange(s):
    a, b = s.split("-")
    d1 = date(YEAR, *map(int, a.split("/")))
    d2 = date(YEAR, *map(int, b.split("/")))
    out, cur = [], d1
    while cur <= d2:
        out.append(cur)
        cur += timedelta(days=1)
    return out


def pmd(s):
    m, d = map(int, s.split("/"))
    return date(YEAR, m, d)


E0M = {int(k): float(v) for k, v in B["replacement_values"]["evaporation_mm"].items()}
ALPHA = {k: v / 100.0 for k, v in B["replacement_values"]["planting_ratio_pct"].items()}
RAIN = {int(m): {int(d): float(v) for d, v in dd.items()} for m, dd in B["rainfall_mm"]["data"].items()}


def rain(d):
    return RAIN.get(d.month, {}).get(d.day, 0.0)


# =====================================================================
# A. 基础数据与替换值
# =====================================================================
check("A1 替换蒸发量=用户给定 8 个月值",
      E0M == {4: 76.4, 5: 92.0, 6: 80.2, 7: 111.8, 8: 100.2, 9: 81.7, 10: 87.7, 11: 53.5}, str(E0M))
check("A2 替换种植比例=早40/中50/晚55/棉25",
      B["replacement_values"]["planting_ratio_pct"] == {"早稻": 40, "中稻": 50, "双季晚稻": 55, "棉花": 25},
      str(B["replacement_values"]["planting_ratio_pct"]))
so = B["song_original_values"]
check("A3 宋原值蒸发量照表1-1、比例照表1-3",
      so["evaporation_mm"] == {"4": 96.8, "5": 94.3, "6": 83.7, "7": 125.6,
                               "8": 109.6, "9": 88.5, "10": 89.7, "11": 59.5}
      and so["planting_ratio_pct"] == {"早稻": 60, "中稻": 20, "双季晚稻": 25, "棉花": 40})
monthly = {int(m): round(sum(dd.values()), 1) for m, dd in RAIN.items()}
check("A4 降雨月计照宋表1-2：72.9/198.5/107.3/39.8/25.0/37.3/103.5",
      monthly == {4: 72.9, 5: 198.5, 6: 107.3, 7: 39.8, 8: 25.0, 9: 37.3, 10: 103.5}, str(monthly))
check("A5 面积/长度照宋表1-7（合计12万亩、20km）",
      B["branch_canals"]["areas_wanmu"] == {"一支": 2.58, "二支": 3.06, "三支": 2.94, "四支": 3.42, "合计": 12.0}
      and B["branch_canals"]["lengths_km"] == {"一支": 4.3, "二支": 5.1, "三支": 4.9, "四支": 5.7, "合计": 20.0})
check("A6 工作制度照宋：斗3条L=1.4km、农5条L=1.0km、η田=0.95",
      B["working_system"]["simultaneous_dou"] == 3 and B["working_system"]["L_dou_km"] == 1.4
      and B["working_system"]["simultaneous_nong"] == 5 and B["working_system"]["L_nong_km"] == 1.0
      and B["working_system"]["eta_field"] == 0.95)
check("A7 土壤与渠道参数照宋：中粘壤 A=1.9/m=0.40、CD A=3.4/m=0.50、n=0.025、J=1.25",
      B["soil_and_channel"]["medium_clay"] == {"A": 1.9, "m": 0.4}
      and B["soil_and_channel"]["light_sandy_loam"] == {"A": 3.4, "m": 0.5}
      and B["soil_and_channel"]["main_canal_n"] == 0.025
      and B["soil_and_channel"]["main_canal_J_section"] == 1.25)
check("A8 干渠分段照宋：OA1.0/AB3.0/BC3.2/CD3.2/退水0.7 km",
      [(B["main_canal_segments"][k]["from"], B["main_canal_segments"][k]["to"],
        B["main_canal_segments"][k]["length_km"]) for k in ("OA", "AB", "BC", "CD", "return")]
      == [("0+000", "1+000", 1.0), ("1+000", "4+000", 3.0), ("4+000", "7+200", 3.2),
          ("7+200", "10+400", 3.2), ("10+400", "11+100", 0.7)])
check("A9 基础资料逐项标注来源（宋章/表号）",
      all(k in B["early_rice"]["source"] for k in ("表1-4", "表2-1-1"))
      and "表1-5" in B["cotton"]["source"] and "表3-1" in B["cotton"]["source"]
      and "表1-7" in B["branch_canals"]["source"] and "表1-6" in B["medium_late_rice"]["source"]
      and "宋" in B["water_levels"]["source"])
check("A10 宋文缺失项清单>=7条且含关键缺项",
      len(B["missing_from_song"]) >= 7
      and any("V不冲" in x and "K" in x for x in B["missing_from_song"])
      and any("0+200" in x for x in B["missing_from_song"])
      and any("典型三支" in x for x in B["missing_from_song"])
      and any("逐桩号" in x for x in B["missing_from_song"]))

# =====================================================================
# B. 早稻 ET 与灌溉制度
# =====================================================================
E0_DAY = {}
for m, v in E0M.items():
    nd = calendar.monthrange(YEAR, m)[1]
    for dd in range(1, nd + 1):
        E0_DAY[date(YEAR, m, dd)] = v / nd

er_stages = []
for s in B["early_rice"]["stages"]:
    days = drange(s["dates"])
    wl = s["water_layer_mm"]
    lo = up = mx = None
    if wl != "自然落干":
        lo, up, mx = [float(x) for x in wl.split("-")]
    er_stages.append({"stage": s["stage"], "days": days, "n": len(days), "lo": lo, "up": up, "mx": mx,
                      "natural": wl == "自然落干", "mod": s["modulus_pct"], "K": s["seepage_mm_d"]})
E0_total = sum(E0_DAY[d] for s in er_stages for d in s["days"])
for s in er_stages:
    s["E0_stage"] = sum(E0_DAY[d] for d in s["days"])
    s["ET_stage"] = E0_total * s["mod"] / 100.0
    s["ET_d"] = s["ET_stage"] / s["n"]
ET_total = sum(s["ET_stage"] for s in er_stages)
seep_total = sum(s["K"] * s["n"] for s in er_stages)

check("B1 早稻 E0=259.61 mm（替换蒸发量×生育期天数）", close(E0_total, 259.61, 0.01), f"{E0_total:.4f}")
check("B2 早稻阶段天数合计87d、模比系数合计100%",
      sum(s["n"] for s in er_stages) == 87 and sum(s["mod"] for s in er_stages) == 100)
check("B3 早稻阶段 E0 之和=E0 合计", close(sum(s["E0_stage"] for s in er_stages), E0_total, 1e-9))
check("B4 早稻 ET=αE0=259.61 mm=173.16 m³/亩（1mm=0.667）",
      close(ET_total, 259.61, 0.01) and close(round(ET_total * MM2M3MU, 2), 173.16, 0.01))
check("B5 早稻渗漏合计=1.3×87=113.10 mm", close(seep_total, 113.10, 1e-9), f"{seep_total:.4f}")
check("B6 早稻阶段需水量=全生育期E0×模比系数（复苗18.17/孕穗64.90）",
      close(er_stages[0]["ET_stage"], 18.17, 0.01) and close(er_stages[3]["ET_stage"], 64.90, 0.01))

# 逐日模拟
h = B["early_rice"]["h0_mm"]
events = []
drain_exact = 0.0
P_exact = 0.0
M_exact = 0.0
daily = []
for s in er_stages:
    for d in s["days"]:
        P = rain(d)
        P_exact += P
        h_prev = h
        h = h_prev + P - s["ET_d"] - s["K"]
        M = Dr = 0.0
        if not s["natural"]:
            if h > s["mx"]:
                Dr = h - s["mx"]
                h = s["mx"]
            elif h < s["lo"]:
                M = s["up"] - h
                h = s["up"]
                events.append({"date": d, "mm": round(M, 2), "m3mu": round(M * MM2M3MU, 2)})
        M_exact += M
        drain_exact += Dr
        daily.append({"date": d, "h_prev": h_prev, "h_end": h, "M": M, "D": Dr, "P": P,
                      "natural": s["natural"], "lo": s["lo"], "mx": s["mx"]})
er_closure = B["early_rice"]["h0_mm"] + P_exact + M_exact - ET_total - seep_total - drain_exact - h
growth_mm = sum(e["mm"] for e in events)
growth_m3mu = sum(e["m3mu"] for e in events)
drain_rounded = sum(round(r["D"], 2) for r in daily)

ER = D["early_rice"]
check("B7 早稻逐日记录87行（4/25—7/20）",
      len(ER["daily_records"]) == 87 and ER["daily_records"][0]["date"] == "1972-04-25"
      and ER["daily_records"][-1]["date"] == "1972-07-20")
check("B8 早稻逐日水量平衡复算：h末值逐日一致",
      all(close(ER["daily_records"][i]["h_end_mm"], round(daily[i]["h_end"], 1), 1e-9) for i in range(87)))
check("B9 早稻非黄熟期水层始终在允许范围内（灌至上限/排至上限）",
      all((r["natural"] or (r["h_end"] <= r["mx"] + 1e-9 and r["h_end"] >= r["lo"] - 1e-9)) for r in daily))
check("B10 早稻灌水4次：4/28、6/10、6/16、7/11",
      [e["date"].isoformat() for e in events] == ["1972-04-28", "1972-06-10", "1972-06-16", "1972-07-11"],
      str([e["date"].isoformat() for e in events]))
check("B11 早稻各次灌水定额复算一致（13.99/21.44/21.25/22.47 m³/亩）",
      [e["m3mu"] for e in events] == [13.99, 21.44, 21.25, 22.47]
      and [(x["date"], x["quota_m3mu"]) for x in ER["events"]]
      == [(e["date"].isoformat(), e["m3mu"]) for e in events])
check("B12 早稻生育期定额=79.15 m³/亩、总定额=149.15 m³/亩（含泡田70）",
      close(growth_m3mu, 79.15, 1e-9) and close(growth_m3mu + 70.0, 149.15, 1e-9)
      and close(ER["growth_quota_m3mu"], 79.15, 0.01) and close(ER["total_quota_m3mu"], 149.15, 0.01))
check("B13 早稻排水合计=65.72 mm（逐日复算）",
      close(drain_rounded, 65.72, 0.01) and close(ER["drainage_total_mm"], 65.72, 0.01),
      f"{drain_rounded:.4f} vs {ER['drainage_total_mm']}")
check("B14 早稻水量平衡闭合差≈0（全精度）", abs(er_closure) < 1e-6 and abs(ER["closure_residual_mm"]) < 1e-6,
      f"{er_closure:.3e} vs {ER['closure_residual_mm']}")
check("B15 早稻泡田4/13—4/24共12d、70 m³/亩（105mm）",
      B["early_rice"]["soak"] == {"start": "4/13", "end": "4/24", "days": 12, "quota_mm": 105.0, "quota_m3mu": 70.0}
      and ER["soak"] == B["early_rice"]["soak"])
check("B16 早稻 ET 合计与分阶段一致（259.61 mm）", close(ER["ET_total_mm"], 259.61, 0.01)
      and close(ER["ET_total_m3mu"], 173.16, 0.01))
check("B17 早稻生育期灌水次数4≠宋5（差异由E0降低引起）", len(ER["events"]) == 4 != 5)

# =====================================================================
# C. 棉花 ET / 有效降雨 / 灌溉制度
# =====================================================================
cot_ET = B["cotton"]["Kc"] * B["cotton"]["yield_kg_mu"]
check("C1 棉花 ET=Kc×Y=2.67×120=320.4 m³/亩", close(cot_ET, 320.4, 1e-9) and close(D["cotton"]["ET_total_m3mu"], 320.4, 1e-9))
cot_stages = []
for s in B["cotton"]["stages"]:
    days = drange(s["dates"])
    H = s["root_depth_m"]
    cot_stages.append({"stage": s["stage"], "days": days, "n": len(days), "H": H,
                       "mod": s["modulus_pct"], "gw": s["groundwater_pct"],
                       "Wmax": 667 * H * B["cotton"]["porosity"] * B["cotton"]["theta_max"],
                       "Wmin": 667 * H * B["cotton"]["porosity"] * B["cotton"]["theta_min"]})
for s in cot_stages:
    s["ET_d"] = cot_ET * s["mod"] / 100.0 / s["n"]
    s["G_d"] = s["gw"] / 100.0 * s["ET_d"]
check("C2 棉花四阶段天数合计200d、模比合计100%",
      sum(s["n"] for s in cot_stages) == 200 and sum(s["mod"] for s in cot_stages) == 100)
check("C3 棉花 Wmax/Wmin=667nHθmax/θmin（幼苗140.87/98.61）",
      close(cot_stages[0]["Wmax"], 140.87, 0.01) and close(cot_stages[0]["Wmin"], 98.61, 0.01)
      and close(D["cotton"]["stages"][0]["Wmax"], 140.87, 0.01))
Wt_each = 667 * (0.6 - 0.5) * B["cotton"]["porosity"] * B["cotton"]["theta_initial"]
check("C4 棉花 Wt=667(H2−H1)nθ̄=16.01 m³/亩（6/17、7/29、8/27）",
      close(round(Wt_each, 2), 16.01, 1e-9))

# 有效降雨复算（20 个阶段×旬时段）
periods = [(x["stage"], x["period"]) for x in D["cotton"]["effective_rain_periods"]]
p0_daily = {}
eff = []
n_runs = 0
for stage, ds in periods:
    dd = drange(ds)
    runs, cur = [], []
    for d in dd:
        if rain(d) > 0:
            cur.append(d)
        else:
            if cur:
                runs.append(cur)
                cur = []
    if cur:
        runs.append(cur)
    p_sum = 0.0
    for run in runs:
        n_runs += 1
        tot = sum(rain(d) for d in run)
        coef = 0.0 if tot < 5 else (0.9 if tot <= 50 else 0.75)
        pe = coef * tot
        p_sum += pe
        if pe > 0:
            p0_daily[run[-1]] = p0_daily.get(run[-1], 0.0) + pe * MM2M3MU
    eff.append({"stage": stage, "period": ds, "Pe_mm": round(p_sum, 2), "Pe_m3mu": round(p_sum * MM2M3MU, 2)})
P0_mm = sum(x["Pe_mm"] for x in eff)
P0_m3mu = sum(x["Pe_m3mu"] for x in eff)
CO = D["cotton"]
check("C5 棉花有效降雨20时段=426.36 mm=284.37 m³/亩（宋426.60/284.40，取整差）",
      close(P0_mm, 426.36, 0.01) and close(P0_m3mu, 284.37, 0.01)
      and close(CO["P0_total_mm"], 426.36, 0.01) and close(CO["P0_total_m3mu"], 284.37, 0.01),
      f"{P0_mm:.2f}/{P0_m3mu:.2f}")
check("C6 棉花有效降雨时段逐行复算一致（20行）",
      [(x["stage"], x["period"], x["Pe_mm"], x["Pe_m3mu"]) for x in eff]
      == [(x["stage"], x["period"], x["Pe_mm"], x["Pe_m3mu"]) for x in CO["effective_rain_periods"]])
check("C7 棉花有效降雨事件29次（合并连续雨日、记最后一天）", n_runs == 29, f"{n_runs}")
check("C8 有效降雨系数规则抽查：4/21—4/23 5.3mm→4.77mm；5/3—5/7 133.0mm→99.75mm",
      any(e["start"] == "1972-04-21" and close(e["Pe_mm"], 4.77, 0.01) and e["coef"] == 0.9
          for e in CO["effective_rain_events"])
      and any(e["start"] == "1972-05-03" and close(e["Pe_mm"], 99.75, 0.01) and e["coef"] == 0.75
              for e in CO["effective_rain_events"]))

# 棉花逐日水量平衡复算
W = B["cotton"]["W0_m3mu"]
prevH = None
cot_events = []
cot_daily = []
for s in cot_stages:
    for d in s["days"]:
        Wt = 0.0
        if prevH is not None and s["H"] > prevH:
            Wt = Wt_each
        prevH = s["H"]
        P = p0_daily.get(d, 0.0)
        W = W - s["ET_d"] + s["G_d"] + Wt + P
        M = Dr = 0.0
        if W > s["Wmax"]:
            Dr = W - s["Wmax"]
            W = s["Wmax"]
        if W < s["Wmin"]:
            M = s["Wmax"] - W
            W = s["Wmax"]
            cot_events.append({"date": d, "m3mu": round(M, 2), "stage": s["stage"]})
        cot_daily.append({"date": d, "M": M, "D": Dr, "W_end": W, "Wt": Wt, "P": P})
cot_drain = sum(round(r["D"], 2) for r in cot_daily)
cot_total = sum(e["m3mu"] for e in cot_events)
check("C9 棉花灌水3次：4/28 42.97、7/29 59.37、9/18 68.04 m³/亩",
      [(e["date"].isoformat(), e["m3mu"]) for e in cot_events]
      == [("1972-04-28", 42.97), ("1972-07-29", 59.37), ("1972-09-18", 68.04)]
      and [(e["date"], e["quota_m3mu"]) for e in CO["events"]]
      == [(e["date"].isoformat(), e["m3mu"]) for e in cot_events],
      str([(e["date"].isoformat(), e["m3mu"]) for e in cot_events]))
check("C10 棉花总定额170.38 m³/亩（表3-4取整43.0+59.4+68.0=170.4）",
      close(cot_total, 170.38, 1e-9) and close(CO["total_quota_m3mu"], 170.38, 0.01))
check("C11 棉花排水合计=135.51 m³/亩", close(cot_drain, 135.51, 0.01) and close(CO["drainage_total_m3mu"], 135.51, 0.01),
      f"{cot_drain:.2f}")
check("C12 棉花逐日平衡闭合差≈0、期末W=213.2 m³/亩",
      abs(CO.get("closure_residual_m3mu", 9)) < 1e-6 and close(round(W, 1), 213.2, 0.05),
      f"closure={CO.get('closure_residual_m3mu')} W={W:.2f}")
check("C13 棉花逐旬表20行、各时段P0与灌水排水汇总一致",
      len(CO["period_balance"]) == 20
      and close(sum(r["P0_mm"] for r in CO["period_balance"]), 426.36, 0.02)
      and close(sum(r["M"] for r in CO["period_balance"]), 170.38, 0.05)
      and close(sum(r["D"] for r in CO["period_balance"]), 135.51, 0.05))
check("C14 棉花逐旬表期初/期末储水连续（W_end_i=W_start_{i+1}）",
      all(close(CO["period_balance"][i]["W_end"], CO["period_balance"][i + 1]["W_start"], 0.15)
          for i in range(19)))
check("C15 棉花ET/雨量/制度未变（仅种植比例影响q）：与宋表3-4同日期同定额",
      [(e["date"], e["quota_m3mu"]) for e in CO["events"]]
      == [("1972-04-28", 42.97), ("1972-07-29", 59.37), ("1972-09-18", 68.04)])

# =====================================================================
# D. 灌水率与设计灌水率
# =====================================================================
SCH = D["irrigation_rate"]["schedule"]
check("D1 修正后灌水安排共31次（早稻5+中稻11+晚稻12+棉花3）",
      len(SCH) == 31 and sum(1 for x in SCH if x["crop"] == "早稻") == 5
      and sum(1 for x in SCH if x["crop"] == "中稻") == 11
      and sum(1 for x in SCH if x["crop"] == "双季晚稻") == 12
      and sum(1 for x in SCH if x["crop"] == "棉花") == 3)
q_err = []
for x in SCH:
    ds, de = date.fromisoformat(x["start_iso"]), date.fromisoformat(x["end_iso"])
    T = (de - ds).days + 1
    q = ALPHA[x["crop"]] * x["quota_m3mu"] / (8.64 * T)
    mid = ds + timedelta(days=T // 2)
    if not (T == x["T_d"] and close(q, x["q_exact"], 1e-9) and close(round(q, 3), x["q"], 1e-9)
            and mid.month == int(x["mid"].split("/")[0]) and mid.day == int(x["mid"].split("/")[1])):
        q_err.append((x["crop"], x["seq"], T, q))
check("D2 每次灌水 q=αm/(8.64T)、T=起止含首尾、中间日期=始+T//2 全部一致", not q_err, str(q_err[:2]))

overlap = []
for crop in ("早稻", "中稻", "双季晚稻", "棉花"):
    evs = sorted([x for x in SCH if x["crop"] == crop], key=lambda z: z["start_iso"])
    for a, b in zip(evs, evs[1:]):
        if a["end_iso"] >= b["start_iso"]:
            overlap.append((crop, a["seq"], b["seq"]))
check("D3 同作物各次灌水不重叠", not overlap, str(overlap))

t_bad = []
for x in SCH:
    T = x["T_d"]
    if x["crop"] in ("早稻", "中稻") and "泡田" in x["seq"]:
        ok = 8 <= T <= 12
    elif x["crop"] == "双季晚稻" and "泡田" in x["seq"]:
        ok = 5 <= T <= 7
    elif x["crop"] == "棉花":
        ok = 5 <= T <= 10
    else:
        ok = 3 <= T <= 5
    if not ok:
        t_bad.append((x["crop"], x["seq"], T))
check("D4 各次灌水延续时间T在任务建议区间内", not t_bad, str(t_bad))

shift_bad = []
orig = {}
# 早稻含泡田 4/13（宋表2-1-3 第1次），其后为逐日水量平衡生育期灌水日期
orig["早稻"] = [pmd(B["early_rice"]["soak"]["start"])] + [date.fromisoformat(e["date"]) for e in D["early_rice"]["events"]]
for e in D["cotton"]["events"]:
    orig.setdefault("棉花", []).append(date.fromisoformat(e["date"]))
for k, key in (("中稻", "medium"), ("双季晚稻", "late")):
    orig[k] = [pmd(e["date"]) for e in B["medium_late_rice"][key]["events"]]
for crop in ("早稻", "中稻", "双季晚稻", "棉花"):
    evs = sorted([x for x in SCH if x["crop"] == crop], key=lambda z: z["start_iso"])
    o = sorted(orig[crop])
    if len(evs) != len(o):
        shift_bad.append((crop, "count", len(evs), len(o)))
        continue
    for x, od in zip(evs, o):
        sh = (date.fromisoformat(x["start_iso"]) - od).days
        if abs(sh) > 3:
            shift_bad.append((crop, x["seq"], sh))
check("D5 各次灌水相对原设计日期移动<=3d", not shift_bad, str(shift_bad))

quota_bad = []
for crop in ("中稻", "双季晚稻"):
    key = "medium" if crop == "中稻" else "late"
    evs = sorted([x for x in SCH if x["crop"] == crop], key=lambda z: z["start_iso"])
    oq = [e["quota_m3mu"] for e in B["medium_late_rice"][key]["events"]]
    for x, q0 in zip(evs, oq):
        if not close(x["quota_m3mu"], q0, 1e-9):
            quota_bad.append((crop, x["seq"], x["quota_m3mu"], q0))
for x in SCH:
    if x["crop"] == "早稻" and x["seq"] != "泡田":
        idx = int(x["seq"]) - 1
        if not close(x["quota_m3mu"], D["early_rice"]["events"][idx]["quota_m3mu"], 1e-9):
            quota_bad.append(("早稻", x["seq"], x["quota_m3mu"]))
    if x["crop"] == "棉花":
        idx = int(x["seq"]) - 1
        if not close(x["quota_m3mu"], round(D["cotton"]["events"][idx]["quota_m3mu"], 1), 1e-9):
            quota_bad.append(("棉花", x["seq"], x["quota_m3mu"]))
check("D6 各次定额取自制制度（中/晚稻照表1-6；早稻按水量平衡；棉花按表3-4取整）", not quota_bad, str(quota_bad[:3]))

q_daily = {}
for x in SCH:
    ds, de = date.fromisoformat(x["start_iso"]), date.fromisoformat(x["end_iso"])
    T = (de - ds).days + 1
    val = ALPHA[x["crop"]] * x["quota_m3mu"] / (8.64 * T)
    for i in range(T):
        d = ds + timedelta(days=i)
        q_daily[d] = q_daily.get(d, 0.0) + val
nz = sorted([v for v in q_daily.values() if v > 1e-12], reverse=True)
qd, qmax, qmin = nz[29], nz[0], nz[-1]
days_ge = sum(1 for v in nz if v >= qd - 1e-12)
M = D["irrigation_rate"]["metrics"]
check("D7 q设=降序第30个日灌水率=0.636574 m³/(s·万亩)、≥q设天数30d",
      close(qd, 0.6365740740740741, 1e-9) and days_ge == 30 and close(M["q_design"], qd, 1e-9)
      and M["days_ge_qd"] == 30)
check("D8 qmax=0.742670、qmin=0.245949 复算一致",
      close(qmax, 0.7426697530864197, 1e-9) and close(qmin, 0.24594907407407407, 1e-9)
      and close(M["q_max"], qmax, 1e-9) and close(M["q_min"], qmin, 1e-9))
check("D9 修正约束：qmax/q设=1.1667<=1.2、qmin/q设=0.3864>=0.3",
      qmax / qd <= 1.2 + 1e-12 and qmin / qd >= 0.3 - 1e-12
      and close(M["q_max_over_qd"], qmax / qd, 1e-9) and close(M["q_min_over_qd"], qmin / qd, 1e-9))
check("D10 非零日灌水率115d、停水105d（4/1—11/6）",
      len(D["irrigation_rate"]["daily_q_nonzero"]) == 115 and D["irrigation_rate"]["daily_q_zero_days"] == 105
      and sum(1 for d in drange("4/1-11/6") if q_daily.get(d, 0) <= 1e-12) == 105)
check("D11 日灌水率序列逐日复算一致（四舍五入6位）",
      all(close(D["irrigation_rate"]["daily_q_nonzero"].get(d.isoformat(), 0.0), round(q_daily.get(d, 0.0), 6), 1e-9)
          for d in drange("4/1-11/6") if q_daily.get(d, 0) > 1e-12))
check("D12 q设非抄宋（0.636574≠宋0.482253）", abs(qd - 0.482253) > 0.1)

# =====================================================================
# E. 支渠流量与效率链
# =====================================================================
def sigma(A, m, Q):
    return A / (100.0 * Q ** m)


BR = D["branch_canals"]
branch_err = []
for name in ("一支", "二支", "三支", "四支"):
    area = B["branch_canals"]["areas_wanmu"][name]
    L = B["branch_canals"]["lengths_km"][name]
    Qf = area * qd
    Qn_net = Qf / (3 * 5) / 0.95
    s_n = sigma(1.9, 0.40, Qn_net)
    Qn_g = Qn_net * (1 + s_n * 1.0)
    eta_n = 1 / (1 + s_n * 1.0)
    Qd_net = 5 * Qn_g
    s_d = sigma(1.9, 0.40, Qd_net)
    Qd_g = Qd_net * (1 + s_d * 1.4)
    eta_d = 1 / (1 + s_d * 1.4)
    Qz_net = 3 * Qd_g
    s_z = sigma(1.9, 0.40, Qz_net)
    Qz_g = Qz_net * (1 + s_z * L)
    eta_z = 1 / (1 + s_z * L)
    eta_w = Qf / Qz_g
    eta_s = eta_n * eta_d * eta_z
    exp = {"Qfield": Qf, "Qnong_net": Qn_net, "sigma_nong": s_n, "Qnong_gross": Qn_g,
           "eta_nong": eta_n, "Qdou_net": Qd_net, "sigma_dou": s_d, "Qdou_gross": Qd_g,
           "eta_dou": eta_d, "Qzhi_net": Qz_net, "sigma_zhi": s_z, "Qzhi_gross": Qz_g,
           "eta_zhi": eta_z, "eta_water": eta_w, "eta_system": eta_s}
    for k, v in exp.items():
        if not close(BR[name][k], v, max(1e-9, abs(v) * 1e-9)):
            branch_err.append((name, k, BR[name][k], v))
check("E1 四支渠流量链复算一致（Q田净/农/斗/支净毛、σ、η）", not branch_err, str(branch_err[:2]))
check("E2 全灌区 Q田净=q设×12=7.6389 m³/s",
      close(sum(B["branch_canals"]["areas_wanmu"][n] * qd for n in ("一支", "二支", "三支", "四支")), qd * 12, 1e-9)
      and close(qd * 12, 7.6389, 0.001))
check("E3 三支渠 Q支毛=2.2640 m³/s、η支水=0.8267、η系=0.8702",
      close(BR["三支"]["Qzhi_gross"], 2.2640, 0.001) and close(BR["三支"]["eta_water"], 0.8267, 0.0001)
      and close(BR["三支"]["eta_system"], 0.8702, 0.0001))
check("E4 支渠 Q支毛 非抄宋（1.9844/2.3575/2.2640/2.6391≠宋1.526/1.813/1.741/2.030）",
      all(abs(BR[n]["Qzhi_gross"] - s) > 0.1 for n, s in
          (("一支", 1.526), ("二支", 1.813), ("三支", 1.741), ("四支", 2.030))))

# =====================================================================
# F. 干渠各段流量
# =====================================================================
MF = D["main_canal_flow"]
seg_by = {s["name"]: s for s in MF["segments"]}
Q1 = BR["一支"]["Qzhi_gross"]
Q2 = BR["二支"]["Qzhi_gross"]
Q3 = BR["三支"]["Qzhi_gross"]
Q4 = BR["四支"]["Qzhi_gross"]
sCD = sigma(3.4, 0.50, Q4)
QCD = Q4 * (1 + sCD * 3.2)
QBC_net = QCD + Q3
sBC = sigma(1.9, 0.40, QBC_net)
QBC = QBC_net * (1 + sBC * 3.2)
QAB_net = QBC + Q2
sAB = sigma(1.9, 0.40, QAB_net)
QAB = QAB_net * (1 + sAB * 3.0)
QOA_net = QAB + Q1
sOA = sigma(1.9, 0.40, QOA_net)
QOA = QOA_net * (1 + sOA * 1.0)
check("F1 CD段 Q净=四支毛、σ=3.4/(100Q^0.5)、Q毛=2.8158",
      close(seg_by["CD"]["Q_net"], Q4, 1e-9) and close(seg_by["CD"]["sigma"], sCD, 1e-12)
      and close(seg_by["CD"]["Q_gross"], QCD, 1e-9) and close(QCD, 2.8158, 0.001))
check("F2 BC段 Q净=CD毛+三支毛、Q毛=5.2410",
      close(seg_by["BC"]["Q_net"], QBC_net, 1e-9) and close(seg_by["BC"]["sigma"], sBC, 1e-12)
      and close(seg_by["BC"]["Q_gross"], QBC, 1e-9) and close(QBC, 5.2410, 0.001))
check("F3 AB段 Q净=BC毛+二支毛、Q毛=7.7909",
      close(seg_by["AB"]["Q_net"], QAB_net, 1e-9) and close(seg_by["AB"]["sigma"], sAB, 1e-12)
      and close(seg_by["AB"]["Q_gross"], QAB, 1e-9) and close(QAB, 7.7909, 0.001))
check("F4 OA段 Q净=AB毛+一支毛、Q毛=Q渠首=9.8500",
      close(seg_by["OA"]["Q_net"], QOA_net, 1e-9) and close(seg_by["OA"]["sigma"], sOA, 1e-12)
      and close(seg_by["OA"]["Q_gross"], QOA, 1e-9) and close(MF["Q_head"], QOA, 1e-9)
      and close(QOA, 9.8500, 0.001))
check("F5 Q加大=J干1.20×Q渠首=11.8199 m³/s",
      close(MF["Q_enlarged_flow"], 1.20 * QOA, 1e-9) and close(MF["Q_enlarged_flow"], 11.8199, 0.001))
check("F6 干渠Q渠首 非抄宋（9.8500≠宋7.632）", abs(MF["Q_head"] - 7.632) > 1.0)

# =====================================================================
# G. 干渠横断面
# =====================================================================
def manning(b, h, m, n, i):
    A = (b + m * h) * h
    P = b + 2 * h * math.sqrt(1 + m * m)
    R = A / P
    return A / n * R ** (2 / 3) * math.sqrt(i), A, P, R


def solve_hj(Qj, b, m, n, i):
    lo, hi = 0.05, 10.0
    for _ in range(120):
        h = 0.5 * (lo + hi)
        if manning(b, h, m, n, i)[0] < Qj:
            lo = h
        else:
            hi = h
    return 0.5 * (lo + hi)


SEC = D["sections"]
sec_def = {"OA": (0.0004, 1.25, QOA), "AB": (0.0004, 1.25, QAB),
           "BC": (0.0004, 1.25, QBC), "CD": (0.0005, 1.50, QCD)}
sec_err = []
for seg, (i, m, Q) in sec_def.items():
    s = SEC[seg]
    A = (s["b"] + m * s["hd"]) * s["hd"]
    P = s["b"] + 2 * s["hd"] * math.sqrt(1 + m * m)
    R = A / P
    Qc = A / 0.025 * R ** (2 / 3) * math.sqrt(i)
    v = Q / A
    err = (Qc - Q) / Q * 100
    hj = round(solve_hj(1.25 * Q, s["b"], m, 0.025, i), 2)
    dh = round(hj / 4 + 0.2, 2)
    H = round(s["hd"] + dh, 2)
    v_ns = 0.4 * math.sqrt(R)
    exp = {"A": A, "P": P, "R": R, "Q_calc": Qc, "v": v, "error_pct": err, "V_non_silt": v_ns,
           "hj": hj, "delta_h": dh, "H": H}
    for k, val in exp.items():
        if not close(s[k], val, max(1e-6, abs(val) * 1e-6)):
            sec_err.append((seg, k, s[k], val))
check("G1 四段断面几何/曼宁/流速/超高/渠深复算一致", not sec_err, str(sec_err[:3]))
check("G2 曼宁反算流量误差均<=0.15%",
      all(abs(SEC[k]["error_pct"]) <= 0.15 for k in sec_def),
      str({k: round(SEC[k]["error_pct"], 4) for k in sec_def}))
check("G3 各段流速均大于不淤流速 V不淤=0.4√R",
      all(SEC[k]["v"] > SEC[k]["V_non_silt"] for k in sec_def),
      str({k: (round(SEC[k]["v"], 3), round(SEC[k]["V_non_silt"], 3)) for k in sec_def}))
check("G4 V不冲因宋文缺K未复算（null + 缺项说明）",
      all(SEC[k]["V_non_scour"] is None and "K" in SEC[k]["non_scour_note"] for k in sec_def))
check("G5 断面设计流量取自干渠各段Q毛（OA/AB/BC/CD）",
      all(close(SEC[k]["Q"], seg_by[k]["Q_gross"], 1e-9) for k in sec_def))
check("G6 断面尺寸非抄宋（hd/b 较宋加大）",
      SEC["OA"]["hd"] > 1.60 and SEC["OA"]["b"] > 3.81 and SEC["CD"]["hd"] > 1.10 and SEC["CD"]["b"] > 1.39)
check("G7 断面参数照宋：n=0.025、J=1.25、m=1.25(OA/AB/BC)/1.50(CD)",
      all(SEC[k]["n"] == 0.025 for k in sec_def)
      and SEC["OA"]["m"] == 1.25 and SEC["CD"]["m"] == 1.50
      and close(SEC["OA"]["Q_enlarged_section"], 1.25 * QOA, 1e-9))

# =====================================================================
# H. 纵断面
# =====================================================================
WL = {"0+000": 30.50, "0+200": 22.20, "1+000": 21.88, "4+000": 20.68,
      "7+200": 19.40, "10+400": 17.80, "11+100": 17.45}
check("H1 H进=30.50=A—A河底30.00+壅水0.50",
      close(B["water_levels"]["H_in_m"], 30.50, 1e-9)
      and close(B["water_levels"]["riverbed_A_A_m"] + B["water_levels"]["backwater_m"], 30.50, 1e-9))
check("H2 0+200 集中跌差8.30m（30.50→22.20）", close(30.50 - 22.20, 8.30, 1e-9)
      and close(B["water_levels"]["drop_0_200_m"], 8.30, 1e-9))
check("H3 水位沿程复算：22.20→21.88→20.68→19.40→17.80→17.45",
      close(WL["1+000"], WL["0+200"] - 800 * 0.0004, 1e-9)
      and close(WL["4+000"], WL["1+000"] - 3000 * 0.0004, 1e-9)
      and close(WL["7+200"], WL["4+000"] - 3200 * 0.0004, 1e-9)
      and close(WL["10+400"], WL["7+200"] - 3200 * 0.0005, 1e-9)
      and close(WL["11+100"], WL["10+400"] - 700 * 0.0005, 1e-9))
PN = D["profile_nodes"]
check("H4 纵断面7个节点水位与宋一致",
      [(n["sta"], n["water_level_m"]) for n in PN] == [(k, WL[k]) for k in WL])
check("H5 渠底=水位−hd、渠顶=水位+Δh 复算一致",
      all(close(n["bed_m"], round(n["water_level_m"] - n["hd_m"], 3), 1e-9)
          and close(n["bank_top_m"], round(n["water_level_m"] + n["delta_h_m"], 3), 1e-9) for n in PN))
GROUND = {"0+000": 30.0, "0+200": None, "1+000": 22.1, "4+000": 20.3,
          "7+200": 19.3, "10+400": 18.8, "11+100": 18.3}
check("H6 地面端点照宋反算、0+200地面留空不编",
      all((n["ground_m"] is None and GROUND[n["sta"]] is None) if GROUND[n["sta"]] is None
          else close(n["ground_m"], GROUND[n["sta"]], 1e-9) for n in PN)
      and PN[1]["ground_m"] is None and PN[1]["cut_depth_m"] is None)
check("H7 挖深=地面−渠底（0+000=1.25、10+400=2.20）",
      all(close(n["cut_depth_m"], round(n["ground_m"] - n["bed_m"], 3), 1e-9) for n in PN if n["ground_m"] is not None)
      and close(PN[0]["cut_depth_m"], 1.25, 1e-9) and close(PN[5]["cut_depth_m"], 2.20, 1e-9))
check("H8 纵断面节点水位不随两组替换数据变化（与宋节点相同）",
      [n["water_level_m"] for n in PN] == [30.50, 22.20, 21.88, 20.68, 19.40, 17.80, 17.45])

# =====================================================================
# I. 土方（挖深表与纵断面同源：同桩号只取一个挖深）
# =====================================================================
EW = D["earthwork"]
CUT_STA = {n["sta"]: n["cut_depth_m"] for n in PN if n["cut_depth_m"] is not None}
ew_err = []
for r in EW["rows"]:
    a, b = r["range"].split("—")
    seg = r["section"]
    sec = SEC[seg]
    ha, hb = CUT_STA[a], CUT_STA[b]
    Sa = round(sec["b"] * ha + sec["m"] * ha ** 2, 4)
    Sb = round(sec["b"] * hb + sec["m"] * hb ** 2, 4)
    V = round((Sa + Sb) / 2 * r["L_m"], 1)
    exp = {"cut_start": ha, "cut_end": hb, "S_start": Sa, "S_end": Sb, "volume_m3": V}
    for k, val in exp.items():
        if not close(r[k], val, 1e-6):
            ew_err.append((r["name"], k, r[k], val))
check("I1 五段土方平均断面法 S=bh+mh²、V=(S0+S1)/2×L 复算一致（S保留4位）", not ew_err, str(ew_err[:3]))
check("I2 土方合计=89631.0 m³（OA10244.6/AB27991.2/BC19404.8/CD24907.7/退水7082.7）",
      close(EW["total_m3"], 89631.0, 0.05) and close(sum(r["volume_m3"] for r in EW["rows"]), 89631.0, 0.05)
      and [round(r["volume_m3"], 1) for r in EW["rows"]] == [10244.6, 27991.2, 19404.8, 24907.7, 7082.7])
check("I3 挖深表与土方表同源：各段起/终点挖深=纵断面同桩号节点挖深",
      all(close(r["cut_start"], CUT_STA[r["range"].split("—")[0]], 1e-9)
          and close(r["cut_end"], CUT_STA[r["range"].split("—")[1]], 1e-9) for r in EW["rows"])
      and [CUT_STA[k] for k in ("0+000", "1+000", "4+000", "7+200", "10+400", "11+100")]
      == [1.25, 1.97, 1.27, 1.35, 2.20, 2.05])
check("I4 同桩号不再出现第二套挖深（AB/BC/CD起点=1.97/1.27/1.35，非1.87/1.07/1.10）",
      close(EW["rows"][1]["cut_start"], 1.97, 1e-9) and close(EW["rows"][2]["cut_start"], 1.27, 1e-9)
      and close(EW["rows"][3]["cut_start"], 1.35, 1e-9)
      and not (close(EW["rows"][1]["cut_start"], 1.87, 0.01) or close(EW["rows"][2]["cut_start"], 1.07, 0.01)
               or close(EW["rows"][3]["cut_start"], 1.10, 0.01)))
check("I5 宋文原挖深连续单一：1+000 1.72、4+000 1.12、7+200 1.20、10+400 2.10（0+000 1.10、11+100 1.95反算）",
      EW["song_original_cut_depths_m"] == {"0+000": 1.10, "1+000": 1.72, "4+000": 1.12, "7+200": 1.20,
                                           "10+400": 2.10, "11+100": 1.95}
      and B["song_original_cut_depths"]["1+000"] == 1.72)
check("I6 OA 主值=整段线性平均1.25→1.97=10244.6；0+200不拆分（拆分参考10811.3，+566.7）",
      close(EW["rows"][0]["volume_m3"], 10244.6, 0.05)
      and close(EW["oa_0_200"]["split_reference_m3"], 10811.3, 0.05)
      and close(EW["oa_0_200"]["split_delta_m3"], 566.7, 0.05)
      and close(EW["oa_0_200"]["total_with_split_reference_m3"], 90197.7, 0.05)
      and "不拆分" in EW["oa_0_200"]["note"])
check("I7 土方合计非抄宋（89631≠宋73434，+16197/+22.1%）",
      abs(EW["total_m3"] - 73434) > 1000 and close(EW["diff_vs_song_m3"], 16197.0, 0.1)
      and close(EW["diff_vs_song_pct"], 22.1, 0.05))
check("I8 典型三支首段单列待补、不编造（宋参考1655 m³）",
      EW["typical_branch"]["status"] == "待补" and EW["typical_branch"]["song_reference_m3"] == 1655
      and "不编造" in EW["typical_branch"]["note"])

# =====================================================================
# J. 交付文件、CSV 与对照文档
# =====================================================================
files = ["calc_base_data.json", "calculation.json", "calculation_report.md", "tables_ch2_ch7.md",
         "canal_profile_nodes.csv", "earthwork_summary.csv", "compare_with_song.md", "verify_calc.py"]
check("J1 交付文件齐全（8个）", all(os.path.isfile(os.path.join(HERE, f)) for f in files))

with open(os.path.join(HERE, "canal_profile_nodes.csv"), encoding="utf-8-sig") as f:
    prof_csv = list(csv.DictReader(f))
check("J2 canal_profile_nodes.csv 7行与JSON一致（含0+200留空）",
      len(prof_csv) == 7 and prof_csv[0]["桩号"] == "0+000"
      and close(float(prof_csv[0]["渠底高程m"]), PN[0]["bed_m"], 1e-9)
      and close(float(prof_csv[0]["挖深m"]), PN[0]["cut_depth_m"], 1e-9)
      and prof_csv[1]["地面高程m"] == "" and prof_csv[1]["挖深m"] == ""
      and close(float(prof_csv[-1]["挖深m"]), PN[-1]["cut_depth_m"], 1e-9))

with open(os.path.join(HERE, "earthwork_summary.csv"), encoding="utf-8-sig") as f:
    ew_csv = list(csv.DictReader(f))
check("J3 earthwork_summary.csv 5段+合计+典型三支待补行与JSON一致（AB/BC/CD起点=1.97/1.27/1.35）",
      len(ew_csv) == 7 and close(float(ew_csv[0]["挖方V(m³)"]), EW["rows"][0]["volume_m3"], 1e-9)
      and close(float(ew_csv[4]["挖方V(m³)"]), EW["rows"][4]["volume_m3"], 1e-9)
      and close(float(ew_csv[1]["起点挖深(m)"]), 1.97, 1e-9)
      and close(float(ew_csv[2]["起点挖深(m)"]), 1.27, 1e-9)
      and close(float(ew_csv[3]["起点挖深(m)"]), 1.35, 1e-9)
      and ew_csv[5]["分段"].startswith("干渠全线") and close(float(ew_csv[5]["挖方V(m³)"]), EW["total_m3"], 1e-9)
      and "待补" in ew_csv[6]["备注"])

cmp_txt = open(os.path.join(HERE, "compare_with_song.md"), encoding="utf-8").read()
tbl_txt = open(os.path.join(HERE, "tables_ch2_ch7.md"), encoding="utf-8").read()
rep_txt = open(os.path.join(HERE, "calculation_report.md"), encoding="utf-8").read()
check("J4 compare_with_song.md 含宋/新并排、结构一致与差异归因",
      all(k in cmp_txt for k in ("宋最终版", "王欣妍重算", "结构一致", "差异归因", "蒸发量", "种植比例", "未能对照")))
check("J5 tables_ch2_ch7.md 含表2-1-1-1至表7-1各表号（含表7-1A挖深同源核对）",
      all(k in tbl_txt for k in ("表2-1-1-1", "表2-1-1", "表2-1-3", "表3-1", "表3-3", "表3-4", "表3-5",
                                 "表4-1", "表4-2", "表5-1", "表6-1", "表7-1A", "表7-1")))
check("J6 calculation_report.md 含框架说明、替换数据、缺失项、闭合差与最终土方89631.0",
      all(k in rep_txt for k in ("按宋振阳组4最终版框架重算", "替换蒸发量", "替换种植比例", "缺失", "闭合差",
                                 "89631.0", "同源", "10811.3")))
check("J7 宋原值仅作对照列，未作为本稿结果（ET/q设/Q渠首/土方均不同）",
      close(D["early_rice"]["ET_total_mm"], 259.61, 0.01) and abs(M["q_design"] - 0.482253) > 0.1
      and abs(MF["Q_head"] - 7.632) > 1.0 and abs(EW["total_m3"] - 73434) > 1000)
check("J8 旧目录 calc_output_v3 保留未覆盖",
      os.path.isdir(os.path.join(HERE, "..", "calc_output_v3"))
      and os.path.isfile(os.path.join(HERE, "..", "calc_output_v3", "calculation.json")))
check("J9 calc_base_data.json 两处替换值单列且与宋原值分列",
      "replacement_values" in B and "song_original_values" in B
      and "replaced_source" in B["replacement_values"])
check("J10 本目录为 calc_output_final_ref（非 v3）", os.path.basename(HERE) == "calc_output_final_ref")

print("\n" + "=" * 60)
print(f"PASS={PASS}  FAIL={FAIL}  TOTAL={PASS + FAIL}")
if FAIL:
    print("FAILED:", "; ".join(FAILS))
    sys.exit(1)
print("关键结果：")
print(f"  早稻 E0={D['early_rice']['E0_total_mm']:.2f} mm, ET={D['early_rice']['ET_total_mm']:.2f} mm"
      f"={D['early_rice']['ET_total_m3mu']:.2f} m³/亩, 生育期定额={D['early_rice']['growth_quota_m3mu']:.2f}, "
      f"总定额={D['early_rice']['total_quota_m3mu']:.2f} m³/亩, {len(D['early_rice']['events'])}次")
print(f"  棉花 ET={D['cotton']['ET_total_m3mu']:.1f} m³/亩, P0={D['cotton']['P0_total_mm']:.2f} mm"
      f"={D['cotton']['P0_total_m3mu']:.2f} m³/亩, 灌水={D['cotton']['total_quota_m3mu']:.2f} m³/亩, "
      f"{len(D['cotton']['events'])}次")
print(f"  q设={M['q_design']:.6f}, qmax={M['q_max']:.6f}, qmin={M['q_min']:.6f}, "
      f"qmax/q设={M['q_max_over_qd']:.4f}, qmin/q设={M['q_min_over_qd']:.4f}, >=q设 {M['days_ge_qd']}d")
print("  支渠 Q支毛: " + ", ".join(f"{n}={BR[n]['Qzhi_gross']:.4f}" for n in ("一支", "二支", "三支", "四支")))
print(f"  干渠 Q渠首={MF['Q_head']:.4f}, Q加大(J=1.20)={MF['Q_enlarged_flow']:.4f}")
print("  断面 hd/b: " + ", ".join(f"{k}={SEC[k]['hd']:.2f}/{SEC[k]['b']:.2f}" for k in ("OA", "AB", "BC", "CD")))
print(f"  土方合计={EW['total_m3']:.1f} m³ (典型三支首段待补)")
