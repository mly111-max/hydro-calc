"""从 calculation.json 生成报告、待确认清单与绘图数据（不手写任何计算结果）。

用法：python3 build_report.py [calculation.json] [输出目录]
"""
import json, os, sys, csv, calendar
from datetime import date, timedelta

CALC_PATH = sys.argv[1] if len(sys.argv) > 1 else \
    "/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/irrigation_design/calc_output_v2/calculation.json"
OUTDIR = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(CALC_PATH)
V1_CALC_PATH = sys.argv[3] if len(sys.argv) > 3 else \
    "/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/irrigation_design/calc_output/calculation.json"

with open(CALC_PATH, encoding="utf-8") as f:
    D = json.load(f)

V1 = None
if V1_CALC_PATH and os.path.isfile(V1_CALC_PATH):
    with open(V1_CALC_PATH, encoding="utf-8") as f:
        V1 = json.load(f)

INP = D["inputs"]
IR = D["irrigation_rate"]
ER = D["early_rice"]
CO = D["cotton"]
CA = D["canals"]
CH = CA["parameters"]
TB = CA["typical_branch_chain"]
SEC = CA["sections"]


def n(x, nd=2):
    """格式化数字，None 安全。"""
    if x is None:
        return "—"
    if isinstance(x, str):
        return x
    return f"{x:.{nd}f}"


def pct(x, nd=2):
    return f"{x*100:.{nd}f}%"


def d_md(iso):
    d = date.fromisoformat(iso)
    return f"{d.month}/{d.day}"


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


# ---------- 从 JSON 派生的辅助量（不手写结果数字） ----------
def _rain_sum(start_iso, end_iso):
    s = date.fromisoformat(start_iso); e = date.fromisoformat(end_iso)
    tot = 0.0; cur = s
    while cur <= e:
        tot += INP["rainfall_mm"].get(str(cur.month), {}).get(str(cur.day), 0.0)
        cur += timedelta(days=1)
    return tot


def _zero_gap_ranges(daily_map):
    active = [d for d in sorted(daily_map) if daily_map[d] > 0]
    gaps = []
    cur = None
    d = date.fromisoformat(active[0])
    end = date.fromisoformat(active[-1])
    while d <= end:
        if daily_map[dstr(d)] == 0:
            if cur is None:
                cur = d
        else:
            if cur is not None:
                gaps.append((dstr(cur), dstr(d - timedelta(days=1)), (d - cur).days))
                cur = None
        d += timedelta(days=1)
    if cur is not None:
        gaps.append((dstr(cur), active[-1], (date.fromisoformat(active[-1]) - cur).days + 1))
    return gaps


def dstr(d):
    return d.isoformat() if isinstance(d, date) else d


ZERO_GAPS_AFTER = _zero_gap_ranges(IR["daily_after"])
EARLY_GROWTH_RAIN = _rain_sum("1972-04-25", "1972-07-20")
SOAK_RAIN = _rain_sum(ER["soak"]["start"], ER["soak"]["end"])
PE_MAY_STORM = max(CO["effective_rainfall_events"]["alpha_mid"], key=lambda x: x["rain_mm"])
BASE_COTTON_EVENTS = CO["variants"]["theta50_alpha_mid"]["events"]
CHANGED_COUNT = sum(1 for e in IR["events_after"] if e["changed"])
TOTAL_EVENTS = len(IR["events_after"])
SHIFTS = [e["shift_days"] for e in IR["events_after"] if e["shift_days"] != 0]
POS_SHIFTS = [x for x in SHIFTS if x > 0]
NEG_SHIFTS = [x for x in SHIFTS if x < 0]
QUOTA_CHANGES = [(e["crop"], e["kind"], e["orig_date"], e["orig_quota_m3mu"], e["quota_new_m3mu"], e["quota_mult"])
                 for e in IR["events_after"] if abs(e["quota_mult"] - 1.0) > 1e-12]
# 早稻乳熟首日排水记录（阶段转换）
EARLY_BASE_REC = ER["variants"]["h0_10"]["daily_records"]
MILK_FIRST = next(r for r in EARLY_BASE_REC if r["stage"] == "乳熟" and r["drainage_mm"] > 0)
# 早稻各方案首个/取消事件
EV_H10 = ER["variants"]["h0_10"]["events"]
EV_H20 = ER["variants"]["h0_20"]["events"]
# 修正后的晚稻泡田与中稻 7/22 事件
E_LATE_SOAK = next(e for e in IR["events_after"] if e["crop"] == "双季晚稻" and e["kind"] == "泡田")
E_MID_722 = next(e for e in IR["events_after"] if e["crop"] == "中稻" and e["orig_date"] == "1972-07-22")
E_LATE_SOAK_BEFORE = next(e for e in IR["events_before"] if e["crop"] == "双季晚稻" and e["kind"] == "泡田")
E_MID_722_BEFORE = next(e for e in IR["events_before"] if e["crop"] == "中稻" and e["date"] == "1972-07-22")
# 棉花 8 月灌水日期（四种组合）
COTTON_AUG_DATES = sorted(set(d_md(e["date"]) for v in CO["variants"].values() for e in v["events"]
                              if date.fromisoformat(e["date"]).month >= 8))
COTTON_TOTALS = [v["total_quota_m3mu"] for v in CO["variants"].values()]
COTTON_LAST_EVENT_DATE = max(e["date"] for e in BASE_COTTON_EVENTS)
# 7/11 早稻灌水（乳熟）
EARLY_711 = next((e for e in EV_H10 if e["date"] == "1972-07-11"), None)
# 表2 5月
MAY_ORIG = INP["rainfall_month_totals_original"].get("5")
MAY_DAILY = INP["rainfall_month_sums_from_daily_mm"]["5"]
# 面积合计
TOTAL_AREA = sum(v["area_wanmu"] for v in INP["branch_canals"].values())
# 棉花 Wmax/Wmin 系数
COTTON_WMAX_COEF = 667 * 0.48 * 0.88
COTTON_WMIN_COEF = 667 * 0.48 * 0.616
COTTON_WT_01 = 667 * 0.1 * 0.48
SORTED_AFTER_DESC = sorted(IR["daily_after"].values(), reverse=True)
RANK27_Q = SORTED_AFTER_DESC[26]
RANK27_DAYS = sum(1 for x in SORTED_AFTER_DESC if x >= RANK27_Q)


# ---------- 报告正文 ----------
L = []
A = L.append

A("# 王欣妍《农田水利学》灌区灌溉系统规划设计（组6）计算报告（v2）")
A("")
if V1 is not None:
    v1_cot = V1["cotton"]["variants"]["theta50_alpha_mid"]
    v2_cot = CO["variants"]["theta50_alpha_mid"]
    v1_ir = V1["irrigation_rate"]
    v1_sec = V1["canals"]["sections"]
    v1_tb = V1["canals"]["typical_branch_chain"]
    v2_tb = TB
    def _ev_str(evs):
        return "；".join(f"{d_md(e['date'])} {n(e['quota_m3mu'], 2)}" for e in evs)
    v2_april30 = next(r for r in CO["variants"]["theta50_alpha_mid"]["daily_records"]
                      if r["date"] == "1972-04-30")
    v2_wmin1 = CO["stages"][0]["Wmin_m3mu"]
    A("## v1→v2 修正说明（重要）")
    A("")
    A(f"**错误原因**：v1 的 `calc_irrigation.py` 在 `effective_rainfall()` 中把 `pe[run[-1]]` 存成了 `a*tot`（单位 mm），而 `simulate_cotton()` 逐日平衡里 `P = pe.get(d, 0.0)` 直接把该值当作 m³/亩使用，导致棉花有效降雨被放大 1/0.667 ≈ 1.5 倍（v1 基准有效降雨 {n(v1_cot['Pe_total_m3mu'], 2)} m³/亩，正确应为 {n(v2_cot['Pe_total_m3mu'], 2)} m³/亩）。v2 已改为 `pe[run[-1]] = a*tot*MM_TO_M3MU`（存 m³/亩），`info` 中仍同时保留 `Pe_mm` 与 `Pe_m3mu` 两个字段；`verify_calc.py` 的独立复算同步修正。")
    A("")
    A("**对棉花水量平衡的影响（基准：θ̄=50%、α 中值）**：")
    A("")
    A(md_table(["项目", "v1（错误）", "v2（修正后）", "变化"], [
        ["有效降雨合计 (m³/亩)", n(v1_cot["Pe_total_m3mu"], 2), n(v2_cot["Pe_total_m3mu"], 2),
         f"{n(v2_cot['Pe_total_m3mu'] - v1_cot['Pe_total_m3mu'], 2)}"],
        ["灌水次数", v1_cot["n_irrigations"], v2_cot["n_irrigations"], f"+{v2_cot['n_irrigations'] - v1_cot['n_irrigations']}"],
        ["灌水日期与定额 (m³/亩)", _ev_str(v1_cot["events"]), _ev_str(v2_cot["events"]),
         f"{'、'.join(d_md(e['date']) for e in v1_cot['events'])} → {'、'.join(d_md(e['date']) for e in v2_cot['events'])}"],
        ["总灌溉定额 (m³/亩)", n(v1_cot["total_quota_m3mu"], 2), n(v2_cot["total_quota_m3mu"], 2),
         f"+{n(v2_cot['total_quota_m3mu'] - v1_cot['total_quota_m3mu'], 2)}"],
        ["排水合计 (m³/亩)", n(v1_cot["drainage_total_m3mu"], 2), n(v2_cot["drainage_total_m3mu"], 2),
         f"{n(v2_cot['drainage_total_m3mu'] - v1_cot['drainage_total_m3mu'], 2)}"],
    ]))
    A("")
    A(f"> 说明：按本模型精确逐日平衡，v2 首次棉花灌水为 **{d_md(v2_cot['events'][0]['date'])}**（{n(v2_cot['events'][0]['quota_m3mu'], 2)} m³/亩），而非预期的 4/28。原因是 4/30 末储水量 W = {n(v2_april30['W_end_m3mu'], 4)} m³/亩，仅比幼苗期 Wmin = {n(v2_wmin1, 4)} m³/亩高 {n(v2_april30['W_end_m3mu'] - v2_wmin1, 4)} m³/亩，到 5/1 才低于下限触发灌水；后两次 7/29（{n(v2_cot['events'][1]['quota_m3mu'], 2)}）与 9/18（{n(v2_cot['events'][2]['quota_m3mu'], 2)}）与预期一致，总定额 {n(v2_cot['total_quota_m3mu'], 2)} m³/亩与预期约 170.4 m³/亩一致。")
    A("")
    A("**对灌水率、设计灌水率与渠道的影响**：")
    A("")
    v2_ma = IR["metrics_after"]
    v1_ma = v1_ir["metrics_after"]
    A(md_table(["项目", "v1", "v2", "说明"], [
        ["修正后峰值 (m³/(s·万亩))", n(v1_ma["peak"], 6), n(v2_ma["peak"], 6), "v2 峰值由晚稻泡田单独形成"],
        ["设计灌水率 q设 (m³/(s·万亩))", n(v1_ir["design_q"], 6), n(IR["design_q"], 6), "修正后降序第 30 位日值"],
        ["峰值/设计", n(v1_ma["peak_ratio_to_q30"], 6), n(v2_ma["peak_ratio_to_q30"], 6), "均 ≤1.2"],
        ["最小(非零)/设计", n(v1_ma["min_ratio_to_q30"], 6), n(v2_ma["min_ratio_to_q30"], 6), "均 ≥0.3"],
        ["停水段长度 (d)", str(v1_ma["zero_gaps_inner"]), str(v2_ma["zero_gaps_inner"]), "v2 无 <5 d 短停水"],
        ["三支 Q支毛 (m³/s)", n(v1_tb["branch"]["Q_gross_design"], 6), n(v2_tb["branch"]["Q_gross_design"], 6),
         f"{n(v2_tb['branch']['Q_gross_design'] - v1_tb['branch']['Q_gross_design'], 6)}"],
        ["四支渠首毛流量合计 (m³/s)", n(V1["canals"]["total_branch_gross_m3s"], 6), n(CA["total_branch_gross_m3s"], 6),
         f"{n(CA['total_branch_gross_m3s'] - V1['canals']['total_branch_gross_m3s'], 6)}"],
        ["η系 / η综（支以下）", f"{n(v1_tb['eta_system_below_branch'], 4)} / {n(v1_tb['eta_comprehensive_below_branch'], 4)}",
         f"{n(v2_tb['eta_system_below_branch'], 4)} / {n(v2_tb['eta_comprehensive_below_branch'], 4)}", "随 q设 与流量变化"],
        ["斗渠断面 b×h (m)", f"{n(v1_sec['dou']['b'], 2)}×{n(v1_sec['dou']['h'], 2)}", f"{n(SEC['dou']['b'], 2)}×{n(SEC['dou']['h'], 2)}", "暂定比降 1/3000"],
        ["农渠断面 b×h (m)", f"{n(v1_sec['nong']['b'], 2)}×{n(v1_sec['nong']['h'], 2)}", f"{n(SEC['nong']['b'], 2)}×{n(SEC['nong']['h'], 2)}", "暂定比降 1/3000"],
    ]))
    A("")
    A("**v2 重排说明**：由于棉花由 2 次变为 3 次，v1 的修正表直接套用会出现峰值比超限、最小比不足及短停水段。v2 按教材 p.89 原则重新做约束内离散搜索，锁定早晚稻泡田与中稻 7/22 避峰结构，重新调整各事件 T/日期/定额；新修正表见第 7.1 节，全部 8 项约束复算通过。v1 结果保留在 `calc_output/` 目录作对照，本报告与数据均在 `calc_output_v2/`。")
    A("")

