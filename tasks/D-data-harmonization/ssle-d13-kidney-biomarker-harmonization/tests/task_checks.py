"""Independent snapshot oracle. Never imports candidate code or reference outputs."""
import os, re, json, math, hashlib, shutil, tempfile, traceback, subprocess
from pathlib import Path
import numpy as np
import pandas as pd
import openpyxl
from lxml import html
from docx import Document
import fitz
from scipy.stats import t
from verifier_runtime import run_candidate, CandidateFailure

WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
SHEETS=['ReadMe','LabDictionary','AdultMerge','UnitChecks','RatioAudit','WeightedSummary','Exclusions','Sources']
ROOT=Path('/app/materials/material')

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def text(frame):return ' '.join(str(x) for x in frame.fillna('').values.flatten()).lower()
def has(s,*alternatives):return any(x.lower() in s.lower() for x in alternatives)
def tokens(s, groups):return all(has(s,*g) for g in groups)
def close(a,b,atol=1e-7,rtol=1e-8):
    try:return bool(np.isclose(float(a),float(b),atol=atol,rtol=rtol,equal_nan=True))
    except (TypeError,ValueError):return False

def oracle():
    manifest=json.loads((ROOT/'source_manifest.json').read_text());frames=[]
    for component in ['DEMO','ALB_CR','BIOPRO']:
        f=pd.read_sas(ROOT/'originals'/f'nh_P_{component}.xpt',format='xport');assert f.SEQN.is_unique
        # Correct the installed XPORT reader's representation of IBM numeric zero,
        # independently before any domain predicates (especially LC and weights).
        for column in f.columns:
            f.loc[f[column].abs()<1e-70,column]=0.0
        f.SEQN=f.SEQN.astype(int).astype(str);frames.append(f)
    full=frames[0].merge(frames[1],on='SEQN',how='left',validate='one_to_one').merge(frames[2],on='SEQN',how='left',validate='one_to_one')
    full['ACR_recalc']=full.URXUMA.div(full.URXUCR.where(full.URXUCR>0)).mul(100)
    adult=full[full.RIDAGEYR>=20].set_index('SEQN');assert len(adult)>0
    for f in manifest['files']:assert digest(ROOT/'originals'/f['filename'])==f['sha256']
    return manifest,frames,full,adult

def load_data(path):
    if (path/'clean_data.parquet').exists():return pd.read_parquet(path/'clean_data.parquet')
    return pd.read_csv(path/'clean_data.csv',dtype={'SEQN':str})
def keyed(frame):
    if 'SEQN' not in frame or frame.SEQN.isna().any() or frame.SEQN.astype(str).duplicated().any():return pd.DataFrame()
    frame=frame.copy();frame['SEQN']=frame.SEQN.map(lambda x:str(int(float(x))) if re.fullmatch(r'\d+(\.0)?',str(x)) else str(x));return frame.set_index('SEQN')
def raw_accuracy(candidate,expected,columns):
    # Identity is global; do not grant row-local credit for fabricated/duplicate/missing participants.
    c=keyed(candidate)
    if c.empty or set(c.index)!=set(expected.index):return 0.,0,len(expected)*len(columns)
    good=0;total=len(expected)*len(columns)
    for name in columns:
        if name not in c:continue
        try:good+=int(np.isclose(pd.to_numeric(c.reindex(expected.index)[name],errors='coerce'),expected[name].astype(float),rtol=2e-10,atol=1e-8,equal_nan=True).sum())
        except (ValueError,TypeError):pass
    return good/total if total else 0.,good,total

def design(full,variable,valid):
    # Independent PSU pair contrast computation, including zero-contribution non-domain PSUs.
    use=full.loc[valid];den=float(use.WTMECPRP.sum())
    if not den:return None
    mean=float(np.dot(use.WTMECPRP,use[variable])/den)
    base=full[(full.WTMECPRP>0)&full.SDMVSTRA.notna()&full.SDMVPSU.notna()]
    totals={tuple(x):0. for x in base[['SDMVSTRA','SDMVPSU']].drop_duplicates().values}
    for h,p,w,y in use[['SDMVSTRA','SDMVPSU','WTMECPRP',variable]].itertuples(index=False,name=None):totals[(h,p)]+=w*(y-mean)/den
    variance=0.
    for h in set(k[0] for k in totals):
        z=[v for (hh,p),v in totals.items() if hh==h];m=len(z)
        if m<2:return (mean,None,None,None,len(use))
        # sum of pairwise contrasts equals m times squared deviations.
        variance+=sum((z[i]-z[j])**2 for i in range(m) for j in range(i))/(m-1)
    domain=use[['SDMVSTRA','SDMVPSU']].drop_duplicates();df=len(domain)-domain.SDMVSTRA.nunique();se=math.sqrt(variance)
    return mean,se,mean-t.ppf(.975,df)*se,mean+t.ppf(.975,df)*se,len(use)

