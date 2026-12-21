"""Independent official-snapshot oracle and public weighted office/rebuild checks."""
import collections, csv, hashlib, json, math, os, pathlib, re, shutil, subprocess, tempfile, traceback, zipfile
import openpyxl, pandas as pd, fitz
from docx import Document
from verifier_runtime import run_candidate, CandidateFailure
from docx.opc.exceptions import PackageNotFoundError

CODES=set('BGD BRA COL EGY ETH IND IDN KEN MEX NPL NGA PAK PER PHL ZAF VNM'.split())
FIELDS={'amount':'BX.TRF.PWKR.CD.DT','official_ratio':'BX.TRF.PWKR.DT.GD.ZS','gdp':'NY.GDP.MKTP.CD','population':'SP.POP.TOTL'}
WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
SHEETS=['ReadMe','Panel','RatioRecalculation','PerCapita','CountryRanking','Discrepancies','Sources']
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(x): return re.sub(r'[^a-z0-9\u4e00-\u9fff]+','',str(x).lower())
def num(x):
    if x is None or x=='': return None
    if isinstance(x,bool): return 'BAD'
    try:
        v=float(x); return v if math.isfinite(v) else 'BAD'
    except (TypeError,ValueError): return 'BAD'
def same(a,b):
    a,b=num(a),num(b)
    if a is None or b is None: return a is b
    return a!='BAD' and b!='BAD' and math.isclose(a,b,rel_tol=2e-10,abs_tol=1e-9)
def jsonread(p): return json.loads(p.read_text())
def expected(materials):
    root=materials/'material'; orig=root/'originals'; countries=jsonread(orig/'wb_countries.json')[1]
    assert CODES <= {c['id'] for c in countries if c['region']['value']!='Aggregates'}, 'baked country domain invalid'
    data={}; sources={}; raw={}; indexes={}
    for f,ind in FIELDS.items():
        meta=jsonread(orig/('meta_'+ind+'.json'))[1][0]; assert meta['id']==ind
        rows=jsonread(orig/('wb_'+ind+'.json'))[1]; indexes[f]=rows
        for i,r in enumerate(rows):
            if r['countryiso3code'] in CODES and r['date'].isdigit() and 2000<=int(r['date'])<=2023:
                key=(r['countryiso3code'],int(r['date'])); assert (key,f) not in raw, 'duplicate baked key'
                raw[key,f]=r['value']; sources[key,f]=f'wb_{ind}.json#/1/{i}'
    for c in CODES:
        for y in range(2000,2024):
            k=(c,y); d={}
            for f in FIELDS:
                v=raw.get((k,f)); d[f]=v if isinstance(v,(int,float)) and math.isfinite(v) and v>=0 else None
            m,g,p,o=[d[f] for f in ['amount','gdp','population','official_ratio']]
            d['recalculated_ratio']=m/g*100 if m is not None and g is not None and g>0 else None
            d['per_capita']=m/p if m is not None and p is not None and p>0 else None
            d['residual_pp']=d['recalculated_ratio']-o if d['recalculated_ratio'] is not None and o is not None else None
            data[k]=d
    return data,raw,sources,indexes

ALIASES={
'iso3':['iso3','countryiso3code','countrycode','country_iso3','国家代码'],
'year':['year','date','年份'], 'amount':['amount','remittances','remittances_usd','remittance_usd','侨汇额'],
'official_ratio':['official_ratio','official_share','official_pct','ratio_official','官方占比'],
'gdp':['gdp','gdp_usd','GDP_current_USD'], 'population':['population','pop','总人口'],
'recalculated_ratio':['recalculated_ratio','recomputed_ratio','recalculated_pct','computed_share','重算占比'],
'residual_pp':['residual_pp','residual','difference_pp','discrepancy_pp','残差'],
'per_capita':['per_capita','remittances_per_capita','per_capita_usd','人均侨汇'],
'kind':['kind','ranking_type','metric','type'], 'value':['value','值'], 'rank':['rank','排名'],
'valid_n':['valid_n','n','eligible_n','有效n'], 'valid_members':['valid_members','eligible_countries','valid_countries','有效国别集合'],
'indicator':['indicator','indicator_code','指标代码'], 'raw_value':['raw_value','original_value','原值'], 'clean_value':['clean_value','value','清洗值'],
'status':['status','missing_reason','reason','状态'], 'source_locator':['source_locator','source','locator','来源定位']}
def canon(row):
    d={norm(k):v for k,v in row.items() if k is not None}
    for name,aliases in ALIASES.items():
        for a in aliases:
            if norm(a) in d: d[name]=d[norm(a)]; break
    return d
