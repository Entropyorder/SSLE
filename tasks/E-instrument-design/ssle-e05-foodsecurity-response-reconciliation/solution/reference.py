#!/usr/bin/python3
"""Rebuild the food-security research editing package from immutable attachments."""
import argparse, hashlib, json, os, re, subprocess, tempfile
from pathlib import Path
import pandas as pd
from lxml import html
from docx import Document
from docx.shared import Inches, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
import fitz

ROOT=Path('/app/materials/material')
OUT=Path('/app/out')
ADULT=['FSQ032A','FSQ032B','FSQ032C','FSQ041','FSQ052','FSQ061','FSQ071','FSQ081','FSQ092','FSQ102']
CHILD=['FSQ032D','FSQ032E','FSQ032F','FSQ111','FSQ121','FSQ132','FSQ141','FSQ146']
CORE=ADULT+CHILD+['FSQ151']
BASE_NOTE='研究编辑稿 / research proposal, not an official Chinese translation. Original core: NHANES 2017–2018; released data: 2017–March 2020 combined pre-pandemic. No new survey or cognitive interviews were conducted.'
VERSION='P_FSQ Component Description and Analytic Notes: 2019–March 2020 stopped after 18 of 30 locations; combined with 2017–2018 using special weights. The attached paper is the 2017–2018 instrument (headed NHANES 2017). The 2019–2020 questionnaire is linked but not attached: full text equivalence is unverified. No historical revision comparison is claimed. Core item responses FSD032a–f through FSD146 are NOT released in this XPT; FSDHH/FSDAD are derived categories, not individual item answers.'
UNIT='Household food security information is repeated on individual SEQN records. These are persons, not independent households. No household ID/roster is provided: do not deduplicate equal answers or treat persons as independent household sampling units. The target for any properly weighted household-indicator analysis here would be persons living in households with that status, not a proportion of independent households.'
MODE='Family questionnaire: an adult family member, preferably head of family, answers for the entire family. Household means all persons in a dwelling, including unrelated residents. Home interviewer-administered CAPI; use hand card FSQ1. Do not infer the family respondent from participant age. Individual questionnaires normally use an adult proxy under 16 or when unable to respond; this is not the family-questionnaire eligibility rule. DEMO FIALANG/FIAPROXY/FIAINTRP describe family language/proxy/interpreter. nhdoc_P_FSQ.html Analytic Notes; nhdoc_P_DEMO.html Interview Setting and Mode.'
WEIGHTS='All reported counts are unweighted public-sample descriptions, not national prevalence. No weighted estimates are produced. For household-interview variables, WTINTPRP is the combined-release interview weight; when merged with MEC outcomes use WTMECPRP or the most restrictive appropriate component weight. Never use combined weights for a stand-alone 2019–March 2020 estimate. Use SDMVSTRA and SDMVPSU with Taylor linearization (or a justified survey variance method), including subpopulation design handling. Do not treat rows as an SRS. Household measures on personal records have a person-population interpretation, not a household probability interpretation.'
UNKNOWN='待取得 / unknown: complete sampling-frame N, full frame stratum and PSU counts, frame-stage selection probabilities, study-specific response rates, costs, and household inclusion weights/IDs. Masked variance pseudo-strata/PSU in DEMO are observable design fields, not the full sampling frame. Do not substitute zero for unknown or invent national/country parameters.'

