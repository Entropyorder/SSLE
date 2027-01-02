#!/usr/bin/python3
"""Offline SHARE wave 9 research editing pipeline. No respondent data."""
import argparse, hashlib, json, os, re, subprocess, tempfile
from pathlib import Path
import fitz
from docx import Document
from docx.shared import Inches, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

HERE=Path(__file__).resolve().parent
ID=re.compile(r'\b([A-Z]{2}[0-9]{3}[a-z]?_[A-Za-z][A-Za-z0-9_]*)\s*\(')
SCOPE={'PH','BR','CF','MH','HC','AC','EX','IV'}
DEPEND={'DN001b','DN801','DN803','DN042','DN043','DN802','DN002','DN003','DN004','DN007','DN010','DN012','DN041','DN014','DN038','DN040','DN044','DN020','DN021','DN023','SN014','LI004','LI006','LI809','EP005'}
STATES={'not_asked':'未问：路由不适用，不记为零','cannot_answer':'不能答；不作诊断','proxy_not_allowed':'代理不允许；不填本人量表','refusal':'拒答；原PDF称Refusal','dont_know':'不知道；原PDF称DontKnow'}
INTRO='SHARE Wave 9 研究编辑稿；中文说明不是官方中文版。以下官方摘录保留英文题号和选项，德国原文及精确PDF页码在Excel中。新编提案仅NEW01—NEW03，未获官方授权、未验证、未开展调查或认知访谈；没有微观回答。请先取得知情同意，允许跳过或拒答。辅助需求不等于低能力，也不降低资格。'
ROLE='分别记录 target_person（本人身份）、answer_role（self/proxy/mixed/interviewer）、proxy_person（代理身份）、interviewer_observation（访员观察）。在纸面每题圈选回答角色并写答案状态，不把访员判断当本人回答。'
MISSING='编辑状态（非官方数字缺失码）：'+ '; '.join(k+'='+v for k,v in STATES.items())+'。官方特殊响应保留Refusal、DontKnow、Empty、NONRESPONSE的原名；未提供统一导出数字码，待取得CAPI代码本。不得自行把这些状态合并。'
METHOD=[
('证据范围与审查取舍',INTRO+' 页码为PDF物理页，从1起；比较仅限en_GB与de_DE第9轮9_2_2a快照，不是旧版修订研究。英文通用文本内含国家占位项，不能直接视为全部欧洲实施规则。'),
('角色与代理',ROLE+' PH054、BR017、HC063为模块末回答者核对；不能从某一核对推论全部模块都能代理。CF019禁止代理作本人测试；CF719=2后才转CF840私人代理访谈。CF841当前记忆1..5、CF842两年前变化1..3、CF843—849变化1..4，独立于CF103本人记忆自评和CF测试结果。MH001明确非代理，孤独MH034—037不能代答；AC011明确禁止代理，AC012生活满意度和AC022回顾幸福不得填代理代答。EX601禁止代理主观概率与意愿；EX800并说明只有听觉、言语或集中注意困难时允许代理访问，不能仅因不便就找代理。EX602—613是受访者报告未受访伴侣的信息，并不是伴侣本人感受。'),
('认知与辅助', 'CF017记录影响表现的情境，CF018记录在场者，CF855记录代理段在场者。筛查表现、他人报告或访员判断不是临床认知障碍诊断。绘图的身体原因代码7不等于错误代码5；需辅助者仍保留原有资格。NEW01访问辅助与疾病/能力分开，不从数字接触能力筛掉受访者。'),
('coverscreen联接与年龄伴侣', 'share9_cover.pdf第1页：CV respondent住在家庭内；CV proxy可住在家庭外；先完成coverscreen再进行个人访问。第2页Introduction/Household type，第3页Household composition（外住代理适用时也须添加），第4页Relations只在多成员家庭显示，第5页Household moved只在panel家庭，第6页Summary。以CV家庭标识、成员记录及关系对应目标个人；外住代理添加为联络角色不能误当样本成员。截图字段的机器变量名未由附件文字提供，待取得CV数据字典，不捏造正式联接变量名。主问卷MN002_Person、MN024_NursingHome、MN101_Longitudinal、MN005_ModeQues、MN026_FirstResp及DN出生/婚姻字段是可核对路径依据，不能假设同名即可与CV物理键联接。年龄/伴侣资格不得用age<50统一删除：个人访问的既有资格、伴侣关系和panel身份需保留，准确国家出生队列、伴侣纳入与抽样规则待取得正式样本手册。附件不足以独立建立总体年龄抽样框。PH061只对年龄<=75且MN024_NursingHome=a1提问，不能将此题限制误作调查资格。'),
('缺失与分母', MISSING+' 分母须区分eligible、asked、answered_self、answered_proxy及valid；代理禁答造成的未测不能当无孤独或零分。CF代理记忆报告与本人认知得分不合并。'),
('已知单位与覆盖', '已知工具单位：家庭coverscreen、成员个人主访、模块与题目回答者；CV区分private与nursing home，可记录家庭组成、关系和panel搬迁。题面没有抽样框，不能从问卷中有nursing home分支证明机构人口覆盖。机构框覆盖、国家总体边界、抽选算法、家庭内个人选择概率均待取得。'),
('SamplingInputs：未知保留待取得', '框N=待取得；响应率=待取得；分层PSU数量=待取得；成本=待取得；最终权重字段=待取得；国家出生队列/伴侣资格=待取得；机构覆盖框=待取得；联合纳入概率=待取得；微观回答=未提供。未知不是0，不生成最终权重表数字，也没有实际人口比例、均值、响应率或效度结果。'),
('概率、权重和方差', '仅符号设计：pi_i=pi_PSU * pi_HH_given_PSU * pi_person_given_HH；panel需追踪初始纳入及历轮留样机制，不假定每人相同概率。基础权重d_i=1/pi_i；调整权重w_i=d_i*a_nonresponse_i*g_calibration_i，各项实际值待取得。估计总量T_hat=sum(w_i*y_i)；比率R_hat=sum(w_i*I_eligible_i*I_valid_i*y_i)/sum(w_i*I_eligible_i*I_valid_i)。方差需分层、PSU、联合概率或复制权重，不能当简单随机样本；有效回答条件化的分母不自动代表全部目标总体。没有这些数据，数值估计不可识别。'),
('Estimands：目标、分子、分母', '计划指标1：目标为经正式样本规则确认的健康题合格个人；分子为有效回答且报告辅助需求的加权人数，分母为该题合格且有效回答人数；本人/代理分层，不作疾病诊断。指标2：孤独目标仅本人可回答总体；分子MH037=1的人数，分母本人有效回答MH037的人数；不能纳入代理禁答者当作无孤独。指标3：NEW03本人希望沟通方式，目标为本人可作选择者，分子选择某方式者，分母本人有效选择者；不把代理意愿放进分母。均需真实权重/方差/回答数据，当前不可计算。'),
('版本差异与可比性', 'DN004英文United Kingdom、德国Bundesrepublik Deutschland；DN007英国与德国国籍不同。DN010英文Country specific category占位，德国实际学校等级；不能当作量尺字面等同。PH012英文注明UK stone-dot-pounds、PH013 UK feet-dot-inches，德国公斤/厘米；禁止未转换合并，若转换需记录原单位和转换规则。CF词表按语言呈现，不能用英文拼写评德国回忆。相同题号不证明测量等价；其他逐题原文和证据页见VersionCrosswalk；未发现结构差异的项目记录未见差异，不声称历史变更。'),
('后续验证计划（未实施）', '向SHARE取得CAPI字典、样本手册、国家实施说明与权重/复制权重；人工双语复核题干和路由，视觉核对coverscreen截图；对NEW01—03开展认知访谈、辅助技术可用性试访和隐私审查，随后预注册分母、缺失策略及版本可比性检验。当前逻辑验证仅test_fixture，不是访谈或受访数据。')]

