#!/usr/bin/python3
"""Offline source-based DHS research editing pipeline."""
import os, sys, json, re, hashlib, subprocess, tempfile
from pathlib import Path
import fitz
from docx import Document
from docx.shared import Inches, Pt
from docx.oxml.ns import qn
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
ROOT=Path(os.environ.get('MATERIAL_ROOT','/app/materials/material'))
OUT=Path(os.environ.get('OUTPUT_DIR','/app/out'))
HERE=Path(__file__).resolve().parent

def window(year,month,iy,im):
    if type(iy)!=int or type(im)!=int or not 1<=im<=12: raise ValueError('invalid interview date')
    if year in (None,9998): return 'unresolved'
    if type(year)!=int or not 1900<=year<=iy: raise ValueError('invalid year')
    if month in (None,98):
        values=[12*(iy-year)+im-m for m in range(1,13)]
        return 'eligible' if all(0<=v<=35 for v in values) else ('excluded' if all(v<0 or v>35 for v in values) else 'unresolved')
    if type(month)!=int or not 1<=month<=12: raise ValueError('invalid month')
    d=12*(iy-year)+im-month
    return 'eligible' if 0<=d<=35 else 'excluded'

def logic(data):
    op=data.get('op')
    if op=='window': return {'status':window(data.get('year'),data.get('month'),data['interview_year'],data['interview_month'])}
    if op=='outcome':
        reported=data['reported']; duration=data.get('duration'); unit=data.get('unit')
        if type(reported)!=int or reported not in (1,2,3,4): raise ValueError('invalid outcome')
        if reported==1 or data.get('signs_of_life') is True:return {'outcome':1}
        if reported==4:return {'outcome':4}
        if duration is None:return {'outcome':None,'status':'unresolved'}
        if type(duration)!=int or duration<0 or unit not in ('weeks','months'):raise ValueError('invalid duration')
        return {'outcome':2 if duration >= (28 if unit=='weeks' else 7) else 3}
    if op=='route':
        if data.get('consent') is not True:return {'path':['END']}
        if data.get('eligible') is not True:return {'path':['END']}
        answers=data.get('answers',{});path=['NEW01','NEW02']
        for key in path:
            if type(answers.get(key))!=int or answers[key] not in (1,2,8,9):raise ValueError('invalid answer '+key)
        if answers['NEW01']==1 and answers['NEW02']==2:
            if 'NEW03' in answers and answers['NEW03'] not in ('01','02','03','04','05','06','96','98','99'):raise ValueError('invalid reason')
            path.append('NEW03')
        return {'path':path+['END']}
    if op=='select':
        events=data.get('events');
        if not isinstance(events,list):raise ValueError('events must be list')
        ids=[e['event_id'] for e in events]
        if len(ids)!=len(set(ids)):raise ValueError('duplicate event identity')
        eligible=[]; unresolved=False
        for e in events:
            status=window(e.get('year'),e.get('month'),data['interview_year'],data['interview_month'])
            if status=='unresolved':unresolved=True
            if status=='eligible' and 1 in e.get('outcomes',[]):eligible.append(e)
        if unresolved:return {'event_id':None,'status':'unresolved'}
        if not eligible:return {'event_id':None,'status':'none'}
        eligible.sort(key=lambda e:(e['year'],e['month']),reverse=True)
        if len(eligible)>1 and (eligible[0]['year'],eligible[0]['month'])==(eligible[1]['year'],eligible[1]['month']):return {'event_id':None,'status':'verify_order'}
        return {'event_id':eligible[0]['event_id'],'status':'selected'}
    raise ValueError('unknown operation')