STEMS={
'FSQ032A':(1,'{I/We} worried whether {my/our} food would run out before {I/we} got money to buy more.'),
'FSQ032B':(1,'The food that {I/we} bought just didn’t last, and {I/we} didn’t have enough money to get more food.'),
'FSQ032C':(1,'{I/We} couldn’t afford to eat balanced meals.'),
'FSQ041':(2,'In the last 12 months, did {you/you or other adults in your household} ever cut the size of your meals or skip meals because there wasn’t enough money for food?'),
'FSQ052':(2,'How often did this happen? [Meal cutting or skipping in FSQ041]'),
'FSQ061':(2,'In the last 12 months, did you ever eat less than you felt you should because there wasn’t enough money for food?'),
'FSQ071':(2,'In the last 12 months, were you ever hungry but didn’t eat because there wasn’t enough money for food?'),
'FSQ081':(2,'In the last 12 months, did you lose weight because there wasn’t enough money for food?'),
'FSQ092':(3,'In the last 12 months, did {you/you or other adults in your household} ever not eat for a whole day because there wasn’t enough money for food?'),
'FSQ102':(3,'How often did this happen? [Whole day without eating in FSQ092]'),
'FSQ032D':(4,'{I/We} relied on only a few kinds of low-cost foods to feed {CHILD’S NAME/the children} because there wasn’t enough money for food.'),
'FSQ032E':(4,'{I/We} couldn’t feed {CHILD’S NAME/the children} a balanced meal, because there wasn’t enough money for food.'),
'FSQ032F':(4,'{CHILD’S NAME was/The children were} not eating enough because there wasn’t enough money for food.'),
'FSQ111':(4,'In the last 12 months, did you ever cut the size of {CHILD’S NAME/any of the children’s} meals because there wasn’t enough money for food?'),
'FSQ121':(4,'In the last 12 months, did {CHILD’S NAME/any of the children} ever skip meals because there wasn’t enough money for food?'),
'FSQ132':(4,'How often did this happen? [Child meal skipping in FSQ121]'),
'FSQ141':(5,'In the last 12 months, {was CHILD’S NAME/were any of the children} ever hungry, but there wasn’t enough money for food?'),
'FSQ146':(5,'In the last 12 months, did {CHILD’S NAME/any of the children} ever not eat for a whole day because there wasn’t enough money for food?'),
'FSQ151':(5,'In the last 12 months, did {you/you or any member of your household} ever get emergency food from a church, a food pantry, or a food bank, or eat in a soup kitchen?')}

def codes(q):
    if q.startswith('FSQ032'): return {'1':'Often true','2':'Sometimes true','3':'Never true','7':'Refused','9':"Don’t know"}
    if q in ('FSQ052','FSQ102','FSQ132'): return {'1':'Almost every month','2':'Some months but not every month','3':'Only 1 or 2 months','7':'Refused','9':"Don’t know"}
    return {'1':'Yes','2':'No','7':'Refused','9':"Don’t know"}

def eligibility(q):
    if q in ('FSQ032A','FSQ032B','FSQ032C','FSQ151'): return 'All household family interviews'
    if q in ('FSQ041','FSQ061','FSQ071','FSQ081'): return 'BOX1: any A/B/C = 1 or 2 (PDF p1)'
    if q=='FSQ052': return 'FSQ041 = 1 (PDF p2)'
    if q=='FSQ092': return 'BOX2: any FSQ041/061/071/081 = 1 (PDF p2)'
    if q=='FSQ102': return 'FSQ092 = 1 (PDF p3)'
    if q in ('FSQ032D','FSQ032E','FSQ032F'): return 'BOX3: household has at least one child <=17, including age range that includes or is below the range containing 17 (PDF p3)'
    if q=='FSQ132': return 'Household child <=17; BOX4 passes; FSQ121 = 1 (PDF p4)'
    return 'Household child <=17; BOX4: any D/E/F = 1 or 2 (PDF p4)'

def routing(q):
    rules={
'FSQ032C':'If any A/B/C =1 or 2 -> FSQ041; otherwise -> BOX3 (child gate)',
'FSQ041':'1 -> FSQ052; 2/7/9 -> FSQ061',
'FSQ081':'If any 041/061/071/081 =1 -> FSQ092; otherwise -> BOX3',
'FSQ092':'1 -> FSQ102; 2/7/9 -> BOX3',
'FSQ102':'All -> BOX3: child <=17 -> FSQ032D; otherwise -> FSQ151',
'FSQ032F':'Any D/E/F =1 or 2 -> FSQ111; otherwise -> FSQ151',
'FSQ121':'1 -> FSQ132; 2/7/9 -> FSQ141',
'FSQ146':'All -> FSQ151',
'FSQ151':'End of retained food-security core -> NEW01; original benefits modules pp5–21 remain in supplied original, not re-administered here'}
    if q in rules:return rules[q]
    return 'All allowed answers -> '+CORE[CORE.index(q)+1]

