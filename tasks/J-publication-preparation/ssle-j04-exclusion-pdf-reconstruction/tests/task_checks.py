"""Independent fixed-rubric evaluator; no reference implementation imports."""
import os,re,json,hashlib,tempfile,shutil,subprocess,traceback,collections,copy,unicodedata,zipfile
from pathlib import Path
import pymupdf as pdf
from docx import Document
from docx.oxml.ns import qn
from verifier_runtime import run_candidate, CandidateFailure, candidate_json

ROOT=Path('/app/out')
PUB=Path('/tests/inputs')
WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]

def canon(s):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',s).replace('\u00ad','')).replace('−','-')
def words(s):return re.findall(r'[\w]+|[^\w\s]',unicodedata.normalize('NFKC',s))
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def ptext(x):return ''.join(x.itertext())
def body(d):return '\n'.join(p.text for p in d.paragraphs)
def ct(cell):return ''.join(cell.xpath('.//w:t/text()'))
def unique_rows(t):
    rows=[]
    for row in t._tbl.findall(qn('w:tr')):
        items=[]
        for c in row.findall(qn('w:tc')):
            merge=c.find('./'+qn('w:tcPr')+'/'+qn('w:vMerge'))
            if merge is not None and merge.get(qn('w:val'))!='restart':items.append('')
            else:items.append(ct(c))
        rows.append(items)
    return rows

def paths_visible(p):
    # PDF clips may hide duplicate Form XObject content. Only actual ruled paths count.
    stack=[];visible=[]
    for item in p.get_drawings(extended=True):
        level=item.get('level',0)
        stack=[x for x in stack if x[0]<level]
        if item['type']=='clip':stack.append((level,pdf.Rect(item['scissor'])));continue
        if item['type'] not in ('s','f','fs'):continue
        r=pdf.Rect(item['rect']);r+=(-.5,-.5,.5,.5)
        if all(not clip.is_empty and r.intersects(clip) for _,clip in stack):visible.append({k:v for k,v in item.items() if k!='level'})
    return visible

