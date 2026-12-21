#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补算后说明书独立复核：干渠/η/平原段断面/土方/取水建筑物 从 calculation.json + layout CSV 独立复算。"""
import json, csv, math

BASE = "/trae/shared/agv2_1209e72b49110bab582fe3d8c169784376e8a1b2/irrigation_design/calc_output_v3/"
D = json.load(open(BASE + "calculation.json", encoding="utf-8"))
M = D["main_canal"]
C = D["canals"]
A_SOIL, M_EXP = 1.9, 0.40
ok = True


def chk(name, mine, ref, tol=1e-5):
    global ok
    good = abs(mine - ref) <= tol * max(1.0, abs(ref))
    ok = ok and good
    print(f"  [{'PASS' if good else 'FAIL'}] {name}: 自算 {mine:.6f} / JSON {ref:.6f} / 差 {mine-ref:+.2e}")


def sigma(Q):
    return A_SOIL / (100.0 * Q ** M_EXP)


print("=== 1. 干渠五段（独立由下游向上游推算） ===")
br = {k: v["Q_gross_design"] for k, v in C["branches"].items()}
print("  支渠毛流量:", {k: round(v, 6) for k, v in br.items()})
segs = M["segments"]
order = ["四支", "三支", "二支", "一支"]
Q_down = 0.0
mine = []
for s, bname in zip(reversed(segs[:4]), order):
    Q_net = br[bname] + Q_down
    sg = sigma(Q_net)
    L = s["L_km"]
    loss = sg * L * Q_net
    Qg = Q_net + loss
    mine.append({"index": s["index"], "name": s["name"], "L": L, "Q_net": Q_net, "sigma": sg,
                 "loss": loss, "Q_gross": Qg, "branch": br[bname]})
    Q_down = Qg
mine = list(reversed(mine))
for mm, js in zip(mine, segs[:4]):
    print(f"  段{mm['index']} {mm['name']} L={mm['L']:.3f} km")
    chk("     Q净", mm["Q_net"], js["Q_net"])
    chk("     σ", mm["sigma"], js["sigma"])
    chk("     Q损=σ·L·Q净", mm["loss"], js["Q_loss"])
    chk("     Q毛", mm["Q_gross"], js["Q_gross"])
    print(f"     [对照] 若误用全长 21.246 km：Q损={mm['sigma']*21.246*mm['Q_net']:.4f}（JSON 用段长 → {js['Q_loss']:.4f}）")
Q_head = mine[0]["Q_gross"]
chk("渠首 Q毛", Q_head, M["Q_head_m3s"])
chk("渠首 Q加大(J=1.20)", Q_head * 1.2, M["Q_enlarged_main_J120_m3s"])
print("  节点平衡（上游 Q净 = 本节点支渠毛 + 下游段 Q毛）:")
for i in range(4):
    up = mine[i]["Q_net"]
    bf = mine[i]["branch"] if i == 0 else mine[i - 1]["branch"]
    # 节点在段 i 末端：段 i 的 Q净 应等于 该节点支渠 + 下游段(i+1) 的 Q毛
    bf = br[["一支", "二支", "三支", "四支"][i]]
    dg = mine[i + 1]["Q_gross"] if i < 3 else 0.0
    print(f"    {['一支','二支','三支','四支'][i]}: Q净(i={i+1})={up:.6f} = 支渠 {bf:.6f} + 下游段Q毛 {dg:.6f}，残差 {up-bf-dg:+.2e}")
    ok = ok and abs(up - bf - dg) < 1e-9

print("\n=== 2. η 口径 ===")
tot_br = sum(br.values())
eta_main = tot_br / Q_head
chk("η干 = ΣQ支毛/Q渠首", eta_main, M["eta_main"])
typ = C["typical_branch_chain"]
eta_below_typ = typ["eta_system_below_branch"]
chk("含干渠 η系(典型) = η干×η系支以下", eta_main * eta_below_typ, M["eta_system_with_main_typical"])
chk("含干渠 η综(典型) = 0.95×η系", eta_main * eta_below_typ * 0.95, M["eta_comprehensive_with_main_typical"])
w_sys_below = C["weighted_eta_system"]
w_comp_below = C["weighted_eta_comprehensive"]
chk("支以下加权 η系 = ΣQ田净/0.95/ΣQ支毛", C["Q_field_total_m3s"] / 0.95 / tot_br, w_sys_below)
chk("支以下加权 η综 = ΣQ田净/ΣQ支毛", C["Q_field_total_m3s"] / tot_br, w_comp_below)
chk("含干渠加权 η系 = η干×支以下加权", eta_main * w_sys_below, M["eta_system_with_main_weighted"])
chk("总加权 η综 = ΣQ田净/Q渠首", C["Q_field_total_m3s"] / Q_head, M["eta_comprehensive_with_main_weighted"])
print(f"  典型三支：支以下 η系={eta_below_typ:.6f} η综={eta_below_typ*0.95:.6f}；含干渠 {eta_main*eta_below_typ:.6f}/{eta_main*eta_below_typ*0.95:.6f}")
print(f"  四支加权：支以下 η系={w_sys_below:.6f} η综={w_comp_below:.6f}；含干渠 {eta_main*w_sys_below:.6f}/{C['Q_field_total_m3s']/Q_head:.6f}")

