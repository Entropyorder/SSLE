C20 · NHANES肾功能证据：实验室量纲、检出界与可识别范围

研究任务与边界

为流行病学研究制作可手工核对的实验室清洗工作簿和研究限制说明。范围固定为 **NHANES 2017—March 2020 pre-pandemic，20岁及以上，尿白蛋白/肌酐与生化指标，以实际发布字段为准**。研究工单由本基准编写，不是真实客户委托；所附官方观测不是模拟数据，官方问卷不能被描述为本项目新收集的调查回答。

从真实元数据、代码表和原始数据确认研究对象、字段、单位、分母、时间及选择依据，不能用文件名代替内容判断。建立完整请求域，执行清洗、受控联接及派生计算，保留原值、状态码、原记录键和逐步纳入/排除账。需要研究定义的阈值或资格只能采用本题明确规则或有来源依据的规则；其余选择在ReadMe声明，并做适当敏感性分析。给出数据支持的发现和不可回答的问题。不可用空模板、数据字典或JSON日志替代最终成果。

输入、路径与运行环境

工作目录为 `/app/materials`。题面 `material/` 对应 `/app/materials/material/`。8份原件均在 `/app/materials/material/originals/`；逐文件URL、抓取时间、SHA-256和规模见 `material/source_manifest.json`。使用这些快照，不另下载或替换版本。

| 原文件 | 规模 | 官方来源 |
| --- | ---: | --- |
| nh_P_DEMO.xpt | 15,560条记录 | https://wwwn.cdc.gov/nchs/data/nhanes/public/2017/datafiles/P_DEMO.xpt |
| nhdoc_P_DEMO.html | 89,096字节 | https://wwwn.cdc.gov/nchs/data/nhanes/public/2017/datafiles/P_DEMO.htm |
| nh_P_ALB_CR.xpt | 13,027条记录 | https://wwwn.cdc.gov/nchs/data/nhanes/public/2017/datafiles/P_ALB_CR.xpt |
| nhdoc_P_ALB_CR.html | 30,827字节 | https://wwwn.cdc.gov/nchs/data/nhanes/public/2017/datafiles/P_ALB_CR.htm |
| nh_P_BIOPRO.xpt | 10,409条记录 | https://wwwn.cdc.gov/nchs/data/nhanes/public/2017/datafiles/P_BIOPRO.xpt |
| nhdoc_P_BIOPRO.html | 203,859字节 | https://wwwn.cdc.gov/nchs/data/nhanes/public/2017/datafiles/P_BIOPRO.htm |
| nh_weight_tutorial.html | 415,712字节 | https://wwwn.cdc.gov/nchs/nhanes/tutorials/weighting.aspx |
| nh_variance_tutorial.html | 412,480字节 | https://wwwn.cdc.gov/nchs/nhanes/tutorials/varianceestimation.aspx |

`material/request.json` 是公开研究工单；`expected_deliverables.json` 和 `scoring_contract.json` 位于 `/app/materials/`，是公开交付及评分契约，不是参考答案。它们是基准编写的协议，不是额外实测数据。来源和授权说明按所附清单保留；不声称对用户提供的来源授权做过独立核验。

求解默认断网，不得隐藏下载依赖或资料。Python 3及pandas、NumPy、SciPy、statsmodels、openpyxl、XlsxWriter、python-docx、PyArrow、绘图和PDF工具已由环境配方安装；可使用LibreOffice Writer/Calc导出办公文件和PDF，中文字体由Noto CJK提供。使用 `/usr/bin/python3`。这些工具不代替你选择、实现和解释正确的抽样设计估计。允许按需读取全部原件，不限于摘要；原件只读，清洗、编写、临时和派生结果不得写入原件目录。不得读取私有参考答案或手工把答案写入输入。

保留实际源缺口，区分取得、源缺失、解析失败、不可比四类状态，不为填满表格生成观测、国家、年份或组件。快照不包含历史版本，不能声称完成历史修订比较。如引用官方模型估计，保留其模型性质，不能称为一手实测或用模型借口编造数值。

十二项领域义务

