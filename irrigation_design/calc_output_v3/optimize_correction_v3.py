#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3 灌水率修正方案复核与“仅前移”不可行性验证。

只读 calculation.json（不 import calc_irrigation.py），独立完成：
  1) 由 events_after 重算每次 q = 0.11574·α·m/T、逐日叠加、峰值/q30/最小非零/停水段；
  2) 逐条复核 v3 硬约束（T 任务书区间且 ±20%、移动≤3 d、定额±10%、
     同作物不重叠/不反向、停水段≥5 d、峰值≤1.15×q设、最小≥0.35×q设、以前移为主）；
  3) 对 5 月 108.5 方案做同样复核；
  4) “仅前移”试算证据：
       a. 枚举晚稻泡田(7/19)与中稻(7/22)所有允许的仅前移日期/T，证明最小重叠峰值 0.983796；
       b. 核对强制仅前移最好解 0.668403 / 最小 0.163775 不满足 v3 目标。

用法：python3 optimize_correction_v3.py [calculation.json]
"""
import json
import math
import os
import sys
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
CALC_PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "calculation.json")
with open(CALC_PATH, encoding="utf-8") as f:
    D = json.load(f)

IR = D["irrigation_rate"]
K_Q = 10000.0 / 86400.0
DQ = IR["design_q"]
PEAK_MAX = 1.15 * DQ
MIN_MIN = 0.35 * DQ
TOL = 1e-9

FAILS = []


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -> {detail}" if detail else ""))
    if not ok:
        FAILS.append(name)


def d(s):
    return date.fromisoformat(s)


def task_range(crop, kind):
    if kind == "泡田":
        if crop == "双季晚稻":
            return 5, 7
        return 8, 12
    if crop == "棉花":
        return 5, 10
    return 3, 5


def allowed_T(crop, kind, orig_T):
    lo, hi = task_range(crop, kind)
    pm_lo = math.ceil(0.8 * orig_T - 1e-9)
    pm_hi = math.floor(1.2 * orig_T + 1e-9)
    return max(lo, pm_lo), min(hi, pm_hi)


def event_q(alpha, quota, T):
    return K_Q * alpha * quota / T


def build_daily(events):
    """把修正后事件叠加成逐日灌水率（同作物同一天不重复计，按任务书事件日期起算 T 天）。"""
    daily = {}
    for e in events:
        start = d(e["new_date"])
        for i in range(e["T_new"]):
            ds = (start + timedelta(days=i)).isoformat()
            daily[ds] = daily.get(ds, 0.0) + e["q_new"]
    # 补齐 4/1—10/31 的全零日
    cur, end = date(1972, 4, 1), date(1972, 10, 31)
    while cur <= end:
        daily.setdefault(cur.isoformat(), 0.0)
        cur += timedelta(days=1)
    return dict(sorted(daily.items()))


def metrics(daily):
    vals = [v for v in daily.values() if v > TOL]
    desc = sorted(vals, reverse=True)
    active = [k for k, v in daily.items() if v > TOL]
    gaps = []
    cur = None
    dd = d(active[0])
    while dd <= d(active[-1]):
        if daily[dd.isoformat()] <= TOL:
            if cur is None:
                cur = dd
        else:
            if cur is not None:
                gaps.append((dd - cur).days)
                cur = None
        dd += timedelta(days=1)
    if cur is not None:
        gaps.append((d(active[-1]) - cur).days + 1)
    return {
        "peak": max(vals),
        "q30": desc[29] if len(desc) >= 30 else 0.0,
        "min_nonzero": min(vals),
        "gaps": gaps,
    }


def audit(tag, events):
    print(f"\n=== {tag}：{len(events)} 次事件 ===")
    ok = True
    fwd_ev = fwd_days = bwd_ev = bwd_days = 0
    max_shift = 0
    max_qdev = 0.0
    t_viol = []
    for e in events:
        shift = e["shift_days"]
        new_d = d(e["orig_date"]) + timedelta(days=shift)
        if new_d.isoformat() != e["new_date"]:
            ok = False
        if abs(shift) > 3:
            ok = False
        max_shift = max(max_shift, abs(shift))
        if shift < 0:
            fwd_ev += 1
            fwd_days += -shift
        elif shift > 0:
            bwd_ev += 1
            bwd_days += shift
        mult = e["quota_mult"]
        max_qdev = max(max_qdev, abs(mult - 1.0))
        if abs(mult - 1.0) > 0.1 + TOL:
            ok = False
        lo, hi = allowed_T(e["crop"], e["kind"], e["orig_T"])
        if not (lo <= e["T_new"] <= hi):
            t_viol.append((e["event_id"], e["crop"], e["kind"], e["orig_T"], e["T_new"], lo, hi))
            ok = False
        if abs(e["quota_new_m3mu"] - e["orig_quota_m3mu"] * mult) > 1e-6:
            ok = False
        q_re = event_q(e["alpha"], e["quota_new_m3mu"], e["T_new"])
        if abs(q_re - e["q_new"]) > 1e-12:
            ok = False

    # 同作物顺序：不重叠、不反向
    by_crop = {}
    for e in events:
        by_crop.setdefault(e["crop"], []).append(e)
    overlap = 0
    reverse = 0
    for crop, es in by_crop.items():
        es = sorted(es, key=lambda x: x["new_date"])
        for a, b in zip(es, es[1:]):
            if d(a["new_date"]) + timedelta(days=a["T_new"] - 1) >= d(b["new_date"]):
                overlap += 1
            if a["shift_days"] * b["shift_days"] < 0:
                reverse += 1

    daily = build_daily(events)
    m = metrics(daily)
    peak_ratio = m["peak"] / DQ
    min_ratio = m["min_nonzero"] / DQ
    short_gaps = [g for g in m["gaps"] if g < 5]

    check(f"{tag}：日期/移动/T/定额重算与 JSON 一致", ok, f"max_shift={max_shift} d, max|Δm/m|={max_qdev*100:.2f}%, T 违规 {len(t_viol)}")
    check(f"{tag}：同作物不重叠、不反向", overlap == 0 and reverse == 0, f"overlap={overlap}, reverse={reverse}")
    check(f"{tag}：T 全部落在任务书区间且满足 ±20%", len(t_viol) == 0, str(t_viol))
    check(f"{tag}：停水段全部 ≥5 d", len(short_gaps) == 0, f"gaps={m['gaps']}")
    check(f"{tag}：峰值 ≤1.15×q设", m["peak"] <= PEAK_MAX + TOL, f"peak={m['peak']:.6f} = {peak_ratio:.4f}×q设 (上限 {PEAK_MAX:.5f})")
    check(f"{tag}：最小非零 ≥0.35×q设", m["min_nonzero"] >= MIN_MIN - TOL, f"min={m['min_nonzero']:.6f} = {min_ratio:.4f}×q设 (下限 {MIN_MIN:.5f})")
    check(f"{tag}：以前移为主（次数与天数均多于后移）", fwd_ev > bwd_ev and fwd_days > bwd_days,
          f"前移 {fwd_ev} 次/{fwd_days} d，后移 {bwd_ev} 次/{bwd_days} d")
    check(f"{tag}：第 30 位 ≥ q设", m["q30"] >= DQ - TOL, f"q30={m['q30']:.6f} ≥ {DQ}")
    # 与 JSON 记录对拍
    ja = IR["metrics_after"] if tag.startswith("主") else IR["may108"]["metrics_after"]
    same = (abs(m["peak"] - ja["peak"]) < 1e-9 and abs(m["q30"] - ja["q30"]) < 1e-9
            and abs(m["min_nonzero"] - ja["min_nonzero"]) < 1e-9 and m["gaps"] == ja["inner_zero_gaps_days"])
    check(f"{tag}：与 JSON 的峰值/q30/最小/停水段对拍", same,
          f"peak={m['peak']:.6f}, q30={m['q30']:.6f}, min={m['min_nonzero']:.6f}, gaps={m['gaps']}")
    return m


M_MAIN = audit("主方案（5 月 198.5）", IR["events_after"])
M_ALT = audit("5 月 108.5 方案", IR["may108"]["events_after"])

# ============ “仅前移”不可行性验证 ============
print("\n=== “仅前移”试算证据 ===")
late = next(e for e in IR["events_before"] if e["crop"] == "双季晚稻" and e["kind"] == "泡田")
mid = next(e for e in IR["events_before"] if e["crop"] == "中稻" and e["date"] == "1972-07-22")
print(f"  晚稻泡田原定 {late['date']}，q={late['q']:.6f}（T={late['T']}, 70 m³/亩）；"
      f"中稻原定 {mid['date']}，q={mid['q']:.6f}（T={mid['T']}, 30 m³/亩）")

# 枚举两者所有允许的“仅前移”排法（shift ≤ 0，T 满足任务书区间 ∩ ±20%）
best_overlap_peak = None
best_combo = None
min_ov7, max_ov7 = 99, 0
n_combo7 = 0
for shift_a in range(0, 4):          # 0, -1, -2, -3
    da = d(late["date"]) - timedelta(days=shift_a)
    lo_a, hi_a = allowed_T(late["crop"], late["kind"], late["T"])
    for Ta in range(lo_a, hi_a + 1):
        qa = event_q(late["alpha"], late["quota_m3mu"], Ta)
        for shift_b in range(0, 4):
            db = d(mid["date"]) - timedelta(days=shift_b)
            lo_b, hi_b = allowed_T(mid["crop"], mid["kind"], mid["T"])
            for Tb in range(lo_b, hi_b + 1):
                qb = event_q(mid["alpha"], mid["quota_m3mu"], Tb)
                ov = 0
                cur = da
                while cur <= da + timedelta(days=Ta - 1):
                    if db <= cur <= db + timedelta(days=Tb - 1):
                        ov += 1
                    cur += timedelta(days=1)
                if Ta == 7:      # 保持晚稻泡田 T=7、70 m³/亩的分支
                    n_combo7 += 1
                    min_ov7 = min(min_ov7, ov)
                    max_ov7 = max(max_ov7, ov)
                    if ov > 0:
                        pk = qa + qb
                        if best_overlap_peak is None or pk < best_overlap_peak - 1e-12 or (
                                abs(pk - best_overlap_peak) < 1e-12 and ov < best_combo[0]):
                            best_overlap_peak = pk
                            best_combo = (ov, da, Ta, qa, db, Tb, qb)

print(f"  分支 A（晚稻泡田 T=7、70 m³/亩）：枚举 {n_combo7} 种仅前移组合，重叠天数 {min_ov7}~{max_ov7} d"
      f"（全部重叠：{min_ov7 >= 1}），重叠日峰值 = {best_overlap_peak:.6f}")
print(f"    最小重叠示例：晚稻泡田 {best_combo[1]} T={best_combo[2]} (q={best_combo[3]:.6f}) 与 中稻 "
      f"{best_combo[4]} T={best_combo[5]} (q={best_combo[6]:.6f}) 重叠 {best_combo[0]} d")
check("仅前移分支 A：晚稻泡田 T=7 与中稻 7/22 必重叠（至少 1 d），重叠峰值 > 1.15×q设",
      min_ov7 >= 1 and best_overlap_peak is not None and best_overlap_peak > PEAK_MAX + 1e-9,
      f"重叠 {min_ov7}~{max_ov7} d，峰值 {best_overlap_peak:.6f} > {PEAK_MAX:.5f}")

# 分支 B：晚稻泡田压到 T=6（允许的最短），即使定额降到 -10%（63 m³/亩）以避开重叠
q_late_T6_min = event_q(late["alpha"], late["quota_m3mu"] * 0.9, 6)
print(f"  分支 B（晚稻泡田 T=6、定额下限 63 m³/亩）：q = {q_late_T6_min:.6f}")
check("仅前移分支 B：晚稻泡田 T=6 即使定额 -10%，其 q 仍 > 1.15×q设",
      q_late_T6_min > PEAK_MAX + 1e-9, f"{q_late_T6_min:.6f} > {PEAK_MAX:.5f}（超 {q_late_T6_min - PEAK_MAX:+.6f}）")

ft = IR["forward_only_trial"]["forced_forward_only_best"]
print(f"  强制仅前移最好解（JSON 记录）：peak={ft['peak']:.6f}, min={ft['min_nonzero']:.6f}, "
      f"q30={ft['q30']:.6f}；依据：{ft['peak_basis']}；{ft['min_basis']}")
check("仅前移最好解仍不满足 v3 目标（峰值≤1.15×q设 且 最小≥0.35×q设）",
      not (ft["peak"] <= PEAK_MAX + TOL and ft["min_nonzero"] >= MIN_MIN - TOL),
      f"峰值超限 {ft['peak'] - PEAK_MAX:+.6f}，最小差 {ft['min_nonzero'] - MIN_MIN:+.6f}")

print("\n汇总：" + ("全部通过" if not FAILS else f"FAIL {len(FAILS)} 项：{FAILS}"))
sys.exit(0 if not FAILS else 1)
