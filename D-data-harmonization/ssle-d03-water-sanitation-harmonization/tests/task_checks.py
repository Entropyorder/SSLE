"""Independent checks for the twenty public C04 criteria; no solution imports."""
import collections, csv, hashlib, json, math, os, pathlib, re, shutil, subprocess, tempfile, traceback, zipfile
import openpyxl
import pandas as pd
from docx import Document
import fitz
from verifier_runtime import run_candidate, CandidateFailure

ISO = 'BGD BRA COL EGY ETH IND IDN KEN MEX NPL NGA PAK PER PHL ZAF VNM'.split()
CODES = ['SH.H2O.BASW.ZS','SH.H2O.SMDW.ZS','SH.STA.BASS.ZS','SP.POP.TOTL']
WEIGHTS = [8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
REQUIRED = ['ReadMe','ServicesPanel','DefinitionCrosswalk','ServiceGaps','CoverageMatrix','Anomalies','Sources']
ROOT=pathlib.Path('/app/materials/material')
ALIASES={
 'country_iso3':['country_iso3','iso3','countryiso3code','country_code','iso3c','country','国家代码'],
 'year':['year','date','年份','年'], 'indicator':['indicator','indicator_id','indicator_code','series','指标代码','指标'],
 'value':['value','normalized_value','clean_value','coverage_pct','规范值','数值'],
 'raw_value':['raw_value','original_value','source_value','原值','原始值'],
 'status':['status','quality_status','missing_status','state','状态'],
 'source_file':['source_file','source_filename','filename','原文件','源文件'],
 'source_index':['source_index','source_row','record_index','source_record_index','原记录索引'],
 'population':['population','population_value','pop','SP.POP.TOTL','人口'],
 'basic_water_pct':['basic_water_pct','basic_water','basic_drinking_water','SH.H2O.BASW.ZS','基本饮水'],
 'safe_water_pct':['safe_water_pct','safe_water','safely_managed_water','SH.H2O.SMDW.ZS','安全管理饮水'],
 'basic_sanitation_pct':['basic_sanitation_pct','basic_sanitation','sanitation','SH.STA.BASS.ZS','基本卫生设施'],
 'coverage_pct':['coverage_pct','coverage','service_pct','value','覆盖率'],
 'gap_pp':['gap_pp','uncovered_pct','gap_pct','coverage_gap_pct','缺口百分点'],
 'gap_people':['gap_people','unserved_people','uncovered_people','people_without_service','缺口人数'],
 'valid_n':['valid_n','n_valid','n','有效n'], 'gap_n':['gap_n','n_missing','missing_n','缺口n'],
 'subset':['subset','sample','coverage_subset','子集'], 'mean_pct':['mean_pct','mean','unweighted_mean','均值'],
 'change_pp':['change_pp','delta_pp','pp_change','百分点变化'],
 'relative_change_percent':['relative_change_percent','pct_change','percent_change','百分比变化']}

def norm(x): return re.sub(r'[\s_\-（）()%:]+','',str(x).lower())
def field(row,name,default=None):
    keys={norm(k):k for k in row}
    for alias in ALIASES.get(name,[name]):
        if norm(alias) in keys:return row[keys[norm(alias)]]
    return default

def missing(x):
    if x is None:return True
    if isinstance(x,float) and math.isnan(x):return True
    return str(x).strip().lower() in ('','na','n/a','nan','none','null','missing','未观测','缺失','源缺失','不可计算')

def num(x):
    if missing(x):return None
    if isinstance(x,bool):return None
    try:
        z=float(x)
        return z if math.isfinite(z) else None
    except (TypeError,ValueError):return None

def equal(x,y,tol=1e-7):
    if y is None:return missing(x)
    z=num(x)
    return z is not None and abs(z-y)<=max(tol,abs(y)*1e-9)

def yr(row):
    z=num(field(row,'year'))
    return int(z) if z is not None and z==int(z) else None

def country(row): return str(field(row,'country_iso3','')).strip().upper()
def indicator(row):
    v=str(field(row,'indicator','')).strip()
    for code in CODES:
        if code in v:return code
    for code,pattern in zip(CODES,[r'basic.*water|基本饮水',r'safe.*water|安全管理',r'sanitation|基本卫生',r'population|人口']):
        if re.search(pattern,v,re.I):return code
    return v

def celltext(x): return '' if x is None else str(x)
def rowtext(row):return ' '.join(celltext(v) for v in row.values())
def contains(text,groups):return all(any(re.search(p,text,re.I) for p in g) for g in groups)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def oracle():
    manifest=json.loads((ROOT/'source_manifest.json').read_text())['files']; data={}; indexes={}; counts={}; definitions={}
    for item in manifest:
        p=ROOT/'originals'/item['filename']
        if digest(p)!=item['sha256']:raise RuntimeError('Baked source hash mismatch '+p.name)
    codes=json.loads((ROOT/'originals/wb_countries.json').read_text())[1]
    countries={c['id']:c for c in codes}
    assert len(ISO)==16 and all(countries[c]['region']['id']!='NA' for c in ISO)
    for code in CODES:
        records=json.loads((ROOT/'originals'/('wb_'+code+'.json')).read_text())[1]
        assert all(r['indicator']['id']==code for r in records)
        counts[code]=len(records)
        for i,r in enumerate(records):
            c=r['countryiso3code']; y=int(r['date'])
            if c in ISO and 2000<=y<=2023:
                key=(c,y,code)
                if key in data:raise RuntimeError('Duplicate baked source '+str(key))
                v=r['value']; assert v is None or (type(v) in (int,float) and math.isfinite(v))
                data[key]=v; indexes[key]=i
        definitions[code]=json.loads((ROOT/'originals'/('meta_'+code+'.json')).read_text())[1][0]
    expected={(c,y,k):data.get((c,y,k)) for c in ISO for y in range(2000,2024) for k in CODES}
    safe_missing=[k for k,v in expected.items() if k[2]==CODES[1] and v is None]
    assert safe_missing,'Baked missing-domain fixture not reached'
    assert any(v is not None for k,v in expected.items() if k[1]==2000) and any(v is not None for k,v in expected.items() if k[1]==2023)
    return expected,indexes,counts,manifest,definitions

def tabular(ws):
    values=list(ws.values)
    if not values:return []
    # Layout-independent header search among opening rows, preferring scientific key columns.
    best=max(range(min(12,len(values))),key=lambda i:sum(norm(v) in {norm(a) for aliases in ALIASES.values() for a in aliases} for v in values[i] if v is not None))
    headers=[str(x) if x is not None else 'column_'+str(i) for i,x in enumerate(values[best])]
    return [dict(zip(headers,row)) for row in values[best+1:] if any(v is not None for v in row)]

def load_outputs(out):
    notes=[]; sheets={}; wb=None; clean=[]; audit={}; doc=None; pdf=None
    p=out/'wash_service_levels.xlsx'
    if p.exists():
        try:
            wb=openpyxl.load_workbook(p,data_only=True)
            sheets={s.title:tabular(s) for s in wb}
        except (OSError,ValueError,zipfile.BadZipFile,KeyError,TypeError) as exc: notes.append('Malformed workbook: '+str(exc))
    else:notes.append('Workbook absent')
    try:
        if (out/'clean_data.csv').is_file():
            with (out/'clean_data.csv').open(newline='',encoding='utf-8-sig') as f:clean=list(csv.DictReader(f))
        elif (out/'clean_data.parquet').is_file():clean=pd.read_parquet(out/'clean_data.parquet').to_dict('records')
        else:notes.append('Clean data absent')
    except (OSError,ValueError,UnicodeError,pd.errors.ParserError) as exc:notes.append('Malformed clean data: '+str(exc))
    try:audit=json.loads((out/'audit.json').read_text())
    except (OSError,ValueError,UnicodeError) as exc:notes.append('Audit absent/malformed: '+str(exc))
    if (out/'research_note.docx').exists():
        try:doc=Document(out/'research_note.docx')
        except (OSError,ValueError,zipfile.BadZipFile,KeyError) as exc:notes.append('Malformed DOCX: '+str(exc))
    if (out/'research_note.pdf').exists():
        try:pdf=fitz.open(out/'research_note.pdf')
        except (OSError,ValueError,RuntimeError) as exc:notes.append('Malformed PDF: '+str(exc))
    return sheets,wb,clean,audit,doc,pdf,notes

def clean_index(rows):
    result={}; duplicate=False
    for row in rows:
        c=country(row); y=yr(row); k=indicator(row)
        if c and y is not None and k:
            key=(c,y,k)
            if key in result:duplicate=True
            result[key]=row
    return result,duplicate

def validate_values(rows,expected):
    idx,dup=clean_index(rows)
    matched=sum(key in idx and equal(field(idx[key],'value'),v) for key,v in expected.items())
    return matched,len(expected),idx,dup

def doc_text(doc):
    if doc is None:return ''
    return '\n'.join([p.text for p in doc.paragraphs]+[' | '.join(c.text for c in r.cells) for t in doc.tables for r in t.rows])

def eval_impl(output_dir):
    expected,indexes,counts,manifest,definitions=oracle()
    out=pathlib.Path('/app/out'); sheets,wb,clean,audit,doc,pdf,load_notes=load_outputs(out)
    checks=[]; errors=[]
    def emit(n,samples,obs,category='normal',global_rule=False):
        if not samples:samples=[False]
        good=sum(bool(x) for x in samples); total=len(samples)
        fraction=(1.0 if good==total else 0.0) if global_rule else good/total
        points=round(WEIGHTS[n-1]*fraction,8); rid=f'C04-R{n:02d}'
        checks.append({'id':rid,'rubric_id':rid,'category':category,'max_points':WEIGHTS[n-1],'points':points,'outcome':'passed' if points==WEIGHTS[n-1] else 'failed','message':obs,'evidence':[{'object':obs,'aggregation':'global all required objects' if global_rule else 'correct public eligible objects / all public eligible objects','numerator':good,'denominator':total,'observations':load_notes[:4] if load_notes else ['Inspected delivered files at /app/out; compared to independently parsed baked originals']} ]})
    matched,total,idx,dup=validate_values(clean,expected)
    panel=sheets.get('ServicesPanel',[]); pidx={(country(r),yr(r)):r for r in panel}
    gaprows=sheets.get('ServiceGaps',[]); gidx={(country(r),yr(r),indicator(r)):r for r in gaprows}
    cross=sheets.get('DefinitionCrosswalk',[]); xt='\n'.join(rowtext(r) for r in cross)
    texts={n:'\n'.join(rowtext(r) for r in rs) for n,rs in sheets.items()}; alltext='\n'.join(texts.values()); dt=doc_text(doc); lower=(alltext+'\n'+dt).lower()
    at=json.dumps(audit,ensure_ascii=False) if isinstance(audit,dict) else ''
    # R01: each service's actual technical conditions and total-population denominator.
    concept=[[[r'improved|改良'],[r'30',r'三十'],[r'minute|分钟']],[[r'premis|场所|入户'],[r'available|可用|需要'],[r'contamin|污染']],[[r'improved|改良'],[r'not shared|不.*共用|不.*共享|不.*分享']]]
    r1=[]
    for code,groups in zip(CODES[:3],concept):
        relevant=' '.join(rowtext(r) for r in cross if code in rowtext(r))
        r1.append(contains(relevant,groups+[[r'population|人口']]))
    emit(1,r1,'DefinitionCrosswalk: three technical definitions and total-population denominators',global_rule=True)
    emit(2,[contains(lower,[[r'basic sanitation|基本卫生'],[r'not.*(?:water|synonym)|distinct construct|不是|不同'],[r'safely managed|安全管理'],[r'30'],[r'contamin|污染']])],'Crosswalk/ReadMe/Word: separate sanitation and water constructs',global_rule=True)
    # R03: every eligible ladder pair must be explicitly checked, with original numerical inputs.
    anomalies=sheets.get('Anomalies',[]); aidx=collections.defaultdict(list)
    for row in anomalies:aidx[(country(row),yr(row))].append(row)
    ladder=[]; violations=0
    for c in ISO:
        for y in range(2000,2024):
            a,b=expected[c,y,CODES[0]],expected[c,y,CODES[1]]
            if a is None or b is None:continue
            if b>a:violations+=1
            candidates=aidx[c,y]
            ladder.append(any(equal(field(r,'basic_water_pct'),a) and equal(field(r,'safe_water_pct'),b) and contains(rowtext(r),[[r'pass|violation|true|false|通过|异常|正常|合格|超出']]) for r in candidates))
    emit(3,ladder,f'Anomalies: independently checked ladder pairs, actual violation count={violations}')
    ms=[k for k,v in expected.items() if k[2]==CODES[1] and v is None]
    missingtests=[]
    for k in ms:
        r=idx.get(k,{}); p=pidx.get(k[:2],{}); g=gidx.get(k,{})
        missingtests.append(bool(r) and missing(field(r,'value')) and not missing(field(r,'status')) and bool(p) and missing(field(p,'safe_water_pct')) and bool(g) and missing(field(g,'gap_people')))
    emit(4,missingtests,f'Clean/panel/gaps: preserve {len(ms)} missing safely managed observations without zero/substitution','boundary')
    gaptests=[]; audittests=[]
    for c in ISO:
        for y in range(2000,2024):
            pop=expected[c,y,CODES[3]]
            for code in CODES[:3]:
                v=expected[c,y,code]; r=gidx.get((c,y,code),{}); gp=None if v is None or pop is None else (100-v)*pop/100
                gaptests.append(bool(r) and equal(field(r,'population'),pop) and equal(field(r,'coverage_pct'),v) and equal(field(r,'gap_people'),gp,tol=.01) and contains(rowtext(r),[[r'derived|estimate|派生|估计'],[r'people|人']]))
                audittests.append(bool(r) and equal(field(r,'gap_pp'),None if v is None else 100-v) and contains(rowtext(r),[[r'100'],[r'population|人口'],[r'wb_|source|原件|源文件']]) and (str(indexes.get((c,y,code),'UNFOUND')) in rowtext(r) or f'{c}|{y}|{code}' in rowtext(r)))
    emit(5,gaptests,'ServiceGaps: 1152 corresponding-population headcounts, inputs, people units and derived labels')
    domain={(c,y) for c in ISO for y in range(2000,2024)}
    panelok=len(panel)==384 and set(pidx)==domain
    joinsamples=[]
    for key in domain:
        r=pidx.get(key,{}); joinsamples.append(bool(r) and all(equal(field(r,name),expected[key[0],key[1],code]) for name,code in zip(['basic_water_pct','safe_water_pct','basic_sanitation_pct','population'],CODES)))
    emit(6,[panelok,not dup and set(idx)==set(expected),all(joinsamples),contains(at,[[r'one.to.one|一对一'],[r'aggregate|汇总']])],'Country-year keys: unique full 384 domain, four matched values, zero aggregate entities',global_rule=True)
    coverage=sheets.get('CoverageMatrix',[]); fixedrows=sheets.get('FixedYears',[])+coverage
    fixedtests=[]; covtests=[]
    for year in range(2000,2024):
        common=[c for c in ISO if all(expected[c,year,k] is not None for k in CODES[:3])]
        for code in CODES[:3]:
            full=[c for c in ISO if expected[c,year,code] is not None]
            for subset,cs in [('indicator_full',full),('common_three',common)]:
                pattern=r'common|共同|三.*有效' if subset=='common_three' else r'full|全集|各指标|自身'
                matches=[r for r in coverage if yr(r)==year and indicator(r)==code and re.search(pattern,str(field(r,'subset','')),re.I)]
                want=sum(expected[c,year,code] for c in cs)/len(cs) if cs else None
                ok=any(equal(field(r,'valid_n'),len(cs)) and equal(field(r,'gap_n'),16-len(cs)) and equal(field(r,'mean_pct'),want,tol=5e-4) for r in matches)
                covtests.append(ok)
                if year in [2000,2010,2020,2023]:fixedtests.append(ok)
    emit(7,fixedtests,'CoverageMatrix: separate fixed years 2000/2010/2020/2023, valid country counts and gaps','boundary')
    emit(8,covtests,'CoverageMatrix: indicator-full vs common-three counts, missing counts and independent means')
    changes=sheets.get('Changes',[])
    changechecks=[]
    for r in changes:
        c=country(r); code=indicator(r); a=num(r.get('start_year')); b=num(r.get('end_year'))
        if c not in ISO or code not in CODES[:3] or a is None or b is None:changechecks.append(False);continue
        av=expected.get((c,int(a),code)); bv=expected.get((c,int(b),code)); pp=None if av is None or bv is None else bv-av; rel=None if pp is None or av==0 else 100*pp/av
        changechecks.append(equal(field(r,'change_pp'),pp,5e-4) and equal(field(r,'relative_change_percent'),rel,5e-4) and contains(rowtext(r),[[r'percentage points|百分点'],[r'percent change|百分比']]))
    emit(9,[bool(changes),all(changechecks),contains(alltext,[[r'zero.*baseline|baseline.*zero|零.*基期|基期.*0|start_pct.*0'],[r'undefined|不可计算|无法计算']])],'Changes: separate percentage-point and relative percent units, endpoint and zero-baseline rules',global_rule=True)
    nocausal=contains(dt,[[r'not causal|not establish causal|no.*causal|不.*因果|不能.*因果'],[r'health|健康'],[r'investment|投资']])
    affirmative=any(re.search(r'^(?!.*(?:not|no |cannot|不能|不作|不.*因果)).*(?:investment caused|投资导致健康改善)',line,re.I) for line in dt.splitlines())
    emit(10,[bool(dt),nocausal,not affirmative],'Word: descriptive scope and no unsupported health-investment causal claim',global_rule=True)
    emit(11,audittests,'ServiceGaps: every gap traces to retained original inputs, source keys/indexes, named formula and units')
    missingderived=sum(expected[c,y,k] is None or expected[c,y,CODES[3]] is None for c in ISO for y in range(2000,2024) for k in CODES[:3])
    missingcommon=sum(any(expected[c,y,k] is None for k in CODES[:3]) for c in ISO for y in range(2000,2024))
    findings=[contains(dt,[[r'safely managed|安全管理'],[str(len(ms))],[r'missing|缺']]),contains(dt,[[r'common|共同'],[str(missingcommon)],[r'exclud|缺|不可比']]),contains(dt,[[r'derived|派生|人数'],[str(missingderived)],[r'cannot|missing|不可|缺']])]
    emit(12,findings,f'Word: real safe-observation gap={len(ms)}, common-domain gap={missingcommon}, headcount gap={missingderived}')
    sheetchecks=[]
    for name in REQUIRED:
        s=wb[name] if wb is not None and name in wb.sheetnames else None
        sheetchecks.append(s is not None and s.max_row>1 and bool(s.freeze_panes) and bool(s.auto_filter.ref))
    numerictypes=all(type(field(r,k)) in (int,float) for r in panel for k in ['basic_water_pct','safe_water_pct','basic_sanitation_pct','population'] if not missing(field(r,k)))
    emit(13,sheetchecks+[bool(panel) and numerictypes,contains(alltext,[[r'unit|单位|%'],[r'missing|缺失']])],'Workbook: seven required populated, filtered/frozen native sheets, numeric types and missing/unit notes')
    formulaok=False; bad=[]
    if wb is not None:
        wf=openpyxl.load_workbook(out/'wash_service_levels.xlsx',data_only=False)
        for sheet in wf:
            for row in sheet:
                for cell in row:
                    if cell.data_type=='e' or (isinstance(cell.value,str) and any(s in cell.value for s in ['#REF!','#VALUE!','#DIV/0!'])):bad.append(f'{sheet.title}!{cell.coordinate}')
                    if cell.data_type=='f' and '[' in cell.value:bad.append('external formula '+str(cell.value))
        if wf._external_links:bad.append('external workbook links')
        formulaok=not bad and all(audittests) and contains(alltext,[[r'mean_pct|sum.*valid|均值'],[r'population_weighted|加权'],[r'change_pp|百分点']])
    emit(14,[formulaok],'Workbook: valid displayed values, explicit source-column arithmetic for gaps/means/changes; errors='+str(bad[:4]),global_rule=True)
    docchecks=[doc is not None, bool(doc is not None and len(doc.tables)>=2), contains(dt,[[r'World Bank|世界银行'],[r'2000'],[r'2023'],[r'16']]), contains(dt,[[r'clean|清洗|parsing'],[r'original|原值'],[r'missing|缺失']]), contains(dt,[[r'limitations|限制'],[r'older|历史|旧'],[r'causal|因果']]),all(findings),all(s['filename'] in dt and s['upstream_url'] in dt for s in manifest)]
    # Validate actual report result tables, not just presence.
    table_ok=[]
    if doc is not None:
        for t in doc.tables:
            for row in t.rows[1:]:
                vals=[c.text for c in row.cells]
                if len(vals)==5 and vals[0] in ['2000','2010','2020','2023']:
                    year=int(vals[0]); ns=[sum(expected[c,year,k] is not None for c in ISO) for k in CODES[:3]]; cn=sum(all(expected[c,year,k] is not None for k in CODES[:3]) for c in ISO)
                    if all(v.isdigit() for v in vals[1:]):table_ok.append([int(v) for v in vals[1:]]==ns+[cn])
                    elif re.search(r'full|common',vals[2],re.I):
                        service=next((k for k,p in zip(CODES,[r'basic.*water',r'safe.*water',r'sanitation']) if re.search(p,vals[1],re.I)),None)
                        if service:
                            cs=[c for c in ISO if (all(expected[c,year,k] is not None for k in CODES[:3]) if 'common' in vals[2] else expected[c,year,service] is not None)]
                            want=sum(expected[c,year,service] for c in cs)/len(cs) if cs else None
                            table_ok.append(equal(vals[3],len(cs)) and equal(vals[4],want,5e-4))
    docchecks.append(bool(table_ok) and all(table_ok))
    emit(15,docchecks,'DOCX: editable real research, >=2 actual result tables, checked table values, sources, methods and limitations',global_rule=True)
    # PDF searchable, layout bounded, matches current Word content and an independent re-export.
    pdft=''; bboxok=False; faithful=False; printobs='PDF absent'
    if pdf is not None and len(pdf)>0:
        pdft='\n'.join(p.get_text() for p in pdf); bboxok=True
        for page in pdf:
            for block in page.get_text('blocks'):
                x0,y0,x1,y1=block[:4]
                if x0 < -1 or y0 < -1 or x1>page.rect.width+1 or y1>page.rect.height+1:bboxok=False
            pix=page.get_pixmap(matrix=fitz.Matrix(.25,.25),alpha=False)
            if len(set(pix.samples))<2:bboxok=False
        tokens=lambda t:re.findall(r'[\w.%]+',t.lower())
        a=collections.Counter(tokens(dt)); b=collections.Counter(tokens(pdft)); common=sum((a&b).values()); coverage=common/max(1,sum(a.values()))
        faithful=coverage>.97
        printobs=f'PDF pages={len(pdf)}, Word-token retention={coverage:.5f}, bounded text={bboxok}'
    export_ok=False; exportobs=[]
    if doc is not None and pdf is not None:
        with tempfile.TemporaryDirectory(prefix='c04-print-') as tmp:
            work=pathlib.Path(tmp); work.chmod(0o755)
            source=work/'research_note.docx'; shutil.copyfile(out/'research_note.docx',source); source.chmod(0o444)
            dest=work/'printed'; dest.mkdir(); dest.chmod(0o777)
            home=work/'home'; home.mkdir(); home.chmod(0o777)
            command=['libreoffice','-env:UserInstallation=file://'+str(home/'profile'),'--headless','--convert-to','pdf','--outdir',str(dest),str(source)]
            try:
                result=run_candidate(command,timeout=45,cwd=str(work),env=dict(os.environ,HOME=str(home)))
                printed=dest/'research_note.pdf'
                if printed.is_file():
                    with fitz.open(printed) as rebuilt_pdf:
                        rebuilt_text='\n'.join(p.get_text() for p in rebuilt_pdf)
                        normalize=lambda s: re.sub(r'\s+','',s).casefold()
                        export_ok=normalize(rebuilt_text)==normalize(pdft)
                exportobs=[{'command':command,'exit_code':result.returncode,'stdout':result.stdout[-800:],'stderr':result.stderr[-800:],'reexport_text_matches':export_ok}]
            except CandidateFailure as exc:
                exportobs=[{'command':command,'failure':str(exc)}]
    emit(16,[pdf is not None, bool(pdft.strip()),bboxok,faithful,export_ok, bool(pdft) and all(str(v) in pdft for v in [len(ms),missingcommon,missingderived])],printobs+'; current DOCX re-export '+json.dumps(exportobs),global_rule=True)
    sourcefaith=[]
    for key,want in expected.items():
        r=idx.get(key,{}); code=key[2]
        sourcefaith.append(bool(r) and equal(field(r,'value'),want) and equal(field(r,'raw_value'),want) and 'wb_'+code+'.json' in rowtext(r) and (equal(field(r,'source_index'),indexes.get(key)) or '|'.join(map(str,key)) in rowtext(r)))
    emit(17,[not dup,set(idx)==set(expected),all(sourcefaith)],f'Clean data: all {total} requested records preserve source values, raw values and record provenance',global_rule=True)
    sourcechecks=[]
    for s in manifest:
        sourcechecks.append(s['sha256'] in at and s['filename'] in at and any(s['sha256'] in rowtext(r) and s['upstream_url'] in rowtext(r) and s['retrieved_at_utc'] in rowtext(r) for r in sheets.get('Sources',[])))
    state_rules=contains(lower,[[r'obtained|取得'],[r'source_missing|源缺失'],[r'parse_failure|解析失败'],[r'incomparable|不可比']])
    emit(18,[all(sourcechecks),set(idx)==set(expected),state_rules, all(not missing(field(idx.get(k,{}),'status')) for k in expected)],'Sources/audit: actual nine file hashes and retrieval provenance; full domain and four explicit states',global_rule=True)
    # Rebuild from only public originals and candidate submission, as nobody, fresh out.
    rebuild_ok=False; boundary_ok=False; runobs=[]
    sub=pathlib.Path('/app/submission')
    if (sub/'run.sh').is_file():
        with tempfile.TemporaryDirectory(prefix='c04-rebuild-') as tmp:
            scratch=pathlib.Path(tmp); scratch.chmod(0o755); src=scratch/'submission'; shutil.copytree(sub,src)
            for p in [src,*src.rglob('*')]:
                if p.is_symlink():continue
                os.chown(p,65534,65534); p.chmod(0o755 if p.is_dir() or p.name.endswith('.sh') else 0o644)
            # Preserve uploaded artifacts privately; the candidate cannot read their copy.
            saved=scratch/'saved'; shutil.copytree(out,saved) if out.exists() else saved.mkdir(); saved.chmod(0o700)
            env=dict(os.environ,HOME=str(scratch/'home'),TMPDIR=str(scratch/'tmp'),PYTHONDONTWRITEBYTECODE='1')
            for d in [scratch/'home',scratch/'tmp']:
                d.mkdir(); d.chmod(0o777)
            for label in ['normal','boundary']:
                if out.exists():shutil.rmtree(out)
                out.mkdir(); out.chmod(0o777)
                command=['/bin/bash',str(src/'run.sh')]
                try:
                    result=run_candidate(command,timeout=85,cwd='/app/materials',env=env)
                    fresh=load_outputs(out); nm,nt,ni,nd=validate_values(fresh[2],expected)
                    complete=nm==nt and not nd and set(ni)==set(expected) and all((out/f).is_file() and (out/f).stat().st_size>0 for f in ['wash_service_levels.xlsx','research_note.docx','research_note.pdf','audit.json'])
                    fresh_panel={(country(r),yr(r)):r for r in fresh[0].get('ServicesPanel',[])}
                    fresh_gaps={(country(r),yr(r),indicator(r)):r for r in fresh[0].get('ServiceGaps',[])}
                    complete=complete and set(fresh_panel)==domain and all(all(equal(field(fresh_panel[c,y],name),expected[c,y,code]) for name,code in zip(['basic_water_pct','safe_water_pct','basic_sanitation_pct','population'],CODES)) for c,y in domain)
                    complete=complete and all(key in fresh_gaps and equal(field(fresh_gaps[key],'gap_people'),None if value is None or expected[key[0],key[1],CODES[3]] is None else (100-value)*expected[key[0],key[1],CODES[3]]/100,.01) for key,value in expected.items() if key[2] in CODES[:3])
                    if label=='normal':rebuild_ok=complete
                    else:
                        boundarykeys=[k for k in expected if k[1] in [2000,2023]]+ms
                        boundary_ok=complete and all(k in ni and equal(field(ni[k],'value'),expected[k]) for k in boundarykeys)
                    runobs.append({'scenario':label,'command':command,'exit_code':result.returncode,'stdout':result.stdout[-1200:],'stderr':result.stderr[-1200:],'matched':nm,'expected':nt})
                except CandidateFailure as exc:runobs.append({'scenario':label,'command':command,'failure':str(exc)})
            if out.exists():shutil.rmtree(out)
            shutil.copytree(saved,out)
    emit(19,[rebuild_ok,boundary_ok],'Public run.sh: fresh demoted offline normal and boundary reconstructions '+json.dumps(runobs),global_rule=True)
    inventoryok=False; countok=False; executed=False
    if isinstance(audit,dict):
        inventory=audit.get('files',[])
        if isinstance(inventory,list):
            listed={x.get('filename'):x for x in inventory if isinstance(x,dict)}
            delivered=[p for p in out.iterdir() if p.is_file() and p.name!='audit.json']
            required_names={'wash_service_levels.xlsx','research_note.docx','research_note.pdf'}
            inventoryok=bool(inventory) and required_names.issubset(listed) and any(n in listed for n in ['clean_data.csv','clean_data.parquet']) and bool(delivered) and all(p.name in listed and listed[p.name].get('sha256')==digest(p) and listed[p.name].get('bytes')==p.stat().st_size for p in delivered)
        rs=audit.get('read_counts',{})
        countok=all(isinstance(rs.get(k),dict) and rs[k].get('read')==v and rs[k].get('included_records',0)+rs[k].get('excluded_records',0)==v and rs[k].get('duplicate_keys')==0 for k,v in counts.items()) if isinstance(rs,dict) else False
        executed=bool(audit.get('started_at') and audit.get('finished_at') and audit.get('command') and audit.get('execution'))
    emit(20,[inventoryok,countok,executed,matched==total and all(joinsamples) and all(covtests)],'Audit: actual output hashes/sizes, source read/exclusion counts, execution record and scientific join/aggregate verification')
    # Meaningful invalid tests exercise the same validators used for scientific scoring.
    badrows=[dict(r) for r in clean]
    if badrows:
        chosen=next((r for r in badrows if not missing(field(r,'value'))),badrows[0]); chosen['value']='not-a-number'
    badmatch,_,_,_=validate_values(badrows,expected)
    absentmatch,_,_,_=validate_values([],expected)
    checks.append({'id':'invalid-artifact-diagnostic','category':'invalid','outcome':'passed' if absentmatch==0 and (not clean or badmatch<matched) else 'failed','message':'Missing data earns zero matched records; nonnumeric observed value is rejected, not converted to zero.','evidence':[{'object':'same clean-data validator used by R17','absent_matched':absentmatch,'corrupt_matched':badmatch,'original_matched':matched}]})
    checks.append({'id':'normal-rebuild-diagnostic','category':'normal','outcome':'passed' if rebuild_ok else 'failed','message':'Executed public candidate entry point on actual baked normal domain','evidence':runobs or ['run.sh absent']})
    checks.append({'id':'boundary-rebuild-diagnostic','category':'boundary','outcome':'passed' if boundary_ok else 'failed','message':'Executed fresh public entry point; checked sequence endpoints 2000/2023 and source-proven missing safe observations','evidence':runobs or ['run.sh absent']})
    return {'checks':checks,'errors':errors}

def evaluate(output_dir):
    try:return eval_impl(output_dir)
    except Exception as exc:
        return {'checks':[],'errors':[{'error':str(exc),'traceback':traceback.format_exc()}]}
