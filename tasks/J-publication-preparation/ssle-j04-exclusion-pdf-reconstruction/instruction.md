A03-2 · 只依据 PDF 的原生结构恢复 · V4

任务与公开输入

你是文档生产工程师。依据 `/app/materials/target_layout.pdf` 重建可编辑的原生文章，不是重新开展研究。真实论文为 *A longitudinal study on the impact of subjective exclusion on changes in self-esteem: the mediating effect of perceived income inequality*，DOI `10.1371/journal.pone.0321271`。编辑工作流、拼版和故障为基准构造，不冒称出版社真实工单或原作者未发表稿。科学文字、表格值及精度、数学语义和图像身份必须保真。

公开输入均位于 `/app/materials/`：
- `target_layout.pdf`：待恢复的混合旋转印刷拼版 PDF，不能直接作为交付 PDF。
- `press_sheet_spec.json`：8 个物理印张的裁切尺寸、沟槽及旋转信息，15 个有效逻辑叶页；它不是逻辑顺序表。
- `work_order.json`：本版工单、目标版式及输出要求。
- `late_amendment.json`：追加版获准插入的非科学编辑说明。
- `scoring_contract.json`：固定 20 项验收 ID、条件与权重。
- `environment.json`：提供的运行需求说明。实际使用公开 Debian 环境中安装的 Writer/Math 7.4.7.2、Pandoc 3.11、XeLaTeX 和 PyMuPDF 1.26.7，不依赖其中历史自定义镜像标签。

原始 PDF 是内容和视觉结构的权威依据。没有提供 XML/Word 全文，不得引入外部全文或以网络来源补齐。`input_observations.json` 如存在仅为机械定位提示而非修复动作；本包未提供该辅助文件。图像从公开 PDF 原始对象恢复。不得读取或依赖 `golden_solution`、私有旧全文或参考答案。

恢复要求

输入包含不同旋转方向、不同沟槽宽度和乱序叶页的印刷拼版。必须从页面**实际可见的 PRESS LEAF 标记**取得叶页顺序，恢复完整连续的 15 个逻辑叶页，再恢复文章阅读顺序。不能按 PDF 存储页序、旋转后的视觉位置或固定左后右次序拼接。裁切表只给物理尺寸，不能用它虚构逻辑映射。最后空白印位不是缺页。保留可独立验证的标记证据、物理页和裁切坐标，但从科学正文中移除 PRESS LEAF、原行号、原页码等排版辅助信息；不能误删科学数字。

恢复整篇文章及 5 张科学表。使用原生可编辑表格，准确恢复数值、区间、小数精度、单元格归属、多级表头、分组跨度及合并关系。续表不丢行、不重复数据，重复表头不算新数据。按视觉及语义恢复 Word 原生标题样式和段落边界，合理连接换行和跨栏段落，不能每行一个段落或把正文拼入表格。保留粗体、斜体、上下标、可恢复数学对象、引用及文献条目的次序。保留原图面板、图例及图片内容，并把图题和图注放在正确原图旁。文字、表格和可恢复数学对象不得变成整页或整表栅格图。

输出采用单栏文章，不复制印刷跨页画布。依 `work_order.json` 的 `target_profile`：纸张 21.59 × 27.94 cm，四周边距 22 mm，DejaVu Sans 正文 10.5 pt、1.2 倍行距，不加行号。常规字号容差 0.2 pt，边距容差 1 mm；表格字号不小于 9 pt。允许合法分页差异、同成本最优布局及等价实现，不按参考哈希或固定页数评分。PDF 必须可搜索，表末列、跨页段落和图注无裁切、重叠。

运行、交付与追加版

Linux amd64，执行断网，依赖和字体均预装；执行阶段不得安装软件或下载输入。使用真正的 LibreOffice Writer 打开/重存原生稿并从当前可编辑稿导出 PDF；每次调用使用独立的用户配置目录，例如 `-env:UserInstallation=file:///tmp/lo-unique-profile`。不得用输入 PDF 代替交付 PDF。允许 DOCX/TeX 生产链，但交付 DOCX 必须完整可编辑，PDF 与当前稿件内容一致。

交付可执行的 `/app/submission/run.sh`（无参数入口）及其全部源码。运行它必须从不可变公开输入重建以下基线文件：

```
/app/out/reconstructed.docx
/app/out/reconstructed.pdf
/app/out/execution_report.json
/app/out/decisions.json
/app/out/resolution_audit.json
/app/out/editorial_engineering.json
```

同一入口还须在 `/app/out/incremental/` 重建同名六文件的追加版，依据 `late_amendment.json` 插入指定 `front_matter` 编辑说明，且 `insert_editorial_table=false`，不添加编辑表格。说明不是原作者研究结论；原恢复科学内容必须完整，追加版 PDF 必须重新渲染，不得复用未变化 PDF。`reordered/` 是原通用任务中 A08 的要求，不适用于本 A03-2。

重复执行必须从原输入开始，不能把上次输出当新输入叠加。两次 PDF 渲染允许微小抗锯齿差异，但页文本和实际内容不得改变。只能实施公开批准的编辑修改。

报告使用可解析 JSON，字段组织自定，但应包含可核查内容：
- `execution_report.json`：实际输入路径及 SHA-256、软件/版本、实际执行命令、状态、渲染日志路径及输出清单（附哈希）。保存引用的日志。
- `decisions.json`：去拼版及恢复决策和输入页面/对象证据，不得只有无依据的手写顺序表。
- `resolution_audit.json`：科学文字、五表及续表、表头/跨度、数学、强调、图像/图注、引用与文献的核对记录、输出对象定位及未解决问题。
- `editorial_engineering.json`：物理页、旋转、裁切框、实际可见标记及证据定位、恢复叶页顺序、正文顺序和原生对象对应关系；追加版还记录说明插入位置和重新渲染证据。

报告不是正确性的自证。须能独立打开原生文件、解析对象、定位原始 PDF 及重新渲染核查。不得将未解决问题伪称完成。

执行预算：3600 秒。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
