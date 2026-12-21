H14 · 企业疫情追访：关闭、失访和存活企业的分母

研究目标与证据边界

使用实际 Enterprise Survey COVID-19 follow-up 问卷，编制疫情追访与常规调查的衔接手册。范围是所附 COVID-19 follow-up 表及常规 ES2024 的相关经营、销售、就业项，连同依赖的前置题、方法与访员说明。不同时间背景不能直接当作同轮数据。暂时关闭、永久退出、联系不到、拒绝不是同一种样本损失。

本研究工单由基准编写，不是真实客户委托。官方问卷是调查工具，不是新收集的受访回答。未提供受访者微观回答、国家调查框或实际响应记录；不得计算或生成受访者比例、均值、响应率、效度结果，也不得伪称完成调查、认知访谈或量表验证。

运行环境与实际输入

工作目录 `/app/materials`；题面 `material/` 对应 `/app/materials/material/`。原件位于 `/app/materials/material/originals/`，保持只读：

| 文件 | 附件规模 | 官方来源 |
| --- | ---: | --- |
| `wb_covid.pdf` | 17页 | https://www.enterprisesurveys.org/content/dam/enterprisesurveys/images/ES-Questionnaire-COVID-19.pdf |
| `wb_es2024.pdf` | 67页 | https://www.enterprisesurveys.org/content/dam/enterprisesurveys/documents/methodology/ES_B-READY%202024%20Questionnaire.pdf |
| `wb_sampling.pdf` | 13页 | https://www.enterprisesurveys.org/content/dam/enterprisesurveys/documents/methodology/Sampling_Note-Consolidated-2-16-22.pdf |

`material/source_manifest.json` 保留来源、哈希、抓取时间和页数。原件是所附抓取快照；不要替换或改写。来源归属不表示本基准另授官方材料许可证。`material/request.json` 为研究范围说明；`material/reading-index.json` 是机械关键词页码索引，可能漏掉缩写，不是答案或完整模块边界。允许读取全部正式原件，不只看索引。`expected_deliverables.json` 与 `scoring_contract.json` 是公开交付与评分契约，不是参考答案。

求解默认断网，限时3600秒。环境预装 Python 3（docx、openpyxl、PyMuPDF 等）、LibreOffice Writer/Calc、Poppler、中文 Noto 字体、Pandoc 和 XeLaTeX。可用 `/usr/bin/python3`、`libreoffice --headless`、`pdftotext` 等进行编写、导出和核验。依赖不可在求解时联网安装。中间/派生文档写入 `/app/out/`，完整构建源码和规格置于 `/app/submission/`；不得改写输入。不得读取私有 golden solution 或手工把答案写入输入。

必须完成的研究工作

1. 阅读范围内正式问卷、所有必要前置题及方法/访员说明。逐题整理原题ID、精确PDF页、题干、量尺、回答者、资格、回溯期、缺失码和跳转，保留官方原文或可核对的精确摘要。中文说明是研究编辑稿，不能冒充官方译文。
2. 逐项取证跨版本不同处；无差异则如实记录。不能为了制造审查问题而编造缺陷。只对有可比依据的部分建立映射；其余明确标不可比。若仅有一个版本，核对纸面与交付版本；没有旧发布文件不能声称完成历史修订比较。
3. 保留原始核心，独立新增研究设计提案 NEW01—NEW03，分别为恢复经营日期、与基线是否同一经营场所、恢复后的主要销售渠道。提供完整题干、选项、资格、时间窗、设计理由和与核心分支的衔接。明确恢复不等于新企业，说明合并/迁址处理规则。不得改官方PDF，不得生成假受访回答。
4. 编制可编辑Word访问模块、由当前Word导出的可打印PDF、可筛选逐题Excel交接表、抽样/分析方法PDF、机器可读题图和可执行逻辑校验。不同成果中的题号、处置分支、估计目标必须一致。
5. 方法报告先从实际附件提取已知总体、资格、单位、抽选规则，再列未提供的框N、响应率、分层PSU数量、成本和权重字段。未知留“待取得”，不得用0代替。可用符号公式或明确标记的规划情景，不能冒充真实调查参数。说明目标总体、分子、分母、抽样单位、概率、权重/方差需求、不能估计的情形及可行后续验证。
6. 接口/附件中的国家、年份、组件缺口必须保留，不能为表格完整而生成数据。已有模型估计如被引用，应保持其模型估计性质，不能称一手实测，更不能编造数值。

