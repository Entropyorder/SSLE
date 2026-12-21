import csv, hashlib, itertools, json, math, os, pathlib, re, shutil, subprocess, tempfile, time, traceback, zipfile
from collections import Counter
import openpyxl
from docx import Document
import fitz
from verifier_runtime import CandidateFailure, run_candidate, candidate_json

WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
REQUIRED=['ReadMe','AllFlows','FlowDictionary','SelectedAccounts','BalanceChecks','Coverage','Sources']
ROOT=pathlib.Path('/app/materials')
NAME='full_eu_nrg_bal_c.json'

def finite(v):
    try:return not isinstance(v,bool) and math.isfinite(float(v))
    except (TypeError,ValueError):return False

def same(a,b):
    if b is None:return a in (None,'',':','NA','NaN','nan')
    return finite(a) and abs(float(a)-b)<=max(1e-6,abs(b)*1e-9)

def oracle(d):
    ids=d['id']; shape=d['size']; axes=[]
    for key in ids:
        index=d['dimension'][key]['category']['index']
        axes.append(dict((v,k) for k,v in index.items()))
    result={}
    for flat in range(math.prod(shape)):
        rest=flat; coords={}
        for j in range(len(ids)-1,-1,-1):
            coords[ids[j]]=axes[j][rest%shape[j]];rest//=shape[j]
        def get(obj):return obj.get(str(flat)) if isinstance(obj,dict) else obj[flat] if flat<len(obj) else None
        value=get(d.get('value',{}));status=get(d.get('status',{}))
        result[tuple(str(coords[k]) for k in ids)]={'index':flat,'value':value,'flag':status,'present':str(flat) in d.get('value',{}) if isinstance(d.get('value'),dict) else flat<len(d.get('value',[]))}
    return ids,result

def norm(s):return re.sub(r'[^a-z0-9\u4e00-\u9fff]','',str(s).lower())
ALIASES={
 'nrg_bal':['nrgbal','flow','flowcode','平衡流','流编码'], 'siec':['siec','fuel','fuelcode','燃料编码'], 'geo':['geo','country','countrycode','国家代码'], 'time':['time','year','年份'], 'unit':['unit','单位'], 'freq':['freq','frequency','频率'], 'value':['value','normalizedvalue','cleanvalue','值','规范值'], 'raw_value':['rawvalue','originalvalue','原值'], 'flag':['flag','status','sourceflag','状态码'], 'source_index':['sourceindex','index','flatindex','原索引'], 'source_locator':['sourcelocator','sourcekey','sourcepath','源定位'], 'source_present':['sourcepresent','present','recordexists','源记录存在'], 'quality':['quality','missingstatus','sourcestate','质量状态']}

def canonical(row):
    rr={norm(k):v for k,v in row.items() if k is not None}
    out=dict(row)
    for key,names in ALIASES.items():
        for n in names:
            if n in rr:out[key]=rr[n];break
    return out

def records(path):
    if path.suffix=='.parquet':
        import pandas as pd
        return [canonical(r) for r in pd.read_parquet(path).to_dict('records')]
    with path.open(newline='',encoding='utf-8-sig') as f:return [canonical(r) for r in csv.DictReader(f)]

def keyof(r,ids):
    return tuple(str(r.get(k,'A' if k=='freq' else 'KTOE' if k=='unit' else '')).strip().removesuffix('.0') if k=='time' else str(r.get(k,'A' if k=='freq' else 'KTOE' if k=='unit' else '')).strip() for k in ids)

def table(ws):
    rr=iter(ws.iter_rows(values_only=True)); header=next(rr,())
    return [canonical(dict(zip(header,row))) for row in rr if any(v is not None for v in row)]

def fraction(items):
    items=list(items);return (sum(bool(x) for x in items),len(items))

def words(text,*alternatives):return any(re.search(s,text,re.I) for s in alternatives)