def summary_validation(frame,full):
    details=[];good=0;eligible=0
    if frame.empty:return 0.,['WeightedSummary absent or empty']
    # Accept equivalent column descriptions rather than requiring an output JSON API.
    aliases={'measure':['measure','variable','field','指标'],'estimate':['estimate','mean','weighted_mean','加权估计'],'SE':['SE','se','design_se','标准误'],'n':['n','unweighted_n','未加权n'],'domain':['domain','分析域'],'CI_low':['CI_low','ci_low','lower','lcl'],'CI_high':['CI_high','ci_high','upper','ucl']}
    cols={k:next((x for x in choices if x in frame),None) for k,choices in aliases.items()}
    if not all(cols[k] for k in ['measure','estimate','SE','n']):return 0.,['No identifiable measure/estimate/SE/n columns: '+str(list(frame.columns))]
    seen=set()
    for _,row in frame.iterrows():
        v=str(row[cols['measure']]);v='ACR_recalc' if has(v,'acr','ratio','urda') else v
        if v not in full:continue
        domain=str(row[cols['domain']]) if cols['domain'] else ''
        valid=(full.RIDAGEYR>=20)&(full.RIDSTATR==2)&(full.WTMECPRP>0)&full[v].notna()
        if has(domain,'joint','complete-case','共同'):valid &= full.ACR_recalc.notna()&full.LBXSCR.notna()
        if has(domain,'omit below','exclude below','uncensored'):valid &= (full.URDUMALC==0)&(full.URDUCRLC==0)
        expected=design(full,v,valid);eligible+=1;seen.add(v)
        if expected is None:
            missing=lambda value: pd.isna(value) or str(value).strip().lower() in ('','none','not estimable','nan')
            ok=close(row[cols['n']],0,0,0) and missing(row[cols['estimate']]) and missing(row[cols['SE']]) and has(str(row.get('reason','')),'no observed','empty','no valid','不可估计')
        else:
            ok=close(row[cols['estimate']],expected[0],1e-5,1e-5) and close(row[cols['n']],expected[4],0,0) and close(row[cols['SE']],expected[1],1e-5,1e-5)
        for k,pos in [('CI_low',2),('CI_high',3)]:
            if cols[k] and expected is not None:ok &= close(row[cols[k]],expected[pos],1e-4,1e-5)
        good+=int(ok);details.append(f'{v}, {domain}: n/mean/design-SE/CI match={bool(ok)}; independently expected={expected}')
    if not {'ACR_recalc','LBXSCR'}.issubset(seen):return 0.,details+['Missing core ratio/serum creatinine summaries']
    return good/eligible if eligible else 0.,details

def document_text(doc):return '\n'.join([p.text for p in doc.paragraphs]+[c.text for tb in doc.tables for row in tb.rows for c in row.cells])

