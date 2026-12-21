"""Independent public-rule oracle and native Writer verification for A06-3."""
import collections, copy, hashlib, json, os, re, shutil, subprocess, tempfile, traceback, zipfile
from pathlib import Path
from lxml import etree as X
import fitz
from docx import Document
from verifier_runtime import CandidateFailure, candidate_json, run_candidate

W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS={'w':W,'m':'http://schemas.openxmlformats.org/officeDocument/2006/math'}
ROOT=Path('/app/materials')
WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
def tag(n):return '{'+W+'}'+n
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def txt(n):return ''.join(n.xpath('.//w:t/text()|.//w:delText/text()',namespaces=NS))
def loadxml(path):
    try:
        with zipfile.ZipFile(path) as z:return X.fromstring(z.read('word/document.xml'))
    except (OSError,ValueError,zipfile.BadZipFile,KeyError,X.XMLSyntaxError) as e:raise CandidateFailure('Malformed native artifact '+str(path)+': '+str(e)) from e

def project(root, actions, review=False):
    root=copy.deepcopy(root)
    for n in list(root.xpath('//w:ins|//w:del',namespaces=NS)):
        k=n.get(tag('id')); action=actions[k]
        if review and action=='pending':continue
        keep=(n.tag==tag('ins'))==(action=='accept')
        parent=n.getparent(); index=parent.index(n)
        if keep:
            for child in list(n):
                for item in child.iter():
                    if item.tag==tag('delText'):item.tag=tag('t')
                parent.insert(index,child);index+=1
        parent.remove(n)
    return root

def paragraphs(root):return root.xpath('//w:body/w:p',namespaces=NS)
def cells(root):return [[txt(c) for c in row.xpath('./w:tc',namespaces=NS)] for row in root.xpath('//w:tbl/w:tr',namespaces=NS)]
def textlist(root):return [txt(p) for p in root.xpath('//w:body//w:p',namespaces=NS) if txt(p)]
def native_ids(root):
    return [(X.QName(n).localname,n.get(tag('id')),n.get(tag('author')),txt(n)) for n in root.xpath('//w:ins|//w:del',namespaces=NS)]
def structure(root):
    return [(X.QName(n).localname,txt(n),n.get(tag('instr')),tuple(n.xpath('.//w:instrText/text()',namespaces=NS))) for n in root.xpath('//m:oMath|//w:fldSimple|//w:footnoteReference|//w:instrText',namespaces=NS)]
def media(path):
    with zipfile.ZipFile(path) as z:return sorted(hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if n.startswith('word/media/'))
def parts(path, names):
    with zipfile.ZipFile(path) as z:return {n:z.read(n) for n in names if n in z.namelist()}

