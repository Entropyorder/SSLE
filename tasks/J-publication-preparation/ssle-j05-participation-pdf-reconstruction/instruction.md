A03-3 · 只依据 PDF 的原生结构恢复 · V4

任务与来源
你是文档生产工程师，依据所给 PDF 恢复真实论文 **Perceived social contribution and its associations with political participation**（DOI 10.1371/journal.pone.0330385）的可编辑文章。研究内容来自该论文；编辑工作流、故障和拼版是本基准构造，不是出版社真实工单，也不是作者未发表稿。任务不是重新开展研究；科学文字、表格数值与精度、数学语义和图像身份必须保真。

Linux amd64，执行阶段断网，时限 3600 秒。预装 LibreOffice Writer/Math **7.4.7.2**、Pandoc、XeLaTeX、字体、PDF 分析库。使用 `/usr/bin/python3`（docx、uno、lxml、PIL、fitz/pymupdf 1.26.7）。Writer 每次调用用独立用户配置目录，例如 `-env:UserInstallation=file:///tmp/unique-profile`。不得运行时下载或安装依赖。

公开输入及闭包
`/app/materials/` 包含：

- `target_layout.pdf`：混合旋转印刷拼版，是唯一科学全文来源，不是可直接提交的目标稿。
- `press_sheet_spec.json`：各印张物理裁切框、沟槽和旋转。不给逻辑页映射。
- `work_order.json`：当前工单、目标版式及输出清单。
- `late_amendment.json`：唯一批准的追加说明。
- `scoring_contract.json`：固定 20 个计分 ID、权重和条件。
- `environment.json`：所给运行环境说明，其历史镜像标签不是要下载的输入；当前环境以公开 Debian 基底安装指定 Writer、字体及 PDF 引擎。

未提供独立原图目录时从 PDF 原生对象恢复图片。`input_observations.json` 不在本版提供文件清单内；若其他运行接口提供机械观察，它只能帮助定位，不能替代原始文件证据。不得另取出版社 XML、Word、网页全文、旧全文或私有参考稿。不得访问 `golden_solution`、私有评分资料或旧答案。

完整恢复要求
PDF 含旋转方向不同、沟槽宽度不同、叶页顺序打乱的印刷拼版，共 **36 个逻辑叶页**，论文含 **2 张科学表**。按裁切区域实际可见 **PRESS LEAF** 标识恢复完整连续叶页，再恢复文章阅读顺序。不能按 PDF 存储页序、旋转后的视觉位置、固定左右顺序或无证据手写映射拼接。裁切表仅给物理尺寸。末尾空白印位（如有）不是缺页，不得伪造内容。

恢复全文、原生表格、段落、标题、数学、原图、图注、引用和文献：

- 科学文字完整且顺序正确；合理连接排版换行、跨栏及跨叶页段落，不得每行一个段落或把正文拼入表格。
- 两张科学表必须可编辑，数值、区间、精度和单元格归属正确。续表不丢行、不重复数据；重复表头不是新数据。按可见线框/内容恢复多级表头、合并单元格和分组跨度，不能扁平化到失去关系。
- 标题按原视觉/语义层级使用 Word 原生样式；保持斜体、粗体、上下标含义和可恢复数学对象，不得仅复制纯文本或将整页/整表栅格化。
- 原图面板、图例和内容完整，不以整页截图替代；图题图注位于正确原图旁，不随双栏顺序串位。
- 引用及文献条目顺序完整，不将双栏末尾条目穿插正文。
- 输入 PRESS LEAF、行号、页码是排版辅助，不能混入科学正文；科学数字须保留。目标稿新行号应为原生排版功能而非正文文本。

输出与执行接口
提交 `/app/submission/run.sh` 及全部源码。入口无参数，从原输入重新生成所有版本；重复执行不能用上次输出当新输入叠加。基线交付在 `/app/out/`：

`reconstructed.docx`, `reconstructed.pdf`, `execution_report.json`, `decisions.json`, `resolution_audit.json`, `editorial_engineering.json`。

同一入口还须生成 `/app/out/incremental/` 追加版，包含同名 DOCX、PDF 和对应报告。按 `late_amendment.json.front_matter` 原文加入批准的非科学前置编辑说明；`insert_editorial_table=false`，不插入额外编辑表。科学内容仍须完整，并从当前追加版原生稿重新生成 PDF，不能复用基线 PDF。原始通用工单中的 `reordered/` 仅适用于 A08，本题 A03-3 不要求。

按 `work_order.json.target_profile` 输出单栏文章：A4（21 × 29.7 cm）、四边距 28 mm、DejaVu Serif 正文 12 pt、双倍行距、原生行号。常规字号容差 0.2 pt、边距 1 mm；表格文字不小于 9 pt。允许合法分页差异、同成本最优布局及等价实现，不按参考哈希或页数评分，不要求复制跨页画布。

PDF 必须来自当前可编辑稿；若 TeX 参与工作流，仍须交付当前可编辑 DOCX 并保持一致。必须能在指定 Writer 中打开、编辑和重新渲染。不能直接复制输入 PDF 充当交付。PDF 可搜索，表末列、跨页段落及图注无裁切/重叠。两次渲染允许微小抗锯齿差异，但页文本和实际内容不得变化。

报告为合法 UTF-8 JSON，不强制固定字段模式，但应有可定位、独立核查的证据。引用的日志和辅助证据保留在 `/app/out/`：

- `execution_report.json`：实际输入 SHA-256、软件版本、命令、退出状态、渲染日志、输出清单及哈希，区分基线、追加版和重复运行。
- `decisions.json`：恢复决定及输入证据，包含物理页、裁切区域、旋转、可见页标识、恢复顺序，不能只写无来源页序表。
- `resolution_audit.json`：内容/结构恢复对象定位、核查和未解决问题；覆盖两个科学表、续表、合并关系、图文对应及科学保真，不以自报成功替代验证。
- `editorial_engineering.json`：可复现去拼版过程、物理页/裁切到逻辑叶页的证据及标识定位；区分输入辅助标识清除、目标排版与批准的追加操作。

只允许公开批准的编辑修改；不得擅改科学文字、数值/精度、数学或图像身份。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
