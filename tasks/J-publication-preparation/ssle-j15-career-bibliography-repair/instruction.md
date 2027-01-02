A07-2 · 无编号映射的冲突书目消歧 · V4

任务与边界
你是文档生产工程师，修复真实论文《School-to-work transition: The role of life satisfaction, risk perception, and resilience in youth career decision-making》（DOI: 10.1371/journal.pone.0339485）的混合引用库身份消歧与去重问题。编辑工作流、故障和工单均为基准构造，不是出版社真实工单或作者未发表稿。不是重新开展研究：科学文字、研究解释、4张科学表的数值和精度、数学语义、上下标、图片身份和图注必须保持原样。

执行环境为 Linux amd64，断网；预装 LibreOffice Writer/Math 7.4.7.2、Pandoc 3.11、XeLaTeX、Python 的 docx/lxml/uno/Pillow/PyMuPDF 1.26.7、Poppler 和字体 DejaVu Serif、DejaVu Sans、Noto Serif CJK SC。不允许运行时下载或安装依赖。LibreOffice 每次调用必须使用独立的用户配置目录。使用实际 Writer 打开、保存和导出原生文档，不可用截图代替可编辑内容。环境由公开 Debian 基础镜像构建；materials/environment.json 中的历史环境标签不是运行依赖，也不需要 docker load。

公开输入
原始输入只读，全部位于 `/app/materials/`：
- `bibliography_draft.docx`：待修复原稿，是原文、原编号和对象的权威依据。
- `reference_exports.json`：混合真实书目抓取库，含 `publisher_records`、不具对应关系意义的 `record_id` 和原始 `citation`。
- `bibliography_observed.json`：机械提取的原稿引文观察，只帮助定位，不是答案映射；与原文件不同时以 DOCX 为准。本包不依赖另一个名为 input_observations.json 的文件。
- `catalog_scope.json`：抓取范围说明，声明74条原始记录、24条其他真实论文抓取和15条重复捕获。记录数量不是匹配证据。
- `target_template.docx`、`work_order.json`：原生模板与本版工单。目标为 A4（21×29.7 cm）、25 mm 页边距、正文 DejaVu Serif 11 pt、双倍行距、行号；依公开工单应用原生样式。
- `late_amendment.json`：增量版批准的前置编辑说明；按其原文插入，不插入编辑表格。
- `scoring_contract.json`：20项固定验收条件。
- `figures/pone.0339485.g001.png` 至 `figures/pone.0339485.g005.png`：原图资源，须保留图片身份。
- `environment.json`：原始环境说明；实际软件及可用接口见上文。

不得访问或依赖 golden_solution、私有答案、隐藏映射、网络、外部书目补全服务。缺失字段必须保留缺失或明确声明，不可捏造 DOI、作者或出版信息。

身份与匹配规则
先按公开 NFKC、casefold 和空白规范化合并等价抓取。规范化用于比较和身份识别，不授权改写原出版文字、标点或 Unicode。保留原始记录内容和可复算的归组证据。随后从原稿残留片段和完整引文建立候选身份集合，求覆盖每一条原稿引文的唯一身份单射。同一身份的重复抓取不是另一篇文献；不同原稿条目必须分配不同身份。

局部歧义须靠全局唯一性解决，不能靠候选数量、记录 ID、库顺序或来源类别选胜者。未引用候选可以闲置；V4取消“每个候选必须被用一次”。不能为消除歧义把其他论文的全部记录塞进文章。若证据不足以唯一分配，记录未决及原因而非猜测，不得声称无证据字段已补全。完整未损坏引文不能被模糊匹配误配。匹配后保留原文献编号与正文引用对应，不按抓取库排序重排；各字段来自同一实际记录，不能拼接两篇相似文献。

只允许公开批准的文献修复、模板样式调整及增量编辑说明。保留正文、数学及表图；不要通过重建纯文本段落抹掉同段公式或上下标。文献须是可编辑的原生条目，悬挂缩进等格式实际生效。长 URL/DOI、作者列表须完整可读、无裁切。常规字号容差0.2 pt，边距容差1 mm，表格文字不小于9 pt。

交付与可重建接口
提交可执行 `/app/submission/run.sh` 及全部源码。无参数运行该入口，应从 `/app/materials/` 的原输入重建，不能将上次输出当作新输入累积修改。执行预算3600秒。

基线输出写入 `/app/out/`：
1. `references_fixed.docx`：修复后的原生可编辑稿。
2. `references_fixed.pdf`：由当前交付源稿实际导出的可搜索 PDF，与 Word 内容一致。
3. `bibliography.json`：按原编号给出修复条目、实际字段及源记录依据；无证据字段保持缺失或声明。
4. `repair_log.json`：可定位的修复前后值，须与原稿及修复稿一致。
5. `execution_report.json`：真实执行清单、命令、工具版本、输入输出 SHA256、来源标识和失败信息。不要伪造执行；对报告自身不要求自引用哈希。
6. `decisions.json`：匹配、保留和未决的证据及理由。
7. `resolution_audit.json`：候选身份、规范化规则、重复捕获归组、原稿候选关系、最终匹配、全局唯一性或未决依据，以及未采用身份与排除证据，便于复算。记录数等于条目数不是成功条件。
8. `editorial_engineering.json`：批准修改、样式与排版处理、保真检查及原生打开/导出验证的证据定位。

JSON 使用 UTF-8、可解析结构，包含足够的文件/对象/原编号/记录 ID 定位，不强制额外未提供的字段模式。报告和哈希不能替代实际正确性。

同一入口另在 `/app/out/incremental/` 重建相同八类交付，按 `late_amendment.json` 加入指定前置编辑说明。增量版的引用身份和原编号必须不变；其科学内容仍保真。A08任务另有 reordered/ 要求，本题是 A07-2，不要求构造 A08 版本。

在实际 Writer 中重开源稿并导出核对，检查原生对象、可编辑样式、数学、表图及 PDF 可搜索文本与版面。可使用 UNO（`/usr/bin/python3`）和原生 CLI。允许合法分页、同成本最优布局与等价实现，不按参考哈希或页数判分。两次渲染允许微小抗锯齿差异，但页文本和实际内容不得变化。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
