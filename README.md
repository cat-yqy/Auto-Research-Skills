<h1 align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/cover-compact.png">
    <img src="docs/assets/cover.png" width="1200" alt="ResearchClaw for Codex · 6 个技能，23 个研究步骤">
  </picture>
</h1>

把一个研究问题交给 `$researchclaw`，Codex 会检索文献、编写并运行实验、分析结果，再把有证据支持的发现写成论文。你可以打开任意一次筛选的理由、查回论文里一个数字的原始记录，也可以关掉会话，第二天从同一处继续。

这套中文技能把 Aiming Lab 的 AutoResearchClaw 移植到 Codex。一个总控技能负责 8 个阶段组之间的交接，五个专项技能也可以单独调用。[上游项目](https://github.com/aiming-lab/AutoResearchClaw) · [源码与移植对照](docs/upstream.md)

**快速导航**　[安装与启动](#安装与启动) · [跟做一次研究](#跟做一次研究) · [离线实验](#离线实验) · [工作流与技能](#工作流与技能) · [常见问题](#常见问题)

## 安装与启动

准备 Git、Python **3.10 或更新版本**和 Codex CLI。以下命令适用于 Linux、macOS 和 Windows 的 WSL 终端。仓库自带的 Python 助手只用标准库。

<details>
<summary><b>首次安装或登录 Codex CLI</b></summary>

已有 npm 的机器可以在终端运行以下命令，按登录提示完成授权。其它安装方式见 [Codex CLI 官方指南](https://developers.openai.com/codex/cli/)。

```bash
npm install -g @openai/codex
codex login
```

</details>

```bash
git clone https://github.com/cat-yqy/Auto-Research-Skills.git
cd Auto-Research-Skills
python3 --version
codex --version
codex
```

在仓库根目录启动时，Codex 会从 `.agents/skills/` 发现六个技能。在 **Codex 对话框**输入 `$researchclaw` 可以查看匹配项，也可以直接粘贴下一节的第一段请求。出现 `git`、`python3` 等命令时，在**终端**运行。

<details>
<summary><b>在我自己的研究项目里使用</b></summary>

从刚克隆的技能仓库根目录执行。已有研究项目时，把 `PROJECT` 改成它的路径。

```bash
KIT="$PWD"
PROJECT="$HOME/research/summation-study"
mkdir -p "$PROJECT"
python3 "$KIT/scripts/install.py" --project "$PROJECT"
cd "$PROJECT"
codex
```

安装器会在目标项目的 `.agents/skills/` 建立六个符号链接。终端出现 `6 skills available` 即可进入项目。后面的示例如果提到 `examples/summation.py`，请告诉 Codex 它在原技能仓库中的完整路径。

若想在多个项目中使用，可从技能仓库运行 `python3 scripts/install.py --user`，技能会链接到 `~/.agents/skills/`。自定义发现目录使用 `--dest /实际/skills/目录`。请保留原仓库的位置，更新原仓库即可更新链接所指向的技能。卸载时删除目标目录中这六个符号链接即可。[Codex 的技能发现规则](https://developers.openai.com/codex/skills/)

</details>

## 跟做一次研究

同一批浮点数按顺序累加和用 `math.fsum` 求和，遇到大数相消时，误差相差多少？下面用 `runs/summation` 做一次比较，在文献筛选、实验设计和终稿质量三个环节审阅。每段对话都可以接着上一段使用。

### 从问题走到第 05 步，审阅文献

把下面这段贴进 **Codex 对话框**。

```text
$researchclaw 在 runs/summation 建一个中文实证研究，使用 gate-only 模式。
请研究输入尺度怎样影响逐项累加和 math.fsum 在相消时的绝对误差。
可以联网查原始论文，从 Higham（1993，DOI 10.1137/0914050）开始追查。
实验用本机 CPU，计算预算 10 分钟。先做到第 05 步，把入选清单、排除理由和最难判断的一篇给我看，等我审阅。
```

第一次到达 05 时，打开 `runs/summation/stage-05/v1/screening.jsonl` 看每篇为何入选或排除，打开同目录的 `shortlist.jsonl` 看保留下来的题录。审阅时区分直接比较求和算法的研究与介绍浮点运算基础的背景文献，再看清单里有多少篇能为实验提供具体对照。

<details>
<summary><b>在另一个终端检查运行到了哪里</b></summary>

从**同一个研究项目的根目录**运行。用 `--user` 安装时，把 `FLOW` 改为 `"$HOME/.agents/skills/researchclaw/scripts/flow.py"`。

```bash
FLOW=.agents/skills/researchclaw/scripts/flow.py
RUN=runs/summation
python3 "$FLOW" status "$RUN"
python3 "$FLOW" history "$RUN"
python3 "$FLOW" verify "$RUN"
```

到达第一个审阅点时，`stage` 为 `5`，`status` 为 `review`。`output_dir` 是本次待审的目录，`at` 形如 `05.1@…`，后缀标识这次看到的文件内容。`history` 可以查看返工原因，`verify` 会重新计算已接受产物和待审副本的摘要。

</details>

### 批准文献，在第 09 步看实验设计

如果清单能支撑这个问题，可以在同一对话中批准当前版本。

```text
我已审阅并同意当前 05 的筛选结果，请继续到 09。参考 examples/summation.py，
让两种方法使用完全相同的输入，以 Fraction 计算的精确和为参照。
请列出两个输入尺度、五个随机种子、主指标与运行预算，设计完成后等我审阅。
```

打开 09 的 `exp_plan.yaml`。这次比较应让**同一个种子同时用于两种方法**，固定输入顺序，记录尺度 `16` 和 `2**54`，用绝对误差作为主指标。若筛选漏掉了关键文献，在第 05 步就可以回复“退回 04，补查误差分析的原始论文并重新筛选”。重做会写入新的 `v2/`，前一轮的判断仍可查看。

### 执行实验，在第 20 步核对论文

确认两种方法的输入、预算和误差定义一致后，再批准运行。

```text
我批准当前 09 的设计。请按方案运行，保存逐次输入、精确和、估计值和绝对误差。
分析时把论文的主要数字连回原始 JSON。如果需要补测或调整假设，记录原因和版本。
证据足以成文时继续到 20，把修订稿、主张清单和质量报告交给我审阅。
```

在 20 打开 `quality_report.json`，再从 `status` 返回的 `inputs` 找到 19 的 `paper_revised.md`、`claims.jsonl` 和 14 的 `experiment_summary.json`。挑摘要中的一个数字，沿汇总里的 `observations → source / locator` 查回 12 或 13 的原始文件。下一节的离线实验展示了这条路径的一次实际结果。若 15 决定回到假设或实验，Codex 会从对应步骤重做，遇到人工审阅点会再次等待。

### 核验引用，拿到交付包

```text
我已核对当前 20 的主张和证据，同意通过。继续归档、导出和逐条核引。
请在 23 完成后打包，告诉我最终正文、复现代码、书目和引文核验报告的路径。
```

22 先导出稿件，23 对照来源核验正文与书目。完成后，在克隆的仓库或项目级安装的根目录运行下面的命令，会打印实际交付目录，例如 `runs/summation/deliverables/v1/`。用户级安装可以用上面定义的 `python3 "$FLOW" bundle "$RUN"`。

```bash
python3 .agents/skills/researchclaw/scripts/flow.py bundle runs/summation
```

| 想做什么 | 打开交付目录里的文件 |
| --- | --- |
| 阅读成稿 | `paper_final.md`。若项目要求排版且实际完成编译，另见 `typeset/` |
| 重现实验或核对数字 | `code/`、`experiment_summary.json`、`claims.jsonl`。原始文件按 `bundle_index.json` 回到运行目录查找 |
| 核对一句话引用了谁 | `references.bib` 给出最终书目，`verification_report.json` 记录保留、移除或替换及其依据 |
| 查看局限与归档 | `quality_report.json`、`archive.md`、`manifest.json` 分别保存质量判断、复盘和交付文件的 SHA-256 |

## 离线实验

想先看一次真实输出，可以单独跑仓库自带的求和实验。**从技能仓库根目录执行**。这个例子只需 Python 标准库，不依赖 Codex 登录、网络检索或 GPU。它会把原始 JSON、20 行测量记录和汇总表写入一个新的临时目录。[实验源码](examples/summation.py)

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

输出的四列依次是输入尺度、求和方法、种子数、平均绝对误差。

```text
large-scale fsum 5 0.0
large-scale sequential 5 5.8
small-scale fsum 5 0.0
small-scale sequential 5 0.0
```

![大尺度输入下，种子 0 至 4 的逐项累加绝对误差分别为 6、4、5、14、0，math.fsum 的五次误差均为 0。](docs/assets/summation-error.png)

**怎样复核图上的一个点？** 打开 `$DEMO/observations/raw/large-scale-sequential-0.json`。里面的 `exact_sum` 是 `134`，`estimate` 是 `140.0`，所以种子 0 的绝对误差是 `6.0`。五个点的平均值为 `5.8`。这些结果对应示例构造的输入和固定的相加顺序。

## 工作流与技能

在第 15 步，`PROCEED` 进入写作，`REFINE` 保留假设并补实验，`PIVOT` 返回假设阶段重新立题。即使假设被推翻，只要现有证据能回答问题，也可以写成负结果。

```mermaid
flowchart TD
    A["14 · 汇总实际观测"] --> D{"15 · 证据能回答问题吗？"}
    D -->|PROCEED| W["16 · 拟写论文提纲"]
    D -->|REFINE| R["13 · 修复或补测"]
    D -->|PIVOT| H["08 · 重新提出假设"]
```

普通实验的 `REFINE` 回 13，整次运行的原子执行器回 12。`REFINE` 和 `PIVOT` 共用两次自动返工额度。三个常规审阅点的退回目标分别是 **05 → 04、09 → 08、20 → 16**。`hep_ph` 在 10 增加一处计划审阅。[阶段契约](.agents/skills/researchclaw/scripts/stages.py)

<details>
<summary><b>展开全部 23 步与阶段产物</b></summary>

| 阶段组 | 步骤 | 可检查的产物 |
| --- | --- | --- |
| A · 界定问题 | 01 定题与硬件画像 · 02 问题分解 | `goal.md`、`hardware_profile.json`、`problem_tree.md` |
| B · 文献发现 | 03 检索策略 · 04 收集 · **05 筛选** · 06 提取 | 检索式、去重题录、筛选决定、带原文定位的文献卡 |
| C · 知识综合 | 07 综合 · 08 假设 | `synthesis.md`、`hypotheses.md`，含竞争解释与否证条件 |
| D · 实验设计 | **09 设计** · 10 实现 · 11 资源规划 | `exp_plan.yaml`、实验代码、资源与运行计划 |
| E · 实验执行 | 12 运行 · 13 迭代 | 原始输出、`measurements.jsonl`、修改与选版记录 |
| F · 分析决策 | 14 结果分析 · 15 研究决策 | 按条件汇总的观测、`analysis.md`、`decision.md` |
| G · 论文写作 | 16 提纲 · 17 初稿 · 18 评审 · 19 修订 | 正文、主张清单、不同视角的评审与逐条回复 |
| H · 定稿交付 | **20 质量关** · 21 归档 · 22 导出 · 23 引文核验 | 质量报告、归档索引、正文、经核验的书目与引文记录 |

</details>

| 你已有的材料或任务 | 在 Codex 中调用 |
| --- | --- |
| 从选题开始，或恢复一个 `runs/` 项目 | [$researchclaw](.agents/skills/researchclaw/SKILL.md) |
| 有论文、题录或主题，要筛选文献并提出假设 | [$researchclaw-discovery](.agents/skills/researchclaw-discovery/SKILL.md) |
| 有假设或方案，要准备对照、跑实验、保留日志 | [$researchclaw-experiment](.agents/skills/researchclaw-experiment/SKILL.md) |
| 有日志或证据，要重算结果并作研究决策 | [$researchclaw-analysis](.agents/skills/researchclaw-analysis/SKILL.md) |
| 有结果和文献卡，要起草、评审或修订论文 | [$researchclaw-writing](.agents/skills/researchclaw-writing/SKILL.md) |
| 有稿件和书目，要核引或制作交付包 | [$researchclaw-release](.agents/skills/researchclaw-release/SKILL.md) |

例如，把 `$researchclaw-analysis 用 logs/ 和 protocol.md 重算每个种子的配对差，指出缺失对照，并给出下一步建议` 粘贴到对话框，就能从已有日志开始。

<details>
<summary><b>选择审批模式、综述或理论研究</b></summary>

| 想怎样参与 | 建立运行时指定 |
| --- | --- |
| 只审筛选、实验设计和终稿 | `gate-only`（默认） |
| 让 Codex 连续完成科学检查 | `full-auto` |
| 一起推敲假设、基线和论文章节 | `co-pilot` |
| 每组结束或每一步都查看 | `checkpoint` 或 `step-by-step` |
| 只看 08、09、20，或自己选步骤 | `express`，或 `--mode custom --review-at 5,9,15,20` |

实证研究默认用 `empirical`。做综述或理论推导时，在初始请求写“使用 `documentary`，从我提供的文献或推导材料中取证”。中段交付提取协议和可定位的证据条目，最终包用 `materials/` 与 `evidence_map.json` 组织材料。需要接已有整次执行器时可指定 `--engine atomic`。已有容器、集群、Overleaf 或投稿系统按各自的项目配置集成。[运行手册](.agents/skills/researchclaw/references/operation.md) · [上游能力对照](docs/upstream.md)

</details>

## 常见问题

<details>
<summary><b>关闭 Codex 后，怎样恢复到同一个版本？</b></summary>

从原研究项目重新启动 Codex，输入 `$researchclaw 恢复 runs/summation，先检查 status 和 verify，告诉我上次停在哪里，再从当前步骤继续`。`working` 可接着处理，`review` 等待对当前版本的决定，`blocked` 先检查原因并修复缺项，`complete` 可以打包。运行状态在 `checkpoint.json`。

待审文件改动后，先让 Codex 对当前版重新 `finish`，再用新的完整 `at` 审阅。已通过的步骤要修改时，指定从最早受影响的阶段 `reopen`，旧版文件会保留。手动操作需要的 `approve`、`reject`、`resume` 和 `reopen` 命令见[运行手册](.agents/skills/researchclaw/references/operation.md)。

</details>

<details>
<summary><b>文献接口限流，或者我只能使用本地论文，怎么办？</b></summary>

查看第 04 步的 `search_log.json`，它逐条记录查询、来源与错误。线上助手可查 OpenAlex、Semantic Scholar、arXiv，按所用服务配置可选的 `OPENALEX_API_KEY` 或 `S2_API_KEY`。也可指定许可范围内的本地文件。

下面这条本地导入命令可以单独从技能仓库运行。

```bash
LIB=$(mktemp -d)
cat > "$LIB/library.jsonl" <<'JSONL'
{"title":"The Accuracy of Floating Point Summation","authors":["Nicholas J. Higham"],"year":1993,"doi":"10.1137/0914050","source":"local-library"}
JSONL
python3 .agents/skills/researchclaw-discovery/scripts/search.py \
  --import-jsonl "$LIB/library.jsonl" --out "$LIB/batch"
```

这条命令在 `batch/` 生成 `candidates.jsonl` 和 `search_log.json`。实际项目中，把题录文件和可读的 PDF 或摘要路径交给 Codex，并说明允许使用的来源。仅有题录时可做初筛，方法、结果及正文引文的支持关系仍需要查阅原件。[检索与提取手册](.agents/skills/researchclaw-discovery/references/literature.md)

</details>

<details>
<summary><b>技能没有出现，或安装器提示同名冲突</b></summary>

确认当前目录是技能仓库或已安装技能的研究项目，检查 `.agents/skills/researchclaw/SKILL.md` 是否能打开。用户级安装检查 `~/.agents/skills/`。如果移动过原仓库，检查符号链接的目标。安装器会打印同名冲突的完整路径，保留已有技能、选择合适的安装范围后再执行。安装完成后新开 Codex 会话，并检查本机 Codex 对该项目的信任设置。

</details>

**开发与归属**　运行 `python3 -m unittest discover -s tests -v` 可执行离线回归测试。项目使用 MIT 许可。头图中的龙虾研究员取自 Aiming Lab 的上游标识，实验图使用本仓库示例的实际输出。[许可证](LICENSE) · [上游标识](https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/image/logo.png) · [AutoResearchClaw 论文](https://arxiv.org/abs/2605.20025)