def clean_page(text):
    lines=[]
    for line in text.splitlines():
        if line.startswith('file:///') or 'paperversion_' in line or re.fullmatch(r'\d+/\d+',line.strip()): continue
        if re.match(r'\d+/\d+/\d+,',line.strip()): continue
        lines.append(line)
    return '\n'.join(lines)

def extract(path):
    doc=fitz.open(path); pages=[clean_page(p.get_text(sort=True)) for p in doc]; doc.close()
    text=''; starts=[]
    for n,p in enumerate(pages,1): starts.append((len(text),n)); text+=p+'\n'
    found=list(ID.finditer(text)); questions={}
    for i,m in enumerate(found):
        name=m.group(1); short=name.split('_')[0]
        if short[:2] not in SCOPE and short not in DEPEND: continue
        end=found[i+1].start() if i+1<len(found) else len(text)
        block=text[m.start():end].strip(); page=max(n for off,n in starts if off<=m.start())
        if name in questions:
            questions[name]['occurrences'].append(page); continue
        options=[]
        for code,label in re.findall(r'(?m)^\s*(?:SET OF\s+)?(\d+)\.\s*([^\n]+)',block):
            if len(label)<500: options.append({'code':int(code),'label':label.strip()})
        prefix=short[:2]
        if prefix=='IV' or re.search('IntCheck|Who_present|Factors|EndNonProxy|End_proxy|Outro',name,re.I): role='interviewer'
        elif prefix=='CF' and 840<=int(short[2:5])<=854: role='proxy'
        elif prefix in {'CF','MH','EX','AC','LI','SN'}: role='self'
        else: role='self_or_proxy'
        if role=='interviewer': permission='Interviewer record, not a respondent or proxy answer.'
        elif prefix=='CF' and role=='self': permission='No proxy: CF019. CTRL-K each question if unable; CF719=2 then CF840 proxy branch.'
        elif prefix=='MH': permission='No proxy: MH001; CTRL-K each question; MH032=2 records proxy section not answered.'
        elif prefix in {'EX','AC','LI','SN'}: permission='Follow the explicit non-proxy instruction in this section; do not substitute proxy subjective answers.'
        elif role=='proxy': permission='Only CF719=2; CF840 private proxy branch, separate informant measurement.'
        elif role=='interviewer': permission='Interviewer record, not a respondent answer.'
        else: permission='Respondent/proxy status recorded separately; follow item conditions and module role check, not blanket permission across the survey.'
        conditions=re.findall(r'\b(?:IF|CHECK)\s*:\s*([^\n]+)|\bIF\s+(\([^\n]+)',block)
        cond=[''.join(c).strip() for c in conditions]
        previous=text[found[i-1].start():m.start()] if i else text[:m.start()]
        preceding=re.findall(r'\bIF\s+(\([^\n]+)',previous)
        recall='; '.join(dict.fromkeys(re.findall(r'(?i)(?:last|past|since|compared to|at least)[^.?!\n]{0,100}',block))) or 'Current or as worded in official block; no additional recall window inferred.'
        questions[name]={'id':short,'name':name,'module':prefix,'page':page,'occurrences':[page], 'official_text':block,'options':options,'role':role,'proxy_rule':permission,'recall':recall,'eligibility':'Section enabled and consent given; apply enclosing source conditions, not merely the nearest IF. Adjacent source guards: '+('; '.join(preceding) if preceding else 'none adjacent'), 'source_conditions':cond,'missing':['Refusal','DontKnow','Empty'],'unit': 'see official numeric range/wording', 'routes':[]}
    return questions,pages

