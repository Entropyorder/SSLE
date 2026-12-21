A07-1 · 无编号映射的冲突书目消歧 · V4

编辑任务与输入
你是文档生产工程师。本题基于真实论文 **Gender differences in research fields of bioeconomy and rural development-based on sustainable systems in Latin America and Africa regions**（DOI 10.1371/journal.pone.0308713），编辑工作流和损坏为本基准构造，不冒称出版社工单或原作者未发表稿。任务不是重新开展研究；科学文字、表格数值和公式语义必须保真。

公开输入位于 `/app/materials/`：
- `bibliography_draft.docx`：待修复原稿，以原稿完整引文、原编号及残留片段为匹配证据。
- `reference_exports.json`：真实书目捕获候选，`publisher_records` 中各记录有 `record_id` 和 `citation`，没有编号答案映射。
- `bibliography_observed.json`：机械结构提取，仅帮助定位，不给修复动作；以原稿为准。本包使用此文件名，不另要求名为 input_observations.json 的文件。
- `catalog_scope.json`：候选池来源与规模说明。
- `work_order.json`、`scoring_contract.json`：本版工单、格式与专项验收契约。
- `target_template.docx`：目标样式模板，不得以模板替换科学内容。
- `late_amendment.json`：增量版批准的编辑说明。
- `figures/pone.0308713.g001.png` 至 `figures/pone.0308713.g010.png`：原图。
- `environment.json`：供应材料中的运行说明；其中历史镜像标签不是运行时下载依赖，本环境由公开Debian基底构建。

Linux amd64；3600秒；执行阶段断网。预装LibreOffice Writer/Math 7.4.7.2、Pandoc 3.11、XeLaTeX、Poppler、Python 3及docx/lxml/uno/Pillow/openpyxl、PyMuPDF 1.26.7；字体包括DejaVu Serif、DejaVu Sans、Noto Serif CJK SC。使用 `/usr/bin/python3` 调用UNO。每次LibreOffice调用用独立用户配置目录，如 `-env:UserInstallation=file:///tmp/独立目录`。不得运行时安装软件、下载文献或字段、访问golden_solution或任何私有答案。

必须完成的编辑与推理
本版候选池含原始100条记录、其他真实论文的21条额外捕获和20条重复捕获。它们是否被引用由原稿证据决定。数量、记录ID、来源前缀或来源顺序不能决定匹配。V4取消旧版“每个候选必须用一次”的要求。

1. 先识别书目身份，按Unicode NFKC、casefold、空白规范化合并等价抓取。字符串规则为NFKC后casefold，再把连续空白折叠为单空格并去除首尾空白。同一身份重复抓取不是另一篇文献。规范化仅用于匹配，不可据此重写原出版文字或删除字段。
2. 从原稿完整引文和残留片段建立候选关系，再求覆盖每条原稿引文的**唯一身份单射**。候选可闲置，每条原稿文献获得不同身份。局部歧义用全局唯一性解决，不能把全部抓取记录塞入文章来消除歧义。
3. 保留原编号与正文引用对应；不能按候选排序重排文献。作者、年份、标题、DOI等必须来自同一实际记录，不能混合相似文献。完整未损坏条目保留，不被模糊算法误配或无故改写。
4. 若不能唯一分配，记录未决、竞争候选和证据，不得猜测或声称无证据字段已补全。未提供的信息保持缺失或声明，不自行联网或造DOI。
5. 仅允许公开批准的书目修复、目标格式加工及增量编辑。研究文字和解释、3张科学表全部数值和精度、图片身份和图注、数学及同段上下标保持。不得用截图代替原生可编辑内容。

原生格式与渲染
依工单和模板：A4（21×29.7 cm），页边距25 mm，正文DejaVu Serif 11 pt，双倍行距，启用行号。常规字号容差0.2 pt，边距容差1 mm，表格不小于9 pt。文献保持可编辑条目，悬挂缩进等样式实际生效。长URL/DOI、作者列表可读，不裁切、不删字段。

PDF必须由本次当前DOCX（或实际使用的TeX生产源）真实导出，文献与所交Word一致；DOCX仍必须交付。允许合法分页、同成本最优布局及等价实现，不按私有参考哈希/页数评分。两次PDF渲染允许微小抗锯齿差异，页文本及实际内容不得变化。实际原生重开、导出与验证不能由JSON、截图、版本号或返回码替代。

交付与重跑接口
提交可执行 `/app/submission/run.sh` 及全部源码。同一入口无参数离线运行，每次从原始输入重建，不能叠加上次输出。不得修改 `/app/materials/`。

基线在 `/app/out/` 交付：`references_fixed.docx`、`references_fixed.pdf`、`bibliography.json`、`repair_log.json`、`execution_report.json`、`decisions.json`、`resolution_audit.json`、`editorial_engineering.json`。

在 `/app/out/incremental/` 交付同名的完整八个文件：按 `late_amendment.json` 原文加入前置编辑说明，`insert_editorial_table=false` 不增添编辑表；编辑说明不属于原作者研究内容。引文身份和编号须与基线一致。`reordered/` 是A08要求，不适用于本A07-1。

JSON为有效UTF-8，结构可自定，但须可复算并定位：
- bibliography：原编号、最终引文、身份和源捕获引用、实际记录字段及缺失/未决状态。
- repair_log：每项实际改动的位置、前值、后值和依据，均与实际文档一致。
- execution_report：真实命令、工具版本、返回状态、重开/导出及检查结果、输入输出SHA-256。输出哈希清单可明确排除载有清单的报告本身，避免自引用。
- decisions：采用、保留、未决等编辑决定及原稿证据位置。
- resolution_audit：规范化规则、候选身份、全部重复捕获分组、候选关系、最终匹配、唯一性或失败证据、未采用身份及排除依据，不能以记录数量等于条目数判成功。
- editorial_engineering：格式、原生样式、正文/表图/数学保真、长条目版面、增量稳定和PDF一致性的实际工程证据及局限。
保留来源标识、输入输出哈希和真实执行清单。不得把报告视为语义正确性的自证。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