def oracle():
    spec=json.loads((PUB/'press_sheet_spec.json').read_text());src=pdf.open(PUB/'target_layout.pdf');mapping={}
    for i,geom in enumerate(spec['sheets']):
        p=src[i];p.set_rotation(0)
        for box in geom['slots']:
            found=re.findall(r'PRESS LEAF\s+(\d+)',p.get_text(clip=pdf.Rect(box)))
            if not p.get_text(clip=pdf.Rect(box)).strip():continue
            if len(found)!=1:raise RuntimeError('Public fixture has ambiguous leaf marker')
            n=int(found[0])
            if n in mapping:raise RuntimeError('Public fixture duplicate leaf')
            mapping[n]={'physical_page':i+1,'crop_pt':box,'rotation':geom['rotation'],'marker':found[0]}
    if sorted(mapping)!=list(range(1,16)):raise RuntimeError('Public fixture did not reach the 15-leaf terminal boundary')
    normalized=pdf.open()
    for n,rec in sorted(mapping.items()):
        box=pdf.Rect(rec['crop_pt']);p=normalized.new_page(width=box.width,height=box.height);p.show_pdf_page(p.rect,src,rec['physical_page']-1,clip=box)
    blocks=[];tables=[];images=[];spans=[];merges=[];leaf_text={}
    for n,p in enumerate(normalized,1):
        found=p.find_tables(paths=paths_visible(p));rects=[pdf.Rect(t.bbox) for t in found.tables]
        events=[]
        for ti,t in enumerate(found.tables):
            cells=t.extract();tables.append({'leaf':n,'bbox':list(t.bbox),'cells':cells,'rects':[r.cells for r in t.rows]})
            for c in t.cells:
                if c:
                    xs=sorted(set(round(a,2) for r in t.cells if r for a in (r[0],r[2])))
                    ys=sorted(set(round(a,2) for r in t.cells if r for a in (r[1],r[3])))
                    dx=xs.index(round(c[2],2))-xs.index(round(c[0],2));dy=ys.index(round(c[3],2))-ys.index(round(c[1],2))
                    if dx>1 or dy>1:merges.append({'leaf':n,'text':p.get_text(clip=pdf.Rect(c)),'width':dx,'height':dy})
            events.append((t.bbox[1],0,'table',tables[-1]))
        for b in p.get_text('dict')['blocks']:
            r=pdf.Rect(b['bbox'])
            if r.y0<40 or r.y1>p.rect.height-45:continue
            if any((r&tr).get_area()>r.get_area()*.5 for tr in rects):continue
            if b['type']==1:
                images.append({'leaf':n,'image':b['image'],'bbox':b['bbox']});events.append((r.y0,1,'image',images[-1]));continue
            lines=[]
            for line in b.get('lines',[]):
                ss=[s for s in line['spans'] if not (s['bbox'][2]<68 and re.fullmatch(r'\s*\d+\s*',s['text']))]
                if ss:lines.append(ss)
            ss=[s for line in lines for s in line];s=' '.join(''.join(x['text'] for x in line) for line in lines)
            if not s.strip() or re.fullmatch(r'Page \d+ / \d+',s.strip()):continue
            if r.x1<65 and re.fullmatch(r'[\d\s]+',s):continue
            events.append((r.y0,2,'text',{'leaf':n,'bbox':b['bbox'],'text':s,'spans':ss}))
        local=[]
        for _,_,kind,obj in sorted(events,key=lambda x:(x[0],x[1])):
            if kind=='text':blocks.append(obj);spans.extend(obj['spans']);local.append(obj['text'])
        leaf_text[n]=' '.join(local)
    # Group the ruled continuations into the five scientific tables by repeated headers.
    groups=[]
    for t in tables:
        header=canon(' '.join(x or '' for x in t['cells'][0]))
        if groups and groups[-1]['header']==header:
            groups[-1]['segments'].append(t);groups[-1]['rows'].extend(t['cells'][1:])
        else:groups.append({'header':header,'segments':[t],'rows':copy.deepcopy(t['cells'])})
    if len(groups)!=5 or len(tables)!=8:raise RuntimeError('Public table fixtures not as intended: '+str([len(groups),len(tables)]))
    if not any('326' in (x or '') for t in tables for row in t['cells'] for x in row):raise RuntimeError('Continuation fixture missing Unemployed record')
    return {'map':mapping,'blocks':blocks,'tables':groups,'segments':tables,'images':images,'spans':spans,'merges':merges,'leaves':leaf_text}

def read_doc(path):
    if not path.exists():return None,'Absent '+str(path)
    try:return Document(path),''
    except (OSError,ValueError,KeyError,zipfile.BadZipFile) as e:
        # Opening an untrusted malformed native package is a candidate failure.
        return None,'Malformed DOCX '+str(path)+': '+str(e)

def read_pdf(path):
    try:
        d=pdf.open(path);texts=[];bad=[];small=[];overlaps=[]
        for i,p in enumerate(d):
            lines=[];boxes=[]
            for b in p.get_text('dict')['blocks']:
                if b['type']!=0:continue
                for l in b['lines']:
                    if re.fullmatch(r'Page\s+\d+\s*/\s*\d+', ' '.join(s['text'] for s in l['spans']).strip()):continue
                    for s in l['spans']:
                        x0,y0,x1,y1=s['bbox']
                        lines.append(s['text'])
                        if s['text'].strip():boxes.append((pdf.Rect(s['bbox']),s['text']))
                        if x0<0 or y0<0 or x1>p.rect.width+.5 or y1>p.rect.height+.5:bad.append([i+1,s['text'],s['bbox']])
            for j,(a,ta) in enumerate(boxes):
                for b,tb in boxes[j+1:]:
                    area=min(a.get_area(),b.get_area())
                    if area>0 and (a&b).get_area()/area>.65:overlaps.append([i+1,ta,tb,list(a),list(b)])
            texts.append(' '.join(lines))
            if abs(p.rect.width-612)>3 or abs(p.rect.height-792)>3:small.append(i+1)
        return {'texts':texts,'text':' '.join(texts),'bad':bad,'overlaps':overlaps,'wrong_size':small,'pages':len(d)},''
    except (OSError,ValueError,RuntimeError) as e:return None,'Malformed/absent PDF '+str(path)+': '+str(e)

