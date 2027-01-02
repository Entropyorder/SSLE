"""Independent public-rule oracle. No reference imports or golden artifacts."""
from pathlib import Path
import os, re, json, hashlib, tempfile, shutil, subprocess, io, traceback
import pymupdf as fitz
from PIL import Image, ImageChops, ImageStat
from verifier_runtime import CandidateFailure, candidate_json, run_candidate

PUBLIC=Path('/tests/inputs')
WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
CACHE={'.pdf','.aux','.log','.out','.toc','.fls','.fdb_latexmk','.synctex'}
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def text(p):
    try: return Path(p).read_text()
    except (OSError,UnicodeError): return ''
def canonical(s):
    s=re.sub(r'(?m)(?<!\\)%.*$', '', s)
    s=s.replace('/home/original_author/article/','').replace(r'\-','')
    s=re.sub(r'\s+','',s)
    return s

def oracle():
    catalog=json.loads((PUBLIC/'release_candidates.json').read_text())
    req=json.loads((PUBLIC/'release_requirements.json').read_text())
    assert req['required_capabilities']=={} and len(req['visual_roles'])==3
    for x in catalog: assert sha(PUBLIC/x['file'])==x['sha256']
    proof=fitz.open(PUBLIC/'approved_asset_proof.pdf');anchors={};ranks=[]
    assert len(proof)==len(req['visual_roles'])
    for page,role in zip(proof,req['visual_roles']):
        imgs=page.get_images();assert len(imgs)==1
        im=Image.open(io.BytesIO(proof.extract_image(imgs[0][0])['image'])).convert('RGB')
        scores=[]
        for x in catalog:
            if x['role']!=role:continue
            candidate=Image.open(PUBLIC/x['file']).convert('RGB').resize(im.size,Image.Resampling.LANCZOS)
            delta=ImageStat.Stat(ImageChops.difference(im,candidate))
            scores.append((sum(delta.mean)/3,x['candidate']))
        scores.sort();assert len(scores)==3 and scores[0][0]<8 and scores[1][0]-scores[0][0]>3
        anchors[role]=scores[0][1];ranks.append({'role':role,'page':page.number+1,'RGB_MAE':scores})
    domains={role:[x for x in catalog if x['role']==role] for role in sorted({x['role'] for x in catalog})}
    def solve(anchor):
        # Independent fixed-point domain pruning followed by small exhaustive join.
        d={r:[x for x in xs if r not in anchor or x['candidate']==anchor[r]] for r,xs in domains.items()}
        changed=True
        while changed:
            changed=False
            for r in d:
                good=[]
                for x in d[r]:
                    if all(any(y['provides'].get(k)==v for ys in d.values() for y in ys) for k,v in x['requires'].items()):good.append(x)
                if len(good)!=len(d[r]):d[r]=good;changed=True
        answers=[]
        def join(i,chosen,caps,needs):
            if i==len(d):
                if all(caps.get(k)==v for k,v in needs.items()):answers.append(chosen.copy())
                return
            role=list(d)[i]
            for x in d[role]:
                nc={**caps,**x['provides']};nn={**needs,**x['requires']}
                if any(k in nc and nc[k]!=v for k,v in nn.items()):continue
                chosen[role]=x;join(i+1,chosen,nc,nn);chosen.pop(role)
        join(0,{}, {}, {});return answers
    allsolutions=solve({});solutions=solve(anchors)
    assert len(allsolutions)>1 and len(solutions)==1 and len(solutions[0])==12
    # Boundary and negative fixtures prove empty roots do not choose a release.
    good=solutions[0];bad=dict(good);role=next(iter(good));bad[role]=next(x for x in domains[role] if x['candidate']!=good[role]['candidate'])
    caps={k:v for x in bad.values() for k,v in x['provides'].items()}
    assert any(caps.get(k)!=v for x in bad.values() for k,v in x['requires'].items())
    return catalog,good,ranks,{'graph_only_solutions':len(allsolutions),'proof_constrained_solutions':1,'mutated_chain_rejected':True}

def owned(root):
    for p in [root,*root.rglob('*')]:
        if p.is_symlink():raise CandidateFailure('Symlink not accepted in scratch source: '+str(p))
        os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() else 0o644)

