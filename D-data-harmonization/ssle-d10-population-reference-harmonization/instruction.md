C12 · 欧洲年初人口：统计日期与国家组口径

研究任务与范围

比较研究发现 Eurostat 与 WDI 人口不相等。请制作来源对账工作簿与方法说明，区分年初人口与另一来源的年度人口口径，不任意选一个当真值。本工单由基准编写，不是真实客户委托；官方资料不是本次新收集的调查回答。

研究范围固定为德国、法国、意大利、西班牙、波兰、荷兰，2015—2023 年。读取 Eurostat 原件全部可得年龄和性别，重建 0—14、15—64、65+ 和总人口，并与 WDI 总人口作来源对照。不得以一个国家、一个年份或摘要替代全范围研究。

环境、原件与来源

工作目录为 `/app/materials`。题面中的 `material/` 对应 `/app/materials/material/`，原件在 `/app/materials/material/originals/`。这五份原件是本次抓取快照，保持只读，不重新下载或替换版本。`material/source_manifest.json` 提供官方 URL、抓取时间、SHA-256 和内容规模；请实际读取原件验证，而不是把清单当作分析结果。`material/request.json` 为随附请求信息。`expected_deliverables.json` 和 `scoring_contract.json` 是公开交付、评分契约，不是参考答案。

| 原件 | 快照规模 | 官方来源 |
| --- | --- | --- |
| `full_eu_demo_pjan.json` | 16,686 个非空观测，维度 1 × 1 × 103 × 3 × 6 × 9 | https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/demo_pjan?lang=EN&sinceTimePeriod=2015&untilTimePeriod=2023&geo=DE&geo=FR&geo=IT&geo=ES&geo=PL&geo=NL |
| `wb_SP.POP.TOTL.json` | 6,384 条记录，其中非空值 6,360 条；原件覆盖 2000—2023 年和研究范围外实体 | https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL?format=json&date=2000:2023&per_page=20000 |
| `meta_SP.POP.TOTL.json` | 1,099 字节官方指标元数据 | https://api.worldbank.org/v2/indicator/SP.POP.TOTL?format=json |
| `wb_countries.json` | 113,954 字节官方实体元数据 | https://api.worldbank.org/v2/country?format=json&per_page=400 |
| `eu_api.html` | 217,119 字节官方 API 说明 | https://ec.europa.eu/eurostat/web/user-guides/data-browser/api-data-access/api-introduction |

接口返回的国家、年份、组件缺口必须保留，不能为表格完整性生成数据。没有旧发布文件就不能声称做过历史版本修订比较。官方模型估计应保留真实数据性质，不称为一手实测，也不能与凭空编造数值混淆。资料不足以证明领土或人口口径可比时，应记待核，不自行补写原因。

容器预装 Python 3、pandas、NumPy、SciPy、openpyxl、XlsxWriter、python-docx、PyArrow、Matplotlib、LibreOffice Writer/Calc、PDF 文本/渲染工具及中西文字体。可使用 `/usr/bin/python3`、`libreoffice --headless`、`pdftotext` 等现有工具；软件版本清单在 `/opt/package-versions.txt`。执行默认断网，不得依赖运行时安装或外网下载。不得读取私有答案。时间预算为 3600 秒。

研究流程与十二项领域义务

先依据附件真实元数据、代码表和原数据定位研究对象，确认指标、字段、单位、分母和时间，并记录选择依据；文件名只是线索。建立完整请求域，执行清洗、受控联接和规定派生计算，保留原值、状态码、原记录键及每一步纳入/排除账。需要研究定义的阈值或资格只能采用题面明确规则或有来源依据的规则；其他选择在 `ReadMe` 声明并做适当敏感性分析。

