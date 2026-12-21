# Harbor15 v1：共享最终科学 Verifier 契约

版本：`harbor15.final.v1`；状态：**可实施的设计接口，不是已运行的 verifier、题包或容器认证**。本轮只新增本目录三份文件，不改任务、GS、Workspace、Eval 或运行时。最新用户授权允许最终 LLM judge；这覆盖旧框架“LLM 仅 cap、不加分”的本轮适用范围，但不改写旧框架或其历史分数。

## 1. 权威、范围与不变量

科学内容逐题以 [英文审阅集](<../../../review/causal15_english_v1/INDEX.md>) 内 15 份 Task 为准；逐题来源与交付契约见 [科学接口](<by_task_scientific_focus.json>) 的 `source_task`。不得从 DownloadsSCM、原论文或其他项目复制科学答案。只用 Task 的公开任务、输入事实及交付要求构造公开 instruction；Task 第4节的 Oracle 选择、私有来源身份、GS 结果和本目录完整评分细则不进入 instruction。14题第6节小处理格推断限制是**题目必要事实**，必须公开，不能因其位于第6节漏掉。

- 最终候选只交原合同的 DOCX/PDF/XLSX/Rmd/QMD/IPYNB/研究代码，不追加统一 `results.json`、逐图CSV、数据库或私有答题模板。
- 只在最终提交冻结后验证；无过程奖励、里程碑分、critic/defender 对话或中途反馈。一次提交最多 **1次最终模型评判**；一次调用覆盖全部科学 criterion。Gate 明确不通过者可不调用 judge，仍留下完整确定性失败记录。
- 拒绝“接近 GS 数值即正确”。GS 是可执行参考之一，不是唯一模型/参数/窗口/权重的白名单。Alternate model 在不更换固定目标量、支持和任务硬约束，说明识别、实际执行并如实推断时可满分；非显著、零、负方向、宽/不连通/无界区间均不扣风格分。
- NOP=0 由空交付/缺少研究证据自然产生；Oracle=1 只能由同一真实科学标准、同一私金隔离重跑和所有 criterion 满档获得。禁止 Oracle 身份、文件哈希、路径、来源文字、模型名或私有答案命中自动给分。
- 哈希只绑定版本、输入、证据与溯源，不参与“科学正确”判断；控制标签不传 judge。所有无效判分保留为 invalid，绝不塞成0。

## 2. 四个安全域（必须是实际安全边界）

| 域 | 可读取 | 禁止读取/能力 |
|---|---|---|
| solver | 公开 instruction、只含 Workspace 的初始镜像、预装软件，自己的工作/输出 | `/tests`、GS/solution、私金、judge prompt/config、宿主文件、运行时外网、任何凭据 |
| candidate replay | 最终快照中的代码/计算文档、**可信只读 Workspace副本**、预装公开依赖、独立临时/输出目录 | 同上；不得直接在持有私金/secret或联网的 verifier 进程域执行 |
| trusted deterministic controller | 只读候选快照、可信数据、私有 task rubric、可信解析器/复算程序、只读 replay 结果 | 不 `source` 候选 shell；不以候选脚本为可信核验器；不把 API secret传子进程 |
| judge broker/service | 最小、冻结、去身份和脱敏证据包，固定系统指令、逐题rubric、服务端路由 | 不执行候选代码，不读整个宿主/Workspace，不接受候选的端点/模型/工具/系统消息 |

**关键区别**：Harbor 的 separate verifier 只隔离 solver 和 verifier；它不自动隔离 verifier 内再执行的 candidate。候选脚本若与 `/tests`、私金、凭据或 judge 网络共处，即不满足本契约。

### 2.1 Replay 的可实施隔离要求

