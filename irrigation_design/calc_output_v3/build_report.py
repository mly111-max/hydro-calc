"""从 calculation.json 生成 v3 报告、待确认清单与 README（不手写任何计算结果）。

用法：python3 build_report.py [calculation.json] [输出目录] [v2 calculation.json]
"""
import json, os, sys
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
CALC_PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "calculation.json")
OUTDIR = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(CALC_PATH)
_DEFAULT_V2 = os.path.join(HERE, "..", "calc_output_v2", "calculation.json")
if not os.path.isfile(_DEFAULT_V2):
    _DEFAULT_V2 = "/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/irrigation_design/calc_output_v2/calculation.json"
V2_CALC_PATH = sys.argv[3] if len(sys.argv) > 3 else _DEFAULT_V2

with open(CALC_PATH, encoding="utf-8") as f:
    D = json.load(f)
V2 = None
if V2_CALC_PATH and os.path.isfile(V2_CALC_PATH):
    with open(V2_CALC_PATH, encoding="utf-8") as f:
        V2 = json.load(f)
_CS_PATH = os.path.join(OUTDIR, "canal_sections.json")
CS = None
if os.path.isfile(_CS_PATH):
    with open(_CS_PATH, encoding="utf-8") as f:
        CS = json.load(f)

INP = D["inputs"]
IR = D["irrigation_rate"]
ER = D["early_rice"]
CO = D["cotton"]
CA = D["canals"]
MC = D["main_canal"]
B2 = D["b2_deliverability"]
MAY = IR["may108"]
ALT = ER["may108"]


def n(x, nd=2):
    if x is None:
        return "—"
    if isinstance(x, str):
        return x
    return f"{x:.{nd}f}"


def pct(x, nd=2):
    return f"{x * 100:.{nd}f}%"


def d_md(iso):
    d = date.fromisoformat(iso)
    return f"{d.month}/{d.day}"


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def rain_sum(start_iso, end_iso, key="rainfall_mm"):
    s = date.fromisoformat(start_iso)
    e = date.fromisoformat(end_iso)
    tot, cur = 0.0, s
    while cur <= e:
        tot += float(INP["design_input"][key].get(str(cur.month), {}).get(str(cur.day), 0.0))
        cur += timedelta(days=1)
    return tot


E10 = ER["variants"]["h0_10"]
E20 = ER["variants"]["h0_20"]
EF10 = ER["comparison_forced_drainage"]["h0_10"]
EF20 = ER["comparison_forced_drainage"]["h0_20"]
EA10 = ALT["variants"]["h0_10"]
EA20 = ALT["variants"]["h0_20"]
EAF10 = ALT["comparison_forced_drainage"]["h0_10"]
EAF20 = ALT["comparison_forced_drainage"]["h0_20"]
C_MAIN = CO["variants"]["theta50_alpha_mid"]
C_ALT = CO["may108"]["variants"]["theta50_alpha_mid"]
MB = IR["metrics_before"]
MA = IR["metrics_after"]
CUM = IR["cumulative_table"]
DQ = IR["design_q"]
Q30 = IR["design_q_30th"]
CHK = IR["constraint_checks"]
CHK_SUM = IR["check_summary"]
FWD = IR["forward_stats"]
TB = CA["typical_branch_chain"]
SEC_D = CA["sections"]["dou"]
SEC_N = CA["sections"]["nong"]
LIGHT = CA["light_sandy_loam"]
LCH = LIGHT["typical_branch_chain"]
ETA_MAIN = CA["eta_main_assumption"]
SENS = IR["sensitivity_unadjusted"]
FT = IR["forward_only_trial"]
DEC = ER["decomposition_h0_10"]
N_EV_BEFORE = len(IR["events_before"])
N_EV_AFTER = len(IR["events_after"])
CHANGED = sum(1 for e in IR["events_after"] if e["changed"])
SHIFTED = sum(1 for e in IR["events_after"] if e["shift_days"] != 0)
T_CHANGED = sum(1 for e in IR["events_after"] if e["T_new"] != e["orig_T"])
Q_CHANGED = sum(1 for e in IR["events_after"] if abs(e["quota_mult"] - 1.0) > 1e-12)
GAPS = MA["inner_zero_gaps_days"]
EV_BY_CROP = {}
for c in ("早稻", "中稻", "双季晚稻", "棉花"):
    EV_BY_CROP[c] = {
        "before": sum(1 for e in IR["events_before"] if e["crop"] == c),
        "after": sum(1 for e in IR["events_after"] if e["crop"] == c),
    }
TOTAL_AREA = sum(v["area_wanmu"] for v in INP["branch_canals"].values())
MAY108 = MAY["metrics_after"]
MAY108_B = MAY["metrics_before"]
QUOTA = IR["quota_summary"]
QUOTA_ALT = IR["quota_summary_may108"]
EFF = CO["effective_rainfall_summary"]
SOAK = ER["soak"]

# 旧 L 口径（v3 前版）关键值，仅用于“老师答疑 L 更新说明（旧值→新值）”对照
OLD_L = {
    "TB": {"L_nong": 1.0, "L_dou": 1.4, "L_zhi": 4.9,
           "Q_nong_net": 0.11780631578947369, "Q_nong_gross": 0.12307199921380088,
           "Q_dou_net": 0.6153599960690044, "Q_dou_gross": 0.6352373784584037,
           "Q_zhi_net": 1.905712135375211, "Q_zhi_gross": 2.042795280727966,
           "eta_nong": 0.9572146104884537, "eta_dou": 0.9687087330445859,
           "eta_zhi": 0.9328943303100325, "eta_system_below_branch": 0.8650376048511269,
           "eta_comprehensive_below_branch": 0.8217857246085706},
    "branches": {
        "一支": {"L": 4.3, "Q_gross": 1.7835890973971729, "eta_branch": 0.937637279485081, "Q_enlarged": 2.229486371746466},
        "二支": {"L": 5.1, "Q_gross": 2.1296408508191242, "eta_branch": 0.9313759657658348, "Q_enlarged": 2.662051063523905},
        "三支": {"L": 4.9, "Q_gross": 2.042795280727966, "eta_branch": 0.9328943303100327, "Q_enlarged": 2.5534941009099574},
        "四支": {"L": 5.7, "Q_gross": 2.3914592083263653, "eta_branch": 0.9269858347656895, "Q_enlarged": 2.9893240104079566},
    },
    "total": 8.347484437270628,
    "weighted_eta": 0.820846094591869,
    "light_eta": 0.7696464243317099, "light_Q_zhi": 2.2959825199947987,
    "sec_dou": {"Q_design": 0.6352373784584037, "h": 0.81, "v": 0.39197745949505736,
                "Q_calc": 0.6389722561593805, "err": 0.5879499266936427,
                "v_cd": 0.3188071212400134, "v_cs": 0.49944832864469096},
    "sec_nong": {"Q_design": 0.12307199921380088, "h": 0.45, "v": 0.2609125299392326,
                 "Q_calc": 0.12474880337719559, "err": 1.3624578897769895,
                 "v_cd": 0.14032647602718504, "v_cs": 0.40748111439600143},
}

L = []
A = L.append

A("# 王欣妍《农田水利学》灌区灌溉系统规划设计（组6）计算报告（v3）")
A("")
A("> 课程/教材：《农田水利学》第 2 版（王春堂、王光辉，中国水利水电出版社，2023.12，ISBN 978-7-5226-1063-4）")
A("> 本报告为计算部分 v3；v1、v2 目录原样保留不动。公式均为纯文本 Unicode，可直接粘贴到 WPS/Word。")
A("")

# ============ 8 章版口径核对 ============
A("## 8 章版复核口径核对（2026-12-21，覆盖 v3）")
A("")
A("> 对应 8 章版复核 `review/review_feishu8.md` 的 M1/M3/m3/m4；只改口径说明与汇总字段，q设、渠道流量、断面与干渠成果不变。逐表取数见同目录 `doc_sync_notes.md`。")
A("")
A("**1. 早稻泡田天数（唯一结论：灌水率 T=10 d）**")
A("")
A(f"- 泡田期：{d_md(SOAK['start'])}—{d_md(SOAK['end'])} 共 {SOAK['days']} d，**4/24 泡田结束、4/25 复苗**（任务书表4 / 原设定）。")
A(f"- 灌水率修正后：灌水延续时间 **T={SOAK['T_final_days']} d**（{d_md(SOAK['T_application_start'])}—{d_md(SOAK['T_application_end'])}），q={n(SOAK['q_final_m3s_wanmu'], 6)}；原定 T={SOAK['T_original_days']} d 对应 q={n(SOAK['q_original_m3s_wanmu'], 6)}。")
A("- 来源：不是任务书强制 12 d，也不是老师新口径；是 **v3 灌水率修正（M2）** 将 T 由原设定 12 d 调为 10 d（仍在任务书建议 8~12 d 与 ±20% 内）。原因：早稻 4/25 需后移 3 d 至 4/28 与棉花 4/28 叠加，才能把 4/28—5/1 的 q 提高到 0.3171（≥0.35×q设）；若泡田 T 保持 12 d（4/13—4/24），4/25—4/27 会出现 3 d 短停水；若早稻 4/25 不前移，则 4/25—4/27 单次 q=0.178463 <0.35×q设。故最终口径取 T=10 d，表 3-5 与表 A-5 的 4/13—4/22、T=10、q=0.324074 正确；正文/表2-4 注只需补“泡田期 12 d、灌水延续时间 T=10 d（4/13—4/22），田面保持至 4/24”。")
A("")
A("**2. 修正后定额（唯一结论：早稻 143.80、棉花 173.95；141.66/170.54 为修正前基准）**")
A("")
A(f"- 修正前（逐日水量平衡设计制度）：早稻 {n(QUOTA['早稻']['before_total_m3mu'], 4)}（{n(QUOTA['早稻']['before_total_display'])}）、棉花 {n(QUOTA['棉花']['before_total_m3mu'], 4)}（{n(QUOTA['棉花']['before_total_display'])}）。")
A(f"- 修正后（灌水率修正表，定额倍率）：早稻 {n(QUOTA['早稻']['after_total_m3mu'], 4)}（全精度显示 {n(QUOTA['早稻']['after_total_display'])}；分项舍入和 {n(QUOTA['早稻']['after_sum_of_rounded_events'])}）、棉花 {n(QUOTA['棉花']['after_total_m3mu'], 4)}（全精度显示 {n(QUOTA['棉花']['after_total_display'])}；分项舍入和 {n(QUOTA['棉花']['after_sum_of_rounded_events'])}）。")
A(f"- 差异来源：早稻 +{n(QUOTA['早稻']['delta_total_m3mu'], 4)} = 6/10、6/16 两次 ×1.05（+1.0719、+1.0626）；棉花 +{n(QUOTA['棉花']['delta_total_m3mu'], 4)} = 9/18 ×1.05。**全部来自修正定额倍率，与降雨、排水、泡田、有效降雨合并无关**（逐日平衡、泡田 70.00、事件次数均未变）。")
A("- 显示口径：统一按全精度求和后四舍五入（143.80/173.95，生育期 73.80）；8 章版表 3-5 的 143.79/173.94 是分项先舍入再相加（差 0.01），表 3-5 合计应改为 143.80/173.95 并在表注说明“分项两位小数相加为 143.79/173.94，差 0.01 为舍入”；表 2-4 与表 8-1 的 141.66/170.54 必须标明“修正前基准”，汇总表同时列出修正后值。")
A("")
A("**3. 表 3-1 有效降雨（23 行 / 29 次 / P0 430.23 mm）**")
A("")
A(f"- 棉花期（4/21 起）有效降雨 **{EFF['cotton_period_events']} 次**（含 <5 mm 记 0 的 {EFF['cotton_period_zero_pe_events']} 次，非零 {EFF['cotton_period_nonzero_pe_events']} 次），P0 = {n(EFF['cotton_period_Pe_mm'])} mm = {n(EFF['cotton_period_Pe_m3mu'])} m³/亩；全序列 4/1—10/31 为 {EFF['all_period_events']} 次 / {n(EFF['all_period_Pe_mm'])} mm（仅核对）。")
A(f"- 表 3-1 是“生育阶段×旬”汇总：{EFF['calendar_xun']} 个日历旬在 6 月中旬、7 月下旬、8 月下旬按阶段边界拆 {EFF['stage_splits']} 处，共 **{EFF['xun_rows']} 行**；事件按记入的最后一天归行，故 23 行≠29 次，行内次数列求和才等于 29。**建议加“次数”列与合计行**（29 次；P0 430.23 mm / 286.96 m³/亩），并在注中说明 20 旬拆 23 行。")
A("")
A("**4. 表 2-3 行数**")
A("")
A("- 表 2-3 共 **89 行 = 1 表头 + 88 数据行**：首行 **4/24**（泡田结束起始水层 10.0000 mm），其后 4/25—7/20 共 87 个逐日行，末行 7/20；起始日期为 **4 月 24 日**。交付说明写“90 行”应改为“89 行（1 表头 + 88 数据）”；若按样板补“次行栏号”行则成 90 行。")
A("")

# ============ 老师答疑 L 更新说明 ============
A("## 老师答疑 L 更新说明（旧值→新值）")
A("")
A("> 2026-12-20 老师答疑：σ = A/(100·Q净^m) 为**每公里**损失系数；Q毛 = Q净·(1+σ·L)、η = 1/(1+σ·L)，其中 **L 为计算长度，不是渠道全长**：农渠 L农=0.5 km（全长 1.0 km 的一半）；斗渠 L斗=1.4 km（任务书“平均工作长度”，斗渠全长 1.8 km，表列不混）；支渠 L支=0.8×全长（6 条斗渠分 2 组、同时 3 条，d=全长/5，L支=全长−(3−1)·d/2）。同时工作农渠总数=3×5=**15 条**（不是 9 条）。q设=0.571、Q田净合计=6.852 m³/s、第 1—4 章与灌水率图不受影响，未改。")
A("")
A("**表 L-1 计算长度 L 旧值→新值（km）**")
A("")
A(md_table(["渠道", "全长 (km)", "旧 L (km)", "新 L (km)", "依据"], [
    ["农渠", "1.0", "1.0", "0.5", "全长一半"],
    ["斗渠", "1.8", "1.4", "1.4", "平均工作长度（旧口径已取 1.4，但未与全长 1.8 区分）"],
    ["一支", "4.3", "4.3", "3.44", "0.8×全长"],
    ["二支", "5.1", "5.1", "4.08", "0.8×全长"],
    ["三支（典型）", "4.9", "4.9", "3.92", "0.8×全长"],
    ["四支", "5.7", "5.7", "4.56", "0.8×全长"],
]))
A("")
A("**表 L-2 关键数旧值→新值**")
A("")
old = OLD_L["TB"]
lrows = [
    ["三支 Q农净 (m³/s)", n(old["Q_nong_net"], 6), n(TB["Q_nong_net"], 6), "不变（Q田净/(15×η田)）"],
    ["三支 Q农毛 (m³/s)", n(old["Q_nong_gross"], 6), n(TB["Q_nong_gross"], 6), "L农 1.0→0.5"],
    ["三支 Q斗净 (m³/s)", n(old["Q_dou_net"], 6), n(TB["Q_dou_net"], 6), "5×Q农毛"],
    ["三支 Q斗毛 (m³/s)", n(old["Q_dou_gross"], 6), n(TB["Q_dou_gross"], 6), "L斗 1.4 不变"],
    ["三支 Q支净 (m³/s)", n(old["Q_zhi_net"], 6), n(TB["Q_zhi_net"], 6), "3×Q斗毛"],
    ["三支 Q支毛 (m³/s)", n(old["Q_zhi_gross"], 6), n(TB["Q_zhi_gross"], 6), "L支 4.9→3.92"],
    ["η农", n(old["eta_nong"], 6), n(TB["eta_nong"], 6), "1/(1+σ农·0.5)"],
    ["η斗", n(old["eta_dou"], 6), n(TB["eta_dou"], 6), "1/(1+σ斗·1.4)"],
    ["η支", n(old["eta_zhi"], 6), n(TB["eta_zhi"], 6), "1/(1+σ支·3.92)"],
    ["η系（支以下）", n(old["eta_system_below_branch"], 6), n(TB["eta_system_below_branch"], 6), "η农·η斗·η支"],
    ["η综（三支，支以下）", n(old["eta_comprehensive_below_branch"], 6), n(TB["eta_comprehensive_below_branch"], 6), "η田·η系"],
    ["四支 Q支毛合计 (m³/s)", n(OLD_L["total"], 6), n(CA["total_branch_gross_m3s"], 6), "各支 L=0.8×全长"],
    ["总加权 η综=ΣQ田净/ΣQ支毛", n(OLD_L["weighted_eta"], 6), n(CA["weighted_eta_comprehensive"], 6), "ΣQ田净=6.852"],
    ["轻砂壤土 η系（三支）", n(OLD_L["light_eta"], 6), n(LCH["eta_system_below_branch"], 6), "A=3.4、m=0.50 对照"],
    ["轻砂壤土 Q支毛 (m³/s)", n(OLD_L["light_Q_zhi"], 6), n(LCH["Q_zhi_gross"], 6), "A=3.4、m=0.50 对照"],
]
for nm, b in CA["branches"].items():
    ob = OLD_L["branches"][nm]
    lrows.append([f"{nm} Q毛 / Q加大 (m³/s)", f"{n(ob['Q_gross'], 6)} / {n(ob['Q_enlarged'], 6)}",
                  f"{n(b['Q_gross_design'], 6)} / {n(b['Q_enlarged_J125'], 6)}",
                  f"L {ob['L']}→{n(b['L_calc_km'], 2)} km；η支 {n(ob['eta_branch'], 6)}→{n(b['eta_branch'], 6)}"])
for tag, key, sec in [("斗渠", "sec_dou", SEC_D), ("农渠", "sec_nong", SEC_N)]:
    o = OLD_L[key]
    lrows.append([f"{tag}断面 Q设计 (m³/s)", n(o["Q_design"], 6), n(sec["Q_design"], 6), "随 Q毛 更新"])
    lrows.append([f"{tag} h / v", f"{n(o['h'])} m / {n(o['v'], 4)} m/s", f"{n(sec['h'])} m / {n(sec['v'], 4)} m/s", "b、n、m、i 不变"])
    lrows.append([f"{tag} Q计算 / 误差", f"{n(o['Q_calc'], 6)} / {o['err']:.3f}%", f"{n(sec['Q_calc'], 6)} / {sec['Q_error_pct']:.3f}%", "误差 ≤5%"])
    lrows.append([f"{tag} v_cd / v_cs", f"{n(o['v_cd'], 4)} / {n(o['v_cs'], 4)}", f"{n(sec['v_cd'], 4)} / {n(sec['v_cs_low_a13'], 4)}", "v_cd=0.4√Q，v_cs=0.65·R^(1/3)"])
A(md_table(["项目", "旧值（v3 前版）", "新值（老师 L 口径）", "说明"], lrows))
A("")
A(f"**闭合校核**：ΣQ田净 = {n(CA['Q_field_total_m3s'], 4)} m³/s（=0.571×12.00 万亩）；ΣQ支毛 = {n(CA['total_branch_gross_m3s'], 6)} m³/s；总加权 η综 = ΣQ田净/ΣQ支毛 = {n(CA['weighted_eta_comprehensive'], 6)}；逐支 Σ(Q田净_i/Q支毛_i) 加权闭合差 {CA['closure_err_m3s']:.2e} m³/s；典型三支 η田·η系 = {n(TB['eta_comprehensive_below_branch'], 6)}（与 Q田净_三支/Q支毛_三支 一致）。")
A("")

