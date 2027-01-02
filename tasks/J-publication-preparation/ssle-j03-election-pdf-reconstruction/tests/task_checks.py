"""Independent 20-criterion verifier for the frozen public reconstruction task."""
from pathlib import Path
import os,json,re,shutil,tempfile,hashlib,traceback,zipfile,collections
from docx import Document
from docx.oxml.ns import qn
from docx.opc.exceptions import PackageNotFoundError
import unicodedata
import pymupdf as fitz
from verifier_runtime import run_candidate, candidate_json, CandidateFailure
from source_oracle import extract,canonical,pixel_distance,INPUT

WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
REQUIRED=['reconstructed.docx','reconstructed.pdf','execution_report.json','decisions.json','resolution_audit.json','editorial_engineering.json']

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def paragraph_text(d):return [p.text for p in d.paragraphs if p.text.strip()]
def pdf_info(path):
    try:
        with fitz.open(path) as d:
            if not len(d):raise CandidateFailure('Empty PDF '+str(path))
            pages=[p.get_text() for p in d];geometry=[];outside=[];overlap=[]
            for i,p in enumerate(d):
                geometry.append((p.rect.width,p.rect.height));ws=p.get_text('words')
                for word in ws:
                    if word[0]<0 or word[1]<0 or word[2]>p.rect.width+.2 or word[3]>p.rect.height+.2:outside.append((i+1,word[:5]))
                # A y-sorted sweep visits only words whose vertical extents intersect.
                ordered=sorted(ws,key=lambda w:w[1])
                def intersection(a,b):return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
                def area(a):return max(0,a[2]-a[0])*max(0,a[3]-a[1])
                for index,a in enumerate(ordered):
                    for j in range(index+1,len(ordered)):
                        b=ordered[j]
                        if b[1]>=a[3]:break
                        extent=intersection(a,b)
                        if extent>2 and extent>.35*min(area(a),area(b)):overlap.append((i+1,a[4],b[4]))
                for im in p.get_image_info():
                    rect=im['bbox']
                    for a in ws:
                        if intersection(a,rect)>.35*area(a):overlap.append((i+1,a[4],'graphic'))
            return {'pages':pages,'text':' '.join(pages),'geometry':geometry,'outside':outside,'overlap':overlap}
    except (RuntimeError,ValueError,OSError) as exc:raise CandidateFailure('Invalid PDF '+str(path)+': '+str(exc)) from exc

def document(path):
    try:return Document(path)
    except (zipfile.BadZipFile,KeyError,ValueError,OSError,PackageNotFoundError) as exc:raise CandidateFailure('Invalid DOCX '+str(path)+': '+str(exc)) from exc

def scratch():
    p=Path(tempfile.mkdtemp(prefix='article-check-',dir='/tmp'));p.chmod(0o777);return p

def native(path,folder):
    folder.mkdir();folder.chmod(0o755);os.chown(folder,65534,65534)
    try:result=run_candidate(['/usr/bin/python3','/opt/native_inspect.py',str(path),str(folder)],timeout=100,cwd=folder,env={**os.environ,'HOME':str(folder),'TMPDIR':'/tmp','USER':'nobody','LOGNAME':'nobody'})
    except CandidateFailure as exc:
        if 'listener unavailable' in str(exc):raise RuntimeError('Trusted Writer startup defect: '+str(exc)) from exc
        raise
    return candidate_json(folder/'native.json'),pdf_info(folder/'rerender.pdf'),result.stdout[-1000:]

def mapping_matches(report,expected):
    # Arbitrary report schema is allowed: locate evidence records recursively.
    rows=[]
    def walk(obj):
        if isinstance(obj,dict):
            keyed={canonical(k):v for k,v in obj.items()}
            aliases={'leaf':['leaf','folio','logicalleaf','logicalpage','pressleaf'],'physical_page':['physicalpage','sheet','sourcepage','pdfpage'],'crop_pt':['croppt','crop','clip','trimbox','rect','bbox']}
            row={key:next((keyed[k] for k in names if k in keyed),None) for key,names in aliases.items()}
            if all(v is not None for v in row.values()):rows.append(row)
            for value in obj.values():walk(value)
        elif isinstance(obj,list):
            for value in obj:walk(value)
    walk(report)
    if rows:
        return all(any(type(r.get('leaf')) is int and r['leaf']==e['leaf'] and r.get('physical_page')==e['physical_page'] and len(r['crop_pt'])==4 and all(abs(float(a)-float(b))<.2 for a,b in zip(r['crop_pt'],e['crop_pt'])) for r in rows) for e in expected)
    return False

