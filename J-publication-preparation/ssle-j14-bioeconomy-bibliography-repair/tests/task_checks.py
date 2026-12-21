"""Independent A07 checks. Public material defines the oracle; no solution import."""
from pathlib import Path
import collections,hashlib,json,math,os,re,shutil,signal,subprocess,tempfile,traceback,unicodedata,zipfile
from lxml import etree as E
from docx import Document
from docx.oxml.ns import qn
import fitz

from docx.opc.exceptions import PackageNotFoundError
INPUT=Path('/tests/inputs')
OUT=Path('/app/out')
WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M='http://schemas.openxmlformats.org/officeDocument/2006/math'
NS={'w':W,'m':M}
REQUIRED=['references_fixed.docx','references_fixed.pdf','bibliography.json','repair_log.json','execution_report.json','decisions.json','resolution_audit.json','editorial_engineering.json']


def n(s):
    return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def text(p):
    return ''.join(p._p.xpath('.//w:t/text()'))


def refs(d):
    found=False;result=[]
    for p in d.paragraphs:
        if text(p).strip()=='References':
            found=True;continue
        if found and p.style.name.startswith('Heading'):break
        if found and text(p).strip():result.append(p)
    return result


def body(d):
    result=[]
    for p in d.paragraphs:
        result.append(text(p))
        if text(p).strip()=='References':break
    return result


def parse_json(p):
    try:return json.loads(p.read_text())
    except (OSError,ValueError,UnicodeError):return None


def load_doc(p):
    try:return Document(p)
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,E.XMLSyntaxError,PackageNotFoundError):return None


def record_groups(m):
    groups=collections.defaultdict(list)
    for rec in json.loads((m/'reference_exports.json').read_text())['publisher_records']:
        groups[n(rec['citation'])].append(rec)
    return dict(groups)


def edges_for(d,groups):
    edges={}
    for i,p in enumerate(refs(d),1):
        stub=re.sub(r'^\s*\d+[. ]*','',text(p)).split('[missing')[0].strip()
        edges[str(i)]={k for k in groups if k.startswith(n(stub))}
    return edges


def matching(edges,forbidden=None):
    """Augmenting paths, independently of the supplied DFS reference."""
    right={}
    def augment(left,seen):
        for key in sorted(edges[left]):
            if (left,key)==forbidden or key in seen:continue
            seen.add(key)
            if key not in right or augment(right[key],seen):
                right[key]=left;return True
        return False
    for left in sorted(edges,key=lambda x:len(edges[x])):
        if not augment(left,set()):return None
    return {v:k for k,v in right.items()}


def audit_evidence(audit,groups,edges,assignment):
    """Resolve audit-local identity names through actual citations/capture IDs.

    No particular root keys or identity-label spelling is required. Numeric
    maps and per-entry row lists both express the same public obligations.
    """
    def nodes(x):
        yield x
        if isinstance(x,dict):
            for v in x.values():yield from nodes(v)
        elif isinstance(x,list):
            for v in x:yield from nodes(v)
    allnodes=list(nodes(audit))
    aliases={key:key for key in groups}
    for key,rs in groups.items():
        for r in rs:aliases[r['record_id']]=key
    def resolve(value):
        if not isinstance(value,str):return None
        return aliases.get(value) or aliases.get(n(value))
    def identities(value):
        return {resolve(s) for s in leaves(value) if resolve(s) is not None}
    # A node describing a single real identity may introduce any local ID.
    for _ in range(2):
        for node in allnodes:
            if not isinstance(node,dict):continue
            ids=identities(node)
            if len(ids)==1:
                key=next(iter(ids))
                for field,value in node.items():
                    if isinstance(value,str) and any(t in field.lower() for t in ['id','key','label']):
                        aliases.setdefault(value,key)
    matched={};relations={};unused=set();duplicate_seen=set()
    for node in allnodes:
        if isinstance(node,list):
            scalars=[s for s in node if isinstance(s,str)]
            for key,rs in groups.items():
                ids={r['record_id'] for r in rs}
                if len(ids)>1 and set(scalars)==ids:duplicate_seen.add(key)
        if not isinstance(node,dict):continue
        # Number -> identity maps and Number -> candidate-list maps.
        for field,value in node.items():
            ids=identities(value)
            if str(field) in assignment:
                if isinstance(value,str) and resolve(value):matched[str(field)]=resolve(value)
                if isinstance(value,list):relations[str(field)]=ids
            low=field.lower()
            if any(t in low for t in ['unused','unselected','excluded','uncited','not_adopted','未采用','未引用']):
                unused.update(ids)
            if any(t in low for t in ['duplicate','equivalent','captures','重复']):
                for key,rs in groups.items():
                    capture_ids={r['record_id'] for r in rs}
                    if len(capture_ids)>1 and capture_ids.issubset(set(leaves(value))):
                        duplicate_seen.add(key)
        number=None
        for field in ['number','manuscript_number','numeric_id','original_number','entry_number','reference_number']:
            if field in node and str(node[field]) in assignment:number=str(node[field]);break
        if number:
            for field,value in node.items():
                low=field.lower();ids=identities(value)
                if any(t in low for t in ['chosen','assigned','selected','final','match','identity','source_capture','source_evidence']) and len(ids)==1:
                    matched[number]=next(iter(ids))
                if any(t in low for t in ['candidate','domain','edge','competitive']):relations[number]=ids
        ids=identities(node)
        status=' '.join(str(node.get(k,'')) for k in ['status','decision','action','reason']).lower()
        if len(ids)==1 and any(t in status for t in ['unused','excluded','uncited','unselected','未采用']):unused.update(ids)
    return {'matching':matched==assignment,'candidate_relations':relations==edges,
            'unused':unused==set(groups)-set(assignment.values()),
            'duplicates':duplicate_seen=={k for k,rs in groups.items() if len(rs)>1}}