class Audit:
    def __init__(self):self.result={};self.errors=[]
    def add(self,n,ratio,message,evidence,category='normal'):
        numerator,denominator=ratio;score=WEIGHTS[n-1]*numerator/denominator if denominator else 0
        self.result[n]={'id':f'C11-R{n:02}','rubric_id':f'C11-R{n:02}','category':category,'max_points':WEIGHTS[n-1],'points':score,'outcome':'passed' if score==WEIGHTS[n-1] else 'failed','message':message,'evidence':[f'Public aggregation: {numerator}/{denominator} eligible objects or global obligations; local fraction where separable, global identity/denominator/authenticity/consistency all-or-nothing.']+evidence}
    def missing(self,n,reason):self.add(n,(0,1),reason,[reason])

def evaluate(output_dir):
    a=Audit()
    try:return assess(a,output_dir)
    except Exception:
        a.errors.append({'error':traceback.format_exc()})
        for n in range(1,21):
            if n not in a.result:a.missing(n,'Evaluation incomplete after verifier exception (see errors)')
        return {'checks':[a.result[n] for n in range(1,21)],'errors':a.errors}

def assess(a,output_dir):
    d=json.loads((ROOT/'material/originals'/NAME).read_text()); ids,expected=oracle(d)
    labels=d['dimension']['nrg_bal']['category']['label']; fuels=d['dimension']['siec']['category']['label']
    print('Public flow labels:',json.dumps(labels,ensure_ascii=False),flush=True)
    assert len(expected)==53676 and sum(v['value'] is not None for v in expected.values())==34452,'Baked fixture domain mismatch'
    def flow(*names):return next((k for k,v in labels.items() if v.lower() in names),None)
    fe=flow('final consumption - energy use','final energy consumption');fc=flow('final consumption');fn=flow('final consumption - non-energy use'); sd=flow('statistical differences')
    sector_codes=[flow('final consumption - industry sector - energy use'),flow('final consumption - transport sector - energy use'),flow('final consumption - other sectors - energy use')]
    print('Resolved account labels:',fe,fc,fn,sd,flush=True)
    # The artifact transfer contract restores paths at the same /app paths.
    out=pathlib.Path('/app/out');filelist=sorted(p.name for p in out.iterdir()) if out.exists() else []
    rows=[];parse_note='missing clean data'
    for name in ['clean_data.csv','clean_data.parquet']:
        if (out/name).is_file():
            try:rows=records(out/name);parse_note=f'{name}: {len(rows)} rows'
            except (OSError,ValueError,zipfile.BadZipFile,UnicodeError) as exc:parse_note=f'{name}: malformed: {exc}'
            break
    keyed={};duplicates=0
    for r in rows:
        k=keyof(r,ids);duplicates+=k in keyed;keyed[k]=r
    exact_scope=set(keyed)==set(expected) and duplicates==0
    numeric=[same(keyed.get(k,{}).get('value'),v['value']) for k,v in expected.items()]
    trace=[same(keyed.get(k,{}).get('raw_value'),v['value']) and (str(v['index'])==str(keyed.get(k,{}).get('source_index')) or str(v['index']) in str(keyed.get(k,{}).get('source_locator',''))) for k,v in expected.items()]
    flagok=[str(keyed.get(k,{}).get('flag') or '')==str(v['flag'] or '') for k,v in expected.items()]
    book=None;cached=None;tables={};alltext='';formulas=[];formula_cached=[];readme='';book_note='missing workbook';flowcells={};workbook_values=[];workbook_keys=[]
    if (out/'energy_balance_audit.xlsx').is_file():
        try:
            book=openpyxl.load_workbook(out/'energy_balance_audit.xlsx',read_only=True,data_only=False,keep_links=True)
            cached=openpyxl.load_workbook(out/'energy_balance_audit.xlsx',read_only=True,data_only=True)
            formula_errors=[];sheet_ops={};cached_cells={}
            with zipfile.ZipFile(out/'energy_balance_audit.xlsx') as archive:
                for i,name in enumerate(book.sheetnames,1):
                    member=f'xl/worksheets/sheet{i}.xml'
                    xml=archive.read(member)
                    sheet_ops[name]=(b'<pane ' in xml[:20000] and b'<autoFilter' in xml)
                    del xml
            for name in book.sheetnames:
                if name!='AllFlows':tables[name]=table(cached[name])
                else:
                    data=iter(cached[name].iter_rows())
                    header=[c.value for c in next(data,())]
                    for rr in data:
                        row=canonical(dict(zip(header,[c.value for c in rr])))
                        k=keyof(row,ids);workbook_keys.append(k)
                        workbook_values.append(k in expected and same(row.get('value'),expected[k]['value']))
                        for j,h in enumerate(header):
                            if h=='value' and j<len(rr):
                                coord=getattr(rr[j],'coordinate',None)
                                if coord:flowcells[coord]=(k,rr[j].value)
                for rr in book[name].iter_rows():
                    for c in rr:
                        if c.data_type=='f':formulas.append((name,c.coordinate,c.value))
                        if c.data_type=='e':formula_errors.append(f'{name}!{c.coordinate}')
                needed={coord for s,coord,f in formulas if s==name}
                if needed:
                    for rr in cached[name].iter_rows():
                        for c in rr:
                            coord=getattr(c,'coordinate',None)
                            if coord in needed:cached_cells[(name,coord)]=c.value
                if name not in ['AllFlows','Coverage','SelectedAccounts','AnnualChanges','FuelShares']:
                    text=' '.join(str(v) for rr in cached[name].iter_rows(values_only=True) for v in rr if v is not None)
                    alltext+=' '+text
                    if name=='ReadMe':readme=text
            for name,coord,f in formulas:formula_cached.append((name,coord,cached_cells.get((name,coord))))
            book_note=f'Workbook sheets {book.sheetnames}; formulas {len(formulas)}'
        except (OSError,ValueError,KeyError,zipfile.BadZipFile) as exc:book_note=f'Malformed workbook: {exc}';book=None;cached=None
    doc=None;doctext='';doc_note='missing Word';pdftext='';pdf=None;pdf_note='missing PDF'
    if (out/'research_note.docx').is_file():
        try:
            doc=Document(out/'research_note.docx');doctext='\n'.join([p.text for p in doc.paragraphs]+[c.text for t in doc.tables for rr in t.rows for c in rr.cells]);doc_note=f'DOCX: {len(doc.paragraphs)} paragraphs, {len(doc.tables)} tables'
        except (OSError,ValueError,KeyError,zipfile.BadZipFile) as exc:doc_note='Malformed DOCX: '+str(exc)
    if (out/'research_note.pdf').is_file():
        try:pdf=fitz.open(out/'research_note.pdf');pdftext='\n'.join(p.get_text() for p in pdf);pdf_note=f'PDF: {len(pdf)} pages, {len(pdftext)} searchable characters'
        except (OSError,ValueError,RuntimeError) as exc:pdf_note='Malformed PDF: '+str(exc)
    semantic=readme+'\n'+doctext+'\n'+alltext[:40000]
    # 1: exact official flow dictionary and label-based account interpretation.
    dictionary=tables.get('FlowDictionary',[])
    labelmatches=[]
    for code,label in labels.items():
        rr=[r for r in dictionary if str(r.get('nrg_bal',''))==code]
        labelmatches.append(any(label.lower() in ' '.join(str(v) for v in r.values()).lower() for r in rr))
    groups=[words(semantic,'supply','供给'),words(semantic,'transformation input','转化投入'),words(semantic,'transformation output','转化产出'),words(semantic,'final consumption','final energy','最终消费')]
    a.add(1,fraction(labelmatches+groups),'Official flow labels and account semantics',[book_note,f'Official labels matched {sum(labelmatches)}/{len(labels)}; account terms {groups}'])
    unit_ok=bool(rows) and all(r.get('unit')=='KTOE' for r in rows)
    a.add(2,(int(unit_ok and words(semantic,'thousand tonnes of oil equivalent','千吨油当量') and 'KTOE' in doctext),1),'KTOE retained and defined globally',[parse_note,f'units={sorted(set(str(r.get("unit")) for r in rows))}',doc_note])
    a.add(3,fraction([all(code in alltext and label in alltext for code,label in fuels.items()) if book else False,words(semantic,'secondary','二次'),words(semantic,'primary','初级'),words(semantic,'not a leaf','not leaf','not.*leaf','非叶','不是叶')]),'Real fuel groups, hierarchy and energy-carrier distinction',[f'Fuel labels: {fuels}', 'FuelDictionary / ReadMe / report inspected'])
    nodouble=words(semantic,'no sum','never.*sum','do not add','not additive','不得.*相加','不.*双计') and words(semantic,'parent.*child','母.*子','hierarch')
    # Numeric main accounts must equal official values, not summations of overlapping rows.
    selected=tables.get('SelectedAccounts',[]);selvalid=[]
    for r in selected:
        k=keyof(r,ids)
        if k in expected:selvalid.append(same(r.get('value'),expected[k]['value']))
    main_identity=bool(selvalid) and all(selvalid)
    a.add(4,(int(nodouble and main_identity),1),'No hierarchy double counting in scientific account results',[f'SelectedAccounts independently matching values {sum(selvalid)}/{len(selvalid)}; no-double-counting disclosure={bool(nodouble)}'])
    a.add(5,(int(all(groups[1:]) and main_identity and words(semantic,'not.*add','never.*add','不能.*相加','not.*independent')),1),'Transformation inputs/outputs remain separate from final consumption',[f'Distinct transformation/final account labels={groups[1:]}; verified selected values={main_identity}'])
    negatives=[k for k,v in expected.items() if v['value'] is not None and v['value']<0]
    negresults=[same(keyed.get(k,{}).get('value'),expected[k]['value']) for k in negatives]
    explanation=words(semantic,'stock','库存') and words(semantic,'export','出口') and words(semantic,'negative','signed','负值')
    a.add(6,fraction(negresults+[explanation]),'Signed source values preserved, stock/export interpretation disclosed',[f'Negative source values retained {sum(negresults)}/{len(negresults)}; sign explanation={bool(explanation)}'])
    balances=tables.get('BalanceChecks',[]);bcgood=[];bcfinite=0;sdgood=[]
    for r in balances:
        g=str(r.get('geo',''));t=str(r.get('time','')).removesuffix('.0');f=str(r.get('siec',''))
        def ev(flowcode):
            fields={'freq':'A','nrg_bal':flowcode,'siec':f,'unit':'KTOE','geo':g,'time':t}
            return expected.get(tuple(fields[k] for k in ids),{}).get('value')
        operands=[ev(q) for q in [fe]+sector_codes]
        if 'residual' in r:
            res=operands[0]-sum(operands[1:]) if all(v is not None for v in operands) else None
            bcgood.append(same(r['residual'],res));bcfinite+=res is not None
        if 'reported_statistical_difference' in r:sdgood.append(same(r['reported_statistical_difference'],ev(sd)))
    limitation=words(semantic,'not computable','不可计算') and words(semantic,'identity','恒等式')
    a.add(7,(int(bool(balances) and limitation and (not bcgood or all(bcgood)) and all(numeric)),1),'Evidence-limited balances without modified input or forced closure',[f'Balance rows={len(balances)}; supported diagnostic matches={sum(bcgood)}/{len(bcgood)}; finite diagnostic rows={bcfinite}; physical-evidence limit={bool(limitation)}'])
    a.add(8,fraction(sdgood+[words(semantic,'statistical difference','统计差异') and words(semantic,'missing','缺') and bool(balances)]),'Statistical differences are independent from missing operands',[f'Reported statistical-difference cells {sum(sdgood)}/{len(sdgood)}; missing/diagnostic distinction inspected'])
    sparse=[k for k,v in expected.items() if v['value'] is None or v['value']==0 or v['flag']]
    sparsegood=[]
    for k in sparse:
        r=keyed.get(k,{});v=expected[k]
        present=str(r.get('source_present','')).lower() in ['true','1','yes']
        sparsegood.append(bool(r) and same(r.get('value'),v['value']) and str(r.get('flag') or '')==str(v['flag'] or '') and present==v['present'])
    a.add(9,fraction(sparsegood),'Sparse indexes, genuine zero and raw status flags',[f'Sparse/zero/flag cases {sum(sparsegood)}/{len(sparsegood)}; source flags={Counter(str(v["flag"]) for v in expected.values())}'],'boundary')
    changes=[]
    for name,rr in tables.items():
        if any('absolute_change' in r or 'percent_change' in r for r in rr):changes+=rr
    changegood=[]
    for r in changes:
        if 'absolute_change' not in r:continue
        k=keyof(r,ids);prev=list(k)
        if 'time' not in ids:continue
        try:prev[ids.index('time')]=str(int(k[ids.index('time')])-1)
        except ValueError:changegood.append(False);continue
        x=expected.get(k,{}).get('value');y=expected.get(tuple(prev),{}).get('value');ok=x is not None and y is not None
        changegood.append(same(r.get('absolute_change'),x-y if ok else None) and same(r.get('percent_change'),100*(x/y-1) if ok and y!=0 else None) and r.get('unit')=='KTOE')
    a.add(10,fraction(changegood),'Matched-account annual comparisons with endpoint handling',[f'Annual change rows correctly derived {sum(changegood)}/{len(changegood)}; identical country/flow/fuel/unit and year-1 baseline'])
    share_rows=[]
    for rr in tables.values():
        share_rows += [r for r in rr if 'ratio' in r and 'siec' in r and 'nrg_bal' in r]
    sharegood=[]
    for r in share_rows:
        k=keyof(r,ids);den=list(k);den[ids.index('siec')]='TOTAL';x=expected.get(k,{}).get('value');y=expected.get(tuple(den),{}).get('value')
        sharegood.append(r.get('nrg_bal')==fe and r.get('siec')!='TOTAL' and same(r.get('ratio'),x/y if x is not None and y not in (None,0) else None))
    source_limit=words(semantic,'cannot.*infer','not identif','不能.*推断','不可识别') and words(semantic,'electricity','电力')
    a.add(11,(int(bool(sharegood) and all(sharegood) and source_limit),1),'Global same-account denominator and electricity-source identifiability',[f'Share objects={len(sharegood)}, independently correct={sum(sharegood)}; electricity-source limit={bool(source_limit)}'])
    linked=[(s,c,f) for s,c,f in formulas if s=='BalanceChecks' and re.search(r"(?:'AllFlows'|AllFlows)!\$?[A-Z]+\$?\d+",f)]
    linked_good=[]
    for s,coord,formula in linked:
        refs=re.findall(r"(?:'AllFlows'|AllFlows)!\$?([A-Z]+)\$?(\d+)",formula)
        operand_cells=[flowcells.get(col+row) for col,row in refs]
        if not operand_cells or any(c is None for c in operand_cells):linked_good.append(False);continue
        keys=[c[0] for c in operand_cells];first=keys[0]
        scopes=[tuple(v for j,v in enumerate(k) if ids[j]!='nrg_bal') for k in keys]
        account_codes=[k[ids.index('nrg_bal')] for k in keys]
        linked_good.append(len(set(scopes))==1 and account_codes==[fe]+sector_codes)
    a.add(12,(int(bool(linked_good) and all(linked_good) and (not bcgood or all(bcgood))),1),'Balance formulas explicitly link corresponding flow cells',[f'BalanceChecks formulas linking AllFlows={len(linked)}; correct country/year/fuel/unit and sector operand keys={sum(linked_good)}/{len(linked_good)}; independent residual matches={sum(bcgood)}/{len(bcgood)}'])
    ops=[]
    if book:
        for s in REQUIRED:
            ops.append(s in book and book[s].max_row>1 and sheet_ops.get(s,False))
    else:ops=[False]*len(REQUIRED)
    a.add(13,fraction(ops),'Native populated operable worksheets',[book_note,f'Filter/freeze/population {sum(ops)}/{len(REQUIRED)}; key/unit data rows={len(rows)}'])
    errs=formula_errors if book else [];links=[]
    if book:links=list(book._external_links)
    cachedgood=[finite(v) for s,c,v in formula_cached]
    a.add(14,(int(bool(formulas) and all(cachedgood) and not errs and not links),1),'Traceable formulas have finite opening caches and no formula errors/private links',[f'Formulas={len(formulas)}, finite caches={sum(cachedgood)}, errors={errs[:8]}, external workbooks={len(links)}'])
    # Office results: independently verify displayed numbers, not candidate audit claims.
    normal_values=[]
    for g in d['dimension']['geo']['category']['index']:
        for t in ['2015','2023']:
            fields={'freq':'A','nrg_bal':fe,'siec':'TOTAL','unit':'KTOE','geo':g,'time':t};v=expected.get(tuple(fields[k] for k in ids),{}).get('value')
            if v is not None:normal_values.append(v)
    supply_code=flow('gross available energy','gross inland consumption')
    for g in d['dimension']['geo']['category']['index']:
        for account_code in [supply_code,sd]:
            fields={'freq':'A','nrg_bal':account_code,'siec':'TOTAL','unit':'KTOE','geo':g,'time':'2023'}
            v=expected.get(tuple(fields[k] for k in ids),{}).get('value')
            if v is not None:normal_values.append(v)
    def appears(v,text):return f'{v:,.3f}' in text or f'{v:.3f}' in text or str(v) in text
    docvalues=[appears(v,doctext) for v in normal_values]
    genuine_tables=bool(doc) and len(doc.tables)>=2 and all(len(t.rows)>1 for t in doc.tables[:2])
    doc_rules=[genuine_tables,len(doctext)>1500,words(doctext,'source','来源'),words(doctext,'missing','缺失'),words(doctext,'limitation','限制'),words(doctext,'no.*causal','not.*causal','不.*因果'),all(docvalues) and bool(docvalues)]
    a.add(15,fraction(doc_rules),'Editable report with actual current tables, methodology, findings and limits',[doc_note,f'Result numbers verified {sum(docvalues)}/{len(docvalues)}; report obligations={doc_rules}'])
    layout_ok=True;clipped=[]
    if pdf:
        for pi,p in enumerate(pdf):
            for block in p.get_text('blocks'):
                if block[0]<-1 or block[1]<-1 or block[2]>p.rect.width+1 or block[3]>p.rect.height+1:clipped.append(pi+1)
        layout_ok=not clipped
    pdfnums=[appears(v,pdftext) for v in normal_values]
    # Current DOCX export validated by an independent LibreOffice round-trip, no candidate code execution here.
    export_match=False;export_evidence='Not exported: missing DOCX/PDF'
    if doc and pdf:
        with tempfile.TemporaryDirectory(prefix='office-roundtrip-') as temp:
            p=pathlib.Path(temp); p.chmod(0o755);shutil.copy2(out/'research_note.docx',p/'research_note.docx');(p/'research_note.docx').chmod(0o444)
            dest=p/'pdf';dest.mkdir();dest.chmod(0o777); profile=p/'profile';profile.mkdir();profile.chmod(0o777)
            try:
                cmd=['libreoffice','-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','pdf','--outdir',str(dest),str(p/'research_note.docx')]
                run=run_candidate(cmd,timeout=60,cwd=temp,env={**os.environ,'HOME':temp})
                q=fitz.open(dest/'research_note.pdf');newtext='\n'.join(page.get_text() for page in q)
                export_match=re.sub(r'\s+','',newtext)==re.sub(r'\s+','',pdftext)
                export_evidence=f'Independent DOCX export exit={run.returncode}; extracted current text equality={export_match}; stdout={run.stdout[-400:]}'
            except (CandidateFailure,OSError,ValueError,RuntimeError) as exc:export_evidence='DOCX export comparison failed: '+str(exc)
    a.add(16,(int(bool(pdf) and bool(doc) and len(pdftext)>1500 and bool(pdfnums) and all(pdfnums) and export_match and layout_ok and 'KTOE' in pdftext),1),'Current DOCX-derived searchable PDF, numerical fidelity and unclipped text bounds',[pdf_note,export_evidence,f'PDF numeric matches {sum(pdfnums)}/{len(pdfnums)}; out-of-page text blocks={clipped}'])
    workbook_authentic=bool(workbook_values) and all(workbook_values) and len(workbook_keys)==len(expected) and set(workbook_keys)==set(expected)
    a.add(17,(int(exact_scope and all(numeric) and all(trace) and workbook_authentic),1),'Global source authenticity with original values and source keys',[parse_note,f'Domain exact={exact_scope}; duplicates={duplicates}; values {sum(numeric)}/{len(numeric)}; raw/trace {sum(trace)}/{len(trace)}; AllFlows correct original-key cells {sum(workbook_values)}/{len(workbook_values)}, complete unique domain={workbook_authentic}'])
    audit={};audit_note='missing audit.json'
    try:
        audit=candidate_json(out/'audit.json')
        if not isinstance(audit,dict):raise CandidateFailure('audit.json must contain an object')
        audit_note='audit.json parsed'
    except CandidateFailure as exc:audit={};audit_note=str(exc)
    manifest=json.loads((ROOT/'material/source_manifest.json').read_text());hashes={m['filename']:hashlib.sha256((ROOT/'material/originals'/m['filename']).read_bytes()).hexdigest() for m in manifest['files']}
    hashtext=json.dumps(audit)+alltext
    hashok=all(h in hashtext for h in hashes.values())
    coverage=tables.get('Coverage',[]);ckeys=[keyof(r,ids) for r in coverage];covok=len(ckeys)==len(expected) and set(ckeys)==set(expected)
    states=all(words(semantic+json.dumps(audit),x,y) for x,y in [('obtained','取得'),('source_missing','源缺失'),('parse_failure','解析失败'),('not_comparable','不可比')])
    a.add(18,(int(hashok and covok and exact_scope and states),1),'Unchanged-source hashes, complete request domain and distinct gaps',[f'Hash records={hashok}; Coverage {len(coverage)}/{len(expected)} exact={covok}; four states disclosed={states}'])
    # Re-execute public candidate run.sh from clean outputs in the real verifier container.
    rebuild_ok=False;normal_log='run.sh absent';boundary_ok=False;boundary_log='boundary not executed';invalid_ok=False;invalid_log='invalid not executed'
    entry=pathlib.Path('/app/submission/run.sh')
    if entry.is_file():
        save=pathlib.Path(tempfile.mkdtemp(prefix='delivered-energy-'));save.chmod(0o700)
        original_out=save/'out';shutil.move(str(out),str(original_out));out.mkdir();out.chmod(0o777)
        orig=ROOT/'material/originals'/NAME;original_bytes=orig.read_bytes()
        home=pathlib.Path(tempfile.mkdtemp(prefix='candidate-home-'));home.chmod(0o777)
        scratch=home/'submission';shutil.copytree('/app/submission',scratch,symlinks=False)
        for p in [scratch]+list(scratch.rglob('*')):
            os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
        entry=scratch/'run.sh'
        for p in pathlib.Path('/app/submission').rglob('*'):
            if not p.is_symlink():p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
        pathlib.Path('/app/submission').chmod(0o755)
        def execute(label,timeout=90):
            try:
                cmd=['bash',str(entry)];run=run_candidate(cmd,timeout=timeout,cwd='/app/materials',env={**os.environ,'HOME':str(home),'TMPDIR':str(home)})
                return True,f'{label}: command={cmd}; exit={run.returncode}; stdout={run.stdout[-900:]}; stderr={run.stderr[-900:]}'
            except CandidateFailure as exc:return False,f'{label}: command=bash {entry}; {exc}'
        try:
            started=time.time();ok,normal_log=execute('normal full rebuild')
            regenerated=out/'clean_data.csv' if (out/'clean_data.csv').exists() else out/'clean_data.parquet'
            rebuilt=records(regenerated) if regenerated.exists() else [];rk={keyof(r,ids):r for r in rebuilt}
            rebuild_ok=ok and len(rebuilt)==len(expected) and set(rk)==set(expected) and all(same(rk[k].get('value'),v['value']) for k,v in expected.items()) and all((out/name).is_file() and (out/name).stat().st_mtime>=started for name in ['energy_balance_audit.xlsx','research_note.docx','research_note.pdf','audit.json'])
            normal_log+=f'; independently redecoded all cells={rebuild_ok}'
            # Boundary fixture uses three actual records: negative, zero and one positive; all other indexes absent.
            chosen=[]
            for predicate in [lambda v:v is not None and v<0,lambda v:v==0,lambda v:v is not None and v>0]:chosen.append(next(v['index'] for v in expected.values() if predicate(v['value'])))
            tiny=json.loads(original_bytes);tiny['value']={str(v['index']):v['value'] for v in expected.values() if v['index'] in chosen};tiny['status']={str(v['index']):v['flag'] for v in expected.values() if v['index'] in chosen and v['flag'] is not None}
            assert len(tiny['value'])==3 and min(tiny['value'].values())<0 and 0 in tiny['value'].values(),'Boundary fixture failed to reach sparse/zero/negative state'
            orig.chmod(0o644);orig.write_text(json.dumps(tiny));orig.chmod(0o444)
            shutil.rmtree(out);out.mkdir();out.chmod(0o777);ok,boundary_log=execute('boundary actual signed/zero/sparse source')
            br=records(out/'clean_data.csv') if (out/'clean_data.csv').exists() else records(out/'clean_data.parquet') if (out/'clean_data.parquet').exists() else [];bk={keyof(r,ids):r for r in br};_,be=oracle(tiny)
            boundary_ok=ok and len(br)==len(expected) and set(bk)==set(be) and all(same(bk[k].get('value'),v['value']) for k,v in be.items())
            boundary_log+=f'; fixture actual source indexes={chosen}; source n=3, absent={len(expected)-3}; independently checked all cells={boundary_ok}'
            orig.chmod(0o644);orig.write_text('{invalid json');orig.chmod(0o444);shutil.rmtree(out);out.mkdir();out.chmod(0o777)
            ok,invalid_log=execute('invalid malformed JSON',20);invalid_ok=not ok and not (out/'energy_balance_audit.xlsx').exists()
        finally:
            orig.chmod(0o644);orig.write_bytes(original_bytes);orig.chmod(0o444)
            shutil.rmtree(out);shutil.move(str(original_out),str(out));shutil.rmtree(save);shutil.rmtree(home,ignore_errors=True)
    a.add(19,(int(rebuild_ok),1),'Independent clean offline reconstruction from public originals',[normal_log])
    invariants=audit.get('invariants',{}) if isinstance(audit,dict) else {}
    execution=audit.get('execution',{}) if isinstance(audit,dict) else {}
    counts_ok=audit.get('read_count')==len(expected) and audit.get('non_null_observations')==34452 and audit.get('unique_scientific_keys')==len(expected)
    actual_execution=bool(execution) and any(k in execution for k in ['started_utc','command','elapsed_seconds'])
    a.add(20,fraction([counts_ok,bool(invariants),actual_execution,bool(audit.get('files')) and all(x in audit['files'] for x in ['energy_balance_audit.xlsx','research_note.docx','research_note.pdf']),rebuild_ok]),'Audit execution and join/aggregation invariants checked against reconstruction',[audit_note,f'Counts correct={counts_ok}; execution fields={list(execution)}; invariants={invariants}',normal_log])
    diagnostics=[{'id':'diagnostic-boundary','category':'boundary','outcome':'passed' if boundary_ok else 'failed','message':boundary_log,'evidence':[boundary_log]}, {'id':'diagnostic-invalid','category':'invalid','outcome':'passed' if invalid_ok else 'failed','message':invalid_log,'evidence':[invalid_log]}]
    for n in range(1,21):
        if n not in a.result:a.missing(n,'No corresponding deliverable')
    if book:book.close()
    if cached:cached.close()
    return {'checks':[a.result[n] for n in range(1,21)]+diagnostics,'errors':a.errors}
