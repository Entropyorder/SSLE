#!/usr/bin/python3
"""Rebuild ESS12 wellbeing research-editor module from frozen official PDFs."""
import argparse, hashlib, json, os, re, subprocess, sys
from pathlib import Path
import fitz
from docx import Document
from docx.shared import Inches, Pt
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

ROOT=Path('/app/materials/material')
OUT=Path('/app/out')
HERE=Path(__file__).resolve().parent
AGREE=['Agree strongly','Agree','Neither agree nor disagree','Disagree','Disagree strongly']
WEEK=['None or almost none of the time','Some of the time','Most of the time','All or almost all of the time']
CSTEMS=[
'To what extent do you agree or disagree with the following statement? I’m always optimistic about my future.',
'How much of the time during the past week did you feel depressed?',
'How much of the time during the past week was your sleep restless?',
'How much of the time during the past week were you happy?',
'How much of the time during the past week did you feel lonely?',
'How much of the time during the past week did you enjoy life?',
'How much of the time during the past week did you feel sad?',
'How much of the time during the past week could you not get going?',
'How much of the time during the past week did you have a lot of energy?',
'How much of the time during the past week did you feel anxious?',
'How much of the time during the past week did you feel calm and peaceful?',
'To what extent do you agree or disagree with each of the following statements? In my daily life I get very little chance to show how capable I am.',
'To what extent do you agree or disagree with each of the following statements? I generally feel that what I do in my life is valuable and worthwhile.',
'In your opinion, to what extent is there harmony among the people who live in [country]?',
'To what extent do you feel that people in your local area help one another?',
'To what extent do you feel that people treat you with respect?',
'On a typical day, how often do you take notice of and appreciate your surroundings?',
'To what extent do you feel that you have a sense of direction in your life?',
'To what extent do you receive help and support from people you are close to when you need it?',
'And to what extent do you provide help and support to people you are close to when they need it?',
'To what extent are you doing the things you really want and value in your life?',
'To what extent are you able to achieve your goals?',
'To what extent do you feel safe and secure in your life nowadays?',
'Generally speaking, how close and connected do you feel to other people?',
'How close and connected do you feel to the people in your local area?',
'To what extent do you agree or disagree with the following statement? In difficult periods of my life, I can usually find something good that helps me change for the better.',
'When you hear about an acquaintance going through a difficult time, how much compassion do you usually feel for them?',
'When you are going through a difficult time, to what extent do you give yourself the care and kindness you need?',
'To what extent do you feel there is harmony in your life, that is, you feel balanced and at peace with yourself?',
'In difficult situations, how often do you manage to take a pause without immediately reacting?']
CPAGES=[69,69,69,70,70,70,70,71,71,71,71,72,72,72,73,73,73,73,74,74,74,74,75,75,75,75,76,76,76,76]
# Every page number is the 1-based physical PDF page, not a historical version.
ASTEMS={40:'All things considered, how satisfied are you with your life as a whole nowadays?',60:'Taking all things together, how happy would you say you are?',61:'How often do you meet socially with friends, relatives or work colleagues?',62:'How many people, if any, are there with whom you can discuss intimate and personal matters?',63:'Compared to other people of your age, how often would you say you take part in social activities?',64:'Have you or a member of your household been the victim of a burglary or assault in the last 5 years?',65:'How safe do you – or would you – feel walking alone in the area you live after dark?',66:'How is your health in general?',67:'Are you hampered in your daily activities in any way by any longstanding illness, or disability, infirmity or mental health problem?'}
CONCEPTS=['optimism','depressed affect','restless sleep','happiness','loneliness','enjoyment','sadness','motivation','energy','anxiety','calm','capability','meaning','social harmony','local mutual help','respect','appreciation','direction','received support','provided support','valued activity','goals','security','social connection','local connection','growth','compassion','self kindness','inner harmony','pause before reacting']

def scale(n,lo,hi,padded=False):
    return [{'code':str(i).zfill(2) if padded else str(i),'text':lo if i==0 else hi if i==n else str(i)} for i in range(n+1)]
def opts(labels,start=1,padded=False):
    return [{'code':str(i).zfill(2) if padded else str(i),'text':v} for i,v in enumerate(labels,start)]