def oracle(m):
    groups=record_groups(m);d=Document(m/'bibliography_draft.docx');edges=edges_for(d,groups)
    assignment=matching(edges)
    unique=assignment is not None and all(matching(edges,(left,key)) is None for left,key in assignment.items())
    return d,groups,edges,assignment,unique


def identity_rows(d):
    if d is None:return []
    return [n(re.sub(r'^\s*\d+[. ]*','',text(p))) for p in refs(d)]


def leaves(x):
    if isinstance(x,dict):
        for k,v in x.items():
            yield str(k);yield from leaves(v)
    elif isinstance(x,list):
        for item in x:yield from leaves(item)
    elif isinstance(x,(str,int,float,bool)):yield str(x)


def content_semantics(d):
    if d is None:return None
    math=[E.tostring(x,method='c14n') for x in d._element.xpath('//*[local-name()="oMath"]')]
    vertical=[]
    for p in d.paragraphs:
        if text(p).strip()=='References':break
        for r in p._p.xpath('.//w:r[w:rPr/w:vertAlign]'):
            vertical.append((''.join(r.xpath('.//w:t/text()')),r.find('w:rPr/w:vertAlign',NS).get(qn('w:val'))))
    return math,vertical


def table_values(d):
    if d is None:return None
    return [[[text(p) for cell in row.cells for p in cell.paragraphs] for row in t.rows] for t in d.tables]


def images(p):
    try:
        with zipfile.ZipFile(p) as z:
            return sorted(hashlib.sha256(z.read(k)).hexdigest() for k in z.namelist() if k.startswith('word/media/'))
    except (OSError,zipfile.BadZipFile):return None


def child_identity():
    os.setgroups([]);os.setgid(65534);os.setuid(65534)


def run(args,cwd,timeout=240,env=None):
    """Never execute submitted code in the verifier process or as root."""
    log={'command':[str(a) for a in args],'cwd':str(cwd),'uid':65534,'gid':65534}
    with tempfile.TemporaryFile() as stdout,tempfile.TemporaryFile() as stderr:
        p=subprocess.Popen(args,cwd=cwd,stdout=stdout,stderr=stderr,preexec_fn=child_identity,start_new_session=True,env=env)
        try:p.wait(timeout=timeout);log['timeout']=False
        except subprocess.TimeoutExpired:
            os.killpg(p.pid,signal.SIGKILL);p.wait();log['timeout']=True
        log['returncode']=p.returncode
        for key,f in [('stdout',stdout),('stderr',stderr)]:
            f.seek(0,2);size=f.tell();f.seek(max(0,size-6000));log[key]=f.read().decode('utf-8','replace');log[key+'_bytes']=size
    return log