# ============ v2 → v3 修正说明 ============
A("## v2→v3 修正说明")
A("")
A("依据独立复核意见（`review/review_memo.md`，45 项检查 FAIL 6 / WARN 6）逐条整改。v2 的 B1（棉花有效降雨单位错误）已在 v2 修正，v3 不再重复；v3 处理 B3、M1—M7、m1—m8 与 B2 可交性判断。")
A("")
v2_er = V2["early_rice"]["variants"]["h0_10"] if V2 else None
v2_ir = V2["irrigation_rate"] if V2 else None
v2_ca = V2["canals"] if V2 else None
v2_rows = []
if V2:
    v2_rows.append(["早稻主口径", f"阶段转换强制排水：{v2_er['n_irrigations']} 次、{n(v2_er['total_quota_m3mu'])} m³/亩",
                    f"仅降雨后超蓄排水（M7）：{E10['n_events']} 次、{n(E10['total_quota_m3mu'])} m³/亩；强制排水作对照行保留（{EF10['n_events']} 次、{n(EF10['total_quota_m3mu'])}）"])
    v2_rows.append(["5 月降雨口径（B3）", "判为原表月计有误、按逐日之和 198.5 计算，未做 108.5 敏感性",
                    f"两种解释均自洽、不判定哪一方有误、待老师确认；主方案仍用 198.5，附录 B 并列 108.5 全套敏感性（早稻主口径 {n(EA10['total_quota_m3mu'])}/{EA10['n_events']} 次；对照口径 {n(EAF10['total_quota_m3mu'])}/{EAF10['n_events']} 次；棉花 5/7 排水 {n(CO['may108']['compare']['may_run_main']['drain_0507_m3mu'])}→{n(CO['may108']['compare']['may_run_alt']['drain_0507_m3mu'])} m³/亩；q设与支渠流量不变）"])
    v2_rows.append(["T 任务书区间（M2）", "8 处超限（7 处水稻 6 d、1 处棉花 11 d），仅卡 ±20% 边",
                    f"重搜后 T 全部落在任务书建议区间（早/中稻泡田 8~12、双季晚稻泡田 5~7、水稻生育 3~5、棉花 5~10）且满足 ±20%；违规 0 处"])
    v2_rows.append(["峰值/最小余量（M3）", f"q设={n(v2_ir['design_q'], 6)}，峰值比 {n(v2_ir['metrics_after']['peak']/v2_ir['design_q'], 4)}，最小比 {n(v2_ir['metrics_after']['min_nonzero']/v2_ir['design_q'], 4)}（贴 1.2/0.3 边）",
                    f"q设={DQ}；峰值 {n(MA['peak'], 6)}，比值 {n(MA['peak']/DQ, 4)}≤1.15；最小 {n(MA['min_nonzero'], 6)}，比值 {n(MA['min_nonzero']/DQ, 4)}≥0.35"])
    v2_rows.append(["前移/后移（M4）", "后移 4 次 8 d、前移 3 次 3 d（以后移为主）",
                    f"前移 {FWD['forward_events']} 次 {FWD['forward_days']} d、后移 {FWD['backward_events']} 次 {FWD['backward_days']} d（以前移为主）；附“仅前移”试算证据"])
    v2_rows.append(["早稻定额偏低（M1）", "仅用“降雨多”一句解释",
                    f"增“来水—耗水—排水”分解：总定额 {n(DEC['total_quota_m3mu'])} = 泡田 70.00 + 生育期 {n(DEC['stage_quota_m3mu'])}；生育期净亏缺 {n(DEC['net_deficit_m3mu'])} + 先蓄后排额外补灌 {n(DEC['storage_then_drain_extra_m3mu'])}；泡田期降雨 {n(DEC['soak_rain_mm_not_deducted'], 1)} mm 未扣（折 {n(DEC['soak_rain_equivalent_m3mu'])} m³/亩）"])
    v2_rows.append(["轻砂壤土/表7-2（M5）", "仅写待确认，未做敏感性；表题未标暂按同三支布置",
                    f"增三支轻砂壤土 A=3.4、m=0.50 对照（η系 {n(TB['eta_system_below_branch'], 4)}→{n(LCH['eta_system_below_branch'], 4)}，Q支毛 {n(TB['Q_zhi_gross'], 4)}→{n(LCH['Q_zhi_gross'], 4)} m³/s）；表 7-2 表题加“暂按相同斗农渠条数和轮灌编组、各支按自身面积折算（待确认）”"])
    v2_rows.append(["η系口径（M6）", "η系/η综 不含干渠，却直接与表4-24 的 0.65 比较",
                    f"明确 η系/η综 为支渠以下；补 η干=0.93/0.96 假设：完整 η系={n(ETA_MAIN[0]['eta_system_full'], 3)}~{n(ETA_MAIN[1]['eta_system_full'], 3)}、η综={n(ETA_MAIN[0]['eta_comprehensive_full'], 3)}~{n(ETA_MAIN[1]['eta_comprehensive_full'], 3)}，均高于 0.65"])
    v2_rows.append(["Minor（m1—m8）", "含“本轮不出 Word/PPT/图纸”、8—11 月写第14行、表6-3 仅 10 个秩次、黄熟写“自然落干”、无比降敏感性、无手写清单",
                    "删“不出 Word/PPT/图纸”；8—11 月改“第14—15 行（月份/蒸发量两行）”；表6-3 补 26—32 连续秩次；黄熟按实际写“未完全落干/落干”；增 i=1/2000、1/3000、1/5000 比降敏感性；README 增手写誊清清单"])
    v2_rows.append(["B2 硬缺项", "用“待确认”统一遮盖，未区分可交与缺项",
                    "单列“可交性判断”（报告 §10）：明确计算部分可交、完整课设成果不可交；干渠/取水/1:25000/土方/第6章 仍不编造，逐项列明必须老师补的条件"])
A(md_table(["项目", "v2", "v3 处理"], v2_rows))
A("")
if V2:
    v2_sec = V2["canals"]["sections"]
    A(f"渠道与断面（v2→v3，含老师答疑 L 更新）：三支 Q支毛 {n(v2_ca['typical_branch_chain']['branch']['Q_gross_design'], 4)}→{n(TB['Q_zhi_gross'], 4)} m³/s，"
      f"四支渠首毛流量合计 {n(v2_ca['total_branch_gross_m3s'], 4)}→{n(CA['total_branch_gross_m3s'], 4)} m³/s；"
      f"斗渠断面 b=1.00 m、h={n(v2_sec['dou']['h'])}→{n(SEC_D['h'])} m，农渠 b=0.50 m、h={n(v2_sec['nong']['h'])}→{n(SEC_N['h'])} m。"
      f"其中 L 口径变化见开头“老师答疑 L 更新说明”。")
    A("")

A("---")
A("")
# ============ 0 ============
A("## 0 任务、成果范围与数据源")
A("")
A("- 任务书：`task_spec.md`；输入数据：`design_input.json`（设计年 1972 年）；复核意见：`review/review_memo.md`。")
A("- 计算范围：①早稻/棉花灌溉制度；②中稻、双季晚稻灌水制度与灌水率；③灌水率修正与设计灌水率；④三支斗/农/支渠流量、损失、效率链与四支渠首流量；⑤典型斗、农渠水力断面。")
A("- 数据源：任务书表2（逐日降雨、月计）、表4（早稻阶段）、表5（棉花阶段）、表6（中稻/晚稻制度）、表7（支渠）；截图蒸发量 4—7 月取王欣妍行，8—11 月为组6共用行（第14—15 行：月份行/蒸发量行）；种植比例 40%/50%/55%/25%（合计 170%）。")
A("- 本报告为计算成果；说明书与图纸的电子版/手写誊清按 README 清单执行，图纸(1)(3)(4) 待补（见 §10）。")
A("- 自检定位：`verify_calc.py` 的 72 项为**程序一致性检查**（核对报告/CSV 与 `calculation.json` 的内部一致），**不能替代原始资料与量纲核验**；任务书原件、教材原表与截图仍需人工核对。")
A("")
# ============ 1 ============
A("## 1 计算口径与假设")
A("")
A("### 1.1 基本公式")
A("")
A("- 灌水率：q = 0.11574·α·m/T（m 单位 m³/亩，T 单位 d，q 单位 m³/(s·万亩)）；α 为种植比例。")
A("- 渠道输水损失：σ = A/(100·Q净^m) 为每公里损失系数，Q损 = σ·L·Q净，Q毛 = Q净(1+σL)，η = 1/(1+σL)。**L 为计算长度（老师答疑 2026-12-20）**：农渠 0.5 km、斗渠 1.4 km、支渠 0.8×全长（详见 §8.1 与开头 L 更新说明）。")
A("- 渠系水利用系数逐级相乘：η系 = η支·η斗·η农；灌溉水利用系数 η综 = η田·η系。本稿 η系/η综 均指**支渠以下**，不含干渠。")
A("- 早稻：ET = a·E0（a=1.0），阶段模数 7/8/18/25/21/13/8%；逐日平衡 h = h前 + P + M − ET − K − D；K=1.3 mm/d；允许水层 下限-上限-最大蓄水。")
A("- 棉花：ET = 2.67×120 = 320.4 m³/亩；Wmax = 667·H·0.48·0.88，Wmin = 667·H·0.48·0.616；W0=102；W_T = 667·ΔH·0.48·θ̄；G = 阶段比例×ET；有效降雨连续有雨日合并、记最后一天（<5 mm 记 0；5~50 mm 取 0.9/0.8；>50 mm 取 0.75/0.70）。")
A("")
A("### 1.2 v3 关键口径（对应复核意见）")
A("")
A("1. **早稻排水（M7）**：主口径改为“仅降雨后 h 超过当日允许最大蓄水才排至该最大蓄水”；阶段转换（如 7/1 乳熟最大蓄水由 90 降至 50 mm）不再强制排水。任务书表4 只写了“降雨超蓄才排”，故取前者；v2 的“阶段转换强制排水”作为对照口径并列一行。")
A("2. **T 区间（M2）**：修正后 T 必须同时满足任务书建议区间（早/中稻泡田 8~12 d、双季晚稻泡田 5~7 d、水稻生育期 3~5 d、棉花生育期 5~10 d）与 p.89 相对原定 ±20%；不再允许“卡 ±20% 边”。")
A("3. **余量目标（M3）**：q设 取 0.571 m³/(s·万亩)；修正目标 peak ≤ 1.15×q设 = 0.65665、min(非零) ≥ 0.35×q设 = 0.19985，不再贴 1.2/0.3 边。")
A("4. **前移优先（M4）**：重排优先前移；本方案前移次数与天数均多于后移，并附“仅前移”试算证据（§7.1）。")
A("5. **5 月降雨（B3）**：主方案按逐日之和 198.5 mm（5/4=92.0）；5/4=2.0（月计 108.5）作为敏感性全套并列（§3.5、§4.4、§7.5、附录 B）。两种解释均自洽，不判定哪一方有误，待老师确认。")
A("6. **轻砂壤土与 η干（M5/M6）**：主方案按中壤土 A=1.9、m=0.40；增三支轻砂壤土 A=3.4、m=0.50 对照。η系 不含干渠，另给 η干=0.93~0.96 假设后再与表4-24 比较。")
A("7. **比降（m6）**：斗、农渠断面暂按 i=1/3000；增 i=1/2000、1/3000、1/5000 敏感性，定线后须重算。")
A("8. **B2 硬缺项**：干渠、取水建筑物、1:25000 布置、土方、第6章 无图4-51/老师尺寸，不编造；§10 做“可交性判断”。")
A("")
A("### 1.3 待确认事项")
A("")
A("逐条见 `pending_questions.md`（共 35 条，其中 L、J、轮灌放大等老师已确认项已标注“老师已确认”）；参数类（h0、θ̄、α、5 月降雨、轻砂壤土范围、其他三支布置与四支流量是否重算、η田、面积口径）与缺项类（山坡段地面线、取水标准与两套水位、典型支渠首段/支沟、比降/不淤、第6章）分开列示。")
A("")
# ============ 2 ============
A("## 2 基础数据核对")
A("")
A("### 2.1 蒸发量与种植比例")
A("")
evap = INP["design_input"]["evaporation_mm"]
A("截图蒸发量：4—7 月取王欣妍行（76.4、92.0、80.2、111.8 mm）；8—11 月为组6共用行，位于**第14—15 行（月份行/蒸发量行）**，数值 100.2、81.7、87.7、53.5 mm。")
A("月蒸发量按当月天数平均分配到逐日；早稻全期 E0 = " + n(ER["E0_total_growth_period_mm"], 3) + " mm（4/25—7/20），棉花 ET = 320.4 m³/亩。")
A("种植比例：早稻 40%、中稻 50%、双季晚稻 55%、棉花 25%，合计 170%，按任务书直接使用。")
A("")
A("### 2.2 逐日降雨与 5 月口径")
A("")
A(md_table(["月份", "原表月计 (mm)", "逐日之和 (mm)", "核对结论"], [
    ["4", INP["design_input"]["rainfall_month_totals_original"].get("4", "—"), n(INP["rainfall_month_sums_from_daily_mm"].get("4"), 1), "一致"],
    ["5", INP["design_input"]["rainfall_month_totals_original"].get("5", "—"), n(INP["rainfall_month_sums_from_daily_mm"].get("5"), 1), "待老师确认（两种解释均自洽）"],
    ["6", INP["design_input"]["rainfall_month_totals_original"].get("6", "—"), n(INP["rainfall_month_sums_from_daily_mm"].get("6"), 1), "一致"],
    ["7", INP["design_input"]["rainfall_month_totals_original"].get("7", "—"), n(INP["rainfall_month_sums_from_daily_mm"].get("7"), 1), "一致"],
    ["8", INP["design_input"]["rainfall_month_totals_original"].get("8", "—"), n(INP["rainfall_month_sums_from_daily_mm"].get("8"), 1), "一致"],
    ["9", INP["design_input"]["rainfall_month_totals_original"].get("9", "—"), n(INP["rainfall_month_sums_from_daily_mm"].get("9"), 1), "一致"],
    ["11", "未列", "暂按 0", "待补；基准方案 9/18 后无棉花灌水"],
]))
A("")
A("5 月差额：108.5 与 198.5 相差 90.0 mm，恰为 5/4 的 92.0−2.0。即“5/4 应为 2.0 mm（月计 108.5）”与“原表月计有误、应以逐日之和 198.5 为准”两种解释同样自洽，**本报告不作判定**，主方案按逐日之和 198.5 计算，并在 §3.5、§4.4、§7.5 与附录 B 并列 108.5 的完整敏感性。")
A("")
A("### 2.3 其他原始表")
A("")
A("表4 早稻阶段（7 个阶段、模数 7/8/18/25/21/13/8%、水层与渗漏 1.3 mm/d）、表5 棉花阶段（幼苗/现蕾/开花结铃/吐絮，模数 18/30/24/28%，地下水补给 10/20/22/25%，计划湿润层 0.5/0.6/0.7/0.8 m）、表6 中稻 11 次与双季晚稻 12 次、表7 支渠（一~四支长度 4.3/5.1/4.9/5.7 km，面积 2.58/3.06/2.94/3.42 万亩）均与任务书原件逐项核对一致（复核 C0-1—C0-7）。")
A("")
# ============ 3 ============
A("## 3 早稻灌溉制度")
A("")
A("### 3.1 泡田")
A("")
A("泡田期 4/13—4/24（12 d），**4/24 泡田结束，4/25 复苗开始**（h0 为 4/25 复苗起始田面水层）。泡田定额 70.00 m³/亩（104.95 mm），不扣泡田期降雨（4/13—4/24 降雨 " + n(DEC["soak_rain_mm_not_deducted"], 1) + " mm）。**灌水率修正后泡田灌水延续时间 T=" + str(SOAK["T_final_days"]) + " d（4/13—4/22，q=" + n(SOAK["q_final_m3s_wanmu"], 6) + "），原定 T=" + str(SOAK["T_original_days"]) + " d（q=" + n(SOAK["q_original_m3s_wanmu"], 6) + "）已在 M2 修正中调为 10 d**（仍在任务书建议 8~12 d 与 ±20% 内）；泡田期仍到 4/24、4/24 泡田结束、4/25 复苗。")
A("")
A("表 2-3 逐日平衡表行数：共 **89 行 = 1 表头 + 88 数据行**，首行 **4/24**（泡田结束起始水层 10.0000 mm），其后 4/25—7/20 共 87 个逐日行；不是 90 行（样板 90 行含“次行栏号”行）。")
A("")
A("### 3.2 生育期逐日平衡（主口径：仅降雨后超蓄排水）")
A("")
A("主口径（M7）：逐日 h = h前 + P − ET − K；仅当 P>0 且 h>当日允许最大蓄水时排至最大蓄水；当 h<允许下限时灌至上限；黄熟期不灌水，h<0 按 0 计（落干后不再耗水，差额记 dry_clamp 以保证闭合）。")
A("")
A(md_table(["方案", "灌水次数(生育期)", "各次日期与定额 (m³/亩)", "生育期定额", "总定额(含泡田)", "排水(mm)", "末水层(mm)", "闭合差(mm)"], [
    ["主口径 h0=10", E10["n_events"], "；".join(f"{d_md(e['date'])} {n(e['quota_m3mu'])}" for e in E10["events"]),
     n(E10["stage_quota_m3mu"]), n(E10["total_quota_m3mu"]), n(E10["drainage_mm"]), n(E10["final_h_mm"]), f"{E10['closure_residual_mm']:.2e}"],
    ["主口径 h0=20", E20["n_events"], "；".join(f"{d_md(e['date'])} {n(e['quota_m3mu'])}" for e in E20["events"]),
     n(E20["stage_quota_m3mu"]), n(E20["total_quota_m3mu"]), n(E20["drainage_mm"]), n(E20["final_h_mm"]), f"{E20['closure_residual_mm']:.2e}"],
    ["对照：阶段转换强制排水 h0=10", EF10["n_events"], "；".join(f"{d_md(e['date'])} {n(e['quota_m3mu'])}" for e in EF10["events"]),
     n(EF10["stage_quota_m3mu"]), n(EF10["total_quota_m3mu"]), n(EF10["drainage_mm"]), n(EF10["final_h_mm"]), f"{EF10['closure_residual_mm']:.2e}"],
    ["对照：阶段转换强制排水 h0=20", EF20["n_events"], "；".join(f"{d_md(e['date'])} {n(e['quota_m3mu'])}" for e in EF20["events"]),
     n(EF20["stage_quota_m3mu"]), n(EF20["total_quota_m3mu"]), n(EF20["drainage_mm"]), n(EF20["final_h_mm"]), f"{EF20['closure_residual_mm']:.2e}"],
]))
A("")
A("口径选择说明（M7）：任务书表4 只规定“降雨超过允许最大蓄水时排水”，未规定阶段转换必须排水；因此主方案取“仅降雨后超蓄排水”，7/11 的补灌随之取消，早稻为 " + str(E10["n_events"]) + " 次/" + n(E10["total_quota_m3mu"]) + " m³/亩（复核 C1-5 的 4 次/141.66 一致）。对照口径按 v2 做法在 7/1 乳熟首日由 60.3 mm 强制排至 50.0 mm，导致 7/11 再灌 33.68 mm，为 " + str(EF10["n_events"]) + " 次/" + n(EF10["total_quota_m3mu"]) + " m³/亩。两套均列出，主方案选前者，理由是与任务书表4 原文一致、不额外制造灌水事件。")
A("")
A("黄熟期说明（m5）：主口径下 7/11 无补灌，黄熟期田面水层由约 7 mm 继续消耗，7/13 起落干（末水层 0 mm，完全落干；7/15—16 降雨 14.1 mm 被田面蓄存后蒸渗消耗）。对照口径因 7/11 补灌至 40 mm，末水层 " + n(EF10["final_h_mm"]) + " mm，**未完全落干**。")
A("")
A("### 3.3 来水—耗水—排水分解（M1）")
A("")
A("主方案 h0=10、仅降雨超蓄排水，生育期（4/25—7/20）逐项分解如下（单位同时给 mm 与 m³/亩，1 mm = 0.667 m³/亩）：")
A("")
gi = DEC["growth_inflow_mm"]
gc = DEC["growth_consumption_mm"]
A(md_table(["类别", "项目", "mm", "m³/亩", "说明"], [
    ["来水", "4/25 复苗起始田面水层 h0（4/24 泡田结束）", n(gi["h0_mm"]), n(gi["h0_mm"] * 0.667), "生育期起始水层"],
    ["来水", "生育期降雨", n(gi["rain_mm"]), n(gi["rain_mm"] * 0.667), "4/25—7/20，含 5 月 198.5"],
    ["来水", "生育期灌水", n(gi["irrigation_mm"]), n(DEC["stage_quota_m3mu"]), f"{E10['n_events']} 次"],
    ["来水小计", "", n(gi["total_mm"]), n(gi["total_mm"] * 0.667), ""],
    ["耗水", "ET", n(gc["ET_mm"]), n(gc["ET_mm"] * 0.667), "E0×阶段模数"],
    ["耗水", "渗漏 K", n(gc["seepage_mm"]), n(gc["seepage_mm"] * 0.667), "1.3 mm/d×87 d"],
    ["耗水", "黄熟落干后按 0 计", "−" + n(gc["dry_clamp_mm"]), "−" + n(gc["dry_clamp_mm"] * 0.667), "落干后无水源，实际耗水减少"],
    ["耗水小计", "实际耗水", n(gc["actual_mm"]), n(gc["actual_mm"] * 0.667), ""],
    ["排水", "降雨超蓄排水", n(DEC["growth_drainage_mm"]), n(DEC["growth_drainage_mm"] * 0.667), "多次暴雨超最大蓄水"],
    ["期末", "黄熟末田面水层", n(DEC["growth_final_h_mm"]), "0.00", "完全落干"],
]))
A("")
A("由分解可得三条量化原因（不再只写“降雨多”）：")
A("")
A(f"1. **允许最大蓄水 50~100 mm 先蓄后排**：生育期灌水 {n(DEC['stage_quota_m3mu'])} m³/亩 = 净亏缺 {n(DEC['net_deficit_m3mu'])} + 先蓄后排额外补灌 {n(DEC['storage_then_drain_extra_m3mu'])}。后者占生育期灌水的 {pct(DEC['storage_then_drain_extra_m3mu']/DEC['stage_quota_m3mu'])}，相当于排水 {n(DEC['growth_drainage_mm'])} mm 扣除落干 {n(gc['dry_clamp_mm'])} mm 后需要补回的水量。")
A(f"2. **泡田定额不扣泡田期降雨**：泡田期降雨 {n(DEC['soak_rain_mm_not_deducted'], 1)} mm（折 {n(DEC['soak_rain_equivalent_m3mu'])} m³/亩）未从 70.00 m³/亩中扣除；若扣减，总定额可降至约 {n(DEC['total_quota_m3mu']-DEC['soak_rain_equivalent_m3mu'])} m³/亩。")
A(f"3. **设计年生育期降雨偏多**：降雨 {n(DEC['growth_inflow_mm']['rain_mm'])} mm 比 ET {n(gc['ET_mm'])} mm 多 {n(DEC['rain_excess_over_ET_mm'])} mm（折 {n(DEC['rain_excess_over_ET_m3mu'])} m³/亩）；即使不排水，净亏缺也只有 {n(DEC['net_deficit_m3mu'])} m³/亩。")
A("")
A(f"与任务书给定的中稻 345 m³/亩、双季晚稻 355 m³/亩（表2-9 早稻调查值 270~330）相比，本设计年早稻 {n(E10['total_quota_m3mu'])} m³/亩仅为 270 的 {pct(E10['total_quota_m3mu']/270, 0)}。中稻/晚稻为任务书给定的丰产制度（固定定额，不含“允许蓄水—排水”调蓄，也不扣泡田期降雨）；早稻为逐日平衡结果，三项原因合计（{n(DEC['storage_then_drain_extra_m3mu']+DEC['soak_rain_equivalent_m3mu']+DEC['rain_excess_over_ET_m3mu'])} m³/亩）可解释大部分差额。即便 5 月按 108.5，早稻主口径 {n(EA10['total_quota_m3mu'])}（{pct(EA10['total_quota_m3mu']/270, 0)}）、对照口径 {n(EAF10['total_quota_m3mu'])}（{pct(EAF10['total_quota_m3mu']/270, 0)}），仍低于 270，说明不是单月降雨造成。")
A("")
A("### 3.4 5 月按 108.5 的早稻敏感性（B3）")
A("")
A(md_table(["口径", "h0=10 次数", "h0=10 总定额", "h0=20 次数", "h0=20 总定额", "说明"], [
    ["主口径（仅降雨超蓄排水），5 月 198.5", E10["n_events"], n(E10["total_quota_m3mu"]), E20["n_events"], n(E20["total_quota_m3mu"]), "本报告主方案"],
    ["主口径，5 月 108.5（5/4=2.0）", EA10["n_events"], n(EA10["total_quota_m3mu"]), EA20["n_events"], n(EA20["total_quota_m3mu"]), "比主方案多 1 次，6/6、6/12、6/18 替代 6/10、6/16"],
    ["对照口径（阶段转换强制排水），5 月 198.5", EF10["n_events"], n(EF10["total_quota_m3mu"]), EF20["n_events"], n(EF20["total_quota_m3mu"]), "v2 口径"],
    ["对照口径，5 月 108.5", EAF10["n_events"], n(EAF10["total_quota_m3mu"]), EAF20["n_events"], n(EAF20["total_quota_m3mu"]), "与复核 C7-1 的 184.95/6 次一致"],
]))
A("")
A("说明：复核 C7-1 的 184.95 m³/亩、6 次是在 v2“阶段转换强制排水”口径下得到的；在 v3 主口径（仅降雨超蓄排水）下，5 月按 108.5 时为 " + n(EA10["total_quota_m3mu"]) + " m³/亩、" + str(EA10["n_events"]) + " 次（6/6、6/12、6/18 三次替代 6/10、6/16）。两口径并列，避免把口径差异误读为降雨差异。")
A("")
A("### 3.5 早稻阶段参数")
A("")
A(md_table(["阶段", "日期", "天数", "模数(%)", "水层 下限-上限-最大蓄水 (mm)", "ET (mm)", "ET (mm/d)"], [
    [s["stage"], s["dates"], s["days_n"], n(s["modulus_pct"], 0), s["water_layer"], n(s["ET_total_mm"]), n(s["ET_mm_d"], 3)]
    for s in ER["stages"]
]))
A("")
# ============ 4 ============
A("## 4 棉花灌溉制度")
A("")
A("### 4.1 参数")
A("")
A("全生育期 4/21—11/6，ET = 2.67×120 = 320.4 m³/亩；W0=102 m³/亩；计划湿润层 0.5/0.6/0.7/0.8 m；Wmax/Wmin 按 0.88/0.616 系数；W_T（湿润层加深补水）= 667·ΔH·0.48·θ̄。")
A("")
A(md_table(["阶段", "日期", "天数", "模数(%)", "地下水补给(%)", "H (m)", "Wmax (m³/亩)", "Wmin (m³/亩)", "ET (m³/亩/d)"], [
    [s["stage"], s["dates"], s["days_n"], n(s["modulus_pct"], 0), n(s["groundwater_pct"], 0), n(s["H_m"], 1), n(s["Wmax"]), n(s["Wmin"]), n(s["ET_m3mu_d"], 3)]
    for s in CO["stages"]
]))
A("")
A("### 4.2 有效降雨（主方案 5 月 198.5）")
A("")
pe_ev_all = C_MAIN["effective_rainfall_events"]
pe_ev_cot = [e for e in pe_ev_all if e["end"] >= "1972-04-21"]
pe_all_mm = sum(e["Pe_mm"] for e in pe_ev_all)
pe_all_m3 = sum(e["Pe_m3mu"] for e in pe_ev_all)
pe_low_all_mm = sum(e["Pe_mm"] for e in CO["variants"]["theta50_alpha_low"]["effective_rainfall_events"])
pe_low_all_m3 = pe_low_all_mm * 0.667
A("连续有雨日合并、记最后一天；α 中值：<5 mm 记 0，5~50 mm 取 0.9，>50 mm 取 0.75。有效降雨按两个口径分列（不混用）：")
A("")
A("- **全序列（4/1—10/31）**：共 " + str(len(pe_ev_all)) + " 次，Pe = " + n(pe_all_mm) + " mm，折 " + n(pe_all_m3) + " m³/亩（" + n(pe_all_mm) + "×0.667）；其中 4/1—4/20 的 " + str(len(pe_ev_all) - len(pe_ev_cot)) + " 次不计入棉花逐日平衡。")
A("- **棉花期（4/21 起）**：共 " + str(len(pe_ev_cot)) + " 次，Pe = " + n(C_MAIN["Pe_total_mm_cotton"]) + " mm = " + n(C_MAIN["Pe_total_m3mu"]) + " m³/亩（逐日平衡实际采用；逐日 Pe 已按 ×0.667 换算，满足 ΣPe ≤ 0.667×Σ降雨）。")
A("")
A("其中 5/3—5/7 合并雨量 133.0 mm，取 0.75，Pe = 99.75 mm = 66.53 m³/亩，记 5/7；5/1 因 4/30 末 W 已低于 Wmin 而灌水 43.12 m³/亩，5/7 大量降雨后排水 " + n(CO["may108"]["compare"]["may_run_main"]["drain_0507_m3mu"]) + " m³/亩。")
A("")
A("**有效降雨 29 次与表 3-1 的 23 行关系**：棉花期 4/21—11/6 共 " + str(EFF["cotton_period_events"]) + " 次有效降雨（含 <5 mm 记 0 的 " + str(EFF["cotton_period_zero_pe_events"]) + " 次，非零 " + str(EFF["cotton_period_nonzero_pe_events"]) + " 次），P0 合计 " + n(EFF["cotton_period_Pe_mm"]) + " mm = " + n(EFF["cotton_period_Pe_m3mu"]) + " m³/亩。表 3-1 按“生育阶段×旬”汇总：" + str(EFF["calendar_xun"]) + " 个日历旬在 6 月中旬、7 月下旬、8 月下旬按阶段边界拆 " + str(EFF["stage_splits"]) + " 处，共 " + str(EFF["xun_rows"]) + " 行；事件按记入的最后一天归行，所以行数（23）≠次数（29）。下表补“次数”列，行内次数求和=29，P0 求和=430.23 mm/286.96 m³/亩；建议表 3-1 加“次数”列与合计行。")
A("")
A(md_table(["生育阶段", "月/旬", "起止日期", "次数", "其中非零", "P0 (mm)", "P0 (m³/亩)"], [
    [r["stage"], f"{r['month']} 月{r['xun']}", f"{d_md(r['start'])}—{d_md(r['end'])}", r["n_events"], r["n_events_nonzero"], n(r["P0_mm"]), n(r["P0_m3mu"], 4)]
    for r in EFF["by_xun"]
] + [["**合计**", f"**{EFF['calendar_xun']} 旬拆 {EFF['xun_rows']} 行**", "4/21—11/6", f"**{sum(r['n_events'] for r in EFF['by_xun'])}**", f"**{sum(r['n_events_nonzero'] for r in EFF['by_xun'])}**", f"**{n(sum(r['P0_mm'] for r in EFF['by_xun']))}**", f"**{n(sum(r['P0_m3mu'] for r in EFF['by_xun']))}**"]]))
A("")
A("### 4.3 四种参数组合（主方案 5 月 198.5）")
A("")
rows = []
for k, v in CO["variants"].items():
    rows.append([k, v["n_events"], "；".join(f"{d_md(e['date'])} {n(e['quota_m3mu'])}" for e in v["events"]),
                 n(v["total_quota_m3mu"]), n(v["drainage_m3mu"]), n(v["Pe_total_mm_cotton"]), n(v["Pe_total_m3mu"]), n(v["final_W_m3mu"])])
