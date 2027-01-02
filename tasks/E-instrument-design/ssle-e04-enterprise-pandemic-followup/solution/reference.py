#!/usr/bin/python3
"""Offline research-editor build. All source excerpts are read from supplied PDFs."""
import argparse, datetime, hashlib, json, os, re, subprocess, sys, tempfile
from pathlib import Path
import fitz
from docx import Document
from docx.shared import Inches, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HERE=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('H14_MATERIALS','/app/materials'))
OUT=Path(os.environ.get('H14_OUT','/app/out'))

def jwrite(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')

# Precise editorial summaries; verbatim official source pages are extracted below.
DATA='''idstd|1|基线经营实体唯一ID（不向受访者显示）|text；保留前导零|基线|预填，不凭相似名称认定实体
idCOV|1|当轮COVID追访ID|text|当轮|与idstd一对一或保留经审查的关系
mode|1|访问模式|1电话CATI；2在线|当轮|决定是否读出自发选项及访员题
COVa20y/COVa20m/COVa20d|2|访问日期|年/月/日|访问日|填完整日历日期
COVa20m_1|2|上一个完整月份|月份及年份|上一个完整月份|用于替换销售和劳动题时间窗
COVb0|3|目前本经营实体是营业、暂时关闭（暂停服务或生产）还是永久关闭？|1永久关闭；2暂时关闭；3营业；-9电话自发不知道；-99在线不知道|目前|1→H.1a；2→B.1b；3→B.1a；-9/-99→B.2
COVb1a|3|本经营实体是否曾因COVID-19暂时关闭？|1是；2否；-9电话自发不知道；-99在线不知道|疫情以来|仅COVb0=3；1→B.1b，其余→B.2
COVb1b|3|因COVID-19已关闭或曾关闭多少周？|周数≥0；-9电话自发不知道；-99在线不知道|COVID-19暂关时段|COVb0=2或COVb1a=1；之后B.2
COVb2a|4|上一个完整月销售与2019年同月相比增加、不变或减少？|1增加；2不变；3减少；-9电话自发不知道；-99在线不知道|上一个完整月份 vs 2019同月|1→COVb2b；3→COVb2c；其余→B.3
COVb2b|4|销售增加百分之多少？|百分比≥0；-9电话自发不知道（原PDF只印此缺失码）|同COVb2a|仅COVb2a=1；之后B.3
COVb2c|4|销售减少百分之多少？|百分比0至100；-9电话自发不知道（原PDF只印此缺失码）|同COVb2a|仅COVb2a=3；之后B.3
COVb3a|4|全国销售占销售总额百分比|百分比0至100；-9电话自发不知道；-99在线不知道|上一个完整月份|与COVb3b、COVb3c已知值合计100
COVb3b|4|间接出口（境内卖给出口第三方）占销售总额百分比|百分比0至100；-9电话自发不知道；-99在线不知道|上一个完整月份|继续COVb3c
COVb3c|4|直接出口占销售总额百分比|百分比0至100；-9电话自发不知道；-99在线不知道|上一个完整月份|之后B.4；未知值不强制填0
COVb4|5|直接与间接出口占比与2019同月相比增加、不变或减少？|1增加；2不变；3减少；-7电话自发不适用；-9电话自发不知道；-99在线不知道|上一个完整月份 vs 2019同月|核心经营销售模块后进入所选渠道及劳动模块
COVc4a|7|是否开始或增加在线业务活动？|1是；2否；-9电话自发不知道；-99在线不知道|响应COVID-19|营业/暂关非永久关闭分支
COVc4b|7|是否开始或增加配送或外带商品服务？|1是；2否；-9电话自发不知道；-99在线不知道|响应COVID-19|非销售目的地分类
COVc4c|7|是否开始或增加员工远程工作安排？|1是；2否；-9电话自发不知道；-99在线不知道|响应COVID-19|之后C.5
COVc5|7|在线销售占全部销售百分比？|百分比0至100；-9电话自发不知道；-99在线不知道|目前|与NEW03主要渠道不是同一构念
COVc6|7|远程工作员工占全部员工百分比？|百分比0至100；-9电话自发不知道；-99在线不知道|目前|之后D.0a；生产和其他无关模块不在本编辑访问稿重抄
COVd0a|8|2019年12月底有多少永久全职员工？含全部员工与经理，适用时含受访者。永久全职指任期一或多个财政年及/或保证续聘且工作完整班次。|人数整数≥0；-9电话自发不知道；-99在线不知道|2019年12月底|非永久关闭分支；之后D.0b
COVd0b|8|2019年12月底永久全职员工中女性人数？|人数整数≥0；-9电话自发不知道；-99在线不知道|2019年12月底|已知时不超过COVd0a
COVd1|8|上一个完整月底有多少永久全职员工？含全部员工与经理，适用时含受访者。|人数整数≥0；-9电话自发不知道；-99在线不知道|上一个完整月底|员工口径同D.0a
COVd2|8|上一个完整月底永久全职员工中女性人数？|人数整数≥0；-9电话自发不知道；-99在线不知道|上一个完整月底|已知时不超过COVd1
COVd3b|9|疫情以来临时员工总数增加、不变或减少？|1增加；2不变；3减少；-9电话自发不知道；-99在线不知道|COVID-19爆发以来|不等同永久全职人数变化
COVd4|9|疫情以来因疾病、照护中断或流动限制而请假超过5天或离职的员工有多少？|人数整数≥0；-9电话自发不知道；-99在线不知道|COVID-19爆发以来|仅D1<D0a或D3b=3；D4>0或不知道→D5，否则D6
COVd5|9|其中女性有多少？|人数整数≥0；-9电话自发不知道；-99在线不知道|同D.4|D4>0或不知道；已知时D5≤D4
COVd6|9|疫情以来因COVID-19被裁员人数？|人数整数≥0；-9电话自发不知道；-99在线不知道|COVID-19爆发以来|仅D1<D0a或D3b=3；D6>0或不知道→D7，否则D8。原PDF条件印作COVD0A3，按D4平行关系标记研究编辑解释，待官方确认
COVd7|9|被裁员者中女性有多少？|人数整数≥0；-9电话自发不知道；-99在线不知道|同D.6|D6>0或不知道；已知时D7≤D6
COVd8|10|疫情以来有多少员工被停薪留职？请填入等效当地术语。|人数整数≥0；-7电话自发不适用；-9电话自发不知道；-77在线不适用；-99在线不知道|COVID-19爆发以来|D8≥1→D9；否则原表E1，本范围模块END/NEW资格检查
COVd9|10|停薪留职者中女性有多少？|人数整数≥0；-9电话自发不知道；-99在线不知道|同D.8|仅D8≥1；之后原表E1，本范围模块END/NEW资格检查
COVh1ay/COVh1am|15|本经营实体何时关闭？|年份、月份；-9自发不知道（原表此题未印-99）|实际永久关闭时间|仅COVb0=1；之后H.2
COVh2a|15|永久关闭前是否裁减部分员工？|1是；2否；-9电话自发不知道；-99在线不知道|永久关闭前|仅永久关闭分支
COVh2b|15|永久关闭前是否减少部分或全部员工工资？|1是；2否；-9电话自发不知道；-99在线不知道|永久关闭前|仅永久关闭分支
COVh2c|15|永久关闭前是否出售部分资产？|1是；2否；-9电话自发不知道；-99在线不知道|永久关闭前|仅永久关闭分支
COVh2d|15|永久关闭前是否增加债务（银行或其他机构信用）？|1是；2否；-9电话自发不知道；-99在线不知道|永久关闭前|仅永久关闭分支
COVh2e|15|永久关闭前是否转换生产线或服务？|1是；2否；-9电话自发不知道；-99在线不知道|永久关闭前|仅永久关闭分支
COVh2f|15|永久关闭前是否接受国家或地方政府支持？|1是；2否；-9电话自发不知道；-99在线不知道|永久关闭前|之后H.3
COVh3|15|预计未来是否重新开业？|1是；2否；-9电话自发不知道；-99在线不知道|未来预期|END；回答是也不等于已恢复经营
 a17x|16|访员评论：问题或可能影响结果的特殊情况|文本|访问时|仅mode=1
 a20x|17|主要受访者姓名|文本|当轮|联系信息隔离存放，成果无真实姓名
 a21x|17|受访者职位|文本|当轮|仅mode=1
 a22|17|受访者是否与基线同一人？|1是；2否|当轮 vs 基线|原表A22模式标签有冲突：题表印mode=2但上方访员题组标mode=1；保留并待确认，不据此判实体
 a22online|17|您是否为最近ES的同一位受访者？|1是；2否|当轮 vs 基线|在线版本；受访者变化≠实体变化
 a27ax/a27b/a27dx|17|完整地址、电话、电子邮箱|文本|当轮|联系账单独保存每次失败接触，不公开个人联系信息'''
ES='''a7|1|企业是否多经营场所|来自筛选的代码|筛选|区分firm与establishment，经营销售就业以本经营场所为单位
 a20y/a20m/a20d|2|最近完整财政年度结束日是哪一天？|年/月/日|最近完整财政年度|控制所有[a20y]替换，2024是问卷版本而非统一观测年度
 b2c|3|政府或国家所有权百分比|百分比；-9不知道|目前|100%终止，不能套用到COVID基线存活分母
 b5|4|本经营实体何年开始经营？|四位年份；-9不知道|开业年份|创业年不是NEW01恢复日期
 b6|4|创业时全职员工人数，含员工、经理及适用受访者|人数；-9不知道|创业时|不是D0a基期
 b6b|4|正式注册年份？|四位年份；-9不知道；-7从未注册→终止|注册年份|原表限定
 d1a1a/d1a1x|14|最近完整财政年度主要经营活动及详细描述（按销售最大占比）|1制造；2零售；3批发；4建筑；51旅馆；52餐饮；6服务；文本详述|财政年[a20y]|检查正确模块；旅馆D1a6a/b/c后D1a3
 d1a3|15|主要活动占全部销售百分比|百分比；-9不知道|财政年[a20y]|之后D2；D2包括所有产品服务
 d2|15|所有产品服务总年度销售额，按当地货币LCU|金额LCU；-9不知道；d2x写出金额文字；d2_2重录金额|财政年[a20y]|绝对额，不是COVb2相对变化
 n3|15|两年前财政年度所有产品服务总销售额，LCU|金额LCU；-7当年未经营；-9不知道；n3x金额文字|财政年[a20y-2]|与d2可作两年变化，非疫情同月比较
 d3a|15|全国销售占比|百分比；-9不知道|财政年[a20y]|若100先跳D12，顺序遵循原表
 d3b|15|间接出口销售占比|百分比；-9不知道|财政年[a20y]|若100跳D8
 d3c|15|直接出口销售占比|百分比；-9不知道|财政年[a20y]|若0跳D8，否则直接出口子模块；已知三项合计100
 l1|55|财政年末永久全职人数，含员工、经理、适用受访者；任期至少一年或保证续聘且完整班次|人数整数；-9不知道|财政年[a20y]末|与COVID只构念部分可比，参考日期不同；可由HR回答（p54）
 l2|55|两年前财政年末永久全职人数，含员工经理适用受访者|人数整数；-7当年未经营；-9不知道|财政年[a20y-2]末|与l1口径匹配但不是2019年12月底
 l3a/l3b|55|永久全职生产/非生产员工人数|人数整数；-9不知道|财政年[a20y]末|仅制造业；已知两项合计l1
 l4a1/l4a2/l4b|56|高技能、半技能、低技能永久全职人数|人数整数；-9不知道|财政年[a20y]末|制造业仅生产员工；服务业全部永久全职，不能混用分母
 l5a/l5b|56|女性永久全职生产/非生产人数|人数整数；-9不知道|财政年[a20y]末|仅制造业
 l5|57|女性永久全职人数|人数整数；-9不知道|财政年[a20y]末|仅服务业；不得与制造业l5a漏加l5b比较
 l1a|59|永久兼职人数；任期一年以上或保证续聘，但不足完整班次|人数整数；0无；-9不知道|财政年[a20y]末|不能加到COVID永久全职分母
 l6|59|全年全职季节性或临时员工人数；少于一年、无保证续聘且全职|人数整数；0无；-9不知道|财政年[a20y]期间|0或-9跳L37（范围结束）；否则l6a、l8
 l6a|59|全职季节性/临时员工中女性人数|人数整数；-9不知道|财政年[a20y]期间|仅l6>0；已知不超过l6
 l8|59|全职临时员工平均受雇月数|月数；1表示≤1个月；-9不知道|财政年[a20y]期间|仅l6>0；非COVID以来临时人数变化'''

POLICY=[
('身份与联系账（研究编辑规程）','COVID p1 idstd/idCOV、p17 a22/a22online记录基线实体与回答者两种不同关系。抽样说明p8代码1/2/3/4/16区分名称变化、购买、迁址。用基线ID、地址沿革、经营活动、所有权/登记及联系来源核实，绝不以相似名字认同企业。不同受访者可代表同一实体。合并、收购、迁址须建立前身/后继关系并人工裁决；未确认标待核实，不把新企业当恢复企业。'),
('独立处置与失败接触保留','研究自编DISP处置代码：O营业；T暂关；P永关；U失联；R拒答；X身份待核实。O/T/P对应已确认COVb0=3/2/1；U/R/X不是官方COVb0答案，保留空值及原因。每次接触保留baseline_id、attempt_id、日期时间、模式、来源、结果、下次联系、证据及访问者；失败接触不删除，不以删除记录提高完成率。同一实体可先U后O，联系事件不能充当多个企业。'),
('分母与识别界限','目标为基线符合追访资格的经营实体队列，按原始基线ID去重，固定分母W=sum(w0)。暂关T仍属存活，已确认永久退出为D，已知存活O+T为A，未确认状态U（含未知存活的失联/拒答/身份待核实）单列，A+D+U=W。存活率界限[A/W,(A+U)/W]；永久关闭界限[D/W,(D+U)/W]。失联不得直接加进永久关闭数；成功联系存活者不能成为全部分母。拒答但有独立可信营业证据者可记已知存活，调查响应状态另列。W=0不可估计。这里是符号推导，不计算任何真实比例。'),
('销售口径与时间','COVID p4 COVb2a/b/c是上一个完整月相对2019同月的方向和百分比，不是销售绝对额。COVb3a/b/c是销售目的地份额；p5 COVb4是出口份额变化，不是出口金额变化。ES2024 p2 a20确定最近完整财政年；p15 d2/n3为所有产品服务的LCU年度总额及[a20y-2]年度总额，不能直接拼接到COVID同月变化序列。若比较基期为0，百分比不可定义，保留缺口，不自编公式填值。'),
('就业口径与时间','COVID pp8–10永久全职含经理与适用受访者，比较2019年12月底和上一个完整月底；D3b临时工是疫情以来方向。ES2024 pp54–59允许HR回答，l1/l2按财政年末、l1a兼职、l6全年度临时人数、l8平均月数。构念部分相似但参考期不一致即不可直接同轮合并；女性数不得超过同口径总数，未知缺失码不能当负人数。制造业女性l5a+l5b与服务业l5分清。'),
('新题与原题边界','NEW01—NEW03仅为研究设计提案，中文是研究编辑稿，不是官方授权译文或已验证量表；恢复不等于新企业。放在官方选取模块结束后，只对确认同一基线实体且COVb0=3、COVb1a=1者提问。永久关闭者虽H3预计重开也不能填写实际恢复日期。暂关者尚未恢复不问。迁址追踪，合并/收购待连续性裁决。未执行认知访谈、调查或效度验证。'),
('已知抽样设计与单位','wb_sampling.pdf pp2–3总体为非农、非采掘正式私营经济的经营实体establishment，至少5名员工、全部或部分私有，排除全政府、合作社及不足5人的一般新样本；p8代码16允许面板实体现少于5人，不因规模下降删除基线队列。行业（ISIC3.1 D/F/G/H/I/72或ISIC4 C/F/G/H/I及J61/62）、规模（5–19、20–99、100+，大经济体另有前1%）和地区分层。pp6–7不同单元入样概率不等；p10分层单元内简单随机选择面板。抽样单位是经营实体，不是受访者个人，未提供多阶段PSU设计不得臆造。'),
('概率与权重计划','wb_sampling.pdf pp6–8：单元h中pi_h=n_h/N_h，横截面基权重w_h=1/pi_h=N_h/n_h。资格修正f_h=e_h/c_h仅在框与总体同源且条件适用时使用；严格/中间/宽松资格假设的代码见p8，不能把这些假设当观测存活事实。p7同层替代拒访是原常规ES横截面规则，不是用新企业替代死亡面板实体。面板流失调整是研究计划：在可解释失访模型和正响应概率假设下w_panel=w0/(q_h*r_i)，q_h为追访抽选概率、r_i为状态/响应可观测概率，保留闭业状态并做敏感性分析，不把横截面w_h直接套为纵向权重。'),
('面板与新样本合并','wb_sampling.pdf pp9–12区分A退出、B两轮共同、C新进入；面板只能来自B，新样本可来自B/C。p11面板初权w1/p_panel再乘gamma缩放；新样本B/C分算，p12重叠B按lambda与1-lambda合并防止双计。此是第二轮横截面总体权重，与基线队列存活估计不是同一目标。实际N、pi、q、r、gamma、lambda与权重字段待取得；没有这些不能给真实估计或方差。'),
('证据审查与取舍','COVID p9 D6前置条件印COVD0A3，疑为D0a引用印误：编辑按D4平行关系解释并显著标注待官方确认，不悄改PDF。p17 A22模式标记与题组提示不一致，保留原文并列人工确认。p4 B2b/c只印-9，不能静默增补在线-99。p15永久关闭仍问预期重开是原表真实设计，不以预期覆盖当前处置。无旧发布版本，不能声称做过历史修订比较。'),
('缺口与可行后续验证','未提供国家、年份实施报告、总体框N、基线名单、各层PSU数量、联系方式实际事件、实际响应率、成本、原始/最终权重字段、设计分层/整群ID和受访者微观回答，全部待取得，未知不是0。不计算受访者比例、均值、响应率或效度结果。下一步申请国家实施报告和设计字段；审核连续性证据、专家路由复核、知情同意后认知访谈与小规模试测，均尚未执行。用分层设计线性化或复制权重估计方差，需保留原始层/整群标识、有限总体修正及流失模型估计不确定性；孤立层或零响应层须事先制定合并/敏感性计划，不能假定方差为0。')]

SAMPLING=[
['总体/单位','非农非采掘正式私营经营实体；至少5名员工；面板例外代码16','已知','wb_sampling.pdf pp2–3,8'],
['分层','行业×规模×地区；规模5–19、20–99、100+','已知','wb_sampling.pdf p3'],
['抽选','层内简单随机；不等概率分配，pi_h=n_h/N_h','已知规则，实际概率待取得','wb_sampling.pdf pp6–7,10'],
['横截面权重','w_h=N_h/n_h；f_h=e_h/c_h条件修正','已知公式，实际值待取得','wb_sampling.pdf pp7–9'],
['面板流失调整','w0/(q_h*r_i)，依赖可忽略失访与正概率假设','研究计划，实际值待取得','wb_sampling.pdf pp9–12；研究编辑'],
['样本量规划','n=N*z^2*P*(1-P)/((N-1)*d^2+z^2*P*(1-P))；未知N时不填数值','符号规划，不是实际样本量','wb_sampling.pdf pp4–5'],
['框N','待取得','未知','未提供国家调查框'],['响应率','待取得','未知','未提供实际联系记录'],['分层PSU数量','待取得','未知','未提供多阶段设计信息'],['成本','待取得','未知','未提供预算'],['权重字段','待取得','未知','未提供微观数据/国家实施报告'],['国家/年份/组件','待取得','未知','三份工具不能补出国家回答']]
EST=[
['基线队列存活','基线符合追访资格实体','A=已知营业+暂关的基线权重总和','W=全部基线合格实体权重和（包括永关、失联、拒答）','[A/W,(A+U)/W]；W=0不可估计；状态不明不可点识别','w0，抽选/流失概率；原始分层及方差信息'],
['永久关闭','同一基线队列','D=有证据永久退出的基线权重和','同W；失联不能当作永久退出','[D/W,(D+U)/W]；未知不能直接加到死亡数','同上；识别区间非置信区间'],
['销售相对变化','有可比时期销售记录的同一经营实体','同一时期差额','同一比较期销售额；为0不可除','COVID同月2019；不与财政年年度变化直接合并','设计及响应权重；未提供回答不可算'],
['永久全职就业变化','同一实体与同口径员工','可比日期人数差','基期人数（相对变化仅基期>0）','COVID 2019年12月底/上完整月底；ES财政年末不同','设计及流失校正、方差字段待取得'],
['第二轮横截面','当轮合格总体B+C','各结果加权和','当轮总体权重和，不是基线队列W','A/B/C及重叠样本未提供不能估计','合并权重lambda；wb_sampling.pdf pp9–12']]

def questions(pages):
    rows=[]
    for block,file in [(DATA,'wb_covid.pdf'),(ES,'wb_es2024.pdf')]:
        for line in block.strip().splitlines():
            id,page,stem,options,time,route=line.strip().split('|')
            page=int(page)
            rows.append(dict(id=id,file=file,page=page,stem=stem,options=options,time=time,route=route,
                respondent='本经营实体知情管理者；ES就业可转HR（p54）',
                eligibility=('常规ES合格实体；遵循本题条件' if file=='wb_es2024.pdf' else '经核实的基线实体；同意访问；永久关闭只问H与访谈协议，失联/拒答不虚填答案'),
                origin='官方原题中文精确摘要（研究编辑，非官方译文）',excerpt=pages[file][page-1]))
    # Keep all real prefilled identifiers and operation-specific context.
    for id,stem in [('a1','国家代码'),('countryx','国家名'),('a1a','访问语言'),('a0','问卷行业：1制造，2零售，3其他服务')]:
        rows.append(dict(id=id,file='wb_covid.pdf',page=1,stem=stem,options='预填正式字段；未知留待取得',time='当轮',route='进入引导语',respondent='访员预填',eligibility='所有追访记录',origin='官方字段摘要',excerpt=pages['wb_covid.pdf'][0]))
    return rows

def route_case(a):
    if not isinstance(a,dict): raise ValueError('case must be an object')
    b=a.get('COVb0')
    if type(b) is not int or b not in (1,2,3,-9,-99): raise ValueError('invalid COVb0')
    path=['COVb0']
    if b==1:
        return path+['COVh1ay/COVh1am']+['COVh2'+c for c in 'abcdef']+['COVh3','END']
    if b==3:
        path+=['COVb1a']
        if a.get('COVb1a')==1:path+=['COVb1b']
    elif b==2:path+=['COVb1b']
    path+=['COVb2a']
    if a.get('COVb2a')==1:path+=['COVb2b']
    elif a.get('COVb2a')==3:path+=['COVb2c']
    path+=['COVb3a','COVb3b','COVb3c','COVb4','COVc4a','COVc4b','COVc4c','COVc5','COVc6','COVd0a','COVd0b','COVd1','COVd2','COVd3b']
    before,after=a.get('COVd0a'),a.get('COVd1')
    reduced=(type(before) is int and type(after) is int and before>=0 and after>=0 and after<before) or a.get('COVd3b')==3
    if reduced:
        path+=['COVd4']
        if a.get('COVd4',0) in (-9,-99) or a.get('COVd4',0)>0:path+=['COVd5']
        path+=['COVd6']
        if a.get('COVd6',0) in (-9,-99) or a.get('COVd6',0)>0:path+=['COVd7']
    path+=['COVd8']
    if a.get('COVd8',0)>=1:path+=['COVd9']
    if b==3 and a.get('COVb1a')==1 and a.get('same_entity') is True:path+=['NEW01','NEW02','NEW03']
    return path+['END']

def validate_file(src,dst):
    a=json.loads(Path(src).read_text())
    result={'test_fixture':True,'input':a,'path':route_case(a)}
    jwrite(Path(dst),result)

def validation(out):
    fixtures=[('permanent',{'COVb0':1,'COVh3':1},['COVh3','END']),('temporary',{'COVb0':2},['COVb1b']),('open_recovered',{'COVb0':3,'COVb1a':1,'same_entity':True,'COVb2a':1,'COVd0a':5,'COVd1':4,'COVd4':0,'COVd6':1,'COVd8':0},['NEW01','NEW02','NEW03']),('open_no_closure',{'COVb0':3,'COVb1a':2,'COVb2a':3},['COVb2c']),('unknown',{'COVb0':-99},['COVb2a']),('zero_workforce',{'COVb0':3,'COVd0a':0,'COVd1':0,'COVd8':0},['COVd8'])]
    records=[]
    for name,a,expected in fixtures:
        p=route_case(a)
        assert all(x in p for x in expected)
        if a['COVb0']!=3:assert 'NEW01' not in p
        if name=='open_recovered':assert 'COVd5' not in p and 'COVd7' in p and 'COVd9' not in p
        records.append(dict(name=name,test_fixture=True,input=a,path=p,passed=True))
    for a in [{},{'COVb0':0},{'COVb0':True}]:
        try:route_case(a)
        except ValueError as e:records.append(dict(name='invalid',test_fixture=True,input=a,rejected=True,reason=str(e)))
        else:raise AssertionError('invalid accepted')
    jwrite(out/'validation.json',{'records':records,'scope':'设计路径测试，不是受访者数据；D6解释待官方确认'})
    return records

def document():
    doc=Document()
    for sec in doc.sections:
        sec.top_margin=Inches(.7);sec.bottom_margin=Inches(.7)
        sec.left_margin=Inches(.7);sec.right_margin=Inches(.7)
    for name in ['Normal','Heading 1','Heading 2','Heading 3']:
        sty=doc.styles[name];sty.font.name='Noto Sans CJK SC';sty.font.size=Pt(10 if name=='Normal' else 13)
        sty.element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
    doc.styles['Normal'].paragraph_format.space_after=Pt(5)
    return doc

def export(doc,path):
    doc.save(str(path))
    profile=Path(tempfile.mkdtemp(prefix='h14-lo-',dir=str(OUT)))
    cmd=['libreoffice','-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','pdf','--outdir',str(path.parent),str(path)]
    r=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
    if r.returncode or not path.with_suffix('.pdf').exists():raise RuntimeError(repr(cmd)+' exit '+str(r.returncode)+' '+r.stdout[-1500:]+r.stderr[-1500:])
    import shutil
    shutil.rmtree(profile,ignore_errors=True)

def add_sheet(wb,name,heads,rows):
    ws=wb.create_sheet(name);ws.append(heads)
    for row in rows:ws.append([json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for v in row])
    ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
    for c in ws[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='224466')
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment=Alignment(wrap_text=True,vertical='top')
            if isinstance(c.value,str) and '.pdf' in c.value:
                match=re.search(r'(wb_\w+\.pdf)',c.value)
                if match:c.hyperlink='../materials/material/originals/'+match.group(1)
    for col in range(1,ws.max_column+1):ws.column_dimensions[get_column_letter(col)].width=22 if col==1 else 48
    return ws

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    pages={};hashes={}
    for name,count in [('wb_covid.pdf',17),('wb_es2024.pdf',67),('wb_sampling.pdf',13)]:
        path=ROOT/'material/originals'/name
        with fitz.open(path) as pdf:
            assert len(pdf)==count,(name,len(pdf))
            pages[name]=[p.get_text() for p in pdf]
        hashes[name]=hashlib.sha256(path.read_bytes()).hexdigest()
    new=json.loads((HERE/'new_items.json').read_text())
    assert [q['id'] for q in new]==['NEW01','NEW02','NEW03']
    qs=questions(pages)
    records=validation(OUT)
    spec={'version':'研究编辑1.0','official_source_hashes':hashes,'questions':qs,'new_items':new,
          'policies':[{'title':h,'text':t} for h,t in POLICY],
          'dispositions':{'O':'营业','T':'暂关','P':'永关','U':'失联','R':'拒答','X':'身份待核实'},
          'graph':{'COVb0':{'1':'COVh1ay/COVh1am','2':'COVb1b','3':'COVb1a','-9':'COVb2a','-99':'COVb2a'},'rules':[{ 'id':q['id'],'condition_and_next':q['route']} for q in qs]},
          'validation_command':['python3','reference.py','--validate','{input}','{output}'],
          'note':'源码route_case实现所选COVID模块执行图；常规ES为分开历史对照访问模块，不与COVID视作同轮；各题route字段为纸面条件。'}
    jwrite(OUT/'questionnaire_spec.json',spec)
    doc=document();doc.add_heading('企业疫情追访与常规ES衔接访问模块',0)
    doc.add_paragraph('研究编辑1.0｜中文精确摘要，非官方译文。COVID June 13 2020 与 ES2024 是不同背景；新题仅为研究设计提案。无微观受访回答。')
    doc.add_heading('引导语与访员规程',1)
    doc.add_paragraph('您好，感谢您参与此前的企业调查。本研究编辑访问稿用于追访同一经营实体的经营状况。回答将匿名处理，个人和企业名称不进入公开成果。请由了解本经营实体经营、销售和员工情况的管理者回答；劳动模块可请人力资源负责人协助。此为工具设计，不声称已开展新调查。官方匿名引导语见COVID p2及ES2024 p2。')
    for h,t in POLICY[:6]:doc.add_heading(h,2);doc.add_paragraph(t)
    doc.add_heading('填写与模块衔接',1)
    doc.add_paragraph('官方选项应按原文读出；SPONTANEOUS选项电话时不读，绿色在线选项只供在线（COVID p1）。负数代码是特定缺失原因不是数量；不能通用地增添拒答码到官方题内。研究处置R在访问外另记。所有未知日期保留精度/缺口。未纳入本范围的C生产、E/F/G等不整段重抄；以下明确指向模块END，不伪称完整官方访问。COVID结束后才检查NEW资格，常规ES模块独立管理，不作为同轮附加回答。')
    for file in ['wb_covid.pdf','wb_es2024.pdf']:
        doc.add_heading('COVID核心选取模块' if file=='wb_covid.pdf' else 'ES2024独立对照模块（不是COVID同轮）',1)
        for q in [q for q in qs if q['file']==file]:
            doc.add_heading(q['id']+' · '+q['stem'],2)
            doc.add_paragraph('官方摘要｜'+q['file']+' PDF p'+str(q['page'])+'；原文逐页摘录见后附。')
            doc.add_paragraph('选项/单位/缺失：'+q['options'])
            doc.add_paragraph('回答者：'+q['respondent']+'。时间窗：'+q['time'])
            doc.add_paragraph('资格：'+q['eligibility']+'。条件/跳转：'+q['route'])
            doc.add_paragraph('记录回答：________________________________')
    doc.add_heading('独立新增研究设计提案（非官方授权题）',1)
    for q in new:
        doc.add_heading(q['id']+' '+q['stem'],2)
        for key,label in [('options','选项'),('eligibility','资格'),('time','时间窗'),('reason','理由'),('route','跳转')]:doc.add_paragraph(label+'：'+q[key])
        doc.add_paragraph('记录回答：________________________________')
    doc.add_heading('原文出处附录：官方页逐字提取',1)
    used={f:sorted(set(q['page'] for q in qs if q['file']==f)) for f in pages}
    for file,pp in used.items():
        for p in pp:
            doc.add_heading(file+' PDF p'+str(p),2)
            # Plain editable original transcript, not facsimile substitution for the module.
            doc.add_paragraph(pages[file][p-1])
    export(doc,OUT/'questionnaire.docx')
    report=document();report.add_heading('追访审查、估计目标与抽样计划',0)
    for h,t in POLICY:report.add_heading(h,1);report.add_paragraph(t)
    report.add_heading('参数登记（未知非0）',1)
    for row in SAMPLING:report.add_paragraph(' | '.join(row))
    report.add_heading('逐指标分子分母与不可估计条件',1)
    for row in EST:report.add_paragraph(' | '.join(row))
    report.add_heading('实际执行的设计路径验证，不是实证数据',1)
    for r in records:report.add_paragraph(json.dumps(r,ensure_ascii=False))
    report.add_heading('来源指纹和边界',1)
    for f,h in hashes.items():report.add_paragraph(f+' SHA256 '+h)
    report.add_paragraph('原PDF未改写。仅有一个COVID快照、一个常规ES2024版本和一个抽样说明版本；无历史版本、无国家框或回答。未执行正式调查、认知访谈或效度评估。')
    export(report,OUT/'review_and_sampling.docx')
    wb=Workbook();wb.remove(wb.active)
    add_sheet(wb,'ReadMe',['主题','内容'],[[h,t] for h,t in POLICY]+[['使用','从run.sh重建；逐题筛选，PDF页为从1开始物理页；超链接指回只读官方原件。官方中文摘要与新增研究提案分开；不包含实证回答。']])
    add_sheet(wb,'SourceQuestions',['题ID','文件','PDF页','原题精确摘要','构念','回答者','时间窗','原文页摘录'],[[q['id'],q['file'],q['page'],q['stem'],q['stem'],q['respondent'],q['time'],q['excerpt']] for q in qs])
    add_sheet(wb,'Eligibility',['题ID','适用总体','前置题/条件及边界','依据'],[[q['id'],q['eligibility'],q['route'],q['file']+' p'+str(q['page'])] for q in qs]+[[q['id'],q['eligibility'],q['route'],'研究提案；COVID p3/15'] for q in new])
    add_sheet(wb,'Routing',['源题','条件/答案码','目标题及跳转','类型','校验结果/证据'],[[q['id'],q['route'],q['route'],'条件/顺序/终止','见validation.json；'+q['file']+' p'+str(q['page'])] for q in qs]+[[q['id'],q['eligibility'],q['route'],'研究提案','见validation.json'] for q in new]+[['CONTACT','U/R/X','END；保留全部联系事件','处置/拒答/未联系','研究编辑，非官方题码']])
    add_sheet(wb,'Codebook',['题ID','选项文本与实际代码','单位/类型','缺失与意义','来源'],[[q['id'],q['options'],('LCU' if q['id'] in ('d2','n3') else q['options']),q['options'],q['file']+' p'+str(q['page'])] for q in qs]+[[q['id'],q['options'],q['unit'],'-9不知道；-8拒答；不适用时跳过非0','研究提案'] for q in new]+[['DISP','O营业；T暂关；P永关；U失联；R拒答；X身份待核实','文本','U/R/X不填官方COVb0','研究编辑']])
    add_sheet(wb,'NewItems',['题ID','完整题干','选项','适用总体','时间窗','设计理由','核心衔接','性质'],[[q['id'],q['stem'],q['options'],q['eligibility'],q['time'],q['reason'],q['route'],'新编研究设计提案，非官方授权'] for q in new])
    cross=[]
    for a,b,why in [('COVb2a/COVb2b/COVb2c','d2/n3','不可直接比较：同月2019相对变化 vs 财政年LCU绝对额'),('COVb3a/COVb3b/COVb3c','d3a/d3b/d3c','构念部分可比：目的地占比；时间窗不同不可直接合并'),('COVd0a/COVd1','l1/l2','构念部分可比：永久全职含经理；参考日不同不可直接同轮'),('COVd0b/COVd2','l5a/l5b/l5','构念部分可比：女性；制造业要合计生产与非生产；时间不同'),('COVd3b','l6/l8','不可直接比较：变化方向 vs 年度人数/月数'),('NEW01','b5','不可比：恢复日期非创业年'),('NEW03','COVc5','不可比：主要渠道非在线份额')]:cross.append([a,b,why,'wb_covid.pdf pp3–10；wb_es2024.pdf pp4,15,55–59；新题研究提案'])
    cross += [[q['id'],q['id'],'单版本：原PDF摘要与当前Word/Excel/PDF同一题；无历史发布修订比较',q['file']+' p'+str(q['page'])] for q in qs]
    add_sheet(wb,'VersionCrosswalk',['源题','对照题','可比性与边界','证据'],cross)
    add_sheet(wb,'SamplingInputs',['参数','值/公式','是否实际已知','来源/待取得项'],SAMPLING)
    add_sheet(wb,'Estimands',['指标','目标总体','分子','分母','不能估计/界限','权重/方差需求'],EST)
    add_sheet(wb,'Evidence',['发现','观测证据与依据页/题ID','确定性','处理建议'],[[h,t,'附件支持的规则或显式研究计划，疑义待确认','保留原件；按标明编辑规程衔接，不生成回答'] for h,t in POLICY])
    add_sheet(wb,'ContactLedger',['baseline_id','attempt_id','日期时间','模式','处置','证据','说明'],[['字段定义（非实际记录）','每次联系唯一序号','实际发生时间，待取得','CATI/在线/其他','O/T/P/U/R/X','联系来源与核实','失败接触也保留；没有受访者微观回答，不填假记录']])
    wb.save(OUT/'business_followup.xlsx')
    jwrite(OUT/'build_receipt.json',{'source_hashes':hashes,'question_ids':[q['id'] for q in qs]+[q['id'] for q in new],'pdf_export':'LibreOffice headless from current docx','test_fixture_only':True})

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--validate':
        try:validate_file(sys.argv[2],sys.argv[3])
        except (ValueError,TypeError,IndexError) as e:print(str(e),file=sys.stderr);sys.exit(2)
    else:main()
