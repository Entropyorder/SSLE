"""Independent public-PDF oracle, native Writer validation, and clean workflow replays."""
from pathlib import Path
import collections, hashlib, io, json, os, re, shutil, subprocess, tempfile, traceback, zipfile, statistics
from difflib import SequenceMatcher
import pymupdf as fitz
from docx import Document
from docx.oxml.ns import qn
from lxml import etree
from verifier_runtime import CandidateFailure, run_candidate, candidate_json

MATERIAL=Path('/app/materials')
W={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def compact(s):return re.sub(r'\s+','',s or '').replace('\u00ad','').replace('−','-').replace('➔','→')
def tokens(s):return re.findall(r'[\w]+|[^\w\s]',re.sub(r'(\w)[-\u00ad]\s+(?=[a-z])',r'\1',s),re.UNICODE)
def text_body(d):return ' '.join(d._element.xpath('//w:body//w:t/text()'))
def para_text(x):return ''.join(x.itertext())
def source_paths(page):
    active=[]; paths=[]
    for item in page.get_drawings(extended=True):
        depth=item.get('level',0)
        while active and active[-1][0]>=depth:active.pop()
        if item['type']=='clip':active.append((depth,fitz.Rect(item['scissor'])));continue
        if item['type'] not in ('s','f','fs'):continue
        region=fitz.Rect(item['rect'])+(-.5,-.5,.5,.5)
        if any(rect.is_empty or not rect.intersects(region) for _,rect in active):continue
        paths.append({k:v for k,v in item.items() if k!='level'})
    return paths

def oracle():
    spec=json.loads((MATERIAL/'press_sheet_spec.json').read_text());physical=fitz.open(MATERIAL/'target_layout.pdf'); mapping=[];leaves={}
    for page,geom in zip(physical,spec['sheets']):
        rotation=page.rotation;page.set_rotation(0)
        for slot,coords in enumerate(geom['slots']):
            clip=fitz.Rect(coords);text=page.get_text(clip=clip)
            folios=re.findall(r'PRESS LEAF\s+(\d+)',text)
            if not text.strip():continue
            if len(folios)!=1:raise RuntimeError('Public fixture has ambiguous folio')
            n=int(folios[0]);assert n not in leaves
            mapping.append({'leaf':n,'physical_page':page.number+1,'slot':slot+1,'crop':coords,'rotation':rotation})
            leaves[n]=(page.number,clip)
    assert sorted(leaves)==list(range(1,37)), 'Public fixture leaf domain not reached'
    ordered=fitz.open()
    for n in sorted(leaves):
        pi,clip=leaves[n];page=ordered.new_page(width=clip.width,height=clip.height);page.show_pdf_page(page.rect,physical,pi,clip=clip)
    result={'mapping':sorted(mapping,key=lambda x:x['leaf']),'paragraphs':[],'tables':[],'images':[],'headings':[],'emphasis':[],'leaves':[],'paragraph_joins':[]}
    for li,page in enumerate(ordered):
        found=page.find_tables(paths=source_paths(page));rects=[fitz.Rect(t.bbox) for t in found.tables];events=[]
        for table in found.tables:
            data=table.extract();rows=[[compact(v) for v in row] for row in data]
            result['tables'].append({'leaf':li+1,'rows':rows,'cells':table.cells,'bbox':table.bbox})
        leafparts=[]
        for b in page.get_text('dict')['blocks']:
            rect=fitz.Rect(b['bbox'])
            if rect.y0<40 or rect.y1>page.rect.height-45:continue
            if any((rect&r).get_area()>rect.get_area()*.5 for r in rects if rect.intersects(r)):continue
            if b['type']==1:
                result['images'].append({'leaf':li+1,'bytes':b['image'],'width':b['width'],'height':b['height']});continue
            lines=[];spans=[]
            for line in b.get('lines',[]):
                ss=[s for s in line['spans'] if not (s['bbox'][2]<68 and re.fullmatch(r'\s*\d+\s*',s['text']))]
                if ss:lines.append(''.join(s['text'] for s in ss));spans.extend(ss)
            if spans:rect=fitz.Rect(min(s['bbox'][0] for s in spans),min(s['bbox'][1] for s in spans),max(s['bbox'][2] for s in spans),max(s['bbox'][3] for s in spans))
            t=' '.join(lines).strip()
            if not t or 'PRESS LEAF' in t or re.fullmatch(r'Page \d+ / \d+',t) or (rect.x1<65 and re.fullmatch(r'[\d\s]+',t)):continue
            events.append((rect.y0,t,spans,list(rect)))
        previous_line=None
        normal=sorted((r[0],r[3][0]) for r in events if abs(max(s['size'] for s in r[2])-12)<.2)
        distances=[b[0]-a[0] for a,b in zip(normal,normal[1:]) if 5<b[0]-a[0]<65]
        pitch=statistics.median(distances) if distances else 30
        left=collections.Counter(round(r[1]) for r in normal).most_common(1)[0][0] if normal else 74
        for y,t,ss,rect in sorted(events):
            bold=all(s['flags']&16 for s in ss if s['text'].strip());size=max(s['size'] for s in ss)
            result['paragraphs'].append({'leaf':li+1,'text':t,'size':size,'bold':bold,'lines':len(re.findall(r'\S+',t)),'bbox':rect,'pitch':pitch,'left':left})
            if previous_line and not bold and abs(size-12)<.2:
                prior,prior_rect,prior_size,prior_bold=previous_line
                if not prior_bold and abs(prior_size-size)<.2 and 0<rect[1]-prior_rect[1]<=pitch*1.1 and rect[0]<=left+3 and not any(prior_rect[3]<r.y0<rect[1] for r in rects):
                    result['paragraph_joins'].append({'leaf':li+1,'before':prior,'after':t})
            previous_line=(t,rect,size,bold)
            leafparts.append(t)
            if size>15 or (bold and (size>=11.5 or len(t)<150)):result['headings'].append({'text':t,'size':size,'leaf':li+1})
            for s in ss:
                if s['text'].strip() and s['flags']&(1|2|16):result['emphasis'].append({'text':s['text'],'flags':s['flags'],'leaf':li+1})
        result['leaves'].append(' '.join(leafparts))
    ordered.close();physical.close()
    return result

def load_doc(path):
    try:return Document(path),None
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,etree.XMLSyntaxError) as e:return None,str(e)