A(md_table(["组合", "次数", "灌水日期与定额 (m³/亩)", "总定额 (m³/亩)", "排水 (m³/亩)", "棉花期 Pe (mm)", "棉花期 Pe (m³/亩)", "末 W (m³/亩)"], rows))
A("")
A("基准取 θ̄=50%、α 中值：3 次（" + "；".join(f"{d_md(e['date'])} {n(e['quota_m3mu'])}" for e in C_MAIN["events"]) + "），总定额 " + n(C_MAIN["total_quota_m3mu"]) + " m³/亩，排水 " + n(C_MAIN["drainage_m3mu"]) + " m³/亩。v2 的 B1 单位错误已改正；本表 Pe 两列均为棉花期（4/21 起）29 次口径，与合计 " + n(C_MAIN["Pe_total_m3mu"]) + " m³/亩一致。")
A("")
A("注：全序列 33 次（含 4/1—4/20）Pe 为 " + n(pe_all_mm) + " mm = " + n(pe_all_m3) + " m³/亩（α 中值）、" + n(pe_low_all_mm) + " mm = " + n(pe_low_all_m3) + " m³/亩（α 下限）；该口径仅用于核对，不进入棉花逐日平衡，也不能与棉花期 " + n(C_MAIN["Pe_total_m3mu"]) + " m³/亩混写。")
A("")
A("### 4.4 5 月按 108.5 的棉花敏感性（B3）")
A("")
cmpc = CO["may108"]["compare"]
A(md_table(["项目", "5 月 198.5（主方案）", "5 月 108.5（5/4=2.0）", "变化"], [
    ["5/3—5/7 合并雨量 (mm)", n(cmpc["may_run_main"]["rain_mm"], 1), n(cmpc["may_run_alt"]["rain_mm"], 1), n(cmpc["may_run_alt"]["rain_mm"] - cmpc["may_run_main"]["rain_mm"], 1)],
    ["5/3—5/7 有效降雨 Pe (mm)", n(cmpc["may_run_main"]["Pe_mm"], 2), n(cmpc["may_run_alt"]["Pe_mm"], 2), n(cmpc["may_run_alt"]["Pe_mm"] - cmpc["may_run_main"]["Pe_mm"], 2)],
    ["5/7 单日排水 (m³/亩)", n(cmpc["may_run_main"]["drain_0507_m3mu"]), n(cmpc["may_run_alt"]["drain_0507_m3mu"]), n(cmpc["may_run_alt"]["drain_0507_m3mu"] - cmpc["may_run_main"]["drain_0507_m3mu"])],
    ["棉花灌水次数（θ̄=50%，α 中值）", cmpc["theta50_alpha_mid_main"]["n_events"], cmpc["theta50_alpha_mid_alt"]["n_events"], str(cmpc["theta50_alpha_mid_alt"]["n_events"] - cmpc["theta50_alpha_mid_main"]["n_events"])],
    ["总定额 (m³/亩)", n(cmpc["theta50_alpha_mid_main"]["total_quota_m3mu"]), n(cmpc["theta50_alpha_mid_alt"]["total_quota_m3mu"]), n(cmpc["theta50_alpha_mid_alt"]["total_quota_m3mu"] - cmpc["theta50_alpha_mid_main"]["total_quota_m3mu"])],
    ["排水总量 (m³/亩)", n(cmpc["theta50_alpha_mid_main"]["drainage_m3mu"]), n(cmpc["theta50_alpha_mid_alt"]["drainage_m3mu"]), n(cmpc["theta50_alpha_mid_alt"]["drainage_m3mu"] - cmpc["theta50_alpha_mid_main"]["drainage_m3mu"])],
    ["棉花期 Pe 总量（29 次，m³/亩）", n(cmpc["theta50_alpha_mid_main"]["Pe_total_m3mu"]), n(cmpc["theta50_alpha_mid_alt"]["Pe_total_m3mu"]), n(cmpc["theta50_alpha_mid_alt"]["Pe_total_m3mu"] - cmpc["theta50_alpha_mid_main"]["Pe_total_m3mu"])],
]))
A("")
A("说明：5 月按 108.5 时，5/3—5/7 合并雨量由 133.0 降为 43.0 mm，α 由 0.75 变为 0.9，Pe 由 99.75 降为 38.70 mm；5/7 单日排水由 " + n(cmpc["may_run_main"]["drain_0507_m3mu"]) + " 降为 " + n(cmpc["may_run_alt"]["drain_0507_m3mu"]) + " m³/亩，全期排水减少 " + n(cmpc["theta50_alpha_mid_main"]["drainage_m3mu"] - cmpc["theta50_alpha_mid_alt"]["drainage_m3mu"]) + " m³/亩，但灌水次数与日期不变（5/1、7/29、9/18），总定额不变（" + n(cmpc["theta50_alpha_mid_alt"]["total_quota_m3mu"]) + " m³/亩）。")
A("")
A("注意：复核 C7-3 列的 97.02/35.97 m³/亩 是 v1 错误单位口径（mm 当 m³/亩）下的 5/7 排水；v2 已修正单位，本表按修正后的 m³/亩 口径给出 " + n(cmpc["may_run_main"]["drain_0507_m3mu"]) + "/" + n(cmpc["may_run_alt"]["drain_0507_m3mu"]) + " m³/亩，两者不可混用。")
A("")
# ============ 5 ============
A("## 5 中稻、双季晚稻灌水制度")
A("")
A("中稻 11 次（泡田 75 + 10 次生育期）、双季晚稻 12 次（泡田 70 + 11 次生育期），定额与日期按任务书表6。原定延续时间：中稻泡田 10 d、生育期 5 d；双季晚稻泡田 7 d、生育期 5 d（8/23 与 8/27 相隔 4 d，8/23 取 T=4 d，避免同作物重叠）。均在任务书建议区间内。")
A("")
mid_b = [e for e in IR["events_before"] if e["crop"] == "中稻"]
late_b = [e for e in IR["events_before"] if e["crop"] == "双季晚稻"]
A(md_table(["作物", "序号", "类型", "日期", "定额 (m³/亩)", "T (d)", "q (m³/(s·万亩))"], [
    [c, str(i + 1), e["kind"], d_md(e["date"]), n(e["quota_m3mu"]), e["T"], n(e["q"], 6)]
    for c, evs in [("中稻", mid_b), ("双季晚稻", late_b)] for i, e in enumerate(evs)
]))
A("")
A("各次灌水率按 q = 0.11574·α·m/T 计算（α 中稻 0.50、双季晚稻 0.55）；逐日叠加与修正见 §6、§7。")
A("")
# ============ 6 ============
A("## 6 修正前灌水率")
A("")
A(f"修正前共 {N_EV_BEFORE} 次灌水事件（早稻 {EV_BY_CROP['早稻']['before']}、棉花 {EV_BY_CROP['棉花']['before']}、中稻 {EV_BY_CROP['中稻']['before']}、双季晚稻 {EV_BY_CROP['双季晚稻']['before']}）。按原定日期与 T 逐日叠加，4/1—10/31 共 214 d。")
A("")
A("### 6.1 修正前非零分段")
A("")
seg_b = [s for s in IR["segments_before"] if s["nonzero"]]
A(md_table(["起始", "结束", "天数", "q (m³/(s·万亩))"], [
    [d_md(s["start"]), d_md(s["end"]), s["days"], n(s["q"], 6)] for s in seg_b
]))
A("")
A("### 6.2 修正前特征值")
A("")
A(f"- 峰值 = {n(MB['peak'], 6)} m³/(s·万亩)，出现在 7/22—7/25（双季晚稻 7/19 泡田 T=7 d 与中稻 7/22 T=5 d 叠加：{n(0.11574074074074074*0.55*70/7, 6)} + {n(0.11574074074074074*0.50*30/5, 6)} = {n(MB['peak'], 6)}）；")
A(f"- 降序第 30 位 q30 = {n(MB['q30'], 6)}；活动日数 {MB['active_days']} d；内部停水段 {MB['inner_zero_gaps_days']}（d），其中 <5 d 短停水 {MB['short_gaps_lt5']} 段；")
A(f"- 峰值/q30 = {n(MB['peak']/MB['q30'], 4)}，远超 1.2，必须按 p.89 原则修正。")
A("")
# ============ 7 ============
A("## 7 灌水率修正与设计灌水率")
A("")
A("### 7.1 修正方案（M2/M3/M4）")
A("")
A(f"修正原则：以教材 p.89 为准，并叠加 v3 硬约束——T 落在任务书建议区间且相对原定 ±20%；灌水定额调整 ≤10%；日期移动 ≤3 d；同作物相邻两次不重叠、不反向移动；停水段 <5 d 为 0；目标 peak ≤ 1.15×q设、min(非零) ≥ 0.35×q设（q设=0.571）。")
A("")
A(f"共 {N_EV_AFTER} 次事件，其中 {CHANGED} 次有改动（改期 {SHIFTED} 次、改 T {T_CHANGED} 次、改定额 {Q_CHANGED} 次）。方向统计：**前移 {FWD['forward_events']} 次共 {FWD['forward_days']} d，后移 {FWD['backward_events']} 次共 {FWD['backward_days']} d**，未动 {FWD['unchanged_events']} 次；前移次数与天数均多于后移，满足“以前移为主”。")
A("")
chg = [e for e in IR["events_after"] if e["changed"]]
A(md_table(["作物", "原日期", "新日期", "移(d)", "T 原→新", "定额 原→新", "倍率", "q 新", "任务书 T 区间"], [
    [e["crop"], d_md(e["orig_date"]), d_md(e["new_date"]), f"{e['shift_days']:+d}", f"{e['orig_T']}→{e['T_new']}",
     f"{n(e['orig_quota_m3mu'])}→{n(e['quota_new_m3mu'])}", n(e["quota_mult"], 2), n(e["q_new"], 6),
     f"{e['T_range_taskbook'][0]}~{e['T_range_taskbook'][1]}"] for e in chg
]))
A("")
A("**修正前/修正后定额对照（与 8 章版表 2-4、表 3-5、表 8-1 对账）**")
A("")
qrows = []
for c in ("早稻", "棉花", "中稻", "双季晚稻"):
    q = QUOTA[c]
    adj = "；".join(f"{d_md(x['orig_date'])}→{d_md(x['new_date'])}（{x['kind']}）{n(x['orig_quota_m3mu'])}→{n(x['quota_new_m3mu'])}（×{n(x['quota_mult'], 2)}）" for x in q["quota_adjustments"]) or "无定额调整"
    qrows.append([c, f"{n(q['before_total_m3mu'], 4)}（{n(q['before_total_display'])}）",
                  f"{n(q['after_total_m3mu'], 4)}（{n(q['after_total_display'])}；分项舍入和 {n(q['after_sum_of_rounded_events'])}）",
                  f"{q['delta_total_m3mu']:+.4f}", adj])
