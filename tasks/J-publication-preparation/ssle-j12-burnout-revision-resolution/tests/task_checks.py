"""Independent checks of the twenty public editorial production obligations."""
from pathlib import Path
from collections import defaultdict, Counter
import copy, hashlib, json, os, re, shutil, subprocess, tempfile, traceback, zipfile, signal
from lxml import etree as ET
from docx import Document
import fitz
from verifier_runtime import CandidateFailure, candidate_json, run_candidate

INPUT = Path('/tests/inputs')
NS = {'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
      'm':'http://schemas.openxmlformats.org/officeDocument/2006/math'}
W = '{'+NS['w']+'}'
WEIGHTS = [8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]


def execute(argv, timeout, cwd, env):
    def demote():
        os.setgroups([])
        os.setgid(65534)
        os.setuid(65534)
    try:
        child=subprocess.Popen(argv,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True,preexec_fn=demote if os.geteuid()==0 else None)
    except OSError as exc:
        raise CandidateFailure('Candidate start failed: '+str(argv)+': '+str(exc)) from exc
    timed_out=False
    try:
        stdout,stderr=child.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out=True
        os.killpg(child.pid,signal.SIGKILL)
        stdout,stderr=child.communicate()
    record={'command':argv,'exit_code':child.returncode,'timeout':timed_out,'stdout':stdout[-1800:],'stderr':stderr[-1800:]}
    if timed_out or child.returncode:
        raise CandidateFailure(json.dumps(record))
    return record


def load(p):
    return json.loads(Path(p).read_text())


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def xml(p):
    try:
        with zipfile.ZipFile(p) as z:
            return ET.fromstring(z.read('word/document.xml'), ET.XMLParser(resolve_entities=False, no_network=True))
    except (OSError, zipfile.BadZipFile, KeyError, ET.XMLSyntaxError) as exc:
        raise CandidateFailure('Missing or malformed DOCX '+str(p)+': '+str(exc)) from exc


def xpath(x, s):
    return x.xpath(s, namespaces=NS)


def text(x):
    return ''.join(xpath(x, './/w:t/text()|.//w:delText/text()|.//m:t/text()'))


def paragraphs(x):
    return xpath(x, './w:body/w:p')


def tree_sig(x):
    # Ignore namespace prefix spelling but preserve meaningful math/field nodes.
    return (x.tag, tuple(sorted(x.attrib.items())), x.text or '', tuple(tree_sig(c) for c in x))


def objects(root):
    return {tag:[tree_sig(x) for x in xpath(root, query)] for tag, query in
            [('math','//m:oMath'),('field','//w:fldSimple|//w:fldChar|//w:instrText'),
             ('footnote','//w:footnoteReference'),('drawing','//w:drawing')]}


def media(p):
    with zipfile.ZipFile(p) as z:
        return sorted(hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if n.startswith('word/media/'))


