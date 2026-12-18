"""王欣妍《农田水利学》灌区灌溉系统规划设计（组6）主计算脚本。

输入：design_input.json（共享目录）
输出：calculation.json（单一数据源，全精度）
用法：python3 calc_irrigation.py [design_input.json] [输出目录]

说明：
- 优先复用 hydro-calc 仓库 water_calc/canal.py 的渠道损失、支渠流量、
  梯形断面与曼宁公式函数；本脚本只补充逐日水量平衡、灌水率修正与轮灌效率链。
- 所有中间量保持全精度，仅在报告显示时舍入。
"""
import json, math, os, sys, calendar
from datetime import date, timedelta

# ---------- 定位并导入 hydro-calc ----------
def load_canal_module():
    candidates = [
        os.environ.get("HYDRO_CALC_DIR", ""),
        "/workspace/hydro-calc-44k5acg6/water_calc",
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "water_calc")),
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "water_calc")),
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "water_calc")),
    ]
    for c in candidates:
        if c and os.path.isfile(os.path.join(c, "canal.py")):
            if c not in sys.path:
                sys.path.insert(0, c)
            import canal
            return canal
    raise FileNotFoundError("未找到 hydro-calc 的 water_calc/canal.py，请设置 HYDRO_CALC_DIR")

CANAL = load_canal_module()
from canal import (canal_params, branch_design_flow, normal_depth,
                   trapezoid_geometry, manning_discharge, hydraulic_best_ratio)

DEFAULT_INPUT = "/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/irrigation_design/design_input.json"
DEFAULT_OUTDIR = "/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/irrigation_design/calc_output"

INPUT_PATH = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_INPUT
OUTDIR = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OUTDIR

with open(INPUT_PATH, encoding="utf-8") as f:
    INPUT = json.load(f)

MM_TO_M3MU = 0.667            # 1 mm 水深 = 0.667 m³/亩（1 亩 = 667 m²）
K_Q = 10000.0 / 86400.0       # 0.11574074074074074，q = K_Q·α·m/T
YEAR = 1972                   # 设计年（相当于 1972 年）；4—11 月不受闰年影响
ALPHA_PLANT = {"早稻": 0.40, "中稻": 0.50, "双季晚稻": 0.55, "棉花": 0.25}
CROPS = ["早稻", "中稻", "双季晚稻", "棉花"]


def dstr(d: date) -> str:
    return d.isoformat()


def fmt_md(d: date) -> str:
    return f"{d.month}/{d.day}"


def parse_date(s: str) -> date:
    dd, mm = s.split("/")
    return date(YEAR, int(mm), int(dd))


def date_range(start: date, end: date):
    out, cur = [], start
    while cur <= end:
        out.append(cur)
        cur += timedelta(days=1)
    return out


# ---------- 基础逐日数据 ----------
RAIN = {}
for m_str, days in INPUT["rainfall_mm"].items():
    m = int(m_str)
    nd = calendar.monthrange(YEAR, m)[1]
    for d_str, v in days.items():
        d = int(d_str)
        if d <= nd:
            RAIN[date(YEAR, m, d)] = float(v)

E0_MONTH = {int(k): float(v) for k, v in INPUT["evaporation_mm"].items()}
E0 = {}
E0_DAILY_INFO = {}
for m in range(4, 12):
    nd = calendar.monthrange(YEAR, m)[1]
    daily = E0_MONTH[m] / nd
    E0_DAILY_INFO[str(m)] = {"month_mm": E0_MONTH[m], "days": nd, "daily_mm": daily}
    for d in range(1, nd + 1):
        E0[date(YEAR, m, d)] = daily

# 逐月降雨核对（表2）
RAIN_MONTH_SUM = {}
for m in range(4, 11):
    nd = calendar.monthrange(YEAR, m)[1]
    RAIN_MONTH_SUM[str(m)] = sum(RAIN.get(date(YEAR, m, d), 0.0) for d in range(1, nd + 1))

# ---------- 早稻 ----------
EARLY_STAGES = []
for s in INPUT["early_rice_stages"]:
    d1, d2 = s["dates"].split("-")
    days = date_range(parse_date(d1), parse_date(d2))
    assert len(days) == int(s["days"]), (s["stage"], len(days), s["days"])
    EARLY_STAGES.append({
        "stage": s["stage"], "dates": s["dates"], "start": parse_date(d1), "end": parse_date(d2),
        "days": days, "n_days": len(days), "pct": float(s["modulus_pct"]) / 100.0,
        "water_layer_mm": s["water_layer_mm"], "seepage_mm_d": float(s["seepage_mm_d"]),
    })
EARLY_DAYS = [d for s in EARLY_STAGES for d in s["days"]]
EARLY_TOTAL_E0 = sum(E0[d] for d in EARLY_DAYS)
for s in EARLY_STAGES:
    s["et_stage_mm"] = s["pct"] * EARLY_TOTAL_E0
    s["et_daily_mm"] = s["et_stage_mm"] / s["n_days"]
EARLY_SOAK = {"start": date(YEAR, 4, 13), "end": date(YEAR, 4, 24), "T_days": 12, "quota_m3mu": 70.0}
EARLY_SOAK["quota_mm"] = EARLY_SOAK["quota_m3mu"] / MM_TO_M3MU


