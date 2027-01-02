A09-3 · 从语义分组恢复长表 · 第三版3

编辑任务与真实来源

你是文档生产工程师。本题基于真实论文《The impact of the rural digital economy on China’s new-type urbanization》（https://doi.org/10.1371/journal.pone.0321663）。编辑工作流和故障为本基准构造，不冒称出版社真实工单。任务不是重新开展研究；研究文字、表格数值和公式语义必须保真。

工作区和运行环境

公开输入在 `/app/materials`，对应本题 material/。使用 Linux amd64 上的 LibreOffice Writer/Math 7.4.7.2；系统 Python `/usr/bin/python3` 提供 docx、uno、lxml、Pillow、PDF 对象分析库。Pandoc、XeLaTeX 和所需字体在构建时安装。执行阶段断网。使用实际 Writer CLI/API 读写原生文件，每次调用使用独立的 LibreOffice 用户配置目录，例如 `-env:UserInstallation=file:///tmp/唯一目录`。不允许访问 golden_solution 或使用任何私有参考输出。

公开依据包括 `work_order.json`、`table_fragments.json`、`table-extracts/*.json`、`table_semantics.json`、`layout_budget.json`、`late_amendment.json`、`scoring_contract.json`、`target_template.docx`、`source_publication.pdf`、`figures/` 和来源说明。若提供 input_observations.json，它仅是机械结构定位信息，不是修复方案；应以原始文件为准。语义描述中的 `tables/table_N.csv` 和分片清单中的 `target_file` 是重组目标标识，不要求这些完整 CSV 已作为输入存在。

当前工单（V4）

异步表格提取的重组与整稿布局。论文对象规模为 **16 张科学表**。完整 CSV 改为列分片，行顺序在每个分片中不同。必须按 `source_row` / `column_indices` 无损重组字符串矩阵并验证坐标覆盖，拒绝重复、缺失或越界坐标。不要按分片出现顺序拼行，不得把数字转为浮点再格式化。小数位、空串、区间、缺值、百分号及其他字符必须原样保留。这些是论文展示表字符串，不是原始观测；不能声称据此重算研究。

以 table_fragments.json 的表序列为科学表顺序，按表 ID 关联分片、语义、表题和表注，不能把原论文表号与清单位置混同。尤其输入序列中的 Table 4 和 Table 3 不应被按文件名或标题重新排序。根据 table_semantics.json 的 header_rows、group_columns 和层级语义推导多级表头与父子分组跨度。仅合并相邻且同属父组的语义标签；父级变化必须截断子级合并。相同数值不是合并依据。多级表头的每一层必须对应正确数据列，横纵合并不得覆盖不同标签。使用真正可编辑的 Word 表格、原生 gridSpan/vMerge 等合并结构，不得贴表格图片或仅在 JSON 中宣称合并。保留表题、编号、模型标签、单位、表注、检验说明和显著性注释及其归属。

整稿布局和成本

遵循 work_order.json 的 target_profile 和 target_template.docx：DejaVu Serif，正文 10pt、行距 1.15、页边距 20mm、A4 页面，保留要求的行号。表格只能使用 9 或 10pt，不小于 9pt。常规字号容差 0.2pt、边距容差 1mm。方向由全局布局决策确定，不采用旧版“宽表一律横向”的规则。

layout_budget.json 是公开成本模型和约束：纵向表宽 160mm、横向表宽 247mm；候选列宽策略为 equal、text_weighted、first_column_emphasis，保留各表独立的列宽策略选择。在成本证据中明确列宽策略的实现及所有实际列宽，使其可按公开字体与数据复算，不得仅给策略名称。使用实际 DejaVu Serif 字体，以 Pillow 在字号的 4 倍测 getlength 后除以 4 得到 advance（pt）。

对每个单元格，available_width = column_width_mm × 72 / 25.4 − 6；cell_lines = max(1, ceil(font_advance_pt / available_width))；每行 row_height = max(cell_lines × font_pt × 1.15 + 3)。每表成本为：20 × 对每个词累加 max(0, word_advance − available_width)，加所有单元格的 cell_lines 总和，加 0.02 × row_heights 总和；9pt 时另加 21。对完整重组矩阵复算，保留精度和候选证据。

**全局约束不可拆成逐表独立最优：**

- 横向科学表至多 8 张，至多连续 2 张科学表横向。
- 关联表对为从 0 起的 [[1,2],[4,5],[7,8],[10,11],[13,14]]；每对方向及字号相同，列宽策略仍可各自选择。
- 首尾正文均视为纵向；从开头正文到首表、相邻科学表之间、末表到结尾正文，每次方向转换成本均为 39。
- 在所有约束同时成立的前提下最小化所有表的上述成本加全部方向转换成本。接受所有并列最优，不要求私有解的选择、分页或哈希。

成本模型仅是生产目标，不代表物理可读性。最终 OOXML 与实际页面必须使用所选字号及列宽；不得靠隐藏缩放或小字号绕过预算。检查末列、长词、长表注无裁切或重叠，单行不拆页，长表跨页重复全部必要层级表头，合法续页可辨。允许合法分页及等价实现，不按参考页数评分。保留科学文字、数学、图像身份；不得擅自编辑科学内容或把文档换成截图。

交付、入口和追加版

提交 `/app/submission/run.sh` 及全部源码。使用 `bash /app/submission/run.sh` 作为统一无参数入口，离线从原始公开输入生成 `/app/out/` 下的基线文件：

- statistical_appendix.docx
- statistical_appendix.pdf
- table_inventory.json
- execution_report.json
- decisions.json
- resolution_audit.json
- editorial_engineering.json

同一入口同时生成 `/app/out/incremental/` 下的同名七份文件。追加版按 late_amendment.json 在正文前加入精确的 front_matter 文本；insert_editorial_table=false，不新增编辑表。原有科学表数据、顺序与合并关系保持稳定，追加版也使用同一全局布局模型。重复执行必须从原输入开始，不把上次输出当新输入叠加。本题不是 A08，不要求 reordered/ 版本。

JSON 使用可解析的 UTF-8，字段组织可自定，但必须提供下列实质证据并以表 ID、坐标、文件或页定位：table_inventory 从实际生成的 DOCX 重新提取表序列、行列及合并网格；decisions 给出全部候选的方向、字号、策略、列宽和可复算成本、选择及全局转换成本和约束；resolution_audit 记录坐标覆盖、分组边界、表头与合并跨度；editorial_engineering 说明采用的编辑动作、输入类型及实际阅读/边界验证；execution_report 记录真实工具命令、版本、退出状态、输入及各输出 SHA256、基线/追加版的构建与导出关系。报告不必包含自身最终字节的自引用哈希；在报告中明确该排除，其他交付文件必须可核验。

PDF 必须由本次当前 DOCX 经固定 Writer 实际导出，保留可搜索文本。使用原生应用重新打开生成文档，检查真实表格结构和布局；只检查版本、截图或报告声明不足以证明正确。对两次 PDF 渲染允许微小抗锯齿差异，但页文本和实际内容不得变化。保留真实命令日志，不伪造工具运行记录。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