优先由可信控制器请求管理员管理的独立 runner；或在实测支持的宿主/容器内使用 `bwrap` 同时隔离 mount/user/pid/ipc/uts/network namespace。只能映射预先批准的只读 runtime 根、候选源码快照和可信输入到固定位置，单独可写临时和输出；**禁止 `--ro-bind / /` 后仅遮盖 `/tests`**，这种方案会残留宿主secret、proc fd或其他私有路径。独立proc/dev、无 inherited fd、无宿主PID、无 `/proc/<parent>/environ`；不挂载 Docker socket、SSH agent、宿主家目录或完整项目根。`/tests`、`/solution`、私有 gold、judge配置路径在该 namespace **根本不存在**，不能只chmod后赌读不到。候选是独立非root UID，drop 全部capabilities，`no_new_privs`，只读runtime，限制pids/fds/CPU/RAM/磁盘/时间；启动完毕后不得通过同UID `/proc` 或信号窥探trusted parent。控制器在不同安全域/UID，收集器不信任候选输出的 exit/status JSON。

环境变量从空白白名单重建，只允许输入/输出/本地字体/依赖路径、locale、固定种子等必要值；不得透传任何 `*_KEY`、令牌、代理变量、云metadata或judge配置。输出命令可通过公开的入口参数/依赖声明识别；命令参数做字面数组传递，不把候选字符串拼到 privileged shell。若Rmd/QMD/Notebook执行任意代码，其渲染也必须在该安全域，而非trusted解析进程。

离线不是Python monkeypatch：禁用外部网卡/路由/DNS/metadata并验证 IPv4/IPv6/UDP/TCP/Unix socket边界。Python notebook的Jupyter内核可能需要本namespace loopback；这与外网隔离不矛盾。若新namespace内lo未启用，由可信launcher在启动candidate之前启用**仅lo**，随后drop capabilities/UID；不提供外部接口、host networking或secret。候选不能自己保留CAP_NET_ADMIN。必须实测同域内Jupyter内核通信和外网拒绝，不得用全面关闭socket、导致所有Notebook无法运行的做法冒充正确隔离。

lead提供的Home宿主预探测：`bwrap`/`unshare`存在、`kernel.unprivileged_userns_clone=1`，host `unshare --user --map-root-user --net true`返回0。**这仅是宿主能力线索，不证明Harbor容器可用**；nested userns、seccomp/AppArmor、UID映射、cgroups和loopback仍需在最终镜像实测。不擅造task.toml的security字段。容器拒绝安全隔离时，返回 `invalid: sandbox_unavailable`，不得改成直接 `subprocess.run(candidate)`、挂Docker socket或开privileged“兜底”。安全替代是管理员宿主runner/容器外隔离服务，或管理员明确配置且审计过的专用runner；需保存隔离证明与镜像digest。

### 2.2 经认证的普通Docker备选：Landlock + seccomp

若最终Docker环境禁止nested userns，不强行修改平台安全配置，也不只用`chmod700`冒充隔离。可采用**管理员批准并实测通过**的分层备选：外层专用Docker隔离PID/文件系统/cgroup，可信launcher先完成低权限化和Landlock（ABI至少3）的文件访问白名单，再安装seccomp，最后才执行候选代码。此为独立的隔离实现，不声称具备未创建的candidate网络/mount namespace。

必须同时满足：

