"""王欣妍 灌区灌溉系统规划设计（组6）—— v3 计算脚本

相对 v2 的主要变化（对应复核意见）：
  B3  5 月降雨双口径：主方案逐日之和 198.5；5/4=2.0（月计 108.5）全套敏感性
  M7  早稻主口径改为“仅降雨后超过允许最大蓄水才排水”；“阶段转换强制排水”作对照
  M2  修正后 T 必须落在任务书建议区间（早/中稻泡田 8~12、双季晚稻泡田 5~7、
      水稻生育期 3~5、棉花 5~10），同时满足 ±20%
  M3  修正目标 peak ≤ 1.15×q设、min ≥ 0.35×q设，q设取 0.571
  M4  重排以前移为主（前移 11 次 24 d，后移 8 次 14 d），并给出“仅前移”试算证据
  M1  早稻来水—耗水—排水分解表
  M5  三支按轻砂壤土 A=3.4、m=0.50 的对照
  M6  η系不含干渠；补 η干 0.93~0.96 假设后再与表4-24 比较
  m6  比降敏感性 i=1/2000、1/3000、1/5000
  B2  干渠/取水建筑物/1:25000 布置/土方/第6章 不编造，单列“可交性判断”

用法：python3 calc_irrigation.py [design_input.json] [输出目录]

复现说明：
  - 默认读取同目录 design_input.json，并复用同目录 water_calc/canal.py（已从 hydro-calc 仓库复制，零第三方依赖）；
  - 也可用环境变量 HYDRO_CALC_ROOT 指向 hydro-calc 仓库根目录（含 water_calc/canal.py）；
  - verify_calc.py 只读 calculation.json 与 chart_data.csv，不依赖 water_calc。
"""
import calendar
import csv
import json
import math
import os
import sys
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
# 复用 hydro-calc 仓库 water_calc/canal.py（零第三方依赖）；优先用本目录随附副本
for _cand in [os.environ.get("HYDRO_CALC_ROOT"), HERE,
              os.path.abspath(os.path.join(HERE, "..", "..")),
              "/workspace/hydro-calc-44k5acg6", os.path.abspath(os.path.join(HERE, "..", "..", ".."))]:
    if _cand and os.path.isdir(os.path.join(_cand, "water_calc")):
        sys.path.insert(0, _cand)
        break
from water_calc.canal import (canal_params, branch_design_flow, normal_depth,
                              trapezoid_geometry, manning_discharge, hydraulic_best_ratio)
from main_canal import compute_main_canal

_INPUT_CANDIDATES = [
    os.path.join(HERE, "design_input.json"),
    os.path.join(HERE, "..", "design_input.json"),
    "/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/irrigation_design/design_input.json",
]
INPUT_PATH = sys.argv[1] if len(sys.argv) > 1 else \
    next((p for p in _INPUT_CANDIDATES if os.path.isfile(p)), _INPUT_CANDIDATES[0])
OUT_DIR = sys.argv[2] if len(sys.argv) > 2 else HERE

YEAR = 1972
MM_TO_M3MU = 0.667          # 1 mm 水深 = 0.667 m³/亩
K_Q = 10000.0 / 86400.0     # q = K_Q * α * m / T，m 单位 m³/亩
ALPHA = {"早稻": 0.40, "中稻": 0.50, "双季晚稻": 0.55, "棉花": 0.25}
CROPS = ["早稻", "中稻", "双季晚稻", "棉花"]
DESIGN_Q = 0.571            # v3 设计灌水率（见报告 7.4 说明）
SERIES_START = date(YEAR, 4, 1)
SERIES_END = date(YEAR, 10, 31)
COTTON_ET_TOTAL = 2.67 * 120.0   # 棉花全生育期需水 320.4 m³/亩

with open(INPUT_PATH, encoding="utf-8") as f:
    INPUT = json.load(f)


def dstr(d):
    return d.isoformat()


def parse_dm(s, year=YEAR):
    d, m = s.split("/")
    return date(year, int(m), int(d))


def date_range(a, b):
    out, cur = [], a
    while cur <= b:
        out.append(cur)
        cur += timedelta(days=1)
    return out


def month_days(m):
    return calendar.monthrange(YEAR, m)[1]


# =====================================================================
# 1. 基础数据：降雨（主/5月108.5）、蒸发量
# =====================================================================
def make_rain(may108=False):
    rain = {}
    for ms, days in INPUT["rainfall_mm"].items():
        m = int(ms)
        for ds, v in days.items():
            if int(ds) <= month_days(m):
                rain[date(YEAR, m, int(ds))] = float(v)
    if may108:
        # 5 月月计 108.5 = 逐日之和 198.5 - 92.0 + 2.0，等价于 5/4 取 2.0 mm
        rain[date(YEAR, 5, 4)] = 2.0
    return rain


E0_DAY = {}
for ms, v in INPUT["evaporation_mm"].items():
    m = int(ms)
    nd = month_days(m)
    for d in range(1, nd + 1):
        E0_DAY[date(YEAR, m, d)] = float(v) / nd


# =====================================================================
# 2. 早稻逐日水量平衡
# =====================================================================
def build_early_stages(rain):
    stages = []
    for s in INPUT["early_rice_stages"]:
        d1, d2 = s["dates"].split("-")
        days = date_range(parse_dm(d1), parse_dm(d2))
        wl = s["water_layer_mm"]
        if wl == "自然落干":
            lo = up = mx = None
        else:
            lo, up, mx = [float(x) for x in wl.split("-")]
        stages.append({
            "stage": s["stage"], "days": days, "days_n": len(days),
            "modulus_pct": float(s["modulus_pct"]),
            "water_layer": wl, "lo": lo, "up": up, "mx": mx,
            "seepage_mm_d": float(s["seepage_mm_d"]),
        })
    et_total = sum(E0_DAY[d] for s in stages for d in s["days"])
    for s in stages:
        s["ET_total_mm"] = s["modulus_pct"] / 100.0 * et_total
        s["ET_mm_d"] = s["ET_total_mm"] / s["days_n"]
    return stages, et_total


def simulate_early(stages, rain, h0, rain_only=True):
    """早稻逐日平衡。
    rain_only=True ：仅当 P>0 且 h>允许最大蓄水时排水（v3 主口径，M7）
    rain_only=False：逐日 h>允许最大蓄水即排水（阶段转换也强制排水，v2 口径，对照）
    黄熟期不灌水；h<0 按 0 计，差额记入 dry_clamp_mm 以保证闭合。
    """
    h = float(h0)
    events, records = [], []
    for s in stages:
        natural = s["stage"] == "黄熟"
        for d in s["days"]:
            P = rain.get(d, 0.0)
            ET = s["ET_mm_d"]
            K = s["seepage_mm_d"]
            h_prev = h
            h = h_prev + P - ET - K
            M = D = clamp = 0.0
            if natural:
                if h < 0:
                    clamp = -h
                    h = 0.0
            else:
                if rain_only:
                    if P > 0 and h > s["mx"]:
                        D = h - s["mx"]
                        h = s["mx"]
                    elif h < s["lo"]:
                        M = s["up"] - h
                        h = s["up"]
                        events.append({"date": dstr(d), "stage": s["stage"],
                                       "quota_mm": M, "quota_m3mu": M * MM_TO_M3MU})
                else:
                    if h > s["mx"]:
                        D = h - s["mx"]
                        h = s["mx"]
                    elif h < s["lo"]:
                        M = s["up"] - h
                        h = s["up"]
                        events.append({"date": dstr(d), "stage": s["stage"],
                                       "quota_mm": M, "quota_m3mu": M * MM_TO_M3MU})
            records.append({
                "date": dstr(d), "stage": s["stage"],
                "h_prev_mm": h_prev, "rain_mm": P, "ET_mm": ET,
                "seepage_mm": K, "irrigation_mm": M, "drainage_mm": D,
                "dry_clamp_mm": clamp, "h_end_mm": h,
            })
    return events, records


def early_variant_pack(stages, rain, h0, rain_only):
    events, records = simulate_early(stages, rain, h0, rain_only)
    rain_gp = sum(r["rain_mm"] for r in records)
    et_gp = sum(r["ET_mm"] for r in records)
    seep_gp = sum(r["seepage_mm"] for r in records)
    irr_mm = sum(r["irrigation_mm"] for r in records)
    drain_mm = sum(r["drainage_mm"] for r in records)
    clamp_mm = sum(r["dry_clamp_mm"] for r in records)
    final_h = records[-1]["h_end_mm"]
    stage_quota = sum(e["quota_m3mu"] for e in events)
    # 黄熟期 h<0 时置 0，等价于补入 clamp_mm，故闭合式取 +clamp
    residual = h0 + rain_gp + irr_mm - et_gp - seep_gp - drain_mm + clamp_mm - final_h
    return {
        "h0_mm": h0,
        "drainage_rule": "仅降雨后超允许最大蓄水才排水" if rain_only else "阶段转换也强制排水（对照口径）",
        "n_events": len(events),
        "events": events,
        "stage_quota_m3mu": stage_quota,
        "soak_quota_m3mu": 70.0,
        "total_quota_m3mu": 70.0 + stage_quota,
        "rain_growth_mm": rain_gp,
        "ET_growth_mm": et_gp,
        "seepage_growth_mm": seep_gp,
        "irrigation_growth_mm": irr_mm,
        "drainage_mm": drain_mm,
        "dry_clamp_mm": clamp_mm,
        "final_h_mm": final_h,
        "closure_residual_mm": residual,
        "daily_records": records,
    }


# =====================================================================
# 3. 棉花逐日水量平衡
# =====================================================================
def build_cotton_stages():
    stages = []
    for s in INPUT["cotton_stages"]:
        if s["stage"] == "全生育期":
            continue
        d1, d2 = s["dates"].split("-")
        days = date_range(parse_dm(d1), parse_dm(d2))
        H = float(s["root_depth_m"])
        stages.append({
            "stage": s["stage"], "days": days, "days_n": len(days),
            "modulus_pct": float(s["modulus_pct"]),
            "groundwater_pct": float(s["groundwater_pct"]),
            "H_m": H,
            "Wmax": 667 * H * 0.48 * 0.88,
            "Wmin": 667 * H * 0.48 * 0.616,
        })
    for s in stages:
        s["ET_m3mu_d"] = s["modulus_pct"] / 100.0 * COTTON_ET_TOTAL / s["days_n"]
        s["G_m3mu_d"] = s["groundwater_pct"] / 100.0 * s["ET_m3mu_d"]
    return stages


def effective_rainfall(rain, alpha_mode="mid"):
    """连续有雨日合并、记最后一天；<5 mm 记 0；5~50 mm 与 >50 mm 取系数。"""
    dates = date_range(date(YEAR, 4, 1), date(YEAR, 11, 30))
    runs, cur = [], []
    for d in dates:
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
            a = 0.9 if alpha_mode == "mid" else 0.8
        else:
            a = 0.75 if alpha_mode == "mid" else 0.70
        pe_val_mm = a * tot
        pe[run[-1]] = pe_val_mm * MM_TO_M3MU
        evs.append({
            "start": dstr(run[0]), "end": dstr(run[-1]), "days": len(run),
            "rain_mm": tot, "coef": a, "Pe_mm": pe_val_mm,
            "Pe_m3mu": pe_val_mm * MM_TO_M3MU,
        })
    return pe, evs


