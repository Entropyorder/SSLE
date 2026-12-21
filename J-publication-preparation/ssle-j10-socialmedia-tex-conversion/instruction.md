A05-3 · 带词法作用域的 TeX 到 Word 迁移（V4）

任务与材料

你是文档生产工程师。将所给 TeX 稿迁移为可编辑、可继续加工的 Word 文档，并通过实际的 LibreOffice Writer 重开、导出 PDF 验证。文章为 *Social media as societal microcosm: A decade of LGBT Twitter conversations in Singapore*，DOI: https://doi.org/10.1371/journal.pone.0332700。研究内容来自真实论文；工单、宏包装和编辑故障是基准构造，不是出版社真实工单或作者未发表稿。本题不是重新开展研究。

执行环境为 Linux amd64，断网；执行预算 3600 秒。Writer/Math 7.4.7.2、Pandoc 3.11、XeLaTeX、Python（含 python-docx、UNO、lxml、Pillow、openpyxl）、Poppler 和 PyMuPDF 1.26.7 在构建时安装。使用 `/usr/bin/python3` 调用 UNO。所需字体包括 DejaVu Serif、DejaVu Sans、Noto Serif CJK SC 和 Latin Modern Math。每次调用 LibreOffice 使用独立的用户配置目录，避免进程复用影响验证。

原始输入位于 `/app/materials/`，保留它们，不要把上次生成的文档当作新输入：

- `latex/main.tex`、`latex/macros.tex`、`latex/sections/body.tex`：完整输入文章及宏；`latex/build.sh` 是随附的 TeX 构建入口。
- `latex/media/image1.png` 至 `image6.png`：文章内部图像；`figures/pone.0332700.g001.png` 至 `pone.0332700.g006.png` 是随附的对应图像资产。
- `target_template.docx`：目标 Word 模板。
- `work_order.json`、`macro_scope_contract.json`：本版工单及作用域专项契约。
- `late_amendment.json`：追加版所需的非科学性前置编辑说明。
- `scoring_contract.json`：固定的 20 项验收条件及权重。
- `environment.json`：随附环境描述。其中历史自定义镜像标签不是运行时下载或装载要求；本环境通过公开 Debian 基础镜像安装上述软件，执行时不联网。

以原始 TeX、图片和本版专项契约为准。此包没有提供 `input_observations.json`，不依赖它；若有机械提取的观察信息，也只能辅助定位，不能替代原始内容。不得读取、寻找或使用 `golden_solution`。禁止运行时下载依赖、字体或论文材料。

当前工单：词法作用域改变单元格语义

原稿含 **1 张科学表，实际改造了 5 行，含 3 处局部重定义**。同名 `CellPair` 和 `CellText` 宏用于真实表格标签及数值，局部重定义会改变参数顺序，调用还包括默认可选参数、显式可选参数和嵌套调用。必须按每次调用点的有效定义绑定参数；离开 TeX 组时恢复外层定义。保留原稿其他宏的语义，包括存在的 `Term`、`Wrap`、`VariantWord`、`Ratio`、`RatioWrapper` 定义及调用；不要把历史工单描述当成添加数学内容的许可。

必须完整处理文章，不限于这五行。宏展开后的单元格归属、表头、行列顺序、精度、正文和数学语义均须保真。全局替换宏名、仅使源文档编译成功、对比总字数，均不能证明转换正确。只保留论文实际存在的数学，不人为新增公式；原有分式、上下标等须以可编辑的 Word 原生数学对象保存，不能全部变为位图。表格也必须是原生 Word 表格，保留合并网格、重复长表表头、数值和表注。保留所有作者、所有单位段落、标题层级、参考文献与引用顺序、特殊符号、希腊字母、强调及图像身份。图片须有正确的内部关系，不能留下失效外链。不要只保留最后一个 subtitle。

版式与编辑边界

遵循 `work_order.json` 的目标版式：A4（21 × 29.7 cm），四边页边距 25 mm，正文 DejaVu Serif 11 pt、1.5 倍行距，不添加行号。常规字号容差 0.2 pt、页边距容差 1 mm；表格字号不得小于 9 pt。目标样式必须实际应用于文档内容，而不只是定义在样式表中。允许合法分页、同成本最优布局和等价实现；不按参考哈希或页数判分。宽表、长公式不可被裁切或靠过小字号规避。允许为可读性进行必要的合法排版，但不得改写科学文字、数值或精度、数学语义、图像身份。

只有公开工单批准的编辑修改才允许进入输出。基线不添加追加版说明。追加版按 `late_amendment.json` 的 `front_matter` 原文加入前置的独立编辑说明，并保持与科学正文明确分离；`insert_editorial_table` 为 false，不新增编辑表格。不要将说明改写成作者研究结论。

可复现入口与交付

提交可执行的 `/app/submission/run.sh` 和运行所需全部源码。入口无参数，从未改动的 `/app/materials/` 重新构建两个版本；可在 `/app/submission/` 下建立临时工作副本。重复执行不得叠加前次追加内容、复用旧文档冒充新转换，或修改原始输入。

基线在 `/app/out/` 交付：

1. `editable.docx`
2. `editable.pdf`
3. `execution_report.json`
4. `decisions.json`
5. `resolution_audit.json`
6. `editorial_engineering.json`

同一入口还须在 `/app/out/incremental/` 重建追加版，交付同名六个文件。原始通用交付说明中的 `reordered/` 仅适用于 A08，不是本 A05-3 的第三个版本。

JSON 使用 UTF-8、可机器解析；不规定专有键名，但必须清楚给出下列可核查信息：

- `execution_report.json`：实际使用的输入、输出、工具版本、运行命令、成功或失败及日志定位；说明本轮从哪些原始文件重建，区分基线与追加版。文件清单可附 SHA-256，不得用哈希代替语义验证。
- `decisions.json`：宏定义来源及位置、调用处作用域和局部定义恢复处理，默认/显式参数与嵌套调用的处理依据，以及获准编辑的说明。报告实际实施，不编造结果。
- `resolution_audit.json`：单元格归属、数学、原生表格、作者/单位、章节、正文、引文、图像关系等的核查证据；能定位到输入位置和输出对象或页面，并如实报告未解决问题。
- `editorial_engineering.json`：实际应用的字体/字号/行距/页面设置，长对象的排版安排，原生对象检查、Writer 重开和 PDF 重导出的命令与证据，以及追加内容边界和重复执行验证。

PDF 必须来自本轮 DOCX/TeX，不能使用输入或网络上的论文 PDF 充数。最终提交 PDF 还须与当前 DOCX 在指定 Writer 中实际重开导出的 PDF 一致。两次渲染可有微小抗锯齿差异，但页文本和实际内容不得变化。PDF 须可搜索，页内阅读顺序正确。保留足以复核的日志或审计产物；报告、返回码或自行声明不构成语义正确的自证。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