def question(qid,stem,options,sp,pp,concept,window='General / no fixed retrospective period'):
    wide=any(len(x['code'])==2 for x in options)
    return dict(id=qid,official=True,interviewer=stem,self_completion=stem,options=options,source={'file':'ess12.pdf','page':sp},paper={'file':'ess12paper.pdf','page':pp},construct=concept,respondent='Selected survey respondent; ASK ALL',eligibility='All selected respondents who have completed applicable recruitment/permission steps; no item filter',time_window=window,missing={'refusal':'77' if wide else '7','dont_know':'88' if wide else '8','no_answer':'99' if wide else '9','not_asked':'NA_ROUTE'},prompt='Read question and offer the complete substantive scale; never prompt refusal or don’t know.',proposal=False)

def make_items(newitems):
    items=[]
    for n,s in ASTEMS.items():
        if n==40:o=scale(10,'Extremely dissatisfied','Extremely satisfied',True);sp=21;pp=7
        elif n==60:o=scale(10,'Extremely unhappy','Extremely happy',True);sp=26;pp=9
        elif n==61:o=opts(['Never','Less than once a month','Once a month','Several times a month','Once a week','Several times a week','Every day'],padded=True);sp=26;pp=9
        elif n==62:o=opts(['None','1','2','3','4-6','7-9','10 or more'],start=0,padded=True);sp=27;pp=9
        elif n==63:o=opts(['Much less than most','Less than most','About the same','More than most','Much more than most']);sp=27;pp=9
        elif n==64:o=opts(['Yes','No']);sp=27;pp=9
        elif n==65:o=opts(['Very safe','Safe','Unsafe','Very unsafe']);sp=28;pp=9
        elif n==66:o=opts(['Very good','Good','Fair','Bad','Very bad']);sp=28;pp=9
        else:o=opts(['Yes, a lot','Yes, to some extent','No']);sp=28;pp=9
        q=question('A'+str(n),s,o,sp,pp,'Related wellbeing core context', 'Last 5 years' if n==64 else 'General / no fixed retrospective period')
        if n==61:q['source']['pages']=[26,27]
        if n==64:q['source']['pages']=[27,28]
        if n==67:q['source']['pages']=[28,29]
        items.append(q)
    for n,s in enumerate(CSTEMS,1):
        if n in [1,12,13,26]:o=opts(AGREE)
        elif 2<=n<=11:o=opts(WEEK)
        elif n==17:o=scale(10,'Never','Always',True)
        elif n==18:o=scale(10,'Not at all','Completely',True)
        elif 19<=n<=23:o=scale(6,'Not at all','Completely')
        elif n in [24,25]:o=scale(6,'Not at all','Extremely')
        elif n==27:o=scale(6,'None at all','A great deal')
        elif n==30:o=scale(6,'Never','Always')
        else:o=scale(6,'Not at all','A great deal')
        items.append(question('C'+str(n),s,o,CPAGES[n-1],26 if n<=9 else 27 if n<=21 else 28,CONCEPTS[n-1], 'Past week' if 2<=n<=11 else 'Typical day' if n==17 else 'Nowadays' if n==23 else 'General / no fixed retrospective period'))
    for x in newitems:
        q=dict(x);q.update(official=False,proposal=True,source={'file':'Research design proposal','page':None},paper={'file':'Research design proposal','page':None},missing={'refusal':'7','dont_know':'8','no_answer':'9','not_asked':'NA_ROUTE'},prompt='Read exactly as written, offer the listed scale; unprompted refusal and don’t know only.',respondent='Selected survey respondent; ASK ALL',eligibility='All selected respondents; no item filter')
        if q['id']=='NEW02':q['missing']={'refusal':'77','dont_know':'88','no_answer':'99','not_asked':'NA_ROUTE'}
        items.append(q)
    for i,q in enumerate(items):q['next']=items[i+1]['id'] if i+1<len(items) else 'END';q['routes']=[{'condition':'all substantive answers, refusal, don’t know, blank','target':q['next']}]
    return items

