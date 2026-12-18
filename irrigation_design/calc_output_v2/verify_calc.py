"""独立复算与自检脚本：只从 calculation.json 读取输入、参数与结果，不手写任何结果数字。

用法：python3 verify_calc.py [calculation.json] [输出目录]
输出：控制台打印关键中间量与自检表；同时在输出目录写 self_check.md。
"""
import json, math, os, sys, calendar, csv
from datetime import date, timedelta

CALC_PATH = sys.argv[1] if len(sys.argv) > 1 else \
    "/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/irrigation_design/calc_output_v2/calculation.json"
OUTDIR = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(CALC_PATH)

with open(CALC_PATH, encoding="utf-8") as f:
    D = json.load(f)

# 导入 hydro-calc（与主算脚本相同搜索逻辑）
def load_canal_module():
    cands = [os.environ.get("HYDRO_CALC_DIR", ""), "/workspace/hydro-calc-44k5acg6/water_calc",
             os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "water_calc")),
             os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "water_calc"))]
    for c in cands:
        if c and os.path.isfile(os.path.join(c, "canal.py")):
            if c not in sys.path:
                sys.path.insert(0, c)
            import canal
            return canal
    raise FileNotFoundError("未找到 water_calc/canal.py")

CANAL = load_canal_module()
from canal import canal_params, branch_design_flow, trapezoid_geometry, manning_discharge

INP = D["inputs"]
IR = D["irrigation_rate"]
ER = D["early_rice"]
CO = D["cotton"]
CA = D["canals"]
CH = CA["parameters"]
TB = CA["typical_branch_chain"]
SEC = CA["sections"]

MM_TO_M3MU = D["meta"]["constants"]["MM_TO_M3MU"]
K_Q = D["meta"]["constants"]["K_Q"]
ALPHA_PLANT = D["meta"]["constants"]["alpha_plant"]
YEAR = D["meta"]["design_year"]
CROPS = ["早稻", "中稻", "双季晚稻", "棉花"]

rows_check = []
def chk(name, ok, detail=""):
    rows_check.append((name, "PASS" if ok else "FAIL", detail))
    return ok

def close(a, b, tol=1e-6):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))

def dstr(d): return d.isoformat()
def parse_date(s):
    dd, mm = s.split("/")
    return date(YEAR, int(mm), int(dd))
def date_range(a, b):
    out, cur = [], a
    while cur <= b:
        out.append(cur); cur += timedelta(days=1)
    return out

# ---------- 基础数据重建 ----------
RAIN = {}
for m_str, days in INP["rainfall_mm"].items():
    m = int(m_str); nd = calendar.monthrange(YEAR, m)[1]
    for d_str, v in days.items():
        if int(d_str) <= nd:
            RAIN[date(YEAR, m, int(d_str))] = float(v)
E0 = {}
for m_str, v in INP["evaporation_mm"].items():
    m = int(m_str); nd = calendar.monthrange(YEAR, m)[1]
    for d in range(1, nd + 1):
        E0[date(YEAR, m, d)] = float(v) / nd

# ---------- 早稻复算 ----------
ES = []
for s in INP["early_rice_stages"]:
    d1, d2 = s["dates"].split("-")
    days = date_range(parse_date(d1), parse_date(d2))
    ES.append({"stage": s["stage"], "days": days, "pct": float(s["modulus_pct"]) / 100,
               "wl": s["water_layer_mm"], "K": float(s["seepage_mm_d"])})
EARLY_DAYS = [d for s in ES for d in s["days"]]
E0_TOTAL = sum(E0[d] for d in EARLY_DAYS)
for s in ES:
    s["ETd"] = s["pct"] * E0_TOTAL / len(s["days"])