def oracle(material):
    root = xml(material/'reviewed.docx')
    roles = load(material/'review_authorizations.json')
    deps = load(material/'revision_dependencies.json')['requires_accepted']
    revisions = {}
    for n in xpath(root, '//w:ins|//w:del'):
        k = n.get(W+'id')
        p = n
        while p is not None and p.tag != W+'p':
            p = p.getparent()
        if p is None:
            raise RuntimeError('Public revision outside paragraph')
        rec = revisions.setdefault(k, {'nodes':[], 'host':p, 'author':n.get(W+'author')})
        rec['nodes'].append(n)
    for k, rec in revisions.items():
        rec['base'] = roles['roles'].get(rec['author'], 'pending')
        rec['protected'] = [s for s in roles['protected_contexts'] if s in text(rec['host'])]
        if rec['protected']:
            rec['base'] = 'reject'
    # Two monotone sets. Acceptance needs positive evidence, not merely absence of rejection.
    rejected = {k for k,r in revisions.items() if r['base'] == 'reject'}
    while True:
        more = {k for k in revisions if any(v in rejected for v in deps.get(k, []))}
        if more <= rejected:
            break
        rejected |= more
    accepted = set()
    while True:
        more = {k for k,r in revisions.items() if r['base']=='accept' and k not in rejected and all(v in accepted for v in deps.get(k, []))}
        if more <= accepted:
            break
        accepted |= more
    for k,r in revisions.items():
        r['final'] = 'reject' if k in rejected else 'accept' if k in accepted else 'pending'
    groups = defaultdict(list)
    for tx in load(material/'editor_transactions.json')['transactions']:
        groups[(tx['file'],json.dumps(tx['anchor'],sort_keys=True),tx['field'])].append(tx)
    merged = []
    for (file, anchor_json, field), txs in groups.items():
        anchor = json.loads(anchor_json)
        eligible = [t for t in txs if t['review_state']=='approved']
        top = [t for t in eligible if t['authority']==max(x['authority'] for x in eligible)] if eligible else []
        values = {json.dumps(t['value'],sort_keys=True) for t in top}
        ps = [p for p in paragraphs(root) if text(p).startswith(anchor['prefix']) and (not anchor.get('suffix') or text(p).endswith(anchor['suffix']))]
        if len(ps)>1 and 'occurrence' in anchor:
            ps=[ps[anchor['occurrence']]]
        if len(ps)!=1:
            raise RuntimeError('Public fixture anchor not unique: '+anchor['prefix'])
        merged.append({'anchor':anchor,'field':field,'transactions':txs,'top':top,'conflict':len(values)>1,'value':top[0]['value'] if len(values)==1 else None,'index':paragraphs(root).index(ps[0])})
    return root, revisions, merged


def resolve_tree(source, revs, review=False, force_pending_original=False):
    root=copy.deepcopy(source)
    for n in list(xpath(root,'//w:ins|//w:del')):
        action=revs[n.get(W+'id')]['final']
        if action=='pending' and review and not force_pending_original:
            continue
        include=(n.tag==W+'ins' and action=='accept') or (n.tag==W+'del' and action!='accept')
        parent=n.getparent(); idx=parent.index(n)
        if include:
            for child in list(n):
                for x in child.iter():
                    if x.tag==W+'delText':
                        x.tag=W+'t'
                parent.insert(idx,child); idx+=1
        parent.remove(n)
    return root


def expected_body(root,revs,merged,review=False,incremental=False,material=INPUT):
    result=resolve_tree(root,revs,review)
    ps=paragraphs(result)
    for g in merged:
        if g['field']=='editorial_note' and g['value'] is not None:
            p=ET.Element(W+'p'); r=ET.SubElement(p,W+'r'); ET.SubElement(r,W+'t').text=g['value']
            ps[g['index']].addprevious(p)
    if incremental:
        p=ET.Element(W+'p'); r=ET.SubElement(p,W+'r'); ET.SubElement(r,W+'t').text=load(material/'late_amendment.json')['front_matter']
        result.find(W+'body').insert(0,p)
    return result


def para_texts(root):
    return [text(p) for p in paragraphs(root)]


def cells(root):
    return [[[text(c) for c in xpath(r,'./w:tc')] for r in xpath(t,'./w:tr')] for t in xpath(root,'//w:tbl')]


def marks(root):
    return sorted((n.tag,n.get(W+'id'),n.get(W+'author'),n.get(W+'date'),text(n)) for n in xpath(root,'//w:ins|//w:del'))


def doc_semantic(path):
    x=xml(path)
    return (para_texts(x),cells(x),marks(x),objects(x),media(path))


def normalized(s):
    return re.sub(r'\s+','',s).replace('\u00ad','').replace('ﬁ','fi').replace('ﬂ','fl')


def pdf_info(path):
    try:
        d=fitz.open(path)
        pages=[]; violations=[]; sizes=[]; spans=[]
        if not len(d):
            raise CandidateFailure('Empty PDF '+str(path))
        for page in d:
            pages.append(page.get_text()); sizes.append((page.rect.width,page.rect.height))
            for block in page.get_text('dict')['blocks']:
                for line in block.get('lines',[]):
                    for span in line['spans']:
                        if not span['text'].strip():
                            continue
                        b=fitz.Rect(span['bbox'])
                        spans.append((page.number,span['text'],span['size'],tuple(b)))
                        if b.x0 < -1 or b.y0 < -1 or b.x1 > page.rect.width+1 or b.y1 > page.rect.height+1:
                            violations.append((page.number,span['text'][:60],tuple(b)))
        d.close()
        if sum(len(x.strip()) for x in pages)<100:
            raise CandidateFailure('PDF not searchable '+str(path))
        return {'pages':pages,'sizes':sizes,'violations':violations,'spans':spans}
    except (OSError, RuntimeError, ValueError) as exc:
        raise CandidateFailure('Invalid PDF '+str(path)+': '+str(exc)) from exc


