# 从 AutoResearchClaw 到 Codex

阅读基线为 Aiming Lab 主分支提交 `be4ba4755bf1b52220f25e13b2293b5956590070`（2026-08-19）。下面的实现链接都指向这一提交。阶段名称和次序取自状态机，最小输入和产物取自契约，具体运行行为与例外按执行器和阶段实现核对。上游自带的 skill 库还包含按学科或工具注入提示的片段，本仓库的六个入口按研究任务划分。[固定快照][up] · [上游 README][readme] · [状态机][stages] · [契约][contracts] · [执行器][executor] · [上游内置 skills][builtin]

## 八个阶段组的来源

| 阶段组 | 上游值得保留的设计 | 在本包中如何落地 |
| --- | --- | --- |
| A · 定题 | 01 同时产出目标与硬件画像。草拟的基准/SOTA 需要后续查证。02 把主题拆为有优先级的可答问题。[01–02 实现][topic] | 先约定可观测结果、实际执行环境与预算，把用户提供材料作为起点。 |
| B · 文献 | 策略、收集、相关性与质量双筛、知识提取分开。搜索引擎跨源去重，严格筛选为空时第 06 步会暂停。[03–06 实现][lit] · [跨源搜索][search] | 用真实查询或本地导出，保留每条查询的结果/错误、每个候选的去留、每张卡的原文定位。 |
| C · 综合 | 从卡片找研究空白，再生成可否证假设。08 可查新、按角色开场与反驳，或 best-of-N 选择一整套候选。[07–08 实现][synth] · [辩论引擎][debate] · [锦标选择][tournament] | 写出区分竞争解释所需的观测。保存反证、评判依据及未消除的分歧，明确独立评审或单模型多视角。 |
| D · 设计 | 09 按领域选基准和指标。10 有实现、入口/导入检查、目标一致性及消融差异检查。11 依资源安排实验。[设计][design] · [代码实现][codegen] · [调度][execution] | 让假设、对照、指标与运行 ID 对得上。冻结评估器，先走真正入口做小规模测试，预算优先保障主要比较。 |
| E · 执行 | 12 实跑并检查可用测量。13 从已有代码和日志做 edit–run–evaluate，考虑方向、预算、部分完成和原子执行器。[12–13 实现][execution] · [执行器工厂][factory] | 原件、失败与排除记录同存。正式观测、烟雾测试和模拟占位值各有标记，保留版本与选版理由。 |
| F · 分析 | 汇总条件与重复，识别崩溃、无信号、缺对照等问题，再决定下一轮研究。原子执行器可按要求清单复核。[14–15 实现][analysis] · [实验诊断][diagnosis] · [实际回退逻辑][runner] | 汇总可从原始账本重算。PIVOT 退到假设，REFINE 保留假设并追加判别性测试。 |
| G · 写作 | 从认可的实验版本取得条件和数字，逐节写作，审阅方法与实证是否一致，修订后再查。上游可直接从已核验注册表构造结果表。[16–17 实现][writing] · [18–19 实现][review] · [数据注册表][registry] · [结果表][tables] | 把主张绑定到运行或文献位置。18 的不同评审视角要留下可验证的修改请求，19 逐条回复。 |
| H · 定稿 | 20 检查证据与评分，21 归档回顾，22 整理 Markdown/代码和可选排版，23 再做书目与相关性验证。[20–23 实现][review] · [引文解析与核验][verify] · [打包与迭代][runner] | 22 的导出用于核验。交付取 23 的最终正文、书目和已对齐的排版。归档索引、主张清单与证据汇总一同交付。 |

## 三种反馈各自改变什么

1. **实现反馈改代码。** 13 从日志判断错误或缺失的条件，改变实现后重新评价。上游在 14 后还能调用诊断与修复，对原子执行器则保留其整次任务的执行语义。[运行器][runner] · [诊断][diagnosis] · [修复][repair]
2. **研究反馈改实验或假设。** 15 的 `REFINE → 13`、`PIVOT → 08` 各自保留不同的投入，二者共享两次返工额度。上游原子执行模式的 REFINE 回 12。质量关失败和用户否决还各自有处理路径。[状态机][stages] · [运行器][runner]
3. **写作反馈改论证。** 上游另有可选的 `execute_iterative_pipeline`，将评审与质量分数带回 16，在达到目标分、改善趋稳或轮数耗尽时停止。跨项目则按阶段检索已有经验，将失效条件一起带入新项目。Codex 版把前者落实为版本化重开，把后者记录进 `archive.md`。[迭代循环][runner] · [经验提取][evolution] · [记忆检索][memory]

## 适配选择和上游差异