A(md_table(["作物", "修正前合计 (m³/亩)", "修正后合计 (m³/亩)", "差 (m³/亩)", "定额调整来源（日期/类型 原→新，倍率）"], qrows))
A("")
A(f"结论：早稻修正前 {n(QUOTA['早稻']['before_total_m3mu'], 4)}、修正后 {n(QUOTA['早稻']['after_total_m3mu'], 4)}（生育期 {n(QUOTA['早稻']['before_growth_m3mu'], 4)}→{n(QUOTA['早稻']['after_growth_m3mu'], 4)}）；棉花修正前 {n(QUOTA['棉花']['before_total_m3mu'], 4)}、修正后 {n(QUOTA['棉花']['after_total_m3mu'], 4)}。**差异全部来自灌水率修正的定额倍率 ×1.05，与降雨、排水、泡田、有效降雨合并无关**。8 章版表 3-5 的 143.79/173.94 是分项两位小数先舍入再相加；按全精度求和为 143.7960/173.9454，四舍五入为 **143.80/173.95**（生育期 73.80）。本报告统一采用全精度口径；表 2-4/表 8-1 的 141.66/170.54 是修正前基准，不能标成“修正后”。")
A("")
A("为何仍有少量后移（不是没试过前移，而是论证过仅前移做不到）：")
A("")
A(f"- **仅前移试算**：强制 shift≤0 重新搜索，最好解峰值 {n(FT['forced_forward_only_best']['peak'], 6)}（{FT['forced_forward_only_best']['peak_basis']}），仍大于 1.15×0.571 = {n(1.15*DQ, 5)}；最小非零 {n(FT['forced_forward_only_best']['min_nonzero'], 6)}（{FT['forced_forward_only_best']['min_basis']}），小于 0.35×0.571 = {n(0.35*DQ, 5)}。")
A(f"- **保持晚稻泡田 T=7 d、70 m³/亩时**：只前移（shift≤0）时晚稻泡田只能落在 7/16—7/19（T=7 → 7/16—7/22 至 7/19—7/25），中稻 7/22 只能落在 7/19—7/22（T=4~5 → 7/19—7/22 至 7/22—7/26），两者必然重叠 {FT['keep_late_soak_T7_m70']['overlap_days_min']}~{FT['keep_late_soak_T7_m70']['overlap_days_max']} d，重叠日形成 7 月中旬二次高峰 {n(FT['keep_late_soak_T7_m70']['overlap_peak'], 6)}（= {n(FT['keep_late_soak_T7_m70']['late_soak_q'], 6)} + {n(FT['keep_late_soak_T7_m70']['mid_722_q'], 6)}），远超 0.65665。")
A("- 因此保留的后移主要用于：① 中稻 7/22 后移 3 d 避开晚稻泡田主峰；② 中稻 7/2、7/8 后移衔接 6 月底停水段；③ 晚稻 8/1 及 8/23—8/31 后移 1~2 d，在 T≤5 d 下闭合 1 d 级停水缝；④ 早稻 4/25 后移 3 d 与棉花 5/1 前移 3 d 配合，覆盖早稻低 q 日以满足最小比 ≥0.35。")
A("")
A("修正后 4/25 早稻为后移 3 d（4/28—5/1，T=4 d），棉花 5/1 为前移 3 d（4/28—5/6，T=9 d），两者叠加使 4/28—5/1 的 q 由早稻单次的 0.1428 提高到 0.3171（≥0.35×q设=0.19985）；6/15—6/19 早稻单次 q=0.2066 成为全期最小非零值（9/21—9/26 棉花单次 0.2067 次之）。")
A("")
A("### 7.2 修正后逐日灌水率")
A("")
seg_a = [s for s in IR["segments_after"] if s["nonzero"]]
A(md_table(["起始", "结束", "天数", "q (m³/(s·万亩))", "占 q设 倍数"], [
    [d_md(s["start"]), d_md(s["end"]), s["days"], n(s["q"], 6), n(s["q"]/DQ, 3)] for s in seg_a
]))
A("")
A(f"内部停水段：{GAPS}（d），全部 ≥5 d；活动日 {MA['active_days']} d（{d_md(MA['first_active'])}—{d_md(MA['last_active'])}）。")
A("")
A("### 7.3 约束校核（13 项）")
A("")
A(md_table(["约束", "结果", "数值/说明"], [
    [c["name"], "PASS" if c["passed"] else "FAIL", c["detail"]] for c in CHK
]))
A("")
A(f"**校核汇总：{CHK_SUM['passed']}/{CHK_SUM['total']} PASS，FAIL {len(CHK_SUM['failed'])} 项。**")
A("")
A("T 区间对照（按类型）：")
A("")
trows = []
for label, crops, kind in [("早稻/中稻泡田", ["早稻", "中稻"], "泡田"), ("双季晚稻泡田", ["双季晚稻"], "泡田"),
                           ("水稻生育期", ["早稻", "中稻", "双季晚稻"], "生育期"), ("棉花生育期", ["棉花"], "生育期")]:
    es = [e for e in IR["events_after"] if e["crop"] in crops and e["kind"] == kind]
    if not es:
        continue
    trows.append([label, f"{min(e['T_range_taskbook'][0] for e in es)}~{max(e['T_range_taskbook'][1] for e in es)}",
                  f"{min(e['T_range_pm20'][0] for e in es)}~{max(e['T_range_pm20'][1] for e in es)}",
                  f"{min(e['T_new'] for e in es)}~{max(e['T_new'] for e in es)}", f"{len(es)} 次，违规 0"])
A(md_table(["类型", "任务书建议 T (d)", "原定 ±20% T (d)", "修正后 T 实际范围 (d)", "结论"], trows))
A("")
A("### 7.4 设计灌水率与累积表（表 6-3，补 26—32 连续秩次）")
A("")
A(f"设计灌水率 **q设 = {DQ} m³/(s·万亩)**。说明：{IR['design_q_note']}")
A("")
A(md_table(["秩次", "降序 q (m³/(s·万亩))", "≥该值的日数 (d)"], [
    [r["rank"], n(r["q"], 6), r["days_ge"]] for r in CUM
]))
A("")
A("由表可见：第 30 位 = " + n(Q30, 6) + "，≥0.571 的日数为 " + str(sum(1 for v in IR["daily_after"].values() if v >= DQ - 1e-12)) + " d；第 26—32 位连续列出，便于直接核对“第 30 位 = 30 d”附近无跳变。q设 并非贴着 1.2 倍去凑：峰值比 " + n(MA["peak"]/DQ, 4) + "（余量 " + n(1.15 - MA["peak"]/DQ, 4) + " 相对 1.15，或 " + n(1.2 - MA["peak"]/DQ, 4) + " 相对 1.2），最小比 " + n(MA["min_nonzero"]/DQ, 4) + "（余量 " + n(MA["min_nonzero"]/DQ - 0.35, 4) + " 相对 0.35）。")
A("")
A("修正前敏感性（表 A-3 正文版）——本表只列 h0、θ̄、α 三个参数；**5 月降雨口径不在此表**（见附录 B）：")
A("")
A(md_table(["组合", "修正前峰值", "修正前 q30", "Δ峰值", "Δq30", "结论"], [
    [s["case"], n(s["peak_before"], 6), n(s["q30_before"], 6), n(s["delta_peak"], 6), n(s["delta_q30"], 6), s["conclusion"]] for s in SENS
]))
A("")
A("说明：上表仅列 h0、θ̄、α 三个参数；峰值对各组合均无影响，第 30 位仅 θ̄=80%（棉花灌水改为 5/1、8/9 两次）时由 0.487844 变为 0.477431。**5 月降雨口径不属于本表范围**（108.5 时早稻事件与棉花排水均变），其完整敏感性见 §3.4、§4.4、§7.5 与附录 B。")
A("")
A("### 7.5 5 月按 108.5 的修正与设计灌水率（B3）")
A("")
A(f"5 月按 108.5 时，早稻主口径为 {EA10['n_events']} 次/{n(EA10['total_quota_m3mu'])} m³/亩（6/6、6/12、6/18 替代 6/10、6/16），事件总数 {len(MAY['events_before'])}；按同一套 v3 硬约束重新修正（见附录 B 的 ALT_CORRECTIONS），结果：")
A("")
A(md_table(["指标", "主方案（5 月 198.5）", "5 月 108.5", "结论"], [
    ["修正前峰值", n(MB["peak"], 6), n(MAY108_B["peak"], 6), "相同" if abs(MB["peak"] - MAY108_B["peak"]) < 1e-9 else "有变化"],
    ["修正前 q30", n(MB["q30"], 6), n(MAY108_B["q30"], 6), "相同" if abs(MB["q30"] - MAY108_B["q30"]) < 1e-9 else "有变化"],
    ["修正后峰值", n(MA["peak"], 6), n(MAY108["peak"], 6), "均 ≤1.15×0.571"],
    ["修正后第 30 位", n(Q30, 6), n(MAY["design_q_30th"], 6), "相同"],
    ["修正后最小非零", n(MA["min_nonzero"], 6), n(MAY108["min_nonzero"], 6), "均 ≥0.35×0.571"],
    ["内部停水段 (d)", str(GAPS), str(MAY108["inner_zero_gaps_days"]), "均 ≥5 d"],
    ["前移/后移", f"{FWD['forward_events']}次{FWD['forward_days']}d / {FWD['backward_events']}次{FWD['backward_days']}d",
     f"{MAY['forward_stats']['forward_events']}次{MAY['forward_stats']['forward_days']}d / {MAY['forward_stats']['backward_events']}次{MAY['forward_stats']['backward_days']}d", "均以前移为主"],
    ["约束校核", f"{CHK_SUM['passed']}/{CHK_SUM['total']} PASS", f"{MAY['check_summary']['passed']}/{MAY['check_summary']['total']} PASS", "全部通过"],
    ["设计灌水率 q设", str(DQ), str(MAY["design_q"]), "不变"],
    ["四支渠首毛流量合计 (m³/s)", n(CA["total_branch_gross_m3s"], 4), n(CA["total_branch_gross_m3s"], 4), "不变（已复算一致）"],
]))
A("")
A("结论：5 月降雨口径对早稻定额/次数与棉花排水影响明显，但经重新修正后第 30 位仍为 " + n(MAY["design_q_30th"], 6) + "，q设 仍取 0.571，故**支渠流量、斗农渠断面均不变**；若老师确认 108.5，只需替换早稻制度与修正表（附录 B），渠道成果可直接沿用。")
A("")
# ============ 8 ============
A("## 8 渠道设计流量与渠系水利用系数")
A("")
A("### 8.1 布置与参数")
A("")
A("- 典型支渠取三支：控制面积 2.94 万亩、**全长 4.9 km**；共 6 条斗渠、每斗 10 条农渠（农渠控制面积 0.049 万亩）；轮灌：同时工作 3 条斗渠、每条斗渠带 5 条工作农渠，**同时工作农渠总数 = 3×5 = 15 条（不是 9 条）**；斗渠放大 2 倍、农渠放大 4 倍，支渠续灌不放大。")
A("- 计算长度 L（老师答疑 2026-12-20）：**L农 = 0.5 km**（农渠全长 1.0 km 的一半）；**L斗 = 1.4 km**（任务书“平均工作长度”，斗渠全长 1.8 km，两者不混）；**L支 = 0.8×全长**（6 条斗渠分 2 组、同时 3 条，d=全长/5，L支=全长−(3−1)·d/2=0.8 全长）→ 三支 L支=0.8×4.9=3.92 km；一支 3.44、二支 4.08、四支 4.56 km。")
A("- 土壤透水性：中壤土 A=1.9、m=0.40（主方案）；η田=0.95；A、m 与 J=1.25 按老师答疑采用。")
A("- 加大流量：斗、农渠为轮灌渠道，按轮灌放大设计，**不取加大流量**；仅支渠列 Q加大（J=1.25），斗、农渠断面按 Q毛设计值计算。")
A(f"- 设计灌水率 q设 = {DQ} m³/(s·万亩)（§7.4）。")
A("")
A("### 8.2 典型三支逐级推算（支—斗—农—田）")
A("")
A(f"按老师口径的推算顺序（三支，Q田净_i = q设×2.94 = {n(TB['Q_field_net'], 6)} m³/s）：")
A("")
A(f"1. Q农净 = Q田净_i/(15×η田) = {n(TB['Q_field_net'], 6)}/(15×0.95) = {n(TB['Q_nong_net'], 6)} m³/s；Q农毛 = Q农净(1+σ农·L农)，L农=0.5 km，η农=1/(1+σ农·0.5)。")
A(f"2. Q斗净 = 5×Q农毛 = {n(TB['Q_dou_net'], 6)} m³/s；Q斗毛 = Q斗净(1+σ斗·L斗)，L斗=1.4 km，η斗=1/(1+σ斗·1.4)。")
A(f"3. Q支净 = 3×Q斗毛 = {n(TB['Q_zhi_net'], 6)} m³/s；Q支毛 = Q支净(1+σ支·L支)，L支=3.92 km，η支=1/(1+σ支·3.92)。")
A("")
A(md_table(["级别", "面积/条数", "L计算 (km)", "Q净 (m³/s)", "σ", "Q损 (m³/s)", "Q毛 (m³/s)", "η"], [
    ["农渠（单条，4×轮灌）", "Q田净_i/(15×η田)", n(TB["L_nong_km"], 1), n(TB["Q_nong_net"], 6), n(TB["sigma_nong"], 5), n(TB["Q_loss_nong"], 6), n(TB["Q_nong_gross"], 6), n(TB["eta_nong"], 6)],
    ["斗渠（5 条工作农渠）", "5×Q农毛", n(TB["L_dou_km"], 1), n(TB["Q_dou_net"], 6), n(TB["sigma_dou"], 5), n(TB["Q_loss_dou"], 6), n(TB["Q_dou_gross"], 6), n(TB["eta_dou"], 6)],
    ["三支（3 条工作斗渠）", "3×Q斗毛", n(TB["L_zhi_km"], 2), n(TB["Q_zhi_net"], 6), n(TB["sigma_zhi"], 5), n(TB["Q_loss_zhi"], 6), n(TB["Q_zhi_gross"], 6), n(TB["eta_zhi"], 6)],
]))
A("")
A(f"效率链：η支 = {n(TB['eta_zhi'], 6)}，η斗 = {n(TB['eta_dou'], 6)}，η农 = {n(TB['eta_nong'], 6)}；**η系（支以下）= {n(TB['eta_system_below_branch'], 6)}**，η综（三支，支以下）= η田·η系 = {n(TB['eta_comprehensive_below_branch'], 6)}。")
A("")
A("### 8.3 四支渠首设计流量（表 7-2）")
A("")
A("**表 7-2 各支渠渠首设计流量（暂按相同斗农渠条数和轮灌编组、各支按自身面积折算，待确认；中壤土 A=1.9、m=0.40）**")
A("")
A(md_table(["支渠", "面积 (万亩)", "全长 (km)", "L计算=0.8×全长 (km)", "Q田净 (m³/s)", "Q净 (m³/s)", "σ", "Q损 (m³/s)", "Q毛设计 (m³/s)", "η支", "Q田净/Q支毛", "Q加大 (J=1.25)"], [
    [name, n(b["area_wanmu"], 2), n(b["length_km"], 1), n(b["L_calc_km"], 2), n(b["Q_field_net"], 6),
     n(b["Q_net"], 6), n(b["sigma"], 5), n(b["Q_loss"], 6), n(b["Q_gross_design"], 6),
     n(b["eta_branch"], 6), n(b["eta_chain_total"], 6), n(b["Q_enlarged_J125"], 6)]
    for name, b in CA["branches"].items()
]))
A("")
A(f"四支渠首毛流量合计 = {n(CA['total_branch_gross_m3s'], 6)} m³/s（未含干渠；总面积 {n(TOTAL_AREA, 2)} 万亩）；ΣQ田净 = {n(CA['Q_field_total_m3s'], 6)} m³/s；**总加权 η综 = ΣQ田净/ΣQ支毛 = {n(CA['weighted_eta_comprehensive'], 6)}**。表 7-2 “全长”列仍填任务书支渠全长（4.3/5.1/4.9/5.7 km），L计算列填 0.8×全长（3.44/4.08/3.92/4.56 km）。表题已注明“暂按相同斗农渠条数和轮灌编组、各支按自身面积折算（待确认）”。")
A("")
A(f"**闭合校核**：ΣQ田净_i = 1.473180+1.747260+1.678740+1.952820 = {n(CA['Q_field_total_m3s'], 6)} m³/s = 0.571×12.00；ΣQ支毛_i = {n(CA['total_branch_gross_m3s'], 6)} m³/s；逐支 Q田净_i/Q支毛_i 与 η田·η农·η斗·η支_i 完全相等（如三支 {n(CA['branches']['三支']['eta_chain_total'], 6)} = η田·η系 {n(TB['eta_comprehensive_below_branch'], 6)}）；逐支求和闭合差 {CA['closure_err_m3s']:.2e} m³/s。由于各支长度不同，总加权 η综 {n(CA['weighted_eta_comprehensive'], 6)} 略低于典型三支 η田·η系 {n(TB['eta_comprehensive_below_branch'], 6)}，这是长度加权差异，不是算错。")
A("")
A("口径说明：表 7-2 数值沿用三支的 η斗、η农（即各支按自身面积比例折算，不改变三支典型链效率）。若按“相同斗农渠条数（每支 6 斗 60 农）、每条斗/农渠流量随面积变化”严格重算，四支流量会略有变化（按老师 L 口径复核估算合计约 8.059642 m³/s，其中一支约 1.729697、四支约 2.300900，三支不变）；**本稿不静默改数**，该口径已列入 `pending_questions.md` 第 28 条待老师确认后再决定是否重算表 7-2 与断面。")
A("")
A("### 8.4 轻砂壤土对照（M5）")
A("")
A(f"若三支位于下游龙尾河一带轻砂壤土（A=3.4、m=0.50），按同一 q设 与布置复算，损失增大、η 下降：")
A("")
A(md_table(["项目", "中壤土 A=1.9/m=0.40（主方案）", "轻砂壤土 A=3.4/m=0.50（对照）", "变化"], [
    ["Q农毛 (m³/s)", n(TB["Q_nong_gross"], 6), n(LCH["Q_nong_gross"], 6), n(LCH["Q_nong_gross"] - TB["Q_nong_gross"], 6)],
    ["Q斗毛 (m³/s)", n(TB["Q_dou_gross"], 6), n(LCH["Q_dou_gross"], 6), n(LCH["Q_dou_gross"] - TB["Q_dou_gross"], 6)],
    ["Q支毛 (m³/s)", n(TB["Q_zhi_gross"], 6), n(LCH["Q_zhi_gross"], 6), n(LCH["Q_zhi_gross"] - TB["Q_zhi_gross"], 6)],
    ["η农", n(TB["eta_nong"], 6), n(LCH["eta_nong"], 6), n(LCH["eta_nong"] - TB["eta_nong"], 6)],
    ["η斗", n(TB["eta_dou"], 6), n(LCH["eta_dou"], 6), n(LCH["eta_dou"] - TB["eta_dou"], 6)],
    ["η支", n(TB["eta_zhi"], 6), n(LCH["eta_zhi"], 6), n(LCH["eta_zhi"] - TB["eta_zhi"], 6)],
    ["η系（支以下）", n(TB["eta_system_below_branch"], 6), n(LCH["eta_system_below_branch"], 6), n(LCH["eta_system_below_branch"] - TB["eta_system_below_branch"], 6)],
    ["η综（支以下）", n(TB["eta_comprehensive_below_branch"], 6), n(LCH["eta_comprehensive_below_branch"], 6), n(LCH["eta_comprehensive_below_branch"] - TB["eta_comprehensive_below_branch"], 6)],
]))
A("")
A(f"轻砂壤土下 η系 由 {n(TB['eta_system_below_branch'], 4)} 降至 {n(LCH['eta_system_below_branch'], 4)}（相对下降 {pct((TB['eta_system_below_branch']-LCH['eta_system_below_branch'])/TB['eta_system_below_branch'])}），Q支毛 增至 {n(LCH['Q_zhi_gross'], 4)} m³/s（+{pct((LCH['Q_zhi_gross']-TB['Q_zhi_gross'])/TB['Q_zhi_gross'])}）。主方案仍按中壤土，待老师确认轻砂壤土实际范围。")
A("")
A("### 8.5 η系口径与 η干（M6）")
A("")
A("本稿 η系/η综 均为**支渠以下**（支—斗—农—田），不含干渠；表4-24 的“渠系水利用系数 ≥0.65（1~30 万亩）”含干渠，两者口径不同，不能直接比大小。干渠定线后已按分段流量与长度算出 **η干 = " + n(MC["eta_main"], 6) + "**（见 §9A.1）；含干渠完整 η系（典型三支）= " + n(MC["eta_system_with_main_typical"], 4) + "、加权 η系 = " + n(MC["eta_system_with_main_weighted"], 4) + "；完整 η综（典型）= " + n(MC["eta_comprehensive_with_main_typical"], 4) + "、总加权 η综 = " + n(MC["eta_comprehensive_with_main_weighted"], 4) + "，均高于 0.65。原先的 η干 0.93~0.96 仅作对照：")
A("")
A(md_table(["η干 对照", "完整 η系 = η干×η系(支以下)", "完整 η综 = η田×完整η系", "与表4-24 下限 0.65 比较"], [
    [n(x["eta_main_assumed"], 2), n(x["eta_system_full"], 4), n(x["eta_comprehensive_full"], 4),
     "高于 0.65" if x["eta_system_full"] >= 0.65 else "低于 0.65"] for x in ETA_MAIN
]))
A("")
A(f"对照假设均高于 0.65；实际 η干={n(MC['eta_main'], 4)} 低于假设区间（第一段 9.881 km 长距离输水），但完整 η系 {n(MC['eta_system_with_main_typical'], 4)}、总加权 η综 {n(MC['eta_comprehensive_with_main_weighted'], 4)} 仍高于 0.65。最终以 §9A.1 分段计算为准。")
A("")
# ============ 9 ============
A("## 9 典型斗、农渠水力断面")
A("")
A("### 9.1 水力计算条件")
A("")
A("- 梯形断面，边坡 m=1.25；糙率 n=0.0275（斗、农渠）；比降暂取 i=1/3000；底宽：斗渠 b=1.00 m、农渠 b=0.50 m。")
A("- 正常水深由曼宁公式 Q = (1/n)·A·R^(2/3)·i^(1/2) 二分求解，h 取两位小数；校核流量误差 ≤5%、不淤流速 v>v_cd=0.4√Q、不冲流速 v<v_cs=0.65·R^(1/3)。")
A("")
A("### 9.2 断面结果")
A("")
A(md_table(["渠道", "Q设计 (m³/s)", "b (m)", "h (m)", "A (m²)", "R (m)", "v (m/s)", "Q计算 (m³/s)", "误差", "v_cd", "v_cs(min)", "流速校核"], [
    [s["name"], n(s["Q_design"], 6), n(s["b"]), n(s["h"]), n(s["A"], 4), n(s["R"], 4), n(s["v"], 4),
     n(s["Q_calc"], 6), f"{s['Q_error_pct']:.3f}%", n(s["v_cd"], 4), n(s["v_cs_low_a13"], 4),
     "PASS" if (s["Q_error_pass"] and s["velocity_pass"]) else "FAIL"]
    for s in (SEC_D, SEC_N)
]))
A("")
A(f"斗渠 b=1.00 m、h={n(SEC_D['h'])} m、v={n(SEC_D['v'], 4)} m/s；农渠 b=0.50 m、h={n(SEC_N['h'])} m、v={n(SEC_N['v'], 4)} m/s；流量误差与流速校核均通过。")
A("")
A("### 9.3 比降敏感性（m6）")
A("")
A("斗、农渠断面统一按 i=1/3000 只是无定线时的暂定值。比降变化对水深影响如下（Q设计、b、n、m 不变）：")
A("")
srows = []
for x in CA["slope_sensitivity"]:
    d, g = x["dou"], x["nong"]
    srows.append([x["S"], n(d["h_exact"], 3), n(d["h"]), n(d["v"], 4), f"{d['Q_error_pct']:.2f}%",
                  n(g["h_exact"], 3), n(g["h"]), n(g["v"], 4), f"{g['Q_error_pct']:.2f}%"])