def simulate_early(h0_mm: float):
    events, records = [], []
    h = h0_mm
    for s in EARLY_STAGES:
        natural = (s["stage"] == "黄熟")
        if not natural:
            lo, up, mx = [float(x) for x in s["water_layer_mm"].split("-")]
        for d in s["days"]:
            P = RAIN.get(d, 0.0)
            ET = s["et_daily_mm"]
            K = s["seepage_mm_d"]
            h_pre = h
            h = h_pre + P - ET - K
            M = 0.0
            drain = 0.0
            if natural:
                if h < 0:
                    h = 0.0
            else:
                if h > mx:
                    drain = h - mx
                    h = mx
                elif h < lo:
                    M = up - h
                    h = up
                    events.append({"date": dstr(d), "quota_mm": M, "quota_m3mu": M * MM_TO_M3MU})
            records.append({
                "date": dstr(d), "stage": s["stage"], "h_prev_mm": h_pre, "rain_mm": P,
                "ET_mm": ET, "seepage_mm": K, "irrigation_mm": M, "drainage_mm": drain, "h_end_mm": h,
            })
    return events, records


EARLY_VARIANTS = {}
for h0 in (10.0, 20.0):
    ev, rec = simulate_early(h0)
    stage_quota_mm = sum(e["quota_mm"] for e in ev)
    stage_quota_m3mu = sum(e["quota_m3mu"] for e in ev)
    EARLY_VARIANTS[f"h0_{int(h0)}"] = {
        "h0_mm": h0,
        "events": ev,
        "n_irrigations": len(ev),
        "stage_quota_mm": stage_quota_mm,
        "stage_quota_m3mu": stage_quota_m3mu,
        "soak_quota_m3mu": EARLY_SOAK["quota_m3mu"],
        "total_quota_m3mu": EARLY_SOAK["quota_m3mu"] + stage_quota_m3mu,
        "total_quota_mm": EARLY_SOAK["quota_mm"] + stage_quota_mm,
        "drainage_total_mm": sum(r["drainage_mm"] for r in rec),
        "final_h_mm": rec[-1]["h_end_mm"],
        "daily_records": rec,
    }

# ---------- 棉花 ----------
COTTON_STAGES = []
for s in INPUT["cotton_stages"]:
    if s["stage"] == "全生育期":
        continue
    d1, d2 = s["dates"].split("-")
    days = date_range(parse_date(d1), parse_date(d2))
    COTTON_STAGES.append({
        "stage": s["stage"], "dates": s["dates"], "start": parse_date(d1), "end": parse_date(d2),
        "days": days, "n_days": len(days), "pct": float(s["modulus_pct"]) / 100.0,
        "groundwater_pct": float(s["groundwater_pct"]) / 100.0, "H_m": float(s["root_depth_m"]),
    })
COTTON_ET_TOTAL = 2.67 * 120.0
for s in COTTON_STAGES:
    s["et_stage_m3mu"] = s["pct"] * COTTON_ET_TOTAL
    s["et_daily_m3mu"] = s["et_stage_m3mu"] / s["n_days"]
    s["groundwater_daily_m3mu"] = s["groundwater_pct"] * s["et_daily_m3mu"]
    s["Wmax_m3mu"] = 667 * s["H_m"] * 0.48 * 0.88
    s["Wmin_m3mu"] = 667 * s["H_m"] * 0.48 * 0.616
    s["W_T_per_m"] = 667 * 0.1 * 0.48  # 每加深 0.1 m 的系数（×θ̄）


def effective_rainfall(alpha_mid: bool):
    dates = sorted(d for d in RAIN if date(YEAR, 4, 1) <= d <= date(YEAR, 11, 30))
    runs, cur = [], []
    for d in dates:
        if RAIN[d] > 0:
            cur.append(d)
        else:
            if cur:
                runs.append(cur)
                cur = []
    if cur:
        runs.append(cur)
    pe, info = {}, []
    for run in runs:
        tot = sum(RAIN[d] for d in run)
        if tot < 5:
            a = 0.0
        elif tot <= 50:
            a = 0.9 if alpha_mid else 0.8
        else:
            a = 0.75 if alpha_mid else 0.70
        pe[run[-1]] = a * tot
        info.append({
            "start": dstr(run[0]), "end": dstr(run[-1]), "n_days": len(run),
            "rain_mm": tot, "alpha": a, "Pe_mm": a * tot, "Pe_m3mu": a * tot * MM_TO_M3MU,
        })
    return pe, info


PE_MID, PE_INFO_MID = effective_rainfall(True)
PE_LOW, PE_INFO_LOW = effective_rainfall(False)
EFF_RAIN_INFO = {"alpha_mid": PE_INFO_MID, "alpha_low": PE_INFO_LOW}


def simulate_cotton(theta_bar: float, alpha_mid: bool):
    pe = PE_MID if alpha_mid else PE_LOW
    W = 102.0
    events, records = [], []
    prevH = None
    for s in COTTON_STAGES:
        if prevH is not None and s["H_m"] > prevH:
            WT = 667 * (s["H_m"] - prevH) * 0.48 * theta_bar
            W_before = W
            W += WT
            records.append({
                "date": dstr(s["start"]), "stage": s["stage"], "event": "W_T",
                "W_before_m3mu": W_before, "W_T_m3mu": WT, "W_after_m3mu": W,
                "theta_bar": theta_bar,
            })
        prevH = s["H_m"]
        for d in s["days"]:
            P = pe.get(d, 0.0)
            ET = s["et_daily_m3mu"]
            G = s["groundwater_daily_m3mu"]
            W_pre = W
            W = W_pre + P + G - ET
            M = 0.0
            drain = 0.0
            if W < s["Wmin_m3mu"]:
                M = s["Wmax_m3mu"] - W
                W = s["Wmax_m3mu"]
                events.append({
                    "date": dstr(d), "quota_m3mu": M, "W_before_irrigation": W_pre + P + G - ET,
                    "stage": s["stage"],
                })
            elif W > s["Wmax_m3mu"]:
                drain = W - s["Wmax_m3mu"]
                W = s["Wmax_m3mu"]
            records.append({
                "date": dstr(d), "stage": s["stage"], "event": "daily",
                "W_prev_m3mu": W_pre, "Pe_m3mu": P, "G_m3mu": G, "ET_m3mu": ET,
                "irrigation_m3mu": M, "drainage_m3mu": drain, "W_end_m3mu": W,
            })
    return events, records


