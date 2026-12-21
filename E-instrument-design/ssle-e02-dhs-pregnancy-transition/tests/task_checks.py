"""Independent artifact and reproduction audit for the twenty public H06 criteria."""
import os, re, json, hashlib, shutil, tempfile, traceback, shlex
from pathlib import Path
import fitz
from docx import Document
from openpyxl import load_workbook
from verifier_runtime import run_candidate, CandidateFailure, candidate_json
WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
SHEETS=['ReadMe','SourceQuestions','Eligibility','Routing','Codebook','NewItems','VersionCrosswalk','SamplingInputs','Estimands','Evidence']
FILES=['questionnaire.docx','questionnaire.pdf','pregnancy_history_bridge.xlsx','review_and_sampling.pdf','questionnaire_spec.json','validation.json']
def norm(s):return re.sub(r'\s+','',str(s)).lower()
def has(text,*groups):
    t=norm(text)
    return all(any(norm(word) in t for word in group.split('|')) for group in groups)
def alltext(obj):return json.dumps(obj,ensure_ascii=False,default=str)
def pdfread(path):
    if not path.is_file():return '',[],['missing '+str(path)]
    try:
        pdf=fitz.open(path);texts=[];issues=[]
        for i,p in enumerate(pdf):
            texts.append(p.get_text())
            for w in p.get_text('words'):
                if w[0]<-1 or w[1]<-1 or w[2]>p.rect.width+1 or w[3]>p.rect.height+1:issues.append('text outside page '+str(i+1))
            pix=p.get_pixmap(matrix=fitz.Matrix(.2,.2),colorspace=fitz.csGRAY)
            if not any(v<220 for v in pix.samples):issues.append('blank page '+str(i+1))
        return '\n'.join(texts),texts,issues
    except (RuntimeError,ValueError) as e:return '',[],['invalid PDF '+str(e)]
def document(path):
    if not path.exists():return '',0
    try:
        d=Document(path);text='\n'.join([p.text for p in d.paragraphs]+[c.text for t in d.tables for r in t.rows for c in r.cells]);return text,len(d.paragraphs)+sum(len(t.rows) for t in d.tables)
    except (ValueError,KeyError,OSError,Exception) as e:
        # Office parser exceptions concern the submitted container file, not setup.
        return '',0

