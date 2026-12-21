"""Independent evidence-driven checks for the twenty public criteria.
Only public inputs are baked in this image. No solution imports or golden hashes.
"""
from pathlib import Path
import os, re, json, hashlib, itertools, io, shutil, tempfile, traceback, subprocess
from collections import Counter
import pymupdf as fitz
from PIL import Image, ImageChops, ImageStat
from verifier_runtime import CandidateFailure, candidate_json, run_candidate

ROOT=Path('/tests/inputs')
WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
CACHE={'.aux','.log','.out','.toc','.xdv','.fls','.fdb_latexmk','.synctex.gz'}

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def text(p):
    try:return p.read_text()
    except (OSError,UnicodeError):return ''
def norm(s):return re.sub(r'\s+',' ',s).strip()
def rgb(im,size):return im.convert('RGB').resize(size,Image.Resampling.LANCZOS)
def distance(a,b):return sum(ImageStat.Stat(ImageChops.difference(a,b)).mean)/3

def oracle():
    catalog=load(ROOT/'release_candidates.json');req=load(ROOT/'release_requirements.json')
    for x in catalog:
        if sha(ROOT/x['file'])!=x['sha256']:raise RuntimeError('Baked public candidate hash mismatch '+x['file'])
    groups={r:[x for x in catalog if x['role']==r] for r in sorted({x['role'] for x in catalog})}
    solutions=[]
    for combo in itertools.product(*groups.values()):
        caps={k:v for x in combo for k,v in x['provides'].items()}
        if all(caps.get(k)==v for x in combo for k,v in x['requires'].items()) and all(caps.get(k)==v for k,v in req['required_capabilities'].items()):solutions.append(combo)
    proof=fitz.open(ROOT/'approved_asset_proof.pdf');winners={};visual={}
    if len(proof)!=len(req['visual_roles']):raise RuntimeError('Proof page/role fixture mismatch')
    for page,role in zip(proof,req['visual_roles']):
        if role not in page.get_text():raise RuntimeError('Proof role label not found on its page: '+role)
        images=page.get_images(full=True)
        if len(images)!=1:raise RuntimeError('Expected one printed proof image per role')
        im=Image.open(io.BytesIO(proof.extract_image(images[0][0])['image'])).convert('RGB')
        scores=sorted((distance(rgb(Image.open(ROOT/x['file']),im.size),im),x['candidate']) for x in groups[role])
        if not (scores[0][0]<8 and scores[1][0]-scores[0][0]>3):raise RuntimeError('Public visual comparison is ambiguous: '+repr(scores))
        winners[role]=scores[0][1];visual[role]={'page':page.number+1,'RGB_errors':scores,'proof_size':im.size}
    final=[s for s in solutions if all(any(x['role']==r and x['candidate']==c for x in s) for r,c in winners.items())]
    if len(solutions)<2 or len(final)!=1:raise RuntimeError('Graph/visual fixture does not attain the advertised multi-solution/unique states')
    return catalog,groups,solutions,{x['role']:x for x in final[0]},visual

def expand(project,file,seen=None):
    seen=set() if seen is None else seen
    p=(project/file).resolve()
    if not p.is_relative_to(project.resolve()) or p in seen or not p.is_file():return ''
    seen=seen|{p};s=text(p)
    return re.sub(r'\\(?:input|include)\{([^}]+)\}',lambda m:expand(project,m[1] if Path(m[1]).suffix else m[1]+'.tex',seen),s)

def canonical(s):
    s=re.sub(r'(?m)(?<!\\)%.*$','',s)
    s=s.replace('/home/original_author/article/','').replace(r'\-','')
    s=re.sub(r'\\url\{([^}]+)\}',lambda m:m[1],s)
    s=re.sub(r'\\(?:begin|end)\{(?:landscape|portrait)\}','',s)
    s=re.sub(r'\\(?:begingroup|endgroup|selectfont|small|footnotesize|normalsize)\b','',s)
    s=re.sub(r'\\fontsize\{[^}]+\}\{[^}]+\}','',s)
    s=re.sub(r'\\setlength\{\\(?:tabcolsep|emergencystretch|parindent|parskip)\}\{[^}]+\}','',s)
    s=re.sub(r'\\renewcommand\{\\arraystretch\}\{[^}]+\}','',s)
    return re.sub(r'\s+','',s)