def simulate_cotton(stages, pe, theta):
    W = 102.0
    prev_H = None
    root_increase_total = 0.0
    events, records = [], []
    for s in stages:
        if prev_H is not None and s["H_m"] > prev_H:
            inc = 667 * (s["H_m"] - prev_H) * 0.48 * theta
            W += inc
            root_increase_total += inc
        prev_H = s["H_m"]
        for d in s["days"]:
            P = pe.get(d, 0.0)
            G = s["G_m3mu_d"]
            ET = s["ET_m3mu_d"]
            W_prev = W
            W = W_prev + P + G - ET
            M = D = 0.0
            if W < s["Wmin"]:
                M = s["Wmax"] - W
                W = s["Wmax"]
                events.append({"date": dstr(d), "stage": s["stage"],
                               "quota_m3mu": M, "W_after": W})
            elif W > s["Wmax"]:
                D = W - s["Wmax"]
                W = s["Wmax"]
            records.append({
                "date": dstr(d), "stage": s["stage"], "W_prev": W_prev,
                "Pe_m3mu": P, "G_m3mu": G, "ET_m3mu": ET,
                "irrigation_m3mu": M, "drainage_m3mu": D, "W_end": W,
            })
    pe_total = sum(r["Pe_m3mu"] for r in records)
    et_total = sum(r["ET_m3mu"] for r in records)
    g_total = sum(r["G_m3mu"] for r in records)
    irr_total = sum(r["irrigation_m3mu"] for r in records)
    drain_total = sum(r["drainage_m3mu"] for r in records)
    final_W = records[-1]["W_end"]
    residual = 102.0 + root_increase_total + pe_total + g_total + irr_total - et_total - drain_total - final_W
    return {
        "theta": theta, "alpha_mode": pe["alpha_mode"],
        "n_events": len(events), "events": events,
        "total_quota_m3mu": irr_total,
        "drainage_m3mu": drain_total,
        "Pe_total_mm": pe["Pe_total_mm"],
        "Pe_total_m3mu": pe_total,
        "ET_total_m3mu": et_total,
        "G_total_m3mu": g_total,
        "root_increase_m3mu": root_increase_total,
        "final_W_m3mu": final_W,
        "closure_residual": residual,
        "daily_records": records,
    }


def cotton_pack(stages, rain, theta, alpha_mode):
    pe, evs = effective_rainfall(rain, alpha_mode)
    pe_total_mm = sum(e["Pe_mm"] for e in evs)
    pe["alpha_mode"] = alpha_mode
    pe["Pe_total_mm"] = pe_total_mm
    pack = simulate_cotton(stages, pe, theta)
    pack["effective_rainfall_events"] = evs
    # 有效降雨两种口径分列（不混用）：全序列 4/1—10/31（33 次）与棉花期 4/21 起（29 次）
    pack["Pe_total_mm_all"] = pe_total_mm
    pack["Pe_total_mm_cotton"] = sum(e["Pe_mm"] for e in evs if e["end"] >= "1972-04-21")
    pack["Pe_total_m3mu_all"] = pe_total_mm * MM_TO_M3MU
    pack["Pe_total_m3mu_cotton"] = pack["Pe_total_m3mu"]
    return pack


# =====================================================================
# 4. 灌水事件与修正方案
# =====================================================================
MAIN_CORRECTIONS = {
    # 早稻泡田：泡田期 4/13—4/24（12 d，4/24 结束、4/25 复苗）；灌水率修正时灌水延续时间 T 由原定 12 d 调为 10 d
    # （4/13—4/22），仍在任务书建议 8~12 d 与 ±20%（10~14 d）内；用于消除 4/25—4/27 的 3 d 短停水并保持最小比≥0.35×q设。
    ("早稻", "泡田", "1972-04-13"): (0, 10, 1.0),
    ("早稻", "生育期", "1972-04-25"): (+3, 4, 1.0),
    ("早稻", "生育期", "1972-05-02"): (0, 5, 1.0),
    ("早稻", "生育期", "1972-06-10"): (-3, 5, 1.05),
    ("早稻", "生育期", "1972-06-16"): (-1, 5, 1.05),
    ("棉花", "生育期", "1972-05-01"): (-3, 9, 1.0),
    ("棉花", "生育期", "1972-07-29"): (0, 9, 1.0),
    ("棉花", "生育期", "1972-09-18"): (-1, 10, 1.05),
    ("中稻", "泡田", "1972-05-07"): (0, 8, 1.1),
    ("中稻", "生育期", "1972-05-26"): (-3, 5, 1.0),
    ("中稻", "生育期", "1972-06-04"): (-2, 5, 0.95),
    ("中稻", "生育期", "1972-06-10"): (0, 5, 1.0),
    ("中稻", "生育期", "1972-06-20"): (0, 5, 1.0),
    ("中稻", "生育期", "1972-07-02"): (+2, 5, 0.95),
    ("中稻", "生育期", "1972-07-08"): (+1, 5, 1.0),
    ("中稻", "生育期", "1972-07-14"): (0, 4, 1.0),
    ("中稻", "生育期", "1972-07-22"): (+3, 4, 1.0),
    ("中稻", "生育期", "1972-07-29"): (0, 5, 0.95),
    ("中稻", "生育期", "1972-08-10"): (-3, 5, 1.1),
    ("双季晚稻", "泡田", "1972-07-19"): (-1, 7, 0.95),
    ("双季晚稻", "生育期", "1972-07-27"): (0, 5, 0.9),
    ("双季晚稻", "生育期", "1972-08-01"): (+2, 4, 1.05),
    ("双季晚稻", "生育期", "1972-08-07"): (0, 4, 1.0),
    ("双季晚稻", "生育期", "1972-08-12"): (0, 5, 1.0),
    ("双季晚稻", "生育期", "1972-08-23"): (+1, 4, 1.0),
    ("双季晚稻", "生育期", "1972-08-27"): (+1, 4, 1.0),
    ("双季晚稻", "生育期", "1972-08-31"): (+1, 5, 1.0),
    ("双季晚稻", "生育期", "1972-09-06"): (0, 5, 0.95),
    ("双季晚稻", "生育期", "1972-09-12"): (-1, 5, 1.0),
    ("双季晚稻", "生育期", "1972-09-19"): (-3, 5, 1.0),
    ("双季晚稻", "生育期", "1972-09-30"): (-3, 5, 1.0),
}

# 5 月按 108.5（5/4=2.0）时，早稻 6/6、6/12、6/18 三次生育期灌水替代 6/10、6/16
ALT_CORRECTIONS = {
    ("早稻", "泡田", "1972-04-13"): (0, 10, 1.0),
    ("早稻", "生育期", "1972-04-25"): (+3, 4, 1.0),
    ("早稻", "生育期", "1972-05-02"): (0, 5, 1.0),
    ("早稻", "生育期", "1972-06-06"): (-3, 4, 1.0),
    ("早稻", "生育期", "1972-06-12"): (-2, 5, 1.0),
    ("早稻", "生育期", "1972-06-18"): (-3, 5, 1.1),
    ("棉花", "生育期", "1972-05-01"): (-3, 9, 1.0),
    ("棉花", "生育期", "1972-07-29"): (0, 9, 1.0),
    ("棉花", "生育期", "1972-09-18"): (-1, 10, 1.05),
    ("中稻", "泡田", "1972-05-07"): (0, 8, 1.1),
    ("中稻", "生育期", "1972-05-26"): (-3, 4, 1.0),
    ("中稻", "生育期", "1972-06-04"): (-3, 5, 1.0),
    ("中稻", "生育期", "1972-06-10"): (-3, 5, 1.0),
    ("中稻", "生育期", "1972-06-20"): (0, 5, 1.0),
    ("中稻", "生育期", "1972-07-02"): (+2, 5, 1.0),
    ("中稻", "生育期", "1972-07-08"): (+1, 5, 1.0),
    ("中稻", "生育期", "1972-07-14"): (0, 4, 1.0),
    ("中稻", "生育期", "1972-07-22"): (+3, 4, 1.0),
    ("中稻", "生育期", "1972-07-29"): (0, 5, 0.9),
    ("中稻", "生育期", "1972-08-10"): (-3, 5, 1.1),
    ("双季晚稻", "泡田", "1972-07-19"): (-1, 7, 1.0),
    ("双季晚稻", "生育期", "1972-07-27"): (0, 5, 0.9),
    ("双季晚稻", "生育期", "1972-08-01"): (+2, 4, 1.0),
    ("双季晚稻", "生育期", "1972-08-07"): (0, 4, 1.0),
    ("双季晚稻", "生育期", "1972-08-12"): (0, 5, 1.0),
    ("双季晚稻", "生育期", "1972-08-23"): (+1, 4, 1.05),
    ("双季晚稻", "生育期", "1972-08-27"): (+1, 4, 1.0),
    ("双季晚稻", "生育期", "1972-08-31"): (+1, 5, 1.0),
    ("双季晚稻", "生育期", "1972-09-06"): (0, 5, 1.0),
    ("双季晚稻", "生育期", "1972-09-12"): (-1, 5, 1.0),
    ("双季晚稻", "生育期", "1972-09-19"): (-3, 5, 1.0),
    ("双季晚稻", "生育期", "1972-09-30"): (-3, 5, 1.0),
}


def task_T_rule(crop, kind):
    """任务书“建议的一次灌水延续时间”区间（d）。"""
    if crop == "棉花":
        return (5, 10)
    if kind == "泡田":
        return (5, 7) if crop == "双季晚稻" else (8, 12)
    return (3, 5)


def T_ranges(crop, kind, T):
    rule = task_T_rule(crop, kind)
    pm_lo, pm_hi = math.ceil(0.8 * T - 1e-9), math.floor(1.2 * T + 1e-9)
    lo = max(pm_lo, rule[0])
    hi = min(pm_hi, rule[1])
    return {"taskbook": list(rule), "pm20": [pm_lo, pm_hi], "allowed": [lo, hi]}


def build_events(early_events, cotton_events):
    ev = [{"crop": "早稻", "kind": "泡田", "date": date(YEAR, 4, 13), "quota": 70.0, "T": 12}]
    for e in early_events:
        ev.append({"crop": "早稻", "kind": "生育期", "date": date.fromisoformat(e["date"]),
                   "quota": e["quota_m3mu"], "T": 5})
    for e in cotton_events:
        ev.append({"crop": "棉花", "kind": "生育期", "date": date.fromisoformat(e["date"]),
                   "quota": e["quota_m3mu"], "T": 10})
    for r in INPUT["middle_rice_schedule"]:
        d = parse_dm(r["date"])
        q = float(r["quota"])
        if "泡田" in r["order"]:
            ev.append({"crop": "中稻", "kind": "泡田", "date": d, "quota": q, "T": 10})
        else:
            ev.append({"crop": "中稻", "kind": "生育期", "date": d, "quota": q, "T": 5})
    late = sorted(INPUT["late_rice_schedule"], key=lambda r: parse_dm(r["date"]))
    ld = [parse_dm(r["date"]) for r in late]
    for i, r in enumerate(late):
        q = float(r["quota"])
        if "泡田" in r["order"]:
            ev.append({"crop": "双季晚稻", "kind": "泡田", "date": ld[i], "quota": q, "T": 7})
        else:
            gap = (ld[i + 1] - ld[i]).days if i + 1 < len(ld) else 999
            ev.append({"crop": "双季晚稻", "kind": "生育期", "date": ld[i], "quota": q,
                       "T": 5 if gap >= 5 else 4})
    for i, e in enumerate(ev):
        e["alpha"] = ALPHA[e["crop"]]
        e["q"] = K_Q * e["alpha"] * e["quota"] / e["T"]
        e["event_id"] = f"E{i + 1:02d}"
    ev.sort(key=lambda e: (e["date"], CROPS.index(e["crop"]), 0 if e["kind"] == "泡田" else 1))
    for i, e in enumerate(ev):
        e["event_id"] = f"E{i + 1:02d}"
    return ev


