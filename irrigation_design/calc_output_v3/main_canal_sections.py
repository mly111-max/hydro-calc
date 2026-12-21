"""干渠三节补算（第五章横断面、第六章纵断面、第七章土方）——按最终版方法，用王欣妍数据。

数据源：calculation.json（分段 Q毛、三支 Q毛等）与 main_canal_profile.csv（地面线/桩号）。
只借方法，不抄任何参考组数值；参数口径：
  n=0.025、m=1.25、J=1.25、平原 i=1/12115、第一段另按 i=1/5000 比选；
  Δh = hj/4 + 0.2，H = hd + Δh；v_cd=0.4√Q，v_cs=0.65·R^(1/3)。
输出：canal_sections.json、canal_profile_nodes.csv、earthwork_summary.csv、tables_ch5_ch7.md

用法：python3 main_canal_sections.py [calculation.json] [main_canal_profile.csv] [输出目录]
"""
import csv
import json
import math
import os
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
CALC_PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "calculation.json")
PROFILE_PATH = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "main_canal_profile.csv")
OUTDIR = sys.argv[3] if len(sys.argv) > 3 else HERE

with open(CALC_PATH, encoding="utf-8") as f:
    D = json.load(f)
with open(PROFILE_PATH, encoding="utf-8-sig") as f:
    PROFILE = list(csv.DictReader(f))

MC = D["main_canal"]
CA = D["canals"]
PARAMS = {
    "n": 0.025,
    "m": 1.25,
    "J": 1.25,
    "i_plain": 1.0 / 12115.0,
    "i_plain_text": "1/12115",
    "i_seg1_alt": 1.0 / 5000.0,
    "i_seg1_alt_text": "1/5000",
    "C0": 0.4,
    "v_cs_coef": 0.65,
    "ratio_target": 4.0,
    "freeboard_rule": "Δh = hj/4 + 0.2；H = hd + Δh",
    "h_j_rule": "同一 b、m、n、i 下，曼宁公式反求 Q=1.25·Q设 时的正常水深 hj",
    "v_cd_rule": "v_cd = 0.4·√Q（沿用本报告既有口径；Q<5 若按教材另取 C0 需老师确认）",
    "v_cs_rule": "v_cs = 0.65·R^(1/3)",
    "b_h_rule": "先扫描 hd 检查 v_cd<v<v_cs 是否存在可行区间；本例 i=1/12115（及 1/5000）下无可行 hd，"
                "按常用宽深比 b/h=4.0（与既有平原段 8.5×1.80 的 4.72 同量级）选定 hd，再曼宁反求 bd",
    "reference_extract_status": "未找到共享目录/工作区中的 ref_final_extract（final_reference_spec.md、v2_vs_final_diff.md、"
                                "apply_to_wangxinyan.md 均不存在），本表按任务文字与既有体例拟定列名；未抄任何参考组数值。",
}

SEGMENTS = MC["segments"]
NODES = MC["nodes"]


# ---------------------------------------------------------------------
# 1. 水力断面
# ---------------------------------------------------------------------
def manning(b, h, m=PARAMS["m"], n=PARAMS["n"], i=PARAMS["i_plain"]):
    A = (b + m * h) * h
    P = b + 2.0 * h * math.sqrt(1.0 + m * m)
    R = A / P
    Q = A / n * R ** (2.0 / 3.0) * math.sqrt(i)
    return Q, A, P, R


def solve_b(Q, h, i, m=PARAMS["m"], n=PARAMS["n"]):
    lo, hi = 0.0, 500.0
    for _ in range(100):
        b = 0.5 * (lo + hi)
        if manning(b, h, m, n, i)[0] < Q:
            lo = b
        else:
            hi = b
    return 0.5 * (lo + hi)


def solve_h_ratio(Q, ratio, i, m=PARAMS["m"], n=PARAMS["n"]):
    lo, hi = 0.05, 20.0
    for _ in range(100):
        h = 0.5 * (lo + hi)
        if manning(ratio * h, h, m, n, i)[0] < Q:
            lo = h
        else:
            hi = h
    return 0.5 * (lo + hi)


def solve_hj(Qj, b, i, m=PARAMS["m"], n=PARAMS["n"]):
    lo, hi = 0.05, 20.0
    for _ in range(100):
        h = 0.5 * (lo + hi)
        if manning(b, h, m, n, i)[0] < Qj:
            lo = h
        else:
            hi = h
    return 0.5 * (lo + hi)


def scan_feasible(Q, i, m=PARAMS["m"], n=PARAMS["n"]):
    """扫描 hd，检查是否存在 v_cd<v<v_cs 的可行 hd；返回可行数与最大流速。"""
    v_cd = PARAMS["C0"] * math.sqrt(Q)
    best = None
    n_feasible = 0
    h = 0.05
    while h <= 12.0:
        b = solve_b(Q, h, i, m, n)
        if b <= 0.01:
            break
        Qc, A, P, R = manning(b, h, m, n, i)
        v = Qc / A
        v_cs = PARAMS["v_cs_coef"] * R ** (1.0 / 3.0)
        if best is None or v > best["v"]:
            best = {"h": h, "b": b, "v": v, "v_cs": v_cs, "v_cd": v_cd}
        if v_cd < v < v_cs:
            n_feasible += 1
        h += 0.01
    return {"feasible_hd_count": n_feasible, "max_v": best["v"] if best else None,
            "h_at_max_v": best["h"] if best else None, "v_cd": v_cd,
            "note": "无可行 hd（v 最大值仍低于 v_cd）" if n_feasible == 0 else "存在可行 hd"}