1. **统计时点**：区分 Eurostat 年初人口日期与 WDI 实际元数据的时间口径。
2. **年龄性别汇总**：采用互斥单岁年龄和顶端年龄组聚合，排除重叠总计及年龄不明，记录不明残余。覆盖全部可得性别与年龄，而非仅抽取总计。
3. **实体联接**：显式列出 EU 两字母国家代码与 ISO3 的映射和依据，不靠模糊名称联接。
4. **年度对齐**：保留原参考期，不为数值接近偷偷平移一年。
5. **差额单位**：明确绝对人数差的方向、人数单位及百分比差的分母。
6. **来源不覆盖**：保留两来源原值，不把差值视为清洗错误自动抹平。
7. **状态处理**：各源暂定、估计等状态使用独立字段；缺少状态信息不等于已经核实。
8. **可比性**：国家领土或人口口径说明不足时标待核，不臆测原因。
9. **双重核对**：分别对账年龄聚合与原 `TOTAL`、男加女与总性别；差异不得归零覆盖。
10. **图表**：差额走势图显示正负，并附统计时点说明。
11. **差异归因**：只有文档证据支持的原因可写为确定归因，未证实的原因记为假说。
12. **报告绑定**：每个差异案例都对应两源文件及可复核的记录定位。

写出当前资料支持的发现和不可回答的问题。正确披露不能计算或证据缺失的项目，不以模拟数值补全；但不能以一段“无法完成”的说明替代已有资料支持的分析和办公成果。

交付与可复现接口

将最终文件写入 `/app/out/`，另交可执行的 `/app/submission/run.sh` 及完整源码。该脚本必须从只读的 `material/originals/` 和工单离线重建全部产物，不依赖隐藏文件、临时手工编辑或先前输出。清洗、派生、编写结果写在输出目录，不修改原件。

| 文件 | 必需内容 |
| --- | --- |
| `population_source_bridge.xlsx` | 实际填充、可手工核对的分析工作簿，保留科学主键、单位和完整覆盖。 |
| `research_note.docx` | 可编辑研究说明，包含研究问题、来源与口径、清洗和纳入过程、至少两张实际结果表或图、主要发现、限制和逐项来源。 |
| `research_note.pdf` | 从当前 DOCX 导出的可搜索打印版，结果、页内表图和引用与 Word 一致；表头单位完整，图表无裁切，数值与 Excel 一致。 |
| `clean_data.parquet` 或 `clean_data.csv` | 完整合格分析数据，包含原键、原值/规范值、质量/缺失状态和源文件定位。超过 Excel 行数上限的数据必须全量保存在此，Excel 提供完整汇总，不截取原始前几行代替。 |
| `audit.json` | 源文件哈希、读取数量、过滤/联接/聚合不变量、实际执行记录和文件清单。是审计附件，不代替研究及办公产物。 |

Excel、Word、PDF 必须是实际填充的最终成果；空模板、数据字典、JSON 日志或仅存在的扩展名均不能替代。Excel 必需工作表如下，可增加有用工作表但不增加评分 ID：

| Sheet | 必需内容 |
| --- | --- |
| `ReadMe` | 研究范围、分析单位、原始与派生量区分、文件版本、处理选择和操作说明。 |
| `Eurostat` | 全部对应领域结果、科学主键、输入/计算依据、单位、有效 n、缺口及原件追溯。 |
| `WorldBank` | 全部对应领域结果、科学主键、输入/计算依据、单位、有效 n、缺口及原件追溯。 |
| `PairedComparison` | 完整配对比较及对应领域结果、科学主键、输入/计算依据、单位、有效 n、缺口及原件追溯。 |
| `DefinitionEvidence` | 对应领域的定义证据、科学主键、输入/计算依据、单位、有效 n、缺口及原件追溯。 |
| `Exceptions` | 原记录主键、异常类型、原值、依据、采用/保留/排除决定。 |
| `Sources` | 每行一个真实源文件，含官方 URL、抓取时间、文件名、SHA-256、用途及可点击的附件定位。 |

工作表名称用于交接，不要求复刻特定布局。保留文本标识的前导零，日期和数字使用正确类型，设置筛选和冻结标题，说明单位与缺失。关键计算使用可追踪 Excel 公式，或明确源单元格与脚本公式/可复算计算说明；打开文件应展示有效值，不出现无法解释的外部链接、私有链接、`#REF!` 或 `#VALUE!`。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
