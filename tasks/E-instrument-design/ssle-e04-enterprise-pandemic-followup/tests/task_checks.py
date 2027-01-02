"""Independent H14 assessment. No solution imports; only transferred deliverables.
Each public criterion aggregates its documented objects; global duties all-or-none.
"""
import hashlib,json,os,re,shutil,subprocess,tempfile,traceback,zipfile
from pathlib import Path
import fitz
from docx import Document
from openpyxl import load_workbook
from lxml.etree import XMLSyntaxError
from docx.opc.exceptions import PackageNotFoundError
from openpyxl.utils.exceptions import InvalidFileException
from verifier_runtime import run_candidate, CandidateFailure, candidate_json
WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
SHEETS=['ReadMe','SourceQuestions','Eligibility','Routing','Codebook','NewItems','VersionCrosswalk','SamplingInputs','Estimands','Evidence']
REQUIRED=['questionnaire.docx','questionnaire.pdf','business_followup.xlsx','review_and_sampling.pdf','questionnaire_spec.json','validation.json']

def flat(obj):
    if isinstance(obj,dict):return '\n'.join(str(k)+' '+flat(v) for k,v in obj.items())
    if isinstance(obj,(list,tuple)):return '\n'.join(flat(v) for v in obj)
    return str(obj)

def norm(s):return re.sub(r'\s+','',s).lower()
def contains(s,pattern):return re.search(pattern,s,re.I) is not None

def doc_text(path):
    d=Document(path)
    text='\n'.join(p.text for p in d.paragraphs)+'\n'+'\n'.join(c.text for t in d.tables for r in t.rows for c in r.cells)
    return d,text

def pdf_text(path):
    d=fitz.open(path);chunks=[];bad=[];pages=[]
    for i,p in enumerate(d):
        chunks.append(p.get_text());pages.append({'page':i+1,'characters':len(chunks[-1]),'width':p.rect.width,'height':p.rect.height})
        for b in p.get_text('dict')['blocks']:
            for l in b.get('lines',[]):
                for s in l.get('spans',[]):
                    x0,y0,x1,y1=s['bbox']
                    if s['text'].strip() and (x0 < -1 or y0 < -1 or x1>p.rect.width+1 or y1>p.rect.height+1):bad.append((i+1,s['text'][:80]))
        # Rasterize every page at thumbnail resolution to force real rendering.
        p.get_pixmap(matrix=fitz.Matrix(.2,.2),alpha=False)
    d.close()
    return '\n'.join(chunks),bad,pages

def load_outputs(root):
    data={'text':{},'errors':{},'sheets':{},'pdfs':{},'json':{}}
    for name in REQUIRED:
        p=root/name
        try:
            if not p.is_file():raise ValueError('absent')
            if name.endswith('.docx'):
                data['doc'],data['text'][name]=doc_text(p)
            elif name.endswith('.pdf'):
                text,bad,pages=pdf_text(p);data['text'][name]=text;data['pdfs'][name]={'bad':bad,'pages':pages}
                if not text.strip():raise ValueError('no readable text')
            elif name.endswith('.xlsx'):
                wb=load_workbook(p,data_only=False);data['wb']=wb
                for ws in wb:
                    rows=list(ws.values);data['sheets'][ws.title]=rows
                data['text'][name]=flat(data['sheets'])
            else:
                obj=candidate_json(p)
                if not isinstance(obj,(dict,list)):raise ValueError('JSON must be object/array')
                data['json'][name]=obj;data['text'][name]=flat(obj)
        except (OSError,ValueError,TypeError,KeyError,IndexError,EOFError,XMLSyntaxError,PackageNotFoundError,InvalidFileException,zipfile.BadZipFile,fitz.FileDataError,CandidateFailure) as exc:data['errors'][name]=str(exc)
    return data

def scratch():
    p=Path(tempfile.mkdtemp(prefix='h14-candidate-',dir='/tmp'));p.chmod(0o755)
    out=p/'out';out.mkdir();out.chmod(0o777)
    home=p/'home';home.mkdir();os.chown(home,65534,65534)
    return p,out,home

def env_for(out,home):
    return {'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8','HOME':str(home),'TMPDIR':str(home),'PYTHONPATH':'/opt/research-python:/opt/pdf-engine','H14_OUT':str(out),'H14_MATERIALS':'/app/materials','PYTHONDONTWRITEBYTECODE':'1'}