print("\n=== 3. 平原段断面（Q=AC√(Ri) 手算） ===")
sp = M["section_plain"]
b, h = sp["b"], sp["h"]
m_side, n_rough = M["plain_params"]["m_side"], M["plain_params"]["n"]
i_slope = 1 / 12115.0
A = (b + m_side * h) * h
P = b + 2 * h * math.sqrt(1 + m_side ** 2)
R = A / P
Cc = (1 / n_rough) * R ** (1 / 6)
v = Cc * math.sqrt(R * i_slope)
Q = A * v
print(f"  A=({b}+{m_side}×{h})×{h}={A:.4f}  P={P:.4f}  R={R:.4f}  C={Cc:.3f}  v={v:.4f}  Q={Q:.4f}")
for nm, minev, ref in [("A", A, sp["A"]), ("R", R, sp["R"]), ("v", v, sp["v"]), ("Q计算", Q, sp["Q_calc"])]:
    chk(nm, minev, ref)
err = abs(Q - sp["Q_design"]) / sp["Q_design"] * 100
chk("误差%", err, sp["Q_error_pct"])
Qd = sp["Q_design"]
v_cd04, v_cd02, v_cs = 0.4 * math.sqrt(Qd), 0.2 * math.sqrt(Qd), 0.65 * R ** (1 / 3)
chk("v_cd(C0=0.4)", v_cd04, sp["v_cd"])
chk("v_cd(C0=0.2)", v_cd02, sp["v_cd_if_C0_02"])
chk("v_cs,min", v_cs, sp["v_cs"])
i_req = (v_cd04 / Cc) ** 2 / R
print(f"  v<v_cs {v:.4f}<{v_cs:.4f} → 不冲 PASS；v<v_cd {v:.4f}<{v_cd04:.4f} → 不淤 FAIL；所需比降 i={i_req:.6f} ≈ 1/{1/i_req:.0f}")
print(f"  Q设计 K7+919 处线性插值 = {mine[0]['Q_gross'] - (mine[0]['Q_gross']-mine[0]['Q_net'])*(7.919/9.881):.6f}")

print("\n=== 4. 土方（从 layout/ganqu_dingxian.csv 原始地面/水位独立复算） ===")
lay = list(csv.DictReader(open(BASE + "layout/ganqu_dingxian.csv", encoding="utf-8-sig")))
pl = [r for r in lay if r["地面高程m"]]
print(f"  平原段桩号 {len(pl)}（{pl[0]['桩号']}—{pl[-1]['桩号']}）")
nodes = [0.0, 9.881, 13.127, 16.526, 19.76, 21.246]
segv = {i: 0.0 for i in range(1, 6)}
prev = None
dlist = []
for r in pl:
    km = float(r["里程km"]); g = float(r["地面高程m"])
    bed = 20.2 - (km - 7.919) * 1000.0 / 12115.0   # 设计渠底：K7+919 起 20.20 m、坡降 1/12115
    d = g - bed
    dlist.append(d)
    Ac = (b + 1.25 * d) * d if d >= 0 else 0.0
    if prev is not None:
        pk, pAc = prev
        dx = (km - pk) * 1000.0
        V = 0.5 * (Ac + pAc) * dx
        mid = 0.5 * (km + pk)
        si = next(i for i in range(1, 6) if mid < nodes[i] or i == 5)
        segv[si] += V
    prev = (km, Ac)
print(f"  挖深 d 范围 {min(dlist):.3f}~{max(dlist):.3f} m；填方 d<0 个数 {sum(1 for x in dlist if x<0)}")
for i, js in enumerate(M["earthwork"]["segments"], 1):
    chk(f"  段{i} 挖方", segv[i], js["cut_m3"], tol=1e-3)
chk("  合计挖方", sum(segv.values()), M["earthwork"]["total"]["cut_m3"], tol=1e-3)
print(f"  合计 {sum(segv.values()):.1f} m³，填方 {M['earthwork']['total']['fill_m3']}")

print("\n=== 5. 取水建筑物（宽顶堰公式独立复算） ===")
eps, mm, g = 0.95, 0.385, 9.81
coef = eps * mm * math.sqrt(2 * g)
Qh, Qe = M["intake"]["Q_head_m3s"], M["intake"]["Q_enlarged_m3s"]
for sc in M["intake"]["scenarios"]:
    H = sc["H_m"]
    print(f"  {sc['name']}: H={H} → B设计={Qh/(coef*H**1.5):.6f}（JSON {sc['B_design_m']:.6f}） B加大={Qe/(coef*H**1.5):.6f}（JSON {sc['B_enlarged_m']:.6f}）")
    chk("    B设计", Qh / (coef * H ** 1.5), sc["B_design_m"])
    chk("    B加大", Qe / (coef * H ** 1.5), sc["B_enlarged_m"])
print("  表3-2（H–B）全部复核:")
for row in M["intake"]["head_width_table"]:
    H = row["H_m"]
    chk(f"    H={H} B设计", Qh / (coef * H ** 1.5), row["B_design_m"])
    chk(f"    H={H} B加大", Qe / (coef * H ** 1.5), row["B_enlarged_m"])
mu = 0.62
print(f"  闸孔出流对照（mu=0.62）：Q设计 B·a={Qh/(mu*math.sqrt(2*g*13)):.4f} m²，Q加大 B·a={Qe/(mu*math.sqrt(2*g*13)):.4f} m²")

print("\n=== 汇总 ===")
print("ALL PASS" if ok else "SOME FAIL")
