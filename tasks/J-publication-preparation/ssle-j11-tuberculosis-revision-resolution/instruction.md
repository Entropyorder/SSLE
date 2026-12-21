A06-1 · 按授权边界处理混合位置修订 · V4

任务与来源
你是文档生产工程师。处理 `/app/materials/` 中论文的原生修订及对象级编辑事务，交付可编辑文档、真实渲染的 PDF 和决策证据。论文为 *Impact of active tuberculosis on social mobility and its gender differences: Difference in differences using nationwide tuberculosis surveillance data and national health insurance data*（https://doi.org/10.1371/journal.pone.0334961），有 **7 张科学表**。这不是重新开展研究；研究文字、表格数值与精度、公式语义、图像身份及引文必须保真。编辑工作流与故障为基准构造，不冒称出版社真实工单或原作者未发表稿。

执行限时 3600 秒，Linux amd64，执行阶段断网，不允许运行时安装依赖。使用预装的 LibreOffice Writer/Math 7.4.7.2、Pandoc 3.11、XeLaTeX、字体和 PDF 分析工具。Python 为 `/usr/bin/python3`，可用 docx、uno、lxml、PIL、openpyxl、PyMuPDF/fitz 1.26.7。每次 Writer 调用须使用独立配置目录，例如 `-env:UserInstallation=file:///tmp/独立目录`。禁止访问或依赖 golden_solution、私有参考输出或网络。

公开输入与版式
以下原始输入已放在 `/app/materials/`，不要替换或修改：

- `reviewed.docx`：含正文、表格、相邻数学/字段及原生修订的文章。
- `target_template.docx`：目标排版模板。
- `work_order.json`：A06-1 工单，版次 `2026-11-17-v4`。
- `review_authorizations.json`：作者角色授权及保护上下文。
- `revision_dependencies.json`：批准前置依赖及传播规则。
- `editor_transactions.json`：按语义锚点与属性合并的事务。
- `late_amendment.json`：追加版批准编辑说明及编辑表开关。
- `scoring_contract.json`：固定 20 项计分契约。
- `environment.json`：随材料提供的运行配置说明。历史镜像名不是额外运行依赖；本环境用公开 Debian 基础镜像构建上述版本的软件。
- `figures/pone.0334961.g001.png`、`figures/pone.0334961.g002.png`、`figures/pone.0334961.g003.png`、`figures/pone.0334961.g004.png`：四个原始图像。

本包未附 `input_observations.json`。该文件仅是可选的机械结构定位辅助，不是授权或修复答案；应直接解析原始 DOCX，不得省略任何对象或处理要求。

遵守模板和工单：A4（21 × 29.7 cm）、四边 25 mm、正文 DejaVu Serif 11 pt、双倍行距并启用行号。还预装 DejaVu Sans、Noto Serif CJK SC。常规字号容差 0.2 pt，边距容差 1 mm，表格不得小于 9 pt。修订相邻段落、表格、脚注不得裁切或遮挡。

编辑规则
按 editor_transactions 协议先处理对象级事务，再执行原生修订规则。事务按语义锚点和单独属性分组；只有 approved 参与，最高权限优先。最高权限平级而不同值时保留该属性基线并报告，不可按文件/时间最后者通吃或任意选择。独立有效属性仍应用，注释冲突不能抹掉分页属性。pending 不因权限高而变成批准。批准编辑说明单独成段，不混成研究结论；按锚点只插入一次，不全局删除或去重同文实例。

原生修订先按 review_authorizations 计算基础决策：保护上下文否决任何角色动作，其他按角色授权；缺少授权者保持 pending。再沿 revision_dependencies 传播至固定点：只有全部前置均 accepted 的提案才能接受；任一前置 rejected 导致依赖项 rejected；否则 pending 前置使原本 accepted 的依赖项 pending。显式 reject 和保护否决占优，pending 不通过依赖升级为 accept，未决循环不自我授权。不得把依赖引起的自动退回伪称编辑原本未批准。

同一修订的 ins/del 是原子整体，正文和表格均遵守闭包；跨正文/表格依赖失败不可只接受一半。处置仅作用于修订 run，保留邻接数学、字段及其他内容。单元格动作与行列必须准确，不能整表替换。

- **clean**：批准采用提案，拒绝/未决保留原片段，无修订标记。
- **pending_review**：完成已接受/拒绝项处置，未决项保留原生修订对及原始 ID、作者和上下文。

除明确未决展示外，两稿科学内容相同。只能实施公开批准的编辑修改和要求的排版，不可改写其他正文、图表、数学或引文。

输出与执行入口
交付可执行 `/app/submission/run.sh` 及全部源码。运行 `bash /app/submission/run.sh`，不传参数，从原始公开输入离线重建以下 `/app/out/` 基线文件：

`clean.docx`, `clean.pdf`, `pending_review.docx`, `pending_review.pdf`, `disposition.json`, `execution_report.json`, `decisions.json`, `resolution_audit.json`, `editorial_engineering.json`。

同一入口还从原输入独立重建 `/app/out/incremental/` 下同名九份文件，按 late_amendment 加入指定批准非科学封面说明并遵守 insert_editorial_table 设置，其他规则不变。不得复用基线 PDF。重复执行不得把上次输出当新输入叠加。原任务中 reordered/ 的要求针对 A08，本题 A06-1 不要求它。

JSON 使用可解析 UTF-8，结构可自定但应完整且可定位：disposition 和 decisions 列对象/修订标识、位置、角色/保护依据、基础决策、依赖链、最终决策；resolution_audit 列锚点/属性候选、状态过滤、权限、冲突及应用结果；editorial_engineering 同时列基础决策、依赖链、最终决策，并记录原生编辑、保真、冲突及排版核查证据；execution_report 记录当前真实运行的输入版本、输入/输出哈希、工具版本、实际生成/渲染命令及核查结果。不得虚构执行回执。

PDF 必须来自本次对应 DOCX/TeX，clean 和 review 分别实际渲染，不能混用。保留可编辑 DOCX，不能用截图或 JSON 代替。使用指定 Writer 重新打开生成的原生文件并实际核查几何、表格、数学、修订状态与版面。允许合法分页、同成本最优布局及等价实现，不按私有参考哈希/页数判分。重复渲染允许微小抗锯齿差异，但页文本及实际内容不变。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