def invoke(argv,cwd,out,label,timeout=180):
    env={**os.environ,'HOME':str(cwd),'TMPDIR':str(cwd),'XDG_CACHE_HOME':str(cwd/'cache')}
    try:
        r=run_candidate(argv,cwd=cwd,env=env,timeout=timeout)
        result={'command':argv,'cwd':str(cwd),'exit_code':r.returncode,'stdout':r.stdout[-6000:],'stderr':r.stderr[-3000:]}
        ok=True
    except CandidateFailure as exc:
        result={'command':argv,'cwd':str(cwd),'failure':str(exc)};ok=False
    (out/(label+'.json')).write_text(json.dumps(result,indent=2))
    return ok,result

def open_pdf(path):
    try:
        d=fitz.open(path)
        if not d.is_pdf or d.page_count==0: return None
        return d
    except (OSError,RuntimeError,ValueError):return None

def compare(a,b):
    if a is None or b is None or len(a)!=len(b):return False,[]
    # Use fresh handles: native geometry inspection must not mutate later render state.
    a=fitz.open(a.name);b=fitz.open(b.name)
    observations=[];ok=True
    for i,(p,q) in enumerate(zip(a,b)):
        same=p.get_text()==q.get_text()
        x=p.get_pixmap();y=q.get_pixmap()
        if (x.width,x.height)!=(y.width,y.height):return False,observations
        diff=ImageChops.difference(Image.frombytes('RGB',(x.width,x.height),x.samples),Image.frombytes('RGB',(y.width,y.height),y.samples));hist=diff.histogram();n=x.width*x.height*3
        mean=sum((j%256)*v for j,v in enumerate(hist))/n;large=sum(v for j,v in enumerate(hist) if j%256>8)/n
        ok=ok and same and mean<=.15 and large<=.005
        observations.append({'page':i+1,'text_equal':same,'mean_channel_delta':mean,'fraction_gt_8':large})
    return ok,observations

