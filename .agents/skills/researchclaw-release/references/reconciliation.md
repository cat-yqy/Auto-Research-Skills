# 核引及打包手册

从 22 的 `paper_final.md`、`references.bib` 建立全集，也查看正文有键但没有书目记录的条目。采用统一 Pandoc 方括号引用 `[@hoerl1970]` 或标准 LaTeX 引用命令，BibTeX 条目以单独一行的 `@类型{键,` 开始。若输入是编号制、作者年份纯文本、脚注或特殊宏，先建立可复查的键映射，保持正文中的归属。

1. **核实身份。** 优先用 DOI 查 Crossref，适用时查 DataCite。继续按题名查 OpenAlex、按标识符查 arXiv，必要时回退 Semantic Scholar 题名检索。看题名、作者、年份、版本、刊物。同一成果的预印本与正式版可能有不同年份和图表编号。可用已取得的机构题录或本地原文替代网络查询，记录原件路径、版本及具体页。检索失败保留失败原因，区分缺访问、元数据冲突和明确匹配了另一篇文章。
2. **核实支持关系。** 在正文定位每处引用，回原文确认这句话所说的人群、方法、假设和方向。书目匹配只能证明身份。找不到依据时限缩或删去主张，或补真正支持它的来源。保留移除条目的判断及理由。
3. **对齐最终版本。** 保留的键须同时出现在经核验的正文、书目和报告。替换旧键时记录旧键 replace 和新键 keep。确认最终图、引用和清单与导出格式一致。若有 LaTeX/PDF，用最终书目重建并检查未定义引用和图件缺失。若某个主要结论需改写，回 19。

有网络时可用 [lookup.py](../../researchclaw-discovery/scripts/lookup.py) 保存逐源查证结果。命令将匹配到的作者、年份、题名、标识符以及查询失败的原因写到标准输出。`metadata_match` 表示标准化题名和给定的标识字段匹配，仍要核对作者、版本和原文对本稿句子的支持。`needs_review` 或 `unresolved` 返回非零退出码，同时保留记录。

```bash
python3 "$LOOKUP" --title "The Accuracy of Floating Point Summation" \
  --doi 10.1137/0914050 --year 1993 > higham-identity.json
```

`verification_report.json` 的最小可用形状如下。`record` 是实际查过的元数据或原件，`support` 写实际核对的句子与原文位置。相同键支持多个表述时，可另加 `uses` 逐处记录。

```json
{
  "entries": [
    {"key":"hoerl1970","action":"keep","status":"verified","record":"https://doi.org/10.1080/00401706.1970.10488634","support":"示例字段，实际运行时填写本稿主张和已读原文定位"},
    {"key":"oldKey","action":"remove","status":"unresolved","reason":"作者同名，尚不能确认版本，已移除依赖此引文的表述"}
  ]
}
```

从专项技能单独运行一致性检查时，最后两个参数让它同时追查已经删掉的原始键。

```bash
python3 "$EVIDENCE" citations "$FINAL/paper_final_verified.md" "$FINAL/references_verified.bib" \
  "$FINAL/verification_report.json" --original-bib "$EXPORT/references.bib" \
  --original-paper "$EXPORT/paper_final.md"
```

`EVIDENCE` 是 [evidence.py](../../researchclaw/scripts/evidence.py)。该命令检查键、保留/移除决定和记录字段。实际查源由执行研究的 Codex 完成。完成受管运行后，`flow.py bundle RUN` 把 23 的正文和书目作为最终版本，并收集 22 的代码/材料、21 的归档索引、20 的质量报告、19 的主张清单、14 的结果和 23 的核验报告。最终图与排版文件仅从已核验的 23 版收集。`manifest.json` 记录交付文件 SHA-256。复现所需的大型原始材料按归档索引访问。