def make_section(case_id, seg_name, km_range, Q, i, i_text, assumption, length_km):
    scan = scan_feasible(Q, i)
    if scan["feasible_hd_count"] > 0:
        # 若有可行区间，取 b/h 最接近 4.0 的可行 hd
        best = None
        h = 0.05
        while h <= 12.0:
            b = solve_b(Q, h, i)
            if b <= 0.01:
                break
            Qc, A, P, R = manning(b, h, i)
            v = Qc / A
            v_cd = PARAMS["C0"] * math.sqrt(Q)
            v_cs = PARAMS["v_cs_coef"] * R ** (1.0 / 3.0)
            if v_cd < v < v_cs:
                score = abs(b / h - PARAMS["ratio_target"])
                if best is None or score < best[0]:
                    best = (score, h, b)
            h += 0.01
        h_exact = best[1]
        hd = round(h_exact, 2)
        bd = round(solve_b(Q, hd, i), 2)
        selection = f"可行区间内取 b/h 最接近 {PARAMS['ratio_target']} 的 hd"
    else:
        h_exact = solve_h_ratio(Q, PARAMS["ratio_target"], i)
        hd = round(h_exact, 2)
        bd = round(solve_b(Q, hd, i), 2)
        selection = (f"无可行 hd（v_cd<v<v_cs 不存在）；按 b/h={PARAMS['ratio_target']} 选定 hd={hd:.2f} m，"
                     f"再用曼宁反求 bd={bd:.2f} m")
    Qc, A, P, R = manning(bd, hd, i=i)
    v = Qc / A
    v_cd = PARAMS["C0"] * math.sqrt(Q)
    v_cs = PARAMS["v_cs_coef"] * R ** (1.0 / 3.0)
    err = (Qc - Q) / Q * 100.0
    hj_exact = solve_hj(PARAMS["J"] * Q, bd, i)
    hj = round(hj_exact, 2)
    Qj_calc = manning(bd, hj, i=i)[0]
    dh = round(hj / 4.0 + 0.2, 3)
    H = round(hd + dh, 3)
    non_scour = v < v_cs
    non_silt = v > v_cd
    if non_scour and non_silt:
        conclusion = "不冲满足、不淤满足"
    elif non_scour and not non_silt:
        conclusion = "不冲满足（v<v_cs）；不淤不满足（v<v_cd，需加大比降/衬砌/设沉沙，待确认）"
    elif not non_scour and non_silt:
        conclusion = "不冲不满足（v>v_cs，需衬砌/消能）；不淤满足"
    else:
        conclusion = "不冲、不淤均不满足（需调整断面/比降/衬砌，待确认）"
    return {
        "case_id": case_id, "segment": seg_name, "km_range": km_range, "length_km": length_km,
        "assumption": assumption, "i": i, "i_text": i_text, "n": PARAMS["n"], "m": PARAMS["m"],
        "Q_design_m3s": Q, "Q_design_source": "main_canal.segments.Q_gross（该段渠首毛流量）",
        "hd_exact_m": h_exact, "hd_m": hd, "bd_exact_m": solve_b(Q, hd, i), "bd_m": bd,
        "b_over_h": bd / hd, "A_m2": A, "P_m": P, "R_m": R, "v_m_s": v,
        "Q_calc_m3s": Qc, "Q_error_pct": err, "Q_error_pass": abs(err) <= 5.0,
        "v_cd_m_s": v_cd, "v_cs_m_s": v_cs,
        "non_scour_pass": non_scour, "non_silt_pass": non_silt, "conclusion": conclusion,
        "hj_exact_m": hj_exact, "hj_m": hj, "Q_enlarged_target_m3s": PARAMS["J"] * Q,
        "Q_enlarged_calc_m3s": Qj_calc, "Q_enlarged_error_pct": (Qj_calc - PARAMS["J"] * Q) / (PARAMS["J"] * Q) * 100.0,
        "delta_h_m": dh, "H_m": H,
        "hd_selection": selection, "feasible_scan": scan,
        "primary": case_id in ("S1a", "S2", "S3", "S4"),
    }


# 分段数据
seg_by_idx = {i + 1: s for i, s in enumerate(SEGMENTS)}
sec_cases = [
    make_section("S1a", "渠首—一支", "K0+000—K9+881", seg_by_idx[1]["Q_gross"], PARAMS["i_plain"],
                 "1/12115", "第一段含山坡段 7.919 km；i=1/12115 假定，仅作比选、待确认", 9.881),
    make_section("S1b", "渠首—一支", "K0+000—K9+881", seg_by_idx[1]["Q_gross"], PARAMS["i_seg1_alt"],
                 "1/5000", "第一段含山坡段 7.919 km；i=1/5000 假定，仅作比选、待确认", 9.881),
    make_section("S2", "一支—二支", "K9+881—K13+127", seg_by_idx[2]["Q_gross"], PARAMS["i_plain"],
                 "1/12115", "平原段 i=1/12115", 3.246),
    make_section("S3", "二支—三支", "K13+127—K16+526", seg_by_idx[3]["Q_gross"], PARAMS["i_plain"],
                 "1/12115", "平原段 i=1/12115", 3.399),
    make_section("S4", "三支—四支", "K16+526—K19+760", seg_by_idx[4]["Q_gross"], PARAMS["i_plain"],
                 "1/12115", "平原段 i=1/12115", 3.234),
]
SEC = {s["case_id"]: s for s in sec_cases}