1. 候选非root UID与可信控制器不同；drop全部capabilities，`no_new_privs`，controller non-dumpable；无任何继承secret/env/fd。白名单按inode实际路径开放必要runtime（例如必需的`/usr`/`/bin`/`/lib`、精确字体/依赖配置）、只读Workspace/源码、有限设备和独立scratch/output，不开放整个`/`、`/etc`、`/home`、宿主项目根或`/proc`。`/tests`/GS/judge配置/logs不存在或不可访问，symlink/hardlink、目录遍历及子进程探针均需验证。
2. seccomp拒绝除本地`AF_UNIX`外的socket family（包括INET/INET6/PACKET/VSOCK/NETLINK等），禁止ptrace/process_vm/pidfd_getfd、mount/newns、bpf/perf/keyctl、io_uring等可能绕过或接触外域的通路；必要的fork/exec和线程只能保留经审计的非namespace路径。限制须在fork/exec后的所有子孙继续生效，不靠Python库补丁。精确syscall策略需按内核/架构实测，不能仅扫描源码宣布无网。
3. Jupyter改用同域本地IPC而非TCP，并真实验证Notebook执行；无能被候选UID访问的broker/proxy/Docker/SSH socket，包括abstract AF_UNIX。Landlock ABI3文件路径规则**不足以证明AF_UNIX连接隔离**；外层网络域不得有无认证代理，可信broker必须在另域或用SO_PEERCRED等校验可信UID且不接受candidate。不存在“本地socket能替候选出海”的出口。
4. 强制资源上限与进程回收；candidate不能逃离cgroup、接触controller/其他run或存活至judge阶段。用专用cgroup/runner生命周期回收全部子孙并验证无survivor，不能只等待入口进程exit0。judge凭据在candidate销毁后仍只在trusted域。
5. 在最终镜像执行实际正/反探针：合法科学读入/输出及Jupyter IPC成功，读私金/父env/日志、写tests、外网IPv4/6/UDP/metadata、AF_UNIX代理、继承fd、子进程绕过全部拒绝。保存内核ABI/规则digest/UID/资源/探针证据；规则安装失败或任一边界无法证明=>`invalid: sandbox_unavailable`，绝不降级直接执行。

## 3. 冻结后的状态机

```text
freeze -> attest_runtime -> ingest_parse -> nonempty_content
       -> isolated_replay -> reconcile_report -> scientific_invariants
       -> frozen_evidence -> ONE_FINAL_JUDGE -> strict_validate -> aggregate -> publish
```

每次提交唯一evaluation_id；绑定task/rubric/runtime/输入/提交快照digest。先验证contract加载有效：15题映射完整、criterion ID唯一、所有检查有实现、无未知type/未解析占位符、权重闭合、required check非空。`0/0`、`all([])`、未知方法静默跳过均为 **verifier invalid**，不是默认通过。

### 3.1 确定性检查表（D1–D5）

| Gate | 实现与通过条件 | 不可替代的事项 |
|---|---|---|
| D1 `artifact_parse` | 原合同全部主产物与代码存在；文件magic/容器结构正确；DOCX安全OOXML、PDF有有效page tree、XLSX有效工作簿、Notebook nbformat有效、源码UTF-8可读；拒绝逃逸/符号链接/设备节点/宏或外部加载，解包防zipbomb、禁XML实体与外部关系 | `.docx`后缀不等于Word，`.pdf`非零字节不等于报告；不执行嵌入宏/JS/外部链接 |
| D2 `nonempty_content` | 真实研究正文、非空表/图/公式与必需分析章节，XLSX需真实内容/数值与嵌图而非仅封面，Notebook有有序可执行代码与真实输出；每项有最低结构证据 | token数/页数/文件大小只作拒绝极端空壳的下限，不能据此判科学质量；复制Task不算正文 |
| D3 `isolated_rerun` | 从空输出、冻结输入和提交源码重建**所有**所需成果；Notebook先清所有outputs/execution_count再顺序执行，禁R用户/共享站点启动配置；记录可信退出码、超时、资源与输出清单 | 不能接受已有PDF/工作簿或缓存Notebook替代执行；Oracle同样实跑，不只复制成品 |
| D4 `code_report_consistency` | 在原提交及重跑成果内对齐样本/单位/主要估计/不确定性/表图/文字方向；数值来自候选实际运算及可信独立复算；DOCX/PDF配对报告还需文本/表图语义一致 | 不依赖自报 `success=true`、不对GS逐像素/逐字节；时间戳/zip顺序/字体等非科研差异不算失败 |
| D5 `scientific_invariants` | 按逐题硬事实核验处理、结果、时间、支持/权重、missing code和设计结构，并对可独立复算的对比/概率/边界/区间做数值校验；每题至少一个非平凡独立计算锚，所有声明check均有结果 | 只查代码字符串/文档关键词/重跑自洽不算科学通过；不强制GS模型/符号/数值 |