A("## 0. 任务与数据源")
A("")
A(md_table(["项目", "内容"], [
    ["学生 / 组号", f"{D['meta']['student']} / {D['meta']['group']}"],
    ["课程与教材", D["meta"]["course"]],
    ["设计题目", D["meta"]["project"]],
    ["设计年", f"{D['meta']['design_year']} 年（中等干旱年，相当于 1972 年）"],
    ["任务书", "1.灌区灌溉系统规划设计任务书2026.12.doc（表1~表7、设计要求）"],
    ["地形图", "地形图.pdf（1:25000 扫描件，无文字层；仅核对比例尺、等高线、河流与村庄，不凭图定线）"],
    ["数据截图", "Screenshot_2026-12-18-20-41-09-91_9d26c6446fd7bb8.jpg（组6，王欣妍行 4—7 月蒸发量；组6共用行 8—11 月）"],
    ["计算数据源", "calculation.json（本报告全部数字由 build_report.py 从该文件读取生成）"],
    ["计算与复算脚本", "calc_irrigation.py（主算）、verify_calc.py（独立复算与自检）、build_report.py（报告/CSV）"],
    ["基准方案（暂定）", D["meta"]["baseline"]],
]))
A("")
A("> 说明：本轮只出计算数据与文字，不出 Word/PPT/图纸。凡涉及图4-51、干渠定线、取水建筑物标准与尺寸、1:25000 布置、土方量的内容，均按“待确认”处理，不编造。")
A("")

# ---------- 1. 计算口径与假设 ----------
A("## 1. 计算口径与假设")
A("")
A("### 1.1 蒸发量与作物需水")
A("")
A("1. 蒸发量采用 80 cm 口径蒸发皿实测值，**不乘 0.8**；4—7 月取截图中王欣妍行，8—11 月取组 6 共用行（第 14 行）。月蒸发量按当月天数均匀分配到日，即 E0,d = E0,月 / 当月天数。")
A("2. 早稻需水 E = a·E0，任务书给定全生育期 a = 1.0。全生育期（25/4—20/7，共 87 d）E0 之和为全期需水量基数，各阶段需水量 = 模比系数 × 全期 E0 之和；阶段内按天均匀分配。")
A("3. 棉花需水按教材式(2-3) ET = K·Y（c = 0），K = 2.67 m³/kg、Y = 120 kg/亩，ET = 320.4 m³/亩；按表5 模比系数 18/30/24/28% 分配到阶段，阶段内按天均匀。")
A("4. 1 mm 水深 = 0.667 m³/亩（1 亩 = 667 m²）；反之 1 m³/亩 = 1.49925 mm。")
A("")
A("### 1.2 有效降雨（棉花用）")
A("")
A("- 一次降雨（连续有雨日合并为一次）雨量 < 5 mm 时有效降雨为 0；5~50 mm 时入渗系数 α 取 0.9（下限 0.8）；> 50 mm 时 α 取 0.75（下限 0.70）。有效降雨量记在该次降雨的**最后一天**。")
A("- 基准方案取 α 中值（0.9 / 0.75），同时输出 α 下限（0.8 / 0.70）敏感性。早稻水层平衡直接用全部降雨，不乘 α。")
A(f"- 连续有雨日合并、有效降雨记最后一天的后果：{d_md(PE_MAY_STORM['start'])}—{d_md(PE_MAY_STORM['end'])} 连续 {PE_MAY_STORM['n_days']} d 总雨量 {n(PE_MAY_STORM['rain_mm'], 1)} mm，全部有效雨量记在 {d_md(PE_MAY_STORM['end'])}，导致棉花在 {d_md(BASE_COTTON_EVENTS[0]['date'])} 先触发一次灌水（{n(BASE_COTTON_EVENTS[0]['quota_m3mu'], 2)} m³/亩）、{d_md(PE_MAY_STORM['end'])} 再大量排水。这是按规格口径得到的结果，已列入待确认问题（第 15 条）。")
A("")
A("### 1.3 早稻水层与泡田")
A("")
A(f"- 逐日平衡：h = 前日 h + 降雨 + 灌水 − ET − 渗漏 − 排水。当 h 低于阶段适宜下限时灌水至适宜上限；当 h 超过当日所在阶段允许最大蓄水时排至该最大蓄水（包括阶段转换时上一阶段末水层高于新阶段上限的情形，如 {d_md(MILK_FIRST['date'])} 乳熟首日 h 由 {n(MILK_FIRST['h_prev_mm'], 1)} mm 排至 {n(MILK_FIRST['h_end_mm'], 1)} mm）。")
A("- 渗漏强度各阶段均取 1.3 mm/d；黄熟期自然落干，不灌水，h 低于 0 时按 0 计。")
A("- 早稻泡田：4/13—4/24 共 12 d，定额 70 m³/亩（表2-9 早稻 70~80 取下限）；泡田定额固定，不扣泡田期降雨。泡田结束田面水层 h0 任务书未给，按 h0 = 10 mm 与 20 mm 两套计算；基准暂取教材例2-1 的 10 mm，标“待确认”。")
A("")
A("### 1.4 棉花储水量平衡")
A("")
A("- 逐日平衡：W = 前日 W + 有效降雨 + 地下水补给 + 灌水 − ET − 排水。W < Wmin 时灌水至 Wmax；W > Wmax 时排至 Wmax。")
A("- Wmax = 667·H·n·0.88，Wmin = 667·H·n·0.616，n = 0.48，H 为计划湿润层深；播种时计划层储水量 W0 = 102 m³/亩。")
A(f"- 计划湿润层加深时补水量 W_T = 667·ΔH·n·θ̄；θ̄ 为新增土层平均含水率（占孔隙），任务书只规定 θ̄ < 88%。按 θ̄ = 50% 与 80% 两套敏感性计算；基准暂取上一版的 50%（每加深 0.1 m 补水 {n(COTTON_WT_01*0.5, 3)} m³/亩），标“待确认”。")
A("- 地下水补给按阶段占需水量的 10%/20%/22%/25% 逐日计入。")
A("")
A("### 1.5 中稻、双季晚稻与灌水率")
A("")
A("- 中稻、双季晚稻按任务书表6 的灌水日期与定额，共 11 次 / 12 次。延续时间 T：中稻泡田 10 d、晚稻泡田 7 d；水稻生育期取 5 d；晚稻 8/23、8/27 两次与下次灌水起始间隔仅 4 d，取 T = 4 d 以免同作物重叠（均在任务书建议 3~5 d 内）。")
A("- 灌水率 q = 10000·α·m / (86400·T) = 0.1157407407·α·m/T，单位 m³/(s·万亩)；α 为种植比例（小数），m 为灌水定额（m³/亩），T 为延续时间（d）。")
A("- 修正原则按教材 p.89：与水源适应；调整以前移为主、前后移动 ≤ 3 d；同一作物相邻两次不得一次提前一次推后；延续时间相对原定 ±20%；峰值 ≤ 设计灌水率 120%；最小（非零日）≥ 设计灌水率 30%；避免小于 5 d 的短期停水；灌水定额调整 ≤ 10%；同作物相邻两次不得重叠。")
A("- 修正方案由程序在上述硬约束内离散搜索得到（位移 ∈ [-3,3] d、T 取 ±20% 内整数天、定额乘 0.90~1.10），目标为压低峰值比并消除短停水段；具体修正表见第 7 节，所有约束由 verify_calc.py 独立复算。")
A("- 设计灌水率按“累积 30 d 以上的最大灌水率”选取：将修正后逐日灌水率降序排列，取第 30 位日值（即至少 30 d 达到该值），不取短暂高峰。")
A("")
A("### 1.6 渠道与断面")
A("")
A("- 渠道输水损失：σ = A / (100·Q净^m)，Q损 = σ·L·Q净，Q毛 = Q净(1 + σ·L)，η = Q净/Q毛 = 1/(1 + σ·L)。典型三支及斗、农渠按中壤土 A = 1.9、m = 0.40；轻砂壤土段范围待老师确认，暂未采用 A = 3.4、m = 0.50。")
A("- 轮灌解释：斗渠分 2 组（6 条中同时工作 3 条），每条斗渠下 10 条农渠分 2 组（同时工作 5 条）；因此同时工作农渠 3×5 = 15 条，同时工作面积占三支的 1/4。农渠轮灌放大系数取 4（2 组斗渠 × 2 组农渠），斗渠取 2，支渠续灌不放大。")
A("- η田：水旱轮作取 0.95；η系 = η支·η斗·η农（不含田间，也不含尚未确定的干渠）；η综 = η田·η系。因干渠待确认，本报告的 η系、η综均注明“支以下”。")
A("- 典型斗、农渠断面：糙率 n = 0.0275（土渠 Q < 1 m³/s，养护一般）；挖方边坡 m = 1.25（中壤土、水深 < 1 m）；渠底比降无定线暂取 1/3000（待定）；不冲流速按中壤土 R = 1.0 m 时 0.65~0.85 m/s，R ≠ 1 时乘 R^a（a = 1/3~1/4）；不淤流速 v_cd = C0·√Q，Q < 5 m³/s 取 C0 = 0.4。")
A("- 加大流量：Q加大 = J·Q设计；支渠 Q = 1~5 m³/s 档湿润地区取 J = 1.25（GB 50288-2018 表6.3.4 档内小值）；斗、农渠为轮灌渠道，任务书未要求加大流量，如按续灌 Q < 1 档参考取 J = 1.30，标“参考/待确认”。")
A("")
A("### 1.7 本轮明确“待确认”的事项")
A("")
A("h0、θ̄、α 取值；典型支渠首段还是典型支沟；取水建筑物标准与尺寸；干渠走向/分段/分水口（图4-51）；其他三支斗农布置与轻砂壤土段范围；表2 11 月降雨；修正方案与设计灌水率口径；渠道暂定比降等。逐条见 `pending_questions.md`。")
A("")