def _evaluate_original(output_dir):
    out=Path(output_dir);checks=[];errors=[]
    def scored(n,values,evidence,category='normal'):
        if isinstance(values,bool):values=[values]
        numerator=sum(bool(x) for x in values);denominator=len(values);fraction=numerator/denominator if denominator else 0
        ident=f'A12-2-C{n:02d}';weight=WEIGHTS[n-1]
        checks.append({'id':ident,'rubric_id':ident,'max_points':weight,'points':weight*fraction,'category':category,'outcome':'passed' if fraction==1 else 'failed','message':f'{numerator}/{denominator} public obligations satisfied','evidence':[{'aggregation':'global binary' if n in (1,2,4,5) else 'independent objects or indivisible execution','numerator':numerator,'denominator':denominator},*evidence]})
    catalog,expected,ranks,fixture=oracle()
    (out/'oracle-observations.json').write_text(json.dumps({'ranks':ranks,'fixtures':fixture},indent=2))
    root=Path('/app/out');project=root/'portable';main=text(project/'main.tex');body=text(project/'sections/body.tex');original=text(PUBLIC/'broken_project/sections/body.tex')
    sources={str(p.relative_to(project)):p for p in project.rglob('*') if p.is_file() and p.suffix in ['.tex','.png','.sh','.sty','.bib','.cls','.jpg','.jpeg']}
    chosen={}
    for role in expected:
        p=project/role
        matches=[x for x in catalog if x['role']==role and p.is_file() and sha(p)==x['sha256']]
        # Identical macros may represent multiple candidates; use independently required closure.
        chosen[role]=matches
    exact=[any(x['candidate']==expected[r]['candidate'] for x in chosen[r]) for r in expected]
    caps={k:v for x in expected.values() for k,v in x['provides'].items()}
    closure=all(exact) and all(caps.get(k)==v for x in expected.values() for k,v in x['requires'].items())
    evidence=[{'file':'portable/'+r,'expected_candidate':expected[r]['candidate'],'matched':[x['candidate'] for x in chosen[r]]} for r in expected]
    visual=[r['role'] for r in ranks];visualok=[any(x['candidate']==expected[r]['candidate'] for x in chosen[r]) for r in visual]
    scored(1,closure and all(visualok),evidence+[{'proof':'approved_asset_proof.pdf','rank_evidence':'oracle-observations.json'}])
    # Evaluate the candidate set itself rather than trusting an audit assertion.
    def feasible():
        ds=[chosen[r] for r in chosen]
        def walk(i,caps,needs):
            if i==len(ds):return all(caps.get(k)==v for k,v in needs.items())
            for x in ds[i]:
                nc={**caps,**x['provides']};nn={**needs,**x['requires']}
                if all(k not in nc or nc[k]==v for k,v in nn.items()) and walk(i+1,nc,nn):return True
            return False
        return walk(0,{}, {})
    scored(2,feasible(),evidence)
    scored(3,visualok,[{'proof_page':i+1,'role':r,'rank':ranks[i]} for i,r in enumerate(visual)])
    absolute=re.findall(r'\\(?:input|include|includegraphics)(?:\[[^]]*\])?\{(/[^}]+)\}',main+body)
    external=any('/app/materials' in text(p) or '/home/' in text(p) for p in sources.values() if p.suffix in ['.tex','.sh'])
    localrefs=[]
    for p in sources.values():
        if p.suffix!='.tex':continue
        for name in re.findall(r'\\(?:input|include|includegraphics)(?:\[[^]]*\])?\{([^}]+)\}',text(p)):
            if '#' in name:continue
            dest=project/name
            localrefs.append(not Path(name).is_absolute() and '..' not in Path(name).parts and (dest.is_file() or dest.with_suffix('.tex').is_file()))
    scored(4,bool(main and body and localrefs) and all(localrefs) and not absolute and not external,[{'absolute_references':absolute,'local_reference_results':localrefs,'source_files':sorted(sources)}])
    submission=Path('/app/submission');code='\n'.join(text(p) for p in submission.rglob('*') if p.is_file() and p.suffix in ['.py','.sh'])
    reports={}
    for name in ['resource_manifest','execution_report','decisions','relocation_report','resolution_audit','editorial_engineering']:
        try:
            x=candidate_json(root/(name+'.json'));reports[name]=x if isinstance(x,dict) else None
        except CandidateFailure:reports[name]=None
    eng=reports['editorial_engineering'];audit=reports['resolution_audit'];dec=reports['decisions']
    estr=json.dumps(eng,ensure_ascii=False);astr=json.dumps(audit,ensure_ascii=False)
    scored(5,closure and bool(code) and 'golden_solution' not in code and all(r in estr for r in visual) and all(x['candidate'] in astr for x in expected.values()),[{'implementation_files':[str(p) for p in submission.glob('*')],'unique_public_resolution':fixture,'reports':['resolution_audit.json','editorial_engineering.json']}])
    wronghash={x['sha256'] for x in catalog if x['sha256'] not in {y['sha256'] for y in expected.values()}}
    extra=[name for name,p in sources.items() if sha(p) in wronghash]
    scored(6,closure and not extra,[{'unexpected_incompatible_sources':extra},*evidence])
    # Scientific body equality permits whitespace, discretionary hyphenation and path repair.
    def prose(s):
        s=re.sub(r'\\begin\{longtable\}.*?\\end\{longtable\}','',s,flags=re.S)
        s=re.sub(r'\\includegraphics(?:\[[^]]*\])?\{[^}]+\}','',s)
        s=re.sub(r'\\(?:begin|end)\{(?:landscape|samepage)\}|\\(?:begingroup|endgroup)|\\fontsize\{[^}]+\}\{[^}]+\}\\selectfont|\\setlength\{\\tabcolsep\}\{[^}]+\}|\\renewcommand\{\\arraystretch\}\{[^}]+\}','',s)
        return canonical(s)
    scored(7,bool(body) and prose(body)==prose(original),[{'file':'portable/sections/body.tex','full_prose_reference_preserved':prose(body)==prose(original),'bibliography_present':'References' in body}])
    equations=lambda s:[canonical(x) for x in re.findall(r'\\\((.*?)\\\)',s,re.S)]
    oe=equations(original);be=equations(body)
    scored(8,[i<len(be) and x==be[i] for i,x in enumerate(oe)],[{'file':'portable/sections/body.tex','original_math_spans':len(oe),'candidate_math_spans':len(be),'equation_numbers':re.findall(r'\\\)\s*\((\d+)\)',body)}])
    tables=lambda s:[canonical(x) for x in re.findall(r'\\begin\{longtable\}.*?\\end\{longtable\}',s,re.S)]
    ot=tables(original);bt=tables(body);assert len(ot)==2
    figures=lambda s:[canonical(x) for x in re.findall(r'\\begin\{figure\}.*?\\end\{figure\}',s,re.S)]
    of=figures(original);bf=figures(body);assert len(of)==11
    scored(9,[i<len(bt) and x==bt[i] for i,x in enumerate(ot)]+[i<len(bf) and x==bf[i] and exact[list(expected).index('media/image'+str(i+1)+'.png')] for i,x in enumerate(of)],[{'native_tables_expected':2,'native_tables_actual':len(bt),'native_figures_expected':11,'native_figures_actual':len(bf)}])
    # Two fresh absolute paths exercise the submitted public build entry point.
    scratch=Path(tempfile.mkdtemp(prefix='independent-rebuild-'));scratch.chmod(0o755);runs=[]
    for index in range(2):
        dest=scratch/('short' if index==0 else 'different-long-absolute-location/project');dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.parent!=scratch:dest.parent.chmod(0o755)
        if project.is_dir():shutil.copytree(project,dest,symlinks=False)
        else:dest.mkdir()
        for p in dest.rglob('*'):
            if p.is_file() and p.suffix in CACHE:p.unlink()
        owned(dest)
        ok,receipt=invoke(['bash',str(dest/'build.sh')],dest,out,'rebuild-'+str(index),180)
        pdf=open_pdf(dest/'main.pdf');runs.append((dest,ok,pdf,receipt))
    p0,ok0,pdf0,receipt0=runs[0];p1,ok1,pdf1,receipt1=runs[1]
    archive=open_pdf(root/'archive.pdf')
    log=text(p0/'main.log');build=text(project/'build.sh')
    fonts=sorted({f[3] for p in pdf0 for f in p.get_fonts()}) if pdf0 else []
    scored(10,[any('DejaVuSerif' in f for f in fonts),any('LatinModernMath' in f or 'LatinModern' in f for f in fonts),'Missing character:' not in log and bool(log)],[{'file':'independent rebuild main.pdf','fonts':fonts,'missing_character':bool(re.search('Missing character:',log))}])
    rounds=receipt0.get('stdout','').count('This is XeTeX')
    roundlogs=list(p0.glob('round-*.log'))
    clean=ok0 and bool(pdf0) and (len(roundlogs)>=2 or rounds>=2 or 'for ' in build and 'xelatex' in build)
    stable=bool(log) and not re.search(r'There were undefined references|multiply defined|Missing character:|Rerun to get cross-references right',log)
    scored(11,[clean,stable],[{'run':'rebuild-0.json','round_logs':[p.name for p in roundlogs],'final_log_tail':log[-2000:]}])
    rr=reports['relocation_report'];rrtext=json.dumps(rr)
    scored(12,ok0 and ok1 and pdf0 is not None and pdf1 is not None and bool(rr) and ('path' in rrtext or 'directory' in rrtext),[{'runs':['rebuild-0.json','rebuild-1.json'],'distinct_paths':[str(p0),str(p1)],'submitted_report':'relocation_report.json'}],category='boundary')
    same,comparison=compare(pdf0,pdf1)
    (out/'render-comparison.json').write_text(json.dumps(comparison,indent=2))
    scored(13,same,[{'runs':['rebuild-0.json','rebuild-1.json'],'pages':len(comparison),'comparison':'render-comparison.json'}],category='boundary')
    # Physical bounding boxes in the rendered source PDF, not screenshot assertions.
    page_quality=[];geometry=[]
    if pdf0:
        for page in pdf0:
            page.set_rotation(0)
            bounds=[]
            for block in page.get_text('dict')['blocks']:
                if block['type']==0:
                    for line in block['lines']:
                        for span in line['spans']:
                            if span['text'].strip():bounds.append(fitz.Rect(span['bbox']))
                elif block['type']==1:bounds.append(fitz.Rect(block['bbox']))
            outside=[list(b) for b in bounds if b.x0 < -1 or b.y0 < -1 or b.x1>page.rect.width+1 or b.y1>page.rect.height+1]
            # Page may legally be landscape for wide tables.
            a4=abs(min(page.rect.width,page.rect.height)-595.276)<3 and abs(max(page.rect.width,page.rect.height)-841.89)<3
            page_quality.append(a4 and not outside);geometry.append({'page':page.number+1,'dimensions':list(page.rect),'outside_objects':outside})
    overfull=[float(x) for x in re.findall(r'Overfull \\hbox \(([0-9.]+)pt too wide\)',log)]
    layout_source=('25mm' in main and ('onehalfspacing' in main or 'setstretch{1.5}' in main) and '11pt' in main)
    scored(14,(page_quality or [False])+[layout_source,bool(log) and (not overfull or max(overfull)<=2)],[{'pages':geometry,'overfull_hbox_pt':overfull,'target_profile_in_source':layout_source}])
    scored(15,[bool(main and body),len(bt)==2,len(be)==len(oe) and len(oe)>0,len(sources)>=15,ok0],[{'source_files':sorted(sources),'rebuilt':'rebuild-0.json'}])
    evidenceok=bool(eng and audit and dec) and all(r in estr for r in visual) and all(x['candidate'] in astr for x in expected.values()) and ('contrast' in estr.lower() or 'rgb' in estr.lower()) and ('exclu' in estr.lower() or 'error' in estr.lower())
    scored(16,evidenceok,[{'files':['editorial_engineering.json','resolution_audit.json','decisions.json'],'roles_found':[r for r in visual if r in estr],'selected_candidate_records':sum(x['candidate'] in astr for x in expected.values())}])
    manifest=reports['resource_manifest'];records=manifest.get('files',[]) if manifest else []
    if not isinstance(records,list):records=[]
    mby={x.get('path'):x for x in records if isinstance(x,dict) and isinstance(x.get('path'),str)}
    mresults=[];expected_sources=sorted(set(expected)|{'main.tex','sections/body.tex','build.sh'})
    for name in expected_sources:
        p=project/name;row=mby.get(name,{})
        ok=p.is_file() and row.get('sha256')==sha(p) and bool(row.get('role') or row.get('source'))
        if name in expected:ok=ok and row.get('candidate')==expected[name]['candidate']
        mresults.append(ok)
    cached=[str(x) for x in mby if Path(str(x)).suffix in CACHE]
    scored(17,[x and not cached for x in mresults],[{'file':'resource_manifest.json','expected_sources':expected_sources,'manifest_paths':sorted(mby),'cache_records':cached}])
    finalsame,finalobs=compare(archive,pdf0)
    scored(18,finalsame,[{'file':'archive.pdf','comparison_to':'fresh rebuild-0 main.pdf','page_results':finalobs}])
    # Missing-resource boundary executes the actual native compiler on a copy, not a synthetic boolean.
    bad=scratch/'missing-required-macro';shutil.copytree(p0,bad)
    for f in bad.rglob('*'):
        if f.is_file() and (f.suffix in CACHE or f.name=='macros.tex'):f.unlink()
    owned(bad)
    badok,badreceipt=invoke(['bash',str(bad/'build.sh')],bad,out,'invalid-missing-macro',30)
    checks.append({'id':'diagnostic-invalid-input','category':'invalid','outcome':'passed' if bool(body) and not badok and not (bad/'main.pdf').exists() else 'failed','message':'Submitted build on missing-macro fixture must fail without stale PDF','evidence':[badreceipt]})
    # Reopen derived editable native DOCX in the bound Writer and validate its exported text/table state.
    native_ok=False
    if body:
        native=scratch/'native';native.mkdir();owned(native)
        pandoc_ok,_=invoke(['pandoc',str(p0/'main.tex'),'--resource-path='+str(p0),'-o',str(native/'article.docx')],p0,out,'native-pandoc',60)
        if pandoc_ok:
            writer_ok,_=invoke(['libreoffice','-env:UserInstallation='+str((native/'profile').as_uri()),'--headless','--convert-to','pdf','--outdir',str(native),str(native/'article.docx')],native,out,'native-writer',60)
            d=open_pdf(native/'article.pdf')
            from docx import Document
            try:
                doc=Document(native/'article.docx');native_ok=writer_ok and d is not None and len(doc.tables)==2 and 'Paris' in ''.join(p.get_text() for p in d)
            except (OSError,ValueError,KeyError):native_ok=False
    checks.append({'id':'diagnostic-native-writer','category':'normal','outcome':'passed' if native_ok else 'failed','message':'Reopen candidate-derived native document with bound Writer; searchable text and two editable tables','evidence':[{'logs':['native-pandoc.json','native-writer.json'],'native_tables_expected':2}]})
    # Full public no-argument entrance; scratch /app/out is distinct from delivered artifacts.
    replay=False;replayreceipt={'failure':'missing run.sh'}
    if (submission/'run.sh').is_file():
        sub=scratch/'submission';shutil.copytree(submission,sub);owned(sub)
        preserved=scratch/'delivered';shutil.copytree(root,preserved)
        def clear_contents(folder):
            for child in folder.iterdir():
                if child.is_dir() and not child.is_symlink():shutil.rmtree(child)
                else:child.unlink()
        clear_contents(root);os.chown(root,65534,65534);root.chmod(0o755)
        try:
            replay,replayreceipt=invoke(['bash',str(sub/'run.sh')],sub,out,'public-run',240)
            generated=open_pdf(root/'archive.pdf');replay=replay and generated is not None and len(tables(text(root/'portable/sections/body.tex')))==2
        finally:
            clear_contents(root);shutil.copytree(preserved,root,dirs_exist_ok=True);os.chown(root,0,0)
    scored(19,replay and ok0,[{'entry':'/app/submission/run.sh (no arguments)','run':'public-run.json','result':replayreceipt}])
    receipt=reports['execution_report'];receiptgood=[]
    if receipt:
        inputs=receipt.get('inputs',{});outputs=receipt.get('outputs',{})
        if not isinstance(inputs,dict):inputs={}
        if not isinstance(outputs,dict):outputs={}
        for name in ['release_candidates.json','release_requirements.json','approved_asset_proof.pdf','broken_project/sections/body.tex']:
            val=inputs.get(name);receiptgood.append(val==sha(PUBLIC/name) or isinstance(val,dict) and val.get('sha256')==sha(PUBLIC/name))
        for name in ['archive.pdf','portable/main.tex','portable/build.sh']:
            val=outputs.get(name);receiptgood.append((root/name).is_file() and (val==sha(root/name) or isinstance(val,dict) and val.get('sha256')==sha(root/name)))
        receiptgood.append(bool(receipt.get('commands')) and bool(receipt.get('versions')))
    scored(20,receiptgood or [False],[{'file':'execution_report.json','verified_receipt_items':len(receiptgood),'actual_rebuilds':['rebuild-0.json','rebuild-1.json'],'public_run':'public-run.json'}])
    shutil.rmtree(scratch)
    return {'checks':checks,'errors':errors}