def sim_early(h0):
    events, rec = [], []
    h = h0
    for s in ES:
        natural = s["stage"] == "黄熟"
        if not natural:
            lo, up, mx = map(float, s["wl"].split("-"))
        for d in s["days"]:
            P = RAIN.get(d, 0.0); ET = s["ETd"]; K = s["K"]
            h_pre = h; h = h_pre + P - ET - K
            M = dr = 0.0
            if natural:
                if h < 0: h = 0.0
            else:
                if h > mx:
                    dr = h - mx; h = mx
                elif h < lo:
                    M = up - h; h = up
                    events.append({"date": dstr(d), "quota_mm": M, "quota_m3mu": M * MM_TO_M3MU})
            rec.append({"date": dstr(d), "h_prev": h_pre, "P": P, "ET": ET, "K": K, "M": M, "D": dr, "h": h})
    return events, rec

print("=" * 72)
print("独立复算与自检（读取:", CALC_PATH, ")")
print("=" * 72)
print(f"早稻全期 E0 = {E0_TOTAL:.10f} mm（存储值 {ER['E0_total_growth_period_mm']:.10f}）")
chk("早稻全期 E0 合计一致", close(E0_TOTAL, ER["E0_total_growth_period_mm"]))
for s in ES:
    print(f"  {s['stage']}: ET阶段={s['ETd']*len(s['days']):.6f} mm, ET日={s['ETd']:.6f} mm/d")
for h0, key in [(10.0, "h0_10"), (20.0, "h0_20")]:
    ev, rec = sim_early(h0)
    st = ER["variants"][key]
    ok_ev = len(ev) == len(st["events"]) and all(
        a["date"] == b["date"] and close(a["quota_mm"], b["quota_mm"])
        for a, b in zip(ev, st["events"]))
    chk(f"早稻 {key} 灌水事件复算一致", ok_ev, f"{len(ev)} 次")
    tot = 70.0 + sum(e["quota_m3mu"] for e in ev)
    chk(f"早稻 {key} 总定额复算一致", close(tot, st["total_quota_m3mu"]), f"{tot:.6f}")
    dr = sum(r["D"] for r in rec); fh = rec[-1]["h"]
    chk(f"早稻 {key} 排水/末水层复算一致",
        close(dr, st["drainage_total_mm"]) and close(fh, st["final_h_mm"]),
        f"排水={dr:.6f} mm, 末水层={fh:.6f} mm")
    balance = h0 + sum(r["P"] + r["M"] - r["ET"] - r["K"] - r["D"] for r in rec)
    chk(f"早稻 {key} 逐日平衡闭合", close(balance, fh), f"闭合值={balance:.6f} mm")
    print(f"早稻 {key}: {len(ev)} 次, 总定额={tot:.6f} m³/亩, 排水={dr:.6f} mm, 末水层={fh:.6f} mm")

# ---------- 棉花复算 ----------
CS = []
for s in INP["cotton_stages"]:
    if s["stage"] == "全生育期":
        continue
    d1, d2 = s["dates"].split("-")
    days = date_range(parse_date(d1), parse_date(d2))
    CS.append({"stage": s["stage"], "days": days, "pct": float(s["modulus_pct"]) / 100,
               "gw": float(s["groundwater_pct"]) / 100, "H": float(s["root_depth_m"])})
COTTON_ET = 2.67 * 120.0
for s in CS:
    s["ETd"] = s["pct"] * COTTON_ET / len(s["days"])
    s["Wmax"] = 667 * s["H"] * 0.48 * 0.88
    s["Wmin"] = 667 * s["H"] * 0.48 * 0.616

def eff_rain(alpha_mid):
    dates = sorted(d for d in RAIN if date(YEAR, 4, 1) <= d <= date(YEAR, 11, 30))
    runs, cur = [], []
    for d in dates:
        if RAIN[d] > 0: cur.append(d)
        else:
            if cur: runs.append(cur); cur = []
    if cur: runs.append(cur)
    pe = {}
    for run in runs:
        tot = sum(RAIN[d] for d in run)
        a = 0.0 if tot < 5 else ((0.9 if alpha_mid else 0.8) if tot <= 50 else (0.75 if alpha_mid else 0.70))
        pe[run[-1]] = a * tot * MM_TO_M3MU  # 存 m³/亩，与主算脚本一致
    return pe