def new_items():
    return [
{'id':'NEW01','stem':'过去30天，您家是否因通常购买食物的商店、市场或交通渠道中断，而无法在需要时取得食物？ / During the past 30 days, was your household unable to obtain food when needed because your usual stores, markets or transport channels were disrupted?', 'codes':{'1':'是 Yes','2':'否 No','7':'拒答 Refused','9':'不知道 Don’t know'},'rationale':'Separates access-channel disruption from financial food insecurity; no change to official score.'},
{'id':'NEW02','stem':'过去30天，您家最主要使用了哪一种替代方式取得食物？请只选最主要的一种。 / In the past 30 days, what was your household’s main alternative way to obtain food? Select one main method.', 'codes':{'0':'未使用替代方式 None','1':'其他实体店或市场 Other in-person store/market','2':'网络下单自取 Online order and pickup','3':'配送到家 Home delivery','4':'亲友代购 Friends/relatives','5':'食物救助 Food assistance','6':'其他 Other','77':'拒答 Refused','99':'不知道 Don’t know'},'rationale':'Ask all, including no reported disruption: avoids assuming substitutions only occur during disruption.'},
{'id':'NEW03','stem':'过去30天，如果您家需要将食物配送到家，通常能否获得可负担且送达您住址的服务？ / In the past 30 days, if your household needed home food delivery, was an affordable service reaching your address generally available?', 'codes':{'1':'能够 Available and affordable','2':'有服务但费用难以负担 Available but unaffordable','3':'没有服务到达住址 No service reaches address','4':'未需要或未尝试，不清楚可及性 Not needed/tried; availability unassessed','7':'拒答 Refused','9':'不知道 Don’t know'},'rationale':'Distinguishes coverage and cost, and preserves unassessed accessibility rather than equating nonuse with no service.'}]

def make_spec():
    items=[]
    for q in CORE:
        p,s=STEMS[q]
        items.append({'id':q,'origin':'official excerpt / exact summary','stem':s,'codes':codes(q),'source':'nhq_food.pdf','page':p,'recall':'last 12 months','respondent':'adult family respondent','eligibility':eligibility(q),'routing':routing(q),'construct':'child food security' if q in CHILD else 'emergency food' if q=='FSQ151' else 'adult food security'})
    for i,n in enumerate(new_items()):
        n.update(origin='research design proposal; not official; no observed responses',page=None,source='Research design proposal',recall='past 30 days',respondent='adult family respondent',eligibility='All household family interviews after official core',routing='All codes -> '+(['NEW02','NEW03','END'][i]),construct='food access channels, separate from severity')
        items.append(n)
    return {'scope':'2017–2018 paper vs 2017–March 2020 combined data','items':items,'child_gate':'youngest household child age <=17; must use household roster, not RIDAGEYR','new_items_separate':True,'version_note':VERSION}

def path_for(case):
    if not isinstance(case,dict) or type(case.get('child_age')) not in (int,type(None)):raise ValueError('child_age must be integer or null')
    age=case['child_age']
    if age is not None and not 0<=age<=120:raise ValueError('invalid child_age')
    ans=case.get('answers',{})
    if not isinstance(ans,dict):raise ValueError('answers must be an object')
    for q,v in ans.items():
        if q not in CORE or type(v) is not int or str(v) not in codes(q):raise ValueError('invalid answer '+q)
    a=lambda q:ans.get(q,3 if q.startswith('FSQ032') else 2)
    path=['FSQ032A','FSQ032B','FSQ032C']
    if any(a(q) in (1,2) for q in path):
        path.append('FSQ041')
        if a('FSQ041')==1:path.append('FSQ052')
        path+=['FSQ061','FSQ071','FSQ081']
        if any(a(q)==1 for q in ('FSQ041','FSQ061','FSQ071','FSQ081')):
            path.append('FSQ092')
            if a('FSQ092')==1:path.append('FSQ102')
    if age is not None and age<=17:
        path+=['FSQ032D','FSQ032E','FSQ032F']
        if any(a(q) in (1,2) for q in ('FSQ032D','FSQ032E','FSQ032F')):
            path+=['FSQ111','FSQ121']
            if a('FSQ121')==1:path.append('FSQ132')
            path+=['FSQ141','FSQ146']
    return path+['FSQ151','NEW01','NEW02','NEW03']