def events_before_pack(events):
    return [{
        "event_id": e["event_id"], "crop": e["crop"], "kind": e["kind"],
        "date": dstr(e["date"]), "quota_m3mu": e["quota"], "T": e["T"],
        "alpha": e["alpha"], "q": e["q"],
    } for e in events]


def apply_corrections(events, corr):
    after, missing = [], []
    for e in events:
        key = (e["crop"], e["kind"], dstr(e["date"]))
        if key in corr:
            shift, T_new, mult = corr[key]
        else:
            shift, T_new, mult = 0, e["T"], 1.0
            missing.append(key)
        tr = T_ranges(e["crop"], e["kind"], e["T"])
        new_date = e["date"] + timedelta(days=shift)
        quota_new = e["quota"] * mult
        q_new = K_Q * e["alpha"] * quota_new / T_new
        changed = (shift != 0) or (T_new != e["T"]) or abs(mult - 1.0) > 1e-12
        after.append({
            "event_id": e["event_id"], "crop": e["crop"], "kind": e["kind"],
            "orig_date": dstr(e["date"]), "orig_quota_m3mu": e["quota"],
            "orig_T": e["T"], "alpha": e["alpha"],
            "shift_days": shift, "new_date": dstr(new_date),
            "quota_mult": mult, "quota_new_m3mu": quota_new,
            "T_new": T_new, "q_new": q_new, "changed": changed,
            "T_range_taskbook": tr["taskbook"], "T_range_pm20": tr["pm20"],
            "T_allowed": tr["allowed"],
        })
    return after, missing


# =====================================================================
# 5. 灌水率逐日叠加、分段、特征值与约束校核
# =====================================================================
def daily_series(events, key_q="q_new", key_start="new_date", key_T="T_new"):
    qd = {}
    for e in events:
        q = e.get(key_q, e.get("q"))
        start = date.fromisoformat(e.get(key_start, e.get("date")))
        T = int(e.get(key_T, e.get("T")))
        for k in range(T):
            dd = start + timedelta(days=k)
            qd[dd] = qd.get(dd, 0.0) + q
    return {dstr(d): qd.get(d, 0.0) for d in date_range(SERIES_START, SERIES_END)}


def segments_of(daily):
    segs = []
    cur = None
    for ds in sorted(daily):
        d = date.fromisoformat(ds)
        v = daily[ds]
        if cur is None or abs(v - cur["q"]) > 1e-12:
            if cur is not None:
                segs.append(cur)
            cur = {"start": ds, "end": ds, "days": 1, "q": v, "nonzero": v > 0}
        else:
            cur["end"] = ds
            cur["days"] += 1
    if cur is not None:
        segs.append(cur)
    return segs


def rate_metrics(daily):
    vals = sorted(daily.values(), reverse=True)
    q30 = vals[29]
    peak = vals[0]
    nz = [v for v in vals if v > 0]
    minnz = min(nz)
    active = [ds for ds in sorted(daily) if daily[ds] > 0]
    first, last = active[0], active[-1]
    inner, cur = [], 0
    d = date.fromisoformat(first)
    end = date.fromisoformat(last)
    while d <= end:
        if daily[dstr(d)] == 0:
            cur += 1
        else:
            if cur:
                inner.append(cur)
                cur = 0
        d += timedelta(days=1)
    if cur:
        inner.append(cur)
    return {
        "peak": peak, "q30": q30, "min_nonzero": minnz,
        "active_days": len(active), "first_active": first, "last_active": last,
        "inner_zero_gaps_days": inner,
        "short_gaps_lt5": sum(1 for g in inner if g < 5),
        "n_events": None,
    }


def cumulative_table(daily, ranks):
    vals = sorted(daily.values(), reverse=True)
    rows = []
    for r in ranks:
        v = vals[r - 1]
        rows.append({"rank": r, "q": v, "days_ge": sum(1 for x in vals if x >= v - 1e-15)})
    return rows


def check_schedule(after, daily, metrics, design_q):
    checks = []

    def add(name, ok, detail):
        checks.append({"name": name, "passed": bool(ok), "detail": detail})

    # 同作物不重叠 / 不反向
    overlap_bad, reverse_bad = [], []
    for c in CROPS:
        es = sorted([e for e in after if e["crop"] == c], key=lambda e: e["new_date"])
        for i in range(len(es) - 1):
            a, b = es[i], es[i + 1]
            sa = date.fromisoformat(a["new_date"])
            ea = sa + timedelta(days=int(a["T_new"]) - 1)
            sb = date.fromisoformat(b["new_date"])
            if ea >= sb:
                overlap_bad.append(f"{c} {a['orig_date']}->{a['new_date']} 与 {b['orig_date']}->{b['new_date']}")
            if a["shift_days"] * b["shift_days"] < 0:
                reverse_bad.append(f"{c} {a['orig_date']}({a['shift_days']:+d}) 与 {b['orig_date']}({b['shift_days']:+d})")
    add("同作物相邻两次不重叠", len(overlap_bad) == 0, f"violations={len(overlap_bad)}")
    add("同作物不反向移动", len(reverse_bad) == 0, f"violations={len(reverse_bad)}")

    max_shift = max(abs(e["shift_days"]) for e in after)
    add("日期移动 ≤ 3 d", max_shift <= 3, f"max={max_shift} d")

    pm_bad = []
    for e in after:
        lo, hi = e["T_range_pm20"]
        if not (lo <= e["T_new"] <= hi):
            pm_bad.append(f"{e['crop']} {e['orig_date']} T={e['T_new']} 不在[{lo},{hi}]")
    add("T 相对原定 ±20%", len(pm_bad) == 0, f"violations={len(pm_bad)}")

    task_bad = []
    for e in after:
        lo, hi = e["T_allowed"]
        if not (lo <= e["T_new"] <= hi):
            task_bad.append(f"{e['crop']} {e['orig_date']} T={e['T_new']} 不在任务书允许[{lo},{hi}]")
    add("T 落在任务书建议区间（且 ±20%）", len(task_bad) == 0,
        f"violations={len(task_bad)}；区间：早/中稻泡田 8~12、双季晚稻泡田 5~7、水稻生育 3~5、棉花 5~10")

    max_mult_dev = max(abs(e["quota_mult"] - 1.0) for e in after)
    add("灌水定额调整 ≤ 10%", max_mult_dev <= 0.1 + 1e-9, f"max={max_mult_dev * 100:.2f}%")

    add("峰值 ≤ 120% 设计（p.89 硬约束）", metrics["peak"] <= 1.2 * design_q + 1e-12,
        f"peak={metrics['peak']:.6f}, ratio={metrics['peak'] / design_q:.6f}")
    add("最小(非零) ≥ 30% 设计（p.89 硬约束）", metrics["min_nonzero"] >= 0.3 * design_q - 1e-12,
        f"min={metrics['min_nonzero']:.6f}, ratio={metrics['min_nonzero'] / design_q:.6f}")
    add("峰值 ≤ 115% 设计（v3 留余量目标）", metrics["peak"] <= 1.15 * design_q + 1e-12,
        f"peak={metrics['peak']:.6f}, ratio={metrics['peak'] / design_q:.6f}, 余量={1.15 - metrics['peak'] / design_q:.4f}")
    add("最小(非零) ≥ 35% 设计（v3 留余量目标）", metrics["min_nonzero"] >= 0.35 * design_q - 1e-12,
        f"min={metrics['min_nonzero']:.6f}, ratio={metrics['min_nonzero'] / design_q:.6f}, 余量={metrics['min_nonzero'] / design_q - 0.35:.4f}")
    add("短停水段(<5 d)为 0", metrics["short_gaps_lt5"] == 0,
        f"gaps={metrics['inner_zero_gaps_days']}, short={metrics['short_gaps_lt5']}")
    add("第 30 位日值 ≥ q设", metrics["q30"] >= design_q - 1e-12,
        f"q30={metrics['q30']:.6f} ≥ {design_q}")

    pos = [e for e in after if e["shift_days"] > 0]
    neg = [e for e in after if e["shift_days"] < 0]
    fwd_stats = {
        "forward_events": len(neg), "forward_days": -sum(e["shift_days"] for e in neg),
        "backward_events": len(pos), "backward_days": sum(e["shift_days"] for e in pos),
        "unchanged_events": sum(1 for e in after if e["shift_days"] == 0),
    }
    add("重排以前移为主（前移次数与天数均多于后移）",
        fwd_stats["forward_events"] > fwd_stats["backward_events"] and fwd_stats["forward_days"] > fwd_stats["backward_days"],
        f"前移 {fwd_stats['forward_events']} 次/{fwd_stats['forward_days']} d；后移 {fwd_stats['backward_events']} 次/{fwd_stats['backward_days']} d")
    return checks, fwd_stats


def rate_block(events, corr, design_q):
    before = events_before_pack(events)
    after, missing = apply_corrections(events, corr)
    db = daily_series(before, key_q="q", key_start="date", key_T="T")
    da = daily_series(after)
    mb, ma = rate_metrics(db), rate_metrics(da)
    mb["n_events"], ma["n_events"] = len(before), len(after)
    checks, fwd = check_schedule(after, da, ma, design_q)
    return {
        "events_before": before, "events_after": after,
        "missing_corrections": missing,
        "daily_before": db, "daily_after": da,
        "segments_before": segments_of(db), "segments_after": segments_of(da),
        "metrics_before": mb, "metrics_after": ma,
        "design_q": design_q,
        "constraint_checks": checks,
        "check_summary": {"total": len(checks), "passed": sum(1 for c in checks if c["passed"]),
                          "failed": [c["name"] for c in checks if not c["passed"]]},
        "forward_stats": fwd,
    }