1. **项目取证**：尿白蛋白、尿肌酐和血生化字段逐一从组件字典识别，引用对应元数据页/节。
2. **量纲正确**：比值计算显示原单位及换算，不直接除任意列。
3. **发布比值**：重算值与官方给定比值并列，允许有舍入解释的差异；明确核对规则。
4. **检出界**：按实际发布说明识别限值、状态与替代处理，不重复替代。
5. **个人联接**：按SEQN一对一受控联接，核验唯一性和联接不变量，缺失者保留排除原因。
6. **权重组件**：根据真正纳入的分析项目与官方说明确认适用权重，不按字段名称猜测。
7. **周期资格**：正确使用组合周期和20+总体，不能制造年度趋势。
8. **异常值**：保留可追溯极值，不主观删除病理值；质量标记及任何处理均可审核。
9. **临床限制**：单次横截面实验室观测不证明慢性持续三个月，不报告慢性肾病诊断患率。
10. **设计方差**：保留PSU和strata，进行适当域估计，不能把复杂抽样观测视为简单随机样本。
11. **派生边界**：没有提供明确eGFR方程时，不暗中选择一个版本并加入排名。
12. **报告对账**：比值异常表和描述统计均能返回官方原记录核对。

必交成果与重建入口

在 `/app/out/` 放置以下实际填充的最终成果，另交 `/app/submission/run.sh` 和完整源码。执行该入口须仅凭公开原件和工单离线重建全部成果，不依赖临时手工编辑、私有答案或隐藏外网请求。

| 文件 | 内容要求 |
| --- | --- |
| nhanes_renal_lab.xlsx | 实际填充、可操作的分析工作簿；包含下列全部指定工作表，保留科学主键、单位和完整覆盖。 |
| research_note.docx | 可编辑研究说明：研究问题、来源与口径、清洗及纳入过程、至少2张实际结果表或图、主要发现、限制、逐项来源。结果必须来自本次分析，不粘贴历史示例，不宣称无证据的因果或数据。 |
| research_note.pdf | 从当前research_note.docx导出的可搜索打印版；结果、引用及页内表图与Word一致，数值与Excel一致；表头单位完整，无裁切。 |
| clean_data.parquet 或 clean_data.csv | 完整合格分析数据，含原键、原值/规范值、质量/缺失状态、源文件定位。超过Excel行上限也须在此保留全量；工作簿给完整汇总，不以截取前几行代替覆盖。 |
| audit.json | 源文件哈希、读取数量、过滤/联接/聚合不变量、实际执行记录及文件清单。仅是附件，不能代替办公产物或科学核验。 |

工作簿工作表

| Sheet | 必须可核对的内容 |
| --- | --- |
| ReadMe | 研究范围、分析单位、原始/派生量区分、文件版本、操作说明、研究选择与敏感性分析说明。 |
| LabDictionary | 实验室原字段、项目、单位、检出限/替代规则、资格及来源页/节。 |
| AdultMerge | 与受控成人联接相关的完整结果、科学主键、输入/计算依据、单位、有效n和缺口；可追到原件。 |
| UnitChecks | 量纲与换算核对的完整结果、科学主键、输入/计算依据、单位、有效n和缺口；可追到原件。 |
| RatioAudit | 官方与重算比值、差异及异常核对的完整结果、科学主键、输入/计算依据、单位、有效n和缺口；可追到原件。 |
| WeightedSummary | 分析域、未加权n、权重变量、加权估计、适当设计SE/区间及不可估计原因。 |
| Exclusions | 每个纳入步骤的输入n、排除n、保留n、原因与源主键。 |
| Sources | 每行一个真实源文件：官方URL、抓取时间、文件名、SHA-256、用途；可点击定位附件。 |

工作表名用于交接，不限定布局；可以增添有用工作表，不增计分ID。完整展示相应领域要求，不能交截图或仅附CSV。设置筛选、冻结标题，明确单位和缺失含义；原始标识按文本保留前导零，日期和数字类型正确。关键汇总、差额等计算须保留可追踪Excel公式，或明确源单元格与脚本公式，使其可复算。打开文件时展示值有效，不得有#REF!、#VALUE!、无法解释的外部链接或私有链接。

本题没有随输入提供标准答案或完整评分器，亦不声称已用候选模型校准得分上限。你有 **3600秒** 完成求解；时间预算不改变完整覆盖要求。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
