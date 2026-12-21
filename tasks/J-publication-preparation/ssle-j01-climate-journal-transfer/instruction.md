A01-1 · 冲突模板与出版双版本

任务
你是文档生产工程师。请把给定的科学论文和编辑工单制作成可重复、离线运行的期刊转投包。论文研究文字、表格数据与精度、公式语义、图像身份和引文顺序必须保真；本工单和编辑材料是基准构造，不得冒称出版社真实工单，也不是重新开展研究。不得读取或依赖私有 `golden_solution`。

论文对象是《Are climate change perceptions related with plastic policy support? Effects of climate change skepticism, guilt, and efficacy on the acceptance of the plastic tax》（DOI `10.1371/journal.pone.0337327`）。工作目录中 `/app/materials/` 是唯一公开输入目录。Linux amd64、执行阶段断网；必须通过公开入口从原始输入重建，不能把上次输出当作新的输入叠加。

输入
请先核对原始文件而不是仅凭文件名推断结构。输入包括：

- `/app/materials/journal_A.docx`：论文/稿件源文档；
- `/app/materials/target_template.docx`：目标模板；
- `/app/materials/work_order.json`：当前工单；
- `/app/materials/layout_budget.json`：版面预算和全局联动约束；
- `/app/materials/late_amendment.json`：追加版编辑说明；
- `/app/materials/journal_notices.json`：公告状态与权威级规则；
- `/app/materials/environment.json`：公开运行环境参数；
- `/app/materials/scoring_contract.json`：固定验收契约；
- `/app/materials/figures/pone.0337327.g001.png` 至 `g011.png`：随输入提供的图像资源。

这些文件的内容、版本和路径必须保留。`input_observations.json`（如被提供）只能帮助定位对象，不能代替原始文件。不要下载、生成或使用私有参考答案、独立评分器或未声明的替代论文。

工单边界
科学表共 3 张。横向表上限为 1；每次正文与表或相邻表之间的方向转换成本为 25；关联表对（从 0 起）是 `[[1, 2]]`。保留原字宽成本，并加入首尾纵向正文及相邻科学表的方向切换成本；关联表必须同方向且同字号；横向表最多连续 2 张。布局选择是全稿联合选择，不能逐表贪心。固定字宽模型只是成本目标，最终还要做真实页面可读性核验。若输入工单/预算对上述数字提供更具体的同义表达，以其有效字段为准，但不得降低这些约束。

按公告状态和权威级解析目标版式：未批准的新草案不得覆盖已签字规范。恢复真实标题时使用有效 outline 层级，不能让误导性的 `LocalBody` 名称决定语义。只允许公开批准的编辑修改；不得删列、改写科学文字、改变表格值/精度、置信区间、缺值、合并关系、数学含义或图像身份来降低成本。保留原有斜体、加粗、上下标和公式语义，即使要清除字体覆盖。保留正文、引文、参考文献及其顺序；合法分页不算改写。每个图实例必须仍与对应图注关联。

交付物和入口
公开入口是 `/app/submission/run.sh`，源码也放在 `/app/submission/`。入口从干净输出目录和原始 `/app/materials/` 开始，且应幂等、离线运行。相对 `/app/out/` 的基线必须产生：

- `manuscript.docx` 与由该当前 DOCX 渲染得到的 `manuscript.pdf`；
- `execution_report.json`、`decisions.json`、`resolution_audit.json`、`editorial_engineering.json`；
- `proof.docx` 与由该当前 proof DOCX 渲染得到的 `proof.pdf`。

同一入口还必须重建 `incremental/` 追加版：依据 `late_amendment.json` 加入指定编辑说明，并再次执行同一方向预算、关联表、字号、页边距和可读性规则。不得把基线输出作为追加版输入。A08 若在工单中指定，另产生 `reordered/` 版本。每个版本的字段和页码必须动态有效；新增节或前置内容后不能使原字段失效。

审稿稿和校样稿的正文大小、行距及行号按公开要求形成差异，但两版科学内容必须相同，不能通过删内容缩短校样。常规字号容差为 0.2pt、边距容差为 1mm，表格不得小于 9pt。所有实际 Word 表格属性、字体和列宽必须落地到文档；宽表的末列、表注和长单词须在渲染页上可读；跨页长表须重复正确的层级表头，不能把首个数据行当作表头。PDF 必须由相应当前 DOCX/TeX 生成，不能混用上一轮产物；不要求私有参考页数或哈希完全一致。

离线与实现边界
运行依赖、字体、Writer/Math、Pandoc、XeLaTeX 及 PDF 分析库必须由环境在构建时提供，执行阶段不得联网。使用 LibreOffice Writer/Math 的原生 DOCX/ODT/PDF 能力；不能用截图替代原生文档。每次 LibreOffice 调用使用隔离用户 profile。提交前重新从原始输入运行，清理输出目录并保存真实执行时间、输入/输出哈希、版本和证据路径。不能访问 `/app/golden_solution`，不能把私有作者文件当作输入。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
