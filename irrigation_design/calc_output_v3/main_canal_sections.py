"""干渠三节补算（返工版：山坡段设 4 级跌水；平原段维持 i=1/12115）。

重算口径（2026-12-21 返工）：
  1. 渠首 A0=43.0 m（任务书取水枢纽正常水位），不再用 ▽7.0 作为水面；
  2. 山坡段 K0+000—K7+919：4 级均分跌水，总跌差 43.0−22.0=21.0 m，每级 5.25 m，
     跌水位置 K1+980、K3+960、K5+940、K7+919；两级跌水之间渠段比降主选 1/3000
     （建议范围 1/2000~1/5000，另列两档敏感）；
  3. 平原段 K7+919—K21+246：起点 22.0 m、渠尾 20.9 m、i=1/12115；
  4. 横断面：平原进口段沿用既有 b=8.5、h=1.80；第二至四段沿用已算 b/h/v/Δh/H；
     山坡段按跌水渠道单列（i=1/3000 主选，1/2000、1/5000 敏感）；
  5. 土方主值＝地面线平均断面法（平原 197 桩、m=1.25、挖填分列）；满挖断面法
     S=b·h+m·h²、V=S·L 另列一列作对照（满挖假定、非实际工程量）；山坡段留待确认。
数据源：calculation.json、main_canal_profile.csv；三支首段长度辅助取自 layout/dou_nong_dingxian.csv。
输出：canal_sections.json、canal_profile_nodes.csv、earthwork_summary.csv、tables_ch5_ch7.md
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
SEGMENTS = MC["segments"]
PLAIN_SECTION = MC["section_plain"]

PARAMS = {
    "A0_m": 43.0,
    "A0_note": "任务书取水枢纽正常水位 43.0 m；不再用图注▽7.0作为水面",
    "mountain_start_km": 0.0,
    "mountain_end_km": 7.919,
    "mountain_length_km": 7.919,
    "drop_total_m": 21.0,
    "drop_count": 4,
    "drop_each_m": 5.25,
    "drop_chainages": ["K1+980", "K3+960", "K5+940", "K7+919"],
    "drop_kms": [1.980, 3.960, 5.940, 7.919],
    "i_mountain_reach": 1.0 / 3000.0,
    "i_mountain_reach_text": "1/3000（主选）",
    "i_mountain_range_text": "1/2000~1/5000",
    "i_mountain_alt": [1.0 / 2000.0, 1.0 / 5000.0],
    "i_plain": 1.0 / 12115.0,
    "i_plain_text": "1/12115",
    "plain_start_km": 7.919,
    "plain_end_km": 21.246,
    "plain_start_wl_m": 22.0,
    "plain_end_wl_m": 20.9,
    "n": 0.025,
    "m": 1.25,
    "J": 1.25,
    "C0": 0.4,
    "v_cs_coef": 0.65,
    "ratio_target": 4.0,
    "freeboard_rule": "Δh = hj/4 + 0.2；H = hd + Δh",
    "h_j_rule": "同一 b、m、n、i 下，曼宁公式反求 Q=1.25·Q设 时的正常水深 hj",
    "v_cd_rule": "v_cd = 0.4·√Q（沿用本报告既有口径）",
    "v_cs_rule": "v_cs = 0.65·R^(1/3)",
    "mountain_slope_basis": "山区/丘陵跌水渠道两级跌水之间渠段常用比降约 1/2000~1/5000；本稿主选 1/3000（居中），"
                            "另列 1/2000、1/5000 两档敏感；实际比降待山坡段定线与地质资料确认",
    "b_h_rule": "先扫描 hd 检查 v_cd<v<v_cs 是否存在可行区间；本例各工况均无可行 hd，"
                "按常用宽深比 b/h=4.0（与既有平原段 8.5×1.80 的 4.72 同量级）选定 hd，再曼宁反求 bd；"
                "平原进口段沿用既有 b=8.5、h=1.80，不再重选",
    "reference_extract_status": "未找到共享目录/工作区中的 ref_final_extract（三个拆解文件均不存在）；"
                                "本表按任务文字与既有体例拟定列名，未抄任何参考组数值。",
}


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


def check_text(non_scour, non_silt):
    opts = "处理选项：衬砌 / 加陡比降 / 沉沙池（不选定）"
    if non_scour and non_silt:
        return "不冲满足、不淤满足；" + opts
    if non_scour and not non_silt:
        return "不冲满足（v<v_cs）；不淤不满足（v<v_cd）；" + opts
    if not non_scour and non_silt:
        return "不冲不满足（v>v_cs）；不淤满足；处理选项：衬砌 / 消能（不选定）"
    return "不冲不满足（v>v_cs）；不淤不满足（v<v_cd）；" + opts + "，并结合消能/加糙校核不冲"


def make_section(case_id, seg_name, km_range, Q, i, i_text, assumption, length_km,
                 fixed_bh=None, primary=False):
    if fixed_bh is not None:
        bd, hd = fixed_bh
        h_exact = None
        scan = None
        selection = f"沿用既有平原段断面 b={bd:.2f}、h={hd:.2f}（不重选）"
    else:
        scan = scan_feasible(Q, i)
        if scan["feasible_hd_count"] > 0:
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
    return {
        "case_id": case_id, "segment": seg_name, "km_range": km_range, "length_km": length_km,
        "assumption": assumption, "i": i, "i_text": i_text, "n": PARAMS["n"], "m": PARAMS["m"],
        "Q_design_m3s": Q, "Q_design_source": "该段渠首毛流量/既有平原段起点流量（见 calculation.json）",
        "hd_exact_m": h_exact, "hd_m": hd, "bd_exact_m": (solve_b(Q, hd, i) if fixed_bh is None else bd),
        "bd_m": bd, "b_over_h": bd / hd, "A_m2": A, "P_m": P, "R_m": R, "v_m_s": v,
        "Q_calc_m3s": Qc, "Q_error_pct": err, "Q_error_pass": abs(err) <= 5.0,
        "v_cd_m_s": v_cd, "v_cs_m_s": v_cs,
        "non_scour_pass": non_scour, "non_silt_pass": non_silt,
        "treatment_options": ["衬砌", "加陡比降", "沉沙池"],
        "check_text": check_text(non_scour, non_silt),
        "hj_exact_m": hj_exact, "hj_m": hj, "Q_enlarged_target_m3s": PARAMS["J"] * Q,
        "Q_enlarged_calc_m3s": Qj_calc,
        "Q_enlarged_error_pct": (Qj_calc - PARAMS["J"] * Q) / (PARAMS["J"] * Q) * 100.0,
        "delta_h_m": dh, "H_m": H,
        "hd_selection": selection, "feasible_scan": scan, "primary": primary,
    }


Q_SEG = {i + 1: SEGMENTS[i]["Q_gross"] for i in range(4)}
Q_PLAIN_INLET = PLAIN_SECTION["Q_design"]
sec_cases = [
    make_section("M_3000", "山坡段（跌水渠道）", "K0+000—K7+919", Q_SEG[1], PARAMS["i_mountain_reach"],
                 "1/3000", "山坡段按跌水渠道单列；两级跌水之间渠段比降主选 1/3000，总跌差 21.0 m/4 级；仅比选待确认",
                 7.919, primary=True),
    make_section("M_2000", "山坡段（跌水渠道）", "K0+000—K7+919", Q_SEG[1], 1.0 / 2000.0,
                 "1/2000", "山坡段敏感：两级跌水之间渠段比降 1/2000（范围上限），仅比选待确认", 7.919),
    make_section("M_5000", "山坡段（跌水渠道）", "K0+000—K7+919", Q_SEG[1], 1.0 / 5000.0,
                 "1/5000", "山坡段敏感：两级跌水之间渠段比降 1/5000（范围下限），仅比选待确认", 7.919),
    make_section("P1", "平原进口段", "K7+919—K9+881", Q_PLAIN_INLET, PARAMS["i_plain"],
                 "1/12115", "平原段 i=1/12115；沿用既有 b=8.5、h=1.80", 1.962,
                 fixed_bh=(8.5, 1.80), primary=True),
    make_section("S2", "一支—二支", "K9+881—K13+127", Q_SEG[2], PARAMS["i_plain"],
                 "1/12115", "平原段 i=1/12115；沿用已算 b/h/v/Δh/H", 3.246, primary=True),
    make_section("S3", "二支—三支", "K13+127—K16+526", Q_SEG[3], PARAMS["i_plain"],
                 "1/12115", "平原段 i=1/12115；沿用已算 b/h/v/Δh/H", 3.399, primary=True),
    make_section("S4", "三支—四支", "K16+526—K19+760", Q_SEG[4], PARAMS["i_plain"],
                 "1/12115", "平原段 i=1/12115；沿用已算 b/h/v/Δh/H", 3.234, primary=True),
]
SEC = {s["case_id"]: s for s in sec_cases}

# 典型三支首段（仍单列；长度取自 layout/dou_nong_dingxian.csv 第一斗渠分水口）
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
                   "1/3000", "典型支渠首段：长度取三支第一斗渠分水口；比降未定暂取 1/3000，仅示意待确认",
                   L_ZHI_HEAD)


# ---------------------------------------------------------------------
# 2. 山坡段 4 级跌水
# ---------------------------------------------------------------------
def build_drops():
    kms = [0.0] + PARAMS["drop_kms"]
    types = ["跌水", "陡槽", "跌水", "陡槽"]
    energy = {
        "跌水": "进口设控制堰/闸，下游设消力池+海漫；池深、池长按单宽流量与跌差计算，池后防冲",
        "陡槽": "槽身加糙/设消能坎，末端消力池+海漫；边墙加高，注意防空蚀与下游淘刷",
    }
    type_basis = ("按单级跌差约 4.59 m、地形/岩性未知初拟：跌水适用于落差集中、地基较好；"
                  "陡槽适用于需沿坡消能；最终型式待地质与水力计算确认")
    drops = []
    for idx in range(4):
        a, b = kms[idx], kms[idx + 1]
        L = b - a
        reach_fall = L * 1000.0 * PARAMS["i_mountain_reach"]
        struct_drop = PARAMS["drop_each_m"] - reach_fall
        down_wl = PARAMS["A0_m"] - PARAMS["drop_each_m"] * (idx + 1)
        up_wl = down_wl + struct_drop
        rf2000 = L * 1000.0 * (1.0 / 2000.0)
        rf5000 = L * 1000.0 * (1.0 / 5000.0)
        drops.append({
            "index": idx + 1, "sta": PARAMS["drop_chainages"][idx], "km": b,
            "reach_from_km": a, "reach_length_km": round(L, 3),
            "reach_slope_text": PARAMS["i_mountain_reach_text"],
            "reach_fall_m": round(reach_fall, 4),
            "upstream_wl_m": round(up_wl, 4), "downstream_wl_m": round(down_wl, 4),
            "step_drop_m": PARAMS["drop_each_m"], "structure_drop_m": round(struct_drop, 4),
            "type": types[idx], "type_basis": type_basis, "energy_dissipation": energy[types[idx]],
            "reach_fall_2000_m": round(rf2000, 4), "structure_drop_2000_m": round(PARAMS["drop_each_m"] - rf2000, 4),
            "upstream_wl_2000_m": round(down_wl + PARAMS["drop_each_m"] - rf2000, 4),
            "reach_fall_5000_m": round(rf5000, 4), "structure_drop_5000_m": round(PARAMS["drop_each_m"] - rf5000, 4),
            "upstream_wl_5000_m": round(down_wl + PARAMS["drop_each_m"] - rf5000, 4),
        })
    return drops


DROPS = build_drops()
DROP_BY_STA = {d["sta"]: d for d in DROPS}


# ---------------------------------------------------------------------
# 3. 纵断面节点与逐桩号
# ---------------------------------------------------------------------
def plain_wl(km):
    return PARAMS["plain_start_wl_m"] - (km - PARAMS["plain_start_km"]) * 1000.0 * PARAMS["i_plain"]


PLAIN_TAIL_CALC = plain_wl(PARAMS["plain_end_km"])
PLAIN_CLOSURE_ERR = PLAIN_TAIL_CALC - PARAMS["plain_end_wl_m"]

GROUND_BY_STA = {r["桩号"]: (float(r["地面高程m"]) if r["地面高程m"].strip() else None) for r in PROFILE}

NODE_ROWS = []


def add_node(name, sta, km, ntype, up_wl, down_wl, step_drop, struct_drop, reach_slope,
             hd_up, hd_down, dh_up, dh_down, ground, note, drop=None):
    up_bed = up_wl - hd_up
    down_bed = down_wl - hd_down
    bank = down_wl + dh_down
    cutfill = (ground - down_bed) if ground is not None else None
    NODE_ROWS.append({
        "node": name, "sta": sta, "km": km, "type": ntype,
        "upstream_wl_m": round(up_wl, 4), "downstream_wl_m": round(down_wl, 4),
        "step_drop_m": round(step_drop, 4), "structure_drop_m": round(struct_drop, 4),
        "reach_slope": reach_slope,
        "hd_upstream_m": hd_up, "hd_downstream_m": hd_down,
        "delta_h_upstream_m": dh_up, "delta_h_downstream_m": dh_down,
        "upstream_bed_m": round(up_bed, 4), "downstream_bed_m": round(down_bed, 4),
        "downstream_bank_m": round(bank, 4),
        "ground_elev_m": ground, "cut_fill_m": (None if cutfill is None else round(cutfill, 4)),
        "cut_fill_type": (None if cutfill is None else ("挖" if cutfill >= 0 else "填")),
        "drop": drop, "note": note,
    })


M = SEC["M_3000"]
P1 = SEC["P1"]
S2, S3, S4 = SEC["S2"], SEC["S3"], SEC["S4"]

# 1 渠首
add_node("渠首", "K0+000", 0.0, "渠首", PARAMS["A0_m"], PARAMS["A0_m"], 0.0, 0.0, "—",
         M["hd_m"], M["hd_m"], M["delta_h_m"], M["delta_h_m"], None,
         "A0=43.0 m（任务书取水枢纽正常水位）；山坡段地面线缺失，挖填留空待确认")
# 2-5 跌水1-4
for d in DROPS:
    if d["index"] < 4:
        add_node(f"跌水{d['index']}（{d['type']}）", d["sta"], d["km"], f"跌水（{d['type']}）",
                 d["upstream_wl_m"], d["downstream_wl_m"], d["step_drop_m"], d["structure_drop_m"],
                 d["reach_slope_text"], M["hd_m"], M["hd_m"], M["delta_h_m"], M["delta_h_m"], None,
                 f"级跌差5.25 m = 段内水面降落{d['reach_fall_m']:.3f} + 结构跌差{d['structure_drop_m']:.3f}；"
                 f"{d['energy_dissipation']}；地面线缺失，挖填留空待确认", d)
    else:
        add_node(f"跌水4（{d['type']}）/平原起点", d["sta"], d["km"], f"跌水（{d['type']}）/平原起点",
                 d["upstream_wl_m"], d["downstream_wl_m"], d["step_drop_m"], d["structure_drop_m"],
                 d["reach_slope_text"], M["hd_m"], P1["hd_m"], M["delta_h_m"], P1["delta_h_m"],
                 GROUND_BY_STA.get("K7+919"),
                 f"级跌差5.25 m = 段内水面降落{d['reach_fall_m']:.3f} + 结构跌差{d['structure_drop_m']:.3f}；"
                 f"{d['energy_dissipation']}；下游接平原进口段 hd=1.80 m", d)

# 6-9 支渠分水口
branch_nodes = [
    ("一支分水口", "K9+881", 9.881, P1, S2, "上游平原进口段 hd=1.80；下游第二段 hd=1.74"),
    ("二支分水口", "K13+127", 13.127, S2, S3, "上游第二段 hd=1.74；下游第三段 hd=1.50"),
    ("三支分水口", "K16+526", 16.526, S3, S4, "上游第三段 hd=1.50；下游第四段 hd=1.18"),
    ("四支分水口", "K19+760", 19.760, S4, S4, "上游第四段 hd=1.18；其后退水段借用第四段断面"),
]
for name, sta, km, sup, sdown, note in branch_nodes:
    wl = plain_wl(km)
    add_node(name, sta, km, "分水口", wl, wl, 0.0, 0.0, PARAMS["i_plain_text"],
             sup["hd_m"], sdown["hd_m"], sup["delta_h_m"], sdown["delta_h_m"],
             GROUND_BY_STA.get(sta), note)
# 10 渠尾
wl_tail = plain_wl(PARAMS["plain_end_km"])
add_node("渠尾", "K21+246", 21.246, "渠尾", wl_tail, wl_tail, 0.0, 0.0, PARAMS["i_plain_text"],
         S4["hd_m"], S4["hd_m"], S4["delta_h_m"], S4["delta_h_m"],
         GROUND_BY_STA.get("K21+246"), "干渠末端；退水段借用第四段断面")

NODE_BY_STA = {n["sta"]: n for n in NODE_ROWS}

# 逐桩号：314 行（山坡 117 留空、平原 197 计算）+ 3 个跌水节点（K1+980/K3+960/K5+940）= 317 行
CSV_COLS = ["桩号", "里程km", "行类型", "分段", "节点", "上游水位m", "下游水位m", "级跌差m", "结构跌差m",
            "上游hd_m", "下游hd_m", "上游Δh_m", "下游Δh_m", "上游渠底m", "下游渠底m", "下游渠顶m",
            "地面高程m", "挖填高度m", "备注"]
CSV_ROWS = []
for r in PROFILE:
    sta = r["桩号"]
    km = float(r["里程km"])
    seg_label = r["分段"]
    ground = float(r["地面高程m"]) if r["地面高程m"].strip() else None
    out = {c: "" for c in CSV_COLS}
    out["桩号"], out["里程km"], out["分段"] = sta, km, seg_label
    if ground is None:
        if sta == "K0+000":
            nd = NODE_BY_STA["K0+000"]
            out.update({
                "行类型": "节点（渠首）", "节点": "渠首",
                "上游水位m": nd["upstream_wl_m"], "下游水位m": nd["downstream_wl_m"],
                "级跌差m": 0.0, "结构跌差m": 0.0,
                "上游hd_m": nd["hd_upstream_m"], "下游hd_m": nd["hd_downstream_m"],
                "上游Δh_m": nd["delta_h_upstream_m"], "下游Δh_m": nd["delta_h_downstream_m"],
                "上游渠底m": nd["upstream_bed_m"], "下游渠底m": nd["downstream_bed_m"],
                "下游渠顶m": nd["downstream_bank_m"],
                "地面高程m": "", "挖填高度m": "",
                "备注": "渠首节点；山坡段地面线缺失，挖填留空待确认",
            })
        else:
            out.update({
                "行类型": "逐桩号",
                "备注": "山坡段 K0+000—K7+919：地面线缺失，117 桩号留空待确认，不编",
            })
        CSV_ROWS.append(out)
        continue
    # 平原行
    if sta == "K7+919":
        nd = NODE_BY_STA["K7+919"]
        out.update({
            "行类型": "节点（跌水4/平原起点）", "节点": nd["node"],
            "上游水位m": nd["upstream_wl_m"], "下游水位m": nd["downstream_wl_m"],
            "级跌差m": nd["step_drop_m"], "结构跌差m": nd["structure_drop_m"],
            "上游hd_m": nd["hd_upstream_m"], "下游hd_m": nd["hd_downstream_m"],
            "上游Δh_m": nd["delta_h_upstream_m"], "下游Δh_m": nd["delta_h_downstream_m"],
            "上游渠底m": nd["upstream_bed_m"], "下游渠底m": nd["downstream_bed_m"],
            "下游渠顶m": nd["downstream_bank_m"],
            "地面高程m": ground, "挖填高度m": round(ground - nd["downstream_bed_m"], 4),
            "备注": nd["note"],
        })
        CSV_ROWS.append(out)
        continue
    if km <= 9.881:
        sec = P1
    elif km <= 13.127:
        sec = S2
    elif km <= 16.526:
        sec = S3
    else:
        sec = S4
    wl = plain_wl(km)
    bed = wl - sec["hd_m"]
    bank = wl + sec["delta_h_m"]
    cf = ground - bed
    nd = NODE_BY_STA.get(sta)
    out.update({
        "行类型": ("节点" if nd else "逐桩号"), "节点": (nd["node"] if nd else ""),
        "上游水位m": round(wl, 4), "下游水位m": round(wl, 4), "级跌差m": 0.0, "结构跌差m": 0.0,
        "上游hd_m": sec["hd_m"], "下游hd_m": sec["hd_m"],
        "上游Δh_m": sec["delta_h_m"], "下游Δh_m": sec["delta_h_m"],
        "上游渠底m": round(bed, 4), "下游渠底m": round(bed, 4), "下游渠顶m": round(bank, 4),
        "地面高程m": ground, "挖填高度m": round(cf, 4),
        "备注": (nd["note"] if nd else ""),
    })
    CSV_ROWS.append(out)

# 插入 3 个未在 314 桩号中的跌水节点行（K1+980/K3+960/K5+940）
for d in DROPS[:3]:
    nd = NODE_BY_STA[d["sta"]]
    row = {c: "" for c in CSV_COLS}
    row.update({
        "桩号": d["sta"], "里程km": d["km"], "行类型": "节点（跌水）", "分段": "山坡段 K0+000—K7+919",
        "节点": nd["node"], "上游水位m": nd["upstream_wl_m"], "下游水位m": nd["downstream_wl_m"],
        "级跌差m": nd["step_drop_m"], "结构跌差m": nd["structure_drop_m"],
        "上游hd_m": nd["hd_upstream_m"], "下游hd_m": nd["hd_downstream_m"],
        "上游Δh_m": nd["delta_h_upstream_m"], "下游Δh_m": nd["delta_h_downstream_m"],
        "上游渠底m": nd["upstream_bed_m"], "下游渠底m": nd["downstream_bed_m"],
        "下游渠顶m": nd["downstream_bank_m"], "地面高程m": "", "挖填高度m": "",
        "备注": nd["note"],
    })
    CSV_ROWS.append(row)

CSV_ROWS.sort(key=lambda x: (float(x["里程km"]), 0 if "节点" in x["行类型"] else 1))
mountain_rows_csv = [r for r in CSV_ROWS if str(r["分段"]).startswith("山坡段")]
plain_rows_csv = [r for r in CSV_ROWS if str(r["分段"]).startswith("平原段")]
mountain_base_rows = [r for r in PROFILE if not r["地面高程m"].strip()]
mountain_blank_cutfill = sum(1 for r in mountain_base_rows if True)  # 117 个山坡段桩号挖填全部留空
mountain_base_all_blank = sum(1 for r in CSV_ROWS if r["桩号"] in {x["桩号"] for x in mountain_base_rows}
                              and r["桩号"] != "K0+000" and r["上游水位m"] == "" and r["下游水位m"] == "")

# 纵断面汇总
plain_ground_rows = [r for r in CSV_ROWS if r["地面高程m"] != "" and r["挖填高度m"] != ""]
cut_rows = [r for r in plain_ground_rows if float(r["挖填高度m"]) >= 0]
fill_rows = [r for r in plain_ground_rows if float(r["挖填高度m"]) < 0]
PROFILE_SUMMARY = {
    "total_rows": len(CSV_ROWS),
    "chainage_rows_original": len(PROFILE),
    "extra_drop_rows": 3,
    "node_rows": len(NODE_ROWS),
    "mountain_rows": len(mountain_base_rows),
    "mountain_rows_cutfill_blank": mountain_blank_cutfill,
    "mountain_base_rows_all_blank_except_K0": mountain_base_all_blank,
    "mountain_segment_rows_total": len(mountain_rows_csv),
    "extra_drop_node_rows_in_mountain": len(mountain_rows_csv) - len(mountain_base_rows),
    "plain_rows": len(plain_rows_csv),
    "plain_cut_rows": len(cut_rows),
    "plain_fill_rows": len(fill_rows),
    "plain_cutfill_min_m": min(float(r["挖填高度m"]) for r in plain_ground_rows),
    "plain_cutfill_max_m": max(float(r["挖填高度m"]) for r in plain_ground_rows),
    "plain_cutfill_sign_note": "挖填高度=地面−渠底；正=挖、负=填",
    "mountain_end_wl_m": PARAMS["A0_m"] - PARAMS["drop_each_m"] * PARAMS["drop_count"],
    "mountain_closure_error_m": PARAMS["A0_m"] - PARAMS["drop_each_m"] * PARAMS["drop_count"] - PARAMS["plain_start_wl_m"],
    "plain_tail_calc_m": round(PLAIN_TAIL_CALC, 4),
    "plain_tail_set_m": PARAMS["plain_end_wl_m"],
    "plain_closure_error_m": round(PLAIN_CLOSURE_ERR, 6),
    "drop_count": len(DROPS),
    "drop_total_m": sum(d["step_drop_m"] for d in DROPS),
    "drop_structure_total_m": round(sum(d["structure_drop_m"] for d in DROPS), 4),
    "drop_reach_fall_total_m": round(sum(d["reach_fall_m"] for d in DROPS), 4),
}


# ---------------------------------------------------------------------
# 4. 土方
# ---------------------------------------------------------------------
EW_SEGS_DEF = [
    (1, "平原进口段", "K7+919—K9+881", 7.919, 9.881, P1, "平原段 i=1/12115；地面线平均断面法"),
    (2, "一支—二支", "K9+881—K13+127", 9.881, 13.127, S2, "平原段 i=1/12115；地面线平均断面法"),
    (3, "二支—三支", "K13+127—K16+526", 13.127, 16.526, S3, "平原段 i=1/12115；地面线平均断面法"),
    (4, "三支—四支", "K16+526—K19+760", 16.526, 19.760, S4, "平原段 i=1/12115；地面线平均断面法"),
    (5, "四支—渠尾（退水段）", "K19+760—K21+246", 19.760, 21.246, S4, "退水段无设计流量，借用第四段断面；地面线平均断面法"),
]

EW_SEGS = []
for seq, name, sta_range, a, b, sec, note in EW_SEGS_DEF:
    rs = [r for r in PROFILE if r["地面高程m"].strip() and a - 1e-9 <= float(r["里程km"]) <= b + 1e-9]
    pts = []
    for r in rs:
        km = float(r["里程km"])
        g = float(r["地面高程m"])
        wl = plain_wl(km)
        bed = wl - sec["hd_m"]
        d = g - bed
        Ac = (sec["bd_m"] + PARAMS["m"] * d) * d if d >= 0 else 0.0
        Af = (sec["bd_m"] + PARAMS["m"] * (-d)) * (-d) if d < 0 else 0.0
        pts.append((km, Ac, Af, d))
    cut = fill = 0.0
    for p0, p1 in zip(pts, pts[1:]):
        L = (p1[0] - p0[0]) * 1000.0
        cut += 0.5 * (p0[1] + p1[1]) * L
        fill += 0.5 * (p0[2] + p1[2]) * L
    S_full = sec["bd_m"] * sec["hd_m"] + PARAMS["m"] * sec["hd_m"] ** 2
    V_full = S_full * (b - a) * 1000.0
    mc = max(max(p[3] for p in pts), 0.0)
    mf = max(max((-p[3] for p in pts), default=0.0), 0.0)
    if mc <= 0:
        mc = 0.0
    if mf <= 0:
        mf = 0.0
    EW_SEGS.append({
        "seq": seq, "name": name, "sta_range": sta_range, "length_km": round(b - a, 3),
        "b_m": sec["bd_m"], "h_m": sec["hd_m"], "S_full_m2": round(S_full, 4),
        "cut_m3": round(cut, 2), "fill_m3": round(fill, 2), "full_cut_m3": round(V_full, 2),
        "max_cut_depth_m": round(mc, 4),
        "max_fill_depth_m": round(mf, 4),
        "n_chainage_rows": len(rs), "include_in_total": True, "note": note,
    })

EW_TOTAL = {
    "length_km": round(sum(r["length_km"] for r in EW_SEGS), 3),
    "cut_m3": round(sum(r["cut_m3"] for r in EW_SEGS), 2),
    "fill_m3": round(sum(r["fill_m3"] for r in EW_SEGS), 2),
    "full_cut_m3": round(sum(r["full_cut_m3"] for r in EW_SEGS), 2),
    "note": "平原四段+退水段（197 个桩号，K7+919—K21+246）；主值=地面线平均断面法，满挖对照仅作比较",
}
EW_MOUNTAIN = {
    "seq": "—", "name": "山坡段（含4级跌水）", "sta_range": "K0+000—K7+919", "length_km": 7.919,
    "b_m": M["bd_m"], "h_m": M["hd_m"], "S_full_m2": None, "cut_m3": None, "fill_m3": None,
    "full_cut_m3": None, "max_cut_depth_m": None, "max_fill_depth_m": None, "include_in_total": False,
    "note": "山坡段地面线/岩性缺失，土方（含4级跌水建筑物）留待确认，不编；不计入平原合计",
}
EW_ZHI = {
    "seq": "Z1", "name": "三支首段（典型支渠）", "sta_range": "K0+000—K0+833", "length_km": L_ZHI_HEAD,
    "b_m": ZHI["bd_m"], "h_m": ZHI["hd_m"], "S_full_m2": round(ZHI["bd_m"] * ZHI["hd_m"] + PARAMS["m"] * ZHI["hd_m"] ** 2, 4),
    "cut_m3": None, "fill_m3": None,
    "full_cut_m3": round((ZHI["bd_m"] * ZHI["hd_m"] + PARAMS["m"] * ZHI["hd_m"] ** 2) * L_ZHI_HEAD * 1000.0, 2),
    "max_cut_depth_m": None, "max_fill_depth_m": None, "include_in_total": False,
    "note": "单列，不计入干渠合计；无地面线，暂按满挖断面估算（非实际工程量），三支比降/断面待确认",
}
EW_EXCLUDED = {
    "seq": "—", "name": "未计堤身填筑与清基", "sta_range": "—", "length_km": None,
    "b_m": None, "h_m": None, "S_full_m2": None, "cut_m3": None, "fill_m3": None, "full_cut_m3": None,
    "max_cut_depth_m": None, "max_fill_depth_m": None, "include_in_total": False,
    "note": "按最终版口径未计：堤身填筑、清基、堤顶超高部分、跨沟建筑物（吴家沟、申溪）均未计入；填方仅按地面线低于渠底的坑槽回填计，不等于堤身填筑",
}
EW_OLD = {
    "seq": "对照", "name": "既有 §9A 地面线法（旧，b=8.5 全段）", "sta_range": "K7+919—K21+246", "length_km": 13.327,
    "b_m": 8.5, "h_m": 1.80, "S_full_m2": None,
    "cut_m3": round(MC["earthwork"]["total"]["cut_m3"], 2), "fill_m3": 0.0, "full_cut_m3": None,
    "max_cut_depth_m": MC["earthwork"]["total"]["cut_depth_max_m"], "max_fill_depth_m": 0.0,
    "include_in_total": False,
    "note": "旧法：全平原统一 b=8.5、旧渠底；本次主值按分段 b（8.5/6.98/5.98/4.73），故挖方由 6.99 万降至约 2.18 万 m³；仅对照",
}


# ---------------------------------------------------------------------
# 5. 差异、缺数据、表格
# ---------------------------------------------------------------------
DIFFS = [
    {"item": "山坡段纵坡处理", "reference": "样板未设跌水，按 i=0.00015 平摊（与 21 m 落差矛盾）",
     "this_report": "4 级跌水，每级 5.25 m，总跌差 21.0 m（43.0→22.0）；两级跌水之间渠段比降主选 1/3000（1/2000~1/5000）",
     "reason": "山坡段 7.919 km 天然落差约 21 m，平摊比降约 1/377；不设跌水会与平原 22.0 m 水位不闭合，故按跌水渠道分级消能"},
    {"item": "平原段比降 i", "reference": "0.00015（约 1/6667）", "this_report": "1/12115（≈0.00008253）",
     "reason": "平原段维持原定线 22.0→20.9 m、i=1/12115；不用样板 0.00015"},
    {"item": "糙率 n", "reference": "0.017（混凝土/衬砌）", "this_report": "0.025（干渠土渠，表4-26）",
     "reason": "本灌区干渠按土渠未衬砌；n 统一 0.025"},
    {"item": "加大系数 J", "reference": "1.20", "this_report": "1.25",
     "reason": "按任务/本报告统一取 J=1.25"},
    {"item": "渠首水位", "reference": "样板单一 A0", "this_report": "A0=43.0 m（任务书正常水位）；不再用▽7.0作水面",
     "reason": "▽7.0 与 43.0/地面线均不闭合；按老师口径只保留 43.0 m 作为渠首设计水位"},
    {"item": "土方口径", "reference": "样板满挖 S=b·h+m·h²、V=S·L", "this_report": "主值=地面线平均断面法（挖填分列）；满挖算法另列一列对照",
     "reason": "满挖假定高估实际工程量（平原 16.43 万 vs 地面线 2.18 万 m³）；按要求主值改用地面线法，满挖仅对照"},
    {"item": "超高/渠深", "reference": "样板体例 Δh=hj/4+0.2、H=hd+Δh", "this_report": "同；Δh=hj/4+0.2、H=hd+Δh",
     "reason": "沿用任务指定公式；超高允许值仍待规范/老师确认"},
    {"item": "不淤处理", "reference": "样板未列处理选项", "this_report": "列处理选项：衬砌 / 加陡比降 / 沉沙池，不选定",
     "reason": "按要求只给选项、不下结论；各工况 v_cd/v_cs 仍逐项校核"},
]

MISSING12 = [
    ("山坡段 K0+000—K7+919 地面线（117 桩号）", "缺", "纵断面逐桩号挖填留空标待确认；渠首与跌水节点仅给水面/渠底/渠顶，不编地面高程", "表6-1、canal_profile_nodes.csv 117 行"),
    ("山坡段跌水级数/位置/型式", "按老师口径暂定", "按 4 级均分、每级 5.25 m、位置 K1+980/K3+960/K5+940/K7+919；型式初拟跌水/陡槽交替，待地质与水力计算确认", "§9B 跌水表、表6-1"),
    ("山坡段两级跌水之间渠段比降", "建议范围", "主选 1/3000（1/2000~1/5000 范围），另列 1/2000、1/5000 敏感；依据为山区跌水渠道常用比降，待定线确认", "表5-1 山坡段三行"),
    ("山坡段岩性及跌水/陡槽消能设计", "缺", "只给型式初拟与消能提示（消力池/海漫/加糙等），不编尺寸与岩性", "§9B 跌水表、缺项清单"),
    ("平原段地面线来源", "等高线内插估计", "按 main_canal_profile.csv 197 桩地面线计算；来源为图上等高线内插（待实测确认），不另编", "canal_profile_nodes.csv、表7-1"),
    ("超高允许值/堤顶超高规范", "未定", "暂按 Δh=hj/4+0.2 计算，H=hd+Δh；允许值待老师/规范确认", "表5-1 Δh/H 列"),
    ("填方与清基口径", "样板未含", "单列“未计堤身填筑与清基”行；主值填方仅计地面线低于渠底的坑槽回填，不等于堤身填筑；清基未计", "表7-1 末行、§9B"),
    ("退水段 K19+760—K21+246 断面", "缺", "无设计流量，借用第四段断面 b=4.73、h=1.18 计算地面线土方，待确认", "表7-1 行5"),
    ("平原段不淤流速处理/衬砌型式", "未定", "只列处理选项（衬砌 / 加陡比降 / 沉沙池），不做结论、不选定", "表5-1 校核列、§9B"),
    ("典型三支首段对象/比降/断面", "未定", "单列；按三支第一斗渠分水口 0.833 km、暂取 i=1/3000、n=0.025；无地面线仅给满挖估算，待确认", "表7-1 行 Z1"),
    ("跨沟建筑物（吴家沟、申溪）土方/清基", "缺", "不计入土方；不编渡槽/涵洞尺寸与土方", "表7-1 未计行、缺项清单"),
    ("渠堤填筑料源、压实、清基厚度、弃土运距", "缺", "不计入；待老师提供后按实际填筑/清基另算", "表7-1 未计行"),
]


# ---------------------------------------------------------------------
# 6. 输出
# ---------------------------------------------------------------------
def fmt(x, nd=2):
    return "" if x is None else f"{x:.{nd}f}"


OUT = {
    "meta": {
        "title": "干渠三节补算（返工版：山坡段4级跌水、平原段i=1/12115、土方地面线法为主）",
        "date": date.today().isoformat(),
        "method_source": "按宋振阳组4最终版做法（只借方法，不抄数值）；任务指定重算口径",
        "data_sources": ["calculation.json（main_canal.segments、main_canal.section_plain、canals.typical_branch_chain、main_canal.earthwork）",
                         "main_canal_profile.csv（314 行地面线/桩号）",
                         "layout/dou_nong_dingxian.csv（仅辅助取三支第一斗渠分水口桩号 0.833 km 作为三支首段长度）"],
        "reference_extract": PARAMS["reference_extract_status"],
        "rework_note": "上一版把 21 m 落差按 1/12115 平摊到全长，导致渠尾 41.246 m 与地面 20.09~20.45 m 差约 20 m；"
                       "本版山坡段设 4 级跌水（43.0→22.0），平原段维持 22.0→20.9，已闭合。",
    },
    "params": PARAMS,
    "sections": sec_cases,
    "section_zhi_head": ZHI,
    "drops": DROPS,
    "profile_nodes": NODE_ROWS,
    "profile_summary": PROFILE_SUMMARY,
    "earthwork": {
        "method_primary": "地面线平均断面法：d=地面−渠底；d≥0 时 A挖=(b+m·d)·d，d<0 时 A填=(b+m·|d|)·|d|；"
                          "V=(F0+F1)/2×L；平原四段+退水段分段累计，挖方与填方分列；m=1.25",
        "method_full": "满挖对照：S=b·h+m·h²（h 取设计水深 hd），V=S·L；满挖假定、非实际工程量",
        "m": PARAMS["m"],
        "segments": EW_SEGS,
        "total": EW_TOTAL,
        "mountain": EW_MOUNTAIN,
        "zhi_head": EW_ZHI,
        "excluded": EW_EXCLUDED,
        "compare_old_groundline": EW_OLD,
    },
    "diff_from_reference": DIFFS,
    "missing_data_12": [{"item": a, "status": b, "handling": c, "location": d} for a, b, c, d in MISSING12],
    "table_5_1_columns": ["分段", "桩号范围", "段长(km)", "设计流量Q(m³/s)", "比降i", "n", "m", "h_d(m)", "b_d(m)",
                          "v(m/s)", "Q计算(m³/s)", "误差(%)", "v_cd(m/s)", "v_cs(m/s)", "加大水深h_j(m)",
                          "超高Δh(m)", "渠深H(m)", "校核与处理选项（不做结论）"],
    "table_6_1_columns": ["节点", "桩号", "里程(km)", "类型", "上游水位(m)", "下游水位(m)", "级跌差(m)", "结构跌差(m)",
                          "段间比降", "h_d(m)", "上游渠底(m)", "下游渠底(m)", "下游渠顶(m)", "地面高程(m)",
                          "挖填高度(m)", "备注"],
    "table_7_1_columns": ["序号", "分段", "桩号范围", "长度L(km)", "设计b(m)", "设计h(m)", "最大挖深(m)", "最大填深(m)",
                          "挖方V挖(m³)", "填方V填(m³)", "满挖对照V_full(m³)", "备注"],
}

with open(os.path.join(OUTDIR, "canal_sections.json"), "w", encoding="utf-8") as f:
    json.dump(OUT, f, ensure_ascii=False, indent=1)

with open(os.path.join(OUTDIR, "canal_profile_nodes.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=CSV_COLS)
    w.writeheader()
    for r in CSV_ROWS:
        w.writerow(r)

with open(os.path.join(OUTDIR, "earthwork_summary.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(OUT["table_7_1_columns"])
    for r in EW_SEGS + [{"seq": "合计", "name": "平原四段+退水段合计", "sta_range": "K7+919—K21+246",
                          "length_km": EW_TOTAL["length_km"], "b_m": None, "h_m": None,
                          "max_cut_depth_m": None, "max_fill_depth_m": None,
                          "cut_m3": EW_TOTAL["cut_m3"], "fill_m3": EW_TOTAL["fill_m3"],
                          "full_cut_m3": EW_TOTAL["full_cut_m3"], "note": EW_TOTAL["note"]},
                        EW_MOUNTAIN, EW_ZHI, EW_EXCLUDED, EW_OLD]:
        w.writerow([r["seq"], r["name"], r["sta_range"],
                    "" if r["length_km"] is None else f"{r['length_km']:.3f}",
                    "" if r["b_m"] is None else f"{r['b_m']:.2f}",
                    "" if r["h_m"] is None else f"{r['h_m']:.2f}",
                    "" if r["max_cut_depth_m"] is None else f"{r['max_cut_depth_m']:.3f}",
                    "" if r["max_fill_depth_m"] is None else f"{r['max_fill_depth_m']:.3f}",
                    "" if r["cut_m3"] is None else f"{r['cut_m3']:.1f}",
                    "" if r["fill_m3"] is None else f"{r['fill_m3']:.1f}",
                    "" if r["full_cut_m3"] is None else f"{r['full_cut_m3']:.1f}",
                    r["note"]])

# tables_ch5_ch7.md
L = []
L.append("# 干渠三节表（返工版，可直接进文档）\n")
L.append("> 口径：A0=43.0 m；山坡段 K0+000—K7+919 设 4 级跌水（每级 5.25 m，总跌差 21.0 m，43.0→22.0），两级跌水之间渠段比降主选 1/3000（1/2000~1/5000 另列敏感）；平原段 K7+919—K21+246 维持 22.0→20.9 m、i=1/12115；n=0.025、m=1.25、J=1.25。\n")
L.append("## 表5-1 干渠分段横断面\n")
L.append("| " + " | ".join(OUT["table_5_1_columns"]) + " |")
L.append("|" + "|".join(["---"] * len(OUT["table_5_1_columns"])) + "|")
for s in sec_cases:
    L.append("| " + " | ".join([
        s["segment"] + (f"（{s['i_text']} 主选）" if s["case_id"] == "M_3000" else
                        (f"（{s['i_text']} 敏感）" if s["case_id"] in ("M_2000", "M_5000") else "")),
        s["km_range"], f"{s['length_km']:.3f}", f"{s['Q_design_m3s']:.4f}", s["i_text"],
        f"{s['n']:.3f}", f"{s['m']:.2f}", f"{s['hd_m']:.2f}", f"{s['bd_m']:.2f}",
        f"{s['v_m_s']:.4f}", f"{s['Q_calc_m3s']:.4f}", f"{s['Q_error_pct']:+.3f}",
        f"{s['v_cd_m_s']:.4f}", f"{s['v_cs_m_s']:.4f}", f"{s['hj_m']:.2f}", f"{s['delta_h_m']:.3f}",
        f"{s['H_m']:.3f}", s["check_text"]]) + " |")
L.append("\n注：山坡段不再用 1/12115；平原三段沿用已算 b/h/v/Δh/H，平原进口段沿用既有 b=8.5、h=1.80。"
         "所有断面只做 v_cd/v_cs 校核并列出不淤处理选项（衬砌 / 加陡比降 / 沉沙池），不选定、不下结论。\n")
L.append("## 表6-1 干渠纵断面节点水位\n")
L.append("| " + " | ".join(OUT["table_6_1_columns"]) + " |")
L.append("|" + "|".join(["---"] * len(OUT["table_6_1_columns"])) + "|")
for nd in NODE_ROWS:
    L.append("| " + " | ".join([
        nd["node"], nd["sta"], f"{nd['km']:.3f}", nd["type"],
        f"{nd['upstream_wl_m']:.3f}", f"{nd['downstream_wl_m']:.3f}",
        f"{nd['step_drop_m']:.3f}" if nd["step_drop_m"] else "—",
        f"{nd['structure_drop_m']:.3f}" if nd["structure_drop_m"] else "—",
        nd["reach_slope"], f"{nd['hd_upstream_m']:.2f}",
        f"{nd['upstream_bed_m']:.3f}", f"{nd['downstream_bed_m']:.3f}", f"{nd['downstream_bank_m']:.3f}",
        fmt(nd["ground_elev_m"], 2), fmt(nd["cut_fill_m"], 2), nd["note"]]) + " |")
L.append("\n注：共 10 个节点（渠首 + 4 个跌水 + 4 个支渠分水口 + 渠尾）；跌水节点“级跌差”=5.25 m，"
         "其中结构跌差=5.25−段内水面降落（主选 1/3000 时约 4.59 m），另列 1/2000~1/5000 敏感；"
         "渠底=水位−hd，渠顶=水位+Δh；挖填高度=地面−渠底（正=挖、负=填），山坡段地面线缺失处留空待确认。\n")
L.append("### 表6-1A 山坡段跌水逐级参数（4 级，总跌差 21.0 m，43.0→22.0）\n")
L.append("| 级数 | 桩号 | 上游水位(m) | 下游水位(m) | 级跌差(m) | 段内水面降落(m) | 结构跌差(m) | 型式 | 消能提示 |")
L.append("|---|---|---|---|---|---|---|---|---|")
for d in DROPS:
    L.append("| " + " | ".join([str(d["index"]), d["sta"], f"{d['upstream_wl_m']:.3f}", f"{d['downstream_wl_m']:.3f}",
                               f"{d['step_drop_m']:.2f}", f"{d['reach_fall_m']:.3f}", f"{d['structure_drop_m']:.3f}",
                               d["type"], d["energy_dissipation"]]) + " |")
L.append("\n注：跌水型式按结构跌差约 4.59 m、地形/岩性未知初拟为跌水/陡槽交替，最终型式待地质与水力计算确认；"
         "段间比降 1/2000~1/5000 时结构跌差为 4.26~4.85 m。\n")
L.append("## 表7-1 干渠土方\n")
L.append("| " + " | ".join(OUT["table_7_1_columns"]) + " |")
L.append("|" + "|".join(["---"] * len(OUT["table_7_1_columns"])) + "|")
for r in EW_SEGS + [{"seq": "合计", "name": "平原四段+退水段合计", "sta_range": "K7+919—K21+246",
                      "length_km": EW_TOTAL["length_km"], "b_m": None, "h_m": None,
                      "max_cut_depth_m": None, "max_fill_depth_m": None,
                      "cut_m3": EW_TOTAL["cut_m3"], "fill_m3": EW_TOTAL["fill_m3"],
                      "full_cut_m3": EW_TOTAL["full_cut_m3"], "note": EW_TOTAL["note"]},
                    EW_MOUNTAIN, EW_ZHI, EW_EXCLUDED, EW_OLD]:
    L.append("| " + " | ".join([
        str(r["seq"]), r["name"], r["sta_range"], fmt(r["length_km"], 3), fmt(r["b_m"], 2), fmt(r["h_m"], 2),
        fmt(r["max_cut_depth_m"], 3), fmt(r["max_fill_depth_m"], 3),
        fmt(r["cut_m3"], 1), fmt(r["fill_m3"], 1), fmt(r["full_cut_m3"], 1), r["note"]]) + " |")
L.append("\n注：主值=地面线平均断面法（平原 197 桩、m=1.25、挖填分列）；“满挖对照”=样板 S=b·h+m·h²、V=S·L，"
         "属满挖假定、非实际工程量。山坡段土方留待确认，不计入合计；三支首段单列；堤身填筑与清基未计。\n")
with open(os.path.join(OUTDIR, "tables_ch5_ch7.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(L))

print("written canal_sections.json, canal_profile_nodes.csv, earthwork_summary.csv, tables_ch5_ch7.md")
for s in sec_cases:
    print(s["case_id"], s["segment"], s["i_text"], "b=%.2f h=%.2f v=%.4f Qc=%.4f err=%+.3f%% vcd=%.4f vcs=%.4f hj=%.2f dh=%.3f H=%.3f | %s" % (
        s["bd_m"], s["hd_m"], s["v_m_s"], s["Q_calc_m3s"], s["Q_error_pct"], s["v_cd_m_s"], s["v_cs_m_s"],
        s["hj_m"], s["delta_h_m"], s["H_m"], s["check_text"]))
for d in DROPS:
    print("drop", d["index"], d["sta"], d["type"], "up %.3f down %.3f step %.2f struct %.3f reachfall %.3f" % (
        d["upstream_wl_m"], d["downstream_wl_m"], d["step_drop_m"], d["structure_drop_m"], d["reach_fall_m"]))
print("nodes", len(NODE_ROWS), "csv rows", len(CSV_ROWS), "mountain", len(mountain_rows_csv), "plain", len(plain_rows_csv))
print("profile summary", {k: PROFILE_SUMMARY[k] for k in ("mountain_end_wl_m", "plain_tail_calc_m", "plain_closure_error_m", "plain_cutfill_min_m", "plain_cutfill_max_m", "plain_cut_rows", "plain_fill_rows")})
print("earthwork total", EW_TOTAL)
for r in EW_SEGS:
    print(" EW", r["seq"], r["name"], "cut=%.1f fill=%.1f full=%.1f maxcut=%.3f maxfill=%.3f" % (
        r["cut_m3"], r["fill_m3"], r["full_cut_m3"], r["max_cut_depth_m"], r["max_fill_depth_m"]))
print(" ZHI full", EW_ZHI["full_cut_m3"])
