"""地下水利用 —— 完整井稳定流/非稳定流与井群干扰计算工具

参考教材：《地下水利用》第 4 版，虎胆·吐马尔白 主编，
中国水利水电出版社，2008 年 8 月第 4 版（2020 年 6 月第 15 次印刷），
ISBN 978-7-5084-5822-9。

对应章节（仅列章名）：
    第 2 章 供水管井的出水量计算
        2.1 单井出水量的稳定流计算
        2.2 单井出水量的非稳定流计算
        2.4 井群干扰的出水量计算

单位约定：长度 m，时间 d（非稳定流也可用 s，但须与 T 的单位配套），
流量与 T、S 保持同一时间单位（如 m³/d、m²/d、m³/s、m²/s）。

核心公式：
    潜水完整井稳定流（Dupuit）：
        Q = pi * K * (H^2 - h_w^2) / ln(R / r_w)
          = pi * K * (2H - s_w) * s_w / ln(R / r_w)
    承压完整井稳定流（Thiem）：
        Q = 2 * pi * K * M * s_w / ln(R / r_w)
    承压完整井非稳定流（Theis）：
        s(r, t) = Q / (4 * pi * T) * W(u)
        u = r^2 * S / (4 * T * t)
        W(u) = E1(u) = -gamma - ln(u) + u - u^2/(2*2!) + u^3/(3*3!) - ...
    雅可布近似（u <= 0.01 时）：
        W(u) = -gamma - ln(u) = ln(2.25 * T * t / (r^2 * S))
    井群干扰（叠加原理）：
        s = sum(Q_i / (4 * pi * T) * W(u_i))
"""

import math

EULER_GAMMA = 0.5772156649015329


def unconfined_stable_flow(K: float, H: float, s_w: float,
                           R: float, r_w: float) -> dict:
    """潜水完整井稳定流 Dupuit 公式。

    参数：
        K   —— 渗透系数（m/d 等）
        H   —— 天然潜水含水层厚度（隔水底板至天然水位，m）
        s_w —— 井内水位降深（m）
        R   —— 影响半径（m）
        r_w —— 抽水井半径（m）
    返回：含 Q、h_w、R/r_w、ln(R/r_w)、H^2-h_w^2 的 dict。
    """
    if not (K > 0 and H > 0 and R > r_w > 0):
        raise ValueError("需满足 K>0、H>0、R>r_w>0")
    if not (0 < s_w < H):
        raise ValueError("潜水完整井降深需满足 0 < s_w < H")
    h_w = H - s_w
    delta_h2 = H * H - h_w * h_w
    ln_ratio = math.log(R / r_w)
    Q = math.pi * K * delta_h2 / ln_ratio
    return {
        "K": K, "H": H, "s_w": s_w, "R": R, "r_w": r_w,
        "h_w": h_w,
        "H2_minus_hw2": delta_h2,
        "R_over_rw": R / r_w,
        "ln_R_over_rw": ln_ratio,
        "Q": Q,
    }


def confined_stable_flow(K: float, M: float, s_w: float,
                         R: float, r_w: float) -> dict:
    """承压完整井稳定流 Thiem 公式：Q = 2*pi*K*M*s_w / ln(R/r_w)。"""
    if not (K > 0 and M > 0 and s_w > 0 and R > r_w > 0):
        raise ValueError("需满足 K>0、M>0、s_w>0、R>r_w>0")
    ln_ratio = math.log(R / r_w)
    Q = 2.0 * math.pi * K * M * s_w / ln_ratio
    return {
        "K": K, "M": M, "s_w": s_w, "R": R, "r_w": r_w,
        "T": K * M,
        "R_over_rw": R / r_w,
        "ln_R_over_rw": ln_ratio,
        "Q": Q,
    }


def theis_w(u: float, tol: float = 1e-15, max_terms: int = 200) -> float:
    """Theis 井函数 W(u) = E1(u)，级数展开。

    W(u) = -gamma - ln(u) - sum_{n=1..inf} (-u)^n / (n * n!)

    说明：级数对 u <= 1 收敛良好；本题 u 均远小于 0.1。
    """
    if u <= 0:
        raise ValueError("u 必须为正数")
    if u > 1.0:
        raise ValueError("本函数按小 u 级数实现，仅适用于 u <= 1")
    term = 1.0          # (-u)^n / n!，n=0 时为 1
    series = 0.0
    for n in range(1, max_terms + 1):
        term *= -u / n
        add = term / n
        series += add
        if abs(add) < tol * (1.0 + abs(series)):
            break
    return -EULER_GAMMA - math.log(u) - series