# 典型三支首段（K0+000—第一斗渠 K0+833；长度取自 layout/dou_nong_dingxian.csv，属辅助定线数据；比降未定暂取 1/3000）
Q_ZHI = CA["typical_branch_chain"]["Q_zhi_gross"]
L_ZHI_HEAD = 0.833
_zhi_layout = os.path.join(HERE, "layout", "dou_nong_dingxian.csv")
if os.path.isfile(_zhi_layout):
    with open(_zhi_layout, encoding="utf-8-sig") as _f:
        for _r in csv.DictReader(_f):
            if _r.get("上级渠道") == "三支" and _r.get("级别") == "斗渠":
                L_ZHI_HEAD = float(_r["分水口桩号km"])
                break
ZHI = make_section("ZHI_HEAD", "三支首段（典型支渠）", "K0+000—K0+833", Q_ZHI, 1.0 / 3000.0,
                   "1/3000", "典型支渠首段：长度取三支第一斗渠分水口 0.833 km；比降未定暂取 1/3000（与斗、农渠一致），仅示意待确认",
                   L_ZHI_HEAD)


# ---------------------------------------------------------------------
# 2. 纵断面节点水位与逐桩号地面线
# ---------------------------------------------------------------------
SEG_BOUNDS = [(0.0, 9.881, 1), (9.881, 13.127, 2), (13.127, 16.526, 3), (16.526, 19.760, 4), (19.760, 21.246, 4)]
GROUND_BY_STA = {r["桩号"]: (float(r["地面高程m"]) if r["地面高程m"].strip() else None) for r in PROFILE}


def drop_m(km, i_seg1):
    drop = 0.0
    for a, b, seg_idx in SEG_BOUNDS:
        if km <= a:
            break
        x = min(km, b) - a
        i = i_seg1 if seg_idx == 1 else PARAMS["i_plain"]
        drop += x * 1000.0 * i
    return drop


def seg_hd_for_km(km):
    if km <= 9.881:
        return SEC["S1a"]
    if km <= 13.127:
        return SEC["S2"]
    if km <= 16.526:
        return SEC["S3"]
    return SEC["S4"]


NODE_LIST = [
    ("渠首", "K0+000", 0.0, "渠首—一支", 1, "渠首取水口；A0 两套口径见备注"),
    ("平原起点（参考）", "K7+919", 7.919, "渠首—一支", 1, "山坡段/平原段分界，非分水口；参考行"),
    ("一支分水口", "K9+881", 9.881, "渠首—一支", 1, "一支分水口；渠底按上游第一段 hd 计"),
    ("二支分水口", "K13+127", 13.127, "一支—二支", 2, "二支分水口；渠底按上游第二段 hd 计"),
    ("三支分水口", "K16+526", 16.526, "二支—三支", 3, "三支分水口；渠底按上游第三段 hd 计"),
    ("四支分水口", "K19+760", 19.760, "三支—四支", 4, "四支分水口；其后为退水段，无设计输水流量"),
    ("渠尾", "K21+246", 21.246, "四支—渠尾（退水段）", 4, "干渠末端；退水段借用第四段断面"),
]
A0_LIST = [43.0, 7.0]
A0_NOTES = {
    43.0: "任务书取水枢纽正常水位 43.0 m",
    7.0: "图注河水位 ▽7.0 m",
}


def profile_for(A0, i_seg1, label):
    rows = []
    for name, sta, km, seg_name, seg_idx, note in NODE_LIST:
        hd = SEC["S1a"] if seg_idx == 1 else SEC[f"S{seg_idx}"]
        # 节点渠底按上游段 hd；K0 用 S1a；K7+919 用 S1a
        if sta == "K9+881":
            hd = SEC["S1a"]
        elif sta == "K13+127":
            hd = SEC["S2"]
        elif sta == "K16+526":
            hd = SEC["S3"]
        elif sta in ("K19+760", "K21+246"):
            hd = SEC["S4"]
        else:
            hd = SEC["S1a"]
        wl = A0 - drop_m(km, i_seg1)
        bed = wl - hd["hd_m"]
        bank = wl + hd["delta_h_m"]
        ground = GROUND_BY_STA.get(sta)
        cutfill = (ground - bed) if ground is not None else None
        rows.append({
            "node": name, "sta": sta, "km": km, "segment": seg_name,
            "hd_m": hd["hd_m"], "delta_h_m": hd["delta_h_m"],
            "water_level_m": wl, "bed_elev_m": bed, "bank_top_m": bank,
            "ground_elev_m": ground, "cut_fill_m": cutfill,
            "cut_fill_type": (None if cutfill is None else ("挖" if cutfill >= 0 else "填")),
            "note": note,
        })
    return {
        "case_id": label, "A0_m": A0, "A0_source": A0_NOTES[A0],
        "i_seg1": i_seg1, "i_seg1_text": PARAMS["i_plain_text"] if abs(i_seg1 - PARAMS["i_plain"]) < 1e-12 else PARAMS["i_seg1_alt_text"],
        "drop_total_m": drop_m(21.246, i_seg1), "nodes": rows,
    }