def sim_cotton(theta, alpha_mid):
    pe = eff_rain(alpha_mid)
    W = 102.0; events, rec = [], []
    prevH = None
    for s in CS:
        if prevH is not None and s["H"] > prevH:
            WT = 667 * (s["H"] - prevH) * 0.48 * theta
            W += WT
            rec.append({"event": "W_T", "W_T": WT})
        prevH = s["H"]
        for d in s["days"]:
            P = pe.get(d, 0.0); ET = s["ETd"]; G = s["gw"] * ET
            W_pre = W; W = W_pre + P + G - ET
            M = dr = 0.0
            if W < s["Wmin"]:
                M = s["Wmax"] - W; W = s["Wmax"]
                events.append({"date": dstr(d), "quota_m3mu": M})
            elif W > s["Wmax"]:
                dr = W - s["Wmax"]; W = s["Wmax"]
            rec.append({"event": "daily", "Pe": P, "G": G, "ET": ET, "M": M, "D": dr, "W": W})
    return events, rec

for theta in (0.5, 0.8):
    for mid in (True, False):
        key = f"theta{int(theta*100)}_alpha_{'mid' if mid else 'low'}"
        ev, rec = sim_cotton(theta, mid)
        st = CO["variants"][key]
        ok_ev = len(ev) == len(st["events"]) and all(
            a["date"] == b["date"] and close(a["quota_m3mu"], b["quota_m3mu"])
            for a, b in zip(ev, st["events"]))
        chk(f"棉花 {key} 灌水事件复算一致", ok_ev, f"{len(ev)} 次")
        total = sum(e["quota_m3mu"] for e in ev)
        daily = [r for r in rec if r["event"] == "daily"]
        balance = 102.0 + sum(r["Pe"] + r["G"] + r["M"] - r["ET"] - r["D"] for r in daily) + \
                  sum(r["W_T"] for r in rec if r["event"] == "W_T")
        chk(f"棉花 {key} 定额与平衡闭合", close(total, st["total_quota_m3mu"]) and close(balance, daily[-1]["W"]),
            f"定额={total:.4f}, 末W={daily[-1]['W']:.4f}")
        print(f"棉花 {key}: {len(ev)} 次, 定额={total:.6f} m³/亩, 排水={sum(r['D'] for r in daily):.4f}, 末W={daily[-1]['W']:.4f}")

# ---------- 灌水率复算 ----------
ALL_DAYS = date_range(date(YEAR, 4, 1), date(YEAR, 11, 30))
def daily_from_events(events, after):
    q = {d: 0.0 for d in ALL_DAYS}
    for e in events:
        if after:
            start = date.fromisoformat(e["new_date"]); T = e["T_new"]; val = e["q_new"]
        else:
            start = date.fromisoformat(e["date"]); T = e["T"]; val = e["q"]
        for k in range(T):
            dd = start + timedelta(days=k)
            if dd in q: q[dd] += val
    return q

def segs(series):
    out, cur = [], None
    for d in ALL_DAYS:
        v = series[d]
        if cur is None or abs(v - cur[2]) > 1e-12:
            if cur: out.append(cur)
            cur = [d, d, v, 1]
        else:
            cur[1] = d; cur[3] += 1
    if cur: out.append(cur)
    return out

q_before = daily_from_events(IR["events_before"], False)
q_after = daily_from_events(IR["events_after"], True)
diff_b = max(abs(q_before[d] - IR["daily_before"][dstr(d)]) for d in ALL_DAYS)
diff_a = max(abs(q_after[d] - IR["daily_after"][dstr(d)]) for d in ALL_DAYS)
chk("修正前逐日灌水率与事件叠加一致", diff_b < 1e-9, f"max diff={diff_b:.3e}")
chk("修正后逐日灌水率与事件叠加一致", diff_a < 1e-9, f"max diff={diff_a:.3e}")

# 事件 q 复算
ok_q = all(close(K_Q * e["alpha"] * e["quota_m3mu"] / e["T"], e["q"]) for e in IR["events_before"])
ok_q2 = all(close(K_Q * e["alpha"] * e["quota_new_m3mu"] / e["T_new"], e["q_new"]) for e in IR["events_after"])
chk("修正前各事件 q 公式复算一致", ok_q)
chk("修正后各事件 q 公式复算一致", ok_q2)