# =====================================================================
# 6. 渠道流量、效率链、断面、比降与轻砂壤土对照
# =====================================================================
CANAL_CH = {
    "A": 1.9, "m_exponent": 0.40, "soil_label": "中壤土",
    "eta_field": 0.95,
    "branch_typical": "三支",
    # 老师答疑（2026-12-20）：σ 为每公里损失系数，L 为计算长度，不是渠道全长
    "L_branch_typical_full_km": INPUT["branch_canals"]["三支"]["length_km"],
    "L_branch_ratio": 0.8,   # 6 斗分 2 组、同时 3 条：d=L/5，L支=L-(3-1)d/2=0.8L
    "L_branch_typical_km": 0.8 * INPUT["branch_canals"]["三支"]["length_km"],
    "area_branch_typical_wanmu": INPUT["branch_canals"]["三支"]["area_wanmu"],
    "n_dou_total": 6, "n_nong_per_dou_total": 10,
    "n_dou_working": 3, "n_nong_working_per_dou": 5,
    "n_nong_working_total": 15,   # 3×5，不是 9 条
    "rotation_factor_dou": 2, "rotation_factor_nong": 4,
    "L_dou_km": 1.4, "L_dou_full_km": 1.8,     # 平均工作长度 1.4 km；全长 1.8 km
    "L_nong_km": 0.5, "L_nong_full_km": 1.0,   # 全长 1.0 km 的一半
    "n_rough_branch": 0.0250, "n_rough_dou_nong": 0.0275,
    "side_slope_m": 1.25,
    "slope_tentative": 1.0 / 3000.0,
    "J_branch": 1.25,
    # 斗、农渠为轮灌渠道，按轮灌放大设计，不计加大流量（不设 J_dou_nong）
}


def compute_canals(q, A=None, m=None, soil_label=None):
    A = CANAL_CH["A"] if A is None else A
    m = CANAL_CH["m_exponent"] if m is None else m
    soil_label = CANAL_CH["soil_label"] if soil_label is None else soil_label
    A_nong = CANAL_CH["area_branch_typical_wanmu"] / (CANAL_CH["n_dou_total"] * CANAL_CH["n_nong_per_dou_total"])
    A_dou = CANAL_CH["area_branch_typical_wanmu"] / CANAL_CH["n_dou_total"]
    # 老师口径推算顺序：Q田净_i = q设×A支；Q农净 = Q田净_i/(15×η田)
    Q_field_branch = q * CANAL_CH["area_branch_typical_wanmu"]
    Q_field_nong = q * A_nong * CANAL_CH["rotation_factor_nong"]
    Q_nong_net = Q_field_branch / (CANAL_CH["n_nong_working_total"] * CANAL_CH["eta_field"])
    assert abs(Q_nong_net - Q_field_nong / CANAL_CH["eta_field"]) < 1e-12
    P_NONG = canal_params(A, m, Q_nong_net, CANAL_CH["L_nong_km"])
    Q_dou_net = CANAL_CH["n_nong_working_per_dou"] * P_NONG["Q_gross"]
    P_DOU = canal_params(A, m, Q_dou_net, CANAL_CH["L_dou_km"])
    Q_zhi_net = CANAL_CH["n_dou_working"] * P_DOU["Q_gross"]
    P_ZHI = canal_params(A, m, Q_zhi_net, CANAL_CH["L_branch_typical_km"])
    eta_sys = P_ZHI["eta"] * P_DOU["eta"] * P_NONG["eta"]
    eta_comp = CANAL_CH["eta_field"] * eta_sys
    eta_sub = CANAL_CH["eta_field"] * P_NONG["eta"] * P_DOU["eta"]
    branches = {}
    for name, info in INPUT["branch_canals"].items():
        L_calc = CANAL_CH["L_branch_ratio"] * info["length_km"]
        p = branch_design_flow(A, m, q, info["area_wanmu"], L_calc, eta_sub)
        Q_field_i = q * info["area_wanmu"]
        branches[name] = {
            "area_wanmu": info["area_wanmu"],
            "length_km": info["length_km"],          # 表 7-2 “支渠长度”仍填全长
            "L_calc_km": L_calc,                      # L支 = 0.8×全长
            "Q_field_net": Q_field_i,                 # Q田净_i = q设×该支面积
            "Q_net": p["Q_net"], "sigma": p["sigma"], "Q_loss": p["Q_loss"],
            "Q_gross_design": p["Q_gross"], "eta_branch": p["eta"],
            "eta_chain_total": Q_field_i / p["Q_gross"],   # Q田净_i / Q支毛_i
            "Q_enlarged_J125": p["Q_gross"] * CANAL_CH["J_branch"],
        }
    p_check = branch_design_flow(A, m, q, CANAL_CH["area_branch_typical_wanmu"],
                                 CANAL_CH["L_branch_typical_km"], eta_sub)
    assert abs(p_check["Q_net"] - Q_zhi_net) < 1e-9
    assert abs(p_check["Q_gross"] - P_ZHI["Q_gross"]) < 1e-9
    total_branch_gross = sum(b["Q_gross_design"] for b in branches.values())
    Q_field_total = q * sum(info["area_wanmu"] for info in INPUT["branch_canals"].values())
    weighted_eta_comp = Q_field_total / total_branch_gross   # 总加权 η综 = ΣQ田净 / ΣQ支毛
    weighted_eta_sys = (Q_field_total / CANAL_CH["eta_field"]) / total_branch_gross
    closure_err = abs(sum(b["Q_field_net"] for b in branches.values()) - Q_field_total)
    return {
        "soil": soil_label, "A": A, "m_exponent": m,
        "A_nong": A_nong, "A_dou": A_dou,
        "Q_field_branch_typical": Q_field_branch,
        "Q_field_nong": Q_field_nong, "Q_nong_net": Q_nong_net,
        "P_NONG": P_NONG, "Q_dou_net": Q_dou_net, "P_DOU": P_DOU,
        "Q_zhi_net": Q_zhi_net, "P_ZHI": P_ZHI,
        "eta_branch": P_ZHI["eta"], "eta_dou": P_DOU["eta"], "eta_nong": P_NONG["eta"],
        "eta_field": CANAL_CH["eta_field"],
        "eta_system_below_branch": eta_sys,
        "eta_comprehensive_below_branch": eta_comp,
        "eta_sub": eta_sub,
        "branches": branches,
        "total_branch_gross_m3s": total_branch_gross,
        "Q_field_total": Q_field_total,
        "weighted_eta_comprehensive": weighted_eta_comp,
        "weighted_eta_system": weighted_eta_sys,
        "closure_err_m3s": closure_err,
    }


def design_section(name, Q_design, b, n, m, S, S_text):
    h_exact = normal_depth(Q_design, n, m, S, b)
    h_round = round(h_exact, 2)
    g = trapezoid_geometry(b, h_round, m)
    C = (1.0 / n) * g["R"] ** (1.0 / 6.0)
    v = C * math.sqrt(g["R"] * S)
    Q_calc = g["A"] * v
    err = abs(Q_calc - Q_design) / Q_design
    v_cd = 0.4 * math.sqrt(Q_design)
    v_cs_low_a13 = 0.65 * g["R"] ** (1.0 / 3.0)
    v_cs_low_a14 = 0.65 * g["R"] ** (1.0 / 4.0)
    v_cs_high = 0.85 * g["R"] ** (1.0 / 4.0)
    alpha_emp_low = 2.35 * Q_design ** 0.1 - m
    alpha_emp_high = 3.25 * Q_design ** 0.1 - m
    h_emp = 0.76 * Q_design ** (1.0 / 3.0)
    return {
        "name": name, "Q_design": Q_design, "n": n, "m": m, "S": S, "S_text": S_text,
        "b": b, "h_exact": h_exact, "h": h_round,
        "A": g["A"], "P": g["P"], "Bw": g["Bw"], "R": g["R"],
        "C": C, "v": v, "Q_calc": Q_calc, "Q_error_pct": err * 100,
        "Q_error_pass": err <= 0.05,
        "v_cd": v_cd, "v_cs_low_a13": v_cs_low_a13, "v_cs_low_a14": v_cs_low_a14,
        "v_cs_high_a14": v_cs_high,
        "v_lower_pass": v > v_cd, "v_upper_pass": v < v_cs_low_a13,
        "velocity_pass": (v > v_cd) and (v < v_cs_low_a13),
        "b_over_h": b / h_round,
        "alpha_emp_low": alpha_emp_low, "alpha_emp_high": alpha_emp_high,
        "b_over_h_in_emp_range": alpha_emp_low <= b / h_round <= alpha_emp_high,
        "h_emp_beta076": h_emp, "alpha0_best": hydraulic_best_ratio(m),
    }


# =====================================================================
# 7. 组装主方案
# =====================================================================
RAIN = make_rain(False)
EARLY_STAGES, EARLY_ET_TOTAL = build_early_stages(RAIN)
COTTON_STAGES = build_cotton_stages()

EARLY_MAIN = {
    "h0_10": early_variant_pack(EARLY_STAGES, RAIN, 10.0, True),
    "h0_20": early_variant_pack(EARLY_STAGES, RAIN, 20.0, True),
}
EARLY_FORCED = {
    "h0_10": early_variant_pack(EARLY_STAGES, RAIN, 10.0, False),
    "h0_20": early_variant_pack(EARLY_STAGES, RAIN, 20.0, False),
}
COTTON_MAIN = {}
for theta in (0.5, 0.8):
    for mode in ("mid", "low"):
        COTTON_MAIN[f"theta{int(theta * 100)}_alpha_{mode}"] = cotton_pack(COTTON_STAGES, RAIN, theta, mode)

# 早稻 M1 分解（主方案 h0=10，仅降雨超蓄排水）
EV_MAIN = EARLY_MAIN["h0_10"]
RAIN_GROWTH = EV_MAIN["rain_growth_mm"]
ET_GROWTH = EV_MAIN["ET_growth_mm"]
SEEP_GROWTH = EV_MAIN["seepage_growth_mm"]
IRR_GROWTH_MM = EV_MAIN["irrigation_growth_mm"]
DRAIN_MM = EV_MAIN["drainage_mm"]
CLAMP_MM = EV_MAIN["dry_clamp_mm"]
NET_DEFICIT_MM = ET_GROWTH + SEEP_GROWTH - 10.0 - RAIN_GROWTH
STORAGE_DRAIN_EXTRA_MM = DRAIN_MM - CLAMP_MM
SOAK_RAIN_MM = sum(RAIN[d] for d in date_range(date(YEAR, 4, 13), date(YEAR, 4, 24)))
DECOMP = {
    "basis": "早稻主方案 h0=10 mm、仅降雨超蓄排水（4/25—7/20 生育期）",
    "growth_inflow_mm": {
        "h0_mm": 10.0, "rain_mm": RAIN_GROWTH, "irrigation_mm": IRR_GROWTH_MM,
        "total_mm": 10.0 + RAIN_GROWTH + IRR_GROWTH_MM,
    },
    "growth_consumption_mm": {
        "ET_mm": ET_GROWTH, "seepage_mm": SEEP_GROWTH,
        "dry_clamp_mm": CLAMP_MM,
        "actual_mm": ET_GROWTH + SEEP_GROWTH - CLAMP_MM,
    },
    "growth_drainage_mm": DRAIN_MM,
    "growth_final_h_mm": EV_MAIN["final_h_mm"],
    "soak_quota_m3mu": 70.0,
    "soak_rain_mm_not_deducted": SOAK_RAIN_MM,
    "soak_rain_equivalent_m3mu": SOAK_RAIN_MM * MM_TO_M3MU,
    "stage_quota_m3mu": EV_MAIN["stage_quota_m3mu"],
    "total_quota_m3mu": EV_MAIN["total_quota_m3mu"],
    "net_deficit_m3mu": NET_DEFICIT_MM * MM_TO_M3MU,
    "storage_then_drain_extra_m3mu": STORAGE_DRAIN_EXTRA_MM * MM_TO_M3MU,
    "rain_excess_over_ET_mm": RAIN_GROWTH - ET_GROWTH,
    "rain_excess_over_ET_m3mu": (RAIN_GROWTH - ET_GROWTH) * MM_TO_M3MU,
    "note": "生育期定额 = 净亏缺 + 先蓄后排额外补灌；泡田定额未扣泡田期降雨 30.5 mm",
}