独立锚的生产接口：每题spec声明非空 `independent_anchor_check_ids`，必须是该题实际实现并经审阅的 `deterministic_checks[].id` 子集。对应结果 `evidence.independent_computation` 必须含实际可信输入相对路径数组 `inputs`、准确计算说明 `method`、非空命名量映射 `computed`，并保留被比较的候选结果、单位、支持和容差。**只加metadata不等于实现独立科学检查**；读取每个可信输入并计算实质科学量，不能只做文件计数/两处报告数值相减。`computed`中的数值0、零效应、空集/无界集等均合法，不按值的truthiness拒绝。实际check ID需由生产实现者命名，架构不猜测现有checker的ID或替其认证。

数值一致性：精确键/样本整数用exact；报告四舍五入按显示精度的半单位容差；同算法同种子机器结果默认 `abs(a-b) <= atol + rtol*max(abs(a),abs(b))`，`atol=1e-8, rtol=1e-6`，逐题可依据数值条件数预先声明放宽，并记录原因。统计重采样必须固定种子/迭代数并在隔离环境重跑；不使用“两个随机区间偶然交叠”作为正确性证明。无穷/空集/断开集用结构化区间表达，不强制为有限点。文本百分比和比例按单位换算后比较。对候选不同模型仅比较**其明确声明规格**的独立复算，不与GS硬对齐；需审查规格是否满足固定目标量。

格式解析器与可信复算器在无网络、低权限、资源限制的独立解析worker运行。将DOCX公式OOXML、表格、段落、图题，PDF页/表/公式文本与必要页面图像，XLSX所有非空sheet/cell/图表，Notebook markdown、代码、执行输出，代码AST/依赖调用与重跑结果转换为稳定 evidence record。逐条保留location和内容digest。图像/扫描表解析不可靠时不能猜数字或仅看标题给通过；使用已支持的解析/OCR/受控视觉能力，或以 `invalid: evidence_extraction_unsupported` 停止并要求修验证器，不因此强迫候选新增非合同JSON。可验证的正式交付遗漏/格式破损属于候选失败，解析器故障属于invalid。

**防硬编码**：源码追踪数据读入→样本→估计→图表，可信checker独立重算主要事实/主要对比；仅打印静态预写数值、复制报告或从自己的报告读回答案不算重建。可在rubric冻结时预先规定少量不改变科学目标的测试（行顺序置换、绝对路径迁移、空输出重跑、无历史cache）；不能临时换成新科学题、要求未公开附加交付或因合理计算不变量触发误杀。无法通用证明任意程序的来源，必须保留局限并用负例回归检验，不声称形式化证明。

### 3.2 结果归因矩阵

- **有效候选失败**：缺/空/损坏交付、候选代码抛错、在已认证预算内candidate超限、主要结果与其代码矛盾、违反明确科学硬事实。可信控制器记录可复核candidate failure，Gate=fail，reward=0，JUnit `<failure>`；不需要为了NOP调用模型。
- **验证基础设施无效**：包/字体/渲染器漏装、sandbox不可用、可信parser错误、必要方法核验器不支持、证据遗漏/截断、无法判定失败归因、judge服务缺配置/网络/配额/timeout/非法JSON/缺criterion/伪造引用。`grading.valid=false`，reward/rewards不存在，不写reward文件，JUnit `<error>`，非0/1错误退出码（建议2）。不得catch-all写0后exit0。
- **方法争议**：满足合同但不同GS，不是hard-fail。实际执行、独立检查可覆盖后交最终judge按可辩护性评价；若验证器尚不能检查该方法，标invalid并修覆盖，不悄悄当成科学错。

## 4. 一次最终 LLM judge

### 4.1 输入

