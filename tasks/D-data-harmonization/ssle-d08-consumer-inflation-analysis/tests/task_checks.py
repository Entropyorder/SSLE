"""Independent C10 source oracle, native artifact inspection and offline rebuild."""
import os, re, json, math, hashlib, csv, shutil, tempfile, traceback, subprocess, zipfile
from pathlib import Path
from collections import defaultdict, Counter
import pandas as pd
import openpyxl
from docx import Document
import fitz
from verifier_runtime import run_candidate, CandidateFailure, candidate_json

WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
SHEETS=['ReadMe','MonthlyRates','Definitions','AnnualDescriptives','PeakMonths','Coverage','Sources']
BASE=Path('/app/materials/material')

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def number(v):
    if v is None or str(v).strip().lower() in ('','nan','none','missing','na','n/a',':'):return None
    try:
        n=float(v)
        return n if math.isfinite(n) else None
    except (ValueError,TypeError):return None

def eq(a,b,tol=1e-8):
    a=number(a);b=number(b)
    return a is None and b is None or a is not None and b is not None and abs(a-b)<=tol*max(1,abs(b))
def norm(s):return re.sub(r'[^a-z0-9]','',str(s).lower())
ALIASES={'coicop':['coicop','categorycode','classcode','category'],'geo':['geo','country','countrycode'],'time':['time','monthcode','period','yearmonth','date'],'year':['year'],'month':['month','monthnumber'],'rate':['rate','value','normalizedvalue','normalisedvalue','rch_a','annualrate','yoyrate'],'raw_value':['rawvalue','originalvalue','sourcevalue'],'status':['status','flag','statuscode','rawstatus'],'unit':['unit','unitcode'],'source_index':['sourceindex','flatindex','recordindex','sourceposition'],'source_file':['sourcefile','filename','source'],'gap_reason':['gapreason','missingreason','coveragestatus'],'n':['n','validn','validmonths','nmonths','validmonthcount'],'available_mean':['availablemean','mean','descriptivemean','meanrate','annualmean'],'peak_rate':['peakrate','maxrate','peak','maximum'],'peak_months':['peakmonths','months','allpeakmonths','peakmonth'],'label':['label','categorylabel','description'],'main':['main','mainanalysis','selected'],'parent':['parent','parentcode'],'valid':['valid','valuevalid','isvalid']}
def canonical(cols):
    lookup={norm(c):c for c in cols}; result={}
    for name,aliases in ALIASES.items():
        for alias in [name]+aliases:
            if norm(alias) in lookup:result[name]=lookup[norm(alias)];break
    return result

def oracle():
    raw=json.loads((BASE/'originals/full_eu_prc_hicp_manr.json').read_text())
    manifest=json.loads((BASE/'source_manifest.json').read_text())
    for f in manifest['files']:
        if digest(BASE/'originals'/f['filename'])!=f['sha256']:raise RuntimeError('Baked source hash mismatch')
    ids=raw['id']; sizes=raw['size']; axes=[]
    for d in ids:
        x=raw['dimension'][d]['category']['index'];axes.append(x if isinstance(x,list) else [k for k,v in sorted(x.items(),key=lambda kv:kv[1])])
    vals=raw['value'];sts=raw.get('status',{}); rows={};annual=defaultdict(list);series=defaultdict(list)
    for i in range(math.prod(sizes)):
        rem=i;coords=[0]*len(sizes)
        for j in range(len(sizes)-1,-1,-1):coords[j]=rem%sizes[j];rem//=sizes[j]
        d={name:axes[j][coords[j]] for j,name in enumerate(ids)}
        if d['geo'] not in {'DE','ES','FR','IT','NL','PL'} or not '2015-01'<=d['time']<='2023-12':continue
        key=(d['coicop'],d['geo'],d['time']);v=vals.get(str(i)) if isinstance(vals,dict) else vals[i]
        st=sts.get(str(i),'') if isinstance(sts,dict) else sts[i]
        rows[key]=(v,st or '',i)
        annual[(key[0],key[1],int(key[2][:4]))].append(v)
        series[key[:2]].append((key[2],v))
    if len(rows)!=467*6*108 or sum(v[0] is not None for v in rows.values())!=256852:raise RuntimeError('Unexpected actual fixture domain')
    missing=[k for k,v in rows.items() if v[0] is None];negative=[k for k,v in rows.items() if v[0] is not None and v[0]<0]
    if not missing or not negative:raise RuntimeError('Boundary fixtures do not reach source gaps/negative values')
    return raw,manifest,rows,annual,series

