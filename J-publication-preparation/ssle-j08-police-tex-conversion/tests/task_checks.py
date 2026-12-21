"""Independent A05 weighted verifier; no private reference implementation is imported."""
import os, re, json, math, shutil, tempfile, subprocess, traceback, hashlib, zipfile, io, unicodedata
from pathlib import Path
from collections import Counter
from lxml import etree as E
from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from docx.oxml.ns import qn
from PIL import Image
import fitz
from verifier_runtime import CandidateFailure, run_candidate, candidate_json
from source_oracle import oracle

MATERIAL=Path('/app/materials')
OUT=Path('/app/out')
WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
    'm':'http://schemas.openxmlformats.org/officeDocument/2006/math',
    'a':'http://schemas.openxmlformats.org/drawingml/2006/main',
    'r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
FILES=['editable.docx','editable.pdf','execution_report.json','decisions.json','resolution_audit.json','editorial_engineering.json']

def norm(s):
    s=unicodedata.normalize('NFKC',s).replace('\u00ad','').replace('\u200b','')
    return re.sub(r'\s+',' ',s).strip()

def tight(s):
    return re.sub(r'\s+','',norm(s))

def text(p):
    return ''.join(p._p.xpath('.//w:t/text()|.//m:t/text()'))

def rows(doc):
    return [[[norm(c.text) for c in row.cells] for row in t.rows] for t in doc.tables]

def paras(doc):
    return [norm(text(p)) for p in doc.paragraphs if norm(text(p))]

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def pixels(data):
    im=Image.open(io.BytesIO(data)).convert('RGB')
    return im.size,hashlib.sha256(im.tobytes()).hexdigest()

def ordered_positions(wanted, actual):
    result=[];start=0
    for item in wanted:
        try:pos=actual.index(item,start)
        except ValueError:pos=-1
        result.append(pos)
        if pos>=0:start=pos+1
    return result

def pdf(path):
    try:
        d=fitz.open(path)
        if not len(d) or d.is_encrypted:raise ValueError('empty or encrypted PDF')
        pages=[]
        for p in d:
            words=p.get_text('words',sort=True)
            spans=[s for b in p.get_text('dict')['blocks'] if 'lines' in b for l in b['lines'] for s in l['spans']]
            # Remove only the generated page-number footer, not source content.
            bodytext=re.sub(r'(?m)^[ \t]*Page\s+\d+\s*/\s*\d+[ \t]*$', '',p.get_text(sort=True))
            pages.append({'text':bodytext,'words':words,'width':p.rect.width,'height':p.rect.height,'spans':spans,
                          'image':p.get_pixmap(matrix=fitz.Matrix(.5,.5),alpha=False).samples})
        d.close();return pages
    except (OSError,ValueError,RuntimeError,fitz.FileDataError) as e:raise CandidateFailure('Bad PDF '+str(path)+': '+str(e))

def native(path, scratch):
    target=scratch/(path.parent.name+'-reopened.pdf')
    cmd=['/usr/bin/python3','/tests/native_inspect.py',str(path),str(target)]
    # The trusted verifier uses umask 077 for private evidence. Writer also
    # initializes system-wide extension caches: those must stay readable to the
    # later UID-65534 rebuild, just as in the public solver image.
    p=subprocess.run(cmd,capture_output=True,text=True,timeout=65,umask=0o022)
    if p.returncode:
        if p.returncode==3:raise CandidateFailure('Writer rejected submitted DOCX: '+p.stderr[-1500:])
        raise RuntimeError('Native inspection command '+repr(cmd)+' exit '+str(p.returncode)+' stdout='+p.stdout[-1000:]+' stderr='+p.stderr[-2500:])
    try:return json.loads(p.stdout),pdf(target)
    except json.JSONDecodeError as e:raise RuntimeError('Native inspector malformed JSON: '+p.stdout[-1500:]) from e