GUIDE=[
('研究编辑边界 / introduction','这是基于官方模型工具的中文研究编辑稿，不是某国实际调查，也不是官方授权题或已验证量表。官方摘录保持英文；中文规则和NEW题均为研究设计提案。没有受访者微观回答，不报告比例、均值、响应率或效度。来源：DHS7 17 Dec 2018；DHS8 14 Feb 2023；住户03 Feb 2023；ICF International 2012抽样手册。页码均为PDF物理页，女性W页在所引范围与物理页一致。'),
('同意、隐私与访问提示','参照两版女性问卷第2页：自愿、保密、可以拒答任何问题或随时停止。仅访问名单中合格女性本人，不接受伴侣代理回答；可记录译员但译员不是回答者（封面第1页）。本研究编辑增设隐私提示：先确认可私下交谈，无法保证时暂停并另约，不在家人面前读出敏感结局；这不是声称官方生殖模块包含额外隐私条款。拒答以独立状态记录，不把拒答当否或0。'),
('对象关系图 / identity','household_id=(survey,cluster,household) → woman_id=(household_id,woman_line文本) → event_id=(woman_id,verified pregnancy_sequence) → outcome_row_id=(woman_id,version,history_line文本) → child_id仅活产；child_household_line为可空外键，不是event_id。多胎同一妊娠一个event_id，多个outcome_row_id/child_id，不能以日期相同自动合并。DHS8 Q214/215第6页规定双胎分别占行；DHS7 Q211/212/214第6–7页按儿童活产行，不具备完整全部妊娠事件史。保留原始行号01等前导零及多胎顺序、人工核实分组依据；child_household_line=00表示不在户表，不等于母亲行号或孩子未出生。'),
('名单联接与资格','DHS8户表第4页列1行号、列4性别、列5常住、列6昨夜住宿、列7年龄、列9圈出15–49岁女性；女性封面第1页复制cluster/household和女性姓名及行号，并以Q110/111第3页核对年龄。手册PDF31页（印刷21）个体为合格年龄且常住或昨夜住宿者；实际国家资格仍待国家方案确认。年龄15与49为闭区间，14和50不纳入。户答者不是女性代理。'),
('结局与完整性','DHS7第5–9页：201–209活产汇总，211–223完整活产史，230–238单独记录流产/人工流产/死产及日历T，不能把这些缺少完整个别结局字段变成没有妊娠。DHS8第5–8页：210/211补充损失，212总妊娠结局数，214全妊娠史；多胎按结局行计数，不是独立妊娠数。Q216/217生命体征优先，Q223以28周或7个完成月分界，低于界限为miscarriage，达到界限born dead；216=4保留abortion，不用孕周改写。孕周缺失不强行分类。Q222A/B和230用于漏报、顺序及汇总核对。当前妊娠232不是已结束事件，不挤入402。'),
('时间窗、缺月与单位','DHS8第19页401/402为结局发生在访前0–35个月，含第0月和第35月，不含第36月；按月差12*(访问年-结束年)+访问月-结束月。日缺失但年月齐全可判断月窗；缺月枚举该年12个月，全部在窗内才确定合格，全部在窗外排除，否则unresolved待核实。缺年保留未定，不补中位数，不把98/9998当日期；出生日期Q110的98/9998仅是源题明确码，事件日期空缺用独立缺失状态，不擅造官方码。DHS7第20页401/402的模型2010–2015与说明last five years及第32页年度调整保留原样，不默换为DHS8的35月窗。DHS8第8页231/233日历周乘0.23向下取整，不能用该近似替代223的28周/7月分类阈值。'),
('最后事件和全部事件','DHS7第20–31页402列全部窗内活产，从最后开始；408–425 ANC主要限最后活产，分娩各活产，产后母婴检查主要最后活产；按原纸面空栏和跳转执行，不给前一儿童复制末次答案。DHS8第19–32页402列全部窗内结局；411仅类型1最近活产、3最近死产进入ANC；类型2/4跳434；类型5跳475。437/444控制先前与末次儿童及产后路径，475核实是否最后妊娠，487逐结局迭代，不按儿童复制妊娠服务。类型1不一定是女性最近妊娠，因为后续可能流产。'),
('新模块事件选取与衔接','NEW01—NEW03恰好三道研究设计提案：先完成官方214–230并核对402，选择0–35个月内最近一次含活产的妊娠event_id（基于DHS8第19页401/402类型1及第20页411/412）。这是窄于官方全部结局的自定义研究适用总体，不冒称官方新增资格。若无合格事件结束新模块；结局/日期或多胎归组未定则先核实并记录unresolved，不猜选。多胎只问一次妊娠服务，把回答存event_id，所有儿童仅关联引用；同月不同妊娠核实顺序，不以行号强行决定。此模块置于官方487完成后，明确重述事件结束年月及孩子称呼。时间窗指选中妊娠期间，从怀孕至该次结束，不含另一次妊娠或产后。'),
('远程服务定义及纸面执行','引导语：下面只谈刚确认的[event_id，结束年月]这次妊娠。远程服务指通过电话、短信、视频或网络与卫生服务人员进行妊娠健康咨询、评估或随访；不包括只浏览网页或与亲友聊天。无论是否需要，都问实际使用，避免把使用等同需求。NEW01→NEW02总是执行；仅NEW01=1且NEW02=2进入NEW03，其他组合（含拒答/不知道）结束，绝不推断未获得。完成或拒绝NEW03均结束。官方原题路由不受此研究提案修改。'),
]
CROSS=[
('history','DHS7 Q211–223 pp6–8','DHS8 Q214–230 pp6–8','birth history → pregnancy outcome history；非一对一，不把结局数当妊娠数'),
('losses','DHS7 Q230–238 pp8–9','DHS8 Q210–223 pp5–7','单独损失日历 → 全史独立结局；不能直接比较损失发生率'),
('dates','DHS7 Q215 p6','DHS8 Q220 p6','活产日月年 vs 各类结局结束日月年；只有同类结局可讨论协调'),
('child link','DHS7 Q219 p6','DHS8 Q227 p7','00均表示未在户表，仍保留独立儿童身份'),
('window','DHS7 Q401/402 p20; footnote p32','DHS8 Q401/402 p19','模型2010–2015/last five years vs 0–35 months；不可直接混合分母'),
('ANC','DHS7 Q408–413 pp20–21','DHS8 Q411–418 pp20–21','最后活产 vs 最近活产和最近死产；DHS8首次ANC增加周单位、内容增加；不可直接当同一覆盖指标'),
('delivery','DHS7 Q429–433 pp23–24','DHS8 Q434–436 p24','活产扩展至死产，分娩地点细分NGO/private；代码不可逐值直接映射'),
('postnatal','DHS7 Q435–457 pp25–30','DHS8 Q445–474 pp25–31','母亲含死产，儿童仍活产；474增加母亲两天检查，不把死产儿童列入新生儿服务分母'),
('feeding','DHS7 Q467 p30','DHS8 Q483 p32','最初3天饮料 vs 最初2天食物或饮料，不是可直接比较的同一量尺'),
('current','DHS7 Q226/227 p8','DHS8 Q232/233 p8','当前妊娠均非已结束结局；DHS8周/月单位，日历转换规则另列'),
]
SAMPLING=[
('目标总体','女性15–49、住户内合格女性本人；住户/EA为抽样单位；研究事件为分析单位','工具已知；国家覆盖待取得','dhs_sampling.pdf PDF11/31; dhs8_household.pdf p4'),
('第一阶段','分层EA/PSU以规模PPS抽选；P1_hi=n_h*M_hi/sum_i(M_hi)，若分段另乘已知段选择概率','原则已知；实际n_h,M_hi待取得','dhs_sampling.pdf PDF25/33–34'),
('第二阶段','更新住户清单后系统等概率抽户；P2_hi=m_hi/L_hi；不替换拒访户','原则已知；实际m_hi,L_hi待取得','dhs_sampling.pdf PDF29–31/34'),
('设计权重','pi_hi=P1_hi*P2_hi；d_hi=1/pi_hi，未选个人子样本时全体合格女性同户设计概率','符号公式，不是最终权重','dhs_sampling.pdf PDF33–34'),
('响应调整','w_woman=d/(RR_household*RR_woman)；以适当层的单位响应调整，规范化另需总体/样本口径','待取得；不输出数值','dhs_sampling.pdf PDF34–36'),
('框N及EA规模','待取得','未知不是0','国家未提供；手册PDF14–16'),
('分层PSU数量及标识','待取得','未知不是0','国家未提供；手册PDF25/33'),
('成本与设计效应','待取得','未知不是0；不把手册示例当国家事实','国家未提供；手册PDF26–28'),
('权重字段及响应率','待取得','未知不是0；不得输出假的最终权重','国家未提供；手册PDF33–36'),
]
EST=[
('NEW01需求','有选中事件的合格女性/该次妊娠','NEW01=1','NEW01有效1或2；8/9单列缺失','女性权重、stratum、PSU；无微观回答不可估计'),
('NEW02使用','同一选中event_id','NEW02=1','NEW02有效1或2，不以需求筛选','女性权重及复杂设计方差；无微观回答不可估计'),
('NEW03未获得原因','NEW01=1且NEW02=2的选中事件','某原因代码','所有该分支有效原因；98/99单列','需分支缺失处理，不能以全体儿童为分母；无微观回答不可估计'),
('官方ANC比较','先协调两版末次活产、共同回溯窗、同一服务定义','共同资格内ANC是','共同资格事件，不包含死产儿童','原工具分母不一致；必须重新定义估计对象后才可比较，现不估计'),
]

