A06-2 · 按授权边界处理混合位置修订 · 第三版2

编辑任务与真实来源
你是文档生产工程师。本题基于真实论文《The influence of occupational stress and job satisfaction on burnout among healthcare workers in the UAE: A cross-sectional study》（https://doi.org/10.1371/journal.pone.0335430）。编辑工作流和故障为本基准构造，不冒称出版社真实工单。任务不是重新开展研究；研究文字、表格数值和公式语义必须保真。

工作区与运行环境
公开输入位于 `/app/materials`：`reviewed.docx`、`target_template.docx`、`work_order.json`、`editor_transactions.json`、`review_authorizations.json`、`revision_dependencies.json`、`late_amendment.json`、`scoring_contract.json`、`environment.json`。原始文档是内容依据，JSON提供本版编辑授权及契约。若另有机械提取的 `input_observations.json`，它只帮助定位对象，不提供修复动作，不替代原文件。不得访问 golden_solution 或任何私有参考输出。

环境为 Linux amd64，LibreOffice Writer/Math 7.4.7.2、Pandoc、XeLaTeX、字体和PDF对象分析库在构建时预装；执行阶段断网。Writer 的 Python UNO API 及 python-docx 使用 `/usr/bin/python3`。每次 LibreOffice 调用必须使用独立的 `-env:UserInstallation=file:///...` 用户配置目录，避免锁、交叉运行和复用状态。必须交付可编辑原生 DOCX，并用此版本 Writer 从各自 DOCX 真正生成可搜索PDF；不能以截图、JSON或版本检测替代原生文档处理。

当前工单（V4）
具有依赖关系的原生修订处置。修订批准不是逐条独立：某些批准修改必须等其他修订获准才能应用。先执行原角色与保护范围规则，再沿 `revision_dependencies.json` 传播拒绝/待定；待定以原生修订保留，清洁稿保留原值。一条跨正文/表格依赖失败不能只接受另一半。

论文包含5张科学表。本题边界、动作和排除情形以公开材料中的本版工单、专项契约及以下20项验收条件共同确定。科学内容保持原样，编辑加工材料均为基准构造，不冒称原作者未发表稿或出版社真实工单。

事务与修订规则
按语义锚点和属性合并 `editor_transactions.json`，只让 approved 事务参加竞争，数值最高的 authority 优先；同一最高权限存在不同值时，该属性保留基线并报告冲突。不同属性独立，不能因注释冲突取消合法的分页设置。编辑说明单独成段，同一锚点只插入一次，不全局删除同文实例，不以文件或时间最后者覆盖全部对象。先处理这些对象事务，再执行修订规则。

`review_authorizations.json` 的保护上下文否决任何角色授权；其他修订按作者角色计算基础决策，缺少授权保持 pending。之后计算依赖闭包：任一前提被拒绝则依赖项被拒绝；否则，待定前提令原可批准项保持待定。显式拒绝和保护否决优先，待定不会因依赖而自动获批，传播到固定点，未决循环不自我授权。每个修订的插入/删除对必须原子处理，包括正文和表格内的修订；保留邻接数学、字段及其他run。

clean 中接受项采用提案，拒绝或未决项保留原片段，清除原生修订标记；pending_review 中接受和拒绝项完成处置，未决项保留原生ID、作者和正确上下文。两稿除明确未决状态展示外科学内容相同。

格式与内容边界
以 `work_order.json` 的目标配置及 `target_template.docx` 为格式依据：DejaVu Serif，正文11pt、双倍行距、A4（21×29.7cm）、四边25mm、行号。保留5张科学表及其数据/精度、图像身份、公式语义、字段、脚注、引文和未授权正文；不要用重建纯文本或整表替换来处置局部修订。只允许公开批准的编辑修改。

允许合法分页、同成本最优布局及等价实现，不按参考哈希或页数判分。常规字号容差0.2pt、边距1mm；表格字号不小于9pt。实际渲染应保证修订邻接段落、表格和脚注无裁切或遮挡。两次PDF渲染对比允许微小抗锯齿差异，但页文本和实际内容不得变化。

交付与可重复执行
提供 `/app/submission/run.sh` 及全部源码，入口无需联网，从原始 `/app/materials` 重建输出，不得把上次输出作为新输入。重复执行不应叠加编辑说明。输出目录为 `/app/out/`：

- `clean.docx`、`clean.pdf`
- `pending_review.docx`、`pending_review.pdf`
- `disposition.json`、`execution_report.json`、`decisions.json`、`resolution_audit.json`、`editorial_engineering.json`

同一入口还须从原输入重建 `/app/out/incremental/` 下同名全套文件，加入 `late_amendment.json` 指定的非科学编辑说明并遵守其中的表格开关；不复用基线PDF。A08的 reordered 要求不适用于本题A06-2。

JSON证据须可机器读取、对象可定位，忠实记录实际处理而非仅声称通过。处置及工程报告均须列出修订基础决策、授权/保护依据、依赖链和最终决策，区分编辑原先拒绝与依赖传播导致的退回。记录每个事务的锚点、属性、候选ID、过滤状态、权限及冲突/应用结果。执行回执记录本次输入版本、输入/输出SHA256、实际命令与软件版本、渲染对应关系；不得伪造运行记录或以报告替代内容验证。文件可按这些义务组织合理JSON结构，保留专项公开契约要求。

任务执行时限为3600秒。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
