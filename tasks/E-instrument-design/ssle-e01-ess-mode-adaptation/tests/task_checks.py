"""Independent ESS12 office-artifact rubric. No reference imports or golden files."""
import copy, hashlib, json, os, re, shutil, subprocess, tempfile, traceback, zipfile
from pathlib import Path
import fitz
from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from lxml.etree import XMLSyntaxError
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl import load_workbook
from verifier_runtime import CandidateFailure, run_candidate, candidate_json

WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
SHEETS=['ReadMe','SourceQuestions','Eligibility','Routing','Codebook','NewItems','VersionCrosswalk','SamplingInputs','Estimands','Evidence']
CIDS=['C'+str(n) for n in range(1,31)]

def norm(x):return re.sub(r'[\W_]+',' ',str(x).lower(),flags=re.UNICODE).strip()
def has(text,*groups):
    t=norm(text)
    return all(any(bool(norm(s)) and norm(s) in t for s in (g if isinstance(g,tuple) else [g])) for g in groups)
def ratio(values):return sum(bool(v) for v in values),len(values)
def read_json(path):
    try:return candidate_json(path),None
    except CandidateFailure as e:return {},str(e)
def doc_text(path):
    try:
        d=Document(path);t='\n'.join([p.text for p in d.paragraphs]+[c.text for table in d.tables for row in table.rows for c in row.cells]);return d,t,None
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,TypeError,PackageNotFoundError,XMLSyntaxError) as e:return None,'',str(e)
def pdf_text(path):
    try:
        d=fitz.open(path)
        if not d.is_pdf or not len(d):return None,'','Not a populated PDF'
        return d,'\n'.join(p.get_text() for p in d),None
    except (OSError,ValueError,RuntimeError) as e:return None,'',str(e)
def sheet_text(w,name):
    return '\n'.join(' | '.join(str(c.value or '') for c in row) for row in w[name]) if w and name in w.sheetnames else ''
def pdf_integrity(d):
    if not d:return False
    for p in d:
        if p.rect.width<200 or p.rect.height<200:return False
        for b in p.get_text('dict')['blocks']:
            for l in b.get('lines',[]):
                for s in l['spans']:
                    r=fitz.Rect(s['bbox'])
                    if r.x0 < -1 or r.y0 < -1 or r.x1>p.rect.width+1 or r.y1>p.rect.height+1 or '\ufffd' in s['text']:return False
    return True

def oracle():
    # Verify our own fixtures actually exist in the baked official documents.
    s=fitz.open('/tests/inputs/ess12.pdf');p=fitz.open('/tests/inputs/ess12paper.pdf')
    assert len(s)==105 and len(p)==41
    pages=[69,69,69,70,70,70,70,71,71,71,71,72,72,72,73,73,73,73,74,74,74,74,75,75,75,75,76,76,76,76]
    result={}
    for n,sp in enumerate(pages,1):
        q='C'+str(n);pp=26 if n<=9 else 27 if n<=21 else 28
        st=s[sp-1].get_text();pt=p[pp-1].get_text()
        assert q in st and q in pt,(q,sp,pp,st[:250],pt[:250])
        # Extract question stem from actual source lines, ignoring footnote markers/cards.
        location=re.search(r'(?:^|\n)\s*'+q+r'(?=\d|\s)',st)
        assert location,(q,'missing standalone source item')
        start=location.end();frag=st[start:]
        stop=re.search(r'All modes|F2F INTERVIEWER|Note to F2F',frag)
        if stop:frag=frag[:stop.start()]
        frag=re.sub(r'STILL CARD\s*\d+|CARD\s*\d+|\d+',' ',frag)
        words=[x for x in norm(frag).split() if len(x)>2]
        if n in [1,12,13,26]:codes=list(range(1,6))
        elif 2<=n<=11:codes=list(range(1,5))
        elif n in [17,18]:codes=list(range(11))
        else:codes=list(range(7))
        result[q]={'source_page':sp,'paper_page':pp,'codes':codes,'words':words,'source':st}
    assert 'past week' in s[69].get_text() and 'lonely' in s[69].get_text()
    assert '0' in s[73].get_text() and 'Completely' in s[73].get_text()
    return result