def new_items(): return json.loads((HERE/'new_items.json').read_text())

def path_case(case):
    if not isinstance(case,dict): raise ValueError('case must be object')
    age=case.get('age'); home=case.get('home','private'); role=case.get('role','self'); diseases=case.get('diseases',[96])
    if type(age) is not int or not 0<=age<=125: raise ValueError('age must be an integer 0..125')
    if home not in ('private','nursing') or role not in ('self','proxy'): raise ValueError('invalid home/role')
    if not isinstance(diseases,list) or not diseases or any(type(x) is not int for x in diseases): raise ValueError('invalid disease codes')
    valid={1,2,3,4,5,6,10,11,12,13,14,15,16,18,19,20,21,96,97}
    if not set(diseases)<=valid or len(set(diseases))!=len(diseases) or (96 in diseases and len(diseases)>1): raise ValueError('PH006: 96 must be exclusive; valid unique codes required')
    longitudinal=case.get('longitudinal',False)
    if type(longitudinal) is not bool: raise ValueError('longitudinal must be boolean')
    cf=['CF719','CF840']+[f'CF{x}' for x in range(841,856)] if role=='proxy' else ['CF019']+([] if longitudinal else ['CF001','CF002'])+['CF003','CF004','CF005','CF006','CF103']+(['CF820'] if longitudinal and age>59 else [])+['CF007','CF101','CF102','CF104','CF009','CF810','CF010']+([] if longitudinal else ['CF011','CF012','CF014','CF015'])+['CF108','CF109','CF110','CF111','CF112','CF113']+(['CF821','CF822','CF823'] if longitudinal and age>59 else [])+(['CF827','CF828','CF829','CF830','CF831','CF832','CF833','CF836','CF837'] if age>64 else [])+['CF017','CF018','CF719']
    return {'kind':'test_fixture','PH061_asked':age<=75 and home=='private','CF_route':cf,'fixture_assumptions':'self: word list1, numeracy correct, valid serial responses, drawings correct; not empirical','MH_status':'proxy_not_allowed' if role=='proxy' else 'asked_self','NEW03_status':'proxy_not_allowed' if role=='proxy' else 'asked_self','survey_eligibility':'retain_existing_sample_status_not_derived_from_age','clinical_diagnosis':False}