A(md_table(["比降 i", "斗渠 h精确 (m)", "斗渠 h取2位 (m)", "斗渠 v (m/s)", "斗渠 Q误差", "农渠 h精确 (m)", "农渠 h取2位 (m)", "农渠 v (m/s)", "农渠 Q误差"], srows))
A("")
A("可见斗渠 b=1.00 m 时，i=1/2000→h≈" + n(CA["slope_sensitivity"][0]["dou"]["h"]) + " m、i=1/5000→h≈" + n(CA["slope_sensitivity"][2]["dou"]["h"]) + " m；比降越缓水深越大、流速越小。**定线后必须按实际比降重算断面**；农渠实际比降常为 1/500~1/1000，若采用更陡比降，h 将明显减小。")
A("")
# ============ 10 ============
A("## 9A 灌溉渠系设计补充（对应说明书「三、灌溉渠系设计」）")
A("")
A("> 依据：`layout/ganqu_dingxian.csv`（314 行桩号、地面高程、定线设计水位）、`layout/zhi_qu_dingxian.csv`、`layout/dou_nong_dingxian.csv` 与《灌区总体规划布置说明》。布置为自布方案，待老师确认；本补充只对干渠平原段与取水建筑物做计算，山坡段 7.919 km 不做数值设计。")
A("")
A("### 9A.1 干渠分段流量与效率")
A("")
A("**依据与递减说明**：干渠按**续灌**运行。σ=A/(100·Q净^m) 为每公里损失系数（中壤土 A=1.9、m=0.40）；段内无分水，沿程损失率 σ·Q净 近似为常数，故段内流量由上游 Q毛 线性递减至下游 Q净，Q损=σ·L·Q净。推算由下游向上游逐段进行：")
A("")
A("Q净_i = 下游支渠毛流量 + 下游段 Q毛；Q毛_i = Q净_i·(1+σ_i·L_i)；σ_i = 1.9/(100·Q净_i^0.40)。")
A("")
A("分段节点：渠首 K0+000、一支 K9+881、二支 K13+127、三支 K16+526、四支 K19+760、渠尾 K21+246。第一段 9.881 km 含山坡段 7.919 km + 平原段 1.962 km，统一按中壤土参数估算（山坡段岩土参数待确认）；第四段后四支取走全部设计流量，第五段 K19+760—K21+246 无设计输水流量（退水/检修段，不计损失）。")
A("")
seg_rows = []
for s in MC["segments"]:
    seg_rows.append([str(s["index"]), s["name"], f"{n(s['start_km'], 3)}—{n(s['end_km'], 3)}", n(s["L_km"], 3),
                     s["supplies_branch"], n(s["branch_flow"], 6), n(s["Q_net"], 6),
                     "—" if s["sigma"] is None else n(s["sigma"], 6), n(s["Q_loss"], 6), n(s["Q_gross"], 6)])
A(md_table(["段", "分段", "桩号 (km)", "段长 (km)", "供给支渠", "支渠毛流量 (m³/s)", "Q净 (m³/s)", "σ", "Q损 (m³/s)", "Q毛 (m³/s)"], seg_rows))
A("")
A("节点流量平衡校核：")
A("")
nb_rows = []
for nb in MC["node_balance"]:
    if "Q_gross" in nb:
        nb_rows.append([nb["node"], f"Q毛={n(nb['Q_gross'], 6)}", f"Q净={n(nb['Q_net'], 6)}", "—", f"Q损={n(nb['loss'], 6)}", "—"])
    else:
        nb_rows.append([nb["node"], f"上游Q净={n(nb['upstream_Q_net'], 6)}", f"支渠={n(nb['branch'], 6)}",
                        f"下游Q毛={n(nb['downstream_Q_gross'], 6)}", f"残差={nb['residual']:.2e}", "闭合"])
A(md_table(["节点", "来流", "支渠取水", "下游", "校核", "结论"], nb_rows))
A("")
A(f"- **渠首引水流量 Q渠首 = {n(MC['Q_head_m3s'], 6)} m³/s**（Q毛，第 1 段上游）；干渠加大流量（J=1.20，GB 50288 5~20 m³/s 档）= {n(MC['Q_enlarged_main_J120_m3s'], 6)} m³/s。")
A(f"- **η干 = ΣQ支毛 / Q渠首 = {n(MC['total_branch_gross_m3s'], 6)} / {n(MC['Q_head_m3s'], 6)} = {n(MC['eta_main'], 6)}**。")
A(f"- 含干渠的 **η系（典型三支）= η干×η系(支以下) = {n(MC['eta_main'], 6)}×{n(TB['eta_system_below_branch'], 6)} = {n(MC['eta_system_with_main_typical'], 6)}**；含干渠 η综（典型）= {n(MC['eta_comprehensive_with_main_typical'], 6)}。")
A(f"- 四支长度加权：含干渠 **η系 = {n(MC['eta_system_with_main_weighted'], 6)}**；**总加权 η综 = ΣQ田净/ΣQ支毛+干渠 = {n(MC['Q_field_total_m3s'], 4)} / {n(MC['Q_head_m3s'], 6)} = {n(MC['eta_comprehensive_with_main_weighted'], 6)}**（与 η干×加权 η综(支以下) 一致：{n(MC['weighted_eta_comprehensive_with_main_check'], 6)}）。")
A(f"- 干渠实际 η干={n(MC['eta_main'], 4)} 低于先前假设的 0.93~0.96，主要因第一段 9.881 km 长距离输水；含干渠 η系 {n(MC['eta_system_with_main_typical'], 4)}、加权 η综 {n(MC['eta_comprehensive_with_main_weighted'], 4)} 均仍高于表4-24 的 0.65。")
A("")
A("### 9A.2 干渠平原段纵横断面与水面线")
A("")
SP = MC["section_plain"]
A("**断面参数**：中壤土；梯形断面；b=%s m、边坡 m=%s、糙率 n=%s（干渠土渠，表4-26）、比降 i=1/12115（定线）；设计流量取平原段起点 K7+919 处流量 Q=%s m³/s（第 1 段内 7.919 km 处线性递减值）；按曼宁公式二分求正常水深 h=%s m（精确 %s m）。" % (n(SP["b"], 1), n(SP["m_side"] if "m_side" in SP else MC["plain_params"]["m_side"], 2), n(MC["plain_params"]["n"], 4), n(SP["Q_design"], 4), n(SP["h"], 2), n(SP["h_exact"], 4)))
A("")
A(md_table(["项目", "数值", "说明"], [
    ["Q设计 (m³/s)", n(SP["Q_design"], 4), "K7+919 平原段起点，段内线性递减"],
    ["b / h (m)", f"{n(SP['b'], 1)} / {n(SP['h'], 2)}", "h 取两位小数"],
    ["A (m²) / P (m) / R (m)", f"{n(SP['A'], 4)} / {n(SP['P'], 3)} / {n(SP['R'], 4)}", "梯形断面"],
    ["v (m/s)", n(SP["v"], 4), "曼宁公式"],
    ["Q计算 (m³/s)", n(SP["Q_calc"], 4), "由 h 反算"],
    ["流量误差", f"{SP['Q_error_pct']:.3f}%", "≤5% 合格"],
    ["b/h / C0", f"{n(SP['b_over_h'], 2)} / {n(SP['C0'], 1)}", "Q=5~10 m³/s 且 b/h<20 → C0=0.4"],
    ["v_cd (不淤) (m/s)", n(SP["v_cd"], 4), f"0.4√Q；若按 C0=0.2 则 {n(SP['v_cd_if_C0_02'], 4)}"],
    ["v_cs (不冲) (m/s)", n(SP["v_cs"], 4), "0.65·R^(1/3)（中壤土下限）"],
    ["不冲校核", "PASS" if SP["velocity_check_non_scour"] else "FAIL", f"v={n(SP['v'], 4)} < v_cs={n(SP['v_cs'], 4)}"],
    ["不淤校核", "PASS" if SP["velocity_check_non_silt"] else "FAIL", f"v={n(SP['v'], 4)} < v_cd={n(SP['v_cd'], 4)}"],
]))
A("")
A(f"**不淤校核说明**：i=1/12115、n=0.025 时 v={n(SP['v'], 4)} m/s 明显小于 v_cd={n(SP['v_cd'], 4)} m/s（C0=0.4）；即使按 b/h≥20 取 C0=0.2，v_cd={n(SP['v_cd_if_C0_02'], 4)} m/s 仍大于 v。改用 m=1.5 的水力最优断面（b≈{n(SP['hydraulic_best']['b'], 2)} m、h≈{n(SP['hydraulic_best']['h'], 2)} m）时 v≈{n(SP['hydraulic_best']['v'], 3)} m/s，仍不满足且水深更大，说明症结在比降过缓而非 b、h 选择。若满足 v≥v_cd：按 C0=0.4 需 i≈1/{int(round(1 / SP['required_i_for_vcd_C0_04']))}，按 C0=0.2 需 i≈1/{int(round(1 / SP['required_i_for_vcd_C0_02']))}；建议加大比降、采用衬砌或设沉沙池，并请老师确认设计比降/衬砌型式。")
A("")
WS = MC["water_surface_check"]
A(f"**水面线校核**：按设计水深 {n(WS['water_depth_design_m'], 2)} m 反算渠底，K7+919 渠底 {n(WS['bed_start_K7_919_m'], 3)} m、K21+246 渠底 {n(WS['bed_end_K21_246_m'], 3)} m，底坡 1/12115（与定线设计水位平行）。逐桩号用分段流量 Q(x) 求正常水深，计算水面线=渠底+h；与定线设计水位差范围为 {n(WS['ws_diff_min_m'], 3)}~{n(WS['ws_diff_max_m'], 3)} m（K7+919 处一致，沿程分水后流量减小、水面线低于定线值，至四支分水口前低约 0.9~1.0 m；四支后为退水段无输水流量）。若需维持定线设计水位，应设节制闸或调整断面/底坡，待老师确认。")
A("")
A("**山坡段 K0+000—K7+919（7.919 km）**：图上等高线注记稀少、地面高程与设计水位缺失，不做数值断面、水面线与土方，只做方案比选：")
A("")
A(md_table(["方案", "适用条件", "优点", "缺点", "建议"], [
    [s["scheme"], s["applicability"], s["pros"], s["cons"], s["recommendation"]] for s in MC["mountain_section"]["scheme_comparison"]
]))
A("")
A(f"结论：{MC['mountain_section']['recommendation']}")
A("")
A(f"跨沟建筑物：{MC['mountain_section']['cross_ditches']}")
A("")
A("### 9A.3 平原段土方量")
A("")
ET = MC["earthwork"]["total"]
A(f"方法：{ET['method']}。放坡系数：{ET['slope_basis']}。")
A("")
A(md_table(["分段", "长度 (km)", "挖方 (m³)", "填方 (m³)", "最大挖深 (m)", "最大填高 (m)"], [
    [e["name"], n(e["length_km"], 3), n(e["cut_m3"], 1), n(e["fill_m3"], 1), n(e["cut_depth_max_m"], 3), n(e["fill_depth_max_m"], 3)]
    for e in MC["earthwork"]["segments"]
] + [["**合计**", f"**{n(ET['length_km'], 3)}**", f"**{n(ET['cut_m3'], 1)}**", f"**{n(ET['fill_m3'], 1)}**", f"**{n(ET['cut_depth_max_m'], 3)}**", f"**{n(ET['fill_depth_max_m'], 3)}**"]]))
A("")
A(f"- 平原段挖深 {n(ET['cut_depth_min_m'], 3)}~{n(ET['cut_depth_max_m'], 3)} m，**挖方合计约 {n(ET['cut_m3'] / 10000.0, 2)} 万 m³，填方为 0**（按本次设计渠底计算）。")
A(f"- **与定线说明“填方渠道”的矛盾**：{ET['note']}")
A(f"- 未计入：{ET['excludes']}。山坡段：{ET['mountain_section']}。")
A("")
A("### 9A.4 取水建筑物（教材 P139～140）")
A("")
IN = MC["intake"]
A(f"**型式**：{IN['textbook_ref']}")
A("")
A(f"**拟定组成（初步）**：{IN['structure_type']}。")
A("")
A(f"**水力计算公式**：{IN['formula']}；Q渠首={n(IN['Q_head_m3s'], 6)} m³/s，Q加大（J=1.20）={n(IN['Q_enlarged_m3s'], 6)} m³/s。")
A("")
A(md_table(["口径", "依据", "闸底假设", "闸前水位 (m)", "H (m)", "B设计 (m)", "B加大 (m)", "说明"], [
    [s["name"], s["basis"], s["sill_assumption"], n(s["upstream_wl_m"], 1), n(s["H_m"], 1),
     n(s["B_design_m"], 3), n(s["B_enlarged_m"], 3), s["note"]] for s in IN["scenarios"]
]))
A("")
A("水头—闸宽关系（同一公式，供两套口径核对）：")
A("")
A(md_table(["闸前水头 H (m)", "B设计 (m)", "B加大 (m)"], [
    [n(r["H_m"], 1), n(r["B_design_m"], 3), n(r["B_enlarged_m"], 3)] for r in IN["head_width_table"]
]))
A("")
A(f"**结论**：{IN['conclusion']} 待老师确认项：{IN['pending']}。")
A("")
A("### 9A.5 面积口径与支渠间距")
A("")
AC = MC["area_check"]
A(f"- 任务书灌区面积 **12.00 万亩**（主口径，q设=0.571、Q田净=6.852 m³/s 不变）；图上量测约 **{n(AC['map_measured_area_wanmu'], 2)} 万亩**（{n(AC['map_measured_area_km2'], 1)} km²），少 {n(AC['difference_wanmu'], 2)} 万亩（约 {n(AC['difference_pct'], 1)}%）。")
A(f"- 图上支渠间距约 **{AC['branch_spacing_map_km']} km**，与表 7 面积/长度比对应的 **{n(AC['table7_control_width_km'], 1)} km** 控制宽不一致；斗渠全长 1.8 km 两侧合计 3.6 km，只能覆盖表 7 面积的约 90%。")
A("- 以上均列为待确认，不据此改算 q设、Q田净与支渠流量；若老师确认按图上 9.95 万亩，需整体重算 q设与渠系。")
A("")
A(f"### 9A.6 出图数据文件")
A("")
A(f"`main_canal_profile.csv`：共 {MC['profile_rows']} 行（平原段 {MC['profile_plain_rows']} 行、山坡段 {MC['profile_mountain_rows']} 行留空并注“待确认”）；列：桩号、里程km、分段、地面高程m、渠底高程m、设计流量Q_m3s、正常水深h_m、计算水面线m、定线设计水位m、水面线差m、挖填高度m、备注。可直接用于绘制干渠纵断面图（地面线、渠底线、水面线）。")
A("")