def jacob_w(u: float) -> float:
    """雅可布近似井函数：W(u) ≈ -gamma - ln(u)（要求 u 较小，宜 <= 0.01）。"""
    if u <= 0:
        raise ValueError("u 必须为正数")
    return -EULER_GAMMA - math.log(u)


def jacob_drawdown_textbook(Q: float, T: float, mu: float,
                            r: float, t: float) -> dict:
    """教材雅柯布原式：s = 2.3Q/(4πT)·lg(2.25at/r²)，a = T/μ*。

    对应《地下水利用》第 4 版第 2 章 2.2 节公式页；
    课件标注适用范围 u 小于 0.01~0.1。
    """
    if not (Q > 0 and T > 0 and mu > 0 and r > 0 and t > 0):
        raise ValueError("Q、T、μ*、r、t 均须为正数")
    a = T / mu
    X = 2.25 * a * t / (r * r)
    coef = 2.3 * Q / (4.0 * math.pi * T)
    return {
        "a": a,
        "u": r * r * mu / (4.0 * T * t),
        "X": X,
        "lgX": math.log10(X),
        "coef": coef,
        "s": coef * math.log10(X),
    }


def theis_drawdown(Q: float, T: float, S: float, r: float, t: float,
                   method: str = "exact") -> dict:
    """承压完整井非稳定流 Theis 降深（单井定流量）。

    参数：
        Q, T, S, r, t —— 流量、导水系数、贮水系数、距离、时间（单位配套）
        method —— "exact" 用级数 W(u)；"jacob" 用雅可布近似
    返回：s、u、W(u)、Q/(4*pi*T) 等。
    """
    if not (Q > 0 and T > 0 and S > 0 and r > 0 and t > 0):
        raise ValueError("Q、T、S、r、t 均须为正数")
    u = r * r * S / (4.0 * T * t)
    if method == "exact":
        W = theis_w(u)
    elif method == "jacob":
        W = jacob_w(u)
    else:
        raise ValueError("method 只能为 'exact' 或 'jacob'")
    coef = Q / (4.0 * math.pi * T)
    return {
        "Q": Q, "T": T, "S": S, "r": r, "t": t,
        "u": u, "W": W, "Q_over_4piT": coef, "s": coef * W,
    }


def theis_superposition(wells: list, T: float, S: float, t: float,
                        method: str = "exact") -> dict:
    """井群干扰叠加：wells 为 [(Q_i, r_i), ...]，同一时刻 t。

    返回每口井的 u、W 与总降深 s。
    """
    terms = []
    for Q_i, r_i in wells:
        d = theis_drawdown(Q_i, T, S, r_i, t, method=method)
        terms.append({
            "Q": Q_i, "r": r_i, "u": d["u"], "W": d["W"], "s": d["s"],
        })
    total_s = sum(term["s"] for term in terms)
    return {"terms": terms, "s_total": total_s}


def interpolate_w(u: float, table: dict) -> float:
    """按给定的 W(u) 表做线性插值（u 超范围时报错，不外推）。"""
    items = sorted(table.items())
    if u < items[0][0] or u > items[-1][0]:
        raise ValueError("u 超出 W(u) 表范围，不能外推")
    for (u1, w1), (u2, w2) in zip(items, items[1:]):
        if u1 <= u <= u2:
            if u == u1:
                return w1
            if u == u2:
                return w2
            return w1 + (w2 - w1) * (u - u1) / (u2 - u1)
    return items[-1][1]


def q_s_curvature(s_values, Q_values) -> list:
    """相邻降深点曲度值 n = (lg s2 - lg s1) / (lg Q2 - lg Q1)。

    判别口径：n=1 直线型；1<n<2 幂函数型；n=2 抛物线型；n>2 对数型。
    """
    out = []
    for i in range(len(s_values) - 1):
        s1, s2 = s_values[i], s_values[i + 1]
        Q1, Q2 = Q_values[i], Q_values[i + 1]
        out.append((math.log(s2) - math.log(s1)) / (math.log(Q2) - math.log(Q1)))
    return out


def linear_q_s_fit(s_values, Q_values) -> float:
    """直线型 Q = q * s 过原点最小二乘：q = sum(Q*s) / sum(s^2)。"""
    if len(s_values) != len(Q_values) or not s_values:
        raise ValueError("s 与 Q 序列长度须一致且非空")
    return sum(Q * s for s, Q in zip(s_values, Q_values)) / \
        sum(s * s for s in s_values)