def owned_tree(root):
    for p in [root,*root.rglob('*')]:
        if p.is_symlink():raise ValueError('Candidate submission contains symlink')
        os.chown(p,65534,65534);os.chmod(p,0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)


def public_tree(root):
    for p in [root,*root.rglob('*')]:
        os.chmod(p,0o755 if p.is_dir() else 0o444)


def pdf_data(path):
    try:
        d=fitz.open(path)
        if not len(d):return None
        texts=[];bounds=[];pixels=[]
        for i,page in enumerate(d):
            texts.append(page.get_text())
            for b in page.get_text('dict')['blocks']:
                for line in b.get('lines',[]):
                    for s in line.get('spans',[]):
                        if s['text'].strip():bounds.append((i+1,list(s['bbox']),page.rect.width,page.rect.height,s['text'][:120]))
            pix=page.get_pixmap(matrix=fitz.Matrix(.5,.5));pixels.append(hashlib.sha256(pix.samples).hexdigest())
        d.close();return {'texts':texts,'bounds':bounds,'pixels':pixels}
    except (OSError,ValueError,RuntimeError):return None


def compact(s):
    # PDF may hyphenate line breaks. Preserve all publication symbols otherwise.
    return re.sub(r'\s+','',s).replace('\u00ad','').replace('\ufb01','fi').replace('\ufb02','fl')