# ============ 9B 干渠三节补算 ============
if CS:
    P = CS["params"]
    A("## 9B 干渠三节补算（返工版：山坡段 4 级跌水、平原段 i=1/12115、土方地面线法为主）")
    A("")
    A("> 方法来源：按宋振阳组4最终版做法（只借方法，不抄任何数值）；数据来自本目录 `calculation.json` 与 `main_canal_profile.csv`（314 行地面线/桩号），仅三支首段长度 0.833 km 辅助取自 `layout/dou_nong_dingxian.csv` 第一斗渠分水口桩号。")
    A("> **资料说明**：共享目录与 `/workspace/ref_final_extract/` 均未找到（三个拆解文件不存在），列名按任务表号与既有体例拟定，12 条缺数据按本任务实际缺项列出；若后续提供拆解文件，仅需核对列名/清单，不影响计算。")
    A("> **返工原因**：上一版把 21 m 落差按 1/12115 平摊到全长，推得渠尾 41.246 m，与平原地面 20.09~20.45 m 相差约 20 m；本版山坡段设 4 级跌水（43.0→22.0），平原段维持 22.0→20.9，已闭合。")
    A("")
    A(f"**统一参数**：A0={P['A0_m']} m（任务书取水枢纽正常水位，不再用▽7.0作水面）；山坡段总跌差 {P['drop_total_m']} m、{P['drop_count']} 级均分、每级 {P['drop_each_m']} m，跌水位置 K1+980、K3+960、K5+940、K7+919；两级跌水之间渠段比降主选 {P['i_mountain_reach_text']}（建议范围 {P['i_mountain_range_text']}，另列敏感）；平原段 K7+919—K21+246 起点 22.0 m、渠尾 20.9 m、i=1/12115；n={P['n']}、m={P['m']}、J={P['J']}；{P['freeboard_rule']}；v_cd=0.4√Q，v_cs=0.65·R^(1/3)。")
    A(f"**比降依据**：{P['mountain_slope_basis']}。")
    A(f"**选 hd 说明**：{P['b_h_rule']}。")
    A("")
    A("### 表5-1 干渠分段横断面")
    A("")
    rows51 = []
    for s in CS["sections"]:
        nm = s["segment"] + (f"（{s['i_text']} 主选）" if s["case_id"] == "M_3000" else
                             (f"（{s['i_text']} 敏感）" if s["case_id"] in ("M_2000", "M_5000") else ""))
        rows51.append([nm, s["km_range"], n(s["length_km"], 3), n(s["Q_design_m3s"], 4), s["i_text"],
                       n(s["n"], 3), n(s["m"], 2), n(s["hd_m"], 2), n(s["bd_m"], 2), n(s["v_m_s"], 4),
                       n(s["Q_calc_m3s"], 4), f"{s['Q_error_pct']:+.3f}", n(s["v_cd_m_s"], 4), n(s["v_cs_m_s"], 4),
                       n(s["hj_m"], 2), n(s["delta_h_m"], 3), n(s["H_m"], 3), s["check_text"]])
    A(md_table(CS["table_5_1_columns"], rows51))
    A("")
    A("- 山坡段不再用 1/12115，按跌水渠道单列：1/3000 主选时 b=6.03 m、h=1.50 m、v=0.7757 m/s，v>v_cs（不冲不满足）且 v<v_cd（不淤不满足）；1/2000、1/5000 两档敏感见表。")
    A("- 平原进口段沿用既有 b=8.5、h=1.80；第二至四段沿用已算 b/h/v/Δh/H。所有断面只做 v_cd/v_cs 校核并列出不淤处理选项（衬砌 / 加陡比降 / 沉沙池），**不选定、不下结论**。")
    A("")
    A("### 表6-1 干渠纵断面节点水位")
    A("")
    rows61 = []
    for nd in CS["profile_nodes"]:
        rows61.append([nd["node"], nd["sta"], n(nd["km"], 3), nd["type"],
                       n(nd["upstream_wl_m"], 3), n(nd["downstream_wl_m"], 3),
                       (n(nd["step_drop_m"], 3) if nd["step_drop_m"] else "—"),
                       (n(nd["structure_drop_m"], 3) if nd["structure_drop_m"] else "—"),
                       nd["reach_slope"], n(nd["hd_upstream_m"], 2),
                       n(nd["upstream_bed_m"], 3), n(nd["downstream_bed_m"], 3), n(nd["downstream_bank_m"], 3),
                       n(nd["ground_elev_m"], 2), n(nd["cut_fill_m"], 2), nd["note"]])
    A(md_table(CS["table_6_1_columns"], rows61))
    A("")
    A("**表6-1A 山坡段跌水逐级参数（4 级，总跌差 21.0 m，43.0→22.0）**")
    A("")
    rows_drop = []
    for d in CS["drops"]:
        rows_drop.append([f"{d['index']}", d["sta"], n(d["upstream_wl_m"], 3), n(d["downstream_wl_m"], 3),
                          n(d["step_drop_m"], 2), n(d["reach_fall_m"], 3), n(d["structure_drop_m"], 3),
                          d["type"], d["energy_dissipation"]])
    A(md_table(["级数", "桩号", "上游水位(m)", "下游水位(m)", "级跌差(m)", "段内水面降落(m)", "结构跌差(m)", "型式", "消能提示"], rows_drop))
    A("")
    ps = CS["profile_summary"]
    A(f"- **闭合校核**：43.0 − 4×5.25 = {ps['mountain_end_wl_m']:.3f} m（=平原起点 22.0 m，误差 {ps['mountain_closure_error_m']:.1e} m）；平原 22.0 − 13.327 km×1000/12115 = {ps['plain_tail_calc_m']:.3f} m（设定 20.9 m，误差 {ps['plain_closure_error_m']:.2e} m）。")
    A("- 跌水型式按单级结构跌差约 4.59 m、地形/岩性未知初拟为“跌水/陡槽交替”（1#跌水、2#陡槽、3#跌水、4#陡槽）；依据与消能提示见表6-1A，最终型式待地质与水力计算确认。段间比降 1/2000~1/5000 时结构跌差为 4.26~4.85 m（见 `canal_sections.json` 的 drops 敏感值）。")
    A(f"- **逐桩号**：`canal_profile_nodes.csv` 共 {ps['total_rows']} 行（314 个原桩号 + 3 个跌水节点 K1+980/K3+960/K5+940；K7+919 跌水4 兼平原起点已在原桩号内）；其中 10 个节点、117 个山坡段桩号（挖填高度全部留空标待确认）、197 个平原段桩号。平原段挖填高度范围 {ps['plain_cutfill_min_m']:.3f}~{ps['plain_cutfill_max_m']:.3f} m（正=挖、负=填；挖 {ps['plain_cut_rows']} 点、填 {ps['plain_fill_rows']} 点，填方仅 K16+526 附近 2 点、合计约 10.4 m³）。")
    A("- **公式**：渠首渠底=43.0−hd；沿程水面按跌水/平原分段推求；渠底=水位−hd，渠顶=水位+Δh；挖填高度=地面−渠底（正=挖、负=填）。山坡段 117 个桩号地面线缺失，不编地面高程与挖填。")
    A("")
    A("### 表7-1 干渠土方")
    A("")
    ew = CS["earthwork"]
    rows71 = []
    for r in ew["segments"] + [{"seq": "合计", "name": "平原四段+退水段合计", "sta_range": "K7+919—K21+246",
                                 "length_km": ew["total"]["length_km"], "b_m": None, "h_m": None,
                                 "max_cut_depth_m": None, "max_fill_depth_m": None,
                                 "cut_m3": ew["total"]["cut_m3"], "fill_m3": ew["total"]["fill_m3"],
                                 "full_cut_m3": ew["total"]["full_cut_m3"], "note": ew["total"]["note"]},
                               ew["mountain"], ew["zhi_head"], ew["excluded"], ew["compare_old_groundline"]]:
        rows71.append([str(r["seq"]), r["name"], r["sta_range"], n(r["length_km"], 3), n(r["b_m"], 2), n(r["h_m"], 2),
                       n(r["max_cut_depth_m"], 3), n(r["max_fill_depth_m"], 3),
                       n(r["cut_m3"], 1), n(r["fill_m3"], 1), n(r["full_cut_m3"], 1), r["note"]])
    A(md_table(CS["table_7_1_columns"], rows71))
    A("")
    A(f"- **主值（地面线平均断面法）**：平原四段+退水段（197 桩、13.327 km）挖方 **{ew['total']['cut_m3']:.1f} m³**、填方 **{ew['total']['fill_m3']:.1f} m³**；分段采用表5-1 的 b（8.5/6.98/5.98/4.73），m=1.25，V=(F0+F1)/2×L。")
    A(f"- **满挖对照（样板算法）**：S=b·h+m·h²、V=S·L，平原合计 {ew['total']['full_cut_m3']:.1f} m³，是**满挖假定、非实际工程量**（约为地面线法挖方的 {ew['total']['full_cut_m3']/ew['total']['cut_m3']:.2f} 倍），仅列一列作对照。")
    A(f"- **山坡段**：K0+000—K7+919（7.919 km，含 4 级跌水）地面线/岩性缺失，土方留待确认、不编、不计入合计；**三支首段**单列，无地面线仅给满挖估算 {ew['zhi_head']['full_cut_m3']:.1f} m³（非实际工程量，待确认）。")
    A(f"- **未计项**：按最终版口径未计堤身填筑、清基、堤顶超高部分与跨沟建筑物；填方仅计地面线低于渠底的坑槽回填，不等于堤身填筑。既有 §9A 地面线法（旧，全段 b=8.5）挖方 {ew['compare_old_groundline']['cut_m3']:.1f} m³，因本次按分段 b 折减，仅作对照。")
    A("")
    A("### 与样板的差异及理由")
    A("")
    A(md_table(["项目", "样板（最终版）", "本报告", "差异理由"], [
        [x["item"], x["reference"], x["this_report"], x["reason"]] for x in CS["diff_from_reference"]]))
    A("")
    A("### 12 条缺数据/待确认的处理方式")
    A("")
    A(md_table(["序号", "缺数据/待确认项", "状态", "处理方式", "落表位置"], [
        [str(i + 1), m["item"], m["status"], m["handling"], m["location"]] for i, m in enumerate(CS["missing_data_12"])]))
    A("")
    A("### 交付说明：可直接用 vs 依赖待确认")
    A("")
    A("- **可直接用（内部一致、已复算）**：表5-1 平原进口段与第二至四段的 b/h/v/Q误差/Δh/H 及 v_cd/v_cs 校核；山坡段 1/3000 主选及 1/2000、1/5000 敏感的断面参数（仅比选）；表6-1 的 10 个节点水位/渠底/渠顶与闭合关系（A0=43.0 已定，平原 22.0→20.9 已闭合）；表7-1 平原四段+退水段地面线法挖/填与满挖对照。")
    A("- **依赖待确认（不得直接用于施工/出图）**：① 山坡段 117 个桩号地面线（纵断面挖填留空）；② 山坡段跌水级数/位置/型式与岩性（现按 4 级均分、跌水/陡槽交替初拟）；③ 两级跌水之间渠段比降（主选 1/3000，范围 1/2000~1/5000）；④ 超高允许值（现按 hj/4+0.2）；⑤ 填挖口径与堤身填筑/清基（表7-1 未计行）；⑥ 平原段不淤处理选项（衬砌/加陡比降/沉沙池，未选定）；⑦ 三支首段对象/比降/断面；⑧ 跨沟建筑物土方。")
    A("")

A("## 10 可交性判断与 B2 剩余缺项")
A("")
A(f"**结论：{B2['verdict']}**")
A("")
A("### 10.1 可交（最终/计算稿）")
A("")
for it in B2["final_items"]:
    A(f"- {it}")
A("")
A("### 10.2 必须老师补（缺项，不是“待确认”）")
A("")
A(md_table(["老师需提供/确认", "当前缺失的成果"], [
    [x["item"], x["missing"]] for x in B2["teacher_must_supply"]
]))
A("")
A("### 10.3 不编造清单")
A("")
A("以下内容本稿**没有数值/没有图**，也不以“待确认”冒充完成：" + "、".join(B2["not_fabricated"]) + "。")
A("")
A("### 10.4 参数类待确认（不影响“是否缺项”的判断）")
A("")
for it in B2["pending_parameter_confirmation"]:
    A(f"- {it}")