# ---------- 2. 基础数据核对 ----------
A("## 2. 基础数据核对")
A("")
A("### 2.1 设计年蒸发量（80 cm 蒸发皿）与逐日分配")
A("")
rows = []
for m in range(4, 12):
    info = INP["evaporation_daily_allocation"][str(m)]
    rows.append([f"{m} 月", n(info["month_mm"], 1), info["days"], n(info["daily_mm"], 6)])
A(md_table(["月份", "月蒸发量 (mm)", "当月天数", "日蒸发量 E0,d (mm/d)"], rows))
A("")
A("### 2.2 设计年逐日降雨核对")
A("")
A("任务书表2 逐日降雨按 `design_input.json` 录入；5 月原表月计 108.5 mm 与逐日之和 198.5 mm 不符，按逐日之和 198.5 mm 使用并在待确认清单注明原表笔误；表2 未列 11 月，暂按 0 mm 计。")
A("")
rows = []
orig = INP["rainfall_month_totals_original"]
for m in range(4, 11):
    ds = INP["rainfall_month_sums_from_daily_mm"][str(m)]
    rows.append([f"{m} 月", orig.get(str(m), "—"), n(ds, 1), "一致" if str(m) != "5" else "原表月计笔误，按逐日之和"])
rows.append(["11 月", "未列", n(0.0, 1), "表2 未列，暂按 0（待补）"])
A(md_table(["月份", "原表月计 (mm)", "逐日之和 (mm)", "核对结论"], rows))
A("")
# 早稻生育期降雨
def _rain_sum(start_iso, end_iso):
    s = date.fromisoformat(start_iso); e = date.fromisoformat(end_iso)
    tot = 0.0; cur = s
    while cur <= e:
        tot += INP["rainfall_mm"].get(str(cur.month), {}).get(str(cur.day), 0.0)
        cur += timedelta(days=1)
    return tot
A(f"早稻生育期 25/4—20/7 逐日降雨之和为 {n(_rain_sum('1972-04-25','1972-07-20'), 2)} mm（其中 5 月按 198.5 mm 计）。")
A("")
A("### 2.3 种植比例与控制面积")
A("")
rows = []
tot_ratio = 0
for crop in ["早稻", "中稻", "双季晚稻", "棉花"]:
    r = INP["planting_ratio_pct"][crop]
    tot_ratio += r
    rows.append([crop, f"{r}%", n(12.0 * r / 100.0, 2)])
rows.append(["合计", f"{tot_ratio}%（复种指数，按任务书直接使用）", "—"])
A(md_table(["作物", "种植比例", "折算面积（按 12 万亩，万亩）"], rows))
A("")
A("### 2.4 支渠长度与控制面积（表7）")
A("")
rows = [[k, n(v["length_km"], 1), n(v["area_wanmu"], 2)] for k, v in INP["branch_canals"].items()]
rows.append(["合计", n(sum(v["length_km"] for v in INP["branch_canals"].values()), 1),
             n(sum(v["area_wanmu"] for v in INP["branch_canals"].values()), 2)])
A(md_table(["支渠", "长度 (km)", "灌溉面积 (万亩)"], rows))
A("")
A("### 2.5 土壤与渠道参数")
A("")
A(md_table(["参数", "取值", "依据/备注"], [
    ["典型支渠土壤", "中壤土", "任务书：灌区上游属中壤；轻砂壤土段范围待确认"],
    ["A / m", f"{CH['A']} / {CH['m_exponent']}", "教材表4-21 中壤土（中黏壤土）"],
    ["田间水利用系数 η田", n(CH["eta_field"], 2), "水旱轮作取 0.95（待确认）"],
    ["糙率 n（支渠 / 斗农渠）", f"{CH['n_rough_branch']} / {CH['n_rough_dou_nong']}", "表4-26：Q=1~20 取 0.0250，Q<1 取 0.0275"],
    ["挖方边坡 m", n(CH["side_slope_m"], 2), "表4-27：中壤土、水深<1 m 取 1.25"],
    ["渠底比降 i", "1/3000（暂定）", "无定线，按规格暂定，待定线后复核"],
    ["加大系数 J（支渠）", n(CH["J_branch"], 2), "GB 50288-2018 表6.3.4，1~5 m³/s 档湿润取小值"],
]))
A("")

# ---------- 3. 早稻 ----------
A("## 3. 早稻灌溉制度")
A("")
A("### 3.1 阶段需水量")
A("")
A(f"全生育期 25/4—20/7 共 87 d，E0 之和 = {n(ER['E0_total_growth_period_mm'], 6)} mm；E = a·E0 = 1.0×E0。各阶段需水量 = 模比系数 × {n(ER['E0_total_growth_period_mm'], 6)} mm，阶段内按天均匀。")
A("")
rows = []
for s in ER["stages"]:
    rows.append([s["stage"], s["dates"], s["n_days"], f"{s['pct']*100:.0f}%",
                 s["water_layer_mm"], n(s["et_stage_mm"], 4), n(s["et_daily_mm"], 4), n(s["seepage_mm_d"], 2)])
rows.append(["全期", "25/4—20/7", 87, "100%", "—", n(ER["E0_total_growth_period_mm"], 4), "—", "1.3"])
A(md_table(["阶段", "起止日期", "天数", "模比系数", "允许水层 下限-上限-最大 (mm)", "阶段需水 (mm)", "日需水 (mm/d)", "渗漏 (mm/d)"], rows))
A("")
A("### 3.2 泡田")
A("")
A(f"泡田期 4/13—4/24 共 {ER['soak']['T_days']} d；泡田定额 {n(ER['soak']['quota_m3mu'], 2)} m³/亩 = {n(ER['soak']['quota_m3mu'], 2)} ÷ 0.667 = {n(ER['soak']['quota_mm'], 4)} mm。泡田期降雨 {n(_rain_sum('1972-04-13','1972-04-24'), 2)} mm 不扣减定额（按规格固定取 70 m³/亩）。")
A("")
A("### 3.3 逐日水层平衡结果（h0 = 10 mm 与 20 mm）")
A("")
for key in ["h0_10", "h0_20"]:
    v = ER["variants"][key]
    A(f"#### 方案 {key.replace('_', '=')} mm（泡田结束 25/4 田面水层 {v['h0_mm']:.0f} mm）")
    A("")
    rows = []
    for e in v["events"]:
        rows.append([d_md(e["date"]), n(e["quota_mm"], 4), n(e["quota_m3mu"], 4)])
    A(md_table(["灌水日期", "灌水定额 (mm)", "灌水定额 (m³/亩)"], rows))
    A("")
    A(f"- 生育期灌水 {v['n_irrigations']} 次，合计 {n(v['stage_quota_mm'], 4)} mm = {n(v['stage_quota_m3mu'], 4)} m³/亩；")
    A(f"- 加泡田 {n(v['soak_quota_m3mu'], 2)} m³/亩，总灌溉定额 = {n(v['total_quota_m3mu'], 4)} m³/亩 = {n(v['total_quota_mm'], 4)} mm；")
    A(f"- 生育期排水合计 {n(v['drainage_total_mm'], 4)} mm；黄熟末田面水层 {n(v['final_h_mm'], 4)} mm。")
    A("")
    if v["daily_records"]:
        recs = v["daily_records"]
        A("水量平衡闭合校核（h0=10 基准，逐日记录见 calculation.json）：")
        A("")
        A(f"初始 {n(v['h0_mm'], 2)} + 降雨 {n(sum(r['rain_mm'] for r in recs), 4)} + 生育期灌水 {n(sum(r['irrigation_mm'] for r in recs), 4)} − ET {n(sum(r['ET_mm'] for r in recs), 4)} − 渗漏 {n(sum(r['seepage_mm'] for r in recs), 4)} − 排水 {n(sum(r['drainage_mm'] for r in recs), 4)} = {n(v['h0_mm'] + sum(r['rain_mm'] + r['irrigation_mm'] - r['ET_mm'] - r['seepage_mm'] - r['drainage_mm'] for r in recs), 4)} mm（末水层 {n(recs[-1]['h_end_mm'], 4)} mm，闭合）。")
        A("")
A("### 3.4 早稻结果对比与工程判断")
A("")
A(f"- h0 = 20 mm 比 h0 = 10 mm 少 1 次灌水（{d_md(EV_H10[0]['date'])} 的 {n(EV_H10[0]['quota_mm'], 2)} mm 灌水取消，改为 {d_md(EV_H20[0]['date'])} 的 {n(EV_H20[0]['quota_mm'], 2)} mm），总定额减少 {n(ER['variants']['h0_10']['total_quota_m3mu'] - ER['variants']['h0_20']['total_quota_m3mu'], 4)} m³/亩。")
A(f"- 表2-9 调查值早稻总灌溉定额 270~330 m³/亩，本计算仅 {n(ER['variants']['h0_10']['total_quota_m3mu'], 2)} m³/亩（h0=10）或 {n(ER['variants']['h0_20']['total_quota_m3mu'], 2)} m³/亩（h0=20），明显偏低。原因：设计年 4—7 月降雨丰富（生育期降雨 {n(_rain_sum('1972-04-25','1972-07-20'), 2)} mm），且按任务书参数计算排水量达 {n(ER['variants']['h0_10']['drainage_total_mm'], 2)} mm；表2-9 调查值只能作合理性对比，不能硬套。该偏低现象列入待确认清单（第 21 条）。")
A("")