def validate_graph(spec):
    names={q['name'] for q in spec['questions']}; ids={q['id'] for q in spec['questions']}
    dangling=[]
    for q in spec['questions']:
        for r in q['routes']:
            if r['target'] not in names and r['target'] not in ids and r['target'] not in ('END','NEXT','SOURCE_CONDITIONAL'): dangling.append(r)
    fixtures=[]
    for label,case in [('normal',{'age':65}),('age75',{'age':75}),('age76',{'age':76}),('nursing',{'age':75,'home':'nursing'}),('proxy',{'age':49,'role':'proxy'}),('zero_age',{'age':0}),('other_condition',{'age':70,'diseases':[97]})]: fixtures.append({'name':label,'kind':'test_fixture','input':case,'result':path_case(case)})
    invalid=[]
    for case in ({'age':True},{'age':-1},{'age':126},{'age':60,'diseases':[]},{'age':60,'diseases':[96,1]},{'age':60,'role':'unknown'}):
        try: path_case(case); invalid.append({'kind':'test_fixture','input':case,'rejected':False})
        except ValueError as e: invalid.append({'kind':'test_fixture','input':case,'rejected':True,'reason':str(e)})
    return {'kind':'test_fixture','graph_closed':not dangling,'dangling':dangling,'question_count':len(names),'paths':fixtures,'invalid_cases':invalid,'all_passed':not dangling and all(x['rejected'] for x in invalid),'scope':'Executable editorial boundary audit; full source conditional instructions retained per item, no empirical respondents.'}

def font(doc):
    style=doc.styles['Normal']; style.font.name='Noto Sans CJK SC'; style.font.size=Pt(10)
    style._element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
    sec=doc.sections[0]; sec.top_margin=Inches(.65);sec.bottom_margin=Inches(.65);sec.left_margin=Inches(.7);sec.right_margin=Inches(.7)

def pdf(docx,out):
    profile=tempfile.mkdtemp(prefix='share-lo-')
    cmd=['libreoffice','-env:UserInstallation=file://'+profile,'--headless','--convert-to','pdf','--outdir',str(out),str(docx)]
    p=subprocess.run(cmd,text=True,capture_output=True,timeout=100)
    if p.returncode or not docx.with_suffix('.pdf').exists(): raise RuntimeError(str(cmd)+' exit='+str(p.returncode)+' '+p.stdout[-1000:]+p.stderr[-1000:])

