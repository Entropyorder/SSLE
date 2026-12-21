A04-3 · 可增量更新的 LaTeX 投稿工程（V4）

任务与材料
你是文档生产工程师，将《Impact of financial literacy and education on breast and cervical cancer screening participation in Japan》（DOI 10.1371/journal.pone.0313687）的所给 Word 材料加工成可增量更新、可迁移、可离线重建的 LaTeX 投稿工程。这不是重新开展研究。科学文字、表格值及精度、数学语义、作者/单位、引文/参考文献和图像身份必须保真。编辑工作流和故障为本基准构造，不冒称原作者未发表稿或出版社真实工单。

公开输入在 `/app/materials/`，不得覆盖原件：`manuscript.docx`（主稿，九张科学表）、`supplement_B.docx`、`supplement.docx`（两份对象摘录）、`target_template.docx`、`work_order.json`、`supplement_assembly.json`、`scoring_contract.json`、`environment.json`。本版工单、专项契约及下列验收要求共同规定任务。未提供 `input_observations.json`；如需定位清单，可从原始文件机械提取并记录方法，原件仍为依据，不能把清单当作修复答案。不得访问 golden_solution 或其他私有答案。

Linux amd64 执行阶段断网，不允许安装依赖。预装 Writer/Math 7.4.7.2、Pandoc 3.11、XeLaTeX/latexmk、DejaVu Serif、DejaVu Sans、Noto Serif CJK SC、Poppler、PyMuPDF 1.26.7，以及 `/usr/bin/python3` 的 docx、uno、lxml、Pillow、openpyxl。environment.json 的历史镜像名不是运行依赖，实际为公开 Debian 基底构建环境。每次 LibreOffice 调用使用独立用户配置目录。实际使用 Writer/Math 打开原生 DOCX，检查原生结构及渲染；版本检查、截图或 JSON 不能代替原生验证。保留所需原生来源，若进行了批准的原生修改，随源码交付修改后的可编辑文件。不能用截图替代表格或公式。

版式、保真与 V4 工作
正文按模板及工单采用 A4（21 × 29.7 cm）、DejaVu Serif 11 pt、1.5 倍行距、四边距 25 mm、不加行号。常规字号容差 0.2 pt、边距容差 1 mm，表体不小于 9 pt。只允许公开批准的编辑修改，不得改写或删减科学内容。允许合法分页、同成本最优布局及等价实现，不按参考哈希或页数判分。PDF 必须来自当前 DOCX/TeX。

全文转换须保留所有作者/单位，避免转换器元数据覆盖正文。保留数学分式、求和、上下标、标签语义和结构，允许等价折行。原生表格保留表头、跨行/列与数值精度；长表跨页重复表头，宽表采用合适方向，最右列可读。长公式和网址不越界，断行不改变字符含义。所有原图和图注绑定正确，不能依赖 Word 宿主路径。引文和参考文献不得遗漏。

主稿图表采用真实稳定 label/ref，而非硬编码原编号。按 supplement_assembly.json 先组装 supplement_B.docx，后组装 supplement.docx，分别进入 latex/supplement_1.tex 和 latex/supplement_2.tex；采用独立稳定命名空间、字母附录标题及附录限定 A/B 表号。两个补充的同名标题、同号对象不能污染主稿或彼此串线。摘录须完整保留并明确为编辑转载。

加入编辑导航段，以真实可点击 pageref 指向两份补充的入口标题，不得硬编码页码。在实验副本中于补充前插入一整页空白编辑页并重编译，证明两处显示页码自动变化、链接仍指向各自入口且主稿身份不变。另在实验副本插入明确标示的编辑图/表，证明原对象 REF 自动更新且科学内容不变。实验对象不得冒充科学结果。记录操作位置、源版本、命令、前后标签值/页码、同作用域目标、PDF 链接落点和证据，不能只声明通过；区分实验副本与交付最终版本。

两份补充全部加入后，把最终完整工程置于两个全新且不同的绝对路径，各自清缓存独立重建，至少完成最终两轮引用收敛编译，无未定义引用、重复标签和缺字。不得沿用合并前或旧版单补充记录。比较两次 PDF 逐页文本和实际渲染内容，忽略无意义 PDF 元数据差异及微小抗锯齿差异，但页文本和实际内容不得变化。主文件、include、宏、图片等必须资源闭包，可从归档独立离线编译。

交付
提供可执行 `/app/submission/run.sh` 及全部源码；无参数离线执行应生成最终交付。以下文件相对 `/app/out/` 必须存在：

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

latex/build.sh 必须可执行、可从工程所在的任意绝对路径离线构建。交付全部资源、源码和所需原生文件，不依赖未交付的临时文件。

报告为有效 JSON；字段可自行组织，但必须有可追溯事实与证据位置：execution_report.json 记录实际软件/字体、命令、退出码、日志、输入/输出清单和真实哈希及最终 PDF 与当前源码对应；decisions.json 记录批准依据、编辑决定、保真处理及未决问题；resolution_audit.json 记录主稿/两补充的对象、标签、引用、命名空间映射、数学/表格/图片核验及最终警告检查；editorial_engineering.json 记录两个动态实验的前后标签值、入口页码、同作用域目标及源、页、链接、运行证据；relocation_report.json 记录最终含两补充源码清单/哈希、两个新绝对路径、清缓存方式、独立命令/日志、实际 PDF/文本/渲染对比证据。旧版本记录无效。报告、哈希和返回码不是语义正确自证；对象解析、点击定位、渲染和执行必须实际完成。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