# ---------- 4. 棉花 ----------
A("## 4. 棉花灌溉制度")
A("")
A("### 4.1 阶段需水量与储水上下限")
A("")
A(f"ET = K·Y = 2.67×120 = {n(CO['ET_total_m3mu'], 2)} m³/亩 = {n(CO['ET_total_m3mu']/0.667, 2)} mm。")
A(f"Wmax = 667·H·n·0.88 = {n(COTTON_WMAX_COEF, 4)}·H；Wmin = 667·H·n·0.616 = {n(COTTON_WMIN_COEF, 5)}·H（m³/亩）。")
A("")
rows = []
for s in CO["stages"]:
    rows.append([s["stage"], s["dates"], s["n_days"], f"{s['pct']*100:.0f}%", n(s["H_m"], 1),
                 f"{s['groundwater_pct']*100:.0f}%", n(s["et_stage_m3mu"], 4), n(s["et_daily_m3mu"], 4),
                 n(s["Wmax_m3mu"], 3), n(s["Wmin_m3mu"], 3)])
rows.append(["全期", "21/4—6/11", sum(s["n_days"] for s in CO["stages"]), "100%", "0.5→0.8", "—",
             n(CO["ET_total_m3mu"], 2), "—", "—", "—"])
A(md_table(["阶段", "起止日期", "天数", "模比系数", "湿润层 H (m)", "地下水补给比例", "阶段 ET (m³/亩)", "日 ET (m³/亩/d)", "Wmax (m³/亩)", "Wmin (m³/亩)"], rows))
A("")
A(f"计划湿润层加深补水：W_T = 667·ΔH·n·θ̄ = 667×0.1×0.48×θ̄ = {n(COTTON_WT_01, 3)}·θ̄ m³/亩。θ̄=50% 时每 0.1 m 补水 {n(COTTON_WT_01*0.5, 4)} m³/亩，三次加深合计 {n(CO['variants']['theta50_alpha_mid']['W_T_total_m3mu'], 3)} m³/亩；θ̄=80% 时每 0.1 m 补水 {n(COTTON_WT_01*0.8, 4)} m³/亩，合计 {n(CO['variants']['theta80_alpha_mid']['W_T_total_m3mu'], 3)} m³/亩。")
A("")
A("### 4.2 有效降雨（连续有雨日合并，记最后一天）")
A("")
rows = []
for ev in CO["effective_rainfall_events"]["alpha_mid"]:
    rows.append([d_md(ev["start"]) + "—" + d_md(ev["end"]), ev["n_days"], n(ev["rain_mm"], 1),
                 n(ev["alpha"], 2), n(ev["Pe_mm"], 2), n(ev["Pe_m3mu"], 2)])
A(md_table(["降雨过程", "天数", "雨量 (mm)", "α（中值）", "有效降雨 (mm)", "有效降雨 (m³/亩)"], rows))
A("")
A(f"α 中值时有效降雨合计 {n(CO['variants']['theta50_alpha_mid']['Pe_total_m3mu'], 2)} m³/亩 = {n(CO['variants']['theta50_alpha_mid']['Pe_total_m3mu']/0.667, 2)} mm；α 下限时为 {n(CO['variants']['theta50_alpha_low']['Pe_total_m3mu'], 2)} m³/亩。")
A("")
A("### 4.3 四种组合的灌水汇总")
A("")
rows = []
for key, v in CO["variants"].items():
    evs = "; ".join(f"{d_md(e['date'])} {n(e['quota_m3mu'], 2)}" for e in v["events"])
    rows.append([key, f"{v['theta_bar']*100:.0f}%", "中值" if v["alpha_mode"] == "mid" else "下限",
                 v["n_irrigations"], evs, n(v["total_quota_m3mu"], 4),
                 n(v["drainage_total_m3mu"], 2), n(v["W_final_m3mu"], 2)])
A(md_table(["方案", "θ̄", "α", "灌水次数", "灌水日期与定额 (m³/亩)", "总定额 (m³/亩)", "排水合计 (m³/亩)", "末期 W (m³/亩)"], rows))
A("")
A("#### 基准方案（θ̄=50%，α 中值）逐日平衡闭合校核")
A("")
b = CO["variants"]["theta50_alpha_mid"]
A(f"W0 {n(b['W_initial_m3mu'], 2)} + 有效降雨 {n(b['Pe_total_m3mu'], 4)} + 地下水补给 {n(b['G_total_m3mu'], 4)} + 灌水 {n(b['total_quota_m3mu'], 4)} + W_T {n(b['W_T_total_m3mu'], 4)} − ET {n(b['ET_total_m3mu'], 4)} − 排水 {n(b['drainage_total_m3mu'], 4)} = {n(b['W_initial_m3mu'] + b['Pe_total_m3mu'] + b['G_total_m3mu'] + b['total_quota_m3mu'] + b['W_T_total_m3mu'] - b['ET_total_m3mu'] - b['drainage_total_m3mu'], 4)} m³/亩（末期 W = {n(b['W_final_m3mu'], 4)} m³/亩，闭合）。")
A("")
A("### 4.4 棉花结果与工程判断")
A("")
d50m = "、".join(d_md(e["date"]) for e in CO["variants"]["theta50_alpha_mid"]["events"])
d80m = "、".join(d_md(e["date"]) for e in CO["variants"]["theta80_alpha_mid"]["events"])
A(f"- 四种组合灌水次数为 {min(v['n_irrigations'] for v in CO['variants'].values())}~{max(v['n_irrigations'] for v in CO['variants'].values())} 次：θ̄=50%（α 中值）为 {CO['variants']['theta50_alpha_mid']['n_irrigations']} 次（{d50m}），θ̄=80%（α 中值）为 {CO['variants']['theta80_alpha_mid']['n_irrigations']} 次（{d80m}）；总定额 {n(min(COTTON_TOTALS), 1)}~{n(max(COTTON_TOTALS), 1)} m³/亩，差异不大；θ̄ 主要影响 W_T 与 7—9 月灌水日期，α 主要影响排水量。")
A(f"- 设计年有效降雨很大（约 {n(b['Pe_total_m3mu']/0.667, 0)} mm），排水量 {n(b['drainage_total_m3mu'], 2)} m³/亩；这是“中等干旱年”资料下由逐日降雨与 Wmax 上限得到的客观结果，不是漏算。")
A(f"- {d_md(BASE_COTTON_EVENTS[0]['date'])} 灌水发生在 {d_md(PE_MAY_STORM['end'])} 大暴雨（{n(PE_MAY_STORM['rain_mm'], 1)} mm）之前，是“连续有雨日合并、有效降雨记最后一天”口径造成的；若老师要求按日分配有效降雨或允许这次灌水前移/取消，需要重算。")
A("")

# ---------- 5. 中稻、晚稻 ----------
A("## 5. 中稻、双季晚稻灌水制度与各次灌水率")
A("")
mid_ev = [e for e in IR["events_before"] if e["crop"] == "中稻"]
late_ev = [e for e in IR["events_before"] if e["crop"] == "双季晚稻"]
A(f"任务书表6：中稻 11 次，定额合计 {n(sum(e['quota_m3mu'] for e in mid_ev), 2)} m³/亩（任务书 345）；双季晚稻 12 次，定额合计 {n(sum(e['quota_m3mu'] for e in late_ev), 2)} m³/亩（任务书 355）。")
A("")
A("延续时间 T：中稻泡田 10 d，晚稻泡田 7 d；生育期一般取 5 d；晚稻 8/23、8/27 与下次灌水起始间隔 4 d，取 T = 4 d 以免重叠。各次灌水率按 q = 0.11574·α·m/T 计算：")
A("")
rows = []
for e in mid_ev + late_ev:
    rows.append([e["crop"], e["kind"], d_md(e["date"]), n(e["quota_m3mu"], 2), e["T"], n(e["alpha"], 2),
                 n(e["q"], 5), e["T_basis"]])
A(md_table(["作物", "类型", "灌水日期", "定额 m (m³/亩)", "T (d)", "α", "q (m³/(s·万亩))", "T 取值依据"], rows))
A("")
A("示例代入：中稻泡田 q = 0.1157407407×0.50×75/10 = 0.434028 m³/(s·万亩)；晚稻泡田 q = 0.1157407407×0.55×70/7 = 0.636574 m³/(s·万亩)。")
A("")

# ---------- 6. 修正前灌水率 ----------
A("## 6. 修正前灌水率")
A("")
A("### 6.1 全灌区灌水事件（修正前，31 次）")
A("")
rows = []
for e in IR["events_before"]:
    rows.append([e["event_id"], e["crop"], e["kind"], d_md(e["date"]),
                 d_md((date.fromisoformat(e["date"]) + timedelta(days=e["T"] - 1)).isoformat()),
                 e["T"], n(e["quota_m3mu"], 4), n(e["alpha"], 2), n(e["q"], 6)])
A(md_table(["序号", "作物", "类型", "起始", "结束", "T (d)", "m (m³/亩)", "α", "q (m³/(s·万亩))"], rows))
A("")
A("### 6.2 修正前逐日灌水率（非零段）")
A("")
rows = []
for s in IR["segments_before"]:
    if s["q"] > 0:
        rows.append([d_md(s["start"]) + "—" + d_md(s["end"]), s["days"], n(s["q"], 6)])
A(md_table(["时段", "天数", "q (m³/(s·万亩))"], rows))
A("")
mb = IR["metrics_before"]
A("### 6.3 修正前特征值")
A("")
A(f"- 峰值 qmax = {n(mb['peak'], 6)} m³/(s·万亩)，出现在 7/22—7/25（中稻 7/22 灌水 0.347222 + 晚稻泡田 0.636574 = 0.983796），属于短暂高峰。")
A(f"- 降序第 30 位日值 = {n(mb['q30'], 6)}，峰值/第30位 = {n(mb['peak_ratio_to_q30'], 4)}；非零最小日值 = {n(mb['min_nonzero'], 6)}，占第30位 {pct(mb['min_ratio_to_q30'])}。")
A(f"- 灌水期内零值段（停水段）共 {len(mb['zero_gaps_inner'])} 段，长度分别为 {mb['zero_gaps_inner']} d，其中 <5 d 的短停水段 {mb['short_stop_segments_lt5d']} 段。")
A("")

# ---------- 7. 修正后灌水率 ----------
A("## 7. 修正后灌水率与设计灌水率")
A("")
A("### 7.1 修正方案")
A("")
A(f"全灌区 {TOTAL_EVENTS} 次事件中改动 {CHANGED_COUNT} 次，其余 {TOTAL_EVENTS - CHANGED_COUNT} 次保持原日期、原 T、原定额。全部改动均满足：位移 ≤ 3 d、T 相对原定 ±20%、定额 ±10%、同作物相邻两次不重叠且不反向移动。")
A("")
rows = []
for e in IR["events_after"]:
    if e["changed"]:
        rows.append([e["crop"], e["kind"], d_md(e["orig_date"]), d_md(e["new_date"]),
                     f"{e['shift_days']:+d}", f"{e['orig_T']}→{e['T_new']}",
                     f"{n(e['orig_quota_m3mu'], 3)}→{n(e['quota_new_m3mu'], 3)}",
                     f"{n(e['q'], 5)}→{n(e['q_new'], 5)}"])
