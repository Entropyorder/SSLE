A08-2 · 脚注与引用的插入后稳定性 · 第三版2

编辑任务与来源
你是文档生产工程师。本题基于真实论文《Overconfidence, financial literacy, and panic selling: Evidence from Japan》（https://doi.org/10.1371/journal.pone.0315622）。工单、故障及编辑说明为基准构造，不是出版社真实工单或原作者未发表稿。不是重新开展研究；科学文字、表格数值/精度、公式语义和图像身份必须保持。

工作区及输入
执行环境为 Linux amd64、断网。材料在 `/app/materials/`：`manual_notes.docx` 是待修复原稿；`target_template.docx` 是公开目标模板；`work_order.json` 定义五条说明、原始锚点/标记、六个表对象及其引用、动态编号和重排规则；`crosslink_contract.json` 定义导航文字和位置；`late_amendment.json` 定义追加版；`scoring_contract.json` 是固定20项验收契约；`environment.json` 是供应的环境元数据。以原文件及本版工单为准，不得访问 golden_solution。原说明提及的机械观察文件 input_observations.json 未在本包供应；可自行提取对象定位信息，不可虚构观察或将观察当作答案。

预装 LibreOffice Writer/Math 7.4.7.2、Pandoc 3.11、XeLaTeX、DejaVu Serif、DejaVu Sans、Noto Serif CJK SC、Poppler，以及 Python docx、uno、lxml、Pillow、openpyxl、PyMuPDF 1.26.7。UNO 使用 `/usr/bin/python3`。执行阶段不能安装依赖；每次 Writer 调用使用隔离用户配置。environment.json 的旧镜像名称只是历史元数据，当前预装运行时采用公开 Debian 基底和上述软件。

当前工单 V4
1. 将工单五条手写说明转为真实 Word 脚注，保留原锚点、说明原文与自动编号。清除对应旧 NOTE/CROSSREF 标记和文末重复说明，不得误删正文文献引用。
2. 维护六张科学表的稳定原对象身份。主表标题使用真实 `SEQ Table` 字段，表引用使用绑定稳定表对象书签的真实 `REF`，不能只是缓存数字。保留 Table A1、Table A2 等旧标签到原对象的对应关系，不能仅按显示数字替换。
3. 为每条原生脚注引用标记创建唯一成对书签，包围正文引用标记而非脚注正文。每个宿主段落后紧接新增编辑导航段，可见原文严格为 `Editorial navigation: see note `，后接真实 `NOTEREF` 字段，包含超链接开关 `\h`，目标是该标记书签。显示缓存须是本版当前引用序号，不是旧 ID、正文或静态数字。书签名称可自定，但唯一、成对、目标真实可定位。
4. 创建书签与 NOTEREF 时必须保留宿主段已有数学、表 REF、嵌套结构、run 属性，不可通过纯文本重建破坏对象；不同脚注内容不能按旧 ID 合并。
5. 同一源码/入口生成三版：
   - baseline：修复后基线，位于 `/app/out/`。
   - incremental：应用 late_amendment.json 的批准原文说明，在首部加入非科学编辑表，原编号表和全部相关引用加一，科学内容不变，位于 `/app/out/incremental/`。
   - reordered：在插入版基础上，将最后一张原科学表连同标题与表注移到第一张原科学表之前；新增编辑表仍在其前。按新顺序更新 SEQ/REF，所有引用保持原对象身份；不得改内部行列和数值。位于 `/app/out/reordered/`。
6. 三版均更新 NOTEREF 当前引用序号、所有字段与缓存。只设“打开时更新”不能代替交付时已正确的文档和 PDF。重复执行必须重新读取原输入，不得叠加上次输出。

late_amendment.json 未指定编辑表单元格的详细内容；仅可使用明确标为非研究结果的编辑工作流说明，不得杜撰科学数据，并将选择记录于 decisions。

格式与渲染
按公开模板和工单：A4（21 × 29.7 cm），25 mm 页边距，DejaVu Serif 11 pt 正文，双倍行距、行号。常规字号容差0.2 pt、边距1 mm，表格不得小于9 pt。长表标题和表注完整、重复表头正确，所有数值可读；脚注在对应引用页正常呈现，不得与页脚或表格遮挡。

必须交可编辑原生 DOCX，并用预装 Writer 实际打开和渲染当前文档生成可搜索 PDF。PDF 必须来自当前 DOCX/TeX，不得用截图替代原生对象或交旧 PDF。允许合法分页、同成本最优布局及等价实现，不按私有哈希或页数评分。重复渲染可有微小抗锯齿差异，但页文本和实际内容不得变化。

交付
交可执行 `/app/submission/run.sh` 和全部源码。无参数运行、离线从 `/app/materials/` 重建三版并返回真实执行状态。

`/app/out/` 下必须有：`linked.docx`、`linked.pdf`、`link_map.json`、`execution_report.json`、`decisions.json`、`resolution_audit.json`、`editorial_engineering.json`、`incremental/linked.docx`、`incremental/linked.pdf`、`reordered/linked.docx`、`reordered/linked.pdf`。

JSON 为有效 UTF-8 JSON，不要求未公开私有键名。根报告覆盖全部三版。link_map 记录原表/脚注身份、各版编号、书签和引用目标；resolution_audit 记录旧对象到新对象/编号的解析与核验定位；decisions 说明批准变更和实现选择；editorial_engineering 说明原生字段/脚注/书签、更新及重排工程；execution_report 记录每版输入/输出清单、身份信息、实际命令、状态和实际日志位置。日志一并保留，证据可定位到文件/对象/页/运行。报告、哈希、返回码不能自证语义正确。

执行预算3600秒，不是缩小科学内容或交付范围的许可。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