COTTON_VARIANTS = {}
for theta in (0.5, 0.8):
    for mid in (True, False):
        key = f"theta{int(theta*100)}_alpha_{'mid' if mid else 'low'}"
        ev, rec = simulate_cotton(theta, mid)
        daily = [r for r in rec if r["event"] == "daily"]
        COTTON_VARIANTS[key] = {
            "theta_bar": theta,
            "alpha_mode": "mid" if mid else "low",
            "events": ev,
            "n_irrigations": len(ev),
            "total_quota_m3mu": sum(e["quota_m3mu"] for e in ev),
            "W_T_total_m3mu": sum(r.get("W_T_m3mu", 0.0) for r in rec),
            "drainage_total_m3mu": sum(r.get("drainage_m3mu", 0.0) for r in rec),
            "Pe_total_m3mu": sum(r.get("Pe_m3mu", 0.0) for r in daily),
            "G_total_m3mu": sum(r.get("G_m3mu", 0.0) for r in daily),
            "ET_total_m3mu": sum(r.get("ET_m3mu", 0.0) for r in daily),
            "W_initial_m3mu": 102.0,
            "W_final_m3mu": daily[-1]["W_end_m3mu"],
            "daily_records": daily,
        }

# ---------- 构建原始灌水事件 ----------
def build_events(h0=10.0, theta=0.5, alpha_mid=True):
    early_ev = EARLY_VARIANTS[f"h0_{int(h0)}"]["events"]
    cotton_ev = COTTON_VARIANTS[f"theta{int(theta*100)}_alpha_{'mid' if alpha_mid else 'low'}"]["events"]
    events = []
    events.append({
        "crop": "早稻", "kind": "泡田", "date": dstr(EARLY_SOAK["start"]),
        "quota_m3mu": EARLY_SOAK["quota_m3mu"], "T": EARLY_SOAK["T_days"],
        "T_basis": "4/13—4/24 共 12 d（任务书建议早稻泡田 8~12 d，取 12 d）",
    })
    for e in early_ev:
        events.append({
            "crop": "早稻", "kind": "生育期", "date": e["date"],
            "quota_m3mu": e["quota_m3mu"], "T": 5,
            "T_basis": "任务书建议水稻生育期一次灌水 3~5 d，取 5 d",
        })
    for e in cotton_ev:
        events.append({
            "crop": "棉花", "kind": "生育期", "date": e["date"],
            "quota_m3mu": e["quota_m3mu"], "T": 10,
            "T_basis": "任务书建议棉花生育期一次灌水 5~10 d，取 10 d",
        })
    for r in INPUT["middle_rice_schedule"]:
        d = parse_date(r["date"])
        q = float(r["quota"])
        if "泡田" in r["order"]:
            events.append({
                "crop": "中稻", "kind": "泡田", "date": dstr(d), "quota_m3mu": q, "T": 10,
                "T_basis": "任务书建议早、中稻泡田 8~12 d，取 10 d",
            })
        else:
            events.append({
                "crop": "中稻", "kind": "生育期", "date": dstr(d), "quota_m3mu": q, "T": 5,
                "T_basis": "任务书建议水稻生育期 3~5 d，取 5 d",
            })
    late = sorted(INPUT["late_rice_schedule"], key=lambda r: parse_date(r["date"]))
    late_dates = [parse_date(r["date"]) for r in late]
    for i, r in enumerate(late):
        d = late_dates[i]
        q = float(r["quota"])
        if "泡田" in r["order"]:
            events.append({
                "crop": "双季晚稻", "kind": "泡田", "date": dstr(d), "quota_m3mu": q, "T": 7,
                "T_basis": "任务书建议双季晚稻泡田 5~7 d，取 7 d",
            })
        else:
            gap = (late_dates[i + 1] - d).days if i + 1 < len(late_dates) else 999
            T = 5 if gap >= 5 else 4
            events.append({
                "crop": "双季晚稻", "kind": "生育期", "date": dstr(d), "quota_m3mu": q, "T": T,
                "T_basis": ("任务书建议 3~5 d，取 5 d" if T == 5
                            else f"任务书建议 3~5 d；与下次灌水间隔仅 {gap} d，取 {T} d 以免重叠"),
            })
    for e in events:
        e["alpha"] = ALPHA_PLANT[e["crop"]]
        e["q"] = K_Q * e["alpha"] * e["quota_m3mu"] / e["T"]
    # 排序：按日期、作物
    events.sort(key=lambda e: (e["date"], CROPS.index(e["crop"]), e["kind"]))
    for i, e in enumerate(events, 1):
        e["event_id"] = i
    return events


BASE_EVENTS = build_events(10.0, 0.5, True)