# 主方案灌水率
EVENTS_MAIN = build_events(EARLY_MAIN["h0_10"]["events"],
                           COTTON_MAIN["theta50_alpha_mid"]["events"])
RATE_MAIN = rate_block(EVENTS_MAIN, MAIN_CORRECTIONS, DESIGN_Q)
RATE_MAIN["design_q"] = DESIGN_Q
RATE_MAIN["design_q_30th"] = RATE_MAIN["metrics_after"]["q30"]
RATE_MAIN["design_q_note"] = (
    "按 p.89 取累积≥30 d 的最大灌水率：修正后降序第 30 位为 0.572917（≥0.571 的日数 32 d）。"
    "考虑 h0/θ̄/α 与 5 月降雨口径尚待老师确认，设计值向下取 0.571 m³/(s·万亩)（较第 30 位低 0.33%，偏安全）；"
    "30 d 累积条件仍满足，且峰值 0.637651=1.1167×0.571≤1.15×0.571，最小非零 0.206609=0.3618×0.571≥0.35×0.571。"
)
RATE_MAIN["cumulative_table"] = cumulative_table(RATE_MAIN["daily_after"],
                                                 [1, 5, 10, 15, 20, 25, 26, 27, 28, 29, 30, 31, 32, 35, 40, 50, 60, 80, 100])
RATE_MAIN["T_taskbook_ranges"] = {
    "早稻/中稻泡田": "8~12 d", "双季晚稻泡田": "5~7 d",
    "水稻生育期": "3~5 d", "棉花生育期": "5~10 d",
    "说明": "同时满足教材 p.89 相对原定 ±20%；表2-38 更宽区间（水稻泡田 5~15、棉花泡田 10~20）自动满足。",
}

def quota_summary(rate):
    """修正前/修正后定额对照（按作物），并列出定额调整来源。

    修正后定额 = 修正前定额 × 各次 quota_mult；与降雨、排水、泡田、有效降雨合并无关。
    合计同时给出“全精度求和后四舍五入”与“分项先舍入再相加”两个数，避免 0.01 显示差。
    """
    out = {}
    for c in CROPS:
        eb = [e for e in rate["events_before"] if e["crop"] == c]
        ea = [e for e in rate["events_after"] if e["crop"] == c]
        b = sum(e["quota_m3mu"] for e in eb)
        a = sum(e["quota_new_m3mu"] for e in ea)
        bg = sum(e["quota_m3mu"] for e in eb if e["kind"] != "泡田")
        ag = sum(e["quota_new_m3mu"] for e in ea if e["kind"] != "泡田")
        adj = [{
            "kind": e["kind"], "orig_date": e["orig_date"], "new_date": e["new_date"],
            "quota_mult": e["quota_mult"], "orig_quota_m3mu": e["orig_quota_m3mu"],
            "quota_new_m3mu": e["quota_new_m3mu"],
            "delta_m3mu": e["quota_new_m3mu"] - e["orig_quota_m3mu"],
        } for e in ea if abs(e["quota_new_m3mu"] - e["orig_quota_m3mu"]) > 1e-12]
        out[c] = {
            "before_total_m3mu": b,
            "after_total_m3mu": a,
            "before_growth_m3mu": bg,
            "after_growth_m3mu": ag,
            "delta_total_m3mu": a - b,
            "delta_growth_m3mu": ag - bg,
            "before_total_display": round(b + 1e-12, 2),
            "after_total_display": round(a + 1e-12, 2),
            "after_growth_display": round(ag + 1e-12, 2),
            "after_sum_of_rounded_events": round(sum(round(e["quota_new_m3mu"], 2) for e in ea), 2),
            "before_sum_of_rounded_events": round(sum(round(e["quota_m3mu"], 2) for e in eb), 2),
            "quota_adjustments": adj,
            "delta_source": "仅来自灌水率修正的定额倍率（|倍率−1|≤10%）；降雨、排水、泡田定额与有效降雨合并均未改变",
        }
    return out


def xun_rows_cotton(stages, evs):
    """棉花期（4/21—11/6）有效降雨按“生育阶段×旬”汇总；事件按记入日（最后一天）归行。"""
    rows = []
    for s in stages:
        cur_key, cur_days = None, []
        for d in s["days"]:
            xun = "上旬" if d.day <= 10 else ("中旬" if d.day <= 20 else "下旬")
            key = (d.month, xun)
            if key != cur_key:
                if cur_days:
                    rows.append((s["stage"], cur_key, cur_days))
                cur_key, cur_days = key, []
            cur_days.append(d)
        if cur_days:
            rows.append((s["stage"], cur_key, cur_days))
    out = []
    for stage, (m, xun), days in rows:
        a, b = dstr(days[0]), dstr(days[-1])
        es = [e for e in evs if a <= e["end"] <= b]
        out.append({
            "stage": stage, "month": m, "xun": xun,
            "start": a, "end": b,
            "n_events": len(es),
            "n_events_nonzero": sum(1 for e in es if e["Pe_mm"] > 0),
            "P0_mm": round(sum(e["Pe_mm"] for e in es) + 1e-12, 2),
            "P0_m3mu": round(sum(e["Pe_m3mu"] for e in es) + 1e-12, 4),
            "events": [{"start": e["start"], "end": e["end"], "rain_mm": round(e["rain_mm"], 1),
                        "coef": e["coef"], "Pe_mm": round(e["Pe_mm"], 2)} for e in es],
        })
    return out


QUOTA_MAIN = quota_summary(RATE_MAIN)
XUN_COTTON = xun_rows_cotton(COTTON_STAGES, COTTON_MAIN["theta50_alpha_mid"]["effective_rainfall_events"])
XUN_COTTON = [r for r in XUN_COTTON if r["end"] >= "1972-04-21"]

# 修正前敏感性：仅 h0/θ̄/α（Table A-3，结论限定为“仅对这三个参数无影响”）
def unadjusted_metrics(early_pack, cotton_pack_obj):
    ev = build_events(early_pack["events"], cotton_pack_obj["events"])
    eb = events_before_pack(ev)
    db = daily_series(eb, key_q="q", key_start="date", key_T="T")
    mb = rate_metrics(db)
    return mb, eb


SENS_UN = []
base_mb, _ = unadjusted_metrics(EARLY_MAIN["h0_10"], COTTON_MAIN["theta50_alpha_mid"])
for label, ep, cp in [
    ("基准（h0=10，θ̄=50%，α 中值）", EARLY_MAIN["h0_10"], COTTON_MAIN["theta50_alpha_mid"]),
    ("h0=20 mm", EARLY_MAIN["h0_20"], COTTON_MAIN["theta50_alpha_mid"]),
    ("θ̄=80%", EARLY_MAIN["h0_10"], COTTON_MAIN["theta80_alpha_mid"]),
    ("α 下限（θ̄=50%）", EARLY_MAIN["h0_10"], COTTON_MAIN["theta50_alpha_low"]),
    ("θ̄=80%，α 下限", EARLY_MAIN["h0_10"], COTTON_MAIN["theta80_alpha_low"]),
]:
    mb, _ = unadjusted_metrics(ep, cp)
    same_peak = abs(mb["peak"] - base_mb["peak"]) < 1e-9
    same_q30 = abs(mb["q30"] - base_mb["q30"]) < 1e-9
    if same_peak and same_q30:
        concl = "峰值与第30位均无影响"
    elif same_peak and not same_q30:
        concl = "峰值无影响；第30位有影响（棉花事件改变）"
    else:
        concl = "有影响"
    SENS_UN.append({
        "case": label, "peak_before": mb["peak"], "q30_before": mb["q30"],
        "delta_peak": mb["peak"] - base_mb["peak"], "delta_q30": mb["q30"] - base_mb["q30"],
        "conclusion": concl,
    })

# “仅前移”试算证据（M4）
Q_LATE_SOAK_70 = K_Q * 0.55 * 70.0 / 7.0
Q_MID_722_30 = K_Q * 0.50 * 30.0 / 5.0
FORWARD_TRIAL = {
    "forced_forward_only_best": {
        "peak": K_Q * 0.55 * 63.0 / 6.0,
        "peak_basis": "晚稻泡田压缩为 T=6 d、定额 63 m³/亩（相对原定 -10%）",
        "q30": 0.571181,
        "min_nonzero": K_Q * 0.25 * 43.1242 * 1.05 / 8.0,
        "min_basis": "棉花 5/1 T=8 d、定额 +5%",
        "conclusion": "峰值 0.668403 > 1.15×0.571=0.65665，最小 0.163770 < 0.35×0.571=0.19985，不满足 v3 目标",
    },
    "keep_late_soak_T7_m70": {
        "late_soak_q": Q_LATE_SOAK_70, "mid_722_q": Q_MID_722_30,
        "overlap_peak": Q_LATE_SOAK_70 + Q_MID_722_30,
        "overlap_days_min": 1,
        "overlap_days_max": 4,
        "conclusion": "若晚稻泡田保持 T=7 d、70 m³/亩，只前移（shift≤0）时晚稻泡田 7/16—7/22 与中稻 7/19—7/23 "
                      "必然重叠 1~4 d，重叠日出现二次高峰 0.983796，远超 0.65665",
    },
    "note": "因此 v3 允许少量后移（8 次 14 d），但前移 11 次 24 d，整体仍以前移为主；详见报告 7.1。",
}

# =====================================================================
# 8. 渠道与断面（主方案 q设=0.571）
# =====================================================================
CANALS_MAIN = compute_canals(DESIGN_Q)
CANALS_LIGHT = compute_canals(DESIGN_Q, A=3.4, m=0.50, soil_label="轻砂壤土")
SEC_DOU = design_section("典型三支斗渠", CANALS_MAIN["P_DOU"]["Q_gross"], 1.0,
                         CANAL_CH["n_rough_dou_nong"], CANAL_CH["side_slope_m"],
                         CANAL_CH["slope_tentative"], "1/3000（暂定）")
SEC_NONG = design_section("典型三支农渠", CANALS_MAIN["P_NONG"]["Q_gross"], 0.5,
                          CANAL_CH["n_rough_dou_nong"], CANAL_CH["side_slope_m"],
                          CANAL_CH["slope_tentative"], "1/3000（暂定）")