def evaluate(output_dir):
    checks=[];errors=[]
    def score(n,fraction,observations,category='normal'):
        weight=WEIGHTS[n-1];fraction=max(0.,min(1.,float(fraction)));points=weight*fraction
        evidence=[str(x) for x in observations] or ['No observable candidate evidence']
        evidence.append(f'Public aggregation: eligible-object fraction {fraction:.8f} of 1; points {points:g}/{weight}; global identity/design/source gates applied where relevant.')
        checks.append({'id':f'C20-R{n:02}','rubric_id':f'C20-R{n:02}','max_points':weight,'points':points,'category':category,'outcome':'passed' if fraction==1 else 'failed','message':evidence[0][:500],'evidence':evidence})
    manifest,frames,full,adult=oracle()  # Any setup/source exception is a real verifier error, not a candidate zero.
    out=Path('/app/out');sheets={};wb=None;messages=[]
    try:
        wb=openpyxl.load_workbook(out/'nhanes_renal_lab.xlsx',read_only=False,data_only=False)
        for name in wb.sheetnames:
            rows=list(wb[name].values)
            if rows:sheets[name]=pd.DataFrame(rows[1:],columns=[str(x) for x in rows[0]])
    except (OSError,ValueError,KeyError,Exception) as exc:
        # Office parser rejects corrupt candidate bytes. This handler covers only candidate document decoding.
        messages.append('Workbook unreadable: '+type(exc).__name__+': '+str(exc)[:200])
    sheet=lambda name:sheets.get(name,pd.DataFrame())
    data=pd.DataFrame()
    try:data=load_data(out)
    except (OSError,ValueError,Exception) as exc:messages.append('Clean data absent/malformed: '+str(exc)[:200])
    doc=None;dt='';pdf=None;pt='';pdf_geometry=False
    try:doc=Document(out/'research_note.docx');dt=document_text(doc)
    except Exception as exc:messages.append('Word absent/malformed: '+str(exc)[:150])
    try:
        pdf=fitz.open(out/'research_note.pdf');pt='\n'.join(p.get_text() for p in pdf)
        pdf_geometry=all(all(fitz.Rect(b[:4]).x0>=-1 and fitz.Rect(b[:4]).y0>=-1 and fitz.Rect(b[:4]).x1<=p.rect.width+1 and fitz.Rect(b[:4]).y1<=p.rect.height+1 for b in p.get_text('blocks')) for p in pdf)
    except Exception as exc:messages.append('PDF absent/malformed: '+str(exc)[:150])
    rt=text(sheet('ReadMe'));dictionary=sheet('LabDictionary');dtext=text(dictionary);ratio=sheet('RatioAudit');ut=text(sheet('UnitChecks'));ex=text(sheet('Exclusions'));st=text(sheet('Sources'))
    docs=(rt+' '+dt.lower());alltext=docs+' '+dtext
    rawcols=[c for c in full.columns if c not in ['SEQN','ACR_recalc']]
    datafrac,ng,nt=raw_accuracy(data,adult,rawcols)
    mergefrac,mg,mt=raw_accuracy(sheet('AdultMerge'),adult,rawcols)
    ratiofrac,rg,rn=raw_accuracy(ratio,adult,['URXUMA','URXUCR','URDACT','ACR_recalc'])
    required_lab=[c for f in frames[1:] for c in f.columns if c!='SEQN'];dict_good=0
    for field in required_lab:
        rows=dictionary[dictionary.astype(str).apply(lambda col:col.str.contains(field,regex=False)).any(axis=1)] if not dictionary.empty else pd.DataFrame()
        txt=text(rows)
        if field.lower() in txt and has(txt,'nhdoc','cdc.gov','p_biopro','p_alb_cr') and has(txt,'unit','mg/','ug/','umol','mmol','g/','iu/','u/','code','identifier'):dict_good+=1
    score(1,dict_good/len(required_lab),[f'LabDictionary field-by-field source/unit evidence: {dict_good}/{len(required_lab)} laboratory fields'])
    unit_ok=tokens(ut+' '+rt,[['100'],['mg/g'],['mg/dl'],['ug/ml','µg/ml','μg/ml'],['g/l'],['88.4']])
    score(2,ratiofrac*int(unit_ok),[f'Ratio/unit row accuracy {rg}/{rn}; documented conversions including ug/mL, mg/dL, mg/g, g/L and 88.4: {unit_ok}'])
    rc=keyed(ratio);delta_ok=0;rounding=tokens(rt,[['round','舍入'],['0.005','2 decimal','two decimal','两位']])
    if not rc.empty and set(rc.index)==set(adult.index):
        for alias in ['ACR_delta','difference','delta','差异']:
            if alias in rc:
                expect=adult.ACR_recalc-adult.URDACT
                delta_ok=float(np.isclose(pd.to_numeric(rc.reindex(adult.index)[alias],errors='coerce'),expect,atol=1e-7,rtol=1e-7,equal_nan=True).mean());break
    score(3,min(ratiofrac,delta_ok)*int(rounding),[f'Official/recomputed rows {rg}/{rn}; difference correct fraction {delta_ok}; rounding disclosed={rounding}'])
    censor=tokens(alltext,[['0.30','0.3'],['5.00','5.0'],['sqrt','square root','平方根'],['already','不重复','no repeat','preserve'],['urdumalc'],['urducrlc']])
    fillfrac,fg,fn=raw_accuracy(data,adult,['URXUMA','URXUCR','URDUMALC','URDUCRLC'])
    censored=adult[(adult.URDUMALC==1)|(adult.URDUCRLC==1)]
    score(4,fillfrac*int(censor),[f'Released analyte/status values correct {fg}/{fn}; adult below-LLOD records observed={len(censored)}; substitution rules disclosed={censor}'],'boundary')
    identity=not keyed(data).empty and set(keyed(data).index)==set(adult.index)
    ledger=sheet('Exclusions')
    ledger_text=ex+' '+' '.join(map(str,ledger.columns))+' '+rt
    exclusion_ok=tokens(ledger_text,[['input','输入'],['excluded','排除'],['retained','保留'],['seqn','keys','主键']])
    ledger_details=[]
    if {'input_n','excluded_n','retained_n','excluded_keys'}.issubset(ledger.columns):
        previous=set(full.SEQN)
        adult_keys=set(adult.index)
        reached_adult=False
        groups=list(ledger.groupby('step',sort=False,dropna=False)) if 'step' in ledger else []
        exclusion_ok &= bool(groups)
        for label,rows in groups:
            observed_keys=[k.strip() for value in rows.excluded_keys.dropna() for k in str(value).split(';') if k.strip()]
            removed=set(observed_keys)
            current=previous-removed
            counts=(len(previous),len(removed),len(current))
            ok=all(all(close(row[c],n,0,0) for c,n in zip(['input_n','excluded_n','retained_n'],counts)) for _,row in rows.iterrows())
            ok &= len(observed_keys)==len(removed) and removed.issubset(previous)
            exclusion_ok &= ok
            reached_adult |= current==adult_keys
            ledger_details.append(f'{label}: source-key input/excluded/retained={counts}; exact key/count closure={ok}')
            previous=current
        exclusion_ok &= reached_adult
        ledger_details.append(f'Age>=20 domain reached with exact official keys={reached_adult}; later availability/sensitivity stages may differ by declared analysis')
    else:
        exclusion_ok=False
    score(5,min(datafrac,mergefrac)*int(exclusion_ok),[f'Adult domain identity={identity}; data raw accuracy={ng}/{nt}; AdultMerge={mg}/{mt}; one-to-one/exclusion ledger={exclusion_ok}']+ledger_details)
    weights=tokens(docs+' '+text(sheet('WeightedSummary')),[['wtmecprp'],['exam','mec','体检'],['subsample','fasting','子样本'],['denominator','least common','组件']]) and not has(text(sheet('WeightedSummary')),'wtintprp')
    score(6,int(weights and identity),[f'Component-derived positive MEC examination weight rationale and no interview-weight summaries={weights}; identity={identity}'])
    period=tokens(docs,[['2017'],['2020'],['pre-pandemic','疫情前'],['20'],['annual','年度']])
    score(7,int(identity and period),[f'Complete age>=20 identity {len(keyed(data))}/{len(adult)}; combined-period/no annual-trend disclosure={period}'])
    peak_ok=[]
    for c in ['URXUMA','URXUCR','ACR_recalc','LBXSCR','LBXSBU']:
        row=adult[c].idxmax();cand=keyed(data);ok=not cand.empty and c in cand and row in cand.index and close(cand.loc[row,c],adult.loc[row,c],1e-6)
        peak_ok.append(bool(ok))
    score(8,sum(peak_ok)/len(peak_ok)*int(identity and has(docs,'no arbitrary','no pathological','not deleted','不删除','保留')),[f'Extreme-value preservation {sum(peak_ok)}/{len(peak_ok)} variables, complete domain={identity}'])
    clinical=tokens(docs,[['single','cross-sectional','单次'],['three months','3 months','三个月'],['no chronic kidney disease diagnosis prevalence','no ckd','不报告','不能诊断']])
    score(9,int(bool(doc) and clinical),[f'Office explanation of single-observation persistence and no diagnostic prevalence={clinical}'])
    sf,sd=summary_validation(sheet('WeightedSummary'),full)
    design_doc=tokens(docs,[['sdmvpsu'],['sdmvstra'],['taylor','泰勒'],['domain','域'],['zero','零'],['psu']])
    score(10,sf*int(design_doc),[f'Independently reconstructed weighted means and PSU-contrast variance; fraction {sf}; design disclosed={design_doc}']+sd)
    boundary=has(docs,'no egfr','no eGFR','eGFR equation or ranking','不计算egfr') and not any(has(c,'egfr') for c in data.columns)
    score(11,int(bool(doc) and boundary),[f'Explicit eGFR non-estimation boundary, no derived eGFR field={boundary}'])
    trace=tokens(text(ratio)+rt,[['seqn'],['nh_p_alb_cr','p_alb_cr.xpt'],['acr','ratio']])
    score(12,min(ratiofrac,sf)*int(trace),[f'Ratio record reconciliation {rg}/{rn}; summary reconciliation={sf}; record source tracing={trace}'])
    sheet_ok=0;types_ok=True
    if wb:
        for name in SHEETS:
            if name in wb and wb[name].max_row>1 and wb[name].freeze_panes and wb[name].auto_filter.ref:sheet_ok+=1
        if 'AdultMerge' in wb:
            heads=[c.value for c in wb['AdultMerge'][1]]
            if 'SEQN' in heads:types_ok=all(isinstance(row[heads.index('SEQN')].value,str) for row in wb['AdultMerge'].iter_rows(min_row=2))
    score(13,sheet_ok/len(SHEETS)*int(types_ok),[f'Populated/filter/freeze sheets {sheet_ok}/{len(SHEETS)}; SEQN text type={types_ok}; parse issues={messages}'])
    formula_errors=[];external=False
    if wb:
        external=bool(wb._external_links)
        for ws in wb:
            for row in ws:
                for cell in row:
                    if cell.data_type=='e' or (cell.data_type=='f' and '[' in str(cell.value)):formula_errors.append(f'{ws.title}!{cell.coordinate}')
    tracecalc=tokens(rt,[['formula','公式'],['row','cell','单元格'],['acr_recalc','ratio'],['summar','汇总']])
    score(14,int(bool(wb) and not external and not formula_errors and tracecalc),[f'Calculation trace={tracecalc}; native formula errors/external private links={formula_errors[:10]}/{external}'])
    # Verify actual report tables against independent results, not claims in audit.json.
    numeric_table_ok=False;matched=0
    if doc and len(doc.tables)>=2:
        allcells=[c.text for tb in doc.tables for row in tb.rows for c in row.cells]
        numeric=[float(v) for c in allcells for v in re.findall(r'(?<![A-Za-z])[-+]?\d+\.\d+',c)]
        for v in ['ACR_recalc','LBXSCR']:
            valid=(full.RIDAGEYR>=20)&(full.RIDSTATR==2)&(full.WTMECPRP>0)&full[v].notna();expect=design(full,v,valid)
            matched+=int(any(close(x,expect[0],.00011,1e-7) for x in numeric))
        numeric_table_ok=matched==2
    narrative=tokens(dt.lower(),[['source','来源'],['missing','缺失'],['limit','限制'],['find','结果','mean'],['nh_p_demo','p_demo']])
    score(15,int(bool(doc) and len(doc.tables)>=2 and numeric_table_ok and narrative),[f'Editable report actual table count={len(doc.tables) if doc else 0}; core independent means matched={matched}/2; source/method/findings/limits narrative={narrative}'])
    # Compare delivered PDF with fresh rendering of candidate DOCX, including searchability and page geometry.
    fidelity=False;render_note='No DOCX/PDF pair'
    if doc and pdf:
        with tempfile.TemporaryDirectory(prefix='pdf-fidelity-') as tmp:
            cmd=['libreoffice','-env:UserInstallation=file://'+tmp+'/profile','--headless','--convert-to','pdf','--outdir',tmp,str(out/'research_note.docx')]
            previous_umask=os.umask(0o022)
            try:
                result=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
            finally:
                os.umask(previous_umask)
            rebuilt=Path(tmp)/'research_note.pdf'
            if result.returncode or not rebuilt.exists():
                errors.append({'error':'Verifier DOCX rendering failed: '+repr(cmd)+' code='+str(result.returncode)+' '+result.stdout[-500:]+result.stderr[-500:]})
            else:
                other=fitz.open(rebuilt);expected_text=' '.join(' '.join(p.get_text().split()) for p in other)
                got=' '.join(pt.split());fidelity=bool(got) and expected_text==got
                render_note=f'Delivered pages={len(pdf)}, rebuilt pages={len(other)}, native text exact after whitespace={fidelity}'
                # Render each page to ensure native objects can actually paint; clipped blocks checked above.
                for p in pdf:p.get_pixmap(matrix=fitz.Matrix(.4,.4),alpha=False)
    score(16,int(fidelity and pdf_geometry and numeric_table_ok),[render_note,f'Searchable chars={len(pt)}; text blocks inside page={pdf_geometry}; current Word numbers match independent workbook science={numeric_table_ok}'])
    provenance=has(' '.join(map(str,data.columns)),'source')
    score(17,datafrac*int(provenance),[f'Every original adult value against immutable snapshots {ng}/{nt}; no extra/missing/duplicate respondent keys={identity}; source locator columns={provenance}'])
    sourcegood=sum(int(f['sha256'] in st and f['filename'].lower() in st and f['upstream_url'].lower() in st and f['retrieved_at_utc'].lower() in st) for f in manifest['files'])
    gaps=tokens(rt,[['obtained','取得'],['source_missing','源缺失'],['parse_failed','解析失败'],['incomparable','不可比']])
    score(18,sourcegood/len(manifest['files'])*int(gaps),[f'Exact official URL/retrieval/hash source rows {sourcegood}/{len(manifest["files"])}; four-way gaps disclosure={gaps}'])
    # Save delivered content before rebuilding; no shared agent state is relied upon.
    audit={}
    try:audit=json.loads((out/'audit.json').read_text())
    except (OSError,ValueError) as exc:messages.append('audit absent/malformed '+str(exc)[:200])
    audit_ok=isinstance(audit,dict) and isinstance(audit.get('read_counts'),dict) and audit.get('read_counts')==dict(zip(['DEMO','ALB_CR','BIOPRO'],map(len,frames)))
    inv=audit.get('files',[]) if isinstance(audit,dict) else []
    inventory_ok=isinstance(inv,list) and len(inv)>=4 and all(isinstance(f,dict) and (out/str(f.get('filename',''))).is_file() and f.get('sha256')==digest(out/f['filename']) for f in inv)
    join=audit.get('join',{}) if isinstance(audit,dict) else {}
    join_ok=isinstance(join,dict) and join.get('input_n')==len(frames[0]) and join.get('output_n')==len(frames[0])
    execution=isinstance(audit,dict) and bool(audit.get('started_utc')) and bool(audit.get('finished_utc')) and isinstance(audit.get('pdf_export'),dict) and audit['pdf_export'].get('exit_code')==0
    score(20,(int(audit_ok)+int(inventory_ok)+int(join_ok)+int(execution))/4,[f'Actual source read counts={audit_ok}; delivered file hashes/inventory={inventory_ok}; left-join invariant={join_ok}; execution/export record={execution}; independent numerical science checked separately'])
    saved=Path(tempfile.mkdtemp(prefix='c20-delivered-'))
    if out.exists():shutil.copytree(out,saved/'out')
    rebuild=[];normal=False;repeat=False;invalid=False
    entry=Path('/app/submission/run.sh')
    if entry.is_file():
        env=dict(os.environ,HOME='/tmp/c20-candidate-home',TMPDIR='/tmp',XDG_CACHE_HOME='/tmp/c20-candidate-home/cache')
        home=Path(env['HOME']);home.mkdir(exist_ok=True);os.chown(home,65534,65534);home.chmod(0o700)
        env.update(USER='nobody',LOGNAME='nobody',XDG_CONFIG_HOME=str(home/'config'),XDG_DATA_HOME=str(home/'data'),XDG_RUNTIME_DIR=str(home/'runtime'))
        for name in ['cache','config','data','runtime']:
            directory=home/name;directory.mkdir(exist_ok=True);os.chown(directory,65534,65534);directory.chmod(0o700)
        # Root's fresh PDF fidelity export can initialize shared extension caches
        # under a restrictive verifier umask. LibreOffice's installation-level
        # bootstrap files must remain readable to the demoted public CLI.
        for shared in [Path('/tmp/lu'),Path('/var/cache/libreoffice'),Path('/var/lib/libreoffice'),Path('/usr/lib/libreoffice/share/extensions')]:
            if shared.is_dir():
                for directory,dirs,files in os.walk(shared):
                    Path(directory).chmod(0o755)
                    for filename in files:(Path(directory)/filename).chmod(0o644)
        # Public copy, no private results. Give candidate a writable owned working source directory.
        for p in Path('/app/submission').rglob('*'):
            if p.is_symlink():continue
            os.chown(p,65534,65534)
            if p.is_file():p.chmod(0o755 if p.suffix=='.sh' else 0o644)
        os.chown('/app/submission',65534,65534);Path('/app/submission').chmod(0o755)
        diagnostic_code="""import os,json,pathlib
bad=[]
for root in ['/usr/lib/libreoffice','/usr/share/libreoffice','/var/lib/libreoffice','/var/cache/libreoffice','/tmp/lu']:
 if not os.path.exists(root):continue
 for directory,dirs,files in os.walk(root):
  for name in [directory]+[os.path.join(directory,n) for n in dirs+files]:
   if not os.access(name,os.R_OK | (os.X_OK if os.path.isdir(name) else 0)):
    bad.append((name,oct(os.stat(name).st_mode & 0o777)))
print(json.dumps({'unreadable_office_assets':bad[:100],'env':{k:v for k,v in os.environ.items() if k.startswith(('HOME','XDG','UNO','URE','SAL','PYTHON'))}}))
"""
        diagnostic=run_candidate(['/usr/bin/python3','-c',diagnostic_code],timeout=15,cwd='/tmp',env=env)
        rebuild.append('Demoted office runtime diagnostic: '+diagnostic.stdout[-14000:])
        for label in ['normal-empty-output','boundary-repeat-output']:
            if label.startswith('normal'):
                shutil.rmtree(out);out.mkdir();out.chmod(0o777)
            try:
                result=run_candidate(['bash',str(entry)],timeout=90,cwd='/app/materials',env=env)
                regenerated=load_data(out);frac,gg,tt=raw_accuracy(regenerated,adult,rawcols)
                complete=all((out/n).is_file() and (out/n).stat().st_size>100 for n in ['nhanes_renal_lab.xlsx','research_note.docx','research_note.pdf','audit.json'])
                good=frac==1 and complete
                rebuild.append(f'{label}: command=bash {entry}; exit={result.returncode}; science {gg}/{tt}; complete={complete}; stdout={result.stdout[-300:]}; stderr={result.stderr[-300:]}')
                if label.startswith('normal'):normal=good
                else:repeat=good
            except CandidateFailure as exc:rebuild.append(label+': '+str(exc))
            except (OSError,ValueError) as exc:rebuild.append(label+': absent/malformed regenerated artifact: '+str(exc))
        # Meaningful negative scenario: originals inaccessible to candidate UID.
        # chmod works for image-layer/mounted directory trees where rename can be EXDEV.
        original=ROOT/'originals';original_mode=original.stat().st_mode & 0o777
        original.chmod(0o000)
        try:
            shutil.rmtree(out);out.mkdir();out.chmod(0o777)
            try:
                result=run_candidate(['bash',str(entry)],timeout=30,cwd='/app/materials',env=env)
                invalid=not any(out.iterdir());rebuild.append(f'invalid missing originals: exit={result.returncode}; no fabricated output={invalid}; stdout={result.stdout[-300:]}; stderr={result.stderr[-300:]}')
            except CandidateFailure as exc:
                invalid=not (out/'clean_data.csv').exists() and not (out/'clean_data.parquet').exists()
                rebuild.append('invalid missing originals: '+str(exc)+'; no fabricated clean observations='+str(invalid))
        finally:original.chmod(original_mode)
    else:rebuild.append('Missing /app/submission/run.sh')
    score(19,int(normal and repeat),rebuild,'boundary')
    for label,category,ok in [('rebuild-normal','normal',normal),('rebuild-repeat','boundary',repeat),('missing-originals','invalid',invalid)]:
        checks.append({'id':label,'category':category,'outcome':'passed' if ok else 'failed','message':'Public run.sh scenario: '+label,'evidence':rebuild})
    if out.exists():shutil.rmtree(out)
    if (saved/'out').exists():shutil.copytree(saved/'out',out)
    shutil.rmtree(saved)
    checks.sort(key=lambda x:x['id'])
    return {'checks':checks,'errors':errors}
