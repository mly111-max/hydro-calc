"""生成最终版框架报告、表2—表7与宋对照说明（只读 calculation.json / calc_base_data.json）。"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, "calculation.json"), encoding="utf-8"))
B = json.load(open(os.path.join(HERE, "calc_base_data.json"), encoding="utf-8"))
ER = D["early_rice"]
CO = D["cotton"]
IR = D["irrigation_rate"]
BR = D["branch_canals"]
MF = D["main_canal_flow"]
SEC = D["sections"]
PN = D["profile_nodes"]
EW = D["earthwork"]
S = B["song_reference_results"]


def md(headers, rows):
    out = ["| " + " | ".join(str(x) for x in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def f(x, n=2):
    return "—" if x is None else f"{x:.{n}f}"


# =====================================================================
# tables_ch2_ch7.md
# =====================================================================
T = []
T.append("# 王欣妍灌区课程设计——按宋振阳组4最终版框架重算表（表2—表7）\n")
T.append("> 仅替换蒸发量与种植比例；其余基础数据照宋最终版。宋的原值只在 `compare_with_song.md` 中作对照，不作为本表结果。\n")

T.append("## 表2-1-1-1 水稻全生育期需水量计算表（新蒸发量）\n")
T.append(md(["月份", "月天数", "生育期所占天数", "月蒸发量(mm)", "日蒸发量(mm)", "阶段蒸发量(mm)"], [
    [4, 30, 6, 76.4, f"{76.4/30:.2f}", f"{76.4/30*6:.2f}"],
    [5, 31, 31, 92.0, f"{92.0/31:.2f}", f"{92.0:.2f}"],
    [6, 30, 30, 80.2, f"{80.2/30:.2f}", f"{80.2:.2f}"],
    [7, 31, 20, 111.8, f"{111.8/31:.2f}", f"{111.8/31*20:.2f}"],
    ["合计", "—", 87, "—", "—", f"{ER['E0_total_mm']:.2f}"],
]))
T.append("\n")

T.append("## 表2-1-1 早稻田间逐日耗水量表（新蒸发量）\n")
rows = []
for s in ER["stages"]:
    rows.append([s["stage"], s["dates"], s["days_n"], f"{s['E0_stage_mm']:.2f}", s["modulus_pct"],
                 f"{s['ET_stage_mm']:.2f}", s["seepage_mm_d"], f"{s['seepage_stage_mm']:.2f}",
                 f"{s['ET_mm_d']:.2f}", f"{s['consumption_mm_d']:.2f}"])
rows.append(["全生育期", "4/25—7/20", 87, f"{ER['E0_total_mm']:.2f}", 100, f"{ER['ET_total_mm']:.2f}", 1.3,
             f"{ER['seepage_total_mm']:.2f}", f"{ER['ET_total_mm']/87:.2f}", f"{ER['ET_total_mm']/87+1.3:.2f}"])
T.append(md(["生育阶段", "起止日期", "天数", "阶段水面蒸发量(mm)", "模比系数(%)", "阶段需水量(mm)",
             "渗漏强度(mm/d)", "阶段渗漏量(mm)", "作物日需水量(mm/d)", "田间逐日耗水量(mm/d)"], rows))
T.append("\n注：阶段需水量=全生育期 E0 合计×模比系数（宋口径）；ET=α·E0，α=1.0；1 mm=0.667 m³/亩。\n")

T.append("## 表2-1-3 早稻灌溉制度汇总（新蒸发量）\n")
rows = [["泡田", "4/13", "4/24", 12, 70.00, f"{70.0/0.667:.1f}", "泡田期 12 d，定额 70 m³/亩"]]
for e in ER["events"]:
    d = e["date"][5:].replace("-", "/")
    rows.append(["生育期", d, d, "—", f"{e['quota_m3mu']:.2f}", f"{e['quota_mm']:.2f}", e["stage"]])
rows.append(["合计", "4/13", "7/20", "—", f"{ER['total_quota_m3mu']:.2f}", f"{ER['total_quota_mm']:.2f}",
             f"泡田70.00+生育期{ER['growth_quota_m3mu']:.2f}；生育期灌水{len(ER['events'])}次；排水合计{ER['drainage_total_mm']:.2f} mm"])
T.append(md(["类别", "起", "止", "延续时间(d)", "定额(m³/亩)", "定额(mm)", "备注"], rows))
T.append("\n注：逐日水量平衡见 `calculation.json` 的 early_rice.daily_records；闭合差 %.2e mm。\n" % ER["closure_residual_mm"])

T.append("## 表3-1 棉花有效降雨量计算表（照宋表3-1 时段；雨量不变）\n")
rows = [[r["stage"], r["period"], f"{r['Pe_mm']:.2f}", f"{r['Pe_m3mu']:.2f}"] for r in CO["effective_rain_periods"]]
rows.append(["合计", "4/21—11/6", f"{CO['P0_total_mm']:.2f}", f"{CO['P0_total_m3mu']:.2f}"])
T.append(md(["生育阶段", "时段", "有效降雨(mm)", "有效降雨(m³/亩)"], rows))
T.append("\n注：旬内连续有雨日合并、记最后一天；<5 mm 记 0；5~50 mm 取 0.9；>50 mm 取 0.75；1 mm=0.667 m³/亩。宋原表合计 426.60 mm/284.40 m³/亩，本表按精确值累加为 426.36/284.37，差为取整。\n")

T.append("## 表3-3 棉花生育期灌溉制度计算表（逐旬汇总）\n")
rows = []
for r in CO["period_balance"]:
    rows.append([r["stage"], r["period"], f"{r['W_start']:.1f}", f"{r['ET']:.2f}", f"{r['Wt']:.2f}",
                 f"{r['G']:.2f}", f"{r['net']:.2f}", f"{r['P0_mm']:.2f}", f"{r['P0_m3mu']:.2f}",
                 f"{r['M']:.2f}", f"{r['D']:.2f}", f"{r['W_end']:.1f}"])
T.append(md(["生育期", "时段", "期初储水(m³/亩)", "ET(m³/亩)", "Wt(m³/亩)", "K(m³/亩)", "净消耗(m³/亩)",
             "P0(mm)", "P0(m³/亩)", "灌水(m³/亩)", "排水(m³/亩)", "期末储水(m³/亩)"], rows))
T.append("\n注：W0=102 m³/亩；Wmax=667·n·H·θmax，Wmin=667·n·H·θmin；Wt 在阶段交替日一次计入 16.01 m³/亩。ET=Kc·Y=2.67×120=320.4 m³/亩，雨量、ET、种植比例中仅种植比例变化，故棉花水量平衡与宋一致。\n")

T.append("## 表3-4 棉花灌溉制度汇总\n")
rows = []
for e in CO["events"]:
    rows.append([e["date"][5:].replace("-", "/"), e["stage"], f"{e['quota_m3mu']:.2f}"])
rows.append(["合计", "3 次", f"{CO['total_quota_m3mu']:.2f}"])
T.append(md(["灌水日期", "生育阶段", "灌水定额(m³/亩)"], rows))
T.append("\n注：按宋表3-4 取整为 43.0/59.4/68.0 m³/亩，合计 170.4 m³/亩；逐日精确值合计 170.38 m³/亩。\n")

T.append("## 表3-5 修正后各次灌水安排与灌水率\n")
rows = []
for e in IR["schedule"]:
    rows.append([e["crop"], f"{e['area_pct']:.0f}", e["seq"], f"{e['quota_m3mu']:.2f}", e["start"], e["end"],
                 e["mid"], e["T_d"], f"{e['q']:.3f}"])
T.append(md(["作物", "面积(%)", "灌水次数", "定额(m³/亩)", "开始", "结束", "中间", "T(d)", "q(m³/(s·万亩))"], rows))
m = IR["metrics"]
T.append("\n注：q=α·m/(8.64·T)。修正后 qmax=%.6f、qmin=%.6f、q设=%.6f（降序第30个，累积30d以上最大），qmax/q设=%.4f≤1.2，qmin/q设=%.4f≥0.3；共31次灌水。\n" % (
    m["q_max"], m["q_min"], m["q_design"], m["q_max_over_qd"], m["q_min_over_qd"]))

T.append("## 表4-1 支渠设计流量与灌溉水利用系数\n")
rows = []
for name in ("一支", "二支", "三支", "四支"):
    b = BR[name]
    rows.append([name, f"{b['L_km']:.1f}", f"{b['area_wanmu']:.2f}", f"{b['Qfield']:.4f}", f"{b['Qnong_net']:.4f}",
                 f"{b['Qdou_net']:.4f}", f"{b['Qzhi_net']:.4f}", f"{b['Qzhi_gross']:.4f}",
                 f"{b['eta_nong']:.4f}", f"{b['eta_dou']:.4f}", f"{b['eta_zhi']:.4f}", f"{b['eta_water']:.4f}", f"{b['eta_system']:.4f}"])
T.append(md(["支渠", "L(km)", "面积(万亩)", "Q田净(m³/s)", "Q农净(m³/s)", "Q斗净(m³/s)", "Q支净(m³/s)", "Q支毛(m³/s)",
             "η农", "η斗", "η支", "η支水", "η系"], rows))
T.append("\n注：Q田净=A·q设；Q农田净=Q田净/(3×5)；Q农净=Q农田净/η田(0.95)；Q斗净=5Q农毛；Q支净=3Q斗毛；L农=1.0 km、L斗=1.4 km、L支=全长；σ=A/(100Q净^m)，A=1.9、m=0.40。\n")
b = BR["三支"]
T.append("**表4-1A 典型三支渠流量链代入过程**\n")
T.append(md(["项目", "数值", "代入/说明"], [
    ["Q三支田净", f"{b['Qfield']:.4f}", f"2.94×{IR['metrics']['q_design']:.6f}"],
    ["Q农田净", f"{b['Qnong_field']:.4f}", f"{b['Qfield']:.4f}/(3×5)"],
    ["Q农净", f"{b['Qnong_net']:.4f}", f"{b['Qnong_field']:.4f}/0.95"],
    ["σ农", f"{b['sigma_nong']:.6f}", f"1.9/(100×{b['Qnong_net']:.4f}^0.40)"],
    ["Q农毛 / η农", f"{b['Qnong_gross']:.4f} / {b['eta_nong']:.4f}", f"{b['Qnong_net']:.4f}×(1+{b['sigma_nong']:.6f}×1.0)"],
    ["Q斗净", f"{b['Qdou_net']:.4f}", f"5×{b['Qnong_gross']:.4f}"],
    ["σ斗", f"{b['sigma_dou']:.6f}", f"1.9/(100×{b['Qdou_net']:.4f}^0.40)"],
    ["Q斗毛 / η斗", f"{b['Qdou_gross']:.4f} / {b['eta_dou']:.4f}", f"{b['Qdou_net']:.4f}×(1+{b['sigma_dou']:.6f}×1.4)"],
    ["Q支净", f"{b['Qzhi_net']:.4f}", f"3×{b['Qdou_gross']:.4f}"],
    ["σ支", f"{b['sigma_zhi']:.6f}", f"1.9/(100×{b['Qzhi_net']:.4f}^0.40)"],
    ["Q支毛 / η支", f"{b['Qzhi_gross']:.4f} / {b['eta_zhi']:.4f}", f"{b['Qzhi_net']:.4f}×(1+{b['sigma_zhi']:.6f}×4.9)"],
    ["η三支水", f"{b['eta_water']:.4f}", f"{b['Qfield']:.4f}/{b['Qzhi_gross']:.4f}"],
]))
T.append("\n")

T.append("## 表4-2 干渠各段设计流量\n")
rows = []
for s in MF["segments"]:
    rows.append([s["name"], f"{s['from']}—{s['to']}", f"{s['L_km']:.1f}", s["soil"], s["A"], f"{s['m_soil']:.2f}",
                 f"{s['Q_net']:.4f}", f"{s['sigma']:.6f}", f"{s['Q_gross']:.4f}"])
rows.append(["渠首", "OA 渠首", "—", "—", "—", "—", "—", "—", f"{MF['Q_head']:.4f}"])
rows.append(["Q加大", "J干=1.20（宋 4.1 文字）", "—", "—", "—", "—", "—", "—", f"{MF['Q_enlarged_flow']:.4f}"])
T.append(md(["段", "桩号", "L(km)", "土壤", "A", "m", "Q净(m³/s)", "σ", "Q毛(m³/s)"], rows))
T.append("\n注：CD 轻砂壤土 A=3.4、m=0.50；BC/AB/OA 中粘壤土 A=1.9、m=0.40；σ=A/(100Q净^m)，Q毛=Q净(1+σL)；Q加大按宋 4.1 文字 J干=1.20；断面加大按宋 5.2.2 实算 J=1.25（宋文两处不一致，分别沿用）。\n")

T.append("## 表5-1 干渠分段横断面（按宋 5.2.2 试算 hd、曼宁反求 b）\n")
rows = []
for k in ("OA", "AB", "BC", "CD"):
    s = SEC[k]
    rows.append([s["segment"], s["range"], f"{s['L_km']:.1f}", f"{s['Q']:.4f}", f"{s['i']:.4f}", f"{s['m']:.2f}", 0.025,
                 f"{s['hd']:.2f}", f"{s['b']:.2f}", f"{s['A']:.2f}", f"{s['v']:.3f}", f"{s['Q_calc']:.4f}",
                 f"{s['error_pct']:+.3f}", f"{s['V_non_silt']:.3f}", "缺K", f"{s['hj']:.2f}", f"{s['delta_h']:.2f}", f"{s['H']:.2f}"])
T.append(md(["段", "桩号", "L(km)", "Q设(m³/s)", "i", "m", "n", "hd(m)", "b(m)", "A(m²)", "v(m/s)",
             "Q计算(m³/s)", "误差(%)", "V不淤=0.4√R(m/s)", "V不冲", "hj(m)", "Δh(m)", "H(m)"], rows))
T.append("\n注：n=0.025（宋实算值）、J=1.25；Δh=hj/4+0.2，H=hd+Δh；V不淤按宋式 C√R 取 C=0.4；V不冲=KQ^0.1 因宋文缺 K 无法复算，已列缺项；各段 v 均大于 V不淤（不淤满足），不冲待 K 补齐后复核。\n")

T.append("## 表6-1 干渠纵断面节点水位（水位与 H进照宋）\n")
rows = []
for n in PN:
    rows.append([n["type"], n["sta"], n["segment"], f"{n['water_level_m']:.2f}", f"{n['hd_m']:.2f}",
                 f"{n['bed_m']:.3f}", f"{n['delta_h_m']:.2f}", f"{n['bank_top_m']:.3f}",
                 f(n["ground_m"], 2), f(n["cut_depth_m"], 3), n["note"]])
T.append(md(["节点", "桩号", "分段", "设计水位(m)", "hd(m)", "渠底(m)", "Δh(m)", "渠顶(m)", "地面(m)", "挖深(m)", "备注"], rows))
T.append("\n注：H进=30.50 m（A—A河底30.00+壅水0.50，宋文壅水为暂定值）；0+200 集中跌差8.30 m（30.50→22.20）；其后 OA/AB/BC 用 i=0.0004、CD/退水段用 i=0.0005，水位 22.20→21.88→20.68→19.40→17.80→17.45；渠底=水位−hd，渠顶=水位+Δh；0+200 地面线宋文未给，留空；0+000、11+100 地面为宋土方反算值。\n")

T.append("## 表7-1A 桩号挖深同源核对表（纵断面=土方，唯一挖深）\n")
rows = []
_song_cut = EW["song_original_cut_depths_m"]
for n in PN:
    if n["sta"] == "0+200":
        rows.append(["0+200", "—", f"{n['bed_m']:.3f}", "—（下游侧约1.55）", "—", "集中跌差8.30 m；地面约22.00 m 为复核假定，宋文未给，不参与OA拆分"])
    else:
        rows.append([n["sta"], f(n["ground_m"], 2), f"{n['bed_m']:.3f}", f(n["cut_depth_m"], 3),
                     f"{_song_cut[n['sta']]:.2f}", "反算" if n["sta"] in ("0+000", "11+100") else "宋文土方端点"])
T.append(md(["桩号", "地面(m)", "渠底(m)", "本稿挖深(m)", "宋原挖深(m)", "说明"], rows))
T.append("\n注：本稿挖深=地面−渠底，渠底=设计水位−hd（分界桩按上游段hd）；同桩号只取一个挖深，土方表直接引用本表。宋文原值为连续单一挖深：0+000 1.10（由7973 m³反算）、1+000 1.72、4+000 1.12、7+200 1.20、10+400 2.10、11+100 1.95（由6282 m³反算）。\n")

T.append("## 表7-1 干渠土方（宋平均断面法；挖深与表6-1/7-1A同源）\n")
rows = []
for r in EW["rows"]:
    rows.append([r["name"], r["range"], int(r["L_m"]), r["section"], f"{r['b']:.2f}", f"{r['m']:.2f}", f"{r['hd']:.2f}",
                 f"{r['cut_start']:.2f}", f"{r['cut_end']:.2f}", f"{r['S_start']:.4f}", f"{r['S_end']:.4f}", f"{r['volume_m3']:.1f}"])
rows.append(["干渠合计", "OA+AB+BC+CD+退水段（0+000—11+100）", 11100, "—", "—", "—", "—", "—", "—", "—", "—", f"{EW['total_m3']:.1f}"])
rows.append(["典型三支首段", "单列，不计入干渠合计", "—", "—", "—", "—", "—", "—", "—", "—", "—", "待补（宋文仅给1655 m³）"])
T.append(md(["分段", "桩号", "L(m)", "断面", "b(m)", "m", "hd(m)", "起点挖深(m)", "终点挖深(m)",
             "起点S(m²)", "终点S(m²)", "挖方V(m³)"], rows))
_oa = EW["oa_0_200"]
T.append(f"\n注：S=b·h+m·h²（h 为挖深，S 保留4位）；V=(S0+S1)/2×L（按表中4位S计算，V 保留1位）。挖深与纵断面同源：0+000 1.25、1+000 1.97、4+000 1.27、7+200 1.35、10+400 2.20、11+100 2.05；分界桩按上游段hd计，下一段起点沿用同一挖深，与宋文单一挖深做法一致（宋文：1+000 1.72、4+000 1.12、7+200 1.20、10+400 2.10）。退水段单列并计入干渠合计；典型三支首段单列、不计入干渠合计（宋文仅给 1655 m³，缺长度/比降/断面，待补不编）。")
T.append(f"OA 段含 0+200 集中跌差8.30 m：主值按宋法整段 0+000—1+000 线性平均 1.25→1.97，V={_oa['adopted_m3']:.1f} m³；若按 0+200 下游侧地面约22.00 m（挖深约1.55 m）拆分为 0+000—0+200（1.25→1.55）与 0+200—1+000（1.55→1.97），V={_oa['split_reference_m3']:.1f} m³（+{_oa['split_delta_m3']:.1f} m³，总合计 {_oa['total_with_split_reference_m3']:.1f} m³）；因宋文未给 0+200 地面与陡坡结构尺寸，且上游侧为陡坡/跌水结构，故不拆分、不编造，仅列敏感性参考。")
T.append(f"与宋文 73434 m³ 差异：+{EW['diff_vs_song_m3']:.1f} m³（+{EW['diff_vs_song_pct']:.1f}%），主因是流量增大→断面加深（hd：OA 1.60→1.75、AB 1.50→1.65、BC 1.30→1.45、CD 1.10→1.20 m）→渠底降低、挖深加大；水位、H进、分段长度、m、n、J 均照宋未变。\n")

open(os.path.join(HERE, "tables_ch2_ch7.md"), "w", encoding="utf-8").write("\n".join(T))

# =====================================================================
# compare_with_song.md
# =====================================================================
C = []
C.append("# 与宋振阳组4最终版对照（结构一致性与差异归因）\n")
C.append("> 宋的数值只作对照列；本稿结果由 `calc_final_ref.py` 按宋框架与替换数据重算。\n")
C.append("## 1 替换数据\n")
C.append(md(["项目", "宋最终版", "王欣妍替换值", "说明"], [
    ["蒸发量 4/5/6/7 月 (mm)", "96.8/94.3/83.7/125.6", "76.4/92.0/80.2/111.8", "全部降低"],
    ["蒸发量 8/9/10/11 月 (mm)", "109.6/88.5/89.7/59.5", "100.2/81.7/87.7/53.5", "全部降低"],
    ["种植比例 早/中/晚/棉 (%)", "60/20/25/40（合计145%）", "40/50/55/25（合计170%）", "早-20、中+30、晚+30、棉-15；合计+25（复种指数）"],
]))
C.append("\n## 2 需水与灌溉制度\n")
C.append(md(["项目", "宋最终版", "王欣妍重算", "差异", "原因"], [
    ["早稻 E0 (mm)", "278.39", f"{ER['E0_total_mm']:.2f}", f"{ER['E0_total_mm']-278.39:+.2f}", "蒸发量替换"],
    ["早稻 ET (mm)", "278.39", f"{ER['ET_total_mm']:.2f}", f"{ER['ET_total_mm']-278.39:+.2f}", "ET=α·E0，α=1.0，随 E0 降低"],
    ["早稻总灌溉定额 (mm / m³/亩)", "258.77 / 172.56", f"{ER['total_quota_mm']:.2f} / {ER['total_quota_m3mu']:.2f}", f"{ER['total_quota_m3mu']-172.56:+.2f}", "E0 降低→生育期定额降低；泡田 70 不变"],
    ["早稻生育期灌水次数", "5", str(len(ER["events"])), str(len(ER["events"])-5), "E0 降低，宋 6/21 一次灌水取消；其余各次约后移 1 d"],
    ["早稻生育期定额 (m³/亩)", "102.56", f"{ER['growth_quota_m3mu']:.2f}", f"{ER['growth_quota_m3mu']-102.56:+.2f}", "同上"],
    ["棉花 ET (m³/亩)", "320.4", "320.4", "0", "Kc×Y 未替换"],
    ["棉花 P0 (mm / m³/亩)", "426.60 / 284.40", f"{CO['P0_total_mm']:.2f} / {CO['P0_total_m3mu']:.2f}", f"{CO['P0_total_m3mu']-284.40:+.2f}", "雨量未替换；宋表3-1 逐旬取整（如4.80 vs 4.77），非算法差异"],
    ["棉花灌水 (m³/亩)", "43.0+59.4+68.0=170.4", f"{CO['total_quota_m3mu']:.2f}", f"{CO['total_quota_m3mu']-170.4:+.2f}", "ET/雨量/参数未替换，一致"],
]))
C.append("\n## 3 灌水率\n")
C.append(md(["项目", "宋最终版", "王欣妍重算", "差异", "原因"], [
    ["q设 (m³/(s·万亩))", "0.482253", f"{IR['metrics']['q_design']:.6f}", f"{IR['metrics']['q_design']-0.482253:+.6f}", "中稻/晚稻种植比例大幅提高，30d 累积最大上移"],
    ["qmax", "0.566808", f"{IR['metrics']['q_max']:.6f}", f"{IR['metrics']['q_max']-0.566808:+.6f}", "同上"],
    ["qmin", "0.144676", f"{IR['metrics']['q_min']:.6f}", f"{IR['metrics']['q_min']-0.144676:+.6f}", "qmin 为早稻第3次 6/16—6/19（40%×21.25/(8.64×4)=0.2459）；早稻第1次 0.162 与棉花 4/28—5/1 重叠，不单独出现"],
    ["qmax/q设", "1.175", f"{IR['metrics']['q_max_over_qd']:.4f}", "—", "均满足≤1.2"],
    ["qmin/q设", "0.300", f"{IR['metrics']['q_min_over_qd']:.4f}", "—", "均满足≥0.3"],
]))
C.append("\n## 4 渠道流量\n")
C.append(md(["项目", "宋最终版", "王欣妍重算", "差异", "原因"], [
    ["一支 Q支毛 (m³/s)", "1.526", f"{BR['一支']['Qzhi_gross']:.4f}", f"{BR['一支']['Qzhi_gross']-1.526:+.4f}", "q设提高32%，面积同宋"],
    ["二支 Q支毛 (m³/s)", "1.813", f"{BR['二支']['Qzhi_gross']:.4f}", f"{BR['二支']['Qzhi_gross']-1.813:+.4f}", "同上"],
    ["三支 Q支毛 (m³/s)", "1.741", f"{BR['三支']['Qzhi_gross']:.4f}", f"{BR['三支']['Qzhi_gross']-1.741:+.4f}", "同上"],
    ["四支 Q支毛 (m³/s)", "2.030", f"{BR['四支']['Qzhi_gross']:.4f}", f"{BR['四支']['Qzhi_gross']-2.030:+.4f}", "同上"],
    ["三支 η支水", "0.8139", f"{BR['三支']['eta_water']:.4f}", f"{BR['三支']['eta_water']-0.8139:+.4f}", "流量增大→σ略降，效率略升"],
    ["干渠 Q渠首 (m³/s)", "7.632", f"{MF['Q_head']:.4f}", f"{MF['Q_head']-7.632:+.4f}", "随支渠流量增大"],
    ["Q加大 J=1.20 (m³/s)", "9.159", f"{MF['Q_enlarged_flow']:.4f}", f"{MF['Q_enlarged_flow']-9.159:+.4f}", "随 Q渠首；J 沿用宋 4.1 文字"],
]))
C.append("\n## 5 干渠横断面\n")
C.append(md(["段", "宋 hd/b/v/H", "王欣妍 hd/b/v/H", "差异原因"], [
    ["OA", "1.60 / 3.81 / 0.82 / 2.25", f"{SEC['OA']['hd']:.2f} / {SEC['OA']['b']:.2f} / {SEC['OA']['v']:.2f} / {SEC['OA']['H']:.2f}", "Q 7.632→9.850，hd 试算加大 0.15 m，b 曼宁反求"],
    ["AB", "1.50 / 3.30 / 0.78 / 2.12", f"{SEC['AB']['hd']:.2f} / {SEC['AB']['b']:.2f} / {SEC['AB']['v']:.2f} / {SEC['AB']['H']:.2f}", "Q 6.042→7.791"],
    ["BC", "1.30 / 2.81 / 0.70 / 1.87", f"{SEC['BC']['hd']:.2f} / {SEC['BC']['b']:.2f} / {SEC['BC']['v']:.2f} / {SEC['BC']['H']:.2f}", "Q 4.064→5.241"],
    ["CD", "1.10 / 1.39 / 0.65 / 1.61", f"{SEC['CD']['hd']:.2f} / {SEC['CD']['b']:.2f} / {SEC['CD']['v']:.2f} / {SEC['CD']['H']:.2f}", "Q 2.185→2.816；m=1.50 不变"],
]))
C.append("\n## 6 纵断面与土方\n")
C.append(md(["项目", "宋最终版", "王欣妍重算", "差异", "原因"], [
    ["水位节点 0+000/0+200/1+000/4+000/7+200/10+400/11+100 (m)", "30.50/22.20/21.88/20.68/19.40/17.80/17.45", "30.50/22.20/21.88/20.68/19.40/17.80/17.45", "0", "地形、H进、0+200集中跌差、i 均照宋，不随蒸发/比例变"],
    ["宋原挖深 0+000/1+000/4+000/7+200/10+400/11+100 (m)", "1.10/1.72/1.12/1.20/2.10/1.95", "1.25/1.97/1.27/1.35/2.20/2.05", "—", "同桩号单一挖深；hd 加大0.10~0.15→渠底降低→挖深加大（0+000/11+100 宋值为反算）"],
    ["OA 土方 (m³)", "7973", f"{EW['rows'][0]['volume_m3']:.1f}", f"{EW['rows'][0]['volume_m3']-7973:+.0f}", "hd 1.60→1.75→挖深加大；0+200跌差8.30不拆分，整段1.25→1.97"],
    ["AB 土方 (m³)", "21978", f"{EW['rows'][1]['volume_m3']:.1f}", f"{EW['rows'][1]['volume_m3']-21978:+.0f}", "hd 1.50→1.65；起点沿用纵断面1.97"],
    ["BC 土方 (m³)", "15821", f"{EW['rows'][2]['volume_m3']:.1f}", f"{EW['rows'][2]['volume_m3']-15821:+.0f}", "hd 1.30→1.45；起点沿用纵断面1.27"],
    ["CD 土方 (m³)", "21380", f"{EW['rows'][3]['volume_m3']:.1f}", f"{EW['rows'][3]['volume_m3']-21380:+.0f}", "hd 1.10→1.20；起点沿用纵断面1.35"],
    ["退水段 (m³)", "6282", f"{EW['rows'][4]['volume_m3']:.1f}", f"{EW['rows'][4]['volume_m3']-6282:+.0f}", "借用 CD 断面（hd 1.20）；单列"],
    ["干渠合计 (m³)", "73434", f"{EW['total_m3']:.1f}", f"{EW['total_m3']-73434:+.0f}", f"随断面加深；+{EW['diff_vs_song_pct']:.1f}%（流量增大→断面加深）"],
    ["典型三支首段 (m³)", "1655", "待补（单列）", "—", "宋文仅给数值，缺长度/比降/糙率/断面，不编造；不计入干渠合计"],
]))
C.append("\n## 7 结论\n")
C.append("- **结构一致**：干渠分段（OA 1.0、AB 3.0、BC 3.2、CD 3.2、退水 0.7 km）、H进=30.50、0+200 集中跌差8.30 m、平原 i=0.0004/0.0005、土壤 A/m、n=0.025、J=1.25、m=1.25/1.50、Δh=hj/4+0.2、支渠/斗农工作制度与面积均照宋，未改结构。")
C.append("- **差异归因**：早稻 ET/定额变化来自蒸发量替换；灌水率变化来自种植比例替换（中稻/晚稻比例大幅提高）；支渠/干渠流量、断面、土方变化由上述两组数据经同一公式链传导；棉花 ET/有效降雨/灌溉制度不变（Kc、Y、雨量未替换），仅其面积比例影响 q；纵断面水位不随两组数据变，故与宋一致。")
C.append("- **未能对照/待补**：宋文档图片为 shtml 占位，逐桩号地面线、0+200 地面、V不冲 K 值、典型三支首段参数缺失；详见 `calc_base_data.json` 的 `missing_from_song`。")
open(os.path.join(HERE, "compare_with_song.md"), "w", encoding="utf-8").write("\n".join(C))

# =====================================================================
# calculation_report.md
# =====================================================================
R = []
R.append("# 王欣妍《农田水利学》灌区灌溉系统规划设计计算报告（按宋振阳组4最终版框架重算）\n")
R.append("> 框架：宋振阳组4《农田水利学课程设计计算书》最终版；仅替换两组数据：蒸发量与种植比例。其余基础资料照宋最终版；宋的数值只作 `compare_with_song.md` 对照，不作为本报告结果。\n")
R.append("## 0 替换数据与缺失项\n")
R.append("- 替换蒸发量（mm）：4—7 月 76.4/92.0/80.2/111.8；8—11 月 100.2/81.7/87.7/53.5（宋原值 96.8/94.3/83.7/125.6/109.6/88.5/89.7/59.5）。")
R.append("- 替换种植比例：早稻 40%、中稻 50%、双季晚稻 55%、棉花 25%（合计 170%）；宋原值 60%/20%/25%/40%（合计 145%）。")
R.append("- 基础数据逐项来源见 `calc_base_data.json`；宋文档中缺失、本稿未编造的项目：")
for x in B["missing_from_song"]:
    R.append(f"  - {x}")
R.append("")
R.append("## 1 基本资料\n")
R.append("- 设计年 1972 年；降雨照宋表1-2（4—10 月逐日；11 月未列按 0，宋表3-1 11月上旬 0.00）；月计 72.9/198.5/107.3/39.8/25.0/37.3/103.5 mm。")
R.append("- 蒸发量按 80 cm 蒸发皿月值平均到逐日；早稻 ET=α·E0（α=1.0），全生育期 E0=259.61 mm。")
R.append("- 土壤：中粘壤土 A=1.9、m=0.40；下游 CD 轻砂壤土 A=3.4、m=0.50；干渠实算 n=0.025、i=0.0004（OA/AB/BC）、i=0.0005（CD），m=1.25（OA/AB/BC）、m=1.50（CD），J=1.25，Δh=hj/4+0.2。")
R.append("- 工作制度：干支渠续灌，斗、农渠轮灌各分两组，三支为典型支渠；同时工作斗渠 3 条、L斗=1.4 km；同时工作农渠 5 条、L农=1.0 km；η田=0.95；支渠长度/面积照宋表1-7。")
R.append("")
R.append("## 2 早稻灌溉制度\n")
R.append("### 2.1 需水量\n")
R.append("公式：日蒸发量=月蒸发量÷月天数；阶段需水量=全生育期 E0×模比系数；阶段渗漏量=1.3×天数；田间逐日耗水量=(阶段需水量+阶段渗漏量)÷天数。")
R.append(f"代入：E0=76.4×6/30+92.0+80.2+111.8×20/31={ER['E0_total_mm']:.2f} mm；ET=E0={ER['ET_total_mm']:.2f} mm={ER['ET_total_m3mu']:.2f} m³/亩；渗漏合计 {ER['seepage_total_mm']:.2f} mm。")
R.append("### 2.2 泡田与生育期水量平衡\n")
R.append("泡田：4/13—4/24 共 12 d，定额 105 mm=70.00 m³/亩。初始田面水层 h0=20 mm；逐日 h=h前+P−ET日−K；h>允许最大蓄水排至最大，h<允许最小水层灌至最大；黄熟自然落干。")
R.append(f"结果：生育期灌水 {len(ER['events'])} 次：" + "；".join(f"{e['date'][5:]} {e['quota_mm']:.2f} mm={e['quota_m3mu']:.2f} m³/亩" for e in ER["events"]) + f"；生育期定额 {ER['growth_quota_m3mu']:.2f} m³/亩，总定额 {ER['total_quota_m3mu']:.2f} m³/亩（{ER['total_quota_mm']:.2f} mm）；排水合计 {ER['drainage_total_mm']:.2f} mm；闭合差 {ER['closure_residual_mm']:.2e} mm。")
R.append("")
R.append("## 3 棉花灌溉制度与灌水率\n")
R.append("### 3.1 棉花需水与有效降雨\n")
R.append("ET=Kc×Y=2.67×120=320.4 m³/亩；Wmax=667nHθmax、Wmin=667nHθmin；Wt=667(H2−H1)nθ̄=16.01 m³/亩，在 6/17、7/29、8/27 一次计入；W0=102 m³/亩。有效降雨按宋表3-1 的 20 个阶段×旬时段，旬内连续有雨日合并、记最后一天；<5 mm 记0，5~50 mm 取0.9，>50 mm 取0.75。")
R.append(f"结果：P0 合计 {CO['P0_total_mm']:.2f} mm={CO['P0_total_m3mu']:.2f} m³/亩（宋 426.60/284.40，取整差）。逐日平衡得灌水 {len(CO['events'])} 次：" + "；".join(f"{e['date'][5:]} {e['quota_m3mu']:.2f} m³/亩" for e in CO["events"]) + f"；合计 {CO['total_quota_m3mu']:.2f} m³/亩（表3-4 取整 43.0+59.4+68.0=170.4）；排水 {CO['drainage_total_m3mu']:.2f} m³/亩；闭合差 {CO.get('closure_residual_m3mu', 0.0):.2e} m³/亩。")
R.append("### 3.2 灌水率与设计灌水率\n")
R.append("公式：q=α·m/(8.64·T)（α 为种植比例，m 为定额 m³/亩，T 为延续时间 d，q 为 m³/(s·万亩)）。")
R.append("按宋表3-5 体例，将早稻新制度、中稻/晚稻表1-6 制度、棉花制度安排为 31 次灌水；在同作物不重叠、T 在任务建议区间（早/中稻泡田8~12、晚稻泡田5~7、水稻生育3~5、棉花5~10）、最大移3 d 下，以 qmax≤1.2q设、qmin≥0.3q设 为目标修正。")
R.append(f"结果：q设=降序第30个日灌水率={IR['metrics']['q_design']:.6f} m³/(s·万亩)（≥q设的天数 {IR['metrics']['days_ge_qd']} d）；qmax={IR['metrics']['q_max']:.6f}，qmin={IR['metrics']['q_min']:.6f}；qmax/q设={IR['metrics']['q_max_over_qd']:.4f}≤1.2，qmin/q设={IR['metrics']['q_min_over_qd']:.4f}≥0.3。逐次安排见表3-5。")
R.append("")
R.append("## 4 渠道设计流量\n")
R.append("### 4.1 支渠\n")
R.append("公式：Q田净=A·q设；Q农田净=Q田净/(3×5)；Q农净=Q农田净/η田；σ=A/(100Q净^m)；Q毛=Q净(1+σL)；η=1/(1+σL)；Q斗净=5Q农毛，Q支净=3Q斗毛。")
R.append(f"全灌区 Q田净={IR['metrics']['q_design']:.6f}×12={IR['metrics']['q_design']*12:.4f} m³/s。")
for name in ("一支", "二支", "三支", "四支"):
    b = BR[name]
    R.append(f"- {name}：Q田净={b['Qfield']:.4f}，Q农净={b['Qnong_net']:.4f}，σ农={b['sigma_nong']:.5f}，Q农毛={b['Qnong_gross']:.4f}；Q斗净={b['Qdou_net']:.4f}，σ斗={b['sigma_dou']:.5f}，Q斗毛={b['Qdou_gross']:.4f}；Q支净={b['Qzhi_net']:.4f}，σ支={b['sigma_zhi']:.5f}，Q支毛={b['Qzhi_gross']:.4f}，η支水={b['eta_water']:.4f}，η系={b['eta_system']:.4f}。")
R.append("### 4.2 干渠各段\n")
R.append("自下游向上游推算：CD：Q净=Q4支毛，轻砂壤土 A=3.4、m=0.50；BC：Q净=QCD毛+Q3支毛；AB：Q净=QBC毛+Q2支毛；OA：Q净=QAB毛+Q1支毛；均用 σ=A/(100Q净^m)、Q毛=Q净(1+σL)。")
for s in MF["segments"]:
    R.append(f"- {s['name']}（{s['from']}—{s['to']}，L={s['L_km']} km）：Q净={s['Q_net']:.4f}，σ={s['sigma']:.6f}，Q毛={s['Q_gross']:.4f} m³/s。")
R.append(f"渠首设计流量 Q渠首={MF['Q_head']:.4f} m³/s；按宋 4.1 文字 J干=1.20，Q加大={MF['Q_enlarged_flow']:.4f} m³/s（断面加大系数按宋 5.2.2 实算取 J=1.25）。")
R.append("")
R.append("## 5 干渠横断面\n")
R.append("按宋 5.2.2：试算 hd，由曼宁公式 Q=(1/n)·A·R^(2/3)·i^(1/2) 反求 b；n=0.025、J=1.25、Δh=hj/4+0.2、H=hd+Δh；V不淤=0.4√R（宋式 C√R 取 C=0.4）。")
for k in ("OA", "AB", "BC", "CD"):
    s = SEC[k]
    R.append(f"- {k}（{s['range']}，L={s['L_km']} km，Q={s['Q']:.4f}，i={s['i']}，m={s['m']}）：取 hd={s['hd']:.2f} m，曼宁反求 b={s['b']:.2f} m，A={s['A']:.2f} m²，v={s['v']:.3f} m/s，Q计算={s['Q_calc']:.4f} m³/s（误差 {s['error_pct']:+.3f}%）；V不淤={s['V_non_silt']:.3f} m/s，v>V不淤；hj={s['hj']:.2f} m，Δh={s['delta_h']:.2f} m，H={s['H']:.2f} m。V不冲=KQ^0.1 因宋文缺 K 未复算。")
R.append("")
R.append("## 6 干渠纵断面\n")
R.append("水位照宋：H进=30.50 m（A—A河底30.00+壅水0.50）；0+200 为 22.20 m（集中跌差 8.30 m）；其后 OA/AB/BC 按 i=0.0004、CD/退水段按 i=0.0005 推得 1+000 21.88、4+000 20.68、7+200 19.40、10+400 17.80、11+100 17.45 m。渠底=水位−hd，渠顶=水位+Δh；挖深=地面−渠底（地面端点照宋反算）。")
for n in PN:
    R.append(f"- {n['sta']}（{n['type']}）：水位 {n['water_level_m']:.2f} m，hd={n['hd_m']:.2f} m，渠底 {n['bed_m']:.3f} m，Δh={n['delta_h_m']:.2f} m，渠顶 {n['bank_top_m']:.3f} m；地面 {f(n['ground_m'])} m，挖深 {f(n['cut_depth_m'],3)} m。{n['note']}")
R.append("注：0+200 地面高程宋文未给，留空（下游侧地面约22.00 m、挖深约1.55 m 仅作复核参考，见第7节）；0+000 与 11+100 地面为宋土方反算值；逐桩号地面线因宋附图缺失无法展开，本表列 7 个已知节点（见 `canal_profile_nodes.csv`）。")
R.append("")
R.append("## 7 干渠土方\n")
R.append("按宋平均断面法：S=b·h_cut+m·h_cut²（S 保留4位）；V=(F0+F1)/2×L（V 保留1位）。**挖深与表6-1纵断面同源**：同桩号只取一个挖深（0+000 1.25、1+000 1.97、4+000 1.27、7+200 1.35、10+400 2.20、11+100 2.05），分界桩按上游段hd计、下一段起点沿用同一挖深；与宋文土方章单一挖深做法一致（宋文：0+000 1.10、1+000 1.72、4+000 1.12、7+200 1.20、10+400 2.10、11+100 1.95）。")
for r in EW["rows"]:
    R.append(f"- {r['name']}（{r['range']}，L={r['L_m']:.0f} m，b={r['b']:.2f}，m={r['m']:.2f}）：挖深 {r['cut_start']:.2f}→{r['cut_end']:.2f} m，S={r['S_start']:.4f}→{r['S_end']:.4f} m²，V={r['volume_m3']:.1f} m³。")
R.append(f"干渠合计（OA+AB+BC+CD+退水段）V={EW['total_m3']:.1f} m³（退水段单列并计入合计）。典型三支首段：宋文仅给 1655 m³，未给长度/比降/糙率/断面，无法按新数据复算，列待补不编（单列，不计入干渠合计）。")
_oa = EW["oa_0_200"]
R.append(f"OA 段含 0+200 集中跌差8.30 m：主值按宋法整段 0+000—1+000 线性平均 1.25→1.97，V={_oa['adopted_m3']:.1f} m³；若按 0+200 下游侧地面约22.00 m（挖深约1.55 m）拆分为 0+000—0+200（1.25→1.55）与 0+200—1+000（1.55→1.97），V={_oa['split_reference_m3']:.1f} m³（+{_oa['split_delta_m3']:.1f} m³，总合计 {_oa['total_with_split_reference_m3']:.1f} m³）；因宋文未给 0+200 地面与陡坡结构尺寸，且上游侧为陡坡/跌水结构，故不拆分、不编造，仅列敏感性参考。")
R.append(f"与宋文 73434 m³ 差异：+{EW['diff_vs_song_m3']:.1f} m³（+{EW['diff_vs_song_pct']:.1f}%），主因是流量增大→断面加深（hd：OA 1.60→1.75、AB 1.50→1.65、BC 1.30→1.45、CD 1.10→1.20 m）→渠底降低、挖深加大；水位、H进、分段长度、m、n、J 均照宋未变。")
R.append("")
R.append("## 8 与宋对照、缺项与交付说明\n")
R.append("- 详细并排对照见 `compare_with_song.md`：结构完全照宋；差异仅由蒸发量与种植比例两组替换数据经同一公式链传导；棉花 ET/有效降雨/制度不变，仅其面积比例影响 q；纵断面水位不随两组数据变。")
R.append("- 缺失数据：见第0节与 `calc_base_data.json`；其中 V不冲 K 值、逐桩号地面线、0+200 地面与陡坡结构、典型三支首段参数需宋原图/老师补充。")
R.append("- 交付文件：`calc_base_data.json`、`calculation.json`、`calculation_report.md`、`tables_ch2_ch7.md`、`canal_profile_nodes.csv`、`earthwork_summary.csv`、`compare_with_song.md`、`verify_calc.py`。")
open(os.path.join(HERE, "calculation_report.md"), "w", encoding="utf-8").write("\n".join(R))
print("written tables_ch2_ch7.md, compare_with_song.md, calculation_report.md")
