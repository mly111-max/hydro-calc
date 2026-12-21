"""以宋振阳组4最终版为框架，仅替换蒸发量与种植比例，重算王欣妍灌区课程设计。

输出：calculation.json、calculation_report.md、tables_ch2_ch7.md、
      canal_profile_nodes.csv、earthwork_summary.csv
用法：python3 calc_final_ref.py
"""
import calendar
import csv
import json
import math
import os
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = json.load(open(os.path.join(HERE, "calc_base_data.json"), encoding="utf-8"))
YEAR = 1972
MM_TO_M3MU = 0.667
K_Q = 1.0 / 8.64
D0 = date(YEAR, 4, 1)

E0_MONTH = {int(k): float(v) for k, v in BASE["replacement_values"]["evaporation_mm"].items()}
ALPHA = {k: v / 100.0 for k, v in BASE["replacement_values"]["planting_ratio_pct"].items()}
RAIN = {int(m): {int(d): float(v) for d, v in days.items()} for m, days in BASE["rainfall_mm"]["data"].items()}


def drange(s):
    a, b = s.split("-")
    d1 = date(YEAR, *map(int, a.split("/")))
    d2 = date(YEAR, *map(int, b.split("/")))
    out, cur = [], d1
    while cur <= d2:
        out.append(cur)
        cur += timedelta(days=1)
    return out


def rain_on(d):
    return RAIN.get(d.month, {}).get(d.day, 0.0)


def iso(d):
    return d.isoformat()


# =====================================================================
# 1. 蒸发量与早稻 ET / 水量平衡
# =====================================================================
E0_DAY = {}
for m, v in E0_MONTH.items():
    nd = calendar.monthrange(YEAR, m)[1]
    for dd in range(1, nd + 1):
        E0_DAY[date(YEAR, m, dd)] = v / nd

early_stages = []
for s in BASE["early_rice"]["stages"]:
    days = drange(s["dates"])
    wl = s["water_layer_mm"]
    if wl == "自然落干":
        lo = up = mx = None
    else:
        lo, up, mx = [float(x) for x in wl.split("-")]
    early_stages.append({
        "stage": s["stage"], "dates": s["dates"], "days": days, "days_n": len(days),
        "water_layer_mm": wl, "lo": lo, "up": up, "mx": mx,
        "modulus_pct": s["modulus_pct"], "seepage_mm_d": s["seepage_mm_d"],
    })
early_E0_total = sum(E0_DAY[d] for s in early_stages for d in s["days"])
for s in early_stages:
    s["E0_stage_mm"] = sum(E0_DAY[d] for d in s["days"])
    s["ET_stage_mm"] = early_E0_total * s["modulus_pct"] / 100.0
    s["ET_mm_d"] = s["ET_stage_mm"] / s["days_n"]
    s["seepage_stage_mm"] = s["seepage_mm_d"] * s["days_n"]
    s["consumption_mm_d"] = s["ET_mm_d"] + s["seepage_mm_d"]
early_ET_total = sum(s["ET_stage_mm"] for s in early_stages)
early_seepage_total = sum(s["seepage_stage_mm"] for s in early_stages)

# 早稻逐日模拟（宋口径：初始 h=20mm；h<min 灌至 max；h>max 排至 max；黄熟自然落干）
h = BASE["early_rice"]["h0_mm"]
early_events, early_records = [], []
early_P_exact = early_M_exact = early_D_exact = 0.0
for s in early_stages:
    natural = s["stage"] == "黄熟"
    for d in s["days"]:
        P = rain_on(d)
        early_P_exact += P
        h_prev = h
        h = h_prev + P - s["ET_mm_d"] - s["seepage_mm_d"]
        M = D = 0.0
        if not natural:
            if h > s["mx"]:
                D = h - s["mx"]
                h = s["mx"]
            elif h < s["lo"]:
                M = s["up"] - h
                h = s["up"]
                early_events.append({"date": iso(d), "stage": s["stage"], "quota_mm": round(M, 2),
                                     "quota_m3mu": round(M * MM_TO_M3MU, 2)})
        early_M_exact += M
        early_D_exact += D
        early_records.append({
            "date": iso(d), "stage": s["stage"], "water_layer_mm": s["water_layer_mm"],
            "consumption_mm": round(s["consumption_mm_d"], 2), "rain_mm": P,
            "h_prev_mm": round(h_prev, 1), "irrigation_mm": round(M, 2), "drainage_mm": round(D, 2),
            "h_end_mm": round(h, 1),
        })
