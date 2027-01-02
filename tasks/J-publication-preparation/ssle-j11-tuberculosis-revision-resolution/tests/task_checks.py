import collections,copy,hashlib,json,os,re,shutil,subprocess,tempfile,traceback,zipfile
from pathlib import Path
from lxml import etree as E
from docx import Document
import fitz
from verifier_runtime import CandidateFailure,run_candidate,candidate_json

INPUT=Path('/tests/inputs')
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS={'w':W,'m':'http://schemas.openxmlformats.org/officeDocument/2006/math'}
def q(n):return '{'+W+'}'+n
def js(n):return json.loads((INPUT/n).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def text(n):return ''.join(n.xpath('.//w:t/text()|.//w:delText/text()',namespaces=NS))
def visible(n):return ''.join(n.xpath('.//w:t/text()',namespaces=NS))
def load_doc(p):
    try:
        with zipfile.ZipFile(p) as z:
            root=E.fromstring(z.read('word/document.xml'))
            return root,{n:z.read(n) for n in z.namelist() if n.startswith('word/media/')},z.read('word/styles.xml')
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,E.XMLSyntaxError) as exc:raise CandidateFailure('Invalid DOCX '+str(p)+': '+str(exc))
def docroot(p):return load_doc(p)[0]
def atoms(n):
    # Meaning-bearing leaves, not layout/run splitting or ZIP serialization.
    ans=[]
    for x in n.iter():
        tag=E.QName(x).localname
        if x.tag in [q('t'),q('delText')]:ans.append(('text',x.text or ''))
        elif tag in ['instrText','fldSimple','fldChar','footnoteReference','endnoteReference','blip']:
            ans.append((tag,x.text or '',tuple(sorted((E.QName(k).localname,v) for k,v in x.attrib.items()))))
        elif tag=='oMath':ans.append(('math',re.sub(r'\s+','', ''.join(x.itertext()))))
    # Coalesce adjacent text fragments so run-local equivalent implementations pass.
    out=[]
    for a in ans:
        if out and a[0]=='text' and out[-1][0]=='text':out[-1]=('text',out[-1][1]+a[1])
        else:out.append(a)
    return out

def oracle():
    source=docroot(INPUT/'reviewed.docx');policy=js('review_authorizations.json');deps=js('revision_dependencies.json')['requires_accepted']
    groups=collections.defaultdict(list)
    for n in source.xpath('//w:ins|//w:del',namespaces=NS):groups[n.get(q('id'))].append(n)
    base={};locations={};authors={}
    for k,ns in groups.items():
        authors[k]=ns[0].get(q('author'));p=ns[0]
        while p.tag!=q('p'):p=p.getparent()
        veto=any(v in text(p) for v in policy['protected_contexts'])
        base[k]='reject' if veto else policy['roles'].get(authors[k],'pending');locations[k]=source.getroottree().getpath(p)
    # Compute grounded acceptances, then propagate rejection to fixed point.
    rejected={k for k,v in base.items() if v=='reject'}
    while True:
        more={k for k in base if any(d in rejected for d in deps.get(k,[]))}
        if more<=rejected:break
        rejected|=more
    accepted=set()
    while True:
        more={k for k in base if base[k]=='accept' and k not in rejected and all(d in accepted for d in deps.get(k,[]))}
        if more<=accepted:break
        accepted|=more
    final={k:'reject' if k in rejected else 'accept' if k in accepted else 'pending' for k in base}
    # Validate that public fixtures actually reach the intended table, pending and conflict cases.
    assert len(source.xpath('//w:tbl',namespaces=NS))==7
    assert any(n.xpath('ancestor::w:tc',namespaces=NS) for n in groups['116'])
    assert final['110']=='reject' and final['113']=='pending' and final['116']=='reject'
    body=source.find(q('body'));paras=[n for n in body if n.tag==q('p')]
    buckets=collections.defaultdict(list)
    for tx in js('editor_transactions.json')['transactions']:
        anchor=tx['anchor'];matches=[i for i,p in enumerate(paras) if visible(p).startswith(anchor['prefix']) and (not anchor.get('suffix') or visible(p).endswith(anchor['suffix']))]
        if len(matches)>1 and 'occurrence' in anchor:matches=[matches[anchor['occurrence']]]
        assert len(matches)==1,('invalid baked transaction fixture',tx['id'],matches)
        buckets[(matches[0],tx['field'])].append(tx)
    transactions=[]
    for (idx,field),txs in buckets.items():
        eligible=[t for t in txs if t['review_state']=='approved'];top=max([t['authority'] for t in eligible],default=None)
        best=[t for t in eligible if t['authority']==top];values={json.dumps(t['value'],sort_keys=True) for t in best}
        transactions.append({'idx':idx,'field':field,'candidates':txs,'conflict':len(values)>1,'value':best[0]['value'] if len(values)==1 else None,'path':source.getroottree().getpath(paras[idx])})
    assert any(t['conflict'] for t in transactions)
    return source,groups,base,final,locations,authors,deps,transactions

