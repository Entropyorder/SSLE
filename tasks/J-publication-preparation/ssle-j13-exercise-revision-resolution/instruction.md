A06-3 · 按授权边界处理混合位置修订 · V4

任务与输入
你是文档生产工程师。处理真实论文《From gym to joy: The serial mediation of motor competence and health literacy in Chinese university students’ exercise-life satisfaction pathway》（DOI https://doi.org/10.1371/journal.pone.0335180）的编辑生产副本。论文内容来自真实来源；本题的修订、审批、事务、依赖和故障为基准构造，不是出版社真实工单，也不是原作者未发表稿。不要重新开展研究、改写研究结论或纠正未经批准的科学内容。

运行平台为 Linux amd64，执行阶段断网，时间预算为3600秒。公开输入位于 `/app/materials/`：

- `reviewed.docx`：带原生修订的文章；必须保留5张科学表及研究正文、引文、图像、数学和字段。
- `target_template.docx`：目标格式模板；不能用模板内容替换文章。
- `work_order.json`：本版工单、目标版式、输出清单和版本 `2026-11-17-v4`。
- `review_authorizations.json`：作者角色及保护范围规则。
- `revision_dependencies.json`：整条修订的依赖关系与闭包规则。
- `editor_transactions.json`：按语义锚点和属性合并的事务及公开合并协议。
- `late_amendment.json`：追加版的批准编辑说明。
- `scoring_contract.json`：固定20项验收条件和权重。
- `environment.json`：所需字体、离线约束及PDF分析能力的说明。其旧镜像名不要求加载私有镜像；本环境使用公开 Debian 基座构建的固定 Writer 7.4.7.2。
- `figures/pone.0335180.g001.png`、`figures/pone.0335180.g002.png`：所给论文图像。

输入只读；不得用上一次输出替代输入。不得访问或使用 `golden_solution`，也不得依赖网络、隐藏参考答案或私有文件。若存在 `input_observations.json`，它仅是机械定位索引，不是修复指令；本包不依赖该辅助文件，原始DOCX始终优先。

编辑规则
先按 `editor_transactions.json` 的协议处理对象事务，再执行角色/保护及原生修订依赖规则。对象匹配必须依据语义锚点和属性，不能按整文件、时间戳或最后一条记录决定胜者。只有 `review_state=approved` 的事务参与竞争；按最高 authority 取值。最高权限平级出现不同值时，该属性保留基线并报告冲突，不能任选；其他独立属性仍须处理。批准编辑说明必须独立成段，不能混成研究文字；按锚点幂等插入，不得重复插入或全局删除同文实例。

原生修订先计算基础决策：保护上下文否决任何角色动作，其他位置按作者角色授权；无授权为 pending。具体角色及保护片段以 `review_authorizations.json` 为准。然后依据 `revision_dependencies.json` 传播至固定点：接受必须以所有前置修订接受为条件；被拒绝的前置使依赖项拒绝；否则待定前置使原本接受的依赖项待定。明确拒绝和保护否决优先；原本待定不能因依赖满足而自动接受；未决循环不得自我授权。记录基础决定及依赖导致的变化，不能把自动退回伪称为编辑未批准。

同一修订的插入/删除是原子操作。正文和表格中的相关修订均遵守同一依赖闭包，跨正文/表格失败不能只接受一半。只改对应的修订run或单元格片段，不能重建整段或整表而丢掉邻接数学、字段、脚注或其他内容。

- `clean.docx`：批准项采用提案；拒绝和待定项保留原片段；无修订标记。
- `pending_review.docx`：批准/拒绝项完成对应处理；待定项保留原生修订、ID、作者及上下文，不能用着色文字或报告替代原生状态。
- 两稿除明确的待定状态展示外，科学内容对应；未授权正文、表格值及精度、公式语义、引文及图像身份不变。

版式遵守模板与工单：A4（21 × 29.7 cm），25 mm边距，DejaVu Serif正文11 pt、双倍行距、行号；常规字号容差0.2 pt、边距容差1 mm，表格不得小于9 pt。检查修订邻接段落、表格和脚注的实际分页，无裁切或遮挡。允许合法分页及等价实现，不按私有参考哈希、固定页数或微小抗锯齿差异判定。两次渲染的页文本和实际内容不得变化。

重建入口与交付
提交可执行的 `/app/submission/run.sh` 和全部源码。入口无参数，在离线环境从公开原输入重建基线及追加版，创建必要目录；重复运行仍从原输入开始，不累积编辑说明或修订处置。所有依赖均已在构建时安装，禁止运行时下载安装。

基线交付位于 `/app/out/`，必须同时生成：

`clean.docx`, `clean.pdf`, `pending_review.docx`, `pending_review.pdf`, `disposition.json`, `execution_report.json`, `decisions.json`, `resolution_audit.json`, `editorial_engineering.json`。

同一入口还须在 `/app/out/incremental/` 生成同名完整交付，按 `late_amendment.json` 加入批准的非科学编辑说明；遵守其中 `insert_editorial_table` 的值，不得自创科学表。追加版也从原输入开始并使用同一决策规则，重新渲染各自PDF，不能复用基线PDF。本题为A06-3；原通用要求中的 `reordered/` 专属于A08，不是本题额外输出。

PDF必须由当前对应的原生DOCX（或忠实对应的当前TeX）生成；两稿不得互用PDF，不能用截图替代可编辑文档或可搜索PDF。使用预装 LibreOffice Writer 7.4.7.2 和 Math，必须真实打开、保存、重开原生交付并验证状态及版面；每次调用使用独立的 LibreOffice 用户配置目录。Pandoc 3.11、XeLaTeX、DejaVu字体、Noto Serif CJK SC、Python docx/lxml/UNO/Pillow/openpyxl、PyMuPDF 1.26.7和Poppler均可离线使用。

JSON格式可自行设计，但须为有效UTF-8 JSON，包含可核验定位，覆盖以下证据，不得仅给出自称成功的布尔值：

- `disposition.json`、`decisions.json`：每条原生修订的ID、作者、对象位置（正文或表格行列）、基础决定、规则依据、依赖链和最终决定；事务ID、锚点、属性、状态、权限及合并结果也须可追溯。
- `resolution_audit.json`：对象匹配、平级冲突、独立属性、原子修订对、保留/应用内容及幂等处理证据。
- `editorial_engineering.json`：同时列基础决策、依赖链和最终决策，说明run级操作、正文/表格对应及未授权内容保护的实际验证位置。
- `execution_report.json`：本次输入版本、输入/输出SHA256、工具版本、实际命令/运行证据、各稿渲染对应关系、原生重开及实际版面检查记录；不得捏造执行、哈希或审批。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