def load_clean(root):
    p=root/'clean_data.csv'
    try:
        if p.exists():df=pd.read_csv(p,dtype=str,keep_default_na=False)
        elif (root/'clean_data.parquet').exists():df=pd.read_parquet(root/'clean_data.parquet').fillna('')
        else:return {},{},'No clean data CSV or Parquet'
    except (ValueError,OSError,pd.errors.ParserError) as exc:return {},{},'Malformed clean data: '+str(exc)
    cols=canonical(df.columns)
    if not all(k in cols for k in ('coicop','geo','time','rate')):return {},cols,'Clean data lacks identifiable scientific keys/rate'
    found={};dups=0
    for row in df.to_dict('records'):
        t=str(row[cols['time']])[:10];t=t[:7] if re.match(r'^\d{4}-\d{2}',t) else t
        key=(str(row[cols['coicop']]),str(row[cols['geo']]),t)
        if key in found:dups+=1
        found[key]={k:row[v] for k,v in cols.items()}
    return found,cols,f'{len(df)} rows, {len(found)} unique keys, duplicates={dups}'

def table(wb,name):
    if wb is None or name not in wb.sheetnames:return [],{}
    it=wb[name].iter_rows(values_only=True)
    head=next(it,());cols=canonical(head); offsets={k:head.index(v) for k,v in cols.items()}
    for i,h in enumerate(head):
        if h is not None and str(h) not in offsets:offsets[str(h)]=i
    return [{k:r[j] if j<len(r) else None for k,j in offsets.items()} for r in it if any(v is not None for v in r)],cols

def text_of_sheet(wb,name):
    if wb is None or name not in wb.sheetnames:return ''
    return '\n'.join(' '.join(str(v) for v in r if v is not None) for r in wb[name].iter_rows(values_only=True))