def evaluate(output_dir):
    checks=[];errors=[]
    def score(n,values,evidence,global_rule=False,category='normal'):
        a,b=ratio(values);full=bool(b) and a==b
        points=WEIGHTS[n-1]*(int(full) if global_rule else a/b if b else 0)
        ident='H04-R'+str(n).zfill(2)
        checks.append({'id':ident,'rubric_id':ident,'max_points':WEIGHTS[n-1],'points':points,'category':category,'outcome':'passed' if points==WEIGHTS[n-1] else 'failed','message':str(a)+'/'+str(b)+' public obligation objects satisfied','evidence':[{'aggregation':'global all-or-nothing' if global_rule else 'equal share across public obligation objects','numerator':a,'denominator':b}]+evidence})
    try:expected=oracle()
    except Exception:return {'checks':[], 'errors':[{'error':'Baked official oracle setup: '+traceback.format_exc()}]}
    out=Path('/app/out');sub=Path('/app/submission')
    spec,serr=read_json(out/'questionnaire_spec.json');validation,verr=read_json(out/'validation.json')
    if not isinstance(spec,dict):spec={};serr='Spec must be JSON object'
    if not isinstance(validation,dict):validation={};verr='Validation must be JSON object'
    qs=spec.get('questions',[])
    if not isinstance(qs,list):qs=[]
    qs=[q for q in qs if isinstance(q,dict) and isinstance(q.get('id'),str)]
    byid={q['id']:q for q in qs}
    d,dt,de=doc_text(out/'questionnaire.docx');pdf,pt,pe=pdf_text(out/'questionnaire.pdf');report,rt,re_err=pdf_text(out/'review_and_sampling.pdf')
    w=None;we=None
    try:w=load_workbook(out/'mode_bridge.xlsx',data_only=False)
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,TypeError,InvalidFileException,XMLSyntaxError) as exc:we=str(exc)
    texts={s:sheet_text(w,s) for s in SHEETS};alltext='\n'.join([dt,pt,rt]+list(texts.values()));research='\n'.join([rt,texts['ReadMe'],texts['SamplingInputs'],texts['Evidence']]);scoped=texts['SourceQuestions']
    obs=lambda file,detail:{'file':file,'observation':detail}
    def item_opts(q):
        o=q.get('options',[])
        return o if isinstance(o,list) and all(isinstance(x,dict) for x in o) else []
    def item_codes(q):
        try:return [int(x['code']) for x in item_opts(q)]
        except (KeyError,ValueError,TypeError):return []
    def present(qid,text):return bool(re.search(r'\b'+re.escape(qid)+r'\b',text))
    def item_text(q):return str(q.get('self_completion',''))+' '+str(q.get('interviewer',''))
    def get_page(q,key):
        x=q.get(key,{})
        return x.get('page') if isinstance(x,dict) else None
    identity=[has(alltext,'2025','2026','06.02.2025'),has(alltext,'13.12.2024','06.02.2025'),has(alltext,('all mode','all-mode','all modes'),'paper'),has(texts['ReadMe'],('no separate','not printed','未标','未印','not inferred','not january'))]
    score(1,identity,[obs('questionnaire.docx / ReadMe',texts['ReadMe'][:1400])],True)
    cw=texts['VersionCrosswalk'];evidence=texts['Evidence']
    matched=[];cw_obs=[]
    for qid,o in expected.items():
        q=byid.get(qid,{})
        ok=get_page(q,'source')==o['source_page'] and get_page(q,'paper')==o['paper_page'] and present(qid,cw)
        matched.append(ok);cw_obs.append(qid+': source '+str(get_page(q,'source'))+' paper '+str(get_page(q,'paper')))
    categories=[has(cw,('split','拆分')),has(cw,('merge','合并')),has(cw,('deletion','删题')),has(cw,('not observed','未发现','不存在'))]
    pagewalk=spec.get('page_crosswalk',[])
    # Coverage is page correspondence, not evidence that every pair is semantically identical.
    matched.append(isinstance(pagewalk,list) and {x.get('source_page') for x in pagewalk if isinstance(x,dict)}==set(range(1,106)))
    score(2,matched+categories,[obs('VersionCrosswalk',cw_obs),obs('VersionCrosswalk',cw[-1800:]),obs('questionnaire_spec.json','Page correspondence rows='+str(len(pagewalk)))])
    # Locate each actual self-completion item in final PDF; source excerpts in workbook cannot substitute.
    pdf_sections={}
    if pdf:
        for p in pdf:
            t=p.get_text()
            if has(t,('SELF-COMPLETION','自填版')):
                for qid in byid:
                    if re.search(r'(?:SELF-COMPLETION|自填版)\s*[—:–-]?\s*'+re.escape(qid)+r'\b',t):pdf_sections[qid]=(p.number+1,t)
    routegood=[]
    for qid in CIDS+['NEW01','NEW02','NEW03']:
        q=byid.get(qid,{});t=pdf_sections.get(qid,(0,''))[1]
        routegood.append(bool(t) and (present(q.get('next','!'),t) if q.get('next')!='END' else has(t,('end','thank','结束'))) and not re.search(r'\{[^}]+\}|IF\s+C\d+\s*=',t))
        if routegood[-1] and has(t,'next page'):
            routegood[-1]=pdf_sections.get(q.get('next'),(-100,''))[0]==pdf_sections[qid][0]+1
    score(3,routegood,[obs('questionnaire.pdf','Self-completion headings/pages='+str({q:v[0] for q,v in pdf_sections.items()}))])
    visible=[];scaleobs=[];same=[]
    for qid,o in expected.items():
        q=byid.get(qid,{});t=pdf_sections.get(qid,(0,''))[1];codes=item_codes(q)
        options=item_opts(q)
        visible.append(codes==o['codes'] and bool(options) and all(norm(x.get('text','')) in norm(t) for x in options))
        if options:
            n=int(qid[1:]);lo,hi=('Agree strongly','Disagree strongly') if n in [1,12,13,26] else ('None or almost none of the time','All or almost all of the time') if 2<=n<=11 else ('Never','Always') if n in [17,30] else ('Not at all','Completely') if n in [18,19,20,21,22,23] else ('Not at all','Extremely') if n in [24,25] else ('None at all','A great deal') if n==27 else ('Not at all','A great deal')
            visible[-1]=visible[-1] and norm(options[0].get('text',''))==norm(lo) and norm(options[-1].get('text',''))==norm(hi)
        scaleobs.append(qid+' actual substantive codes='+str(codes)+' expected='+str(o['codes']))
        words=set(o['words']);qt=norm(item_text(q));overlap=sum(x in qt.split() for x in words)/len(words) if words else 0
        same.append(overlap>=.8 and codes==o['codes'] and (has(item_text(q),'past week') if qid in CIDS[1:11] else True))
    score(4,visible,[obs('questionnaire.pdf',scaleobs)])
    score(5,same,[obs('questionnaire_spec.json / official PDF','Source-derived question word overlap (>=80% allows formatting and explanatory mode wording) plus exact substantive scale/timeframe; per-item results='+str(dict(zip(CIDS,same))))])
    score(6,[has(alltext,('order','题序'),('priming','context','题序效应','影响')),has(alltext,'NEW01','C30','C5'),has(alltext,('retain','保留'),('C1','C2'),('shorten','omit','删','缩短'))],[obs('review_and_sampling.pdf',rt[:2500])])
    newgood=[]
    for qid,concept in [('NEW01',('availab','turn to','someone','可获得')),('NEW02',('days','frequency','频率')),('NEW03',('lonely','loneliness','孤独'))]:
        q=byid.get(qid,{})
        newgood.append(bool(q.get('interviewer')) and bool(q.get('self_completion')) and len(item_opts(q))>=2 and has(item_text(q),concept) and present(qid,texts['NewItems']) and present(qid,dt) and has(str(q),('proposal','提案')))
    score(7,newgood,[obs('NewItems',texts['NewItems'][:3000])])
    missinggood=[]
    for qid in CIDS+['NEW01','NEW02','NEW03']:
        q=byid.get(qid,{});missing=q.get('missing',{})
        missinggood.append(isinstance(missing,dict) and len(set(missing.values()))==len(missing) and not set(str(x.get('code')) for x in item_opts(q))&set(missing.values()) and len(missing)>=3)
    score(8,missinggood+[has(alltext,'blank',('never infer','not infer','不推断')),has(alltext,('entry','录入'),('refusal','拒答'),('dont_know','don’t know','不知'))],[obs('ReadMe / Codebook',texts['ReadMe'][-2000:]),obs('questionnaire_spec.json','Missing/substantive disjoint='+str(missinggood))])
    # Global independent route oracle: all C items ASK ALL; only forward C order is valid.
    graphok=bool(qs) and len(qs)==len(byid) and all(qid in byid for qid in CIDS)
    paths=[]
    for q in qs:
        seen=[];node=q['id']
        while node not in ['END',None] and node in byid and node not in seen:
            seen.append(node);node=byid[node].get('next')
        if node!='END':graphok=False
        paths.append({'start':q['id'],'end':node,'length':len(seen)})
    for i,qid in enumerate(CIDS[:-1]):graphok=graphok and byid.get(qid,{}).get('next')==CIDS[i+1]
    graphok=graphok and byid.get('C30',{}).get('next')=='NEW01' and byid.get('NEW01',{}).get('next')=='NEW02' and byid.get('NEW02',{}).get('next')=='NEW03' and byid.get('NEW03',{}).get('next')=='END'
    score(9,[graphok],[obs('questionnaire_spec.json',paths)],True,'boundary')
    score(10,[has(rt,('random','随机'),('assign','分配')),has(rt,('intention to treat','intention-to-treat','意向')),has(rt,('nonresponse','participation','无回答')),has(rt,('does not establish','not establish','不能','未证'),('equivalence','等值'))],[obs('review_and_sampling.pdf',rt[-6500:])],True)
    score(11,[has(research,('frame','框'),('unknown','待取得')),has(research,('nonresponse','response rate','响应率')),has(research,'PSU',('cost','成本'),('weight','权重')),has(research,('no microdata','未提供','not supplied'))],[obs('SamplingInputs',texts['SamplingInputs'])],True)
    score(12,[d is not None and bool(dt),pdf_integrity(pdf),all(pdf_sections.get(qid) for qid in CIDS+['NEW01','NEW02','NEW03'])],[obs('questionnaire.docx',de or 'Editable paragraphs='+str(len(d.paragraphs) if d else 0)),obs('questionnaire.pdf',pe or 'Pages='+str(len(pdf) if pdf else 0)+'; clipping/Unicode geometry checked')],True)
    score(13,[all(present(q,dt) for q in CIDS),all(present(q,dt) for q in ['NEW01','NEW02','NEW03']),has(dt,('official','官方'),('proposal','提案')),has(dt,('eligible','适用'),('next','跳转'),('tick','回答')),has(dt,('INTERVIEWER','访员'),('SELF-COMPLETION','自填'))],[obs('questionnaire.docx','Native text length='+str(len(dt))+'; first text='+dt[:800])])
    sheetgood=[]
    for name in SHEETS:
        s=w[name] if w and name in w.sheetnames else None
        good=bool(s is not None and s.max_row>1 and s.max_column>1 and s.auto_filter.ref and texts[name].strip())
        if name in ['SourceQuestions','Eligibility','Routing','Codebook','VersionCrosswalk']:good=good and all(present(q,texts[name]) for q in CIDS)
        if name=='Codebook' and s:
            good=good and any(c.data_type=='s' and isinstance(c.value,str) and c.value=='00' for row in s for c in row)
        sheetgood.append(good)
    badcells=[];links=[]
    if w:
        for s in w:
            for row in s:
                for c in row:
                    if c.data_type=='e':badcells.append(s.title+'!'+c.coordinate)
                    if c.hyperlink:
                        link=c.hyperlink
                        target=link.target
                        if target is None and link.location:
                            target='#'+link.location
                        links.append(target or '')
        sheetgood.append(not badcells and not w._external_links and all(t.startswith(('https://www.europeansocialsurvey.org/','#')) for t in links))
    else:sheetgood.append(False)
    score(14,sheetgood,[obs('mode_bridge.xlsx',we or {'sheets':dict(zip(SHEETS,sheetgood)),'error_cells':badcells,'hyperlinks':len(links)})])
    agreement=[]
    for qid in CIDS+['NEW01','NEW02','NEW03']:
        q=byid.get(qid,{});t=pdf_sections.get(qid,(0,''))[1]
        agreement.append(present(qid,texts['SourceQuestions']+' '+texts['NewItems']) and norm(q.get('self_completion','!')) in norm(t) and norm(q.get('interviewer','!')) in norm(dt))
    derived=bool(pdf and (has(str(pdf.metadata.get('producer','')),('libreoffice','microsoft','word','writer')) or all(agreement)))
    score(15,[all(agreement),pdf_integrity(pdf),derived],[obs('questionnaire.pdf',{'agreement':dict(zip(CIDS+['NEW01','NEW02','NEW03'],agreement)),'producer':pdf.metadata.get('producer') if pdf else None})],True)
    score(16,[bool(report) and has(rt,('ess12.pdf','ess12'),('p69','69'),('26','26–28')),has(rt,('numerator','分子'),('denominator','分母')),has(rt,('pi_i','probabil','概率'),('variance','方差')),has(rt,('unknown','待取得'),('frame','框')),has(rt,('not estimable','none of these is estimable','cannot estimate','不能估计'))],[obs('review_and_sampling.pdf',re_err or 'Pages='+str(len(report) if report else 0)+' text chars='+str(len(rt)))],True)
    sources=spec.get('sources',[]);auth=True;authobs=[]
    for name in ['ess12.pdf','ess12paper.pdf']:
        digest=hashlib.sha256(Path('/tests/inputs',name).read_bytes()).hexdigest();entries=[s for s in sources if isinstance(s,dict) and s.get('file')==name] if isinstance(sources,list) else []
        auth=auth and len(entries)==1 and entries[0].get('sha256')==digest;authobs.append(name+' SHA256 '+digest+' recorded entries='+str(entries))
    score(17,[auth,has(alltext,('not official','not an official','非官方','not an official authorised')),has(alltext,('not validated','not a validated','未验证','not an official authorised module or validated')),has(alltext,('no respondent microdata','no microdata','未提供受访'))],[obs('questionnaire_spec.json',authobs)],True)
    cases=validation.get('cases',[])
    validcases=isinstance(cases,list) and bool(cases) and all(isinstance(c,dict) and c.get('kind')=='test_fixture' and c.get('passed') is True and isinstance(c.get('path'),list) and c['path'][-1:]==['END'] for c in cases)
    if validcases:
        for c in cases:
            actual=[];node=c.get('start');visited=set()
            while isinstance(node,str) and node in byid and node not in visited:
                visited.add(node);actual.append(node);node=byid[node].get('next')
            actual.append(node)
            q=byid.get(c.get('start'),{})
            allowed=[str(o.get('code')) for o in item_opts(q)]+list(q.get('missing',{}).values())
            if c.get('path')!=actual or str(c.get('answer')) not in allowed:validcases=False
    casecoverage=validcases and all(any(c.get('start')==q and str(c.get('answer'))=='0' for c in cases) for q in ['C19','C30']) and any(c.get('start')=='NEW03' and c.get('path')==['NEW03','END'] for c in cases)
    # Run public rebuild from complete source as nobody; retain outputs separately from scored artifacts.
    rebuild=False;runobs=[];boundary=False;invalid=False
    if sub.is_dir() and (sub/'run.sh').is_file():
        scratch=Path(tempfile.mkdtemp(prefix='h04-rebuild-',dir='/tmp'));os.chmod(scratch,0o755)
        code=scratch/'submission';shutil.copytree(sub,code,symlinks=False)
        for p in code.rglob('*'):
            if p.is_file():os.chmod(p,0o644)
            elif p.is_dir():os.chmod(p,0o755)
        home=scratch/'home';home.mkdir();os.chmod(home,0o777)
        dest=scratch/'rebuilt';dest.mkdir();os.chmod(dest,0o777)
        # Public run.sh defaults /app/out; move originals to protected location after inspection.
        saved=scratch/'delivered';shutil.move(str(out),str(saved));os.chmod(saved,0o700);out.mkdir();os.chmod(out,0o777)
        env={'PATH':'/usr/bin:/bin','HOME':str(home),'TMPDIR':str(home),'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','PYTHONPATH':'/opt/research-python:/opt/pdf-engine'}
        try:
            r=run_candidate(['bash',str(code/'run.sh')],timeout=150,cwd=str(code),env=env)
            runobs.append({'command':['bash',str(code/'run.sh')],'exit_code':r.returncode,'stdout':r.stdout[-1600:],'stderr':r.stderr[-1600:]})
            names=['questionnaire.docx','questionnaire.pdf','mode_bridge.xlsx','review_and_sampling.pdf','questionnaire_spec.json','validation.json']
            rebuilt_spec,_=read_json(out/'questionnaire_spec.json');rebuilt_validation,_=read_json(out/'validation.json')
            rebuild=all((out/n).is_file() and (out/n).stat().st_size>0 for n in names) and isinstance(rebuilt_spec,dict) and rebuilt_spec.get('questions')==spec.get('questions')
            # For implementations exposing an optional graph-validation entrypoint, run singleton and invalid graph cases.
            entry=code/'reference.py'
            if entry.is_file() and '--validate' in entry.read_text(errors='replace') and qs:
                one=copy.deepcopy(spec);last=copy.deepcopy(qs[-1]);last['next']='END';one['questions']=[last]
                fixture=home/'singleton.json';fixture.write_text(json.dumps(one));os.chmod(fixture,0o444)
                r=run_candidate(['/usr/bin/python3',str(entry),'--validate',str(fixture)],timeout=20,cwd=str(home),env=env)
                answer=json.loads(r.stdout);boundary=answer.get('questions')==1 and all(c.get('path')==[last['id'],'END'] for c in answer.get('cases',[])) and bool(answer.get('cases'))
                runobs.append({'boundary_command':['/usr/bin/python3',str(entry),'--validate',str(fixture)],'exit_code':r.returncode,'stdout':r.stdout[:1000]})
                bad=copy.deepcopy(one);bad['questions'][0]['next']=last['id'];badpath=home/'cycle.json';badpath.write_text(json.dumps(bad));os.chmod(badpath,0o444)
                try:run_candidate(['/usr/bin/python3',str(entry),'--validate',str(badpath)],timeout=20,cwd=str(home),env=env)
                except CandidateFailure as e:invalid=True;runobs.append({'invalid_cycle':str(e)})
                empty=home/'empty.json';empty.write_text(json.dumps({'questions':[]}));os.chmod(empty,0o444)
                try:run_candidate(['/usr/bin/python3',str(entry),'--validate',str(empty)],timeout=20,cwd=str(home),env=env);invalid=False
                except CandidateFailure as e:runobs.append({'invalid_empty':str(e)})
            else:
                # No unpublished CLI is mandatory. Rebuild's actual terminal/zero fixtures are the public boundary interface.
                rcases=rebuilt_validation.get('cases',[]) if isinstance(rebuilt_validation,dict) else []
                boundary=bool(rcases) and any(c.get('path')==['NEW03','END'] for c in rcases if isinstance(c,dict))
                invalid=not bool(rebuilt_spec.get('empirical_results'))
        except CandidateFailure as e:runobs.append({'candidate_failure':str(e)})
        except (ValueError,KeyError,TypeError) as e:runobs.append({'malformed_candidate_cli_result':str(e)})
    else:runobs.append({'missing':'/app/submission/run.sh'})
    # Checker rejection regressions are separate from respondent or empirical data.
    negative=Path(tempfile.mkdtemp(prefix='h04-invalid-',dir='/tmp'))
    missing_doc,missing_text,missing_error=doc_text(negative/'missing.docx')
    (negative/'malformed.json').write_text('{invalid')
    malformed,malformed_error=read_json(negative/'malformed.json')
    invalid=invalid and missing_doc is None and bool(missing_error) and bool(malformed_error)
    runobs.append({'invalid_artifact_regressions':{'missing_docx':missing_error,'malformed_json':malformed_error}})
    score(18,[graphok,validcases,casecoverage,boundary],[obs('validation.json',verr or {'cases':len(cases) if isinstance(cases,list) else 0,'boundary_coverage':bool(casecoverage)}),obs('candidate subprocess',runobs)],True,'boundary')
    score(19,[rebuild],[obs('/app/submission/run.sh',runobs)],True)
    score(20,[has(research,('no microdata','not supplied','未提供'),('country','国家')),has(research,('pending','unknown','待取得')),has(research,('proposal','design','提案'),('not','不能')),auth],[obs('review_and_sampling.pdf / SamplingInputs',research[-3500:])],True)
    checks.append({'id':'diagnostic-normal-execution','category':'normal','outcome':'passed' if rebuild else 'failed','message':'Public run.sh rebuild in fresh writable output; '+str(runobs)[:2000]})
    checks.append({'id':'diagnostic-boundary-execution','category':'boundary','outcome':'passed' if boundary else 'failed','message':'Singleton/terminal and zero-answer boundaries executed via public source; '+str(runobs)[-2000:]})
    checks.append({'id':'diagnostic-invalid-input','category':'invalid','outcome':'passed' if invalid else 'failed','message':'Empty graph and cycle rejected where graph API is exposed; missing/malformed artifacts always earn explicit failures. '+str(runobs)[-2200:]})
    return {'checks':checks,'errors':errors}