def rowsheet(wb,name):
    if wb is None or name not in wb.sheetnames: return []
    rows=list(wb[name].values)
    if not rows: return []
    return [canon(dict(zip(rows[0],r))) for r in rows[1:] if any(x is not None for x in r)]
def key(r):
    try:
        c=str(r.get('iso3','')); y=num(r.get('year')); return c,int(y) if isinstance(y,(int,float)) else -1
    except (ValueError,TypeError): return '',-1
def keyed(rows): return {key(r):r for r in rows}
def textdoc(d): return '\n'.join([p.text for p in d.paragraphs]+[c.text for t in d.tables for row in t.rows for c in row.cells])
def ratio(ok,n): return sum(bool(x) for x in ok)/n if n else 0

def evaluate(output_dir):
    checks=[]; errors=[]; observations={}; result={i:0.0 for i in range(1,21)}
    def setscore(i,portion,msg,ev):
        result[i]=max(0,min(1,float(portion))); observations[i]=(msg,ev if ev else [msg])
    try:
        materials=pathlib.Path('/app/materials'); exp,raw,loc,indexes=expected(materials); domain=set(exp); n=len(domain)
        out=pathlib.Path('/app/out'); out=out if out.exists() else pathlib.Path(output_dir)
        wb=None; formulas=None; doc=None; pdf=None; clean=[]; audit={}; failures=[]
        try: wb=openpyxl.load_workbook(out/'remittances_reconciliation.xlsx',data_only=True); formulas=openpyxl.load_workbook(out/'remittances_reconciliation.xlsx',data_only=False)
        except (OSError,ValueError,zipfile.BadZipFile,KeyError) as e: failures.append('Workbook unreadable: '+str(e))
        try: doc=Document(out/'research_note.docx')
        except (OSError,ValueError,KeyError,zipfile.BadZipFile,PackageNotFoundError) as e: failures.append('DOCX unreadable: '+str(e))
        try: pdf=fitz.open(out/'research_note.pdf')
        except (OSError,ValueError,RuntimeError) as e: failures.append('PDF unreadable: '+str(e))
        try:
            if (out/'clean_data.csv').exists():
                with (out/'clean_data.csv').open(newline='') as f: clean=[canon(r) for r in csv.DictReader(f)]
            elif (out/'clean_data.parquet').exists(): clean=[canon(r) for r in pd.read_parquet(out/'clean_data.parquet').to_dict('records')]
        except (OSError,ValueError,UnicodeError) as e: failures.append('Clean data unreadable: '+str(e))
        try: audit=jsonread(out/'audit.json')
        except (OSError,ValueError,UnicodeError) as e: failures.append('Audit unreadable: '+str(e))
        rr=keyed(rowsheet(wb,'RatioRecalculation')); pc=keyed(rowsheet(wb,'PerCapita')); cr=keyed(clean); panel=rowsheet(wb,'Panel'); ranks=rowsheet(wb,'CountryRanking'); discrepancies=keyed(rowsheet(wb,'Discrepancies'))
        readme='\n'.join(str(v) for s in ['ReadMe'] for r in rowsheet(wb,s) for v in r.values()); dt=textdoc(doc) if doc else ''; pt='\n'.join(p.get_text() for p in pdf) if pdf else ''; alltext=(readme+'\n'+dt).lower()
        def mentions(*patterns): return all(re.search(p,alltext,re.I) for p in patterns)
        setscore(1,mentions(r'personal transfers|个人转移',r'compensation of employees|雇员报酬',r'not all|不是全部|不.*全部跨境'), 'Definition and scope boundary in report/ReadMe', [alltext[:1500] or 'No readable report or ReadMe'])
        setscore(2,mentions(r'current.*usd|current.*us\$|当年美元',r'gdp',r'not constant|非不变价|不.*不变价'), 'Current-dollar numerator and denominator units', [readme[:1800] or 'ReadMe missing'])
        ok=[]
        for k,e in exp.items():
            r=rr.get(k,{})
            ok.append(all(same(r.get(f),e[f]) for f in ['amount','gdp','official_ratio','recalculated_ratio','residual_pp']) and k in rr and k in discrepancies and same(discrepancies[k].get('residual_pp'),e['residual_pp']))
        setscore(3,ratio(ok,n),'Full-domain same-year ratio and signed pp residual', [f'{sum(ok)}/{n} country-years; tolerance relative 2e-10, absolute 1e-9; residual=recalculated-official'])
        amountok=[k in cr and same(cr[k].get('amount'),e['amount']) and same(rr.get(k,{}).get('amount'),e['amount']) for k,e in exp.items()]
        setscore(4,ratio(amountok,n),'Unmodified source remittance amounts in clean data and reconciliation',[f'{sum(amountok)}/{n} original amounts retained'])
        ok=[k in pc and all(same(pc[k].get(f),e[f]) for f in ['amount','population','per_capita']) for k,e in exp.items()]
        units=' '.join(str(v) for r in rowsheet(wb,'PerCapita') for v in r.values()).lower()
        setscore(5,ratio(ok,n) if re.search('usd/person|美元/人|us.*per.*person',units+alltext) else 0,'Same-year per-capita values and units',[f'{sum(ok)}/{n} country-years match; per-person current USD unit checked'])
        setscore(6,mentions(r'nominal|名义',r'not real purchasing|不能.*真实购买力|不.*实际购买力'), 'Growth interpretation limitation', [next((s for s in alltext.splitlines() if 'purchasing' in s or '购买力' in s),'No growth interpretation')])
        # Status and source provenance: long Panel plus wide clean data, no fabricated values.
        pmap={}
        for r in panel: pmap[(key(r),str(r.get('indicator','')))]=r
        sourceok=[]; gapok=[]
        for k,e in exp.items():
            for f,ind in FIELDS.items():
                pr=pmap.get((k,ind),{}); rv=raw.get((k,f)); expected_status='source_missing' if rv is None else ('obtained' if e[f] is not None else 'not_comparable')
                sourceok.append(bool(pr) and same(pr.get('raw_value'),rv) and same(pr.get('clean_value'),e[f]) and str(pr.get('source_locator',''))==loc.get((k,f),str(pr.get('source_locator',''))) and bool(pr.get('source_locator')))
                st=str(pr.get('status','')).lower(); cst=str(cr.get(k,{}).get(norm(f+'_status'),cr.get(k,{}).get(f+'_status',''))).lower()
                gapok.append(bool(pr) and bool(st) and (('missing' in st or '缺' in st) if rv is None else e[f] is not None and ('obtain' in st or 'valid' in st or '取得' in st) or e[f] is None and bool(st)))
        finite=all(c.data_type!='e' and (not isinstance(c.value,float) or math.isfinite(c.value)) for s in wb for row in s for c in row) if wb else False
        zero_policy=mentions(r'gdp.*zero|gdp.*0|GDP.*为0',r'division suppressed|division|除零|不可计算|not computable')
        setscore(7,finite and zero_policy,'Zero/missing GDP policy and no nonfinite/error cells',[f'finite workbook={finite}; explicit suppression policy={bool(zero_policy)}; boundary execution included in R19'])
        identity=(set(cr)==domain and len(clean)==n and len(panel)==n*4 and set(rr)==domain and len(pmap)==n*4 and all(key(r) in domain for r in ranks))
        setscore(8,identity,'Global complete country-year identity without aggregates or duplicates',[f'clean rows={len(clean)}, keys={len(cr)}, Panel={len(panel)}, unique indicator keys={len(pmap)}, required={n}×4; global identity={identity}'])
        rankok=[]; ranklookup={}
        for r in ranks:
            kind=str(r.get('kind','')).lower(); kind='dependency' if re.search('depend|ratio|share|依赖',kind) else 'amount' if re.search('amount|usd|金额',kind) else kind
            ranklookup[key(r),kind]=r
        for k,e in exp.items():
            for kind,f in [('dependency','official_ratio'),('amount','amount')]:
                members=sorted(c for (c,y),d in exp.items() if y==k[1] and d[f] is not None); expected_rank=1+sum(d[f]>e[f] for (c,y),d in exp.items() if y==k[1] and d[f] is not None) if e[f] is not None else None
                r=ranklookup.get((k,kind),{}); mem=set(re.findall(r'\b[A-Z]{3}\b',str(r.get('valid_members',''))))
                rankok.append(bool(r) and same(r.get('value'),e[f]) and same(r.get('rank'),expected_rank) and same(r.get('valid_n'),len(members)) and mem==set(members))
        setscore(9,all(rankok) and len(ranklookup)==2*n,'Global ranking denominators, sets, years and null ranks',[f'{sum(rankok)}/{2*n} rows correct, unique rows={len(ranklookup)}; annual competition ranking verified'])
        extremes=[]
        for y in range(2000,2024):
            valid=[(k,e) for k,e in exp.items() if k[1]==y and e['official_ratio'] is not None]
            if valid:
                k,e=max(valid,key=lambda x:x[1]['official_ratio']); extremes.append(same(rr.get(k,{}).get('official_ratio'),e['official_ratio']) and same(cr.get(k,{}).get('official_ratio'),e['official_ratio']))
        setscore(10,ratio(extremes,len(extremes)),'Annual high-dependency observations retained',[f'{sum(extremes)}/{len(extremes)} annual maxima unchanged'])
        setscore(11,ratio(gapok,n*4),'Four separate indicator statuses',[f'{sum(gapok)}/{n*4} Panel indicator states correspond to source values/nulls'])
        tablesok=0; tableevidence=[]
        if doc:
            for kind,f in [('dependency','official_ratio'),('amount','amount')]:
                vals=sorted([(k,e) for k,e in exp.items() if k[1]==2023 and e[f] is not None],key=lambda x:-x[1][f]); matched=False
                for t in doc.tables:
                    txt=' '.join(c.text for row in t.rows for c in row.cells)
                    if vals and all(k[0] in txt and (f'{e[f]:.6f}' in txt or f'{e[f]:,.6f}' in txt) for k,e in vals): matched=True
                tablesok+=matched; tableevidence.append(f'{kind} 2023 table matched={matched}; valid n={len(vals)}')
        refs=bool(re.search(r'CountryRanking[!\s]|单元格',dt))
        setscore(12,(tablesok==2 and refs and all(rankok)),'Report distinguishes and traces both ranking orders',tableevidence+[f'Workbook cell references={refs}'])
        sheetok=[]
        for name in SHEETS:
            good=wb is not None and name in wb.sheetnames and wb[name].max_row>1 and bool(wb[name].freeze_panes) and bool(wb[name].auto_filter.ref)
            sheetok.append(good)
        setscore(13,ratio(sheetok,len(SHEETS)),'Native workbook operation, typed cells, filters and freeze headers',[f'{name}: operational={good}' for name,good in zip(SHEETS,sheetok)])
        formula_count=sum(c.data_type=='f' for s in formulas for row in s for c in row) if formulas else 0
        audit_formula=mentions(r'100|×100|\*100',r'residual|残差',r'percapita|per.capita|人均')
        external=bool(formulas and formulas._external_links)
        setscore(14,finite and not external and (formula_count>0 or audit_formula) and sum(ok)==n,'Cached valid results and auditable formulas/source instructions',[f'formulas={formula_count}; errors/nonfinite absent={finite}; external workbook links={external}; per-capita valid={sum(ok)}/{n}'])
        sections=[bool(doc),bool(doc and len(doc.tables)>=2),mentions(r'scope|研究范围',r'clean|清洗',r'limit|限制',r'snapshot|快照'),tablesok==2,all(f in dt for f in ['wb_BX.TRF.PWKR.CD.DT.json','wb_NY.GDP.MKTP.CD.json','wb_SP.POP.TOTL.json']),len(dt)>1500]
        setscore(15,ratio(sections,len(sections)),'Editable current research report with results, methods, limits and citations',[f'{sum(sections)}/{len(sections)} report obligations; tables={len(doc.tables) if doc else 0}; text characters={len(dt)}'])
        # Actual DOCX re-export: compare normalized searchable text and table numbers, not golden pagination.
        pdfok=False; pdfev=['PDF or DOCX absent']
        if pdf and doc:
            with tempfile.TemporaryDirectory(prefix='verify-office-') as td:
                r=subprocess.run(['libreoffice','-env:UserInstallation=file://'+td+'/profile','--headless','--convert-to','pdf','--outdir',td,str(out/'research_note.docx')],capture_output=True,text=True,timeout=80)
                generated=pathlib.Path(td)/'research_note.pdf'
                if r.returncode or not generated.exists(): raise RuntimeError('Verifier DOCX rendering failed: '+str(r.returncode)+' '+r.stdout[-500:]+r.stderr[-500:])
                rendered=fitz.open(generated); renderedtext='\n'.join(p.get_text() for p in rendered)
                match=norm(renderedtext)==norm(pt)
                bounds=True; lines=0
                for page in pdf:
                    for b in page.get_text('dict')['blocks']:
                        for line in b.get('lines',[]):
                            for span in line.get('spans',[]):
                                lines+=1; box=fitz.Rect(span['bbox']); bounds &= box.x0>=-1 and box.y0>=-1 and box.x1<=page.rect.width+1 and box.y1<=page.rect.height+1
                tablevals=[f'{e[f]:.6f}' for k,e in exp.items() if k[1]==2023 for f in ['official_ratio','amount'] if e[f] is not None]
                count=sum(v in pt.replace(',','') for v in tablevals)
                pdfok=match and bounds and lines>0 and count==len(tablevals)
                pdfev=[f'Current DOCX re-export searchable text equality={match}; spans={lines}; all bounds on page={bounds}; current table values={count}/{len(tablevals)}; pages={len(pdf)}']
        setscore(16,pdfok,'Current Word-derived searchable PDF, numerical and page geometry consistency',pdfev)
        setscore(17,identity and all(sourceok),'Global authenticity: every requested observation, original value and JSON source locator',[f'{sum(sourceok)}/{n*4} provenance objects match exact official raw records; global identity={identity}'])
        manifest=jsonread(materials/'material/source_manifest.json'); originals=materials/'material/originals'; actualhash={f['filename']:sha(originals/f['filename']) for f in manifest['files']}
        hashok=all(actualhash[f['filename']]==f['sha256'] for f in manifest['files'])
        audittext=json.dumps(audit,ensure_ascii=False); declaredhash=all(v in audittext for v in actualhash.values()); sourcerows=rowsheet(wb,'Sources'); sourcetext=str(sourcerows)
        srcok=sum(all(str(f[k]) in sourcetext for k in ['filename','upstream_url','retrieved_at_utc','sha256']) for f in manifest['files'])
        states=mentions(r'parse.failure|解析失败',r'not.comparable|不可比',r'source.missing|源缺失',r'obtained|取得')
        setscore(18,identity and hashok and declaredhash and srcok==9 and states,'Global source snapshot and four-class full-domain gap accounting',[f'baked original hashes={hashok}; audit hashes={declaredhash}; Sources rows matching URL/time/hash={srcok}/9; four statuses={bool(states)}; full domain={identity}'])
        # Rebuild: save delivered artifacts first; execute only copied candidate source with nobody access.
        # Debian's installed extension caches include symlink directories into
        # /var/spool as well as /var/lib. Follow those installed runtime links:
        # a root render under the harness's private umask can create 0700 caches.
        # Only these public system runtime trees are exposed, never private tests.
        for system_root in ['/usr/lib/libreoffice','/var/lib/libreoffice','/etc/libreoffice','/var/cache/fontconfig']:
            for directory,dirs,files in os.walk(system_root,followlinks=True):
                for system_path in [pathlib.Path(directory),*(pathlib.Path(directory)/name for name in dirs+files)]:
                    if system_path.exists():
                        mode=system_path.stat().st_mode & 0o777
                        system_path.chmod(mode | (0o555 if system_path.is_dir() else 0o444))
        # Verify the public office runtime itself as nobody before blaming a
        # candidate rebuild. This differentiates installation faults from code.
        office_smoke=pathlib.Path(tempfile.mkdtemp(prefix='public-office-smoke-')); office_smoke.chmod(0o777)
        smoke_doc=Document(); smoke_doc.add_paragraph('Public office runtime smoke'); smoke_doc.save(office_smoke/'smoke.docx'); (office_smoke/'smoke.docx').chmod(0o444)
        smoke_env={'PATH':'/usr/bin:/bin','HOME':str(office_smoke),'LANG':'C.UTF-8','USER':'nobody','LOGNAME':'nobody'}
        try:
            run_candidate(['libreoffice','-env:UserInstallation=file://'+str(office_smoke/'profile'),'--headless','--convert-to','pdf','--outdir',str(office_smoke),str(office_smoke/'smoke.docx')],timeout=40,cwd=office_smoke,env=smoke_env)
        except CandidateFailure as e:
            raise RuntimeError('Demoted public LibreOffice smoke failed: '+str(e)) from e
        rebuild=[]; runev=[]
        submission=pathlib.Path('/app/submission')
        if (submission/'run.sh').is_file():
            scratch=pathlib.Path(tempfile.mkdtemp(prefix='candidate-rebuild-')); scratch.chmod(0o755); source=scratch/'submission'; shutil.copytree(submission,source)
            for p in [source,*source.rglob('*')]:
                if p.is_symlink(): raise CandidateFailure('Candidate source contains symlink')
                os.chown(p,65534,65534); p.chmod(0o755 if p.is_dir() or p.name.endswith('.sh') else 0o644)
            saved=pathlib.Path(tempfile.mkdtemp(prefix='delivered-private-'))/'delivered'; shutil.copytree(out,saved)
            for p in out.iterdir():
                if p.is_dir(): shutil.rmtree(p)
                else:p.unlink()
            out.chmod(0o777)
            env={'PATH':'/usr/bin:/bin','HOME':str(scratch/'home'),'PYTHONPATH':'/opt/research-python:/opt/pdf-engine','LANG':'C.UTF-8'}; (scratch/'home').mkdir(); (scratch/'home').chmod(0o777)
            for variable,subdir in [('XDG_CONFIG_HOME','config'),('XDG_CACHE_HOME','cache'),('XDG_DATA_HOME','data')]:
                p=scratch/subdir; p.mkdir(); os.chown(p,65534,65534); p.chmod(0o700); env[variable]=str(p)
            env['USER']=env['LOGNAME']='nobody'
            def invoke(label):
                argv=['/bin/bash',str(source/'run.sh')]
                try:
                    r=run_candidate(argv,timeout=85,cwd='/app/materials',env=env); runev.append(f'{label}: command={argv}, exit=0, stdout={r.stdout[-600:]}, stderr={r.stderr[-600:]}'); return True
                except CandidateFailure as e: runev.append(label+': '+str(e)); return False
            def rebuilt_values():
                try:
                    b=openpyxl.load_workbook(out/'remittances_reconciliation.xlsx',data_only=True); return keyed(rowsheet(b,'RatioRecalculation')),keyed(rowsheet(b,'PerCapita'))
                except (OSError,ValueError,KeyError,zipfile.BadZipFile): return {},{}
            ran=invoke('normal original-snapshot rebuild'); nr,np=rebuilt_values()
            mainmatch=ran and all(k in nr and all(same(nr[k].get(f),e[f]) for f in ['amount','gdp','official_ratio','recalculated_ratio','residual_pp']) and k in np and same(np[k].get('per_capita'),e['per_capita']) for k,e in exp.items()) and all((out/f).is_file() for f in ['research_note.docx','research_note.pdf','audit.json'])
            rebuild.append(mainmatch)
            # Each fixture record is proved present before modification. Originals restored afterward.
            originalbytes={p:p.read_bytes() for p in originals.glob('*.json')}; mutations={('BGD',2000):{'gdp':0,'amount':0,'population':10},('BGD',2001):{'gdp':1000,'amount':200,'population':40,'official_ratio':19},('VNM',2023):{'gdp':None,'population':None,'amount':0,'official_ratio':None}}
            try:
                for f,ind in FIELDS.items():
                    p=originals/('wb_'+ind+'.json'); obj=jsonread(p)
                    for k,m in mutations.items():
                        if f not in m:continue
                        selected=[r for r in obj[1] if r['countryiso3code']==k[0] and r['date']==str(k[1])]; assert len(selected)==1, 'boundary fixture did not reach unique selected record'
                        selected[0]['value']=m[f]
                    p.chmod(0o644); p.write_text(json.dumps(obj)); p.chmod(0o444)
                for p in out.iterdir():
                    if p.is_file():p.unlink()
                bran=invoke('boundary zero/missing GDP, zero amount and sequence endpoints'); br,bp=rebuilt_values(); boundaryexp,_,_,_=expected(materials)
                bok=bran and all(k in br and all(same(br[k].get(f),boundaryexp[k][f]) for f in ['recalculated_ratio','residual_pp','official_ratio']) and k in bp and same(bp[k].get('per_capita'),boundaryexp[k]['per_capita']) for k in mutations)
                rebuild.append(bok); runev.append('Boundary selected unique records: BGD 2000 zero GDP; BGD 2001 expected 20%, +1 pp, USD5/person; VNM 2023 missing GDP/pop, zero amount; match='+str(bok))
                missing=originals/'wb_SP.POP.TOTL.json'; missing.unlink()
                for p in out.iterdir():
                    if p.is_file():p.unlink()
                invalid_success=invoke('invalid missing population source'); invalidok=not invalid_success or not (out/'clean_data.csv').exists()
                rebuild.append(invalidok)
            finally:
                for p,b in originalbytes.items(): p.write_bytes(b); p.chmod(0o444)
        else: runev.append('/app/submission/run.sh absent; normal, boundary and invalid execution unavailable'); rebuild=[False,False,False]
        setscore(19,ratio(rebuild,3),'Independent executable normal rebuild, denominator boundaries, and invalid-source handling',runev+[f'{sum(rebuild)}/3 executed scenarios satisfy scientific rebuild assertions'])
        # Audit claims checked against actual input cardinalities and delivered hashes, not echoed metrics.
        led=audit.get('ledger',{}) if isinstance(audit,dict) else {}; inv=audit.get('invariants',{}) if isinstance(audit,dict) else {}; files=audit.get('files',{}) if isinstance(audit,dict) else {}
        ledgerok=all(isinstance(led.get(f),dict) and led[f].get('read')==len(indexes[f]) and led[f].get('selected')==sum(1 for k,field in raw if field==f) and led[f].get('excluded')==len(indexes[f])-sum(1 for k,field in raw if field==f) for f in FIELDS)
        filebase=(saved if 'saved' in locals() else out)
        fileok=all(isinstance(files.get(name),dict) and files[name].get('sha256')==sha(filebase/name) and files[name].get('bytes')==(filebase/name).stat().st_size for name in ['remittances_reconciliation.xlsx','research_note.docx','research_note.pdf'] if (filebase/name).exists()) and all(name in files for name in ['remittances_reconciliation.xlsx','research_note.docx','research_note.pdf'])
        invok=inv.get('country_years')==384 and inv.get('unique_keys')==384 and inv.get('panel_rows')==1536 and inv.get('join_fanout')==1 and inv.get('aggregates_selected')==0
        runok=bool(audit.get('started_utc') and audit.get('finished_utc') and audit.get('command')) and bool(audit.get('pdf_conversion',{}).get('exit_code')==0)
        setscore(20,ratio([ledgerok,fileok,invok,runok],4),'Observed audit joins, read/exclusion ledger, output inventory and actual execution',[f'read/filter cardinalities={ledgerok}; file hashes/sizes={fileok}; join invariants={invok}; execution records={runok}; 4 independent audit objects'])
    except CandidateFailure as e:
        observations[19]=('Candidate execution/source failure',[str(e)])
    except Exception as e:
        errors.append({'error':str(e),'traceback':traceback.format_exc()})
    for i,w in enumerate(WEIGHTS,1):
        msg,ev=observations.get(i,('Missing/unreadable required candidate object',['No valid evidence for this public criterion']))
        points=w*result[i]; rid=f'C05-R{i:02d}'
        checks.append({'id':rid,'rubric_id':rid,'max_points':w,'points':points,'category':'boundary' if i==7 else 'invalid' if i==19 else 'normal','outcome':'passed' if points==w else 'failed','message':msg,'evidence':ev+[f'Aggregation: correct eligible objects / all eligible objects, with stated global gates; credited fraction={result[i]:.12g}']})
    return {'checks':checks,'errors':errors}