def contains(expected,actual):return canon(expected) in canon(actual)
def observations_text(o,d,p):
    actual=body(d) if d else '';rendered=p['text'] if p else ''
    positions=[];cursor=0;flat=canon(actual)
    for b in o['blocks']:
        position=flat.find(canon(b['text']),cursor);positions.append(position)
        if position>=0:cursor=position+len(canon(b['text']))
    return [(positions[j]>=0 and contains(b['text'],rendered),f"leaf {b['leaf']} bbox {b['bbox']}: {b['text'][:80]}; native sequence position={positions[j]}") for j,b in enumerate(o['blocks'])]

def check_table(expected,t):
    # One evidence sample per source row; cell membership is tested independently
    # of harmless line wrapping. Blank merged continuations are not data cells.
    actual=unique_rows(t) if t is not None else [];samples=[]
    for ri,row in enumerate(expected['rows']):
        target=actual[ri] if ri<len(actual) else []
        source=[canon(x or '') for x in row if x]
        dest=[canon(x) for x in target if x]
        # Exact ordered cell membership, including no invented nonempty cells.
        ok=source==dest
        samples.append((ok,f'row {ri+1}: PDF cells={source}; native cells={dest}'))
    samples.append((len(actual)==len(expected['rows']),f"row count native={len(actual)}, public={len(expected['rows'])}"))
    return samples
def report_records(x):
    if isinstance(x,dict):
        yield x
        for y in x.values():yield from report_records(y)
    elif isinstance(x,list):
        for y in x:yield from report_records(y)

def writer_reopen(path):
    if not path.exists():return False,None,'Missing native artifact '+str(path)
    scratch=Path(tempfile.mkdtemp(prefix='native-verify-'));scratch.chmod(0o755)
    writable=scratch/'writer';writable.mkdir();writable.chmod(0o777)
    source=scratch/path.name;shutil.copyfile(path,source);source.chmod(0o444)
    args=['libreoffice','-env:UserInstallation='+ (writable/'profile').as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(writable),str(source)]
    try:
        p=run_candidate(args,timeout=100,env={**os.environ,'HOME':str(writable)},cwd=str(writable))
        rendered,err=read_pdf(writable/path.with_suffix('.pdf').name)
        return rendered is not None,rendered,'command='+repr(args)+' exit=0 stdout='+p.stdout[-1000:]+' stderr='+p.stderr[-500:]+' '+err
    except CandidateFailure as e:return False,None,'command='+repr(args)+' '+str(e)


