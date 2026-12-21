from pathlib import Path
import os, re, json, shutil, tempfile, zipfile, hashlib, subprocess, traceback, io, collections, unicodedata
from lxml import etree as ET
from docx import Document
from PIL import Image
import fitz
from verifier_runtime import CandidateFailure, run_candidate, candidate_json
from source_oracle import expected_document

NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main','m':'http://schemas.openxmlformats.org/officeDocument/2006/math','a':'http://schemas.openxmlformats.org/drawingml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]

def norm(s):
    return re.sub(r'\s+',' ',unicodedata.normalize('NFKC',s).replace('\u00ad','').replace('\u200b','')).strip()
def txt(node): return ''.join(node.xpath('.//w:t/text()',namespaces=NS))
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def load_doc(path):
    try:
        with zipfile.ZipFile(path) as z: z.testzip()
        return Document(path)
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,ET.XMLSyntaxError) as e: raise CandidateFailure(f'{path}: invalid DOCX: {e}')
def table_values(doc): return [[[norm(c.text) for c in row.cells] for row in t.rows] for t in doc.tables]
def paragraph_text(p):return ''.join(p._p.xpath('.//w:t/text()'))
def paras(doc): return [norm(paragraph_text(p)) for p in doc.paragraphs if norm(paragraph_text(p))]
def math_shape(doc):
    # Native expression tree; ignore presentation properties and grouping boxes only.
    def walk(x):
        name=ET.QName(x).localname
        if name.endswith('Pr') or name in ('rPr','ctrlPr'): return []
        if name in ('t',): return [('text',norm(x.text or '').replace('−','-'))]
        children=[y for c in x for y in walk(c)]
        if name in ('r','box','e','oMath','oMathPara'): return children
        return [(name,tuple(children))]
    return [walk(x) for x in doc._element.xpath('.//m:oMath')]
def spans(doc):
    return [[[(c.get('{'+NS['w']+'}val') or 'continue') for c in t._tbl.xpath('.//w:gridSpan|.//w:vMerge')] for t in doc.tables]]
def trusted(argv,timeout=60,cwd=None):
    cp=subprocess.run(argv,timeout=timeout,cwd=cwd,capture_output=True,text=True)
    if cp.returncode: raise RuntimeError(f'{argv}: exit {cp.returncode}, stdout={cp.stdout[-1200:]}, stderr={cp.stderr[-1600:]}')
    return cp.stdout

def manifest_hashes(value, base):
    """Accept keyed maps or path/sha256 record lists allowed by the public report contract.

    Invalid/ambiguous entries give no identity credit, never crash the verifier.
    Absolute paths are accepted only within the matching public input/output root.
    """
    rows=[]
    if isinstance(value,dict):
        rows=[(path,item.get('sha256') if isinstance(item,dict) else item) for path,item in value.items()]
    elif isinstance(value,list):
        rows=[(item.get('path'),item.get('sha256')) for item in value if isinstance(item,dict)]
    result={};conflicts=set();prefix=str(base).rstrip('/')+'/'
    for path,digest in rows:
        if not isinstance(path,str) or not isinstance(digest,str) or not re.fullmatch(r'[0-9a-fA-F]{64}',digest):continue
        if path.startswith(prefix):path=path[len(prefix):]
        relative=Path(path)
        if not path or relative.is_absolute() or '..' in relative.parts:continue
        key=relative.as_posix();digest=digest.lower()
        if key in result and result[key]!=digest:conflicts.add(key)
        else:result[key]=digest
    return {key:value for key,value in result.items() if key not in conflicts}