def objects(s,kind):return re.findall(r'\\begin\{'+kind+r'\}.*?\\end\{'+kind+r'\}',s,re.S)
def math_objects(s):
    return re.findall(r'\\(?:textsubscript|textsuperscript)\{[^}]*\}|\$[^$\n]+\$|\\\[.*?\\\]|\\\(.*?\\\)|\\begin\{(?:equation\*?|align\*?)\}.*?\\end\{(?:equation\*?|align\*?)\}',s,re.S)
def prose(s):
    for k in ['figure','longtable','equation','align']:s=re.sub(r'\\begin\{'+k+r'\*?\}.*?\\end\{'+k+r'\*?\}','',s,flags=re.S)
    return canonical(s)

def pdf_info(path):
    try:d=fitz.open(path)
    except (OSError,RuntimeError,ValueError) as e:raise CandidateFailure('Unreadable PDF '+str(path)+': '+str(e))
    if len(d)==0:raise CandidateFailure('Empty PDF '+str(path))
    return d

def compare_pdf(a,b):
    if len(a)!=len(b):return False,{'pages':[len(a),len(b)],'reason':'page count differs'}
    deltas=[]
    for pa,pb in zip(a,b):
        if norm(pa.get_text())!=norm(pb.get_text()):return False,{'page':pa.number+1,'reason':'page text differs'}
        xa=pa.get_pixmap(alpha=False);xb=pb.get_pixmap(alpha=False)
        if (xa.width,xa.height)!=(xb.width,xb.height):return False,{'page':pa.number+1,'reason':'page geometry differs'}
        aa=Image.frombytes('RGB',(xa.width,xa.height),xa.samples);bb=Image.frombytes('RGB',(xb.width,xb.height),xb.samples)
        hist=ImageChops.difference(aa,bb).histogram();n=xa.width*xa.height*3
        mean=sum((i%256)*v for i,v in enumerate(hist))/n;large=sum(v for i,v in enumerate(hist) if i%256>8)/n
        deltas.append({'page':pa.number+1,'mean':mean,'fraction_gt8':large})
    return all(x['mean']<=.15 and x['fraction_gt8']<=.005 for x in deltas),{'pages':len(a),'render_deltas':deltas}

def writable(root):
    root.chmod(0o777)
    for p in root.rglob('*'):
        if p.is_symlink():raise CandidateFailure('Symlink in candidate source: '+str(p))
        os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() else 0o644)
    os.chown(root,65534,65534)

def invoke(argv,cwd,home,timeout=75,allow_failure=False):
    env=dict(os.environ,HOME=str(home),TMPDIR=str(home),XDG_CACHE_HOME=str(home/'cache'),TEXMFVAR=str(home/'texmf-var'),TEXMFCONFIG=str(home/'texmf-config'))
    def demote():
        os.setgroups([]);os.setgid(65534);os.setuid(65534)
    ev={'argv':argv,'cwd':str(cwd)}
    try:
        import signal
        p=subprocess.Popen(argv,cwd=str(cwd),env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,preexec_fn=demote,start_new_session=True)
        timed_out=False
        try:stdout,stderr=p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out=True;os.killpg(p.pid,signal.SIGKILL);stdout,stderr=p.communicate()
        ev.update({'returncode':p.returncode,'timed_out':timed_out,'xelatex_passes':stdout.count('This is XeTeX'),'stdout':stdout[-3500:],'stderr':stderr[-2500:]})
        return p.returncode==0 and not timed_out,ev
    except (OSError,UnicodeError) as e:
        ev['failure']=str(e);return False,ev

def clean_copy(project,dest):
    shutil.copytree(project,dest,symlinks=True)
    for p in list(dest.rglob('*')):
        if p.is_file() and (p.suffix in CACHE or p.suffix=='.pdf'):p.unlink()
    writable(dest)