def oracle():
    src=loadxml(ROOT/'reviewed.docx'); auth=json.loads((ROOT/'review_authorizations.json').read_text()); deps=json.loads((ROOT/'revision_dependencies.json').read_text())['requires_accepted']
    ids=sorted(set(src.xpath('//w:ins/@w:id|//w:del/@w:id',namespaces=NS)))
    base={}; record={}
    for k in ids:
        nodes=src.xpath('//w:ins[@w:id="'+k+'"]|//w:del[@w:id="'+k+'"]',namespaces=NS)
        host=nodes[0]
        while host.tag!=tag('p'):host=host.getparent()
        author=nodes[0].get(tag('author'))
        base[k]='reject' if any(s in txt(host) for s in auth['protected_contexts']) else auth['roles'].get(author,'pending')
        record[k]={'author':author,'host':host,'nodes':nodes,'original':''.join(txt(n) for n in nodes if n.tag==tag('del')),'proposed':''.join(txt(n) for n in nodes if n.tag==tag('ins'))}
    # Compute supported acceptances, excluding unresolved strongly connected cycles.
    accepted=set()
    while True:
        more={k for k in ids if base[k]=='accept' and all(d in accepted for d in deps.get(k,[]))}
        if more<=accepted:break
        accepted |= more
    rejected={k for k in ids if base[k]=='reject'}
    while True:
        more={k for k in ids if any(d in rejected for d in deps.get(k,[]))}
        if more<=rejected:break
        rejected |= more
    final={k:'reject' if k in rejected else 'accept' if k in accepted else 'pending' for k in ids}
    log=json.loads((ROOT/'editor_transactions.json').read_text()); groups=collections.defaultdict(list)
    for t in log['transactions']:
        a=t['anchor'];matches=[p for p in paragraphs(src) if txt(p).startswith(a['prefix']) and (not a.get('suffix') or txt(p).endswith(a['suffix']))]
        if 'occurrence' in a:matches=matches[a['occurrence']:a['occurrence']+1]
        if len(matches)!=1:raise RuntimeError('Public transaction fixture not unique: '+t['id'])
        index=paragraphs(src).index(matches[0]);groups[(index,t['field'])].append(t)
    merged=[]
    for (index,field),g in groups.items():
        approved=[t for t in g if t['review_state']=='approved'];top=max((t['authority'] for t in approved),default=None);winners=[t for t in approved if t['authority']==top]
        conflict=len({json.dumps(t['value'],sort_keys=True) for t in winners})>1
        merged.append({'index':index,'field':field,'prefix':g[0]['anchor']['prefix'],'conflict':conflict,'value':None if conflict or not winners else winners[0]['value'],'transactions':g,'winners':winners})
    # Prove normal, boundary and unauthorized-negative fixtures actually exist.
    assert any(v=='pending' for v in base.values())
    assert any(t['conflict'] for t in merged)
    assert any(t['review_state']=='pending' for t in log['transactions'])
    assert any(n.getparent().getparent().tag==tag('tc') for n in src.xpath('//w:ins',namespaces=NS))
    expected={}
    for edition in ['', 'incremental']:
        for name in ['clean','pending_review']:
            doc=project(src,final,name=='pending_review')
            ps=paragraphs(doc)
            for t in merged:
                p=ps[t['index']]
                if t['field']=='editorial_note' and t['value'] is not None:
                    n=X.Element(tag('p')); r=X.SubElement(n,tag('r'));X.SubElement(r,tag('t')).text=t['value'];p.addprevious(n)
            if edition:
                amendment=json.loads((ROOT/'late_amendment.json').read_text())
                assert amendment['insert_editorial_table'] is False
                p=paragraphs(doc)[0]; n=X.Element(tag('p'));r=X.SubElement(n,tag('r'));X.SubElement(r,tag('t')).text=amendment['front_matter'];p.addprevious(n)
            expected[(edition,name)]=doc
    return src,base,final,record,merged,expected,deps

def rows_in(obj):
    if isinstance(obj,list):
        for v in obj:yield from rows_in(v)
    elif isinstance(obj,dict):
        if 'id' in obj and ('decision' in obj or 'final_decision' in obj):yield obj
        for k,v in obj.items():
            if isinstance(v,(dict,list)):yield from rows_in(v)

def normtext(s):return re.sub(r'\s+',' ',s).strip()
def pdfinfo(path):
    try:
        d=fitz.open(path); texts=[]; bad=[]; overlaps=[]; nwords=0
        if d.page_count==0:raise CandidateFailure('Empty PDF '+str(path))
        for page in d:
            texts.append(page.get_text()); words=page.get_text('words');nwords+=len(words)
            for word in words:
                box=fitz.Rect(word[:4])
                if not page.rect.contains(box+(-1,-1,1,1)) and not page.rect.contains(box):bad.append((page.number+1,word[:5]))
            lines=[]
            for block in page.get_text('dict')['blocks']:
                for line in block.get('lines',[]):
                    s=''.join(x['text'] for x in line['spans']).strip()
                    if s:lines.append((fitz.Rect(line['bbox']),s))
            for i,(a,s) in enumerate(lines):
                for b,t in lines[i+1:]:
                    inter=a & b
                    if not inter.is_empty and inter.width>2 and inter.height>min(a.height,b.height)*.6 and s!=t:
                        overlaps.append((page.number+1,s[:60],t[:60]))
            # Force actual rasterization of every page, not just a PDF metadata check.
            pix=page.get_pixmap(matrix=fitz.Matrix(.5,.5));assert pix.width>0 and pix.height>0
        result={'texts':texts,'bad_boxes':bad,'overlaps':overlaps,'words':nwords,'pages':len(d)};d.close();return result
    except (OSError,ValueError,RuntimeError) as e:raise CandidateFailure('Unreadable PDF '+str(path)+': '+str(e)) from e