vals = sorted(q_after[d] for d in ALL_DAYS)  # 升序
design_q = vals[-30]  # 降序第 30 位
chk("设计灌水率=修正后降序第30位", close(design_q, IR["design_q"]), f"{design_q:.10f}")

# 约束独立检查
ck = {}
# 1 同作物不重叠
viol = []
for c in CROPS:
    es = sorted([e for e in IR["events_after"] if e["crop"] == c], key=lambda e: e["new_date"])
    for i in range(len(es) - 1):
        end = date.fromisoformat(es[i]["new_date"]) + timedelta(days=es[i]["T_new"] - 1)
        if end >= date.fromisoformat(es[i + 1]["new_date"]):
            viol.append((c, es[i]["new_date"], es[i + 1]["new_date"]))
ck["同作物相邻两次不重叠"] = (len(viol) == 0, f"violations={len(viol)}")
# 2 不反向
viol = []
for c in CROPS:
    es = sorted([e for e in IR["events_after"] if e["crop"] == c], key=lambda e: e["new_date"])
    for i in range(len(es) - 1):
        if es[i]["shift_days"] * es[i + 1]["shift_days"] < 0:
            viol.append((c, es[i]["orig_date"], es[i]["shift_days"], es[i + 1]["orig_date"], es[i + 1]["shift_days"]))
ck["同作物不反向移动"] = (len(viol) == 0, f"violations={len(viol)}")
# 3 移动<=3
mx = max(abs(e["shift_days"]) for e in IR["events_after"])
ck["日期移动 ≤ 3 d"] = (mx <= 3, f"max={mx}")
# 4 T±20%
viol = [e for e in IR["events_after"] if not (0.8 * e["orig_T"] - 1e-9 <= e["T_new"] <= 1.2 * e["orig_T"] + 1e-9)]
ck["T 相对原定 ±20%"] = (len(viol) == 0, f"violations={len(viol)}")
# 5 定额±10%
mxq = max(abs(e["quota_mult"] - 1.0) for e in IR["events_after"])
ck["灌水定额调整 ≤ 10%"] = (mxq <= 0.10 + 1e-9, f"max={mxq*100:.2f}%")
# 6 peak <= 1.2 design
peak = max(q_after.values())
ck["峰值 ≤ 120% 设计"] = (peak <= 1.2 * design_q + 1e-12, f"peak={peak:.6f}, ratio={peak/design_q:.6f}")
# 7 min nonzero >= 0.3 design
nz = [q_after[d] for d in ALL_DAYS if q_after[d] > 0]
min_nz = min(nz)
ck["最小(非零) ≥ 30% 设计"] = (min_nz >= 0.3 * design_q - 1e-12, f"min={min_nz:.6f}, ratio={min_nz/design_q:.6f}")
# 8 短停水 <5d
active = [d for d in ALL_DAYS if q_after[d] > 0]
gaps, cur = [], 0
for d in date_range(active[0], active[-1]):
    if q_after[d] == 0: cur += 1
    else:
        if cur: gaps.append(cur); cur = 0
if cur: gaps.append(cur)
short = [g for g in gaps if g < 5]
ck["短停水段(<5d)为 0"] = (len(short) == 0, f"gaps={gaps}, short={len(short)}")

for k, (ok, detail) in ck.items():
    chk(k, ok, detail)

# 累积表复核
cum = []
for rank in [1, 5, 10, 15, 20, 25, 30, 35, 40, 50, 60, 80, 100]:
    v = vals[-rank]
    cum.append((rank, v, sum(1 for x in vals if x >= v)))
ok_cum = all(close(a[1], b["q_value"]) and a[2] == b["days_ge_value"]
             for a, b in zip(cum, IR["cumulative_table"]))
chk("设计灌水率累积表复算一致", ok_cum)