SLOPE_SENS = []
for S, label in [(1 / 2000.0, "1/2000"), (1 / 3000.0, "1/3000"), (1 / 5000.0, "1/5000")]:
    d = design_section(f"典型三支斗渠（i={label}）", CANALS_MAIN["P_DOU"]["Q_gross"], 1.0,
                       CANAL_CH["n_rough_dou_nong"], CANAL_CH["side_slope_m"], S, label)
    n = design_section(f"典型三支农渠（i={label}）", CANALS_MAIN["P_NONG"]["Q_gross"], 0.5,
                       CANAL_CH["n_rough_dou_nong"], CANAL_CH["side_slope_m"], S, label)
    SLOPE_SENS.append({"S": label, "dou": d, "nong": n})

ETA_MAIN = []
for eta_main in (0.93, 0.96):
    eta_sys_full = eta_main * CANALS_MAIN["eta_system_below_branch"]
    ETA_MAIN.append({
        "eta_main_assumed": eta_main,
        "eta_system_full": eta_sys_full,
        "eta_comprehensive_full": CANAL_CH["eta_field"] * eta_sys_full,
        "note": "假设对照值；干渠已按 layout/ 自布定线完成分段计算，见 main_canal",
    })

# =====================================================================
# 8A. 干渠分段流量、平原段断面/水面线/土方、取水建筑物（布置图定线数据）
# =====================================================================
_LAYOUT_CANDIDATES = [
    os.path.join(HERE, "layout", "ganqu_dingxian.csv"),
    os.path.join(HERE, "..", "layout", "ganqu_dingxian.csv"),
    "/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/irrigation_design/layout/ganqu_dingxian.csv",
]
LAYOUT_CSV = next((p for p in _LAYOUT_CANDIDATES if os.path.isfile(p)), _LAYOUT_CANDIDATES[0])
os.makedirs(OUT_DIR, exist_ok=True)
_CANALS_FOR_MAIN = {
    "typical_branch_chain": {
        "eta_system_below_branch": CANALS_MAIN["eta_system_below_branch"],
        "eta_comprehensive_below_branch": CANALS_MAIN["eta_comprehensive_below_branch"],
    },
    "weighted_eta_system": CANALS_MAIN["weighted_eta_system"],
    "weighted_eta_comprehensive": CANALS_MAIN["weighted_eta_comprehensive"],
    "Q_field_total_m3s": CANALS_MAIN["Q_field_total"],
}
MAIN_CANAL = compute_main_canal(
    LAYOUT_CSV,
    {k: v["Q_gross_design"] for k, v in CANALS_MAIN["branches"].items()},
    out_profile_csv=os.path.join(OUT_DIR, "main_canal_profile.csv"),
    canals_data=_CANALS_FOR_MAIN,
)

# =====================================================================
# 9. 5 月按 108.5（5/4=2.0）全套敏感性
# =====================================================================
RAIN_ALT = make_rain(True)
EARLY_ALT_STAGES, EARLY_ALT_ET_TOTAL = build_early_stages(RAIN_ALT)
EARLY_ALT = {
    "h0_10": early_variant_pack(EARLY_ALT_STAGES, RAIN_ALT, 10.0, True),
    "h0_20": early_variant_pack(EARLY_ALT_STAGES, RAIN_ALT, 20.0, True),
}
EARLY_ALT_FORCED = {
    "h0_10": early_variant_pack(EARLY_ALT_STAGES, RAIN_ALT, 10.0, False),
    "h0_20": early_variant_pack(EARLY_ALT_STAGES, RAIN_ALT, 20.0, False),
}
COTTON_ALT = {}
for theta in (0.5, 0.8):
    for mode in ("mid", "low"):
        COTTON_ALT[f"theta{int(theta * 100)}_alpha_{mode}"] = cotton_pack(COTTON_STAGES, RAIN_ALT, theta, mode)

EVENTS_ALT = build_events(EARLY_ALT["h0_10"]["events"], COTTON_ALT["theta50_alpha_mid"]["events"])
RATE_ALT = rate_block(EVENTS_ALT, ALT_CORRECTIONS, DESIGN_Q)
RATE_ALT["design_q"] = DESIGN_Q
RATE_ALT["design_q_30th"] = RATE_ALT["metrics_after"]["q30"]
RATE_ALT["design_q_note"] = "5 月按 108.5 时第 30 位仍为 0.572917，q设仍取 0.571，故支渠流量与断面不变。"
RATE_ALT["cumulative_table"] = cumulative_table(RATE_ALT["daily_after"],
                                                [1, 5, 10, 15, 20, 25, 26, 27, 28, 29, 30, 31, 32, 35, 40, 50, 60, 80, 100])
QUOTA_ALT = quota_summary(RATE_ALT)
CANALS_ALT = compute_canals(RATE_ALT["design_q"])
assert abs(CANALS_ALT["total_branch_gross_m3s"] - CANALS_MAIN["total_branch_gross_m3s"]) < 1e-12

COTTON_MAIN_57 = next(r for r in COTTON_MAIN["theta50_alpha_mid"]["daily_records"] if r["date"] == "1972-05-07")
COTTON_ALT_57 = next(r for r in COTTON_ALT["theta50_alpha_mid"]["daily_records"] if r["date"] == "1972-05-07")
MAIN_MAY_EVENT = next(e for e in COTTON_MAIN["theta50_alpha_mid"]["effective_rainfall_events"] if e["start"] == "1972-05-03")
ALT_MAY_EVENT = next(e for e in COTTON_ALT["theta50_alpha_mid"]["effective_rainfall_events"] if e["start"] == "1972-05-03")

MAY108 = {
    "definition": "5 月月计 108.5 与逐日之和 198.5 的差额 90.0 = 92.0 - 2.0；按 5/4=2.0 mm 计，两种解释均自洽，待老师确认。",
    "early_main_rule": {
        "h0_10": {"n_events": EARLY_ALT["h0_10"]["n_events"],
                  "total_quota_m3mu": EARLY_ALT["h0_10"]["total_quota_m3mu"],
                  "events": EARLY_ALT["h0_10"]["events"],
                  "drainage_mm": EARLY_ALT["h0_10"]["drainage_mm"]},
        "h0_20": {"n_events": EARLY_ALT["h0_20"]["n_events"],
                  "total_quota_m3mu": EARLY_ALT["h0_20"]["total_quota_m3mu"]},
    },
    "early_forced_rule": {
        "h0_10": {"n_events": EARLY_ALT_FORCED["h0_10"]["n_events"],
                  "total_quota_m3mu": EARLY_ALT_FORCED["h0_10"]["total_quota_m3mu"],
                  "events": EARLY_ALT_FORCED["h0_10"]["events"]},
        "h0_20": {"n_events": EARLY_ALT_FORCED["h0_20"]["n_events"],
                  "total_quota_m3mu": EARLY_ALT_FORCED["h0_20"]["total_quota_m3mu"]},
    },
    "cotton": {
        "may_run_main": {"start": MAIN_MAY_EVENT["start"], "end": MAIN_MAY_EVENT["end"],
                         "rain_mm": MAIN_MAY_EVENT["rain_mm"], "Pe_mm": MAIN_MAY_EVENT["Pe_mm"],
                         "drain_0507_m3mu": COTTON_MAIN_57["drainage_m3mu"]},
        "may_run_alt": {"start": ALT_MAY_EVENT["start"], "end": ALT_MAY_EVENT["end"],
                        "rain_mm": ALT_MAY_EVENT["rain_mm"], "Pe_mm": ALT_MAY_EVENT["Pe_mm"],
                        "drain_0507_m3mu": COTTON_ALT_57["drainage_m3mu"]},
        "theta50_alpha_mid_main": {
            "n_events": COTTON_MAIN["theta50_alpha_mid"]["n_events"],
            "total_quota_m3mu": COTTON_MAIN["theta50_alpha_mid"]["total_quota_m3mu"],
            "drainage_m3mu": COTTON_MAIN["theta50_alpha_mid"]["drainage_m3mu"],
            "Pe_total_m3mu": COTTON_MAIN["theta50_alpha_mid"]["Pe_total_m3mu"],
        },
        "theta50_alpha_mid_alt": {
            "n_events": COTTON_ALT["theta50_alpha_mid"]["n_events"],
            "total_quota_m3mu": COTTON_ALT["theta50_alpha_mid"]["total_quota_m3mu"],
            "drainage_m3mu": COTTON_ALT["theta50_alpha_mid"]["drainage_m3mu"],
            "Pe_total_m3mu": COTTON_ALT["theta50_alpha_mid"]["Pe_total_m3mu"],
        },
    },
    "rate": {
        "metrics_before": RATE_ALT["metrics_before"],
        "metrics_after": RATE_ALT["metrics_after"],
        "design_q": DESIGN_Q,
        "design_q_30th": RATE_ALT["design_q_30th"],
        "check_summary": RATE_ALT["check_summary"],
        "forward_stats": RATE_ALT["forward_stats"],
        "constraint_checks": RATE_ALT["constraint_checks"],
        "canals_same_as_main": True,
        "branch_total_same": CANALS_ALT["total_branch_gross_m3s"],
    },
}

