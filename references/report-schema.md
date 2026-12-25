# Report schema

Write from the paper’s perspective. Lead with the subject, method or finding. Use “本文” or “本研究” only when it helps clarify purpose or attribution. Avoid third-person narration such as “这篇综述” or “作者指出”. Preserve uncertainty and source-supported scope. Captions describe the image directly, without “原文 Fig. X：” source prefixes. Each labeled panel needs its own explanation in original order.

Use this schema once for every target paper. When several PDFs are supplied, use separate newly created per-paper workspaces and reports. Only compile them if explicitly requested.

## Document level

Optional collection title: a field topic or “文献调研”. It may appear once at the beginning of a compilation and is not a substitute for paper-level sections.

## Paper block

### Paper heading

Use a concise, natural Chinese academic title drawing on the supplied writing examples: identify the study object and its central topic or supported finding. Descriptive titles about response, performance, mechanism, design or modeling are valid; “effect of X on Y” is acceptable when clear and accurate. Questions, contrasts, metaphors and subtitles are optional, not a default hook. Preserve scope and avoid forced phrasing or exaggeration. Follow the title guidance in [example-writing-patterns.md](example-writing-patterns.md). The editable Chinese summary title is mandatory. Place a real English crop of the SCI paper’s first-page continuous journal/title/author block, including affiliations only when adjacent beneath it, following figure-analysis.md. Do not typeset separate “原题目/作者/期刊” introduction lines. Retain the full bibliographic citation at the end.

### 一、研究背景

Use exactly three connected body paragraphs: (1) the research/application problem and its context; (2) existing work and the unresolved gap; (3) how those findings lead to the paper’s focus, what the study actually compared or analyzed, and why that work matters. Use declarative prose rather than questions, an experimental plan, or a list of samples, instruments and analysis steps; put those details in methods. Ground all three in the source paper. Paragraph 2 must address the specific bottleneck raised in paragraph 1, and paragraph 3 must explain the research entry point that responds to paragraph 2’s gap. Do not invent gaps or present this paper’s new findings as established background. Maintain natural transitions, and do not add subheadings or mechanically split sentences to meet the count. Do not invent gaps or pad the background.