# ---------- 修正方案（程序在硬约束内搜索得到；逐条列此表，可审计） ----------
# key = (作物, 原始日期 ISO)，value = (shift_days, T_new, quota_mult)
CORRECTIONS = {
    ("早稻", "1972-04-25"): (0, 4, 1.0),
    ("早稻", "1972-05-02"): (+2, 6, 1.0),
    ("早稻", "1972-06-10"): (+2, 5, 1.0),
    ("早稻", "1972-06-16"): (+1, 5, 1.0),
    ("早稻", "1972-07-11"): (0, 4, 1.0),
    ("中稻", "1972-05-26"): (-1, 5, 1.0),
    ("中稻", "1972-06-04"): (0, 6, 1.0),
    ("中稻", "1972-06-10"): (0, 4, 1.05),
    ("中稻", "1972-06-20"): (0, 4, 1.0),
    ("中稻", "1972-07-02"): (0, 6, 1.0),
    ("中稻", "1972-07-22"): (+3, 4, 1.0),
    ("中稻", "1972-07-29"): (0, 4, 1.05),
    ("中稻", "1972-08-10"): (0, 6, 1.0),
    ("双季晚稻", "1972-07-19"): (0, 6, 0.9),
    ("双季晚稻", "1972-08-01"): (0, 5, 0.95),
    ("双季晚稻", "1972-08-07"): (-1, 5, 1.0),
    ("双季晚稻", "1972-08-31"): (0, 6, 1.0),
    ("双季晚稻", "1972-09-06"): (0, 6, 1.0),
    ("双季晚稻", "1972-09-12"): (0, 6, 1.0),
    ("双季晚稻", "1972-09-19"): (-1, 5, 1.0),
    ("棉花", "1972-05-04"): (0, 10, 1.1),
    ("棉花", "1972-08-12"): (0, 11, 1.1),
}


def apply_corrections(events):
    out = []
    for e in events:
        key = (e["crop"], e["date"])
        shift, T_new, mult = CORRECTIONS.get(key, (0, e["T"], 1.0))
        d0 = date.fromisoformat(e["date"])
        d1 = d0 + timedelta(days=shift)
        quota_new = e["quota_m3mu"] * mult
        q_new = K_Q * e["alpha"] * quota_new / T_new
        out.append({
            **e,
            "orig_date": e["date"], "orig_T": e["T"], "orig_quota_m3mu": e["quota_m3mu"],
            "shift_days": shift, "T_new": T_new, "quota_mult": mult,
            "new_date": dstr(d1), "quota_new_m3mu": quota_new, "q_new": q_new,
            "end_date_new": dstr(d1 + timedelta(days=T_new - 1)),
            "changed": (shift != 0 or T_new != e["T"] or mult != 1.0),
        })
    return out


BASE_EVENTS_AFTER = apply_corrections(BASE_EVENTS)

# ---------- 逐日灌水率 ----------
SERIES_START = date(YEAR, 4, 1)
SERIES_END = date(YEAR, 11, 30)
ALL_DAYS = date_range(SERIES_START, SERIES_END)


def daily_series(events, corrected=False):
    total = {d: 0.0 for d in ALL_DAYS}
    per_crop = {c: {d: 0.0 for d in ALL_DAYS} for c in CROPS}
    for e in events:
        if corrected:
            start = date.fromisoformat(e["new_date"])
            T = e["T_new"]
            q = e["q_new"]
        else:
            start = date.fromisoformat(e["date"])
            T = e["T"]
            q = e["q"]
        for k in range(T):
            d = start + timedelta(days=k)
            if d in total:
                total[d] += q
                per_crop[e["crop"]][d] += q
    return total, per_crop


DAILY_BEFORE, DAILY_BEFORE_CROP = daily_series(BASE_EVENTS, corrected=False)
DAILY_AFTER, DAILY_AFTER_CROP = daily_series(BASE_EVENTS_AFTER, corrected=True)


def segments(series):
    segs, cur = [], None
    for d in ALL_DAYS:
        v = series[d]
        if cur is None or abs(v - cur["q"]) > 1e-12:
            if cur:
                segs.append(cur)
            cur = {"start": dstr(d), "end": dstr(d), "q": v, "days": 1}
        else:
            cur["end"] = dstr(d)
            cur["days"] += 1
    if cur:
        segs.append(cur)
    return segs


SEGMENTS_BEFORE = segments(DAILY_BEFORE)
SEGMENTS_AFTER = segments(DAILY_AFTER)


def rate_metrics(series):
    active = [d for d in ALL_DAYS if series[d] > 0]
    first, last = active[0], active[-1]
    vals = sorted([series[d] for d in ALL_DAYS], reverse=True)
    nz = sorted(series[d] for d in active)
    gaps, cur = [], 0
    for d in date_range(first, last):
        if series[d] == 0:
            cur += 1
        else:
            if cur:
                gaps.append(cur)
                cur = 0
    if cur:
        gaps.append(cur)
    short_gaps = [g for g in gaps if g < 5]
    return {
        "active_start": dstr(first), "active_end": dstr(last),
        "active_days": len(active),
        "peak": vals[0], "q30": vals[29],
        "peak_ratio_to_q30": vals[0] / vals[29],
        "min_nonzero": nz[0], "min_ratio_to_q30": nz[0] / vals[29],
        "overall_min_including_zero": min(series.values()),
        "zero_gaps_inner": gaps, "short_stop_segments_lt5d": len(short_gaps),
        "short_stop_gap_lengths": short_gaps,
    }


METRICS_BEFORE = rate_metrics(DAILY_BEFORE)
METRICS_AFTER = rate_metrics(DAILY_AFTER)
DESIGN_Q = METRICS_AFTER["q30"]

# 设计灌水率累积表
SORTED_AFTER = sorted([DAILY_AFTER[d] for d in ALL_DAYS], reverse=True)
CUMULATIVE_TABLE = []
for rank in [1, 5, 10, 15, 20, 25, 30, 35, 40, 50, 60, 80, 100]:
    v = SORTED_AFTER[rank - 1]
    days_ge = sum(1 for x in SORTED_AFTER if x >= v)
    CUMULATIVE_TABLE.append({"rank": rank, "q_value": v, "days_ge_value": days_ge})