early_growth_quota_mm = sum(e["quota_mm"] for e in early_events)
early_growth_quota_m3mu = sum(e["quota_m3mu"] for e in early_events)
soak = BASE["early_rice"]["soak"]
early_total_mm = soak["quota_mm"] + early_growth_quota_mm
early_total_m3mu = soak["quota_m3mu"] + early_growth_quota_m3mu
early_drain_total = sum(r["drainage_mm"] for r in early_records)
# 闭合校核（按全精度求和；黄熟期 h 不强制灌排，按实际末值闭合）
early_closure = (BASE["early_rice"]["h0_mm"] + early_P_exact + early_M_exact
                 - early_ET_total - early_seepage_total - early_D_exact - h)

# =====================================================================
# 2. 棉花 ET / 有效降雨 / 逐日水量平衡
# =====================================================================
cotton_stages = []
for s in BASE["cotton"]["stages"]:
    days = drange(s["dates"])
    H = s["root_depth_m"]
    cotton_stages.append({
        "stage": s["stage"], "dates": s["dates"], "days": days, "days_n": len(days),
        "modulus_pct": s["modulus_pct"], "groundwater_pct": s["groundwater_pct"], "H_m": H,
        "Wmax": 667 * H * 0.48 * 0.88, "Wmin": 667 * H * 0.48 * 0.616,
    })
cotton_ET_total = BASE["cotton"]["ET_m3mu"]
for s in cotton_stages:
    s["ET_stage_m3mu"] = cotton_ET_total * s["modulus_pct"] / 100.0
    s["ET_m3mu_d"] = s["ET_stage_m3mu"] / s["days_n"]
    s["G_m3mu_d"] = s["groundwater_pct"] / 100.0 * s["ET_m3mu_d"]

# 宋表3-1 的 20 个阶段×旬时段（4/21—11/6）
COTTON_PERIODS = [
    ("幼苗", "4/21-4/30"), ("幼苗", "5/1-5/10"), ("幼苗", "5/11-5/20"), ("幼苗", "5/21-5/31"),
    ("幼苗", "6/1-6/10"), ("幼苗", "6/11-6/16"), ("现蕾", "6/17-6/30"), ("现蕾", "7/1-7/10"),
    ("现蕾", "7/11-7/20"), ("现蕾", "7/21-7/28"), ("开花结铃", "7/29-8/10"), ("开花结铃", "8/11-8/20"),
    ("开花结铃", "8/21-8/26"), ("吐絮", "8/27-9/10"), ("吐絮", "9/11-9/20"), ("吐絮", "9/21-9/30"),
    ("吐絮", "10/1-10/10"), ("吐絮", "10/11-10/20"), ("吐絮", "10/21-10/31"), ("吐絮", "11/1-11/6"),
]
p0_daily = {}
rain_events, eff_rows = [], []
for stage, ds in COTTON_PERIODS:
    dd = drange(ds)
    runs, cur = [], []
    for d in dd:
        if rain_on(d) > 0:
            cur.append(d)
        else:
            if cur:
                runs.append(cur)
                cur = []
    if cur:
        runs.append(cur)
    p0_sum = 0.0
    for run in runs:
        tot = sum(rain_on(d) for d in run)
        a = 0.0 if tot < 5 else (0.9 if tot <= 50 else 0.75)
        pe_mm = a * tot
        if pe_mm > 0:
            p0_daily[run[-1]] = p0_daily.get(run[-1], 0.0) + pe_mm * MM_TO_M3MU
        p0_sum += pe_mm
        rain_events.append({"stage": stage, "period": ds, "start": iso(run[0]), "end": iso(run[-1]),
                            "days": len(run), "rain_mm": round(tot, 1), "coef": a,
                            "Pe_mm": round(pe_mm, 2), "Pe_m3mu": round(pe_mm * MM_TO_M3MU, 2)})
    eff_rows.append({"stage": stage, "period": ds, "Pe_mm": round(p0_sum, 2),
                     "Pe_m3mu": round(p0_sum * MM_TO_M3MU, 2)})
cotton_P0_mm = sum(r["Pe_mm"] for r in eff_rows)
cotton_P0_m3mu = sum(r["Pe_m3mu"] for r in eff_rows)

