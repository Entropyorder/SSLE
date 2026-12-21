A05-2 · 带词法作用域的 TeX 到 Word 迁移 · V4

编辑任务与来源
你是文档生产工程师。基于真实论文《The evolution and driving mechanism of education inequality in China: From 2003 to 2020》（https://doi.org/10.1371/journal.pone.0314297），将所给 TeX 转换为可编辑 Word 并修复格式。编辑工作流、工单与故障为基准构造，不是出版社真实工单；不要重新开展研究。研究文字、表格数值及精度、公式语义、图像身份均须保真。

输入位于 `/app/materials`，包括 `latex/main.tex`、其包含的 `macros.tex` 与 `sections/body.tex`、图像、`target_template.docx`、`work_order.json`、`macro_scope_contract.json`、`scoring_contract.json` 和 `late_amendment.json`。以原文件为准，机械提取的观察（若有）仅帮助定位。不得访问 golden_solution 或把参考输出作为输入。不得修改原输入。

本版核心工作
论文有 7 张科学表。本版改造了其中 8 行，含 4 处局部重定义；科学数据没有改写。同名宏在不同词法作用域里改变参数顺序。处理 CellPair 的默认与显式可选参数、嵌套 CellText 和嵌套必选组时，必须使用每个调用处生效的定义；离开组后恢复外层定义。不能全球替换宏名，不能以编译成功或相同总字数代替单元格归属正确。保留原论文数学，不人为新增数学；出现的 RatioWrapper/Ratio 等也须依其实际定义和作用域处理，而非按工单中的旧版本描述臆造内容。

保留全部作者及单位、科学正文、标题层级、引用与文献顺序、原有强调、特殊字符、表头、数值、合并单元格、表注及图片。Word 中表格必须是原生表格，数学必须是可编辑数学对象（保留分式及上下标语义），标题须有真实标题结构，图片须使用有效内部关系，不能将文档或数学全部截图化。

按 `work_order.json` 和模板应用格式：A4（21 × 29.7 cm），四边距 25 mm，正文 DejaVu Serif 11 pt、1.5 倍行距，无行号；常规字号容差 0.2 pt，边距容差 1 mm。表格不得小于 9 pt。宽表和长式必须可读、不裁切，不能靠极小字号规避问题。允许合法分页、同成本最优布局和等价实现，不按参考哈希或私有页数判分。

运行与交付
Linux amd64，执行阶段断网。LibreOffice Writer/Math 7.4.7.2、Pandoc 3.11、XeLaTeX、Python（`/usr/bin/python3`，含 docx、uno、lxml、PIL、openpyxl、PyMuPDF 1.26.7）、PDF 分析工具以及 DejaVu Serif、DejaVu Sans、Noto Serif CJK SC 字体在构建阶段安装。运行时不得下载依赖。`environment.json` 中历史宿主镜像名和构建上下文说明不是执行前提；当前环境由公开 Debian 固定摘要镜像构建。使用原生 LibreOffice CLI/API；每次启动使用独立用户配置目录，避免实例复用与锁冲突。

提交 `/app/submission/run.sh`（可执行，无参数入口）和全部转换源码及所需本地依赖。同一入口从原始输入重新生成以下两组，每组均有六份文件：

- 基线 `/app/out/`：`editable.docx`、`editable.pdf`、`execution_report.json`、`decisions.json`、`resolution_audit.json`、`editorial_engineering.json`。
- 追加版 `/app/out/incremental/`：同名六份文件，按 `late_amendment.json` 前置指定 editorial release note，并遵守 `insert_editorial_table: false`。该说明与科学正文明确分开，原文不改写。

本题不是 A08，不要求 reordered 版本。重复运行必须从原输入开始，不能把上次输出作为新输入叠加，不得缓存首次转换结果代替追加版重新处理。

PDF 必须由当前提交的 DOCX 使用固定 Writer 实际重开导出，可搜索且阅读顺序正确；不得提交输入 PDF 充数。复渲染允许微小抗锯齿差异，但页文本及实际内容不能变化。

报告使用可解析 JSON，结构可自行设计但应提供可核查对象定位：`execution_report.json` 记录实际命令、运行状态及工具版本；`decisions.json` 记录宏来源、作用域与绑定决策；`resolution_audit.json` 关联源位置和目标表格/行列、数学等对象；`editorial_engineering.json` 说明实际应用的版式、追加说明边界及渲染检查。记录实际输入输出清单和哈希、运行及对象证据；不得编造执行、渲染或人工审校结果。报告不是语义正确的自证。

完成时间预算：3600 秒。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