def check_correction(events_before, events_after, daily_after, design_q):
    checks = {}
    # 1) 同作物不重叠
    overlap_viol = []
    for c in CROPS:
        es = sorted([e for e in events_after if e["crop"] == c], key=lambda e: e["new_date"])
        for i in range(len(es) - 1):
            end = date.fromisoformat(es[i]["new_date"]) + timedelta(days=es[i]["T_new"] - 1)
            nxt = date.fromisoformat(es[i + 1]["new_date"])
            if end >= nxt:
                overlap_viol.append((c, es[i]["new_date"], es[i + 1]["new_date"]))
    checks["same_crop_no_overlap"] = {"pass": len(overlap_viol) == 0, "violations": overlap_viol}
    # 2) 不反向移动（相邻两次不得一提前一推后）
    reverse_viol = []
    for c in CROPS:
        es = sorted([e for e in events_after if e["crop"] == c], key=lambda e: e["new_date"])
        for i in range(len(es) - 1):
            if es[i]["shift_days"] * es[i + 1]["shift_days"] < 0:
                reverse_viol.append((c, es[i]["orig_date"], es[i]["shift_days"],
                                     es[i + 1]["orig_date"], es[i + 1]["shift_days"]))
    checks["no_reverse_shift"] = {"pass": len(reverse_viol) == 0, "violations": reverse_viol}
    # 3) 移动 ≤3 d
    shift_viol = [(e["crop"], e["orig_date"], e["shift_days"]) for e in events_after
                  if abs(e["shift_days"]) > 3]
    checks["shift_le_3d"] = {"pass": len(shift_viol) == 0, "violations": shift_viol,
                             "max_abs_shift": max(abs(e["shift_days"]) for e in events_after)}
    # 4) T ±20%
    T_viol = []
    for e in events_after:
        lo, hi = 0.8 * e["orig_T"], 1.2 * e["orig_T"]
        if not (lo - 1e-9 <= e["T_new"] <= hi + 1e-9):
            T_viol.append((e["crop"], e["orig_date"], e["orig_T"], e["T_new"]))
    checks["T_within_pm20pct"] = {"pass": len(T_viol) == 0, "violations": T_viol}
    # 5) 灌水定额调整 ≤10%
    quota_viol = []
    for e in events_after:
        dev = abs(e["quota_mult"] - 1.0)
        if dev > 0.10 + 1e-9:
            quota_viol.append((e["crop"], e["orig_date"], e["quota_mult"]))
    checks["quota_within_pm10pct"] = {"pass": len(quota_viol) == 0, "violations": quota_viol,
                                      "max_abs_pct": max(abs(e["quota_mult"] - 1.0) for e in events_after) * 100}
    # 6) 峰值 ≤120% 设计
    peak = max(daily_after.values())
    checks["peak_le_120pct_design"] = {
        "pass": peak <= 1.2 * design_q + 1e-12,
        "peak": peak, "design_q": design_q, "ratio": peak / design_q,
    }
    # 7) 最小（非零日）≥30% 设计
    nz = [daily_after[d] for d in ALL_DAYS if daily_after[d] > 0]
    min_nz = min(nz)
    checks["min_nonzero_ge_30pct_design"] = {
        "pass": min_nz >= 0.3 * design_q - 1e-12,
        "min_nonzero": min_nz, "design_q": design_q, "ratio": min_nz / design_q,
    }
    # 8) 短停水段（<5 d）
    m = rate_metrics(daily_after)
    checks["no_short_stop_lt5d"] = {
        "pass": m["short_stop_segments_lt5d"] == 0,
        "short_stop_segments": m["short_stop_segments_lt5d"],
        "zero_gaps_inner": m["zero_gaps_inner"],
    }
    return checks


CHECKS_AFTER = check_correction(BASE_EVENTS, BASE_EVENTS_AFTER, DAILY_AFTER, DESIGN_Q)

# 敏感性：不同 h0 / θ̄ / α 方案对修正前灌水率峰值与 30 位日值的影响
SENSITIVITY_Q = []
for key, evs in [
    ("基准：h0=10, θ̄=50%, α中值", BASE_EVENTS),
    ("早稻 h0=20", build_events(20.0, 0.5, True)),
    ("棉花 θ̄=80%, α中值", build_events(10.0, 0.8, True)),
    ("棉花 θ̄=50%, α下限", build_events(10.0, 0.5, False)),
    ("棉花 θ̄=80%, α下限", build_events(10.0, 0.8, False)),
]:
    ds, _ = daily_series(evs, corrected=False)
    vals = sorted(ds.values(), reverse=True)
    SENSITIVITY_Q.append({
        "case": key, "peak_before": vals[0], "q30_before": vals[29],
        "peak_ratio": vals[0] / vals[29],
    })

# ---------- 渠道设计 ----------
CH = {
    "soil": "中壤土（典型三支及斗、农渠按中壤土计；轻砂壤土段范围待确认）",
    "A": 1.9, "m_exponent": 0.40,
    "eta_field": 0.95,
    "branch_typical": "三支",
    "L_branch_typical_km": INPUT["branch_canals"]["三支"]["length_km"],
    "area_branch_typical_wanmu": INPUT["branch_canals"]["三支"]["area_wanmu"],
    "n_dou_total": 6, "n_nong_per_dou_total": 10,
    "n_dou_working": 3, "n_nong_working_per_dou": 5,
    "rotation_factor_dou": 2, "rotation_factor_nong": 4,
    "L_dou_km": 1.4, "L_nong_km": 1.0,
    "n_rough_branch": 0.0250, "n_rough_dou_nong": 0.0275,
    "side_slope_m": 1.25,
    "slope_tentative": 1.0 / 3000.0,
    "J_branch": 1.25, "J_dou_nong_reference": 1.30,
}