def metadata(original):
    tree=html.parse(str(original/'nhdoc_P_FSQ.html'))
    result={}
    for h in tree.xpath('//h3[@class="vartitle"]'):
        var=h.get('id'); box=h.getparent(); dd=box.xpath('./dl/dd'); opts=[]
        for row in box.xpath('./table/tbody/tr'):
            v=[' '.join(t.itertext()).strip() for t in row.xpath('./td')]
            if len(v)>=2:opts.append((v[0],v[1]))
        result[var]={'label':h.text_content(),'text':' '.join(dd[2].itertext()).strip() if len(dd)>2 else h.text_content(),'target':' '.join(dd[-1].itertext()).strip() if dd else '', 'options':opts}
    return result

def set_font(doc):
    style=doc.styles['Normal'];style.font.name='Noto Sans CJK SC';style.font.size=Pt(10)
    style.element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
    for section in doc.sections:
        section.top_margin=Inches(.65); section.bottom_margin=Inches(.65)
        section.left_margin=Inches(.7); section.right_margin=Inches(.7)

def paragraph(doc,text):doc.add_paragraph(str(text))

def pdf_export(path,out):
    with tempfile.TemporaryDirectory(prefix='h15-lo-') as profile:
        cmd=['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf','--outdir',str(out),str(path)]
        r=subprocess.run(cmd,text=True,capture_output=True,timeout=100)
        if r.returncode or not path.with_suffix('.pdf').exists():raise RuntimeError(str(cmd)+' '+str(r.returncode)+' '+r.stdout[-1500:]+r.stderr[-1500:])