def style_value(p, field):
    obj=p
    while obj is not None:
        value=getattr(obj.paragraph_format,field)
        if value is not None:return value
        obj=p.style if obj is p else obj.base_style
    return None

def font_size(run,p):
    if run.font.size is not None:return run.font.size.pt
    st=run.style
    if st and st.font.size is not None:return st.font.size.pt
    st=p.style
    while st is not None:
        if st.font.size is not None:return st.font.size.pt
        st=st.base_style
    return 11

def _evaluate_original(output_dir):
    samples={i:[] for i in range(1,21)};errors=[];diagnostics=[]
    def sample(i,ok,where,detail):
        samples[i].append((bool(ok),where,detail))
    def missing(i,where,why):sample(i,False,where,why)
    with tempfile.TemporaryDirectory(prefix='a05-grading-') as temp:
        scratch=Path(temp)
        expected,expanded=oracle(MATERIAL,scratch)
        expected_rows=rows(expected)
        expected_ps=paras(expected)
        expected_head=[(norm(text(p)),int(p.style.name.split()[-1])) for p in expected.paragraphs if p.style.name.startswith('Heading ')]
        # Public source has no constructed Ratio math. Native obligations follow actual source.
        expected_math=expected._element.xpath('//m:oMath')
        amendment=json.loads((MATERIAL/'late_amendment.json').read_text())['front_matter']
        author_ps=expected_ps[1:5]
        expected_images=[]
        for rel in expected.part.rels.values():
            if rel.reltype.endswith('/image') and not rel.is_external:expected_images.append(pixels(rel.target_part.blob))
        assert len(expected_images)==2 and len(expected_head)>10 and len(author_ps)==4
        reference_index=next(i for i,s in enumerate(expected_ps) if s=='References')
        refs=expected_ps[reference_index+1:]
        source_bold=[norm(''.join(p._p.xpath('.//w:r[w:rPr/w:b]/w:t/text()'))) for p in expected.paragraphs]
        source_bold=[s for s in source_bold if s]
        source_italic=[norm(''.join(p._p.xpath('.//w:r[w:rPr/w:i]/w:t/text()'))) for p in expected.paragraphs]
        source_italic=[s for s in source_italic if s]
        saved=scratch/'delivered';saved.mkdir()
        if OUT.is_dir():shutil.copytree(OUT,saved,dirs_exist_ok=True)
        delivered={}
        for variant in ['', 'incremental']:
            base=saved/variant;label='/app/out/'+(variant+'/' if variant else '')
            try:
                if not (base/'editable.docx').is_file():raise CandidateFailure('missing editable.docx')
                doc=Document(base/'editable.docx')
            except (OSError,ValueError,KeyError,zipfile.BadZipFile,E.XMLSyntaxError,PackageNotFoundError,CandidateFailure) as e:
                for i in range(1,14):missing(i,label+'editable.docx',str(e))
                missing(15,label+'editable.docx',str(e));missing(18,label+'editable.docx',str(e))
                doc=None
            try:pages=pdf(base/'editable.pdf')
            except CandidateFailure as e:pages=None;missing(16,label+'editable.pdf',str(e))
            delivered[variant]=(doc,pages)
            if doc is not None:
                actual_rows=rows(doc);actual_ps=paras(doc)
                scientific=[p for p in actual_ps if p!=amendment]
                # Scope-changing labels and scope-restoration values are located at real coordinates.
                for ri,ci in [(1,1),(3,1),(5,2),(7,1)]:
                    got=actual_rows[0][ri][ci] if actual_rows and len(actual_rows[0])>ri and len(actual_rows[0][ri])>ci else None
                    sample(1,got==expected_rows[0][ri][ci],label+f'editable.docx table[0] row[{ri}] col[{ci}]',f'{got!r}; expected {expected_rows[0][ri][ci]!r}')
                for ri,ci in [(2,2),(4,2),(6,2),(8,2)]:
                    got=actual_rows[0][ri][ci] if actual_rows and len(actual_rows[0])>ri and len(actual_rows[0][ri])>ci else None
                    sample(2,got==expected_rows[0][ri][ci],label+f'editable.docx table[0] row[{ri}] col[{ci}]',f'default/outer binding {got!r}; expected {expected_rows[0][ri][ci]!r}')
                sample(3,len(actual_rows)==len(expected_rows),label+'editable.docx table count',str(len(actual_rows)))
                for ti,table in enumerate(expected_rows):
                    for ri,row in enumerate(table):
                        for ci,val in enumerate(row):
                            got=actual_rows[ti][ri][ci] if ti<len(actual_rows) and ri<len(actual_rows[ti]) and ci<len(actual_rows[ti][ri]) else None
                            sample(3,got==val,label+f'editable.docx table[{ti}] row[{ri}] col[{ci}]',f'{got!r} == {val!r}')
                got_math=doc._element.xpath('//m:oMath')
                sample(4,len(got_math)==len(expected_math),label+'editable.docx native OMML',f'actual {len(got_math)}, source {len(expected_math)}; absent source equations must not be fabricated')
                for n,m in enumerate(expected_math):
                    wanted=E.tostring(m,method='c14n')
                    sample(4,n<len(got_math) and ''.join(m.itertext())==''.join(got_math[n].itertext()) and len(m.xpath('.//m:f|.//m:sSub|.//m:sSup',namespaces=NS))==len(got_math[n].xpath('.//m:f|.//m:sSub|.//m:sSup',namespaces=NS)),label+f'math[{n}]','native fraction/superscript/subscript tokens and structure')
                for ti,t in enumerate(expected.tables):
                    if ti>=len(doc.tables):missing(5,label+f'table[{ti}]','missing native table');continue
                    actual=doc.tables[ti]
                    exmerge=[(j,c.get(qn('w:val'),'continue')) for j,c in enumerate(t._tbl.xpath('.//w:vMerge'))]
                    gotmerge=[(j,c.get(qn('w:val'),'continue')) for j,c in enumerate(actual._tbl.xpath('.//w:vMerge'))]
                    sample(5,len(actual.columns)==len(t.columns) and len(actual.rows)==len(t.rows) and exmerge==gotmerge,label+f'table[{ti}] grid','native row/column counts and vertical merges '+repr(gotmerge))
                    sample(5,bool(actual.rows[0]._tr.xpath('./w:trPr/w:tblHeader')),label+f'table[{ti}] row[0]','repeating long-table header')
                for p in expected_ps:
                    if p.startswith(('Note:','Constant:')):sample(5,p in actual_ps,label+'table note',p)
                for p in author_ps:sample(6,p in scientific,label+'author/affiliation paragraph',p)
                got_images=[];rels_ok=True
                for rel in doc.part.rels.values():
                    if rel.reltype.endswith('/image'):
                        if rel.is_external:rels_ok=False
                        else:
                            try:got_images.append(pixels(rel.target_part.blob))
                            except (OSError,ValueError):rels_ok=False
                embeds=doc._element.xpath('//a:blip/@r:embed')
                sample(7,rels_ok and Counter(got_images)==Counter(expected_images) and len(embeds)==2 and all(r in doc.part.rels for r in embeds),label+'editable.docx image relationships',f'embedded={embeds}, pixel identities={got_images}')
                heads=[]
                for p in doc.paragraphs:
                    if p.style.name.startswith('Heading '):heads.append((norm(text(p)),int(p.style.name.split()[-1])))
                    elif p._p.xpath('./w:pPr/w:outlineLvl'):
                        heads.append((norm(text(p)),int(p._p.xpath('./w:pPr/w:outlineLvl')[0].get(qn('w:val')))+1))
                for h in expected_head:sample(8,h in heads,label+'native heading',repr(h))
                # Every paragraph and ordering, not a bag of words or candidate claims.
                before_refs=expected_ps[:reference_index]
                actual_science=[p for p in scientific if p!='']
                for j,p in enumerate(before_refs):
                    sample(9,p in actual_science,label+f'scientific paragraph[{j}]',p[:150])
                positions=ordered_positions(before_refs,actual_science)
                sample(9,all(x>=0 for x in positions) and not any(re.search(r'\\(?:CellPair|CellText|VariantWord|Ratio)',p) for p in scientific),label+'paragraph order/macro leakage',str(positions[:20]))
                for j,p in enumerate(refs):sample(10,p in scientific,label+f'reference[{j}]',p[:160])
                refpos=[scientific.index(p) for p in refs if p in scientific]
                sample(10,refpos==sorted(refpos) and len(refpos)==len(refs),label+'reference ordering',f'{len(refpos)}/{len(refs)} references')
                for s in source_bold:sample(11,any(s==norm(''.join(p._p.xpath('.//w:r[w:rPr/w:b]/w:t/text()'))) for p in doc.paragraphs),label+'bold emphasis',s[:160])
                for s in source_italic:sample(11,any(s==norm(''.join(p._p.xpath('.//w:r[w:rPr/w:i]/w:t/text()'))) for p in doc.paragraphs),label+'italic emphasis',s[:160])
                chars=Counter(c for c in '\n'.join(expected_ps) if c in 'αβγδ±×²−')
                gotchars=Counter(c for c in '\n'.join(scientific) if c in chars)
                sample(11,chars==gotchars,label+'special characters',f'actual {gotchars}; source {chars}')
                for si,sec in enumerate(doc.sections):
                    sample(12,all(abs(getattr(sec,a).mm-25)<=1 for a in ['left_margin','right_margin','top_margin','bottom_margin']) and abs(sec.page_width.mm-210)<=1 and abs(sec.page_height.mm-297)<=1 and not sec._sectPr.xpath('./w:lnNumType'),label+f'section[{si}]',f'page={sec.page_width.mm}x{sec.page_height.mm} mm; margins={sec.left_margin.mm},{sec.right_margin.mm},{sec.top_margin.mm},{sec.bottom_margin.mm}')
                for p in doc.paragraphs:
                    if norm(text(p)) in before_refs and p.style.name not in ['Title','Subtitle','Caption','Table Note'] and not p.style.name.startswith('Heading'):
                        sz=[font_size(r,p) for r in p.runs if r.text.strip()]
                        spacing=style_value(p,'line_spacing')
                        sample(12,all(abs(x-11)<=.2 for x in sz) and spacing is not None and abs(float(spacing)-1.5)<.01,label+'body paragraph typography',f'{text(p)[:60]} sizes={sz[:8]} spacing={spacing}')
                for ti,t in enumerate(doc.tables):
                    sizes=[font_size(r,p) for row in t.rows for c in row.cells for p in c.paragraphs for r in p.runs if r.text.strip()]
                    sample(13,bool(sizes) and min(sizes)>=9,label+f'table[{ti}] text sizes',f'min={min(sizes) if sizes else None}')
                sample(15,scientific==expected_ps and ((actual_ps[0]==amendment and actual_ps.count(amendment)==1) if variant else amendment not in actual_ps),label+'approved front note and whole article sequence',f'scientific paragraphs={len(scientific)} expected={len(expected_ps)}; note count={actual_ps.count(amendment)}')
                try:
                    inventory,reopened=native(base/'editable.docx',scratch)
                    sample(4,len(inventory['embedded'])>=len(expected_math),label+'Writer reopened embedded math',repr(inventory['embedded']))
                    sample(5,len(inventory['tables'])==3,label+'Writer reopened tables',str([(x['name'],len(x['cells'])) for x in inventory['tables']]))
                    sample(7,inventory['graphics']==2,label+'Writer reopened graphic objects',str(inventory['graphics']))
                    for ht,lev in expected_head:sample(8,any(norm(x['text'])==ht and x['outline']==lev for x in inventory['paragraphs']),label+'Writer outline',ht[:100])
                    body=[x for x in inventory['paragraphs'] if norm(x['text']) in before_refs and len(x['text'])>180]
                    sample(11,bool(body) and all('DejaVu Serif' in x['font'] for x in body),label+'Writer applied font',repr([(x['font'],x['size']) for x in body[:5]]))
                    sample(12,bool(body) and all(abs(x['size']-11)<=.2 and x['line_height']==150 for x in body),label+'Writer effective paragraph properties',repr([(x['size'],x['line_height']) for x in body[:5]]))
                    sample(13,all(t['width']<=16100 for t in inventory['tables']),label+'Writer actual table geometry',repr([(x['name'],x['width']) for x in inventory['tables']]))
                    if pages:
                        same=len(pages)==len(reopened) and all(Counter(tight(a['text']))==Counter(tight(b['text'])) for a,b in zip(pages,reopened))
                        differences=[{'page':i+1,'submitted_only':dict(Counter(tight(a['text']))-Counter(tight(b['text']))),'reopened_only':dict(Counter(tight(b['text']))-Counter(tight(a['text'])))} for i,(a,b) in enumerate(zip(pages,reopened)) if Counter(tight(a['text']))!=Counter(tight(b['text']))]
                        sample(18,same,label+'Writer fresh export versus submitted PDF',f'pages {len(pages)}/{len(reopened)} text equality={same}; differences={differences[:6]}')
                        # Compare small raster render, allowing minor antialias differences, not moved content.
                        diffs=[]
                        if len(pages)==len(reopened):
                            for a,b in zip(pages,reopened):
                                if len(a['image'])!=len(b['image']):diffs.append(255);continue
                                diffs.append(sum(abs(x-y) for x,y in zip(a['image'],b['image']))/max(1,len(a['image'])))
                        sample(18,bool(diffs) and max(diffs)<1,label+'Writer PDF raster comparison',f'mean channel deltas {diffs}')
                    else:missing(18,label+'editable.pdf','missing submitted PDF')
                except CandidateFailure as e:missing(18,label+'native reopen',str(e))
                if pages:
                    joined=tight(' '.join(p['text'] for p in pages))
                    for j,s in enumerate(expected_ps):
                        sample(16,tight(s) in joined,label+f'PDF searchable paragraph[{j}]',s[:120])
                    # Word coordinates are bounded within their actual page; skip only footer page fields.
                    bad=[]
                    for pi,page in enumerate(pages):
                        for x0,y0,x1,y1,word,*_ in page['words']:
                            if x0<0 or y0<0 or x1>page['width']+.5 or y1>page['height']+.5:bad.append((pi,word,x0,y0,x1,y1))
                    sample(13,not bad,label+'PDF long-object page bounds',repr(bad[:10]))
                    pos=[];cursor=0
                    for s in expected_ps:
                        if len(s)<=150:continue
                        at=joined.find(tight(s),cursor);pos.append(at)
                        if at>=0:cursor=at+len(tight(s))
                    sample(16,all(x>=0 for x in pos),label+'PDF paragraph reading order',str(pos[:20]))
            reports={}
            for name in FILES[2:]:
                try:
                    reports[name]=candidate_json(base/name)
                    if not isinstance(reports[name],(dict,list)):raise CandidateFailure('report must be object or array')
                except CandidateFailure as e:
                    reports.pop(name,None)
                    if name=='decisions.json':missing(17,label+name,str(e))
                    else:missing(20,label+name,str(e))
            if 'decisions.json' in reports:
                s=json.dumps(reports['decisions.json'],ensure_ascii=False).lower()
                sample(17,all(any(w in s for w in group) for group in [('scope','作用域','lexical'),('cellpair','宏'),('optional','可选'),('latex/','macros.tex','body.tex')]),label+'decisions.json','macro provenance, lexical restoration and optional argument explanation')
            for name in ['resolution_audit.json','editorial_engineering.json']:
                if name in reports:
                    s=json.dumps(reports[name],ensure_ascii=False)
                    sample(20,len(s)>100 and any(w in s.lower() for w in ['table','表格','objects']),label+name,'nonempty locatable object/style/export inventory')
            if 'execution_report.json' in reports:
                report=reports['execution_report.json'];s=json.dumps(report,ensure_ascii=False)
                for name in ['editable.docx','editable.pdf']:
                    sample(20,(base/name).is_file() and digest(base/name) in s,label+'execution_report.json output '+name,'actual SHA256 is recorded')
                for p in [MATERIAL/'latex/main.tex',MATERIAL/'latex/sections/body.tex',MATERIAL/'latex/macros.tex']:
                    sample(20,digest(p) in s,label+'execution_report.json input '+p.name,'actual input SHA256 is recorded')
                sample(20,'7.4.7' in s and '3.11' in s and any(w in s for w in ['commands','argv','command','命令']),label+'execution_report.json','versions, actual command/result evidence')
        # Re-execute the declared no-argument CLI, never import untrusted Python.
        entry=Path('/app/submission/run.sh')
        if entry.is_file():
            # Public workspace is writable for a normal solver; only candidate scratch paths are granted.
            for writable in ['/app/out','/app/submission']:
                Path(writable).mkdir(exist_ok=True)
            # A candidate may legitimately replace its output directory; supply an owned workspace parent.
            os.chown('/app',65534,65534)
            for d in [Path('/app/submission'),OUT]:
                d.mkdir(exist_ok=True)
                for p in [d,*d.rglob('*')]:
                    if not p.is_symlink():os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() else 0o644)
            normal_ok=False;boundary_ok=False
            candidate_home=Path(tempfile.mkdtemp(prefix='a05-candidate-home-'))
            os.chown(candidate_home,65534,65534)
            candidate_env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8',
                           'HOME':str(candidate_home),'PYTHONDONTWRITEBYTECODE':'1',
                           'PYTHONPATH':'/opt/pdf-engine','SAL_USE_VCLPLUGIN':'svp'}
            # Verify the same native runtime/environment after the root-owned inspections.
            # An infrastructure startup failure must not be scored as candidate content.
            probe_doc=candidate_home/'runtime-probe.docx'
            probe=Document();probe.add_paragraph('Independent Writer runtime fixture.');probe.save(probe_doc)
            probe_doc.chmod(0o644)
            probe_cmd=['libreoffice','-env:UserInstallation='+(candidate_home/'probe-profile').as_uri(),'--headless','--convert-to','pdf','--outdir',str(candidate_home),str(probe_doc)]
            try:
                run_candidate(probe_cmd,timeout=35,cwd='/app',env=candidate_env)
                if not probe_doc.with_suffix('.pdf').is_file():raise RuntimeError('No fixture PDF produced')
            except Exception as exc:
                raise RuntimeError('Demoted Writer infrastructure fixture failed: '+repr(probe_cmd)+'; '+str(exc)) from exc
            try:
                shutil.rmtree(OUT);OUT.mkdir(mode=0o755);os.chown(OUT,65534,65534)
                cmd=['bash','/app/submission/run.sh']
                result=run_candidate(cmd,timeout=100,cwd='/app',env=candidate_env)
                normal_ok=True
                for v in ['', 'incremental']:
                    try:
                        d=Document(OUT/v/'editable.docx');ps=paras(d)
                        ok=[p for p in ps if p!=amendment]==expected_ps and rows(d)==expected_rows
                        sample(19,ok and all((OUT/v/f).is_file() for f in FILES),'/app/submission/run.sh fresh '+v,'normal CLI rebuilt native scientific content and six deliverables; exit 0; stdout='+result.stdout[-500:])
                    except (OSError,ValueError,KeyError,zipfile.BadZipFile) as e:normal_ok=False;missing(19,'fresh CLI '+v,str(e))
                marker='Editorial release note: Independent clean rebuild boundary '+hashlib.sha256(os.urandom(20)).hexdigest()[:12]+'. Not scientific findings.'
                amendment_path=MATERIAL/'late_amendment.json';old=amendment_path.read_bytes()
                change=json.loads(old);change['front_matter']=marker
                amendment_path.chmod(0o644);amendment_path.write_text(json.dumps(change));amendment_path.chmod(0o444)
                try:
                    # Stale/cached outputs cannot satisfy this run; all prior outputs are removed.
                    shutil.rmtree(OUT);OUT.mkdir(mode=0o755);os.chown(OUT,65534,65534)
                    result=run_candidate(cmd,timeout=100,cwd='/app',env=candidate_env)
                    b=Document(OUT/'editable.docx');inc=Document(OUT/'incremental/editable.docx')
                    ips=paras(inc)
                    boundary_ok=paras(b)==expected_ps and [p for p in ips if p!=marker]==expected_ps and ips[0]==marker and ips.count(marker)==1 and rows(inc)==expected_rows
                    sample(14,normal_ok and boundary_ok,'run.sh second clean invocation, /app/out/incremental/editable.docx','late_amendment modified in verifier-owned public fixture; scientific text and table coordinates unchanged; unique front note reached; stdout='+result.stdout[-500:])
                finally:
                    amendment_path.chmod(0o644);amendment_path.write_bytes(old);amendment_path.chmod(0o444)
            except CandidateFailure as e:
                missing(14,'run.sh clean rebuild',str(e));missing(19,'run.sh offline dependency closure',str(e))
            except (OSError,ValueError,KeyError,zipfile.BadZipFile) as e:
                missing(14,'run.sh rebuilt artifact',str(e));missing(19,'run.sh rebuilt artifact',str(e))
            finally:
                shutil.rmtree(candidate_home,ignore_errors=True)
            diagnostics.extend([{'id':'cli-normal','category':'normal','outcome':'passed' if normal_ok else 'failed','message':'Actual no-argument CLI on original public inputs'},
                                {'id':'cli-scope-end-and-amendment-boundary','category':'boundary','outcome':'passed' if boundary_ok else 'failed','message':'Actual clean second CLI, local scope-end restoration and one changed editorial front note'}])
        else:
            missing(14,'/app/submission/run.sh','missing entry point');missing(19,'/app/submission/run.sh','missing complete runnable source')
            diagnostics.extend([{'id':'cli-normal','category':'normal','outcome':'failed','message':'Missing public CLI'}, {'id':'cli-scope-end-and-amendment-boundary','category':'boundary','outcome':'failed','message':'Missing public CLI'}])
        # Meaningful invalid-artifact control: malformed report is rejected, never an infrastructure error.
        malformed=scratch/'invalid.json';malformed.write_text('{not-json')
        try:candidate_json(malformed);rejected=False
        except CandidateFailure:rejected=True
        diagnostics.append({'id':'invalid-report-negative-control','category':'invalid','outcome':'passed' if rejected else 'failed','message':'Malformed JSON deliverable must fail, not be accepted or raise verifier infrastructure error'})
    checks=[]
    for i,weight in enumerate(WEIGHTS,1):
        items=samples[i]
        if not items:items=[(False,'required deliverable','no valid observations')]
        # Global closure and source-sensitive clean rebuild are indivisible obligations.
        global_check=i in (7,14,19)
        count=sum(x[0] for x in items)
        points=weight*(int(count==len(items)) if global_check else count/len(items))
        ident=f'A05-1-C{i:02}'
        checks.append({'id':ident,'rubric_id':ident,'max_points':weight,'points':points,'category':'boundary' if i==14 else 'normal',
                       'outcome':'passed' if points==weight else 'failed','message':f'{count}/{len(items)} observations; '+('global all-or-nothing' if global_check else 'independent object completion proportion'),
                       'evidence':[{'file_or_object':where,'observed':detail,'conforms':ok} for ok,where,detail in items]+[{'aggregation':'global all-or-nothing' if global_check else 'equal independent object proportion','numerator':count,'denominator':len(items)}]})
    return {'checks':checks+diagnostics,'errors':errors}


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