A_nong = CH["area_branch_typical_wanmu"] / (CH["n_dou_total"] * CH["n_nong_per_dou_total"])
A_dou = CH["area_branch_typical_wanmu"] / CH["n_dou_total"]
Q_field_nong = DESIGN_Q * A_nong * CH["rotation_factor_nong"]
Q_nong_net = Q_field_nong / CH["eta_field"]
P_NONG = canal_params(CH["A"], CH["m_exponent"], Q_nong_net, CH["L_nong_km"])
Q_dou_net = CH["n_nong_working_per_dou"] * P_NONG["Q_gross"]
P_DOU = canal_params(CH["A"], CH["m_exponent"], Q_dou_net, CH["L_dou_km"])
Q_zhi_net = CH["n_dou_working"] * P_DOU["Q_gross"]
P_ZHI = canal_params(CH["A"], CH["m_exponent"], Q_zhi_net, CH["L_branch_typical_km"])

ETA_BRANCH = P_ZHI["eta"]
ETA_DOU = P_DOU["eta"]
ETA_NONG = P_NONG["eta"]
ETA_SYSTEM_BELOW_BRANCH = ETA_BRANCH * ETA_DOU * ETA_NONG
ETA_COMPREHENSIVE_BELOW_BRANCH = CH["eta_field"] * ETA_SYSTEM_BELOW_BRANCH

# 其他支渠
ETA_SUB = CH["eta_field"] * ETA_NONG * ETA_DOU
BRANCH_FLOWS = {}
for name, info in INPUT["branch_canals"].items():
    p = branch_design_flow(CH["A"], CH["m_exponent"], DESIGN_Q, info["area_wanmu"],
                           info["length_km"], ETA_SUB)
    BRANCH_FLOWS[name] = {
        "area_wanmu": info["area_wanmu"], "length_km": info["length_km"],
        "Q_net": p["Q_net"], "sigma": p["sigma"], "Q_loss": p["Q_loss"],
        "Q_gross_design": p["Q_gross"], "eta_branch": p["eta"],
        "Q_enlarged_J125": p["Q_gross"] * CH["J_branch"],
    }
# 校核：三支用 branch_design_flow 与逐级链一致
p_check = branch_design_flow(CH["A"], CH["m_exponent"], DESIGN_Q,
                             CH["area_branch_typical_wanmu"], CH["L_branch_typical_km"], ETA_SUB)
assert abs(p_check["Q_net"] - Q_zhi_net) < 1e-9
assert abs(p_check["Q_gross"] - P_ZHI["Q_gross"]) < 1e-9

# 典型斗、农渠水力断面
def design_section(name, Q_design, b, n, m, S):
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
        "name": name, "Q_design": Q_design, "n": n, "m": m, "S": S, "S_text": "1/3000（暂定）",
        "b": b, "h_exact": h_exact, "h": h_round,
        "A": g["A"], "P": g["P"], "Bw": g["Bw"], "R": g["R"],
        "C": C, "v": v, "Q_calc": Q_calc, "Q_error_pct": err * 100,
        "Q_error_pass": err <= 0.05,
        "v_cd": v_cd, "v_cs_low_a13": v_cs_low_a13, "v_cs_low_a14": v_cs_low_a14,
        "v_cs_high_a14": v_cs_high,
        "v_lower_pass": v > v_cd,
        "v_upper_pass": v < v_cs_low_a13,
        "velocity_pass": (v > v_cd) and (v < v_cs_low_a13),
        "b_over_h": b / h_round,
        "alpha_emp_low": alpha_emp_low, "alpha_emp_high": alpha_emp_high,
        "b_over_h_in_emp_range": alpha_emp_low <= b / h_round <= alpha_emp_high,
        "h_emp_beta076": h_emp,
        "alpha0_best": hydraulic_best_ratio(m),
    }


SEC_DOU = design_section("典型三支斗渠", P_DOU["Q_gross"], 1.0, CH["n_rough_dou_nong"],
                         CH["side_slope_m"], CH["slope_tentative"])
SEC_NONG = design_section("典型三支农渠", P_NONG["Q_gross"], 0.5, CH["n_rough_dou_nong"],
                          CH["side_slope_m"], CH["slope_tentative"])