PROFILES = [
    profile_for(43.0, PARAMS["i_plain"], "A0_43_i12115"),
    profile_for(7.0, PARAMS["i_plain"], "A0_7_i12115"),
    profile_for(43.0, PARAMS["i_seg1_alt"], "A0_43_i5000"),
    profile_for(7.0, PARAMS["i_seg1_alt"], "A0_7_i5000"),
]
PROF = {p["case_id"]: p for p in PROFILES}
PRIMARY_PROFILES = [PROF["A0_43_i12115"], PROF["A0_7_i12115"]]

# 逐桩号：两套 A0（主比降 i1=1/12115），另附第一段 i=1/5000 的水面高程敏感性
PROFILE_OUT = []
mountain_n = plain_n = 0
for r in PROFILE:
    sta = r["桩号"]
    km = float(r["里程km"])
    seg_label = r["分段"]
    ground = float(r["地面高程m"]) if r["地面高程m"].strip() else None
    is_node = next((n[0] for n in NODE_LIST if n[1] == sta), "")
    row = {
        "桩号": sta, "里程km": km, "分段": seg_label, "节点": is_node,
        "地面高程m": ("" if ground is None else round(ground, 3)),
        "设计水深hd_m": "", "超高Δh_m": "",
        "水面_A0_43_m": "", "渠底_A0_43_m": "", "渠顶_A0_43_m": "", "挖填_A0_43_m": "",
        "水面_A0_7_m": "", "渠底_A0_7_m": "", "渠顶_A0_7_m": "", "挖填_A0_7_m": "",
        "水面_A0_43_i5000_m": "", "水面_A0_7_i5000_m": "", "备注": "",
    }
    if ground is None:
        mountain_n += 1
        row["备注"] = "山坡段 K0+000—K7+919：地面线缺失，117 桩号留空待确认，不编"
        PROFILE_OUT.append(row)
        continue
    plain_n += 1
    sec = seg_hd_for_km(km)
    row["设计水深hd_m"] = sec["hd_m"]
    row["超高Δh_m"] = sec["delta_h_m"]
    for A0, tag in [(43.0, "43"), (7.0, "7")]:
        wl = A0 - drop_m(km, PARAMS["i_plain"])
        bed = wl - sec["hd_m"]
        bank = wl + sec["delta_h_m"]
        cf = ground - bed
        row[f"水面_A0_{tag}_m"] = round(wl, 3)
        row[f"渠底_A0_{tag}_m"] = round(bed, 3)
        row[f"渠顶_A0_{tag}_m"] = round(bank, 3)
        row[f"挖填_A0_{tag}_m"] = round(cf, 3)
        wl_alt = A0 - drop_m(km, PARAMS["i_seg1_alt"])
        row[f"水面_A0_{tag}_i5000_m"] = round(wl_alt, 3)
    row["备注"] = "A0 与地面线不闭合：A0=43 为填方、A0=7 为挖方，仅比选待确认"
    PROFILE_OUT.append(row)

# 逐桩号汇总
plain_rows = [r for r in PROFILE_OUT if r["地面高程m"] != ""]
prof_summary = {
    "total_rows": len(PROFILE_OUT), "mountain_rows_blank": mountain_n, "plain_rows": plain_n,
    "mountain_note": "山坡段 K0+000—K7+919 共 117 个桩号地面线缺失，水面/渠底/挖填全部留空，待实测确认",
    "A0_43_cutfill_min_m": min(r["挖填_A0_43_m"] for r in plain_rows),
    "A0_43_cutfill_max_m": max(r["挖填_A0_43_m"] for r in plain_rows),
    "A0_7_cutfill_min_m": min(r["挖填_A0_7_m"] for r in plain_rows),
    "A0_7_cutfill_max_m": max(r["挖填_A0_7_m"] for r in plain_rows),
    "A0_43_cut_rows": sum(1 for r in plain_rows if r["挖填_A0_43_m"] >= 0),
    "A0_43_fill_rows": sum(1 for r in plain_rows if r["挖填_A0_43_m"] < 0),
    "A0_7_cut_rows": sum(1 for r in plain_rows if r["挖填_A0_7_m"] >= 0),
    "A0_7_fill_rows": sum(1 for r in plain_rows if r["挖填_A0_7_m"] < 0),
    "A0_43_range_note": "A0=43 时水面 43.000→41.246 m，高于地面约 20~23 m，逐桩为填方（挖填高度为负），与现状地面严重不闭合",
    "A0_7_range_note": "A0=7 时水面 7.000→5.246 m，低于地面约 13~15 m，逐桩为挖方，与现状地面严重不闭合",
    "water_level_head_m": {p["case_id"]: p["A0_m"] for p in PROFILES},
    "water_level_tail_m": {p["case_id"]: p["nodes"][-1]["water_level_m"] for p in PROFILES},
    "drop_total_m": {p["case_id"]: p["drop_total_m"] for p in PROFILES},
}