def _evaluate_original(output_dir):
    checks=[];errors=[]; samples=collections.defaultdict(list)
    def add(i, ok, msg):samples[i].append((bool(ok),str(msg)))
    try:
        src,base,final,records,merged,expected,deps=oracle()
        out=Path('/app/out'); docs={}; pdfs={}; reports={}; native={}
        scratch=Path(tempfile.mkdtemp(prefix='a063-verification-'));scratch.chmod(0o755);os.chown(scratch,65534,65534)
        for edition in ['', 'incremental']:
            dest=out/edition
            for fn in ['disposition.json','decisions.json','resolution_audit.json','editorial_engineering.json','execution_report.json']:
                try:reports[(edition,fn)]=candidate_json(dest/fn)
                except CandidateFailure as e:reports[(edition,fn)]=None
            for name in ['clean','pending_review']:
                key=(edition,name); path=dest/(name+'.docx');label=str(path)
                try:docs[key]=loadxml(path)
                except CandidateFailure as e:
                    for i in [2,7,8,9 if name=='clean' else 10,11,12,13,14,15 if edition else 18]:add(i,False,str(e))
                    continue
                actual=docs[key];want=expected[key]
                add(2,native_ids(actual)==native_ids(want) and textlist(actual)==textlist(want),label+' atomic native pairs and complete paragraph/cell projection')
                add(7,structure(actual)==structure(want),label+' adjacent math, fields, footnote references unchanged')
                add(8,cells(actual)==cells(want),label+' exact table cell strings/precision/coordinates; '+str(len(cells(actual)))+' rows')
                if name=='clean':add(9,not native_ids(actual) and textlist(actual)==textlist(want),label+' no tracked nodes and correct original/proposed fragments')
                else:add(10,native_ids(actual)==native_ids(want),label+' pending (tag,ID,author,text) exact identities '+str(native_ids(actual)))
                nonempty=[p for p in paragraphs(actual) if txt(p)]
                for t in merged:
                    hosts=[p for p in nonempty if txt(p).startswith(t['prefix'])]
                    unique=len(hosts)==1
                    add(3,unique,label+' unique semantic anchor '+t['prefix'][:45])
                    if not unique:continue
                    p=hosts[0];prev=p.getprevious();value=t['value'];field=t['field']
                    if field=='editorial_note':
                        ok=(prev is not None and prev.tag==tag('p') and txt(prev)==value) if value is not None else not (prev is not None and txt(prev) in [x['value'] for x in t['transactions']])
                        add(4 if t['conflict'] else 3,ok,label+' note merge at '+t['prefix'][:45]+' conflict='+str(t['conflict']))
                        add(11,ok,label+' editorial note is separate immediate paragraph, or conflict baseline preserved')
                        # Per-anchor presence, total note count allows equal text at different anchors.
                        add(13,ok,label+' one note at resolved anchor '+t['prefix'][:45])
                    else:
                        nodes=p.xpath('./w:pPr/w:'+('keepNext' if field=='keep_with_next' else 'pageBreakBefore'),namespaces=NS)
                        actualvalue=bool(nodes) and nodes[0].get(tag('val'),'true') not in ('0','false','off')
                        add(6,actualvalue==value,label+' independent '+field+' at '+t['prefix'][:45])
                    pending=[x['value'] for x in t['transactions'] if x['review_state']!='approved']
                    add(5,all(v not in textlist(actual) for v in pending),label+' unauthorized pending transaction text absent')
                notevalues={t['value'] for t in merged if t['field']=='editorial_note' and t['value'] is not None}
                for v in notevalues:
                    count=sum(t['value']==v for t in merged if t['field']=='editorial_note')
                    add(13,textlist(actual).count(v)==count,label+' anchored duplicate text count expected='+str(count))
                add(12,textlist(actual)==textlist(want) and media(path)==media(ROOT/'reviewed.docx') and structure(actual)==structure(want),label+' all unauthorized prose/cells, images, math and fields preserved')
                srcparts=parts(ROOT/'reviewed.docx',['word/footnotes.xml','word/endnotes.xml'])
                add(12,parts(path,list(srcparts))==srcparts,label+' footnote/endnote native parts unchanged')
                try:
                    d=Document(path); fmt=True; detail=[]
                    for s in d.sections:
                        fmt &= abs(s.page_width/360000-21)<.1 and abs(s.page_height/360000-29.7)<.1
                        fmt &= all(abs(v/36000-25)<=1 for v in [s.left_margin,s.right_margin,s.top_margin,s.bottom_margin])
                        fmt &= bool(s._sectPr.xpath('./w:lnNumType'))
                    st=d.styles['Normal'];fmt &= st.font.name=='DejaVu Serif' and st.font.size is not None and abs(st.font.size.pt-11)<=.2 and st.paragraph_format.line_spacing==2
                    for t in d.tables:
                        for row in t.rows:
                            for c in row.cells:
                                for p in c.paragraphs:
                                    for r in p.runs:
                                        size=r.font.size or p.style.font.size or st.font.size
                                        fmt &= size is not None and size.pt>=8.8
                    add(16,fmt,label+' A4/25mm/11pt/DejaVu/double spacing/line numbers/table>=9pt native properties')
                except (ValueError,KeyError,TypeError) as e:add(16,False,label+' invalid native style properties '+str(e))
                try:
                    pdfs[key]=pdfinfo(dest/(name+'.pdf'))
                    add(16,not pdfs[key]['bad_boxes'] and not pdfs[key]['overlaps'],label+' actual PDF page geometry: '+str({k:v for k,v in pdfs[key].items() if k!='texts'}))
                except CandidateFailure as e:add(16,False,str(e));add(18,False,str(e))
                # Reopen/save/reopen and render in the pinned application with no candidate code imported.
                observer=scratch/('native-'+(edition or 'base')+'-'+name);observer.mkdir();observer.chmod(0o777);os.chown(observer,65534,65534)
                helper=scratch/'native_inspect.py'
                if not helper.exists():shutil.copy2('/tests/native_inspect.py',helper);helper.chmod(0o555)
                copyfile=observer/'input.docx';shutil.copyfile(path,copyfile);copyfile.chmod(0o644);os.chown(copyfile,65534,65534)
                try:
                    proc=run_candidate(['/usr/bin/python3',str(helper),str(copyfile),str(observer)],timeout=85,cwd=observer,env={**os.environ,'HOME':str(observer),'TMPDIR':str(observer)})
                    obs=candidate_json(observer/'observation.json'); native[key]=obs
                    add(16,obs['initial']==obs['reopened'] and obs['initial']['tables']==len(actual.xpath('//w:tbl',namespaces=NS)),label+' native Writer saved ODT and reopened state '+str({k:v for k,v in obs['initial'].items() if k not in ['text','table_texts']}))
                    render=pdfinfo(observer/'render.pdf');rerender=pdfinfo(observer/'rerender.pdf')
                    add(18,key in pdfs and [normtext(t) for t in render['texts']]==[normtext(t) for t in pdfs.get(key,{}).get('texts',[])],label+' independent Writer rendering page-text matches delivered '+name+'.pdf')
                    add(16,[normtext(t) for t in render['texts']]==[normtext(t) for t in rerender['texts']] and not render['bad_boxes'] and not render['overlaps'],label+' save/reopen render stable, every page rasterized')
                except CandidateFailure as e:add(16,False,label+' native reopen: '+str(e));add(18,False,label+' native render: '+str(e))
            if (edition,'clean') in docs and (edition,'pending_review') in docs:
                review=project(docs[(edition,'pending_review')],{k:'pending' for k in final},False)
                add(14,textlist(review)==textlist(docs[(edition,'clean')]),str(dest)+' review projected to original pending content equals clean scientific+editorial semantics')
            else:add(14,False,str(dest)+' both native documents required')
            # Complete dependency closure is global; check reports against independently resolved public decisions.
            for fn in ['decisions.json','disposition.json','editorial_engineering.json']:
                report=reports[(edition,fn)];rows=[r for r in rows_in(report) if 'author' in r];by={str(r['id']):r for r in rows}
                ok=set(by)==set(final) and all(by[k].get('base_decision')==base[k] and by[k].get('decision',by[k].get('final_decision'))==final[k] for k in final)
                add(1,ok,str(dest/fn)+' complete base/final closure expected='+str(final))
                chains=ok and all(('dependency_chain' in by[k] or 'requires_accepted' in by[k]) and by[k].get('author')==records[k]['author'] for k in final)
                add(17,chains,str(dest/fn)+' base, dependencies, final, author and object evidence')
                if fn!='editorial_engineering.json':
                    add(17,chains and all(by[k].get('location') for k in final),str(dest/fn)+' body or table row/column locations')
            audit=reports[(edition,'resolution_audit.json')]
            serialized=json.dumps(audit,ensure_ascii=False)
            conflictids=[x['id'] for t in merged if t['conflict'] for x in t['winners']]
            add(4,audit is not None and all(k in serialized for k in conflictids) and bool(re.search('conflict|unresolved|preserve',serialized,re.I)),str(dest/'resolution_audit.json')+' conflict candidates '+str(conflictids))
            add(3,audit is not None and all(x['id'] in serialized for t in merged if not t['conflict'] for x in t['winners']),str(dest/'resolution_audit.json')+' applied transaction IDs')
            report=reports[(edition,'execution_report.json')]
            valid=isinstance(report,dict)
            reptext=json.dumps(report,ensure_ascii=False)
            inputs={str(p.relative_to(ROOT)):digest(p) for p in ROOT.rglob('*') if p.is_file()}
            add(20,valid and all(v in reptext for v in inputs.values()) and json.loads((ROOT/'work_order.json').read_text())['edition'] in reptext,str(dest/'execution_report.json')+' actual public input hashes and edition')
            for fn in ['clean.docx','pending_review.docx','clean.pdf','pending_review.pdf','decisions.json','disposition.json','resolution_audit.json','editorial_engineering.json']:
                p=dest/fn;add(20,valid and p.is_file() and digest(p) in reptext,str(p)+' current output SHA256 receipt')
            add(20,valid and '7.4.7.2' in reptext and bool(re.search('command|render',reptext)) and bool(re.search('reopen|native',reptext)),str(dest/'execution_report.json')+' native tool version/command/save/reopen evidence')
        for name in ['clean','pending_review']:
            key=('incremental',name)
            add(15,key in docs and textlist(docs.get(key,expected[key]))==textlist(expected[key]),'/app/out/incremental/'+name+'.docx late cover note with same disposition and no new scientific table')
            add(15,key in pdfs and ('',name) in pdfs and pdfs[key]['texts']!=pdfs[('',name)]['texts'],'/app/out/incremental/'+name+'.pdf separately rendered, not reused baseline')
        # Native pending run boundaries and negative edits are observed, not simply read from a claimed report.
        for key,d in docs.items():
            want=expected[key]
            add(5,native_ids(d)==native_ids(want),str(key)+' actual unknown/Guest authorization remains pending; unauthorized native actions absent')
        # Public entry point must actually rebuild from read-only public inputs twice.
        submission=Path('/app/submission'); entry=submission/'run.sh'
        if not entry.is_file():add(19,False,'missing /app/submission/run.sh')
        else:
            snapshot=scratch/'delivered';shutil.copytree(out,snapshot)
            code=scratch/'source';shutil.copytree(submission,code)
            for p in [code,*code.rglob('*')]:
                if p.is_symlink():raise CandidateFailure('Source symlink not permitted in rebuild fixture')
                os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
            os.chmod('/app',0o1777)
            for p in [out,*out.rglob('*')]:os.chown(p,65534,65534)
            signatures=[]
            for run in range(2):
                try:
                    # An exit-zero no-op must not inherit transferred output files.
                    if out.exists():shutil.rmtree(out)
                    result=run_candidate(['bash',str(code/'run.sh')],timeout=150,cwd=code,env={**os.environ,'HOME':str(code),'TMPDIR':'/tmp'})
                    signature={};complete=True
                    for (edition,name),want in expected.items():
                        path=out/edition/(name+'.docx');d=loadxml(path)
                        ok=textlist(d)==textlist(want) and native_ids(d)==native_ids(want)
                        add(19,ok,'offline CLI run '+str(run+1)+' '+str(path)+' expected normal/boundary native semantics')
                        signature[(edition,name)]=(textlist(d),native_ids(d))
                        for fn in json.loads((ROOT/'work_order.json').read_text())['required_outputs']:
                            complete &= (out/edition/fn).is_file()
                        rebuilt_pdf=pdfinfo(out/edition/(name+'.pdf'))
                        old_pdf=pdfs.get((edition,name))
                        add(19,old_pdf is not None and [normtext(t) for t in rebuilt_pdf['texts']]==[normtext(t) for t in old_pdf['texts']],
                            'fresh offline CLI run '+str(run+1)+' '+str(path.with_suffix('.pdf'))+' searchable page content equals delivered PDF')
                        for report_name in ['disposition.json','decisions.json','resolution_audit.json','editorial_engineering.json','execution_report.json']:
                            rebuilt_report=candidate_json(out/edition/report_name)
                            add(19,isinstance(rebuilt_report,(dict,list)),'fresh offline CLI run '+str(run+1)+' '+str(out/edition/report_name)+' valid JSON')
                    add(19,complete,'offline CLI run '+str(run+1)+' complete nine-file deliverables per edition')
                    signatures.append(signature)
                except CandidateFailure as e:
                    add(19,False,'offline CLI command bash '+str(code/'run.sh')+' run '+str(run+1)+': '+str(e));break
            add(13,len(signatures)==2 and signatures[0]==signatures[1],'two actual public no-argument rebuilds: no accumulated notes or changed scientific text')
            # Restore delivered files; scoring above always describes originally transferred artifacts.
            if out.exists():shutil.rmtree(out)
            shutil.copytree(snapshot,out)
    except CandidateFailure as exc:
        # A source/artifact-level failure is earned, but does not erase independent samples.
        for i in range(1,21):
            if not samples[i]:add(i,False,str(exc))
    except Exception as exc:
        errors.append({'error':str(exc),'traceback':traceback.format_exc()})
    for i,weight in enumerate(WEIGHTS,1):
        evidence=samples[i] or [(False,'Required candidate evidence absent')]
        n=sum(ok for ok,msg in evidence);den=len(evidence)
        # Closure/unique per-object matching are global obligations.
        ratio=(1.0 if n==den else 0.0) if i in [1,3] else n/den
        points=weight*ratio;rid='A06-3-C'+str(i).zfill(2)
        checks.append({'id':rid,'rubric_id':rid,'max_points':weight,'points':points,'category':'boundary' if i in [4,6,10,15] else 'invalid' if i==5 else 'normal','outcome':'passed' if points==weight else 'failed','message':str(n)+'/'+str(den)+' public evidence samples; '+('global all-or-nothing' if i in [1,3] else 'independent evidence completion ratio'),'evidence':[{'passed':ok,'observation':msg} for ok,msg in evidence]})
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