def build(materials,out):
    out.mkdir(parents=True,exist_ok=True)
    originals=materials/'material/originals'; manifest=json.loads((materials/'material/source_manifest.json').read_text())
    hashes={}
    for f in manifest['files']:
        digest=hashlib.sha256((originals/f['filename']).read_bytes()).hexdigest()
        if digest!=f['sha256']: raise ValueError('Official input changed: '+f['filename'])
        hashes[f['filename']]=digest
    en,enpages=extract(originals/'share9_en.pdf'); de,depages=extract(originals/'share9_de.pdf')
    qs=list(en.values())
    for i,q in enumerate(qs):
        q['source']='share9_en.pdf'; q['routes']=[{'condition':'after item, apply source IF/ELSE/LOOP guards verbatim; CTRL-K/Refusal/DontKnow are not numeric answers','target':qs[i+1]['name'] if i+1<len(qs) else 'NEW01','type':'conditional_sequence'}]
        if q['id']=='CF719': q['routes']=[{'condition':'answer=2','target':'CF840_ProxyIntro','type':'proxy_branch'},{'condition':'answer=1','target':'MH001_Intro','type':'next_section'}]
        if q['id']=='PH061': q['eligibility']='MN808_AgeRespondent <= 75 AND MN024_NursingHome=a1'
        q['de_page']=de.get(q['name'],{}).get('page'); q['de_text']=de.get(q['name'],{}).get('official_text','Not located in supplied de_DE snapshot; gap retained.')
    byid={q['id']:q for q in qs}
    def branch(source,rows):
        if source not in byid: return
        byid[source]['routes']=[{'condition':condition,'target':byid[target]['name'] if target in byid else target,'type':'explicit_branch'} for condition,target in rows]
    if 'DN803' in byid: byid['DN803']['eligibility']='DN801_Intro=a2; interviewer confirms refusal'
    if 'DN042' in byid: byid['DN042'].update(role='interviewer',proxy_rule='Interviewer observation; ask respondent if unsure (official p1).')
    branch('DN801',[('answer=a2 refusal, verify','DN803'),('answer=a1 consent','DN001b')])
    branch('DN803',[('answer=1 confirmed refusal','END'),('answer=2 continue','DN042')])
    branch('PH005',[('MN808_AgeRespondent<=75 AND MN024_NursingHome=a1','PH061'),('otherwise','PH006')])
    branch('CF719',[('answer=2 section not answered proxy','CF840'),('answer=1 respondent','MH001')])
    branch('CF855',[('after private proxy branch','MH001')])
    branch('CF012',[('answer=a1 (100)','CF014'),('other valid answer','CF013')])
    branch('CF013',[('after wrong first numeracy path','CF108')])
    branch('CF014',[('answer=a1 (9000)','CF015'),('otherwise','CF108')])
    branch('CF015',[('after compound interest','CF108')])
    for number in range(108,112): branch(f'CF{number}',[('valid predecessor <99999998 AND not Refusal/DontKnow',f'CF{number+1}'),('otherwise stop serial subtraction','CF113')])
    for q in new_items(): qs.append(q)
    spec={'title':'SHARE9 health, cognition and proxy audit research edition','kind':'instrument_design_not_respondent_data','page_convention':'1-based physical PDF pages','input_hashes':hashes,'role_fields':['target_person','answer_role','proxy_person','interviewer_observation'],'missing_states':STATES,'questions':qs,'scope':'Full PH,BR,CF,MH,HC,AC,EX,IV plus consent/demographic/proxy dependencies; conditional source blocks govern official paths.'}
    (out/'questionnaire_spec.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2))
    validation=validate_graph(spec); (out/'validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2))
    doc=Document(); font(doc); doc.add_heading('SHARE9 健康、认知与代理访问模块',0)
    for p in (INTRO,ROLE,MISSING,'访问执行：先完成CV，再核对本人同意DN801；确认拒绝DN803=1则终止。按各官方IF/ELSE/LOOP条件走纸面路径，未达条件的题标not_asked，拒答不填量尺。题号下方保留官方题干、选项、数值范围和访员指令；原始变量填充由访员结合成员记录填写。数字前缀为官方答案码，不把编辑状态转成官方码。','在CF019、MH001和其他明确非代理段，不能由代理替填；记录proxy_not_allowed/不能答并按CTRL-K跳过。CF719=2转CF840—855私人代理段，不进入本人认知分。三道新题在官方核心之后，NEW03只记录本人意愿，代理不替代本人选择。','来源保留SHARE-ERIC官方归属；不声称新的许可授权。所有官方原件仍位于输入originals目录；本稿是可编辑研究摘录。'): doc.add_paragraph(p)
    for q in qs:
        doc.add_heading(q['name'],2)
        doc.add_paragraph(('研究设计提案（新编，未验证）' if q.get('new') else '官方摘录')+' | '+str(q.get('source','research proposal'))+' PDF p.'+str(q.get('page','N/A')))
        doc.add_paragraph('角色/代理：'+q['role']+' | '+q['proxy_rule'])
        doc.add_paragraph('资格：'+q['eligibility']+' | 时间窗：'+q['recall'])
        # The complete official question block retains options, numeric ranges, guards and interviewer instructions.
        doc.add_paragraph(q['official_text'])
        doc.add_paragraph('纸面路由：'+'; '.join(r['condition']+' -> '+r['target'] for r in q['routes']))
        doc.add_paragraph('记录：answer_role ____   answer/value ____   status ____   访员备注 ____')
    doc.save(out/'questionnaire.docx'); pdf(out/'questionnaire.docx',out)
    report=Document();font(report);report.add_heading('SHARE9 代理资格与抽样分析审查',0)
    for title,text in METHOD: report.add_heading(title,1);report.add_paragraph(text)
    report.add_heading('可定位证据与逐题审查发现',1)
    for name in ('PH003_HealthGen2','PH005_LimAct','PH061_LimPaidWork','PH006_DocCond','PH054_IntCheck','CF019_CFInstruct','CF719_EndNonProxy','CF840_ProxyIntro','CF841_ProxyMemory','CF843_ProxyMemoryFamily','CF017_Factors','CF018_IntCheck','MH001_Intro','MH037_lonely','DN004_CountryOfBirth','DN010_HighestEdu','PH012_Weight','PH013_HowTall'):
        if name in en:
            q=en[name]; report.add_heading(name,2);report.add_paragraph('share9_en.pdf p.'+str(q['page'])+'; share9_de.pdf p.'+str(q.get('de_page')));report.add_paragraph(q['official_text']);report.add_paragraph(q['proxy_rule'])
    report.add_heading('实际题图验证（仅虚构案例）',1);report.add_paragraph(json.dumps(validation,ensure_ascii=False,indent=2))
    report.save(out/'review_and_sampling.docx');pdf(out/'review_and_sampling.docx',out)
    wb=Workbook();wb.remove(wb.active)
    def sheet(name,headers,rows):
        ws=wb.create_sheet(name);ws.append(headers)
        for row in rows: ws.append([str(v)[:32000] if isinstance(v,(dict,list)) else v for v in row])
        ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
        for c in ws[1]: c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='24516B')
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width=22 if len(headers)>5 else 45
            for c in col: c.alignment=Alignment(vertical='top',wrap_text=True)
        for row in ws.iter_rows(min_row=2): ws.row_dimensions[row[0].row].height=75
        return ws
    sheet('ReadMe',['Topic','说明'],[['Boundary',INTRO],['Roles',ROLE],['Missing',MISSING],['Use','筛选SourceQuestions/Eligibility/Routing；PDF物理页从1起。官方内容在official_text；跳转保留原条件，新增仅NEW01—03。'],['Inputs','3 official PDFs, source_manifest.json; no respondent microdata'],['Unknown','框N/响应率/PSU/成本/权重/国家资格参数待取得']])
    sheet('SourceQuestions',['ID','Variable','Official text/precise summary','PDF','Page','Construct','Answer role','Proxy eligibility','Recall','DE PDF page'],[[q['id'],q['name'],q['official_text'],q.get('source','proposal'),q.get('page'),q.get('module','accessibility'),q['role'],q['proxy_rule'],q['recall'],q.get('de_page')] for q in qs if not q.get('new')])
    sheet('Eligibility',['ID','Variable','Population/conditions','Proxy eligibility','Boundary','PDF','Page'],[[q['id'],q['name'],q['eligibility'],q['proxy_rule'],'Preserve under-50 partner/panel status; PH061 age75 included,76 excluded only for this item; no diagnosis',q.get('source','proposal'),q.get('page')] for q in qs])
    sheet('Routing',['Source','Condition/answer','Target','Type','Termination/refusal','Validation','Official guards'],[[q['name'],r['condition'],r['target'],r['type'],'DN803=1 terminate; other refusals preserve separate status','closed target' if validation['graph_closed'] else 'error',str(q.get('source_conditions',[]))] for q in qs for r in q['routes']])
    sheet('Codebook',['ID','Variable','Actual code','Option text','Unit/range','Missing'],[[q['id'],q['name'],o['code'],o['label'],q.get('unit','see official wording'),MISSING] for q in qs for o in (q['options'] or [{'code':'see official_text','label':q['official_text']}])])
    sheet('NewItems',['ID','Full question/options','Population','Recall','Role','Rationale','Core link','Status'],[[q['id'],q['official_text'],q['eligibility'],q['recall'],q['proxy_rule'],q['rationale'],q['link'],'研究设计提案/新编，非官方，未验证'] for q in qs if q.get('new')])
    sheet('VersionCrosswalk',['ID','EN page','EN exact block','DE page','DE exact block','Comparability/evidence'],[[q['id'],q['page'],q['official_text'],q.get('de_page'),q['de_text'],'Same retained ID; language-specific wording, not historical revision. Compare codes in both excerpts; '+('Country/units require harmonization; see method report.' if q['id'] in {'DN004','DN007','DN010','DN012','PH012','PH013'} else 'No additional structural discrepancy asserted; translation alone is not proof of measurement equivalence.')] for q in qs if not q.get('new')])
    sheet('SamplingInputs',['Parameter','Value/formula','Known?','Source','Gap'],[['Unit','HH coverscreen / member main interview','known','share9_cover.pdf p1','Physical link dictionary pending'],['Household types','private vs nursing home','known','share9_cover.pdf p1-2','Does not prove institutional coverage'],*[[x,'待取得','unknown','not supplied','must obtain before actual estimates'] for x in ['框N','response rate','strata PSU counts','cost','final weight fields','national cohort/partner eligibility','institutional frame','joint inclusion probabilities']],['pi_i','pi_PSU*pi_HH_given_PSU*pi_person_given_HH','symbolic design only','method report','not an observed probability'],['weight','w_i=(1/pi_i)*a_nonresponse_i*g_calibration_i','symbolic only','method report','no numeric final weight']])
    sheet('Estimands',['Indicator','Target','Numerator','Denominator','Weight/variance','Not estimable'],[['NEW01 assistance','source-eligible individuals','valid assistance reports','eligible valid item responses, self/proxy separate','w_i, strata, PSU or replicates needed','no microdata/design'],['MH037 loneliness','self-answer eligible','MH037=1 valid self reports','valid self reports; proxy not allowed excluded not zero','w_i; nonresponse mechanism needed','no microdata/design'],['NEW03 contact preference','self choices only','particular choice','valid self choices only','weights/variance pending','proxy preferences cannot substitute']])
    sheet('Evidence',['Finding','File','Page/variable','Observed evidence','Certainty','Action'],[['CV link','share9_cover.pdf','p1-6','household type, composition, relations, moved, summary','source description known; raw keys pending','obtain CV dictionary, do not invent keys'],*[[q['name'],q.get('source','proposal'),str(q.get('page','proposal')),q['official_text'], 'official text' if not q.get('new') else 'unvalidated proposal',q['proxy_rule']] for q in qs],['Institutional coverage','share9_cover.pdf','p1','tool can describe nursing home, not frame coverage','coverage unknown','待取得 frame'],['Weight gap','not supplied','N/A','no design/microdata','unknown','待取得, no numeric final weights']])
    wb.save(out/'share_proxy_eligibility.xlsx')
    (out/'build_record.json').write_text(json.dumps({'inputs':hashes,'question_count':len(qs),'word_to_pdf':'LibreOffice --headless --convert-to pdf','kind':'instrument_design','no_respondent_data':True},indent=2))
    print(json.dumps({'output':str(out),'questions':len(qs),'validation':validation['all_passed']}))

def main():
    p=argparse.ArgumentParser();p.add_argument('--materials',type=Path,default=Path('/app/materials'));p.add_argument('--out',type=Path,default=Path('/app/out'));p.add_argument('--case',type=Path);p.add_argument('--validate',type=Path);a=p.parse_args()
    if a.case: print(json.dumps(path_case(json.loads(a.case.read_text()))));return
    if a.validate: print(json.dumps(validate_graph(json.loads(a.validate.read_text()))));return
    build(a.materials,a.out)
if __name__=='__main__': main()
