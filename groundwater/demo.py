"""《地下水利用》第 4 版计算题复算脚本（纯标准库）。

运行：python3 groundwater/demo.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from groundwater import (  # noqa: E402
    confined_stable_flow,
    interpolate_w,
    jacob_drawdown_textbook,
    jacob_w,
    linear_q_s_fit,
    q_s_curvature,
    theis_drawdown,
    theis_superposition,
    theis_w,
    unconfined_stable_flow,
)


def line(title):
    print("\n" + "=" * 72)
    print(title)
    print("=" * 72)


def linear_fit(x, y):
    """最小二乘直线 y = a + b x，返回 (a, b, R2)。"""
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((xi - mx) ** 2 for xi in x)
    sxy = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y))
    b = sxy / sxx
    a = my - b * mx
    yhat = [a + b * xi for xi in x]
    ss_res = sum((yi - yi_hat) ** 2 for yi, yi_hat in zip(y, yhat))
    ss_tot = sum((yi - my) ** 2 for yi in y)
    return a, b, 1 - ss_res / ss_tot


def quadratic_through_origin(s, Q):
    """拟合 Q = a*s + b*s^2（过原点），返回 a、b。"""
    s2 = sum(si ** 2 for si in s)
    s3 = sum(si ** 3 for si in s)
    s4 = sum(si ** 4 for si in s)
    qs = sum(Qi * si for si, Qi in zip(s, Q))
    qs2 = sum(Qi * si ** 2 for si, Qi in zip(s, Q))
    det = s2 * s4 - s3 * s3
    a = (qs * s4 - qs2 * s3) / det
    b = (s2 * qs2 - s3 * qs) / det
    return a, b


def main():
    # ------------------------------------------------------------------
    # 题 1：潜水完整井稳定流（2.1 单井出水量的稳定流计算）
    # ------------------------------------------------------------------
    line("题1 潜水完整井稳定流 Dupuit 公式")
    r1 = unconfined_stable_flow(K=25.0, H=22.0 - 2.0, s_w=8.0,
                                R=45000.0, r_w=0.15)
    print(f"含水层厚度 H = 22.0 - 2.0 = {r1['H']:.1f} m")
    print(f"井内水位 h_w = H - s_w = {r1['h_w']:.1f} m")
    print(f"H^2 - h_w^2 = {r1['H2_minus_hw2']:.1f} m^2")
    print(f"R/r_w = {r1['R_over_rw']:.0f}, ln(R/r_w) = {r1['ln_R_over_rw']:.6f}")
    print(f"Q = pi*K*(H^2-h_w^2)/ln(R/r_w) = {r1['Q']:.4f} m3/d")
    print(f"Q = {r1['Q'] / 86400:.6f} m3/s = {r1['Q'] / 86.4:.3f} L/s")
    print(f"单位出水量 q = Q/s = {r1['Q'] / 8.0:.2f} m3/(d*m)")
    # 敏感性：若 R 实为 450 m
    r1b = unconfined_stable_flow(K=25.0, H=20.0, s_w=8.0, R=450.0, r_w=0.15)
    print(f"[敏感性] 若 R=450 m: ln(R/r_w)={r1b['ln_R_over_rw']:.6f}, "
          f"Q={r1b['Q']:.4f} m3/d ({(r1b['Q'] / r1['Q'] - 1) * 100:+.2f}%)")
    # 经验影响半径校核：R = 2*s*sqrt(K*H)
    R_emp = 2.0 * 8.0 * math.sqrt(25.0 * 20.0)
    print(f"[常识校核] 库萨金经验式 R=2s*sqrt(KH) = {R_emp:.1f} m")

    # ------------------------------------------------------------------
    # 题 2：抽水试验 Q-s 曲线外推（2.1）
    # ------------------------------------------------------------------
    line("题2 抽水试验 Q-s 资料外推 s=20 m 出水量")
    s_obs = [2.0, 4.5, 7.0, 9.5]
    Q_obs = [320.0, 780.0, 1210.0, 1650.0]
    for i, (si, Qi) in enumerate(zip(s_obs, Q_obs), 1):
        print(f"  {i}: s={si:4.1f} m, Q={Qi:6.1f} m3/d, Q/s={Qi / si:8.2f} m3/(d*m)")
    n_vals = q_s_curvature(s_obs, Q_obs)
    print("曲度值 n = lg(s2/s1)/lg(Q2/Q1): " +
          ", ".join(f"{n:.3f}" for n in n_vals))
    q_fit = linear_q_s_fit(s_obs, Q_obs)
    Q20 = q_fit * 20.0
    print(f"直线型过原点最小二乘 q = sum(Qs)/sum(s^2) = {q_fit:.4f} m3/(d*m)")
    print(f"Q(20) = q*20 = {Q20:.2f} m3/d = {Q20 / 86400:.5f} m3/s")
    for si, Qi in zip(s_obs, Q_obs):
        print(f"  校核 s={si:4.1f}: Q拟合={q_fit * si:7.2f}, "
              f"残差={Qi - q_fit * si:+7.2f}")
    # 对照：带截距直线
    a, b, R2 = linear_fit(s_obs, Q_obs)
    print(f"[对照] 带截距直线 Q={a:.2f}+{b:.2f}s, R2={R2:.6f}, "
          f"Q(20)={a + b * 20:.2f} m3/d")
    # 对照：幂函数 Q = a*s^b
    lx = [math.log(v) for v in s_obs]
    ly = [math.log(v) for v in Q_obs]
    la, lb, R2p = linear_fit(lx, ly)
    a_p, b_p = math.exp(la), lb
    print(f"[对照] 幂函数 Q={a_p:.2f}*s^{b_p:.4f}, R2={R2p:.6f}, "
          f"Q(20)={a_p * 20 ** b_p:.2f} m3/d")
    # 对照：二次过原点 Q = a*s + b*s^2
    aq, bq = quadratic_through_origin(s_obs, Q_obs)
    print(f"[对照] 二次过原点 Q={aq:.2f}s{bq:+.3f}s^2, Q(20)={aq * 20 + bq * 400:.2f} m3/d")
    # 去第1点对照
    q_fit3 = linear_q_s_fit(s_obs[1:], Q_obs[1:])
    print(f"[对照] 去第1点直线 q={q_fit3:.4f}, Q(20)={q_fit3 * 20:.2f} m3/d")

    # ------------------------------------------------------------------
    # 题 3：承压完整井非稳定流 Theis（2.2）
    # ------------------------------------------------------------------
    line("题3 承压完整井非稳定流 Theis（观测点 A）")
    K3, M3 = 2.5e-4, 15.0          # m/s, m
    T3 = K3 * M3
    Q3, S3, r3, t3 = 0.03, 5e-4, 50.0, 30.0 * 60.0
    d3 = theis_drawdown(Q3, T3, S3, r3, t3, method="exact")
    d3j = theis_drawdown(Q3, T3, S3, r3, t3, method="jacob")
    print(f"T = K*M = {K3:.1e}*{M3:.0f} = {T3:.6e} m2/s")
    print(f"t = 30 min = {t3:.0f} s")
    print(f"u = r^2*S/(4*T*t) = {r3:.0f}^2*{S3:.1e}/(4*{T3:.6e}*{t3:.0f})"
          f" = {d3['u']:.6f}")
    print(f"Q/(4*pi*T) = {d3['Q_over_4piT']:.6f} m")
    print(f"W(u) [级数精确] = {d3['W']:.6f}")
    print(f"s_30min = {d3['s']:.4f} m")
    print(f"[对照] Jacob 近似 W≈{d3j['W']:.6f}, s≈{d3j['s']:.4f} m, "
          f"相对误差={100 * (d3j['s'] - d3['s']) / d3['s']:+.2f}%")
    d3t = jacob_drawdown_textbook(Q3, T3, S3, r3, t3)
    print(f"[教材雅可布原式] a=T/mu*={d3t['a']:.2f} m2/s, "
          f"2.25at/r^2={d3t['X']:.4f}, lg={d3t['lgX']:.6f}, "
          f"2.3Q/(4piT)={d3t['coef']:.6f} m, s={d3t['s']:.4f} m")

    # ------------------------------------------------------------------
    # 题 4：井群干扰叠加（2.4）
    # ------------------------------------------------------------------
    line("题4 四口井抽水 1000 d 后 3 号井水位（叠加原理）")
    T4 = 50.0 * 20.0
    S4, t4 = 1e-4, 1000.0
    Q4, rw = 1000.0, 0.2
    H0 = 200.0
    print(f"T = K*M = 50*20 = {T4:.0f} m2/d")
    print(f"3号井到各井距离：自井 r=0.2 m；相邻两井 r=300 m、400 m；对角井 r=500 m")
    u_vals = {
        "自井 r=0.2": rw,
        "r=300": 300.0,
        "r=400": 400.0,
        "r=500": 500.0,
    }
    u_dict = {}
    for name, r in u_vals.items():
        u = r * r * S4 / (4.0 * T4 * t4)
        u_dict[name] = u
        print(f"  u({name:10s}) = {r:.1f}^2*{S4:.0e}/(4*{T4:.0f}*{t4:.0f})"
              f" = {u:.6e}")
    w_table = {
        1e-12: 27.0538,
        1.1e-12: 26.9585,
        2.2e-6: 12.4498,
        2.3e-6: 12.4054,
        4.0e-6: 11.8520,
        4.1e-6: 11.8273,
        6.2e-6: 11.4138,
        6.3e-6: 11.3978,
    }
    print("按题给 W(u) 表线性插值：")
    W_table = []
    for name in u_vals:
        u = u_dict[name]
        W = interpolate_w(u, w_table)
        W_table.append(W)
        W_exact = theis_w(u)
        print(f"  u={u:.6e}: W_table={W:.4f}, W_级数={W_exact:.6f}, "
              f"差={W - W_exact:+.2f}")
    sumW = sum(W_table)
    coef4 = Q4 / (4.0 * math.pi * T4)
    s4 = coef4 * sumW
    print(f"sum W = {' + '.join(f'{v:.4f}' for v in W_table)} = {sumW:.4f}")
    print(f"Q/(4*pi*T) = {coef4:.8f} m")
    print(f"s_3 = {s4:.4f} m")
    print(f"3号井水位 = {H0:.0f} - {s4:.4f} = {H0 - s4:.4f} m")
    # 级数精确对照
    d4_exact = theis_superposition(
        [(Q4, 0.2), (Q4, 300.0), (Q4, 400.0), (Q4, 500.0)],
        T4, S4, t4, method="exact")
    print(f"[对照] 级数精确 sum W = "
          f"{sum(t['W'] for t in d4_exact['terms']):.6f}, "
          f"s={d4_exact['s_total']:.4f} m, "
          f"水位={H0 - d4_exact['s_total']:.4f} m")
    d4_jac = theis_superposition(
        [(Q4, 0.2), (Q4, 300.0), (Q4, 400.0), (Q4, 500.0)],
        T4, S4, t4, method="jacob")
    print(f"[对照] Jacob 近似 sum W = "
          f"{sum(t['W'] for t in d4_jac['terms']):.6f}, "
          f"s={d4_jac['s_total']:.4f} m, "
          f"水位={H0 - d4_jac['s_total']:.4f} m")

    # ------------------------------------------------------------------
    # 图 4 板书核对（按板书 3 井、200 m、180 m 口径）
    # ------------------------------------------------------------------
    line("图4 黑板板书核对（板书用 3 口井、r=200 m、初值 180 m）")
    W_200 = theis_w(1e-6)
    W_self = 27.0538
    sum_board = W_200 + W_self + W_200
    s_board_exact = sum_board / (4.0 * math.pi)
    s_board_1256 = sum_board / 12.56
    print(f"W(1e-6)={W_200:.4f}（板书 13.238）")
    print(f"sum W = {sum_board:.4f}")
    print(f"用 1/(4*pi): s={s_board_exact:.4f} m；板书用 1/12.56: s={s_board_1256:.4f} m")
    print(f"按板书初值 180 m: 180 - {s_board_1256:.4f} = "
          f"{180.0 - s_board_1256:.4f} m（板书 175.738 m）")
    print(f"若按题面初值 200 m: 200 - {s_board_1256:.4f} = "
          f"{200.0 - s_board_1256:.4f} m")

    # ------------------------------------------------------------------
    # 图 2：稳定流例题 (1)(2)（2.1）
    # ------------------------------------------------------------------
    line("图2 例题(1) 潜水完整井稳定流")
    e1 = unconfined_stable_flow(K=10.0, H=45.0, s_w=10.0,
                                R=1000.0, r_w=0.25)
    print(f"H={e1['H']:.1f} m, s_w={e1['s_w']:.1f} m, h_w={e1['h_w']:.1f} m, "
          f"r_w=0.25 m (直径500mm)")
    print(f"H^2-h_w^2={e1['H2_minus_hw2']:.0f}, "
          f"ln(R/r_w)=ln({e1['R_over_rw']:.0f})={e1['ln_R_over_rw']:.6f}")
    print(f"Q = pi*10*800/ln(4000) = {e1['Q']:.2f} m3/d "
          f"= {e1['Q'] / 86.4:.2f} L/s = {e1['Q'] / 86400:.5f} m3/s")

    line("图2 例题(2) 承压完整井稳定流")
    e2 = confined_stable_flow(K=25.0, M=30.0, s_w=9.0,
                              R=1000.0, r_w=0.25)
    print(f"T=K*M={e2['T']:.0f} m2/d, ln(R/r_w)={e2['ln_R_over_rw']:.6f}")
    print(f"Q = 2*pi*25*30*9/ln(4000) = {e2['Q']:.2f} m3/d "
          f"= {e2['Q'] / 86.4:.2f} L/s = {e2['Q'] / 86400:.5f} m3/s")

    # ------------------------------------------------------------------
    # 图 3：黑板题（2.2 非稳定流 Jacob）
    # ------------------------------------------------------------------
    line("图3 黑板题：T=1000 m2/d, mu*=0.001, Q=200 m3/d, r=50 m, t=10 d")
    d5 = theis_drawdown(Q=200.0, T=1000.0, S=0.001, r=50.0, t=10.0,
                        method="jacob")
    d5e = theis_drawdown(Q=200.0, T=1000.0, S=0.001, r=50.0, t=10.0,
                         method="exact")
    print(f"u = 50^2*0.001/(4*1000*10) = {d5['u']:.6e} (< 0.01, 雅可布适用)")
    print(f"W(u) = -gamma - ln u = {d5['W']:.6f}")
    print(f"Q/(4*pi*T) = {d5['Q_over_4piT']:.6f} m")
    print(f"s = {d5['s']:.4f} m")
    print(f"[对照] 级数精确 W={d5e['W']:.6f}, s={d5e['s']:.4f} m")
    d5t = jacob_drawdown_textbook(200.0, 1000.0, 0.001, 50.0, 10.0)
    print(f"[教材雅可布原式] a={d5t['a']:.0f} m2/d, 2.25at/r^2={d5t['X']:.0f}, "
          f"lg={d5t['lgX']:.6f}, 2.3Q/(4piT)={d5t['coef']:.6f} m, "
          f"s={d5t['s']:.5f} m")


if __name__ == "__main__":
    main()
