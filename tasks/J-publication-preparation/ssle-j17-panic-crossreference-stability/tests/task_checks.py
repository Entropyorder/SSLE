"""Independent fixed twenty-criterion assessment of public native documents."""
from pathlib import Path
from collections import Counter
import copy, hashlib, json, math, os, re, shutil, subprocess, tempfile, traceback, zipfile
from lxml import etree as ET
import fitz
from verifier_runtime import CandidateFailure, candidate_json, run_candidate

W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS={'w':W,'m':'http://schemas.openxmlformats.org/officeDocument/2006/math','a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
VARIANTS=['baseline','incremental','reordered']

def xp(node,s):return node.xpath(s,namespaces=NS)
def attr(n,k,default=''):return n.get('{'+W+'}'+k,default)
def txt(n):return ''.join(xp(n,'.//w:t/text()'))
def norm(s):return re.sub(r'\s+',' ',s).strip()
def compact(s):return re.sub(r'\s+','',s)
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def paragraphs(root):return xp(root,'./w:body/w:p')
def style(p):
    a=xp(p,'./w:pPr/w:pStyle/@w:val');return a[0] if a else 'Normal'

def fields(root):
    """Read simple and complex Word fields, retaining the host nodes."""
    ans=[];stack=[]
    for n in root.iter():
        local=ET.QName(n).localname
        if n.tag=='{'+W+'}fldSimple':
            ans.append({'code':attr(n,'instr').strip(),'value':txt(n),'node':n})
        elif n.tag=='{'+W+'}fldChar':
            typ=attr(n,'fldCharType')
            if typ=='begin':stack.append({'code':'','value':'','node':n,'result':False})
            elif typ=='separate' and stack:stack[-1]['result']=True
            elif typ=='end' and stack:ans.append(stack.pop())
        elif local=='instrText' and stack:stack[-1]['code']+=n.text or ''
        elif n.tag=='{'+W+'}t' and stack and stack[-1]['result']:stack[-1]['value']+=n.text or ''
    for f in ans:
        f['tokens']=f['code'].strip().split();f['kind']=f['tokens'][0].upper() if f['tokens'] else ''
    return ans

def ancestor(n,tag):
    while n is not None and n.tag!='{'+W+'}'+tag:n=n.getparent()
    return n

class Native:
    def __init__(self,path):
        self.path=Path(path)
        try:
            with zipfile.ZipFile(path) as z:
                self.root=ET.fromstring(z.read('word/document.xml'))
                self.styles=ET.fromstring(z.read('word/styles.xml'))
                self.foot=ET.fromstring(z.read('word/footnotes.xml')) if 'word/footnotes.xml' in z.namelist() else None
                self.rels=ET.fromstring(z.read('word/_rels/document.xml.rels'))
                self.media=Counter(hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if n.startswith('word/media/'))
        except (OSError,zipfile.BadZipFile,KeyError,ET.XMLSyntaxError) as e:
            raise CandidateFailure(str(path)+': '+str(e)) from e
        self.ps=paragraphs(self.root);self.fs=fields(self.root);self.nodes=list(self.root.iter());self.pos={n:i for i,n in enumerate(self.nodes)}
        self.starts={};self.ends={}
        for n in xp(self.root,'//w:bookmarkStart'):self.starts.setdefault(attr(n,'name'),[]).append(n)
        for n in xp(self.root,'//w:bookmarkEnd'):self.ends.setdefault(attr(n,'id'),[]).append(n)
        self.tables=xp(self.root,'./w:body/w:tbl')
    def interval(self,name):
        starts=self.starts.get(name,[])
        if len(starts)!=1:return None
        s=starts[0];ends=self.ends.get(attr(s,'id'),[])
        if len(ends)!=1 or self.pos[s]>=self.pos[ends[0]]:return None
        return self.nodes[self.pos[s]+1:self.pos[ends[0]]]
    def pfields(self,p,kind=None):
        return [f for f in self.fs if ancestor(f['node'],'p') is p and (kind is None or f['kind']==kind)]
    def footnotes(self):
        return {} if self.foot is None else {attr(x,'id'):x for x in xp(self.foot,'./w:footnote') if attr(x,'type')==''}


def table_signature(t):
    return [(tuple((txt(c),tuple(xp(c,'./w:tcPr/w:gridSpan/@w:val')),tuple(xp(c,'./w:tcPr/w:vMerge/@w:val'))) for c in xp(row,'./w:tc'))) for row in xp(t,'./w:tr')]

def source_data():
    base=Path('/app/materials');plan=json.loads((base/'work_order.json').read_text());src=Native(base/'manual_notes.docx')
    objects=[]
    for r in plan['crossrefs']:
        caps=[p for p in src.ps if txt(p).startswith(r['label']+'.')]
        if len(caps)!=1:raise RuntimeError('Public fixture missing caption '+r['label'])
        cap=caps[0];t=cap.getnext()
        if t is None or t.tag!='{'+W+'}tbl':raise RuntimeError('Public fixture table not adjacent')
        notes=[];n=t.getnext()
        while n is not None and n.tag=='{'+W+'}p' and style(n)=='TableNote':notes.append(txt(n));n=n.getnext()
        objects.append({'label':r['label'],'caption_tail':txt(cap)[len(r['label']):], 'table':table_signature(t),'notes':notes,'cap':cap})
    for note in plan['notes']:
        hits=[p for p in src.ps if note['manual_marker'] in txt(p)]
        if len(hits)!=1 or not txt(hits[0]).startswith(note['anchor_prefix']):raise RuntimeError('Note fixture not reached '+note['id'])
    if len(objects)!=6 or len(src.tables)!=6:raise RuntimeError('Unexpected public table domain')
    return plan,src,objects


def locate(doc,obj):
    matches=[p for p in doc.ps if txt(p).startswith('Table ') and txt(p).endswith(obj['caption_tail'])]
    return matches[0] if len(matches)==1 else None

def expected_numbers(variant,objects):
    order=list(range(len(objects)))
    if variant=='reordered':order=[order[-1]]+order[:-1]
    offset=0 if variant=='baseline' else 1
    return {objects[idx]['label']:i+1+offset for i,idx in enumerate(order)}

def canonical(s,plan):
    for n in plan['notes']:s=s.replace(n['manual_marker'],'')
    for r in plan['crossrefs']:s=s.replace(r['marker'],'TABLE')
    s=re.sub(r'\bTable\s+(?:A\d+|\d+)\b','TABLE',s)
    return norm(s)

def science(doc,plan):
    remove={'Editorial endnotes'}|{n['endnote_text'] for n in plan['notes']}
    amendment=json.loads(Path('/app/materials/late_amendment.json').read_text())['front_matter']
    return Counter(canonical(txt(p),plan) for p in doc.ps if txt(p).strip() and txt(p) not in remove and txt(p)!=amendment and not txt(p).startswith('Editorial navigation: see note ') and not (style(p)=='Caption' and 'Editorial' in txt(p)))


def note_host(doc,n,plan):
    srcprefix=canonical(n['anchor_prefix'],plan)
    return next((p for p in doc.ps if canonical(txt(p),plan).startswith(srcprefix)),None)

def note_bindings(doc,plan):
    result=[];refs=xp(doc.root,'//w:footnoteReference')
    for n in plan['notes']:
        host=note_host(doc,n,plan);marks=[] if host is None else xp(host,'.//w:footnoteReference')
        mark=marks[0] if len(marks)==1 else None
        nav=None if host is None else host.getnext()
        nf=[] if nav is None else doc.pfields(nav,'NOTEREF')
        names=[name for name in doc.starts if mark is not None and mark in (doc.interval(name) or [])]
        result.append((n,host,mark,nav,nf,names))
    return result,refs


def ref_results(doc,objects,numbers):
    """Every table REF must target its exact scientific object label bookmark."""
    values=[];bindings={}
    for obj in objects:
        cap=locate(doc,obj)
        names=[name for name in doc.starts if cap is not None and any(ancestor(x,'p') is cap for x in (doc.interval(name) or [])) and any(x.tag=='{'+W+'}fldSimple' and 'SEQ' in attr(x,'instr').upper() for x in (doc.interval(name) or []))]
        # complex SEQ may be enclosed at begin fldChar rather than fldSimple
        if not names and cap is not None:
            names=[name for name in doc.starts if any(f['node'] in (doc.interval(name) or []) for f in doc.pfields(cap,'SEQ'))]
        for name in names:bindings[name]=obj['label']
    for f in doc.fs:
        if f['kind']!='REF':continue
        target=f['tokens'][1] if len(f['tokens'])>1 else ''
        if target not in bindings:
            values.append((False,'REF target does not enclose a scientific SEQ: '+f['code']));continue
        label=bindings[target];v=norm(f['value']);expected=str(numbers[label])
        values.append((v in [expected,'Table '+expected],f['code']+' cached='+v+' expected '+label+' -> '+expected))
    # Ensure each fixture pointer is live and targets the original object, not merely some table.
    for i,obj in enumerate(objects):
        # Public six pointer hosts occur in source material, uniquely identified by preceding prose.
        marker='[CROSSREF-'+str(i+1)+']'
        with zipfile.ZipFile('/app/materials/manual_notes.docx') as z:source=ET.fromstring(z.read('word/document.xml'))
        hosts=[p for p in paragraphs(source) if marker in txt(p)]
        if len(hosts)!=1:raise RuntimeError('Pointer fixture missing '+marker)
        prefix=canonical(txt(hosts[0]).split('Editorial layout pointer:')[0], {'notes':json.loads(Path('/app/materials/work_order.json').read_text())['notes'],'crossrefs':[]})[:70]
        candidates=[p for p in doc.ps if canonical(txt(p),{'notes':[],'crossrefs':[]}).startswith(prefix)]
        relevant=[] if len(candidates)!=1 else doc.pfields(candidates[0],'REF')
        ok=any(len(f['tokens'])>1 and bindings.get(f['tokens'][1])==obj['label'] and norm(f['value']) in [str(numbers[obj['label']]),'Table '+str(numbers[obj['label']])] for f in relevant)
        values.append((ok,'source pointer '+marker+' -> '+obj['label']))
    return values,bindings


def load_pdf(path):
    try:
        pdf=fitz.open(path)
        if not len(pdf):raise CandidateFailure('Empty PDF '+str(path))
        return pdf
    except (OSError,RuntimeError,ValueError) as e:raise CandidateFailure(str(path)+': '+str(e)) from e

def pdftext(pdf):return norm(' '.join(p.get_text() for p in pdf))
def pdfcompact(pdf):return compact(' '.join(p.get_text() for p in pdf)).replace('\u00ad','')

def body_pdf_text(pdf):
    # Paragraphs may span pages. Marginal line numbers, footer/page fields,
    # superscript note marks and 9 pt footnote bodies are not body prose.
    pieces=[]
    for page in pdf:
        for block in page.get_text('dict')['blocks']:
            for line in block.get('lines',[]):
                for span in line['spans']:
                    x0,y0,x1,y1=span['bbox']
                    if x0>=68 and y0>=60 and y1<=page.rect.height-60 and span['size']>=9.8:
                        pieces.append(span['text'])
    return compact(' '.join(pieces)).replace('\u00ad','')

def rerender(path,scratch,tag):
    folder=scratch/tag;folder.mkdir(mode=0o777);folder.chmod(0o777)
    source=folder/'linked.docx';shutil.copyfile(path,source);source.chmod(0o444)
    profile=folder/'profile';out=folder/'rendered';out.mkdir(mode=0o777);out.chmod(0o777)
    cmd=['libreoffice','-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(out),str(source)]
    res=run_candidate(cmd,timeout=60,cwd=str(folder),env={**os.environ,'HOME':str(folder)})
    target=out/'linked.pdf'
    if not target.exists():raise CandidateFailure('Writer produced no PDF; '+res.stdout[-1000:]+res.stderr[-1000:])
    return load_pdf(target),{'command':cmd,'exit':res.returncode,'stdout':res.stdout[-1500:],'stderr':res.stderr[-1500:]}


def report_records(value):
    if isinstance(value,dict):
        yield value
        for v in value.values():yield from report_records(v)
    elif isinstance(value,list):
        for v in value:yield from report_records(v)

def map_evidence(data,objects):
    alltext=json.dumps(data,ensure_ascii=False)
    results=[]
    for variant in VARIANTS:
        expected=expected_numbers(variant,objects)
        # Schema-independent search for records carrying original identity and current number.
        scopes=[v for rec in report_records(data) for k,v in rec.items() if k==variant]
        scopes += [rec for rec in report_records(data) if variant in [str(v) for v in rec.values() if isinstance(v,str)]]
        for label,number in expected.items():
            ok=any(label in [str(v) for v in rec.values() if isinstance(v,str)] and any(type(v) is int and v==number or isinstance(v,str) and v in [str(number),'Table '+str(number)] for v in rec.values()) for scope in scopes for rec in report_records(scope))
            results.append((ok,variant+' original '+label+' -> '+str(number)))
    return results


def _evaluate_original(output_dir):
    checks=[];errors=[];samples={i:[] for i in range(1,21)}
    def record(i,ok,msg):samples[i].append((bool(ok),str(msg)))
    plan,src,objects=source_data()
    out=Path('/app/out');docs={};pdfs={};bindings={}
    scratch=Path(tempfile.mkdtemp(prefix='independent-writer-'));scratch.chmod(0o755)
    try:
        for variant in VARIANTS:
            folder=out if variant=='baseline' else out/variant
            try:docs[variant]=Native(folder/'linked.docx')
            except CandidateFailure as e:
                for i in [1,2,3,4 if variant=='incremental' else 5 if variant=='reordered' else 8,6,7,9,10,11,12,15,16,18]:record(i,False,str(e))
            try:pdfs[variant]=load_pdf(folder/'linked.pdf')
            except CandidateFailure as e:
                for i in [13,14,15,16]:record(i,False,str(e))
        for variant,doc in docs.items():
            numbers=expected_numbers(variant,objects);notes,allmarks=note_bindings(doc,plan);foot=doc.footnotes()
            record(1,len(allmarks)==5 and len(foot)==5,variant+' word/footnotes.xml count='+str(len(foot))+' reference marks='+str(len(allmarks)))
            relationships=[n for n in doc.rels if n.get('Type','').endswith('/footnotes')]
            record(1,len(relationships)==1,variant+' OPC footnotes relationship='+str(len(relationships)))
            for n,host,mark,nav,nf,names in notes:
                ident=attr(mark,'id') if mark is not None else ''
                record(1,ident in foot and mark is not None and not attr(mark,'customMarkFollows'),variant+' note '+n['id']+' host and native automatic reference id='+ident)
                if variant=='baseline':record(8,ident in foot and norm(txt(foot[ident]))==norm(n['text']),variant+' footnote '+n['id']+' text='+ (txt(foot[ident]) if ident in foot else '<missing>'))
                adjacent=nav is not None and txt(nav).startswith('Editorial navigation: see note ') and len(nf)==1 and txt(nav)=='Editorial navigation: see note '+nf[0]['value']
                target=nf[0]['tokens'][1] if len(nf)==1 and len(nf[0]['tokens'])>1 else ''
                record(3,adjacent and target in names,variant+' NOTEREF '+n['id']+' target='+target+' enclosing bookmarks='+str(names))
                current=allmarks.index(mark)+1 if mark is not None else -1
                record(11,len(nf)==1 and '\\h' in nf[0]['tokens'] and norm(nf[0]['value'])==str(current),variant+' NOTEREF '+n['id']+' cache='+str([f['value'] for f in nf])+' expected='+str(current))
                original=next(p for p in src.ps if n['manual_marker'] in txt(p))
                math_expected=[ET.tostring(x,method='c14n') for x in xp(original,'.//m:oMath')]
                math_actual=[] if host is None else [ET.tostring(x,method='c14n') for x in xp(host,'.//m:oMath')]
                # Compare semantic math tree, ignoring namespace serialization differences.
                math_ok=host is not None and [compact(''.join(x.itertext())) for x in xp(host,'.//m:oMath')]==[compact(''.join(x.itertext())) for x in xp(original,'.//m:oMath')]
                sem=lambda p: [(ET.QName(x).localname,tuple(sorted(x.attrib.items()))) for x in xp(p,'.//w:rPr/*') if ET.QName(x).localname in ['b','i','u','strike','smallCaps','caps']]
                original_sem=Counter(sem(original));actual_sem=Counter(sem(host)) if host is not None else Counter()
                record(7,adjacent and target in names and math_ok and all(actual_sem[k]>=v for k,v in original_sem.items()),variant+' host '+n['id']+' inline math, emphasis and live navigation retained')
            # Global bijection: no reused names/IDs, no dangling or incorrectly enclosed note target.
            note_targets=[f['tokens'][1] for f in doc.fs if f['kind']=='NOTEREF' and len(f['tokens'])>1]
            starts=xp(doc.root,'//w:bookmarkStart');endnodes=xp(doc.root,'//w:bookmarkEnd')
            global_ok=len(note_targets)==5 and len(set(note_targets))==5 and len({attr(x,'id') for x in starts})==len(starts) and len({attr(x,'name') for x in starts})==len(starts)
            global_ok=global_ok and all(len(doc.starts.get(t,[]))==1 and len([x for x in (doc.interval(t) or []) if x.tag=='{'+W+'}footnoteReference'])==1 for t in note_targets)
            global_ok=global_ok and all(len(doc.ends.get(attr(x,'id'),[]))==1 for x in starts)
            record(12,global_ok,variant+' global unique bookmark/NOTEREF matching; targets='+str(note_targets))
            for obj in objects:
                cap=locate(doc,obj);seq=[] if cap is None else doc.pfields(cap,'SEQ');expected=numbers[obj['label']]
                record(2,len(seq)==1 and len(seq[0]['tokens'])>=2 and seq[0]['tokens'][1]=='Table' and norm(seq[0]['value'])==str(expected),variant+' '+obj['label']+' caption SEQ expected '+str(expected)+' observed '+str([(f['code'],f['value']) for f in seq]))
                if variant=='reordered':
                    table=None if cap is None else cap.getnext();ok=table is not None and table.tag=='{'+W+'}tbl' and table_signature(table)==obj['table'];after=[];n=None if table is None else table.getnext()
                    while n is not None and n.tag=='{'+W+'}p' and style(n)=='TableNote':after.append(txt(n));n=n.getnext()
                    record(6,ok and after==obj['notes'],variant+' '+obj['label']+' rows/cells/merges and attached caption/notes')
                if cap is not None:
                    table=cap.getnext();valid=table is not None and table.tag=='{'+W+'}tbl' and table_signature(table)==obj['table']
                    repeat=valid and bool(xp(table,'./w:tr[1]/w:trPr/w:tblHeader'))
                    record(15,valid and repeat,variant+' '+obj['label']+' data and repeating native header')
            refs,bindings[variant]=ref_results(doc,objects,numbers)
            for ok,msg in refs:record(3,ok,variant+' '+msg)
            if variant in ['incremental','reordered']:
                criterion=4 if variant=='incremental' else 5
                caps=[locate(doc,obj) for obj in objects];order=sorted([obj for obj,cap in zip(objects,caps) if cap is not None],key=lambda obj:doc.pos[locate(doc,obj)])
                expected_order=objects if variant=='incremental' else [objects[-1]]+objects[:-1]
                record(criterion,[x['label'] for x in order]==[x['label'] for x in expected_order],variant+' scientific physical order '+str([x['label'] for x in order]))
                for obj in objects:
                    cap=locate(doc,obj);seq=[] if cap is None else doc.pfields(cap,'SEQ')
                    record(criterion,len(seq)==1 and norm(seq[0]['value'])==str(numbers[obj['label']]),variant+' '+obj['label']+' current numbering '+str(numbers[obj['label']]))
                for ok,msg in refs:record(criterion,ok,variant+' '+msg)
                editorial=[t for t in doc.tables if all(table_signature(t)!=x['table'] for x in objects)]
                record(criterion,len(editorial)==1 and all(doc.pos[t]<doc.pos[locate(doc,x)] for t in editorial for x in objects if locate(doc,x) is not None),variant+' one editorial table before scientific tables')
            joined=' '.join(txt(p) for p in doc.ps)
            record(9,not re.search(r'\[(?:NOTE|CROSSREF)-\d+\]',joined) and 'Editorial endnotes' not in joined and not any(n['endnote_text'] in joined for n in plan['notes']),variant+' no legacy markers or duplicated endnotes')
            # Compare all original citation token occurrences, independently from editorial markers.
            citations=lambda d:Counter(re.findall(r'\[(?:\d+[–,\s-]*)+\]', ' '.join(txt(p) for p in d.ps)))
            record(9,citations(doc)==citations(src),variant+' scientific in-text citation multiset retained')
            record(10,science(doc,plan)==science(src,plan),variant+' scientific paragraph multiset source comparison; missing='+str(list((science(src,plan)-science(doc,plan)).elements())[:2])[:1000])
            record(10,doc.media==src.media,variant+' embedded image identity multiset')
            record(10,Counter(compact(''.join(n.itertext())) for n in xp(doc.root,'//m:oMath'))==Counter(compact(''.join(n.itertext())) for n in xp(src.root,'//m:oMath')),variant+' math token multiset')
            for obj in objects:
                cap=locate(doc,obj);t=None if cap is None else cap.getnext();record(10,t is not None and t.tag=='{'+W+'}tbl' and table_signature(t)==obj['table'],variant+' scientific table '+obj['label']+' source comparison')
            # Native profile, checked with public unit tolerances (twips and half points).
            for sec in xp(doc.root,'//w:sectPr'):
                sizes=xp(sec,'./w:pgSz');margins=xp(sec,'./w:pgMar');ok=len(sizes)==len(margins)==1
                if ok:
                    ok=abs(int(attr(sizes[0],'w','0'))/567-21)<=.1 and abs(int(attr(sizes[0],'h','0'))/567-29.7)<=.1
                    ok=ok and all(abs(int(attr(margins[0],k,'0'))/56.7-25)<=1 for k in ['top','bottom','left','right'])
                record(16,ok and bool(xp(sec,'./w:lnNumType')),variant+' section A4 / 25 mm margins / line numbers')
            normal=xp(doc.styles,'//w:style[@w:styleId="Normal"]');ok=len(normal)==1
            if ok:
                sizes=xp(normal[0],'./w:rPr/w:sz/@w:val');fonts=xp(normal[0],'./w:rPr/w:rFonts/@w:ascii');spacing=xp(normal[0],'./w:pPr/w:spacing/@w:line');ok=sizes and abs(int(sizes[0])/2-11)<=.2 and fonts==['DejaVu Serif'] and spacing==['480']
            record(16,ok,variant+' Normal body DejaVu Serif 11 pt / double spacing')
            for t in doc.tables:
                sizes=xp(t,'.//w:rPr/w:sz/@w:val');record(16,all(float(x)/2>=9 for x in sizes),variant+' table direct font sizes >=9 pt')
            record(18,bool(doc.tables) and len(allmarks)==5,variant+' editable native objects; no private page count/hash/script-internal rule')
        # Actual Writer reopen and searchable PDF/geometry checks, separate from XML caches.
        for variant,pdf in pdfs.items():
            folder=out if variant=='baseline' else out/variant
            if variant not in docs:
                record(13,False,variant+' DOCX absent; cannot validate provenance');continue
            doc=docs[variant];numbers=expected_numbers(variant,objects)
            try:
                fresh,log=rerender(folder/'linked.docx',scratch,variant)
                same=[compact(p.get_text()) for p in fresh]==[compact(p.get_text()) for p in pdf]
                record(13,same and len(pdfcompact(pdf))>1000,variant+' actual isolated Writer reopen text comparison '+json.dumps(log))
                flat=pdfcompact(pdf)
                bodyflat=body_pdf_text(pdf)
                for obj in objects:
                    caption='Table '+str(numbers[obj['label']])+obj['caption_tail'];record(13,compact(caption) in flat,variant+' PDF caption '+caption)
                for p in doc.ps:
                    rf=doc.pfields(p,'REF')
                    if rf:
                        prose=compact(txt(p)).replace('\u00ad','')
                        for f in rf:
                            value=compact(f['value']);positions=[m.start() for m in re.finditer(re.escape(value),prose)] if value else []
                            contexts=[prose[max(0,k-35):min(len(prose),k+len(value)+35)] for k in positions]
                            record(13,bool(contexts) and any(context in bodyflat for context in contexts),variant+' PDF REF '+f['code']+' value='+f['value']+' local prose contexts='+str(contexts)+'; current target caption checked independently')
                for n,host,mark,nav,nf,names in note_bindings(doc,plan)[0]:
                    # The unique final prose fragment before native marker identifies its actual page.
                    if host is None or mark is None:record(14,False,variant+' missing host '+n['id']);continue
                    before=[]
                    for x in host.iter():
                        if x is mark:break
                        if x.tag=='{'+W+'}t':before.append(x.text or '')
                    tail=compact(''.join(before))[-65:]
                    pages=[page for page in pdf if tail and tail in compact(page.get_text())]
                    note_pages=[page for page in pdf if compact(n['text']) in compact(page.get_text())]
                    ok=len(pages)==1 and len(note_pages)==1 and pages[0].number==note_pages[0].number
                    record(14,ok,variant+' note '+n['id']+' anchor pages='+str([p.number+1 for p in pages])+' note pages='+str([p.number+1 for p in note_pages]))
                    if note_pages:
                        page=note_pages[0];hits=page.search_for('Editorial note '+n['id']+':')
                        note_rects=page.search_for(n['text'])
                        large_spans=[s for b in page.get_text('dict')['blocks'] for line in b.get('lines',[]) for s in line['spans'] if s['size']>=10.7 and s['bbox'][0]>=65]
                        collisions=[s['text'] for s in large_spans if any((fitz.Rect(s['bbox']) & r).get_area()>2 for r in note_rects)]
                        record(14,bool(note_rects) and not collisions,variant+' note '+n['id']+' actual note-line rectangles versus body/table/footer; collisions='+str(collisions))
                        record(14,bool(hits) and all(r.x0>=65 and r.x1<=page.rect.width-65 and r.y1<page.rect.height-45 for r in hits),variant+' note '+n['id']+' visible footnote boxes='+str(hits))
                for pi,page in enumerate(pdf):
                    spans=[s for b in page.get_text('dict')['blocks'] if 'lines' in b for line in b['lines'] for s in line['spans'] if s['text'].strip()]
                    outside=[s['text'] for s in spans if s['bbox'][0]<0 or s['bbox'][1]<0 or s['bbox'][2]>page.rect.width+1 or s['bbox'][3]>page.rect.height+1]
                    record(15,not outside,variant+' PDF page '+str(pi+1)+' no clipped searchable content '+str(outside[:3]))
                    record(16,abs(page.rect.width-595.28)<=3 and abs(page.rect.height-841.89)<=3,variant+' PDF page '+str(pi+1)+' A4 geometry')
                fresh.close()
                numerical_text=' '.join(p.get_text() for p in pdf).replace('−','-')
                numerical_text=re.sub(r'(-)\s+(?=\d)',r'\1',numerical_text)
                numerical_text=re.sub(r'(\d\.)\s+(?=\d)',r'\1',numerical_text)
                rendered_values=set(re.findall(r'-?\d+(?:\.\d+)?',numerical_text))
                for obj in objects:
                    values=set(re.findall(r'-?\d+(?:\.\d+)?',' '.join(cell[0] for row in obj['table'] for cell in row).replace('−','-')))
                    missing=sorted(values-rendered_values)
                    record(15,not missing,variant+' rendered numerical tokens for '+obj['label']+' missing='+str(missing))
            except CandidateFailure as e:
                record(13,False,variant+' native reopen failure: '+str(e))
        reports={}
        for name in ['link_map.json','resolution_audit.json','decisions.json','editorial_engineering.json','execution_report.json']:
            try:reports[name]=candidate_json(out/name)
            except CandidateFailure as e:record(17 if name in ['link_map.json','resolution_audit.json'] else 20,False,str(e))
        for name in ['link_map.json','resolution_audit.json']:
            if name in reports:
                for ok,msg in map_evidence(reports[name],objects):record(17,ok,name+' '+msg)
        for name in ['decisions.json','editorial_engineering.json']:
            if name in reports:record(20,isinstance(reports[name],(dict,list)) and len(json.dumps(reports[name]))>40,name+' nonempty public engineering decisions')
        if 'execution_report.json' in reports:
            report=reports['execution_report.json'];flat=json.dumps(report);records=list(report_records(report));all_strings=[v for rec in records for v in rec.values() if isinstance(v,str)]
            for variant in VARIANTS:
                folder=out if variant=='baseline' else out/variant
                for name in ['linked.docx','linked.pdf']:
                    path=folder/name;record(20,path.exists() and sha(path) in flat,'execution_report '+variant+' actual output identity '+str(path))
                record(20,variant in flat and 'libreoffice' in flat.lower(), 'execution_report '+variant+' command/runtime identity')
            logs=list(out.rglob('*.log'))
            record(20,bool(logs) and all(p.stat().st_size>0 for p in logs),'actual retained logs '+str([str(p) for p in logs]))
            record(20,sha('/app/materials/manual_notes.docx') in flat,'actual public input identity in execution report')
        # Execute the public no-argument entry point twice in an owned writable filesystem.
        # This covers normal + final-object boundary behavior, and stale-output/idempotence.
        submission=Path('/app/submission')
        rebuild_ok=False
        if (submission/'run.sh').is_file():
            try:
                work=scratch/'candidate';shutil.copytree(submission,work);work.chmod(0o777)
                for p in work.rglob('*'):
                    if p.is_symlink():raise CandidateFailure('Source delivery contains a symlink')
                    p.chmod(0o777 if p.is_dir() else 0o755)
                # Native candidates are required to target /app/out; isolate delivered output.
                saved=scratch/'delivered';shutil.move(str(out),saved);out.mkdir(mode=0o777);out.chmod(0o777)
                signatures=[]
                for round_no in range(2):
                    for v in VARIANTS:
                        folder=out if v=='baseline' else out/v;folder.mkdir(exist_ok=True,mode=0o777);folder.chmod(0o777)
                        for name in ['linked.docx','linked.pdf']:
                            p=folder/name;p.write_bytes(b'STALE INVALID OUTPUT');p.chmod(0o666)
                    cmd=['/bin/bash',str(work/'run.sh')]
                    res=run_candidate(cmd,timeout=90,cwd=str(work),env={**os.environ,'HOME':str(work)})
                    observations=[]
                    for v in VARIANTS:
                        folder=out if v=='baseline' else out/v;d=Native(folder/'linked.docx');p=load_pdf(folder/'linked.pdf')
                        expected=expected_numbers(v,objects);rr,_=ref_results(d,objects,expected)
                        if len(d.tables)!=(6 if v=='baseline' else 7) or not all(ok for ok,msg in rr) or science(d,plan)!=science(src,plan):raise CandidateFailure('Rebuild '+v+' does not reproduce native science/current references')
                        # Boundary: final original table and last footnote are checked explicitly.
                        finalcap=locate(d,objects[-1]);finalseq=[] if finalcap is None else d.pfields(finalcap,'SEQ')
                        if len(finalseq)!=1 or finalseq[0]['value']!=str(expected[objects[-1]['label']]):raise CandidateFailure('Last scientific object boundary wrong')
                        bn=note_bindings(d,plan)[0][-1]
                        if len(bn[4])!=1 or bn[4][0]['value']!='5':raise CandidateFailure('Final fifth NOTEREF boundary wrong')
                        observations.append((science(d,plan),[compact(x.get_text()) for x in p]));p.close()
                    signatures.append(observations)
                    record(19,True,'public no-argument clean-source rebuild round '+str(round_no+1)+' normal and final-object boundary; command='+str(cmd)+' exit='+str(res.returncode)+' stdout='+res.stdout[-800:]+' stderr='+res.stderr[-800:])
                rebuild_ok=signatures[0]==signatures[1]
                record(19,rebuild_ok,'repeated no-argument runs replace stale invalid outputs and preserve page text and scientific objects')
            except CandidateFailure as e:record(19,False,str(e))
            finally:
                if (scratch/'delivered').exists():
                    shutil.rmtree(out,ignore_errors=True);shutil.move(str(scratch/'delivered'),out)
        else:record(19,False,'missing /app/submission/run.sh source entry point')
        checks.append({'id':'native-normal-boundary-execution','category':'boundary','outcome':'passed' if rebuild_ok else 'failed','message':'Repeated real public entry-point executions include last-table and fifth-note boundaries; not merely static output inspection.'})
        # Meaningful malformed artifact negative case through the same parsers.
        bad=scratch/'invalid.docx';bad.write_bytes(b'not a ZIP document');rejected=False
        try:Native(bad)
        except CandidateFailure:rejected=True
        empty=scratch/'empty.json';empty.write_text('{broken')
        try:candidate_json(empty);rejected=False
        except CandidateFailure:pass
        checks.append({'id':'invalid-artifact-parser','category':'invalid','outcome':'passed' if rejected else 'failed','message':'Actual malformed DOCX and malformed JSON rejected by candidate-artifact paths.'})
        # All twenty criteria are emitted exactly once, with visible aggregation counts.
        for i,weight in enumerate(WEIGHTS,1):
            obs=samples[i];passed=sum(ok for ok,msg in obs);total=len(obs)
            # Global obligations must hold as a whole across all required variants/runs.
            global_rule=i in [12,19]
            score=weight*(int(total>0 and passed==total) if global_rule else passed/total if total else 0)
            ident='A08-2-C'+str(i).zfill(2)
            evidence=[('global all required samples' if global_rule else 'independent-object proportion')+': '+str(passed)+'/'+str(total)]
            evidence += [('PASS ' if ok else 'FAIL ')+msg for ok,msg in obs]
            if not obs:evidence.append('No valid required artifact evidence available under /app/out; explicit zero.')
            checks.append({'id':ident,'rubric_id':ident,'max_points':weight,'points':score,'category':'normal','outcome':'passed' if score==weight else 'failed','message':str(passed)+'/'+str(total)+' public evidence samples conform','evidence':evidence})
    except (ValueError,TypeError,IndexError,AttributeError) as exc:
        errors.append({'error':'Checker encountered an unclassified structural value; incomplete evaluation: '+traceback.format_exc()})
    except Exception:
        errors.append({'error':traceback.format_exc()})
    finally:
        for pdf in pdfs.values():pdf.close()
        shutil.rmtree(scratch,ignore_errors=True)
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
