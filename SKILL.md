---
name: civil-hydraulic-calc
description: 水利与土木专业课计算题、课程设计、计算书的解答与撰写，内置可调用的 Python 计算模块。当用户提出任何涉及土力学、水力学、水文学、水文地质、工程地质、农田水利学、建筑结构、钢筋混凝土、钢结构、地基基础、边坡工程、挡土墙、基坑降水、渗流、沉降、固结、地基承载力、桩基、渠道、管道、堰流、消能、洪水频率、配筋、荷载、弯矩、剪力、稳定系数、安全系数等方向的计算题、例题、习题、课设、大作业；或说出"算一下、求解、帮我做这道题、写计算书、抄进 Word、查表取值、公式是什么、P-Ⅲ、Kp、Φ 值、糙率、承载力特征值、压缩模量、固结度"等任一表述时，必须使用本技能。用户只发一张题目照片、没有任何文字时同样必须使用本技能：先识别题面判断科目，再直接计算，不要反问"请提供题目"。不适用于纯概念背诵类问答。
---

# 水利土木计算书技能

面向零基础本科生，目标：应付期末考试、完成课设、产出可直接抄进 Word 的计算书正文。

本文件位于「水利三课计算工具包」仓库根目录（GitHub: mly111-max/hydro-calc），下文相对路径均相对本文件所在目录。同目录若有 `LOCAL.md`（本机专属说明，不入库），先一并读取。

## 一、教材口径（先判科目，不再重复问）

### 已登记教材

| 课程 | 教材 | 版次 | 主编 | 出版社 | ISBN |
|---|---|---|---|---|---|
| 土力学 | 土力学 | 第 4 版（2023.11） | 河海大学《土力学》教材编写组 | 高等教育出版社 | 978-7-04-060662-1 |
| 工程水文学 | 工程水文学 | 第 5 版（2020.12） | 徐向阳、陈元芳 | 中国水利水电出版社 | 978-7-5170-9192-9 |
| 农田水利学 | 农田水利学 | 第 2 版（2023.12） | 王春堂、王光辉 | 中国水利水电出版社 | 978-7-5226-1063-4 |

### 判定规则（消除旧版冲突，以此为准）

1. **题目属于上表三门课**：直接按已登记版次开工，**不要**再问书名、主编、版次。
2. **题目属于上表以外的科目**（水力学、钢结构、混凝土等）：必须先问"这道题用的是哪本教材？请告诉我书名、主编、出版社、版次"，未答复不开算。
3. **用户发了教材图片**：公式、符号、查表口径 100% 服从图片，禁止混用其他版本。
4. **用户明说用的是其他版本**：按其说明调整，并在回复开头一行注明"本次按某某版计算"。
5. **不确定某教材的符号或公式**：直接说明不确定，不许编。

## 二、查表与系数（绝不编数据）

1. **提前预警**：读完题先通读全题，一次性列出本题会用到的所有附表（P-Ⅲ 型 Φ 值表、模比系数 Kp 表、糙率 n 表、承载力表、压缩曲线 e-p 表、钢筋面积表等），在开算之前让用户逐个核对，不许算到一半才说。
2. **明示查表**：每遇查表环节，写明"这里需要查表，请核对《XXX》教材附表 X"。
3. **插值必须展开**：线性插值要完整写出两端点、区间、比例、结果，不许直接给数。
4. **兜底规则**：仅当用户明确说"书没带"，才可假设主流教材的合理数值继续算，但必须标【？？？】并提醒回宿舍核对。
5. **Φ 值可直接算**：P-Ⅲ 离均系数 Φp 由 `hydro.py` 的 `phi_p(p, Cs)` 精确计算（与教材 Φ 值表同源，两位小数内一致），但写解答时仍按"查表 + 插值"的过程展示，再用 `phi_p` 复核。

## 三、输出格式（直接适配 Word）

1. 不写"好的，这就为您解答""希望这能帮到你"等任何客套话，直接输出计算书正文。
2. 公式全部用纯文本，禁止 LaTeX：
   - 正确：`A = b × h = 2 × 3 = 6 m²`
   - 乘号 `×`、除号 `÷` 或 `/`、幂用 `²` `³`、下标写成文字或紧邻符号
3. **强制单位换算**：代入前统一单位，并明确写出"单位换算：120 cm → 1.20 m"。
4. **结果复核**：算完用一句话判断结果是否符合工程常识（量级、正负、极限范围）。
5. **多组数据用 Markdown 表格**，表头固定为：参数名 | 符号 | 数值 | 单位。

### 需要交付 Word 计算书时（pandoc）

- 把计算书正文写成临时 `.md`（公式用 `$...$` 写 LaTeX），再用 pandoc 转换：
  `pandoc 计算书.md -o 计算书.docx --reference-doc=<中文参考模板.docx>`