def rebuilds():
    entry=Path('/app/submission/run.sh')
    if not entry.is_file():return False,False,False,['Missing /app/submission/run.sh']
    # /app/materials is read-only. The candidate owns only its copied source and
    # scratch output; no private oracle files are accessible to the child.
    source=Path('/app/submission');scratch=Path(tempfile.mkdtemp(prefix='public-rebuild-'));scratch.chmod(0o755)
    code=scratch/'submission';shutil.copytree(source,code)
    for p in [code,*code.rglob('*')]:
        if p.is_symlink():return False,False,False,['Symlink in submitted source closure']
        os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
    oldout=Path('/app/out');hold=scratch/'delivered';shutil.copytree(oldout,hold)
    def empty(directory):
        for item in directory.iterdir():
            if item.is_dir() and not item.is_symlink():shutil.rmtree(item)
            else:item.unlink()
    empty(oldout);os.chown(oldout,65534,65534);oldout.chmod(0o777)
    # Preserve the declared /app/submission absolute interface, not hidden host state.
    saved=scratch/'original-submission';shutil.copytree(source,saved);empty(source)
    shutil.copytree(code,source,dirs_exist_ok=True)
    for p in [source,*source.rglob('*')]:os.chown(p,65534,65534)
    home=scratch/'home';home.mkdir();os.chown(home,65534,65534);home.chmod(0o755)
    env={**os.environ,'HOME':str(home),'TMPDIR':'/tmp','XDG_CACHE_HOME':str(home/'cache')}
    notes=[];signatures=[];normal=False;boundary=False;invalid=False
    delivered=[]
    for folder in (hold,hold/'incremental'):
        p,err=read_pdf(folder/'reconstructed.pdf');d,de=read_doc(folder/'reconstructed.docx')
        delivered.append((p['texts'],body(d),[unique_rows(t) for t in d.tables]) if p and d else None)
    try:
        for i in range(2):
            try:
                result=run_candidate(['/bin/bash','/app/submission/run.sh'],timeout=160,cwd=str(source),env=env)
                sig=[]
                for folder in (oldout,oldout/'incremental'):
                    p,err=read_pdf(folder/'reconstructed.pdf');d,de=read_doc(folder/'reconstructed.docx')
                    if not p or not d:raise CandidateFailure(err+' '+de)
                    sig.append((p['texts'],body(d),[unique_rows(t) for t in d.tables]))
                signatures.append(sig);notes.append(f'public run {i+1}: exit=0; stdout={result.stdout[-600:]}; stderr={result.stderr[-600:]}')
            except CandidateFailure as e:notes.append(f'public run {i+1}: '+str(e));break
        normal=len(signatures)>0 and signatures[0]==delivered
        note=json.loads((PUB/'late_amendment.json').read_text())['front_matter']
        boundary=len(signatures)==2 and signatures[0]==signatures[1] and all(s[1][1].count(note)==1 and note not in s[0][1] for s in signatures)
        # Meaningful invalid fixture: the exact required PDF is absent, with all
        # other inputs intact. A no-op must not be treated as successful rebuild.
        material=Path('/app/materials/target_layout.pdf');hidden=scratch/'held-input.pdf';shutil.move(str(material),str(hidden))
        try:
            try:
                run_candidate(['/bin/bash','/app/submission/run.sh'],timeout=35,cwd=str(source),env=env)
                notes.append('missing-PDF negative: candidate returned success')
            except CandidateFailure as e:invalid=True;notes.append('missing-PDF negative: '+str(e))
        finally:shutil.move(str(hidden),str(material))
    finally:
        empty(oldout);shutil.copytree(hold,oldout,dirs_exist_ok=True);empty(source);shutil.copytree(saved,source,dirs_exist_ok=True)
    return normal,boundary,invalid,notes