# ---------- 组装 calculation.json ----------
result = {
    "meta": {
        "student": INPUT["student"], "group": INPUT["group"],
        "course": "农田水利学（第2版，王春堂、王光辉，中国水利水电出版社，ISBN 978-7-5226-1063-4）",
        "project": "某灌区灌溉系统规划设计（组6）计算部分",
        "design_year": YEAR,
        "units": {"flow": "m³/s", "length": "km", "area": "万亩", "quota": "m³/亩",
                  "water_layer": "mm", "irrigation_rate": "m³/(s·万亩)"},
        "constants": {
            "MM_TO_M3MU": MM_TO_M3MU,
            "K_Q": K_Q,
            "K_Q_formula": "q = (10000/86400)·α·m/T，α 为种植比例小数，m 为 m³/亩，T 为 d",
            "alpha_plant": ALPHA_PLANT,
        },
        "baseline": "早稻 h0=10 mm；棉花 θ̄=50%、α 取中值（5~50 mm 取 0.9，>50 mm 取 0.75）——均为暂定，待老师确认",
        "formula_notes": [
            "月蒸发量按当月天数均匀分配到日；E0 采用 80 cm 蒸发皿值，不乘 0.8。",
            "早稻全生育期需水 E=a·E0（a=1.0），阶段需水=模比系数×全期 E0 之和，阶段内按天均匀。",
            "棉花 ET=K·Y=2.67×120=320.4 m³/亩（式2-3，c=0），阶段按模比系数分配，阶段内按天均匀。",
            "有效降雨：连续有雨日合并为一次，<5 mm 取 0，5~50 mm 取 0.9（下限 0.8），>50 mm 取 0.75（下限 0.70），记在最后一次降雨日。",
            "早稻逐日平衡：h=前日 h+降雨+灌水−ET−渗漏−排水；h 低于适宜下限则灌至适宜上限；h 超过当日阶段允许最大蓄水则排至该最大蓄水。",
            "棉花逐日平衡：W=前日 W+有效降雨+地下水补给+灌水−ET−排水；W 低于 Wmin 则灌至 Wmax，超过 Wmax 排至 Wmax；计划湿润层加深时补 W_T=667·ΔH·n·θ̄。",
            "泡田定额按任务书/表6 固定值，不扣泡田期降雨。",
            "渠道输水损失 σ=A/(100·Q净^m)，Q毛=Q净(1+σL)，η=1/(1+σL)；中壤土 A=1.9、m=0.40。",
            "轮灌：斗渠分 2 组、农渠分 2 组，同时工作斗渠 3 条、每条工作斗渠带 5 条工作农渠；农渠轮灌放大 4 倍，斗渠放大 2 倍，支渠续灌。",
            "渠道比降无定线时暂取 1/3000，标“待定”；典型斗、农渠断面按此暂定比降计算。",
        ],
    },
    "inputs": {
        **INPUT,
        "rainfall_month_sums_from_daily_mm": RAIN_MONTH_SUM,
        "evaporation_daily_allocation": E0_DAILY_INFO,
    },
    "early_rice": {
        "E0_total_growth_period_mm": EARLY_TOTAL_E0,
        "stages": [{
            "stage": s["stage"], "dates": s["dates"], "n_days": s["n_days"],
            "pct": s["pct"], "water_layer_mm": s["water_layer_mm"],
            "seepage_mm_d": s["seepage_mm_d"], "et_stage_mm": s["et_stage_mm"],
            "et_daily_mm": s["et_daily_mm"],
        } for s in EARLY_STAGES],
        "soak": {
            "start": dstr(EARLY_SOAK["start"]), "end": dstr(EARLY_SOAK["end"]),
            "T_days": EARLY_SOAK["T_days"], "quota_m3mu": EARLY_SOAK["quota_m3mu"],
            "quota_mm": EARLY_SOAK["quota_mm"],
            "note": "表2-9 早稻泡田 70~80 m³/亩，取 70；泡田期降雨不扣减定额",
        },
        "variants": EARLY_VARIANTS,
    },
    "cotton": {
        "ET_total_m3mu": COTTON_ET_TOTAL,
        "K_m3kg": 2.67, "Y_kgmu": 120.0,
        "n_porosity": 0.48, "theta_max": 0.88, "theta_min": 0.616,
        "W_initial_m3mu": 102.0,
        "stages": [{
            "stage": s["stage"], "dates": s["dates"], "n_days": s["n_days"],
            "pct": s["pct"], "groundwater_pct": s["groundwater_pct"], "H_m": s["H_m"],
            "et_stage_m3mu": s["et_stage_m3mu"], "et_daily_m3mu": s["et_daily_m3mu"],
            "groundwater_daily_m3mu": s["groundwater_daily_m3mu"],
            "Wmax_m3mu": s["Wmax_m3mu"], "Wmin_m3mu": s["Wmin_m3mu"],
        } for s in COTTON_STAGES],
        "effective_rainfall_events": EFF_RAIN_INFO,
        "variants": COTTON_VARIANTS,
    },
    "irrigation_rate": {
        "events_before": BASE_EVENTS,
        "events_after": BASE_EVENTS_AFTER,
        "corrections_applied": [
            {"crop": k[0], "orig_date": k[1], "shift_days": v[0], "T_new": v[1], "quota_mult": v[2]}
            for k, v in CORRECTIONS.items()
        ],
        "daily_before": {dstr(d): DAILY_BEFORE[d] for d in ALL_DAYS},
        "daily_after": {dstr(d): DAILY_AFTER[d] for d in ALL_DAYS},
        "daily_before_by_crop": {c: {dstr(d): DAILY_BEFORE_CROP[c][d] for d in ALL_DAYS} for c in CROPS},
        "daily_after_by_crop": {c: {dstr(d): DAILY_AFTER_CROP[c][d] for d in ALL_DAYS} for c in CROPS},
        "segments_before": SEGMENTS_BEFORE,
        "segments_after": SEGMENTS_AFTER,
        "metrics_before": METRICS_BEFORE,
        "metrics_after": METRICS_AFTER,
        "design_q": DESIGN_Q,
        "design_q_basis": "修正后逐日灌水率降序排列第 30 位（累积不少于 30 d 的最大灌水率），不取短暂高峰",
        "cumulative_table": CUMULATIVE_TABLE,
        "constraint_checks_after": CHECKS_AFTER,
        "sensitivity_unadjusted": SENSITIVITY_Q,
    },
    "canals": {
        "parameters": CH,
        "typical_branch_chain": {
            "A_nong_wanmu": A_nong, "A_dou_wanmu": A_dou,
            "Q_field_nong_net": Q_field_nong,
            "nong": {
                "Q_net": Q_nong_net, "sigma": P_NONG["sigma"], "L_km": P_NONG["L"],
                "Q_loss": P_NONG["Q_loss"], "Q_gross_design": P_NONG["Q_gross"],
                "eta_nong": P_NONG["eta"],
            },
            "dou": {
                "Q_net": Q_dou_net, "sigma": P_DOU["sigma"], "L_km": P_DOU["L"],
                "Q_loss": P_DOU["Q_loss"], "Q_gross_design": P_DOU["Q_gross"],
                "eta_dou": P_DOU["eta"],
            },
            "branch": {
                "Q_net": Q_zhi_net, "sigma": P_ZHI["sigma"], "L_km": P_ZHI["L"],
                "Q_loss": P_ZHI["Q_loss"], "Q_gross_design": P_ZHI["Q_gross"],
                "eta_branch": P_ZHI["eta"],
            },
            "eta_system_below_branch": ETA_SYSTEM_BELOW_BRANCH,
            "eta_comprehensive_below_branch": ETA_COMPREHENSIVE_BELOW_BRANCH,
            "eta_sub_for_other_branches": ETA_SUB,
            "Q_enlarged_branch_J125": P_ZHI["Q_gross"] * CH["J_branch"],
        },
        "branches": BRANCH_FLOWS,
        "total_branch_gross_m3s": sum(v["Q_gross_design"] for v in BRANCH_FLOWS.values()),
        "total_branch_gross_note": "四条支渠渠首毛流量之和，未含干渠输水损失；干渠布置未定，不得当作干渠设计流量",
        "sections": {"dou": SEC_DOU, "nong": SEC_NONG},
        "pending": ["干渠走向/分段长度/分水口（图4-51 或老师确认）", "干渠与支渠断面（需定线后比降）",
                    "取水建筑物设计标准与尺寸", "1:25000 布置图", "土方量（需地面线与定线）",
                    "轻砂壤土段范围", "其他三支斗农布置是否同三支"],
    },
}

