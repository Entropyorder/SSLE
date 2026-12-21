"""Independent document/source audit. Candidate code is executed only as nobody.
Local object ratios are computed within each criterion; no golden files are used.
"""
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import subprocess
import zipfile
from docx.opc.exceptions import PackageNotFoundError
from lxml.etree import XMLSyntaxError
from openpyxl.utils.exceptions import InvalidFileException
import fitz
from docx import Document
from openpyxl import load_workbook
from verifier_runtime import run_candidate, CandidateFailure

WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
SHEETS=['ReadMe','SourceQuestions','Eligibility','Routing','Codebook','NewItems','VersionCrosswalk','SamplingInputs','Estimands','Evidence']
ORIGINALS=Path('/app/materials/material/originals')
SCOPE={'PH','BR','CF','MH','HC','AC','EX','IV'}
HEADING=re.compile(r'\b([A-Z]{2}\d{3}[a-z]?_[A-Za-z][\w]*)\s*\(')


def text(value):
    if isinstance(value,str): return value
    return json.dumps(value,ensure_ascii=False,default=str)

def has(value,pattern): return bool(re.search(pattern,text(value),re.I))

def ids(value): return set(re.findall(r'\b(?:[A-Z]{2}\d{3}[a-z]?|NEW0[123])\b',text(value).replace('_',' ')))

def pdfread(path):
    # PyMuPDF uses its own FileNotFoundError, not Python's OSError subclass.
    if not path.is_file():
        raise FileNotFoundError(str(path))
    with fitz.open(path) as doc:
        pages=[p.get_text() for p in doc]
        bounds=[]
        # Inspect the real text geometry and rasterize every page at low resolution.
        for i,p in enumerate(doc):
            p.get_pixmap(matrix=fitz.Matrix(.25,.25),alpha=False)
            for block in p.get_text('dict')['blocks']:
                for line in block.get('lines',[]):
                    for span in line['spans']:
                        b=span['bbox'];r=p.rect
                        if b[0]<-1 or b[1]<-1 or b[2]>r.width+1 or b[3]>r.height+1: bounds.append(i+1)
        return '\n'.join(pages),{'pages':len(pages),'clipped_pages':sorted(set(bounds)),'nonempty_pages':sum(bool(p.strip()) for p in pages)}


def source_index():
    result={}; full={}
    for lang in ['en','de']:
        with fitz.open(ORIGINALS/f'share9_{lang}.pdf') as d: pages=[p.get_text(sort=True) for p in d]
        alltext=''; offsets=[]
        for i,p in enumerate(pages,1): offsets.append((len(alltext),i));alltext+=p+'\n'
        index={}
        starts=list(HEADING.finditer(alltext))
        for i,m in enumerate(starts):
            short=m[1].split('_')[0]
            if short[:2] not in SCOPE: continue
            block=alltext[m.start():starts[i+1].start() if i+1<len(starts) else len(alltext)]
            if short not in index: index[short]={'name':m[1],'page':max(n for o,n in offsets if o<=m.start()),'block':block}
        result[lang]=index;full[lang]=alltext
    return result,full