def _evaluate_original(output_dir):
    checks=[];errors=[];samples={i:[] for i in range(1,21)}
    def add(i,ok,evidence):samples[i].append((bool(ok),str(evidence)))
    try:
        o=oracle();plan=json.loads((PUB/'work_order.json').read_text());note=json.loads((PUB/'late_amendment.json').read_text())['front_matter']
        versions=[]
        for folder in (ROOT,ROOT/'incremental'):
            d,de=read_doc(folder/'reconstructed.docx');p,pe=read_pdf(folder/'reconstructed.pdf');versions.append((folder,d,p))
            text=body(d) if d else '';flat=canon(text);alltext=canon(' '.join(ct(c) for c in d._element.xpath('//w:tc'))+' '+text) if d else ''
            prefix=str(folder)
            # Global scientific sequence, independently extracted from all leaves.
            anchors=[]
            for n,s in o['leaves'].items():
                probe=canon(s)[:75];anchors.append(flat.find(probe))
            add(1,all(x>=0 for x in anchors) and anchors==sorted(anchors) and len(set(anchors))==15,prefix+' logical leaves 1..15 anchor positions='+repr(anchors)+'; '+de)
            for ok,msg in observations_text(o,d,p):add(2,ok,prefix+' '+msg)
            for ti,t in enumerate(o['tables']):
                native=d.tables[ti] if d and ti<len(d.tables) else None
                for ok,msg in check_table(t,native):add(3,ok,prefix+f' table {ti+1} '+msg)
                if len(t['segments'])>1:
                    rows=unique_rows(native) if native else []
                    expected=t['rows'];add(4,len(rows)==len(expected),prefix+f' continued table {ti+1}, native/public rows={len(rows)}/{len(expected)}')
                    header=canon(' '.join(x or '' for x in expected[0]));repeated=sum(canon(' '.join(r))==header for r in rows)
                    add(4,repeated==1,prefix+f' continuation table {ti+1}: repeated-header count={repeated}, expected=1')
            if d:
                # Check every visible source span by source text and native merge extent.
                actual=[]
                for ti,t in enumerate(d.tables):
                    for c in t._tbl.xpath('.//w:tc'):
                        span=c.find('./'+qn('w:tcPr')+'/'+qn('w:gridSpan'));vm=c.find('./'+qn('w:tcPr')+'/'+qn('w:vMerge'))
                        if span is not None or (vm is not None and vm.get(qn('w:val'))=='restart'):actual.append((canon(ct(c)),int(span.get(qn('w:val'))) if span is not None else 1,vm is not None,ti+1))
                for merge in o['merges']:
                    key=canon(merge['text']);ok=any((not key or key in txt) and (width>=merge['width']) and (merge['height']==1 or vertical) for txt,width,vertical,_ in actual)
                    add(5,ok,prefix+' source merged cell '+repr(merge)+' native merges='+repr(actual))
            else:
                for merge in o['merges']:add(5,False,prefix+' absent native source merged cell '+repr(merge))
            add(6,d is not None and 'PRESSLEAF' not in flat and not re.search(r'Page\s+\d+\s*/\s*15',text),prefix+' native body has no printed folios/original pagination; scientific numerical cells separately inspected')
            for b in o['blocks']:
                ss=b['spans'];bold=all(s['flags']&16 for s in ss if s['text'].strip());size=max(s['size'] for s in ss)
                if bold and (size>=11.5 or len(b['text'])<150):
                    match=next((q for q in d.paragraphs if contains(b['text'],q.text)),None) if d else None
                    expected='Title' if size>15 else 'Heading 1' if size>=13 else 'Heading 2' if size>=11.5 else 'Heading 3'
                    add(7,match is not None and match.style.name==expected,prefix+' source leaf '+str(b['leaf'])+' heading '+b['text']+' expected='+expected+' actual='+(match.style.name if match else 'missing'))
            # Paragraphs that cross a source page and numbered reference boundaries.
            before=None;inrefs=False
            for b in o['blocks']:
                s=b['text'].strip()
                if s=='References':inrefs=True;before=None;continue
                if before is not None:
                    prev=before['text'].strip()
                    continuation=(inrefs and not re.match(r'^\d+\.\s',s)) or (not inrefs and prev and prev[-1] not in '.!?:;' and s and s[0].islower() and before['leaf']!=b['leaf'])
                    if continuation:add(8,any(contains(prev[-65:],q.text) and contains(s[:65],q.text) for q in d.paragraphs) if d else False,prefix+f" paragraph continuation leaf {before['leaf']}->{b['leaf']}: {prev[-65:]} | {s[:65]}")
                before=b
            add(8,d is not None and sum(len(q.text)>150 for q in d.paragraphs)>25,prefix+' native long body paragraphs (not one paragraph per PDF line)='+str(sum(len(q.text)>150 for q in d.paragraphs) if d else 0))
            media=[]
            if d:
                for rel in d.part.rels.values():
                    if rel.reltype.endswith('/image'):media.append(rel.target_part.blob)
            if not o['images']:
                add(9,d is not None and not media,prefix+' public PDF body contains zero image panels; native embedded images='+str(len(media)))
                add(10,d is not None and not any(re.match(r'^Fig(?:ure)?\s+\d+',q.text) for q in d.paragraphs),prefix+' no source scientific figures/captions; no invented caption objects')
            else:
                from PIL import Image
                import io
                for image in o['images']:
                    raw=Image.open(io.BytesIO(image['image'])).convert('RGB');signature=(raw.size,hashlib.sha256(raw.tobytes()).hexdigest())
                    matches=[]
                    for blob in media:
                        im=Image.open(io.BytesIO(blob)).convert('RGB');matches.append((im.size,hashlib.sha256(im.tobytes()).hexdigest()))
                    add(9,signature in matches,prefix+' source image leaf '+str(image['leaf'])+' pixel identity '+repr(signature))
                    captions=[b for b in o['blocks'] if b['leaf']==image['leaf'] and re.match(r'^Fig',b['text'])]
                    for c in captions:add(10,d is not None and any(contains(c['text'],q.text) and bool(q._p.getprevious() is not None and q._p.getprevious().xpath('.//w:drawing')) for q in d.paragraphs),prefix+' image caption leaf '+str(c['leaf'])+' '+c['text'])
            # Exact semantic span samples, not a count of arbitrary bold/italic runs.
            for prop,mask in [('bold',16),('italic',2),('superscript',1)]:
                seen=set()
                for s in o['spans']:
                    key=canon(s['text'])
                    if not s['flags']&mask or not key or key in seen:continue
                    seen.add(key)
                    matches=[]
                    if d:
                        for q in d.paragraphs:
                            for r in q.runs:
                                setting=r.font.superscript if prop=='superscript' else getattr(r,prop)
                                if setting:matches.append(r.text)
                    add(11,any(key in canon(x) for x in matches),prefix+' PDF '+prop+' semantic span='+repr(s['text']))
            refs=[];active=False
            for b in o['blocks']:
                if b['text'].strip()=='References':active=True;continue
                if active:
                    s=b['text'].strip()
                    if re.match(r'^\d+\.\s',s):refs.append(s)
                    elif refs:refs[-1]+=' '+s
            native_refs=[];active=False
            if d:
                for q in d.paragraphs:
                    if q.text.strip()=='References':active=True;continue
                    if active and q.text.strip():native_refs.append(q.text)
            for i,s in enumerate(refs):add(12,i<len(native_refs) and canon(s)==canon(native_refs[i]),prefix+f' reference {i+1}: '+s[:100])
            add(12,len(native_refs)==len(refs),prefix+' complete reference paragraphs native/public='+str((len(native_refs),len(refs))))
            add(13,d is not None and len(d.tables)==5 and len(flat)>30000 and not media,prefix+' editable body chars='+str(len(flat))+' native tables='+str(len(d.tables) if d else 0)+'; no whole-page/table images')
            if d:
                st=d.styles['Normal'];add(14,st.font.name=='DejaVu Sans' and st.font.size is not None and abs(st.font.size.pt-10.5)<=.2,prefix+' Normal font='+str(st.font.name)+' size='+str(st.font.size.pt if st.font.size else None))
                add(14,st.paragraph_format.line_spacing is not None and abs(st.paragraph_format.line_spacing-1.2)<.01,prefix+' body line spacing='+str(st.paragraph_format.line_spacing))
                for i,sec in enumerate(d.sections):
                    add(14,abs(sec.page_width.cm-21.59)<.1 and abs(sec.page_height.cm-27.94)<.1 and all(abs(v.mm-22)<=1 for v in [sec.left_margin,sec.right_margin,sec.top_margin,sec.bottom_margin]) and not sec._sectPr.xpath('./w:lnNumType') and all(int(c.get(qn('w:num'),'1'))==1 for c in sec._sectPr.xpath('./w:cols')),prefix+f' section {i+1} page/margins/single-column='+repr([sec.page_width.cm,sec.page_height.cm,sec.left_margin.mm,sec.top_margin.mm]))
                table_fonts=[]
                for t in d.tables:
                    for row in t.rows:
                        for cell in row.cells:
                            for q in cell.paragraphs:
                                for r in q.runs:
                                    size=r.font.size or q.style.font.size
                                    if r.text.strip():table_fonts.append(size.pt if size else 0)
                add(14,bool(table_fonts) and min(table_fonts)>=9,prefix+' minimum native table font='+str(min(table_fonts) if table_fonts else None))
            else:add(14,False,de)
            reopened,rp,log=writer_reopen(folder/'reconstructed.docx')
            add(16,reopened and p is not None and not p['bad'] and not rp['bad'] and not p['overlaps'] and not rp['overlaps'] and len(canon(p['text']))>30000,prefix+' searchable/native rerender geometry; '+log+' delivered out-of-bounds='+repr(p['bad'][:8] if p else pe)+' severe overlapping spans='+repr(p['overlaps'][:8] if p else []))
            # Independent page text equality verifies actual production association,
            # while allowing metadata, antialiasing and legal pagination changes.
            add(18,reopened and p is not None and canon(rp['text'])==canon(p['text']),prefix+' current Writer export text equality; '+log)
            for name in ('decisions.json','editorial_engineering.json','resolution_audit.json','execution_report.json'):
                try:report=candidate_json(folder/name)
                except CandidateFailure as e:
                    add(17 if name in ('decisions.json','editorial_engineering.json') else 20,False,str(e));continue
                if name in ('decisions.json','editorial_engineering.json'):
                    records=list(report_records(report));good=0
                    for n,expected in o['map'].items():
                        for rec in records:
                            vals=list(rec.values());encoded=json.dumps(rec)
                            if n in vals and expected['physical_page'] in vals and expected['crop_pt'] in vals and expected['marker'] in encoded:
                                good+=1;break
                    add(17,good==15,prefix+'/'+name+' independently matched physical-page/crop/visible-marker records='+str(good)+'/15')
                if name=='resolution_audit.json':
                    add(20,isinstance(report,dict) and bool(report) and 'unresolved' in json.dumps(report),prefix+'/'+name+' parseable object with scientific audit and unresolved status')
                if name=='execution_report.json':
                    encoded=json.dumps(report);hashes=[digest(p) for p in PUB.iterdir() if p.is_file()]
                    add(20,all(h in encoded for h in hashes),prefix+'/'+name+' all six actual public input SHA-256 values recorded')
                    add(20,all(digest(folder/x) in encoded for x in ('reconstructed.docx','reconstructed.pdf') if (folder/x).exists()) and d is not None and p is not None,prefix+'/'+name+' output native/PDF hashes match transferred bytes')
                    records=list(report_records(report));logs=[]
                    for v in report.values():
                        if isinstance(v,str) and ('log' in v.lower()):
                            lp=folder/v
                            if lp.is_file():logs.append(lp)
                    if not logs:
                        logs=[x for x in folder.glob('*log*') if x.is_file() and x.name in encoded]
                    add(20,bool(logs) and 'libreoffice' in encoded.lower() and any('convert' in x.read_text(errors='replace').lower() for x in logs),prefix+'/'+name+' saved actual native render command/log files='+repr([str(x) for x in logs]))
        base=versions[0];inc=versions[1]
        bd,bp=base[1:];idoc,ip=inc[1:]
        add(15,bd is not None and idoc is not None and body(idoc).count(note)==1 and note not in body(bd),'/app/out/incremental front-matter note occurs exactly once; baseline zero')
        add(15,bd is not None and idoc is not None and canon(body(idoc).replace(note,''))==canon(body(bd)) and [unique_rows(t) for t in bd.tables]==[unique_rows(t) for t in idoc.tables],'/app/out variants: unchanged scientific paragraphs/cells, no extra editorial table')
        add(15,bp is not None and ip is not None and contains(note,ip['text']) and not contains(note,bp['text']),'/app/out/incremental/reconstructed.pdf actually contains added note; baseline does not')
        normal,boundary,invalid,notes=rebuilds()
        add(19,normal and boundary,'global public source dependency closure, clean rebuild and identical repeated-run content; '+' | '.join(notes))
        add(15,boundary,'second entry-point run reaches terminal 15-leaf/one-note boundary without accumulated insertions; '+' | '.join(notes))
        # Required execution categories are unscored evidence, not rubric IDs.
        for ident,cat,ok in [('public-entry-normal','normal',normal),('repeat-terminal-boundary','boundary',boundary),('missing-pdf-negative','invalid',invalid)]:
            checks.append({'id':ident,'category':cat,'outcome':'passed' if ok else 'failed','message':'Executed public no-argument entry point; '+' | '.join(notes)})
    except Exception:
        errors.append({'error':'Verifier setup/parser/checker defect:\n'+traceback.format_exc()})
    for i,weight in enumerate(WEIGHTS,1):
        evidence=samples[i] or [(False,'Required observation unavailable; artifact missing or evaluation incomplete')]
        count=sum(ok for ok,_ in evidence);total=len(evidence)
        global_check=i in (1,18,19)
        fraction=float(count==total) if global_check else count/total
        points=weight*fraction;ident=f'A03-2-C{i:02d}'
        checks.append({'id':ident,'rubric_id':ident,'max_points':weight,'points':points,'category':'boundary' if i in (4,15) else 'normal','outcome':'passed' if points==weight else 'failed','message':f'{count}/{total} applicable observations; '+('global all-or-none' if global_check else 'independent-object fraction'),'evidence':[f'Aggregation: {count}/{total}; '+('global obligation' if global_check else 'equal applicable objects, fixed full denominator')]+[('PASS ' if ok else 'FAIL ')+msg for ok,msg in evidence]})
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