def evaluate(output_dir):
    checks=[];errors=[];observations={};samples={}
    def add(n,conditions,evidence,category='normal',global_gate=False):
        conditions=[bool(c) for c in conditions];count=sum(conditions);total=len(conditions)
        points=WEIGHTS[n-1]*(float(count==total) if global_gate else count/total)
        rid='H06-R%02d'%n
        checks.append({'id':rid,'rubric_id':rid,'max_points':WEIGHTS[n-1],'points':points,'category':category,'outcome':'passed' if points==WEIGHTS[n-1] else 'failed','message':f'{count}/{total} public obligations supported','evidence':[f'Aggregation: {"global closure (all required)" if global_gate else "correct public objects / required objects"}; numerator={count}; denominator={total}']+[str(x) for x in evidence]})
    try:
        # Validate the oracle fixtures against actual baked official documents first.
        manifest=json.loads(Path('/tests/inputs/source_manifest.json').read_text())
        sources={}
        for entry in manifest['files']:
            path=Path('/tests/inputs')/entry['filename']
            if hashlib.sha256(path.read_bytes()).hexdigest()!=entry['sha256']:raise RuntimeError('baked source hash mismatch '+path.name)
            doc=fitz.open(path)
            if len(doc)!=entry['pages']:raise RuntimeError('baked page count mismatch')
            sources[path.name]=doc
        def official(file,page):return sources[file][page-1].get_text()
        if not has(official('dhs8_woman.pdf',19),'0-35','402') or not has(official('dhs8_woman.pdf',7),'28','223|PREGNANCY OUTCOME'):raise RuntimeError('oracle fixtures do not reach required source rules')
        out=Path('/app/out')
        # Harbor supplies declared absolute /app artifacts; output_dir is not a shared agent checkout.
        if not out.exists():out=Path(output_dir)/'app/out'
        missing=[f for f in FILES if not (out/f).is_file()]
        dtext,dcount=document(out/'questionnaire.docx')
        qtext,qpages,qissues=pdfread(out/'questionnaire.pdf')
        rtext,rpages,rissues=pdfread(out/'review_and_sampling.pdf')
        tables={};wb=None;book_error=''
        try:
            wb=load_workbook(out/'pregnancy_history_bridge.xlsx',data_only=False,keep_links=True)
            tables={name:list(wb[name].values) for name in wb.sheetnames}
        except (OSError,ValueError,KeyError,Exception) as e:book_error=str(e)
        def table(name):return alltext(tables.get(name,[]))
        def jread(name):
            try:
                obj=candidate_json(out/name)
                return obj if isinstance(obj,dict) else {}
            except CandidateFailure:return {}
        spec=jread('questionnaire_spec.json');validation=jread('validation.json')
        combined=dtext+'\n'+rtext+'\n'+alltext(tables)
        newtext=table('NewItems');cross=table('VersionCrosswalk');sampling=table('SamplingInputs');estimands=table('Estimands')
        source_rows=tables.get('SourceQuestions',[])
        # Independently check file/page citations against official text rather than candidate metrics.
        citations=[];matched=[];expected_core=set();observed_core=set()
        for fn,pages in [('dhs7_woman.pdf',list(range(5,10))+list(range(20,33))),('dhs8_woman.pdf',list(range(5,9))+list(range(19,33)))]:
            for pn in pages:
                words=sources[fn][pn-1].get_text('words')
                candidates=[w for w in words if re.fullmatch(r'[24]\d\d[A-B]?',w[4]) and w[1]>25]
                left=min((w[0] for w in candidates),default=0)
                expected_core.update((fn,w[4]) for w in candidates if w[0]<=left+5)
        for row in source_rows[1:]:
            vals=list(row);fn=next((str(v) for v in vals if str(v) in sources),None)
            if not fn:continue
            pages=[v for v in vals if type(v)==int and 1<=v<=len(sources[fn])]
            if not pages:continue
            page=pages[0];content=' '.join(str(v or '') for v in vals)
            words=set(re.findall(r'[a-z]{4,}',content.lower()))
            srcwords=set(re.findall(r'[a-z]{4,}',official(fn,page).lower()))
            qids=set(re.findall(r'(?<!\d)[24]\d\d[A-B]?(?!\d)',str(vals[0])+' '+str(vals[1])))
            supported=not qids or any(q in official(fn,page) for q in qids)
            citations.append((fn,page,sorted(words&srcwords)));matched.append(supported and bool(words&srcwords))
            observed_core.update((fn,q) for q in qids)
        core_missing=sorted(expected_core-observed_core)
        source_ok=bool(citations) and all(matched) and not core_missing
        covered={(file,page) for file,page,_ in citations}
        obs_source=f'SourceQuestions: {len(citations)} file/page rows; {sum(matched)} have independent question-ID and source-word support; missing core IDs={core_missing}; files={sorted(set(x[0] for x in citations))}'
        # Required semantic objects: alternatives in both languages, no exact golden wording.
        cross_rules=[has(cross,'birth|活产','pregnancy|妊娠','history|史','一对一|one-to-one'),has(cross,'loss|损失|流产','230','210|214'),has(cross,'window|窗','35','five|5|五|2010'),has(cross,'ANC|产前','stillbirth|死产','last|最后|最近'),has(cross,'feeding|喂养','3|三','2|两')]
        add(1,cross_rules+[source_ok],[obs_source,'VersionCrosswalk sampled history, losses, window, ANC and feeding: '+cross[:3000]])
        identity=has(combined,'woman_id|女性ID','event_id|事件ID|事件序号','child_id|儿童ID|儿童关联','outcome|结局行|history_line','多胎|twins','不能|不以|不得|not','00')
        add(2,[identity,has(combined,'前导零|文本|leading zero','分组|group|归组','household|户表')],['Identity closure in Word/ReadMe: '+dtext[:5500]],global_gate=True)
        add(3,[has(combined,'没有活产|非活产|did not end in a live birth|不等于未妊娠','流产|miscarriage','abortion|人工流产'),has(combined,'223','28','7','生命|cry|signs','4','缺失|unresolved'),has(table('SourceQuestions'),'230','210','214')],[obs_source,'Outcome classification and no-live-birth distinction reviewed in source rows and office narrative'])
        add(4,[has(combined,'0–35|0-35','36','月差|month','缺月|missing month','未定|unresolved','缺年|missing year'),has(combined,'2010','2015','0.23','向下|floor'),has(combined,'98','9998','状态|state')],['Word date policy: '+next((p for p in dtext.splitlines() if '月差' in p),dtext[:400]),'Source DHS8 pp8/19 and DHS7 pp20/32 independently available'],'boundary')
        add(5,[has(combined,'cluster|集群','household|住户','woman_line|女性行|女性姓名及行号','15','49','常住|usual','昨夜|last night'),has(combined,'227','219','00','名单|户表'),has(combined,'14','50','111')],['Household PDF4 columns 1/4/5/6/7/9 and woman cover linkage; '+dtext[:4000]],global_gate=True)
        add(6,[has(combined,'411','434','475','487','1','3','2','4','5'),has(combined,'408','425','最后|last','全部|all','复制|copy'),has(combined,'最后妊娠|last pregnancy','475','最近活产|most recent live')],['Routing/ReadMe last-vs-all scope and DHS8 type filters: '+table('ReadMe')[:5000]])
        new_ids=set(re.findall(r'NEW0[1-9]',newtext))
        bound=has(newtext,'event_id|事件','妊娠','研究设计提案|research','0–35|0-35|401','需求|需要','实际','原因')
        add(7,[new_ids=={'NEW01','NEW02','NEW03'},bound,has(newtext,'NEW01=1','NEW02=2','END|结束','拒答|refus'),has(newtext,'多胎|twins','一次|once')],['NewItems IDs='+str(sorted(new_ids)),newtext[:4500]],global_gate=True)
        add(8,[has(dtext,'自愿|voluntar','保密|confiden','停止|stop','拒答|skip'),has(dtext,'本人|herself','代理|proxy','伴侣|partner','隐私|私下|private','第2页|p2|page 2'),not has(dtext,'允许伴侣代答|partner may answer')],['Word consent and privacy paragraph and official consent p2; no extension of household proxy to woman'],'invalid',global_gate=True)
        provenance=spec.get('original_hashes',{}) or validation.get('original_hashes_after',{})
        hashes_ok=all(provenance.get(e['filename'])==e['sha256'] for e in manifest['files'])
        add(9,[new_ids=={'NEW01','NEW02','NEW03'},hashes_ok],['NewItems separate IDs; original digest observations '+alltext(provenance)])
        add(10,[has(sampling,'PPS','EA|PSU','系统|systematic','分层|strat','第二|P2'),has(sampling,'原则|principle','待取得|unknown','住户|household'),has(combined,'不替换|without replacement','清单|listing')],['SamplingInputs '+sampling[:5000]])
        add(11,[has(sampling,'待取得|unknown','响应|response','权重|weight','框|frame','成本|cost','PSU'),has(sampling,'1/pi|1/π|inverse','P1','P2'),not re.search(r'(?:最终权重|final weight)\s*[:=]\s*[0-9]',sampling,re.I)],['Sampling identifiability is global: '+sampling[:5000]],global_gate=True)
        ids_word=set(re.findall(r'NEW0[1-9]',dtext));ids_pdf=set(re.findall(r'NEW0[1-9]',qtext))
        linkage=ids_word==ids_pdf==new_ids=={'NEW01','NEW02','NEW03'}
        spec_rows={r.get('id'):r for r in spec.get('source_questions',[]) if isinstance(r,dict)}
        office_rows={str(row[0]):row for row in source_rows[1:]}
        if spec_rows:
            linkage=linkage and set(spec_rows)==set(office_rows) and all(norm(row.get('text','')) in norm(' '.join(str(v or '') for v in office_rows[rid])) and norm(rid) in norm(dtext) and norm(rid) in norm(qtext) for rid,row in spec_rows.items())
        item_specs=spec.get('new_items',[])
        if item_specs:
            native_new=' '.join(str(v or '') for row in tables.get('NewItems',[]) for v in row)
            linkage=linkage and len(item_specs)==3 and all(has(native_new,item.get('stem','__missing__'),item.get('options','__missing__')) and has(dtext,item.get('stem','__missing__'),item.get('options','__missing__')) for item in item_specs)
        add(12,[linkage,has(dtext,'event_id','woman_id','child_id'),has(rtext,'不可直接|不能直接|not directly','分母|denominator','死产|stillbirth')],['Cross artifact new IDs Word/PDF/XLSX='+str((ids_word,ids_pdf,new_ids)),'Report comparison scope paragraph checked'],global_gate=True)
        add(13,[dcount>0,has(dtext,'引导|introduction','NEW01','NEW02','NEW03','资格|eligib','跳转|routing','研究设计提案|proposal'),has(dtext,'201','214','408','412','487','原文|官方|official'),source_ok],['DOCX native editable paragraphs/table rows='+str(dcount),obs_source])
        sheetgood=[bool(tables.get(s)) and len(tables[s])>1 and bool(wb[s].auto_filter.ref) for s in SHEETS] if wb else [False]*10
        excel_clean=bool(wb) and not getattr(wb,'_external_links',[]) and not any(c.data_type=='e' for ws in wb for row in ws for c in row)
        add(14,sheetgood+[excel_clean],['Workbook per-sheet filled rows/filter='+str({s:(len(tables.get(s,[])), bool(wb and s in wb.sheetnames and wb[s].auto_filter.ref)) for s in SHEETS}),'parse error='+book_error])
        # Export submitted current DOCX independently and compare text to submitted PDF.
        if qpages:
            from PIL import Image
            pdf=fitz.open(out/'questionnaire.pdf');selected=sorted(set([0,min(4,len(pdf)-1),len(pdf)//2,len(pdf)-1]));previews=[]
            for pn in selected:
                pix=pdf[pn].get_pixmap(matrix=fitz.Matrix(.7,.7),colorspace=fitz.csRGB)
                previews.append(Image.frombytes('RGB',[pix.width,pix.height],pix.samples))
            canvas=Image.new('RGB',(sum(im.width for im in previews),max(im.height for im in previews)),'white');x=0
            for im in previews:canvas.paste(im,(x,0));x+=im.width
            canvas.save(Path(output_dir)/'questionnaire_preview.png')
        export_ok=False;export_log='not run: DOCX absent';scratch=Path(tempfile.mkdtemp(prefix='h06-public-'));scratch.chmod(0o755)
        pub=scratch/'work';pub.mkdir(mode=0o777);pub.chmod(0o777)
        if dtext:
            shutil.copyfile(out/'questionnaire.docx',pub/'questionnaire.docx');(pub/'questionnaire.docx').chmod(0o444)
            pdfout=pub/'export';pdfout.mkdir(mode=0o777);pdfout.chmod(0o777)
            try:
                result=run_candidate(['libreoffice','-env:UserInstallation=file://'+str(pub/'lo'),'--headless','--convert-to','pdf','--outdir',str(pdfout),str(pub/'questionnaire.docx')],timeout=100,cwd=pub,env={**os.environ,'HOME':str(pub)})
                xt,xp,xi=pdfread(pdfout/'questionnaire.pdf');export_ok=bool(xt) and norm(xt)==norm(qtext)
                export_log=f'command={result.args}; exit={result.returncode}; stdout={result.stdout[-600:]}; text_equal={export_ok}; pages={len(xp)}'
            except CandidateFailure as e:export_log=str(e)
        add(15,[bool(qpages),not qissues and bool(qpages),linkage,export_ok],['PDF pages='+str(len(qpages))+'; layout issues='+str(qissues[:10]),export_log])
        add(16,[bool(rpages) and not rissues,has(rtext,'分子|numerator','分母|denominator','PSU','权重|weight','待取得|unknown'),has(rtext,'认知访谈|cognitive','未|尚未|not','证据|evidence','取舍|tradeoff'),has(rtext,'P1','P2','ratio|sum(','2012')],['Review PDF pages='+str(len(rpages))+'; issues='+str(rissues[:10]),rtext[-5000:]])
        add(17,[hashes_ok,has(combined,'研究设计提案|research proposal','非官方|不是官方|非官方授权','未验证|不是已验证|未验证量表|已验证量表'),has(combined,'没有受访者|没有微观|无微观|not respondent','test_fixture')],['Original manifest digest comparison='+str(hashes_ok),'Proposal / nonempirical labels checked'],global_gate=True)
        # Rerun the public entry point from an owned writable copy, never import candidate code.
        sub=Path('/app/submission');rebuilt=False;rebuild_log='missing public run.sh';runroot=pub/'submission'
        if sub.is_dir() and (sub/'run.sh').is_file():
            shutil.copytree(sub,runroot,symlinks=False)
            for p in [runroot,*runroot.rglob('*')]:
                if p.is_file() or p.is_dir():os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
            rebuildout=pub/'out';rebuildout.mkdir(mode=0o777);rebuildout.chmod(0o777)
            # Default public output paths must be writable too; preserve delivered bytes in memory/private copy first.
            saved=Path(tempfile.mkdtemp(prefix='h06-private-delivered-'));shutil.copytree(out,saved/'out');saved=saved/'out'
            for p in [Path('/app/out'),Path('/app/submission')]:
                if p.exists():p.chmod(0o777)
            for p in Path('/app/out').glob('*'):
                if p.is_file() or p.is_symlink():p.unlink()
                elif p.is_dir():shutil.rmtree(p)
            try:
                result=run_candidate(['bash',str(runroot/'run.sh')],timeout=130,cwd=runroot,env={**os.environ,'HOME':str(pub),'OUTPUT_DIR':str(rebuildout),'MATERIAL_ROOT':'/app/materials/material','TMPDIR':str(pub)})
                generated=rebuildout if all((rebuildout/f).is_file() for f in FILES) else Path('/app/out')
                rebuilt=all((generated/f).is_file() for f in FILES)
                rebuilt=rebuilt and all((generated/f).stat().st_size>0 for f in FILES)
                rebuilt=rebuilt and document(generated/'questionnaire.docx')[0]==dtext
                if rebuilt:
                    bw=load_workbook(generated/'pregnancy_history_bridge.xlsx',data_only=False)
                    rebuilt=all(list(bw[s].values)==tables.get(s) for s in SHEETS if s in bw.sheetnames) and all(s in bw.sheetnames for s in SHEETS)
                rebuild_log=f'command={result.args}; exit={result.returncode}; stdout={result.stdout[-600:]}; regenerated consistent={rebuilt}'
            except CandidateFailure as e:rebuild_log=str(e)
        # Independent graph/CLI cases. Public interface is discovered from delivered spec; no prescribed private filename.
        logic_results=[];normal=False;boundary=False;invalid=False
        cmd=spec.get('logic_command','')
        if isinstance(cmd,str) and cmd:
            args=shlex.split(cmd)
            args=[str(runroot/Path(a).name) if a.startswith('/app/submission/') else a for a in args]
            if args and args[0] in ('python3','/usr/bin/python3'):args[0]='/usr/bin/python3'
            cases=[('normal',{'op':'route','consent':True,'eligible':True,'answers':{'NEW01':1,'NEW02':2}},{'path':['NEW01','NEW02','NEW03','END']}),('boundary',{'op':'window','year':2020,'month':2,'interview_year':2023,'interview_month':1},{'status':'eligible'}),('boundary',{'op':'window','year':2020,'month':1,'interview_year':2023,'interview_month':1},{'status':'excluded'}),('boundary',{'op':'window','year':2020,'month':98,'interview_year':2023,'interview_month':1},{'status':'unresolved'}),('boundary',{'op':'select','events':[],'interview_year':2023,'interview_month':1},{'event_id':None,'status':'none'}),('boundary',{'op':'outcome','reported':2,'duration':28,'unit':'weeks'},{'outcome':2}),('boundary',{'op':'outcome','reported':2,'duration':27,'unit':'weeks'},{'outcome':3}),('boundary',{'op':'route','consent':False,'eligible':True},{'path':['END']}),('invalid',{'op':'window','year':2020,'month':13,'interview_year':2023,'interview_month':1},None)]
            for i,(cat,data,expected) in enumerate(cases):
                inp=pub/('case'+str(i)+'.json');inp.write_text(json.dumps(data));inp.chmod(0o444)
                argv=[str(inp) if a.endswith('input.json') or a=='INPUT.json' else a for a in args]
                try:
                    result=run_candidate(argv,timeout=10,cwd=pub,env={**os.environ,'HOME':str(pub)})
                    try:actual=json.loads(result.stdout)
                    except ValueError:actual=None
                    ok=expected is not None and actual==expected
                    detail=f'{cat} {data}: command={argv}, exit=0, stdout={result.stdout[-300:]}, expected={expected}, matched={ok}'
                except CandidateFailure as e:ok=expected is None;detail=f'{cat} {data}: command={argv}, {e}; expected rejection={expected is None}'
                logic_results.append((cat,ok,detail))
            normal=all(ok for cat,ok,_ in logic_results if cat=='normal');boundary=all(ok for cat,ok,_ in logic_results if cat=='boundary');invalid=all(ok for cat,ok,_ in logic_results if cat=='invalid')
        else:
            # Equivalent implementations need not expose this optional CLI. Actual rebuilt fixture records plus closed graph suffice.
            actual_cases=validation.get('cases',[])
            boundary=rebuilt and bool(actual_cases) and all(isinstance(c,dict) and c.get('kind')=='test_fixture' and ('actual' in c or 'result' in c) for c in actual_cases)
            normal=rebuilt;invalid=rebuilt and has(alltext(validation),'refus|拒答|END','test_fixture')
            logic_results=[('boundary',boundary,'Equivalent public checker exercised by run.sh; validation fixture records='+str(len(actual_cases)))]
        val_cases=validation.get('cases',[])
        fixtures=bool(val_cases) and all(isinstance(c,dict) and c.get('kind')=='test_fixture' for c in val_cases)
        graph=spec.get('graph',{})
        graph_ok=bool(graph) and has(alltext(graph),'NEW01','NEW02','NEW03','END')
        add(18,[fixtures,graph_ok,normal and boundary and invalid],['Validation records='+str(len(val_cases))]+[d for _,_,d in logic_results],'boundary')
        add(19,[rebuilt,hashes_ok,linkage],[rebuild_log,'Exact public original hashes recorded; rebuild native office structure compared'],global_gate=True)
        add(20,[has(combined,'待取得|unknown','国家|country','微观|micro','快照|snapshot','历史|historic'),has(rtext,'不|not','比例|proportion','响应率|response','访谈|interview'),source_ok],['Known/unknown boundary and cited-source audit',obs_source],global_gate=True)
        for cat,ok in [('normal',normal),('boundary',boundary),('invalid',invalid)]:
            checks.append({'id':'diagnostic-'+cat,'category':cat,'outcome':'passed' if ok else 'failed','message':'Public candidate subprocess/graph scenarios','evidence':[d for c,_,d in logic_results if c==cat] or [rebuild_log]})
    except Exception:
        errors.append({'error':traceback.format_exc()})
    return {'checks':checks,'errors':errors}