def resolved(source,final,review):
    r=copy.deepcopy(source)
    for n in list(r.xpath('//w:ins|//w:del',namespaces=NS)):
        d=final[n.get(q('id'))]
        if review and d=='pending':continue
        keep=(n.tag==q('ins') and d=='accept') or (n.tag==q('del') and d!='accept')
        par=n.getparent();at=par.index(n)
        if keep:
            for child in list(n):
                for x in child.iter(q('delText')):x.tag=q('t')
                par.insert(at,child);at+=1
        par.remove(n)
    return r

def expected(source,final,txs,review,incremental):
    r=resolved(source,final,review);body=r.find(q('body'));paras=[p for p in body if p.tag==q('p')]
    for t in txs:
        if t['field']=='editorial_note' and t['value'] is not None:
            p=E.Element(q('p'));run=E.SubElement(p,q('r'));E.SubElement(run,q('t')).text=t['value'];paras[t['idx']].addprevious(p)
    if incremental:
        note=js('late_amendment.json')['front_matter'];p=E.Element(q('p'));E.SubElement(E.SubElement(p,q('r')),q('t')).text=note;body.insert(0,p)
    return r

def blocks(root):return [n for n in root.find(q('body')) if n.tag in (q('p'),q('tbl'))]
def sem(root):return [(E.QName(n).localname,atoms(n)) for n in blocks(root)]
def decision_rows(obj):
    found={}
    def walk(x):
        if isinstance(x,dict):
            ident=x.get('id',x.get('revision_id'))
            if str(ident).isdigit() and ('decision' in x or 'final_decision' in x):found[str(ident)]=x
            for v in x.values():walk(v)
        elif isinstance(x,list):
            for v in x:walk(v)
    walk(obj);return found

def norm_dec(v):return {'accepted':'accept','rejected':'reject'}.get(v,v) if isinstance(v,str) else None
def pdf_data(p):
    try:
        with fitz.open(p) as d:
            if not len(d):raise CandidateFailure('Empty PDF '+str(p))
            texts=[pg.get_text() for pg in d];bad=[];overlap=[]
            for pg in d:
                words=pg.get_text('words')
                for a in words:
                    if a[0]<-1 or a[1]<-1 or a[2]>pg.rect.width+1 or a[3]>pg.rect.height+1:bad.append((pg.number,a[:5]))
                # Actual intersecting glyph spans are checked rather than private pagination.
                spans=[s for b in pg.get_text('dict')['blocks'] if 'lines' in b for line in b['lines'] for s in line['spans'] if s['text'].strip()]
                for i,s in enumerate(spans):
                    box=fitz.Rect(s['bbox'])
                    for t in spans[i+1:]:
                        other=fitz.Rect(t['bbox']);inter=box & other
                        if not inter.is_empty and inter.get_area()>min(box.get_area(),other.get_area())*.65 and s['text']!=t['text']:
                            overlap.append((pg.number,s['text'][:60],t['text'][:60]))
            return {'texts':texts,'bad':bad,'overlap':overlap,'pages':len(d)}
    except (OSError,ValueError,RuntimeError) as exc:raise CandidateFailure('Invalid PDF '+str(p)+': '+str(exc))

def native(path,scratch):
    pdf=scratch/(path.parent.name+'-'+path.stem+'.pdf')
    cmd=['/usr/bin/python3','/tests/native_probe.py',str(path),str(pdf)]
    # Writer can initialize shared extension caches; do not inherit the private-log umask.
    p=subprocess.run(cmd,capture_output=True,text=True,timeout=90,umask=0o022)
    if p.returncode:raise RuntimeError('Native verifier command '+repr(cmd)+' exit='+str(p.returncode)+' stdout='+p.stdout[-1000:]+' stderr='+p.stderr[-2000:])
    return json.loads(p.stdout),pdf_data(pdf)