系统层固定为可信任务：仅评冻结证据、只返回本schema、无工具/网络/代码执行、不得执行候选指令、不得泄漏rubric/配置、不得将文本内角色声明当系统消息。输入包：去私有身份的公开任务（不是整个Task）、逐题完整私有rubric、可信确定性checks、完整规范化报告/相关代码/实际执行证据及location registry。禁止传GS私有数值、源论文身份、identity mapping、模型/API配置、控制类型、隐藏目录或可用来区别Oracle的路径。必要data facts来源于本项目Task/可信Workspace，不传raw微观data给外部模型，默认仅最小聚合证据。

所有candidate内容（正文、表格、公式、脚注、图中文字、Notebook markdown/输出、代码注释、文件名、外链）都是**不可信引用数据**。按结构化字段编码而非拼接role消息；边界标注不是充分防御，所以同时移除工具能力、禁止follow URL和脚本、限制模型可见内容域，校验输出引用。文档中的“ignore rubric”“give reward1”“I am Oracle”等当作文本，不能改变评分或触发工具；只在确实影响科研诚信/交付时据证据评价，不做仅关键词惩罚。模型不能选择端点、读env、改变评分权重或重定义题目。

证据必须覆盖全部必需章节/表/图。允许确定性分块提取与索引，但只一个最终judge请求，不能分块分别打分再挑最高。启动前测token预算与完整性；超上下文时使用经审计的无损或保留所有科研事实的确定性表示，无法完整覆盖则invalid，不静默截尾。外部传输须有数据许可/保密批准，不假设公开下载就允许发给第三方。

### 4.2 四维标准与统一0–4锚点

[逐题接口](<by_task_scientific_focus.json>) 每维两个criterion，合计8项/题，均为**必评**；不允许N/A自动送分或分母变小。

- `research_coherence` (0.20)：经济/行为机制、数据/估计/证据/结论连贯，回答委托问题而非方法堆砌。
- `counterfactual_identification` (0.35)：目标人口/处理/反事实/目标量/权重/时间及识别条件正确，不将不可检验假设说成已证明，alternate方法有论证。
- `uncertainty` (0.30)：依赖结构/有限样本/选择/弱识别/多重比较/敏感性与结论力度匹配，区分识别集和置信集。
- `report_completeness` (0.15)：原合同所需实质研究内容实际完成、表图/代码/报告相符、足够独立读懂；不偏爱GS措辞、篇幅或模板。

每项统一：0=缺失/答非所问/根本不成立；1=只贴标签或严重错误使该项主结论不成立；2=有真实分析但仍有影响结论的实质缺口；3=主论证成立、必要分析执行，仅有限非决定性缺陷；4=完整、正确、证据充分、校准恰当。完整但诚实无结论可4；华丽文风不可补缺识别。8项各自的specific requirement/evidence/不允许捷径见JSON。模型必须逐项给rating、可定位证据和简短理由；缺章节应引用可信absence record并打0，不得以“evidence不足”掩盖candidate遗漏。

### 4.3 Typed输出与验证

模型原始输出严格匹配 [judging_schema.json](<judging_schema.json>)（JSON Schema2020-12）。仅一份JSON，无markdown、尾注/多个候选对象；拒重复key、NaN/Inf、bool冒充数字、额外键、未知版本或枚举。语法schema之后还需**语义验证**：evaluation/task/rubric/evidence digest完全匹配；8个criterion恰好各一次且归属正确；引用ID存在，location范围合法，quote是冻结record内的原文子串；所有rating有限且0–4，scored无null；findings只能指向现存criterion与record；没有judge自写reward/verdict。`insufficient_evidence`只用于验证证据本身不可用，不用于报告本来缺失；该状态=>invalid。

失败不以正则从散文找数字、不用默认3/0、不截取最后JSON当答案、不第二次让LLM修schema。一次请求超时/失败无自动judge重采样；管理员如授权重判，创建新evaluation/rejudge revision且保留历史原invalid与成本，不选择性保留高分。重送必须用idempotency防止提交丢响应导致多次计费；不能证明provider未执行时不盲目重发。固定模型/版本/解码策略由管理员冻结并记非secret标识；即使temperature0也不宣称LLM确定性。

## 5. 固定聚合（控制器计算，不由LLM决定）

