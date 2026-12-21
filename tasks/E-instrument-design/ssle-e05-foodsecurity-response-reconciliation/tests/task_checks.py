"""Independent artifact, source, numerical and executable rebuild audit."""
import json, os, re, shutil, subprocess, tempfile, traceback, hashlib, zipfile
from pathlib import Path
from collections import Counter
import pandas as pd
import fitz
from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from openpyxl import load_workbook
from lxml import html
from verifier_runtime import run_candidate, candidate_json, CandidateFailure

WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
SHEETS=['ReadMe','SourceQuestions','Eligibility','Routing','Codebook','NewItems','VersionCrosswalk','SamplingInputs','Estimands','Evidence','ObservedFrequencies','MissingnessAudit']
PAGES={'FSQ032A':1,'FSQ032B':1,'FSQ032C':1,'FSQ041':2,'FSQ052':2,'FSQ061':2,'FSQ071':2,'FSQ081':2,'FSQ092':3,'FSQ102':3,'FSQ032D':4,'FSQ032E':4,'FSQ032F':4,'FSQ111':4,'FSQ121':4,'FSQ132':4,'FSQ141':5,'FSQ146':5,'FSQ151':5}
CORE=list(PAGES)
INPUT=Path('/app/materials/material/originals')

def norm(x):return re.sub(r'\s+','',str(x)).lower().replace('’',"'").replace('–','-').replace('—','-')
def textrows(rows):return '\n'.join(' | '.join(str(x) for x in r if x is not None) for r in rows)
def has(text,*patterns):return any(re.search(p,text,re.I) for p in patterns)
def allhas(text,groups):return all(has(text,*g) for g in groups)
def ids(text):return set(re.findall(r'(?:FSQ|NEW)\.?\s*\d{2,3}[A-F]?',text.upper().replace('.','')))
def doc_text(path):
    d=Document(path);return '\n'.join([p.text for p in d.paragraphs]+[c.text for t in d.tables for r in t.rows for c in r.cells])
def pdf_read(path):
    doc=fitz.open(path)
    if doc.is_encrypted or not len(doc):raise ValueError('empty/encrypted PDF')
    texts=[];inside=True;render=True
    for page in doc:
        texts.append(page.get_text())
        for word in page.get_text('words'):
            if word[0]<-1 or word[1]<-1 or word[2]>page.rect.width+1 or word[3]>page.rect.height+1:inside=False
        pix=page.get_pixmap(matrix=fitz.Matrix(.35,.35),alpha=False)
        if not pix.samples or min(pix.samples)>245:render=False
    return '\n'.join(texts),{'pages':len(doc),'text_within_page':inside,'nonblank_render':render}

def source_oracle():
    manifest=json.loads(Path('/app/materials/material/source_manifest.json').read_text())
    for f in manifest['files']:
        assert hashlib.sha256((INPUT/f['filename']).read_bytes()).hexdigest()==f['sha256'],f['filename']
    f=pd.read_sas(INPUT/'nh_P_FSQ.xpt',format='xport');d=pd.read_sas(INPUT/'nh_P_DEMO.xpt',format='xport')
    assert f.SEQN.is_unique and d.SEQN.is_unique
    j=f.merge(d,on='SEQN',validate='one_to_one',how='outer',indicator=True)
    meta={}
    tree=html.parse(str(INPUT/'nhdoc_P_FSQ.html'))
    for h in tree.xpath('//h3[@class="vartitle"]'):
        box=h.getparent();opts={}
        for r in box.xpath('./table/tbody/tr'):
            v=[' '.join(c.itertext()).strip() for c in r.xpath('./td')]
            if len(v)>1:opts[v[0]]=v[1]
        dd=box.xpath('./dl/dd');target=' '.join(dd[-1].itertext()) if dd else ''
        meta[h.get('id')]={'options':opts,'target':target}
    expected={}
    for var in f.columns[1:]:
        counts=Counter('.' if pd.isna(v) else str(int(v)) if float(v).is_integer() else str(float(v)) for v in f[var])
        target=meta[var]['target'];m=re.search(r'(\d+)\s*YEARS\s*-\s*(\d+)\s*YEARS',target,re.I);assert m,(var,target)
        lo,hi=map(int,m.groups());eligible=j.RIDAGEYR.between(lo,hi)
        if 'Females only' in target:eligible&=j.RIAGENDR.eq(2)
        expected[var]={'counts':counts,'den':int(eligible.sum()),'missing':int(f[var].isna().sum()),'outside':int((~eligible&j[var].isna()).sum())}
    return f,d,j,meta,expected

