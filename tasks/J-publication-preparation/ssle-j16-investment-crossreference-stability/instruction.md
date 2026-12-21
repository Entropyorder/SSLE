A08-1 · 脚注与引用的插入后稳定性 · V4

编辑任务与输入

你是文档生产工程师。修复真实论文 **Impact of financial literacy on household stock profit level in China**（DOI https://doi.org/10.1371/journal.pone.0296100）的基准加工稿。研究不是本题任务；科学文字、表格数值及其精度、公式语义和图像身份必须保真。编辑工单、故障和编辑说明是基准构造，不是出版社真实工单，也不是作者未发表稿。

公开输入位于 `/app/materials/`：

- `manual_notes.docx`：待加工原稿，包含八张科学表、手写注释及旧引用标记。
- `target_template.docx`：公开排版模板。
- `work_order.json`：本版工单、五条说明的原文及定位前缀、旧表引用标记、动态编号和重排规则。
- `crosslink_contract.json`：NOTEREF 导航的准确可见文字、位置和目标要求。
- `late_amendment.json`：追加版批准的非科学编辑说明和新增编辑表要求。
- `scoring_contract.json`：完整且唯一的二十个计分 ID 和权重。
- `environment.json`：公开字体及离线运行要求。其历史镜像标签不要求加载私有镜像；实际预装环境为下面说明的公共 Debian 构建。
- `input_observations.json`：构建时从所给 DOCX 机械提取的对象索引，非独立研究材料，也不含修复动作或正确答案。以原始 DOCX 和公开契约为准。

输入只读，不得用上次输出替代原输入。不得访问或使用 `golden_solution`。执行预算为 3600 秒；运行期间断网，不安装依赖、不下载字体。

必须完成的三版加工

1. **基线**：把工单列出的五条手写说明转换为真实 Word 脚注，保留各自完整原文、原宿主位置和自动编号。清理对应的旧 `[NOTE-*]`、`[CROSSREF-*]` 标记及旧文末重复注释，不误删科学正文、普通文献引用或其他内容。所有主表标题使用真实 `SEQ Table` 字段，表引用使用指向稳定表对象书签的真实 `REF`，不以写死的显示数字代替字段。
2. **脚注导航**：为每条原生脚注引用标记创建唯一成对书签，范围包围正文内的原生脚注引用标记，而非脚注正文。在每个宿主段落之后立即插入一个编辑导航段落，准确可见前缀为 `Editorial navigation: see note `，随后是指向上述书签的真实 `NOTEREF` 超链接字段。字段必须包含超链接开关，其缓存显示值是当前引用序号，不能是注释文字或旧 ID。书签名称可自定。不得合并不同脚注。保留宿主段中已有数学、表 REF、run 属性及嵌套结构，导航必须实际可定位。
3. **追加版 incremental**：从原输入经同一加工入口重建；按 `late_amendment.json` 加入批准的编辑说明，并在原科学表之前插入编辑表。新增表必须明确为非科学编辑内容，不引入研究结果；表内可使用所给编辑说明，不另造科学数据。原科学表编号及其所有引用加一，仍指向原对象。重新计算字段及脚注导航值。
4. **重排版 reordered**：在追加变体基础上，把最后一张原科学表及其标题、表注一起移到第一张原科学表之前；新增编辑表仍在原科学表之前。不要内部重排行列或更改数值。按新顺序更新全部 SEQ/REF 和 NOTEREF 缓存，引用按稳定原对象身份绑定，不能按旧显示编号猜测。

三版科学内容保持相同，只有公开批准的转换、编辑导航、追加内容、移动与排版改变允许出现。所有八张原科学表均须保留。报告应说明原对象到各版编号、书签及字段的对应。

原生软件与排版

Linux amd64 运行环境提供 LibreOffice Writer/Math **7.4.7.2**、`/usr/bin/python3`（含 `uno`、`docx`、`lxml`、Pillow）、Pandoc **3.11**、XeLaTeX、Poppler、PyMuPDF **1.26.7** 及 DejaVu Serif、DejaVu Sans、Noto Serif CJK SC。使用隔离的 LibreOffice 用户配置目录，避免不同调用共享正在运行的实例。

必须交付可编辑原生 DOCX，并用指定 Writer 实际打开、更新/保存和检查原生文件及其渲染；不能用截图、PDF 或 JSON 取代原生文档。PDF 必须从各版当前 DOCX/TeX 生成，且与该版 DOCX 内容一致；使用 TeX 中间表示不免除原生 DOCX 的字段和脚注义务。

公开目标为 A4（21 × 29.7 cm）、DejaVu Serif 正文 11 pt、双倍行距、四边距 25 mm、有行号，结合公开模板实施。常规字号容差 0.2 pt、边距容差 1 mm；表格不得小于 9 pt。长表标题、表注、跨页重复表头和数值须完整可读；脚注须在对应引用页正常呈现，不被页脚或表格遮挡。允许合法分页、同成本最优布局和等价实现，不以参考哈希或私有页数判分。两次 PDF 渲染允许微小抗锯齿差异，页文本和实际内容不得变化。

交付接口

提交可执行的 `/app/submission/run.sh` 及全部源码；无参数运行该入口应从原输入重建三版，重复执行不能叠加上次产物。不得仅交三个预制样例。

相对 `/app/out/` 必须有：

- `linked.docx`、`linked.pdf`（基线）；
- `incremental/linked.docx`、`incremental/linked.pdf`（追加版）；
- `reordered/linked.docx`、`reordered/linked.pdf`（追加后移动版）；
- `link_map.json`、`execution_report.json`、`decisions.json`、`resolution_audit.json`、`editorial_engineering.json`。

JSON 为可解析、可复核的真实证据，不要求未公开的键名。`link_map` 与 `resolution_audit` 应明确旧对象到三版新编号/目标的关系；`execution_report` 应给各版实际输入、输出清单及实际执行日志定位；`decisions` 应记录处理边界和实际编辑选择；`editorial_engineering` 应记录字段、原生脚注/书签、渲染及保真验证的工程过程。可另附实际日志、对象索引或检查记录。报告、哈希或返回码不能代替文档内的语义正确性。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
