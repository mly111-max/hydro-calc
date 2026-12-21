#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""干渠分段流量、平原段纵横断面、水面线、土方与取水建筑物补算（零第三方依赖）。

数据源：
  - layout/ganqu_dingxian.csv（314 行桩号、地面高程、定线设计水位）
  - calculation.json 中四支渠首毛流量（表 7-2）
口径：
  - 干渠续灌，段内流量按 σ·Q净 线性递减；由下游向上游逐段推算：
      Q净_i = 下游支渠毛流量 + 下游段 Q毛；Q毛_i = Q净_i(1+σ_i·L_i)
  - 平原段断面：b=8.5 m、m=1.25、n=0.025、i=1/12115；按 Q=8.648 m³/s 求 h≈1.80 m
  - 山坡段 7.919 km 无地面高程，只做方案说明，不填数值
"""
import csv
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))

A_SOIL = 1.9
M_EXP = 0.40
N_MAIN = 0.025
M_SIDE = 1.25
I_MAIN = 1.0 / 12115.0
B_MAIN = 8.5
ETA_FIELD = 0.95
J_MAIN = 1.20   # GB 50288 5~20 m³/s 档，任务书转录值

NODES = [
    ("渠首", 0.000),
    ("一支分水口", 9.881),
    ("二支分水口", 13.127),
    ("三支分水口", 16.526),
    ("四支分水口", 19.760),
    ("渠尾", 21.246),
]
PLAIN_START = 7.919
BRANCH_ORDER = ["一支", "二支", "三支", "四支"]


def sigma_main(Q):
    return A_SOIL / (100.0 * Q ** M_EXP)


def section_h_from_Q(Q, b=B_MAIN, m=M_SIDE, n=N_MAIN, i=I_MAIN):
    """曼宁公式求正常水深（二分）。"""
    if Q <= 1e-9:
        return 0.0
    lo, hi = 0.005, 12.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        area = (b + m * mid) * mid
        P = b + 2.0 * mid * math.sqrt(1.0 + m * m)
        R = area / P
        Qc = area * (1.0 / n) * R ** (2.0 / 3.0) * math.sqrt(i)
        if Qc < Q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def section_metrics(h, b=B_MAIN, m=M_SIDE, n=N_MAIN, i=I_MAIN):
    area = (b + m * h) * h
    P = b + 2.0 * h * math.sqrt(1.0 + m * m)
    R = area / P
    v = (1.0 / n) * R ** (2.0 / 3.0) * math.sqrt(i)
    Qc = area * v
    return {"b": b, "h": h, "A": area, "P": P, "R": R, "v": v, "Q_calc": Qc}


def compute_main_canal(layout_csv, branch_flows, out_profile_csv=None, canals_data=None):
    B = {k: float(branch_flows[k]) for k in BRANCH_ORDER}
    total_branch = sum(B.values())

    # ---------- 1. 分段流量（由下游向上游） ----------
    segs = [None] * 5
    # 第 4 段：三支—四支，供给四支
    q_net = B["四支"]
    L4 = NODES[4][1] - NODES[3][1]
    s4 = sigma_main(q_net)
    q_gross = q_net * (1.0 + s4 * L4)
    segs[3] = {"index": 4, "name": "三支—四支", "start_km": NODES[3][1], "end_km": NODES[4][1], "L_km": L4,
               "Q_net": q_net, "sigma": s4, "Q_loss": q_gross - q_net, "Q_gross": q_gross,
               "supplies_branch": "四支", "branch_flow": B["四支"]}
    q_net = q_gross + B["三支"]
    L3 = NODES[3][1] - NODES[2][1]
    s3 = sigma_main(q_net)
    q_gross = q_net * (1.0 + s3 * L3)
    segs[2] = {"index": 3, "name": "二支—三支", "start_km": NODES[2][1], "end_km": NODES[3][1], "L_km": L3,
               "Q_net": q_net, "sigma": s3, "Q_loss": q_gross - q_net, "Q_gross": q_gross,
               "supplies_branch": "三支", "branch_flow": B["三支"]}
    q_net = q_gross + B["二支"]
    L2 = NODES[2][1] - NODES[1][1]
    s2 = sigma_main(q_net)
    q_gross = q_net * (1.0 + s2 * L2)
    segs[1] = {"index": 2, "name": "一支—二支", "start_km": NODES[1][1], "end_km": NODES[2][1], "L_km": L2,
               "Q_net": q_net, "sigma": s2, "Q_loss": q_gross - q_net, "Q_gross": q_gross,
               "supplies_branch": "二支", "branch_flow": B["二支"]}
    q_net = q_gross + B["一支"]
    L1 = NODES[1][1] - NODES[0][1]
    s1 = sigma_main(q_net)
    q_gross = q_net * (1.0 + s1 * L1)
    segs[0] = {"index": 1, "name": "渠首—一支", "start_km": NODES[0][1], "end_km": NODES[1][1], "L_km": L1,
               "Q_net": q_net, "sigma": s1, "Q_loss": q_gross - q_net, "Q_gross": q_gross,
               "supplies_branch": "一支", "branch_flow": B["一支"]}
    segs[4] = {"index": 5, "name": "四支—渠尾", "start_km": NODES[4][1], "end_km": NODES[5][1],
               "L_km": NODES[5][1] - NODES[4][1], "Q_net": 0.0, "sigma": None, "Q_loss": 0.0, "Q_gross": 0.0,
               "supplies_branch": "无（退水/检修段）", "branch_flow": 0.0,
               "note": "四支分水后无设计输水流量；不参与干渠输水损失计算"}
    Q_head = segs[0]["Q_gross"]
    eta_main = total_branch / Q_head
    # 含干渠的 η 系/η综：典型三支与四支加权两种口径
    # 从已有 canals 数据取支以下效率（由调用方传入；未传时读取同目录 calculation.json）
    if canals_data is not None:
        CJ = canals_data
    else:
        canals_json = os.path.join(HERE, "calculation.json")
        with open(canals_json, encoding="utf-8") as f:
            CJ = json.load(f)["canals"]
    eta_sys_below_typ = CJ["typical_branch_chain"]["eta_system_below_branch"]
    eta_comp_below_typ = CJ["typical_branch_chain"]["eta_comprehensive_below_branch"]
    eta_sys_below_w = CJ["weighted_eta_system"]
    eta_comp_below_w = CJ["weighted_eta_comprehensive"]
    Q_field_total = CJ["Q_field_total_m3s"]

    # 节点流量平衡校验
    node_balance = []
    # 渠首 Qhead；K9+881 上游 Q净1，下游 Q毛2；K13+127 上游 Q净2，下游 Q毛3；K16+526 上游 Q净3，下游 Q毛4；K19+760 上游 Q净4，下游 0
    node_balance.append({"node": "渠首 K0+000", "Q_gross": Q_head, "Q_net": segs[0]["Q_net"], "loss": segs[0]["Q_loss"]})
    node_balance.append({"node": "一支 K9+881", "upstream_Q_net": segs[0]["Q_net"], "branch": B["一支"],
                         "downstream_Q_gross": segs[1]["Q_gross"], "residual": segs[0]["Q_net"] - B["一支"] - segs[1]["Q_gross"]})
    node_balance.append({"node": "二支 K13+127", "upstream_Q_net": segs[1]["Q_net"], "branch": B["二支"],
                         "downstream_Q_gross": segs[2]["Q_gross"], "residual": segs[1]["Q_net"] - B["二支"] - segs[2]["Q_gross"]})
    node_balance.append({"node": "三支 K16+526", "upstream_Q_net": segs[2]["Q_net"], "branch": B["三支"],
                         "downstream_Q_gross": segs[3]["Q_gross"], "residual": segs[2]["Q_net"] - B["三支"] - segs[3]["Q_gross"]})
    node_balance.append({"node": "四支 K19+760", "upstream_Q_net": segs[3]["Q_net"], "branch": B["四支"],
                         "downstream_Q_gross": 0.0, "residual": segs[3]["Q_net"] - B["四支"]})

    # ---------- 2. 平原段典型断面 ----------
    # 平原段起点 K7+919 流量（第 1 段内距渠首 7.919 km，线性递减）
    Q_plain_start = segs[0]["Q_net"] * (1.0 + segs[0]["sigma"] * (segs[0]["L_km"] - PLAIN_START))
    h_exact = section_h_from_Q(Q_plain_start)
    h_design = round(h_exact, 2)
    sec = section_metrics(h_design)
    sec["Q_design"] = Q_plain_start
    sec["h_exact"] = h_exact
    sec["Q_error_pct"] = abs(sec["Q_calc"] - Q_plain_start) / Q_plain_start * 100.0
    # 不冲不淤：中壤土 v_cs=0.65·R^(1/3)（下限）；不淤 v_cd=C0√Q
    # Q=8.65 属 5~10 m³/s，b/h=4.72<20 → C0=0.4；若 b/h≥20 才可取 0.2
    sec["b_over_h"] = sec["b"] / sec["h"]
    sec["C0"] = 0.4
    sec["v_cd"] = sec["C0"] * math.sqrt(Q_plain_start)
    sec["v_cd_if_C0_02"] = 0.2 * math.sqrt(Q_plain_start)
    sec["v_cs"] = 0.65 * sec["R"] ** (1.0 / 3.0)
    sec["velocity_check_non_scour"] = sec["v"] < sec["v_cs"]
    sec["velocity_check_non_silt"] = sec["v"] > sec["v_cd"]
    sec["non_silt_note"] = ("i=1/12115、n=0.025 时 v 仅 %.3f m/s，小于 v_cd=%.3f m/s（C0=0.4）；"
                            "即使按 b/h≥20 取 C0=0.2，v_cd=%.3f m/s 仍大于 v，说明症结在比降过缓，"
                            "需加大比降、衬砌或设沉沙池，待老师确认。" % (sec["v"], sec["v_cd"], sec["v_cd_if_C0_02"]))
    sec["required_i_for_vcd_C0_04"] = I_MAIN * (sec["v_cd"] / sec["v"]) ** 2
    sec["required_i_for_vcd_C0_02"] = I_MAIN * (sec["v_cd_if_C0_02"] / sec["v"]) ** 2
    # 水力最优断面比较（m=1.5，h>2 m）
    m_best = 1.50
    ratio_best = 2.0 * (math.sqrt(1.0 + m_best * m_best) - m_best)
    # Q = (1/n)*A*R^(2/3)*sqrt(i), A=(ratio+m)h^2, R=h/2
    k = (1.0 / N_MAIN) * (ratio_best + m_best) * (0.5) ** (2.0 / 3.0) * math.sqrt(I_MAIN)
    h_best = (Q_plain_start / k) ** (3.0 / 8.0)
    b_best = ratio_best * h_best
    sec_best = section_metrics(h_best, b=b_best, m=m_best)
    sec["hydraulic_best"] = {"b": b_best, "h": h_best, "m": m_best, "v": sec_best["v"], "R": sec_best["R"],
                             "note": "水力最优断面 v 仍小于 v_cd=%.3f m/s（C0=0.4），且水深>2 m，不推荐" % sec["v_cd"]}

    # ---------- 3. 水面线与逐桩号数据 ----------
    with open(layout_csv, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    bed0 = 22.0 - h_design  # K7+919 设计水位 22.0 − 设计水深
    profile = []
    for r in rows:
        km = float(r["里程km"])
        item = {"chainage": r["桩号"], "km": km, "ground_m": None, "bed_m": None, "segment": "",
                "Q_m3s": None, "h_normal_m": None, "water_surface_m": None,
                "layout_design_wl_m": None, "ws_diff_m": None, "note": ""}
        if km < PLAIN_START - 1e-9 or not r["地面高程m"]:
            item["segment"] = "山坡段 K0+000—K7+919"
            item["note"] = "山坡段：地面高程与设计水位待确认，不编造数值"
            profile.append(item)
            continue
        ground = float(r["地面高程m"])
        wl_layout = float(r["设计水位m"])
        bed = bed0 - (km - PLAIN_START) * 1000.0 / 12115.0
        # 分段
        if km < NODES[1][1]:
            si = 0
        elif km < NODES[2][1]:
            si = 1
        elif km < NODES[3][1]:
            si = 2
        elif km < NODES[4][1]:
            si = 3
        else:
            si = 4
        if si < 4:
            sg = segs[si]
            frac = (km - sg["start_km"]) / sg["L_km"]
            Q = sg["Q_gross"] - frac * (sg["Q_gross"] - sg["Q_net"])
            hn = section_h_from_Q(Q)
            ws = bed + hn
            note = ""
        else:
            Q = 0.0
            hn = 0.0
            ws = bed
            note = "四支分水后无设计输水流量（退水/检修段）；水面线不按正常水深绘制"
        item.update({
            "ground_m": ground, "bed_m": bed, "segment": "平原段 " + segs[si]["name"],
            "Q_m3s": Q, "h_normal_m": hn, "water_surface_m": ws,
            "layout_design_wl_m": wl_layout, "ws_diff_m": ws - wl_layout,
            "cut_fill_m": ground - bed, "note": note,
        })
        profile.append(item)

    # 水面线节点差值与范围
    plain_prof = [p for p in profile if p["ground_m"] is not None and p["Q_m3s"] is not None and p["Q_m3s"] > 0]
    ws_diffs = [p["ws_diff_m"] for p in plain_prof]
    ws_check = {
        "Q_plain_start_m3s": Q_plain_start,
        "bed_start_K7_919_m": bed0,
        "bed_end_K21_246_m": bed0 - (21.246 - PLAIN_START) * 1000.0 / 12115.0,
        "bed_slope": "1/12115（与定线设计水位平行）",
        "water_depth_design_m": h_design,
        "ws_diff_min_m": min(ws_diffs),
        "ws_diff_max_m": max(ws_diffs),
        "note": "渠底=定线设计水位−1.80 m；计算水面线=渠底+按分段流量求得的正常水深。"
                "K7+919 设计流量处与定线水位一致；沿程分水后流量减小、正常水深减小，"
                "计算水面线低于定线设计水位，至四支分水口前低约 0.9~1.0 m；"
                "若需维持定线水位，应设节制闸或调整断面/底坡，待老师确认。",
    }

    # ---------- 4. 土方量（平原段，按地面线与渠底高程） ----------
    # 放坡系数：中壤土、深度<2 m，挖方 m=1.25（表4-27），填方 m=1.25（表4-28 内坡，若出现填方）
    m_cut = 1.25
    m_fill = 1.25
    earth_names = {
        1: "K7+919—K9+881（平原段起点—一支）",
        2: "K9+881—K13+127（一支—二支）",
        3: "K13+127—K16+526（二支—三支）",
        4: "K16+526—K19+760（三支—四支）",
        5: "K19+760—K21+246（四支—渠尾）",
    }
    earth_segs = {i: {"index": i, "name": earth_names[i], "start_km": segs[i - 1]["start_km"],
                      "end_km": segs[i - 1]["end_km"], "length_km": 0.0,
                      "cut_m3": 0.0, "fill_m3": 0.0, "cut_depth_max_m": 0.0, "fill_depth_max_m": 0.0}
                  for i in range(1, 6)}
    prev = None
    cut_depths, fill_depths = [], []
    for p in profile:
        if p["ground_m"] is None:
            prev = None
            continue
        km = p["km"]
        d = p["ground_m"] - p["bed_m"]
        if d >= 0:
            Ac = (B_MAIN + m_cut * d) * d
            Af = 0.0
            cut_depths.append(d)
        else:
            Ac = 0.0
            df = -d
            Af = (B_MAIN + m_fill * df) * df
            fill_depths.append(df)
        if prev is not None:
            pkm, pAc, pAf = prev
            dL_m = (km - pkm) * 1000.0
            cv = 0.5 * (Ac + pAc) * dL_m
            fv = 0.5 * (Af + pAf) * dL_m
            mid = 0.5 * (km + pkm)
            if mid < NODES[1][1]:
                si = 1
            elif mid < NODES[2][1]:
                si = 2
            elif mid < NODES[3][1]:
                si = 3
            elif mid < NODES[4][1]:
                si = 4
            else:
                si = 5
            es = earth_segs[si]
            es["length_km"] += dL_m / 1000.0
            es["cut_m3"] += cv
            es["fill_m3"] += fv
            if d >= 0:
                es["cut_depth_max_m"] = max(es["cut_depth_max_m"], d)
            else:
                es["fill_depth_max_m"] = max(es["fill_depth_max_m"], -d)
        prev = (km, Ac, Af)
    earth_total = {
        "cut_m3": sum(e["cut_m3"] for e in earth_segs.values()),
        "fill_m3": sum(e["fill_m3"] for e in earth_segs.values()),
        "length_km": sum(e["length_km"] for e in earth_segs.values()),
        "cut_depth_min_m": min(cut_depths) if cut_depths else 0.0,
        "cut_depth_max_m": max(cut_depths) if cut_depths else 0.0,
        "fill_depth_max_m": max(fill_depths) if fill_depths else 0.0,
        "m_cut": m_cut, "m_fill": m_fill,
        "method": "平均断面法：相邻桩号挖/填面积取平均×间距；挖方面积 A挖=(b+m挖·Δ)·Δ，填方面积 A填=(b+m填·Δ)·Δ，Δ=|地面−渠底|",
        "slope_basis": "中壤土、深度<2 m：挖方边坡 m=1.25（表4-27）；填方内坡 m=1.25（表4-28）；本段按设计渠底全线为挖方，填方为 0",
        "excludes": "不含堤顶/堤身填筑、清基、跨沟建筑物（吴家沟、申溪）与山坡段；堤顶高程与超高待老师确认后另算",
        "mountain_section": "K0+000—K7+919（7.919 km）地面高程缺失，土方量待确认，不填数",
        "note": "定线说明按“水位−地面 0.81~1.80 m”判为填方渠道；按本次设计水深 1.80 m 反算渠底=设计水位−1.80，"
                "平原段渠底低于地面 0.02~0.99 m，实为挖方渠道（水面高于地面，需两侧筑堤）。两者矛盾待老师确认；"
                "本表按水力设计渠底计算，故填方为 0。",
    }

    # ---------- 5. 取水建筑物（教材 P139~140，拦河坝式有坝取水） ----------
    g = 9.81
    m_weir = 0.385
    eps = 0.95
    Q_enlarged = Q_head * J_MAIN

    def weir_B(Q, H):
        return Q / (eps * m_weir * math.sqrt(2.0 * g) * H ** 1.5)

    intake = {
        "textbook_ref": "《农田水利学》第2版 P139~140：有坝取水枢纽由拦河坝（溢流坝/滚水坝）、进水闸、冲沙闸（冲沙底孔）、导流墙/护岸及消能设施组成；进水闸按宽顶堰公式初步估算孔宽。",
        "structure_type": "拦河坝式有坝取水（河床式/坝式取水），初步建议组成：拦河坝 + 进水闸 + 冲沙闸（靠近进水闸布置）+ 导流墙/护岸 + 消能防冲设施",
        "formula": "Q = ε·m·B·√(2g)·H^(3/2)（宽顶堰自由出流，m=0.385，ε=0.95，g=9.81 m/s²）",
        "Q_head_m3s": Q_head,
        "Q_enlarged_m3s": Q_enlarged,
        "J_main": J_MAIN,
        "scenarios": [
            {"name": "口径一：任务书取水枢纽",
             "basis": "任务书：河底 30.0 m、正常水位 43.0 m、坝顶 50.2 m；水库位于兴隆峪上游 20 km 处（图外）",
             "sill_assumption": "暂取闸底高程=河底 30.0 m（假设，待老师确认）",
             "upstream_wl_m": 43.0, "H_m": 13.0,
             "B_design_m": weir_B(Q_head, 13.0), "B_enlarged_m": weir_B(Q_enlarged, 13.0),
             "note": "H=13 m 按宽顶堰公式得 B≈0.12 m，明显偏小、不符合常规进水闸尺寸；说明该口径下闸底/闸型（堰流或闸孔出流）需老师确认，不能据此定尺寸。"
                     "若按闸孔出流（μ≈0.62、闸前水头 13 m）估算，B·a≈%.2f m²（如 B=3 m 则闸门开度 a≈%.2f m），仅作说明。"
                     % (Q_head / (0.62 * math.sqrt(2 * g * 13.0)), Q_head / (0.62 * 3.0 * math.sqrt(2 * g * 13.0)))},
            {"name": "口径二：图上河水位注记",
             "basis": "图上河水位注记 ▽7.0/6.5/5.5 m；同图等高线推算马埠处河水位约 13.5 m（相差约 6.5 m）；A 处 40 m 等高线贴河，按等高线估计渠首水位约 39~40 m；各口径不闭合",
             "sill_assumption": "暂取闸底高程=6.0 m（低于▽7.0 河水位 1.0 m，假设，待老师确认）",
             "upstream_wl_m": 7.0, "H_m": 1.0,
             "B_design_m": weir_B(Q_head, 1.0), "B_enlarged_m": weir_B(Q_enlarged, 1.0),
             "note": "仅按▽7.0 与假设闸底 6.0 m 示例；若按等高线推算 13.5 m 或 A 处 39~40 m，H 与 B 完全不同（见水头—闸宽表），故不得自选一个当结论。"},
        ],
        "head_width_table": [
            {"H_m": H, "B_design_m": weir_B(Q_head, H), "B_enlarged_m": weir_B(Q_enlarged, H)}
            for H in (1.0, 2.0, 3.0, 5.0, 7.5, 10.0, 13.0)
        ],
        "conclusion": "两套水位口径并列，均标“待老师确认”；本稿不选定渠首设计水位，不确定闸孔尺寸、闸底高程、坝高与消能形式。",
        "pending": "洪水标准、坝高/堰顶高程、闸底高程、闸孔尺寸与孔数、闸型（堰流/闸孔出流）、消能防冲、基础处理均待老师给定",
    }

    # ---------- 6. 面积与支渠间距口径 ----------
    area_check = {
        "task_area_wanmu": 12.0,
        "map_measured_area_wanmu": 9.95,
        "map_measured_area_km2": 66.3,
        "difference_wanmu": 12.0 - 9.95,
        "difference_pct": (12.0 - 9.95) / 12.0 * 100.0,
        "branch_spacing_map_km": "3.2~3.4",
        "table7_control_width_km": 4.0,
        "note": "主口径仍按任务书 12 万亩（q设=0.571、Q田净=6.852 不变）；图上量测约 9.95 万亩，少 2.05 万亩（约 17.1%）；"
                "图上支渠间距 3.2~3.4 km，与表 7 面积/长度比对应的 4.0 km 控制宽不一致；均列为待确认，不据此改算。",
    }

    # ---------- 7. 山坡段方案说明 ----------
    mountain = {
        "range": "K0+000—K7+919（7.919 km）",
        "status": "地面高程与设计水位缺失，不做数值设计，不编造",
        "scheme_comparison": [
            {"scheme": "沿马清河左岸明渠 + 分级跌水", "applicability": "沿河谷缓坡绕行，落差集中处设跌水",
             "pros": "施工简单、造价较低、维护方便", "cons": "级数多、占地较长、需设消力池；受山坡稳定影响",
             "recommendation": "推荐优先比选（需先补地面线与岩性）"},
            {"scheme": "沿山坡陡槽", "applicability": "落差集中、坡面较陡且可衬砌的河岸段",
             "pros": "线路短、消能集中、工程量较省", "cons": "流速大、需混凝土衬砌与消能防冲；出口与平原段衔接需消力池",
             "recommendation": "作为陡坡段备选，与跌水组合比选"},
            {"scheme": "隧洞穿马头山", "applicability": "直接穿越马头山（约 50 m 等高线）",
             "pros": "线路短、避开山坡绕行", "cons": "投资大、施工难度高、工期长；课设阶段缺地质资料",
             "recommendation": "不推荐，仅作比较"},
        ],
        "recommendation": "建议优先“沿马清河左岸明渠 + 分级跌水/陡槽组合”，待老师提供山坡段地面线、设计水位与岩性后，再做纵断面、跌水级数与消能计算；本稿不编造高程与尺寸。",
        "cross_ditches": "平原段跨吴家沟（沟底 11.0 m、宽 60 m）、申溪（沟底 12.0 m、宽 50 m），需做渡槽/涵洞比选，待老师确认。",
    }

    out = {
        "layout_source": os.path.basename(layout_csv),
        "basis": "干渠续灌；σ=A/(100·Q净^m) 为每公里损失系数；段内流量按 σ·Q净 线性递减，"
                 "由下游向上游逐段推算 Q净_i=下游支渠毛流量+下游段Q毛_i，Q毛_i=Q净_i(1+σ_i·L_i)。",
        "nodes": [{"name": n, "km": k} for n, k in NODES],
        "segments": segs,
        "node_balance": node_balance,
        "Q_head_m3s": Q_head,
        "Q_enlarged_main_J120_m3s": Q_head * J_MAIN,
        "total_branch_gross_m3s": total_branch,
        "eta_main": eta_main,
        "eta_system_with_main_typical": eta_main * eta_sys_below_typ,
        "eta_comprehensive_with_main_typical": eta_main * eta_comp_below_typ,
        "eta_system_with_main_weighted": eta_main * eta_sys_below_w,
        "eta_comprehensive_with_main_weighted": eta_main * eta_comp_below_w,
        "Q_field_total_m3s": Q_field_total,
        "weighted_eta_comprehensive_with_main_check": Q_field_total / Q_head,
        "section_plain": sec,
        "water_surface_check": ws_check,
        "profile_rows": len(profile),
        "profile_plain_rows": len([p for p in profile if p["ground_m"] is not None]),
        "profile_mountain_rows": len([p for p in profile if p["ground_m"] is None]),
        "earthwork": {"segments": [earth_segs[i] for i in range(1, 6)], "total": earth_total},
        "intake": intake,
        "area_check": area_check,
        "mountain_section": mountain,
        "plain_params": {"b_m": B_MAIN, "m_side": M_SIDE, "n": N_MAIN, "i": "1/12115",
                         "soil": "中壤土", "h_design_m": h_design, "bed_start_m": bed0},
    }
    if out_profile_csv:
        with open(out_profile_csv, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["桩号", "里程km", "分段", "地面高程m", "渠底高程m", "设计流量Q_m3s", "正常水深h_m",
                        "计算水面线m", "定线设计水位m", "水面线差m", "挖填高度m", "备注"])
            for p in profile:
                def fmt(x, nd=3):
                    return "" if x is None else f"{x:.{nd}f}"
                w.writerow([p["chainage"], f"{p['km']:.3f}", p["segment"], fmt(p["ground_m"], 2), fmt(p["bed_m"], 3),
                            fmt(p["Q_m3s"], 4), fmt(p["h_normal_m"], 3), fmt(p["water_surface_m"], 3),
                            fmt(p["layout_design_wl_m"], 2), fmt(p["ws_diff_m"], 3),
                            fmt(p.get("cut_fill_m"), 3), p["note"]])
    return out