def owned(path):
    for p in [path,*path.rglob('*')]:
        if p.is_symlink():
            raise CandidateFailure('Symlink in candidate source')
        os.chown(p,65534,65534)
        p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)


def reopen(path,scratch):
    dest=scratch/('render-'+path.parent.name+'-'+path.stem); dest.mkdir(mode=0o777)
    dest.chmod(0o777)
    src=dest/path.name; shutil.copyfile(path,src); src.chmod(0o644)
    profile=dest/'profile'
    cmd=['libreoffice','-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(dest),str(src)]
    execute(cmd,timeout=90,cwd=str(dest),env={**os.environ,'HOME':str(dest)})
    return pdf_info(src.with_suffix('.pdf'))


def sample(data, k, ok, where, observation):
    data[k].append((bool(ok),where,observation))


def inspect_variant(out, material, data, scratch, incremental=False, label='delivered'):
    source,revs,merged=oracle(material)
    docs={}; expected={}; infos={}; rendered={}
    for name,review in [('clean',False),('pending_review',True)]:
        p=out/(name+'.docx'); loc=str(p)
        try:
            docs[name]=xml(p)
            expected[name]=expected_body(source,revs,merged,review,incremental,material)
        except CandidateFailure as exc:
            for k in [2,3,4,5,6,7,8,9 if not review else 10,11,12,13,14,15,16,18]:
                sample(data,k,False,loc,str(exc))
            continue
        x=docs[name]; e=expected[name]
        # Body and table comparisons independently locate each public revision host.
        actual_ps=paragraphs(x); expected_ps=paragraphs(e)
        body_equal=para_texts(x)==para_texts(e)
        # Each insertion/deletion pair must land in the expected paragraph/cell, not globally elsewhere.
        body_hosts=[];table_hosts=[]
        ep=expected_ps
        for k,r in revs.items():
            source_host=r['host']; table=bool(xpath(source_host,'ancestor::w:tbl'))
            if table:
                host_index=xpath(source,'//w:tc').index(xpath(source_host,'ancestor::w:tc')[0])
                ac=xpath(x,'//w:tc'); ex=xpath(e,'//w:tc')
                good=host_index<len(ac) and host_index<len(ex) and text(ac[host_index])==text(ex[host_index]) and marks(ac[host_index])==marks(ex[host_index])
                table_hosts.append(good)
            else:
                source_index=paragraphs(source).index(source_host)
                shift=sum(g['field']=='editorial_note' and g['value'] is not None and g['index']<=source_index for g in merged)+(1 if incremental else 0)
                idx=source_index+shift
                good=idx<len(actual_ps) and idx<len(ep) and text(actual_ps[idx])==text(ep[idx]) and marks(actual_ps[idx])==marks(ep[idx])
                body_hosts.append(good)
            sample(data,2,good,loc+' revision '+k,'atomic pair, author, text and local host match independent action '+r['final'])
        sample(data,1,all(body_hosts) and all(table_hosts) and marks(x)==marks(e),loc,'global native dependency closure and atomic pair projection across every prose/table revision')
        sample(data,7,all(body_hosts) and objects(x)==objects(e),loc,'localized prose revisions; adjacent math/fields/drawings/footnote anchors preserved')
        sample(data,8,all(table_hosts) and cells(x)==cells(e) and len(cells(x))==len(cells(source))==5,loc,'five tables, all cell coordinates and native local revision pairs checked')
        sample(data,9 if not review else 10,body_equal and marks(x)==marks(e),loc,'ordered paragraph text and native revision IDs/authors/date/context compared')
        for g in merged:
            prefix=g['anchor']['prefix'];field=g['field']; hits=[p for p in actual_ps if text(p).startswith(prefix)]
            ok=len(hits)==1
            if field=='editorial_note':
                # Target starts are unchanged in the public fixture; approved notes are previous siblings.
                if g['value'] is not None:
                    ok=ok and hits[0].getprevious() is not None and hits[0].getprevious().tag==W+'p' and text(hits[0].getprevious())==g['value']
                    sample(data,11,ok,loc+' anchor '+prefix[:55],'approved note occupies a separate native paragraph')
                    expected_count=sum(1 for q in expected_ps if text(q)==g['value'])
                    sample(data,13,sum(text(q)==g['value'] for q in actual_ps)==expected_count,loc+' anchor '+prefix[:55],'per-anchor note count '+str(expected_count))
                elif g['conflict']:
                    vals=[t['value'] for t in g['top']]
                    ok=ok and (hits[0].getprevious() is None or text(hits[0].getprevious()) not in vals)
            elif g['value'] is not None:
                tag='keepNext' if field=='keep_with_next' else 'pageBreakBefore'
                ns=xpath(hits[0],'./w:pPr/w:'+tag) if hits else []
                state=bool(ns) and ns[0].get(W+'val','true') not in ('false','0','off')
                ok=ok and state==g['value']
            sample(data,3,ok,loc+' '+prefix[:55]+' '+field,'object/property expected '+str(g['value'])+' conflict='+str(g['conflict']))
            if g['conflict']:
                sample(data,4,ok,loc+' '+prefix[:55],'equal-highest values preserve baseline')
                other=[h for h in merged if h['anchor']==g['anchor'] and h['field']!='editorial_note' and h['value'] is not None]
                for h in other:
                    ns=xpath(hits[0],'./w:pPr/w:keepNext') if hits else []
                    sample(data,6,bool(ns) and ns[0].get(W+'val','true') not in ('false','0','off'),loc+' '+prefix[:55],'independent pagination survives note conflict')
        forbidden={t['value'] for g in merged for t in g['transactions'] if t['review_state']!='approved' and g['field']=='editorial_note'}
        sample(data,5,not any(text(p) in forbidden for p in actual_ps) and marks(x)==marks(e),loc,'pending transactions excluded, unauthorized native revisions remain pending')
        sample(data,12,body_equal and cells(x)==cells(e) and objects(x)==objects(e) and media(p)==media(material/'reviewed.docx'),loc,'all scientific paragraphs/cells, images, equations, fields, citations and footnote anchors preserved')
        # Footnote part content must survive unchanged when present, not just reference counts.
        with zipfile.ZipFile(material/'reviewed.docx') as z1, zipfile.ZipFile(p) as z2:
            parts=[n for n in z1.namelist() if n=='word/footnotes.xml']
            for part in parts:
                good=part in z2.namelist() and tree_sig(ET.fromstring(z1.read(part)))==tree_sig(ET.fromstring(z2.read(part)))
                sample(data,12,good,loc+' '+part,'native footnote payload preserved')
        if incremental:
            sample(data,15,body_equal and cells(x)==cells(e) and marks(x)==marks(e),loc,'late cover note added exactly once; table switch false; same revision rules')
        try:
            infos[name]=pdf_info(out/(name+'.pdf'))
            rendered[name]=reopen(p,scratch)
            a,b=infos[name],rendered[name]
            same=[normalized(t) for t in a['pages']]==[normalized(t) for t in b['pages']]
            sample(data,18,same and a['sizes']==b['sizes'],str(out/(name+'.pdf')),'actual pinned Writer reopen; page searchable text and page geometry compared; pages='+str(len(b['pages'])))
            # Geometry: all text within media box; distinct text lines must not occupy same physical baseline area.
            bad_overlap=[]
            for pg in range(len(b['pages'])):
                spans=[s for s in b['spans'] if s[0]==pg and len(s[1].strip())>3]
                for i,sa in enumerate(spans):
                    ra=fitz.Rect(sa[3])
                    for sb in spans[i+1:]:
                        rb=fitz.Rect(sb[3]); inter=ra & rb
                        if not inter.is_empty and inter.width>min(ra.width,rb.width)*.7 and inter.height>min(ra.height,rb.height)*.7 and sa[1]!=sb[1]:
                            bad_overlap.append((pg,sa[1][:35],sb[1][:35]))
            d=Document(p)
            fmt=all(abs(sec.page_width.cm-21)<.1 and abs(sec.page_height.cm-29.7)<.1 and all(abs(v.mm-25)<=1 for v in [sec.left_margin,sec.right_margin,sec.top_margin,sec.bottom_margin]) and len(sec._sectPr.findall(W+'lnNumType'))>0 for sec in d.sections)
            normal=d.styles['Normal']
            fmt=fmt and normal.font.name=='DejaVu Serif' and normal.font.size is not None and abs(normal.font.size.pt-11)<=.2 and normal.paragraph_format.line_spacing==2
            for t in d.tables:
                for row in t.rows:
                    for c in row.cells:
                        for par in c.paragraphs:
                            for r in par.runs:
                                size=r.font.size or par.style.font.size or normal.font.size
                                if size is not None and size.pt<8.8:
                                    fmt=False
            sample(data,16,fmt and not b['violations'] and not bad_overlap,loc,'Writer geometry: outside='+str(b['violations'][:4])+' overlaps='+str(bad_overlap[:4])+' target formatting='+str(fmt))
        except CandidateFailure as exc:
            sample(data,18,False,loc,str(exc));sample(data,16,False,loc,str(exc))
    if 'clean' in docs and 'pending_review' in docs:
        review_original=resolve_tree(docs['pending_review'],revs,False,True)
        sample(data,14,para_texts(docs['clean'])==para_texts(review_original) and cells(docs['clean'])==cells(review_original),str(out),'pending projection to original equals clean scientific content')
    return docs, infos, rendered


def rows_from(obj):
    if isinstance(obj,list):
        return obj
    if isinstance(obj,dict):
        for key in ['rows','revisions','decisions','disposition']:
            if isinstance(obj.get(key),list):
                return obj[key]
    return []


def find_revision_rows(obj):
    if isinstance(obj,list):
        rows=[r for r in obj if isinstance(r,dict) and 'id' in r and ('decision' in r or 'final_decision' in r)]
        if rows:
            return rows
        for value in obj:
            rows=find_revision_rows(value)
            if rows:return rows
    if isinstance(obj,dict):
        for value in obj.values():
            rows=find_revision_rows(value)
            if rows:return rows
    return []


def inspect_reports(out,material,data,incremental=False):
    _,revs,merged=oracle(material)
    reports={}
    for name in ['disposition','decisions','resolution_audit','editorial_engineering','execution_report']:
        try:reports[name]=candidate_json(out/(name+'.json'))
        except CandidateFailure as exc:
            sample(data,20 if name=='execution_report' else 17,False,str(out/(name+'.json')),str(exc))
    for name in ['disposition','decisions']:
        rr=[r for r in rows_from(reports.get(name,[])) if isinstance(r,dict)]; by={str(r.get('id')):r for r in rr}
        ok=set(by)==set(revs) and len(rr)==len(by) and all(by[k].get('decision',by[k].get('final_decision'))==r['final'] for k,r in revs.items())
        sample(data,1,ok,str(out/(name+'.json')),'global dependency closure agrees for all '+str(len(revs))+' revision IDs, without duplicate/missing rows')
    for name in ['disposition','editorial_engineering']:
        obj=reports.get(name); rr=find_revision_rows(obj); by={str(r.get('id')):r for r in rr}
        for k,r in revs.items():
            row=by.get(k,{})
            ok=row.get('base_decision')==r['base'] and row.get('decision',row.get('final_decision'))==r['final'] and ('dependencies' in row or 'dependency_chain' in row) and ('authorization' in row or 'protected' in row or 'protected_matches' in row)
            sample(data,17,ok,str(out/(name+'.json'))+' revision '+k,'base, final, dependency and authorization/protection evidence present')
    audit=reports.get('resolution_audit'); engineering=reports.get('editorial_engineering')
    for name,obj in [('resolution_audit',audit),('editorial_engineering',engineering)]:
        encoded=json.dumps(obj,ensure_ascii=False) if obj is not None else ''
        for g in merged:
            if g['conflict']:
                sample(data,4,all(t['id'] in encoded for t in g['top']) and ('conflict' in encoded or 'unresolved' in encoded),str(out/(name+'.json')),'top equal-authority candidates and unresolved conflict reported')
        txs=[t for g in merged for t in g['transactions']]
        sample(data,17,all(t['id'] in encoded and t['anchor']['prefix'] in encoded for t in txs),str(out/(name+'.json')),'all transaction IDs, anchors and filtered candidates are recorded')
    receipt=reports.get('execution_report')
    if isinstance(receipt,dict):
        inputs=receipt.get('inputs',receipt.get('input_files',{})); outputs=receipt.get('outputs',{})
        in_ok=isinstance(inputs,dict) and all((inputs.get(p.name,{}).get('sha256') if isinstance(inputs.get(p.name),dict) else inputs.get(p.name))==digest(p) for p in material.iterdir() if p.is_file())
        sample(data,20,in_ok,str(out/'execution_report.json'),'input SHA256 compared to exact public version')
        for name in ['clean.docx','clean.pdf','pending_review.docx','pending_review.pdf','disposition.json','decisions.json','resolution_audit.json','editorial_engineering.json']:
            recorded=outputs.get(name) if isinstance(outputs,dict) else None
            if isinstance(recorded,dict):recorded=recorded.get('sha256')
            good=(out/name).is_file() and recorded==digest(out/name)
            sample(data,20,good,str(out/name),'current receipt SHA256 matches actual bytes')
        payload=json.dumps(receipt)
        sample(data,20,'7.4.7.2' in payload and 'command' in payload and 'clean.docx' in payload and 'pending_review.docx' in payload and ('edition' in receipt or 'input_version' in receipt) and ('run_id' in receipt or 'started_at' in receipt),str(out/'execution_report.json'),'input edition, current execution identity, actual command, software version and both render mappings')
    else:
        sample(data,20,False,str(out/'execution_report.json'),'missing receipt')


def launch(script,out,timeout=180):
    out.mkdir(parents=True,exist_ok=True)
    owned(out)
    env={**os.environ,'HOME':str(script.parent),'TMPDIR':'/tmp','PYTHONDONTWRITEBYTECODE':'1'}
    argv=['/bin/bash',str(script)]
    return execute(argv,timeout=timeout,cwd=str(script.parent),env=env)


def _evaluate_original(output_dir):
    data=defaultdict(list); errors=[]; diagnostics=[]
    try:
        source,revs,merged=oracle(INPUT)
        # Fixture assertions are verifier errors, never earned candidate failures.
        if not revs or len(cells(source))!=5 or not any(g['conflict'] for g in merged):
            raise RuntimeError('Baked fixture lacks revisions, five tables or equal-authority conflict')
        public_out=Path('/app/out')
        with tempfile.TemporaryDirectory(prefix='independent-editorial-') as tmp:
            scratch=Path(tmp); scratch.chmod(0o755)
            # Retain submitted bytes before exercising the rebuild at its documented default paths.
            original=scratch/'submitted'
            if public_out.is_dir():shutil.copytree(public_out,original)
            else:original.mkdir()
            original.chmod(0o700)
            for inc in [False,True]:
                folder=original/'incremental' if inc else original
                inspect_variant(folder,INPUT,data,scratch,inc)
                inspect_reports(folder,INPUT,data,inc)
            # The variant must actually differ in rendered content rather than reuse base PDF.
            note=load(INPUT/'late_amendment.json')['front_matter']
            for name in ['clean','pending_review']:
                try:
                    base=pdf_info(original/(name+'.pdf')); late=pdf_info(original/'incremental'/(name+'.pdf'))
                    sample(data,15,normalized(note) in normalized(''.join(late['pages'])) and normalized(note) not in normalized(''.join(base['pages'])),str(original/'incremental'/(name+'.pdf')),'new approved cover note is searchable only in late rendering')
                except CandidateFailure as exc:sample(data,15,False,str(original/'incremental'),str(exc))
            src=Path('/app/submission'); work=scratch/'source'
            if not (src/'run.sh').is_file():
                sample(data,19,False,str(src/'run.sh'),'missing offline entry point')
                diagnostics.extend([{'id':'normal-cli','category':'normal','outcome':'failed','message':'missing run.sh'},{'id':'boundary-cli','category':'boundary','outcome':'failed','message':'missing run.sh'},{'id':'invalid-cli','category':'invalid','outcome':'failed','message':'missing run.sh'}])
            else:
                shutil.copytree(src,work,symlinks=True);owned(work)
                script=work/'run.sh'
                # The child owns the public /app parent, not just /app/out: rebuilds
                # may legitimately remove and recreate the output directory.
                os.chown('/app',65534,65534)
                # Public paths are intentionally used: positional arguments are not a hidden obligation.
                if public_out.exists():shutil.rmtree(public_out)
                try:
                    log=launch(script,public_out)
                    valid=[]
                    for inc in [False,True]:
                        folder=public_out/'incremental' if inc else public_out
                        for name,review in [('clean',False),('pending_review',True)]:
                            e=expected_body(source,revs,merged,review,inc)
                            x=xml(folder/(name+'.docx'))
                            valid.append(para_texts(x)==para_texts(e) and cells(x)==cells(e) and marks(x)==marks(e))
                            valid.append(bool(pdf_info(folder/(name+'.pdf'))['pages']))
                    first={str(p.relative_to(public_out)):doc_semantic(p) for p in public_out.rglob('*.docx')}
                    diagnostics.append({'id':'normal-cli','category':'normal','outcome':'passed' if all(valid) else 'failed','message':json.dumps(log)+' normal native outputs match independent oracle'})
                    sample(data,19,all(valid),str(script),'fresh normal CLI rebuild '+json.dumps(log))
                    log2=launch(script,public_out)
                    second={str(p.relative_to(public_out)):doc_semantic(p) for p in public_out.rglob('*.docx')}
                    sample(data,13,first==second and bool(first),str(script),'second run from original inputs preserves per-anchor note counts and native semantic content '+json.dumps(log2))
                    sample(data,19,first==second and bool(first),str(script),'repeat rebuild unchanged semantic output')
                except CandidateFailure as exc:
                    sample(data,19,False,str(script),str(exc));sample(data,13,False,str(script),str(exc))
                    diagnostics.append({'id':'normal-cli','category':'normal','outcome':'failed','message':str(exc)})
                # Boundary: no approved transactions and no role authorization; fixture still has paired revisions.
                materials=Path('/app/materials')
                original_roles=(materials/'review_authorizations.json').read_bytes()
                original_txs=(materials/'editor_transactions.json').read_bytes()
                original_deps=(materials/'revision_dependencies.json').read_bytes()
                try:
                    (materials/'review_authorizations.json').write_text(json.dumps({'roles':{},'protected_contexts':[]}))
                    (materials/'editor_transactions.json').write_text(json.dumps({'files':['reviewed.docx'],'transactions':[]}))
                    (materials/'revision_dependencies.json').write_text(json.dumps({'requires_accepted':{}}))
                    for p in materials.iterdir():p.chmod(0o444)
                    bsrc,br,bm=oracle(materials)
                    if bm or not br or any(r['final']!='pending' for r in br.values()):
                        raise RuntimeError('Boundary fixture did not reach empty authorization/all-pending state')
                    if public_out.exists():shutil.rmtree(public_out)
                    log=launch(script,public_out)
                    bx=xml(public_out/'clean.docx');rx=xml(public_out/'pending_review.docx')
                    be=expected_body(bsrc,br,bm,False); rexp=expected_body(bsrc,br,bm,True)
                    ok=para_texts(bx)==para_texts(be) and cells(bx)==cells(be) and not marks(bx) and marks(rx)==marks(rexp) and para_texts(rx)==para_texts(rexp)
                    sample(data,19,ok,str(script),'zero approved transactions/empty roles: all paired revisions pending; '+json.dumps(log))
                    diagnostics.append({'id':'boundary-cli','category':'boundary','outcome':'passed' if ok else 'failed','message':'Executed empty authorization and transaction fixture; '+json.dumps(log)})
                except CandidateFailure as exc:
                    sample(data,19,False,str(script),str(exc));diagnostics.append({'id':'boundary-cli','category':'boundary','outcome':'failed','message':str(exc)})
                finally:
                    (materials/'review_authorizations.json').write_bytes(original_roles)
                    (materials/'editor_transactions.json').write_bytes(original_txs)
                    (materials/'revision_dependencies.json').write_bytes(original_deps)
                # Positive authorization boundary: accepted prose/table pairs and an
                # unresolved approval cycle in the same native source document.
                try:
                    if not {'110','111','112','113','115','117'} <= set(revs):
                        raise RuntimeError('Acceptance/cycle fixture revision IDs absent')
                    (materials/'review_authorizations.json').write_text(json.dumps({'roles':{r['author']:'accept' for r in revs.values()},'protected_contexts':[]}))
                    (materials/'revision_dependencies.json').write_text(json.dumps({'requires_accepted':{'110':['111'],'113':['112'],'112':['115'],'115':['112']}}))
                    psrc,pr,pm=oracle(materials)
                    if any(pr[k]['final']!='accept' for k in ['110','111','117']) or any(pr[k]['final']!='pending' for k in ['112','113','115']):
                        raise RuntimeError('Fixture failed to reach accepted table/prose plus unresolved cycle')
                    if public_out.exists():shutil.rmtree(public_out)
                    log=launch(script,public_out)
                    valid=[]
                    for name,review in [('clean',False),('pending_review',True)]:
                        px=xml(public_out/(name+'.docx')); pe=expected_body(psrc,pr,pm,review,False,materials)
                        valid.append(para_texts(px)==para_texts(pe) and cells(px)==cells(pe) and marks(px)==marks(pe) and objects(px)==objects(pe))
                    ok=all(valid)
                    sample(data,1,ok,str(script),'global executed acceptance/cycle fixture: prose 110/111 and cell 117 accept; 112/115 cycle and dependent 113 remain pending; '+json.dumps(log))
                    sample(data,19,ok,str(script),'offline accepted prose/table and cyclic-dependency rebuild')
                    diagnostics.append({'id':'boundary-accept-cycle-cli','category':'boundary','outcome':'passed' if ok else 'failed','message':json.dumps(log)})
                except CandidateFailure as exc:
                    sample(data,1,False,str(script),str(exc));sample(data,19,False,str(script),str(exc))
                    diagnostics.append({'id':'boundary-accept-cycle-cli','category':'boundary','outcome':'failed','message':str(exc)})
                finally:
                    (materials/'review_authorizations.json').write_bytes(original_roles)
                    (materials/'revision_dependencies.json').write_bytes(original_deps)
                # Negative input: malformed original native document must not leave a successful new production run.
                original_doc=(materials/'reviewed.docx').read_bytes()
                try:
                    (materials/'reviewed.docx').write_bytes(b'not a ZIP or DOCX')
                    if public_out.exists():shutil.rmtree(public_out)
                    try:
                        launch(script,public_out,timeout=30)
                        ok=False;msg='malformed DOCX accepted as successful production run'
                    except CandidateFailure as exc:
                        ok=True;msg=str(exc)
                    diagnostics.append({'id':'invalid-cli','category':'invalid','outcome':'passed' if ok else 'failed','message':msg})
                finally:
                    (materials/'reviewed.docx').write_bytes(original_doc)
    except Exception as exc:
        errors.append({'error':str(exc),'traceback':traceback.format_exc()[-6000:]})
    checks=[]
    for k,weight in enumerate(WEIGHTS,1):
        samples=data[k]
        n=sum(good for good,_,_ in samples);d=len(samples)
        # Closure is a global obligation; all recorded variants/closure samples must hold.
        ratio=(1 if d and n==d else 0) if k==1 else (n/d if d else 0)
        points=weight*ratio
        evidence=[{'file':where,'observation':obs,'passed':good} for good,where,obs in samples]
        evidence.insert(0,{'aggregation':'global all-or-nothing' if k==1 else 'independently completable object/sample ratio','numerator':n,'denominator':d,'observation':str(n)+'/'+str(d)+' public obligation samples satisfy checks'})
        if not samples:evidence.append({'file':'/app/out','observation':'required evidence unavailable'})
        cid='A06-2-C'+str(k).zfill(2)
        checks.append({'id':cid,'rubric_id':cid,'max_points':weight,'points':points,'category':'normal','outcome':'passed' if points==weight else 'failed','message':str(n)+'/'+str(d)+' samples; '+str(points)+'/'+str(weight)+' points','evidence':evidence})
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