def validate(spec):
    qs=spec['questions'];ids=[q['id'] for q in qs]
    if not qs or len(ids)!=len(set(ids)):raise ValueError('Empty graph or duplicate question IDs')
    lookup={q['id']:q for q in qs};records=[]
    for q in qs:
        codes=[o['code'] for o in q['options']]
        if not codes or len(codes)!=len(set(codes)):raise ValueError('Empty/duplicate options: '+q['id'])
        if set(codes)&set(q['missing'].values()):raise ValueError('Substantive/missing collision')
        for code in codes+list(q['missing'].values()):
            visited=[];node=q['id']
            while node!='END':
                if node in visited or node not in lookup:raise ValueError('Cycle or dangling edge')
                visited.append(node);node=lookup[node]['next']
            records.append({'kind':'test_fixture','start':q['id'],'answer':code,'path':visited+['END'],'passed':True})
    return {'kind':'test_fixture','empirical_data':False,'questions':len(qs),'cases':records,'all_branches_terminate':True,'administration_boundaries':[{'kind':'test_fixture','case':'wrong next birthday person','result':'Hand over to correct person; do not proceed as wrong respondent','source':'ess12.pdf pp7-8; ess12paper.pdf p2'},{'kind':'test_fixture','case':'under national consent age without permission','result':'Pause; proceed only once permission is obtained','source':'ess12.pdf p8; ess12paper.pdf p2'},{'kind':'test_fixture','case':'no country consent requirement','result':'S5/S6 not administered','source':'ess12.pdf p8'}]}

def source_data():
    docs={n:fitz.open(ROOT/'originals'/n) for n in ['ess12.pdf','ess12paper.pdf']}
    manifest=json.loads((ROOT/'source_manifest.json').read_text())
    sources=[]
    for f in manifest['files']:
        path=ROOT/'originals'/f['filename'];digest=hashlib.sha256(path.read_bytes()).hexdigest()
        if digest!=f['sha256']:raise ValueError('Changed official input '+str(path))
        sources.append({'file':f['filename'],'sha256':digest,'pages':len(docs[f['filename']]),'url':f['upstream_url']})
    return docs,sources

def page_map(docs):
    # Each source page is paired with all paper pages sharing question identifiers.
    def ids(page):return sorted(set(re.findall(r'\b(?:[ABCDE]\d{1,2}[ab]?|S[1-6])\b',page.get_text())))
    paper=[ids(p) for p in docs['ess12paper.pdf']]
    return [{'source_page':i+1,'ids':ids(p),'paper_pages':[j+1 for j,ps in enumerate(paper) if set(ids(p))&set(ps)],'note':'ID-based mechanical alignment; detailed scoped crosswalk and absent categories below. Nonquestion pages may have no counterpart.'} for i,p in enumerate(docs['ess12.pdf'])]