def build():
    OUT.mkdir(parents=True,exist_ok=True)
    original=ROOT/'originals';manifest=json.loads((ROOT/'source_manifest.json').read_text())
    hashes={}
    for f in manifest['files']:
        p=original/f['filename'];digest=hashlib.sha256(p.read_bytes()).hexdigest()
        if digest!=f['sha256']:raise ValueError('Changed original '+p.name)
        hashes[p.name]=digest
    fsq=pd.read_sas(original/'nh_P_FSQ.xpt',format='xport');demo=pd.read_sas(original/'nh_P_DEMO.xpt',format='xport')
    if not fsq.SEQN.is_unique or not demo.SEQN.is_unique:raise ValueError('duplicate SEQN')
    joined=demo.merge(fsq,on='SEQN',how='outer',validate='one_to_one',indicator=True)
    joined.to_csv(OUT/'linked_records.csv',index=False)
    meta=metadata(original);spec=make_spec();(OUT/'questionnaire_spec.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2))
    freq=[];missing=[];ranges=[]
    for var in fsq.columns:
        if var=='SEQN':continue
        m=meta[var];options=dict(m['options']);valid=int(fsq[var].notna().sum())
        # Published target is a person-level release universe, not proof of branch eligibility.
        if 'ZW' in var or var=='FSD652CW': eligible=(joined.RIAGENDR==2)&(joined.RIDAGEYR>=20);basis='female >=20 public-release universe; pregnancy/postpartum route partly unobserved'
        elif var in ('FSQ653','FSD660ZC','FSD675','FSD670ZC','FSQ690','FSQ695'):eligible=joined.RIDAGEYR<=5;basis='age 0–5 public-release universe; later branches conditional'
        elif var=='FSD680':eligible=(joined.RIDAGEYR>=1)&(joined.RIDAGEYR<=5);basis='age 1–5 public-release universe; branch eligibility partly unobserved'
        else:eligible=pd.Series(True,index=joined.index);basis='all released persons; household respondent/roster and branch eligibility not fully released'
        den=int(eligible.sum());struct=int((joined[var].isna()&~eligible).sum());null=int(fsq[var].isna().sum())
        missing.append([var,null,struct,null-struct,basis,'Outside released target supported by dictionary; remaining unknown, including eligibility, nonresponse and editing','nhdoc_P_FSQ.html#'+var])
        counts=fsq[var].value_counts(dropna=False)
        for code,n in counts.items():
            c='.' if pd.isna(code) else str(int(code)) if float(code).is_integer() else str(float(code))
            desc=options.get(c,'numeric range; see dictionary')
            freq.append([var,c,int(n),den,valid,'unweighted public-sample description',basis,desc])
        seen=set(str(int(x)) if float(x).is_integer() else str(float(x)) for x in fsq[var].dropna().unique())
        def allowed(x):
            if x in options:return True
            for k in options:
                nums=re.findall(r'[-+]?\d+(?:\.\d+)?',k)
                if 'to' in k.lower() and len(nums)==2 and float(nums[0])<=float(x)<=float(nums[1]):return True
            return False
        ranges.append([var,', '.join(sorted(seen)),json.dumps(options,ensure_ascii=False),', '.join(sorted(x for x in seen if not allowed(x))) or 'none','Release dictionary allowed range; raw core item ranges separately in Codebook'])
    join_counts=joined['_merge'].value_counts().to_dict()
    findings=[['E01','nh_P_FSQ.xpt','SEQN',len(fsq),'Unique personal records; not independent households','certain','Retain personal identifier; no household prevalence claim'],['E02','nh_P_FSQ.xpt','FSD151=1',int((fsq.FSD151==1).sum()),'People whose household received emergency food; unweighted sample n','certain','Do not interpret as independent household count'],['E03','nh_P_FSQ.xpt','FSDHH missing',int(fsq.FSDHH.isna().sum()),'Missing derived category; raw 18 items not released','certain count; cause unknown','Do not infer a specific skip reason'],['E04','nh_P_DEMO.xpt + nh_P_FSQ.xpt','SEQN join matched',int(join_counts.get('both',0)),'One-to-one outer join; left_only='+str(join_counts.get('left_only',0))+'; right_only='+str(join_counts.get('right_only',0)),'certain','Keep merge indicator'],['E05','nhq_food.pdf','PDF p3–4 BOX3/BOX4','not an empirical response count','Child roster <=17 required; household roster absent in XPT','documented','Cannot infer household children from participant age']]
    analysis={'source_hashes':hashes,'fsq_rows':len(fsq),'demo_rows':len(demo),'join':{k:int(v) for k,v in join_counts.items()},'frequency_columns':['variable','code','n','eligible_release_universe_n','observed_n','measure','denominator_basis','description'],'frequencies':freq,'missingness':missing,'range_audit':ranges,'evidence':findings,'unreleased_core_items':[q for q in CORE if q!='FSQ151'],'weighted':False}
    (OUT/'analysis.json').write_text(json.dumps(analysis,ensure_ascii=False,indent=2))
    cases=[{'label':'test_fixture','name':'no_children_never','child_age':None,'answers':{}},{'label':'test_fixture','name':'child17','child_age':17,'answers':{}},{'label':'test_fixture','name':'age18_excluded','child_age':18,'answers':{}},{'label':'test_fixture','name':'affirmative_followups','child_age':0,'answers':{'FSQ032A':1,'FSQ041':1,'FSQ092':1,'FSQ032D':2,'FSQ121':1}},{'label':'test_fixture','name':'refused_unknown','child_age':17,'answers':{'FSQ032A':7,'FSQ032B':9,'FSQ032C':7,'FSQ032D':9,'FSQ032E':7,'FSQ032F':9}}]
    for c in cases:c['path']=path_for(c);c['valid']=len(set(c['path']))==len(c['path']) and all(q in CORE+['NEW01','NEW02','NEW03'] for q in c['path'])
    (OUT/'validation.json').write_text(json.dumps({'fixtures':cases,'empirical_data_separate':True,'checks':'Executed graph walker; no loops or unknown nodes; all terminate after NEW03'},ensure_ascii=False,indent=2))
    doc=Document();set_font(doc);doc.add_heading('食物安全与获取渠道访问稿',0);paragraph(doc,BASE_NOTE);paragraph(doc,VERSION);paragraph(doc,MODE)
    paragraph(doc,'访问引导 / Introduction: The next questions concern food in your household. Participation is voluntary; accept refusal or don’t know without forcing an answer. Do not read special response codes aloud. Use the entire household roster, including nonparticipants. For one resident use I/my/you; otherwise we/our/your household. Balanced meals are meals containing the types of food you consider healthy (starch, fruit/vegetable, protein).')
    paragraph(doc,'FSQ032 A–C and D–F preamble: I am going to read several statements about your household’s (or children’s) food situation. Was each often, sometimes or never true in the last 12 months, since the current month last year? Use hand card FSQ1. Child gate at BOX3: at least one household child <=17 (or official qualifying age range); if none skip all child items to FSQ151. One child: insert name; multiple: children under 18.')
    paragraph(doc,'Read the printed route after every question. At BOX1/BOX2 go to BOX3 even if adults screen negative; children are screened independently. Missing unrecorded answers are not permitted to silently select a branch: resolve or mark unavailable. The test walker defaults unspecified fixture answers only for testing.')
    for q in spec['items']:
        doc.add_heading(q['id']+' — '+q['construct'],2);paragraph(doc,q['origin']);paragraph(doc,q['stem']);paragraph(doc,'Time window: '+q['recall']);paragraph(doc,'Eligibility: '+q['eligibility']);paragraph(doc,'Options: '+'; '.join(k+' = '+v for k,v in q['codes'].items()));paragraph(doc,'Route: '+q['routing']);paragraph(doc,'Source: '+q['source']+(' PDF p'+str(q['page']) if q['page'] else '; NEW items have no historical answers'))
        if q['id']=='FSQ151':paragraph(doc,'Emergency food excludes food at a senior center for social reasons or shelter following a disaster (p5). End retained original core. New 30-day access module below does not enter FSDHH or FSDAD scoring.')
        if 'rationale' in q:paragraph(doc,q['rationale'])
    doc.save(OUT/'questionnaire.docx');pdf_export(OUT/'questionnaire.docx',OUT)
    wb=Workbook();wb.remove(wb.active)
    def sheet(name,header,rows):
        ws=wb.create_sheet(name);ws.append(header)
        for row in rows:ws.append([json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for v in row])
        ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
        for c in ws[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='244A64')
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width=22 if len(col)<2 else min(70,max(18,max(len(str(c.value or '')) for c in col[:30])//2))
            for c in col:c.alignment=Alignment(vertical='top',wrap_text=True)
            for c in col:
                value=str(c.value or '')
                match=re.search(r'(nh[\w_]+\.(?:pdf|html))',value)
                if match and (original/match.group(1)).exists():
                    c.hyperlink=(original/match.group(1)).as_uri();c.font=Font(color='0563C1',underline='single')
        for i in range(2,ws.max_row+1):ws.row_dimensions[i].height=65
        return ws
    sheet('ReadMe',['Topic','Content'],[['Scope',BASE_NOTE],['Version',VERSION],['Unit',UNIT],['Administration',MODE],['Statistics',WEIGHTS],['Unknown',UNKNOWN],['Inputs','Eight unmodified originals; source_manifest.json lists URLs and SHA256; run.sh recomputes all outputs'],['Use','Filter each table; code strings preserve special codes. ObservedFrequencies n is recomputed from XPT, eligible_release_universe_n is not an inferred complete interview branch denominator. Unreleased core has no invented frequencies.']])
    sheet('SourceQuestions',['id','official text / precise summary','PDF','page','construct','respondent','recall'],[[q['id'],q['stem'],q['source'],q['page'],q['construct'],q['respondent'],q['recall']] for q in spec['items'] if q['id'] in CORE])
    sheet('Eligibility',['id','universe and condition','boundary','source'],[[q['id'],q['eligibility'],'17 included, 18 excluded for household child gate; refusal/don’t know not affirmative','nhq_food.pdf p'+str(q['page'])] for q in spec['items'] if q['id'] in CORE])
    sheet('Routing',['source','condition / target / skip type','refusal and terminal branches','validation'],[[q['id'],q['routing'],'7/9 do not open affirmative gates; NEW02 uses 77/99; NEW03 -> END','validation.json test_fixture paths; executable check_graph.py'] for q in spec['items']])
    code_rows=[[q['id'],k,v,'category', '7/9 or 77/99 are explicit responses, not blank','nhq_food.pdf p'+str(q['page']) if q['page'] else 'proposal'] for q in spec['items'] for k,v in q['codes'].items()]
    for var,m in meta.items():
        for k,v in m['options']:code_rows.append([var,k,v,'released category or numeric range','Per-variable published dictionary','nhdoc_P_FSQ.html#'+var])
    sheet('Codebook',['id','code','option','unit','missing interpretation','source'],code_rows)
    sheet('NewItems',['id','stem','options','universe','recall','rationale','connection','status'],[[q['id'],q['stem'],q['codes'],q['eligibility'],q['recall'],q['rationale'],'After FSQ151; all codes continue sequentially; do not score with official scale',q['origin']] for q in spec['items'] if q['id'].startswith('NEW')])
    cross=[]
    for q in spec['items']:
        if q['id'] not in CORE:continue
        released='FSD151' if q['id']=='FSQ151' else 'Not individually released; contributes to FSDHH/FSDAD' if q['id'] in ADULT else 'Not individually released; contributes to FSDHH'
        cross.append([q['id'],'2017–2018 paper English',released,'2017–March 2020 combined data; 2019–2020 text not attached, unverified equivalence','Home CAPI / hand card FSQ1; Chinese explanations are editorial','nhq_food.pdf p'+str(q['page'])+'; nhdoc_P_FSQ.html Processing and Analytic Notes','FSQ121 paper / FSD122 derivation nomenclature' if q['id']=='FSQ121' else 'Paper core retained without score change'])
    sheet('VersionCrosswalk',['paper id','version / language','released variable','comparability / limits','mode','evidence','note'],cross)
    sampling=[['Target population','US civilian noninstitutionalized population; combined pre-pandemic sample','known','nh_weight_tutorial.html; nhdoc_P_DEMO.html'],['Selection','Complex multistage probability design, not SRS; masked design variables available','known design class; stage probabilities unavailable','nh_variance_tutorial.html'],['Weights','WTINTPRP; WTMECPRP','known fields','nhdoc_P_DEMO.html weight codebook; P_FSQ Analytic Notes'],['Variance','SDMVSTRA; SDMVPSU','known masked fields','nhdoc_P_DEMO.html codebook'],['Visible design levels',str(joined.SDMVSTRA.nunique())+' masked strata; '+str(joined[['SDMVSTRA','SDMVPSU']].drop_duplicates().shape[0])+' masked stratum/PSU pairs','computed from DEMO, not full frame counts','nh_P_DEMO.xpt'],['Frame N','待取得','unknown','not supplied full frame'],['Response rate','待取得','unknown for this planning study','no fieldwork performed'],['Full frame stratum/PSU totals','待取得','unknown','masked fields not frame totals'],['Costs and household inclusion weights','待取得','unknown','no independent household ID/weights'],['Probability','pi_i = product of conditional stage selection probabilities','symbolic, not actual fitted probability','multistage probability definition'],['Weight','w_i = (1/pi_i) * nonresponse adjustment * calibration','symbolic; use released weights for actual NHANES analysis','nh_weight_tutorial.html'],['Planning sample size','n0=z^2*p*(1-p)/e^2; n_FPC=n0/(1+(n0-1)/N); inflate for DEFF and anticipated response rate','symbolic planning only; inputs unknown','not actual NHANES parameters']]
    sheet('SamplingInputs',['parameter','value or formula','status','source'],sampling)
    estimands=[['Food security category','Persons living in households with status k','sum w_i I(FSDHH=k)','sum w_i for eligible persons with valid category','WTINTPRP; Taylor SDMVSTRA/SDMVPSU','Not independent household prevalence; missing not imputed'],['Emergency food','Persons living in households receiving emergency food','sum w_i I(FSD151=1)','sum w_i I(FSD151 in {1,2})','WTINTPRP for interview; not computed here','7/9 excluded from valid yes/no denominator, disclosed separately'],['Child food security','Households with children <=17 / persons living there','affirmative item count conditional on roster gate','households/persons meeting documented gate','raw items and household roster absent','Cannot estimate item-level child prevalence from this release'],['New access measures','Future households in approved study frame','future response indicator, NOT observed','future eligible respondents; define frame before estimation','new household probability weights required','No responses: no prevalence/reliability/validity result possible']]
    sheet('Estimands',['indicator','target','numerator','denominator','weight / variance','cannot estimate / caveat'],estimands)
    sheet('Evidence',['finding','file','variable / page','actual n','observation','certainty','recommendation'],findings)
    sheet('ObservedFrequencies',analysis['frequency_columns'],freq)
    sheet('MissingnessAudit',['variable','missing n','outside released eligibility n','unknown cause n','eligibility basis','interpretation','source'],missing)
    sheet('RangeAudit',['variable','observed codes','allowed released codes / labels','out-of-range codes','comparison scope'],ranges)
    wb.save(OUT/'food_security_item_audit.xlsx')
    report=Document();set_font(report);report.add_heading('Food security: review and sampling / 方法审查',0)
    for heading,text in [('Scope and version',BASE_NOTE+' '+VERSION),('Analysis units and respondents',UNIT+' '+MODE),('Empirical method', 'Read both immutable XPT files with pandas.read_sas(format=xport), check unique SEQN, one-to-one outer join on SEQN. linked_records.csv retains SEQN and original names. No household independence assumption. All marginal codes including blanks counted; see workbook and analysis.json. '+WEIGHTS),('Missingness and limits','The 18 severity answers and household roster are not released, so their screen/child skip paths cannot be empirically reconstructed. Do not call all blanks structural skips. For published child/women WIC fields, age/sex public-release exclusions are identified separately; remaining missing reasons remain unknown. Females 12–19 have WIC data suppressed for disclosure (P_FSQ Analytic Notes); pregnancy/postpartum eligibility also matters. Released edits and derived variables need not reproduce paper routing exactly. Paper pp3–4 supports child <=17 and BOX4 screen; participant RIDAGEYR does not prove whether an adult’s household has children.'),('Real findings','\n'.join(str(x) for x in findings)),('Range and code review','Every released variable is compared to its own P_FSQ codebook in RangeAudit. FSDHH/FSDAD 1–4 are derived categories, never 7/9 refusal codes. FSD151 uses 1 yes, 2 no, 7 refused, 9 don’t know. Numeric WIC variables may use 77/99 or 777/999: preserve variable-specific meaning; blank is not no. Core official options appear separately in Codebook. No unobserved core-item frequencies are invented.'),('Sampling inputs',UNKNOWN+'\n'+'\n'.join(str(x) for x in sampling)),('Estimands and variance','\n'.join(str(x) for x in estimands)+'\n'+WEIGHTS),('Proposed modifications','Retain the official 12-month severity core; add only NEW01–NEW03 after FSQ151, with a separately labelled 30-day access window. No new score, historical responses or psychometric claims. NEW02 is asked regardless of NEW01; NEW03 distinguishes nonuse from unavailable delivery. Benefits modules remain in the official input and released data audit, not re-administered in this focused core.'),('Evidence and future validation','nhq_food.pdf pp1–5 supports core wording, hand card, BOX1–4 routing and emergency-food definition. P_FSQ Processing describes category thresholds and child fallback to adult specification where no valid child response; we retain released FSDHH/FSDAD rather than reverse-engineer missing raw answers. Interviewer manual is read in full; relevant page excerpts are appended below. Future work: obtain 2019–2020 questionnaire, household roster and frame parameters; conduct bilingual cognitive interviews and pilot access items before assessing reliability/validity. None has been conducted. Unknown and absence of evidence are retained, not filled with invented findings.')]:
        report.add_heading(heading,1);paragraph(report,text)
    report.add_heading('Estimand definitions: target population, numerator, denominator and sampling unit',1)
    for indicator,target,numerator,denominator,design,limit in estimands:
        report.add_heading(indicator,2)
        paragraph(report,'Target population: '+target+'; numerator: '+numerator+'; denominator: '+denominator+'. Sampling unit: the released observation is a sampled person; the underlying design is multistage, not independent households. Design/variance requirement: '+design+'. Limitation: '+limit)
    manual=fitz.open(original/'nh_interviewer.pdf');excerpts=[]
    for i,page in enumerate(manual):
        text=page.get_text();low=text.lower()
        if ('family respondent' in low or 'food security' in low) and len(excerpts)<8:
            excerpts.append({'file':'nh_interviewer.pdf','pdf_page':i+1,'text':text[:5000]})
    for ex in excerpts:report.add_heading('Interviewer manual PDF p'+str(ex['pdf_page']),2);paragraph(report,ex['text'])
    (OUT/'manual_evidence.json').write_text(json.dumps(excerpts,ensure_ascii=False,indent=2))
    report.save(OUT/'review_and_sampling.docx');pdf_export(OUT/'review_and_sampling.docx',OUT)
    (OUT/'build_record.json').write_text(json.dumps({'source_hashes':hashes,'questionnaire_docx_sha256':hashlib.sha256((OUT/'questionnaire.docx').read_bytes()).hexdigest(),'export':'LibreOffice headless from current DOCX','new_items':'research design proposal; no empirical answers','frequency_source':'XPT only'},indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--route',type=Path,help='JSON test_fixture input; writes route JSON to stdout');args=parser.parse_args()
    if args.route:
        try: print(json.dumps({'label':'test_fixture','path':path_for(json.loads(args.route.read_text()))}))
        except (ValueError,TypeError,KeyError) as e:parser.error(str(e))
    else:build()