def cell_text(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s).casefold())
def table_grid(t):return [[cell_text(c.text) for c in row.cells] for row in t.rows]
def expected_grid(rows,merges):
    grid=[[cell_text(v or '') for v in row] for row in rows]
    for r,c,rs,cs in merges:
        for ri in range(r,r+rs):
            for ci in range(c,c+cs):grid[ri][ci]=grid[r][c]
    return grid

def merge_set(table):
    merges=[];vertical={}
    for ri,row in enumerate(table._tbl.findall(qn('w:tr'))):
        ci=0
        for cell in row.findall(qn('w:tc')):
            pr=cell.find(qn('w:tcPr'));span=pr.find(qn('w:gridSpan')) if pr is not None else None;cs=int(span.get(qn('w:val'))) if span is not None else 1
            vm=pr.find(qn('w:vMerge')) if pr is not None else None
            if vm is not None:
                if vm.get(qn('w:val'))=='restart':vertical[(ci,cs)]=[ri,1]
                elif (ci,cs) in vertical:vertical[(ci,cs)][1]+=1
            elif cs>1:merges.append((ri,ci,1,cs))
            ci+=cs
    for (ci,cs),(ri,rs) in vertical.items():merges.append((ri,ci,rs,cs))
    return sorted(set(merges))

def ordered_coverage(source_texts,target):
    target=canonical(target);pos=0;matched=0
    for text in source_texts:
        text=canonical(text)
        if not text:continue
        index=target.find(text,pos)
        if index>=0:matched+=1;pos=index+len(text)
    return matched,len(source_texts)

def json_reports(folder):
    result={};fail=[]
    for name in REQUIRED[2:]:
        try:result[name]=candidate_json(folder/name)
        except CandidateFailure as exc:fail.append(str(exc))
    return result,fail

def geometry_ok(d):
    for s in d.sections:
        if abs(s.page_width.cm-21)>.1 or abs(s.page_height.cm-29.7)>.1:return False
        if any(abs(getattr(s,k).mm-25)>1 for k in ['left_margin','right_margin','top_margin','bottom_margin']):return False
        cols=s._sectPr.find(qn('w:cols'))
        if cols is not None and int(cols.get(qn('w:num'),'1'))!=1:return False
        if s._sectPr.find(qn('w:lnNumType')) is not None:return False
    style=d.styles['Normal']
    if style.font.name!='DejaVu Serif' or style.font.size is None or abs(style.font.size.pt-11)>.2:return False
    if abs(float(style.paragraph_format.line_spacing or 0)-1.5)>.01:return False
    for t in d.tables:
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        size=r.font.size or p.style.font.size
                        if r.text and size is not None and size.pt<9:return False
    return True

def semantically_formatted(doc,expected):
    text='';intervals=[]
    for p in doc.paragraphs:
        for r in p.runs:
            start=len(text);text+=canonical(r.text);intervals.append((start,len(text),bool(r.bold or p.style.font.bold),bool(r.italic or p.style.font.italic),bool(r.font.superscript)))
    found=0
    for item in expected:
        needle=canonical(item['text']);start=0;success=False
        while needle:
            index=text.find(needle,start)
            if index<0:break
            end=index+len(needle);parts=[x for x in intervals if x[0]<end and x[1]>index]
            if parts and all((not item['bold'] or x[2]) and (not item['italic'] or x[3]) and (not item['super'] or x[4]) for x in parts):success=True;break
            start=index+1
        found+=int(success)
    return found,len(expected)

def same_science(first,second,note):
    a=paragraph_text(first);b=paragraph_text(second)
    return b and canonical(b[0])==canonical(note) and [canonical(x) for x in b[1:]]==[canonical(x) for x in a] and [table_grid(t) for t in first.tables]==[table_grid(t) for t in second.tables] and len(first.inline_shapes)==len(second.inline_shapes)