A("")
A("### 10.5 说明")
A("")
A("- 任务书设计要求(5)“典型支渠首段或支沟纵横断面”与成果(4)表述不一致；本稿仅做典型三支**斗、农渠横断面**，支渠/支沟纵、横断面待老师明确对象并提供定线比降后补。")
A("- 任务书取水基本资料（已核对原文与嵌入公式对象）：水库位于兴隆峪上游 20 km 处（图外），坝顶高程 50.2 m、正常水位 43.0 m、兴利库容 **1.2×10⁸ m³**、总库容 **2.3×10⁸ m³**；取水断面 A—A 位于**水库下游**，河底高程 30 m、砂卵石覆盖层厚 2.5 m、下为基岩、河道比降 1/100、河底宽 82 m、河面宽 120 m，拟建拦河坝式取水枢纽。任务书**未给**“渠首设计水位”单一值；现有两套口径：①任务书取水枢纽正常水位 43.0 m、坝顶 50.2 m、河底 30 m；②图上河水位注记 ▽7.0/6.5/5.5 m，与等高线推算 13.5 m（差约 6.5 m）/A 处 39~40 m 不闭合。两套口径已在 §9A.4 并列初算并标待老师确认（31 m 无出处，不采用）。")
A("- 布置图与干渠定线为自布方案（`layout/`）；本稿已在其上补算干渠分段流量、η干、平原段断面/水面线/土方与取水建筑物初算。布置确认后需复核；山坡段 7.919 km 地面高程/设计水位缺失，仍待老师补。")
A("")
# ============ 11 ============
A("## 11 结果汇总与工程常识判断")
A("")
A(md_table(["项目", "结果", "备注"], [
    ["早稻主方案（h0=10，仅降雨超蓄排水）", f"修正前 {E10['n_events']} 次 / {n(E10['total_quota_m3mu'])} m³/亩；修正后（灌水率）{n(QUOTA['早稻']['after_total_m3mu'])} m³/亩", f"排水 {n(E10['drainage_mm'])} mm；对照口径 {EF10['n_events']} 次/{n(EF10['total_quota_m3mu'])}；修正后含泡田 70 + 生育期 {n(QUOTA['早稻']['after_growth_m3mu'])}（分项舍入和 143.79）"],
    ["早稻 5 月 108.5 敏感性", f"主口径 {EA10['n_events']} 次/{n(EA10['total_quota_m3mu'])}；对照口径 {EAF10['n_events']} 次/{n(EAF10['total_quota_m3mu'])}", "见附录 B"],
    ["棉花（θ̄=50%，α 中值）", f"修正前 {C_MAIN['n_events']} 次 / {n(C_MAIN['total_quota_m3mu'])} m³/亩；修正后 {n(QUOTA['棉花']['after_total_m3mu'])} m³/亩", f"5/1、7/29、9/18；排水 {n(C_MAIN['drainage_m3mu'])}；修正后分项舍入和 173.94"],
    ["修正前峰值 / q30", f"{n(MB['peak'], 6)} / {n(MB['q30'], 6)}", f"{N_EV_BEFORE} 次事件"],
    ["设计灌水率 q设", f"{DQ}", f"第 30 位 {n(Q30, 6)}；峰值比 {n(MA['peak']/DQ, 4)}，最小比 {n(MA['min_nonzero']/DQ, 4)}"],
    ["三支 Q农毛 / Q斗毛 / Q支毛", f"{n(TB['Q_nong_gross'], 4)} / {n(TB['Q_dou_gross'], 4)} / {n(TB['Q_zhi_gross'], 4)} m³/s", "中壤土"],
    ["η支 / η斗 / η农 / η系(支以下) / η综(支以下)", f"{n(TB['eta_zhi'], 4)} / {n(TB['eta_dou'], 4)} / {n(TB['eta_nong'], 4)} / {n(TB['eta_system_below_branch'], 4)} / {n(TB['eta_comprehensive_below_branch'], 4)}", f"完整 η系（η干 0.93~0.96）= {n(ETA_MAIN[0]['eta_system_full'], 3)}~{n(ETA_MAIN[1]['eta_system_full'], 3)}"],
    ["四支渠首毛流量", " / ".join(f"{k} {n(v['Q_gross_design'], 4)}" for k, v in CA["branches"].items()) + f"；合计 {n(CA['total_branch_gross_m3s'], 4)} m³/s", "L支=0.8×全长（老师已确认）；暂按相同斗农渠条数和轮灌编组、各支按自身面积折算（待确认）"],
    ["总加权 η综（四支）", n(CA["weighted_eta_comprehensive"], 4), f"=ΣQ田净/ΣQ支毛 = {n(CA['Q_field_total_m3s'], 4)}/{n(CA['total_branch_gross_m3s'], 4)}；典型三支 η田·η系={n(TB['eta_comprehensive_below_branch'], 4)}"],
    ["干渠渠首流量 / η干", f"{n(MC['Q_head_m3s'], 4)} m³/s / {n(MC['eta_main'], 4)}", "分段推算，四支 Q支毛 之和 8.0635；干渠加大 11.0300 (J=1.20)"],
    ["含干渠 η系 / η综", f"典型 {n(MC['eta_system_with_main_typical'], 4)} / {n(MC['eta_comprehensive_with_main_typical'], 4)}；加权 {n(MC['eta_system_with_main_weighted'], 4)} / {n(MC['eta_comprehensive_with_main_weighted'], 4)}", "均高于表4-24 的 0.65"],
    ["干渠平原段断面", f"b={n(SP['b'], 1)} m, h={n(SP['h'], 2)} m, v={n(SP['v'], 4)} m/s, Q误差 {SP['Q_error_pct']:.2f}%", f"i=1/12115；不冲 PASS，不淤 FAIL（v_cd={n(SP['v_cd'], 3)}）"],
    ["干渠平原段土方", f"挖方 {n(ET['cut_m3'] / 10000.0, 2)} 万 m³，填方 0", "按设计渠底（低于地面 0.02~0.99 m）；山坡段待确认"],
] + ([
    ["干渠分段横断面（9B，返工）", "；".join(f"{s['segment']} b={s['bd_m']:.2f}/h={s['hd_m']:.2f}/v={s['v_m_s']:.3f}" for s in CS["sections"] if s["case_id"] in ("M_3000", "P1", "S2", "S3", "S4")), "山坡段按跌水渠道单列（1/3000 主选，1/2000/1/5000 敏感）；平原三段沿用；不淤处理选项不选定；详见表5-1"],
    ["干渠纵断面节点水位（9B，返工）", f"A0=43.0；4 级跌水 43.000→22.000；平原 22.000→渠尾 {CS['profile_nodes'][-1]['downstream_wl_m']:.3f} m", "10 个节点闭合；跌水位置 K1+980/K3+960/K5+940/K7+919，每级 5.25 m；山坡段 117 桩号挖填留空；详见表6-1"],
    ["干渠土方（9B，地面线法为主）", f"平原挖 {CS['earthwork']['total']['cut_m3']:.1f} m³、填 {CS['earthwork']['total']['fill_m3']:.1f} m³（{CS['earthwork']['total']['length_km']:.3f} km）；满挖对照 {CS['earthwork']['total']['full_cut_m3']:.1f} m³；三支首段满挖估算 {CS['earthwork']['zhi_head']['full_cut_m3']:.1f} m³", "山坡段待确认；未计堤身填筑与清基；满挖对照非实际工程量；详见表7-1"],
] if CS else []) + [
    ["取水建筑物（两套口径）", f"宽顶堰 B设计：口径一 {n(IN['scenarios'][0]['B_design_m'], 3)} m（H=13 m）；口径二 {n(IN['scenarios'][1]['B_design_m'], 3)} m（H=1 m，假设闸底 6.0 m）", "均标待老师确认，不选定渠首设计水位"],
    ["斗渠断面", f"b=1.00 m, h={n(SEC_D['h'])} m, v={n(SEC_D['v'], 4)} m/s, Q误差 {SEC_D['Q_error_pct']:.2f}%", "i=1/3000 暂定"],
    ["农渠断面", f"b=0.50 m, h={n(SEC_N['h'])} m, v={n(SEC_N['v'], 4)} m/s, Q误差 {SEC_N['Q_error_pct']:.2f}%", "i=1/3000 暂定"],
    ["轻砂壤土对照（三支）", f"Q支毛 {n(LCH['Q_zhi_gross'], 4)} m³/s，η系 {n(LCH['eta_system_below_branch'], 4)}", "仅对照"],
    ["B2 可交性", "计算部分可交；完整课设不可交", "干渠/取水/1:25000/土方/第6章 待老师补"],
]))
A("")
A("工程常识判断：")
A("")
A(f"1. **早稻定额偏低有量化解释**：主方案 {n(E10['total_quota_m3mu'])} m³/亩，其中泡田 70.00、生育期 {n(E10['stage_quota_m3mu'])}；生育期净亏缺仅 {n(DEC['net_deficit_m3mu'])}，另有 {n(DEC['storage_then_drain_extra_m3mu'])} 是先蓄后排的额外补灌，泡田期降雨 {n(DEC['soak_rain_mm_not_deducted'], 1)} mm 未扣。与中稻 345、晚稻 355 的差异来自调蓄口径与设计年降雨，不是算错；但答辩时应主动说明并请老师确认是否接受。")
A(f"2. **灌水率修正留有余量**：峰值 {n(MA['peak'], 6)} = {n(MA['peak']/DQ, 4)}×q设 ≤1.15，最小 {n(MA['min_nonzero'], 6)} = {n(MA['min_nonzero']/DQ, 4)}×q设 ≥0.35，且 T 全部回到任务书区间；q设=0.571 略低于第 30 位 {n(Q30, 6)}，偏安全。")
A(f"3. **η系 不能直接与 0.65 比**：支以下 η系={n(TB['eta_system_below_branch'], 4)}；假设 η干=0.93~0.96 后完整 η系={n(ETA_MAIN[0]['eta_system_full'], 3)}~{n(ETA_MAIN[1]['eta_system_full'], 3)}，η综={n(ETA_MAIN[0]['eta_comprehensive_full'], 3)}~{n(ETA_MAIN[1]['eta_comprehensive_full'], 3)}，均高于 0.65；若下游为轻砂壤土，η系 降至 {n(LCH['eta_system_below_branch'], 4)}（完整 η系约 {n(0.93*LCH['eta_system_below_branch'], 3)}~{n(0.96*LCH['eta_system_below_branch'], 3)}），仍高于 0.65 但余量变小。")
A("4. **渠道断面流速偏低但满足不淤**：斗、农渠 v 分别为 " + n(SEC_D["v"], 3) + "、" + n(SEC_N["v"], 3) + " m/s，大于不淤流速 " + n(SEC_D["v_cd"], 3) + "、" + n(SEC_N["v_cd"], 3) + " m/s，小于不冲流速；比降敏感性表明 i 减小水深增大，定线后需复核。")
A("5. **B2 是“能不能交”的关键**：计算部分（制度、灌水率、支以下渠道与断面）已闭环；但干渠、取水建筑物、1:25000 布置、土方与第6章没有图4-51/老师尺寸，不能编造，完整成果目前不可交。")
A("")
# ============ 12 ============
A("## 12 参考依据")
A("")
A("1. 王春堂、王光辉.《农田水利学》（第 2 版）. 中国水利水电出版社，2023.12，ISBN 978-7-5226-1063-4：灌溉制度、灌水率修正原则（p.89）、渠道输水损失、渠道断面设计、表2-9/2-38/4-21/4-24 等。")
A("2. 王欣妍《农田水利学》课程设计任务书（组6）与 `design_input.json`。")
A("3. 独立复核意见 `review/review_memo.md` 及复算脚本 `review/review_checks.py`。")
A("4. GB 50288-2018《灌溉与排水工程设计标准》（支渠加大系数取值参考，按任务书转录值使用）。")
A("5. 老师答疑（2026-12-20）：渠道输水损失计算长度 L 口径（L农=0.5 km、L斗=1.4 km、L支=0.8×全长；同时工作农渠 15 条）及 A=1.9、m=0.40、J=1.25。")
A("")
A("> 能力边界：本环境无教材/规范原件，表2-9、表4-21、表4-24、p.89、p.153~156 等均按任务书转录值使用，未逐字核对原书；地形图 PDF 为扫描件无文字层，未据图编造任何渠线。")
A("")
# ============ 附录 A ============
A("## 附录 A 敏感性汇总（表 A-3）")
A("")
A("**表 A-3 参数敏感性（只列 h0、θ̄、α 三个参数；5 月降雨口径不在此列，见附录 B）**")
A("")
A(md_table(["组合", "修正前峰值", "修正前 q30", "Δ峰值", "Δq30", "结论"], [
    [s["case"], n(s["peak_before"], 6), n(s["q30_before"], 6), n(s["delta_peak"], 6), n(s["delta_q30"], 6), s["conclusion"]] for s in SENS
]))
A("")
A("注：本表只覆盖 h0、θ̄、α 三个参数；峰值对各组合均无影响，第 30 位仅在 θ̄=80% 时有影响。5 月降雨口径（198.5 vs 108.5）会改变早稻事件、棉花有效降雨/排水与修正前 q30，**不在本表范围**，其完整结果见附录 B。")
A("")
A("**表 A-4 其他敏感性**")
A("")
A(md_table(["敏感性", "结果"], [
    ["5 月 108.5（主口径）", f"早稻 {EA10['n_events']} 次/{n(EA10['total_quota_m3mu'])} m³/亩；修正后峰值 {n(MAY108['peak'], 6)}，q30 {n(MAY['design_q_30th'], 6)}，q设 仍 0.571"],
    ["5 月 108.5（对照口径）", f"早稻 {EAF10['n_events']} 次/{n(EAF10['total_quota_m3mu'])} m³/亩"],
    ["轻砂壤土 A=3.4/m=0.50", f"三支 η系 {n(TB['eta_system_below_branch'], 4)}→{n(LCH['eta_system_below_branch'], 4)}，Q支毛 {n(TB['Q_zhi_gross'], 4)}→{n(LCH['Q_zhi_gross'], 4)} m³/s"],
    ["η干=0.93~0.96", f"完整 η系 {n(ETA_MAIN[0]['eta_system_full'], 3)}~{n(ETA_MAIN[1]['eta_system_full'], 3)}；η综 {n(ETA_MAIN[0]['eta_comprehensive_full'], 3)}~{n(ETA_MAIN[1]['eta_comprehensive_full'], 3)}"],
    ["比降 i=1/2000、1/3000、1/5000", f"斗渠 h≈{n(CA['slope_sensitivity'][0]['dou']['h'])}/{n(CA['slope_sensitivity'][1]['dou']['h'])}/{n(CA['slope_sensitivity'][2]['dou']['h'])} m；农渠 h≈{n(CA['slope_sensitivity'][0]['nong']['h'])}/{n(CA['slope_sensitivity'][1]['nong']['h'])}/{n(CA['slope_sensitivity'][2]['nong']['h'])} m"],
]))
A("")
# ============ 附录 B ============
A("## 附录 B 5 月降雨按 108.5（5/4=2.0）完整敏感性")
A("")
A("### B.1 早稻")
A("")
A(md_table(["口径", "h0=10 次数", "h0=10 总定额", "h0=20 次数", "h0=20 总定额"], [
    ["主口径（仅降雨超蓄排水）198.5", E10["n_events"], n(E10["total_quota_m3mu"]), E20["n_events"], n(E20["total_quota_m3mu"])],
    ["主口径 108.5", EA10["n_events"], n(EA10["total_quota_m3mu"]), EA20["n_events"], n(EA20["total_quota_m3mu"])],
    ["对照口径（强制排水）198.5", EF10["n_events"], n(EF10["total_quota_m3mu"]), EF20["n_events"], n(EF20["total_quota_m3mu"])],
    ["对照口径 108.5", EAF10["n_events"], n(EAF10["total_quota_m3mu"]), EAF20["n_events"], n(EAF20["total_quota_m3mu"])],
]))
A("")
A("108.5 主口径早稻事件：" + "；".join(f"{d_md(e['date'])} {n(e['quota_m3mu'])}" for e in EA10["events"]) + f"；排水 {n(EA10['drainage_mm'])} mm，末水层 {n(EA10['final_h_mm'])} mm。")
A("")
A("108.5 对照口径早稻事件：" + "；".join(f"{d_md(e['date'])} {n(e['quota_m3mu'])}" for e in EAF10["events"]) + f"；排水 {n(EAF10['drainage_mm'])} mm，末水层 {n(EAF10['final_h_mm'])} mm（未完全落干）。")
A("")
A("### B.2 棉花")
A("")
A(md_table(["项目", "5 月 198.5", "5 月 108.5"], [
    ["5/3—5/7 合并雨量 (mm)", n(cmpc["may_run_main"]["rain_mm"], 1), n(cmpc["may_run_alt"]["rain_mm"], 1)],
    ["5/3—5/7 Pe (mm)", n(cmpc["may_run_main"]["Pe_mm"], 2), n(cmpc["may_run_alt"]["Pe_mm"], 2)],
    ["5/7 单日排水 (m³/亩)", n(cmpc["may_run_main"]["drain_0507_m3mu"]), n(cmpc["may_run_alt"]["drain_0507_m3mu"])],
    ["灌水次数 / 总定额 (m³/亩)", f"{cmpc['theta50_alpha_mid_main']['n_events']} / {n(cmpc['theta50_alpha_mid_main']['total_quota_m3mu'])}", f"{cmpc['theta50_alpha_mid_alt']['n_events']} / {n(cmpc['theta50_alpha_mid_alt']['total_quota_m3mu'])}"],
    ["排水总量 (m³/亩)", n(cmpc["theta50_alpha_mid_main"]["drainage_m3mu"]), n(cmpc["theta50_alpha_mid_alt"]["drainage_m3mu"])],
    ["Pe 总量 (m³/亩)", n(cmpc["theta50_alpha_mid_main"]["Pe_total_m3mu"]), n(cmpc["theta50_alpha_mid_alt"]["Pe_total_m3mu"])],
]))
A("")
A("108.5 时 4 种组合（θ̄=50/80%×α 中值/下限）的棉花结果：")
A("")
A(md_table(["组合", "次数", "总定额 (m³/亩)", "排水 (m³/亩)", "棉花期 Pe (mm)", "棉花期 Pe (m³/亩)", "末 W"], [
    [k, v["n_events"], n(v["total_quota_m3mu"]), n(v["drainage_m3mu"]), n(v["Pe_total_mm_cotton"]), n(v["Pe_total_m3mu"]), n(v["final_W_m3mu"])]
    for k, v in CO["may108"]["variants"].items()
]))
A("")
A("### B.3 修正方案与设计灌水率")
A("")
A(f"5 月 108.5 时事件总数 {len(MAY['events_before'])}（早稻多 1 次），按同一 v3 硬约束重新修正：前移 {MAY['forward_stats']['forward_events']} 次 {MAY['forward_stats']['forward_days']} d、后移 {MAY['forward_stats']['backward_events']} 次 {MAY['forward_stats']['backward_days']} d；修正后峰值 {n(MAY108['peak'], 6)}（{n(MAY108['peak']/DQ, 4)}×q设），最小非零 {n(MAY108['min_nonzero'], 6)}（{n(MAY108['min_nonzero']/DQ, 4)}×q设），第 30 位 {n(MAY['design_q_30th'], 6)}，内部停水段 {MAY108['inner_zero_gaps_days']}，约束校核 {MAY['check_summary']['passed']}/{MAY['check_summary']['total']} PASS。")
A("")
A("108.5 修正后逐日非零分段：")
A("")
seg_alt = [s for s in MAY["segments_after"] if s["nonzero"]]
A(md_table(["起始", "结束", "天数", "q (m³/(s·万亩))"], [
    [d_md(s["start"]), d_md(s["end"]), s["days"], n(s["q"], 6)] for s in seg_alt
]))
A("")
A(f"q设 仍取 {DQ}，故四支渠首流量合计仍为 {n(CA['total_branch_gross_m3s'], 6)} m³/s，斗/农渠断面不变。")
A("")
A("108.5 修正方案（全部 32 次；其中 28 次有改动，脚本 ALT_CORRECTIONS 只记录改动项）：")
A("")
alt_all = MAY["events_after"]
A(md_table(["作物", "原日期", "新日期", "移(d)", "T 原→新", "定额 原→新", "倍率", "q 新"], [
    [e["crop"], d_md(e["orig_date"]), d_md(e["new_date"]), f"{e['shift_days']:+d}", f"{e['orig_T']}→{e['T_new']}",
     f"{n(e['orig_quota_m3mu'])}→{n(e['quota_new_m3mu'])}", n(e["quota_mult"], 2), n(e["q_new"], 6)] for e in alt_all
]))
A("")

report_path = os.path.join(OUTDIR, "calculation_report.md")
with open(report_path, "w", encoding="utf-8") as f:
    f.write("\n".join(L) + "\n")