def _evaluate_original(output_dir):
    checks=[];errors=[];observations={};scores={}
    def score(n,samples,evidence,category='normal',global_rule=False):
        samples=list(samples);den=len(samples) or 1;num=sum(bool(x) for x in samples)
        ratio=(int(bool(samples) and all(samples)) if global_rule else num/den)
        scores[n]=(ratio,category,[{'aggregation':'global all-or-nothing' if global_rule else 'independent objects: conforming/required','numerator':num,'denominator':den},*evidence])
    out=Path('/app/out');project=out/'portable'
    try:
        catalog,groups,solutions,expected,visual=oracle()
        reports={};bad={}
        for name in ['resource_manifest','execution_report','decisions','relocation_report','resolution_audit','editorial_engineering']:
            try:reports[name]=candidate_json(out/(name+'.json'))
            except CandidateFailure as e:reports[name]=None;bad[name]=str(e)
        for name,value in list(reports.items()):
            if value is not None and not isinstance(value,(dict,list)):
                bad[name]='JSON root must be an object or array';reports[name]=None
        ex=reports['execution_report']
        if isinstance(ex,dict) and any(not isinstance(ex.get(k,{}),dict) for k in ['inputs','outputs']):
            bad['execution_report']='Hash collections must be objects';reports['execution_report']=None
        rel=reports['relocation_report']
        if isinstance(rel,dict) and (not isinstance(rel.get('runs',[]),list) or any(not isinstance(x,dict) for x in rel.get('runs',[]))):
            bad['relocation_report']='runs must be an array of objects';reports['relocation_report']=None
        man=reports['resource_manifest']
        if isinstance(man,dict) and not isinstance(man.get('files',[]),list):
            bad['resource_manifest']='files must be an array';reports['resource_manifest']=None
        files=[p for p in project.rglob('*') if p.is_file()] if project.is_dir() else []
        sourcefiles=[p for p in files if p.suffix not in CACHE and p.suffix!='.pdf' and not p.name.startswith('.')]
        main=text(project/'main.tex');alltex=expand(project,'main.tex') if project.is_dir() else ''
        body=alltex.split(r'\begin{document}',1)[-1].rsplit(r'\end{document}',1)[0] if r'\begin{document}' in alltex else ''
        original=text(ROOT/'broken_project/sections/body.tex')
        actual={r:[x for x in xs if (project/r).is_file() and sha(project/r)==x['sha256']] for r,xs in groups.items()}
        feasible=[s for s in solutions if all(x in actual[x['role']] for x in s)]
        selected_ok=all(expected[r] in actual[r] for r in groups)
        audit_dump=json.dumps(reports['resolution_audit'],ensure_ascii=False)
        intended={r:[x['candidate'] for x in actual[r]] for r in groups}
        visual_samples=[expected[r] in actual[r] for r in visual]
        score(1,[selected_ok and len(feasible)==1],[{'files':intended,'visual':visual,'compatible_sets':len(feasible)}],global_rule=True)
        score(2,[len(feasible)==1 and all(x['candidate'] in audit_dump for x in feasible[0])],[{'full_transitive_sets':[[x['candidate'] for x in s] for s in feasible],'audit':'resolution_audit.json'}],global_rule=True)
        score(3,visual_samples,[{'proof_comparisons':visual,'selected_file_candidates':intended}])
        score(5,[selected_ok and len(feasible)==1 and all(x['candidate'] in audit_dump for x in expected.values())],[{'graph_only_solutions':len(solutions),'joint_solutions':1,'selected_records':intended,'resolution_audit_present':reports['resolution_audit'] is not None}],global_rule=True)
        hashes={sha(p):str(p.relative_to(project)) for p in sourcefiles}
        incompatible=[x for x in catalog if x not in expected.values() and x['sha256'] not in {y['sha256'] for y in expected.values()}]
        badfiles=[hashes[x['sha256']] for x in incompatible if x['sha256'] in hashes]
        score(6,[not badfiles and bool(sourcefiles)],[{'incompatible_active_files':badfiles,'source_files':[str(p.relative_to(project)) for p in sourcefiles]}],global_rule=True)
        body_ok=bool(body) and prose(body)==prose(original)
        score(7,[body_ok],[{'source':'broken_project/sections/body.tex','candidate':'portable/main.tex dependency expansion','original_prose_sha':hashlib.sha256(prose(original).encode()).hexdigest(),'candidate_prose_sha':hashlib.sha256(prose(body).encode()).hexdigest()}])
        maths=math_objects(original);cmaths=math_objects(body)
        score(8,[bool(body) and Counter(canonical(x) for x in maths)==Counter(canonical(x) for x in cmaths)],[{'math_objects_original':len(maths),'math_objects_candidate':len(cmaths),'native_source':bool(body),'objects':maths[:12]}])
        tables=objects(original,'longtable');ctables=objects(body,'longtable');figures=objects(original,'figure');cfigures=objects(body,'figure')
        score(9,[bool(tables) and Counter(map(canonical,tables))==Counter(map(canonical,ctables)),bool(figures) and Counter(map(canonical,figures))==Counter(map(canonical,cfigures)) and all(visual_samples)],[{'native_tables':[len(tables),len(ctables)],'figure_caption_objects':[len(figures),len(cfigures)],'role_identity':dict(zip(visual,visual_samples))}])
        # Sources can contain DOI links in prose; reject only external project dependency paths.
        refs=re.findall(r'\\(?:input|include|includegraphics)(?:\[[^\]]*\])?\{([^}]+)\}',alltex)
        external=[r for r in refs if r.startswith(('/', '~')) or '://' in r or '..' in Path(r).parts]
        escape=[str(p) for p in project.rglob('*') if p.is_symlink()] if project.exists() else []
        score(4,[bool(main) and not external and not escape],[{'external_dependency_paths':external,'symlinks':escape,'expanded_tex_chars':len(alltex)}],global_rule=True)
        # Actual execution from fresh, differently shaped absolute paths, from unrelated cwd.
        buildruns=[];docs=[];logs=[];scratch=Path(tempfile.mkdtemp(prefix='verify-native-'));scratch.chmod(0o755)
        for case in ['normal','boundary path with spaces']:
            dest=scratch/case;home=scratch/(case.replace(' ','_')+'-home');home.mkdir();home.chmod(0o777)
            if project.is_dir() and (project/'build.sh').is_file() and not escape:
                clean_copy(project,dest)
                ok,run=invoke(['bash',str(dest/'build.sh')],scratch,home)
                log=text(dest/'main.log');logs.append(log)
                if ok:
                    try:docs.append(pdf_info(dest/'main.pdf'))
                    except CandidateFailure as e:ok=False;run['failure']=str(e);docs.append(None)
                else:docs.append(None)
                run['category']='normal' if case=='normal' else 'boundary';run['clean_cache']=True;run['log_tail']=log[-2000:];buildruns.append((ok,run,dest))
            else:docs.append(None);logs.append('');buildruns.append((False,{'case':case,'failure':'Missing build.sh/project or unsafe link'},dest))
        # Negative case actually reaches missing-image state before invoking build.sh.
        negative=False;negative_ev={'reason':'no project'}
        if buildruns[0][0]:
            dest=scratch/'invalid-missing-image';clean_copy(project,dest);missing=dest/'media/image1.png'
            if missing.is_file() and re.search(r'includegraphics[^\n]*image1\.png',body):
                missing.unlink();home=scratch/'invalid-home';home.mkdir();home.chmod(0o777)
                ok,negative_ev=invoke(['bash',str(dest/'build.sh')],scratch,home,timeout=40)
                invalid_log=text(dest/'main.log')
                negative=(not ok and 'image1.png' in invalid_log and ('not found' in invalid_log or 'Unable to load' in invalid_log))
                negative_ev.update({'removed_existing_active_image':'media/image1.png','log_tail':invalid_log[-2000:],'partial_pdf_after_failed_tex':(dest/'main.pdf').exists()})
        score(11,[ok and run.get('xelatex_passes',0)>=2 and not re.search(r'undefined references|multiply defined|Missing character:',log,re.I) for (ok,run,_),log in zip(buildruns,logs)],[{'executions':[r for _,r,_ in buildruns]}])
        score(12,[r[0] for r in buildruns],[{'executions':[r for _,r,_ in buildruns]}],'boundary')
        same=False;comparison={'reason':'one or both clean builds failed'}
        if all(d is not None for d in docs):same,comparison=compare_pdf(*docs)
        score(13,[same],[comparison],'boundary',True)
        archive=None
        try:archive=pdf_info(out/'archive.pdf')
        except CandidateFailure as e:observations['archive']=str(e)
        same_archive=False;archive_comparison={'reason':observations.get('archive','no rebuilt PDF')}
        if archive is not None and docs[1] is not None:same_archive,archive_comparison=compare_pdf(archive,docs[1])
        score(18,[same_archive],[{'archive.pdf_vs_clean_final_build':archive_comparison}])
        d=archive
        fontpages=[];layoutpages=[];fontobs=[];layoutobs=[]
        if d is not None:
            for p in d:
                spans=[s for b in p.get_text('dict')['blocks'] if 'lines' in b for l in b['lines'] for s in l['spans'] if s['text'].strip()]
                serif=[s for s in spans if s['font'].startswith('DejaVuSerif')]
                fontpages.append(bool(serif) and not any('\ufffd' in s['text'] for s in spans))
                fontobs.append({'page':p.number+1,'fonts':sorted({s['font'] for s in spans}),'body_sizes':Counter(round(s['size'],1) for s in serif).most_common(4)})
                box=p.rect;bounds=[s['bbox'] for s in spans if not (s['text'].strip().isdigit() and s['bbox'][1]>box.height-65)]
                a4=abs(box.width-595.276)<2.835 and abs(box.height-841.89)<2.835
                boundsok=all(b[0]>=68 and b[2]<=box.width-68 and b[1]>=65 and b[3]<=box.height-68 for b in bounds)
                # Images/drawings must be completely on page and inside text width.
                images=p.get_image_info();imageok=all(fitz.Rect(x['bbox']).x0>=68 and fitz.Rect(x['bbox']).x1<=box.width-68 and fitz.Rect(x['bbox']).y0>=0 and fitz.Rect(x['bbox']).y1<=box.height for x in images)
                tablepage=bool(re.search(r'Books that Assert|Number of Books|Attr.*ion.*Trend.*Impact',p.get_text(),re.I))
                smallspans=[s for s in spans if tablepage and s['font'].startswith('DejaVuSerif') and s['bbox'][1]<box.height-65 and s['size']<8.8]
                layoutpages.append(a4 and boundsok and imageok and not smallspans)
                layoutobs.append({'page':p.number+1,'size_pt':[box.width,box.height],'text_inside_margin':boundsok,'images_inside_margin':imageok,'image_count':len(images)})
        profileok=('DejaVu Serif' in main and re.search(r'(?:11pt)',main) and (r'\setstretch{1.5}' in main or r'\onehalfspacing' in main))
        # Check actual loaded font, body size, no missing glyph log and native body settings.
        actualsizes=[s for x in fontobs for s,n in x['body_sizes'] if 10.8<=s<=11.2]
        score(10,[bool(fontpages) and all(fontpages) and bool(actualsizes) and bool(profileok) and not any('Missing character:' in l for l in logs)],[{'pages':fontobs,'profile_source_ok':bool(profileok),'logs':['normal/main.log','boundary path with spaces/main.log']}])
        score(14,layoutpages or [False],[{'pages':layoutobs,'table_minimum_pt':re.findall(r'\\fontsize\{([^}]+)\}',body),'overfull_boxes':[re.findall(r'Overfull \\hbox[^\n]*',l)[:10] for l in logs]}])
        # Independently reopen derived editable content in pinned Writer, not a version-only probe.
        native=False;native_ev={'reason':'missing source or build'}
        if buildruns[0][0]:
            dest=buildruns[0][2];home=scratch/'writer-home';home.mkdir();home.chmod(0o777)
            ok,pandoc_ev=invoke(['pandoc',str(dest/'main.tex'),'--resource-path='+str(dest),'-o',str(dest/'native-check.docx')],dest,home,timeout=35)
            if ok:
                ok,lo_ev=invoke(['libreoffice','-env:UserInstallation='+(home/'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',str(dest/'writer'),str(dest/'native-check.docx')],dest,home,timeout=45)
                native_ev={'pandoc':pandoc_ev,'writer':lo_ev}
                if ok and (dest/'writer/native-check.pdf').is_file():
                    from docx import Document
                    try:
                        nd=Document(dest/'native-check.docx');np=pdf_info(dest/'writer/native-check.pdf')
                        native=len(nd.tables)>=len(tables)>0 and len(nd.inline_shapes)>=len(figures)>0 and 'Foundations of climate change denial' in ''.join(p.get_text() for p in np)
                        native_ev.update({'native_tables':len(nd.tables),'native_images':len(nd.inline_shapes),'Writer_searchable_pages':len(np)})
                    except (ValueError,KeyError,CandidateFailure) as e:native_ev['failure']=str(e)
            else:native_ev=pandoc_ev
        score(15,[bool(body) and bool(ctables) and bool(cfigures) and native],[{'native_reopen':native_ev,'source_files':[str(p.relative_to(project)) for p in sourcefiles]}])
        engineering=reports['editorial_engineering'];edump=json.dumps(engineering,ensure_ascii=False)
        audit=reports['resolution_audit']
        score(16,[bool(engineering) and all(x['candidate'] in edump for x in catalog) and ('RGB' in edump or 'pixel' in edump or '颜色' in edump),bool(audit) and all(x['candidate'] in audit_dump for x in expected.values()) and all(k in audit_dump for x in expected.values() for k in x['requires'])],[{'editorial_engineering':engineering,'resolution_audit':audit}])
        manifest=reports['resource_manifest'];manifest_dump=json.dumps(manifest)
        entries=manifest if isinstance(manifest,list) else (manifest.get('files',[]) if isinstance(manifest,dict) else [])
        entrymap={e.get('path'):e for e in entries if isinstance(e,dict) and isinstance(e.get('path'),str)}
        needed=[p for p in sourcefiles if p.suffix in ('.tex','.png','.jpg','.jpeg','.sty','.cls','.bib','.ttf','.otf') or p.name=='build.sh']
        covered=[]
        for p in needed:
            e=entrymap.get(str(p.relative_to(project)),{});covered.append(e.get('sha256')==sha(p) and bool(e.get('role')) and ('source' in e or 'source_candidate' in e))
        caches_in_manifest=[e for e in entrymap if e and Path(e).suffix in CACHE]
        score(17,[bool(covered) and all(covered) and not caches_in_manifest],[{'required':[str(p.relative_to(project)) for p in needed],'covered':sum(covered),'caches':caches_in_manifest,'manifest':manifest}])
        execution=reports['execution_report'];receipt=[]
        if isinstance(execution,dict):
            for name,h in execution.get('inputs',{}).items():
                p=ROOT/name;receipt.append(p.is_file() and sha(p)==(h.get('sha256') if isinstance(h,dict) else h))
            for name,h in execution.get('outputs',{}).items():
                p=out/name;receipt.append(p.is_file() and sha(p)==(h.get('sha256') if isinstance(h,dict) else h))
        relocation=reports['relocation_report'];rruns=relocation.get('runs',[]) if isinstance(relocation,dict) else []
        receiptreq=bool(execution) and isinstance(execution,dict) and bool(execution.get('commands')) and bool(execution.get('tools')) and len(rruns)>=2
        if not isinstance(rruns,list):rruns=[]
        score(20,[bool(receipt) and all(receipt) and receiptreq],[{'hashes_verified':sum(receipt),'hashes_observed':len(receipt),'command_records':execution.get('commands',[]) if isinstance(execution,dict) else [],'relocation_paths':[x.get('absolute_path') for x in rruns],'malformed_reports':bad}])
        # A public no-argument entry is re-executed using only baked public material.
        # Preserve delivered output separately while providing writable clean /app/out.
        public_ok=False;public_ev={'reason':'missing run.sh'};entry=Path('/app/submission/run.sh')
        if entry.is_file():
            delivered=Path('/app/delivered-out')
            if delivered.exists():shutil.rmtree(delivered)
            delivered.mkdir()
            for child in list(out.iterdir()):shutil.move(str(child),str(delivered/child.name))
            out.chmod(0o777)
            home=scratch/'entry-home';home.mkdir();home.chmod(0o777)
            try:
                public_ok,public_ev=invoke(['bash',str(entry)],scratch,home,timeout=100)
                public_ok=public_ok and (out/'portable/main.tex').is_file() and (out/'archive.pdf').is_file()
                if public_ok:
                    p=pdf_info(out/'archive.pdf');public_ok='Foundations of climate change denial' in ''.join(x.get_text() for x in p)
            finally:
                for child in list(out.iterdir()):
                    if child.is_dir():shutil.rmtree(child)
                    else:child.unlink()
                for child in list(delivered.iterdir()):shutil.move(str(child),str(out/child.name))
                delivered.rmdir()
        score(19,[public_ok,all(r[0] for r in buildruns)],[{'public_no_argument_entry':public_ev,'build_entry_executions':[r for _,r,_ in buildruns],'invalid_missing_image':negative_ev,'negative_state_reached':negative}],global_rule=True)
        checks.append({'id':'diagnostic-invalid-resource','category':'invalid','outcome':'passed' if negative else 'failed','message':'Removed an existing active image and executed build; require nonzero exit and missing-image diagnostic (TeX can leave a partial PDF).','evidence':[negative_ev]})
    except Exception as e:
        errors.append({'error':str(e),'traceback':traceback.format_exc()[-8000:]})
    for n,weight in enumerate(WEIGHTS,1):
        ratio,category,evidence=scores.get(n,(0,'normal',[{'reason':'Evaluation interrupted by verifier error' if errors else 'Required artifact absent'}]))
        points=weight*ratio;ident='A12-3-C%02d'%n
        checks.append({'id':ident,'rubric_id':ident,'max_points':weight,'points':points,'category':category,'outcome':'passed' if points==weight else 'failed','message':'%s: %g/%g points'%(ident,points,weight),'evidence':evidence})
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