def _evaluate_original(output_dir):
    checks=[];errors=[];observations={i:[] for i in range(1,21)};samples={i:[] for i in range(1,21)}
    def sample(i,ok,detail):samples[i].append(bool(ok));observations[i].append(str(detail))
    try:oracle=extract()
    except Exception:
        return {'checks':[],'errors':[{'error':'Public oracle setup defect\n'+traceback.format_exc()}]}
    # Persist bounded actual source-object evidence, useful when a public fixture is malformed.
    Path('/tmp/source-object-evidence.json').write_text(json.dumps({'tables':oracle['tables'],'headings':oracle['headings'],'prose_blocks':len(oracle['prose']),'figures':len(oracle['images']),'first_blocks':[{k:v for k,v in p.items() if k!='spans'} for p in oracle['prose'][:12]]},ensure_ascii=False,indent=2))
    out=Path('/app/out');source=Path('/app/submission');root=scratch();versions={};note=json.loads((INPUT/'late_amendment.json').read_text())['front_matter']
    for variant in ['', 'incremental']:
        folder=out/variant;label=variant or 'baseline';reports,bad=json_reports(folder)
        try:
            d=document(folder/'reconstructed.docx');versions[label]=d
        except CandidateFailure as exc:
            for i in [1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,18]:sample(i,False,label+': '+str(exc))
            for i in [17,20]:sample(i,False,label+': native artifact unavailable; '+str(bad))
            continue
        prose=' '.join(paragraph_text(d));norm=canonical(prose)
        # Complete ordered body is assessed independently from report claims.
        count,total=ordered_coverage([p['text'] for p in oracle['prose']],prose)
        sample(2,count==total,f'{label}/word/document.xml ordered scientific PDF text blocks {count}/{total}')
        positions=[]
        for leaf in oracle['leaf_text']:
            needle=canonical(leaf[:160]);positions.append(norm.find(needle))
        sample(1,all(x>=0 for x in positions) and positions==sorted(set(positions)),f'{label}: 21 independent logical-leaf anchors positions={positions}; expected domain=1..21, 22nd position blank')
        grids=[table_grid(t) for t in d.tables];expected=[expected_grid(t['rows'],t['merges']) for t in oracle['tables']]
        for ti,e in enumerate(expected):
            sample(3,ti<len(grids) and grids[ti]==e,f'{label}/table {ti+1}: cell ownership/precision rows={len(e)}, matches={ti<len(grids) and grids[ti]==e}')
            sample(5,ti<len(d.tables) and merge_set(d.tables[ti])==sorted(oracle['tables'][ti]['merges']),f'{label}/table {ti+1}: ruling-derived spans expected={oracle["tables"][ti]["merges"]}, actual={merge_set(d.tables[ti]) if ti<len(d.tables) else []}')
        sample(4,len(grids)==2 and grids==expected,f'{label}: two source scientific tables, complete logical row sequence/no duplicate continuation headers; actual tables={len(grids)}')
        sample(6,not re.search(r'PRESS\s+LEAF|Page\s+\d+\s*/\s*21',prose),f'{label}: no folios/old pagination; scientific numeric preservation independently checked under C02/C03; blank final slot excluded')
        for heading in oracle['headings']:
            target=[p for p in d.paragraphs if canonical(p.text)==canonical(heading['text'])]
            sample(7,any(p.style.name=='Heading '+str(heading['level']) for p in target),f'{label}/leaf {heading["leaf"]}: heading {heading["text"][:85]!r}, level {heading["level"]}')
        # Source-geometric adjacent lines must be in the same native paragraph.
        native_paras=[canonical(p.text) for p in d.paragraphs]
        for a,b in zip(oracle['prose'],oracle['prose'][1:]):
            aa,bb=a['bbox'],b['bbox'];size=max(s['size'] for s in b['spans']);gap=bb[1]-aa[3]
            body_line=not any(all(s['flags']&16 for s in p['spans'] if s['text'].strip()) for p in (a,b))
            hanging=a['leaf']>=19 and bb[0]>85 and a['leaf']==b['leaf']
            regular=a['leaf']==b['leaf'] and 0<=gap<size*.9 and bb[0]<=aa[0]+2 and body_line and not re.match(r'^(Table|Fig|H\d)',b['text']) and not (b['leaf']>=19 and bb[0]<80 and re.match(r'^\d+\s+\S',b['text']))
            if hanging or regular:
                sample(8,any(canonical(a['text'])+canonical(b['text']) in p for p in native_paras),f'{label}/leaf {b["leaf"]}: adjacent source lines must join: {a["text"][-35:]!r} -> {b["text"][:35]!r}; gap={gap:.2f}')
        media=[rel.target_part.blob for rel in d.part.rels.values() if rel.reltype.endswith('/image')]
        image_assign=[]
        for image in oracle['images']:
            distances=[pixel_distance(image['bytes'],blob) for blob in media];best=min(distances,default=255);image_assign.append(distances.index(best) if distances else -1)
            sample(9,best<2,f'{label}/source leaf {image["leaf"]}: actual embedded figure RGB mean difference {best:.5g}/255')
        sample(9,len(image_assign)==len(set(image_assign)) and len(d.inline_shapes)==3,f'{label}: unique one-to-one complete figures, actual inline shapes={len(d.inline_shapes)}')
        children=list(d._element.body)
        for number in range(1,4):
            candidates=[i for i,x in enumerate(children) if x.tag==qn('w:p') and re.match(r'^Fig\s*'+str(number)+r'\.', ''.join(x.xpath('.//w:t/text()')))]
            ok=False
            for index in candidates:
                neighbors=children[max(0,index-2):index+3];ok|=any(x.xpath('.//w:drawing') for x in neighbors)
            sample(10,ok,f'{label}/Fig {number}: caption paragraph body positions={candidates}, native figure within two adjacent paragraphs')
        n,den=semantically_formatted(d,oracle['semantics']);sample(11,n==den,f'{label}: PDF-font-derived semantic runs {n}/{den}, including superscripts')
        refs=[];start=False
        for item in oracle['prose']:
            if item['text']=='References':start=True;continue
            if start:refs.append(item['text'])
        n,den=ordered_coverage(refs,prose);sample(12,n==den and 'references' in norm,f'{label}: ordered source reference blocks {n}/{den}, contiguous after References')
        sample(13,count==total and len(d.tables)==2 and len(d.inline_shapes)==3 and len(d.paragraphs)>50,f'{label}: actual editable paragraphs={len(d.paragraphs)}, tables={len(d.tables)}, figures={len(d.inline_shapes)}; no page raster substitute')
        sample(14,geometry_ok(d),f'{label}: OOXML A4/25mm/single-column/DejaVu Serif 11pt/1.5/no lines/table>=9pt')
        try:
            pdf=pdf_info(folder/'reconstructed.pdf');renderdir=root/(label+'-native');nd,rp,log=native(folder/'reconstructed.docx',renderdir)
            sample(13,len(nd['tables'])==2 and nd['graphics']==3,f'{label}: Writer native API reopened actual tables={len(nd["tables"])}, graphics={nd["graphics"]}; {log}')
            native_page=dict(nd['page']);native_page['BottomMargin']+=native_page.get('FooterHeight',0) if native_page.get('FooterIsOn',False) else 0
            sample(14,all(abs(native_page[k]-v)<=100 for k,v in {'Width':21000,'Height':29700,'LeftMargin':2500,'RightMargin':2500,'TopMargin':2500,'BottomMargin':2500}.items()),f'{label}: Writer actual page style={nd["page"]}; effective body bottom includes active footer extent: {native_page["BottomMargin"]}')
            sample(16,bool(pdf['text'].strip()) and not pdf['outside'] and not pdf['overlap'] and all(abs(w-595.28)<3 and abs(h-841.89)<3 for w,h in pdf['geometry']),f'{label}: searchable PDF pages={len(pdf["pages"])}, outside-page words={pdf["outside"][:5]}, internal overlaps={pdf["overlap"][:5]}')
            sample(18,[canonical(x) for x in pdf['pages']]==[canonical(x) for x in rp['pages']],f'{label}: independent Writer re-render page text equality; delivered={len(pdf["pages"])} pages rerender={len(rp["pages"])}')
            # Check source scientific numeric cells remain searchable in current render.
            lastcells=[str(row[-1] or '') for t in oracle['tables'] for row in t['rows'] if row[-1]]
            missing=[s for s in lastcells if canonical(s) not in canonical(pdf['text'])]
            sample(16,not missing,f'{label}: source last-column cell text missing from actual rendered PDF={missing[:8]}')
        except CandidateFailure as exc:
            for i in [16,18]:sample(i,False,label+': '+str(exc))
        except Exception:errors.append({'error':label+' native/checker infrastructure defect\n'+traceback.format_exc()})
        for filename in ['decisions.json','editorial_engineering.json']:
            sample(17,filename in reports and mapping_matches(reports[filename],oracle['physical']),f'{label}/{filename}: 21 independently verified physical-page/crop/visible folio records')
        report=reports.get('execution_report.json',{});flat=[]
        def flatten(obj):
            if isinstance(obj,dict):
                for k,v in obj.items():flat.append(str(k));flatten(v)
            elif isinstance(obj,list):
                for v in obj:flatten(v)
            else:flat.append(str(obj))
        flatten(report);evidence_text=' '.join(flat)
        input_ok=all(digest(p) in evidence_text and (p.name in evidence_text or str(p.relative_to(INPUT)) in evidence_text) for p in INPUT.rglob('*') if p.is_file())
        output_ok=all((folder/name).is_file() and digest(folder/name) in evidence_text and name in evidence_text for name in REQUIRED if name!='execution_report.json')
        logpaths=[]
        for value in flat:
            path=Path(value);path=path if path.is_absolute() else folder/path
            try:
                if path.is_file() and path.suffix in ('.log','.txt') and 'libreoffice' in path.read_text() and len(path.read_bytes())<1000000:logpaths.append(str(path))
            except (OSError,ValueError):pass
        tools_ok=bool(re.search(r'(Writer|LibreOffice).*7[.]4',evidence_text,re.I)) and ('--convert-to' in evidence_text or 'storeToURL' in evidence_text or 'writer_pdf_Export' in evidence_text)
        sample(20,input_ok and output_ok and bool(logpaths) and tools_ok,f'{label}: actual input hashes={input_ok}, output hashes={output_ok}, commands/tools={tools_ok}, real render logs={logpaths}; report failures={bad}')
    if len(versions)==2:
        sample(15,same_science(versions['baseline'],versions['incremental'],note),'baseline vs incremental native ordered scientific paragraphs, tables and figures unchanged; approved note exactly once before body')
        try:
            a=pdf_info(out/'reconstructed.pdf');b=pdf_info(out/'incremental/reconstructed.pdf')
            sample(15,canonical(note) in canonical(b['text']) and canonical(note) not in canonical(a['text']) and digest(out/'reconstructed.pdf')!=digest(out/'incremental/reconstructed.pdf'),'incremental PDF contains actual new cover paragraph; not copied baseline PDF')
        except CandidateFailure as exc:sample(15,False,str(exc))
    else:sample(15,False,'Both baseline and incremental native artifacts required')
    # Run the delivered public entry in an owned copy, never import candidate in grader.
    if (source/'run.sh').is_file():
        try:
            for child in source.rglob('*'):
                if child.is_symlink():raise CandidateFailure('Source delivery contains symlink')
            work=root/'submission';shutil.copytree(source,work)
            for p in [work,*work.rglob('*')]:os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() else 0o644)
            public_out=Path('/app/out');saved=root/'delivered';shutil.copytree(public_out,saved)
            shutil.rmtree(public_out);public_out.mkdir(mode=0o777);public_out.chmod(0o777)
            # Full initial normal build, then boundary repeat with same inputs and no state reuse.
            signatures=[]
            for run in range(2):
                result=run_candidate(['/bin/bash',str(work/'run.sh')],timeout=180,cwd=work,env={**os.environ,'HOME':str(root),'TMPDIR':str(root)})
                current=[]
                for variant in ['', 'incremental']:
                    d=document(public_out/variant/'reconstructed.docx');p=pdf_info(public_out/variant/'reconstructed.pdf');rr,fail=json_reports(public_out/variant)
                    if fail:raise CandidateFailure('Clean rebuild missing reports: '+str(fail))
                    current.append({'prose':[canonical(x) for x in paragraph_text(d)],'tables':[table_grid(t) for t in d.tables],'pdf':[canonical(x) for x in p['pages']]})
                signatures.append(current)
                observations[19].append(f'run {run+1}: bash {work}/run.sh, exit={result.returncode}, stdout={result.stdout[-400:]!r}, stderr={result.stderr[-400:]!r}; actual baseline/incremental re-created from original public inputs')
                if run==0:
                    # Boundary repeat must not trust previous outputs; all six are removed.
                    shutil.rmtree(public_out);public_out.mkdir(mode=0o777);public_out.chmod(0o777)
            expected_signature=[]
            for label,variant in [('baseline',''),('incremental','incremental')]:
                if label not in versions:raise CandidateFailure('Delivered native version missing')
                d=versions[label];p=pdf_info(saved/variant/'reconstructed.pdf');expected_signature.append({'prose':[canonical(x) for x in paragraph_text(d)],'tables':[table_grid(t) for t in d.tables],'pdf':[canonical(x) for x in p['pages']]})
            okay=signatures[0]==signatures[1]==expected_signature
            sample(19,okay,'global clean public dependency closure and repeated no-argument rebuild: both regenerated semantic signatures equal delivery')
            sample(15,okay,'boundary clean repeat: approved amendment not stacked; baseline/incremental content stable')
            checks.append({'id':'diagnostic-normal-rebuild','category':'normal','outcome':'passed' if okay else 'failed','message':'Actual public CLI from original public inputs; normal and repeated semantics compared'})
            checks.append({'id':'diagnostic-boundary-repeat','category':'boundary','outcome':'passed' if okay else 'failed','message':'Second clean run after deleting outputs, 21-leaf domain with blank final position; note not accumulated'})
            # Meaningful invalid case: no PDF exists; prove setup reaches absent input and remove stale output.
            pdfpath=Path('/app/materials/target_layout.pdf');missing=root/'withheld.pdf';pdfpath.rename(missing);shutil.rmtree(public_out);public_out.mkdir(mode=0o777);public_out.chmod(0o777)
            assert not pdfpath.exists() and not (public_out/'reconstructed.docx').exists()
            invalid=False;detail=''
            try:result=run_candidate(['/bin/bash',str(work/'run.sh')],timeout=45,cwd=work,env={**os.environ,'HOME':str(root),'TMPDIR':str(root)});detail='exit=0 '+result.stdout[-300:]
            except CandidateFailure as exc:invalid=True;detail=str(exc)
            finally:missing.rename(pdfpath)
            checks.append({'id':'diagnostic-invalid-missing-pdf','category':'invalid','outcome':'passed' if invalid and not (public_out/'reconstructed.docx').exists() else 'failed','message':'Confirmed absent original PDF/no stale output; '+detail})
        except CandidateFailure as exc:
            sample(19,False,'Clean public CLI failed: '+str(exc));checks.append({'id':'diagnostic-normal-rebuild','category':'normal','outcome':'failed','message':str(exc)})
        except Exception:errors.append({'error':'Rebuild setup/checker defect\n'+traceback.format_exc()})
    else:
        sample(19,False,'Missing /app/submission/run.sh and complete rebuild source')
        for cat in ['normal','boundary','invalid']:checks.append({'id':'diagnostic-'+cat+'-missing-entry','category':cat,'outcome':'failed','message':'Cannot execute missing public entry'})
    global_ids={1,2,4,6,12,13,14,15,16,17,18,19,20}
    for i,weight in enumerate(WEIGHTS,1):
        values=samples[i];n=sum(values);den=len(values);fraction=(float(bool(values) and all(values)) if i in global_ids else n/den if den else 0)
        points=weight*fraction;ident=f'A03-1-C{i:02d}'
        checks.append({'id':ident,'rubric_id':ident,'category':'boundary' if i==15 else 'normal','max_points':weight,'points':points,'outcome':'passed' if points==weight else 'failed','message':f'{n}/{den} actual evidence samples; '+('global all-or-nothing' if i in global_ids else 'independently completable objects proportional'),'evidence':observations[i] or ['Required candidate artifact absent; zero/'+str(weight)]})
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
