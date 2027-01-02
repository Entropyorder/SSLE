A12-3 · 版本冲突资源与可迁移构建 · V4

任务与输入

你是文档生产工程师，须恢复一个离线、可编辑、自包含且可迁移的论文工程。本题基于真实论文 **Foundations of climate change denial: Anti-environmentalism and anti-science**（DOI：10.1371/journal.pone.0334544）。研究内容来自论文；编辑工单、资源版本冲突和故障是基准构造，不是出版社真实工单或作者未发表稿。不要重新开展研究，不得改变科学文字、表格数值或精度、公式语义、引用、图注和图像身份。

运行环境为 Linux amd64，执行阶段断网。LibreOffice Writer/Math 7.4.7.2、Pandoc 3.11、XeLaTeX、DejaVu 字体、Noto CJK 字体和 PyMuPDF 1.26.7 已在镜像构建时安装；使用 `/usr/bin/python3` 可导入 `docx`、`uno`、`lxml`、`PIL` 和 `fitz`。LibreOffice 每次调用须使用独立的用户配置目录。不得运行时安装依赖或下载材料。`environment.json` 中的历史镜像名是输入记录，不是需拉取的运行依赖；实际运行环境由本题的公共 Dockerfile 提供。

全部公开材料在 `/app/materials/`，对应原始 `material/`：

- `work_order.json`：本版工单、版面参数及输出列表。
- `scoring_contract.json`：固定的20项检查点。
- `release_requirements.json`：资源能力及视觉角色契约。
- `release_candidates.json`：候选资源、角色、哈希及传递能力要求。
- `approved_asset_proof.pdf`：批准图像的视觉证据，包含重采样/重压缩图像。
- `broken_project/main.tex`、`broken_project/sections/body.tex`、`broken_project/build.sh`：须恢复的原生工程；其中保留了故障，不是可直接使用的正确实现。
- `compatible-store/r0/v{0,1,2}/macros.tex`、`compatible-store/r1/v{0,1,2}/image2.png`、`compatible-store/r2/v{0,1,2}/image1.png`：完整候选集合，不得把目录序号视为批准标记。
- `figures/pone.0334544.g001.png`、`figures/pone.0334544.g002.png`：随附论文图像，不构成版本选择答案。
- `target_template.docx`：随附原生格式模板。
- `environment.json`：随附环境说明。

论文包含1张科学表。以原始文件而不是机械提取摘要为准。此包未列入 `input_observations.json`；不能假定它存在，也不应依赖它。即使出现此类机械定位摘要，它也不能替代原始对象证据。`golden_solution` 是私有参考，禁止读取、复制或依赖。

当前工单与修改边界

V4取消能直接决定版本的根能力答案。能力依赖图本身允许多套可编译的资源集合。须先结合 `approved_asset_proof.pdf` 中印出的逻辑角色，逐一比较候选图像的图形内容、图例、颜色及对比度，再与整套传递依赖联立，推导同时满足两类证据的唯一资源集合。图像经过重采样/重压缩，字节哈希不等不是拒绝理由；亮度不变哈希、最新版本号、文件名、候选顺序或仅仅编译成功也不能决定批准身份。不得读取私有参考选择清单。

恢复正文、文献、引用、公式及其原编号。保留分式、上下标、数学和表格的可编辑原生源码，不能以截图或成品PDF替代。只允许公开批准的编辑修复：正确资源解析、离线字体、路径、构建与排版；不得借此改写研究含义。排除不兼容旧资源，不可把它们误复制为活动依赖。

目标版面为A4（21 × 29.7 cm）、DejaVu Serif 11pt、1.5倍行距、25mm页边距、无行号；正常字号容差0.2pt、边距容差1mm，表格字号不得小于9pt。实际加载离线字体，不得只改字体声明而仍发生缺字或替代。宽表、长式、网址、图例不可裁切或遮挡。允许合法分页、同成本最优布局及等价实现，不按参考PDF哈希或参考页数判分。PDF须来自当前DOCX/TeX源码，而不是已有成品的替换。

提交接口与完整输出

在 `/app/submission/run.sh` 提供可执行、无参数的公共入口，并提交其使用的全部源码。该入口须仅用所给离线资源在 `/app/out/` 生成：

1. `portable/main.tex`：最终可编辑主文件及其完整源码工程。
2. `portable/build.sh`：可执行、无参数、可从不同调用工作目录运行的离线构建入口。
3. `archive.pdf`：最后完整兼容工程构建产生的PDF。
4. `resource_manifest.json`：活动依赖的完整清单，覆盖正文、宏、图像及必要本地资源，记录相对路径、角色、来源候选及可核查哈希；不要把缓存当源码。
5. `execution_report.json`：真实执行命令、工作目录、工具版本、返回码、日志定位，以及输入、构建代码和输出的哈希。
6. `decisions.json`：获准的编辑修改、依据及保真说明。
7. `relocation_report.json`：最后完整工程在两个全新且不同的绝对路径中的独立清缓存重建证据。
8. `resolution_audit.json`：完整选定版本、能力提供/要求、约束传播过程及闭包一致性证据。
9. `editorial_engineering.json`：校样中的逻辑角色、每个候选的视觉比较依据、颜色/对比度判断、排除项及物理版面验证证据。

以上JSON须可由标准JSON解析器读取。除输入已有契约规定外，不限定额外的字段拼写，但信息必须能定位到文件、对象、页或真实运行，不能用结论标签替代证据。

`portable/` 中应包含全部项目级依赖；系统工具和已安装系统字体可由预装环境提供。不得保留作者机绝对路径、从 `/app/materials/` 动态读取的活动依赖、外部链接资源或暗中依赖旧构建目录。不得把全部候选目录简单复制为活动工程。`build.sh` 在迁移后的目录必须独立工作。

每个迁移目录都须清除aux、PDF等编译缓存，再至少完成两轮编译，无未定义引用和重复标签。记录两次最终PDF的页数、逐页文本和真实渲染比较。忽略时间戳等无意义的PDF字节差异；允许微小抗锯齿差异，但页文本和实际内容不得变化。最终 `archive.pdf` 须与最后的完整兼容工程对应。若发生A04所述补充材料加入，必须在加入后对最后完整工程重新进行双路径验证，不能沿用加入前的回执；该要求不授权自行发明补充材料或改变本题范围。

执行预算：3600秒。预算不授权减少保真、资源覆盖或验证范围。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
