A05-1 · 带词法作用域的 TeX 到 Word 迁移 · V4

任务与输入
你是文档生产工程师。将 `/app/materials/latex/main.tex` 及其引用文件转换为可编辑 Word 文稿，保留真实论文《Job satisfaction as a moderator between organizational culture and turnover intention among Malaysian police officers》（DOI https://doi.org/10.1371/journal.pone.0331458）的科学内容。研究来源是真实论文；本题编辑工单、宏包装和故障为基准构造，不是出版社真实工单或作者未发表稿。

输入位于 `/app/materials`：`latex/`（含 macros.tex、sections/body.tex 和 media/）、`figures/`、`target_template.docx`、`work_order.json`、`macro_scope_contract.json`、`scoring_contract.json`、`late_amendment.json` 和 `environment.json`。以原始文件及本版工单为准；若存在 input_observations.json，它只是机械结构观察，不是修复答案。不得读取或依赖 golden_solution、私有参考输出或隐藏评分器。不要修改原始输入。允许在提交源码旁或临时目录创建工作副本。

核心工程要求
本版实际改造了三张科学表中的八行，包含四处局部重定义。科学数据没有改写。同名宏在不同词法作用域中可改变参数顺序；必须在实际调用位置绑定宏定义，离开组后恢复外层定义。处理 CellPair 的默认可选参数、显式可选参数及嵌套 CellText 调用；保留嵌套必需参数组。不能全局替换宏名、只保证 TeX 编译通过、按全文词频证明保真，或把所有宏调用当成同一种参数顺序。遵守 macro_scope_contract.json，恢复各行每列的标签、值、精度及表头含义。

完整保留科学文字、全部作者和单位段落、标题层级、引用与文献顺序、特殊符号、希腊字母、强调、图像身份和原有数学。不能只保留最后一个 subtitle。若实际源文件含 RatioWrapper/Ratio 或其他嵌套数学宏，也必须按调用处的定义和组作用域处理；不得凭旧版描述新增原文没有的数学。

DOCX 必须具有真实可编辑的段落、标题、表格、合并网格和数学对象。保留长表表头、表注、原有分式和上下标语义；禁止把文稿、表格或公式整体替换为截图。图片应使用有效的内部关系，不得留下失效外链。不得重写研究发现、替换数值或增加科学内容。

目标版式为 A4（21 × 29.7 cm）、四边 25 mm、正文 DejaVu Serif 11 pt、1.5 倍行距、不加行号。常规字号容差 0.2 pt，边距容差 1 mm。表格文字不得小于 9 pt；宽表与长公式必须可读、无裁切，不得以极小字号规避。可采用合法分页、必要的等价版式和相同成本最优布局；不以私有参考页数或哈希判分。样式必须实际应用到对象，不能仅在样式表中声明。

交付与入口
提交 `/app/submission/run.sh` 及全部转换源码。该入口须可由 `bash /app/submission/run.sh` 无参数、离线执行，从原始输入重建以下文件：

- `/app/out/editable.docx`
- `/app/out/editable.pdf`
- `/app/out/execution_report.json`
- `/app/out/decisions.json`
- `/app/out/resolution_audit.json`
- `/app/out/editorial_engineering.json`

同一入口还须完整重建 `/app/out/incremental/`，其中包含同名六份交付文件。增量版按照 late_amendment.json 加入指定 front_matter 编辑说明，明确与原论文科学正文分开；该文件指定不插入编辑表时不得自行增加。两版的全部科学内容均应完整。每次运行都从原始输入开始，不得以上次输出作为输入继续叠加或只复用首次转换结果。A08 的 reordered/ 要求不适用于 A05-1。

四份 JSON 报告应为有效 JSON，结构可自定，但必须可定位核查：execution_report 记录实际输入/输出清单、哈希、工具版本、执行命令和结果；decisions 解释宏来源、作用域、参数绑定及批准的编辑决定；resolution_audit 提供源位置、表格行列/对象到交付对象的对应及实际发现的保真问题；editorial_engineering 记录实际样式、版式、数学/图像关系、导出与检查证据。增量版报告明确其输入变更及重建过程。不得以报告自述、哈希或成功返回码代替对象语义和真实渲染验证，未完成的检查应如实标记。

原生软件与执行环境
运行阶段无网络。已安装 Linux amd64 LibreOffice Writer/Math 7.4.7.2、Pandoc 3.11、XeLaTeX、DejaVu/Latin Modern/Noto 字体以及 Python docx、UNO、lxml、PIL、PDF 分析库等。使用 `/usr/bin/python3` 访问系统 UNO。不得运行时下载软件、依赖或字体；完整自有转换源码须随提交保存。

提交 PDF 必须来自当前 DOCX 的实际 LibreOffice Writer 重开导出，保留搜索文字和正确页内阅读顺序，不能用原始 PDF 顶替。每次 LibreOffice 调用使用独立用户配置，例如 `-env:UserInstallation=file:///tmp/唯一目录` 和 `--headless`，不得复用并发实例的配置。实际在 Writer 重开 DOCX 并检查数学、表格、字体、版式与内容；仅检查版本、截图或 JSON 不足以证明可编辑性。允许通过 TeX 进行中间核对，但 Word/PDF 一致性须由当前 Word 的实际重开导出建立。两次 PDF 渲染允许微小抗锯齿差异，但页文本和实际内容不得变化。

完成时限为 3600 秒。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