def _evaluate_original(output_dir):
    checks=[]; errors=[]; samples={i:[] for i in range(1,21)}
    def add(i,ok,observation): samples[i].append((bool(ok),observation))
    def diagnostic(ident,category,ok,message): checks.append({'id':ident,'category':category,'outcome':'passed' if ok else 'failed','message':message})
    try:
        with tempfile.TemporaryDirectory(prefix='native-evaluation-') as td:
            scratch=Path(td); scratch.chmod(0o755)
            materials=Path('/app/materials')
            oracle,expanded=expected_document(materials,scratch)
            ev=table_values(oracle)
            if len(ev)!=7: raise RuntimeError(f'Baked source fixture has {len(ev)} scientific tables, expected seven')
            source_paras=paras(oracle)
            source_heads=[(norm(p.text),p.style.name) for p in oracle.paragraphs if p.style.name.startswith('Heading')]
            note=json.loads((materials/'late_amendment.json').read_text())['front_matter']
            reports={}; docs={}; pdfs={}
            for variant in ('','incremental'):
                root=Path('/app/out')/variant; label=variant or 'baseline'
                try: docs[variant]=load_doc(root/'editable.docx')
                except CandidateFailure as e:
                    diagnostic('native-'+label,'normal',False,str(e))
                try:
                    pdf=fitz.open(root/'editable.pdf')
                    if not len(pdf): raise CandidateFailure('Empty PDF')
                    pdfs[variant]=pdf
                except (OSError,RuntimeError,ValueError,CandidateFailure) as e:
                    diagnostic('pdf-'+label,'invalid',False,str(e))
                for name in ('execution_report','decisions','resolution_audit','editorial_engineering'):
                    try:
                        obj=candidate_json(root/(name+'.json'))
                        if not isinstance(obj,(dict,list)) or not obj: raise CandidateFailure('Empty/non-object '+name)
                        reports[(variant,name)]=obj
                    except CandidateFailure as e:
                        target={'execution_report':20,'decisions':17,'resolution_audit':17,'editorial_engineering':12}[name]
                        add(target,False,str(e))
                d=docs.get(variant); pdf=pdfs.get(variant)
                if d is None:
                    for i in (1,2,3,4,5,6,7,8,9,10,11,12,13,15,18): add(i,False,f'{root}/editable.docx unavailable')
                else:
                    actual=table_values(d)
                    # All eight real macro-wrapped rows; scope exit is independently observed.
                    for row in (1,3,5,7):
                        add(1,len(actual)>0 and len(actual[0])>row and actual[0][row]==ev[0][row],f'{root}/editable.docx table1 row{row}: local reversed binding, expected={ev[0][row]}, actual={actual[0][row] if actual and len(actual[0])>row else None}')
                    for row in (2,4,6,8):
                        add(2,len(actual)>0 and len(actual[0])>row and actual[0][row]==ev[0][row],f'{root}/editable.docx table1 row{row}: restored default/nested binding, expected={ev[0][row]}, actual={actual[0][row] if actual and len(actual[0])>row else None}')
                    for ti,rows in enumerate(ev):
                        for ri,cells in enumerate(rows):
                            for ci,value in enumerate(cells):
                                got=actual[ti][ri][ci] if ti<len(actual) and ri<len(actual[ti]) and ci<len(actual[ti][ri]) else None
                                add(3,got==value,f'{root}/editable.docx table{ti+1}/r{ri}/c{ci}: expected {value!r}, got {got!r}')
                    add(3,len(actual)==7,f'{root}: native table count={len(actual)}')
                    em=math_shape(oracle); am=math_shape(d)
                    for mi,expected in enumerate(em):
                        add(4,mi<len(am) and am[mi]==expected,f'{root}: editable OMML expression {mi}, expected tree={str(expected)[:240]}, observed={str(am[mi] if mi<len(am) else None)[:240]}')
                    add(4,len(am)==len(em),f'{root}: native math count={len(am)}, source={len(em)}')
                    add(5,len(d.tables)==7 and spans(d)==spans(oracle),f'{root}: seven native grids and merge spans source={spans(oracle)}, observed={spans(d)}')
                    for ti in range(7):
                        count=[1,1,2,1,2,2,3][ti]
                        add(5,ti<len(d.tables) and len(d.tables[ti].rows)>=count and all(row._tr.xpath('./w:trPr/w:tblHeader') for row in d.tables[ti].rows[:count]),f'{root}: table{ti+1} all {count} source running header rows repeat')
                    dp=paras(d); joined='\n'.join(dp)
                    front=source_paras[1:6]
                    for text in front: add(6,text in dp,f'{root}: author/affiliation {text!r}')
                    # All referenced image relationships resolve internally and retain decoded pixels.
                    expected_images=[]
                    for path in sorted((materials/'latex/media').glob('*.png')):
                        im=Image.open(path).convert('RGB');expected_images.append((im.size,hashlib.sha256(im.tobytes()).hexdigest()))
                    found=[]; links=True
                    for blip in d._element.xpath('.//a:blip'):
                        rid=blip.get('{'+NS['r']+'}embed'); rel=d.part.rels.get(rid)
                        if rel is None or rel.is_external or blip.get('{'+NS['r']+'}link'): links=False;continue
                        try:
                            im=Image.open(io.BytesIO(rel.target_part.blob)).convert('RGB'); found.append((im.size,hashlib.sha256(im.tobytes()).hexdigest()))
                        except (OSError,ValueError): links=False
                    add(7,links and collections.Counter(found)==collections.Counter(expected_images),f'{root}: {len(found)} internal decoded images against {len(expected_images)} original identities; links={links}')
                    for text,style in source_heads:
                        matched=[p for p in d.paragraphs if norm(p.text)==text and p.style.name==style]
                        add(8,bool(matched),f'{root}: heading {text!r} source level={style}, native matches={len(matched)}')
                    for index,text in enumerate(source_paras):
                        if index>=len(source_paras): break
                        # Order and exact wording, excluding approved editorial prefix only.
                        scientific=dp[1:] if variant and dp and dp[0]==norm(note) else dp
                        add(9,index<len(scientific) and scientific[index]==text,f'{root}: scientific paragraph {index} preserved in source order: {text[:100]!r}')
                    add(9,not any(token in joined for token in ('CellPair','CellText','RatioWrapper','\\Wrap','\\Term')),f'{root}: no raw custom macro tokens')
                    ref_index=next((j for j,s in enumerate(source_paras) if s=='References'),None)
                    if ref_index is None: raise RuntimeError('Public source has no References heading')
                    expected_refs=source_paras[ref_index+1:]
                    actual_index=next((j for j,s in enumerate(dp) if s=='References'),None)
                    actual_refs=dp[actual_index+1:] if actual_index is not None else []
                    for j,text in enumerate(expected_refs): add(10,j<len(actual_refs) and actual_refs[j]==text,f'{root}: bibliography paragraph {j}: {text[:120]}')
                    source_cites=re.findall(r'\[[\d, –—-]+\]',' '.join(source_paras[:ref_index]))
                    actual_cites=re.findall(r'\[[\d, –—-]+\]',' '.join(dp[:actual_index] if actual_index is not None else []))
                    add(10,source_cites==actual_cites,f'{root}: citation sequence source={len(source_cites)} actual={len(actual_cites)}')
                    greek=set(re.findall('[α-ωΑ-Ω≠±≤≥]',' '.join(source_paras)))
                    for c in greek: add(11,c in joined,f'{root}: source special character {c}')
                    def emphasis(document): return [norm(r.text) for p in document.paragraphs for r in p.runs if r.italic and norm(r.text)]
                    add(11,emphasis(d)==emphasis(oracle),f'{root}: italic source runs={len(emphasis(oracle))}, actual={len(emphasis(d))}')
                    add(11,'DejaVu Serif' in trusted(['fc-match','DejaVu Serif']),f'{root}: fontconfig DejaVu Serif available')
                    for si,sec in enumerate(d.sections):
                        dims=sorted([sec.page_width/360000,sec.page_height/360000])
                        add(12,abs(dims[0]-21)<.1 and abs(dims[1]-29.7)<.1 and all(abs(v/36000-25)<=1 for v in (sec.left_margin,sec.right_margin,sec.top_margin,sec.bottom_margin)) and not sec._sectPr.xpath('./w:lnNumType'),f'{root}: section{si} page cm={dims}, margins mm={[round(v/36000,2) for v in (sec.left_margin,sec.right_margin,sec.top_margin,sec.bottom_margin)]}')
                    body=[p for p in d.paragraphs if len(p.text)>300 and not p.style.name.startswith('Heading')]
                    for pi,p in enumerate(body):
                        def inherited(attr):
                            style=p.style
                            for _ in range(12):
                                if style is None:return None
                                obj=style.font if attr in ('size','name') else style.paragraph_format
                                value=getattr(obj,attr)
                                if value is not None:return value
                                style=style.base_style
                        size=p.runs[0].font.size if p.runs and p.runs[0].font.size else inherited('size')
                        spacing=p.paragraph_format.line_spacing or inherited('line_spacing')
                        font=p.runs[0].font.name if p.runs and p.runs[0].font.name else inherited('name')
                        add(12,size is not None and abs(size.pt-11)<=.2 and spacing==1.5 and font=='DejaVu Serif',f'{root}: effective body paragraph{pi} size={size.pt if size else None} line={spacing} font={font}')
                    for ti,t in enumerate(d.tables):
                        for ri,row in enumerate(t.rows):
                            sizes=[r.font.size.pt if r.font.size else p.style.font.size.pt if p.style.font.size else 11 for c in row.cells for p in c.paragraphs for r in p.runs if r.text]
                            add(13,all(v>=8.8 for v in sizes),f'{root}: table{ti+1} row{ri} minimum font={min(sizes) if sizes else None}')
                    add(15,(not variant and norm(note) not in joined) or (bool(variant) and dp[0]==norm(note) and dp.count(norm(note))==1 and dp[1:]==source_paras),f'{root}: editorial cover note separate, once, before unchanged source; paragraphs={len(dp)}')
                if pdf is None:
                    for i in (13,16,18): add(i,False,f'{root}/editable.pdf unavailable')
                else:
                    text='\n'.join(page.get_text(sort=True,clip=fitz.Rect(0,0,page.rect.width,page.rect.height-50)) for page in pdf)
                    compact=lambda s:re.sub(r'\s+','',norm(s)).replace('−','-')
                    rendered=compact(text)
                    for ti,rows in enumerate(ev):
                        for ri,row in enumerate(rows):
                            for ci,value in enumerate(row):
                                if re.fullmatch(r'[-+]?\(?\d[\d.]*\)?\*{0,4}',value):
                                    add(13,compact(value) in rendered,f'{root}/editable.pdf native table{ti+1}/r{ri}/c{ci} numeric text {value!r} visible/searchable')
                    for value in ('Educational opportunity','Primary school','Junior secondary school','Senior secondary school'):
                        words=[compact(w) for w in value.split()]
                        add(13,all(w in rendered for w in words),f'{root}/editable.pdf merged dimension/subdimension label {value!r} rendered')
                    for pi,page in enumerate(pdf):
                        words=page.get_text('words')
                        add(16,len(words)>0,f'{root}/editable.pdf page{pi+1}: searchable words={len(words)}')
                        outside=[w[:5] for w in words if w[0]<-1 or w[1]<-1 or w[2]>page.rect.width+1 or w[3]>page.rect.height+1]
                        add(13,not outside,f'{root}/editable.pdf page{pi+1}: outside page words={outside[:3]}')
                    # Every substantial prose paragraph remains searchable in reading order.
                    seek=0; pt=compact(text)
                    for pi,p in enumerate(oracle.paragraphs):
                        source_text=paragraph_text(p)
                        if len(source_text)<100 or p._p.xpath('.//m:oMath'):continue
                        target=compact(source_text);loc=pt.find(target,seek)
                        if loc<0:
                            prefix=pt.find(target[:60],seek)
                            mismatch=next((j for j,(a,b) in enumerate(zip(target,pt[prefix:])) if a!=b),None) if prefix>=0 else None
                            detail=f'; prefix_offset={prefix}, first_difference={mismatch}, expected={target[max(0,(mismatch or 0)-40):(mismatch or 0)+100]!r}, actual={pt[prefix+max(0,(mismatch or 0)-40):prefix+(mismatch or 0)+100]!r}'
                        else:detail=''
                        add(16,loc>=seek,f'{root}/editable.pdf source prose paragraph{pi} searchable in order; offset={loc}'+detail)
                        if loc>=0:seek=loc+len(target)
                    if d is not None:
                        dest=scratch/('render-'+(variant or 'baseline'));dest.mkdir();dest.chmod(0o777)
                        profile=scratch/('profile-'+(variant or 'baseline'));profile.mkdir();os.chown(profile,65534,65534)
                        src=scratch/('native-'+(variant or 'baseline')+'.docx');shutil.copyfile(root/'editable.docx',src);src.chmod(0o644)
                        cmd=['libreoffice','-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"},"ExportBookmarks":{"type":"boolean","value":"true"}}','--outdir',str(dest),str(src)]
                        try:
                            result=run_candidate(cmd,timeout=60,cwd=dest,env={**os.environ,'HOME':str(profile)})
                            reopened=dest/(src.stem+'.pdf')
                            if not reopened.exists():raise CandidateFailure('Writer returned no reopened PDF: '+result.stdout[-1000:]+result.stderr[-1000:])
                            with fitz.open(reopened) as checkpdf:
                                same=len(checkpdf)==len(pdf) and [norm(p.get_text()) for p in checkpdf]==[norm(p.get_text()) for p in pdf]
                                pixels=[]
                                if same:
                                    for a,b in zip(checkpdf,pdf):
                                        x=a.get_pixmap(matrix=fitz.Matrix(.7,.7));y=b.get_pixmap(matrix=fitz.Matrix(.7,.7))
                                        pixels.append(x.width==y.width and x.height==y.height and sum(abs(i-j) for i,j in zip(x.samples,y.samples))/max(1,len(x.samples))<=.2)
                                add(18,same and all(pixels),f'{root}: actual Writer reopen command={cmd}; exit=0; pages={len(checkpdf)} vs {len(pdf)}, same text={same}, pixel tolerance pass={all(pixels)}')
                        except CandidateFailure as e:add(18,False,str(e))
                # Factual report requirements are independent from scientific correctness.
                decision=reports.get((variant,'decisions'));audit=reports.get((variant,'resolution_audit'));eng=reports.get((variant,'editorial_engineering'))
                if decision is not None:
                    record=json.dumps(decision,ensure_ascii=False).lower()
                    add(17,all(any(word in record for word in words) for words in [('scope','lexical','作用域'),('macro','cellpair','宏'),('source','latex','来源')]),f'{root}/decisions.json: macro provenance/scope decisions recorded')
                if audit is not None:add(17,any(k in json.dumps(audit).lower() for k in ('table','row','column','math')),f'{root}/resolution_audit.json: source and destination object locations')
                if eng is not None:add(15,any(k in json.dumps(eng).lower() for k in ('note','front_matter','editorial','说明')),f'{root}/editorial_engineering.json: editorial boundary recorded')
                report=reports.get((variant,'execution_report'))
                if report is not None:
                    inp=manifest_hashes(report.get('inputs',report.get('input_files',{})),materials) if isinstance(report,dict) else {}
                    expected_inputs={str(p.relative_to(materials)):sha(p) for p in materials.rglob('*') if p.is_file()}
                    add(20,all(inp.get(k)==v for k,v in expected_inputs.items()),f'{root}/execution_report.json: {len(expected_inputs)} actual input identities verified')
                    out=manifest_hashes(report.get('outputs',{}),root) if isinstance(report,dict) else {}
                    for name in ('editable.docx','editable.pdf'):
                        digest=out.get(name)
                        add(20,(root/name).is_file() and digest==sha(root/name),f'{root}/execution_report.json: {name} digest checked against delivered bytes')
                    rec=json.dumps(report).lower()
                    add(20,'libreoffice' in rec and '7.4.7' in rec and 'pandoc' in rec and '3.11' in rec and ('argv' in rec or 'command' in rec),f'{root}/execution_report.json: actual commands and pinned versions')
            # Actual no-argument CLI runs on normal and clean-output boundary states.
            submission=Path('/app/submission');entry=submission/'run.sh'
            if entry.is_file():
                shutil.copytree(submission,scratch/'source-inspection')
                sources=[p for p in (scratch/'source-inspection').rglob('*') if p.is_file() and p.suffix in ('.py','.sh')]
                forbidden=[str(p) for p in sources if re.search(r'(?:pip\s+install|apt-get\s+|curl\s+https?://|wget\s+https?://)',p.read_text(errors='replace'))]
                # Protect private received docs; run only in candidate-owned public locations.
                for parent in (Path('/app'),submission,Path('/app/out')):
                    if parent.exists():os.chown(parent,65534,65534)
                for root,ds,fs in os.walk(submission):
                    os.chown(root,65534,65534)
                    for name in fs:os.chown(Path(root)/name,65534,65534)
                signatures=[];success=True
                original_hashes={str(p.relative_to(materials)):sha(p) for p in materials.rglob('*') if p.is_file()}
                home=Path('/opt/checker-scratch');home.chmod(0o777)
                for index,category in enumerate(('normal','boundary')):
                    if Path('/app/out').exists():shutil.rmtree('/app/out')
                    cmd=['/bin/bash',str(entry)]
                    try:
                        result=run_candidate(cmd,timeout=80,cwd=submission,env={**os.environ,'HOME':str(home)})
                        rebuilt=[load_doc(Path('/app/out')/v/'editable.docx') for v in ('','incremental')]
                        signature=[(paras(d),table_values(d),math_shape(d)) for d in rebuilt]
                        ok=signature[0][0]==source_paras and signature[1][0]==[norm(note)]+source_paras and all(x[1]==ev for x in signature)
                        diagnostic('rebuild-'+category,category,ok,f'command={cmd}, exit=0; clean source rebuild #{index+1}; stdout={result.stdout[-500:]}; stderr={result.stderr[-500:]}')
                        signatures.append(signature);success=success and ok
                    except CandidateFailure as e:
                        diagnostic('rebuild-'+category,category,False,f'command={cmd}: {e}');success=False
                inputs_unchanged=original_hashes=={str(p.relative_to(materials)):sha(p) for p in materials.rglob('*') if p.is_file()}
                add(14,success and len(signatures)==2 and signatures[0]==signatures[1] and inputs_unchanged,'/app/submission/run.sh: two actual clean-output no-argument executions; baseline and approved amendment checked, no accumulation; source input hashes unchanged='+str(inputs_unchanged))
                add(19,success and inputs_unchanged and not forbidden and bool(sources),'Source-only closure executed offline twice as uid/gid65534; runtime download commands='+str(forbidden))
            else:
                add(14,False,'/app/submission/run.sh missing');add(19,False,'/app/submission/run.sh missing: no executable source closure')
                diagnostic('rebuild-normal','normal',False,'No CLI entry to execute')
                diagnostic('rebuild-boundary','boundary',False,'No CLI entry to execute')
            # Negative artifact scenario uses the same native loader, not a gratuitous reward test.
            malformed=scratch/'malformed.docx';malformed.write_text('not a DOCX')
            try:load_doc(malformed);rejected=False
            except CandidateFailure:rejected=True
            diagnostic('malformed-native','invalid',rejected,'Malformed DOCX is a candidate failure; missing/malformed JSON also handled per artifact.')
    except Exception:
        errors.append({'error':'Independent verifier/setup failure','traceback':traceback.format_exc()})
    for i,weight in enumerate(WEIGHTS,1):
        data=samples[i]; good=sum(ok for ok,_ in data);total=len(data)
        # Global closure, repeatability, relationship identity are not divisible local obligations.
        global_rule=i in (7,14,19)
        fraction=(1 if total and good==total else 0) if global_rule else good/total if total else 0
        points=weight*fraction
        evidence=[f'Aggregation: {"global all-or-nothing" if global_rule else "independent objects proportionally"}; observed {good}/{total} samples.']+[message for _,message in data]
        if not data:evidence.append('Required candidate artifacts unavailable or evaluation interrupted; no samples credited.')
        ident=f'A05-2-C{i:02d}'
        checks.append({'id':ident,'rubric_id':ident,'max_points':weight,'points':points,'category':'boundary' if i in (2,14,15) else 'normal','outcome':'passed' if points==weight else 'failed','message':f'{good}/{total} observations satisfied','evidence':evidence})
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
