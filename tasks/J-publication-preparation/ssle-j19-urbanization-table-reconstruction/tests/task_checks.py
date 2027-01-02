from pathlib import Path
import os,sys,json,math,hashlib,shutil,tempfile,subprocess,traceback,zipfile,re,collections
import fitz
from verifier_runtime import run_candidate,CandidateFailure,candidate_json
import oracle as O

ROOT=Path('/app/out');PUBLIC=Path('/app/materials')
WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def writable(p):
    for base,dirs,files in os.walk(p):
        os.chown(base,65534,65534);os.chmod(base,0o755)
        for f in files:os.chown(Path(base)/f,65534,65534);os.chmod(Path(base)/f,0o644)
def pdf_info(p):
    try:d=fitz.open(p)
    except (OSError,RuntimeError,ValueError) as e:raise CandidateFailure('PDF cannot open: '+str(e))
    pages=[]
    for page in d:
        spans=[s for b in page.get_text('dict')['blocks'] for l in b.get('lines',[]) for s in l['spans']]
        pages.append({'text':page.get_text(),'width':page.rect.width,'height':page.rect.height,'spans':spans})
    d.close();return pages

def json_or_none(p):
    try:return candidate_json(p)
    except CandidateFailure:return None

def candidate_doc(p):
    try:return O.parse_doc(p)
    except (OSError,ValueError,KeyError,TypeError,AssertionError,zipfile.BadZipFile,O.E.XMLSyntaxError,AttributeError,IndexError) as e:
        raise CandidateFailure('Malformed native document '+str(p)+': '+str(e))

def fonts_ok(t,size):
    return bool(t['fonts']) and all(v is not None and abs(v-size)<=.2 and name=='DejaVu Serif' for v,name in t['fonts']) and not t['hidden']
def close(a,b,tol=1e-5):return type(a) in (float,int) and math.isfinite(a) and abs(a-b)<=tol

def native(path,work):
    work.mkdir();os.chown(work,65534,65534);os.chmod(work,0o755)
    script=work/'probe.py';shutil.copyfile('/tests/native_inspect.py',script);script.chmod(0o444)
    inp=work/'input.docx';shutil.copyfile(path,inp);inp.chmod(0o444)
    try:
        result=run_candidate(['/usr/bin/python3',str(script),str(inp),str(work)],timeout=65,cwd=str(work),env={**os.environ,'HOME':str(work),'TMPDIR':str(work)})
    except CandidateFailure as e:
        if 'Writer UNO connection failed' in str(e):raise RuntimeError('Trusted Writer probe failed: '+str(e)) from e
        raise
    data=candidate_json(work/'native.json');pages=pdf_info(work/'statistical_appendix.pdf')
    return data,pages,{'command':result.args,'exit_code':result.returncode,'stdout':result.stdout[-1200:],'stderr':result.stderr[-1200:]}

def selected(dec):
    if not isinstance(dec,dict):return []
    a=dec.get('selected',[])
    return a if isinstance(a,list) and all(isinstance(c,dict) for c in a) else []