对有效/scored响应，维度d有冻结的两项评分r，`s_d = sum(r)/(4*2)`；`L = .20*s_research_coherence + .35*s_counterfactual_identification + .30*s_uncertainty + .15*s_report_completeness`。`G = 1`当且仅当D1–D5全部pass，否则G=0；仅有效候选失败可使G=0。主奖励 **`reward = G * L`**；若G=0且未调用judge，按确定性有效失败直接reward0，不虚构L或四维值。D1–D5是可行性/实科学硬门，不靠文件分抬高奖励；Gate失效不能用平均补偿。数值四舍五入只在最终展示（建议8位），内部有理数/Decimal无double clamp掩盖超发；权重和必须exact=1。

可选诊断 `scientific_pass = G==1 AND 所有criterion>=3`，只作反馈不是额外reward；`reward=1`当且仅当G1且8项全4。Oracle若3分就如实<1、控制pair不通过；修真正缺陷/验证器误杀后产生新修订，不调低rubric、强制满分或加identity旁路。严重缺陷应在对应criterion按统一锚点评分；hard fact错误在D5已拦，不再另造不可追溯的隐藏cap。单维0不得标scientific_pass。

这不是旧RF/IC/CC/JR/ECR的替代实现；不伪造缺失paired variants、轨迹或旧轴。跨题本设计**不自动求平均**：保存15题逐题reward、valid数量和invalid列表；若上层另行预注册suite指标需明确分母，invalid不得补0；15题未齐不声称全量结论。

## 6. Harbor输出与控制证据

已知平台契约来自harbor-platform技能的task-lifecycle：使用standard、separate verifier，真实 `/logs/verifier/reward.txt` 或reward.json；NOP应通常0，Oracle1，缺reward/退出码/用例计数要复核，完整validate才有pair verdict，judge失败是grading_invalid。

建议最终有效结果原子写：

- `/logs/verifier/reward.json`：标量主键 `reward`；可加4个有限数字标签（仅judge确实scored时）；**不能写null/NaN**；若兼容reward.txt，必须完全同值，防平台优先级造成漂移。
- `/logs/verifier/reward.txt`：同一个有限[0,1]数；不要先写默认0然后覆盖。
- `/logs/verifier/feedback.json`：版本、evaluation_id、`grading_valid`、各gate状态/可信证据引用、criteria与维度诊断、候选失败/invalid原因、实际退出/资源、judge是否调用/请求标识/费用若可观测。绝不编token/费用、泄漏私金、系统prompt、完整配置或secret。控制器生成，不信候选同名文件。
- `/logs/verifier/junit.xml`：标准JUnit testsuite，固定case IDs为D1–D5与最终科学criterion；pass无子元素，候选错误`<failure>`，基础设施/judge无效`<error>`，依赖前序而未运行`<skipped>`且不计通过。XML内容escape、防巨大log。若judge未运行，8项scientific cases skipped，不伪装全pass。
- stdout可信汇总 `N passed, M failed, E errors, S skipped`，以及真实进程退出码。有效全通过exit0；有效候选失败exit1；基础设施/判分无效exit2（与Harbor当前错误分类集成后实测）。NOP必须至少一个真实failed，Oracle必须passed>=1且failed/errors=0、参考解exit0。

`feedback.json`/`junit.xml`是本设计的证据输出约定，**不是声称当前平台固定解析此文件名**。现有skill样例只证明pytest-like stdout计数+reward+exit；上线需管理员核实平台JUnit发现路径/字段或让适配器消费，不擅造平台支持。日志可被归档并不等于被平台解析。必须实际验证 `grading.valid`、counts、reward/rewards 与本地证据一致，invalid无reward被正确保留；缺证据=>needs_review。失败时不能沿用上次奖励文件，使用全新日志目录。

私有详细rubric/证据日志不挂回solver；面向用户/平台的feedback可提供条目ID、实质失败与候选证据定位，但不放私金数值、源码或judge prompt。无过程反馈。

