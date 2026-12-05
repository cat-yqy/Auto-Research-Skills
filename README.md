# ResearchClaw for Codex

把一个研究问题交给 `$researchclaw`，Codex 会把问题拆成可查证的假设，设计并实际运行实验，再根据证据决定继续写作、补实验或换假设。最后交付的稿件可以沿着主张、结果表和引文一路查回原始材料。

这套中文 Agent Skills 移植自 Aiming Lab 的 AutoResearchClaw，覆盖 **8 个阶段组、23 个步骤**。一个总控技能维护运行状态，五个专项技能负责研究工作。Python 助手负责可确定地重做的事，例如文献去重、检查点、统计汇总和交付包校验。研究指令直接由当前 Codex 执行。[上游仓库](https://github.com/aiming-lab/AutoResearchClaw) · [固定版本与实现对照](docs/upstream.md)

## 第一次使用

需要可发现 Agent Skills 的 Codex，以及 Python 3.10 或更新版本。运行助手使用 Python 标准库，检查点支持 Linux、macOS 和 WSL。在本仓库根目录启动 Codex 即可发现六个技能。

```bash
codex
```

在 **Codex 对话框**输入下面这段。这个例子停在一个可以立即检查的交接点。

```text
$researchclaw 用中文研究“浮点数相消时，逐项求和与 math.fsum 的误差如何随输入尺度变化”。
只做 01–03，运行目录用 runs/summation。把两种检索策略、纳排标准和可推翻的子问题写出来。
```

此时 `runs/summation/checkpoint.json` 保留运行状态。打开 01 的 `goal.md`、02 的 `problem_tree.md` 和 03 的 `search_plan.yaml` 即可检查产物。继续同一项目时可以换一个 Codex 会话。

```text
$researchclaw 恢复 runs/summation，执行文献检索和筛选。在 05 把入选依据与边界案例给我看，等我决定。
```

要从头运行整个项目，可以这样写。运行目录使用新名字。

```text
$researchclaw 在 runs/summation-full 完成浮点求和研究。用 full-auto，本机 CPU 实验限时 10 分钟。
可参考 examples/summation.py，用精确有理数作对照。交付中文 Markdown、可复跑代码与核验过的书目。
```

已有稿件或数据时可以直接点名专项技能。例如，`$researchclaw-analysis 用 logs/ 和 protocol.md 重算配对差，检查五个种子是否真正独立`，或 `$researchclaw-release 核对 draft.md 与 references.bib 的每条引用，给我原文定位及修订稿`。

## 安装到自己的项目

在本技能仓库运行以下命令，选一种安装范围。

```bash
# 链接到一个已存在的研究项目
python3 scripts/install.py --project /path/to/my-research

# 或供当前用户的多个项目使用
python3 scripts/install.py --user
```

项目安装写入 `<项目>/.agents/skills/`，用户安装写入 `~/.agents/skills/`。安装器为六个目录建立符号链接，重复执行会复用相同的链接。遇到同名技能会列出冲突路径。保留本仓库的位置，更新本仓库后链接便指向新版。使用自定义发现目录的 Codex 可传 `--dest /实际/skills/目录`。卸载时在目的目录移除安装器建立的六个符号链接即可。新开 Codex 会话，输入 `$researchclaw` 查看技能选择。如果未出现，核对启动目录、项目的信任设置和符号链接的目标。在其它项目试跑上述示例时，请给出本仓库 `examples/summation.py` 的实际路径。[Codex 技能发现说明](https://developers.openai.com/codex/skills/)

## 23 步如何衔接

| 组 | 步骤 | 在这里作出的决定与留下的证据 |
| --- | --- | --- |
| A 界定问题 | 01 定题与硬件画像 · 02 问题分解 | 明确比较对象、资源边界与可回答的问题，得到 `goal.md` 和问题树 |
| B 文献发现 | 03 检索策略 · 04 收集 · **05 筛选** · 06 提取 | 保存查询、来源和去重题录，给每一条纳排决定留理由，给每篇入选论文做带原文定位的卡片 |
| C 知识综合 | 07 综合 · 08 假设 | 比较支持与冲突证据，用最近邻研究检验空白，为假设写清预测与否证条件 |
| D 实验设计 | **09 设计** · 10 实现 · 11 资源规划 | 冻结公平对照与指标方向，检查实际入口，把预算分配到条件、数据划分与重复 |
| E 实验执行 | 12 运行 · 13 迭代 | 保存原始输出、运行账本、失败日志与选版理由。修复后按同一协议评价 |
| F 分析决策 | 14 结果分析 · **15 研究决策** | 重算有来源的结果，区分效应、不确定性和反例，选择 PROCEED、REFINE 或 PIVOT |
| G 论文写作 | 16 提纲 · 17 初稿 · 18 评审 · 19 修订 | 用主张清单连接正文与证据，保留不同评审视角、逐条回复和修订位置 |
| H 定稿交付 | **20 质量关** · 21 知识归档 · 22 本地导出 · **23 引文核验** | 交叉检查正文和结果，保留可复用经验，再使最终正文、书目、引文核验记录与图表一致 |

05、09、20 是常规质量关。拒绝分别回 04、08、16。在 15，研究者按证据选择下一步。`REFINE` 回 13，`PIVOT` 回 08，`PROCEED` 进入 16。可信的负结果可以继续写作。原子执行器的 REFINE 回到 12，`hep_ph` 在 10 增设计划审阅。每次返工都保留旧版本以及重新执行的原因。[阶段的输入与必需产物](.agents/skills/researchclaw/scripts/stages.py)

## 运行模式与研究类型

- **首次研究**默认 `gate-only`，在 05、09、20 等待人工决定。`co-pilot` 增加想法工作坊、基线选择和写作讨论，`full-auto` 由 Codex 连续执行科学检查。还可选择按阶段组、逐步或自定义检查点。自动模式同样核对证据与产物。
- **实证研究**默认 `empirical`。运行代码生成观测，账本里的文件路径和定位指回原始输出。主分析按条件、数据集、划分、指标和单位分组。离线可从本地论文导出与数据开始。在线助手按 OpenAlex、Semantic Scholar、arXiv 查询，可选密钥读自 `OPENALEX_API_KEY`、`S2_API_KEY`。数据源可用性和计算资源由项目环境决定。
- **综述或理论工作**使用 `--study documentary`。保留全部阶段编号，将中段交付改为提取或推导协议、已核对的证据条目及发现到证据的映射。
- **运行环境**可以是本机、用户配置的容器或现有领域执行器。用户选择 PDF 时需要可用的排版工具与样式。交付包在本地生成，外部投稿、Overleaf、Web 面板和集群调度属于单独集成。[上游能力与本包对应关系](docs/upstream.md)

## 恢复、审阅与取得交付包

日常使用可以直接让 Codex 操作。需要自己复核时，在仓库根目录执行以下只读命令。

```bash
FLOW=.agents/skills/researchclaw/scripts/flow.py
RUN=runs/summation
python3 "$FLOW" status "$RUN"
python3 "$FLOW" history "$RUN"
python3 "$FLOW" verify "$RUN"
```

`status` 会列出当前步骤、实际输入目录、必需产物、输出目录及版本号（如 `05.2`）。所有推进命令都使用当次完整的 `at`，待审版本还带内容摘要后缀，以免旧会话批准已改动的材料。在等待审阅的目录里改稿后先重新 `finish`，再审阅新版。改变已验收的研究条件时使用 `reopen`，下游将从新版本取数。可操作的示例见[运行手册](.agents/skills/researchclaw/references/operation.md)。

23 完成后运行 `python3 "$FLOW" bundle "$RUN"`。交付目录是 `RUN/deliverables/vN/`，其中 `N` 是第 23 步的版本。打开 `paper_final.md` 阅读，打开 `claims.jsonl`、`experiment_summary.json`（综述/理论为 `evidence_map.json`）和 `verification_report.json` 复核。`references.bib` 是核验版，`code/` 或 `materials/` 提供复现材料，`manifest.json` 保存交付文件的 SHA-256。图和可选的 PDF/LaTeX 从第 23 步核验后的版本收集。保留运行目录即可继续查原始记录和历次返工。

## 离线试跑与维护

下面的命令实际执行一个小型数值实验，通常几秒内即可检查数据从计算到汇总的路径。数据由代码确定性生成，精确参考值由 `Fraction` 计算。五组种子 × 两种输入尺度 × 两种方法，共 20 行观测。

```bash
DEMO=$(mktemp -d)
python3 examples/summation.py "$DEMO/observations"
python3 .agents/skills/researchclaw/scripts/evidence.py metrics --root "$DEMO" \
  "$DEMO/observations/measurements.jsonl" > "$DEMO/summary.json"
python3 - "$DEMO/summary.json" <<'PY'
import json
import sys
from pathlib import Path

for group in json.loads(Path(sys.argv[1]).read_text())["groups"]:
    print(group["dataset"], group["condition"], group["n"], group["mean"])
PY
```

对示例的固定输入，小尺度下两种方法的平均绝对误差都是 0。大尺度下逐项累加为 5.8，`math.fsum` 为 0。这一结果只指向示例中的输入顺序与尺度。运行全仓离线回归用 `python3 -m unittest discover -s tests -v`。

| 要改的内容 | 入口 |
| --- | --- |
| 阶段路由、审批和返工 | [总控技能](.agents/skills/researchclaw/SKILL.md) |
| 检索、筛选、证据卡和假设 | [文献与假设技能](.agents/skills/researchclaw-discovery/SKILL.md) |
| 对照设计、真实运行和修复 | [实验技能](.agents/skills/researchclaw-experiment/SKILL.md) |
| 统计与研究决策 | [分析技能](.agents/skills/researchclaw-analysis/SKILL.md) |
| 从提纲到回复审稿意见 | [写作技能](.agents/skills/researchclaw-writing/SKILL.md) |
| 质量关、核引与打包 | [交付技能](.agents/skills/researchclaw-release/SKILL.md) |

本仓库为独立的 Codex 适配，保留上游 Aiming Lab 的 MIT 许可与归属。研究中使用该方法时可引用 AutoResearchClaw 项目论文。[许可证](LICENSE) · [AutoResearchClaw 论文](https://arxiv.org/abs/2605.20025)