# 逐日模拟（宋口径：W0=102；W=W−ET+G+Wt+P0；W>Wmax 排至 Wmax；W<Wmin 灌至 Wmax）
W = BASE["cotton"]["W0_m3mu"]
prevH = None
cotton_events, cotton_records = [], []
c_ET = c_G = c_Wt = c_P = c_M = c_D = 0.0
for s in cotton_stages:
    for d in s["days"]:
        Wt = 0.0
        if prevH is not None and s["H_m"] > prevH:
            Wt = 667 * (s["H_m"] - prevH) * 0.48 * BASE["cotton"]["theta_initial"]
        prevH = s["H_m"]
        P = p0_daily.get(d, 0.0)
        W_prev = W
        W = W_prev - s["ET_m3mu_d"] + s["G_m3mu_d"] + Wt + P
        M = D = 0.0
        if W > s["Wmax"]:
            D = W - s["Wmax"]
            W = s["Wmax"]
        if W < s["Wmin"]:
            M = s["Wmax"] - W
            W = s["Wmax"]
            cotton_events.append({"date": iso(d), "stage": s["stage"], "quota_m3mu": round(M, 2)})
        c_ET += s["ET_m3mu_d"]
        c_G += s["G_m3mu_d"]
        c_Wt += Wt
        c_P += P
        c_M += M
        c_D += D
        cotton_records.append({
            "date": iso(d), "stage": s["stage"], "W_prev": round(W_prev, 2), "ET": round(s["ET_m3mu_d"], 4),
            "Wt": round(Wt, 2), "G": round(s["G_m3mu_d"], 4), "P0": round(P, 2),
            "irrigation": round(M, 2), "drainage": round(D, 2), "W_end": round(W, 2),
            "Wmax": round(s["Wmax"], 2), "Wmin": round(s["Wmin"], 2),
        })
cotton_total_m3mu = sum(e["quota_m3mu"] for e in cotton_events)
cotton_drain_total = sum(r["drainage"] for r in cotton_records)
cotton_closure = BASE["cotton"]["W0_m3mu"] + c_P + c_G + c_Wt + c_M - c_ET - c_D - W

# 棉花逐旬汇总（表3-3）
cotton_period_rows = []
for (stage, ds), eff in zip(COTTON_PERIODS, eff_rows):
    dd = drange(ds)
    recs = [r for r in cotton_records if date.fromisoformat(r["date"]) in set(dd)]
    start_W = recs[0]["W_prev"]
    ET = sum(r["ET"] for r in recs)
    Wt = sum(r["Wt"] for r in recs)
    G = sum(r["G"] for r in recs)
    P0 = sum(r["P0"] for r in recs)
    M = sum(r["irrigation"] for r in recs)
    D = sum(r["drainage"] for r in recs)
    end_W = recs[-1]["W_end"]
    cotton_period_rows.append({
        "stage": stage, "period": ds, "W_start": round(start_W, 1), "ET": round(ET, 2),
        "Wt": round(Wt, 2), "G": round(G, 2), "net": round(ET - Wt - G, 2),
        "P0_mm": eff["Pe_mm"], "P0_m3mu": eff["Pe_m3mu"], "M": round(M, 2), "D": round(D, 2),
        "W_end": round(end_W, 1),
    })

# =====================================================================
# 3. 灌水率与设计灌水率（表3-5 修正后安排）
# =====================================================================
# 修正后安排（宋体例；按初始制度 + 同作物不重叠/T在任务区间/qmax≤1.2q设/qmin≥0.3q设 搜索得到，最大移3d）
SCHED = [
    ("早稻", "泡田", 70.0, "4/13", "4/24", 12),
    ("早稻", "1", 13.99, "4/28", "5/1", 4),
    ("早稻", "2", 21.44, "6/10", "6/12", 3),
    ("早稻", "3", 21.25, "6/16", "6/19", 4),
    ("早稻", "4", 22.47, "7/11", "7/14", 4),
    ("中稻", "1（泡田）", 75.0, "5/7", "5/16", 10),
    ("中稻", "2", 25.0, "5/26", "5/29", 4),
    ("中稻", "3", 25.0, "6/4", "6/7", 4),
    ("中稻", "4", 25.0, "6/10", "6/13", 4),
    ("中稻", "5", 30.0, "6/20", "6/23", 4),
    ("中稻", "6", 30.0, "7/2", "7/5", 4),
    ("中稻", "7", 30.0, "7/8", "7/11", 4),
    ("中稻", "8", 30.0, "7/14", "7/17", 4),
    ("中稻", "9", 30.0, "7/19", "7/21", 3),
    ("中稻", "10", 25.0, "7/28", "8/1", 5),
    ("中稻", "11", 20.0, "8/10", "8/13", 4),
    ("双季晚稻", "1（泡田）", 70.0, "7/22", "7/27", 6),
    ("双季晚稻", "2", 15.0, "7/28", "7/31", 4),
    ("双季晚稻", "3", 25.0, "8/2", "8/5", 4),
    ("双季晚稻", "4", 20.0, "8/9", "8/11", 3),
    ("双季晚稻", "5", 25.0, "8/12", "8/15", 4),
    ("双季晚稻", "6", 30.0, "8/23", "8/26", 4),
    ("双季晚稻", "7", 30.0, "8/27", "8/30", 4),
    ("双季晚稻", "8", 30.0, "8/31", "9/2", 3),
    ("双季晚稻", "9", 30.0, "9/6", "9/9", 4),
    ("双季晚稻", "10", 30.0, "9/12", "9/14", 3),
    ("双季晚稻", "11", 30.0, "9/19", "9/23", 5),
    ("双季晚稻", "12", 20.0, "9/30", "10/3", 4),
    ("棉花", "1", 43.0, "4/28", "5/2", 5),
    ("棉花", "2", 59.4, "7/28", "8/5", 9),
    ("棉花", "3", 68.0, "9/18", "9/24", 7),
]


