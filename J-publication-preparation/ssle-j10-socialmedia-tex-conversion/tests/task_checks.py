from pathlib import Path
import os,re,json,shutil,tempfile,traceback,zipfile,hashlib,subprocess
from collections import Counter
from lxml import etree as E
from docx import Document
from docx.opc.exceptions import PackageNotFoundError
import fitz
from verifier_runtime import run_candidate,candidate_json,CandidateFailure
from oracle import expected,normalize,paragraph

WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main','m':'http://schemas.openxmlformats.org/officeDocument/2006/math'}
OUT=Path('/app/out');INPUT=Path('/tests/inputs')
NAMES=['editable.docx','editable.pdf','execution_report.json','decisions.json','resolution_audit.json','editorial_engineering.json']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def own(root):
    for base,dirs,files in os.walk(root):
        for p in [Path(base)]+[Path(base)/x for x in files]:
            if p.is_symlink():raise CandidateFailure('Symlink in submission '+str(p))
            os.chown(p,65534,65534)
            p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
def run(args,timeout=180,cwd=None):
    try:
        p=run_candidate(args,timeout=timeout,cwd=cwd or '/tmp',env={**os.environ,'HOME':'/tmp','TMPDIR':'/tmp'})
        return True,{'command':args,'exit_code':p.returncode,'stdout':p.stdout[-1500:],'stderr':p.stderr[-1500:]}
    except CandidateFailure as exc:return False,{'command':args,'failure':str(exc)}
def doc(path):
    if not path.is_file():return None,'missing '+str(path)
    try:return Document(path),''
    except (PackageNotFoundError,zipfile.BadZipFile,KeyError,E.XMLSyntaxError,ValueError) as exc:return None,'malformed DOCX '+str(exc)
def pdf(path):
    if not path.is_file():return None,'missing '+str(path)
    try:
        with fitz.open(path) as d:
            if d.is_encrypted:return None,'encrypted PDF'
            pages=[]
            for p in d:
                spans=[s for b in p.get_text('dict')['blocks'] if 'lines' in b for l in b['lines'] for s in l['spans']]
                pages.append({'text':p.get_text(sort=False),'size':list(p.rect),'spans':spans,'images':[list(x[:4]) for x in p.get_images()]})
            return pages,''
    except (RuntimeError,ValueError,fitz.FileDataError) as exc:return None,'malformed PDF '+str(exc)
def schema_json(path):
    try:
        v=candidate_json(path)
        if not isinstance(v,(dict,list)):return None,'JSON must be object/list'
        return v,''
    except CandidateFailure as exc:return None,str(exc)
def cellrows(d):return [[normalize('\n'.join(paragraph(p) for p in c.paragraphs)) for c in row.cells] for t in d.tables for row in t.rows] if d else []
def subsequence(items,all_items):
    i=0
    for x in all_items:
        if i<len(items) and items[i]==x:i+=1
    return i

