"""Independent document and execution review against the frozen public rubric."""
import collections, hashlib, json, os, re, shutil, subprocess, tempfile, traceback, zipfile
from pathlib import Path
import fitz
import openpyxl
from docx import Document
from verifier_runtime import run_candidate, CandidateFailure, candidate_json
from docx.opc.exceptions import PackageNotFoundError

WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
SHEETS=['ReadMe','SourceQuestions','Eligibility','Routing','Codebook','NewItems','VersionCrosswalk','SamplingInputs','Estimands','Evidence']
FILES=['questionnaire.docx','questionnaire.pdf','dhs_language_bridge.xlsx','review_and_sampling.pdf','questionnaire_spec.json','validation.json']
ORIGINALS=Path('/app/materials/material/originals')

def norm(v):return re.sub(r'\s+',' ',str(v or '')).strip().casefold()
def textrow(row):return ' | '.join(str(v or '') for v in row)
def has(text,*alternatives):return any(norm(a) in norm(text) for a in alternatives)
def ids(text):return set(re.findall(r'(?<!\d)(?:[1-4]\d\d[A-Z]?|NEW0[123])(?!\d)',str(text)))
def sheetrows(wb,name):
    if wb is None or name not in wb.sheetnames:return []
    return list(wb[name].values)[1:]
def findrows(wb,sheet,q):
    return [r for r in sheetrows(wb,sheet) if any(str(v)==q for v in r[:3])]
def pdfread(path):
    doc=fitz.open(path)
    return '\n'.join(p.get_text() for p in doc),doc

def source_inventory(path):
    """Poppler layout lines are independent of the submitted extraction graph."""
    import xml.etree.ElementTree as ET
    raw=subprocess.check_output(['pdftotext','-bbox-layout',str(path),'-'],timeout=30)
    root=ET.fromstring(raw);items={};pages=[]
    for pi,page in enumerate(root.iter('{http://www.w3.org/1999/xhtml}page')):
        width=float(page.attrib['width']);height=float(page.attrib['height']);words=[]
        for w in page.iter('{http://www.w3.org/1999/xhtml}word'):
            words.append((float(w.attrib['xMin']),float(w.attrib['yMin']),w.text or ''))
        text=' '.join(w[2] for w in words);pages.append(text)
        if pi==0:continue
        marks=sorted([w for w in words if re.fullmatch('[1-4][0-9]{2}[A-Z]?',w[2]) and w[0]<width*.18 and 20<w[1]<height-20],key=lambda w:(w[1],w[0]))
        if all(q in text for q in ('214','215','216')):
            for q in list(map(str,range(214,223)))+['222A','222B']:items[q]=(pi+1,text,text)
            continue
        if all(q in text for q in ('223','224','228')):
            for q in map(str,range(223,229)):items[q]=(pi+1,text,text)
            continue
        for j,w in enumerate(marks):
            q=w[2];n=int(re.match(r'\d+',q)[0])
            if not (101<=n<=243 or 332<=n<=335 or 401<=n<=487):continue
            end=marks[j+1][1]-1 if j+1<len(marks) else height-29
            if end<w[1]+1:continue
            region=[a for a in words if w[1]-1<=a[1]<end and a[0]>w[0]+19]
            full=' '.join(a[2] for a in region)
            if q=='102' and 'RECORD THE TIME' in full:q='101'
            code=' '.join(a[2] for a in region if width*.54<a[0]<width*.9)
            if q not in items:items[q]=(pi+1,full,code)
    return items,pages

def token_content(s):
    # Source clauses, not typography/spacing; numeric codes checked separately.
    return set(re.findall(r'[A-Za-zÀ-ÿ]{3,}|\d+',norm(s)))
def source_covered(source,target):
    wanted=token_content(source)
    return wanted<=token_content(target)  # Empty free-text coding panels impose no numeric options.

