"""Independent public-contract checks. Candidate execution is always demoted."""
from pathlib import Path
import collections, hashlib, json, os, re, shutil, subprocess, tempfile, traceback, zipfile
import fitz
from lxml import etree as E
from PIL import Image
from verifier_runtime import CandidateFailure, run_candidate, candidate_json

WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main','m':'http://schemas.openxmlformats.org/officeDocument/2006/math'}
INPUT=Path('/tests/inputs')

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def norm(s): return re.sub(r'[^a-z0-9]+','',s.lower().replace('ﬀ','ff').replace('ﬁ','fi').replace('ﬂ','fl'))
def read(p):
    try:return Path(p).read_text()
    except (OSError,UnicodeError):return ''
def xml(p):
    with zipfile.ZipFile(p) as z:return E.fromstring(z.read('word/document.xml'))
def docparas(p):
    r=xml(p)
    return [''.join(x.xpath('.//w:t/text()',namespaces=NS)) for x in r.xpath('//w:body/w:p',namespaces=NS)]
def run_public(argv,cwd=None,timeout=120):
    return run_candidate(argv,cwd=str(cwd) if cwd else None,timeout=timeout,env={**os.environ,'HOME':str(cwd or '/tmp'),'TEXMFVAR':str(cwd or '/tmp')+'/.texmf-var','TEXMFCONFIG':str(cwd or '/tmp')+'/.texmf-config'})
def walk_ast(x,key):
    if isinstance(x,dict):
        if x.get('t')==key:yield x['c']
        for v in x.values():yield from walk_ast(v,key)
    elif isinstance(x,list):
        for v in x:yield from walk_ast(v,key)
def aux(p):
    result={}
    for line in read(p/'main.aux').splitlines():
        m=re.match(r'\\newlabel\{([^}]+)\}\{\{(.*?)\}\{(\d+)\}\{.*\}\{([^{}]*)\}\{[^{}]*\}\}',line)
        if m:result[m[1]]={'value':m[2].strip('{}'),'page':int(m[3]),'target':m[4]}
    return result
def inspect(pdf):
    try:
        with fitz.open(pdf) as d:
            links=[]
            for page in d:
                actual=[]
                for link in page.get_links():
                    target=link.get('page',-1)
                    if target<0:
                        name=link.get('nameddest') or link.get('name')
                        if name:
                            resolved=d.resolve_link(name)
                            if resolved:target=resolved[0]
                    rect=fitz.Rect(link['from'])
                    visible=' '.join(w[4] for w in page.get_text('words') if rect.contains(fitz.Point((w[0]+w[2])/2,(w[1]+w[3])/2)))
                    actual.append({'page':target,'kind':link.get('kind'),'name':link.get('nameddest') or link.get('name'),'from':tuple(rect),'visible':visible})
                links.append(actual)
            return {'text':[p.get_text() for p in d], 'bodytext':[p.get_text(clip=fitz.Rect(0,0,p.rect.width,p.rect.height-60)) for p in d], 'pixels':[hashlib.sha256(p.get_pixmap().samples).hexdigest() for p in d], 'links':links, 'sizes':[(p.rect.width,p.rect.height) for p in d], 'words':[p.get_text('words') for p in d]}
    except (OSError,ValueError,RuntimeError) as exc:raise CandidateFailure('Invalid PDF '+str(pdf)+': '+str(exc))
def writable(root):
    for p in [root,*root.rglob('*')]:
        if p.is_symlink():raise CandidateFailure('Symlink in submitted project '+str(p))
        os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() else 0o644)
    root.chmod(0o777)
def copy_project(source,parent,name):
    if not (source/'main.tex').is_file():raise CandidateFailure('Missing latex/main.tex')
    dest=parent/name
    shutil.copytree(source,dest,ignore=shutil.ignore_patterns('*.aux','*.pdf','*.log','*.out','*.toc','*.fls','*.fdb_latexmk'))
    writable(dest);return dest