def export_native(path,scratch):
    scratch.mkdir();os.chmod(scratch,0o755)
    copy=scratch/path.name;shutil.copy2(path,copy);os.chmod(copy,0o444)
    render=scratch/'render';render.mkdir();os.chown(render,65534,65534);os.chmod(render,0o755)
    profile=scratch/'profile';profile.mkdir();os.chown(profile,65534,65534);os.chmod(profile,0o755)
    cmd=['libreoffice','-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(render),str(copy)]
    log=run(cmd,scratch,180,dict(os.environ,HOME=str(profile)))
    return log,pdf_data(render/path.with_suffix('.pdf').name)


def has_unresolved(root):
    d=load_doc(root/'references_fixed.docx')
    files=[parse_json(root/f) for f in ['bibliography.json','resolution_audit.json','decisions.json']]
    # An unresolved response must explicitly retain evidence, not only return nonzero.
    report=' '.join(s for item in files for s in leaves(item)).lower()
    return d is not None and any('[missing' in text(p) for p in refs(d)) and any(word in report for word in ['unresolved','undetermined','未决','ambiguous'])


def run_replays(scratch,evidence):
    """Use only public no-argument run.sh, with writable owned app trees."""
    if not Path('/app/submission/run.sh').is_file() or any(p.is_symlink() for p in Path('/app/submission').rglob('*')):
        return {'normal':False,'repeat':False,'ambiguous':False,'empty':False}
    stored=scratch/'stored';stored.mkdir()
    # Keep delivered artifacts private while candidate runs from fresh public inputs.
    for name in ['out','submission','materials']:
        p=Path('/app')/name
        if p.exists():shutil.move(str(p),str(stored/name))
    result={}
    try:
        shutil.copytree(stored/'submission','/app/submission');owned_tree(Path('/app/submission'))
        for case in ['normal','repeat','ambiguous','empty']:
            for name in ['out','materials']:
                p=Path('/app')/name
                if p.exists():shutil.rmtree(p)
            shutil.copytree(INPUT,'/app/materials')
            materials=Path('/app/materials')
            if case=='repeat':
                pool=parse_json(materials/'reference_exports.json');pool['publisher_records'].reverse()
                (materials/'reference_exports.json').write_text(json.dumps(pool,ensure_ascii=False))
            elif case=='ambiguous':
                d=Document(materials/'bibliography_draft.docx');p=refs(d)[0]
                for node in list(p._p):
                    if node.tag!=qn('w:pPr'):p._p.remove(node)
                p.add_run('1 [missing bibliographic fields]');d.save(materials/'bibliography_draft.docx')
                _,gg,ee,aa,unique=oracle(materials)
                assert aa is not None and not unique and len(ee['1'])>1,'Ambiguity fixture failed to reach nonunique assignment'
            elif case=='empty':
                (materials/'reference_exports.json').write_text('{"publisher_records": []}')
                _,gg,ee,aa,unique=oracle(materials)
                assert not gg and aa is None and all(not x for x in ee.values()),'Empty-domain fixture not empty'
            public_tree(materials)
            Path('/app/out').mkdir();os.chown('/app/out',65534,65534);os.chmod('/app/out',0o755)
            home=scratch/('home-'+case);home.mkdir();os.chown(home,65534,65534);os.chmod(home,0o755)
            log=run(['/bin/bash','/app/submission/run.sh'],Path('/app/submission'),240,dict(os.environ,HOME=str(home),TMPDIR=str(home)))
            evidence.append({'case':case,**log})
            d=load_doc(OUT/'references_fixed.docx')
            if case in ['normal','repeat']:
                wanted=identity_rows(load_doc(stored/'out/references_fixed.docx'))
                got=identity_rows(d)
                result[case]=log['returncode']==0 and bool(wanted) and got==wanted and all((OUT/x).is_file() for x in REQUIRED) and all((OUT/'incremental'/x).is_file() for x in REQUIRED)
                if case=='repeat':
                    a=pdf_data(stored/'out/references_fixed.pdf');b=pdf_data(OUT/'references_fixed.pdf')
                    result[case]=result[case] and a is not None and b is not None and a['texts']==b['texts']
            elif case=='ambiguous':
                result[case]=has_unresolved(OUT) and d is not None and text(refs(d)[0])=='1 [missing bibliographic fields]'
            else:
                original=Document(materials/'bibliography_draft.docx')
                result[case]=has_unresolved(OUT) and d is not None and [text(p) for p in refs(d)]==[text(p) for p in refs(original)]
    finally:
        for name in ['out','submission','materials']:
            p=Path('/app')/name
            if p.exists():shutil.rmtree(p)
            if (stored/name).exists():shutil.move(str(stored/name),str(p))
    return result


def _evaluate_original(output_dir):
    checks=[];errors=[];samples=collections.defaultdict(list)
    def sample(c,ok,where,observation):
        samples[c].append({'ok':bool(ok),'location':str(where),'observation':observation})
    try:
        original,groups,edges,assignment,unique=oracle(INPUT)
        assert unique and assignment and len(assignment)==len(refs(original)), 'Public baseline must have a unique manuscript-covering injection'
        duplicate_groups=[{r['record_id'] for r in rs} for rs in groups.values() if len(rs)>1]
        assert duplicate_groups and all(len(g)>1 for g in duplicate_groups),'Baseline duplicate fixture must contain existing equivalent captures'
        fixture={'identities':[{'identity':key,'captures':[r['record_id'] for r in rs]} for key,rs in groups.items()],
                 'final_matching':assignment,'candidate_relations':{k:list(v) for k,v in edges.items()},
                 'unused_identities':list(set(groups)-set(assignment.values())),
                 'duplicate_groups':[list(x) for x in duplicate_groups]}
        assert all(audit_evidence(fixture,groups,edges,assignment).values()),'Audit parser must recognize actual baseline groups and injection'
        labels={key:'identity-'+str(i) for i,key in enumerate(groups)}
        alternative={'catalog':[{'id':labels[key],'captures':[r['record_id'] for r in rs]} for key,rs in groups.items()],
                     'assignments':[{'number':int(k),'chosen':labels[key],'candidates':[labels[x] for x in edges[k]]} for k,key in assignment.items()],
                     'unused':[labels[x] for x in set(groups)-set(assignment.values())],
                     'duplicate_groups':[list(x) for x in duplicate_groups]}
        assert all(audit_evidence(alternative,groups,edges,assignment).values()),'Audit parser must accept local identity names and per-entry row lists'
        for invalid in [None,[],42,{'final_matching':assignment,'candidate_relations':{'1':[{}]},'unused_identities':[{}],'duplicate_groups':[{}]}]:
            assert not all(audit_evidence(invalid,groups,edges,assignment).values()),'Malformed audit must fail obligations without a parser exception'
        expected=[assignment[str(i)] for i in range(1,len(assignment)+1)]
        raw=[text(p) for p in refs(original)]
        versions=[OUT,OUT/'incremental']
        delivered=[]
        amendment=parse_json(INPUT/'late_amendment.json')['front_matter']
        with tempfile.TemporaryDirectory(prefix='a07-independent-') as temp:
            scratch=Path(temp);os.chmod(scratch,0o755)
            for v,root in enumerate(versions):
                doc=load_doc(root/'references_fixed.docx');delivered.append(doc)
                rps=refs(doc) if doc else [];actual=[text(p) for p in rps];identities=identity_rows(doc)
                sample(1,identities==expected,root/'references_fixed.docx',{'global_unique':unique,'matched':sum(a==b for a,b in zip(identities,expected)),'required':len(expected),'actual_count':len(actual)})
                ambiguous=[int(k)-1 for k,val in edges.items() if len(val)>1]
                sample(2,len(actual)==len(expected) and all(i<len(identities) and identities[i]==expected[i] for i in ambiguous),root/'References',{'locally_ambiguous_numbers':[i+1 for i in ambiguous],'unused_identities':len(groups)-len(expected),'no_forced_exhaustion':len(actual)==len(expected)})
                for i,key in enumerate(expected):
                    got=actual[i] if i<len(actual) else None
                    unnumbered=re.sub(r'^\s*\d+[. ]*','',got) if got is not None else None
                    captures=[r['citation'] for r in groups[key]]
                    sample(3,unnumbered in captures,root/('References/'+str(i+1)),{'verbatim_single_capture':unnumbered in captures,'observed':got})
                    sample(4,got is not None and re.match(r'^\s*'+str(i+1)+r'(?:[. ]|$)',got) is not None and n(unnumbered)==key,root/('References/'+str(i+1)),{'original_number':i+1,'observed':got})
                    if '[missing' not in raw[i]:sample(6,got==raw[i],root/('References/'+str(i+1)),{'before':raw[i],'after':got})
                    if not any(re.search(r'\bdoi\s*:',r['citation'],re.I) for r in groups[key]):
                        sample(8,got is not None and not re.search(r'\bdoi\s*:',got,re.I),root/('References/'+str(i+1)),{'source_has_no_doi':True,'observed':got})
                    sample(13,unnumbered in captures,root/('References/'+str(i+1)),{'normalization_not_used_for_display':unnumbered in captures})
                sample(5,len(identities)==len(expected) and len(set(identities))==len(expected) and set(identities)==set(expected),root/'References',{'identity_count':len(set(identities)),'manuscript_count':len(expected)})
                wanted_body=body(original)
                got_body=body(doc) if doc else []
                if v==1:
                    sample(15,bool(got_body) and got_body[0]==amendment,root/'paragraph 1',{'expected_editorial_note':amendment,'actual_first':got_body[:1]})
                    if got_body and got_body[0]==amendment:got_body=got_body[1:]
                sample(9,got_body==wanted_body,root/'body before References',{'source_paragraphs':len(wanted_body),'output_paragraphs':len(got_body),'first_mismatch':next((i for i,(a,b) in enumerate(zip(wanted_body,got_body)) if a!=b),None)})
                sample(4,re.findall(r'\[[0-9, –-]+\]','\n'.join(got_body))==re.findall(r'\[[0-9, –-]+\]','\n'.join(wanted_body)) and bool(doc),root/'body citations',{'citation_sequences_preserved':bool(doc) and got_body==wanted_body})
                sample(10,doc is not None and table_values(doc)==table_values(original),root/'native tables',{'source_tables':len(original.tables),'actual_tables':len(doc.tables) if doc else 0})
                sample(10,doc is not None and images(root/'references_fixed.docx')==images(INPUT/'bibliography_draft.docx'),root/'word/media',{'source_image_parts':len(images(INPUT/'bibliography_draft.docx')),'actual_image_parts':len(images(root/'references_fixed.docx') or [])})
                sample(11,doc is not None and content_semantics(doc)==content_semantics(original),root/'math and vertical align runs',{'source_math_and_supsub_counts':[len(x) for x in content_semantics(original)],'actual_counts':[len(x) for x in content_semantics(doc)] if doc else []})
                if doc:
                    st=doc.styles['Normal'];f=st.font;pf=st.paragraph_format
                    sample(12,f.name=='DejaVu Serif' and f.size is not None and abs(f.size.pt-11)<=.2 and pf.line_spacing==2,root/'styles/Normal',{'font':f.name,'pt':f.size.pt if f.size else None,'spacing':pf.line_spacing})
                    for i,s in enumerate(doc.sections):
                        dims=[x.cm if x is not None else None for x in [s.page_width,s.page_height]]
                        margins=[getattr(s,name).mm if getattr(s,name) is not None else None for name in ['top_margin','bottom_margin','left_margin','right_margin']]
                        valid=all(x is not None for x in dims+margins) and abs(dims[0]-21)<=.1 and abs(dims[1]-29.7)<=.1 and all(abs(x-25)<=1 for x in margins) and s._sectPr.find(qn('w:lnNumType')) is not None
                        sample(12,valid,root/('section '+str(i+1)),{'page_cm':dims,'margins_mm':margins,'native_line_numbers':s._sectPr.find(qn('w:lnNumType')) is not None})
                    for i,p in enumerate(rps,1):
                        pp=p.paragraph_format;sp=p.style.paragraph_format
                        left=pp.left_indent if pp.left_indent is not None else sp.left_indent
                        first=pp.first_line_indent if pp.first_line_indent is not None else sp.first_line_indent
                        sample(12,left is not None and first is not None and left>0 and first<0 and bool(p.runs),root/('References/'+str(i)),{'style':p.style.name,'left_indent':left,'first_line_indent':first,'native_text_runs':len(p.runs)})
                    for ti,t in enumerate(doc.tables):
                        for row in t.rows:
                            for cell in row.cells:
                                for p in cell.paragraphs:
                                    for r in p.runs:
                                        size=r.font.size or p.style.font.size or f.size
                                        sample(12,size is not None and size.pt>=9,root/('table '+str(ti+1)),{'effective_run_size':size.pt if size else None})
                else:sample(12,False,root/'references_fixed.docx','Native document missing or malformed')
                pdf=pdf_data(root/'references_fixed.pdf')
                sample(14,pdf is not None,root/'references_fixed.pdf',{'rendered_pages':len(pdf['texts']) if pdf else 0})
                if pdf:
                    combined=compact(''.join(pdf['texts']))
                    for i,p in enumerate(rps,1):
                        sample(14,compact(text(p)) in combined,root/('PDF References/'+str(i)),{'full_entry_searchable':compact(text(p)) in combined,'entry_length':len(text(p))})
                    bad=[x for x in pdf['bounds'] if x[1][0]<-1 or x[1][1]<-1 or x[1][2]>x[2]+1 or x[1][3]>x[3]+1]
                    sample(14,not bad,root/'PDF page bounding boxes',{'out_of_page_spans':bad[:12],'rendered_pixel_pages':len(pdf['pixels'])})
                if doc:
                    log,reopened=export_native(root/'references_fixed.docx',scratch/('reopen-'+str(v)))
                    sample(18,log['returncode']==0 and pdf is not None and reopened is not None and pdf['texts']==reopened['texts'],root/'references_fixed.docx -> Writer PDF',{'native_command':log,'delivered_pages':len(pdf['texts']) if pdf else 0,'reopened_pages':len(reopened['texts']) if reopened else 0,'same_page_text':pdf is not None and reopened is not None and pdf['texts']==reopened['texts']})
                else:sample(18,False,root/'references_fixed.docx','Missing native source')
                bib=parse_json(root/'bibliography.json');dec=parse_json(root/'decisions.json');audit=parse_json(root/'resolution_audit.json');repair=parse_json(root/'repair_log.json');report=parse_json(root/'execution_report.json');engineering=parse_json(root/'editorial_engineering.json')
                sample(3,bib is not None and all(key in set(n(s) for s in leaves(bib)) or any(key in n(s) for s in leaves(bib)) for key in expected),root/'bibliography.json',{'bibliography_identity_evidence_present':bib is not None})
                sample(16,audit is not None,root/'resolution_audit.json',{'valid_json':audit is not None})
                if audit is not None:
                    strings=set(leaves(audit));normstrings={n(s) for s in strings}
                    for key,rs in groups.items():
                        sample(16,all(r['record_id'] in strings for r in rs),root/'resolution_audit.json identities',{'capture_ids':[r['record_id'] for r in rs],'normalized_identity_recomputed_from_public_captures':key})
                    observed=audit_evidence(audit,groups,edges,assignment)
                    sample(16,all(observed.values()),root/'resolution_audit.json structured matching, edges, unused, duplicates',{'recomputed_obligations':observed,'expected_assigned':len(expected),'expected_unused':len(groups)-len(expected),'expected_duplicate_groups':len(duplicate_groups)})
                changes=[i for i,s in enumerate(raw) if '[missing' in s]
                repair_strings=set(leaves(repair));dec_strings=set(leaves(dec))
                for i in changes:
                    sample(17,raw[i] in repair_strings and i<len(actual) and actual[i] in repair_strings,root/('repair_log.json entry '+str(i+1)),{'source_before':raw[i],'actual_after':actual[i] if i<len(actual) else None})
                sample(17,dec is not None and all(raw[i] in dec_strings for i in range(len(raw))),root/'decisions.json',{'source_evidence_entries':sum(s in dec_strings for s in raw),'required':len(raw)})
                sample(12,engineering is not None,root/'editorial_engineering.json',{'engineering_report_present':engineering is not None})
                report_strings=set(leaves(report))
                input_ok=report is not None and all(digest(p) in report_strings for p in INPUT.rglob('*') if p.is_file())
                output_ok=report is not None and all((root/name).is_file() and digest(root/name) in report_strings for name in REQUIRED if name!='execution_report.json')
                manifest_ok=report is not None and any('libreoffice' in s.lower() for s in report_strings) and any('7.4.7.2' in s for s in report_strings) and any('10.1371/journal.pone.0308713' in s for s in report_strings)
                sample(20,input_ok,root/'execution_report.json input hashes',{'all_baked_input_hashes_found':input_ok})
                sample(20,output_ok,root/'execution_report.json output hashes',{'all_seven_output_hashes_found':output_ok})
                sample(20,manifest_ok,root/'execution_report.json command/source manifest',{'native_command_version_source_present':manifest_ok})
            sample(15,delivered[0] is not None and delivered[1] is not None and identity_rows(delivered[0])==identity_rows(delivered[1]),OUT/'incremental/References',{'baseline_count':len(identity_rows(delivered[0])),'incremental_count':len(identity_rows(delivered[1]))})
            replay_evidence=[]
            replay=run_replays(scratch,replay_evidence)
            (Path(output_dir)/'candidate-executions.json').write_text(json.dumps(replay_evidence,ensure_ascii=False,indent=2))
            sample(19,replay.get('normal',False),'/app/submission/run.sh normal clean rebuild',{'result':replay.get('normal',False),'commands_file':'candidate-executions.json','fresh_original_inputs':True,'no_argument_public_interface':True})
            sample(19,replay.get('repeat',False),'/app/submission/run.sh repeated reversed-catalog rebuild',{'result':replay.get('repeat',False),'commands_file':'candidate-executions.json','catalog_order_reversed':True,'fresh_outputs':True})
            sample(7,replay.get('ambiguous',False),'/app/submission/run.sh ambiguous first-entry fixture',{'result':replay.get('ambiguous',False),'precondition':'all identities compatible with first damaged entry; multiple complete injections independently established','commands_file':'candidate-executions.json'})
            sample(8,replay.get('empty',False),'/app/submission/run.sh empty candidate-domain fixture',{'result':replay.get('empty',False),'precondition':'zero captures; all candidate domains empty independently established','commands_file':'candidate-executions.json'})
    except Exception as exc:
        errors.append({'error':type(exc).__name__+': '+str(exc),'traceback':traceback.format_exc()})
    for c,weight in enumerate(WEIGHTS,1):
        ss=samples[c]
        numerator=sum(x['ok'] for x in ss);denominator=len(ss)
        global_check=c in [1,2,5,7,16,19]
        fraction=(float(numerator==denominator and denominator>0) if global_check else numerator/denominator if denominator else 0)
        points=weight*fraction;rid='A07-1-C%02d'%c
        checks.append({'id':rid,'rubric_id':rid,'max_points':weight,'points':points,'category':'boundary' if c==7 else 'invalid' if c==8 else 'normal','outcome':'passed' if points==weight else 'failed','message':f'{numerator}/{denominator} evidence samples; '+('global obligation, all required' if global_check else 'independent objects proportional'),'evidence':[{'aggregation':'all-or-nothing global obligation' if global_check else 'completed independent objects / required objects','numerator':numerator,'denominator':denominator},*ss] if ss else [{'location':'/app/out','observation':'Required objects unavailable; no credit'}]})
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