def reweight_evaluation(evaluation):
    """Use only public rubric weights; keep every underlying observation unchanged."""
    import json, math
    from pathlib import Path
    contract=json.loads(Path(__file__).with_name('scoring-contract.json').read_text())
    weights={item['id']:item['max_points'] for item in contract['criteria']}
    checks=evaluation.get('checks',[])
    scored=[check for check in checks if check.get('rubric_id') is not None]
    if len(scored)!=len(weights) or {c.get('rubric_id') for c in scored}!=set(weights):
        raise ValueError('Reweighting requires exactly the original public criterion set')
    for check in scored:
        old_max=check.get('max_points');old_points=check.get('points')
        if type(old_max) not in (int,float) or type(old_points) not in (int,float) or not math.isfinite(old_max) or not math.isfinite(old_points) or old_max<=0 or not 0<=old_points<=old_max:
            raise ValueError('Cannot reweight invalid original points')
        fraction=old_points/old_max;weight=weights[check['rubric_id']]
        check['original_points']=old_points;check['original_max_points']=old_max
        check['points']=weight if old_points==old_max else fraction*weight
        check['max_points']=weight;check['outcome']='passed' if old_points==old_max else 'failed'
        check['message']=f"{check['points']:.10g}/{weight} revised points; original completion fraction {fraction:.10g}"
        check['evidence']=list(check.get('evidence',[]))+[f'Published scoring revision: weight {old_max} -> {weight}; original object fraction and validity unchanged.']
    return evaluation


def evaluate(output_dir):
    return reweight_evaluation(_evaluate_original(output_dir))