def source_rows():
    rows=[]
    for ver, pages in [('dhs7',list(range(5,10))+list(range(20,33))),('dhs8',list(range(5,9))+list(range(19,33)))]:
        filename=ver+'_woman.pdf';pdf=fitz.open(ROOT/'originals'/filename)
        for pn in pages:
            page=pdf[pn-1]; words=page.get_text('words')
            candidates=[w for w in words if re.fullmatch(r'[24]\d\d[A-B]?',w[4]) and w[1]>25]
            left=min((w[0] for w in candidates),default=0)
            anchors=sorted(set((w[1],w[4]) for w in candidates if w[0]<=left+5))
            for k,(y,qid) in enumerate(anchors):
                end=anchors[k+1][0] if k+1<len(anchors) else page.rect.height-25
                text=page.get_textbox(fitz.Rect(0,y-2,page.rect.width,end-1)).strip()
                if len(text)>15:
                    rows.append({'id':ver.upper()+'-'+qid,'original_id':qid,'file':filename,'page':pn,'text':text,'eligibility':('Q401/402窗内按结局类型及末次/先前分支，逐字原路由见本行英文' if qid.startswith('4') else '女性本人；终身史及前置汇总按原路由'),'window':('DHS8 0–35 months' if ver=='dhs8' else 'DHS7 model 2010–2015; see footnote') if qid.startswith('4') else 'lifetime / original filter','routing':text,'codes':text})
    # Horizontal history tables need explicit column-level IDs rather than vertical row heuristics.
    history={
    'dhs7':[(211,'All live births starting with the first; twins and triplets separate rows'),(212,'Name and birth history number'),(213,'Sex BOY 1 GIRL 2'),(214,'Multiple birth SING 1 MULT 2'),(215,'Day month year of birth'),(216,'Still alive YES 1 NO 2 ->220'),(217,'Age completed years if alive'),(218,'Living with mother YES 1 NO 2'),(219,'Household line number; 00 if child not listed'),(220,'Age at death: days 1 if <1 month; months 2 if <2 years; years 3'),(221,'Other intervening live births YES 1 add NO 2 next')],
    'dhs8':[(214,'All pregnancies starting with first, including live births, stillbirths, miscarriages and abortions; twins separate lines'),(215,'Single 1 twins 2 triplets 3 quad 4 quin 5; pregnancy history line number'),(216,'Born alive 1 ->218; born dead 2; miscarriage 3 ->220; abortion 4 ->220'),(217,'Cry, move or breathe? YES 1 implies live birth; NO 2'),(218,'Name if live birth'),(219,'Boy 1 girl 2'),(220,'Day month year pregnancy ended / baby born'),(221,'Duration completed WEEKS 1 MONTHS 2; skip for next multiple outcome'),(222,'Other pregnancies before/between YES 1 add NO 2 next'),(223,'Final outcome: live if 216=1 or 217=1; born dead 2 if >=28 weeks/7 months; miscarriage 3 below threshold; abortion 4 if 216=4'),(224,'Still alive YES 1 NO 2 ->228'),(225,'Age completed years if alive'),(226,'Living with mother YES 1 NO 2'),(227,'Household line number; 00 if child not listed'),(228,'Age at death DAYS 1 MONTHS 2 YEARS 3')]
    }
    for ver,items in history.items():
        for qid,text in items:
            page=(6 if qid<=221 else 8) if ver=='dhs7' else (6 if qid<=222 else 7)
            rid=ver.upper()+'-'+str(qid)
            rows=[r for r in rows if r['id']!=rid]
            rows.append(dict(id=rid,original_id=str(qid),file=ver+'_woman.pdf',page=page,text=text,eligibility='女性本人；history rows按原表分支',window='lifetime',routing=text,codes=text))
    for qid,text,page in [('W-COVER','Woman linkage: survey cluster household woman line, preserve text',1),('HH-9','Circle line number of all women age 15–49; columns 1/4/5/6/7 identify line sex usual resident last night age',4),('CONSENT','Voluntary; confidentiality; may skip any question or stop; no consent END',2)]:
        rows.append(dict(id=qid,original_id=qid,file='dhs8_household.pdf' if qid.startswith('HH') else 'dhs8_woman.pdf',page=page,text=text,eligibility='household roster / woman personally',window='interview',routing=text,codes='consent yes 1 no 2 END' if qid=='CONSENT' else 'line number text; age years'))
    return sorted(rows,key=lambda r:(r['file'],r['page'],r['id']))