def _evaluate_original(output_dir):
    checks=[];errors=[];samples={i:[] for i in range(1,21)}
    def add(i,ok,where,detail):samples[i].append((bool(ok),where,detail))
    def diagnostic(name,category,ok,message):checks.append({'id':name,'category':category,'outcome':'passed' if ok else 'failed','message':message})
    try:
        ex=expected(); note=json.loads((INPUT/'late_amendment.json').read_text())['front_matter']
        expected_rows=[[normalize(c) for c in row] for row in ex['table']]
        expected_paras=[normalize(x) for x in ex['paragraphs']]
        # Reject stale/empty/malformed artifacts without turning candidate failures into infrastructure errors.
        with tempfile.TemporaryDirectory(prefix='invalid-artifacts-') as tmp:
            bad=Path(tmp)/'bad.docx';bad.write_bytes(b'not an OPC ZIP document')
            badjson=Path(tmp)/'bad.json';badjson.write_text('{broken:')
            invalid_ok=doc(bad)[0] is None and schema_json(badjson)[0] is None
        diagnostic('invalid-artifact-parser','invalid',invalid_ok and doc(Path('/nonexistent-candidate.docx'))[0] is None,'Malformed native DOCX, malformed JSON and missing artifacts are rejected as candidate failures.')
        records=[]
        for version in ['', 'incremental']:
            folder=OUT/version;name=version or 'baseline';d,derr=doc(folder/'editable.docx');pages,perr=pdf(folder/'editable.pdf')
            pars=[paragraph(p) for p in d.paragraphs if paragraph(p)] if d else []
            science=[normalize(p) for p in pars if p!=note]
            rows=cellrows(d);where=str(folder/'editable.docx')
            # The five macro rows: local order, restored outer order, and exact call bindings.
            for r in [2,3,4,5,6]:
                add(1,len(rows)>r and rows[r][0]==expected_rows[r][0],where+f' table0 row{r}',{'expected':expected_rows[r][0],'observed':rows[r][0] if len(rows)>r else 'missing','scope':'local' if r in [2,4,6] else 'restored outer'})
            for r in [2,3,4,5,6]:add(2,len(rows)>r and rows[r][:2]==expected_rows[r][:2],where+f' call row{r}',{'optional':'explicit empty' if r in [2,4,6] else 'default empty','nested':'CellText','cells':rows[r][:2] if len(rows)>r else []})
            for r,expected_row in enumerate(expected_rows):
                for c,val in enumerate(expected_row):add(3,len(rows)>r and len(rows[r])>c and rows[r][c]==val,where+f' table0 r{r}c{c}',{'expected':val,'observed':rows[r][c] if len(rows)>r and len(rows[r])>c else 'missing'})
            add(4,d is not None and len(d._element.xpath('//m:oMath'))==ex['math'],where+' math inventory',{'source_expressions':ex['math'],'observed':len(d._element.xpath('//m:oMath')) if d else None,'rule':'No invented math; source has definitions but zero mathematical calls.'})
            add(5,d is not None and len(d.tables)==1 and len(d.tables[0].rows)==7 and len(d.tables[0].columns)==3,where+' native table grid',{'observed_shape':[len(d.tables[0].rows),len(d.tables[0].columns)] if d and d.tables else []})
            add(5,d is not None and bool(d._element.xpath('//w:tbl/w:tr[1]/w:trPr/w:tblHeader')),where+' header repetition','Native repeated first row required by longtable source.')
            # The actual fixture has no merged cell or table footnotes; prohibit invented merges.
            add(5,d is not None and not d._element.xpath('//w:tbl//w:gridSpan|//w:tbl//w:vMerge'),where+' merge topology','Source 7 by 3 rectangular grid; no scientific merged cells.')
            for source in ex['paragraphs'][1:5]:add(6,normalize(source) in science,where+' front matter',source)
            images_ok=False;image_obs=[]
            if d:
                targets=[]
                for r in d.part.rels.values():
                    if r.reltype.endswith('/image'):
                        image_obs.append({'id':r.rId,'external':r.is_external,'target':r.target_ref})
                        if not r.is_external:targets.append(hashlib.sha256(r.target_part.blob).hexdigest())
                originals=[sha(p) for p in sorted((INPUT/'latex/media').glob('*.png'))]
                used=d._element.xpath('//a:blip/@r:embed')
                images_ok=Counter(targets)==Counter(originals) and len(used)==6 and all(x in d.part.rels and not d.part.rels[x].is_external for x in used)
            add(7,images_ok,where+' image relationships',image_obs)
            for text,level in ex['headings']:
                matches=[p for p in d.paragraphs if normalize(paragraph(p))==normalize(text)] if d else []
                good=False
                for p in matches:
                    st=p.style;lev=None
                    for _ in range(8):
                        if st is None:break
                        e=st.element.find('w:pPr/w:outlineLvl',NS)
                        if e is not None:lev=int(e.get('{'+NS['w']+'}val'))+1;break
                        st=st.base_style
                    direct=p._p.find('w:pPr/w:outlineLvl',NS)
                    if direct is not None:lev=int(direct.get('{'+NS['w']+'}val'))+1
                    if lev==level:good=True
                add(8,good,where+' heading '+text,{'expected_level':level,'matches':len(matches)})
            # Paragraph sequence and exact strings, not total word-count; figures/captions included.
            before_refs=expected_paras.index(normalize('References'))
            candidate_before=science[:science.index(normalize('References'))] if normalize('References') in science else science
            matched=subsequence(expected_paras[:before_refs],candidate_before)
            for idx,text in enumerate(expected_paras[:before_refs]):add(9,text in candidate_before,where+f' scientific paragraph{idx}',{'expected_prefix':text[:130],'sequence_matched':matched,'total':before_refs})
            add(9,matched==before_refs and not any('CellPair' in p or 'renewcommand' in p for p in pars),where+' body order','All scientific paragraphs ordered, no leaked TeX macro tokens.')
            ref_expected=expected_paras[before_refs+1:]
            ref_observed=science[science.index(normalize('References'))+1:] if normalize('References') in science else []
            add(10,ref_observed==ref_expected,where+' reference sequence',{'expected':len(ref_expected),'observed':len(ref_observed),'first_mismatch':next((i for i,(a,b) in enumerate(zip(ref_expected,ref_observed)) if a!=b),None)})
            # Exact main content includes citation punctuation and special characters.
            for text,runs in ex['styled']:
                if not runs:continue
                p=next((p for p in d.paragraphs if normalize(paragraph(p))==normalize(text)),None) if d else None
                observed_italic=normalize(''.join(r.text for r in p.runs if r.italic)) if p is not None else ''
                expected_italic=normalize(''.join(t for t,i,b in runs if i))
                add(11,p is not None and expected_italic==observed_italic,where+' emphasis '+text[:65],{'expected_italic':expected_italic[:200],'observed_italic':observed_italic[:200]})
            add(11,bool(pages) and all('DejaVu' in s['font'] or 'Math' in s['font'] or 'Noto' in s['font'] for pg in pages for s in pg['spans'] if s['text'].strip()),str(folder/'editable.pdf')+' fonts',sorted(set(s['font'] for pg in pages for s in pg['spans'])) if pages else perr)
            if d:
                for si,s in enumerate(d.sections):
                    values=[s.left_margin.mm,s.right_margin.mm,s.top_margin.mm,s.bottom_margin.mm]
                    add(12,all(abs(v-25)<=1 for v in values) and abs(s.page_width.cm-21)<.1 and abs(s.page_height.cm-29.7)<.1 and not s._sectPr.findall('{'+NS['w']+'}lnNumType'),where+f' section{si}',values)
                for pi,p in enumerate(d.paragraphs):
                    if len(paragraph(p))<180 or p.style.name.startswith('Heading'):continue
                    # Effective formatting resolves through style inheritance.
                    def prop(obj,attr):
                        value=getattr(obj,attr)
                        if value is not None:return value
                        st=p.style
                        for _ in range(10):
                            if st is None:break
                            value=getattr(st.paragraph_format if attr=='line_spacing' else st.font,attr)
                            if value is not None:return value
                            st=st.base_style
                        return None
                    sizes=[prop(r.font,'size') for r in p.runs if r.text.strip()]
                    fonts=[prop(r.font,'name') for r in p.runs if r.text.strip()]
                    is_body=p.style.name not in ['Bibliography','Caption']
                    if is_body:add(12,bool(sizes) and all(x is not None and abs(x.pt-11)<=.2 for x in sizes) and all(x=='DejaVu Serif' for x in fonts) and prop(p.paragraph_format,'line_spacing')==1.5,where+f' body paragraph{pi}',{'sizes':[s.pt if s is not None else None for s in sizes[:8]],'fonts':fonts[:4],'spacing':str(prop(p.paragraph_format,'line_spacing'))})
            else:add(12,False,where,derr)
            small=[]
            if d:
                for t in d.tables:
                    for row in t.rows:
                        for c in row.cells:
                            for p in c.paragraphs:
                                for r in p.runs:
                                    size=r.font.size or p.style.font.size or d.styles['Normal'].font.size
                                    if r.text and (size is None or size.pt<9):small.append(r.text[:40])
            clipped=[]
            if pages:
                for pi,pg in enumerate(pages):
                    for s in pg['spans']:
                        x0,y0,x1,y1=s['bbox'];_,_,w,h=pg['size']
                        if x0<0 or y0<0 or x1>w+1 or y1>h+1:clipped.append([pi,s['text'][:60],s['bbox']])
            add(13,d is not None and pages is not None and not small and not clipped,where+' / PDF actual rendered bounds',{'small_table_runs':small[:5],'clipped':clipped[:5]})
            add(15,d is not None and pars.count(note)==(1 if version else 0) and (not version or pars[0]==note) and science==expected_paras,where+' editorial boundary',{'literal_note_count':pars.count(note),'scientific_paragraphs':len(science),'expected':len(expected_paras)})
            # Exclude only a complete generated PAGE/NUMPAGES footer line;
            # otherwise page-spanning source paragraphs are interrupted by folios.
            body_pages=[]
            for page_index,pg in enumerate(pages or [],1):
                lines=pg['text'].splitlines()
                folio=re.compile(r'^Page\s+'+str(page_index)+r'\s*/\s*'+str(len(pages))+r'$')
                body_pages.append('\n'.join(line for line in lines if not folio.fullmatch(line.strip())))
            pdf_text=normalize(''.join(body_pages))
            for idx,text in enumerate(ex['paragraphs']):
                # Soft ligatures and line breaks are normalized, not scientific punctuation.
                needle=normalize(text)
                add(16,bool(pages) and needle in pdf_text,str(folder/'editable.pdf')+f' searchable paragraph{idx}',{'prefix':needle[:90],'present':needle in pdf_text})
            if pages:
                positions=[];cursor=0
                for text in ex['paragraphs']:
                    needle=normalize(text);position=pdf_text.find(needle,cursor)
                    positions.append(position)
                    if position>=0:cursor=position+len(needle)
                add(16,all(p>=0 for p in positions),str(folder/'editable.pdf')+' reading sequence',{'pages':len(pages),'missing':sum(x<0 for x in positions),'matching':'successive non-overlapping source-order occurrences, including repeated headings'})
            decisions,je=schema_json(folder/'decisions.json');dt=json.dumps(decisions,ensure_ascii=False).lower() if decisions else ''
            add(17,bool(decisions) and all(x in dt for x in ['cellpair','celltext']) and any(x in dt for x in ['scope','作用域','lexical']) and any(x in dt for x in ['optional','可选','default']) and any(x in dt for x in ['macros.tex','body.tex']),str(folder/'decisions.json'),{'parse_error':je,'scope_evidence':dt[:500]})
            # Reopen native artifact with the assigned Writer in a separate isolated profile.
            reopen_ok=False;reopen_detail={'missing':derr or perr}
            if d and pages:
                with tempfile.TemporaryDirectory(prefix='writer-check-') as temp:
                    t=Path(temp);t.chmod(0o777);shutil.copyfile(folder/'editable.docx',t/'editable.docx');(t/'editable.docx').chmod(0o444)
                    ok,log=run(['libreoffice','-env:UserInstallation='+str((t/'profile').as_uri()),'--headless','--convert-to','pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"}}','--outdir',str(t),str(t/'editable.docx')],90)
                    rendered,err=pdf(t/'editable.pdf')
                    same=rendered is not None and [normalize(p['text']) for p in rendered]==[normalize(p['text']) for p in pages]
                    # Geometry/text comparison followed by raster comparison, no fixed pagination target.
                    delta=[]
                    if same:
                        with fitz.open(folder/'editable.pdf') as a,fitz.open(t/'editable.pdf') as b:
                            for pa,pb in zip(a,b):
                                xa=pa.get_pixmap(matrix=fitz.Matrix(.6,.6));xb=pb.get_pixmap(matrix=fitz.Matrix(.6,.6))
                                if (xa.width,xa.height)!=(xb.width,xb.height):delta.append(999);continue
                                delta.append(sum(abs(x-y) for x,y in zip(xa.samples,xb.samples))/len(xa.samples))
                    reopen_ok=ok and same and bool(delta) and max(delta)<.5
                    reopen_detail={'run':log,'same_page_text':same,'mean_pixel_deltas':delta,'error':err}
            add(18,reopen_ok,where+' Writer reopen and export',reopen_detail)
            reports={}
            for f in NAMES[2:]:
                v,e=schema_json(folder/f);reports[f]=v
                add(20,v is not None,str(folder/f),e or 'Parsed UTF-8 structured report')
            report=reports.get('execution_report.json');rt=json.dumps(report,ensure_ascii=False) if report else ''
            add(20,bool(report) and all(s in rt.lower() for s in ['libreoffice','pandoc']) and any(x in rt for x in ['7.4.7','LibreOffice']) and 'editable.docx' in rt and 'body.tex' in rt,str(folder/'execution_report.json')+' traceability',rt[:450])
            # Check any claimed SHA256 against the real baked inputs/outputs, never accept claims as correctness.
            if isinstance(report,dict) and isinstance(report.get('inputs'),dict):
                mismatches=[k for k,v in report['inputs'].items() if isinstance(v,str) and len(v)==64 and (not (INPUT/k).is_file() or sha(INPUT/k)!=v)]
                add(20,not mismatches,str(folder/'execution_report.json')+' source hashes',mismatches)
            records.append({'paras':science,'rows':rows,'note_count':pars.count(note),'pages':pages})
        # Execute public no-argument entry twice, with original frozen public material.
        source=Path('/app/submission');entry=source/'run.sh';runs=[];baseline_snapshot=None
        if entry.is_file():
            try:
                own(source);os.chmod('/app',0o777)
                if OUT.exists():own(OUT)
                for iteration in range(2):
                    if OUT.exists():shutil.rmtree(OUT)
                    OUT.mkdir(mode=0o777);os.chown(OUT,65534,65534)
                    ok,log=run(['/bin/bash',str(entry)],240,cwd='/app')
                    pair=[]
                    for version in ['', 'incremental']:
                        dd,err=doc(OUT/version/'editable.docx')
                        pp=[paragraph(p) for p in dd.paragraphs if paragraph(p)] if dd else []
                        pair.append({'science':[normalize(x) for x in pp if x!=note],'rows':cellrows(dd),'notes':pp.count(note),'parse_error':err})
                    valid=ok and all(x['science']==expected_paras and x['rows']==expected_rows and x['notes']==i for i,x in enumerate(pair))
                    runs.append({'iteration':iteration,'ok':valid,'run':log,'artifacts':[{'science_count':len(x['science']),'notes':x['notes'],'error':x['parse_error']} for x in pair]})
                    if iteration==0:baseline_snapshot=pair
                    else:valid=valid and pair==baseline_snapshot;runs[-1]['ok']=valid
                immutable=all((Path('/app/materials')/p.relative_to(INPUT)).is_file() and sha(Path('/app/materials')/p.relative_to(INPUT))==sha(p) for p in INPUT.rglob('*') if p.is_file())
            except CandidateFailure as exc:runs.append({'ok':False,'failure':str(exc)});immutable=False
        else:immutable=False;runs.append({'ok':False,'failure':'missing /app/submission/run.sh'})
        closure=len(runs)==2 and all(r['ok'] for r in runs) and immutable
        add(14,closure,'/app/submission/run.sh two clean executions',{'runs':runs,'inputs_immutable':immutable})
        add(19,closure,'/app/submission offline source closure',{'source_files':[p.name for p in source.iterdir() if p.is_file()] if source.is_dir() else [],'two_executions':runs,'inputs_immutable':immutable,'network':'container no-network'})
        diagnostic('normal-entry-execution','normal',bool(runs and runs[0]['ok']),'Baseline and amended manuscript rebuilt from empty output directory: '+json.dumps(runs[:1],ensure_ascii=False)[:3000])
        diagnostic('boundary-repeat-no-accumulation','boundary',closure,'Second no-argument execution recreated both complete manuscripts, with zero/one cover note, same cell endpoints, no accumulation: '+json.dumps(runs[-1:],ensure_ascii=False)[:3000])
    except Exception:
        errors.append({'error':'Verifier setup/checker exception','traceback':traceback.format_exc()})
    for i,weight in enumerate(WEIGHTS,1):
        items=samples[i];passed=sum(x[0] for x in items);total=len(items)
        global_rule=i in [7,14,19]
        points=weight*(int(total>0 and passed==total) if global_rule else passed/total if total else 0)
        rid=f'A05-3-C{i:02d}'
        checks.append({'id':rid,'rubric_id':rid,'category':'boundary' if i in [14,15] else 'normal','max_points':weight,'points':points,'outcome':'passed' if points==weight else 'failed','message':f'{passed}/{total} observed obligations satisfied','evidence':[{'aggregation':'global all-or-nothing' if global_rule else 'independent object completion proportion','numerator':passed,'denominator':total}]+[{'file_object':where,'passed':ok,'observation':detail} for ok,where,detail in items] if items else [{'file_object':'/app/out','observation':'Required artifact/sample absent; zero points.'}]})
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