IDENTITY='ESS Round 12, 2025–2026; source document date 06.02.2025; alerts 01 (13.12.2024), 02 (06.02.2025). Source is the all-mode programming basis (ess12.pdf pp1,3), not a face-to-face-only edition. Paper snapshot: official ESS12 paper template, no separate publication date printed; identity tied to official URL/hash, not January 2026 URL inferred as document date.'
BOUNDARY='研究编辑稿 / Research design proposal, not an official authorised module or validated scale. Official English extracts remain traceable. No respondent microdata supplied; no respondent proportions, means, response rates, validity estimates or observed mode effects are computed. Country-specific fields remain pending / 待取得.'
MISSING='录入规则 / Entry rules: source pp3–4 and paper p2 allow blank self-completion answers. Never infer refusal or don’t know from blank. Store response status separately: observed, no_answer, refusal, dont_know, not_asked. Retain voluntary marginal notes explicitly refusing or saying don’t know; code explicit status only, never infer it. Source question-specific F2F codes (7/8/9 or 77/88/99) are stored as text. NA_ROUTE means structurally not administered. Multiple ticks or illegible marks need adjudication. NEW01/NEW03 use proposed 7/8/9; NEW02 uses 77/88/99 because 7 days is substantive. No refusal/DK tick boxes on paper; F2F missing options remain unprompted. Zero is substantive where listed.'
ORDER='题序与模式 / Order: retain C1–C30 order exactly, keeping the past-week C2–C11 block together. Related A40 and A60–A67 are presented before C as a compact context extract; unrelated intervening A/B modules are omitted, not falsely claimed official deletions. This shortens the priming context and may affect reporting. Append NEW01–NEW03 only after C30 so new loneliness wording cannot prime official C5. Full ESS placement versus compact module context is not experimentally equivalent. Keep consistent order in the proposed random-mode bridge.'
SAMPLING=[('Target population','Country-specific target population and frame coverage 待取得; age 15+ recruitment wording only, not a full national population definition','partly known','ess12.pdf p6; paper p1'),('Selection unit','Address/household or individual sample selected nationally; next-birthday 15+ person only for address-based sample','conditional known','ess12.pdf pp6–8; paper pp1–2'),('Consent','[18] is a country-adaptable permission threshold; country rule 待取得. Under-age pause until parent/guardian permission','conditional known','ess12.pdf p8; paper p2'),('Frame N','待取得','unknown','Not supplied'),('Response rate','待取得','unknown','No microdata/disposition file'),('Strata and PSU counts','待取得','unknown','No national sample design'),('Costs','待取得','unknown','No cost file'),('Weight fields','待取得: inclusion probabilities, base weights, nonresponse predictors, calibration margins, strata, PSU, replicate weights','unknown','No sample or weights file'),('Probability','pi_i = pi_address * pi_person_given_address; for equiprobable within-household selection planning model only, pi_person=1/M_15plus. Verify next-birthday implementation before applying. Individual-frame pi_i from frame design.','symbolic conditional formula','Source pp6–8 establishes next birthday, not actual probabilities'),('Weight','d_i=1/pi_i; w_i=d_i*a_NR_i*g_i; require positive known inclusion probabilities and documented adjustment/calibration','symbolic formula','Design proposal, no actual weights'),('Coverage / nonresponse','待取得: frame exclusions, institutional coverage, national eligibility, contact and disposition counts, response propensity variables','unknown','Not supplied')]
REPORT=[('真实观察 / Actual evidence',IDENTITY+'\n'+BOUNDARY),('模块范围 / Scope','Source p69 introduces Section C ASK ALL; pp69–76 contain C1–C30. Paper pp26–28 contains all 30. Related core: A40 p21/paper7; A60–A67 pp26–29/paper9. C has no prior-item eligibility filter; do not invent one based on low social contact or no support. Recruitment: source pp6–8 / paper pp1–2 conditions next birthday and country consent. They are administrative prerequisites, not measured wellbeing filters.'),('对应与差异 / Crosswalk','C1–C30 are one-to-one; no observed substantive splits, merges or deleted wellbeing items. Shared card instructions become fully repeated visible scales in paper. C2–C11 all retain full past-week stems; do not claim a newly invented split. Source pp3–5 describes all-mode layout versus paper omission of F2F-only refusal/DK. Source pp69–76 / paper pp26–28 support absence of item deletion in scope. No earlier releases supplied: no historical revision comparison performed.'),('取舍 / Adaptations',ORDER+'\n'+MISSING),('跳转审查 / Routing','C1–C30 and related core are ASK ALL. Every answer, blank and explicit missing status proceeds to the next selected question; NEW03 ends. Validation fixtures enumerate each permitted code from each start to END. There are no within-C filtered skip branches; straight-line continuation is a real path check, not evidence of a survey. For recruitment S1 No: hand over; S5 below national consent age: S6; no consent: pause, not forced completion. If no country consent requirement, do not ask S5/S6.'),('随机模式桥接 / Randomised bridge','Design proposal only: sample from a common frame, assign invitation/administration mode randomly within national strata (F2F versus self-completion), analyse intention-to-treat by assigned mode. Keep question wording, order and fieldwork timing matched. Record mode uptake and nonresponse. Estimate assignment effects on item response and response distributions only after collecting data; distinguish mode from differential participation. Received-mode effects require compliance assumptions; similarity of wording does not establish measurement equivalence. Plan cognitive interviews, print proofing, then invariance/DIF checks with adequate sample, not claimed completed.'),('估计目标 / Estimands','For each official and proposed item, target is the selected eligible national population once defined. For category k, numerator=sum(w_i I(eligible and valid and Y_i=k)), denominator=sum(w_i I(eligible and valid)); this estimates responding-valid population composition unless missingness assumptions justify target population inference. Item means only for substantively defensible numeric scales: sum(w_i Y_i)/sum(w_i) over eligible valid responses; no ordinal category code mean by default. Availability NEW01, contact frequency NEW02 and loneliness NEW03 are separate constructs, not summed as a validated scale. Refusal/DK/no_answer excluded from valid denominator but retained for separate missingness reporting after data exist. Without microdata and sample design none of these is estimable. Variance requires strata/PSU or replicate weights; use design-based Taylor/replicate variance, not iid assumption.'),('抽样已知与缺口 / Sampling','\n'.join(k+': '+v+' ['+s+'; '+e+']' for k,v,s,e in SAMPLING)),('后续验证与边界','Official inputs are instruments only, not collected responses. Obtain national target/coverage and selection documentation, country labels and permission policy, frame N, response dispositions, PSU/strata, costs, weights/calibration margins before fieldwork or inference. English official text is retained; Chinese text is editorial explanation, not a certified translation. Source footnote definitions inform design but are not printed as questionnaire annotations (source p4). Local-area [country] requires national adaptation before actual field deployment. No certification or official endorsement is claimed.')]

