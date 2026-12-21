A03-1 · 只依据PDF的原生结构恢复 · V4

任务与输入

你是文档生产工程师。本题基于真实论文《Confidence in elections among U.S. local officials: Effects of social trust, partisanship and political ambition》（DOI https://doi.org/10.1371/journal.pone.0324794）。编辑工作流、拼版及故障为基准构造，不冒称出版社真实工单。研究文字、表格数值和公式语义必须保真；任务不是重新开展研究。

公开输入位于 `/app/materials/`：`target_layout.pdf` 是需恢复的输入拼版PDF，不是可直接提交的目标答案；`figures/` 提供原图；`work_order.json`、`press_sheet_spec.json`、`late_amendment.json`、`scoring_contract.json` 和 `environment.json` 为公开规范。不得读取 golden_solution、私有全文、网络来源或未提供的XML/Word全文。若提供 input_observations.json，它仅是机械提取的对象定位信息，不是修复步骤；以原PDF为准。

Linux amd64，执行阶段断网；LibreOffice Writer/Math 7.4.7.2、Pandoc 3.11、XeLaTeX、DejaVu和Noto CJK字体、Python docx/uno/lxml/PIL/openpyxl、PyMuPDF 1.26.7及Poppler已在镜像内安装。使用 `/usr/bin/python3` 访问 UNO。每次LibreOffice调用必须使用不同的隔离用户配置目录，例如 `-env:UserInstallation=file:///tmp/unique-profile`。`environment.json` 中旧镜像标签仅为来源环境说明，不要求使用或拉取该历史镜像；当前镜像以环境Dockerfile为准。

当前工单

恢复混合旋转印刷拼版：输入包含旋转方向不同、沟槽宽度不同、叶页顺序打乱的印刷拼版。用页面实际可见 **PRESS LEAF** 页序标记恢复完整连续的21个逻辑叶页，再恢复文章阅读顺序。裁切表只给物理尺寸，不给逻辑页映射；不能按PDF存储页序、旋转后的视觉位置或固定左右顺序拼接。最后空白印位不是缺页。辅助页标、行号及页码不属于科学正文。

恢复两张可编辑科学表，包括跨页续表、可见多级表头及分组跨度；不得将整页或整表截图冒充可编辑对象。保留科学数字、区间、原精度、单元格归属、公式语义、正文强调及上下标、参考文献顺序、原图完整内容和正确图注关系。合理连接换行、跨栏和跨页段落，恢复Word原生标题样式。

输出为单栏文章：A4（21 × 29.7 cm），四周25 mm边距，DejaVu Serif正文11 pt，1.5倍行距，无行号。常规字号容差0.2 pt，边距容差1 mm，表格字体不小于9 pt。允许合法分页差异、同成本最优布局及等价实现，不按参考哈希或页数判分。

交付与运行

在 `/app/out/` 交付：

- `reconstructed.docx`：可编辑原生Word稿；
- `reconstructed.pdf`：由当前DOCX通过所装Writer重新渲染的可搜索PDF，不可用输入PDF替换；
- `execution_report.json`：实际输入SHA256、工具版本、执行命令、渲染日志定位及输出清单/哈希；
- `decisions.json`：有源证据定位的编辑决定、物理页/裁切与可见叶页标识的对应、恢复顺序；
- `resolution_audit.json`：对象覆盖、表格/图注/样式恢复和未解决问题的证据位置；
- `editorial_engineering.json`：可复核的去拼版步骤、坐标系/旋转/裁切记录、实际标记读取证据及恢复叶页顺序。

另交 `/app/submission/run.sh` 和全部源码。入口不带参数，离线执行，从原始公开输入完整重建基线以及 `/app/out/incremental/` 下同名六个文件。增量版在正文前加入 `late_amendment.json` 的 front_matter，作为明确非科学性的编辑发行说明；该文件规定不插入编辑表。保持原恢复内容并从增量DOCX重新渲染PDF，不复用基线PDF。重复执行必须从原输入开始，不能叠加上次输出；不得安装运行依赖。A08的 reordered/ 要求不适用于本题。

JSON报告必须是有效JSON；结构可自定，但上述证据必须可定位到输入/输出文件、对象、页或运行日志。报告、哈希和返回码不是内容正确性的自证。交付内容须可在本镜像的Writer原生API中重新打开，验证真实段落、表格、合并关系及版面；截图和JSON不能替代原生稿。执行时限3600秒。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