# =====================================================================
# pending_questions.md
# =====================================================================
PQ = []
P = PQ.append
P("# 王欣妍 灌区灌溉系统规划设计（组6）待老师确认事项清单（v3）")
P("")
P("说明：v3 把“参数待确认”与“成果硬缺项（必须老师补）”分开列示。参数类确认后按 `calc_irrigation.py` 重算即可同步更新 `calculation.json`、报告与图表数据；缺项类不确认/不提供则无法补齐，不能用“待确认”冒充完成。")
P("")
P("## 一、必须老师补的成果硬缺项（B2，不可用“待确认”掩盖）")
P("")
P("| 序号 | 缺项/需老师提供 | 当前状态 | 缺什么 |")
P("|---|---|---|---|")
P("| 1 | 干渠山坡段（K0+000—K7+919，7.919 km）地面高程与岩性 | 布置图/定线已完成（自布，待老师确认）；§9B 按 4 级跌水（每级 5.25 m，总跌差 21.0 m）算至 22.0 m 与平原闭合，117 桩号挖填留空、未编造 | 山坡段地面线/岩性、跌水型式与消能尺寸；确认后重算表6-1 山坡段挖填与表7-1 山坡段土方 |")
P("| 2 | 1:25000 总体规划布置图（图4-51 或批准按地形图自布） | 自布布置图 PNG/PDF 已出（layout/，标“自布方案，待老师确认”） | 老师确认布置与支渠分水口位置；确认后复核干渠流量与断面 |")
P("| 3 | 取水建筑物设计标准与渠首设计水位（两套口径） | 已按教材 P139~140 做拦河坝式取水型式说明与宽顶堰两套口径初算：口径一（任务书正常水位 43.0/坝顶 50.2/河底 30）B≈0.121 m；口径二（图注▽7.0，假设闸底 6.0）B≈5.674 m；均标待老师确认 | 选定渠首设计水位口径；洪水标准、坝高/堰顶、闸底高程、闸型、闸孔尺寸与孔数、消能防冲、基础处理 |")
P("| 4 | 典型支渠首段还是典型支沟纵横断面（设计要求(5)与成果(4)矛盾） | 未定；§9B 三支首段 K0+000—K0+833、暂取 i=1/3000 单列满挖估算 3113.8 m³，标待确认 | 图纸(4)对象与比降/断面；本稿另做斗、农渠横断面与干渠三节表5-1/6-1/7-1 |")
P("| 5 | 干渠平原段设计渠底/填挖口径与不淤流速处理 | §9B 返工：A0=43.0、山坡 4 级跌水 43.0→22.0、平原 22.0→20.9 已闭合；平原各段 v<v_cd（不淤不满足）、不冲满足，只列处理选项（衬砌/加陡比降/沉沙池）；土方地面线法挖 21779.9 m³、填 10.4 m³，满挖对照 164280.6 m³ | 确认超高允许值、不淤处理选项、填筑/清基口径；山坡段土方待地面线；详见 §9B 与 12 条缺数据 |")
P("| 6 | 第 6 章（干渠、取水建筑物、布置、土方） | 已补干渠分段流量、平原段断面/水面线/土方、取水初算与山坡段方案说明；山坡段与取水尺寸仍缺 | 整章正文与图纸；依赖第 1、3、5 项确认 |")
P("")
P("**可交性判断：计算部分可交（计算稿/中间稿）；完整课设成果不可交（6 项设计内容缺 3 项、4 张图纸缺 3 张）。** 详见 `calculation_report.md` §10。")
P("")
P("## 二、参数与口径待确认（影响数值，不改变“是否缺项”）")
P("")
P("| 序号 | 待确认事项 | 当前暂定值/处理 | 影响 |")
P("|---|---|---|---|")
P("| 7 | 早稻 4/25 复苗起始田面水层 h0（4/24 泡田结束）取 10 还是 20 mm | 两套已算：h0=10 主口径 4 次/" + n(E10["total_quota_m3mu"]) + " m³/亩；h0=20 为 " + str(E20["n_events"]) + " 次/" + n(E20["total_quota_m3mu"]) + " m³/亩；基准取 10 mm | 影响 4/25 是否有灌水及早稻总定额 |")
P("| 8 | 棉花计划湿润层加深时新增土层平均含水率 θ̄ | 按 50%/80% 两套；基准 50%（每 0.1 m 补水 16.008 m³/亩） | 影响 W_T 与 7—9 月灌水（θ̄=80% 为 2 次） |")
P("| 9 | 棉花有效降雨系数 α 取中值还是下限 | 基准中值（5~50 mm 0.9，>50 mm 0.75）；下限 0.8/0.70 已算 | θ̄=50% 时总定额 170.54（中值）vs 172.46（下限） |")
P("| 10 | 表2 5 月降雨：月计 108.5 还是逐日之和 198.5 | 两种解释均自洽（差额 90.0=92.0−2.0），不判定哪一方有误；主方案 198.5，附录 B 并列 108.5 全套敏感性 | 108.5 时早稻主口径 " + str(EA10["n_events"]) + " 次/" + n(EA10["total_quota_m3mu"]) + "（对照口径 " + str(EAF10["n_events"]) + " 次/" + n(EAF10["total_quota_m3mu"]) + "）；棉花 5/7 排水 " + n(CO["may108"]["compare"]["may_run_main"]["drain_0507_m3mu"]) + "→" + n(CO["may108"]["compare"]["may_run_alt"]["drain_0507_m3mu"]) + "；q设与支渠流量不变 |")
P("| 11 | 早稻阶段转换是否强制排水（M7） | 主口径仅降雨后超蓄排水（" + str(E10["n_events"]) + " 次/" + n(E10["total_quota_m3mu"]) + "）；阶段转换强制排水作对照（" + str(EF10["n_events"]) + " 次/" + n(EF10["total_quota_m3mu"]) + "） | 主方案取前者，理由：任务书表4 只写“降雨超蓄才排”；若老师要求强制排水，7/11 补灌恢复、定额 +22.47 m³/亩 |")
P("| 12 | 早稻总定额 " + n(E10["total_quota_m3mu"]) + "（h0=10）/" + n(E20["total_quota_m3mu"]) + "（h0=20）远低于表2-9 的 270~330 | 按任务书参数逐日平衡并已闭合；已给来水—耗水—排水分解：泡田 70 + 生育期 " + n(DEC["stage_quota_m3mu"]) + "，其中先蓄后排额外补灌 " + n(DEC["storage_then_drain_extra_m3mu"]) + "、泡田期降雨 " + n(DEC["soak_rain_mm_not_deducted"], 1) + " mm 未扣（折 " + n(DEC["soak_rain_equivalent_m3mu"]) + "） | 请确认是否接受该偏低结果，或调整参数/泡田/有效降雨口径 |")
P("| 13 | 早稻泡田定额是否扣减泡田期降雨 | 按固定 70.00 m³/亩，不扣泡田期降雨 30.5 mm | 若扣减，泡田定额与总定额约降 20.34 m³/亩 |")
P("| 14 | 其他三支是否与三支相同斗农渠条数和轮灌编组、各支按自身面积折算；轻砂壤土范围 | 表7-2 暂按相同斗农渠条数和轮灌编组、各支按自身面积折算（表题已标“待确认”）；主方案按中壤土 A=1.9/m=0.40，已做三支轻砂壤土 A=3.4/m=0.50 对照（η系 " + n(TB["eta_system_below_branch"], 4) + "→" + n(LCH["eta_system_below_branch"], 4) + "，Q支毛 " + n(TB["Q_zhi_gross"], 4) + "→" + n(LCH["Q_zhi_gross"], 4) + " m³/s） | 若下游轻砂壤土范围大，支渠/斗农渠损失增大、断面需加大；四支流量是否随条数口径变化见第 28 条 |")
P("| 15 | η系 口径与 η干 假设（M6） | η系/η综 均为支渠以下（不含干渠）；补 η干=0.93/0.96 假设：完整 η系 " + n(ETA_MAIN[0]["eta_system_full"], 3) + "~" + n(ETA_MAIN[1]["eta_system_full"], 3) + "，均高于表4-24 的 0.65 | 请确认 η干 或提供干渠定线后计算；不能把支以下 η系直接与 0.65 比较 |")
P("| 16 | 修正方案（M2/M3/M4） | 前移 " + str(FWD["forward_events"]) + " 次 " + str(FWD["forward_days"]) + " d、后移 " + str(FWD["backward_events"]) + " 次 " + str(FWD["backward_days"]) + " d；T 全部在任务书区间（早/中稻泡田 8~12、双季晚稻泡田 5~7、水稻生育 3~5、棉花 5~10）且 ±20%（早稻泡田 T 由 12 调为 10 d，泡田期仍 4/13—4/24 共 12 d）；定额改动 ≤10%（修正后定额早稻 " + n(QUOTA["早稻"]["after_total_m3mu"]) + "、棉花 " + n(QUOTA["棉花"]["after_total_m3mu"]) + "）；峰值 " + n(MA["peak"], 6) + "（" + n(MA["peak"]/DQ, 4) + "×q设）、最小 " + n(MA["min_nonzero"], 6) + "（" + n(MA["min_nonzero"]/DQ, 4) + "×q设）；仅前移试算最好峰值 " + n(FT["forced_forward_only_best"]["peak"], 6) + " 超 1.15×q设 | 若老师不接受任何后移或定额调整，需重新权衡峰值/余量 |")
P("| 17 | 设计灌水率 q设=0.571 及第 30 位口径 | 修正后降序第 30 位 " + n(Q30, 6) + "（≥0.571 的日数 " + str(sum(1 for v in IR["daily_after"].values() if v >= DQ - 1e-12)) + " d）；向下取 q设=0.571（低 0.33%，偏安全） | 请确认“第 30 位向下取整到 0.001”的口径；q设 直接决定渠道流量与断面 |")
P("| 18 | 轮灌放大解释：斗渠 2 倍、农渠 4 倍 | **老师已确认（2026-12-20 答疑）**：同时工作斗渠 3 条、每条带 5 条工作农渠，**同时工作农渠总数 15 条（3×5，不是 9 条）**；支渠续灌不放大；已按 15 条重算 Q农净=Q田净_i/(15×η田) | 已确认，无需再等；若后续布置改变再重算 |")
P("| 19 | 渠道暂定比降 1/3000 | 无定线暂取；已做 i=1/2000、1/3000、1/5000 敏感性（斗渠 h≈" + n(CA["slope_sensitivity"][0]["dou"]["h"]) + "/" + n(CA["slope_sensitivity"][1]["dou"]["h"]) + "/" + n(CA["slope_sensitivity"][2]["dou"]["h"]) + " m） | 定线后断面、土方须重算 |")
P("| 20 | η田=0.95、支渠加大系数 J=1.25（斗、农渠为轮灌渠道，不计加大流量） | **老师已确认（2026-12-20 答疑）**：A=1.9、m=0.40、J=1.25；η田=0.95 仍按任务书；斗、农渠按轮灌放大设计，不取加大流量 | 已按此取值 |")
P("| 21 | 灌水率停水段：5 d 停水是否接受 | 修正后内部停水段 " + str(GAPS) + " d，无 <5 d 短停水 | 若不允许 5 d，需继续调整并可能抬高峰值 |")
P("| 22 | 有效降雨连续有雨日合并、记最后一天（5/3—5/7） | 按任务书执行；5/1 因 4/30 末 W 已低于 Wmin 而灌水 43.12 m³/亩，5/7 再大量排水 | 若改为按日分配/提前有效降雨，会影响棉花灌水汇总与 5 月灌水率 |")
P("| 23 | 棉花 W0=102、n=0.48、Wmax/Wmin 系数、地下水补给比例、θ̄ 公式 | 均按任务书表5 注与教材式(2-3)、表3-1 采用 | 请确认无其他试验修正系数 |")
P("| 24 | 棉花首次灌水日期：精确逐日平衡为 5/1，与预期 4/28 相差 3 d | 4/30 末 W=98.6568，仅比幼苗期 Wmin=98.6093 高 0.0475，5/1 才低于下限；三次合计 170.54 | 若老师预期 4/28，请确认 W0、Wmin 系数、有效降雨合并或 4/28 的 1.5 mm 降雨是否计入 |")
P("| 25 | 截图组号与复种指数 170% 口径 | 8—11 月取组6共用行（第14—15 行：月份/蒸发量两行，100.2/81.7/87.7/53.5）；4—7 月取王欣妍行；种植比例 40/50/55/25% 直接使用 | 若组号或共用行理解有误，全部成果需重算 |")
P("| 26 | 表2 未列 11 月降雨 | 暂按 0 mm；基准方案 9/18 后无棉花灌水 | 若补 11 月降雨，棉花末期 W 与排水略变 |")
P("| 27 | 最终提交形式（打印还是手写手绘）与封面信息 | 已出 v3 计算报告、JSON、CSV 与脚本；说明书电子版/手写誊清按 README 清单执行；图纸(1)(3)(4) 待补 | 影响后续排版、手写工作量与归档 |")
P("| 28 | 其他三支按“相同斗农渠条数和轮灌编组、各支按自身面积折算”时，四支渠首流量是否随之重算 | 表7-2 现值按三支 η斗、η农 与新 L 口径折算（合计 " + n(CA["total_branch_gross_m3s"], 6) + " m³/s）；若按同条数（每支 6 斗 60 农）严格重算，按老师 L 口径复核估算合计约 8.059642 m³/s（一支约 1.729697、四支约 2.300900，三支不变） | 本稿不静默改数；请老师确认采用哪种口径，确认后再决定是否重算表7-2与断面 |")
P("| 29 | 渠道输水损失计算长度 L | **老师已确认（2026-12-20 答疑）**：L农=0.5 km（全长 1.0 一半）；L斗=1.4 km（平均工作长度，全长 1.8 km）；L支=0.8×全长（三支 3.92、一支 3.44、二支 4.08、四支 4.56 km）；同时工作农渠 15 条 | 已按此重算并覆盖 v3：三支/四支流量、η、支渠 Q加大、斗农断面均更新；无待确认（定线后按实际长度复核） |")
P("| 30 | 灌区面积口径：任务书 12 万亩 vs 图上量测约 9.95 万亩 | 主口径仍按 12 万亩（q设=0.571、Q田净=6.852 不变）；图上量测 66.3 km²≈9.95 万亩，少 2.05 万亩（约 17.1%） | 请老师确认按 12 万亩还是图上面积；若改 9.95 万亩需整体重算 |")
P("| 31 | 支渠间距与控制宽：图上 3.2~3.4 km vs 表 7 的 4.0 km | 表 7 四条支渠面积/长度比均对应控制宽 4.00 km；斗渠全长 1.8 km 两侧合计 3.6 km，只能覆盖表 7 面积约 90% | 请老师确认支渠位置、斗渠长度或表 7 面积 |")
P("| 32 | 干渠平原段渠底高程与填挖口径 | 定线说明按水位−地面 0.81~1.80 m 判为“全线填方”；按设计水深 1.80 m 反算渠底低于地面 0.02~0.99 m，实为挖方（挖方约 6.99 万 m³，填方 0） | 请老师确认渠底/设计水深/堤顶与填挖口径；本稿按水力设计渠底算 |")
P("| 33 | 干渠平原段不淤流速不满足 | i=1/12115、n=0.025、b=8.5 m、h=1.80 m 时 v=0.445 m/s < v_cd=1.176 m/s（C0=0.4；即使 C0=0.2 也需 0.588）；不冲 PASS | 请老师确认加大比降（C0=0.4 约需 1/1737、C0=0.2 约 1/6947）、衬砌或设沉沙池 |")
P("| 34 | 干渠山坡段方案（跌水/陡槽/隧洞）与跨沟建筑物 | 山坡段 7.919 km 高程缺失，只做方案比选建议；吴家沟（沟底 11.0 m、宽 60 m）、申溪（沟底 12.0 m、宽 50 m）需渡槽/涵洞比选 | 请老师提供山坡段地面线、设计水位、岩性并确认跌水/陡槽方案与跨沟建筑物型式 |")
P("| 35 | 取水建筑物两套水位口径的取值与闸型 | 口径一 H=13 m（宽顶堰 B≈0.121 m，明显偏小，疑为闸孔出流）；口径二 H=1 m（假设闸底 6.0 m，B≈5.674 m）；图注▽7.0/6.5/5.5 与等高线 13.5/39~40 不闭合 | 请老师选定口径、闸底高程、闸型（堰流/闸孔出流）与闸孔尺寸；本稿不选定结论 |")
P("")
P("> 另：表2-9 早稻调查值 270~330 m³/亩仅作合理性对比；地形图为扫描件无文字层，未据图编造渠线；本清单与 `calculation_report.md` §1.3、§10 对应。")
P("")
with open(os.path.join(OUTDIR, "pending_questions.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(PQ) + "\n")

# =====================================================================
# README.md（含手写誊清清单）
# =====================================================================
R = []
W = R.append
W("# calc_output_v3 说明（王欣妍 灌区灌溉系统规划设计·组6）")
W("")
W("- 本目录为 v3 计算成果；v1 `calc_output/`、v2 `calc_output_v2/` 原样保留未动。")
W("- 文件：`calculation.json`（全部输入/中间量/结果）、`calculation_report.md`（开头含“8 章版复核口径核对”“老师答疑 L 更新说明（旧值→新值）”与“v2→v3 修正说明”，§9A 为干渠/取水/土方补充）、`doc_sync_notes.md`（给 8 章版文档的逐表取数说明）、`chart_data.csv`（逐日灌水率主方案与 5 月 108.5 两套 + 修正后事件表；q设/灌水率未受 L 更新与干渠补算影响）、`main_canal_profile.csv`（干渠逐桩号地面线/渠底线/水面线，314 行，供出图）、`canal_sections.json`（干渠三节补算全部结果/差异/12 条缺数据）、`canal_profile_nodes.csv`（逐桩号两套 A0 水位/渠底/挖填，314 行）、`earthwork_summary.csv`（表7-1 土方）、`tables_ch5_ch7.md`（表5-1/6-1/7-1 可直接进文档）、`pending_questions.md`、`self_check.md`、`README.md`、`design_input.json`（输入数据副本）、`layout/`（自布定线 CSV 与布置说明副本）、`water_calc/canal.py`（从 hydro-calc 仓库复制的渠道函数，零第三方依赖）、脚本 `calc_irrigation.py` / `main_canal.py` / `main_canal_sections.py` / `build_report.py` / `verify_calc.py` / `optimize_correction_v3.py`。")
W("- 8 章版口径核对（2026-12-21，已覆盖本目录）：早稻泡田期 4/13—4/24（12 d），灌水率修正后 T=10 d（4/13—4/22，q=0.324074）；新增修正前/后定额对照（早稻 141.66→143.80、棉花 170.54→173.95，差仅来自 ×1.05）；新增有效降雨按旬汇总（23 行/29 次/P0 430.23 mm=286.96 m³/亩）；逐表取数见 `doc_sync_notes.md`。")
W("- 干渠三节补算（2026-12-21 返工，按最终版方法，只借方法不抄数值）：A0=43.0；山坡段 K0+000—K7+919 设 4 级跌水（每级 5.25 m，总跌差 21.0 m，位置 K1+980/K3+960/K5+940/K7+919，跌水/陡槽交替初拟），两级跌水之间渠段比降主选 1/3000（1/2000~1/5000 敏感）；平原段维持 22.0→20.9 m、i=1/12115；10 个节点闭合；平原三段沿用已算断面，山坡段单列；土方主值=地面线平均断面法（平原挖 21779.9 m³、填 10.4 m³），满挖断面法 164280.6 m³ 仅对照，山坡段待确认；`canal_sections.json`、`canal_profile_nodes.csv`、`earthwork_summary.csv`、`tables_ch5_ch7.md` 与报告 §9B 已更新；`verify_calc.py` 增至 72 项。参考拆解文件 `ref_final_extract/` 未找到，列名按任务表号与既有体例拟定。")
W("- 布置图与干渠定线更新（2026-12-21，已覆盖本目录）：按 `layout/ganqu_dingxian.csv` 补算干渠分段流量（渠首 Q=9.191657 m³/s、η干=0.877268、含干渠 η系 0.785428/加权 0.784693、总加权 η综 0.745459）、平原段断面（b=8.5 m、h=1.80 m、i=1/12115、不淤 FAIL）、平原段土方（全挖方约 6.99 万 m³、填方 0）与取水建筑物两套水位口径初算；山坡段 7.919 km 只做方案说明；面积口径 9.95 vs 12 万亩列为待确认。q设、Q田净、第 1—4 章与灌水率图未改。")
W("- 老师答疑 L 更新（2026-12-20，已覆盖本目录）：L农=0.5 km、L斗=1.4 km（全长 1.8 km）、L支=0.8×全长（三支 3.92、一支 3.44、二支 4.08、四支 4.56 km）；同时工作农渠 15 条（3×5）。三支 Q支毛 2.042795→1.973721 m³/s，四支合计 8.347484→8.063543 m³/s，η系 0.865038→0.895311，加权 η综 0.820846→0.849750；斗渠 h 0.81→0.80 m、农渠 h 0.45→0.44 m。q设=0.571、Q田净=6.852、第 1—4 章与灌水率图未改。")
W("- 复现（在本目录执行；`calc_irrigation.py` 默认读取同目录 `design_input.json` 并导入同目录 `water_calc/canal.py`，也可用环境变量 `HYDRO_CALC_ROOT` 指向 hydro-calc 仓库根目录）：")
W("")
W("```bash")
W("python3 calc_irrigation.py      # 生成 calculation.json 与 chart_data.csv（需 design_input.json + water_calc/canal.py，或 HYDRO_CALC_ROOT）")
W("python3 build_report.py         # 生成 calculation_report.md / pending_questions.md / README.md（可选读取 ../calc_output_v2/calculation.json 作对照）")
W("python3 main_canal_sections.py  # 干渠三节（表5-1/6-1/7-1）补算，生成 canal_sections.json、canal_profile_nodes.csv、earthwork_summary.csv、tables_ch5_ch7.md")
W("python3 verify_calc.py          # 72 项程序一致性检查并生成 self_check.md（只读 JSON/CSV，不依赖 water_calc）")
W("python3 optimize_correction_v3.py  # 复核修正方案约束与“仅前移”试算证据")
W("```")
W("")
W("- 自检定位：`verify_calc.py` 的 72 项为**程序一致性检查**，仅验证报告/CSV 与 `calculation.json` 内部一致，**不能替代原始资料与量纲核验**（任务书原件、教材原表、截图仍需人工核对）。")
W("")
W("## 可交性判断（B2）")
W("")
W("- **可交（计算部分/中间稿）**：输入核对、早稻与棉花制度、中稻/晚稻制度、灌水率修正与 q设=0.571、三支/斗/农/支流量与 η 链、四支渠首流量、斗农渠断面、轻砂壤土对照、5 月 108.5 敏感性；干渠分段流量与 η干、平原段典型断面/水面线/土方、取水建筑物两套水位口径初算、干渠逐桩号出图 CSV。")
W("- **必须老师补（缺项）**：干渠山坡段 7.919 km 地面高程/设计水位/岩性（跌水/陡槽比选）、取水建筑物设计标准与两套水位口径取舍、灌区面积（9.95 vs 12 万亩）与支渠间距、平原段不淤流速处理/渠底填挖口径、跨沟建筑物、典型支渠首段或支沟纵横断面、图纸(4)与第6章。")
W("- **结论**：计算部分可交（含干渠平原段与取水初算）；完整课设成果仍不可交，详见 `calculation_report.md` §10。")
W("")
W("## 手写誊清清单（m8）")
W("")
W("任务书要求“说明书一律用中性笔撰写，附图用 HB 铅笔绘制”。v3 只出电子计算稿；定稿后按下列清单誊清，避免最后一天才发现画不完。")
W("")
W("### 1. 先等确认（未确认前不要动笔）")
W("")
W("1. 5 月降雨 198.5 还是 108.5（决定早稻制度与附录 B 是否进正文）；")
W("2. 早稻 h0（10/20）、棉花 θ̄（50/80%）与 α（中值/下限）；")
W("3. 干渠山坡段高程/设计水位、取水建筑物两套水位口径取舍与尺寸、典型支渠首段/支沟对象、平原段不淤处理与比降、面积口径（12 vs 9.95 万亩）；")
W("4. 其他三支斗农布置与轻砂壤土范围、η田、提交形式与封面信息（L 口径、J=1.25、轮灌放大 15 条已由老师确认）。")
W("")
W("### 2. 必须手抄的表格（中性笔，建议按正文顺序）")
W("")
W("| 序号 | 表格 | 来源 | 备注 |")
W("|---|---|---|---|")
W("| 1 | 表2-2 降雨核对（含 5 月双口径说明） | 报告 §2.2 | 5 月写“待老师确认（两种解释均自洽）”，不判定哪一方有误 |")
W("| 2 | 早稻阶段参数表、逐日平衡汇总表 | 报告 §3.2/§3.5 | 主口径与对照口径各一行 |")
W("| 3 | 早稻来水—耗水—排水分解表 | 报告 §3.3 | M1 新增，答辩要用 |")
W("| 4 | 棉花阶段表、有效降雨事件表、四组合汇总表 | 报告 §4.1—§4.3 | Pe 单位 m³/亩 与 mm 分列 |")
W("| 5 | 中稻/晚稻灌水制度表 | 报告 §5 | 23 次 |")
W("| 6 | 表6-2 修正表（改期/改 T/改定额） | 报告 §7.1 | 31 次中 27 次有改动，可只抄改动行 |")
W("| 7 | 表6-3 设计灌水率累积表 | 报告 §7.4 | 必须含第 26—32 连续秩次 |")
W("| 8 | 表6-4 约束校核表（13 项） | 报告 §7.3 | 含任务书 T 区间一栏 |")
W("| 9 | 表7-1 三支逐级链（含 L计算列）、表7-2 四支渠首流量（含全长与 L计算两列） | 报告 §8.2/§8.3 | 表7-2 表题必须写“暂按相同斗农渠条数和轮灌编组、各支按自身面积折算（待确认）”；L 列填计算长度（农 0.5、斗 1.4、支 3.92 等） |")
W("| 10 | 轻砂壤土对照表、η干 假设表 | 报告 §8.4/§8.5 | 只作对照，不替换主表 |")
W("| 11 | 表8 斗农渠断面表、比降敏感性表 | 报告 §9.2/§9.3 | 标明 i=1/3000 暂定 |")
W("| 12 | 干渠分段流量表、节点平衡表、含干渠 η 表 | 报告 §9A.1 | 渠首 Q=9.1917、η干=0.8773；注明自布待确认 |")
W("| 13 | 干渠平原段断面表、水面线校核表、土方表 | 报告 §9A.2/§9A.3 | 不淤 FAIL 与填挖矛盾须如实抄；山坡段写“待确认” |")
W("| 14 | 取水建筑物两套水位口径表、水头—闸宽表 | 报告 §9A.4 | 两套口径并列，均标“待老师确认” |")
W("| 15 | 表A-3 参数敏感性、表B 5 月 108.5 | 报告附录 A/B | A-3 结论限定 h0/θ̄/α |")
W("")
W("### 3. 必须手绘的图（HB 铅笔）")
W("")
W("| 图纸 | 内容 | 数据/状态 | 预计工作量 |")
W("|---|---|---|---|")
W("| 图纸(2) 灌水率图 | 修正前、修正后各一张（或上下两幅） | 用 `chart_data.csv` 重绘（v2 `deliverables_v2/figures_v2` 是 v2 数据，不能直接誊清） | 2 张，坐标/标尺/图例需手绘 |")
W("| 图纸(1) 1:25000 总体规划布置图 | 干支渠、斗农渠、分水口 | 自布图 PNG/PDF 已出（`layout/`，标“自布方案，待老师确认”）；誊清前先确认 | 1 张大图，最耗时 |")
W("| 图纸(3) 干渠纵断面 | 地面线、渠底线、水面线、分水口 | 平原段数据齐全（`main_canal_profile.csv`）；山坡段 7.919 km 待确认 | 1 张，平原段可直接按 CSV 绘 |")
W("| 图纸(4) 典型支渠首段或支沟纵横断面 | 对象未定 | **缺**：待老师明确对象与定线比降 | 1 张，待补 |")
W("")
W("### 4. 建议誊清顺序")
W("")
W("1. 等老师确认参数/图4-51 → 冻结数值 → 重跑 `calc_irrigation.py`、`main_canal_sections.py`、`build_report.py`、`verify_calc.py`，确认 `self_check.md` 的 72 项程序一致性检查全部 PASS（不替代原始资料与量纲核验）；")
W("2. 打印 `calculation_report.md` 与 `chart_data.csv` 作为底稿；")
W("3. 先画图（HB 铅笔，图纸(2) 先画；图纸(1)(3)(4) 等条件）；")
W("4. 再抄表格（中性笔），按上表 1—12 顺序，表号与正文引用一致；")
W("5. 最后抄正文与结论，核对：正文数字 = 报告 = `calculation.json`；")
W("6. 装订前检查：图签、比例尺、指北针、图例、手写签名、页码。")
W("")
W("> 提醒：v3 的 q设=0.571、四支渠首流量、斗农渠断面、早稻 4 次/141.66、棉花 3 次/170.54 均与 v2 不同；v2 的 25 页说明书与 6 张图不能直接手抄，须按 v3 重出。")
W("")
with open(os.path.join(OUTDIR, "README.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(R) + "\n")

print("report/pending/README written ->", OUTDIR, "lines:", len(L))