def parse_md(s):
    m, d = map(int, s.split("/"))
    return date(YEAR, m, d)


q_daily = {}
sched_rows = []
for crop, seq, quota, s, e, T in SCHED:
    ds, de = parse_md(s), parse_md(e)
    n = (de - ds).days + 1
    val = ALPHA[crop] * quota / (8.64 * n)
    mid = ds + timedelta(days=n // 2)
    for i in range(n):
        q_daily[ds + timedelta(days=i)] = q_daily.get(ds + timedelta(days=i), 0.0) + val
    sched_rows.append({"crop": crop, "seq": seq, "area_pct": ALPHA[crop] * 100, "quota_m3mu": quota,
                       "start": s, "end": e, "mid": f"{mid.month}/{mid.day}", "T_d": n,
                       "q": round(val, 3), "q_exact": val, "start_iso": iso(ds), "end_iso": iso(de)})
nz_q = sorted([v for v in q_daily.values() if v > 1e-12], reverse=True)
q_design = nz_q[29]
q_max = max(nz_q)
q_min = min(nz_q)
q_count_ge = sum(1 for v in nz_q if v >= q_design - 1e-12)
q_metrics = {"q_design": q_design, "q_max": q_max, "q_min": q_min, "days_ge_qd": q_count_ge,
             "q_max_over_qd": q_max / q_design, "q_min_over_qd": q_min / q_design,
             "criteria": "q设=降序第30个日灌水率（累积30d以上最大）；要求 qmax≤1.2q设、qmin≥0.3q设"}

# =====================================================================
# 4. 支渠流量与干渠各段流量
# =====================================================================
def sigma(A, m, Q):
    return A / (100.0 * Q ** m)


def branch_chain(Qfield, L, A=1.9, m=0.40, eta_field=0.95):
    Qnong_field = Qfield / (5 * 3)
    Qnong_net = Qnong_field / eta_field
    s_n = sigma(A, m, Qnong_net)
    Qnong_gross = Qnong_net * (1 + s_n * 1.0)
    eta_n = 1 / (1 + s_n * 1.0)
    Qdou_net = 5 * Qnong_gross
    s_d = sigma(A, m, Qdou_net)
    Qdou_gross = Qdou_net * (1 + s_d * 1.4)
    eta_d = 1 / (1 + s_d * 1.4)
    Qzhi_net = 3 * Qdou_gross
    s_z = sigma(A, m, Qzhi_net)
    Qzhi_gross = Qzhi_net * (1 + s_z * L)
    eta_z = 1 / (1 + s_z * L)
    return {
        "Qfield": Qfield, "Qnong_field": Qnong_field, "Qnong_net": Qnong_net, "sigma_nong": s_n,
        "Qnong_gross": Qnong_gross, "eta_nong": eta_n, "Qdou_net": Qdou_net, "sigma_dou": s_d,
        "Qdou_gross": Qdou_gross, "eta_dou": eta_d, "Qzhi_net": Qzhi_net, "sigma_zhi": s_z,
        "Qzhi_gross": Qzhi_gross, "eta_zhi": eta_z, "eta_field": eta_field,
        "eta_water": Qfield / Qzhi_gross, "eta_system": eta_n * eta_d * eta_z,
    }


branches = {}
for name in ("一支", "二支", "三支", "四支"):
    area = BASE["branch_canals"]["areas_wanmu"][name]
    L = BASE["branch_canals"]["lengths_km"][name]
    Qf = area * q_design
    branches[name] = branch_chain(Qf, L)
    branches[name]["area_wanmu"] = area
    branches[name]["L_km"] = L

Q1 = branches["一支"]["Qzhi_gross"]
Q2 = branches["二支"]["Qzhi_gross"]
Q3 = branches["三支"]["Qzhi_gross"]
Q4 = branches["四支"]["Qzhi_gross"]

# 干渠 CD→BC→AB→OA（宋口径：CD 轻砂壤土 A=3.4,m=0.50；其余中粘壤土 A=1.9,m=0.40）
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
main_segments = [
    {"name": "CD", "from": "7+200", "to": "10+400", "L_km": 3.2, "soil": "轻砂壤土", "A": 3.4, "m_soil": 0.50,
     "Q_net": Q4, "sigma": sCD, "Q_gross": QCD},
    {"name": "BC", "from": "4+000", "to": "7+200", "L_km": 3.2, "soil": "中粘壤土", "A": 1.9, "m_soil": 0.40,
     "Q_net": QBC_net, "sigma": sBC, "Q_gross": QBC},
    {"name": "AB", "from": "1+000", "to": "4+000", "L_km": 3.0, "soil": "中粘壤土", "A": 1.9, "m_soil": 0.40,
     "Q_net": QAB_net, "sigma": sAB, "Q_gross": QAB},
    {"name": "OA", "from": "0+000", "to": "1+000", "L_km": 1.0, "soil": "中粘壤土", "A": 1.9, "m_soil": 0.40,
     "Q_net": QOA_net, "sigma": sOA, "Q_gross": QOA},
]
Q_head = QOA
Q_enlarged_flow = 1.20 * Q_head


# =====================================================================
# 5. 干渠横断面（按宋 5.2.2 试算 hd，曼宁反求 b；n=0.025、J=1.25、Δh=hj/4+0.2）
# =====================================================================
def manning(b, h, m, n, i):
    A = (b + m * h) * h
    P = b + 2 * h * math.sqrt(1 + m * m)
    R = A / P
    return A / n * R ** (2 / 3) * math.sqrt(i), A, P, R


def solve_b(Q, h, m, n, i):
    lo, hi = 0.0, 100.0
    for _ in range(100):
        b = 0.5 * (lo + hi)
        if manning(b, h, m, n, i)[0] < Q:
            lo = b
        else:
            hi = b
    return 0.5 * (lo + hi)


def solve_hj(Qj, b, m, n, i):
    lo, hi = 0.05, 10.0
    for _ in range(100):
        h = 0.5 * (lo + hi)
        if manning(b, h, m, n, i)[0] < Qj:
            lo = h
        else:
            hi = h
    return 0.5 * (lo + hi)


SECTION_DEF = [
    ("OA", "0+000—1+000", 1.0, 0.0004, 1.25, 1.75),
    ("AB", "1+000—4+000", 3.0, 0.0004, 1.25, 1.65),
    ("BC", "4+000—7+200", 3.2, 0.0004, 1.25, 1.45),
    ("CD", "7+200—10+400", 3.2, 0.0005, 1.50, 1.20),
]
Q_BY_SEG = {"OA": QOA, "AB": QAB, "BC": QBC, "CD": QCD}
sections = {}
for seg, rng, L, i, m, hd in SECTION_DEF:
    Q = Q_BY_SEG[seg]
    b = round(solve_b(Q, hd, m, 0.025, i), 2)
    Qc, A, P, R = manning(b, hd, m, 0.025, i)
    v = Q / A
    err = (Qc - Q) / Q * 100
    hj = round(solve_hj(1.25 * Q, b, m, 0.025, i), 2)
    dh = round(hj / 4 + 0.2, 2)
    H = round(hd + dh, 2)
    v_ns = 0.4 * math.sqrt(R)  # V不淤=0.4√R（宋文 C=0.3~0.4，取上限0.4）
    sections[seg] = {
        "segment": seg, "range": rng, "L_km": L, "Q": Q, "i": i, "m": m, "n": 0.025,
        "hd": hd, "b": b, "A": A, "P": P, "R": R, "v": v, "Q_calc": Qc, "error_pct": err,
        "V_non_silt": v_ns, "V_non_scour": None,
        "non_silt_pass": v >= v_ns, "non_scour_note": "宋文缺 K 值，V不冲=KQ^0.1 无法复算；需补 K",
        "hj": hj, "delta_h": dh, "H": H, "Q_enlarged_section": 1.25 * Q,
    }

# =====================================================================
# 6. 纵断面（水位照宋；渠底=水位−新hd；渠顶=水位+新Δh；地面线端点照宋）
# =====================================================================
WL = {k: float(v) for k, v in BASE["water_levels"]["nodes_m"].items()}
GROUND = {k: (None if v is None else float(v)) for k, v in BASE["ground_endpoints_derived"].items()
          if "+" in k}
NODE_DEF = [
    ("0+000", "OA", "渠首（H进）", "H进=30.50=A—A河底30.00+拦河坝壅水0.50（宋文壅水为暂定值）"),
    ("0+200", "OA", "集中跌差节点", "陡坡集中跌差8.30 m（30.50→22.20）；宋文未给0+200地面高程与陡坡结构尺寸；下游侧按地面约22.00 m 校核挖深约1.55 m（复核假定，不参与OA土方拆分）"),
    ("1+000", "OA/AB", "OA-AB分界", "宋文OA终点挖深1.72 m、AB起点挖深1.72 m"),
    ("4+000", "AB/BC", "AB-BC分界", "宋文AB终点/BC起点挖深1.12 m"),
    ("7+200", "BC/CD", "BC-CD分界", "宋文BC终点/CD起点挖深1.20 m"),
    ("10+400", "CD/return", "CD-退水段分界", "宋文CD终点挖深2.10 m"),
    ("11+100", "return", "渠尾", "退水段末端；地面由宋退水段6282 m³反算（挖深约1.95 m）"),
]
profile_nodes = []
for sta, seg, typ, note in NODE_DEF:
    _key = seg.split("/")[0]
    sec = sections["CD" if _key == "return" else _key]
    wl = WL[sta]
    bed = wl - sec["hd"]
    bank = wl + sec["delta_h"]
    g = GROUND.get(sta)
    cut = (g - bed) if g is not None else None
    profile_nodes.append({
        "sta": sta, "segment": seg, "type": typ, "water_level_m": wl, "hd_m": sec["hd"],
        "bed_m": round(bed, 3), "delta_h_m": sec["delta_h"], "bank_top_m": round(bank, 3),
        "ground_m": g, "cut_depth_m": (None if cut is None else round(cut, 3)),
        "note": note,
    })

# =====================================================================
# 7. 土方（宋平均断面法：S=b·h_cut+m·h_cut²；V=(F0+F1)/2×L）
#    挖深与表6-1纵断面同源：同桩号只取一个挖深（分界桩按上游段hd），
#    下一段起点沿用同一挖深（宋文：OA终点1.72=AB起点1.72 等）。
# =====================================================================
CUT_BY_STA = {n["sta"]: n["cut_depth_m"] for n in profile_nodes if n["cut_depth_m"] is not None}
EW_DEF = [
    ("OA", "0+000—1+000", 1000.0, "OA", "0+000", "1+000"),
    ("AB", "1+000—4+000", 3000.0, "AB", "1+000", "4+000"),
    ("BC", "4+000—7+200", 3200.0, "BC", "4+000", "7+200"),
    ("CD", "7+200—10+400", 3200.0, "CD", "7+200", "10+400"),
    ("退水段", "10+400—11+100", 700.0, "CD", "10+400", "11+100"),
]
earth_rows = []
for name, rng, L, seg, a, b in EW_DEF:
    sec = sections[seg]
    ha = CUT_BY_STA[a]
    hb = CUT_BY_STA[b]
    Sa = round(sec["b"] * ha + sec["m"] * ha ** 2, 4)
    Sb = round(sec["b"] * hb + sec["m"] * hb ** 2, 4)
    V = round((Sa + Sb) / 2 * L, 1)
    earth_rows.append({"name": name, "range": rng, "L_m": L, "section": seg, "b": sec["b"], "m": sec["m"],
                       "hd": sec["hd"], "cut_start": round(ha, 3), "cut_end": round(hb, 3),
                       "S_start": Sa, "S_end": Sb, "volume_m3": V})
earth_total = round(sum(r["volume_m3"] for r in earth_rows), 1)

# OA 含 0+200 集中跌差（8.30 m）：主值按宋法整段线性平均 1.25→1.97；
# 若按 0+200 下游侧地面约22.00 m（挖深约1.55 m）拆分，仅作敏感性参考，不采用。
_oa_b, _oa_m = sections["OA"]["b"], sections["OA"]["m"]
_s0 = round(_oa_b * 1.25 + _oa_m * 1.25 ** 2, 4)
_s2 = round(_oa_b * 1.55 + _oa_m * 1.55 ** 2, 4)
_s1 = round(_oa_b * 1.97 + _oa_m * 1.97 ** 2, 4)
_oa_split = round((_s0 + _s2) / 2 * 200 + (_s2 + _s1) / 2 * 800, 1)
_song_cut = {"0+000": 1.10, "1+000": 1.72, "4+000": 1.12, "7+200": 1.20,
             "10+400": 2.10, "11+100": 1.95}

# =====================================================================
# 8. 输出 JSON
# =====================================================================
OUT = {
    "meta": {
        "title": "王欣妍灌区课程设计——以宋振阳组4最终版为框架（仅替换蒸发量与种植比例）",
        "framework": "宋振阳组4《农田水利学课程设计计算书》最终版",
        "replaced": ["蒸发量（mm）：4—7月 76.4/92.0/80.2/111.8；8—11月 100.2/81.7/87.7/53.5",
                     "种植比例：早稻40%、中稻50%、双季晚稻55%、棉花25%"],
        "data_policy": "其余基础表照宋最终版；宋的数值只作 compare_with_song.md 对照，不作为本稿结果；缺失项见 calc_base_data.json 的 missing_from_song。",
    },
    "base_data": {
        "evaporation_mm": E0_MONTH, "planting_ratio_pct": {k: v * 100 for k, v in ALPHA.items()},
        "rainfall_monthly_mm": BASE["rainfall_mm"]["monthly_sum_mm"],
        "source": "calc_base_data.json（逐项标注宋章/表号）",
    },
    "early_rice": {
        "E0_total_mm": round(early_E0_total, 2), "ET_total_mm": round(early_ET_total, 2),
        "ET_total_m3mu": round(early_ET_total * MM_TO_M3MU, 2),
        "seepage_total_mm": round(early_seepage_total, 2),
        "stages": [{k: (round(v, 2) if isinstance(v, float) else v) for k, v in s.items()
                    if k not in ("days", "lo", "up", "mx")} for s in early_stages],
        "events": early_events, "soak": soak,
        "growth_quota_mm": round(early_growth_quota_mm, 2),
        "growth_quota_m3mu": round(early_growth_quota_m3mu, 2),
        "total_quota_mm": round(early_total_mm, 2), "total_quota_m3mu": round(early_total_m3mu, 2),
        "drainage_total_mm": round(early_drain_total, 2),
        "closure_residual_mm": round(early_closure, 6),
        "h0_mm": BASE["early_rice"]["h0_mm"],
        "daily_records": early_records,
    },
    "cotton": {
        "ET_total_m3mu": cotton_ET_total, "P0_total_mm": round(cotton_P0_mm, 2),
        "P0_total_m3mu": round(cotton_P0_m3mu, 2),
        "stages": [{k: (round(v, 2) if isinstance(v, float) else v) for k, v in s.items() if k != "days"}
                   for s in cotton_stages],
        "effective_rain_periods": eff_rows, "effective_rain_events": rain_events,
        "period_balance": cotton_period_rows,
        "events": cotton_events, "total_quota_m3mu": round(cotton_total_m3mu, 2),
        "drainage_total_m3mu": round(cotton_drain_total, 2),
        "closure_residual_m3mu": round(cotton_closure, 6),
        "W0": BASE["cotton"]["W0_m3mu"],
    },
    "irrigation_rate": {
        "schedule": sched_rows, "metrics": q_metrics,
        "daily_q_nonzero": {iso(d): round(v, 6) for d, v in sorted(q_daily.items()) if v > 1e-12},
        "daily_q_zero_days": sum(1 for d in drange("4/1-11/6") if q_daily.get(d, 0) <= 1e-12),
        "formula": "q = α·m/(8.64·T)",
    },
    "branch_canals": branches,
    "main_canal_flow": {
        "segments": main_segments, "Q_head": Q_head, "J_flow_text": 1.20,
        "Q_enlarged_flow": Q_enlarged_flow,
        "note": "Q加大=1.20×Q渠首按宋 4.1 文字；断面加大系数按宋 5.2.2 实算取 J=1.25（宋文两处不一致，沿用各自章节）",
    },
    "sections": sections,
    "profile_nodes": profile_nodes,
    "earthwork": {
        "rows": earth_rows, "total_m3": earth_total,
        "cut_depths_stations_m": CUT_BY_STA,
        "source_convention": "土方挖深与表6-1纵断面节点挖深同源（同桩号单一挖深）；分界桩按上游段断面hd计（1+000用OA、4+000用AB、7+200用BC、10+400用CD），下一段起点沿用同一挖深；与宋文土方章'OA终点1.72=AB起点1.72、AB终点1.12=BC起点1.12、BC终点1.20=CD起点1.20'的单一挖深做法一致。",
        "song_original_cut_depths_m": _song_cut,
        "oa_0_200": {
            "note": "OA 段含 0+200 集中跌差8.30 m；主值沿用宋法整段0+000—1+000线性平均1.25→1.97。0+200下游侧按地面约22.00 m校核挖深约1.55 m；宋文未给0+200地面与陡坡结构尺寸，不拆分、不编造。",
            "ground_0_200_assumed_m": 22.0,
            "cut_0_200_downstream_assumed_m": 1.55,
            "split_reference_m3": _oa_split,
            "adopted_m3": earth_rows[0]["volume_m3"],
            "split_delta_m3": round(_oa_split - earth_rows[0]["volume_m3"], 1),
            "total_with_split_reference_m3": round(earth_total + (_oa_split - earth_rows[0]["volume_m3"]), 1),
        },
        "typical_branch": {"status": "待补", "song_reference_m3": 1655,
                           "note": "宋文仅给典型三支首段1655 m³，未给长度/比降/糙率/断面，无法按新数据复算，不编造；单列，不计入干渠合计"},
        "song_reference_total_m3": 73434,
        "diff_vs_song_m3": round(earth_total - 73434, 1),
        "diff_vs_song_pct": round((earth_total - 73434) / 73434 * 100, 1),
        "method": "S=b·h_cut+m·h_cut²；V=(F0+F1)/2×L（宋七平均断面法）；挖深与纵断面同源，S保留4位、V保留1位",
    },
    "missing_from_song": BASE["missing_from_song"],
}
json.dump(OUT, open(os.path.join(HERE, "calculation.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# =====================================================================
# 9. CSV
# =====================================================================
with open(os.path.join(HERE, "canal_profile_nodes.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["节点", "桩号", "分段", "设计水位m", "设计水深hd_m", "渠底高程m", "超高Δh_m", "渠顶高程m",
                "地面高程m", "挖深m", "备注"])
    for n in profile_nodes:
        w.writerow([n["type"], n["sta"], n["segment"], f"{n['water_level_m']:.2f}", f"{n['hd_m']:.2f}",
                    f"{n['bed_m']:.3f}", f"{n['delta_h_m']:.2f}", f"{n['bank_top_m']:.3f}",
                    ("" if n["ground_m"] is None else f"{n['ground_m']:.2f}"),
                    ("" if n["cut_depth_m"] is None else f"{n['cut_depth_m']:.3f}"), n["note"]])

with open(os.path.join(HERE, "earthwork_summary.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["序号", "分段", "桩号范围", "长度L(m)", "断面", "b(m)", "m", "hd(m)", "起点挖深(m)",
                "终点挖深(m)", "起点S(m²)", "终点S(m²)", "挖方V(m³)", "备注"])
    for i, r in enumerate(earth_rows, 1):
        w.writerow([i, r["name"], r["range"], int(r["L_m"]), r["section"], f"{r['b']:.2f}", f"{r['m']:.2f}",
                    f"{r['hd']:.2f}", f"{r['cut_start']:.3f}", f"{r['cut_end']:.3f}",
                    f"{r['S_start']:.4f}", f"{r['S_end']:.4f}", f"{r['volume_m3']:.1f}",
                    "挖深与纵断面同源（同桩号单一挖深）"])
    w.writerow(["合计", "干渠全线（OA+AB+BC+CD+退水段）", "0+000—11+100", 11100, "—", "", "", "", "", "", "", "",
                f"{earth_total:.1f}", "宋平均断面法；未含典型三支首段"])
    w.writerow(["—", "典型三支首段（单列，不计入干渠合计）", "—", "", "", "", "", "", "", "", "", "", "",
                "宋文仅给1655 m³，缺长度/比降/断面，待补不编"])
print("calculation.json / CSV written; qd=%.6f qmax=%.6f qmin=%.6f earth=%.1f" % (q_design, q_max, q_min, earth_total))