def evaluate(output_dir):
    checks=[];errors=[];observations=collections.defaultdict(list);objects=collections.defaultdict(list)
    def obj(n,label,ok,detail):
        objects[n].append(bool(ok));observations[n].append({'object':label,'compliant':bool(ok),'observation':str(detail)[:1800]})
    def diagnostic(label,category,ok,detail):
        checks.append({'id':label,'category':category,'outcome':'passed' if ok else 'failed','message':str(detail),'evidence':[str(detail)]})
    root=Path('/app/out');wb=None;doc=None;doc_text='';pdf_text='';report='';pdoc=None;rdoc=None;spec=None;validation=None
    try:
        oracle={};page_text={}
        for lang,file in [('en','dhs8_woman.pdf'),('fr','dhs8_woman_fr.pdf')]:
            oracle[lang],page_text[lang]=source_inventory(ORIGINALS/file)
        # Setup failures are verifier defects, not candidate penalties.
        for lang in oracle:
            if not {'110','111','201','213','223','401','412','487'}<=set(oracle[lang]):
                raise RuntimeError('Source fixture inventory incomplete: '+lang+' '+str(sorted(oracle[lang])))
        before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ORIGINALS.glob('*.pdf')}
        for file in FILES:
            p=root/file
            diagnostic('artifact-'+file,'invalid',p.is_file() and p.stat().st_size>0,f'{p}: '+(str(p.stat().st_size)+' bytes' if p.is_file() else 'absent'))
        try:
            doc=Document(root/'questionnaire.docx')
            doc_text='\n'.join([p.text for p in doc.paragraphs]+[c.text for t in doc.tables for row in t.rows for c in row.cells])
        except (OSError,ValueError,KeyError,zipfile.BadZipFile,PackageNotFoundError) as e:diagnostic('read-docx','invalid',False,str(e))
        try:wb=openpyxl.load_workbook(root/'dhs_language_bridge.xlsx',data_only=False)
        except (OSError,ValueError,KeyError,zipfile.BadZipFile) as e:diagnostic('read-xlsx','invalid',False,str(e))
        for file in ('questionnaire.pdf','review_and_sampling.pdf'):
            try:
                txt,pd=pdfread(root/file)
                if file=='questionnaire.pdf':pdf_text,pdoc=txt,pd
                else:report,rdoc=txt,pd
            except (OSError,ValueError,RuntimeError) as e:diagnostic('read-'+file,'invalid',False,str(e))
        try:spec=candidate_json(root/'questionnaire_spec.json')
        except CandidateFailure as e:diagnostic('read-spec','invalid',False,str(e))
        try:validation=candidate_json(root/'validation.json')
        except CandidateFailure as e:diagnostic('read-validation','invalid',False,str(e))
        workbook_text='\n'.join(textrow(r) for s in wb for r in s.values) if wb else ''
        alltext=doc_text+'\n'+workbook_text+'\n'+report
        # R01 version evidence: actual internal dates and language identities.
        for lang,file in [('en','dhs8_woman.pdf'),('fr','dhs8_woman_fr.pdf')]:
            first=page_text[lang][0]
            assert '2023' in first and '14' in first
            obj(1,file,has(alltext,file) and has(alltext,'14 Feb 2023','14 feb 2023','2023-02-14') and has(alltext,lang,'English' if lang=='en' else 'Français') and bool(sheetrows(wb,'SourceQuestions')),f'Actual PDF p1: {first[:250]}; delivered version evidence present')
        required=sorted(set(oracle['en'])|set(oracle['fr']))
        # Assess all printed core IDs, not just keyword-index hits or three examples.
        for q in required:
            rows=findrows(wb,'SourceQuestions',q);cross=findrows(wb,'VersionCrosswalk',q);code=findrows(wb,'Codebook',q)
            rowtxt=' '.join(textrow(r) for r in rows);cross_txt=' '.join(textrow(r) for r in cross);ct=' '.join(textrow(r) for r in code)
            bilingual=all(q in oracle[l] and source_covered(oracle[l][q][1],rowtxt) for l in ('en','fr'))
            obj(2,q,bilingual and bool(cross) and len(cross_txt)>len(q),f'SourceQuestions rows {len(rows)}, crosswalk {len(cross)}, bilingual source clauses '+str(bilingual))
            codematch=all(q in oracle[l] and source_covered(oracle[l][q][2],ct) for l in ('en','fr'))
            obj(3,q,bool(code) and codematch,f'Official code panels present: {codematch}; codebook rows={len(code)}')
            unit=bool(rows and code and cross) and has(ct,'unit','单位','weeks','years','month','categorical','jours','années','times','fois','hours','heures','days','kg')
            obj(4,q,unit,f'Codebook/SourceQuestions/Crosswalk explicit units/time context rows {len(code)}/{len(rows)}/{len(cross)}')
            page_ok=True
            for lang,file in [('en','dhs8_woman.pdf'),('fr','dhs8_woman_fr.pdf')]:
                if q not in oracle[lang]:page_ok=False;continue
                pg=oracle[lang][q][0]
                # Exact source PDF and physical page must coexist in question row.
                page_ok &= any(file in textrow(r) and any(type(v) is int and v==pg for v in r) for r in rows)
            obj(12,q,bool(rows) and page_ok,f'Expected EN/FR physical pages '+str({l:oracle[l].get(q,(None,))[0] for l in oracle})+'; found '+rowtxt[:220])
        # Independently inspect explicit units and boundary rules (global omissions not masked by many generic rows).
        for q,terms in {'104':['95','96','00'],'106':['98','9998'],'110':['98','9998'],'221':['1','2'],'223':['28','7'],'228':['1','2','3'],'233':['0.23'],'416':['998'],'417':['98'],'428':['998'],'443':['99998']}.items():
            ct=' '.join(textrow(r) for r in findrows(wb,'Codebook',q))+ ' '+ ' '.join(textrow(r) for r in findrows(wb,'SourceQuestions',q))
            obj(4,'units-'+q,all(t in ct for t in terms),f'Expected public unit/special-code tokens {terms}; {ct[-300:]}')
        # Routing is compared to actual printed targets and crucial conditional gates.
        rt='\n'.join(textrow(r) for r in sheetrows(wb,'Routing'))
        routes=[('201','206','2'),('213','232','0'),('232','236','8'),('401','601','35'),('411','475','5'),('487','404','more'),('487','501','no')]
        for s,t,condition in routes:
            rows=findrows(wb,'Routing',s);tx=' '.join(textrow(r) for r in rows)
            exists=all(any(re.search(r'\b'+t+r'\b',p) for p in page_text[l]) for l in page_text)
            obj(5,s+'->'+t,exists and t in tx and has(tx,condition,'无' if condition=='no' else condition),f'Target {t} independently exists={exists}; delivered route: {tx[:450]}')
        obj(5,'consent/refusal',has(doc_text,'END','终止') and has(doc_text,'拒答','refus','refusal'), 'Woman p2 permits refusal/stop; delivered END/refusal instructions')
        evidence='\n'.join(textrow(r) for r in sheetrows(wb,'Evidence'))
        for label,terms in [('year discrepancy',['2022','2020']),('calendar mnemonic',['231','B','N']),('uncertainty',['222'])]:
            obj(6,label,all(t in evidence for t in terms),f'Evidence sheet observed '+evidence[:1100])
        obj(6,'classification',has(evidence,'真实不一致','inconsistency') and has(evidence,'表达差异','wording') and has(evidence,'无法确认','uncertain'),evidence[:1200])
        obj(7,'nonofficial Chinese bilingual identity',bool(re.search(r'[\u4e00-\u9fff]',doc_text)) and has(doc_text,'非官方','non-official') and all(has(doc_text,f) for f in ('dhs8_woman.pdf','dhs8_woman_fr.pdf')),doc_text[:800])
        # Each proposed construct and scale must be in editable module and workbook.
        newrows=sheetrows(wb,'NewItems')
        for q,constructs in [('NEW01',('health','santé')),('NEW02',('understand','comprendre')),('NEW03',('language','langue'))]:
            tx=' '.join(textrow(r) for r in newrows if q in textrow(r))
            obj(8,q,q in doc_text and bool(tx) and all(has(tx,t) for t in constructs) and has(tx,'研究','proposal','proposition') and has(tx,'30','preference','préférence','未来'),tx[:1500])
        obj(8,'new scale and eligibility',all(has(' '.join(textrow(r) for r in newrows if q in textrow(r)),'option','Oui','Très','Langue','选项') for q in ('NEW01','NEW02','NEW03')) and has(doc_text,'认知访谈','cognitive'), 'NewItems bilingual scales, populations, and cognitive-interview caveat')
        obj(9,'global validation boundary',has(alltext,'不能证明跨文化测量等值','不能证明文化等值','cannot prove','not establish','不能证明效度') and has(alltext,'未执行','未完成','待认知访谈','not conducted'),report[:1200])
        obj(10,'coverage of minority language users',has(report,'不能使用主访谈语言','unable','minority','不能使用') and has(report,'不得','不能','not exclude','不应') and has(report,'翻译','interpreter','bilingual'),report[-2800:])
        obj(10,'language planning information',has(report,'语言分布','language distribution','母语') and has(report,'城乡','region','地区') and has(report,'读写','literacy') and has(report,'待取得','obtain'),report[-3000:])
        obj(11,'source separation and revision log',has(doc_text,'修订','revision') and has(alltext,'不更改','不改写','不改变PDF','只读','read-only') and has(doc_text,'NEW01'),doc_text[:1800])
        # Editable/native and actually populated, not renamed files.
        obj(13,'editable core',doc is not None and set(required)<=ids(doc_text) and has(doc_text,'访员','interviewer') and has(doc_text,'资格','eligible') and has(doc_text,'跳转','skip') and has(doc_text,'同意','consent'),f'DOCX paragraphs={len(doc.paragraphs) if doc else 0}; missing core IDs={sorted(set(required)-ids(doc_text))}')
        obj(13,'new editable module',all(q in doc_text for q in ('NEW01','NEW02','NEW03')) and has(doc_text,'引导','先核对','Hello','访员') and has(doc_text,'选项','Oui','Yes'),doc_text[-2200:])
        for s in SHEETS:
            rows=sheetrows(wb,s)
            obj(14,s,bool(rows) and wb[s].auto_filter.ref is not None and all(any(v not in (None,'') for v in r) for r in rows),f'{s}: rows={len(rows)} filter={wb[s].auto_filter.ref if wb and s in wb.sheetnames else None}')
        if wb:
            errors_in_cells=[(s.title,c.coordinate,c.value) for s in wb for row in s for c in row if c.data_type=='e']
            external=bool(wb._external_links)
        else:errors_in_cells=[];external=False
        obj(14,'native types/formula integrity',wb is not None and not errors_in_cells and not external and all(isinstance(r[0],str) for r in sheetrows(wb,'SourceQuestions')),f'formula errors={errors_in_cells}; external links={external}; textual IDs')
        # Visible bounds and content consistency; no identical PDF hash/pagination requirement.
        bounds=[]
        if pdoc:
            for p in pdoc:
                for block in p.get_text('dict')['blocks']:
                    for line in block.get('lines',[]):
                        for span in line['spans']:
                            x0,y0,x1,y1=span['bbox']
                            if x0<0 or y0<0 or x1>p.rect.width+.5 or y1>p.rect.height+.5:bounds.append((p.number+1,span['text'][:90]))
        obj(15,'printable pages',pdoc is not None and len(pdoc)>0 and not bounds and set(required)<=ids(pdf_text),f'pages={len(pdoc) if pdoc else 0}; out-of-page text={bounds[:8]}; missing IDs={sorted(set(required)-ids(pdf_text))}')
        obj(15,'Word/PDF agreement',bool(doc_text and pdf_text) and token_content(doc_text)<=token_content(pdf_text),f'Editable paragraph tokens missing from PDF: {sorted(token_content(doc_text)-token_content(pdf_text))[:30]}')
        for label,terms in [('known qualification',('15','49')),('probabilities',('pi','probability','概率')),('weights',('weight','权重','w=')),('denominators',('分母','denominator')),('variance',('方差','variance','PSU')),('unknowns',('待取得','unknown')),('evidence',('2020','222','231'))]:
            ok=all(t in report for t in terms) if label in ('known qualification','evidence') else has(report,*terms)
            obj(16,label,ok,report[:1800] if label=='evidence' else f'Method PDF: {label}, observed={ok}')
        for label,terms in [('no microdata',('没有','未提供','No respondent')),('no completed interviews',('未执行调查','未执行','待认知访谈','not conducted')),('proposal',('研究设计提案','proposal','Proposition')),('source bytes',('官方','official'))]:
            obj(17,label,bool(alltext) and has(alltext,*terms),f'{label}: observed public identity/absence disclosure')
        obj(20,'global evidence and sampling gaps',bool(report) and has(report,'框N','frame N') and has(report,'响应率','response') and has(report,'PSU') and has(report,'成本','cost') and has(report,'微观','microdata') and has(report,'待取得','unknown') and not has(report,'已验证量表有效','已证明跨文化测量等值','actual response rate ='),report[:2200])
        # Exercise candidate entry point in a fresh writable output tree. Privileged process never imports candidate.
        run=Path('/app/submission/run.sh');scratch=Path(tempfile.mkdtemp(prefix='h20-public-',dir='/tmp'));scratch.chmod(0o777)
        exec_ok=False;rebuild_ok=False;execution_detail='No candidate entry point'
        saved=Path(tempfile.mkdtemp(prefix='h20-original-'))
        for file in FILES:
            if (root/file).is_file():shutil.copy2(root/file,saved/file)
        if run.is_file():
            # Candidate owns its source/scratch, not private tests. Copy source to an unprivileged tree.
            code=scratch/'submission';shutil.copytree('/app/submission',code)
            for p in [code,*code.rglob('*')]:
                if not p.is_symlink():os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
            env={'PATH':'/usr/bin:/bin','HOME':str(scratch),'TMPDIR':str(scratch),'LANG':'C.UTF-8','PYTHONPATH':'/opt/research-python:/opt/pdf-engine'}
            # All outputs must be freshly produced, not accepted from original artifacts.
            for p in root.iterdir():
                if p.is_dir():shutil.rmtree(p)
                else:p.unlink()
            root.chmod(0o777)
            try:
                result=run_candidate(['/bin/bash',str(code/'run.sh')],timeout=170,cwd=code,env=env)
                execution_detail='command=bash '+str(code/'run.sh')+' exit=0 stdout='+result.stdout[-2500:]+' stderr='+result.stderr[-1200:]
                exec_ok=True
                rebuild_ok=all((root/f).is_file() and (root/f).stat().st_size>0 for f in FILES)
            except CandidateFailure as e:execution_detail=str(e)
            diagnostic('rebuild-normal','normal',exec_ok and rebuild_ok,execution_detail)
            # Independently compare reconstructed contents, not timestamps or candidate claims.
            if rebuild_ok:
                try:
                    rebuilt_doc=Document(root/'questionnaire.docx');rebuilt_text='\n'.join(p.text for p in rebuilt_doc.paragraphs)+'\n'+'\n'.join(c.text for t in rebuilt_doc.tables for r in t.rows for c in r.cells)
                    rebuild_ok=norm(rebuilt_text)==norm(doc_text)
                    rw=openpyxl.load_workbook(root/'dhs_language_bridge.xlsx',data_only=False)
                    rebuild_ok &= wb is not None and all(s in rw.sheetnames and list(wb[s].values)==list(rw[s].values) for s in SHEETS)
                    newpdf,_=pdfread(root/'questionnaire.pdf');rebuild_ok &= token_content(newpdf)==token_content(pdf_text)
                except (OSError,ValueError,KeyError,zipfile.BadZipFile) as e:rebuild_ok=False;execution_detail+=' rebuild parse: '+str(e)
            # Execute logic checker for normal, empty boundary and malformed cases. Discover executable Python source without requiring a private filename.
            scripts=list(code.glob('*.py'));validator=None
            for p in scripts:
                if '--validate' in p.read_text(errors='replace'):validator=p;break
            cli=[]
            samples=[('normal',{'age':25,'NEW01':'1','NEW02':'2','outcomes':[{'reported':2,'signs':False,'duration':28,'unit':'weeks','months_ago':35}]},True,{'classifications':[2],'recent':[0]}),('boundary',{'age':15,'NEW01':'2','outcomes':[]},True,{'recent':[]}),('boundary',{'age':49,'outcomes':[{'reported':3,'signs':False,'duration':27,'unit':'weeks','months_ago':36}]},True,{'classifications':[3],'recent':[]}),('boundary',{'age':14},True,{'eligible':False}),('boundary',{'consent':False},True,{'eligible':False}),('invalid',{'NEW01':'2','NEW02':'1'},False,{}),('invalid',{'age':True},False,{})]
            # The task does not prescribe a CLI schema. If alternate checker interface is used, require executed validation records and a source-based command invocation instead of imposing --validate.
            if validator:
                for i,(cat,payload,valid,expect) in enumerate(samples):
                    fixture=scratch/('case-'+str(i)+'.json');fixture.write_text(json.dumps(payload));fixture.chmod(0o444)
                    cmd=['/usr/bin/python3',str(validator),'--validate',str(fixture)]
                    try:
                        rr=run_candidate(cmd,timeout=12,cwd=code,env=env)
                        if not valid:ok=False;detail='invalid input accepted; '+rr.stdout[-500:]
                        else:
                            try:ans=json.loads(rr.stdout);ok=isinstance(ans,dict) and all(ans.get(k)==v and type(ans.get(k))==type(v) for k,v in expect.items());detail=rr.stdout[-1500:]
                            except ValueError:ok=False;detail='malformed candidate stdout '+rr.stdout[-500:]
                    except CandidateFailure as e:ok=not valid;detail=str(e)
                    cli.append(ok);diagnostic('logic-sample-'+str(i),cat,ok,str(cmd)+' '+detail)
            else:
                # run.sh is the only mandated interface. Its successful fresh run
                # must have produced executed boundary records and checker source.
                vals=validation.get('cases',[]) if isinstance(validation,dict) else []
                encoded=json.dumps(vals,ensure_ascii=False)
                source='\n'.join(p.read_text(errors='replace') for p in scripts)
                boundary_record=has(encoded,'boundary','empty','zero','边界','refusal','age14') and has(encoded,'path','route','路径')
                # A missing mandatory official attachment is a universal invalid
                # input scenario, independent of any optional checker flag/schema.
                mandatory=ORIGINALS/'dhs8_woman.pdf';held=scratch/'held-source.pdf'
                invalid_ok=False
                try:
                    mandatory.rename(held)
                    try:
                        run_candidate(['/bin/bash',str(code/'run.sh')],timeout=12,cwd=code,env=env)
                        detail='Candidate accepted unavailable mandatory official PDF'
                    except CandidateFailure as exc:
                        detail=str(exc);invalid_ok=has(detail,'return code','exit','non-zero') and not has(detail,'timed out','timeout')
                finally:
                    if held.exists():held.rename(mandatory)
                diagnostic('alternate-invalid-input','invalid',invalid_ok,detail)
                diagnostic('alternate-boundary-records','boundary',boundary_record,'Fresh run validation records: '+encoded[:1500])
                cli=[exec_ok,boundary_record,invalid_ok,bool(source) and has(source,'valid','check','assert','检查')]
            obj(18,'executable boundary graph',bool(cli) and all(cli),execution_detail+'; independently derived CLI samples '+str(cli))
        else:
            diagnostic('rebuild-normal','normal',False,execution_detail)
            diagnostic('empty-boundary','boundary',False,'No public entry to exercise')
            diagnostic('malformed-negative','invalid',False,'No public entry to exercise')
            obj(18,'executable boundary graph',False,execution_detail)
        obj(18,'machine records are fixtures',isinstance(spec,dict) and isinstance(validation,dict) and has(json.dumps(validation,ensure_ascii=False),'test_fixture') and has(json.dumps(validation,ensure_ascii=False),'path') and has(json.dumps(spec,ensure_ascii=False),'routing','edges','跳转'),str(validation)[:1300])
        after={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ORIGINALS.glob('*.pdf')}
        obj(17,'original bytes preserved',before==after and bool(doc_text),str(before)+' vs '+str(after))
        obj(19,'fresh complete rebuild and consistency',exec_ok and rebuild_ok,execution_detail+'; fresh outputs and semantic comparison='+str(rebuild_ok))
        # Restore original artifacts only for subsequent feedback inspection; candidate never sees private copy.
        for file in FILES:
            if (saved/file).is_file():shutil.copy2(saved/file,root/file)
    except Exception:
        errors.append({'error':traceback.format_exc()})
    for n,w in enumerate(WEIGHTS,1):
        obs=observations[n] or [{'object':'required deliverable','compliant':False,'observation':'No valid candidate evidence available'}]
        count=sum(objects[n]);total=len(objects[n]) or 1
        # Global obligations are represented by one closure object where appropriate.
        points=round(w*count/total,8)
        label=f'H20-R{n:02d}'
        checks.append({'id':label,'rubric_id':label,'max_points':w,'points':points,'category':'boundary' if n==18 else 'normal','outcome':'passed' if count==total else 'failed','message':f'{count}/{total} compliant public objects; proportional partial credit, global closure objects all-or-nothing','evidence':[{'aggregation':'public compliant objects / all required objects; no extra scored IDs','numerator':count,'denominator':total},*obs]})
    return {'checks':checks,'errors':errors}