def _evaluate_original(output_dir):
    checks=[];errors=[];observations={i:[] for i in range(1,21)}
    def sample(i,ok,where,detail):observations[i].append((bool(ok),str(where)+': '+str(detail)))
    try:
        expected=O.public(PUBLIC);policy=O.load(PUBLIC/'layout_budget.json');amend=O.load(PUBLIC/'late_amendment.json')['front_matter']
        opts=[O.options(t['matrix']) for t in expected];best=O.optimal(opts,policy)
        assert close(O.cost([['']],[160],10),1.29) and close(O.cost([['']],[160],9),22.267)
        assert O.regions([['h','h'],['P','x'],['P','x'],['Q','x'],['Q','x']],{'header_rows':1,'group_columns':[0,1]})==[(0,0,1,2,'h'),(1,0,2,1,'P'),(1,1,2,1,'x'),(3,0,2,1,'Q'),(3,1,2,1,'x')]
        # Trusted snapshots survive candidate source reruns; candidate cannot read these.
        with tempfile.TemporaryDirectory(prefix='a09-private-') as private:
            private=Path(private);snapshot=private/'submitted'
            if ROOT.exists():shutil.copytree(ROOT,snapshot,symlinks=False)
            else:snapshot.mkdir()
            versions=[]
            for edition in ('','incremental'):
                dpath=snapshot/edition;where='/app/out/'+(edition+'/' if edition else '')
                data=None;pages=None;app=None;rerender=None;native_error=''
                try:data=candidate_doc(dpath/'statistical_appendix.docx')
                except CandidateFailure as e:native_error=str(e)
                try:pages=pdf_info(dpath/'statistical_appendix.pdf')
                except CandidateFailure as e:native_error+='; '+str(e)
                if data:
                    with tempfile.TemporaryDirectory(prefix='a09-native-') as scratch:
                        os.chmod(scratch,0o755)
                        try:app,rerender,log=native(dpath/'statistical_appendix.docx',Path(scratch)/'render')
                        except CandidateFailure as e:native_error+='; '+str(e)
                dec=json_or_none(dpath/'decisions.json');choices=selected(dec)
                inv=json_or_none(dpath/'table_inventory.json');audit=json_or_none(dpath/'resolution_audit.json');eng=json_or_none(dpath/'editorial_engineering.json');receipt=json_or_none(dpath/'execution_report.json')
                versions.append((data,pages,dec,app))
                actual=data['tables'] if data else []
                app_tables=app.get('tables',[]) if isinstance(app,dict) else []
                sample(6,len(actual)==16 and len(app_tables)==16,where+'statistical_appendix.docx','native tables XML='+str(len(actual))+' Writer='+str(len(app_tables))+' '+native_error)
                for i,e in enumerate(expected):
                    loc=where+'statistical_appendix.docx#'+e['id'];t=actual[i] if i<len(actual) else None;s=e['spec'];H=s['header_rows']
                    sample(1,t is not None and t['matrix']==e['matrix'],loc,'exact reconstructed display-string matrix '+str(len(e['matrix']))+'x'+str(len(e['matrix'][0])))
                    wanted=sorted(e['regions']);got=t['regions'] if t else []
                    body=[r for r in wanted if r[0]>=H];gotbody=[r for r in got if r[0]>=H]
                    sample(2,body==gotbody,loc,'body semantic regions expected '+str(len(body))+' actual '+str(len(gotbody)))
                    parent_ok=True
                    if t is None:parent_ok=False
                    else:
                        for r,c,rs,cs,text in gotbody:
                            if rs>1:
                                parents=[j for j in s['group_columns'] if j<c]
                                if c not in s['group_columns'] or any(any(e['matrix'][rr][j]!=e['matrix'][r][j] for j in parents) for rr in range(r,min(r+rs,len(e['matrix'])))):parent_ok=False
                        parent_ok=parent_ok and body==gotbody
                    sample(3,parent_ok,loc,'all child merges terminate at parent changes; exact designated group regions')
                    sample(6,t is not None and wanted==got,loc,'native gridSpan/vMerge rectangle equality')
                    sample(7,t is not None and [r for r in got if r[0]<H]==[r for r in wanted if r[0]<H],loc,'header rows '+str(H)+' mapped by ancestor-constrained rectangles')
                    at=app_tables[i] if i<len(app_tables) else None
                    sample(8,t is not None and all(t['headers'][:H]) and not any(t['headers'][H:]) and at is not None and at.get('repeat_header') is True and at.get('header_rows')==H,loc,'OOXML repeated header flags; Writer HeaderRowCount='+str(at.get('header_rows') if at else None))
                    sample(9,t is not None and s['caption'] in t['before'] and t['matrix']==e['matrix'],loc,'caption association '+s['caption'])
                    sample(10,t is not None and all(note in t['after'] for note in s['notes']) and t['matrix']==e['matrix'],loc,'notes '+str(len(s['notes']))+' and embedded unit/model strings checked against public matrix')
                    c=choices[i] if i<len(choices) else None
                    physical=False
                    if t and c:
                        widths=c.get('column_widths_mm',[]);size=c.get('font_pt')
                        physical=type(size) in (int,float) and size in (9,10) and len(widths)==len(t['widths']) and all(close(a,b,.06) for a,b in zip(t['widths'],widths)) and fonts_ok(t,size) and t['cellwidth'] and all(abs(m-20)<=1 for m in t['margins']) and t['line_numbers'] and t['landscape']==c.get('landscape')
                    sample(11,physical,loc,'actual column widths/font/margins/line numbering match decision '+str(c))
                    rowok=t is not None and all(t['nosplit']) and at is not None
                    if at:
                        rowok=rowok and all(cell['start_page']==cell['end_page'] for cell in at.get('cells',[]))
                    sample(13,rowok,loc,'cantSplit flags and Writer cell start/end page positions')
                    actual_inv=None
                    if isinstance(inv,dict) and isinstance(inv.get('tables'),list) and i<len(inv['tables']):actual_inv=inv['tables'][i]
                    inventory_ok=False
                    if t and isinstance(actual_inv,dict):
                        inventory_ok=actual_inv.get('id')==e['id'] and actual_inv.get('rows')==len(t['matrix']) and actual_inv.get('columns')==len(t['widths'])
                        if inventory_ok:
                            # Derive exact physical XML cell records independently, including empty continuation cells.
                            cells=[]
                            for rr,tr in enumerate(t['node'].findall(O.q('tr'))):
                                cc=0
                                for tc in tr.findall(O.q('tc')):
                                    gs=tc.find('w:tcPr/w:gridSpan',O.NS);vm=tc.find('w:tcPr/w:vMerge',O.NS);span=int(gs.get(O.q('val'))) if gs is not None else 1
                                    cells.append({'row':rr,'col':cc,'colspan':span,'vmerge':None if vm is None else vm.get(O.q('val'),'continue'),'text':''.join(tc.xpath('.//w:t/text()',namespaces=O.NS))});cc+=span
                            inventory_ok=actual_inv.get('cells')==cells
                    sample(17,inventory_ok,where+'table_inventory.json#'+e['id'],'re-extracted physical cell grid compared with actual OOXML')
                # Whole-sequence obligations: all-or-nothing, never average feasible fragments.
                feasible=len(choices)==len(actual)==16;lands=[];sizes=[];costs=[]
                try:
                    for t,c,e in zip(actual,choices,expected):
                        land=c['landscape'];size=c['font_pt'];widths=c['column_widths_mm']
                        if type(land)!=bool or type(size) not in (int,float) or size not in (9,10) or t['landscape']!=land or not fonts_ok(t,size):feasible=False
                        if not close(sum(widths),247 if land else 160,.01):feasible=False
                        lands.append(land);sizes.append(size);costs.append(O.cost(e['matrix'],widths,size))
                    feasible=feasible and sum(lands)<=8 and all(not all(lands[j:j+3]) for j in range(14)) and all(lands[a]==lands[b] and sizes[a]==sizes[b] for a,b in policy['linked_table_pairs'])
                    turns=sum(a!=b for a,b in zip([False]+lands,lands+[False]));total=sum(costs)+39*turns
                except (KeyError,TypeError,ValueError,IndexError):feasible=False;total=float('inf');turns=None
                sample(4,feasible,where+'decisions.json','global orientation budget/pairs/fonts/streak and native direction; landscape='+str(lands))
                # Strategy definitions are candidate-public implementation choices; test exact declared evidence and actual cost.
                sample(5,feasible and abs(total-best)<=.02 and isinstance(dec,dict) and close(dec.get('estimated_total_cost'),total,.02),where+'decisions.json','independent dynamic-program optimum='+str(best)+' chosen='+str(total)+' transitions='+str(turns))
                candidates_ok=isinstance(dec,dict) and isinstance(dec.get('all_candidates'),list) and len(dec['all_candidates'])==16 and bool(dec.get('width_strategy_definition'))
                if candidates_ok:
                    for e,rows in zip(expected,dec['all_candidates']):
                        if not isinstance(rows,list) or len(rows)!=12:candidates_ok=False;continue
                        seen=set()
                        for c in rows:
                            try:
                                key=(c['landscape'],c['strategy'],c['font_pt']);seen.add(key)
                                widths=c['column_widths_mm'];cost=O.cost(e['matrix'],widths,c['font_pt'])
                                if type(c['landscape'])!=bool or c['font_pt'] not in (9,10) or c['strategy'] not in policy['width_strategies'] or not close(sum(widths),247 if c['landscape'] else 160,.001) or not close(c.get('estimated_cost'),cost,.001):candidates_ok=False
                            except (KeyError,TypeError,ValueError):candidates_ok=False
                        if len(seen)!=12:candidates_ok=False
                sample(16,candidates_ok and all(close(c.get('estimated_cost'),v,.001) for c,v in zip(choices,costs)) and len(choices)==16,where+'decisions.json','all 192 candidates and chosen costs recalculated from raw display strings at 4x DejaVu Serif')
                # Actual PDF text geometry and native reading state, not a report-only assertion.
                bounded=bool(pages) and bool(app_tables)
                bad=[];small=[]
                if pages:
                    for pi,p in enumerate(pages):
                        if not p['text'].strip():bad.append((pi+1,'no searchable content'))
                        for sp in p['spans']:
                            x0,y0,x1,y1=sp['bbox']
                            if x0<0 or y0<0 or x1>p['width']+1 or y1>p['height']+1:bad.append((pi+1,sp['text'],sp['bbox']))
                            if sp['text'].strip() and sp['size']<8.8:small.append((pi+1,sp['text'],sp['size']))
                    # Complete native content must be searchable in the PDF, allowing whitespace reflow.
                    full=re.sub(r'\s+','', ''.join(p['text'] for p in pages))
                    for e in expected:
                        for _,_,_,_,text in e['regions']:
                            if text and re.sub(r'\s+','',text) not in full:bad.append((e['id'],'missing text',text))
                        for note in e['spec']['notes']:
                            if re.sub(r'\s+','',note) not in full:bad.append((e['id'],'missing note',note))
                bounded=bounded and not bad and not small
                sample(12,bounded,where+'statistical_appendix.pdf','searchable cell/note coverage and all page-span bounds; violations='+str(bad[:10])+' small='+str(small[:5]))
                exact_render=bool(pages) and bool(rerender) and len(pages)==len(rerender) and all(a['text']==b['text'] and close(a['width'],b['width'],.1) and close(a['height'],b['height'],.1) for a,b in zip(pages or [],rerender or []))
                sample(18,exact_render,where+'statistical_appendix.pdf','independent isolated Writer reopened current DOCX; exported page text and geometry identical; '+native_error)
                truth=False
                if eng is not None:
                    txt=json.dumps(eng,ensure_ascii=False).lower()
                    truth=('display' in txt or '展示' in txt) and ('not raw' in txt or '非原始' in txt or '不是原始' in txt) and ('no research' in txt or '不重算' in txt or 'not recalculat' in txt)
                sample(14,truth,where+'editorial_engineering.json','explicit display-string provenance and no recalculation statement')
                recok=isinstance(receipt,dict)
                detail=[]
                if recok:
                    inputs=receipt.get('inputs',{});outputs=receipt.get('outputs',{})
                    recok=isinstance(inputs,dict) and isinstance(outputs,dict)
                    if recok:
                        for p in PUBLIC.rglob('*'):
                            if p.is_file() and inputs.get(str(p.relative_to(PUBLIC)))!=digest(p):recok=False;detail.append('input '+str(p.relative_to(PUBLIC)))
                        for name in ('statistical_appendix.docx','statistical_appendix.pdf','table_inventory.json','decisions.json','resolution_audit.json','editorial_engineering.json'):
                            h=outputs.get(name);h=h.get('sha256') if isinstance(h,dict) else h
                            if not (dpath/name).is_file() or h!=digest(dpath/name):recok=False;detail.append('output '+name)
                    cmds=receipt.get('commands',[])
                    recok=recok and bool(receipt.get('hash_exclusion')) and '7.4.7.2' in json.dumps(receipt.get('tools',{})) and isinstance(cmds,list) and any(isinstance(c,dict) and c.get('exit_code')==0 and 'libreoffice' in json.dumps(c.get('command')) and '--headless' in json.dumps(c.get('command')) and '--convert-to' in json.dumps(c.get('command')) and bool(c.get('stdout')) for c in cmds)
                sample(20,recok,where+'execution_report.json','verified public-input and six output hashes, explicit self-reference exclusion, actual export/version receipt; mismatches='+str(detail))
            a,b=versions[0][0],versions[1][0]
            stable=bool(a and b) and len(a['tables'])==len(b['tables'])==16 and amend in b['text'] and b['text'].count(amend)==1 and amend not in a['text'] and all(x['matrix']==y['matrix'] and x['regions']==y['regions'] for x,y in zip(a['tables'],b['tables']))
            sample(15,stable,'/app/out/incremental/statistical_appendix.docx','exact front_matter once; all sixteen native grids and data stable in sequence')
            # Public no-argument entry point, fresh writable source and output. Candidate cannot see /tests or submitted snapshots.
            source=Path('/app/submission');run=source/'run.sh';rebuilt=False;boundary=False;invalids=[];runlogs=[]
            if run.is_file():
                writable(source)
                with tempfile.TemporaryDirectory(prefix='a09-child-') as temp:
                    temp=Path(temp);os.chmod(temp,0o777)
                    env={**os.environ,'HOME':str(temp),'TMPDIR':str(temp),'PYTHONDONTWRITEBYTECODE':'1'}
                    def fresh():
                        if ROOT.exists():shutil.rmtree(ROOT)
                        ROOT.mkdir();os.chown(ROOT,65534,65534);ROOT.chmod(0o755)
                    def invoke(label,timeout=80):
                        cmd=['bash',str(run)];fresh()
                        try:
                            cp=run_candidate(cmd,timeout=timeout,cwd=str(source),env=env);runlogs.append({'case':label,'command':cmd,'exit_code':0,'stdout':cp.stdout[-1200:],'stderr':cp.stderr[-1200:]});return True
                        except CandidateFailure as e:runlogs.append({'case':label,'command':cmd,'failure':str(e)});return False
                    if invoke('normal clean offline rebuild'):
                        try:
                            rd=candidate_doc(ROOT/'statistical_appendix.docx');ri=candidate_doc(ROOT/'incremental/statistical_appendix.docx')
                            rebuilt=len(rd['tables'])==len(ri['tables'])==16 and all(t['matrix']==e['matrix'] and t['regions']==sorted(e['regions']) for t,e in zip(rd['tables'],expected)) and all(t['matrix']==e['matrix'] for t,e in zip(ri['tables'],expected))
                            rebuilt=rebuilt and all((ROOT/ed/name).is_file() for ed in ('','incremental') for name in ('statistical_appendix.docx','statistical_appendix.pdf','table_inventory.json','decisions.json','resolution_audit.json','editorial_engineering.json','execution_report.json'))
                            if a:rebuilt=rebuilt and [t['matrix'] for t in rd['tables']]==[t['matrix'] for t in a['tables']]
                        except CandidateFailure:pass
                    # Boundary fixture keeps sixteen scientific tables and all global links valid, but first table has a single empty header row.
                    manifest=O.load(PUBLIC/'table_fragments.json');sem=O.load(PUBLIC/'table_semantics.json');first=manifest['tables'][0];files=first['parts'];saved={p:(PUBLIC/p).read_bytes() for p in files+['table_fragments.json','table_semantics.json']}
                    try:
                        first['rows']=1
                        for spec in sem:
                            if spec['id']==first['table_id']:spec['header_rows']=1;spec['group_columns']=[]
                        for file in files:
                            block=O.load(PUBLIC/file);block['rows']=[{'source_row':0,'cells':['']*len(block['column_indices'])}];(PUBLIC/file).write_text(json.dumps(block))
                        (PUBLIC/'table_fragments.json').write_text(json.dumps(manifest));(PUBLIC/'table_semantics.json').write_text(json.dumps(sem))
                        assert all(len(O.load(PUBLIC/f)['rows'])==1 for f in files)
                        if invoke('boundary singleton empty row'):
                            try:
                                bd=candidate_doc(ROOT/'statistical_appendix.docx');boundary=len(bd['tables'])==16 and bd['tables'][0]['matrix']==[['']*first['columns']] and bd['tables'][0]['regions']==[(0,c,1,1,'') for c in range(first['columns'])]
                            except CandidateFailure:pass
                    finally:
                        for p,raw in saved.items():(PUBLIC/p).write_bytes(raw)
                    # Invalid coordinate fixtures prove duplicate/missing/out-of-range states exist before execution.
                    target=files[0];raw=(PUBLIC/target).read_bytes()
                    try:
                        original=O.load(PUBLIC/target)
                        for mode in ('duplicate','missing','out-of-range'):
                            block=json.loads(raw)
                            if mode=='duplicate':block['rows'].append(block['rows'][0].copy());assert block['rows'][-1]==block['rows'][0]
                            elif mode=='missing':block['rows'].pop();assert len(block['rows'])==len(original['rows'])-1
                            else:block['rows'][0]['source_row']=-1;assert block['rows'][0]['source_row']<0
                            (PUBLIC/target).write_text(json.dumps(block))
                            ok=invoke('invalid '+mode,25)
                            invalids.append(not ok and not (ROOT/'statistical_appendix.docx').exists())
                    finally:(PUBLIC/target).write_bytes(raw)
            sample(19,rebuilt,'bash /app/submission/run.sh','normal clean no-network rebuild dependency closure; commands='+str(runlogs[:1]))
            sample(1,boundary and len(invalids)==3 and all(invalids),'bash /app/submission/run.sh','boundary singleton empty matrix='+str(boundary)+' invalid duplicate/missing/out-of-bounds rejected='+str(invalids)+'; '+str(runlogs[1:]))
            sample(15,rebuilt,'bash /app/submission/run.sh','second build from original public inputs, baseline and incremental not accumulated')
    except Exception as e:
        errors.append({'error':'Verifier setup/parser/checker exception: '+str(e),'traceback':traceback.format_exc()})
    for i,weight in enumerate(WEIGHTS,1):
        rows=observations[i];num=sum(ok for ok,_ in rows);den=len(rows)
        fraction=num/den if den else 0
        # Global sequence and complete dependency closure obligations are a single Boolean result per edition/run.
        if i in (4,5,19):fraction=1.0 if den and num==den else 0.0
        points=weight*fraction
        evidence=['Aggregation: '+('whole obligation all-or-nothing' if i in (4,5,19) else 'independent evidence samples completed proportionally')+'; observed '+str(num)+'/'+str(den)] + [msg for ok,msg in rows]
        if not rows:evidence.append('/app/out: required candidate artifacts absent or evaluation incomplete')
        cid='A09-3-C'+str(i).zfill(2)
        checks.append({'id':cid,'rubric_id':cid,'max_points':weight,'points':points,'category':'invalid' if i==1 else 'boundary' if i in (3,8,13,15) else 'normal','outcome':'passed' if points==weight else 'failed','message':str(num)+'/'+str(den)+' evidence samples meet public obligation','evidence':evidence})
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