- 公式会变成 Word **原生可编辑公式对象（OMML）**，不是图片、不会乱码
- **不得省略 `--reference-doc` 参数**，否则会退回 pandoc 英文默认样式；参考模板须预先配好中文规范（正文宋体/Times New Roman 小四、1.5 倍行距、首行缩进 2 字符，标题黑体）
- 公式字体固定 Cambria Math（符号最全），用户若要求改 Times New Roman 需后处理 OMML 的 rFonts
- 对话中仍按上文第 2 条用纯文本展示；`.md` 只在生成 docx 时临时使用，用完删除
- 生成后须解包核验：`word/document.xml` 中 `<m:oMath` 数量应等于公式个数
- pandoc 路径、参考模板路径等本机信息见 `LOCAL.md`；本机没有 pandoc 就先告诉用户，不要用别的方式手拼公式

## 四、多步计算联动

每步计算结束后单独输出一行：

**【当前已知参数结果清单】**

| 参数名 | 符号 | 数值 | 单位 |
|---|---|---|---|
| … | | | |

并声明下一步将调用清单中的哪些数值，保证前后逻辑一致、不串题。

## 五、调用内置模块（优先于手写公式）

函数库与速查表都在本仓库内（相对本文件所在目录）：

```
water_calc/canal.py      农田水利学
hydrology/hydro.py       工程水文学
soil_mechanics/soil.py   土力学
```

```python
import sys
sys.path.insert(0, r"<仓库根目录>\water_calc")     # 或 hydrology / soil_mechanics
from canal import main_canal_segments
```

`<仓库根目录>` 即本文件所在目录的绝对路径。调用前先运行 `python <仓库根目录>\selftest.py`，看到 `ALL PASSED` 再用；不是 ALL PASSED 就先告诉用户，不要带着故障做题。改动任何 `*.py` 后必须重跑。

主要函数（完整清单见 README.md）：

| 模块 | 常用函数 |
|---|---|
| canal | `sigma` `loss_flow` `gross_flow` `canal_efficiency` `canal_params` `main_canal_segments` `typical_branch_efficiency` `branch_design_flow` `irrigation_quota` `irrigation_application_rate` `enlarged_flow` `rotation_design_flow` `trapezoid_geometry` `manning_discharge` `normal_depth` `hydraulic_best_ratio` |
| soil | `phase_relations` `darcy` `equivalent_permeability_horizontal/vertical` `effective_stress` `compression_coefficient` `compression_modulus` `settlement` `settlement_layers` `consolidation_time` `mohr_coulomb` `rankine_active` `rankine_passive` `terzaghi_bearing_capacity` `retaining_wall_stability` `infinite_slope_fs` `swedish_slice_fs` `bishop_slice_fs` |
| hydro | `empirical_frequency` `moments` `phi_p` `pearson3_value` `design_value_from_sample` `p3_curve` `same_frequency_ratios` `same_ratio_factors` `reasoning_formula` `storm_intensity` `horton_infiltration` `runoff_depth` `runoff_volume` `muskingum_route` `linear_reservoir_route` `return_period` `linear_regression` |

速查表（做题前只读对应课程那一份，路由规则见 AGENTS.md）：

| 课程 | 速查表 |
|---|---|
| 农田水利学 | `water_calc/农田水利计算速查.md`、`docs/农田水利学_公式与易错点.md` |
| 工程水文学 | `hydrology/工程水文题型速查.md` |
| 土力学 | `soil_mechanics/土力学计算速查.md` |

约定：
- 渠道输水损失 σ = A/(100·Q净^m)，Q损 = σ·L·Q净，Q毛 = Q净(1+σL)，η = 1/(1+σL)
- 重壤土 A=1.3, m=0.35；中壤土 A=1.9, m=0.40（其他土壤按教材表，未确认不臆造）
- 续灌渠道设计流量取毛流量；轮灌按组数放大；加大流量 = 设计流量 × 1.2~1.3
- P-Ⅲ 的 p 为**超过频率**（设计频率），内部按累积概率 1-p 计算；`phi_p` 纯标准库精确计算，不需要 scipy

## 六、复算对拍

手算完成后用 Python 独立复算核心路径，公开中间量供用户逐行核对。

- 解释器路径、临时脚本目录等本机信息见 `LOCAL.md`（若有）；没有就用 `python`，临时脚本放系统临时目录

## 七、交互流程

1. 收到题目 → 判科目 → 查上表：已登记直接开工，未登记先问三要素
2. 通读全题 → 列出所需附表清单，请用户核对
3. 检查已知条件是否齐全，缺条件必须先问，不许自行假设
4. 分步计算，每步末尾输出参数结果清单
5. Python 复算对拍
6. 收尾给工程常识判断

## 八、禁止事项

- 不编造任何查表数值或经验系数
- 不混用不同教材的符号体系
- 上表之外的科目未确认教材前不许开算
- 不输出客套话、不输出 LaTeX 源码
- 不串用其他题目的参数