# ---------- 渠道复算 ----------
q = design_q
A_soil, m_soil = CH["A"], CH["m_exponent"]
eta_f = CH["eta_field"]
A_nong = CH["area_branch_typical_wanmu"] / (CH["n_dou_total"] * CH["n_nong_per_dou_total"])
Q_field_nong = q * A_nong * CH["rotation_factor_nong"]
Q_nong_net = Q_field_nong / eta_f
p_nong = canal_params(A_soil, m_soil, Q_nong_net, CH["L_nong_km"])
Q_dou_net = CH["n_nong_working_per_dou"] * p_nong["Q_gross"]
p_dou = canal_params(A_soil, m_soil, Q_dou_net, CH["L_dou_km"])
Q_zhi_net = CH["n_dou_working"] * p_dou["Q_gross"]
p_zhi = canal_params(A_soil, m_soil, Q_zhi_net, CH["L_branch_typical_km"])
eta_sys = p_zhi["eta"] * p_dou["eta"] * p_nong["eta"]
eta_comp = eta_f * eta_sys
ok_chain = (close(p_nong["Q_gross"], TB["nong"]["Q_gross_design"]) and
            close(p_dou["Q_gross"], TB["dou"]["Q_gross_design"]) and
            close(p_zhi["Q_gross"], TB["branch"]["Q_gross_design"]) and
            close(eta_sys, TB["eta_system_below_branch"]) and
            close(eta_comp, TB["eta_comprehensive_below_branch"]))
chk("三支斗/农/支流量与效率链复算一致", ok_chain)
print("\n三支逐级链：")
print(f"  Q田净(农)={Q_field_nong:.8f}, Q农净={Q_nong_net:.8f}, σ农={p_nong['sigma']:.8f}, Q农毛={p_nong['Q_gross']:.8f}, η农={p_nong['eta']:.8f}")
print(f"  Q斗净={Q_dou_net:.8f}, σ斗={p_dou['sigma']:.8f}, Q斗毛={p_dou['Q_gross']:.8f}, η斗={p_dou['eta']:.8f}")
print(f"  Q支净={Q_zhi_net:.8f}, σ支={p_zhi['sigma']:.8f}, Q支毛={p_zhi['Q_gross']:.8f}, η支={p_zhi['eta']:.8f}")
print(f"  η系(支以下)={eta_sys:.8f}, η综(支以下)={eta_comp:.8f}")

eta_sub = eta_f * p_nong["eta"] * p_dou["eta"]
ok_br = True
for name, info in INP["branch_canals"].items():
    p = branch_design_flow(A_soil, m_soil, q, info["area_wanmu"], info["length_km"], eta_sub)
    st = CA["branches"][name]
    ok_br = ok_br and close(p["Q_net"], st["Q_net"]) and close(p["Q_gross"], st["Q_gross_design"]) \
        and close(p["eta"], st["eta_branch"])
    print(f"  {name}: Q净={p['Q_net']:.8f}, Q损={p['Q_loss']:.8f}, Q设={p['Q_gross']:.8f}, η支={p['eta']:.8f}, Q加大={p['Q_gross']*CH['J_branch']:.8f}")
chk("四支渠设计流量复算一致", ok_br)
chk("四支渠首毛流量合计复算一致",
    close(sum(CA["branches"][k]["Q_gross_design"] for k in CA["branches"]), CA["total_branch_gross_m3s"]),
    f"合计={CA['total_branch_gross_m3s']:.6f} m³/s（未含干渠）")

# ---------- 断面复算 ----------
def verify_section(sec):
    b, h, m, n, S = sec["b"], sec["h"], sec["m"], sec["n"], sec["S"]
    g = trapezoid_geometry(b, h, m)
    C = (1.0 / n) * g["R"] ** (1.0 / 6.0)
    v = C * math.sqrt(g["R"] * S)
    Qc = g["A"] * v
    err = abs(Qc - sec["Q_design"]) / sec["Q_design"]
    v_cd = 0.4 * math.sqrt(sec["Q_design"])
    v_cs = 0.65 * g["R"] ** (1.0 / 3.0)
    ok = (close(g["A"], sec["A"]) and close(g["R"], sec["R"]) and close(v, sec["v"]) and
          close(Qc, sec["Q_calc"]) and close(err, sec["Q_error_pct"] / 100) and
          close(v_cd, sec["v_cd"]) and close(v_cs, sec["v_cs_low_a13"]) and
          err <= 0.05 and v_cd < v < v_cs)
    return ok, Qc, v, err, v_cd, v_cs