def evaluate(output_dir):
    checks=[];errors=[];root=Path('/app/out')
    def add(n,parts,message,observations,category='normal',global_rule=False):
        ident=f'C10-R{n:02d}';w=WEIGHTS[n-1]
        ok=sum(bool(x) for x in parts);den=len(parts) or 1
        fraction=(1 if ok==den else 0) if global_rule else ok/den
        pts=w*fraction
        checks.append({'id':ident,'rubric_id':ident,'max_points':w,'points':pts,'category':category,'outcome':'passed' if pts==w else 'failed','message':message,'evidence':[f'Aggregation: {"global all-or-nothing" if global_rule else "correct eligible objects / eligible objects"}; observed {ok}/{den}.']+[str(x) for x in observations]})
    try:
        raw,manifest,expected,annual,series=oracle()
        found,cols,cleanmsg=load_clean(root)
        expected_keys=set(expected);matched=expected_keys & set(found)
        valok={k:eq(found[k].get('rate'),expected[k][0]) for k in matched}
        wb=None;wberr=''
        try:wb=openpyxl.load_workbook(root/'hicp_monthly_brief.xlsx',read_only=True,data_only=True)
        except (OSError,ValueError,KeyError,zipfile.BadZipFile) as exc:wberr=str(exc)
        ar,ac=table(wb,'AnnualDescriptives');pr,pc=table(wb,'PeakMonths');definitions,dc=table(wb,'Definitions')
        aindex={(str(r.get('coicop')),str(r.get('geo')),int(number(r.get('year')) or 0)):r for r in ar}
        pindex={(str(r.get('coicop')),str(r.get('geo'))):r for r in pr}
        readme=text_of_sheet(wb,'ReadMe');deftext=text_of_sheet(wb,'Definitions');srctext=text_of_sheet(wb,'Sources')
        doc=None;doctext='';tables=[];pdf=None;pdftext='';office_errors=[]
        try:
            doc=Document(root/'research_note.docx');tables=doc.tables
            doctext='\n'.join(p.text for p in doc.paragraphs)+'\n'+'\n'.join(' '.join(c.text for c in r.cells) for t in tables for r in t.rows)
        except (OSError,ValueError,KeyError,zipfile.BadZipFile) as exc:office_errors.append('DOCX: '+str(exc))
        except Exception as exc:
            # python-docx's PackageNotFoundError is a missing candidate file, not infrastructure.
            if type(exc).__name__=='PackageNotFoundError':office_errors.append(str(exc))
            else:raise
        try:
            pdf=fitz.open(root/'research_note.pdf');pdftext='\n'.join(p.get_text() for p in pdf)
        except (OSError,ValueError,RuntimeError) as exc:office_errors.append('PDF: '+str(exc))
        alltext=(readme+'\n'+deftext+'\n'+doctext).lower()
        def says(*terms):return any(t.lower() in alltext for t in terms)
        unitparts=[str(found[k].get('unit','')).upper()=='RCH_A' and valok[k] for k in expected_keys if k in found]
        add(1,[len(matched)==len(expected),bool(unitparts) and all(unitparts),says('annual rate of change','同比'),says('not an index','不是指数')], 'Rate identity and untransformed source values', [cleanmsg,'Unit metadata: '+str(raw['dimension']['unit']['category'])],global_rule=True)
        add(2,[k in found and (str(found[k].get('year',k[2][:4]))==k[2][:4]) and (number(found[k].get('month',k[2][5:]))==int(k[2][5:])) for k in expected], 'Full monthly domain, sequence and endpoints', [f'Expected {len(expected)} keys; matched {len(matched)}; endpoints 2015-01 and 2023-12'],category='boundary')
        missing=[k for k,v in expected.items() if v[0] is None]
        aparts=[];a_mean_parts=[];annual_details=[]
        for k,values in annual.items():
            valid=[v for v in values if v is not None];n=len(valid);r=aindex.get(k,{})
            complete=r.get('complete_year_eligible',r.get('complete_eligible'))
            eligibility_ok=(str(complete).lower() in ('true','1','yes'))==(n==12) if complete is not None else ('n' in r and says('complete','资格'))
            sensitivity_ok=eq(r.get('complete_mean'),sum(valid)/n if n==12 else None) if 'complete_mean' in r else True
            aparts.append(number(r.get('n'))==n and eligibility_ok and sensitivity_ok)
            a_mean_parts.append(eq(r.get('available_mean'),sum(valid)/n if n else None) and bool(r))
            if n not in (0,12) and len(annual_details)<3:annual_details.append(f'{k}: actual n={n}; output={r}')
        gap_parts=[k in found and number(found[k].get('rate')) is None for k in missing]
        add(3,[bool(gap_parts) and all(gap_parts),bool(aparts) and all(aparts),says('no zero','never zero','不补零'),says('complete','资格')], 'Missing values, annual n and eligibility sensitivity', [f'Actual missing cells={len(missing)}; annual groups={len(annual)}']+annual_details,category='boundary')
        add(4,[bool(a_mean_parts) and all(a_mean_parts),says('descriptive','描述'),says('no expenditure weights','without expenditure weights','没有支出权重'),says('not official annual','not an official','不能冒充')], 'Descriptive annual means, no manufactured weighted contributions', [f'Means correct {sum(a_mean_parts)}/{len(a_mean_parts)}; available vs complete-year policy in ReadMe'],global_rule=True)
        peakparts=[];ties=[]
        for k,items in series.items():
            valid=[v for t,v in items if v is not None];mx=max(valid) if valid else None;months={t for t,v in items if v is not None and v==mx}
            r=pindex.get(k,{})
            actual=set(re.findall(r'\d{4}-\d{2}',str(r.get('peak_months',''))))
            peakparts.append(bool(r) and eq(r.get('peak_rate'),mx) and actual==months)
            if len(months)>1 and len(ties)<3:ties.append(f'{k}: expected tied peak={mx}, months={sorted(months)}, delivered={r}')
        if not ties:raise RuntimeError('Actual tie fixture not reached')
        add(5,peakparts,'Maxima and every tied peak month',ties,category='boundary')
        neg=[k for k,v in expected.items() if v[0] is not None and v[0]<0]
        add(6,[k in found and valok.get(k,False) for k in neg], 'Negative source values remain valid and signed', [f'Actual negative cells={len(neg)}; first={neg[0]} value={expected[neg[0]][0]}'],category='boundary')
        add(7,[{k[1] for k in found}=={'DE','ES','FR','IT','NL','PL'},set(found)<=expected_keys,all(any(x[1]==g for x in aindex) for g in ('DE','ES','FR','IT','NL','PL'))], 'Six separate countries, no aggregate contamination', [f'Observed countries={sorted({k[1] for k in found})}; annual countries={sorted({k[1] for k in aindex})}'],global_rule=True)
        labels=raw['dimension']['coicop']['category']['label']
        # Identify public families using labels independently of reference code.
        roots={c for c,l in labels.items() if l.lower() in {'all-items hicp','all-items','food','food and non-alcoholic beverages','electricity, gas and other fuels'}}
        families={c for c in labels if c in roots or any(c.startswith(r) for r in roots if r!='CP00')}
        selected={str(r.get('coicop')) for r in definitions if str(r.get('main','')).lower() in ('true','1','yes')}
        labelok=all(any(str(r.get('coicop'))==c and str(r.get('label'))==labels[c] for r in definitions) for c in labels)
        add(8,[bool(roots) and families<=selected,labelok,says('never sum','never summed','不求和'),bool(dc.get('parent'))], 'Labelled main families, category tree and no parent/child sums', [f'Label-derived roots={sorted(roots)}; selected family classes={len(selected)}; actual classes={len(labels)}'],global_rule=True)
        flagged=[k for k,v in expected.items() if v[1]]
        statusok=[k in found and str(found[k].get('status',''))==expected[k][1] for k in expected]
        add(9,[bool(statusok) and all(statusok),says('estimated','估计'),says('provisional','暂定'),says('undecoded','无法解码')], 'Raw flags follow observations with explained/unknown status policy', [f'Flagged source cells={len(flagged)}; flags={dict(Counter(v[1] for v in expected.values()))}'])
        chartxml='';native=False
        if (root/'hicp_monthly_brief.xlsx').exists():
            try:
                with zipfile.ZipFile(root/'hicp_monthly_brief.xlsx') as z:
                    chartxml='\n'.join(z.read(n).decode() for n in z.namelist() if n.startswith('xl/charts/chart') and n.endswith('.xml'));native=bool(chartxml)
            except zipfile.BadZipFile:pass
        comparison=text_of_sheet(wb,'Comparison')
        add(10,[set(k[2] for k in aindex)==set(range(2015,2024)),native and '2019' in chartxml and '2023' in chartxml,('2019-01' in comparison and '2023-12' in comparison) or ('2019' in doctext and '2023' in doctext and bool(doc and doc.inline_shapes)),says('2015-2023') and says('2019-2023')], 'Explicit consistent background/comparison windows', [f'Annual years={sorted({k[2] for k in aindex})}; chart XML bytes={len(chartxml)}'])
        add(11,[says('cannot reconstruct','不能从同比率'),says('base assumptions','基期')], 'No unsupported official index reconstruction', ['ReadMe/Word disclose non-identifiability; clean rate fields compared globally to source'],global_rule=True)
        add(12,[says('disinflation does not mean falling price','通胀回落不等于价格'),says('positive annual rates','falling positive','正'),len(doctext)>1000], 'Rate decline is not a price-level decline', ['Current report interpretation and rate units inspected'],global_rule=True)
        # Native worksheet usability: stream only metadata and verify actual monthly cells.
        usable=[];usability=[]
        if wb:
            with zipfile.ZipFile(root/'hicp_monthly_brief.xlsx') as z:
                for name in SHEETS:
                    present=name in wb.sheetnames
                    if present:
                        i=wb.sheetnames.index(name)+1;x=z.read(f'xl/worksheets/sheet{i}.xml').decode()
                        ok='<autoFilter' in x and 'state="frozen"' in x and wb[name].max_row>1
                        usable.append(ok);usability.append(f'{name}: rows={wb[name].max_row}, filter/freeze={ok}')
                    else:usable.append(False);usability.append(name+': missing')
        else:usable=[False]*7;usability=[wberr]
        add(13,usable,'Required populated typed native worksheets with filters and frozen headings',usability)
        formulaerrors=[];monthlyok=0;monthlycount=0
        if wb and 'MonthlyRates' in wb.sheetnames:
            it=wb['MonthlyRates'].iter_rows(values_only=True);head=next(it);h=canonical(head);ind={k:head.index(v) for k,v in h.items()}
            for row in it:
                monthlycount+=1
                if all(k in ind for k in ('coicop','geo','time','rate')):
                    key=tuple(str(row[ind[k]]) for k in ('coicop','geo','time'))
                    if key in expected and eq(row[ind['rate']],expected[key][0]):monthlyok+=1
                if any(isinstance(v,str) and v in ('#REF!','#VALUE!','#DIV/0!','#NAME?') for v in row):formulaerrors.append(monthlycount)
        add(14,[monthlycount==len(expected) and monthlyok==len(expected),bool(a_mean_parts) and all(a_mean_parts),says('MonthlyRates') and says('sum(') and says('/n'),not formulaerrors and wb is not None], 'Auditable source-cell/script formulas and valid displayed values', [f'Monthly workbook values {monthlyok}/{len(expected)}; annual means {sum(a_mean_parts)}/{len(a_mean_parts)}; formula errors={formulaerrors[:5]}'])
        allitems=next(c for c,l in labels.items() if l.lower() in ('all-items hicp','all-items'))
        expected_report=[]
        for g in ('DE','ES','FR','IT','NL','PL'):
            for y in (2022,2023):
                values=[v for v in annual[(allitems,g,y)] if v is not None]; expected_report.append(f'{sum(values)/len(values):.2f}')
        reportvalues=[s in doctext for s in expected_report]
        docchecks=[len(doctext)>1500, bool(doc and len(tables)+len(doc.inline_shapes)>=2),all(reportvalues),all(f['filename'] in doctext and f['upstream_url'] in doctext for f in manifest['files']),says('causal','因果') and says('limitations','limits','限制'),str(len(expected)) in doctext.replace(',','')]
        add(15,docchecks,'Editable research note: real current tables/figures, methods, findings and sources', [f'DOCX characters={len(doctext)}, tables={len(tables)}, expected 2022/2023 values present={sum(reportvalues)}/{len(reportvalues)}']+office_errors)
        docwords=re.findall(r'[A-Za-z0-9]+',doctext.lower());pdfwords=set(re.findall(r'[A-Za-z0-9]+',pdftext.lower()));textmatch=sum(w in pdfwords for w in docwords)/max(1,len(docwords))
        no_clip=True;rendered=[]
        if pdf:
            for page in pdf:
                pix=page.get_pixmap(matrix=fitz.Matrix(0.5,0.5));rendered.append((page.number,pix.width,pix.height))
                for block in page.get_text('dict')['blocks']:
                    if 'lines' not in block:continue
                    for line in block['lines']:
                        for span in line['spans']:
                            x0,y0,x1,y1=span['bbox']
                            if x0<0 or y0<0 or x1>page.rect.width+1 or y1>page.rect.height+1:no_clip=False
        add(16,[len(pdftext)>1500,textmatch>.98,all(s in pdftext for s in expected_report),bool(pdf) and no_clip,('Peak (%)' in pdftext or 'Peak' in pdftext) and 'Annual' in pdftext], 'Searchable current DOCX/PDF numerical fidelity and page bounds', [f'DOCX token coverage in PDF={textmatch:.4f}; rendered pages={rendered}; out-of-page text={not no_clip}']+office_errors,global_rule=True)
        provenance=[k in found and valok.get(k,False) and eq(found[k].get('raw_value'),v[0]) and str(found[k].get('source_file','')).endswith('full_eu_prc_hicp_manr.json') and number(found[k].get('source_index'))==v[2] for k,v in expected.items()]
        add(17,[set(found)==expected_keys,'duplicates=0' in cleanmsg,bool(provenance) and all(provenance)],'Global observation authenticity, source keys and raw/normalized values',[cleanmsg,f'Provenance/value matches={sum(provenance)}/{len(provenance)}'],global_rule=True)
        audit={};auditerr=''
        try:audit=candidate_json(root/'audit.json')
        except CandidateFailure as exc:auditerr=str(exc)
        if not isinstance(audit,dict):auditerr='audit is not an object';audit={}
        expected_hashes={f['filename']:f['sha256'] for f in manifest['files']}
        hashok=audit.get('source_hashes')==expected_hashes
        coverage_rows,cc=table(wb,'Coverage')
        coveragekeys={(str(r.get('coicop')),str(r.get('geo')),str(r.get('time'))) for r in coverage_rows}
        gapok=all(str(found[k].get('gap_reason','')).lower() in ('source_missing','source missing','missing') for k in missing if k in found)
        add(18,[hashok,coveragekeys==expected_keys,gapok and all(k in found for k in missing),says('parse_failure','parse failure') and says('incomparable') and says('source_missing','source-missing')], 'Unchanged source hashes and complete coverage taxonomy', [f'Hash identity={hashok}; Coverage keys={len(coveragekeys)}/{len(expected)}; {auditerr}'])
        auditparts=[hashok,audit.get('requested_cells')==len(expected),audit.get('non_null')==256852,audit.get('unique_keys')==len(expected),audit.get('annual_groups')==len(annual),audit.get('peak_groups')==len(series),isinstance(audit.get('ledger'),dict) and sum(audit['ledger'].values())==len(expected),bool(audit.get('started_at_utc') and audit.get('completed_at_utc')),bool(audit.get('files'))]
        if isinstance(audit.get('files'),dict):
            for name,meta in audit['files'].items():
                p=root/name
                auditparts.append(p.is_file() and isinstance(meta,dict) and meta.get('sha256')==digest(p) and meta.get('bytes')==p.stat().st_size)
        add(20,auditparts,'Execution ledger, controlled join/aggregation counts and actual file inventory',[f'Audit keys={sorted(audit)}; {auditerr}; independently expected groups={len(annual)}/{len(series)}'])
        if wb:wb.close()
        if pdf:pdf.close()
        # Actual public entrypoint runs. No imports of candidate modules, no private tests readable.
        run_evidence=[];runparts=[]
        entry=Path('/app/submission/run.sh')
        if entry.is_file():
            scratch=Path(tempfile.mkdtemp(prefix='c10-rebuild-'));scratch.chmod(0o755)
            shutil.copytree('/app/submission',scratch/'submission')
            for p in (scratch/'submission').rglob('*'):
                if p.is_symlink():raise CandidateFailure('Submission contains a symlink')
                os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
            os.chown(scratch/'submission',65534,65534);(scratch/'submission').chmod(0o755)
            saved=Path(tempfile.mkdtemp(prefix='c10-delivered-'))
            for p in root.iterdir():shutil.move(str(p),saved/p.name)
            root.chmod(0o777);os.chown(root,65534,65534)
            env=dict(os.environ,HOME=str(scratch/'home'),MPLCONFIGDIR=str(scratch/'mpl'),XDG_CACHE_HOME=str(scratch/'cache'))
            for d in ('home','mpl','cache'):
                (scratch/d).mkdir();os.chown(scratch/d,65534,65534)
            for label in ('normal full offline reconstruction','boundary first/last month and naturally missing-domain reconstruction'):
                for p in root.iterdir():
                    if p.is_dir():shutil.rmtree(p)
                    else:p.unlink()
                command=['/bin/bash',str(scratch/'submission/run.sh')]
                try:
                    result=run_candidate(command,timeout=160,cwd='/app/materials',env=env)
                    rebuilt,_,msg=load_clean(root)
                    if label.startswith('normal'):
                        ok=set(rebuilt)==expected_keys and all(eq(rebuilt[k].get('rate'),v[0]) for k,v in expected.items())
                    else:
                        boundary=[k for k in expected if k[2] in ('2015-01','2023-12')]+missing
                        ok=all(k in rebuilt and eq(rebuilt[k].get('rate'),expected[k][0]) for k in boundary)
                    filesok=all((root/n).is_file() for n in ('hicp_monthly_brief.xlsx','research_note.docx','research_note.pdf','audit.json'))
                    runparts.append(ok and filesok);run_evidence.append(f'{label}: command={command}, exit={result.returncode}; {msg}; core={ok}; all office files={filesok}; stdout={result.stdout[-1800:]}; stderr={result.stderr[-800:]}')
                except CandidateFailure as exc:runparts.append(False);run_evidence.append(f'{label}: command={command}; {exc}')
                if label.startswith('boundary'):
                    checks.append({'id':'boundary-rebuild-diagnostic','category':'boundary','outcome':'passed' if runparts[-1] else 'failed','message':'Executed candidate against real first/last months and natural source gaps','evidence':[run_evidence[-1]]})
            # Actual malformed artifacts and a sign-flipped observation must be rejected.
            bad=scratch/'negative-fixture';bad.mkdir();bad.chmod(0o755)
            (bad/'malformed.json').write_text('{invalid')
            try:candidate_json(bad/'malformed.json');malformed_ok=False
            except CandidateFailure:malformed_ok=True
            try:candidate_json(bad/'absent.json');missing_ok=False
            except CandidateFailure:missing_ok=True
            k=neg[0];v,st,index=expected[k]
            with (bad/'clean_data.csv').open('w',newline='') as stream:
                writer=csv.writer(stream);writer.writerow(['coicop','geo','time','rate']);writer.writerow(list(k)+[abs(v)])
            corrupted,_,corruptmsg=load_clean(bad)
            signflip_rejected=k in corrupted and not eq(corrupted[k]['rate'],v)
            negative_ok=malformed_ok and missing_ok and signflip_rejected
            checks.append({'id':'invalid-artifact-diagnostic','category':'invalid','outcome':'passed' if negative_ok else 'failed','message':'Malformed/missing JSON and a real-source sign-flip fixture are rejected','evidence':[f'{bad}: malformed={malformed_ok}; missing={missing_ok}; key={k}; original={v}; corrupted={abs(v)}; signflip rejected={signflip_rejected}; {corruptmsg}']})
        else:
            runparts=[False,False];run_evidence=['Missing /app/submission/run.sh; no reconstruction possible']
            checks.append({'id':'invalid-missing-artifact-diagnostic','category':'invalid','outcome':'passed','message':'Empty submission recognized as missing required entrypoint','evidence':[str(entry)+' absent']})
        add(19,runparts,'Independent public entrypoint reconstructs current science and office outputs',run_evidence,global_rule=True)
    except CandidateFailure as exc:
        # A candidate-specific failure outside a scored subprocess is still a failed submission.
        for n in range(1,21):
            if not any(c['id']==f'C10-R{n:02d}' for c in checks):add(n,[False],'Candidate artifact invalid',[str(exc)])
    except Exception as exc:
        errors.append({'error':str(exc),'traceback':traceback.format_exc()})
    return {'checks':checks,'errors':errors}