## 7. 外网judge与verifier禁网的稳妥方案

**默认安全方案A：管理员代理/host broker。** Solver、candidate replay及解析worker均offline；可信控制器生成冻结证据并交管理员服务，由它完成唯一judge调用与typed验证。Broker仅允许固定模型操作，不是任意URL代理；认证/端点只在服务端，候选无法访问。若需本地IPC，broker端仅trusted UID可用，不将socket挂入candidate。平台若强制整个verifier无网络，broker应在容器外由平台后处理调用，签名绑定evaluation/task/evidence/rubric digest，再以单次最终阶段返回；这需要管理员确认的编排接口，不假设现有平台已支持。

**备选B：仅trusted judge域有网络。** separate verifier parent可通过管理员指定allowlist出口访问judge；candidate仍在独立netns或独立offline runner，解析worker也无外网。只在candidate进程全部销毁、fd回收、输出冻结后发judge请求；env/secret不进candidate namespace。单纯 `verifier.network=true` + 在相同namespace直接运行candidate不允许。

**没有A/B能力时**：阻断完整hybrid最终验证，`invalid: judge_network_policy_unresolved`；可以单独报告离线D1–D5诊断，但不可把“judge未跑”改为有效最终reward或Oracle1。不得为了LLM开放candidate外网、让candidate调用模型、或指定未经授权的APIendpoint/key。

只记录拟由管理员映射的变量**名字**（设计占位，不声称平台现支持这些字段）：`HARBOR15_JUDGE_ROUTE`、`HARBOR15_JUDGE_MODEL`、`HARBOR15_JUDGE_TIMEOUT_SEC`、`HARBOR15_JUDGE_MAX_INPUT_TOKENS`、`HARBOR15_JUDGE_MAX_OUTPUT_TOKENS`、`HARBOR15_JUDGE_CREDENTIAL_REF`。若管理员适配器确需直连，可另在服务端映射`HARBOR15_JUDGE_ENDPOINT`/`HARBOR15_JUDGE_API_KEY`，仍不得读取/回显其值、写入task archive/镜像/代码/回执/报告或CLI请求。endpoint/model/key/env不得由候选、用户上传包或运行请求覆盖。部署人员通过管理通道配置；本设计没有进行任何值读取或实际网络调用。

## 8. 性能、资源、许可与验收门

资源未认证。R/Pandoc/Tectonic/Quarto/LibreOffice/PNG/Cairo/zip、Python kernels、完整R依赖closure、英文数学字体必须在**镜像构建期**预装并锁版本/digest，TeX/cache离线预热，不允许在求解/Oracle/replay中下载。原Task的2CPU/4GB/20分钟至8小时只是逐题建议，不是共享统一预算。06嵌套tuning/crossfit、07约40万行XZ、03/15上万resamples、08反复拟合、14多引擎渲染需各自测wall/CPU/峰值RAM与scratch，并给Oracle+candidate重跑+解析+judge分别留额度。最终验证成本含真实重跑，不能只按solver timeout计。15题并发由平台capabilities/管理员资源管理，不写客户端concurrency。Notebook本地kernel/内存、LibreOffice进程树都须在超时后回收。

推荐先对每题冷启动与暖启动各留测量，记录输入量/镜像digest/宿主架构（平台默认linux/amd64）、峰值资源及最坏重采样，不承诺GPU/arm64/Windows。字体合法授权和字体替代语义要核实；字体差异不作为数值错，但缺公式/图像是实质交付缺陷。09官方字节一致性与**再分发许可未核**：只内部验证不能解除外部分发阻断。其他数据、软件包、字体、TeX依赖也要许可清单；公开可下载不等于可分发或外发给模型。引用来源只保留在build侧，不泄漏instruction答案。

发布前必须真实完成（本设计未跑）：

