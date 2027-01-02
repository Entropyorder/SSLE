#!/usr/bin/python3
"""Rebuild the research-edited instrument from the supplied official snapshots."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import fitz
from docx import Document
from docx.shared import Pt, Cm
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent
QUESTION = re.compile(r'(?m)^\s*([A-Z]{2}\d{3}[a-z]?_[A-Za-z0-9_]+)\s*\(')
SHEETS = ['ReadMe','SourceQuestions','Eligibility','Routing','Codebook','NewItems','VersionCrosswalk','SamplingInputs','Estimands','Evidence']
POLICY = [
('Identity / 人物与事件', 'Household(household_id) → Respondent(respondent_id, household_id). Person(person_id) includes household, child, social-network and outside persons; matching must be confirmed, never merge on relationship alone. Helper(helper_id,person_id) and Recipient(recipient_id,person_id) are distinct roles, not necessarily distinct humans. Event(event_id,respondent_id,helper_id,recipient_id,direction,residence,window,type,frequency) uses a separate event key. A role can recur in many events. No respondent microdata are supplied; these are schemas only.'),
('Direction / 方向', 'GIVE=respondent helps recipient; RECEIVE=helper helps respondent. Keep GIVE and RECEIVE distinct even when the same two persons exchange help. For deceased exit interviews use deceased_id and proxy_id, not the living respondent denominator. One event per identified dyad, direction, type and time window; multi-select help types are child records rather than duplicate people.'),
('Residence / 同户外户', 'relationship_code is not residence_code. Residence values SAME_HH / OUTSIDE_HH / UNKNOWN are separate fields. SP002/SP008 concern outside-household help; SP018/SP020 concern within-household personal care. SN006 measures proximity; CH007 and DN030 describe residence. Household roster alone cannot enumerate outside friends, neighbours or professional helpers; keep unmatched persons with new stable person_id.'),
('Recall / 时间窗', 'SP002–SP021 refer to the last twelve months / 过去十二个月. SP005/SP011/SP016 frequency codes: 1 About daily, 2 About every week, 3 About every month, 4 Less often. These are ordinal categories, not hours or a count of days. SP018/SP020 regularly means daily or almost daily for at least three months, excluding short-term sickness: 不把经常帮助推为全年每天. HC033/035 count four weeks per full month and one for part of a week; HC034/036 round up to full hours. Do not substitute calendar-year totals for these definitions.'),
('Denominators / 分母', 'Person prevalence: sum_i w_i I(any eligible care event_i) / sum_i w_i over eligible respondents. Event total: sum_i sum_e I(event_ie) (unweighted descriptive schema); a design-weighted event total requires a defined event universe and selection mechanism. Collapse to respondent_id before joining personal weights: 多对象不复制个人权重. test_fixture symbolic example: R has events E1 to A and E2 to B; event count=2, unique respondent count=1, personal contribution=w_R, not 2*w_R. With no events, event count=0 and any-event indicator=0; with empty eligible respondent denominator the ratio is undefined, not 0. These are logic examples, not empirical estimates.'),
('Payers / 费用范围', 'HC696 asks whether you paid anything yourself for nursing home stays; HC097 asks overall out-of-pocket amount in FLCurr over the last twelve months. This is personal self-payment, not total institutional cost or household expenditure. HC116 insurance status is not an amount paid by the insurer. FT002/FT009 cover respondent or partner financial/material transfers >=FL250, including medical or insurance costs, excluding shared housing/food and loans; these cannot be added to HC097 without checking overlap. XT119 excludes insured/reimbursed costs and belongs to the deceased last-year universe. Household payment and institution/insurance payment totals are not identified by the HC097 item: 待取得, not zero. Keep payer_scope, currency, reference_person and recall_window separate; never infer total social cost from OOP.'),
('Respondent / 代理限制', 'SP022 and HC063 record respondent only / respondent and proxy / proxy only (1/2/3), supporting objective-event proxy reporting with provenance. SN014 explicitly starts a non-proxy private section, CTRL-K if respondent cannot answer. MH001 starts a non-proxy section: subjective mental health responses must not be supplied by a proxy. The scoped SP instrument does not provide an official subjective caregiver-stress scale; mark it 未提供, not a validated official item. NEW01–NEW03 are objective coordination design proposals; record respondent/proxy status, and do not treat proxy reports as subjective distress.'),
('Proposal / 新增协调题', 'NEW01–NEW03 are research design proposals, not official authorized items, not validated scales. 数字协调不等同直接照护时间. Repeat per recipient_id and, for location, helper_id within the same twelve-month window. Do not infer direct-care hours or caregiver burden from messages or calls.'),
('Evidence limits / 未观察范围', 'Only official survey instruments, no microdata / 未提供受访者微观回答. No European caregiver prevalence, means, response rates or validity results can be estimated. No field survey or cognitive interviews have been performed. Snapshot language comparison is not historical revision comparison. Unknown national parameters remain 待取得.'),
('Sampling / 抽样设计接口', 'Cover PDF p1: CV respondent or outside-household CV proxy describes private/nursing-home household and members; p3 adds outside CV proxy if applicable; p4 relationships only for multi-person households; p5 moving only for panel households. SN and CH provide network/children context, not a probability sampling frame of all caregivers. Known units: household, individual respondent, network person, help dyad/event; deceased/proxy exit interviews are a distinct universe. The attachments do not establish country frame N, population birth-year cutoff or within-household selection probabilities: 待取得. Do not infer eligibility from the study nickname 50+ alone.'),
('Weights / 方差', 'If an actual probability design is supplied: pi_hi=pi_h * pi_i_given_h; base weight w_hi=1/pi_hi; adjusted w=base_weight * nonresponse_adjustment * calibration_factor, all factors 待取得. Household nesting and multiple events within respondents induce dependence. Variance needs country, strata, PSU, household_id, respondent_id, event_id, inclusion probabilities and replicate weights or a Taylor design; keep households/respondents clustered, do not treat events as independent PSUs. Frame N, response rate, stratified PSU counts, costs, final weights and calibration totals are 待取得. A census/independent-SRS variance formula is not justified.'),
('Review / 取舍', 'Source findings, not official defects: SP008 label says time since last interview but its actual stem says last twelve months (EN p93); use the stem and disclose mismatch. SP027/029 matching labels mention financial gifts inside support module; preserve ID/wording but explain these link child identity, not monetary payment. SP016 loops over child-parent keys, not each grandchild; do not invent individual grandchildren. Refusal/DontKnow are symbolic source missing states; raw export numerical missing codes are not supplied. Keep refusal, dontknow, skipped and not-in-universe separate; do not invent official -1/-2 codes. Follow-up: bilingual expert review, cognitive interviews and paper-path pilots are proposed only, not completed.'),
]

# Supplement the exact source excerpts with explicit paper execution annotations.
RULES = {
'SP001': ('All scoped support respondents', 'Continue → SP002'),
'SP002': ('Support section entered', '1 → SP003; 5/DontKnow/Refusal → SP008'),
'SP003': ('SP002=1, or previous SP007=1; maximum 3 outside helpers', '10/11 → SP027; otherwise potential SN match → SP028; then SP004'),
'SP027': ('SP003 is child/stepchild', '96 → SP023; otherwise SP004'),
'SP023': ('SP027=96', 'Record name → SP004'),
'SP028': ('Potential SN match and not child branch', 'Match/96 → SP004'),
'SP004': ('Identified outside helper', 'Select help types 1/2/3 → SP005'),
'SP005': ('Same outside helper', '1/2/3/4 or missing → SP007 if index<3; index=3 → SP008'),
'SP007': ('Helper index<3', '1 → SP003(next index); 5/DontKnow/Refusal → SP008'),
'SP008': ('After receiving-help loop', '1 → SP009; 5/DontKnow/Refusal → SP014 if grandchildren, else SP018'),
'SP009': ('SP008=1 or previous SP013=1; maximum 3 outside recipients; exclude own-grandchild care', '10/11 → SP029; otherwise potential SN match → SP030; then SP010'),
'SP029': ('SP009 child/stepchild', '96 → SP024; otherwise SP010'),
'SP024': ('SP029=96', 'Record name → SP010'),
'SP030': ('Potential SN match and not child branch', 'Match/96 → SP010'),
'SP010': ('Same outside recipient', 'Select help types → SP011'),
'SP011': ('Same outside recipient', '1/2/3/4 or missing → SP013 if index<3; index=3 → grandchild/household section'),
'SP013': ('Recipient index<3', '1 → SP009(next index); otherwise → grandchild/household section'),
'SP014': ('CH021>0 or MN039_NumGrCh>0', '1 → SP015; otherwise → SP018 if household size>1, else SP022'),
'SP015': ('SP014=1', 'Select child-parent keys 1..20 or deceased child 21; SP016 for selected living child keys 1..20. Flag code21 frequency not collected by printed loop.'),
'SP016': ('Each selected living child-parent key 1..20', 'Next selected child; done → SP018 if household size>1, else SP022'),
'SP018': ('MN013_HHSize>1', '1 → SP019; otherwise → SP020 if ADL/IADL condition, else SP022'),
'SP019': ('SP018=1; 96 exclusive', 'Child codes10/11 → SP031; potential SN match → SP032; then SP020 if eligible'),
'SP031': ('SP019 includes10/11', '96 → SP025; else → eligible SP020/SP022'),
'SP025': ('SP031 includes96', 'Name → eligible SP020/SP022'),
'SP032': ('Potential SN match not child branch', 'Match/96 → eligible SP020/SP022'),
'SP020': ('HH size>1 and neither PH048 nor PH049 contains96 (printed conjunction)', '1 → SP021; otherwise → SP022'),
'SP021': ('SP020=1; 96 exclusive', 'Child10/11 → SP033; otherwise potential SN match → SP034; then SP022'),
'SP033': ('SP021 includes10/11', '96 → SP026; else → SP022'),
'SP026': ('SP033 includes96', 'Name → SP022'),
'SP034': ('Potential SN match not child branch', 'Match/96 → SP022'),
'SP022': ('All completing support section', 'Record actual respondent/proxy1/2/3 → NEW01 per identified recipient; none → END'),
'HC127': ('MN024_NursingHome=a1 in printed source, home care branch', '96 alone skips service quantities; 1→HC033/034;2→HC035/036;3→HC037; then HC029'),
'HC029': ('Private-home branch after home-care questions', '1 temporary/3 permanent → HC751 and HC696; 1→HC031;5→HC063'),
'HC696': ('HC029=1 or3', '1→HC097;5/missing→HC063'),
'HC097': ('HC696=1', 'NONRESPONSE→official unfolding brackets (cutpoints not supplied here); then HC063'),
'SN014': ('MN030_socnet=1', 'No proxy; unable → CTRL-K each question'),
'SN002': ('SN name generator up to6 plus one important person', '991/Refusal/DontKnow → no person details; no fabricated network member'),
'CH001': ('MN006_NumFamR=1; family respondent', '0 → no child loop; positive → reconcile preload/network child list'),
}

def short(qid):
    return qid.split('_')[0]

def in_scope(qid):
    s=short(qid)
    if s.startswith(('SP','SN','CH','HC')): return True
    return s in {'DN014','DN026','DN030','DN032','DN038','DN040','PH048','PH049','MH001','MH032','MH033','MH034','MH035','MH036','MH037','FT001','FT002','FT003','FT007','FT008','FT009','FT010','FT014','CM003','XT001','XT002','XT005','XT017','XT018','XT119','XT020','XT620','XT022','XT023','XT024','XT025','XT756','XT757','XT754','XT758','XT759','XT760','XT761','XT762','XT763','XT764','XT765','XT766'}

def extract(pdf):
    doc=fitz.open(pdf)
    pages=[p.get_text(sort=True) for p in doc]
    offsets=[]; at=0
    for text in pages:
        offsets.append(at);at+=len(text)+1
    import bisect
    whole='\n'.join(pages)
    matches=list(QUESTION.finditer(whole)); records={}
    for i,m in enumerate(matches):
        qid=m.group(1)
        if not in_scope(qid):continue
        end=matches[i+1].start() if i+1<len(matches) else len(whole)
        raw=whole[m.start():end].strip()
        raw=re.sub(r'file:///[^\n]*','',raw)
        raw=re.sub(r'(?m)^\d+/\d+\s*$','',raw)
        pg=bisect.bisect_right(offsets,m.start())
        last=bisect.bisect_right(offsets,max(m.start(),end-1))
        rec={'id':qid,'source_file':pdf.name,'pdf_page':pg,'pdf_end_page':last,'page_convention':'1-based PDF sequence; not assumed printed page', 'source_text':raw, 'source_context':whole[max(0,m.start()-500):m.start()].strip()}
        # Use first full printed instance; repeated language loops retain the same ID.
        if qid not in records:records[qid]=rec
    return records,pages

def missing_policy():
    return 'DontKnow=不知道; Refusal=拒答; Empty=未录入; structural skip=不适用. Symbolic states, numeric export missing codes 未提供; no invented official numeric mapping.'

def enrich(r):
    q=short(r['id']);raw=r['source_text']
    default=('Follow exact IF/LOOP conditions in official source and context below; retain module mode/preload conditions', 'Follow printed IF/ELSE/ENDIF; refusal/dontknow are not a substantive no. Stop this item, record missing state, follow next eligible printed node.')
    r['eligibility'],r['routing']=RULES.get(q,default)
    r['respondent']='Respondent/proxy as recorded by SP022 or HC063; use actual source module restrictions'
    if q.startswith('SN') or q.startswith('MH'):r['respondent']='Respondent only: non-proxy section; CTRL-K if unable; do not proxy subjective responses'
    if q.startswith('CH'):r['respondent']='Family respondent MN006_NumFamR=1; preserve household/preload context'
    if q.startswith('XT'):r['respondent']='Exit proxy about deceased, separate deceased_id/proxy_id universe'
    if q.startswith('FT') or q=='CM003':r['respondent']='Financial respondent; respondent and partner scope as stem'
    r['window']='As explicitly printed in stem; do not impute an unprinted recall period'
    if q.startswith('SP') and q not in {'SP001','SP022'}:r['window']='Last twelve months / 过去十二个月; household regular care at least3 months daily/almost daily'
    if 'twelve months' in raw.lower() or '12 months' in raw.lower():r['window']='Last twelve months; keep reference-person and activity scope in original stem'
    if q.startswith('XT'):r['window']='Deceased last twelve months, or last month where stem says so; never merge with living respondent window'
    r['missing']=missing_policy()
    r['construct']={'SP':'social support / informal care','SN':'social network','CH':'family/child network','HC':'healthcare services/cost/insurance','PH':'ADL/IADL prerequisite','XT':'deceased care (exit proxy)'}.get(q[:2], 'respondent context / related care prerequisites')
    opts=[]
    option_text=re.split(r'(?m)^\s*(?:IF\s*\(|CHECK:|LOOP\s|ENDIF|ELSE|\[Unfolding)',raw)[0]
    option_matches=list(re.finditer(r'(?m)^\s*(?:SET OF\s+)?(\d{1,2})\.\s+',option_text))
    for i,m in enumerate(option_matches):
        code=m.group(1)
        end=option_matches[i+1].start() if i+1<len(option_matches) else len(option_text)
        text=' '.join(option_text[m.end():end].split())
        if code not in [x['code'] for x in opts]:opts.append({'code':code,'text':text})
    if q in {'SP027','SP029','SP031','SP033'}:
        opts=[{'code':str(i),'text':'^FLChild['+str(i)+']; confirmed child person key'} for i in range(1,21)]+[{'code':'96','text':'Another child; name follow-up, not a roster match'}]
    if q in {'SP028','SP030','SP032','SP034'}:
        opts=[{'code':str(i),'text':'^FLSNmember['+str(i)+']; confirmed network person key'} for i in range(1,8)]+[{'code':'96','text':'Somebody else; do not force network match'}]
    if q=='SP015':
        opts=[{'code':str(i),'text':'^FLChild['+str(i)+']; parent of grandchild(ren)'} for i in range(1,21)]+[{'code':'21','text':'A deceased child; SP016 printed loop does not collect frequency'}]
    if not opts:
        numeric=re.search(r'NUMBER\s*(\[[^\]]+\])?',raw)
        opts=[{'code':'NUMBER' if numeric else 'STRING/DYNAMIC','text':numeric.group(0) if numeric else 'See exact printed dynamic roster / text response in source excerpt'}]
    r['options']=opts
    r['unit']='FLCurr (country-specific currency, not assumed euro)' if any(x in q for x in ['HC097','XT119']) else 'Source categories / person key / quantity as printed; do not aggregate incompatible units'
    return r

def trace(case):
    if not isinstance(case,dict) or case.get('kind')!='test_fixture':raise ValueError('Only explicitly labelled test_fixture cases are accepted')
    recv=case.get('receive',0);give=case.get('give',0);hh=case.get('household_size',1)
    for name,v in [('receive',recv),('give',give)]:
        if type(v) is not int or not 0<=v<=3:raise ValueError(name+' must be integer0..3 (printed three-object cap)')
    if type(hh) is not int or hh<1:raise ValueError('household_size must be positive integer')
    route=['SP001','SP002']
    def identity_branch(prefix,index):
        items=case.get(prefix+'_identity',[])
        if not isinstance(items,list):raise ValueError('identity branches must be a list')
        info=items[index] if index<len(items) else {}
        if not isinstance(info,dict):raise ValueError('identity detail must be an object')
        relation=info.get('relationship')
        ids={'receive':('SP027','SP023','SP028'),'give':('SP029','SP024','SP030'),'hh_give':('SP031','SP025','SP032'),'hh_receive':('SP033','SP026','SP034')}[prefix]
        if relation in (10,11):
            route.append(ids[0])
            child=info.get('child',1)
            if type(child)is not int or child not in set(range(1,21))|{96}:raise ValueError('invalid child identity key')
            if child==96:route.append(ids[1])
        elif info.get('potential_sn_match',False):route.append(ids[2])
    for i in range(recv):
        route.append('SP003');identity_branch('receive',i)
        route+=['SP004','SP005']
        if i<2:route+=['SP007']
    route+=['SP008']
    for i in range(give):
        route.append('SP009');identity_branch('give',i)
        route+=['SP010','SP011']
        if i<2:route+=['SP013']
    if case.get('grandchildren',False):
        route+=['SP014']
        if case.get('care_grandchildren',False):
            route.append('SP015')
            parents=case.get('grandchild_parent_keys',[])
            if not isinstance(parents,list) or any(type(x)is not int or not 1<=x<=21 for x in parents) or len(parents)!=len(set(parents)):raise ValueError('invalid grandchild parent identity keys')
            for key in sorted(parents):
                if key<=20:route.append('SP016')
    if hh>1:
        route+=['SP018']
        if case.get('give_household',False):route.append('SP019');identity_branch('hh_give',0)
        if case.get('adl',False) and case.get('iadl',False):
            route+=['SP020']
            if case.get('receive_household',False):route.append('SP021');identity_branch('hh_receive',0)
    route+=['SP022']
    methods=case.get('methods',[])
    if not isinstance(methods,list) or any(str(x) not in {'1','2','3','4','95','96','DK','RF'} for x in methods):raise ValueError('invalid NEW01 code')
    vals=[str(x) for x in methods]
    if len(vals)!=len(set(vals)) or (set(vals)&{'95','96','DK','RF'} and len(vals)>1):raise ValueError('exclusive NEW01 codes mixed')
    recipients=case.get('recipients',give)
    if type(recipients)is not int or recipients<0:raise ValueError('recipients must be a nonnegative integer')
    helpers=case.get('coordinating_helpers',1)
    if type(helpers)is not int or helpers<1:raise ValueError('coordinating_helpers must be positive integer')
    for recipient_index in range(recipients):
        route+=['NEW01']
        if set(vals)&{'1','2','3','4'}:route+=['NEW02']*helpers
        elif vals==['95']:route+=['NEW03']
    route+=['END']
    return {'kind':'test_fixture','path':route,'receive_objects':recv,'give_objects':give,'event_count':recv+give,'respondent_count':1,'notes':'Branch harness for specified support/coordination paths, not collected observations. Identity-matching subbranches are retained in full graph.'}

def make_doc(title):
    d=Document();sec=d.sections[0]
    sec.top_margin=sec.bottom_margin=Cm(1.7);sec.left_margin=sec.right_margin=Cm(2)
    style=d.styles['Normal'];style.font.name='Noto Sans CJK SC';style.font.size=Pt(10)
    style._element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
    style.paragraph_format.space_after=Pt(5)
    d.add_heading(title,0)
    footer=sec.footer.paragraphs[0]
    footer.add_run('SHARE Wave9 · research editorial proposal · ')
    fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');footer._p.append(fld)
    return d

def paragraph(d,text):
    # Short paragraphs avoid clipping long source excerpts and preserve editable text.
    for line in text.splitlines():
        if line.strip():d.add_paragraph(line.strip())

def export_pdf(docpath,out):
    with tempfile.TemporaryDirectory(prefix='lo-profile-') as profile:
        cmd=['libreoffice','-env:UserInstallation=file://'+profile,'--headless','--convert-to','pdf','--outdir',str(out),str(docpath)]
        r=subprocess.run(cmd,capture_output=True,text=True,timeout=100)
        if r.returncode or not (out/(docpath.stem+'.pdf')).is_file():raise RuntimeError(str(cmd)+' exit='+str(r.returncode)+' stdout='+r.stdout[-1500:]+' stderr='+r.stderr[-1500:])

def add_sheet(wb,name,headers,rows):
    ws=wb.create_sheet(name);ws.append(headers)
    for row in rows:
        ws.append([json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for v in row])
    ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
    for c in ws[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='225566')
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment=Alignment(vertical='top',wrap_text=True)
            if isinstance(c.value,str):c.data_type='s'
    for col in range(1,len(headers)+1):ws.column_dimensions[get_column_letter(col)].width=24 if col==1 else 48
    return ws

def build(materials,out):
    out.mkdir(parents=True,exist_ok=True)
    originals=materials/'material/originals'; manifest=json.loads((materials/'material/source_manifest.json').read_text())
    hashes={}
    for f in manifest['files']:
        p=originals/f['filename'];actual=hashlib.sha256(p.read_bytes()).hexdigest()
        if actual!=f['sha256']:raise ValueError('Original hash mismatch '+p.name)
        hashes[p.name]=actual
    en,enpages=extract(originals/'share9_en.pdf');de,depages=extract(originals/'share9_de.pdf')
    if not any(short(k)=='SP002' for k in en):raise RuntimeError('Source question parser did not reach SP core')
    qs=[enrich(r) for r in en.values()]
    new=json.loads((ROOT/'new_items.json').read_text())
    versions=[]
    for r in qs:
        other=de.get(r['id'])
        versions.append([r['id'],r['source_file'],r['pdf_page'],other['source_file'] if other else 'not located; inspect source',other['pdf_page'] if other else None,r['source_text'],other['source_text'] if other else '未定位；不能声称相同', 'Same ID is not proof of measurement equivalence; compare exact stems/options. Current language snapshots only.'])
    # Specific observed differences with actual page evidence, no invented historical comparison.
    observations=[]
    for key,summary in [('SP005','EN About daily vs DE Täglich oder fast täglich; similar ordinal position, different literal wording'),('SP011','EN such help vs DE personal care or practical household work in the frequency stem; paperwork comparability needs review'),('HC116','Compare public/private mandatory/private voluntary insurance labels and German statutory/private wording; do not equate national institutions'),('SP027','Support child identity matching has FINANCIAL GIFT label; do not reinterpret as monetary transfer'),('SP015','Deceased child code21 exists but following SP016 printed loop runs1..20; disclose uncollected detail instead of inventing it')]:
        r=next((q for q in qs if short(q['id'])==key),None)
        if r:
            other=de.get(r['id']);observations.append([r['id'],'share9_en.pdf',r['pdf_page'],'share9_de.pdf',other['pdf_page'] if other else None,summary,'Certain about observed text; equivalence requires validation', 'Preserve original; annotate scope; proposed bilingual review'])
    sampling=[
        ['CV respondent','one household member or external CV proxy','known','share9_cover.pdf',1,'Describes household; not a probability draw'],
        ['CV relations','multi-person households only','known','share9_cover.pdf',4,'Avoid fake relations for singleton'],
        ['CV moved','panel households only','known','share9_cover.pdf',5,'Refreshment is not panel'],
        ['target birth cohort / country frame','待取得','unknown',None,None,'Do not infer birth cutoff from study name'],
    ]+[[x,'待取得','unknown',None,None,'Not supplied; not0'] for x in ['frame N','response rate','strata and PSU counts','cost per interview','country selection rules','within-household selection pi_i_given_h','base/final/replicate weight fields','calibration margins']]+[
        ['pi_hi','pi_h*pi_i_given_h','symbolic',None,None,'Requires actual probability design'],['base weight','1/pi_hi','symbolic',None,None,'No numeric weights supplied'],['adjusted weight','base * nonresponse * calibration','symbolic',None,None,'Factors 待取得']]
    estimands=[
        ['Any giving respondent','eligible living respondents','sum w_i I(any GIVE)','sum w_i','Collapse event rows to respondent_id before personal weight join','Household/PSU clustered; no microdata or design weights supplied'],
        ['Recorded help events','identified dyads in scoped loops','sum_i sum_e I(event_ie)','recorded event universe, not people','Three-object cap means not complete network event census','Need event inclusion model; cannot estimate European prevalence'],
        ['Personal OOP nursing home','HC029=1/3 and eligible respondents','HC097 amount, HC696=5 yields no own payment','eligible respondents; define mean target before estimation','FLCurr and last12months, no total institution cost','No observed responses; cannot compute mean'],
        ['Exit care','deceased last-year population','XT care quantities','deceased, not living respondents','Separate deceased_id/proxy_id weights','Frame and microdata 待取得']]
    entities=[['Household','household_id','none','household type from CV; no observations'],['Respondent','respondent_id','household_id','one personal weight per respondent'],['Person','person_id','household_id nullable','covers external network too; relationship separate from residence'],['Helper','helper_id','person_id','role key, reused across events'],['Recipient','recipient_id','person_id','role key, reused across events'],['Event','event_id','respondent_id,helper_id,recipient_id','GIVE vs RECEIVE; source question,window,type,frequency; multi-type child records'],['Exit','deceased_id,proxy_id','not respondent denominator','separate deceased universe']]
    spec={'title':'SHARE9 research-edited care module','source_hashes':hashes,'page_convention':'1-based PDF page sequence','evidence_boundary':'No microdata; no empirical results; NEW items are proposals','entities':entities,'direction_codes':{'GIVE':'respondent to recipient','RECEIVE':'helper to respondent'},'questions':qs,'new_items':new,'policy':POLICY,'version_observations':observations,'sampling_inputs':sampling,'estimands':estimands,'logic':{'outside_loop_cap':3,'source_conditions':'Exact source_context and source_text retain nested IF/LOOP, with explicit SP paper annotations','missing':missing_policy(),'new_routes':{n['id']:n['routing'] for n in new}}}
    (out/'questionnaire_spec.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2))
    cases=[{'kind':'test_fixture','receive':1,'give':2,'household_size':2,'adl':True,'iadl':True,'recipients':2,'methods':['1']},{'kind':'test_fixture','receive':0,'give':0,'household_size':1,'recipients':0},{'kind':'test_fixture','receive':3,'give':3,'household_size':2,'recipients':3,'methods':['95']},{'kind':'test_fixture','receive':0,'give':1,'household_size':2,'adl':True,'iadl':False,'methods':['RF']}]
    cases += [{'kind':'test_fixture','receive':1,'give':1,'household_size':2,'adl':True,'iadl':True,'give_household':True,'receive_household':True,'receive_identity':[{'relationship':10,'child':96}],'give_identity':[{'relationship':21,'potential_sn_match':True}],'hh_give_identity':[{'relationship':10,'child':2}],'hh_receive_identity':[{'relationship':23,'potential_sn_match':True}],'grandchildren':True,'care_grandchildren':True,'grandchild_parent_keys':[1,21],'methods':['2'],'coordinating_helpers':2}]
    by_short={short(r['id']):r for r in qs}
    for q in ['SP004','SP010']:
        if {o['code'] for o in by_short[q]['options']}!={'1','2','3'}:raise RuntimeError('Source parser lost core help type options '+q)
    for q in ['SP005','SP011','SP016']:
        if {o['code'] for o in by_short[q]['options']}!={'1','2','3','4'}:raise RuntimeError('Source parser mixed frequency/roster codes '+q)
    validation={'kind':'test_fixture','scope':'Actual execution of branch harness; not survey results or full cognitive validation','cases':[{'input':c,'result':trace(c)} for c in cases],'invalid':[]}
    for c in [{'kind':'test_fixture','give':4},{'kind':'test_fixture','methods':['95','1']},{'kind':'empirical'}]:
        try:trace(c)
        except ValueError as exc:validation['invalid'].append({'kind':'test_fixture','input':c,'rejected':True,'reason':str(exc)})
        else:raise RuntimeError('Invalid fixture unexpectedly accepted')
    (out/'validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2))
    d=make_doc('SHARE Wave9 照护与帮助网络访问模块')
    paragraph(d,'研究编辑稿 / Research proposal, not an official replacement. Source: SHARE-ERIC Wave9 en_GB/de_DE9_2_2a; source publication does not grant new authorization. All pages cited are PDF sequence pages. 原件未改；没有受访者微观回答。访问前确认自愿同意与隐私；拒答不得强迫；只记录调查工具与test_fixture，不生成调查回答。')
    paragraph(d,'执行顺序：先CV与身份连接，SN/CH背景按原条件；HC服务模块；SP接收外户帮助(最多3人)→提供外户帮助(最多3人，排除自己孙辈照料)→孙辈照料→同户照护→SP022代理核对→每个受助者NEW01；成功协调→逐协助者NEW02，尝试失败→NEW03，未尝试/缺失→下一对象。所有编号保留原字符串。动态FLChild/FLSNmember以确认的人物键替代，不把关系码当成唯一身份。详细源条件与回答选项逐题如下。')
    for title,text in POLICY:
        d.add_heading(title,1);paragraph(d,text)
    d.add_heading('新增三题 / Research design proposals',1)
    for n in new:
        d.add_heading(n['id'],2)
        for field in ['status','stem','eligibility','window','routing','rationale']:paragraph(d,field+': '+n[field])
        for code,label in n['options'].items():paragraph(d,code+'. '+label)
    d.add_heading('官方核心与相关前置题 / Editable source extracts',1)
    for r in qs:
        d.add_heading(r['id'],2)
        paragraph(d,f"官方摘录 · {r['source_file']} PDF pp{r['pdf_page']}–{r['pdf_end_page']}; English canonical interview text, Chinese notes editorial only.")
        paragraph(d,'回答者: '+r['respondent']+'\n资格: '+r['eligibility']+'\n时间窗: '+r['window']+'\n纸面执行/跳转: '+r['routing']+'\n缺失: '+r['missing'])
        paragraph(d,r['source_text'])
        paragraph(d,'Printed preceding IF/LOOP context (for country, mode and preload):\n'+r['source_context'])
    d.save(out/'questionnaire.docx');export_pdf(out/'questionnaire.docx',out)
    wb=Workbook();wb.remove(wb.active)
    add_sheet(wb,'ReadMe',['Topic','Instruction'],[['Boundary','Official excerpts vs NEW research proposals; no actual respondent answers'],['Sources','share9_en.pdf140pages; share9_de.pdf135pages; share9_cover.pdf6pages; PDF sequence pages'],['Use','Filter IDs; source extracts and context preserve exact options/IF conditions. Full canonical text in Word; dynamic rosters require confirmed keys.'],['Unknown','Frame N, response rate, stratified PSU counts, costs, weights 待取得'],['Missing',missing_policy()]]+[[a,b] for a,b in POLICY])
    add_sheet(wb,'SourceQuestions',['QuestionID','Official text','PDF','PDF page','End page','Construct','Respondent','Window'],[[r['id'],r['source_text'],r['source_file'],r['pdf_page'],r['pdf_end_page'],r['construct'],r['respondent'],r['window']] for r in qs])
    add_sheet(wb,'Eligibility',['QuestionID','Population/eligibility','Precondition context','Boundary/missing','PDF','PDF page'],[[r['id'],r['eligibility'],r['source_context'],r['missing'],r['source_file'],r['pdf_page']] for r in qs])
    add_sheet(wb,'Routing',['QuestionID','Condition and target','Type','Source context','Missing branch','Validation'],[[r['id'],r['routing'],'conditional / original printed loop',r['source_context'],r['missing'],'SP branch harness executed; other module conditions retained for paper review'] for r in qs]+[[n['id'],n['routing'],'proposal',n['eligibility'],'DK/RF→next recipient','test_fixture executed'] for n in new])
    add_sheet(wb,'Codebook',['QuestionID','Code(text)','Option','Unit','Missing codes/meaning','PDF page'],[[r['id'],o['code'],o['text'],r['unit'],r['missing'],r['pdf_page']] for r in qs for o in r['options']]+[[n['id'],c,t,'coordination category, not hours','DK/RF; separate not-applicable',None] for n in new for c,t in n['options'].items()])
    add_sheet(wb,'NewItems',['QuestionID','Status','Stem','Options','Eligibility','Window','Routing','Rationale'],[[n['id'],n['status'],n['stem'],n['options'],n['eligibility'],n['window'],n['routing'],n['rationale']] for n in new])
    add_sheet(wb,'VersionCrosswalk',['QuestionID','EN file','EN page','DE file','DE page','EN exact text','DE exact text','Comparability'],versions)
    add_sheet(wb,'SamplingInputs',['Parameter','Value/formula','Known status','File','Page','Limitation'],sampling)
    add_sheet(wb,'Estimands',['Indicator','Population','Numerator','Denominator','Weights / scope','Variance / not estimable'],estimands)
    add_sheet(wb,'Evidence',['QuestionID','EN file','EN page','DE file','DE page','Observed finding','Certainty','Action'],observations)
    add_sheet(wb,'Relations',['Entity','Primary key','Foreign keys','Rule'],entities)
    wb.save(out/'care_network_crosswalk.xlsx')
    review=make_doc('SHARE9 方法审查与抽样分析接口')
    paragraph(review,'This is an instrument review, not a completed survey or validated scale. Chinese text is editorial. No empirical results are available. Official sources are unchanged; precise PDF sequence pages accompany every question in the workbook and graph.')
    for title,text in POLICY:review.add_heading(title,1);paragraph(review,text)
    review.add_heading('逐项证据 / Observed issues and language comparison',1)
    for row in observations:
        paragraph(review,' | '.join(str(x) for x in row))
        q=next(r for r in qs if r['id']==row[0]);paragraph(review,'EN official text: '+q['source_text'])
        if q['id'] in de:paragraph(review,'DE official text: '+de[q['id']]['source_text'])
    review.add_heading('SamplingInputs: known / unknown / symbolic',1)
    for row in sampling:paragraph(review,' | '.join(str(x) for x in row))
    review.add_heading('Estimands / 分子分母',1)
    for row in estimands:paragraph(review,' | '.join(row))
    review.add_heading('可行后续验证（尚未执行）',1)
    paragraph(review,'Bilingual expert adjudication of frequency wording and country insurance options; cognitive interviews for NEW items; paper pilot with singleton households, no outside support, maximum3 objects, refusal, deceased-child code21 and unavailable service. Obtain country sampling protocol, frame totals, nonresponse disposition codes, PSU/strata and replicate weights before any estimates. No additional official caregiver-stress scale or complete payer-cost breakdown is supplied.')
    review.save(out/'review_and_sampling.docx');export_pdf(out/'review_and_sampling.docx',out)
    # Record actual source and office linkage hashes after export.
    validation['artifacts']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.suffix in {'.docx','.pdf','.xlsx'}}
    validation['originals_unchanged']=all(hashlib.sha256((originals/f).read_bytes()).hexdigest()==h for f,h in hashes.items())
    (out/'validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2))

def main():
    p=argparse.ArgumentParser();p.add_argument('--materials',type=Path,default=Path('/app/materials'));p.add_argument('--out',type=Path,default=Path('/app/out'));p.add_argument('--case',type=Path);p.add_argument('--result',type=Path)
    a=p.parse_args()
    if a.case:
        if not a.result:p.error('--case requires --result')
        try:r=trace(json.loads(a.case.read_text()))
        except (ValueError,TypeError) as exc:p.error(str(exc))
        a.result.write_text(json.dumps(r,ensure_ascii=False,indent=2));return
    build(a.materials,a.out)
if __name__=='__main__':main()