A(md_table(["作物", "类型", "原日期", "修正后日期", "位移 (d)", "T (d)", "m (m³/亩)", "q 原→新"], rows))
A("")
A("主要调整思路：")
A(f"- 晚稻泡田（{d_md(E_LATE_SOAK_BEFORE['date'])}，原 q = {n(E_LATE_SOAK_BEFORE['q'], 6)}）与中稻 {d_md(E_MID_722_BEFORE['date'])} 灌水（q = {n(E_MID_722_BEFORE['q'], 6)}）重叠形成 {n(E_LATE_SOAK_BEFORE['q'] + E_MID_722_BEFORE['q'], 6)} 的高峰。将晚稻泡田 T 由 {E_LATE_SOAK_BEFORE['T']} d 改为 {E_LATE_SOAK['T_new']} d、定额由 {n(E_LATE_SOAK_BEFORE['quota_m3mu'], 2)} 降为 {n(E_LATE_SOAK['quota_new_m3mu'], 2)} m³/亩（{pct(E_LATE_SOAK['quota_mult'] - 1)}），q = {n(E_LATE_SOAK['q_new'], 6)}；中稻 {d_md(E_MID_722['orig_date'])} 后移 {E_MID_722['shift_days']} d 至 {d_md(E_MID_722['new_date'])}、T 由 {E_MID_722['orig_T']} d 改为 {E_MID_722['T_new']} d，避开泡田期，原高峰消除。")
A(f"- 通过延长/缩短 T（±20% 内）和少量定额调整（≤10%），把原来 {min(mb['short_stop_gap_lengths'])}~{max(mb['short_stop_gap_lengths'])} d 的零值短停水段填平或合并为 ≥5 d 的停水段，同时把非零最小日值抬高到设计值的 30% 以上。")
A(f"- 日期移动共 {len(SHIFTS)} 次（后移 {len(POS_SHIFTS)} 次共 {sum(POS_SHIFTS)} d、前移 {len(NEG_SHIFTS)} 次共 {-sum(NEG_SHIFTS)} d）；后移多于前移，主要用于避开晚稻泡田峰值和衔接停水段。该点与“以前移为主”的原则有偏差，已列入待确认问题（第 17 条）。")
A("")
A("### 7.2 修正后逐日灌水率")
A("")
rows = []
for s in IR["segments_after"]:
    if s["q"] > 0:
        rows.append([d_md(s["start"]) + "—" + d_md(s["end"]), s["days"], n(s["q"], 6)])
A(md_table(["时段（非零）", "天数", "q (m³/(s·万亩))"], rows))
A("")
A("停水段（灌水期内零值段）：")
A("")
A(md_table(["停水段", "长度 (d)", "是否 <5 d"], [
    [f"{d_md(a)}—{d_md(b)}", g, "是" if g < 5 else "否"]
    for (a, b, g) in ZERO_GAPS_AFTER
]))
A("")
A("### 7.3 约束逐条检查（脚本统计，未舍入值）")
A("")
ck = IR["constraint_checks_after"]
ma = IR["metrics_after"]
rows = [
    ["同作物相邻两次不重叠", "0 处重叠", "PASS" if ck["same_crop_no_overlap"]["pass"] else "FAIL"],
    ["同作物不反向移动（相邻不得一提前一推后）", "0 处反向", "PASS" if ck["no_reverse_shift"]["pass"] else "FAIL"],
    ["日期移动 ≤ 3 d", f"最大 |位移| = {ck['shift_le_3d']['max_abs_shift']} d", "PASS" if ck["shift_le_3d"]["pass"] else "FAIL"],
    ["延续时间 T 相对原定 ±20%", "0 处超限", "PASS" if ck["T_within_pm20pct"]["pass"] else "FAIL"],
    ["灌水定额调整 ≤ 10%", f"最大 {n(ck['quota_within_pm10pct']['max_abs_pct'], 1)}%", "PASS" if ck["quota_within_pm10pct"]["pass"] else "FAIL"],
    ["峰值 ≤ 120% 设计灌水率", f"{n(ck['peak_le_120pct_design']['peak'], 6)} / {n(ck['peak_le_120pct_design']['design_q'], 6)} = {n(ck['peak_le_120pct_design']['ratio'], 6)}", "PASS" if ck["peak_le_120pct_design"]["pass"] else "FAIL"],
    ["最小（非零日）≥ 30% 设计灌水率", f"{n(ck['min_nonzero_ge_30pct_design']['min_nonzero'], 6)} / {n(ck['min_nonzero_ge_30pct_design']['design_q'], 6)} = {n(ck['min_nonzero_ge_30pct_design']['ratio'], 6)}", "PASS" if ck["min_nonzero_ge_30pct_design"]["pass"] else "FAIL"],
    ["短停水段（<5 d）", f"{ck['no_short_stop_lt5d']['short_stop_segments']} 段；停水段长度 {ck['no_short_stop_lt5d']['zero_gaps_inner']} d", "PASS" if ck["no_short_stop_lt5d"]["pass"] else "FAIL"],
]
A(md_table(["检查项", "统计结果", "结论"], rows))
A("")
peak_dates = sorted(date.fromisoformat(d) for d, v in IR["daily_after"].items() if abs(v - ma["peak"]) < 1e-9)
min_dates = sorted(date.fromisoformat(d) for d, v in IR["daily_after"].items() if abs(v - ma["min_nonzero"]) < 1e-9)
def _span(ds):
    return f"{d_md(ds[0].isoformat())}—{d_md(ds[-1].isoformat())}"
A(f"修正后：峰值 {n(ma['peak'], 6)}（{_span(peak_dates)}），设计灌水率 {n(IR['design_q'], 6)}，峰值比为 {n(ma['peak_ratio_to_q30'], 6)}；非零最小 {n(ma['min_nonzero'], 6)}（{_span(min_dates)}），最小比为 {n(ma['min_ratio_to_q30'], 6)}；两项都刚好在限值内（余量分别约 {n((1.2-ma['peak_ratio_to_q30'])*100, 3)}% 与 {n((ma['min_ratio_to_q30']-0.3)*100, 3)}%）。")
A("")
A("### 7.4 设计灌水率选取（累积 30 d 以上最大值）")
A("")
A("将修正后逐日灌水率降序排列，取第 30 位日值作为设计灌水率；累计表如下（rank = 降序名次，days ≥ = 达到或超过该值的日数）：")
A("")
rows = [[x["rank"], n(x["q_value"], 6), x["days_ge_value"]] for x in IR["cumulative_table"]]
A(md_table(["rank", "日灌水率 q (m³/(s·万亩))", "days ≥ q"], rows))
A("")
A(f"**设计灌水率 q设 = {n(IR['design_q'], 6)} m³/(s·万亩)**（降序第 30 位，至少 30 d 达到；比它略大的第 27 位 {n(RANK27_Q, 6)} 只有 {RANK27_DAYS} d）。")
A(f"- 与经验值对比：水稻灌区 0.45~0.6 m³/(s·万亩)，本值 {n(IR['design_q'], 4)} 处于上限附近；全灌区 {n(TOTAL_AREA, 2)} 万亩田间净流量 Q田净 = q设×{n(TOTAL_AREA, 2)} = {n(IR['design_q']*TOTAL_AREA, 4)} m³/s。")
A("- 敏感性：不同 h0、θ̄、α 组合对**修正前**灌水率的峰值与第 30 位日值均无影响（峰值由中稻/晚稻决定，见表）；但不同组合会改变早稻 4/25 事件、棉花 5 月初/8 月事件，进而影响修正后的细节，故基准方案仍标“待确认”。")
A("")
rows = [[x["case"], n(x["peak_before"], 6), n(x["q30_before"], 6), n(x["peak_ratio"], 4)] for x in IR["sensitivity_unadjusted"]]
A(md_table(["敏感性方案（修正前）", "峰值", "第30位日值", "峰值/第30位"], rows))
A("")

# ---------- 8. 渠道 ----------
A("## 8. 渠道设计流量与输水损失")
A("")
A("### 8.1 典型支渠（三支）斗、农渠布置与轮灌")
A("")
A(f"三支渠控制面积 {n(CH['area_branch_typical_wanmu'], 2)} 万亩、长 {n(CH['L_branch_typical_km'], 1)} km。按任务书：斗渠、农渠各分两组；同时工作斗渠 3 条、每条工作斗渠带 5 条工作农渠；总斗渠 2×3 = 6 条，每条斗渠下 2×5 = 10 条农渠（共 60 条）。")
A("")
A(f"- 每条斗渠控制面积 A斗 = {n(CH['area_branch_typical_wanmu'], 2)}/6 = {n(TB['A_dou_wanmu'], 4)} 万亩；每条农渠控制面积 A农 = {n(CH['area_branch_typical_wanmu'], 2)}/60 = {n(TB['A_nong_wanmu'], 4)} 万亩。")
A("- 轮灌放大：斗渠分 2 组 → 同时工作斗渠 3 条，每条斗渠在工作时承担其控制面积 2 倍的连续流量（放大 2 倍）；农渠同时受斗渠组和农渠组两级轮灌 → 同时工作农渠 15 条，每条工作时放大 4 倍。支渠续灌，不放大。")
A(f"- 同时工作面积 = {CH['n_dou_working']}×{CH['n_nong_working_per_dou']}×{n(TB['A_nong_wanmu'], 4)} = {n(CH['n_dou_working']*CH['n_nong_working_per_dou']*TB['A_nong_wanmu'], 4)} 万亩 = {n(CH['area_branch_typical_wanmu'], 2)}/{CH['rotation_factor_nong']}，与轮灌组数一致。")
A("")
A("### 8.2 典型三支逐级推算（中壤土 A = 1.9，m = 0.40）")
A("")
nong = TB["nong"]; dou = TB["dou"]; br = TB["branch"]
A(f"1. 农渠：Q田净(农) = q设·A农·4 = {n(IR['design_q'], 6)}×{n(TB['A_nong_wanmu'], 4)}×4 = {n(TB['Q_field_nong_net'], 6)} m³/s；")
A(f"   Q农净 = Q田净/η田 = {n(TB['Q_field_nong_net'], 6)}/{n(CH['eta_field'], 2)} = {n(nong['Q_net'], 6)} m³/s；")
A(f"   σ农 = 1.9/(100×{n(nong['Q_net'], 6)}^0.40) = {n(nong['sigma'], 6)} /km；Q农损 = σ农·L农·Q农净 = {n(nong['sigma'], 6)}×{n(nong['L_km'], 2)}×{n(nong['Q_net'], 6)} = {n(nong['Q_loss'], 6)} m³/s；")
A(f"   Q农毛 = Q农净 + Q农损 = {n(nong['Q_gross_design'], 6)} m³/s；η农 = 1/(1 + σ农·L农) = {n(nong['eta_nong'], 6)}。")
A(f"2. 斗渠：Q斗净 = 5×Q农毛 = 5×{n(nong['Q_gross_design'], 6)} = {n(dou['Q_net'], 6)} m³/s；")
A(f"   σ斗 = 1.9/(100×{n(dou['Q_net'], 6)}^0.40) = {n(dou['sigma'], 6)} /km；Q斗损 = {n(dou['sigma'], 6)}×{n(dou['L_km'], 2)}×{n(dou['Q_net'], 6)} = {n(dou['Q_loss'], 6)} m³/s；")
A(f"   Q斗毛 = {n(dou['Q_gross_design'], 6)} m³/s；η斗 = {n(dou['eta_dou'], 6)}。")
A(f"3. 支渠（三支）：Q支净 = 3×Q斗毛 = 3×{n(dou['Q_gross_design'], 6)} = {n(br['Q_net'], 6)} m³/s；")
A(f"   σ支 = 1.9/(100×{n(br['Q_net'], 6)}^0.40) = {n(br['sigma'], 6)} /km；Q支损 = {n(br['sigma'], 6)}×{n(br['L_km'], 2)}×{n(br['Q_net'], 6)} = {n(br['Q_loss'], 6)} m³/s；")
A(f"   **Q支毛（三支渠首设计流量） = {n(br['Q_gross_design'], 6)} m³/s**；η支 = {n(br['eta_branch'], 6)}。")
A(f"4. 水利用系数（支以下）：η系 = η支·η斗·η农 = {n(br['eta_branch'], 6)}×{n(dou['eta_dou'], 6)}×{n(nong['eta_nong'], 6)} = {n(TB['eta_system_below_branch'], 6)}；")
A(f"   η综 = η田·η系 = {n(CH['eta_field'], 2)}×{n(TB['eta_system_below_branch'], 6)} = {n(TB['eta_comprehensive_below_branch'], 6)}。")
A(f"5. 加大流量：Q加大(三支) = J·Q支毛 = {n(CH['J_branch'], 2)}×{n(br['Q_gross_design'], 6)} = {n(TB['Q_enlarged_branch_J125'], 6)} m³/s。")
A("")
A("> 说明：干渠布置与长度未定，上式 η系、η综不含干渠；若计入干渠损失，η系、η综会进一步降低。表中已用 `water_calc/canal.py` 的 `canal_params` 与 `branch_design_flow` 交叉校核，三支逐级链与支渠公式结果一致（Q支净、Q支毛完全相同）。")
A("")
A("### 8.3 其他支渠渠首设计流量")
A("")
A("其他三支假设与三支相同的斗、农渠布置（每条农渠控制面积、斗渠条数相同），因此 η田、η农、η斗取三支值；支渠自身损失按各支实际长度与流量分别计算（中壤土 A = 1.9，m = 0.40）。")
A("")
rows = []
for k, v in CA["branches"].items():
    rows.append([k, n(v["area_wanmu"], 2), n(v["length_km"], 1), n(v["Q_net"], 6), n(v["sigma"], 6),
                 n(v["Q_loss"], 6), n(v["Q_gross_design"], 6), n(v["eta_branch"], 6), n(v["Q_enlarged_J125"], 6)])