def _evaluate_original(output_dir):
    checks=[];errors=[];samples={i:[] for i in range(1,21)}
    def record(i,ok,msg):samples[i].append((bool(ok),str(msg)))
    try:
        source,groups,base,final,locations,authors,deps,txs=oracle()
        original_media=load_doc(INPUT/'reviewed.docx')[1]
        def safe_json(p):
            try:return candidate_json(p)
            except CandidateFailure:return None
        out=Path('/app/out');submission=Path('/app/submission');native_results={};roots={};pdfs={}
        scratch=Path(tempfile.mkdtemp(prefix='native-score-'))
        expected_dir=scratch/'oracle';expected_dir.mkdir()
        for variant in ('','incremental'):
            folder=out/variant
            for name,review in [('clean',False),('pending_review',True)]:
                path=folder/(name+'.docx');key=(variant,name);exp=expected(source,final,txs,review,bool(variant))
                try:r,media,styles=load_doc(path);roots[key]=r
                except CandidateFailure as exc:
                    for i in [2,3,4,5,6,7,8,9 if not review else 10,11,12,13,14,15,16,18]:record(i,False,str(exc))
                    continue
                actual_blocks=blocks(r);expected_blocks=blocks(exp)
                # Alignment is by ordered semantic object, not arbitrary substring occurrence.
                match=len(actual_blocks)==len(expected_blocks)
                pairs=list(zip(actual_blocks,expected_blocks)) if match else []
                for j,(a,b) in enumerate(pairs):
                    if b.tag==q('tbl'):
                        ac=a.xpath('./w:tr/w:tc',namespaces=NS);bc=b.xpath('./w:tr/w:tc',namespaces=NS)
                        record(8,a.tag==q('tbl') and len(ac)==len(bc) and all(atoms(x)==atoms(y) for x,y in zip(ac,bc)),f'{path}: table object {j}, {len(ac)}/{len(bc)} cells')
                    else:
                        record(7,atoms(a)==atoms(b),f'{path}: paragraph object {j}, run-local semantics and fields')
                if not match:
                    for i in [7,8]:record(i,False,f'{path}: object count {len(actual_blocks)}/{len(expected_blocks)}')
                # Pair identities and context for every native revision.
                for k,ns in groups.items():
                    got=r.xpath('//w:ins[@w:id=$id]|//w:del[@w:id=$id]',namespaces=NS,id=k)
                    should=review and final[k]=='pending'
                    ok=(len(got)==len(ns) and all(x.tag==y.tag and x.get(q('author'))==y.get(q('author')) and atoms(x)==atoms(y) for x,y in zip(got,ns))) if should else not got
                    record(2,ok,f'{path}: revision {k}, action={final[k]}, wrappers={len(got)} expected={len(ns) if should else 0}')
                    if should:record(10,ok and any(text(n.getparent()) in text(r) for n in got),f'{path}: pending identity {k}, author={authors[k]}, context={locations[k]}')
                if not review:record(9,not r.xpath('//w:ins|//w:del',namespaces=NS) and sem(r)==sem(exp),f'{path}: clean text and zero native revisions')
                # Transaction-bearing original paragraphs are located by ordered expected text.
                ep=[p for p in exp.find(q('body')) if p.tag==q('p')];ap=[p for p in r.find(q('body')) if p.tag==q('p')]
                origin=resolved(source,final,review);original_paras=[p for p in origin.find(q('body')) if p.tag==q('p')]
                for t in txs:
                    target=visible(original_paras[t['idx']]);indices=[j for j,p in enumerate(ep) if visible(p)==target]
                    assert len(indices)==1,('oracle transaction context',t)
                    j=indices[0];host=ap[j] if j<len(ap) else None
                    if t['field']=='editorial_note':
                        val=t['value'];ok=(host is not None and visible(host)==target)
                        if val is not None:ok=ok and j>0 and visible(ap[j-1])==val
                        else:ok=ok and (j==0 or visible(ap[j-1])==visible(ep[j-1]))
                        record(3,ok,f'{path}: anchor {t["idx"]}, editorial_note winner/conflict')
                        record(11,ok,f'{path}: standalone editorial paragraph at anchor {t["idx"]}')
                        record(13,ok and len(ap)==len(ep),f'{path}: per-anchor once-only insertion {t["idx"]}')
                        if t['conflict']:record(4,ok,f'{path}: conflict anchor {t["idx"]} preserves baseline')
                    else:
                        ppr=host.find(q('pPr')) if host is not None else None
                        x=ppr.find(q('keepNext' if t['field']=='keep_with_next' else 'pageBreakBefore')) if ppr is not None else None
                        value=x is not None and x.get(q('val'),'true') not in ['0','false','off']
                        record(3,value==t['value'],f'{path}: property {t["field"]} at anchor {t["idx"]}')
                        record(6,value==t['value'],f'{path}: independent pagination at anchor {t["idx"]}')
                forbidden=[t['value'] for item in txs for t in item['candidates'] if t['review_state']=='pending']
                record(5,not any(v in text(r) for v in forbidden),f'{path}: pending transaction text excluded')
                record(12,media==original_media and sem(r)==sem(exp),f'{path}: scientific object sequence, math, fields, citations and {len(media)} media')
                try:
                    nr,pdf=native(path,scratch);native_results[key]=nr
                    oracle_path=expected_dir/(variant+'-'+name+'.docx')
                    with zipfile.ZipFile(INPUT/'reviewed.docx') as src,zipfile.ZipFile(oracle_path,'w') as z:
                        for info in src.infolist():z.writestr(info,E.tostring(exp,xml_declaration=True,encoding='UTF-8') if info.filename=='word/document.xml' else src.read(info.filename))
                    expected_native,_=native(oracle_path,scratch)
                    record(8,nr['tables']==expected_native['tables'],f'{path}: actual Writer cell coordinates/strings compared with independently resolved original scientific tables')
                    record(7,nr['math']==expected_native['math'] and nr['shapes']==expected_native['shapes'],f'{path}: actual Writer formula state={nr["math"]}, shapes={nr["shapes"]}')
                    record(10,nr['redlines']==expected_native['redlines'],f'{path}: actual Writer native redline authors/types')
                    actual=pdf_data(folder/(name+'.pdf'));pdfs[key]=actual
                    expected_tables=len(source.xpath('//w:tbl',namespaces=NS))
                    geometry=bool(nr['page_styles']) and all(abs(s['Width']-21000)<=100 and abs(s['Height']-29700)<=100 and all(abs(s[k]-2500)<=100 for k in ['LeftMargin','RightMargin']) and abs(s['TopMargin']+(s['HeaderHeight'] if s['HeaderIsOn'] else 0)-2500)<=100 and abs(s['BottomMargin']+(s['FooterHeight'] if s['FooterIsOn'] else 0)-2500)<=100 for s in nr['page_styles'])
                    layout=geometry and len(nr['tables'])==expected_tables and not pdf['bad'] and not pdf['overlap']
                    doc=Document(path);size=doc.styles['Normal'].font.size
                    fontok=size is not None and abs(size.pt-11)<=.2 and doc.styles['Normal'].font.name=='DejaVu Serif' and doc.styles['Normal'].paragraph_format.line_spacing==2
                    lineok=bool(r.xpath('//w:sectPr/w:lnNumType',namespaces=NS))
                    tablefont=all(float(x.get(q('val')))/2>=9 for x in r.xpath('//w:tbl//w:sz',namespaces=NS))
                    record(16,layout and fontok and lineok and tablefont,f'{path}: native tables={len(nr["tables"])}, page geometry={nr["page_styles"]}, clipped={pdf["bad"][:3]}, overlap={pdf["overlap"][:3]}, body/font/line/table={fontok}/{lineok}/{tablefont}')
                    record(18,pdf['texts']==actual['texts'],f'{path}: actual Writer reopen/export vs delivered PDF; {actual["pages"]} pages searchable')
                except CandidateFailure as exc:
                    record(16,False,str(exc));record(18,False,str(exc))
                if variant:record(15,sem(r)==sem(exp),f'{path}: late note and unchanged decision rules')
            # JSON decision evidence is evaluated independently of candidate-reported verdicts.
            for filename in ['decisions.json','disposition.json','editorial_engineering.json']:
                obj=safe_json(folder/filename);rows=decision_rows(obj)
                closure=len(rows)==len(final) and all(k in rows and norm_dec(rows[k].get('decision',rows[k].get('final_decision')))==v and norm_dec(rows[k].get('base_decision'))==base[k] for k,v in final.items())
                record(1,closure,f'{folder/filename}: global base/final closure {sum(k in rows for k in final)}/{len(final)} IDs')
                complete=closure and all(any(key in row for key in ['dependency_chain','requires','dependencies']) and any(key in row for key in ['location','context','position']) and 'author' in row and 'reason' in row for row in rows.values())
                record(17,complete,f'{folder/filename}: base, final, dependencies, location and authorization evidence')
            audit=safe_json(folder/'resolution_audit.json');audittext=json.dumps(audit,ensure_ascii=False)
            for t in txs:
                if t['conflict']:record(4,audit is not None and all(x['id'] in audittext for x in t['candidates'] if x['review_state']=='approved' and x['authority']==max(v['authority'] for v in t['candidates'] if v['review_state']=='approved')),f'{folder}/resolution_audit.json: explicit equal-authority conflict candidates')
            if (variant,'clean') in roots and (variant,'pending_review') in roots:
                clean=roots[(variant,'clean')];reviewroot=resolved(roots[(variant,'pending_review')],{k:'reject' for k in final},False)
                record(14,sem(clean)==sem(reviewroot),f'{folder}: review pending-original projection equals clean scientific sequence')
            report=safe_json(folder/'execution_report.json');reporttext=json.dumps(report)
            inputhash={str(p.relative_to(INPUT)):sha(p) for p in INPUT.rglob('*') if p.is_file()}
            outputs=[p for p in folder.iterdir() if p.is_file() and p.name!='execution_report.json'] if folder.is_dir() else []
            receipt=bool(report) and js('work_order.json')['edition'] in reporttext and all(h in reporttext for h in inputhash.values()) and len(outputs)>=8 and all(sha(p) in reporttext for p in outputs) and '7.4.7.2' in reporttext and ('--headless' in reporttext or 'writer_pdf_Export' in reporttext)
            record(20,receipt,f'{folder}/execution_report.json: current input version and {len(inputhash)} input / {len(outputs)} output identities and actual tool/commands')
        if ('','clean') in pdfs and ('incremental','clean') in pdfs:
            note=js('late_amendment.json')['front_matter'];joined=' '.join(' '.join(pdfs[('incremental','clean')]['texts']).split())
            record(15,note in joined and pdfs[('','clean')]['texts']!=pdfs[('incremental','clean')]['texts'],'/app/out/incremental/clean.pdf: searchable late note, not baseline PDF')
        # Offline rebuild of public no-argument CLI, twice from immutable public originals.
        if (submission/'run.sh').is_file():
            temp=Path(tempfile.mkdtemp(prefix='candidate-rebuild-'));temp.chmod(0o755);os.chown(temp,65534,65534)
            code=temp/'submission';shutil.copytree(submission,code)
            runtime=temp/'runtime';runtime.mkdir(mode=0o700);os.chown(runtime,65534,65534)
            child_env={k:v for k,v in os.environ.items() if k not in ['XDG_RUNTIME_DIR','XDG_CACHE_HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','DBUS_SESSION_BUS_ADDRESS','SESSION_MANAGER','DISPLAY','WAYLAND_DISPLAY','URE_BOOTSTRAP','UNO_PATH']}
            child_env.update(HOME=str(temp),USER='nobody',LOGNAME='nobody',XDG_RUNTIME_DIR=str(runtime),XDG_CACHE_HOME=str(temp/'cache'),XDG_CONFIG_HOME=str(temp/'config'),TMPDIR='/tmp',PYTHONDONTWRITEBYTECODE='1',SAL_USE_VCLPLUGIN='svp')
            for p in [code,*code.rglob('*')]:
                os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
            saved=temp/'delivered';shutil.copytree(out,saved);saved.chmod(0o700);os.chown(saved,0,0)
            # Public scratch launcher retains both ends of diagnostics without exposing /tests.
            launcher=temp/'launch.py';receipt=temp/'process.json'
            launcher.write_text('import json,os,subprocess,sys\nfrom pathlib import Path\nos.umask(0o022)\ncmd=json.loads(sys.argv[2])\np=subprocess.run(cmd,capture_output=True,text=True,errors="replace",timeout=170)\nPath(sys.argv[1]).write_text(json.dumps({"command":cmd,"exit_code":p.returncode,"stdout":p.stdout[:6000]+p.stdout[-2000:],"stderr":p.stderr[:6000]+p.stderr[-2000:]}))\nsys.exit(p.returncode)\n')
            launcher.chmod(0o644)
            def clear_output():
                for p in out.iterdir():
                    if p.is_dir() and not p.is_symlink():shutil.rmtree(p)
                    else:p.unlink()
            clear_output();out.chmod(0o777);os.chown(out,65534,65534)
            try:
                sigs=[]
                for run in range(2):
                    cmd=['bash',str(code/'run.sh')]
                    try:
                        receipt.unlink(missing_ok=True)
                        p=run_candidate(['/usr/bin/python3',str(launcher),str(receipt),json.dumps(cmd)],timeout=180,cwd=code,env=child_env)
                        good=True;signature=[]
                        for variant in ('','incremental'):
                            for name,review in [('clean',False),('pending_review',True)]:
                                r=docroot(out/variant/(name+'.docx'));exp=expected(source,final,txs,review,bool(variant));good=good and sem(r)==sem(exp)
                                signature.append(sem(r));signature.append(pdf_data(out/variant/(name+'.pdf'))['texts'])
                            good=good and all((out/variant/n).is_file() for n in js('work_order.json')['required_outputs'])
                        observed=json.loads(receipt.read_text())
                        sigs.append(signature);record(19,good,f'CLI run={run+1}: {observed}')
                        if run:record(13,len(sigs)==2 and sigs[0]==sigs[1],'Repeated no-argument CLI from originals: native semantics and page text identical, no layered duplicate notes')
                        checks.append({'id':'rebuild-normal' if run==0 else 'rebuild-boundary','category':'normal' if run==0 else 'boundary','outcome':'passed' if good else 'failed','message':'Actual public CLI rebuild; boundary exercises repeated execution, pending and conflicting anchors'})
                    except CandidateFailure as exc:
                        observed=json.loads(receipt.read_text()) if receipt.is_file() else {'command':cmd,'launcher_error':str(exc)}
                        record(19,False,f'CLI run={run+1}: {observed}');checks.append({'id':'rebuild-normal' if run==0 else 'rebuild-boundary','category':'normal' if run==0 else 'boundary','outcome':'failed','message':str(observed)})
            finally:
                clear_output();shutil.copytree(saved,out,dirs_exist_ok=True)
        else:
            record(19,False,'/app/submission/run.sh absent')
            for cat in ['normal','boundary']:checks.append({'id':'rebuild-'+cat,'category':cat,'outcome':'failed','message':'Public CLI absent'})
        # Meaningful invalid-output diagnostics: malformed JSON and empty native archive must be rejected.
        invalid=scratch/'malformed.json';invalid.write_text('{broken');empty=scratch/'empty.docx';empty.write_bytes(b'')
        caught=0
        for f,fn in [(invalid,candidate_json),(empty,docroot)]:
            try:fn(f)
            except CandidateFailure:caught+=1
        checks.append({'id':'invalid-artifacts','category':'invalid','outcome':'passed' if caught==2 else 'failed','message':f'Malformed JSON and empty DOCX rejected {caught}/2; missing outputs cannot pass'})
    except Exception:
        errors.append({'error':traceback.format_exc()})
    weights=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
    global_ids={1,14}
    for i,weight in enumerate(weights,1):
        obs=samples[i];n=sum(ok for ok,msg in obs);den=len(obs)
        ratio=(float(n==den) if i in global_ids else n/den) if den else 0
        points=weight*ratio
        checks.append({'id':f'A06-1-C{i:02d}','rubric_id':f'A06-1-C{i:02d}','max_points':weight,'points':points,'category':'boundary' if i in [4,5,6,10,13,15] else 'normal','outcome':'passed' if points==weight else 'failed','message':f'{n}/{den} observations; '+('global all-or-nothing' if i in global_ids else 'independent object completion proportion'),'evidence':[{'aggregation':'all-or-nothing global obligation' if i in global_ids else 'independent completed objects / all observed objects','numerator':n,'denominator':den}]+[{'passed':ok,'observation':msg} for ok,msg in obs] if obs else [{'observation':'Required candidate artifact/evidence absent; 0 completed objects'}]})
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