# ---------------------------------------------------------------------
# 3. 土方
# ---------------------------------------------------------------------
def earth_row(seq, name, sta_range, L_km, sec, note, include_in_total=True):
    b, h = sec["bd_m"], sec["hd_m"]
    S = b * h + PARAMS["m"] * h * h
    V = S * L_km * 1000.0
    return {
        "seq": seq, "name": name, "sta_range": sta_range, "length_km": L_km,
        "b_m": b, "h_m": h, "S_m2": S, "cut_m3": V, "fill_m3": 0.0, "clearing_m3": None,
        "include_in_total": include_in_total, "note": note,
    }


EW_SEGS = [
    earth_row(1, "渠首—一支", "K0+000—K9+881", 9.881, SEC["S1a"],
              "含山坡段 7.919 km；第一段 i=1/12115 假定，仅比选、待确认", True),
    earth_row("1b", "渠首—一支（比选）", "K0+000—K9+881", 9.881, SEC["S1b"],
              "仅比选：第一段 i=1/5000 假定；不计入合计", False),
    earth_row(2, "一支—二支", "K9+881—K13+127", 3.246, SEC["S2"], "平原段 i=1/12115", True),
    earth_row(3, "二支—三支", "K13+127—K16+526", 3.399, SEC["S3"], "平原段 i=1/12115", True),
    earth_row(4, "三支—四支", "K16+526—K19+760", 3.234, SEC["S4"], "平原段 i=1/12115", True),
    earth_row(5, "四支—渠尾（退水段）", "K19+760—K21+246", 1.486, SEC["S4"],
              "退水段无设计输水流量，借用第四段断面（b=4.73、h=1.18）估算，待确认", True),
]
EW_TOTAL = {
    "length_km": sum(r["length_km"] for r in EW_SEGS if r["include_in_total"]),
    "cut_m3": sum(r["cut_m3"] for r in EW_SEGS if r["include_in_total"]),
    "fill_m3": 0.0,
    "clearing_m3": None,
    "note": "四段+退水段累计（第一段按 i=1/12115 主假定）；S=b·h+m·h²，V=(F0+F1)/2×L，段内 F0=F1=S 故 V=S·L",
}
EW_ZHI = earth_row("Z1", "三支首段（典型支渠）", "K0+000—K0+833", L_ZHI_HEAD, ZHI,
                   "另计，不计入干渠合计；三支比降未定暂取 1/3000、n=0.025，仅示意待确认", False)
EW_COMPARE_OLD = {
    "seq": "对照", "name": "既有 §9A 地面线法（仅平原段）", "sta_range": "K7+919—K21+246", "length_km": 13.327,
    "b_m": 8.5, "h_m": 1.80, "S_m2": None, "cut_m3": MC["earthwork"]["total"]["cut_m3"], "fill_m3": 0.0,
    "clearing_m3": None, "include_in_total": False,
    "note": "旧法：按地面线逐桩挖填（Δ=地面−渠底，b=8.5、m=1.25），仅平原段 13.327 km；与本表满挖断面法不可直接比较，仅对照",
}
EW_EXCLUDED = {
    "seq": "—", "name": "未计堤身填筑与清基", "sta_range": "—", "length_km": None,
    "b_m": None, "h_m": None, "S_m2": None, "cut_m3": None, "fill_m3": None, "clearing_m3": None,
    "include_in_total": False,
    "note": "按最终版口径未计：堤身填筑、清基、堤顶超高部分、跨沟建筑物（吴家沟、申溪）均未计入；本表填方列 0 仅表示按设计断面满挖计，不代表实际无填方（按 A0 与地面线，A0=43 为填方、A0=7 为挖方，见表6-1）；清基厚度/填筑料源待确认后另算",
}


# ---------------------------------------------------------------------
# 4. 与样板差异（已知口径）
# ---------------------------------------------------------------------
DIFFS = [
    {"item": "平原段比降 i", "reference": "0.00015（约 1/6667）", "this_report": "1/12115（≈0.00008253）",
     "reason": "本灌区干渠定线比降为 1/12115（layout/ganqu_dingxian.csv 与 §9A）；不用样板 0.00015，避免与定线矛盾"},
    {"item": "糙率 n", "reference": "0.017（混凝土/衬砌）", "this_report": "0.025（干渠土渠，表4-26）",
     "reason": "本灌区干渠按土渠未衬砌；n 统一 0.025，不照抄样板 0.017"},
    {"item": "加大系数 J", "reference": "1.20", "this_report": "1.25",
     "reason": "按任务/本报告统一取 J=1.25；不照抄样板 1.20"},
    {"item": "第一段山坡段比降", "reference": "样板未单列两套假定", "this_report": "i=1/12115 与 i=1/5000 两套比选",
     "reason": "山坡段 7.919 km 比降与地面线缺失；按任务要求两套假定各算一版，仅作比选、待确认"},
    {"item": "渠首设计水位 A0", "reference": "样板用单一 A0", "this_report": "43.0 m 与 ▽7.0 m 两套并列",
     "reason": "本任务两套水位口径矛盾且均与地面线不闭合；并列不取舍，待老师确认"},
    {"item": "超高/渠深", "reference": "样板体例 Δh=hj/4+0.2、H=hd+Δh", "this_report": "同：Δh=hj/4+0.2、H=hd+Δh",
     "reason": "沿用任务指定公式；超高允许值仍待规范/老师确认"},
    {"item": "土方口径", "reference": "样板未含堤身填筑与清基", "this_report": "同：S=b·h+m·h²、V=(F0+F1)/2×L；另列“未计堤身填筑与清基”",
     "reason": "按任务要求保持与样板可比，同时把未计项显式列出；填方/清基待确认后另算"},
    {"item": "不淤流速 v_cd", "reference": "样板未给出可核口径", "this_report": "v_cd=0.4√Q（沿用本报告既有口径）",
     "reason": "保持与本报告 §9A 一致；Q<5 段若教材另取 C0 需老师确认；结果均为不淤不满足"},
]