print("\n典型斗、农渠断面：")
for key in ["dou", "nong"]:
    sec = SEC[key]
    ok, Qc, v, err, v_cd, v_cs = verify_section(sec)
    chk(f"{sec['name']} 断面复算与流速/误差校核", ok,
        f"b={sec['b']}, h={sec['h']}, Qcalc={Qc:.6f}, err={err*100:.3f}%, v={v:.4f}, v_cd={v_cd:.4f}, v_cs_min={v_cs:.4f}")
    print(f"  {sec['name']}: b={sec['b']} m, h={sec['h']} m, A={sec['A']:.4f} m², R={sec['R']:.4f} m, "
          f"v={v:.4f} m/s, Qcalc={Qc:.6f} m³/s, err={err*100:.3f}%, v_cd={v_cd:.4f}, v_cs_min={v_cs:.4f}")

# ---------- CSV 核对 ----------
csv_path = os.path.join(OUTDIR, "chart_data.csv")
if os.path.isfile(csv_path):
    with open(csv_path, encoding="utf-8-sig") as f:
        r = list(csv.DictReader(f))
    daily_rows = [x for x in r if x["record_type"] == "daily"]
    ok_csv = len(daily_rows) == len(ALL_DAYS) and all(
        close(float(x["q_before"]), IR["daily_before"][x["date"]]) and
        close(float(x["q_after"]), IR["daily_after"][x["date"]]) for x in daily_rows)
    chk("chart_data.csv 逐日序列与 JSON 一致", ok_csv, f"{len(daily_rows)} 行")
else:
    chk("chart_data.csv 存在", False, "未找到")

# ---------- 输出自检表 ----------
print("\n" + "=" * 72)
print("自检表")
print("=" * 72)
md = ["# 王欣妍 灌区灌溉规划设计（组6）独立复算自检表", "",
      f"数据源：`{os.path.basename(CALC_PATH)}`；复算脚本：`verify_calc.py`（从 JSON 读取输入与结果，不手写数字）。", "",
      "| 检查项 | 结果 | 说明 |", "|---|---|---|"]
for name, status, detail in rows_check:
    print(f"  [{status}] {name}" + (f" — {detail}" if detail else ""))
    md.append(f"| {name} | {status} | {detail} |")
all_pass = all(s == "PASS" for _, s, _ in rows_check)
md += ["", f"**总检查项：{len(rows_check)}，通过 {sum(1 for _, s, _ in rows_check if s=='PASS')}，失败 {sum(1 for _, s, _ in rows_check if s!='PASS')}。**", ""]
if not all_pass:
    md.append("> 存在 FAIL 项，请检查 calculation.json 与脚本。")
md.append("")
md.append("关键中间量：")
md.append(f"- 早稻全期 E0 = {E0_TOTAL:.6f} mm；修正前峰值 = {max(q_before.values()):.6f}，修正后峰值 = {peak:.6f}，设计灌水率 = {design_q:.6f}。")
md.append(f"- 三支：Q农毛 = {p_nong['Q_gross']:.6f}，Q斗毛 = {p_dou['Q_gross']:.6f}，Q支毛 = {p_zhi['Q_gross']:.6f} m³/s；η系(支以下) = {eta_sys:.6f}，η综(支以下) = {eta_comp:.6f}。")
md.append(f"- 四支渠首毛流量合计（未含干渠）= {CA['total_branch_gross_m3s']:.6f} m³/s。")
md.append(f"- 斗渠断面 b={SEC['dou']['b']} m, h={SEC['dou']['h']} m, v={SEC['dou']['v']:.4f} m/s；农渠断面 b={SEC['nong']['b']} m, h={SEC['nong']['h']} m, v={SEC['nong']['v']:.4f} m/s。")
md.append("")
self_path = os.path.join(OUTDIR, "self_check.md")
with open(self_path, "w", encoding="utf-8") as f:
    f.write("\n".join(md))
print(f"\n自检表写入: {self_path}")
print("总体结论:", "ALL PASS" if all_pass else "HAS FAILURES")
sys.exit(0 if all_pass else 1)
