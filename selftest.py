"""水利三课计算工具包自检。

用法（在任意工作目录下均可）：
    python selftest.py

全部通过时打印 ALL PASSED 并以 0 退出；否则列出 FAIL 项并以 1 退出。
输出只用 ASCII，避免 GBK 控制台报编码错误。改动任何 *.py 后先跑一遍。
"""

import importlib
import math
import os
import sys
from statistics import NormalDist

ROOT = os.path.dirname(os.path.abspath(__file__))
FAILED = []


def check(name, got, want, tol):
    """绝对误差不超过 tol 即通过。"""
    ok = abs(got - want) <= tol
    if not ok:
        FAILED.append(name)
    print(f"[{'OK  ' if ok else 'FAIL'}] {name}: got={got:.6g} want={want:.6g} tol={tol:g}")


def check_true(name, cond):
    if not cond:
        FAILED.append(name)
    print(f"[{'OK  ' if cond else 'FAIL'}] {name}")


def load(sub, mod):
    """导入 <sub>/<mod>.py。"""
    sys.path.insert(0, os.path.join(ROOT, sub))
    return importlib.import_module(mod)


def main():
    hydro = load("hydrology", "hydro")
    canal = load("water_calc", "canal")
    soil = load("soil_mechanics", "soil")

    print("== hydrology: Pearson-3 Phi vs textbook table (hydrology/工程水文题型速查.md) ==")
    # (Cs, exceedance p, table value rounded to 0.01)
    for cs, p, tab in [(0.6, 0.001, 3.96), (0.9, 0.01, 2.96), (1.2, 0.01, 3.15),
                       (0.6, 0.10, 1.33), (0.6, 0.90, -1.20)]:
        check(f"phi_p(Cs={cs}, p={p:g})", hydro.phi_p(p, cs), tab, 0.0051)
    check("phi_p(Cs=0) equals normal quantile", hydro.phi_p(0.01, 0.0),
          NormalDist().inv_cdf(0.99), 1e-12)
    check("phi_p symmetry Phi(p,-Cs) = -Phi(1-p,Cs)", hydro.phi_p(0.1, -0.6),
          -hydro.phi_p(0.9, 0.6), 1e-12)
    check("empirical_frequency(1, 24)", hydro.empirical_frequency(1, 24), 0.04, 1e-15)
    check("moments Cv of 1..5", hydro.moments([1, 2, 3, 4, 5])["Cv"], math.sqrt(2) / 3, 1e-12)
    check("return_period(0.01)", hydro.return_period(0.01), 100.0, 1e-12)
    check("runoff_volume(800, 0.45, 200)", hydro.runoff_volume(800, 0.45, 200), 7200.0, 1e-9)
    c = hydro.muskingum_coefficients(6, 0.2, 3)
    check("Muskingum C0+C1+C2 = 1", c["C0"] + c["C1"] + c["C2"], 1.0, 1e-12)
    r = hydro.reasoning_formula(80, 0.6, 3, 50, 12, 0.005, 0.8)
    q = 0.278 * (80 / r["tau"] ** 0.6 - 3) * 50
    check("reasoning_formula Qm = 0.278*i*F at returned tau", r["Qm"], q, 1e-3 * q)
    check("same_frequency_ratios peak", hydro.same_frequency_ratios(
        1200, 2500, {1: 0.8, 3: 2.0, 7: 4.0}, {1: 1.6, 3: 4.2, 7: 8.0})["peak"], 2500 / 1200, 1e-12)

    print("\n== water_calc: canal ==")
    check("sigma(heavy loam, Q=1)", canal.sigma(1.3, 0.35, 1.0), 0.013, 1e-12)
    p = canal.canal_params(1.3, 0.35, 2.0, 4.0)
    check("canal eta = 1/(1+sigma*L)", p["eta"] * (1 + p["sigma"] * 4.0), 1.0, 1e-12)
    check("irrigation_application_rate(50 mm, 10 d)", canal.irrigation_application_rate(1.0, 50, 10),
          0.07716 * 5, 1e-12)
    rows = canal.main_canal_segments([3.0, 2.0, 1.0], [0.9, 1.31, 1.13], 1.3, 0.35)
    check("main canal: head flow = sum(branches) + sum(losses)", rows[0]["Q_gross"],
          0.9 + 1.31 + 1.13 + sum(r_["Q_loss"] for r_ in rows), 1e-9)
    h = canal.normal_depth(5.0, 0.025, 1.5, 0.0005, 2.0)
    g = canal.trapezoid_geometry(2.0, h, 1.5)
    check("normal_depth round trip (Manning gives Q back; h tol is 1e-6)",
          canal.manning_discharge(0.025, g["A"], g["R"], 0.0005), 5.0, 1e-4)
    check("hydraulic_best_ratio(m=1)", canal.hydraulic_best_ratio(1.0), 2 * (math.sqrt(2) - 1), 1e-12)
    check("enlarged_flow(2, 1.25)", canal.enlarged_flow(2.0, 1.25), 2.5, 1e-12)
    check("rotation_design_flow(2, 3)", canal.rotation_design_flow(2.0, 3), 6.0, 1e-12)

    print("\n== soil_mechanics: soil ==")
    ph = soil.phase_relations(0.2, 1.8)
    check("phase_relations e (w=0.2, rho=1.8)", ph["e"], 0.8, 1e-12)
    check("phase_relations Sr", ph["Sr"], 0.675, 1e-12)
    check("critical_hydraulic_gradient(19.62)", soil.critical_hydraulic_gradient(19.62), 1.0, 1e-12)
    check("k horizontal (two layers)", soil.equivalent_permeability_horizontal([(1, 1e-5), (1, 3e-5)]),
          2e-5, 1e-15)
    check("k vertical (two layers)", soil.equivalent_permeability_vertical([(1, 1e-5), (1, 3e-5)]),
          1.5e-5, 1e-12)
    check("consolidation U -> Tv -> U (U=0.8)", soil.u_from_tv(soil.tv_from_u(0.8)), 0.8, 1e-9)
    check("settlement_layers single layer", soil.settlement_layers([{"H": 2, "e1": 1.0, "a": 0.5, "dp": 100}]),
          50.0, 1e-9)
    check("mohr_coulomb(c=20, s=100, phi=20)", soil.mohr_coulomb(20, 100, 20),
          20 + 100 * math.tan(math.radians(20)), 1e-9)
    ps = soil.principal_stresses(100, 40, 20)
    check("principal sigma1", ps["sigma1"], 70 + math.sqrt(900 + 400), 1e-9)
    ka, kp = soil.rankine_coefficients(30.0)
    check("Rankine Ka (phi=30)", ka, 1 / 3, 1e-12)
    check("Rankine Kp (phi=30)", kp, 3.0, 1e-12)
    ra = soil.rankine_active(18.0, 5.0, 30.0)
    check("Rankine Ea (gamma=18, H=5, phi=30)", ra["Ea"], 75.0, 1e-9)
    check("Rankine Ea arm z = H/3", ra["z"], 5 / 3, 1e-12)
    n0 = soil.terzaghi_factors(0.0)
    check("Terzaghi Nc (phi=0)", n0["Nc"], 5.7, 1e-12)
    n30 = soil.terzaghi_factors(30.0)
    check("Terzaghi Nc (phi=30, chart 37.2)", n30["Nc"], 37.2, 0.05)
    check("Terzaghi Nq (phi=30, chart 22.5)", n30["Nq"], 22.5, 0.05)
    check("Boussinesq point load (P=1000, z=2, r=0)", soil.boussinesq_point_stress(1000, 2, 0),
          3 * 1000 / (2 * math.pi) * 8 / 32, 1e-9)
    check("infinite slope Fs", soil.infinite_slope_fs(10, 18, 5, 20, 25), 1.6267, 1e-3)
    slices = [{"W": 100, "alpha": 20, "c": 10, "phi": 15, "b": 2, "u": 0}]
    fs_sw = soil.swedish_slice_fs(slices)
    check("Swedish slice Fs (single slice)", fs_sw, 1.3584, 1e-3)
    check_true("Bishop converged (single cohesive slice)", abs(soil.bishop_slice_fs(slices) - fs_sw) < 0.01)
    # 无黏聚力、无孔压的单个土条：毕肖普与瑞典条分在数学上相等，均为 tan(phi)/tan(alpha)
    fric = [{"W": 100, "alpha": 20, "c": 0, "phi": 15, "b": 2, "u": 0}]
    check("Swedish Fs = tan(phi)/tan(alpha) (cohesionless)", soil.swedish_slice_fs(fric),
          math.tan(math.radians(15)) / math.tan(math.radians(20)), 1e-12)
    check("Bishop Fs = Swedish Fs (cohesionless single slice)", soil.bishop_slice_fs(fric),
          soil.swedish_slice_fs(fric), 1e-6)
    rw = soil.retaining_wall_stability(200, 50, 1.5, 1.0, 30)
    check("wall Ks", rw["Ks"], 200 * math.tan(math.radians(30)) / 50, 1e-9)
    check("wall Ko", rw["Ko"], 200 * 1.0 / (50 * 1.5), 1e-9)

    print()
    if FAILED:
        print(f"FAILED {len(FAILED)} check(s):")
        for name in FAILED:
            print("  - " + name)
        return 1
    print("ALL PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