os.makedirs(OUTDIR, exist_ok=True)
out_path = os.path.join(OUTDIR, "calculation.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)

# 控制台打印关键中间量
print("写入:", out_path)
print("早稻全期 E0 合计 (mm):", EARLY_TOTAL_E0)
for s in EARLY_STAGES:
    print(f"  {s['stage']}: ET阶段={s['et_stage_mm']:.6f} mm, ET日={s['et_daily_mm']:.6f} mm/d")
for k, v in EARLY_VARIANTS.items():
    print(f"早稻 {k}: {v['n_irrigations']} 次, 生育期定额={v['stage_quota_m3mu']:.6f}, 含泡田={v['total_quota_m3mu']:.6f} m³/亩, 排水={v['drainage_total_mm']:.6f} mm, 末水层={v['final_h_mm']:.6f} mm")
for k, v in COTTON_VARIANTS.items():
    print(f"棉花 {k}: {v['n_irrigations']} 次, 定额={v['total_quota_m3mu']:.6f} m³/亩, 排水={v['drainage_total_m3mu']:.6f}, 末W={v['W_final_m3mu']:.6f}")
print("修正前: peak=%.10f, q30=%.10f, ratio=%.6f" % (METRICS_BEFORE["peak"], METRICS_BEFORE["q30"], METRICS_BEFORE["peak_ratio_to_q30"]))
print("修正后: peak=%.10f, q30(设计)=%.10f, ratio=%.10f, min=%.10f (%.6f), short=%d, gaps=%s" % (
    METRICS_AFTER["peak"], DESIGN_Q, METRICS_AFTER["peak_ratio_to_q30"],
    METRICS_AFTER["min_nonzero"], METRICS_AFTER["min_ratio_to_q30"],
    METRICS_AFTER["short_stop_segments_lt5d"], METRICS_AFTER["zero_gaps_inner"]))
print("约束检查:", {k: v["pass"] for k, v in CHECKS_AFTER.items()})
print("三支链: Q农净=%.8f Q农毛=%.8f η农=%.8f | Q斗净=%.8f Q斗毛=%.8f η斗=%.8f | Q支净=%.8f Q支毛=%.8f η支=%.8f" % (
    Q_nong_net, P_NONG["Q_gross"], ETA_NONG, Q_dou_net, P_DOU["Q_gross"], ETA_DOU,
    Q_zhi_net, P_ZHI["Q_gross"], ETA_BRANCH))
print("η系(支以下)=%.8f, η综(支以下)=%.8f" % (ETA_SYSTEM_BELOW_BRANCH, ETA_COMPREHENSIVE_BELOW_BRANCH))
for k, v in BRANCH_FLOWS.items():
    print(f"  {k}: Q净={v['Q_net']:.8f}, σ={v['sigma']:.8f}, Q损={v['Q_loss']:.8f}, Q设(毛)={v['Q_gross_design']:.8f}, η支={v['eta_branch']:.8f}, Q加大={v['Q_enlarged_J125']:.8f}")
for sec in (SEC_DOU, SEC_NONG):
    print(f"{sec['name']}: b={sec['b']} h={sec['h']} A={sec['A']:.6f} R={sec['R']:.6f} v={sec['v']:.6f} Qcalc={sec['Q_calc']:.8f} err={sec['Q_error_pct']:.4f}% v_cd={sec['v_cd']:.6f} v_cs_lo={sec['v_cs_low_a13']:.6f} pass={sec['Q_error_pass'] and sec['velocity_pass']}")