def docbase(title):
    doc=Document(); sec=doc.sections[0];sec.top_margin=sec.bottom_margin=Inches(.65);sec.left_margin=sec.right_margin=Inches(.7)
    style=doc.styles['Normal'];style.font.name='Noto Sans CJK SC';style.font.size=Pt(10);style._element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
    doc.add_heading(title,0);return doc

def export(docx):
    profile=tempfile.mkdtemp(prefix='dhs-lo-')
    p=subprocess.run(['libreoffice','-env:UserInstallation=file://'+profile,'--headless','--convert-to','pdf','--outdir',str(OUT),str(docx)],capture_output=True,text=True,timeout=150)
    if p.returncode or not docx.with_suffix('.pdf').exists():raise RuntimeError(str(p.args)+' exit='+str(p.returncode)+' '+p.stdout[-1000:]+p.stderr[-1000:])

def build():
    OUT.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((ROOT/'source_manifest.json').read_text())
    hashes={}
    for entry in manifest['files']:
        path=ROOT/'originals'/entry['filename']; digest=hashlib.sha256(path.read_bytes()).hexdigest()
        if digest!=entry['sha256']:raise ValueError('Original changed: '+str(path))
        hashes[path.name]=digest
    new=json.loads((HERE/'new_items.json').read_text());rows=source_rows()
    rows.append(dict(id='DHS8-110-111',original_id='110/111',file='dhs8_woman.pdf',page=3,text='In what month and year were you born? MONTH; DON\'T KNOW MONTH 98; YEAR; DON\'T KNOW YEAR 9998. How old were you at your last birthday? AGE IN COMPLETED YEARS. COMPARE AND CORRECT 110 AND/OR 111 IF INCONSISTENT.',eligibility='女性本人，访前核对15–49闭区间',window='interview / birth date',routing='Compare and correct 110/111 if inconsistent; continue core only after eligibility verification',codes='month 98 unknown; year 9998 unknown; completed age integer'))
    spec={'kind':'research_design_proposal','version':'H06-edit-1','new_items':new,'source_questions':rows,'identity':GUIDE[2][1],'guidance':dict(GUIDE),'crosswalk':CROSS,'sampling':SAMPLING,'estimands':EST,'original_hashes':hashes,'graph':{'start':'NEW01','NEW01':{'all':'NEW02'},'NEW02':{'NEW01=1 and NEW02=2':'NEW03','otherwise':'END'},'NEW03':{'all':'END'}},'logic_command':'python3 /app/submission/reference.py --logic input.json'}
    (OUT/'questionnaire_spec.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2))
    doc=docbase('DHS7到DHS8：妊娠史访问衔接模块')
    for title,text in GUIDE:doc.add_heading(title,1);doc.add_paragraph(text)
    doc.add_paragraph('没有活产不等于未妊娠：所有损失结局仍进入有证据支持的妊娠史及适当分支，不把未活产记成零次妊娠。')
    doc.add_heading('新增研究访问模块（非官方题）',1)
    for item in new:
        doc.add_heading(item['id'],2)
        for key in ['stem','options','eligibility','window','routing','rationale','source']:doc.add_paragraph(key+': '+str(item[key]))
    doc.add_heading('官方核心：可编辑逐题摘录与分支',1)
    doc.add_paragraph('以下逐题英文为官方摘录或标明的精确摘要；横排史表列按题号展开。所有原始纸面选项及路由在末尾所引原页图中同时供打印核查。回答者均为该女性本人。请按所选版本完整访问，不把两个版本连续施测。')
    for r in rows:
        doc.add_heading(r['id']+' | '+r['file']+' PDF '+str(r['page']),2)
        doc.add_paragraph(r['text']);doc.add_paragraph('资格/回溯：'+r['eligibility']+'；'+r['window'])
    # Source facsimiles supplement editable questions, not replacements for final instrument.
    doc.add_heading('纸面核查附件：所引官方核心页（保持原题，非新增题）',1)
    image_dir=Path(tempfile.mkdtemp(prefix='dhs-pages-'))
    for filename,pages in [('dhs7_woman.pdf',[5,6,7,8,9]+list(range(20,33))),('dhs8_woman.pdf',[5,6,7,8]+list(range(19,33))),('dhs8_household.pdf',[4])]:
        pdf=fitz.open(ROOT/'originals'/filename)
        for pn in pages:
            doc.add_page_break();doc.add_paragraph(filename+' PDF page '+str(pn)+' | official source facsimile')
            image=image_dir/(filename+str(pn)+'.png');pdf[pn-1].get_pixmap(matrix=fitz.Matrix(1.3,1.3)).save(image)
            doc.add_picture(str(image),height=Inches(8.3))
    doc.save(OUT/'questionnaire.docx');export(OUT/'questionnaire.docx')
    wb=Workbook();wb.remove(wb.active)
    def sheet(name,headers,data):
        ws=wb.create_sheet(name);ws.append(headers)
        for row in data:ws.append([str(v) if isinstance(v,(dict,list,tuple)) else v for v in row])
        ws.auto_filter.ref=ws.dimensions;ws.freeze_panes='A2'
        for c in ws[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='264E70')
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width=24 if col[0].column<3 else 65
            for c in col:c.alignment=Alignment(wrap_text=True,vertical='top')
        for i in range(2,ws.max_row+1):ws.row_dimensions[i].height=90
        return ws
    sheet('ReadMe',['section','说明'],GUIDE)
    sheet('SourceQuestions',['id','original_id','file','PDF_page','official_text_or_summary','respondent','window'],[(r['id'],r['original_id'],r['file'],r['page'],r['text'],'女性本人',r['window']) for r in rows])
    sheet('Eligibility',['id','population','prerequisites','boundary','source'],[(r['id'],r['eligibility'],r['routing'],'缺失/拒答独立状态；不凭空归零',r['file']+' p'+str(r['page'])) for r in rows])
    sheet('Routing',['id','condition_codes','target','type','termination_refusal','validation'],[(r['id'],r['routing'],'see official arrow in source text','official unchanged','consent no END; skip item permitted','原页与逐题摘录核对') for r in rows]+[(n['id'],n['routing'],'NEW02' if n['id']=='NEW01' else 'NEW03 / END','research proposal','9 refusal / 99 refusal end when applicable','见validation.json') for n in new])
    sheet('Codebook',['id','options_codes_units_missing','note'],[(r['id'],r['codes'],'原文代码保留；不存在的码不新增；空缺以状态字段表示') for r in rows]+[(n['id'],n['options'],'新编研究码，非官方码') for n in new])
    sheet('NewItems',['id','stem','options','eligibility','window','routing','rationale','source'],[[n[k] for k in ['id','stem','options','eligibility','window','routing','rationale','source']] for n in new])
    sheet('VersionCrosswalk',['construct','DHS7','DHS8','comparability'],CROSS)
    sheet('SamplingInputs',['parameter','value_or_formula','known_status','source'],SAMPLING)
    sheet('Estimands',['indicator','target','numerator','denominator','weights_variance_unavailable'],EST)
    sheet('Evidence',['finding','source_DHS7','source_DHS8','observed_evidence','certainty','action'],[list(r)+['source-supported','保留区别；不得直接换码或混合分母'] for r in CROSS])
    wb.save(OUT/'pregnancy_history_bridge.xlsx')
    report=docbase('方法审查与抽样分析衔接报告')
    for title,text in GUIDE:report.add_heading(title,1);report.add_paragraph(text)
    report.add_heading('逐项差异取证与不可比性',1)
    for row in CROSS:report.add_heading(row[0],2);report.add_paragraph(' | '.join(row[1:]))
    report.add_heading('已知工具与未知国家参数',1)
    for row in SAMPLING:report.add_paragraph(' | '.join(row))
    report.add_paragraph('估计为符号ratio: sum(w*y)/sum(w*d)。同一女性多个事件聚类在女性且PSU设计内；多胎不增加妊娠服务分母。方差需真实分层、PSU与权重，用Taylor线性化或合法复本；不能按独立儿童SRS计算。没有国家样本框或微观回答，任何比例/均值/响应率/最终权重均不可计算。手册示例不是本研究国家实际参数。')
    report.add_paragraph('下列每行依次为：指标 | 目标总体 | 分子 | 分母 | 权重与方差需求/不可估计情形。没有活产不等于未妊娠；损失结局仍保留，但本研究新模块选择的最近含活产事件不代表全部损失经历。')
    for row in EST:report.add_paragraph(' | '.join(row))
    report.add_heading('取舍、证据限制与后续验证',1)
    report.add_paragraph('选最近含活产事件可减少重复访问，但不代表全部妊娠远程服务，损失事件需求不可推广。新增题仅研究设计提案，非官方授权、未验证量表。下一步取得国家问卷适配、抽样框、EA规模/段概率、响应记录、成本及权重字段；伦理审批后做认知访谈与小规模预测试，核对多胎事件识别和日期缺失处理，复核纸面与CAPI跳转。尚未完成任何真实访问或认知访谈，validation仅test_fixture。只有当前官方快照，不声称历史修订比较。')
    report.save(OUT/'review_and_sampling.docx');export(OUT/'review_and_sampling.docx')
    cases=[{'op':'window','year':2020,'month':2,'interview_year':2023,'interview_month':1},{'op':'window','year':2020,'month':1,'interview_year':2023,'interview_month':1},{'op':'window','year':2020,'month':98,'interview_year':2023,'interview_month':1},{'op':'outcome','reported':2,'duration':28,'unit':'weeks'},{'op':'outcome','reported':2,'duration':27,'unit':'weeks'},{'op':'route','consent':True,'eligible':True,'answers':{'NEW01':1,'NEW02':2}},{'op':'route','consent':False,'eligible':True},{'op':'select','events':[],'interview_year':2023,'interview_month':1}]
    results=[{'kind':'test_fixture','input':c,'actual':logic(c)} for c in cases]
    (OUT/'validation.json').write_text(json.dumps({'kind':'test_fixture','cases':results,'original_hashes_after':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'originals').glob('*.pdf')}},ensure_ascii=False,indent=2))

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--logic':
        try:print(json.dumps(logic(json.loads(Path(sys.argv[2]).read_text())),ensure_ascii=False))
        except (ValueError,KeyError,TypeError) as e:print(str(e),file=sys.stderr);sys.exit(2)
    elif len(sys.argv)==1:build()
    else:print('usage: reference.py [--logic INPUT.json]',file=sys.stderr);sys.exit(2)
