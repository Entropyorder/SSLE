A09-1 · 从语义分组恢复长表 · V4

任务及工作区
你是文档生产工程师。基于真实论文《Understanding homeowner decision-making through demographics: Barriers to housing retrofit at scale》（https://doi.org/10.1371/journal.pone.0338740）重建可编辑统计附录并完成整稿布局。研究内容是真实来源；编辑工单、提取分片及故障是基准构造，不代表出版社真实工单或原作者未发表稿。本题不是重新开展研究。

公开输入在 `/app/materials/`，不得修改：
- `source_publication.pdf` 和 `source_note.md`：原文及来源说明，用于核对研究内容、表题、单位、检验及显著性表注。
- `target_template.docx`：原生模板。
- `table_fragments.json`：全部10张科学表的ID、目标CSV路径、矩阵尺寸及20个分片路径。
- `table-extracts/*.json`：列分片。`column_indices` 是列坐标，行的 `source_row` 是原始行坐标，`cells` 是字符串；分片行顺序不同，不能按数组位置拼接。
- `table_semantics.json`：表头层级、分组列、表题和表注语义。
- `work_order.json`、`layout_budget.json`、`scoring_contract.json`：本版工单、布局成本及固定验收条件。
- `late_amendment.json`：追加版批准的前置说明及编辑表指示。
- `figures/pone.0338740.g001.png` 至 `g008.png`：原图资产，不得改变科学图像身份。
- `environment.json`：保留的历史环境声明。其中历史镜像名不构成本题运行依赖；实际环境是本题公开Debian构建，保持所需工具、字体及断网行为。

没有完整CSV，必须重建。CSV表示论文展示表字符串，不是原始观测数据，不得声称重新估计研究。`input_observations.json` 若存在仅为机械定位辅助，本包不依赖它。禁止访问 `golden_solution` 或任何私有参考结果。

实现要求
1. 按坐标无损重组全部10表。每个合法坐标恰好出现一次；拒绝重复、缺失、越界或结构错误。保留空串、小数位、区间、缺值、百分号和所有字符串，不做数值转换、精度归一或研究性改写。将重建CSV按manifest的 `target_file` 路径写到 `/app/out/` 下。
2. 按语义层级推导横纵合并。仅在同一父组内合并连续相同分组；父级改变必须截断子级，不能跨模型或样本组。数值相同不构成分组依据。表头每层对应正确数据列，不得覆盖不同标签。实际Word网格必须体现跨度，不能用表格截图或仅写报告替代。保留科学表顺序、表题、编号、原标签及模型与数据对应，单位、检验说明和显著性注释须完整归属相应表。
3. 联合选择各表方向、字号和列宽，而非忽略联动的逐表最优。候选方向为纵向/横向，字号为9/10pt，策略为 `equal`、`text_weighted`、`first_column_emphasis`。使用 `layout_budget.json` 原公式：DejaVu Serif以4倍字号用Pillow `getlength` 测量后除4；可用列宽为 `column_width_mm*72/25.4-6`；单元格估计行数 `max(1,ceil(font_advance_pt/available_width))`；行高为该行 `cell_lines*font_pt*1.15+3` 的最大值；单表成本为每个词的超宽量非负部分之和乘20，加所有单元格行数，加0.02乘全部行高之和，9pt另罚15。报告策略的具体可复算列宽分配规则和全部候选成本，不得另换成本模型或字体。
4. 全稿最多5张横向科学表，最多连续2张横向。从0起关联对 `[[1,2],[4,5],[7,8]]` 必须同方向且同字号，列宽策略可分别选。首尾正文视为纵向，每次方向转换（含两端及相邻表）计25。最小化原单元格成本总和加全部转换成本，接受任何并列全局最优。基线及追加版遵守同一模型与约束。
5. 将选择落实于OOXML与页面：DejaVu Serif正文10pt，1.15行距，A4、20mm页边距；纵向表宽160mm、横向247mm，按公开工单与布局契约执行。表格只能9或10pt且不得低于9pt；常规字号容差0.2pt，边距1mm。不得用隐藏缩放、裁切或图片替换规避。长表续页完整重复必要层级表头，单行不拆页，续表可辨；末列、长词、长注释不得裁切。计算模型合格不代表物理阅读合格，须检查实际渲染。
6. 使用预装 LibreOffice Writer **7.4.7.2** 原生CLI/API实际打开、重开原生DOCX验证表格及布局，并从当前文档导出PDF。每次调用使用独立用户配置，如 `-env:UserInstallation=file:///tmp/unique-profile`。不可用截图或JSON代替原生文件。Writer/Math、Pandoc 3.11、XeLaTeX、DejaVu Serif/Sans、Noto Serif CJK SC、python-docx、UNO、Pillow、PyMuPDF 1.26.7和PDF分析工具预装。Linux amd64，执行断网，不安装运行依赖或下载字体。
7. 同一入口从原始输入分别重建基线及 `incremental/` 追加版；按 `late_amendment.json` 原样加入前置编辑说明并遵守 `insert_editorial_table`。科学表数据、合并关系不得丢失或重复。重复执行必须从原输入开始，不把上次输出当新输入叠加。原任务中 `reordered/` 仅针对A08，不是本A09-1的额外输出。

只允许公开批准的编辑修改；科学文字、表值及精度、数学语义、图像身份须保持。分页可合法变化，允许同成本最优及等价实现，不按私有参考哈希或页数判分。两次PDF渲染允许微小抗锯齿差异，但页文本及实际内容不得变化。

交付接口
提交可执行 `/app/submission/run.sh` 和全部源码；入口无参数，离线运行并生成：
```
/app/out/statistical_appendix.docx
/app/out/statistical_appendix.pdf
/app/out/table_inventory.json
/app/out/execution_report.json
/app/out/decisions.json
/app/out/resolution_audit.json
/app/out/editorial_engineering.json
```
同一入口生成 `/app/out/incremental/` 下同名七份文件及对应重建CSV。辅助日志可放在 `/app/out/` 下但不得替代必交文件。

JSON为有效UTF-8，结构自定但须可清晰定位证据：
- `table_inventory.json` 从实际生成文档解析表ID/顺序、行列、标题、表头、合并网格及原生对象/PDF页定位，不照抄输入。
- `decisions.json` 包含全部候选及选中方案、具体列宽规则和宽度、字体测量依据、成本分项、全局方向序列、切换次数/成本、最优性可复算证据。
- `resolution_audit.json` 记录坐标覆盖、字符串保真、跨度及父组截断依据、追加前后数据与合并稳定性。
- `editorial_engineering.json` 记录批准编辑动作、原生合并、重复表头、不拆行、实际字号/宽度/节方向、单位表注及物理阅读检查定位。
- `execution_report.json` 记录真实工具版本、命令、退出状态、重开/渲染记录和所用输入、各输出的SHA256。避免自引用，可在独立清单记回执自身哈希。错误须如实报告；报告或返回码不能自证语义正确。

执行预算3600秒。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
