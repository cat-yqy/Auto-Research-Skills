# 检索与提取手册

03 为每个子问题列一行 `question_id / source / query / filters / reason`。将覆盖面优先的概念检索与精确的作者、方法名或引文追踪搭配使用。把最近邻方法、经典基线、纠正原结论的后续研究都纳入候选。区分检索预算与证据饱和。

## 真实检索或本地导入

在本技能目录找到 `scripts/search.py`。以下命令从当前项目运行，`OUT` 可取 04 的输出目录。

```bash
python3 "$SEARCH" --query "ridge regression collinear predictors" \
  --query "ridge regression prediction variance" --limit 8 --out "$OUT"
python3 "$SEARCH" --import-jsonl library.jsonl --out batch-local
```

默认依次查 OpenAlex、Semantic Scholar、arXiv，每条查询每源取一页。可用 `--sources openalex arxiv` 选择来源。OpenAlex 和 S2 的可选密钥分别读 `OPENALEX_API_KEY`、`S2_API_KEY`。服务的认证与配额取决于当前帐号。查看 `search_log.json` 的每次请求及状态。限流、超时和结果为空需要分别记录。需要翻页、受控词表或专科数据库时，通过实际可用的接口补搜，把导出转成同样格式。下一批用新目录，`--import-jsonl` 可重复，以便合并已有批次。全程离线时只提供 `--import-jsonl`。

每行一篇，导入至少给 `title` 和 `doi`、`arxiv`、`url` 中之一。本地文档可将可追溯的文件路径放入 `url`。`authors` 使用姓名字符串数组。可保留来源系统的 `id`、`source`。下面这条真实题录可用作格式样例，全文的证据还需另行阅读。

```json
{"title":"Ridge Regression: Biased Estimation for Nonorthogonal Problems","authors":["Arthur E. Hoerl","Robert W. Kennard"],"year":1970,"doi":"10.1080/00401706.1970.10488634","source":"user-library"}
```

脚本优先匹配 DOI 或 arXiv ID，再比对规范化题名、年份和第一作者。对疑似预印本与期刊版本，查看作者、数据集、结果差异后决定合并或分别保留。模型提议的参考文献可作为待搜索的题名线索。以候选记录中的来源标识或本地原件支持纳入决定。

若手头已有题名和 DOI，可用 `python3 "$LOOKUP" --title "The Accuracy of Floating Point Summation" --doi 10.1137/0914050` 检查书目身份。`LOOKUP` 是本技能的 [lookup.py](../scripts/lookup.py)。它返回实际命中的题名、作者、年份、标识符和查证路径，供筛选记录引用。

## 筛选和证据卡

`screening.jsonl` 需覆盖每个候选 ID 一次。`shortlist.jsonl` 保留所有入选项的原题录、原 ID 和来源。审核依据可以引用预设排除代码，也要让读者看懂剔除原因。

```json
{"id":"library-17","decision":"include","reason":"直接比较岭回归和最小二乘预测误差，评估过程可定位","access":"full_text"}
```

用 `cards/<本地安全文件名>.md` 保存每篇的稳定 ID、正式题名/作者、版本/标识符、原文位置、研究问题、方法、比较组、数据、测量单位、结论、局限及可复用条件。若报告数值，连同研究对象、比较条件和不确定性一起摘录。后续写综述或引言时以此定位原文。

07 的证据矩阵以研究问题为行，列出支持及反对的卡片 ID、可比性、已知限制和待判别解释。08 的假设至少写出一个会使研究者放弃当前解释的结果。查新时保留最接近论文和替代解释。检索范围限定了“未见该比较”可涵盖的语料。