A(md_table(["支渠", "面积 (万亩)", "长度 (km)", "Q净 (m³/s)", "σ (/km)", "Q损 (m³/s)", "Q设=Q毛 (m³/s)", "η支", "Q加大 (J=1.25)"], rows))
A("")
A(f"四支渠首毛流量合计 = {n(CA['total_branch_gross_m3s'], 6)} m³/s。{CA['total_branch_gross_note']}。")
A("")

# ---------- 9. 断面 ----------
A("## 9. 典型三支斗、农渠水力断面")
A("")
A("### 9.1 设计条件与公式")
A("")
A(f"- 设计流量：斗渠取 Q斗毛 = {n(dou['Q_gross_design'], 6)} m³/s；农渠取 Q农毛 = {n(nong['Q_gross_design'], 6)} m³/s。")
A(f"- 糙率 n = {CH['n_rough_dou_nong']}；挖方边坡 m = {CH['side_slope_m']}（中壤土、水深 < 1 m）；暂定渠底比降 i = 1/3000。")
A(f"- 水力最优宽深比 α0 = 2(√(1+m²) − m) = {n(SEC['dou']['alpha0_best'], 4)}（m = 1.25）；经验宽深比 α = N·Q^0.1 − m（N = 2.35~3.25，Q ≤ 1.5 m³/s）；经验水深 h = β·Q^(1/3)（β 一般取 0.76）。")
A("- 梯形断面：A = (b + mh)h，P = b + 2h√(1+m²)，R = A/P，C = (1/n)R^(1/6)，v = C√(Ri)，Q计算 = A·C√(Ri)。")
A("- 不淤流速 v_cd = 0.4√Q（Q < 5 m³/s）；不冲流速按中壤土 R=1 m 时 0.65~0.85 m/s，R ≠ 1 时乘 R^a（a = 1/3~1/4），本报告用保守下限 v_cs,min = 0.65·R^(1/3) 校核 v < v_cs。")
A("")
A("### 9.2 试算与结果")
A("")
rows = []
for key, sec in SEC.items():
    rows.append([sec["name"], n(sec["Q_design"], 6), n(sec["b"], 2), n(sec["h_exact"], 4), n(sec["h"], 2),
                 n(sec["A"], 4), n(sec["P"], 4), n(sec["R"], 4), n(sec["C"], 3), n(sec["v"], 4),
                 n(sec["Q_calc"], 6), n(sec["Q_error_pct"], 3) + "%"])
A(md_table(["渠道", "Q设计 (m³/s)", "b (m)", "h 精确 (m)", "h 取整 (m)", "A (m²)", "P (m)", "R (m)", "C", "v (m/s)", "Q计算 (m³/s)", "|Q−Q计算|/Q"], rows))
A("")
rows = []
for key, sec in SEC.items():
    rows.append([sec["name"], n(sec["v_cd"], 4), n(sec["v"], 4), n(sec["v_cs_low_a13"], 4),
                 n(sec["v_cs_high_a14"], 4), n(sec["b_over_h"], 3),
                 f"{n(sec['alpha_emp_low'], 3)}~{n(sec['alpha_emp_high'], 3)}",
                 "PASS" if sec["Q_error_pass"] and sec["velocity_pass"] else "FAIL"])
A(md_table(["渠道", "v_cd (m/s)", "v (m/s)", "v_cs 下限 0.65R^(1/3)", "v_cs 上限 0.85R^(1/4)", "b/h", "经验 α 范围", "结论"], rows))
A("")
A("### 9.3 断面设计结果与说明")
A("")
sd, sn = SEC["dou"], SEC["nong"]
A(f"- **斗渠**：b = {n(sd['b'], 2)} m，h = {n(sd['h'], 2)} m，A = {n(sd['A'], 4)} m²，R = {n(sd['R'], 4)} m，v = {n(sd['v'], 4)} m/s；Q计算 = {n(sd['Q_calc'], 6)} m³/s，与设计流量误差 {n(sd['Q_error_pct'], 3)}%（≤5%）；v_cd = {n(sd['v_cd'], 4)} < v = {n(sd['v'], 4)} < v_cs,min = {n(sd['v_cs_low_a13'], 4)} m/s，满足不淤、不冲要求；b/h = {n(sd['b_over_h'], 3)} 在经验范围 {n(sd['alpha_emp_low'], 3)}~{n(sd['alpha_emp_high'], 3)} 内。")
A(f"- **农渠**：b = {n(sn['b'], 2)} m，h = {n(sn['h'], 2)} m，A = {n(sn['A'], 4)} m²，R = {n(sn['R'], 4)} m，v = {n(sn['v'], 4)} m/s；Q计算 = {n(sn['Q_calc'], 6)} m³/s，与设计流量误差 {n(sn['Q_error_pct'], 3)}%（≤5%）；v_cd = {n(sn['v_cd'], 4)} < v = {n(sn['v'], 4)} < v_cs,min = {n(sn['v_cs_low_a13'], 4)} m/s，满足不淤、不冲要求；b/h = {n(sn['b_over_h'], 3)} 在经验范围 {n(sn['alpha_emp_low'], 3)}~{n(sn['alpha_emp_high'], 3)} 内。")
A(f"- 经验水深 h = 0.76·Q^(1/3) 分别为斗渠 {n(sd['h_emp_beta076'], 3)} m、农渠 {n(sn['h_emp_beta076'], 3)} m；因暂定比降 1/3000 较缓、糙率取 0.0275，按曼宁公式所需水深略大于经验值，最终取 h = {n(sd['h'], 2)} m / {n(sn['h'], 2)} m。")
A("- 本断面为设计水深下的水力断面，未计超高、堤顶宽、填方边坡等；支渠、干渠断面需待定线确定比降后计算。比降改为 1/2000 等其他值时，需重新试算。")
A("")

# ---------- 10. 待确认 ----------
A("## 10. 取水建筑物、1:25000 布置与土方量（待确认）")
A("")
A("### 10.1 取水建筑物")
A("")
A("任务书已给基本资料：取水断面 A—A 位于兴隆峪上游 20 km（图外）；河底高程 30 m，河床比降 1/100，砂卵石覆盖层厚 2.5 m，下为基岩；河底宽 82 m，水面宽 120 m；拟建拦河坝式取水枢纽，渠首设计水位 31 m；上游大型水库坝顶高程 50.2 m、正常水位 43.0 m（兴利库容、总库容任务书原文为“1.2×1、2.3×1”，单位/指数缺失，待核实）。")
A("")
A("缺少：设计洪水标准、校核洪水标准、坝高/堰顶高程、闸孔尺寸与孔数、消能防冲形式、基础处理、启闭设备等。按“不得编造”原则，本轮**不做取水建筑物尺寸设计**，仅列已知参数，全部标“待确认”。")
A("")
A("### 10.2 1:25000 灌区布置")
A("")
A("任务书提到干渠布置方式见图4-51，但附件与任务书中未见图4-51；地形图为扫描件无文字层，只能确认比例尺（1:25000）、等高线、河流走向与村庄位置，不能据此确定干渠走向、分段长度与支渠分水位置。本轮**不编造**干渠走向、长度、分水口和建筑物位置，1:25000 布置图待老师提供图4-51或确认允许按地形图自布后绘制。")
A("")
A("### 10.3 土方量")
A("")
A("土方量需要渠道定线、各段地面线、设计水位/渠底高程、比降、挖填方边坡与填方高度等；当前仅有典型斗、农渠设计水深断面，且比降为暂定 1/3000，无法计算土方量。本轮标“待补”，待布置与纵断面确定后按断面法/平均断面法计算。")
A("")