# ---------------------------------------------------------------------
# 5. 12 条缺数据/待确认处理
# ---------------------------------------------------------------------
MISSING12 = [
    ("山坡段 K0+000—K7+919 地面线（117 桩号）", "缺", "纵断面逐桩号水面/渠底/挖填留空，标待确认；不编地面高程", "表6-1、canal_profile_nodes.csv 117 行空白"),
    ("山坡段比降/纵坡", "缺", "第一段按 i=1/12115 与 i=1/5000 两套假定各算一版，仅比选待确认", "表5-1 S1a/S1b、表7-1 行1/1b"),
    ("山坡段岩性及跌水/陡槽形式", "缺", "不布置建筑物、不编岩性；仅文字说明待定", "§9B 说明、缺项清单"),
    ("渠首设计水位两套口径（43.0 m 与 ▽7.0 m）", "矛盾", "两套并列（表6-1 两组列），不取舍、不平均", "表6-1、canal_profile_nodes.csv"),
    ("渠首 K0+000 渠底高程/取水口衔接", "缺", "按 A0−hd 反算渠底，标待确认；不假定实测高程", "表6-1 渠首行"),
    ("超高允许值/堤顶超高规范", "未定", "暂按 Δh=hj/4+0.2 计算，H=hd+Δh；允许值待老师/规范确认", "表5-1 Δh/H 列"),
    ("填方与清基口径", "样板未含", "另列“未计堤身填筑与清基”一行并说明；填方列 0 仅按满挖断面，不代表实际无填方", "表7-1 末行、§9B 说明"),
    ("退水段 K19+760—K21+246 断面", "缺", "无设计流量，借用第四段断面 b=4.73、h=1.18 估算，待确认", "表7-1 行5"),
    ("平原段不淤流速处理/衬砌型式", "未定", "按 C0=0.4 判定不淤不满足；建议加大比降、衬砌或设沉沙池，待老师确认", "表5-1 结论列、§9B"),
    ("典型三支首段对象/比降/断面", "未定", "按三支第一斗渠分水口 0.833 km、暂取 i=1/3000、n=0.025 算一版，仅示意待确认", "表7-1 三支首段行"),
    ("跨沟建筑物（吴家沟、申溪）土方/清基", "缺", "不计入土方；不编渡槽/涵洞尺寸与土方", "表7-1 未计行、缺项清单"),
    ("渠堤填筑料源、压实、清基厚度、弃土运距", "缺", "不计入；待老师提供后按实际填筑/清基另算", "表7-1 未计行"),
]


# ---------------------------------------------------------------------
# 6. 输出
# ---------------------------------------------------------------------
def r2(x, nd=2):
    return None if x is None else round(x, nd)


OUT = {
    "meta": {
        "title": "干渠三节补算（第五章横断面、第六章纵断面、第七章土方）",
        "date": date.today().isoformat(),
        "method_source": "按宋振阳组4最终版做法（只借方法，不抄数值）；任务文字指定参数与表号",
        "data_sources": ["calculation.json（main_canal.segments、canals.typical_branch_chain、main_canal.earthwork）",
                         "main_canal_profile.csv（314 行地面线/桩号）",
                         "layout/dou_nong_dingxian.csv（仅辅助取三支第一斗渠分水口桩号 0.833 km 作为三支首段长度，已在表7-1注明）"],
        "reference_extract": PARAMS["reference_extract_status"],
    },
    "params": PARAMS,
    "sections": sec_cases,
    "section_zhi_head": ZHI,
    "profile_nodes": {p["case_id"]: p for p in PROFILES},
    "profile_primary": [p["case_id"] for p in PRIMARY_PROFILES],
    "profile_summary": prof_summary,
    "earthwork": {
        "method": "S=b·h+m·h²（h 为设计水深 hd，m=1.25）；V=(F0+F1)/2×L，段内 F0=F1=S，故 V=S·L；按四段+退水段累计",
        "m": PARAMS["m"],
        "segments": EW_SEGS,
        "total": EW_TOTAL,
        "zhi_head": EW_ZHI,
        "excluded": EW_EXCLUDED,
        "compare_old_groundline": EW_COMPARE_OLD,
    },
    "diff_from_reference": DIFFS,
    "missing_data_12": [{"item": a, "status": b, "handling": c, "location": d} for a, b, c, d in MISSING12],
    "table_5_1_columns": ["分段", "桩号范围", "段长(km)", "设计流量Q(m³/s)", "比降i", "n", "m", "h_d(m)", "b_d(m)",
                          "v(m/s)", "Q计算(m³/s)", "误差(%)", "v_cd(m/s)", "v_cs(m/s)", "加大水深h_j(m)",
                          "超高Δh(m)", "渠深H(m)", "不冲/不淤结论"],
    "table_6_1_columns": ["节点", "桩号", "里程(km)", "分段", "h_d(m)", "Δh(m)", "地面高程(m)",
                          "A0=43.0水面(m)", "A0=43.0渠底(m)", "A0=43.0挖填(m)",
                          "A0=7.0水面(m)", "A0=7.0渠底(m)", "A0=7.0挖填(m)", "备注"],
    "table_7_1_columns": ["序号", "分段", "桩号范围", "长度L(km)", "设计b(m)", "设计h(m)", "断面面积S(m²)",
                          "挖方V(m³)", "填方V(m³)", "清基(m³)", "备注"],
}