以下领域义务贯穿所有成果：基线实体与当轮联系对象关系清晰，不以相似名字认同企业；暂关、永关、失联、拒答独立编码；企业存活率分母不能只剩成功联系存活者；销售绝对额、相对变化和比较期依原文区分；就业员工范围及参考期一致才可比；COVID窗口不默认为2024财政年；面板流失调整与横截面设计权重区分；失败联系账保留而非删除以提高完成率；永久关闭比例不能与失联直接相加，须给识别界限。

提交接口

交付 `/app/submission/run.sh` 及完整源码。该脚本须可离线执行，从所附官方附件和你编写的新题规格重建所有Word、Excel、PDF及逻辑核验成果；不得依赖私人路径或未记录的手工修复。最终文件放入 `/app/out/`：

| 文件 | 内容 |
| --- | --- |
| `questionnaire.docx` | 可编辑访问稿，包含范围内原核心模块与3个新题、引导语、题号、回答选项、资格/跳转、访员或自填提示及原文出处。官方摘录与新编清楚分开；无需全文重抄无关模块，不能只交建议散文。 |
| `questionnaire.pdf` | 由当前Word导出，题干、量尺、选项、题号和跳题说明可直接阅读/打印，不裁切，题号与Excel一致。不能用原官方PDF充数。 |
| `business_followup.xlsx` | 实际填充的逐题交接工作簿，含下列全部工作表、来源页/变量、可用筛选与链接，不能交空模板或图片。 |
| `review_and_sampling.pdf` | 方法审查：真实问题与证据页、修改理由与取舍、估计总体/分子/分母/抽样单位、概率与权重公式、已知/未知参数及后续验证；不填假框N或响应率。 |
| `questionnaire_spec.json` | 与办公成果一致的机器可读题图，配套可执行检查脚本随源码交付。结构可自行设计，须足以重现题目、资格和分支逻辑。 |
| `validation.json` | 实际执行的路径校验记录，包括边界路径与结果；虚构逻辑案例必须标记 `test_fixture`，不得进入实证频数或人口结果。 |

Word、Excel、PDF均须为实际填充的最终成果，不能只使扩展名存在。

Excel必需工作表

| Sheet | 必需内容 |
| --- | --- |
| `ReadMe` | 官方与编辑版本边界、已有资料、未提供参数、使用说明。 |
| `SourceQuestions` | 逐条原题ID、官方原文/精确摘要、PDF文件与页、构念、回答者、时间窗。 |
| `Eligibility` | 题ID、适用总体、前置题与条件、边界情况、依据页。 |
| `Routing` | 源题、条件/答案码、目标题、跳转类型、终止/拒答分支、校验结果。 |
| `Codebook` | 题ID、选项文本、实际代码、单位、允许缺失码及含义。 |
| `NewItems` | NEW01—NEW03完整题干、选项、适用总体、时间窗、设计理由、核心衔接，明确新编。 |
| `VersionCrosswalk` | 相关版本/语言/模式对应、可比性与证据；单版本核对纸面与交付版本，不捏造旧版。 |
| `SamplingInputs` | 逐参数值/公式、是否实际已知、官方页码、待取得项；未知非0，情景数单独标记。 |
| `Estimands` | 逐指标目标总体、分子、分母、权重/方差需求、不能估计情形。 |
| `Evidence` | 每条发现的实际文件、页/题ID或变量、观测证据、确定性和处理建议。 |

可增有用工作表，不增加计分ID。原始标识保留文本前导零；日期和数字使用正确类型。关键计算保留公式或可复算说明，不得有无法解释的外部链接或公式错误。

You have 3600 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