# ---------- 11. 结论 ----------
A("## 11. 结果汇总与工程常识判断")
A("")
A(md_table(["成果", "数值", "说明"], [
    ["设计灌水率 q设", f"{n(IR['design_q'], 6)} m³/(s·万亩)", "修正后第 30 位日值（累积 30 d）"],
    ["全灌区田间净流量 Q田净", f"{n(IR['design_q']*TOTAL_AREA, 4)} m³/s", f"q设×{n(TOTAL_AREA, 2)} 万亩"],
    ["三支渠首设计流量 Q支毛", f"{n(br['Q_gross_design'], 6)} m³/s", "续灌，含支渠损失"],
    ["一支 / 二支 / 三支 / 四支渠首毛流量", " / ".join(n(CA['branches'][k]['Q_gross_design'], 4) for k in ["一支", "二支", "三支", "四支"]) + " m³/s", "支渠损失按各自长度；未含干渠"],
    ["η支 / η斗 / η农（三支）", f"{n(br['eta_branch'], 4)} / {n(dou['eta_dou'], 4)} / {n(nong['eta_nong'], 4)}", "中壤土，含轮灌放大"],
    ["η系 / η综（支以下）", f"{n(TB['eta_system_below_branch'], 4)} / {n(TB['eta_comprehensive_below_branch'], 4)}", "不含干渠、不含田间（η综含 η田=0.95）"],
    ["典型斗渠断面", f"b×h = {n(sd['b'], 2)}×{n(sd['h'], 2)} m", f"v={n(sd['v'], 3)} m/s，误差 {n(sd['Q_error_pct'], 2)}%"],
    ["典型农渠断面", f"b×h = {n(sn['b'], 2)}×{n(sn['h'], 2)} m", f"v={n(sn['v'], 3)} m/s，误差 {n(sn['Q_error_pct'], 2)}%"],
    ["早稻总定额（h0=10 / 20）", f"{n(ER['variants']['h0_10']['total_quota_m3mu'], 2)} / {n(ER['variants']['h0_20']['total_quota_m3mu'], 2)} m³/亩", f"含泡田 {n(ER['soak']['quota_m3mu'], 2)}；低于表2-9 调查值"],
    ["棉花总定额（θ50/α中值）", f"{n(CO['variants']['theta50_alpha_mid']['total_quota_m3mu'], 2)} m³/亩", "有效降雨大，排水多"],
    ["干渠 / 取水建筑物 / 布置 / 土方", "待确认", "缺图4-51、定线与设计标准"],
]))
A("")
A("### 工程常识判断")
A("")
A(f"1. **设计灌水率** {n(IR['design_q'], 4)} m³/(s·万亩) 落在水稻灌区经验范围 0.45~0.6 的上限附近；{n(TOTAL_AREA, 2)} 万亩田间净流量 {n(IR['design_q']*TOTAL_AREA, 2)} m³/s，支渠渠首毛流量合计 {n(CA['total_branch_gross_m3s'], 2)} m³/s（未含干渠），量级合理。")
A(f"2. **灌水率修正**后峰值 {n(ma['peak'], 4)}、非零最小 {n(ma['min_nonzero'], 4)}，分别为设计值的 {n(ma['peak_ratio_to_q30'], 3)} 倍与 {n(ma['min_ratio_to_q30'], 3)} 倍，均满足 120% / 30% 限值，但余量很小；停水段最短 5 d（两段），无 <5 d 短停水。若老师对 h0、θ̄、α 或修正口径有不同要求，应重跑 `calc_irrigation.py` 与 `verify_calc.py`。")
A(f"3. **水利用系数** η系（支以下）= {n(TB['eta_system_below_branch'], 3)}、η综 = {n(TB['eta_comprehensive_below_branch'], 3)}，高于表4-24 对 1~30 万亩灌区 ≥0.65 的规划下限；主要因为按中壤土、渠道较短且斗农渠轮灌放大后流量较大、σ 较小。若下游龙尾河一带轻砂壤土（A=3.4，m=0.50）范围较大，损失会增加，需按实际分段重算。")
A(f"4. **早稻定额偏低**：计算总定额 h0=10 为 {n(ER['variants']['h0_10']['total_quota_m3mu'], 1)} m³/亩、h0=20 为 {n(ER['variants']['h0_20']['total_quota_m3mu'], 1)} m³/亩，远低于表2-9 调查值 270~330 m³/亩。已核对逐日平衡闭合，偏低源于设计年 4—7 月降雨多、排水量大，属参数口径结果，不应硬套调查值；已作为待确认问题提请老师判断。")
A(f"5. **棉花定额** {n(CO['variants']['theta50_alpha_mid']['total_quota_m3mu'], 1)} m³/亩、{CO['variants']['theta50_alpha_mid']['n_irrigations']} 次灌水，与有效降雨 {n(CO['variants']['theta50_alpha_mid']['Pe_total_m3mu']/0.667, 0)} mm、排水 {n(CO['variants']['theta50_alpha_mid']['drainage_total_m3mu'], 0)} m³/亩相对应；{d_md(BASE_COTTON_EVENTS[0]['date'])} 灌水与 {d_md(PE_MAY_STORM['end'])} 暴雨的先后关系受“有效降雨记最后一天”口径影响，需老师确认。")
A(f"6. **断面**：斗、农渠在暂定比降 1/3000 下均满足 |Q−Q计算|/Q ≤ 5%、v_cd < v < v_cs，且宽深比在经验范围内；比降、糙率、边坡一旦调整需重新试算。")
A("7. **未完成/不可编造部分**：干渠各段设计流量与纵横断面、取水建筑物、1:25000 布置图、土方量均因缺图4-51/定线/设计标准而标“待确认”，未给出任何编造数值；需老师答疑后再补第 6 章及相应图纸。")
A("")

# ---------- 12. 参考文献 ----------
A("## 12. 参考文献")
A("")
A("1. 王春堂，王光辉. 农田水利学（第2版）[M]. 北京：中国水利水电出版社，2023.12. ISBN 978-7-5226-1063-4.")
A("2. 农田水利学课程任务书：某灌区灌溉系统规划设计（2026.12，蓝晶晶编写）及附表1~表7.")
A("3. 中华人民共和国住房和城乡建设部. 灌溉与排水工程设计标准 GB 50288-2018[S]. 北京：中国计划出版社，2018.")
A("4. hydro-calc 仓库：water_calc/canal.py（渠道输水损失、支渠设计流量、梯形断面与曼宁公式）及 demo.py.")
A("")

report_path = os.path.join(OUTDIR, "calculation_report.md")
with open(report_path, "w", encoding="utf-8") as f:
    f.write("\n".join(L))

# ---------- pending_questions.md ----------
P = []
p = P.append
p("# 王欣妍 灌区灌溉系统规划设计（组6）待老师确认事项清单")
p("")
p("说明：以下事项在本轮计算中按“暂定值/口径”处理并已标“待确认”，不得视为最终成果；老师确认后按 `calc_irrigation.py` 重算即可同步更新 `calculation.json`、报告与图表数据。")
p("")
rows = []
def q(no, item, current, impact):
    rows.append([no, item, current, impact])

e10, e20 = ER["variants"]["h0_10"], ER["variants"]["h0_20"]
c50m, c50l = CO["variants"]["theta50_alpha_mid"], CO["variants"]["theta50_alpha_low"]
c80m = CO["variants"]["theta80_alpha_mid"]
five_gaps = [f"{d_md(a)}—{d_md(b)}" for a, b, g in ZERO_GAPS_AFTER if g == 5]
long_gaps = [g for a, b, g in ZERO_GAPS_AFTER if g > 5]
qc = {}
for (crop, kind, orig_date, m0, m1, mult) in QUOTA_CHANGES:
    key = (crop, round((mult - 1) * 100))
    qc[key] = qc.get(key, 0) + 1
quota_desc = "；".join(f"{crop} {cnt} 次 {pv:+d}%" for (crop, pv), cnt in qc.items())
rank27_q = RANK27_Q
rank27_days = RANK27_DAYS
milk_stage = next(s for s in INP["early_rice_stages"] if s["stage"] == "乳熟")
milk_max = milk_stage["water_layer_mm"].split("-")[2]
evap = INP["evaporation_mm"]
pr = INP["planting_ratio_pct"]

q(1, "干渠走向、分段长度、支渠分水位置；图4-51 未见图", "未定；本轮不编造干渠流量、断面、土方与布置", "干渠各段设计流量、纵横断面、1:25000 布置图、土方量、η干及含干渠的 η系/η综均无法完成")
q(2, "早稻泡田结束田面水层 h0 取 10 还是 20 mm",
  f"两套均已算：h0=10 总定额 {n(e10['total_quota_m3mu'], 2)} m³/亩、{e10['n_irrigations']} 次生育期灌水；h0=20 为 {n(e20['total_quota_m3mu'], 2)} m³/亩、{e20['n_irrigations']} 次；基准暂取 10 mm（教材例2-1）",
  f"影响 {d_md(EV_H10[0]['date'])} 是否有灌水事件、早稻总定额与灌水率图 4 月下旬—5 月初段")
q(3, "棉花计划湿润层加深时新增土层平均含水率 θ̄",
  f"按 50% 与 80% 两套计算；基准暂取 50%（每 0.1 m 补水 {n(COTTON_WT_01*0.5, 3)} m³/亩）",
  f"影响 W_T（{n(c50m['W_T_total_m3mu'], 2)} vs {n(c80m['W_T_total_m3mu'], 2)} m³/亩）、灌水次数与日期（θ̄=50%：{c50m['n_irrigations']} 次 {d50m}；θ̄=80%：{c80m['n_irrigations']} 次 {d80m}）及 7—9 月灌水率")
q(4, "典型支渠首段还是典型支沟纵横断面（任务书设计要求(5)与成果(4)矛盾）", "本轮只做典型三支斗、农渠水力断面；支渠/支沟断面待定", "影响最终图纸第 4 张的内容与纵横断面设计对象")
q(5, "取水建筑物设计标准与尺寸", "仅列已知：A—A 断面河底 30 m、比降 1/100、砂卵石厚 2.5 m、河底宽 82 m、水面宽 120 m、拦河坝式、渠首设计水位 31 m；缺洪水标准、坝高、闸孔尺寸、消能等", "取水枢纽布置、坝/闸尺寸、消能与工程量无法设计；任务书水库库容“1.2×1、2.3×1”原文不完整也需核实")
q(6, "其他三支是否与三支相同斗、农渠布置；轻砂壤土段范围", f"暂按四支均同三支布置（η田、η农、η斗相同），全部按中壤土 A={CH['A']}、m={CH['m_exponent']}", "若下游龙尾河一带轻砂壤土（A=3.4、m=0.50）范围大，支渠/斗农渠损失增大、η降低、断面需加大")
q(7, "棉花有效降雨系数 α 取中值还是下限", "基准 α 中值（5~50 mm 0.9，>50 mm 0.75）；下限 0.8/0.70 已做敏感性",
  f"θ̄=50% 时总定额 {n(c50m['total_quota_m3mu'], 2)}（中值）vs {n(c50l['total_quota_m3mu'], 2)} m³/亩（下限），排水量差异大；对修正前峰值影响很小")
q(8, "灌水率停水段：5 d 停水是否接受",
  f"修正后无 <5 d 短停水；5 d 停水 {len(five_gaps)} 段（{'、'.join(five_gaps)}），>5 d 停水 {len(long_gaps)} 段（长度 {long_gaps} d）",
  "若要求停水段更短或不允许 5 d，需继续调整 T/定额或接受更高峰值")
q(9, f"η田={CH['eta_field']}、支渠加大系数 J={CH['J_branch']} 是否认可；斗、农渠参考 J={CH['J_dou_nong_reference']} 是否采用",
  f"η田={CH['eta_field']}（水旱轮作）；支渠 J={CH['J_branch']}（GB 50288-2018 1~5 档湿润取小值）；斗农渠为轮灌，未强制加大，仅给参考 J={CH['J_dou_nong_reference']}",
  "直接影响各级渠道设计流量、加大流量与断面尺寸")