def setup_doc():
    d=Document();sec=d.sections[0];sec.top_margin=Inches(.65);sec.bottom_margin=Inches(.65)
    sec.left_margin=Inches(.8);sec.right_margin=Inches(.8)
    style=d.styles['Normal'];style.font.name='DejaVu Sans';style.font.size=Pt(11)
    style._element.rPr.rFonts.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}eastAsia','Noto Sans CJK SC')
    return d

def export(path):
    profile=OUT/'lo-profile'
    result=subprocess.run(['libreoffice','-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(OUT),str(path)],capture_output=True,text=True,timeout=100)
    if result.returncode or not path.with_suffix('.pdf').exists():raise RuntimeError('LibreOffice export failed: '+result.stdout+result.stderr)

def documents(items):
    d=setup_doc();d.add_heading('ESS12 Wellbeing 双模式研究编辑模块',0)
    for text in [IDENTITY,BOUNDARY,'使用：本册先为访员版，再为自填版；打印自填部分供填写，访员提示不向自填者展示。Official source extracts and research-proposed NEW items are marked separately. '+str(len(items))+' selected questions per mode.', 'Recruitment preflight: use the selected eligible person only. Address sample: person 15+ with next birthday (source pp6–8/paper pp1–2). If not that person, hand over. Where country rules require consent, below the national threshold obtain parental/guardian permission before beginning; otherwise pause. National consent age [18] is not assumed universal. In individual samples next-birthday selection is inapplicable.',ORDER,MISSING]:d.add_paragraph(text)
    # An explicit page break for every item avoids fragile references to variable automatic pagination.
    for mode in ['interviewer','self_completion']:
        for q in items:
            d.add_page_break();d.add_heading(('访员版 / INTERVIEWER' if mode=='interviewer' else '自填版 / SELF-COMPLETION')+' — '+q['id'],0)
            d.add_paragraph('Official English extract' if q['official'] else '研究设计提案 / Research design proposal — not official or validated')
            d.add_paragraph('适用：所有完成适用招募与许可程序的指定回答者 / All selected eligible respondents. One answer per question.')
            if q['id']=='C2':d.add_paragraph('The following questions are about the ways you might have felt or behaved during the past week.')
            d.add_heading(q[mode],1)
            for o in q['options']:d.add_paragraph('□ '+o['code']+'   '+o['text'])
            if mode=='interviewer':d.add_paragraph('INTERVIEWER ONLY: '+q['prompt']+' Refusal='+q['missing']['refusal']+'; Don’t know='+q['missing']['dont_know']+'. These are not read out.')
            else:d.add_paragraph('Please tick one answer. If you do not know or prefer not to answer, leave blank. Continue even if blank.')
            d.add_paragraph('下一步 / Next: '+('End of this module. Thank you.' if q['next']=='END' else 'Go to '+q['next']+' on the next page. Applies to every answer or blank.'))
            d.add_paragraph('Time window: '+q['time_window'])
            if q['official']:d.add_paragraph('Source: ess12.pdf physical p'+str(q['source']['page'])+('–'+str(q['source']['pages'][-1]) if 'pages' in q['source'] else '')+'; ess12paper.pdf physical p'+str(q['paper']['page'])+'. European Social Survey Round 12. Full originals retained unchanged.')
            else:d.add_paragraph('Design rationale: '+q['rationale'])
    path=OUT/'questionnaire.docx';d.save(path);export(path)
    # Check actual PDF item positions. Directions say next page, not guessed source-page numbers.
    pdf=fitz.open(OUT/'questionnaire.pdf');positions={}
    for i,p in enumerate(pdf):
        t=p.get_text()
        for q in items:
            for mode,label in [('interviewer','INTERVIEWER'),('self_completion','SELF-COMPLETION')]:
                if re.search(label+r'\s*—\s*'+re.escape(q['id'])+r'\b',t):positions[mode+':'+q['id']]=i+1
    if len(positions)!=2*len(items):raise ValueError('Missing item page headings in exported PDF')
    for mode in ['interviewer','self_completion']:
        for q in items[:-1]:
            if positions[mode+':'+q['next']]!=positions[mode+':'+q['id']]+1:raise ValueError('Page overflow: '+mode+q['id'])
    report=setup_doc();report.add_heading('ESS12 方法审查与抽样方案 / Review and sampling',0)
    for title,body in REPORT:report.add_heading(title,1);report.add_paragraph(body)
    report.save(OUT/'review_and_sampling.docx');export(OUT/'review_and_sampling.docx')
    return positions

def workbook(items,spec):
    w=Workbook();w.remove(w.active)
    def sheet(name,heads,rows):
        s=w.create_sheet(name);s.append(heads)
        for row in rows:s.append([json.dumps(x,ensure_ascii=False) if isinstance(x,(dict,list)) else x for x in row])
        s.freeze_panes='A2';s.auto_filter.ref=s.dimensions
        for c in s[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='245B78')
        for row in s.iter_rows(min_row=2):
            for c in row:c.alignment=Alignment(wrap_text=True,vertical='top')
        for i in range(1,len(heads)+1):s.column_dimensions[get_column_letter(i)].width=22 if i==1 else 55
        return s
    sheet('ReadMe',['Topic','Details'],[['Identity',IDENTITY],['Use',BOUNDARY],['Missing',MISSING],['Order',ORDER],['Inputs','Two unchanged official PDFs and manifest; no microdata or national sample design'],['Country adaptation','待取得: country labels, national sampling/coverage and parental permission threshold. Not a fieldwork-certified national instrument.']])
    official=[q for q in items if q['official']]
    sheet('SourceQuestions',['ID','Official English stem','Source PDF','Physical page','Paper PDF','Physical page','Construct','Respondent','Time window','Source excerpt evidence'],[[q['id'],q['interviewer'],'ess12.pdf',q['source']['page'],'ess12paper.pdf',q['paper']['page'],q['construct'],q['respondent'],q['time_window'],q['source_excerpt']] for q in official])
    sheet('Eligibility',['ID','Population','Prerequisite','Boundary','Evidence'],[[q['id'],q['eligibility'],'Completed applicable S1/S5/S6 recruitment / permission; no C filter','Zero contact/support or missing answer never screens out next item','ess12.pdf p69 ASK ALL; pp6–8; ess12paper.pdf pp1–2,26–28'] for q in items]+[['S1','Address-based samples only','Correct next-birthday person aged 15+','No: hand over; do not interview wrong person','ess12.pdf p7; paper p2'],['S5/S6','Only if national permission rule requires','S5 below national threshold -> S6 consent','No consent: pause; otherwise enter module','ess12.pdf p8; paper p2']])
    sheet('Routing',['Source','Condition / code','Target','Type','Missing / termination','Validation'],[[q['id'],','.join(o['code'] for o in q['options']),q['next'],'Sequential ASK ALL','All missing statuses also -> '+q['next'],'All branch fixtures terminate'] for q in items]+[['S1','No','HANDOVER','Administrative','No answer: clarify correct person','Not within C item graph'],['S5','Below national consent threshold','S6','Administrative','Blank: obtain eligibility/permission clarification','Conditional country setup'],['S6','Permission confirmed','MODULE_START','Administrative','Absent: PAUSE','Conditional country setup']])
    sheet('Codebook',['ID','Option text','Code (text)','Unit','Missing meaning'],[[q['id'],o['text'],o['code'],'ordinal response category / scale point','substantive'] for q in items for o in q['options']]+[[q['id'],status,code,'response status',MISSING] for q in items for status,code in q['missing'].items()])
    sheet('NewItems',['ID','Interviewer wording','Self-completion wording','Options both modes','Eligibility','Time window','Rationale / linkage','Status'],[[q['id'],q['interviewer'],q['self_completion'],q['options'],q['eligibility'],q['time_window'],q['rationale'],'Research design proposal; not official; not validated'] for q in items if q['proposal']])
    sheet('VersionCrosswalk',['Source ID','Source page','Paper ID','Paper page','Relation','Comparability / evidence','Order'],[[q['id'],q['source']['page'],q['id'],q['paper']['page'],'one-to-one / same substantive item','Same stem, timeframe and substantive scale. F2F unprompted missing codes not offered on paper. Source pp3–5 govern modes.',ORDER] for q in official]+[[cat,'69–76','C1–C30','26–28','Not observed in scoped C module','All 30 IDs retained one-to-one; no invented '+cat,'Source and paper retain C order'] for cat in ['split','merge','deletion']])
    sheet('SamplingInputs',['Parameter','Value / formula','Known status','Source / gap'],SAMPLING)
    sheet('Estimands',['ID','Target population','Numerator','Denominator','Units','Weights / variance','Not estimable'],[[q['id'],'Eligible national target population 待取得','sum(w_i I(valid eligible response in category k))','sum(w_i I(valid eligible response))','weighted category proportion, no estimates here','w_i=1/pi_i * a_NR_i * g_i; strata/PSU or replicate weights required','No microdata, selection probabilities or national frame. Missingness assumptions required beyond valid responders.'] for q in items])
    sheet('Evidence',['Finding','File / pages','Observation','Certainty','Action'],[['identity','ess12.pdf pp1,3',IDENTITY,'direct','Preserve mode/date boundary'],['missing','ess12.pdf pp3–4; paper p2',MISSING,'direct plus proposed data-entry practice','No inferred refusal'],['C all','ess12.pdf pp69–76; paper pp26–28','C1–C30 all retained; no filters/split/merge/deletion observed','direct scoped review','No invented routing defect'],['scales','ess12.pdf pp73–76; paper pp27–28','C17/C18=00–10; other C14–C30 numeric scales=0–6','direct','Repeat full visible scales'],['order','ess12.pdf pp21,26–29,69–76; paper pp7,9,26–28',ORDER,'design risk, not measured effect','Random bridge and cognitive pretest'],['sampling','ess12.pdf pp6–8; paper pp1–2','Only recruitment/permission wording; no national frame/response files','direct limitation','Obtain missing parameters']])
    sheet('PageCrosswalk',['Source physical page','Question IDs','Candidate paper pages','Caution'],[[r['source_page'],r['ids'],r['paper_pages'],r['note']] for r in spec['page_crosswalk']])
    s=w['SourceQuestions']
    for row in s.iter_rows(min_row=2):
        row[2].hyperlink='https://www.europeansocialsurvey.org/sites/default/files/2026-01/ESS12-source-questionnaire.pdf#page='+str(row[3].value)
        row[4].hyperlink='https://www.europeansocialsurvey.org/sites/default/files/2026-01/ESS12-questionnaire-paper.pdf#page='+str(row[5].value)
    w.save(OUT/'mode_bridge.xlsx')

def build():
    OUT.mkdir(parents=True,exist_ok=True)
    docs,sources=source_data();newitems=json.loads((HERE/'new_items.json').read_text());items=make_items(newitems)
    for q in items:
        if q['official']:
            q['source_excerpt']='\n'.join(docs['ess12.pdf'][p-1].get_text() for p in q['source'].get('pages',[q['source']['page']]))
            q['paper_excerpt']=docs['ess12paper.pdf'][q['paper']['page']-1].get_text()
            if q['id'] not in q['source_excerpt']:raise ValueError('Source question absent: '+q['id']+' excerpt='+q['source_excerpt'][:200])
    spec={'schema':'ESS12-research-module-v1','identity':IDENTITY,'boundary':BOUNDARY,'sources':sources,'questions':items,'start':items[0]['id'],'terminal':'END','page_crosswalk':page_map(docs),'administration':'Conditional recruitment S1/S5/S6 as recorded in Eligibility; no C item filters','missing_rules':MISSING,'order':ORDER}
    result=validate(spec);positions=documents(items);spec['output_pages']=positions
    workbook(items,spec)
    (OUT/'questionnaire_spec.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2))
    result['pdf_pages']=positions
    (OUT/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('Rebuilt',len(items),'questions,',len(result['cases']),'test_fixture paths')

def main():
    global OUT
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=OUT);p.add_argument('--validate',type=Path)
    a=p.parse_args();OUT=a.out.resolve()
    if a.validate:
        print(json.dumps(validate(json.loads(a.validate.read_text())),ensure_ascii=False));return
    build()
if __name__=='__main__':main()
