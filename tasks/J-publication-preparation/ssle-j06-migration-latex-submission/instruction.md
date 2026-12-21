A04-1 · 可增量更新的 LaTeX 投稿工程（V4）

目标与输入

你是文档生产工程师，将提供的 Word 论文转为可独立、可增量更新的 LaTeX 投稿工程。真实论文为 **Stochastic evolution model for international migration**，DOI: **10.1371/journal.pone.0332886**。研究文字、作者及单位、参考文献、数值和精度、公式语义、图片与图注身份必须保真。这不是重新开展研究的任务。编辑工作流、故障和编辑加工材料为基准构造，不代表出版社真实工单或原作者未发表稿。

执行环境为 Linux amd64，断网，预算 3600 秒。Writer/Math 7.4.7.2、Pandoc 3.11、XeLaTeX、latexmk、Python docx/uno、PyMuPDF 1.26.7、Poppler 和字体已在构建时安装；不得运行时下载依赖或字体。使用 DejaVu Serif、DejaVu Sans 和 Noto Serif CJK SC。`/app/materials/environment.json` 中的历史镜像名不是运行时下载指令；本环境用公开 Debian 基础镜像安装相应软件。

原始材料只读使用，位于 `/app/materials/`：
- `manuscript.docx`：完整主稿；
- `supplement_B.docx`、`supplement.docx`：两份真实论文对象摘录；
- `target_template.docx`：排版目标模板；
- `figures/pone.0332886.g001.png` 至 `figures/pone.0332886.g009.png`：九张原图；
- `work_order.json`、`supplement_assembly.json`、`scoring_contract.json`、`environment.json`：公开编辑协议及运行说明。

以原始文档对象为准，不可把转换器输出视为内容真值。此包未提供 `input_observations.json`；若自行提取机械结构清单，只可作为定位辅助，不是修复答案。论文科学表数量为 0，不可因此虚构科学表；仍须完整保留输入实际存在的数学、表格结构及编辑摘录。不得访问或依赖 `golden_solution`。不得用截图或整页图片替代原生文字、数学和表格。使用实际 LibreOffice 原生 CLI/UNO 检查和打开输入 DOCX；使用隔离的用户配置目录。若产生或修改 DOCX/ODT 中间件，应以同一 Writer 重新打开并检查其结构和渲染。最终 PDF 必须来自当前 DOCX/TeX 工程而非既有出版 PDF。

编辑、排版与增量更新要求

遵循公开 V4 工单和专项契约。常规版式为 A4（21 × 29.7 cm）、DejaVu Serif 11 pt、1.5 倍行距、25 mm 页边距、不加行号。常规字号容差 0.2 pt、边距容差 1 mm；表体不得小于 9 pt。允许合法分页、同成本最优布局及等价实现，不按参考 PDF 哈希或页数判分。

1. 保全 Word 全文、全部作者和单位，避免被转换器元数据覆盖。原生数学须保留分式、求和、上下标、标签及语义；合法折行不能改字符含义。
2. 原有图表引用改为真实 `\label`/`\ref` 关系，不得以原编号硬编码伪装自动更新。所有原图、图注及对应关系保留，资源不得依赖 Word 宿主绝对路径。文献、引文、条目作者均不得遗漏。
3. 按 `supplement_assembly.json`：先 `supplement_B.docx`，后 `supplement.docx`，分别成为第一和第二附录。两份摘录的相同局部标题及同号对象必须采用独立、稳定命名空间，按附录顺序使用字母标题及 A/B 限定表号；不得污染或重命名主稿对象身份。完整纳入两份摘录并明确注明是编辑转载，而非新增研究。`latex/supplement_1.tex` 和 `latex/supplement_2.tex` 分别承载组装顺序中的第一、第二份补充。
4. 添加编辑导航段，使用真实、可点击的 `\pageref` 绑定两份补充入口。实际测试在两份补充前插入一整张空白编辑页：两处显示页码自动改变，链接仍到各自入口，主稿对象身份保持。不得硬编码页码。
5. 在测试副本中插入明确标识的编辑图/表，实际验证原对象 REF 自动更新且仍指向同作用域原对象，不改变科学内容。保留插入前后标签值、目标及运行证据；仅声明“通过”不足。编辑测试不得悄悄混入研究正文。
6. 原生表格如有跨行/列、表头、数值和精度须完整保留。长表跨页重复表头，宽表方向合理，最右列可读；不能只转成纯文本。长公式和网址不得越界，可做不改变含义的断行。只允许公开批准的编辑加工。
7. 工程必须闭包：主文件、include、宏、图片及构建脚本全部在提交源码内。清理缓存后可离线独立编译。最终两轮编译不得有未定义引用、重复标签或缺字。
8. **两份补充加入后**，把最终完整工程复制到两个全新、不同的绝对路径，清除辅助文件及构建缓存，各自独立重新编译。不能沿用合并前或只有一份补充时的记录。实际比较页文本与渲染内容；允许无意义 PDF 元数据和微小抗锯齿差异，不允许实际内容变化。当前 `article.pdf` 必须由最终双补充源码生成。

交付接口与证据

交付 `/app/submission/run.sh`（可执行，无参数，从任意当前目录运行）及全部源码。该入口应可离线重建 `/app/out/` 下的完整成果，不得依赖临时宿主路径。`/app/out/` 至少包含：

```
latex/main.tex
latex/build.sh
latex/supplement_1.tex
latex/supplement_2.tex
article.pdf
execution_report.json
decisions.json
relocation_report.json
resolution_audit.json
editorial_engineering.json
```

`latex/build.sh` 必须可执行，能在重定位后的工程内清缓存编译，不依赖原目录。所有图片、宏、include、相关转换/构建源码一并提交。

报告使用有效 JSON；除上述文件名外不强制特定键名，但必须包含可复核的事实和证据路径：
- `execution_report.json`：实际工具版本、执行命令、阶段、退出状态和日志位置；
- `decisions.json`：所作编辑决定、依据的公开要求和保真处理；
- `relocation_report.json`：最终工程的两个全新绝对路径、清缓存方法、实际构建命令与日志、文本及渲染比较结果；
- `resolution_audit.json`：命名空间、对象标签及引用目标、未定义/重复标签和缺字检查，插入前后标签值和同作用域目标证据；
- `editorial_engineering.json`：两补充组装、入口导航、插页与新增对象测试、原生结构及布局验证的对象/页/运行定位。

在上述报告或随附清单记录实际输入、最终工程和输出的文件名、大小、SHA-256，以及依赖版本。报告和哈希不是语义正确的自证：数学、原生表格、图注身份、链接落点和版式须通过对象解析、实际渲染、点击/目标定位或执行来验证。保存相关可复核日志和测试证据，不以截图代替原生工程。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