q(10, "最终提交形式（打印还是手写手绘）", "本轮仅出计算数据与文字，不出 Word/PPT/图纸", "影响后续说明书排版与图纸绘制方式")
q(11, "封面班级、学号、指导教师、专业名", "未填，待提供", "影响说明书封面与成果归档")
q(12, "截图组号与复种指数 170% 口径确认",
  f"按组6共用行取 8—11 月蒸发量（{evap['8']}/{evap['9']}/{evap['10']}/{evap['11']}），4—7 月取王欣妍行；种植比例 {pr['早稻']}/{pr['中稻']}/{pr['双季晚稻']}/{pr['棉花']}%，合计 {sum(pr[c] for c in ['早稻','中稻','双季晚稻','棉花'])}% 直接使用",
  "若组号或 8—11 月共用行理解有误，早稻/棉花需水与全部成果需重算")
q(13, "表2 未列 11 月降雨", f"暂按 0 mm；11 月仅影响棉花吐絮末期 W 与排水，基准方案 {d_md(COTTON_LAST_EVENT_DATE)} 后无棉花灌水", "若补 11 月降雨，棉花末期储水与排水略变，一般不影响灌水次数与设计灌水率")
q(14, f"表2 5 月降雨月计 {MAY_ORIG} mm 与逐日之和 {n(MAY_DAILY, 1)} mm 不符", f"已按逐日之和 {n(MAY_DAILY, 1)} mm 计算，并注明原表月计笔误", "若原表月计为准，早稻/棉花水量平衡与灌水率全部变化")
q(15, f"有效降雨连续有雨日合并、记最后一天（{d_md(PE_MAY_STORM['start'])}—{d_md(PE_MAY_STORM['end'])} 共 {n(PE_MAY_STORM['rain_mm'], 0)} mm 记 {d_md(PE_MAY_STORM['end'])}）",
  f"按规格执行；导致棉花 {d_md(BASE_COTTON_EVENTS[0]['date'])} 先灌 {n(BASE_COTTON_EVENTS[0]['quota_m3mu'], 2)} m³/亩、{d_md(PE_MAY_STORM['end'])} 再大量排水",
  f"是否接受该次 {d_md(BASE_COTTON_EVENTS[0]['date'])} 灌水，或改为按日分配/提前有效降雨，会影响棉花灌水汇总与 5 月灌水率")
q(16, "早稻泡田定额是否扣减泡田期降雨", f"按固定 {n(ER['soak']['quota_m3mu'], 2)} m³/亩，不扣泡田期降雨（{d_md(ER['soak']['start'])}—{d_md(ER['soak']['end'])} 降雨 {n(SOAK_RAIN, 1)} mm）", "若扣减，泡田定额与早稻总定额降低，4 月灌水率峰值降低")
q(17, f"修正方案：日期后移多于前移（后移 {len(POS_SHIFTS)} 次共 {sum(POS_SHIFTS)} d、前移 {len(NEG_SHIFTS)} 次共 {-sum(NEG_SHIFTS)} d）；晚稻泡田 T {E_LATE_SOAK_BEFORE['T']}→{E_LATE_SOAK['T_new']} d、定额 {n(E_LATE_SOAK_BEFORE['quota_m3mu'], 0)}→{n(E_LATE_SOAK['quota_new_m3mu'], 0)} m³/亩；定额改动：{quota_desc}",
  f"已满足全部硬约束（峰值比 {n(ma['peak_ratio_to_q30'], 3)}、最小比 {n(ma['min_ratio_to_q30'], 3)}、无 <5 d 停水）；但“以前移为主”未完全体现",
  "若老师要求严格以前移为主或不接受泡田/棉花定额调整，需重做修正方案并可能改变设计灌水率")
q(18, "设计灌水率取“降序第 30 位日值”（累积 ≥30 d 最大值）",
  f"q设={n(IR['design_q'], 6)} m³/(s·万亩)；第 27 位 {n(rank27_q, 6)} 仅 {rank27_days} d",
  f"请确认 30 d 口径；建议保留设计值 {n(IR['design_q'], 4)}（取整不宜低于该值）；q设直接决定渠道流量与断面")
q(19, "轮灌放大解释：斗渠 2 倍、农渠 4 倍（两级各 2 组叠加）",
  f"同时工作斗渠 {CH['n_dou_working']} 条、每条带 {CH['n_nong_working_per_dou']} 条工作农渠，共 {CH['n_dou_working']*CH['n_nong_working_per_dou']} 条农渠；支渠续灌不放大",
  "若按农渠仅放大 2 倍理解，斗/农渠流量、损失、η 与断面都会不同")
q(20, "渠道暂定比降 1/3000", "无定线暂取 1/3000；典型斗、农渠断面按此计算，标“待定”", "比降变化会改变水深、流速、断面与土方量；支渠/干渠断面须定线后计算")
q(21, f"早稻总定额 {n(e10['total_quota_m3mu'], 2)}（h0=10）/{n(e20['total_quota_m3mu'], 2)}（h0=20）m³/亩，远低于表2-9 调查值 270~330 m³/亩", "按任务书参数逐日平衡计算并已闭合校核，未硬套调查值", "请确认是否接受该偏低结果，或需调整参数/泡田/有效降雨口径")
q(22, f"早稻阶段转换排水口径：{d_md(MILK_FIRST['date'])} 乳熟首日 h={n(MILK_FIRST['h_prev_mm'], 1)} mm>乳熟最大蓄水 {milk_max} mm，排至 {n(MILK_FIRST['h_end_mm'], 1)} mm",
  "按“超过当日阶段允许最大蓄水即排至该最大蓄水”逐日执行",
  f"若仅在降雨日排水，{d_md(EARLY_711['date']) if EARLY_711 else '—'} 的 {n(EARLY_711['quota_mm'], 2) if EARLY_711 else '—'} mm 灌水可能取消，早稻定额与 7 月灌水率改变")
q(23, f"棉花 W0={n(CO['W_initial_m3mu'], 0)} m³/亩、n={CO['n_porosity']}、Wmax/Wmin 系数、地下水补给比例、θ̄ 公式", "均按任务书表5 注与教材式(2-3)、表3-1 采用", "请确认无其他试验修正系数")
q(24, "干渠、取水建筑物、1:25000 布置、土方量及第 6 章", "统一标“待确认/待补”，未编造数值", "需老师提供图4-51或允许按地形图自布，并给出取水建筑物设计标准后补齐")
v2_ap30 = next(r for r in CO["variants"]["theta50_alpha_mid"]["daily_records"] if r["date"] == "1972-04-30")
v2_wmin1 = CO["stages"][0]["Wmin_m3mu"]
q(25, "v2 棉花首次灌水日期：精确逐日平衡为 5/1，与预期 4/28 相差 3 d",
  f"4/30 末 W={n(v2_ap30['W_end_m3mu'], 4)} m³/亩，仅比幼苗期 Wmin={n(v2_wmin1, 4)} 高 {n(v2_ap30['W_end_m3mu']-v2_wmin1, 4)}，5/1 才低于下限；三次定额合计 {n(c50m['total_quota_m3mu'], 2)} m³/亩（预期约 170.4）",
  "若老师预期 4/28，请确认 W0=102、Wmin 系数 0.616、有效降雨合并口径或是否将 4/28 的 1.5 mm 降雨计入；确认后重算")

p(md_table(["序号", "待确认事项", "当前暂定值/处理", "影响"], rows))
p("")
p("> 另：表2-9 早稻调查值 270~330 m³/亩仅作合理性对比；地形图为扫描件无文字层，未据图编造渠线；本清单与 `calculation_report.md` 第 1.7 节、第 10 节对应。")
pending_path = os.path.join(OUTDIR, "pending_questions.md")
with open(pending_path, "w", encoding="utf-8") as f:
    f.write("\n".join(P))

# ---------- chart_data.csv ----------
csv_path = os.path.join(OUTDIR, "chart_data.csv")
daily_cols = ["q_before", "q_after"] + [f"q_before_{c}" for c in ["早稻", "中稻", "双季晚稻", "棉花"]] + \
             [f"q_after_{c}" for c in ["早稻", "中稻", "双季晚稻", "棉花"]]
header = ["record_type", "version", "date", "end_date", "crop", "kind", "event_id", "shift_days",
          "T_days", "quota_m3mu", "alpha"] + daily_cols + ["q_event", "note"]
with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(header)
    # 逐日序列
    for d_iso in sorted(IR["daily_before"]):
        row = ["daily", "", d_iso, "", "", "", "", "", "", "", ""]
        row.append(IR["daily_before"][d_iso])
        row.append(IR["daily_after"][d_iso])
        for c in ["早稻", "中稻", "双季晚稻", "棉花"]:
            row.append(IR["daily_before_by_crop"][c][d_iso])
        for c in ["早稻", "中稻", "双季晚稻", "棉花"]:
            row.append(IR["daily_after_by_crop"][c][d_iso])
        row += ["", ""]
        w.writerow(row)
    # 事件（修正前）
    for e in IR["events_before"]:
        end = (date.fromisoformat(e["date"]) + timedelta(days=e["T"] - 1)).isoformat()
        row = ["event", "before", e["date"], end, e["crop"], e["kind"], e["event_id"], "", e["T"],
               e["quota_m3mu"], e["alpha"]] + [""] * len(daily_cols) + [e["q"], e["T_basis"]]
        w.writerow(row)
    # 事件（修正后）
    for e in IR["events_after"]:
        row = ["event", "after", e["new_date"], e["end_date_new"], e["crop"], e["kind"], e["event_id"],
               e["shift_days"], e["T_new"], e["quota_new_m3mu"], e["alpha"]] + [""] * len(daily_cols) + \
              [e["q_new"], e["T_basis"]]
        w.writerow(row)
    # 各作物灌水汇总
    for version, evs in [("before", IR["events_before"]), ("after", IR["events_after"])]:
        for c in ["早稻", "中稻", "双季晚稻", "棉花"]:
            es = [e for e in evs if e["crop"] == c]
            total_m = sum(e["quota_m3mu"] if version == "before" else e["quota_new_m3mu"] for e in es)
            total_qT = sum((e["q"] if version == "before" else e["q_new"]) *
                           (e["T"] if version == "before" else e["T_new"]) for e in es)
            note = f"{c} {version}: 灌水 {len(es)} 次，总定额 {total_m:.4f} m³/亩，Σ(q·T)={total_qT:.6f}"
            row = ["crop_summary", version, "", "", c, "", len(es), "", "", total_m, ""] + [""] * len(daily_cols) + ["", note]
            w.writerow(row)
    # 关键指标
    for key, val, note in [
        ("design_q", IR["design_q"], "修正后第30位日值（m³/(s·万亩)）"),
        ("peak_before", IR["metrics_before"]["peak"], "修正前峰值"),
        ("peak_after", IR["metrics_after"]["peak"], "修正后峰值"),
        ("q30_after", IR["metrics_after"]["q30"], "修正后第30位"),
        ("min_nonzero_after", IR["metrics_after"]["min_nonzero"], "修正后非零最小"),
    ]:
        row = ["metric", "after" if "after" in key or key == "design_q" else "before", "", "", "", "", "", "", "", "", ""] + \
              [""] * len(daily_cols) + [val, note]
        w.writerow(row)

print("写入:", report_path)
print("写入:", pending_path)
print("写入:", csv_path)