def workbook(path):
    w=load_workbook(path,data_only=False)
    return w,{s:[tuple(row) for row in w[s].values] for s in w.sheetnames}

def observed(rows,variables):
    if not rows:return {},[]
    head=[norm(x) for x in rows[0]]
    def idx(names,default):return next((i for i,x in enumerate(head) if x in names),default)
    vi=idx({'variable','变量','变量名','id'},0);ci=idx({'code','答案码','代码'},1);ni=idx({'n','实际n','count','频数'},2);di=idx({'eligible_release_universe_n','合格分母','eligiblen','denominator'},3)
    result={};bad=[]
    for row in rows[1:]:
        if len(row)<=max(vi,ci,ni):continue
        var=str(row[vi]);code=str(row[ci]);n=row[ni]
        if var not in variables:continue
        if code.lower() in ('nan','none','missing','缺失','空值'):code='.'
        if re.fullmatch(r'\d+\.0',code):code=str(int(float(code)))
        if type(n) is not int or n<0:bad.append((var,code,'n must be integer'));continue
        result[(var,code)]=(n,row[di] if len(row)>di else None)
    return result,bad

def rebuild(delivered,errors):
    """Only public no-argument run.sh is required; no private callback interface."""
    events=[];run=Path('/app/submission/run.sh')
    if not run.is_file():return False,False,False,[{'path':str(run),'observation':'missing'}]
    # Candidate source gets an owned writable scratch copy at its declared absolute path.
    for root,dirs,files in os.walk('/app/submission'):
        os.chown(root,65534,65534);os.chmod(root,0o755)
        for n in files:
            p=Path(root)/n
            if not p.is_symlink():os.chown(p,65534,65534);os.chmod(p,0o755 if p.suffix in ('.sh','.py') else 0o644)
    out=Path('/app/out');saved=Path(tempfile.mkdtemp(prefix='h15-delivered-'))/'out'
    if out.exists():shutil.move(str(out),saved)
    out.mkdir(exist_ok=True);os.chmod(out,0o777)
    scratch=Path(tempfile.mkdtemp(prefix='h15-run-'));os.chmod(scratch,0o777)
    env=os.environ.copy();env.update(HOME=str(scratch),TMPDIR=str(scratch),XDG_CACHE_HOME=str(scratch/'cache'))
    required=['questionnaire.docx','questionnaire.pdf','food_security_item_audit.xlsx','review_and_sampling.pdf','questionnaire_spec.json','validation.json']
    def execute(label):
        cmd=['/bin/bash',str(run)]
        try:
            r=run_candidate(cmd,timeout=85,cwd='/app/materials',env=env)
            ok=all((out/n).is_file() and (out/n).stat().st_size for n in required)
            events.append({'category':label,'command':cmd,'exit_code':r.returncode,'stdout':r.stdout[-1600:],'stderr':r.stderr[-1600:],'outputs':{n:(out/n).exists() for n in required}})
            return ok
        except CandidateFailure as exc:events.append({'category':label,'command':cmd,'failure':str(exc)});return False
    boundary=execute('boundary: initially empty output directory')
    before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob('*') if p.is_file()}
    normal=execute('normal: reproducible second rebuild') if boundary else False
    if boundary and normal:
        try:
            old=load_workbook(out/'food_security_item_audit.xlsx',data_only=True)
            original=load_workbook(saved/'food_security_item_audit.xlsx',data_only=True) if saved.exists() and (saved/'food_security_item_audit.xlsx').exists() else None
            normal=original is not None and set(old.sheetnames)==set(original.sheetnames) and all(list(old[s].values)==list(original[s].values) for s in SHEETS if s in old.sheetnames)
            events.append({'observation':'Rebuilt workbook cell values equal delivered workbook','equal':normal})
        except (OSError,ValueError,zipfile.BadZipFile) as exc:normal=False;events.append({'observation':str(exc)})
    # Invalid genuine input absence, never synthetic empirical responses.
    target=INPUT/'nh_P_FSQ.xpt';hidden=INPUT/'nh_P_FSQ.xpt.unavailable'
    invalid=False
    try:
        target.rename(hidden)
        try:
            r=run_candidate(['/bin/bash',str(run)],timeout=25,cwd='/app/materials',env=env)
            events.append({'category':'invalid: missing required real XPT','exit_code':r.returncode,'stdout':r.stdout[-1000:],'stderr':r.stderr[-1000:]})
        except CandidateFailure as exc:
            invalid=True;events.append({'category':'invalid: missing required real XPT','failure':str(exc)})
    finally:
        if hidden.exists():hidden.rename(target)
        shutil.rmtree(out)
        if saved.exists():shutil.move(str(saved),out)
        else:out.mkdir()
    return normal,boundary,invalid,events