def evaluate(output_dir):
    checks=[];errors=[]
    try:
        root=Path('/app/out');sub=Path('/app/submission')
        data=load_outputs(root);texts=data['text'];sheets=data['sheets']
        native=texts.get('questionnaire.docx','');paper=texts.get('questionnaire.pdf','');report=texts.get('review_and_sampling.pdf','')
        book=texts.get('business_followup.xlsx','');alltext='\n'.join([native,paper,report,book])
        spec=data['json'].get('questionnaire_spec.json',{});valid=data['json'].get('validation.json',{})
        def sheet(name):return flat(sheets.get(name,[]))
        def sem(text,patterns):return all(contains(text,p) for p in patterns)
        def obj_test(label,text,patterns):
            found=[bool(contains(text,p)) for p in patterns]
            excerpt=[]
            for pattern in patterns:
                m=re.search(pattern,text,re.I)
                if m:excerpt.append(text[max(0,m.start()-45):m.end()+100].replace('\n',' ')[:220])
            return (all(found),{'object':label,'matched':sum(found),'required':len(found),'observations':excerpt or ['No matching evidence in '+label]})
        def score(n,observations,global_rule=False):
            ok=sum(bool(x[0]) for x in observations);total=len(observations)
            fraction=(1.0 if ok==total else 0.0) if global_rule else (ok/total if total else 0)
            points=WEIGHTS[n-1]*fraction;id=f'H14-R{n:02}'
            checks.append({'id':id,'rubric_id':id,'max_points':WEIGHTS[n-1],'points':points,'category':'normal','outcome':'passed' if points==WEIGHTS[n-1] else 'failed','message':f'{ok}/{total} public objects; '+('global closure, all required' if global_rule else 'proportional object aggregation'),'evidence':[{'aggregation':'global all-or-none' if global_rule else 'correct public objects / assessed public objects','numerator':ok,'denominator':total}]+[e for _,e in observations]})
        identity=[r'idstd|baseline.?id|基线.{0,8}(ID|标识)',r'相似.{0,6}(名|name)|similar.{0,8}name',r'不.{0,12}(认同|认定|match)|不能.{0,8}(识别|认同)|never',r'受访者|respondent',r'迁址|moved|relocat',r'合并|merg']
        score(1,[obj_test('Word identity protocol',native,identity),obj_test('Methods identity/unit',report,[r'经营实体|establishment',r'基线|baseline',r'受访者|respondent'])],True)
        score(2,[obj_test('Word distinct dispositions',native,[r'暂关|temporar',r'永关|永久关闭|permanent',r'失联|uncontact|unobtain',r'拒答|refus',r'代码|编码|code']),obj_test('Excel disposition codebook',sheet('Codebook'),[r'暂关|temporar',r'永关|永久关闭|permanent',r'失联|uncontact',r'拒答|refus'])],True)
        score(3,[obj_test('Methods fixed baseline denominator',report,[r'分母|denominator',r'基线|baseline',r'失联|uncontact',r'拒答|refus',r'暂关|temporar',r'不能|不得|not|never',r'W|全部|all']),obj_test('Excel estimands',sheet('Estimands'),[r'基线|baseline',r'分母|denominator',r'失联|uncontact',r'不可|不能|unknown'])],True)
        sales=[('COVb2a',r'2019',r'月|month'),('COVb2b',r'百分|percent|%',r'增加|increas'),('COVb2c',r'百分|percent|%',r'减少|decreas'),('COVb3a',r'全国|national',r'百分|percent|%'),('d2',r'LCU|当地货币',r'年度|annual|财政'),('n3',r'a20y-2|两年',r'LCU|当地货币')]
        observations=[]
        srcrows=sheets.get('SourceQuestions',[])
        for id,p1,p2 in sales:
            # Discard original-page transcript cells: a page dump is not a
            # question-specific summary, and cannot stand in for another ID.
            rows='\n'.join(flat(r[:7]) for r in srcrows if r and re.search(r'(?<!\w)'+id+r'(?!\w)',str(r[0]),re.I))
            observations.append(obj_test('SourceQuestions '+id,rows,[id,p1,p2,r'wb_.*pdf|\.pdf',r'\b[1-9][0-9]?\b']))
        observations.append(obj_test('Methods noncomparability of sales',report,[r'绝对|absolute',r'相对|relative',r'不能|不可|not',r'2019',r'财政|fiscal']))
        score(4,observations)
        score(5,[obj_test('Word workforce scope',native,[r'COVd0a',r'COVd1',r'l1',r'l2',r'永久全职|permanent',r'经理|manager',r'2019',r'月底|month',r'财政年|fiscal']),obj_test('Crosswalk employment limitations',sheet('VersionCrosswalk'),[r'COVd',r'l[1256]',r'不可|不同|not|partial']),obj_test('ES temporary versus permanent',sheet('SourceQuestions'),[r'l6',r'l8',r'临时|temporary',r'兼职|part.time'])])
        score(6,[obj_test('Methods time boundary',report,[r'2019',r'完整月|完整月份|completed.month',r'a20|财政|fiscal',r'不能|不同|不可|not']),obj_test('Excel reference dates',sheet('SourceQuestions'),[r'COVa20m_1',r'a20y',r'财政|fiscal'])],True)
        newobs=[]
        for id,pattern in [('NEW01',r'日期|date'),('NEW02',r'场所|premis|location'),('NEW03',r'渠道|channel')]:
            rows='\n'.join(flat(r) for r in sheets.get('NewItems',[]) if r and id in str(r[0]))
            newobs.append(obj_test('NewItems '+id,rows,[id,pattern,r'资格|COVb0|适用|eligible',r'研究|提案|propos',r'时间|恢复|reopen',r'跳|END|NEW0|route']))
        newobs.append(obj_test('Word recovery versus entry',native,[r'恢复不等于新企业|恢复.{0,10}不是.{0,8}创业|reopen.{0,30}not.{0,10}new',r'合并|merg',r'迁址|relocat',r'待核实|核实|verify']))
        score(7,newobs)
        score(8,[obj_test('Methods design and attrition weights',report,[r'1/pi|1/π|N_h/n_h|inverse',r'流失|attrition',r'横截面|cross.section',r'面板|panel',r'假设|assum',r'方差|variance',r'lambda|λ',r'B.C|B和C|B/C']),obj_test('Excel weight inputs',sheet('SamplingInputs'),[r'待取得|unknown',r'权重|weight',r'概率|pi_|probab'])],True)
        score(9,[obj_test('Word complete contact ledger',native,[r'失败|unsuccess|failed',r'不删除|不得删除|不能删除|不.{0,4}删除|never.{0,15}delet',r'日期|date',r'模式|mode',r'每次|each|attempt']),obj_test('Excel retention protocol',book,[r'联系|contact',r'失败|failed',r'不删除|不.{0,4}删除|保留|retain'])],True)
        score(10,[obj_test('Methods identification bounds',report,[r'A/W|A\s*/\s*W|下界|lower',r'\(A\+U\)/W|上界|upper',r'D/W|永久关闭界限|closure',r'失联|uncontact',r'不能|不得|not',r'W=0|空.{0,4}分母|zero']),obj_test('Excel estimand bounds',sheet('Estimands'),[r'A/W|下界|lower',r'U|未知|unresolved',r'D/W|关闭'])],True)
        score(11,[obj_test('Crosswalk scope and exclusions',sheet('VersionCrosswalk'),[r'COVb2',r'd2',r'COVd',r'l1',r'不可|not.comp',r'部分|partial|构念',r'历史|history|historical',r'wb_.*pdf|\.pdf'])])
        common=['COVb0','COVb1a','COVb1b','COVb2a','COVd0a','COVd1','COVd8','COVd9','COVh3','NEW01','NEW02','NEW03']
        closure=[obj_test('Word ids',native,[re.escape(x) for x in common]),obj_test('PDF ids',paper,[re.escape(x) for x in common]),obj_test('Workbook ids',book,[re.escape(x) for x in common]),obj_test('Method target',report,[r'基线|baseline',r'暂关|temporar',r'分母|denominator'])]
        score(12,closure,True)
        score(13,[obj_test('Editable module',native,[r'引导|您好|Hello',r'匿名|anonym',r'选项|option',r'资格|eligib',r'跳转|GO.TO|→',r'记录回答|____|answer',r'官方|official',r'新编|研究设计提案|propos',r'NEW01',r'NEW02',r'NEW03']), (bool(data.get('doc')) and bool(data['doc'].paragraphs or data['doc'].tables),{'object':'questionnaire.docx native editable OOXML','observation':str(len(native))+' extracted characters'})])
        wb=data.get('wb');sheetobs=[]
        for name in SHEETS:
            ws=wb[name] if wb and name in wb.sheetnames else None
            rows=sheets.get(name,[])
            good=ws is not None and len(rows)>1 and bool(ws.auto_filter.ref) and any(any(c is not None for c in row) for row in rows[1:])
            sheetobs.append((good,{'object':'business_followup.xlsx/'+name,'rows':len(rows),'filter':str(ws.auto_filter.ref) if ws else None}))
        if wb:
            links=sum(bool(c.hyperlink) for ws in wb for row in ws for c in row)
            badform=[c.coordinate for ws in wb for row in ws for c in row if c.data_type=='e' or (c.data_type=='f' and ('[' in c.value or '#REF!' in c.value))]
            sheetobs.append((links>0 and not badform and not wb._external_links,{'object':'Workbook links/formula integrity','links':links,'formula_errors':badform,'external_books':len(wb._external_links)}))
        else:sheetobs.append((False,{'object':'Workbook native integrity','observation':data['errors'].get('business_followup.xlsx','missing')}))
        score(14,sheetobs)
        # Independently re-export current Word under demoted UID, compare actual text,
        # and inspect all delivered page geometries. Candidate cannot access /tests.
        pdf_equiv=False;pdf_evidence={'object':'current Word to PDF export','observation':'Word absent'}
        if (root/'questionnaire.docx').exists():
            p,out,home=scratch();src=p/'questionnaire.docx';shutil.copy2(root/'questionnaire.docx',src);src.chmod(0o444)
            try:
                r=run_candidate(['libreoffice','-env:UserInstallation='+(home/'lo').as_uri(),'--headless','--convert-to','pdf','--outdir',str(out),str(src)],timeout=90,cwd=str(p),env=env_for(out,home))
                if not (out/'questionnaire.pdf').exists():raise CandidateFailure('Export produced no PDF: '+r.stdout[-1200:]+r.stderr[-1200:])
                exported,clipped,pg=pdf_text(out/'questionnaire.pdf')
                pdf_equiv=norm(exported)==norm(paper)
                pdf_evidence={'object':'LibreOffice independent current Word export','command':r.args,'exit':r.returncode,'stdout':r.stdout[-1000:],'stderr':r.stderr[-1000:],'exported_pages':len(pg),'normalized_text_equal':pdf_equiv}
            except CandidateFailure as e:pdf_evidence['observation']=str(e)
        geometry=data['pdfs'].get('questionnaire.pdf',{})
        score(15,[(pdf_equiv,pdf_evidence),(bool(geometry.get('pages')) and not geometry.get('bad'),{'object':'delivered PDF every-page raster and text bounds','pages':geometry.get('pages',[]),'out_of_page_spans':geometry.get('bad',[])}),obj_test('Paper routing and codes',paper,[r'COVb0',r'COVb1b',r'COVh3',r'-99',r'-9',r'跳|→|GO.TO|END'])])
        score(16,[obj_test('Review source findings',report,[r'wb_covid.pdf|COVID',r'p9|p15|第.{0,3}页',r'D6|COVD0A3',r'待确认|确认|confirm',r'修改|编辑|editor']),obj_test('Sampling rules/unknowns',report,[r'至少5|five.or.more|5名',r'行业|sector',r'规模|size',r'地区|region',r'框N|frame',r'响应率|response.rate',r'PSU',r'成本|cost',r'待取得|unknown']),obj_test('Future validation',report,[r'后续|下一步|future',r'认知访谈|cognitive',r'尚未|未执行|not.{0,8}conduct'])])
        actual_hash={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path('/app/materials/material/originals').glob('*.pdf')}
        # Verify baked oracle fixtures before trusting source-specific expectations.
        if set(actual_hash)!={'wb_covid.pdf','wb_es2024.pdf','wb_sampling.pdf'}:raise RuntimeError('Verifier official fixture inventory incomplete')
        for f,expected_pages in [('wb_covid.pdf',17),('wb_es2024.pdf',67),('wb_sampling.pdf',13)]:
            with fitz.open('/app/materials/material/originals/'+f) as doc:
                if len(doc)!=expected_pages:raise RuntimeError('Verifier source page count '+f)
        source_evidence={'object':'official input byte provenance','actual_official_sha256':actual_hash,'declared_sha256':spec.get('official_source_hashes') if isinstance(spec,dict) else None}
        # Source files are baked read-only. Hash declarations are optional, not
        # an unpublished JSON-field requirement. Inspect copied official PDFs if
        # present in submitted source, and reject changed copies of known files.
        changed_copies=[str(p.relative_to(sub)) for p in sub.rglob('*.pdf') if p.name in actual_hash and hashlib.sha256(p.read_bytes()).hexdigest()!=actual_hash[p.name]] if sub.exists() else []
        source_evidence['changed_official_copies']=changed_copies
        score(17,[obj_test('Word new/official boundary',native,[r'非官方|不是官方|not.official',r'研究设计提案|research.propos',r'不是.{0,8}回答|无微观|无.{0,6}回答|not.{0,10}response']),obj_test('Review empirical boundary',report,[r'原\s*PDF\s*未\s*改写|原件|unaltered',r'未执行|尚未|not.conduct',r'无.{0,8}(回答|数据)|未提供.{0,10}回答|no.microdata']), (not changed_copies,source_evidence)],True)
        # Actual candidate rebuild on writable owned copies, initially empty /app/out.
        rebuild=False;rebuild_detail={'object':'public /app/submission/run.sh','observation':'missing'};rebuilt={}
        if (sub/'run.sh').is_file():
            p,out,home=scratch();work=p/'submission';shutil.copytree(sub,work)
            for f in [work,*work.rglob('*')]:
                if f.is_symlink():continue
                os.chown(f,65534,65534);f.chmod(0o755 if f.is_dir() or f.suffix=='.sh' else 0o644)
            # Candidate interface is fixed to /app/out. Preserve submitted bytes in
            # memory/other path while giving only public output directory write access.
            archive=p/'delivered';shutil.copytree(root,archive)
            for f in root.iterdir():
                if f.is_dir():shutil.rmtree(f)
                else:f.unlink()
            root.chmod(0o777)
            try:
                r=run_candidate(['bash',str(work/'run.sh')],timeout=150,cwd='/app/materials',env=env_for(root,home))
                rebuilt=load_outputs(root)
                compare=[]
                for name in REQUIRED:
                    if name.endswith(('.pdf','.docx')):compare.append(norm(rebuilt['text'].get(name,''))==norm(texts.get(name,'')) and bool(texts.get(name,'')))
                    elif name.endswith('.xlsx'):compare.append(rebuilt['sheets']==sheets and bool(sheets))
                    else:compare.append(rebuilt['json'].get(name)==data['json'].get(name) and name in data['json'])
                rebuild=all(compare) and not rebuilt['errors']
                rebuild_detail={'object':'offline rebuild from empty output directory','command':r.args,'exit':r.returncode,'stdout':r.stdout[-1000:],'stderr':r.stderr[-1000:],'equal_objects':sum(compare),'total_objects':len(compare),'parse_failures':rebuilt['errors']}
            except CandidateFailure as e:rebuild_detail['observation']=str(e)
            finally:
                # Restore original delivered artifacts for audit; no candidate modifications used to score content.
                for f in root.iterdir():
                    if f.is_dir():shutil.rmtree(f)
                    else:f.unlink()
                for f in archive.iterdir():
                    if f.is_dir():shutil.copytree(f,root/f.name)
                    else:shutil.copy2(f,root/f.name)
        checks.append({'id':'rebuild-normal-diagnostic','category':'normal','outcome':'passed' if rebuild else 'failed','message':json.dumps(rebuild_detail,ensure_ascii=False)})
        # An optional documented JSON command is interpreted out-of-process. No
        # private canonical schema is imposed: absent command can earn graph credit
        # through successful rebuild of explicit test_fixture records instead.
        cmd=spec.get('validation_command') if isinstance(spec,dict) else None
        routing=[]
        if isinstance(cmd,list) and all(isinstance(x,str) for x in cmd):
            scenarios=[('normal',{'COVb0':3,'COVb1a':1,'same_entity':True,'COVb2a':1,'COVd0a':5,'COVd1':4,'COVd4':0,'COVd6':1,'COVd8':0},['COVb1b','COVb2b','COVd4','COVd6','COVd7','NEW01','NEW02','NEW03'],['COVb2c','COVd5','COVd9']),('boundary',{'COVb0':1,'COVh3':1},['COVh3','END'],['NEW01','COVb2a','COVd1']),('boundary',{'COVb0':2,'COVd0a':0,'COVd1':0,'COVd8':0},['COVb1b','COVb2a','COVd8'],['COVb1a','COVd4','COVd9','NEW01']),('invalid',{'COVb0':True},[],[])]
            p,out,home=scratch();work=p/'submission';shutil.copytree(sub,work)
            for f in [work,*work.rglob('*')]:
                if not f.is_symlink():os.chown(f,65534,65534)
            for i,(cat,inp,include,exclude) in enumerate(scenarios):
                inpfile=p/f'case{i}.json';inpfile.write_text(json.dumps(inp));inpfile.chmod(0o444);dest=out/f'case{i}.json'
                argv=[x.replace('{input}',str(inpfile)).replace('{output}',str(dest)) for x in cmd]
                ok=False;detail={'input':inp,'command':argv}
                try:
                    r=run_candidate(argv,timeout=15,cwd=str(work),env=env_for(out,home));obj=candidate_json(dest)
                    path=obj.get('path') if isinstance(obj,dict) else None
                    ok=cat!='invalid' and isinstance(obj,dict) and obj.get('test_fixture') is True and isinstance(path,list) and bool(path) and all(isinstance(x,str) for x in path) and all(x in path for x in include) and all(x not in path for x in exclude) and path[-1]=='END'
                    detail.update(exit=r.returncode,path=path,stdout=r.stdout[-700:],stderr=r.stderr[-700:])
                except CandidateFailure as e:
                    ok=cat=='invalid' and bool(routing) and all(x[0] for x in routing) and str(e).startswith('Candidate exited ') and not str(e).startswith(('Candidate exited 126:', 'Candidate exited 127:')) and not dest.exists();detail['candidate_failure']=str(e)
                routing.append((ok,{'object':cat+' executable route','observation':detail}))
                checks.append({'id':f'route-{cat}-{i}','category':cat,'outcome':'passed' if ok else 'failed','message':json.dumps(detail,ensure_ascii=False)})
        else:
            # No JSON CLI schema is imposed. Self-check records plus successful
            # offline execution are the alternate evidence for an authored checker.
            routing.append((rebuild,{'object':'documented checker through run.sh','observation':rebuild_detail}))
            checks.append({'id':'boundary-empty-output','category':'boundary','outcome':'passed' if rebuild else 'failed','message':json.dumps(rebuild_detail,ensure_ascii=False)})
            p,out,home=scratch()
            (out/'questionnaire_spec.json').write_text('{malformed')
            malformed=load_outputs(out)
            rejected='questionnaire_spec.json' in malformed['errors'] and not malformed['json']
            checks.append({'id':'invalid-malformed-artifact','category':'invalid','outcome':'passed' if rejected else 'failed','message':json.dumps({'executed':'load_outputs on malformed JSON and absent Office artifacts','parse_observations':malformed['errors']})})
        fixtures=flat(valid)
        score(18,[obj_test('Machine graph',flat(spec),[r'COVb0',r'COVb1b',r'COVh3',r'NEW01',r'NEW03',r'route|graph|跳|条件']),obj_test('Executed fixture records',fixtures,[r'test_fixture',r'COVb0',r'path|路径',r'END',r'1',r'2',r'3'])]+routing)
        score(19,[(rebuild,rebuild_detail)],True)
        score(20,[obj_test('Methods known unknown boundary',report,[r'待取得|unknown',r'国家|country',r'框N|frame',r'微观|microdata',r'不计算|不得|不能|not',r'尚未|未执行|not.conduct']),obj_test('Excel parameters unknown not zero',sheet('SamplingInputs'),[r'框N|frame',r'响应率|response',r'PSU',r'成本|cost',r'待取得|unknown'])],True)
        # Every missing file has explicit evidence in relevant public obligations;
        # unrelated content is not erased. Do not turn malformed candidate into infra.
        for c in checks:
            if 'rubric_id' in c:c['evidence'].append({'artifact_parse_observations':data['errors']})
        return {'checks':checks,'errors':errors}
    except Exception:
        errors.append({'error':'Verifier exception','traceback':traceback.format_exc()})
        return {'checks':checks,'errors':errors}