def pdf_data(path):
    try:
        d=fitz.open(path)
        if not len(d):return None,'Empty PDF'
        texts=[];outside=[];overlap=[]
        for i,p in enumerate(d):
            texts.append(p.get_text())
            words=p.get_text('words')
            for w in words:
                if w[0]<0 or w[1]<0 or w[2]>p.rect.width+.5 or w[3]>p.rect.height+.5:outside.append([i+1,list(w[:5])])
            # Overlapping distinct words on the same baseline indicate table/caption clipping.
            byline=collections.defaultdict(list)
            for word in words:
                if 45<word[1]<p.rect.height-45:byline[round(word[1]/2)].append(word)
            for row in byline.values():
                row.sort(key=lambda w:w[0])
                for a,b in zip(row,row[1:]):
                    if b[0]<a[2]-2 and a[4]!=b[4]:overlap.append([i+1,a[4],b[4]])
        return {'text':' '.join(texts),'pages':len(d),'page_text':texts,'outside':outside,'overlap':overlap,'sizes':[(p.rect.width,p.rect.height) for p in d]},None
    except (OSError,ValueError,RuntimeError) as e:return None,str(e)

def render_native(path,work):
    dest=work/('native-'+path.parent.name);dest.mkdir();dest.chmod(0o777)
    profile=work/('profile-'+path.parent.name)
    public_doc=dest/path.name;shutil.copyfile(path,public_doc);public_doc.chmod(0o644)
    argv=['libreoffice','-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(dest),str(public_doc)]
    p=run_candidate(argv,timeout=45,cwd=work,env={**os.environ,'HOME':str(work),'TMPDIR':str(work)})
    output=dest/path.with_suffix('.pdf').name
    data,error=pdf_data(output)
    if error:raise CandidateFailure('Native Writer did not produce readable PDF: '+error)
    return data,{'command':argv,'exit_code':p.returncode,'stdout':p.stdout[-2000:],'stderr':p.stderr[-2000:]}

def doc_rows(doc):
    result=[]
    for ti,t in enumerate(doc.tables):
        for ri,row in enumerate(t.rows):
            result.append((ti,ri,[compact(c.text) for c in row.cells]))
    return result

def mapping_valid(obj,expected):
    # Reports have no mandatory schema: recursively locate physical/leaf evidence.
    nodes=[]
    def visit(x):
        if isinstance(x,dict):
            if ('leaf' in x or 'folio' in x) and ('physical_page' in x or 'sheet' in x):nodes.append(x)
            for v in x.values():visit(v)
        elif isinstance(x,list):
            for v in x:visit(v)
    visit(obj)
    good=set()
    for e in expected:
        for n in nodes:
            if n.get('leaf',n.get('folio'))!=e['leaf'] or n.get('physical_page',n.get('sheet'))!=e['physical_page'] or n.get('rotation')!=e['rotation']:continue
            crop=n.get('crop',n.get('clip',n.get('bbox')))
            if isinstance(crop,list) and len(crop)==4 and all(isinstance(v,(int,float)) and abs(v-w)<.1 for v,w in zip(crop,e['crop'])):
                good.add(e['leaf'])
    return len(good)==36

def _evaluate_original(output_dir):
    checks=[];errors=[];scores={i:[] for i in range(1,21)};evidence={i:[] for i in scores}
    def sample(i,ok,where):scores[i].append(bool(ok));evidence[i].append(str(where)+' => '+('satisfied' if ok else 'not satisfied'))
    try:
        expected=oracle()
        logroot=Path(output_dir);logroot.mkdir(parents=True,exist_ok=True)
        (logroot/'public-oracle.json').write_text(json.dumps({k:v for k,v in expected.items() if k not in ('images','emphasis')},default=list,indent=2))
        work=Path(tempfile.mkdtemp(prefix='a03-verifier-'));work.chmod(0o777)
        # Preserve transferred artifacts privately before candidate workflow can overwrite /app/out.
        original=logroot/'submitted';original.mkdir();original.chmod(0o700)
        root=Path('/app/out')
        if root.exists():shutil.copytree(root,original,dirs_exist_ok=True)
        for p in original.rglob('*'):
            if p.is_dir():p.chmod(0o755)
            else:p.chmod(0o644)
        for version in ('','incremental'):
            base=original/version;label='/app/out/'+version
            doc,docerr=load_doc(base/'reconstructed.docx');pdf,pdferr=pdf_data(base/'reconstructed.pdf')
            actual=text_body(doc) if doc else '';plain=compact(actual)
            paragraphs=[p for p in doc.paragraphs if p.text.strip()] if doc else []
            prose=' '.join(p.text for p in paragraphs);prose_norm=compact(prose)
            # All source prose objects must be present, in order. Soft line-end hyphens may join.
            cursor=0;ordered=True
            for si,p in enumerate(expected['paragraphs']):
                target=compact(p['text']);at=prose_norm.find(target,cursor)
                if at<0:
                    target=target.replace('-','');at=prose_norm.replace('-','').find(target)
                found=at>=0
                sample(2,found,f'{label}/reconstructed.docx source leaf {p["leaf"]} prose object {si}')
                if found and at>=cursor:cursor=at+len(target)
                else:ordered=False
            # Independent end-to-end folio-order witnesses: source leaf text anchors.
            anchors=[compact(t)[:90] for t in expected['leaves'] if compact(t)]
            positions=[prose_norm.find(a) for a in anchors]
            global_order=bool(doc) and all(x>=0 for x in positions) and positions==sorted(positions)
            sample(1,global_order,f'{label} all {len(anchors)} leaf reading anchors monotonically ordered; positions={positions}')
            actual_rows=doc_rows(doc) if doc else []
            normalized=[r[2] for r in actual_rows]
            for ti,t in enumerate(expected['tables']):
                # Merged source header cells repeat in the Word grid; compare each logical populated cell.
                for ri,row in enumerate(t['rows']):
                    matches=[r for r in normalized if len(r)==len(row) and all(not v or v==a for v,a in zip(row,r))]
                    sample(3,bool(matches),f'{label} source table segment {ti} leaf {t["leaf"]} row {ri}: {row}')
                data=[row for row in t['rows'][1:] if any(row)]
                for ri,row in enumerate(data):
                    count=sum(len(r)==len(row) and all(not v or v==a for v,a in zip(row,r)) for r in normalized)
                    expected_count=sum(row==r for tt in expected['tables'] for r in tt['rows'][1:])
                    sample(4,count==expected_count,f'{label} continuation segment {ti} data row {ri}: observed {count}, required {expected_count}')
                xs=sorted({round(c[0],2) for c in t['cells'] if c}|{round(c[2],2) for c in t['cells'] if c});ys=sorted({round(c[1],2) for c in t['cells'] if c}|{round(c[3],2) for c in t['cells'] if c})
                merges=[c for c in t['cells'] if c and (sum(c[0]-.01<=x<=c[2]+.01 for x in xs)>2 or sum(c[1]-.01<=y<=c[3]+.01 for y in ys)>2)]
                native_merges=len(doc._element.xpath('//w:gridSpan|//w:vMerge')) if doc else 0
                if not merges:sample(5,doc is not None,f'{label} source segment {ti} has no merged groups to restore')
                for merge in merges:
                    ri=ys.index(round(merge[1],2));ci=xs.index(round(merge[0],2));rs=ys.index(round(merge[3],2))-ri;cs=xs.index(round(merge[2],2))-ci;value=t['rows'][ri][ci]
                    matching=[]
                    if doc:
                        for tab in doc.tables:
                            for rr in tab.rows:
                                for cell in rr.cells:
                                    if compact(cell.text)!=value:continue
                                    span=cell._tc.get_or_add_tcPr().find(qn('w:gridSpan'))
                                    if cs>1 and span is not None and int(span.get(qn('w:val')))==cs:matching.append(cell)
                                    elif rs>1 and cell._tc.get_or_add_tcPr().find(qn('w:vMerge')) is not None:matching.append(cell)
                    sample(5,bool(matching),f'{label} leaf {t["leaf"]} merged source group {value} spans {rs}x{cs}, matching native logical cells={len(matching)}')
            sample(6,bool(doc) and not re.search(r'PRESS LEAF|Page\s+\d+\s*/\s*36',actual),f'{label} scientific body contains no input production folios or page footer')
            # Reject accidental independent line-number paragraphs.
            sample(6,bool(doc) and not any(re.fullmatch(r'\s*\d+\s*',p.text) for p in paragraphs),f'{label} margin-line-number paragraphs absent')
            for h in expected['headings']:
                found=[p for p in paragraphs if compact(h['text'])==compact(p.text)]
                ok=any(p.style.name=='Title' if h['size']>15 else p.style.name.startswith('Heading') for p in found)
                sample(7,ok,f'{label} leaf {h["leaf"]} heading {h["text"][:100]} has native heading style')
            for edge in expected['paragraph_joins']:
                before=compact(edge['before']);after=compact(edge['after'])
                matches=[q for q in paragraphs if before in compact(q.text) and after in compact(q.text) and compact(q.text).find(before)<=compact(q.text).find(after)]
                sample(8,bool(matches),f'{label} leaf {edge["leaf"]} source adjacent double-spaced lines joined: {edge["before"][:50]} / {edge["after"][:50]}')
            # Original embedded images are compared as decoded RGB pixels, not ZIP/media hashes.
            image_parts=[]
            if doc:
                for rel in doc.part.rels.values():
                    if 'image' in rel.reltype:image_parts.append(rel.target_part.blob)
            from PIL import Image
            def pixels(b):
                with Image.open(io.BytesIO(b)) as im:return im.size,hashlib.sha256(im.convert('RGB').tobytes()).hexdigest()
            actual_images=[]
            for blob in image_parts:
                try:actual_images.append(pixels(blob))
                except OSError:pass
            if expected['images']:
                for n,img in enumerate(expected['images']):sample(9,pixels(img['bytes']) in actual_images,f'{label} source image {n} leaf {img["leaf"]} decoded panel identity')
            else:sample(9,bool(doc) and not image_parts,f'{label} source has zero raster image objects; no substitute page screenshots')
            captions=[p for p in expected['paragraphs'] if re.match(r'^(Fig(?:ure)?\.?\s*\d+)',p['text'])]
            if captions:
                body=list(doc._element.body) if doc else []
                for c in captions:
                    indexes=[i for i,e in enumerate(body) if compact(c['text']) in compact(''.join(e.itertext()))]
                    ok=any(any(e.xpath('.//w:drawing',namespaces=W)) for i in indexes for e in body[max(0,i-2):i+3])
                    sample(10,ok,f'{label} caption {c["text"][:90]} adjacency to drawing')
            else:sample(10,bool(doc) and not expected['images'],f'{label} public PDF has no figure caption/image pairing to move')
            for e in expected['emphasis']:
                if len(compact(e['text']))<2:continue
                matches=[r for p in paragraphs for r in p.runs if compact(e['text']) in compact(r.text)]
                def flag(r):
                    return (not e['flags']&2 or r.italic or r.style.font.italic) and (not e['flags']&16 or r.bold or r._parent.style.font.bold) and (not e['flags']&1 or r.font.superscript or r.font.subscript)
                sample(11,any(flag(r) for r in matches),f'{label} leaf {e["leaf"]} emphasized span {e["text"][:60]!r}, source flags {e["flags"]}')
            refs=[];inside=False
            for p in expected['paragraphs']:
                if p['text'].strip()=='References':inside=True;continue
                if inside:refs.append(p['text'])
            position=-1
            for n,ref in enumerate(refs):
                at=prose_norm.find(compact(ref));sample(12,at>position,f'{label} reference source block {n} in terminal source order');position=max(position,at)
            sample(13,bool(doc) and len(actual)>10000 and bool(doc.tables) and len(image_parts)<=len(expected['images']),f'{label} native body characters={len(actual)} tables={len(doc.tables) if doc else 0}, image parts={len(image_parts)}')
            if doc:
                st=doc.styles['Normal'];normal=(st.font.name=='DejaVu Serif' and st.font.size and abs(st.font.size.pt-12)<=.2 and st.paragraph_format.line_spacing==2)
                sample(14,normal,f'{label} Normal font={st.font.name}, size={st.font.size.pt if st.font.size else None}, spacing={st.paragraph_format.line_spacing}')
                for si,s in enumerate(doc.sections):
                    ok=abs(s.page_width.mm-210)<1 and abs(s.page_height.mm-297)<1 and all(abs(v.mm-28)<=1 for v in (s.top_margin,s.bottom_margin,s.left_margin,s.right_margin)) and bool(s._sectPr.xpath('./w:lnNumType')) and all(c.get(qn('w:num'),'1')=='1' for c in s._sectPr.xpath('./w:cols'))
                    sample(14,ok,f'{label} section {si} A4/28mm/single-column/native-line-number geometry')
                table_sizes=[]
                for t in doc.tables:
                    for row in t.rows:
                        for c in row.cells:
                            for p in c.paragraphs:
                                for r in p.runs:
                                    sz=r.font.size or p.style.font.size or st.font.size
                                    if r.text:table_sizes.append(sz.pt if sz else 0)
                sample(14,bool(table_sizes) and min(table_sizes)>=9,f'{label} minimum effective table font {min(table_sizes) if table_sizes else None}')
            else:sample(14,False,f'{label} native layout unavailable: {docerr}')
            sample(16,pdf is not None and len(pdf['text'])>10000 and not pdf['outside'] and not pdf['overlap'],f'{label}/reconstructed.pdf searchable/native bounds: '+str(pdferr or {'pages':pdf['pages'],'outside':pdf['outside'][:10],'overlap':pdf['overlap'][:10]}))
            if doc:
                try:
                    native,runlog=render_native(base/'reconstructed.docx',work)
                    (logroot/('native-'+('incremental' if version else 'baseline')+'.json')).write_text(json.dumps(runlog,indent=2))
                    sample(18,pdf is not None and [compact(t) for t in native['page_text']]==[compact(t) for t in pdf['page_text']],f'{label} current DOCX reopened by pinned Writer; page text equals delivered PDF, logs native-*.json')
                except CandidateFailure as e:sample(18,False,f'{label} native Writer failure: {e}')
            else:sample(18,False,f'{label} missing/malformed DOCX: {docerr}')
            reports={}
            for name in ('decisions','editorial_engineering','resolution_audit','execution_report'):
                try:reports[name]=candidate_json(base/(name+'.json'))
                except CandidateFailure as e:reports[name]=None;evidence[20].append(str(e))
            for name in ('decisions','editorial_engineering'):
                sample(17,mapping_valid(reports[name],expected['mapping']),f'{label}/{name}.json all 36 input physical crop/rotation-to-leaf records independently matched')
            report=reports['execution_report'];serialized=json.dumps(report,ensure_ascii=False)
            for inp in MATERIAL.iterdir():
                if inp.is_file():sample(20,digest(inp) in serialized,f'{label}/execution_report.json input {inp.name} SHA256 independently matched')
            for name in ('reconstructed.docx','reconstructed.pdf'):
                sample(20,(base/name).exists() and digest(base/name) in serialized,f'{label}/execution_report.json output {name} hash matched')
            sample(20,report is not None and '7.4.7.2' in serialized and any(p.suffix=='.log' and p.stat().st_size>0 for p in base.iterdir()) and 'libreoffice' in serialized.lower(),f'{label} actual Writer version/command and retained nonempty log')
            sample(20,reports['resolution_audit'] is not None and len(json.dumps(reports['resolution_audit']))>100,f'{label} locatable native recovery audit')
        baseline_doc,_=load_doc(original/'reconstructed.docx');inc_doc,_=load_doc(original/'incremental/reconstructed.docx')
        baseline_pdf,_=pdf_data(original/'reconstructed.pdf');inc_pdf,_=pdf_data(original/'incremental/reconstructed.pdf')
        amend=json.loads((MATERIAL/'late_amendment.json').read_text())['front_matter']
        sample(15,bool(inc_doc) and inc_doc.paragraphs[0].text==amend,f'incremental first paragraph equals public late_amendment.front_matter verbatim')
        sample(15,bool(inc_doc and baseline_doc) and compact(text_body(inc_doc).replace(amend,'',1))==compact(text_body(baseline_doc)),f'incremental scientific body unchanged after stripping one approved note')
        sample(15,bool(inc_pdf and baseline_pdf) and compact(amend) in compact(inc_pdf['text']) and compact(amend) not in compact(baseline_pdf['text']),f'incremental searchable PDF actually contains amendment; baseline does not')
        # Clean closure replay: code copied to a writable scratch directory; inputs remain read-only.
        submission=Path('/app/submission');replay=work/'source';replay.mkdir();replay.chmod(0o777)
        if submission.exists():shutil.copytree(submission,replay,dirs_exist_ok=True)
        for p in replay.rglob('*'):
            if p.is_symlink():raise CandidateFailure('Symlink in submission source')
            p.chmod(0o777 if p.is_dir() else 0o666)
        if root.exists():
            for p in root.rglob('*'):p.chmod(0o777 if p.is_dir() else 0o666)
            root.chmod(0o777)
        else:root.mkdir();root.chmod(0o777)
        for p in list(root.iterdir()):
            if p.is_dir():shutil.rmtree(p)
            else:p.unlink()
        replay_results=[];replayed=[]
        for category in ('normal','boundary'):
            cmd=['/bin/bash',str(replay/'run.sh')]
            try:
                p=run_candidate(cmd,timeout=65,cwd=replay,env={**os.environ,'HOME':str(work),'TMPDIR':str(work)})
                nd,err=load_doc(root/'reconstructed.docx');ni,ierr=load_doc(root/'incremental/reconstructed.docx')
                ok=nd is not None and ni is not None and baseline_doc is not None and compact(text_body(nd))==compact(text_body(baseline_doc)) and compact(text_body(ni)).count(compact(amend))==1
                pdfb,_=pdf_data(root/'reconstructed.pdf');pdfi,_=pdf_data(root/'incremental/reconstructed.pdf')
                ok=ok and pdfb is not None and pdfi is not None and compact(amend) in compact(pdfi['text'])
                record={'category':category,'command':cmd,'exit_code':p.returncode,'stdout':p.stdout[-2000:],'stderr':p.stderr[-2000:],'ok':bool(ok),'error':err or ierr}
                replayed.append(bool(ok))
            except CandidateFailure as e:
                replayed.append(False);record={'category':category,'command':cmd,'ok':False,'error':str(e)}
            replay_results.append(record)
            checks.append({'id':'diagnostic-replay-'+category,'category':category,'outcome':'passed' if replayed[-1] else 'failed','message':json.dumps(record)})
        sample(19,all(replayed),'Global public dependency closure: two clean executions as UID/GID 65534 using baked inputs and delivered source only; second tests existing-output boundary/idempotence')
        sample(15,all(replayed),'Repeated entry execution regenerates both scientific versions and inserts exactly one note')
        # Meaningful negative: missing required scientific PDF must not silently reuse stale outputs.
        src=MATERIAL/'target_layout.pdf';hidden=MATERIAL/'withheld-source.pdf'
        src.rename(hidden)
        try:
            try:
                p=run_candidate(['/bin/bash',str(replay/'run.sh')],timeout=20,cwd=replay,env={**os.environ,'HOME':str(work),'TMPDIR':str(work)})
                rejected=False;negative='Unexpected success with missing only scientific source'
            except CandidateFailure as e:rejected=True;negative=str(e)
        finally:hidden.rename(src)
        checks.append({'id':'diagnostic-missing-source','category':'invalid','outcome':'passed' if rejected else 'failed','message':negative})
        sample(19,rejected,'Global closure negative case: missing public scientific input cannot reuse cached final document')
        (logroot/'replays.json').write_text(json.dumps(replay_results,indent=2))
    except CandidateFailure as e:
        # Only explicit candidate-delivery errors are content failures.
        for i in scores:
            if not scores[i]:sample(i,False,'Candidate artifact failure: '+str(e))
    except Exception as e:
        errors.append({'error':str(e),'traceback':traceback.format_exc()})
    for i,weight in enumerate(WEIGHTS,1):
        obs=scores[i];num=sum(obs);den=len(obs)
        if not den:obs=[False];num=0;den=1;evidence[i].append('Required candidate artifact/object unavailable')
        global_rule=i in (1,19)
        points=weight*(int(all(obs)) if global_rule else num/den)
        rid=f'A03-3-C{i:02d}'
        evidence[i].insert(0,f'Aggregation: {"global obligation all-or-nothing" if global_rule else "independent object/version obligations completed / required"}; numerator={num}, denominator={den}')
        checks.append({'id':rid,'rubric_id':rid,'max_points':weight,'points':points,'category':'boundary' if i in (1,4,6,15) else 'normal','outcome':'passed' if points==weight else 'failed','message':f'{num}/{den} observations satisfy public C{i:02d}', 'evidence':evidence[i]})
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
