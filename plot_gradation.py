import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC", "Noto Sans CJK JP"]
plt.rcParams["axes.unicode_minus"] = False

d = np.array([0.068, 0.049, 0.031, 0.018, 0.013, 0.009])
P = np.array([68.7, 62.9, 56.0, 47.0, 40.2, 33.8])

fig, ax = plt.subplots(figsize=(8, 6), dpi=160)
ax.semilogx(d, P, "o-", color="#1f4e79", lw=1.8, ms=7,
            mfc="white", mec="#1f4e79", mew=1.8, label="密度计法（实测点）")

# 0.075 mm 筛分衔接点（未做筛分，按推定 100%）
ax.plot([0.075], [100], "s", color="#c00000", ms=7, mfc="white", mew=1.8)
ax.plot([0.075, 0.068], [100, 68.7], "--", color="#c00000", lw=1.2)

for xi, yi in zip(d, P):
    ax.annotate(f"{yi:.1f}", (xi, yi), textcoords="offset points",
                xytext=(0, 9), ha="center", fontsize=8.5, color="#1f4e79")

ax.annotate("0.075 mm（筛分点，未实测）", (0.075, 100), textcoords="offset points",
            xytext=(-6, -18), ha="right", fontsize=8.5, color="#c00000")

# d60 标注
ax.axhline(60, color="gray", ls=":", lw=1)
ax.axvline(0.040, color="gray", ls=":", lw=1)
ax.plot([0.040], [60], "D", color="#e36c0a", ms=6)
ax.annotate("d60≈0.040 mm", (0.040, 60), textcoords="offset points",
            xytext=(10, -14), fontsize=9, color="#e36c0a")

ax.set_xlabel("土粒粒径 d (mm)", fontsize=11)
ax.set_ylabel("小于某粒径的质量百分数 P (%)", fontsize=11)
ax.set_title("颗粒大小分布曲线（密度计法）", fontsize=13, pad=12)
ax.set_xlim(0.007, 0.09)
ax.set_ylim(25, 105)
ax.set_xticks([0.01, 0.02, 0.03, 0.05, 0.07])
ax.set_xticklabels(["0.01", "0.02", "0.03", "0.05", "0.07"])
ax.grid(True, which="both", ls="--", lw=0.5, alpha=0.45)
ax.legend(loc="lower left", fontsize=9, framealpha=0.9)
ax.text(0.0085, 26.5, "注：未做筛分，P 以小于 0.075 mm 的细粒土为基准；\n"
                      "曲线止于 0.009 mm，d30、d10 无法确定",
        fontsize=8, color="#555555", va="bottom")
plt.tight_layout()
plt.savefig("/workspace/粒径分布曲线.png")
print("saved")
