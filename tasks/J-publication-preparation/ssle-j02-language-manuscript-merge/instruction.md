A02-3 · 无共享ID的独立分稿合并 · 第三版3（V4）

任务与来源
你是文档生产工程师。本题基于真实论文《Standard language proficiency as social capital: Impacts on subjective socioeconomic status in China》，DOI https://doi.org/10.1371/journal.pone.0334861。编辑工作流、故障和编辑加工材料均为基准构造，不冒称原作者未发表稿或出版社真实工单。不是重新开展研究；研究文字、表格数值与精度、公式语义和图像身份必须保持。

工作区与输入
原始材料只读位于 `/app/materials/`：`chapter_1.docx`、`chapter_2.docx`、`chapter_3.docx`、`target_template.docx`、`editor_transactions.json`、`editorial_sequence.json`、`late_amendment.json`、`work_order.json`、`scoring_contract.json`、`footnote_source_observations.json`、`environment.json` 和 `figures/`。以原始文档与本版工单、专项契约为准；观察文件只是机械提取，不提供修复动作或全局ID。不得访问 golden_solution 或参考答案。

Linux amd64，断网执行；LibreOffice Writer/Math 7.4.7.2、Pandoc 3.11、XeLaTeX、DejaVu和Noto CJK字体、PDF对象分析库已安装。Python 使用 `/usr/bin/python3`，可导入 docx、uno、lxml、PIL、fitz/pymupdf、openpyxl。必须使用已安装 Writer 打开、处理/渲染原生DOCX，不能用截图或JSON代替原生文档；每次调用使用隔离的 LibreOffice 用户配置目录。允许包级编辑后用 Writer 重新打开验证及生成PDF。

合稿工作
按输入规定的章节顺序合并所有源章节；不因相同开头删除边界段落。共6张科学表，保留其原生表结构、网格、单元格内容与精度；保留原生数学对象。无共享书目ID时按完整书目身份合并真正重复项，保留正文引用并维护其对应关系。独立分稿的局部rId、同名media和其他包资源必须正确迁移，图像内容与图注/引用不得串位。

本版含6个真实Word脚注，来自不同分稿；各稿重复使用局部footnote ID，但内容和锚点不同。逐分稿解析footnotes关系，将局部ID映射为全局唯一ID，重建包关系及命名空间。每个脚注必须仍引用于正确原段落，保留完整注释。不得仅拼接document.xml、用旧ID覆盖其他稿脚注、以首稿footnotes替代全部脚注或把脚注转为普通正文。追加版同样保留完整原生关系。

执行原三方编辑事务：先过滤状态，仅approved有效；pending高权限不能覆盖approved低权限。按对象/属性分别决策：最高有效权限只给出一个不同值时应用该值并排除低权限冲突；最高权限同级出现不同值时保留该属性基线并列为未决冲突，不能任取其一。同段独立属性继续执行，不被另一属性冲突阻断。按锚点保留批准编辑注释所需实例，不做全局同文去重；编辑说明独立成段，不混入科学段落、不替换研究结论。

统一有效样式到 `work_order.json` / `target_template.docx` 的目标规范，保留内联语义：DejaVu Serif，正文12pt，双倍行距，A4（21×29.7cm），四边28mm，行号。普通字号容差0.2pt、边距容差1mm；表格不得小于9pt。实际表、图注、标题和页脚不得不可读遮挡或裁切。允许合法分页、同成本最优布局及等价实现，不按参考哈希、私人分页或页数判分。

交付与复现
提供 `/app/submission/run.sh` 及全部源码；该入口不依赖旧输出，从原始输入重建：

- `/app/out/merged.docx`、`merged.pdf`；
- `/app/out/merge_report.json`、`execution_report.json`、`decisions.json`、`resolution_audit.json`、`editorial_engineering.json`；
- `/app/out/incremental/` 下的追加版，同一入口按 `late_amendment.json` 只加入指定编辑说明，并生成对应 `merged.docx`、`merged.pdf` 和适用报告，不重复正文、资源或原编辑说明。

本题是A02-3，原任务中“A08另交reordered/”不适用于本题。重复执行必须从原输入开始，不能把上次输出当新输入叠加。入口在空输出目录应可离线执行，不得修改原输入。PDF必须用指定Writer从当前对应DOCX实际渲染，不能提交过期PDF。两次渲染可有微小抗锯齿差异，但页文本和实际内容不得变化。

报告须是可读JSON，记录实际对象、源稿/锚点和结果定位，而非仅自述成功：merge_report记录章节、书目、图片、表与数学对象合并证据；decisions记录按对象/属性的事务决策；resolution_audit保留原三方事务、状态/权限过滤、冲突与保留的基线；editorial_engineering记录逐稿脚注旧ID到新ID及锚点迁移、相关包关系；execution_report记录来源DOI、实际输入哈希、命令、Writer版本、运行结果以及各DOCX与其PDF的对应证据。不强制未规定的JSON键名，但各义务须可定位与核验。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