# =====================================================================
# 10. B2 可交性判断（不编造）
# =====================================================================
B2 = {
    "verdict": "计算部分（含自布干渠定线后的干渠分段流量、平原段断面/水面线/土方、取水建筑物两套水位口径初算）可作为“计算稿/中间稿”交付；完整课设成果仍不可交（山坡段地面线、取水建筑物标准与尺寸、面积口径、跨沟建筑物与图纸(4)等仍待老师确认）。",
    "final_items": [
        "输入数据核对：蒸发量（8—11 月为组6共用第14—15 行）、逐日降雨、种植比例、表4/5/6/7",
        "早稻灌溉制度（主口径 h0=10/20；5 月 108.5 敏感性；对照口径另列）",
        "棉花灌溉制度（θ̄=50/80%×α 中值/下限 4 组合；5 月 108.5 敏感性）",
        "中稻、双季晚稻灌水制度及各次灌水率",
        "修正前/后逐日灌水率与图数据；设计灌水率 q设=0.571 及余量校核",
        "典型三支斗/农/支流量、输水损失、η支/η斗/η农、η系（支以下）、η综（支以下）",
        "四支渠首设计流量（表 7-2 暂按相同斗农渠条数和轮灌编组、各支按自身面积折算，待确认）",
        "斗、农渠水力断面（暂定比降 1/3000）及比降敏感性、轻砂壤土对照、η干 0.93~0.96 假设下完整 η系",
        "干渠分段流量（K0+000/K9+881/K13+127/K16+526/K19+760/K21+246）：Q净、σ、Q毛、Q渠首=9.191657 m³/s、η干=0.877268、含干渠 η系/η综（典型与加权）",
        "干渠平原段 13.327 km 典型断面（b=8.5 m、h=1.80 m）、水面线校核、逐桩号 CSV（main_canal_profile.csv）、平原段土方（全挖方约 6.99 万 m³）",
        "取水建筑物按教材 P139~140 的型式说明与两套水位口径（任务书 43.0/50.2 m 与图注▽7.0/6.5/5.5 m）并列初算，均标待老师确认",
    ],
    "teacher_must_supply": [
        {"item": "干渠山坡段（K0+000—K7+919，7.919 km）地面高程、设计水位与岩性",
         "missing": "山坡段纵断面、跌水/陡槽级数与消能、土方量；本稿只做方案比选建议，不编数值"},
        {"item": "1:25000 总体规划布置图（图4-51 或允许按地形图自布）",
         "missing": "任务书要求的图纸(1)；现有底图/自布均不得冒充"},
        {"item": "取水建筑物设计标准与渠首设计水位（两套口径待确认）",
         "missing": "任务书口径（正常水位 43.0 m、坝顶 50.2 m、河底 30 m）与图注口径（▽7.0/6.5/5.5 m、等高线 13.5/39~40 m 不闭合）并列；缺洪水标准、闸底高程、闸型、闸孔尺寸与孔数、消能防冲、基础处理；本稿仅按宽顶堰公式做两套口径初算"},
        {"item": "平原段设计渠底/填挖口径与不淤流速处理",
         "missing": "定线说明按“水位−地面”判为填方；按设计水深 1.80 m 反算渠底低于地面 0.02~0.99 m（全挖方）；且 i=1/12115 时 v=0.445 m/s < v_cd=1.176 m/s，需老师确认加大比降/衬砌/沉沙或调整断面"},
        {"item": "灌区面积与支渠间距口径",
         "missing": "图上量测约 9.95 万亩（任务书 12 万亩，少约 17.1%）；图上支渠间距 3.2~3.4 km 与表 7 的 4.0 km 控制宽不一致；主口径仍按 12 万亩，待确认"},
        {"item": "跨沟建筑物与典型支渠首段/支沟纵横断面",
         "missing": "吴家沟（沟底 11.0 m、宽 60 m）、申溪（沟底 12.0 m、宽 50 m）渡槽/涵洞比选；图纸(4)设计对象与纵/横断面；本稿仅做斗、农渠横断面"},
        {"item": "第 6 章（干渠、取水建筑物、布置、土方）",
         "missing": "整章内容；干渠平原段与取水初算已补，山坡段、取水建筑物尺寸、土方堤防与图纸仍待补"},
    ],
    "pending_parameter_confirmation": [
        "早稻 4/25 复苗起始水层 h0（4/24 泡田结束；10 / 20 mm）", "棉花 θ̄（50% / 80%）与 α（中值 / 下限）",
        "5 月降雨 198.5 还是 108.5（5/4=92.0 还是 2.0）",
        "其他三支是否同三支斗农渠条数和轮灌编组、各支按自身面积折算（四支流量是否随之重算）；轻砂壤土范围",
        "η田=0.95、支渠 J=1.25（斗、农渠为轮灌渠道，不计加大流量）", "轮灌放大口径（斗 2×、农 4×）",
        "最终提交形式（打印/手写手绘）与封面信息",
    ],
    "not_fabricated": [
        "干渠山坡段地面高程/设计水位/土方/跌水陡槽尺寸", "取水建筑物最终闸孔尺寸、坝高与消能形式（仅两套口径初算）",
        "跨沟建筑物尺寸", "第 6 章完整正文与图纸(4)",
    ],
}

# =====================================================================
# 11. 写出 calculation.json
# =====================================================================
def compact_variant(v):
    out = {k: v for k, v in v.items() if k != "daily_records"}
    return out


RESULT = {
    "meta": {
        "student": INPUT["student"], "group": INPUT["group"],
        "course": "农田水利学（第2版，王春堂、王光辉，中国水利水电出版社，ISBN 978-7-5226-1063-4）",
        "project": "某灌区灌溉系统规划设计（组6）计算部分",
        "design_year": YEAR, "version": "v3",
        "constants": {"MM_TO_M3MU": MM_TO_M3MU, "K_Q": K_Q,
                      "q_formula": "q = 0.11574·α·m/T，m 单位 m³/亩，q 单位 m³/(s·万亩)"},
        "design_q": DESIGN_Q,
        "design_q_note": RATE_MAIN["design_q_note"],
        "v3_changes": [
            "B3：5 月降雨双口径（主方案逐日 198.5；5/4=2.0 即月计 108.5 全套敏感性见 may108）",
            "M7：早稻主口径改为仅降雨超蓄排水（4 次 141.66 m³/亩）；阶段转换强制排水作对照（5 次 164.13）",
            "M2：修正后 T 全部落在任务书建议区间并满足 ±20%",
            "M3：目标 peak≤1.15×q设、min≥0.35×q设，q设=0.571",
            "M4：前移 11 次 24 d、后移 8 次 14 d，并附仅前移试算证据",
            "M1：早稻来水—耗水—排水分解；M5：轻砂壤土对照；M6：η干 0.93~0.96 假设；m6：比降敏感性",
            "B2：干渠/取水/1:25000/土方/第6章 不编造，单列可交性判断",
            "老师答疑 L 更新（2026-12-20）：σ 为每公里损失系数，L 取计算长度——L农=0.5 km、L斗=1.4 km、"
            "L支=0.8×全长（三支 3.92、一支 3.44、二支 4.08、四支 4.56 km）；同时工作农渠 15 条（3×5）；已重算覆盖 v3",
            "布置图与干渠定线补算（2026-12-21）：干渠分段 Q/σ/Q毛、渠首 9.191657 m³/s、η干=0.877268、含干渠 η系/η综；"
            "平原段 b=8.5 m/h=1.80 m/i=1/12115 断面与水面线、土方（全挖方 6.99 万 m³）；取水建筑物两套水位口径初算；山坡段只做方案说明",
            "8章版口径核对（2026-12-21，覆盖 v3）：早稻泡田期 4/13—4/24（12 d，4/24 结束、4/25 复苗），"
            "灌水率修正后灌水延续时间 T=10 d（4/13—4/22，q=0.324074），与原设定 12 d 的差异在表 3-5/表 A-5 及正文注明；"
            "新增 quota_summary 区分修正前/修正后定额（早稻 141.66→143.80、棉花 170.54→173.95），差异仅来自修正倍率 ×1.05；"
            "新增有效降雨按旬汇总（23 行/29 次/P0 430.23 mm=286.96 m³/亩）；q设、渠道流量、断面、干渠成果不变",
        ],
        "L_update": "2026-12-20 老师答疑：Q田净_i=q设×A支；Q农净=Q田净_i/(15×η田)；L农=0.5、L斗=1.4、L支=0.8×全长；"
                    "总加权 η综=ΣQ田净/ΣQ支毛。",
    },
    "inputs": {
        "student": INPUT["student"], "group": INPUT["group"],
        "design_input": INPUT,
        "rainfall_month_sums_from_daily_mm": {
            ms: round(sum(float(v) for v in days.values()), 4)
            for ms, days in INPUT["rainfall_mm"].items()
        },
        "may108_override": {"date": "1972-05-04", "value_mm": 2.0},
        "evaporation_note_v3": "4—7 月取王欣妍行；8—11 月为组6共用行（截图第14—15 行：月份行/蒸发量行）",
        "task_T_ranges": RATE_MAIN["T_taskbook_ranges"],
        "early_rice_E0_total_mm": EARLY_ET_TOTAL,
        "early_rice_E0_total_may108_mm": EARLY_ALT_ET_TOTAL,
        "cotton_ET_total_m3mu": COTTON_ET_TOTAL,
        "planting_ratio_pct": INPUT["planting_ratio_pct"],
        "branch_canals": INPUT["branch_canals"],
    },
    "early_rice": {
        "E0_total_growth_period_mm": EARLY_ET_TOTAL,
        "stages": [{k: v for k, v in s.items() if k != "days"} | {"dates": f"{dstr(s['days'][0])}~{dstr(s['days'][-1])}"}
                   for s in EARLY_STAGES],
        "soak": {"start": "1972-04-13", "end": "1972-04-24", "days": 12,
                 "T_original_days": 12, "T_final_days": 10, "T_application_start": "1972-04-13",
                 "T_application_end": "1972-04-22",
                 "quota_m3mu": 70.0,
                 "q_original_m3s_wanmu": K_Q * ALPHA["早稻"] * 70.0 / 12.0,
                 "q_final_m3s_wanmu": K_Q * ALPHA["早稻"] * 70.0 / 10.0,
                 "rain_mm_not_deducted": SOAK_RAIN_MM,
                 "T_source": "最终口径 T=10 d（q=0.324074）来自 v3 灌水率修正（M2）：泡田期仍为 4/13—4/24 共 12 d、4/24 泡田结束、4/25 复苗；"
                             "灌水延续时间 T 由原设定 12 d 调为 10 d（4/13—4/22），仍在任务书建议 8~12 d 与 ±20% 内；"
                             "目的：若保持 T=12 且早稻 4/25 后移至 4/28，则 4/25—4/27 出现 3 d 短停水；若 4/25 不动则最小 q=0.178463 低于 0.35×q设。"
                             "任务书/老师答疑未规定泡田 T 必须取 12，原设定 12 d 已按 M2 调整为 10 d 并在表 3-5 与表 A-5 记录。"},
        "variants": EARLY_MAIN,
        "comparison_forced_drainage": EARLY_FORCED,
        "decomposition_h0_10": DECOMP,
        "may108": {
            "E0_total_growth_period_mm": EARLY_ALT_ET_TOTAL,
            "variants": EARLY_ALT,
            "comparison_forced_drainage": EARLY_ALT_FORCED,
        },
    },
    "cotton": {
        "ET_total_m3mu": COTTON_ET_TOTAL,
        "stages": [{k: v for k, v in s.items() if k != "days"} | {"dates": f"{dstr(s['days'][0])}~{dstr(s['days'][-1])}"}
                   for s in COTTON_STAGES],
        "effective_rainfall_summary": {
            "all_period_events": len(COTTON_MAIN["theta50_alpha_mid"]["effective_rainfall_events"]),
            "all_period_Pe_mm": COTTON_MAIN["theta50_alpha_mid"]["Pe_total_mm_all"],
            "all_period_Pe_m3mu": COTTON_MAIN["theta50_alpha_mid"]["Pe_total_m3mu_all"],
            "cotton_period_events": len([e for e in COTTON_MAIN["theta50_alpha_mid"]["effective_rainfall_events"] if e["end"] >= "1972-04-21"]),
            "cotton_period_zero_pe_events": len([e for e in COTTON_MAIN["theta50_alpha_mid"]["effective_rainfall_events"] if e["end"] >= "1972-04-21" and e["Pe_mm"] == 0]),
            "cotton_period_nonzero_pe_events": len([e for e in COTTON_MAIN["theta50_alpha_mid"]["effective_rainfall_events"] if e["end"] >= "1972-04-21" and e["Pe_mm"] > 0]),
            "cotton_period_Pe_mm": COTTON_MAIN["theta50_alpha_mid"]["Pe_total_mm_cotton"],
            "cotton_period_Pe_m3mu": COTTON_MAIN["theta50_alpha_mid"]["Pe_total_m3mu_cotton"],
            "xun_rows": len(XUN_COTTON),
            "calendar_xun": 20,
            "stage_splits": len(XUN_COTTON) - 20,
            "by_xun": XUN_COTTON,
            "note": "29 次=连续有雨日合并、记最后一天后的有效降雨事件数（含 <5 mm 记 0 的 9 次，非零 20 次）；"
                    "表 3-1 按“生育阶段×旬”拆为 23 行（20 个日历旬在 6 月中旬、7 月下旬、8 月下旬按阶段边界拆 3 处）；"
                    "事件按记入的最后一天归入所在行，故 23 行≠29 次，行内次数列求和=29。",
        },
        "variants": COTTON_MAIN,
        "may108": {
            "variants": COTTON_ALT,
            "compare": MAY108["cotton"],
        },
    },
    "irrigation_rate": {
        **RATE_MAIN,
        "quota_summary": QUOTA_MAIN,
        "quota_summary_may108": QUOTA_ALT,
        "quota_summary_note": "修正前=逐日水量平衡设计制度定额；修正后=灌水率修正表（±10% 定额倍率）定额。"
                              "早稻 141.6616→143.7960（全精度显示 143.80；分项舍入和 143.79），差 +2.1344 全部来自 6/10、6/16 两次 ×1.05；"
                              "棉花 170.5432→173.9454（全精度显示 173.95；分项舍入和 173.94），差 +3.4022 全部来自 9/18 ×1.05。"
                              "与降雨、排水、泡田、有效降雨合并无关。",
        "sensitivity_unadjusted": SENS_UN,
        "forward_only_trial": FORWARD_TRIAL,
        "may108": RATE_ALT,
    },
    "canals": {
        "parameters": CANAL_CH,
        "design_q": DESIGN_Q,
        "L_basis": "老师答疑（2026-12-20）：L农=0.5 km（全长1.0一半）；L斗=1.4 km（平均工作长度，全长1.8 km）；"
                   "L支=0.8×全长（6斗分2组、同时3条，d=全长/5，L支=全长-(3-1)d/2）；同时工作农渠=3×5=15条。",
        "typical_branch_chain": {
            "A_nong_wanmu": CANALS_MAIN["A_nong"], "A_dou_wanmu": CANALS_MAIN["A_dou"],
            "Q_field_net": CANALS_MAIN["Q_field_branch_typical"],
            "L_nong_km": CANAL_CH["L_nong_km"], "L_dou_km": CANAL_CH["L_dou_km"],
            "L_zhi_km": CANAL_CH["L_branch_typical_km"],
            "L_nong_full_km": CANAL_CH["L_nong_full_km"], "L_dou_full_km": CANAL_CH["L_dou_full_km"],
            "L_zhi_full_km": CANAL_CH["L_branch_typical_full_km"],
            "Q_field_nong": CANALS_MAIN["Q_field_nong"], "Q_nong_net": CANALS_MAIN["Q_nong_net"],
            "Q_nong_gross": CANALS_MAIN["P_NONG"]["Q_gross"],
            "sigma_nong": CANALS_MAIN["P_NONG"]["sigma"], "Q_loss_nong": CANALS_MAIN["P_NONG"]["Q_loss"],
            "eta_nong": CANALS_MAIN["eta_nong"],
            "Q_dou_net": CANALS_MAIN["Q_dou_net"], "Q_dou_gross": CANALS_MAIN["P_DOU"]["Q_gross"],
            "sigma_dou": CANALS_MAIN["P_DOU"]["sigma"], "Q_loss_dou": CANALS_MAIN["P_DOU"]["Q_loss"],
            "eta_dou": CANALS_MAIN["eta_dou"],
            "Q_zhi_net": CANALS_MAIN["Q_zhi_net"], "Q_zhi_gross": CANALS_MAIN["P_ZHI"]["Q_gross"],
            "sigma_zhi": CANALS_MAIN["P_ZHI"]["sigma"], "Q_loss_zhi": CANALS_MAIN["P_ZHI"]["Q_loss"],
            "eta_zhi": CANALS_MAIN["eta_branch"],
            "eta_field": CANALS_MAIN["eta_field"],
            "eta_system_below_branch": CANALS_MAIN["eta_system_below_branch"],
            "eta_comprehensive_below_branch": CANALS_MAIN["eta_comprehensive_below_branch"],
            "eta_sub": CANALS_MAIN["eta_sub"],
        },
        "branches": CANALS_MAIN["branches"],
        "total_branch_gross_m3s": CANALS_MAIN["total_branch_gross_m3s"],
        "Q_field_total_m3s": CANALS_MAIN["Q_field_total"],
        "weighted_eta_comprehensive": CANALS_MAIN["weighted_eta_comprehensive"],
        "weighted_eta_system": CANALS_MAIN["weighted_eta_system"],
        "closure_err_m3s": CANALS_MAIN["closure_err_m3s"],
        "sections": {"dou": SEC_DOU, "nong": SEC_NONG},
        "slope_sensitivity": SLOPE_SENS,
        "light_sandy_loam": {
            "A": 3.4, "m_exponent": 0.50, "soil_label": "轻砂壤土",
            "typical_branch_chain": {
                "Q_nong_net": CANALS_LIGHT["Q_nong_net"], "Q_nong_gross": CANALS_LIGHT["P_NONG"]["Q_gross"],
                "eta_nong": CANALS_LIGHT["eta_nong"],
                "Q_dou_net": CANALS_LIGHT["Q_dou_net"], "Q_dou_gross": CANALS_LIGHT["P_DOU"]["Q_gross"],
                "eta_dou": CANALS_LIGHT["eta_dou"],
                "Q_zhi_net": CANALS_LIGHT["Q_zhi_net"], "Q_zhi_gross": CANALS_LIGHT["P_ZHI"]["Q_gross"],
                "eta_zhi": CANALS_LIGHT["eta_branch"],
                "eta_system_below_branch": CANALS_LIGHT["eta_system_below_branch"],
                "eta_comprehensive_below_branch": CANALS_LIGHT["eta_comprehensive_below_branch"],
            },
            "branches": CANALS_LIGHT["branches"],
            "total_branch_gross_m3s": CANALS_LIGHT["total_branch_gross_m3s"],
            "note": "仅作对照；主方案仍按中壤土 A=1.9、m=0.40，待老师确认轻砂壤土实际范围",
        },
        "eta_main_assumption": ETA_MAIN,
        "eta_scope_note": "η系/η综 均为支渠以下（不含干渠）；不得直接与表4-24 含干渠的 0.65 比较。"
                          "若假设 η干=0.93~0.96，完整 η系=η干×η系(支以下)，η综=η田×完整η系。",
        "may108_note": "5 月按 108.5 时 q设仍为 0.571，四支渠首流量与斗农断面不变（已复算一致）。",
    },
    "main_canal": MAIN_CANAL,
    "b2_deliverability": B2,
}

