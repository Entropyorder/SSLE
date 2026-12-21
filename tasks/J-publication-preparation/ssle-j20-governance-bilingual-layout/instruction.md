A10-3 · 双语多版本与前置页隔离 · 第三版3

你是文档生产工程师。修复并排版真实论文《Political participation and grassroots governance: A social work perspective based on CGSS 2021 data》（DOI https://doi.org/10.1371/journal.pone.0337520）。研究文字、表格数值与精度、公式语义和图像身份必须保真。本任务的编辑工作流、故障和中文编辑导读是基准构造，不是出版社真实工单或原作者未发表稿。不要重新开展研究、补造科学结论或翻译替换英文全文。

工作区、输入和运行

全部公开输入位于 `/app/materials/`：`english_manuscript.docx`、`target_template.docx`、`work_order.json`、`bilingual_versions.json`、`layout_budget.json`、`section_contract.json`、`late_amendment.json`、`environment.json`、`scoring_contract.json`。原始 DOCX 是内容和对象的依据；模板与公开工单是排版依据。无须也不得访问 golden_solution。若存在机械观察文件，其仅辅助定位，不是修复指令或内容真值。

Linux amd64，运行时断网，禁止安装依赖。实际使用 LibreOffice Writer/Math 7.4.7.2；`libreoffice --headless`、`/usr/bin/python3` 的 `docx`、`uno`、`lxml`、`PIL`、`openpyxl`、PyMuPDF 1.26.7，以及 Poppler、Pandoc 3.11、XeLaTeX 和字体已经在构建时安装。每次 LibreOffice 调用使用独立用户配置，例如 `-env:UserInstallation=file:///tmp/unique-profile`。`environment.json` 中旧镜像标签是输入背景记录，不要求也不允许运行时拉取该镜像；本任务使用提供的公共 Debian 构建环境。

编辑与分节要求

1. 按批准状态选择 `bilingual_versions.json` 的 `signed_off` 内容；较新的 `pending` 版本不具有权威性。原样保留给定中文标题、导读及关键词的批准内容和顺序，明确声明是编辑导读而非原作者正式中文摘要；不得把关联改成因果。保留完整英文标题、原摘要和全文，中文不能取代英文。
2. 中文实际字体为 **Noto Serif CJK SC**，不是只在报告中写字体名。检查实际 PDF 字体、缺字、方框和回退。英文正文按 `work_order.json` / 模板采用 DejaVu Serif、11 pt、双倍行距、A4 纵向、25 mm 边距及行号；中文导读采用相同公开正文大小和行距，中文字体覆盖英文默认字体。字号容差 0.2 pt，边距容差 1 mm；表格字体不得小于 9 pt。数字、英文缩写、希腊字母和中文标点混排应可读。
3. 中文前置页与英文全文用真正的 Word 原生节分开。中文前置页小写罗马页码从 i 开始；英文在新页开始，十进制页码从 1 开始。随后表格横纵向节持续英文编号，不得再次重启。所有页脚使用真实 PAGE 域，不接受手工数字。中文页眉为“编辑导读”，英文及后续表格节为“Original article”；语言边界解除页眉继承，后续节保持英文页眉。具体见 `section_contract.json`。
4. 保留六张科学表的原生可编辑网格、数据、精度、合并关系及顺序；保留公式、上下标和图像身份。表格、图、标题和中英边界不能裁切、遮挡或相互重叠。不可用截图替代文档或表格。

联动布局与目标

按 `layout_budget.json` 为六张科学表选择方向、9 或 10 pt 字号及列宽策略（equal、text_weighted、first_column_emphasis）。横向表最多 **3** 张，最多连续 **2** 张横向。零起始关联表对 **[1,2]、[4,5]** 必须同方向且同字号；每张表仍可选择各自列宽策略。纵向表宽 160 mm，横向表宽 247 mm。

固定字宽模型：用提供的 DejaVu Serif 字体，Pillow 的 getlength 按字号四倍测量后除以四。每单元格行数估计为 `max(1, ceil(font_advance_pt / (column_width_mm*72/25.4 - 6)))`；行高为该行最大 `cell_lines*font_pt*1.15+3`。每表成本是 `20*sum(max(0,longest_word_advance-available_width) over every word) + sum(cell_lines) + 0.02*sum(row_heights)`，9 pt 另加 21。保留原字宽成本，并在科学表序列首尾纵向正文、相邻科学表的每次方向转换增加 **39**。全局最小化总成本，不是逐表贪心；同成本最优解均可。记录列宽的实际数值、策略及测量方法，使决策可重算。物理阅读检查是独立义务，固定模型不是可读性自证。语言分节不能破坏表组布局。

交付、入口与增量版

在 `/app/submission/run.sh` 提供可执行入口及全部源码。无参数运行该入口，从原始输入重建 `/app/out/` 下：

- `bilingual.docx`：可编辑、原生分节的双语成稿；
- `bilingual.pdf`：用固定 Writer 从本次 DOCX 导出的可搜索 PDF；
- `language_map.json`：所选批准版本、中文和英文原生对象/节以及对应渲染位置的定位信息；
- `execution_report.json`：实际命令、工具版本、隔离配置、运行结果、字体及页面/对象检查证据；
- `decisions.json`：各表方向、字号、列宽策略与宽度，逐表成本、转换次数及成本、总成本和可行性/全局最优依据；
- `resolution_audit.json`：批准版本的选择、未采用草案的依据、输入版本与真实文件哈希、允许修改及内容/对象保真证据；
- `editorial_engineering.json`：样式、语言分节、页眉链接、PAGE 域、编号重启/连续性、物理边界和重建验证证据。

上述 JSON 不要求未公开的私有键名；内容须可解析、可核实并有对象/页面/运行定位，报告不能代替真实成稿。

同一入口还须生成 `/app/out/incremental/`，包含同名完整交付文件。根据 `late_amendment.json` 加入其指定编辑说明，保持在中文前置节中（即使说明本身是英文），不得插入它明确禁止的编辑表格。批准中文版本不变，英文全文仅一份，英文从 1 开始及后续连续编号不受影响。基线与追加版使用同一个布局模型。A08 的 reordered/ 义务不适用于本题。重复运行必须从原始输入开始，不能把上次输出当新输入叠加。执行阶段不得联网，不能依赖工作目录中的临时产物、未交源码或宿主字体。

PDF 必须来自当前交付 DOCX；需要用指定 Writer 实际重新打开原生文档并检查内容、结构、布局和可搜索 PDF。允许合法分页、等价实现和同成本最优布局，不按参考哈希或私有页数判分。重复 PDF 渲染允许微小抗锯齿变化，但页文本和实际内容不得变化。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