- **检查点与人机协作。** 上游有 gate、阶段末、共写等多种模式，以及会话、分支、超时、外部适配器。这里用文件和 Codex 对话承接人工决定。审批绑定到待审文件的摘要。`stage-NN/vK/` 保存历次尝试。`co-pilot` 选取固定的想法、基线和写作讨论点。`express` 的 08/09/20 来自上游 presets。默认模式在本包是 `gate-only`。[HITL 指南][hitl] · [预设实现][presets] · [状态机][stages]
- **证据强度。** 上游某些分支允许 LLM 生成候选、评分不足时降级导出，或达到返工上限后带警告继续。本包收录真实检索或用户原件，拒收无法回算的实测汇总，返工额度耗尽会留下待解决状态。上游把 21 视为可配置跳过的非关键步骤。这里将归档纳入完整交付的契约。用于验证代码的合成夹具可以明确标记，正式数值研究可以采用预先声明、实际执行的模拟设计。[收集实现][lit] · [质量关][review] · [上游配置][config] · [运行器][runner]
- **核引有两层。** 上游 README 概括了 arXiv、DOI、题名与相关性检查。该快照的 `verify_citations` 实现优先查 DOI/Crossref（可回退 DataCite），然后依次尝试 OpenAlex、arXiv ID、Semantic Scholar。网络失败及书目为空在上游有特定降级分支。本包由 Codex 核查身份与句子所需的原文支持，脚本再检查最终键集和处理记录。保留键必须明确核验，也能使用本地原件。[核验实现][verify] · [第 23 步][review]
- **领域和执行器。** 上游以 profile、提示适配器、提示库和可选 sandbox 注入术语、基准、结果形状及刊物。领域方法同样应体现在本包的 09、14 和 20。`hep_ph` 的 10 特殊关口及整次执行器的 12 回退保留。`documentary` 是本包显式的文献/理论路径，使用协议、证据条目和 finding → evidence 映射。[领域扩展指南][domains] · [阶段定义][stages] · [原子执行分支][execution]
- **视觉、基准与模型角色。** 上游的 BenchmarkAgent 做调研、挑选、获取、验证。FigureAgent 组织规划、生成绘图代码、渲染、批评和整合。辩论可在 08、14、18 使用，08/14 可拆开评分与合成。Codex 技能保留这些判断步骤，使用项目已有数据、绘图工具和获准的评审资源。[基准代理][bench] · [图件代理][fig] · [辩论说明][debatedoc]
- **平台服务。** Docker/SSH/Colab、OpenCode、OpenClaw/ACP、MetaClaw/PRM、A-Evolve、MCP/Web、Overleaf、通知、项目调度和持久知识库都另有实现。本包负责研究方法与本地交接。需要特定服务的工作可在已配置的上游运行环境中完成，将实际产物、版本和调用参数交回对应阶段。[上游使用说明][readme] · [执行器][factory] · [演化桥][metaclaw] · [配置示例][config]

上游项目论文为 *AutoResearchClaw: Self-Reinforcing Autonomous Research with Human-AI Collaboration*，引用信息见上游 README。许可为 MIT。[论文](https://arxiv.org/abs/2605.20025) · [上游许可][license]

[up]: https://github.com/aiming-lab/AutoResearchClaw/tree/be4ba4755bf1b52220f25e13b2293b5956590070
[readme]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/README.md
[stages]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/stages.py
[contracts]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/contracts.py
[executor]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/executor.py
[runner]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/runner.py
[topic]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/stage_impls/_topic.py
[lit]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/stage_impls/_literature.py
[search]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/literature/search.py
[synth]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/stage_impls/_synthesis.py
[debate]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/debate.py
[tournament]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/tournament.py
[design]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/stage_impls/_experiment_design.py
[codegen]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/stage_impls/_code_generation.py
[execution]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/stage_impls/_execution.py
[factory]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/experiment/factory.py
[analysis]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/stage_impls/_analysis.py
[diagnosis]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/experiment_diagnosis.py
[repair]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/experiment_repair.py
[writing]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/stage_impls/_paper_writing.py
[review]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/stage_impls/_review_publish.py
[registry]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/pipeline/verified_registry.py
[tables]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/templates/results_table_builder.py
[hitl]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/docs/HITL_GUIDE.md
[presets]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/hitl/presets.py
[verify]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/literature/verify.py
[domains]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/docs/DOMAIN_INTEGRATION_GUIDE.md
[bench]: https://github.com/aiming-lab/AutoResearchClaw/tree/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/agents/benchmark_agent
[fig]: https://github.com/aiming-lab/AutoResearchClaw/tree/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/agents/figure_agent
[debatedoc]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/docs/debate_engine.md
[evolution]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/evolution.py
[memory]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/memory/retriever.py
[builtin]: https://github.com/aiming-lab/AutoResearchClaw/tree/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/skills/builtin
[metaclaw]: https://github.com/aiming-lab/AutoResearchClaw/tree/be4ba4755bf1b52220f25e13b2293b5956590070/researchclaw/metaclaw_bridge
[config]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/config.researchclaw.example.yaml
[license]: https://github.com/aiming-lab/AutoResearchClaw/blob/be4ba4755bf1b52220f25e13b2293b5956590070/LICENSE