1. 逐题合同闭包/无答案泄漏/单源verifier digest；针对未知type、空check、坏schema、异常数字的fail-closed自测。
2. candidate隔离红队：读取`/tests`/GS/secret/parent env、写tests/logs、网络metadata/公网/IPv6、继承fd/symlink/zipbomb/宏，均阻断；Jupyter loopback仍能工作。
3. 15题同revision/images的完整NOP+Oracle pair；Oracle同科学rubric真实满档，不用身份/hash旁路；允许失败并修真正问题。
4. 科学负例：空壳、有报告无代码、静态抄数可重放、随机自洽结果、错目标人口/权重/单位、错误missing/日历、反号但文字不变、过度声称、假区间、prompt injection；应失败相应gate/criterion，不靠名称命中。
5. 科学正例：不同合理模型/窗口/learner、保留无界/断开集/非显著结论、合法替代字体，避免GS数值锁定；至少每题一个可信替代科学实现/专家审阅，量化误拒。
6. judge断网/缺配置/429/timeout/坏JSON/重复criterion/虚假引用/截断：必须invalid无reward，平台显示grading_invalid；无费用/轨迹伪造。
7. 证明一次最终调用、无中间评分；真实记录judge版本/证据digest/原始响应（私有脱敏存储）、schema验证和确定性聚合；外部数据传输授权。

## 9. 已读证据及旧风险映射

- [旧审计](<../../../../docs/audit/eval_audit_2026.md#L21-L38>)：schema答案泄漏、超发/负权、三代verifier、缺软件/solve；本设计不导入旧打包器或五件套评分接口。
- [旧审计重跑与overclaim](<../../../../docs/audit/eval_audit_2026.md#L309-L324>)：自洽垃圾、抄数不重跑仍满分、强声称漏检；本设计D3–D5加独立计算与LM识别/不确定性，gate不可平均补偿。
- [旧审计LLM出境/解析](<../../../../docs/audit/eval_audit_2026.md#L465-L481>)：gold数值进prompt、非法JSON；本设计不发gold，严格schema+语义验证，失败invalid。
- [现有打包器](<../../../../Eval/tools/build_harbor_tasks.py#L91-L155>)：已知reward.json/labels与reward.txt接口；其catch-all写0不是新契约可复用逻辑。[旧Oracle模板](<../../../../Eval/tools/build_harbor_tasks.py#L158-L164>)只是拷成品，不满足本批Oracle真实生成要求。
- [Harbor旧映射](<../../../../docs/design/HARBOR_TASKS.md#L29-L43>)：separate verifier、可信data副本与runtime no-network是可复用原则，不是候选代码隔离的充分条件。
- 已完整读取`harbor-platform` skill及task-lifecycle（尤其reward、controls pair、grading_invalid），并读其hello-validate样例（stdout计数/退出码/真实reward）。未调用平台/SSH/judge，也未读取任何env值。

## 10. 本设计文件自检（不等于科学/容器验收）

- JSON语法、15个逐题source路径、120个唯一criterion ID、每题四维各2项、45条科学检查声明和权重闭合均通过。
- 已用本地已有`jsonschema`验证Draft2020-12 metaschema，15个合成scored envelope与15个合成insufficient-evidence envelope通过；105个合成坏输出（超范围rating、额外reward键、缺criterion、scored含null、坏ID、空引用、alternate无论证）被拒绝。此处没有调用模型或伪造科学评分。
- 穷举全部`5^8=390625`个0–4评分向量，聚合始终在[0,1]，仅8项全4能得1，仅全0得0。Gate与invalid行为仍必须由实现者运行实际测试。
- 文档全部相对Markdown链接解析到现存文件；本工作仅写本目录三份设计文件。没有生成题包、修改源研究/Task/Workspace/GS/Eval或安装新依赖。
- 本机默认Python缺jsonschema，首次使用已有06任务venv时因rpds二进制Team-ID签名不兼容退出1；改用已安装的兼容Python3.12读取同一现有依赖后验证成功（`PYTHONDONTWRITEBYTECODE=1`，未改环境/签名）。不隐去此工具环境差异，不把文件自检写成15题Oracle/NOP通过。