All papers use the same five numbered headings, including reviews. Follow [综述论文](reading-synthesis.md#综述论文) to distinguish the paper’s synthesis from experiments reported in cited studies. Retain the three evidence-based innovation paragraphs below. Never substitute future plans for innovations.

### 二、研究方法

Default to two groups: keep ALL material/specimen preparation, processing and fabrication together; keep the other experiments, characterization, simulations and data processing together, using short internal paragraphs. Omit an absent group. Do not split preparation across peer subsections or give each technique a heading. Group actual work into conceptual categories; use the decision table in [example-writing-patterns.md](example-writing-patterns.md). Default to “材料制备” when preparation exists; use “材料设计与制备” with explicit material or specimen design and preparation/machining. Specimen geometry, dimensions, configuration and loading-related design count as design; routine grouping alone does not establish design work. Omit preparation when absent. Name experimental, characterization and numerical categories only when the paper contains those activities. Use direct method–information statements (e.g. “采用XX方法，获得XX”) instead of narrating what the authors did. Put specific techniques in connected body paragraphs explaining their objects, measured information and purpose; do not turn instrument names into peer headings. Keep useful methodological explanations while removing generic padding.

Number method subsections 1, 2, 3 independently, never 2.1, 2.2. Keep each category to a concise paragraph where practical, covering actual work and essential conditions without tutorial detail.

Use zero, one or several original figures in methods according to what helps explain the study. Place each selected figure next to the relevant method. When no suitable image exists, describe the method in prose. No absence reason is required.

### 三、主要结论

Choose the number of findings from the paper’s substantive results; there is no target count. Follow the paper’s research progression and actual relationships between findings. Develop each finding in as many substantive paragraphs as needed. Select only useful supporting figures; include at least five distinct source figures in conclusions, excluding methods and title screenshots; do not count individual panels separately or duplicate images to meet the minimum. There is no per-finding quota. Do not invent findings or split one finding across headings to pad the list.

Restart result subsection numbering at 1, 2, 3, never 3.1, 3.2.

Order findings by their actual evidentiary relationships: observed changes, complementary evidence, supported explanation, and consequences or conditions where present. Preserve parallel findings and avoid invented causality. One finding may combine several figures. Each subsection contains:

1. a heading stating a concrete observed change, comparison, relationship or supported mechanism, not a generic method assessment;
2. a coherent account of the finding, relevant comparisons and supported interpretation, with order and phrasing chosen for the research narrative rather than a fixed sentence template;
3. supporting figures and captions near the relevant discussion; captions explain actual panels in source-label order, while prose references or discusses figures only as useful for understanding, without mandatory panel-by-panel coverage;

Integrate source-supported conditions into the relevant finding when they change its meaning; do not add a separate limitation item or reviewer commentary. This is a literature summary for research reading and communication. Keep source discrepancies, calculation audits and editorial doubts in review/memory; use the handling guidance in [content-self-review.md](content-self-review.md) when they affect accurate summarization.

Write comparisons as connected prose with the relevant conditions, baselines and outcomes. Do not add tables, table screenshots or a table field to the report.

Number figures by their actual appearance in the summary, starting at 1 with the first figure in either methods or conclusions. Exclude the title-area screenshot. Store source numbering separately in source_figure, and update all prose references when order changes.

In body prose, use full stops for independent complete judgments rather than chaining findings and explanations with semicolons. Retain semicolons where needed for complex parallel parameter groups or subfigure captions; never globally replace punctuation.

This section explains the paper's substantive findings and their relationships. Figure discussion supports those findings; neither caption paraphrases nor image-by-image narration replace the research account. Do not create a detached figure-analysis chapter by default.

### 四、创新点

List three concrete contributions. Open each with a specific contribution using 揭示了、提出了、明确了、阐明了 or 解释了 as warranted by the source. The verb must introduce an actual new relationship, strategy, evidence or explanation, not a list of research actions. Distinguish proposing a method from extending an existing model, and retain uncertainty in inferred mechanisms. Expand each into a compact paragraph stating the contribution, a supported distinction, and its specific significance where evidenced. Sentence count and order follow the content; 2–3 sentences is only a common length, not an acceptance criterion. Avoid slogans, speculative novelty, padding, and merely repeating result numbers. Use numbered points or short paragraphs, not bullet dots; make the boundaries between points obvious.

Before drafting, identify each contribution's baseline or unresolved problem as described in the source paper, the actual increment, and the evidence and specific value of that increment. Rewording three findings, listing tools, or presenting untested future suggestions is insufficient. Do not force every paper into method/mechanism/model categories. If three distinct contributions cannot be supported after rereading, disclose the shortfall instead of inventing novelty to satisfy the format.

### 五、引用格式

Give one exact citation for this paper only. Never place another paper's citation in this block.

“引用格式”指当前被总结论文自身的引用条目，不是固定范例，也不是该论文末尾参考文献列表中的条目。只模仿格式，不能复用范例中的作者、题名、期刊、年份或DOI。每次从当前PDF首页和出版信息提取原文作者（保持顺序）、完整原文题名、期刊、出版年份、卷（期）、页码或文章号、DOI，核对后填写。SCI英文论文保留英文书目信息，不能用自行拟定的中文总结题目替代原文题名。

书目段排列为“作者. 原文题名[J]. 期刊, 年, 卷(期): 页码或文章号.”，已核实的DOI另起末尾一段；这里仅说明字段顺序，不可原样放进成稿。用户明确指定其他引用样式时从其要求，引用对象始终不变。不得把收稿日期、版权日期直接当出版年份。未核实的卷期页码或DOI不得编造；必要时通过该论文DOI对应的出版商页面核实，仍无法确认则省略未核实字段并在交付说明中指出。

在report.json中填写citation_metadata，包含original_title、authors数组、journal、year（字符串），以及已核实的doi（有则填）。citation写最终完整条目。build会拒绝缺少元数据、题名或年份不匹配、遗漏已核实DOI的引用。该检查只能验证两者一致，不能替代与源PDF核对作者、期刊、卷期、页码及论文身份；不能为绕过检查而让元数据迎合错误引用。独立结构检查器validate_summary.py仅检查引用存在和年份，不证明引用对象正确。

## Explicitly requested multi-paper compilation order

```text
Document title (optional)
Paper 1 heading
  一、研究背景
  二、研究方法
  三、主要结论
  四、创新点
  五、引用格式
Paper 2 heading
  一、研究背景
  二、研究方法
  三、主要结论
  四、创新点
  五、引用格式
...
```

No paper may borrow a section, figure, or citation from a neighboring block.

For DOCX, apply the mandatory Chinese/Latin fonts, sizes and bold settings in [output-formats.md](output-formats.md). Semantic chapter level and Word style ID are mapped there; do not confuse the paper title with the first-level chapter headings.

Citation layout: place the bibliographic entry first, then a separate final paragraph beginning `DOI: ` with the verified DOI. Both use Times New Roman 12pt. In report.json, citation may contain a newline before the trailing DOI; the builder also separates an existing inline trailing DOI or doi.org URL automatically. Omit the DOI paragraph when no DOI is verified.