os.makedirs(OUT_DIR, exist_ok=True)
with open(os.path.join(OUT_DIR, "calculation.json"), "w", encoding="utf-8") as f:
    json.dump(RESULT, f, ensure_ascii=False, indent=1)

# =====================================================================
# 12. chart_data.csv
# =====================================================================
with open(os.path.join(OUT_DIR, "chart_data.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "q_before_main", "q_after_main", "q_before_may108", "q_after_may108"])
    for ds in sorted(RATE_MAIN["daily_after"]):
        w.writerow([ds,
                    f"{RATE_MAIN['daily_before'][ds]:.8f}",
                    f"{RATE_MAIN['daily_after'][ds]:.8f}",
                    f"{RATE_ALT['daily_before'][ds]:.8f}",
                    f"{RATE_ALT['daily_after'][ds]:.8f}"])
    w.writerow([])
    w.writerow(["events_after_main"])
    w.writerow(["event_id", "crop", "kind", "orig_date", "new_date", "shift_days", "orig_T", "T_new",
                "orig_quota_m3mu", "quota_mult", "quota_new_m3mu", "q_new"])
    for e in RATE_MAIN["events_after"]:
        w.writerow([e["event_id"], e["crop"], e["kind"], e["orig_date"], e["new_date"], e["shift_days"],
                    e["orig_T"], e["T_new"], f"{e['orig_quota_m3mu']:.4f}", f"{e['quota_mult']:.2f}",
                    f"{e['quota_new_m3mu']:.4f}", f"{e['q_new']:.8f}"])

print("v3 calculation done ->", OUT_DIR)
print("early main h0=10:", EARLY_MAIN["h0_10"]["n_events"], round(EARLY_MAIN["h0_10"]["total_quota_m3mu"], 4),
      "drain", round(EARLY_MAIN["h0_10"]["drainage_mm"], 3), "final", round(EARLY_MAIN["h0_10"]["final_h_mm"], 3))
print("early forced h0=10:", EARLY_FORCED["h0_10"]["n_events"], round(EARLY_FORCED["h0_10"]["total_quota_m3mu"], 4))
print("early may108 main/forced:", EARLY_ALT["h0_10"]["n_events"], round(EARLY_ALT["h0_10"]["total_quota_m3mu"], 4),
      "/", EARLY_ALT_FORCED["h0_10"]["n_events"], round(EARLY_ALT_FORCED["h0_10"]["total_quota_m3mu"], 4))
print("cotton main:", COTTON_MAIN["theta50_alpha_mid"]["n_events"], round(COTTON_MAIN["theta50_alpha_mid"]["total_quota_m3mu"], 4),
      "5/7 drain", round(COTTON_MAIN_57["drainage_m3mu"], 2), "alt 5/7 drain", round(COTTON_ALT_57["drainage_m3mu"], 2))
print("rate before:", RATE_MAIN["metrics_before"]["peak"], RATE_MAIN["metrics_before"]["q30"])
print("rate after:", RATE_MAIN["metrics_after"]["peak"], RATE_MAIN["metrics_after"]["q30"], RATE_MAIN["metrics_after"]["min_nonzero"],
      RATE_MAIN["metrics_after"]["inner_zero_gaps_days"], "checks", RATE_MAIN["check_summary"])
print("rate alt after:", RATE_ALT["metrics_after"]["peak"], RATE_ALT["metrics_after"]["q30"], RATE_ALT["metrics_after"]["min_nonzero"],
      RATE_ALT["check_summary"])
print("canals main: Qnong", CANALS_MAIN["P_NONG"]["Q_gross"], "Qdou", CANALS_MAIN["P_DOU"]["Q_gross"],
      "Qzhi", CANALS_MAIN["P_ZHI"]["Q_gross"], "eta", CANALS_MAIN["eta_system_below_branch"])
print("branches:", {k: round(v["Q_gross_design"], 4) for k, v in CANALS_MAIN["branches"].items()},
      "total", CANALS_MAIN["total_branch_gross_m3s"])
print("light:", CANALS_LIGHT["P_NONG"]["Q_gross"], CANALS_LIGHT["P_DOU"]["Q_gross"], CANALS_LIGHT["P_ZHI"]["Q_gross"],
      CANALS_LIGHT["eta_system_below_branch"])
print("sections dou:", SEC_DOU["b"], SEC_DOU["h"], round(SEC_DOU["v"], 4), round(SEC_DOU["Q_calc"], 6), round(SEC_DOU["Q_error_pct"], 3))
print("sections nong:", SEC_NONG["b"], SEC_NONG["h"], round(SEC_NONG["v"], 4), round(SEC_NONG["Q_calc"], 6), round(SEC_NONG["Q_error_pct"], 3))
print("slope dou:", [(x["S"], round(x["dou"]["h"], 3), x["dou"]["h"], round(x["dou"]["v"], 4)) for x in SLOPE_SENS])
print("decomp:", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in DECOMP.items() if isinstance(v, (int, float))})