def evaluate(output_dir):
    checks=[];errors=[];samples={i:[] for i in range(1,21)}
    def add(i,ok,object,observation):samples[i].append((bool(ok),{'object':object,'observation':observation,'correct':bool(ok)}))
    try:f,d,j,meta,expected=source_oracle()
    except Exception:
        return {'checks':[],'errors':[{'error':'Independent source oracle setup failed','traceback':traceback.format_exc()}]}
    out=Path('/app/out');rows={};wb=None;qt='';pt='';rt='';pinfo={};spec={};validation={};source=''
    failures={}
    try:wb,rows=workbook(out/'food_security_item_audit.xlsx')
    except (OSError,ValueError,KeyError,zipfile.BadZipFile) as e:failures['xlsx']=str(e)
    try:qt=doc_text(out/'questionnaire.docx')
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,PackageNotFoundError) as e:failures['docx']=str(e)
    try:pt,pinfo=pdf_read(out/'questionnaire.pdf')
    except (OSError,ValueError,RuntimeError) as e:failures['questionnaire.pdf']=str(e)
    try:rt,rinfo=pdf_read(out/'review_and_sampling.pdf')
    except (OSError,ValueError,RuntimeError) as e:failures['review_and_sampling.pdf']=str(e)
    for name in ('questionnaire_spec.json','validation.json'):
        try:
            value=candidate_json(out/name)
            if not isinstance(value,(dict,list)):raise CandidateFailure('JSON must contain structured graph/results')
            if name.startswith('questionnaire'):spec=value
            else:validation=value
        except CandidateFailure as e:failures[name]=str(e)
    for p in Path('/app/submission').glob('**/*'):
        if p.is_file() and p.suffix in ('.py','.sh','.json') and p.stat().st_size<1000000:
            try:source+=p.read_text()+'\n'
            except UnicodeError:pass
    sheettext={s:textrows(v) for s,v in rows.items()}
    report=rt+'\n'+sheettext.get('ReadMe','')
    alltext=qt+'\n'+rt+'\n'+'\n'.join(sheettext.values())
    # R01 version assertions and each original-to-release crosswalk, not exact phrasing.
    add(1,allhas(report,[(r'2017',),(r'2020',),(r'combined',r'组合'),(r'unverified',r'未查',r'不确定',r'not attached',r'未附')]),'ReadMe + method report','Combined-release scope and text-equivalence evidence boundary')
    for q in CORE:add(1,q in ids(sheettext.get('VersionCrosswalk','')),'VersionCrosswalk/'+q,'Per-item official paper to release mapping present')
    obs,bad=observed(rows.get('ObservedFrequencies',[]),expected)
    frequency_good={}
    for var,e in expected.items():
        cells=[obs.get((var,c)) for c in e['counts']]
        exact=all(v and type(v[0]) is int and v[0]==e['counts'][c] for c,v in zip(e['counts'],cells)) and not any(v==var and c not in e['counts'] for v,c in obs)
        frequency_good[var]=exact
        add(2,exact,'ObservedFrequencies/'+var,{'source':'nh_P_FSQ.xpt','expected':dict(e['counts']),'observed':{c:obs.get((var,c)) for c in e['counts']}})
    add(2,has(source,r'read_sas',r'xport',r'pyreadstat') and 'SEQN' in source and has(alltext,r'one.to.one',r'一对一') and str(len(j)) in alltext,'source and join','Raw XPT computation, original SEQN and documented 1:1 join; malformed frequency cells='+str(bad))
    add(3,allhas(report,[(r'individual|person|个人',),(r'not independent households|不是独立家庭|不得.*独立家庭|not.*household.*prevalence',),(r'household.*ID.*not|No household ID|家庭.*标识.*未|家庭ID.*缺|household.*absent',)]),'analysis unit global','Personal-record copies, no independent household sample or available household linkage')
    for q in ('FSQ032D','FSQ032E','FSQ032F','FSQ111','FSQ121','FSQ132','FSQ141','FSQ146'):
        r='\n'.join(textrows([row]) for row in rows.get('Eligibility',[])[1:] if q in ids(textrows([row])))
        add(4,q in ids(qt) and has(r,r'17',r'18') and has(r,r'child|儿童|孩子'),'Eligibility/'+q,'Household child <=17 gate and downstream screen conditions; PDF pp3–4')
    add(4,has(report,r'RIDAGEYR') and has(report,r'does not prove|cannot infer|不能|无法'),'child gate observability','Participant age is not household roster')
    for var,e in expected.items():
        matches=[r for r in rows.get('MissingnessAudit',[])[1:] if r and str(r[0])==var]
        ok=any(len(r)>3 and r[1]==e['missing'] and r[2]==e['outside'] and r[3]==e['missing']-e['outside'] for r in matches)
        add(5,ok,'MissingnessAudit/'+var,{'expected_missing':e['missing'],'outside_published_target':e['outside'],'unresolved_within_target':e['missing']-e['outside'],'rows':matches})
    add(5,allhas(report,[(r'not released|未发布|未释放',),(r'unknown|未知|无法',),(r'roster|名册',)]),'unreleased-core boundary','No invented empirical attribution of unavailable severity-item blanks')
    cb=rows.get('Codebook',[])
    for var in expected:
        relevant='\n'.join(textrows([r]) for r in cb[1:] if r and str(r[0])==var)
        ok=all(str(code) in relevant and norm(label) in norm(relevant) for code,label in meta[var]['options'].items())
        add(6,ok,'Codebook/'+var,{'dictionary':meta[var]['options'],'matching_variable_rows':relevant[:1600]})
    range_rows=rows.get('RangeAudit',[])
    for var in expected:
        rr=[r for r in range_rows if r and r[0]==var]
        ok=bool(rr) and all(c in textrows(rr) for c in expected[var]['counts'] if c!='.') and var in sheettext.get('Codebook','')
        add(7,ok,'range comparison/'+var,{'actual_codes':list(expected[var]['counts']),'candidate':rr})
    for q in CORE:
        rr=[r for r in cb[1:] if r and str(r[0])==q];cs={str(r[1]) for r in rr if len(r)>1}
        allowed={'1','2','3','7','9'} if q.startswith('FSQ032') or q in ('FSQ052','FSQ102','FSQ132') else {'1','2','7','9'}
        add(7,cs==allowed,'official core allowed codes/'+q,{'expected':sorted(allowed),'observed':sorted(cs)})
    for q,topic in [('NEW01',(r'disrupt',r'中断')),('NEW02',(r'alternative',r'替代')),('NEW03',(r'delivery',r'配送'))]:
        text='\n'.join(textrows([r]) for r in rows.get('NewItems',[])[1:] if q in textrows([r]))
        add(8,q in ids(qt) and has(text,*topic) and has(text,r'proposal|提案|新编') and has(text,r'30') and has(text,r'1|是'),'NewItems/'+q,'Distinct complete proposed channel question with options and explicit research status')
    add(8,has(alltext,r'separate.*severity|separate.*score|不.*计分|do not score|does not enter'),'separation global','Official severity scale not changed; no empirical new-item frequency rows')
    add(9,allhas(report,[(r'unweighted|未加权',),(r'sample|样本',),(r'not national|不.*全国',)]) and bool(obs),'frequency interpretation global','Unweighted public-sample n, not national prevalence')
    for var,e in expected.items():
        denominators=[obs.get((var,c),(None,None))[1] for c in e['counts']]
        add(9,all(type(n) is int and n==e['den'] for n in denominators),'published eligibility denominator/'+var,{'expected_release_target_n':e['den'],'candidate_denominators':denominators,'scope':'released target universe, not an identifiable complete branch roster'})
    add(10,allhas(report,[(r'WTINTPRP',),(r'WTMECPRP',),(r'SDMVSTRA',),(r'SDMVPSU',),(r'not.*household|person.population|个人|人口解释',)]) and has(report,r'No weighted|不.*加权|not computed|未.*加权'),'weights global','No weighted result claimed; appropriate combined interview/MEC weights, variance fields and personal interpretation disclosed')
    add(11,allhas(qt+'\n'+report,[(r'adult family|成年.*家庭',),(r'head of.*family|户主|家庭.*负责人',),(r'CAPI|计算机辅助',),(r'proxy|代理',),(r'FSQ1|手卡',)]),'respondent/mode global','Adult family respondent, preferred head, CAPI, proxy distinction and hand-card retained')
    evidence=rows.get('Evidence',[])[1:];valid_evidence=[]
    for row in evidence:
        text=textrows([row]);good=False
        if 'SEQN' in text and len(f) in row:good=True
        if 'FSD151' in text and int(f.FSD151.eq(1).sum()) in row:good=True
        if 'FSDHH' in text and int(f.FSDHH.isna().sum()) in row:good=True
        if 'join' in text.lower() and len(j) in row:good=True
        if good and has(text,r'nh_.*xpt'):valid_evidence.append(row)
    add(12,len(valid_evidence)>=3 and all(str(r[3]) in rt for r in valid_evidence if len(r)>3),'Evidence + methods PDF',{'independently_confirmed_findings':valid_evidence,'required':3,'report_contains_counts':all(str(r[3]) in rt for r in valid_evidence if len(r)>3)})
    for q,p in PAGES.items():
        add(13,q in ids(qt) and q in sheettext.get('SourceQuestions',''),'editable Word/'+q,'Core id present in native Word and item-source workbook')
        source_rows=[r for r in rows.get('SourceQuestions',[])[1:] if r and q in ids(str(r[0]))]
        page_ok=any(p in r or any(re.search(r'(?:p(?:age)?\.?\s*)'+str(p)+r'\b',str(v),re.I) for v in r) for r in source_rows)
        add(13,page_ok,'source page/'+q,{'expected_file':'nhq_food.pdf','expected_pdf_page':p,'observed_rows':source_rows})
    add(13,allhas(qt,[(r'Introduction|引导',),(r'Options|选项',),(r'Route|跳转',),(r'Eligibility|资格',),(r'NEW01',),(r'NEW02',),(r'NEW03',),(r'official excerpt|官方摘录',),(r'proposal|提案',)]),'editable Word global','Editable paragraphs, introduction, options, route, eligibility and separate proposals')
    for s in SHEETS:
        ok=wb is not None and s in rows and len(rows[s])>1 and wb[s].auto_filter.ref is not None and any(any(v is not None for v in r) for r in rows[s][1:])
        add(14,ok,'workbook/'+s,{'rows':max(0,len(rows.get(s,[]))-1),'autofilter':wb[s].auto_filter.ref if wb and s in wb.sheetnames else None})
    if wb:
        errors_formula=[(s,c.coordinate,c.value) for s in wb.sheetnames for row in wb[s] for c in row if c.data_type=='e']
        add(14,not errors_formula and not wb._external_links,'Excel formula/link integrity',{'errors':errors_formula,'external_links':len(wb._external_links)})
    else:add(14,False,'Excel formula/link integrity',failures.get('xlsx','missing workbook'))
    for q in CORE+['NEW01','NEW02','NEW03']:add(15,q in ids(pt) and q in ids(qt),'printable PDF/'+q,'Native Word/PDF identifiers match')
    tokens=re.findall(r'[A-Za-z]{3,}',qt.lower());ptnorm=norm(pt)
    coverage=sum(norm(t) in ptnorm for t in tokens)/len(tokens) if tokens else 0
    add(15,coverage>.98 and pinfo.get('text_within_page') and pinfo.get('nonblank_render'),'PDF export and clipping',{'Word_word_coverage':coverage,'render_and_bounds':pinfo})
    for title,patterns in [('units',[(r'population|总体',),(r'numerator|分子',),(r'denominator|分母',)]),('sampling',[(r'pi_i|π|概率',),(r'weight|权重',),(r'PSU',)]),('unknown',[(r'待取得|unknown',),(r'frame|抽样框',),(r'response rate|响应率',),(r'cost|成本',)]),('review',[(r'NEW01',),(r'future|后续',),(r'not.*conducted|未.*完成|None has been conducted',)])]:add(16,allhas(rt,patterns),'methods PDF/'+title,'Required substantive review topic present in readable PDF')
    add(17,has(alltext,r'not official|not an official|不是官方|非官方') and has(alltext,r'no.*responses|no.*answers|没有.*回答|no.*survey') and has(alltext,r'proposal|提案'),'original/proposal separation global','No false authorization, new empirical responses or validated-scale claim')
    add(17,'source_manifest' in source and has(source,r'sha256|hashlib'),'original integrity','Rebuild source verifies original hashes rather than modifying official bytes')
    vtext=json.dumps(validation,ensure_ascii=False)
    fixture_objects=[]
    def walk(x):
        if isinstance(x,dict):
            if 'path' in x:fixture_objects.append(x)
            for v in x.values():walk(v)
        elif isinstance(x,list):
            for v in x:walk(v)
    walk(validation)
    for c in fixture_objects:
        path=c.get('path');ok=isinstance(path,list) and len(path)==len(set(path)) and set(path)<=set(CORE+['NEW01','NEW02','NEW03']) and path[-1:] in (['NEW03'],['END']) and 'test_fixture' in json.dumps(c)
        if 'child_age' in c and isinstance(path,list):
            included='FSQ032D' in path;age=c['child_age'];ok=ok and included==(age is not None and age<=17)
            answers=c.get('answers',{})
            def answer(q):return answers.get(q,3 if q.startswith('FSQ032') else 2)
            expected_path=['FSQ032A','FSQ032B','FSQ032C']
            if any(answer(q) in (1,2) for q in expected_path):
                expected_path+=['FSQ041']+(['FSQ052'] if answer('FSQ041')==1 else [])+['FSQ061','FSQ071','FSQ081']
                if any(answer(q)==1 for q in ('FSQ041','FSQ061','FSQ071','FSQ081')):
                    expected_path+=['FSQ092']+(['FSQ102'] if answer('FSQ092')==1 else [])
            if age is not None and age<=17:
                expected_path+=['FSQ032D','FSQ032E','FSQ032F']
                if any(answer(q) in (1,2) for q in ('FSQ032D','FSQ032E','FSQ032F')):
                    expected_path+=['FSQ111','FSQ121']+(['FSQ132'] if answer('FSQ121')==1 else [])+['FSQ141','FSQ146']
            expected_path+=['FSQ151','NEW01','NEW02','NEW03']
            ok=ok and [q for q in path if q!='END']==expected_path
        add(18,ok,'validation fixture/'+str(c.get('name','case')),c)
    add(18,bool(spec) and len(fixture_objects)>=2 and 'test_fixture' in vtext and has(source,r'check_graph|path_for|routing|validate'),'graph/results global','Executable source, machine graph and at least two actual labelled boundary paths')
    try:normal,boundary,invalid,events=rebuild(out,errors)
    except Exception:
        errors.append({'error':'Verifier rebuild setup/checker failure','traceback':traceback.format_exc()});normal=boundary=invalid=False;events=[]
    add(19,normal,'normal rebuild','Public run.sh reproduces all workbook cells from baked actual inputs')
    add(19,boundary,'boundary rebuild','Public run.sh starts with empty output directory and regenerates every required native artifact')
    add(19,invalid,'invalid input','Public run.sh rejects absence of required actual XPT rather than using a cached result')
    for ev in events:add(19,normal if str(ev.get('category','')).startswith('normal') else boundary if str(ev.get('category','')).startswith('boundary') else invalid if str(ev.get('category','')).startswith('invalid') else normal,'executed evidence',ev)
    checks += [{'id':'diagnostic-'+cat,'category':cat,'outcome':'passed' if ok else 'failed','message':msg,'evidence':events} for cat,ok,msg in [('normal',normal,'Executed public rebuild on actual inputs'),('boundary',boundary,'Executed public rebuild with no previous output'),('invalid',invalid,'Executed public rebuild with required actual XPT absent')]]
    add(20,allhas(report,[(r'unknown|待取得',),(r'frame|抽样框',),(r'No.*cognitive|None has been conducted|未.*认知',),(r'not.*released|absent|未.*发布',)]) and has(report,r'future|后续'),'evidence boundaries global','Unavailable frames, responses and version evidence disclosed; future validation not claimed completed')
    for i,weight in enumerate(WEIGHTS,1):
        ss=samples[i];n=len(ss);k=sum(ok for ok,_ in ss);points=weight*k/n if n else 0
        checks.append({'id':f'H15-R{i:02}','rubric_id':f'H15-R{i:02}','max_points':weight,'points':points,'category':'boundary' if i in (4,5,18) else 'invalid' if i==17 else 'normal','outcome':'passed' if k==n and n else 'failed','message':f'{k}/{n} public objects/obligations correct; partial credit = weight * correct/total. Global obligations represented once and require closure.','evidence':[{'aggregation':'correct public objects / all public objects; global obligation all-or-none','numerator':k,'denominator':n},*[ev for _,ev in ss],{'artifact_parse_failures':failures}]})
    return {'checks':checks,'errors':errors}