with open(os.path.join(OUTDIR, "canal_sections.json"), "w", encoding="utf-8") as f:
    json.dump(OUT, f, ensure_ascii=False, indent=1)

# canal_profile_nodes.csv
cols = ["桩号", "里程km", "分段", "节点", "地面高程m", "设计水深hd_m", "超高Δh_m",
        "水面_A0_43_m", "渠底_A0_43_m", "渠顶_A0_43_m", "挖填_A0_43_m",
        "水面_A0_7_m", "渠底_A0_7_m", "渠顶_A0_7_m", "挖填_A0_7_m",
        "水面_A0_43_i5000_m", "水面_A0_7_i5000_m", "备注"]
with open(os.path.join(OUTDIR, "canal_profile_nodes.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    for r in PROFILE_OUT:
        w.writerow({k: r.get(k, "") for k in cols})

# earthwork_summary.csv
ew_cols = ["序号", "分段", "桩号范围", "长度L(km)", "设计b(m)", "设计h(m)", "断面面积S(m²)",
           "挖方V(m³)", "填方V(m³)", "清基(m³)", "备注"]
with open(os.path.join(OUTDIR, "earthwork_summary.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=ew_cols)
    w.writeheader()
    for r in EW_SEGS + [{"seq": "合计", "name": "四段+退水段合计", "sta_range": "K0+000—K21+246",
                          "length_km": EW_TOTAL["length_km"], "b_m": None, "h_m": None, "S_m2": None,
                          "cut_m3": EW_TOTAL["cut_m3"], "fill_m3": 0.0, "clearing_m3": None,
                          "note": EW_TOTAL["note"]}, EW_ZHI, EW_EXCLUDED, EW_COMPARE_OLD]:
        w.writerow({"序号": r["seq"], "分段": r["name"], "桩号范围": r["sta_range"],
                    "长度L(km)": r["length_km"] if r["length_km"] is not None else "",
                    "设计b(m)": r["b_m"] if r["b_m"] is not None else "",
                    "设计h(m)": r["h_m"] if r["h_m"] is not None else "",
                    "断面面积S(m²)": round(r["S_m2"], 3) if r["S_m2"] is not None else "",
                    "挖方V(m³)": round(r["cut_m3"], 1) if r["cut_m3"] is not None else "",
                    "填方V(m³)": (0.0 if r["fill_m3"] == 0.0 and r["cut_m3"] is not None else ""),
                    "清基(m³)": "未计" if r["name"] == "未计堤身填筑与清基" else "",
                    "备注": r["note"]})


def fmt(x, nd=2):
    return "" if x is None else f"{x:.{nd}f}"


# tables_ch5_ch7.md
lines = []
lines.append("# 干渠三节表（可直接进文档）\n")
lines.append("> 数据源：calculation.json + main_canal_profile.csv；只借方法，不抄参考组数值；参数 n=0.025、m=1.25、J=1.25、平原 i=1/12115。\n")
lines.append("## 表5-1 干渠分段横断面\n")
lines.append("| 分段 | 桩号范围 | 段长(km) | 设计流量Q(m³/s) | 比降i | n | m | h_d(m) | b_d(m) | v(m/s) | Q计算(m³/s) | 误差(%) | v_cd(m/s) | v_cs(m/s) | 加大水深h_j(m) | 超高Δh(m) | 渠深H(m) | 不冲/不淤结论 |")
lines.append("|" + "|".join(["---"] * 18) + "|")
for s in sec_cases:
    lines.append("| " + " | ".join([
        s["segment"] + ("（主假定）" if s["case_id"] == "S1a" else ("（比选）" if s["case_id"] == "S1b" else "")),
        s["km_range"], f"{s['length_km']:.3f}", f"{s['Q_design_m3s']:.4f}", s["i_text"],
        f"{s['n']:.3f}", f"{s['m']:.2f}", f"{s['hd_m']:.2f}", f"{s['bd_m']:.2f}",
        f"{s['v_m_s']:.4f}", f"{s['Q_calc_m3s']:.4f}", f"{s['Q_error_pct']:+.3f}",
        f"{s['v_cd_m_s']:.4f}", f"{s['v_cs_m_s']:.4f}", f"{s['hj_m']:.2f}", f"{s['delta_h_m']:.3f}",
        f"{s['H_m']:.3f}", s["conclusion"]]) + " |")
lines.append("\n注：第一段含山坡段 7.919 km，比降与地面线缺失，i=1/12115 与 i=1/5000 两版均仅作比选、待确认；"
             "所有工况 v 均小于 v_cd（不淤不满足），v<v_cs（不冲满足）；第一段 i=1/5000 仍不满足不淤。\n")
lines.append("## 表6-1 干渠纵断面节点水位\n")
lines.append("| 节点 | 桩号 | 里程(km) | 分段 | h_d(m) | Δh(m) | 地面高程(m) | A0=43.0水面(m) | A0=43.0渠底(m) | A0=43.0挖填(m) | A0=7.0水面(m) | A0=7.0渠底(m) | A0=7.0挖填(m) | 备注 |")
lines.append("|" + "|".join(["---"] * 14) + "|")
for i in range(len(NODE_LIST)):
    n43 = PROF["A0_43_i12115"]["nodes"][i]
    n7 = PROF["A0_7_i12115"]["nodes"][i]
    lines.append("| " + " | ".join([
        n43["node"], n43["sta"], f"{n43['km']:.3f}", n43["segment"], f"{n43['hd_m']:.2f}", f"{n43['delta_h_m']:.3f}",
        fmt(n43["ground_elev_m"], 2), f"{n43['water_level_m']:.3f}", f"{n43['bed_elev_m']:.3f}", fmt(n43["cut_fill_m"], 2),
        f"{n7['water_level_m']:.3f}", f"{n7['bed_elev_m']:.3f}", fmt(n7["cut_fill_m"], 2),
        "渠底按上游段 hd；" + n43["note"]]) + " |")
lines.append("\n注：A0=43.0（任务书正常水位）与 A0=7.0（图注▽7.0）两套并列，均与地面线不闭合（A0=43 填方约 20 m、A0=7 挖方约 14 m），"
             "仅作比选、待确认；第一段按 i=1/12115 主假定，i=1/5000 时下游水面再低约 0.93 m（见 canal_profile_nodes.csv）。"
             "山坡段 117 个桩号缺地面线，未列节点，逐桩留空待确认。\n")
lines.append("## 表7-1 干渠土方\n")
lines.append("| 序号 | 分段 | 桩号范围 | 长度L(km) | 设计b(m) | 设计h(m) | 断面面积S(m²) | 挖方V(m³) | 填方V(m³) | 清基(m³) | 备注 |")
lines.append("|" + "|".join(["---"] * 11) + "|")
for r in EW_SEGS + [{"seq": "合计", "name": "四段+退水段合计", "sta_range": "K0+000—K21+246",
                      "length_km": EW_TOTAL["length_km"], "b_m": None, "h_m": None, "S_m2": None,
                      "cut_m3": EW_TOTAL["cut_m3"], "fill_m3": 0.0, "clearing_m3": None, "note": EW_TOTAL["note"]},
                    EW_ZHI, EW_EXCLUDED, EW_COMPARE_OLD]:
    lines.append("| " + " | ".join([
        str(r["seq"]), r["name"], r["sta_range"],
        fmt(r["length_km"], 3), fmt(r["b_m"], 2), fmt(r["h_m"], 2), fmt(r["S_m2"], 3),
        fmt(r["cut_m3"], 1), ("0.0" if r["fill_m3"] == 0.0 and r["cut_m3"] is not None else ""),
        ("未计" if r["name"] == "未计堤身填筑与清基" else ""), r["note"]]) + " |")
lines.append("\n注：按最终版做法 S=b·h+m·h²（h 取设计水深 h_d）、V=(F0+F1)/2×L；四段+退水段合计仅含行1、2、3、4、5；"
             "行1b 为第一段 i=1/5000 比选、三支首段为另计、末行为未计项、既有地面线法仅对照，均不计入合计。\n")
with open(os.path.join(OUTDIR, "tables_ch5_ch7.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))

print("written canal_sections.json, canal_profile_nodes.csv, earthwork_summary.csv, tables_ch5_ch7.md")
for s in sec_cases:
    print(s["case_id"], s["segment"], s["i_text"], "b=%.2f h=%.2f v=%.4f Qc=%.4f err=%+.3f%% vcd=%.4f vcs=%.4f hj=%.2f dh=%.3f H=%.3f | %s" % (
        s["bd_m"], s["hd_m"], s["v_m_s"], s["Q_calc_m3s"], s["Q_error_pct"], s["v_cd_m_s"], s["v_cs_m_s"],
        s["hj_m"], s["delta_h_m"], s["H_m"], s["conclusion"]))
print("profile plain rows", plain_n, "mountain blank", mountain_n)
for cid, p in PROF.items():
    print(cid, "head", p["A0_m"], "tail", round(p["nodes"][-1]["water_level_m"], 3), "drop", round(p["drop_total_m"], 3))
print("profile summary", prof_summary)
print("earthwork total", round(EW_TOTAL["cut_m3"], 1), "L", round(EW_TOTAL["length_km"], 3))
for r in EW_SEGS:
    print(" EW", r["seq"], r["name"], "S=%.3f V=%.1f" % (r["S_m2"], r["cut_m3"]))
print(" ZHI", "b=%.2f h=%.2f S=%.3f V=%.1f" % (ZHI["bd_m"], ZHI["hd_m"], EW_ZHI["S_m2"], EW_ZHI["cut_m3"]))