def evaluate(output_dir):
    logs=Path(output_dir); checks=[]; diagnostics=[]
    root=Path('/app/out'); submission=Path('/app/submission')
    # Artifact transfer preserves declared absolute container paths.
    errors=[]
    def get(label,fn,default):
        try: return fn()
        except (OSError, ValueError, zipfile.BadZipFile, PackageNotFoundError,
                fitz.FileDataError, fitz.EmptyFileError, XMLSyntaxError, InvalidFileException) as e:
            diagnostics.append(label+': '+type(e).__name__+': '+str(e)[:500]);return default
    spec=get('spec',lambda:json.loads((root/'questionnaire_spec.json').read_text()),{})
    valid=get('validation',lambda:json.loads((root/'validation.json').read_text()),{})
    for label, value in [('spec', spec), ('validation', valid)]:
        if not isinstance(value, dict):
            diagnostics.append(label+': candidate JSON must be an object')
    spec=spec if isinstance(spec,dict) else {}
    valid=valid if isinstance(valid,dict) else {}
    doc=get('Word',lambda:Document(root/'questionnaire.docx'),None)
    word='\n'.join(p.text for p in doc.paragraphs) if doc else ''
    if doc:
        word+='\n'+'\n'.join(' | '.join(c.text for c in row.cells) for table in doc.tables for row in table.rows)
    qpdf,qpmeta=get('questionnaire PDF',lambda:pdfread(root/'questionnaire.pdf'),('',{}))
    method,mpmeta=get('methods PDF',lambda:pdfread(root/'review_and_sampling.pdf'),('',{}))
    wb=get('workbook',lambda:load_workbook(root/'share_proxy_eligibility.xlsx',data_only=False),None)
    rows={s:[list(row) for row in wb[s].values] for s in wb.sheetnames} if wb else {}
    excel=text(rows);allcontent=word+'\n'+method+'\n'+excel+'\n'+text(spec)
    questions=spec.get('questions',[]) if isinstance(spec,dict) else []
    if not isinstance(questions,list): questions=[]
    questions=[q for q in questions if isinstance(q,dict)]
    byid={str(q.get('id',q.get('name',''))).split('_')[0]:q for q in questions}
    sources,sourcefull=source_index()  # a failure in immutable fixtures is a verifier error
    expected=sources['en'];official=set(expected);observed=official&set(byid)
    # Fail closed as a verifier error if a private baked fixture is absent or the
    # extraction no longer reaches the actual source records used below.
    required={'PH006','PH061','CF719','CF840','CF003'}
    if not required <= official:
        raise RuntimeError('Baked EN source fixture missing records: '+str(sorted(required-official)))
    if not all(code in expected['PH006']['block'] for code in ['96','1.']):
        raise RuntimeError('Baked PH006 fixture does not contain the exclusive-none and disease options')
    def sheet(s): return rows.get(s,[])
    def add(n,objects,message,global_ok=True):
        # Each object is (description, predicate, factual details).
        good=sum(bool(x[1]) for x in objects);total=len(objects)
        fraction=good/total if total else 0
        if not global_ok: fraction=0
        evidence=[{'object':x[0],'satisfied':bool(x[1]),'observed':text(x[2])[:1000]} for x in objects]
        if not evidence:evidence=[{'observed':'No applicable required object was supplied','satisfied':False}]
        evidence.append({'aggregation':'public local-object fraction, gated by global obligation',
                         'numerator':good, 'denominator':total, 'global_ok':bool(global_ok),
                         'awarded_fraction':fraction})
        checks.append({'id':f'H18-R{n:02d}','rubric_id':f'H18-R{n:02d}','max_points':WEIGHTS[n-1],'points':round(WEIGHTS[n-1]*fraction,6),'category':'domain' if n<=12 else 'deliverable','outcome':'passed' if fraction==1 else 'failed','message':message+f' ({good}/{total} local objects; global obligation={global_ok})','evidence':evidence})
    def item(identifier,pattern,field=None):
        q=byid.get(identifier,{})
        return has(q.get(field,'') if field else q,pattern)
    def page_ok(identifier):
        q=byid.get(identifier,{})
        return q.get('page')==expected[identifier]['page'] and has(q,r'share9_en|paperversion_en')
    def source_role(i):
        if i.startswith('IV') or i in {'PH054','BR017','HC063','CF017','CF018','CF719','CF854','CF855','MH032','AC740','EX023','EX024'}: return 'observer'
        if i.startswith('CF') and 840<=int(i[2:5])<=853: return 'proxy'
        if i[:2] in {'CF','MH','AC','EX'}: return 'self'
        return 'mixed'
    rolepatterns={'observer':r'interviewer|访员','proxy':r'proxy|代理','self':r'no proxy|non.proxy|不.*代理|禁止代理|仅本人|本人.*禁|do not substitute proxy','mixed':r'proxy|代理'}
    identity=all(has(allcontent,p) for p in [r'target_person|目标个人|本人身份',r'answer_role|回答角色|回答者',r'proxy_person|代理身份',r'interviewer_observation|访员观察|访员判断'])
    def role_ok(i):
        q=byid.get(i,{})
        # Read editorial metadata rather than allowing a copied source paragraph
        # mentioning 'proxy' to conceal an incorrect eligibility declaration.
        declaration=text({k:q.get(k) for k in ['role','proxy_rule','answer_role','respondent_role']})
        kind=source_role(i)
        if not has(declaration,rolepatterns[kind]): return False
        if kind=='self' and has(q.get('role',''),r'^proxy$|self.or.proxy|mixed'): return False
        return True
    add(1,[(i,role_ok(i),byid.get(i,{}).get('role')) for i in sorted(official)],'Separate target, answerer, proxy and interviewer observations; compare each actual source item role',identity)
    add(2,[(i,role_ok(i) and bool(byid.get(i,{}).get('proxy_rule')) and page_ok(i),{'rule':byid.get(i,{}).get('proxy_rule'),'page':byid.get(i,{}).get('page'),'source_page':expected[i]['page']}) for i in sorted(official)],'Item-level proxy permissions and locatable sources, including CF private proxy exception')
    subjective={i for i in official if i[:2] in {'MH','AC'} and source_role(i)=='self'}|({'NEW03'} if 'NEW03' in byid else {'NEW03'})
    separation=has(allcontent,r'不合并|不进入本人|separate.*measurement|separate.*informant|不能.*代理.*同一')
    add(3,[(i,item(i,r'no proxy|non.proxy|not.*proxy|代理.*不|不得.*代理|代理不得|do not substitute proxy|禁止代理'),byid.get(i,{}).get('proxy_rule')) for i in sorted(subjective)],'Subjective self scales and proposed personal preference cannot be proxy substitutes',separation)
    linkobjects=[('CV roles',has(method,r'CV.*proxy|CV.*代理') and has(method,r'家庭外|outside'),method[:2200]),('household/member linkage',has(allcontent,r'MN002_Person|RespId|家庭标识') and has(method,r'成员|member'),method[:2200]),('source-backed household guard',has(allcontent,r'MN024_NursingHome') and has(method,r'coverscreen|share9_cover'), 'MN024_NursingHome is present in supplied EN source: '+str('MN024_NursingHome' in sourcefull['en'])),('raw key gap',has(method,r'字典|dictionary') and has(method,r'未.*提供|待取得|pending|not.*provided'), 'CV screenshots do not supply a machine-readable key dictionary')]
    add(4,linkobjects,'Document known CV/main identities and source fields; disclose unsupported physical-key mapping rather than inventing it')
    add(5,[('under-50 partners',has(method,r'不足50|under.50|age<50') and has(method,r'伴侣|partner') and has(method,r'不.*删除|不得.*删除|保留|retain'),method[:2600]),('PH061 boundary',item('PH061',r'<=\s*75|≤\s*75') and item('PH061',r'MN024_NursingHome'),byid.get('PH061',{}).get('eligibility')),('national eligibility gap',has(method,r'国家.*(待取得|待.*手册)|国家.*(规则|队列).*待|national.*pending'),method[-3000:])],'Source-based age/item boundaries versus sample eligibility')
    comparison=sheet('VersionCrosswalk')
    add(6,[('country birth',has(allcontent,r'United Kingdom') and has(allcontent,r'Bundesrepublik|德国'), 'DN004 country-specific text'),('school categories',has(allcontent,r'Country specific category') and has(allcontent,r'DN010'), 'DN010 actual national categories versus generic placeholders'),('units',has(allcontent,r'stone|英石') and has(allcontent,r'公斤|kg|Kilogramm') and has(allcontent,r'PH012'), 'PH012 source units'),('paired source evidence',all(has(comparison,i) for i in ['DN004','DN010','PH012']) and has(comparison,r'de|DE|德国'), str(len(comparison))+' crosswalk rows')],'Actual EN/DE comparisons; no official Chinese or historical revision claims',has(allcontent,r'不是官方中文版|非官方中文|not.*official.*Chinese') and not has(allcontent,r'已完成历史修订比较|官方授权中文版'))
    add(7,[('non-diagnostic interpretation',has(method,r'不是.*诊断|不作.*诊断|not.*diagnos'),method[:1800]),('context/observer distinct',all(i in observed for i in ['CF017','CF018','IV008']), sorted(observed&{'CF017','CF018','IV008'})),('physical drawing exception',has(allcontent,r'physical reasons|身体原因') and has(method,r'代码7|code.?7'), 'CF830/831 physical impossibility is not incorrect test performance')],'Screening, proxy reports and observations do not establish clinical diagnosis')
    new=[q for q in questions if str(q.get('id','')).startswith('NEW')]
    add(8,[(i,i in byid and item(i,topic) and item(i,r'不.*(降低|影响|改变).*资格|保留.*资格|不.*入组筛选') and bool(byid[i].get('options')) and bool(byid[i].get('recall')),byid.get(i,{}).get('official_text','missing')) for i,topic in [('NEW01',r'辅助|assistance'),('NEW02',r'数字|digital'),('NEW03',r'本人|self')]],'Exactly three complete accessibility/preference proposals, not a low-ability exclusion',len(new)==3 and {q.get('id') for q in new}=={'NEW01','NEW02','NEW03'})
    add(9,[(s,has(allcontent,s+'|'+cn),text(spec.get('missing_states',{}))) for s,cn in [('not_asked','未问'),('cannot_answer','不能答'),('proxy_not_allowed','代理不允许|代理禁答'),('refusal','拒答')]],'Distinct non-numeric missing states; do not silently assign unofficial numeric codes')
    add(10,[('coverage boundary',has(method,r'不能.*证明.*(覆盖|机构)|不.*证明.*机构|not.*prove.*coverage'),method[:6000]),('frame gap',has(method,r'机构.*(框|覆盖).*待|待.*机构|institution.*pending'),method[:6000])],'Nursing-home questionnaire paths are not proof of frame coverage')
    add(11,[('unknown parameters',all(has(method,p) for p in ['PSU',r'待取得|pending',r'框N|frame',r'响应率|response rate',r'成本|cost',r'权重|weight']),method[:6000]),('probability/weight formulas',has(method,r'pi_i|π') and has(method,r'1\s*/\s*pi|1/π') and has(method,r'calibration|校准') and has(method,r'方差|variance'),method[:6000]),('no final numeric weights',has(method,r'不生成.*权重|没有.*权重|no.*final.*weight|不可.*计算') and not any(c.data_type=='n' and c.value not in (None,0) for row in (wb['SamplingInputs'] if wb and 'SamplingInputs' in wb.sheetnames else []) for c in row[1:2]), 'SamplingInputs actual numeric value cells examined')],'Symbolic sampling design with unidentified actual values; no invented final weight table')
    add(12,[('Excel '+i,has(sheet('Eligibility'),i) and has(sheet('SourceQuestions'),i) and item(i,r'proxy|代理|interviewer|访员'),byid.get(i,{}).get('proxy_rule','missing')) for i in sorted(official)]+[('Word role prompts',has(word,r'角色|role') and has(word,r'proxy|代理'),word[:1200]),('PDF estimand boundary',has(method,r'分母|denominator') and has(method,r'代理.*(不|禁|分)|proxy.*(not|separate)'),method[:1600])],'Consistent cross-office proxy treatment and estimand boundary')
    wordids=ids(word)
    add(13,[(i,i in wordids and (i.startswith('NEW') or has(word,re.escape(expected[i]['name']))), 'editable Word ID present='+str(i in wordids)) for i in sorted(official|{'NEW01','NEW02','NEW03'})]+[('usable introduction and recording',has(word,r'引导|知情同意|consent') and has(word,r'answer|记录|答案') and has(word,r'官方摘录|official') and has(word,r'新编|proposal'),word[:1200])],'Editable paragraphs/tables with actual question blocks, options and routing, not image-only advice',bool(doc) and not (doc and len(doc.inline_shapes)>len(doc.paragraphs)))
    add(14,[(s,s in rows and len(rows[s])>1 and bool(wb[s].auto_filter.ref) and any(any(v is not None for v in row) for row in rows[s][1:]), {'rows':len(rows.get(s,[])),'filter':str(wb[s].auto_filter.ref) if wb and s in wb.sheetnames else None}) for s in SHEETS]+[('actual item coverage',official<=ids(sheet('SourceQuestions')), {'required':len(official),'found':len(official&ids(sheet('SourceQuestions')))}),('numeric actual codes',bool(wb) and any(type(v) is int for row in sheet('Codebook')[1:] for v in row), 'Codebook native numeric cells'),('no external links/formula errors',bool(wb) and not wb._external_links and not any(c.data_type=='e' for ws in wb for row in ws for c in row),'native workbook external links and error cell scan')],'Ten populated filterable sheets, typed codes and independently derived source coverage')
    # Re-export the CURRENT Word ourselves: no reliance on candidate conversion claims.
    export_ok=False;export_note='No current Word'; scratch=Path(tempfile.mkdtemp(prefix='h18-check-',dir='/tmp'));scratch.chmod(0o755)
    if doc:
        export=scratch/'export';export.mkdir();os.chown(export,65534,65534);export.chmod(0o755)
        copy=scratch/'questionnaire.docx';shutil.copyfile(root/'questionnaire.docx',copy);copy.chmod(0o644)
        try:
            result=run_candidate(['libreoffice','-env:UserInstallation=file://'+str(export/'profile'),'--headless','--convert-to','pdf','--outdir',str(export),str(copy)],timeout=80,cwd=str(export),env={**os.environ,'HOME':str(export)})
            fresh,fmeta=pdfread(export/'questionnaire.pdf')
            normalize=lambda s:re.sub(r'\s+','',s)
            export_ok=normalize(fresh)==normalize(qpdf) and bool(qpdf)
            export_note={'command':result.args,'exit':result.returncode,'pages':fmeta,'normalized_text_equal':export_ok}
        except (CandidateFailure,OSError,RuntimeError,ValueError) as e: export_note=str(e)
    pdfids=ids(qpdf);excelids=ids(sheet('SourceQuestions'))|ids(sheet('NewItems'))
    add(15,[('Word to PDF content',export_ok,export_note),('real rendering and bounds',bool(qpmeta) and not qpmeta.get('clipped_pages') and qpmeta.get('pages')==qpmeta.get('nonempty_pages'),qpmeta),('cross-artifact question IDs',bool(wordids) and (official|{'NEW01','NEW02','NEW03'})<=pdfids and official<=excelids, {'Word':len(wordids),'PDF':len(pdfids),'Excel':len(excelids)}),('paper branches',all(has(qpdf,i) for i in ['CF719','CF840','PH061','NEW03']) and has(qpdf,r'IF|如果|条件') and has(qpdf,r'END|结束'),qpdf[:500])],'Current Word conversion, rasterization, clipping and paper-path/ID consistency',bool(qpdf) and bool(word))
    add(16,[(label,has(method,p),method[:2000] if label=='sources' else 'Matched='+str(has(method,p))) for label,p in [('sources',r'share9_en.pdf.*p\.|PDF.*页'),('numerator',r'分子|numerator'),('denominator',r'分母|denominator'),('unit',r'抽样单位|单位|household'),('weights',r'pi_i|π'),('variance',r'方差|variance'),('gaps',r'待取得|pending'),('future validation not claimed',r'未实施|未开展|not.*implemented'),('design rationale',r'取舍|理由|而非|不等于')]],'Substantive methods PDF with evidence, estimands, design limits and honest future work',bool(mpmeta) and not mpmeta.get('clipped_pages'))
    manifest=json.loads(Path('/app/materials/material/source_manifest.json').read_text())
    hashes={f['filename']:hashlib.sha256((ORIGINALS/f['filename']).read_bytes()).hexdigest() for f in manifest['files']}
    declared=spec.get('input_hashes',{})
    provenance=bool(questions) and has(allcontent,r'SHARE') and all(hashes[f['filename']]==f['sha256'] for f in manifest['files']) and (not declared or declared==hashes)
    add(17,[('proposal identity',len(new)==3 and all(has(q,r'proposal|提案|新编') and has(q,r'未验证|unvalidated|研究设计') for q in new),[q.get('id') for q in new]),('attribution and limits',has(allcontent,r'SHARE') and has(allcontent,r'不.*授权|不构成.*许可|not.*authoriz|非官方'),word[:1200]),('input byte provenance',provenance,{'independent_hashes':hashes,'declared':declared})],'Official provenance and three research proposals, not fabricated collected or validated data',provenance)
    # Execute candidate in an owned scratch tree outside protected tests/logs.
    runlog=[];rebuild_ok=False;rebuilt_spec={};rebuilt_validation={};case_results=[];invalid_rejected=False
    runroot=scratch/'candidate';runroot.mkdir();os.chown(runroot,65534,65534);runroot.chmod(0o755)
    src=runroot/'submission';dest=runroot/'out'
    if submission.is_dir():
        shutil.copytree(submission,src,symlinks=False)
        for p in [src,*src.rglob('*')]:
            os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() or p.suffix in ['.sh','.py'] else 0o644)
        dest.mkdir();os.chown(dest,65534,65534)
        entry=src/'run.sh'
        if entry.is_file():
            env={**os.environ,'HOME':str(runroot),'TMPDIR':str(runroot)}
            try:
                proc=run_candidate([str(entry),'--materials','/app/materials','--out',str(dest)],timeout=110,cwd=str(runroot),env=env)
                names=['questionnaire.docx','questionnaire.pdf','share_proxy_eligibility.xlsx','review_and_sampling.pdf','questionnaire_spec.json','validation.json']
                rebuild_ok=all((dest/n).is_file() and (dest/n).stat().st_size for n in names)
                runlog.append({'kind':'test_fixture','command':proc.args,'exit':proc.returncode,'stdout':proc.stdout[-2000:],'rebuilt_all':rebuild_ok})
                if rebuild_ok:
                    rebuilt_spec=json.loads((dest/'questionnaire_spec.json').read_text());rebuilt_validation=json.loads((dest/'validation.json').read_text())
                    # Meaningful boundary fixtures; values are independently taken from PH061 p49 and CF719 p66.
                    for case,want in [({'age':65},True),({'age':75},True),({'age':76},False),({'age':75,'home':'nursing'},False),({'age':49,'role':'proxy'},True)]:
                        f=runroot/'case.json';f.write_text(json.dumps(case));f.chmod(0o644)
                        try:
                            p=run_candidate([str(entry),'--case',str(f)],timeout=8,cwd=str(runroot),env=env);r=json.loads(p.stdout)
                            ok=r.get('PH061_asked') is want
                            if case.get('role')=='proxy':ok=ok and r.get('MH_status')=='proxy_not_allowed' and 'CF840' in r.get('CF_route',[]) and 'CF003' not in r.get('CF_route',[])
                            case_results.append({'kind':'test_fixture','input':case,'expected_PH061':want,'output':r,'correct':ok,'exit':p.returncode})
                        except (CandidateFailure,ValueError) as e:
                            case_results.append({'kind':'test_fixture','input':case,'correct':False,'failure':str(e)})
                    bad=runroot/'invalid.json';bad.write_text(json.dumps({'age':60,'diseases':[96,1]}));bad.chmod(0o644)
                    try:
                        p=run_candidate([str(entry),'--case',str(bad)],timeout=8,cwd=str(runroot),env=env)
                        invalid_rejected=has(p.stdout,r'error|invalid|reject')
                        runlog.append({'kind':'test_fixture','invalid_input':'PH006 [96,1]','exit':p.returncode,'stdout':p.stdout[-500:],'rejected':invalid_rejected})
                    except CandidateFailure as e:
                        invalid_rejected='exited' in str(e) and 'timed out' not in str(e)
                        runlog.append({'kind':'test_fixture','invalid_input':'PH006 [96,1]','failure':str(e),'rejected':invalid_rejected})
            except (CandidateFailure,ValueError,OSError) as e:runlog.append({'command':str(entry),'failure':str(e)})
    # Alternate valid APIs are accepted when fresh executable validation records
    # the same independently checked input/output boundaries instead of --case.
    recorded=rebuilt_validation.get('paths',[]) if isinstance(rebuilt_validation,dict) else []
    for record in case_results:
        if not record['correct']:
            for v in recorded:
                r=v.get('result',{});c=v.get('input',{})
                if c==record['input'] and v.get('kind')=='test_fixture' and r.get('PH061_asked') is record['expected_PH061']:
                    if c.get('role')!='proxy' or (r.get('MH_status')=='proxy_not_allowed' and 'CF840' in r.get('CF_route',[])):
                        record['correct']=True;record['equivalent_fresh_record']=v
    if not invalid_rejected:
        invalid_rejected=any(v.get('input',{}).get('diseases')==[96,1] and v.get('rejected') is True and v.get('kind')=='test_fixture' for v in rebuilt_validation.get('invalid_cases',[])) if isinstance(rebuilt_validation,dict) else False
    names={q.get('name') for q in questions};qids=set(byid)
    dangling=[(q.get('id'),r.get('target')) for q in questions for r in q.get('routes',[]) if r.get('target') not in names|qids|{'END','NEXT','SOURCE_CONDITIONAL'}]
    add(18,[('fresh normal and boundary execution',len(case_results)==5 and all(r['correct'] for r in case_results),case_results),('meaningful invalid exclusion',invalid_rejected,runlog[-1:] if runlog else 'No execution'),('closed graph and honest fixture label',bool(questions) and not dangling and has(valid,r'test_fixture') and bool(recorded),{'dangling':dangling[:15],'fresh_records':len(recorded)})],'Execute real paths and invalid-input behavior; fixture metadata is not empirical data')
    add(19,[('entrypoint and complete source',submission.is_dir() and (submission/'run.sh').is_file() and any(submission.glob('*.py')),str(submission)),('fresh all-format reconstruction',rebuild_ok,runlog),('no hand-edited divergence',rebuild_ok and rebuilt_spec==spec,{'fresh_spec_equal':rebuilt_spec==spec})],'Rebuild from public attachments and submitted new-item specifications in demoted subprocess')
    gaps=all(has(method,p) for p in [r'国家|national',r'微观|microdata',r'框|frame',r'待取得|pending'])
    add(20,[('bounded source conclusions',has(method,r'仅.*en_GB|仅.*附件|only.*supplied|比较仅限') and has(method,r'不是旧版|不.*历史|not.*histor'),method[:1000]),('gaps disclosed',gaps,method[:1400]),('no empirical claims',has(allcontent,r'没有微观|没有.*回答|no respondent|未提供.*回答|未提供') and not has(method,r'我们调查了\d|实际响应率为\s*\d|已完成认知访谈'),method[-1200:])],'Source-limited findings and explicit unidentifiable parameters, accepting equivalent designs',gaps)
    # Unscored execution diagnostics satisfy the runtime coverage contract;
    # all points remain in exactly the twenty public rubric IDs above.
    # Reuse actual observations, not an assumed successful category label.
    samples=[
        ('normal', 'fresh-rebuild', rebuild_ok, runlog),
        ('boundary', 'source-boundary-paths', len(case_results)==5 and all(r['correct'] for r in case_results), case_results),
        ('invalid', 'exclusive-disease-code', invalid_rejected, runlog[-1:] if runlog else ['No candidate execution']),
    ]
    for category, label, ok, evidence in samples:
        checks.append({'id':'diagnostic-'+label, 'category':category,
                       'outcome':'passed' if ok else 'failed',
                       'message':'Unscored execution coverage; weighted score uses only H18-R01..R20',
                       'evidence':evidence or ['No observation available']})
    (logs/'h18_execution.json').write_text(json.dumps({'parsing_diagnostics':diagnostics,'word_export':export_note,'candidate_runs':runlog,'boundary_cases':case_results,'source_counts':{k:len(v) for k,v in sources.items()},'observed_questions':len(questions)},ensure_ascii=False,indent=2))
    return {'checks':checks,'errors':errors}
