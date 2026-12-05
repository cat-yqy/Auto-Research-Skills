# 运行与证据协议

## 冻结主要比较

`exp_plan.yaml` 中将 `hypothesis_id` 关联到对照、干预、主指标、单位、方向和可推翻阈值。记录数据版本与划分清单、随机种子/独立实验单位、每组调参预算、次要与探索性终点、重复和推断规则。为每次计划运行赋予唯一 ID。测试集只按冻结的评价规则使用，挑选版本用验证数据。对小样本、观察性数据或数值求解器，分别注明抽样单元、混杂因素或收敛判据。

10 的实验说明给出一条从干净目录可复跑的命令。先执行小输入并检查真实输入形状、配置分支和单位，再按 11 的资源预算运行对应的正式任务。若应用上游的基准选择思路，依次调查可获得的候选、挑选与假设相符的对照、取得数据并核对版本，最后测试加载器与评价器。领域有解析解或强传统基线时，将其纳入比较。

## 记录可追溯的观测

每个规范化账本都是 JSONL。一个成功观测行对应一个数据集、划分、条件、指标、单位和独立重复。同一重复可以报告多种指标。在同一账本目录下保留实际程序输出。`source` 是相对于账本目录的文件路径，`locator` 指向该文件中的字段、表格或行。对 JSON 原件，脚本按点分路径（如 `metrics.mae`）或 JSON Pointer（如 `/scores/0/mae`）读出数值并核对。其它格式由分析者按记录位置复核。下列数值仅示范格式。

```json
{"dataset":"demo-v1","split":"test","condition":"baseline","metric":"mae","unit":"target-units","replicate":"seed-1","value":1.25,"kind":"measured","status":"ok","source":"raw/seed-1.json","locator":"metrics.mae"}
{"kind":"smoke","status":"ok","reason":"快速入口检查，仅用于验证数据加载"}
{"kind":"measured","status":"failed","reason":"repeat-2 在写出结局前超时，见 raw/timeout.log"}
```

`kind` 可取 `measured / smoke / simulated`，`status` 可取 `ok / partial / failed`。只有 measured + ok 进入汇总，其余行保留原因。正式执行规定的数值模拟，保存了原始观测且问题本身针对该模拟时，可以按 measured 记录。明确限定模型、生成分布和适用范围。管线演练产生的占位数或调试值归入 simulated/smoke。

12 的首份账本固定为 `runs/measurements.jsonl`。13 若增加独立观测，另存 `runs/measurements.jsonl` 和该目录下的原始输出。若完全重新执行预设比较，则交给 14 一份完整的重跑账本并说明选择依据。保留未选批次。避免跨条件混并同一重复或挑选测试集上的最高分。原始文件的收集、字段的抄录和代码行为仍须实际核对。

## 诊断、修复与适配

先分辨依赖缺失、资源耗尽、错误划分、整组缺失、非有限数、重复种子和评价器缺陷。对 NaN/Inf 查首个坏值，对恒定输出查实际分支及标签，对部分成功按完成条件报告。为修复保存最小复现场景和失败日志，固定评估协议后重跑受影响的完整比较。如果需要改变主要指标或结论范围，重开 09 并重新审批。

`--engine atomic` 表示已有执行器可按计划完成整个实验。10 写 `execution_plan.md`（`hep_ph` 写 `collider_plan.md`）及 `experiment_spec.md`。列出输入、交付格式、资源、领域物理量/单位和要求清单。12 保留执行器原始结果并规范为同一账本。13 的 `refinement_log.json` 解释原子执行方式，`experiment_final/` 放实际使用的计划、配置与重跑入口。15 要求 REFINE 时回 12，把失败的要求及已有工作空间交给该执行器。专用运行环境和凭据由项目提供。

`--study documentary` 将 09 用于预设提取、比较或证明复核协议，10 交 `protocol.md`，11 计划材料访问和复核时间，12 交 `evidence.jsonl`，13 复查歧义并交 `refinement_log.json`、`protocol_final.md`。每个条目给 `id, claim, source, locator, status`。复核成功标 `checked`，尚有歧义标 `uncertain`。文献给具体版本与页/表，证明给引理、假设和推导位置。13 可在本步 `evidence.jsonl` 补充新 ID，并在日志中说明新增或替代了什么。14 可以引用两个阶段当前认可版中的 checked 条目。