def _evaluate_original(output_dir):
    checks=[];errors=[];values={};observations={}
    out=Path('/app/out');project=out/'latex';submission=Path('/app/submission')
    def put(n,success,evidence,den=None):
        if den is None:num,den=int(bool(success)),1
        else:num=int(success)
        values[n]=(num,den)
        observations[n]=[str(e) for e in evidence]+[f'Public aggregation: {num}/{den} applicable objects; '+('global obligation all-or-nothing' if den==1 else 'weight times object completion fraction')]
    def attempt(fn):
        try:return fn(),None
        except CandidateFailure as exc:return None,str(exc)
    try:
        with tempfile.TemporaryDirectory(prefix='a04-verifier-') as temp:
            scratch=Path(temp);scratch.chmod(0o755)
            # Public source oracle is prepared independently, never from reference output.
            oracle=[]
            for name in ['manuscript.docx','supplement_B.docx','supplement.docx']:
                p=subprocess.run(['pandoc',str(INPUT/name),'-t','json'],text=True,capture_output=True,timeout=60)
                if p.returncode:raise RuntimeError('Oracle DOCX parse failed '+p.stderr)
                oracle.append(json.loads(p.stdout))
            originals=docparas(INPUT/'manuscript.docx')
            if len(originals)<50:raise RuntimeError('Unexpected empty manuscript fixture')
            for name in ['supplement_B.docx','supplement.docx']:
                r=xml(INPUT/name)
                if not r.xpath('//m:oMath',namespaces=NS):raise RuntimeError('Supplement math fixture not reached')
                if r.xpath('//w:tbl',namespaces=NS):raise RuntimeError('Unexpected table fixture requires dedicated table oracle')
            alltex='\n'.join(read(p) for p in project.rglob('*.tex')) if project.exists() else ''
            main=read(project/'main.tex');sourcebody=main.split('\\begin{document}')[-1]
            pdf,pdferr=attempt(lambda:inspect(out/'article.pdf'))
            text='\n'.join(pdf['text']) if pdf else ''
            normaltext=norm(text)
            # Paragraph samples retain every source word; numbers/references and math are checked separately.
            paragraphs=[p for p in originals if len(norm(p))>30 and not re.match(r'^\s*(?:Fig\s*\d|\d+\.)',p)]
            passed=[]
            for p in paragraphs:
                words=re.findall(r'[A-Za-z]{3,}',p)
                passed.append(all(norm(word) in normaltext for word in words))
            author_ok=all(norm(p) in normaltext for p in originals[:3] if p.strip())
            put(1,sum(passed)+int(author_ok),[f'article.pdf paragraph conservation {sum(passed)}/{len(passed)}; authors/affiliation={author_ok}',pdferr],len(passed)+1)
            maths=[c[1] for c in walk_ast(oracle[0],'Math')]
            compact=re.sub(r'\s+','',alltex)
            math_ok=[re.sub(r'\s+','',m) in compact for m in maths]
            put(2,sum(math_ok),[f'Native TeX math tokens from {len(maths)} original OMML expressions; {sum(math_ok)} preserved','latex/*.tex'],len(maths))
            # Build fresh baseline twice, independent candidate entry point, never shared agent filesystem.
            runs=[];failures=[]
            for name in ['normal-short','normal-independent-long-path']:
                def build(name=name):
                    d=copy_project(project,scratch,name)
                    result=run_public(['bash','build.sh'],d,180)
                    obs=inspect(d/'main.pdf');return d,obs,aux(d),result.stdout[-1000:]
                result,err=attempt(build)
                if err:failures.append(name+': '+err)
                else:runs.append(result)
            base=runs[0] if runs else None
            labels=base[2] if base else {}
            refs=re.findall(r'\\ref\{([^}]+)\}',sourcebody)
            figlabels=[k for k in labels if k.startswith('fig:') and 'editorial' not in k.lower()]
            # Supplement entry labels need not use reference implementation names.
            pagekeys=re.findall(r'\\pageref\{([^}]+)\}',main)
            keys=list(dict.fromkeys(pagekeys))
            bodies=[read(project/f'supplement_{i}.tex') for i in [1,2]]
            namespaces=[set(re.findall(r'\\label\{([^}]+)\}',b)) for b in bodies]
            order=all(f'\\input{{supplement_{i}.tex}}' in main for i in [1,2]) and main.find('supplement_1.tex')<main.find('supplement_2.tex')
            namespace_ok=bool(base) and order and len(keys)==2 and all(k in labels for k in keys) and bool(namespaces[0]) and bool(namespaces[1]) and namespaces[0].isdisjoint(namespaces[1])
            # Verify both actual excerpt identities and alphabetic headings, no mandated private namespace spelling.
            for i in [0,1]:
                for para in docparas(INPUT/['supplement_B.docx','supplement.docx'][i]):
                    if len(para)>40:namespace_ok &= norm(para) in norm(bodies[i]) or all(norm(w) in norm(bodies[i]) for w in re.findall('[A-Za-z]{4,}',para))
            put(3,namespace_ok,[f'assembly order={order}; entry keys={keys}; body namespaces={list(map(sorted,namespaces))}','latex/main.tex; supplement_1.tex; supplement_2.tex'])
            figure_refs=[k for k in refs if k in figlabels]
            put(4,bool(base) and len(figlabels)==9 and set(figlabels)<=set(figure_refs) and not re.search(r'\bFig\s+[1-9]\b',re.sub(r'\\caption\{[^\n]*','',sourcebody)),[f'Nine figure labels={figlabels}; real prose targets={figure_refs}'])
            supmath=[c[1] for c in walk_ast(oracle[2],'Math')]
            supok=all(re.sub(r'\s+','',m) in re.sub(r'\s+','',bodies[1]) for m in supmath)
            put(5,bool(bodies[1]) and supok and bool(re.search(r'editorial|reproduc',bodies[1],re.I)),[f'supplement_2.tex {len(supmath)} native math expressions; editorial reproduction marker'])
            shifted=None;added=None;shifterr=addererr=None
            if base:
                def shift():
                    d=copy_project(project,scratch,'boundary-insert-one-page')
                    # Insert before actual first entry at an already-cleared boundary.
                    s=read(d/'main.tex')
                    if '\\appendix' not in s:raise CandidateFailure('No appendix boundary for page insertion')
                    (d/'main.tex').write_text(s.replace('\\appendix','\\clearpage\\null\\newpage\n\\appendix',1))
                    run_public(['bash','build.sh'],d,180)
                    return d,inspect(d/'main.pdf'),aux(d)
                shifted,shifterr=attempt(shift)
                def add():
                    d=copy_project(project,scratch,'boundary-insert-editorial-object')
                    s=read(d/'main.tex');s=s.replace('\\begin{document}','\\begin{document}\n\\begin{figure}[htbp]\\centering\\fbox{Editorial test only}\\caption{Editorial counter test}\\label{editorial:counter-probe}\\end{figure}',1)
                    (d/'main.tex').write_text(s);run_public(['bash','build.sh'],d,180)
                    return d,inspect(d/'main.pdf'),aux(d)
                added,addererr=attempt(add)
            def link_targets(obs):return {x['page']+1 for links in obs['links'] for x in links if 'page' in x}
            page_samples=[]
            for k in keys:
                ok=bool(shifted) and k in labels and k in shifted[2]
                if ok:
                    p,q=labels[k]['page'],shifted[2][k]['page']
                    ok=q==p+1 and p in link_targets(base[1]) and q in link_targets(shifted[1])
                    ok=ok and norm(base[1]['bodytext'][p-1])==norm(shifted[1]['bodytext'][q-1])
                    # Confirm a displayed page numeral is itself clickable to the current entry.
                    for obs,target in [(base[1],p),(shifted[1],q)]:
                        ok=ok and any(x['page']==target-1 and re.fullmatch(r'\s*'+str(target)+r'[;.,:]?\s*',x['visible']) for page in obs['links'] for x in page)
                page_samples.append(ok)
            put(6,sum(page_samples) if len(keys)==2 else 0,[f'Live pageref keys={keys}; before={[(k,labels.get(k)) for k in keys]}; after={[(k,shifted[2].get(k)) for k in keys] if shifted else shifterr}; baseline PDF links={base[1]["links"][-4:] if base else []}; shifted links={shifted[1]["links"][-4:] if shifted else []}; samples={page_samples}'],2)
            update=[]
            for k in figlabels:
                update.append(bool(added) and k in added[2] and str(added[2][k]['value']).isdigit() and int(added[2][k]['value'])==int(labels[k]['value'])+1 and k in refs)
            put(7,sum(update) if len(update)==9 else 0,[f'Figure counter insertion AUX before={labels}; after={added[2] if added else addererr}; refs remain same stable labels'],9)
            rebuilt=len(runs)==2 and all('Supplement' in ''.join(r[1]['text']) and r[2] and len(keys)==2 and all(k in r[2] for k in keys) for r in runs)
            put(8,rebuilt,[f'Fresh candidate build.sh invocations={len(runs)}; paths={[str(r[0]) for r in runs]}; failures={failures}'])
            table_count=sum(len(xml(INPUT/name).xpath('//w:tbl',namespaces=NS)) for name in ['manuscript.docx','supplement_B.docx','supplement.docx'])
            put(9,bool(pdf) and table_count==0 and not re.search(r'\\begin\{(?:longtable|tabular)\}',alltex),[f'Original native table count={table_count}; empty table domain requires no invented scientific tables'])
            # Image identity by decoded pixels, not path names/PNG metadata. Bind each caption at actual figure occurrence.
            def imagehash(path):
                with Image.open(path) as im:return (im.size,hashlib.sha256(im.convert('RGB').tobytes()).hexdigest())
            expected=[imagehash(INPUT/'figures'/f'pone.0332886.g{i:03d}.png') for i in range(1,10)]
            figureblocks=re.findall(r'\\begin\{figure\}.*?\\end\{figure\}',sourcebody,re.S)
            imageok=[]
            captions=[p for p in originals if re.match(r'^Fig\s*\d+\.',p)]
            for i in range(9):
                ok=False
                if i<len(figureblocks):
                    block=figureblocks[i];match=re.search(r'\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}',block)
                    if match:
                        file=project/match[1]
                        if file.is_file():
                            try:ok=imagehash(file)==expected[i]
                            except (OSError,ValueError):ok=False
                    if i<len(captions):ok &= all(norm(w) in norm(block) for w in re.findall('[A-Za-z]{4,}',captions[i]))
                imageok.append(ok)
            put(10,sum(imageok),[f'Caption/image binding in source figure order: {imageok}; {len(captions)} original captions'],9)
            closure=bool(base) and (submission/'run.sh').is_file() and os.access(submission/'run.sh',os.X_OK)
            deps=re.findall(r'\\(?:input|include|includegraphics)(?:\[[^\]]*\])?\{([^}]+)\}',alltex)
            closure &= all(not Path(x).is_absolute() and '..' not in Path(x).parts and ((project/x).is_file() or (project/(x+'.tex')).is_file()) for x in deps)
            put(11,closure,[f'Resource references={deps}; independent build={bool(base)}; submission entry present/executable={os.access(submission/"run.sh",os.X_OK)}'])
            bad=[]
            if base:
                for f in ['main.log','round-2.log']:
                    bad.extend(re.findall(r'(?:undefined references|multiply defined|Missing character)[^\n]*',read(base[0]/f),re.I))
            put(12,bool(base) and not bad,[f'Final clean compiler log diagnostics={bad}; '+str(base[0] if base else failures)])
            # Empty table domain; native document actual rendering is still required.
            native_files=list((out/'evidence').rglob('*.docx')) if (out/'evidence').exists() else []
            native_observations=[];native_success=False
            if native_files:
                f=max(native_files,key=lambda p:p.stat().st_size)
                d=scratch/'native-reopen';d.mkdir();writable(d)
                dest=d/f.name;shutil.copyfile(f,dest);os.chown(dest,65534,65534);dest.chmod(0o444)
                def reopen():
                    p=run_public(['libreoffice','-env:UserInstallation='+(d/'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',str(d),str(dest)],d,90)
                    return inspect(dest.with_suffix('.pdf')),p.stdout
                native,err=attempt(reopen)
                if native:
                    try:
                        r=xml(f);actual=xml(INPUT/'manuscript.docx')
                        native_success=len(r.xpath('//m:oMath',namespaces=NS))==len(actual.xpath('//m:oMath',namespaces=NS)) and len(r.xpath('//w:drawing',namespaces=NS))==len(actual.xpath('//w:drawing',namespaces=NS))
                        native_observations=[str(f),'Writer reopened actual candidate DOCX; native OMML/drawings compared; '+native[1]]
                    except (OSError,ValueError,KeyError,zipfile.BadZipFile,E.XMLSyntaxError) as exc:
                        native_observations=['Malformed candidate native DOCX: '+str(exc)]
                else:native_observations=[err]
            a4=bool(pdf) and all(abs(w-595.276)<3 and abs(h-841.89)<3 for w,h in pdf['sizes'])
            put(13,bool(pdf) and table_count==0 and a4 and native_success,[f'Empty long-table domain={table_count==0}; A4 geometry={a4}; native Writer inspection={native_success}',*native_observations])
            over=[]
            if pdf:
                for i,words in enumerate(pdf['words']):
                    for word in words:
                        if word[0]<68 or word[2]>pdf['sizes'][i][0]-68:over.append((i+1,word[:5]))
            put(14,bool(pdf) and not over,[f'PDF text/math right/left bounds 25mm±1mm; overflow samples={over[:20]}'])
            bibliography=[];inrefs=False
            for p in originals:
                if p.strip()=='References':inrefs=True;continue
                if inrefs and p.strip():bibliography.append(p)
            bibok=[all(norm(w) in normaltext for w in re.findall('[A-Za-z0-9]{3,}',p)) for p in bibliography]
            put(15,sum(bibok),[f'Original reference paragraphs conserved {sum(bibok)}/{len(bibok)}; candidate article.pdf'],len(bibok) or 1)
            same=len(runs)==2 and runs[0][1]['text']==runs[1][1]['text'] and runs[0][1]['pixels']==runs[1][1]['pixels']
            put(16,same,[f'Two separate fresh builds page text and rendered pixels equal={same}; {failures}'])
            audit,auditerr=attempt(lambda:candidate_json(out/'resolution_audit.json'))
            reloc,relocerr=attempt(lambda:candidate_json(out/'relocation_report.json'))
            engineering,engerr=attempt(lambda:candidate_json(out/'editorial_engineering.json'))
            reporttext=json.dumps([audit,reloc,engineering])
            evidenceok=bool(audit) and bool(shifted) and bool(added) and all(k in reporttext and str(labels[k]['value']) in reporttext and str(added[2][k]['value']) in reporttext for k in figlabels) and bool(re.search('before',reporttext,re.I)) and bool(re.search('after',reporttext,re.I))
            put(17,evidenceok,[f'Read actual dynamic reports: {auditerr or "resolution_audit.json"}; {engerr or "editorial_engineering.json"}; compare observed AUX values'])
            put(18,bool(pdf) and bool(base) and pdf['text']==base[1]['text'] and pdf['pixels']==base[1]['pixels'],['article.pdf compared against freshly rebuilt current two-supplement source'])
            put(19,rebuilt and same and bool(reloc) and len(set(re.findall(r'/tmp/[^\s\"\']+',json.dumps(reloc))))>=2,[f'Actual final two-path rebuild={rebuilt}; equal={same}; relocation report={relocerr or "relocation_report.json"}'])
            report,reperr=attempt(lambda:candidate_json(out/'execution_report.json'))
            manifests=[]
            def manifest(x):
                if isinstance(x,dict):
                    for k,v in x.items():
                        if isinstance(v,dict) and 'sha256' in v and 'bytes' in v:manifests.append((k,v))
                        else:manifest(v)
            if report:manifest(report)
            verified=[]
            for name,item in manifests:
                p=INPUT/name if (INPUT/name).is_file() else out/name
                if p.is_file():verified.append(type(item['bytes']) is int and item['bytes']==p.stat().st_size and item['sha256']==sha(p))
            put(20,bool(report) and len(verified)>=20 and all(verified) and bool(re.search('version|libreoffice',json.dumps(report),re.I)),[f'{len(verified)} actual manifest entries verified, {sum(verified)} match; report={reperr or "execution_report.json"}'])
            # Real invalid candidate project: break the TeX input and require its build entry to reject it.
            if base:
                broken=copy_project(project,scratch,'invalid-malformed-tex')
                (broken/'main.tex').write_text('\\documentclass{article}\\begin{document}\\undefinedEditorialProbe{broken}\\end{document}')
                _,negative=attempt(lambda:run_public(['bash','build.sh'],broken,40))
                negative_ok=bool(negative) and not (broken/'main.pdf').exists()
            else:
                _,negative=attempt(lambda:run_public(['bash',str(submission/'run.sh')],scratch,10))
                negative_ok=bool(negative)
            checks.append({'id':'diagnostic-invalid-project','category':'invalid','outcome':'passed' if negative_ok else 'failed','message':str(negative),'evidence':['Real candidate entry invocation with malformed/missing source; failed run correctly classified']})
    except Exception:
        errors.append({'error':traceback.format_exc()})
    for n,weight in enumerate(WEIGHTS,1):
        num,den=values.get(n,(0,1));points=weight*num/den
        ident=f'A04-1-C{n:02d}'
        checks.append({'id':ident,'rubric_id':ident,'max_points':weight,'points':points,'category':'boundary' if n in [6,7,9,13] else 'normal','outcome':'passed' if points==weight else 'failed','message':f'{num}/{den} public obligations observed','evidence':observations.get(n,['Evaluation incomplete: '+str(errors)])})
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
