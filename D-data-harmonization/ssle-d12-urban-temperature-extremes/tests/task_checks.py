"""Independent NOAA reconstruction and office-artifact rubric evaluator.

No reference code or candidate module is imported. All expected observations
come from the immutable NOAA files baked into this verifier image.
"""
import calendar, collections, csv, datetime as dt, hashlib, json, math, os, pathlib, re, shutil, subprocess, tempfile, traceback, zipfile
import openpyxl
from docx import Document
import fitz
from verifier_runtime import run_candidate, CandidateFailure

SIDS=('USW00094728','USW00014739','USW00094846','USW00013874')
WEIGHTS=(8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3)
SHEETS=('ReadMe','Stations','DailyTemperature','EventDefinitions','YearCoverage','CommonDaySensitivity','Sources')
PUBLIC=pathlib.Path('/tests/inputs/material')

def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def normalize(x): return re.sub(r'[^a-z0-9\u4e00-\u9fff]+','',str(x).lower())
def blank(x): return x is None or str(x).strip().lower() in ('','nan','na','none','null','unknown','未知','缺失')
def number(x):
    if isinstance(x,bool) or blank(x): return None
    try:
        v=float(x)
        return v if math.isfinite(v) else None
    except (TypeError,ValueError): return None
def same(a,b,tol=1e-9):
    if b is None: return blank(a)
    n=number(a); return n is not None and abs(n-b)<=tol*max(1,abs(b))
def event(x,b):
    if b is None: return blank(x)
    if isinstance(x,bool): return x==bool(b)
    return same(x,b)
def day(x):
    if isinstance(x,(dt.datetime,dt.date)): return x.date().isoformat() if isinstance(x,dt.datetime) else x.isoformat()
    s=str(x).strip()
    try: return dt.date.fromisoformat(s[:10]).isoformat()
    except ValueError: return s

ALIASES={
 'station':('station','station_id','stationid','id','站号','站点编号','官方站号'),
 'date':('date','day','日期'), 'element':('element','variable','指标','元素','字段'),
 'raw_value':('raw_value','raw','value_raw','原始数值','原值'), 'value_c':('value_c','temperature_c','temp_c','celsius','规范值','摄氏度'),
 'qflag':('qflag','quality_flag','质量标记'), 'sflag':('sflag','source_flag','来源标记'), 'mflag':('mflag','measurement_flag'),
 'hot_night':('hot_night','hot','hotnight','热夜'), 'frost_day':('frost_day','frost','freeze_day','冻日'), 'ice_day':('ice_day','ice','冰日'),
 'status':('status','state','quality_status','状态'), 'valid':('valid','is_valid','usable','有效'),
 'source_file':('source_file','filename','源文件','文件名'), 'source_line':('source_line','line_number','line','源行','原记录行'),
 'name':('name','station_name','站名','具体站名'), 'latitude':('latitude','lat','纬度'), 'longitude':('longitude','lon','经度'), 'elevation_m':('elevation_m','elevation','elev','高程','高程m'),
 'year':('year','年份','年'), 'expected_days':('expected_days','expected_n','calendar_days','预期日数'), 'valid_n':('valid_n','valid_days','n_valid','有效日数'),
 'coverage':('coverage','coverage_rate','覆盖率'), 'hot_night_count':('hot_night_count','hot_nights','hot_count','热夜次数'), 'frost_day_count':('frost_day_count','frost_days','frost_count','冻日次数'), 'ice_day_count':('ice_day_count','ice_days','ice_count','冰日次数'),
 'hot_night_rate':('hot_night_rate','hot_rate','热夜率'), 'frost_day_rate':('frost_day_rate','frost_rate','冻日率'), 'ice_day_rate':('ice_day_rate','ice_rate','冰日率'),
 'independent_n':('independent_n','independent_valid_n','独立有效日数'), 'common_n':('common_n','common_valid_n','共同有效日数'),
 'sha256':('sha256','sha_256','hash','文件哈希'), 'official_url':('official_url','upstream_url','url','官方url'), 'retrieved_at_utc':('retrieved_at_utc','retrieved_at','抓取时间'),
}
for mode in ('independent','common'):
    for k in ('hot_night_count','frost_day_count','hot_night_rate','frost_day_rate','coverage'):
        ALIASES[mode+'_'+k]=(mode+'_'+k,mode+'_'+k.replace('hot_night','hot').replace('frost_day','frost'))

def canonical(headers):
    reverse={normalize(v):k for k,vs in ALIASES.items() for v in vs}
    return [reverse.get(normalize(h),str(h).strip() if h is not None else '_empty_'+str(i)) for i,h in enumerate(headers)]

def oracle():
    manifest=json.loads((PUBLIC/'source_manifest.json').read_text()); hashes={}
    for m in manifest['files']:
        p=PUBLIC/'originals'/m['filename']; h=digest(p)
        if h!=m['sha256']: raise RuntimeError('Baked input hash mismatch '+p.name)
        hashes[p.name]=h
    metadata={}
    for ln,line in enumerate((PUBLIC/'originals/ghcn_stations.txt').read_text().splitlines(),1):
        if line[:11] in SIDS:
            metadata[line[:11]]=(line[41:71].strip(),float(line[12:20]),float(line[21:30]),float(line[31:37]),ln)
    if set(metadata)!=set(SIDS): raise RuntimeError('Baked station identities incomplete')
    base=dt.date(2010,1,1); domain=[base+dt.timedelta(i) for i in range((dt.date(2023,12,31)-base).days+1)]
    raw={}; readcounts={}
    for sid in SIDS:
        filename='noaa_'+sid+'.dly'; content=(PUBLIC/'originals'/filename).read_text().splitlines(); readcounts[filename]=len(content)
        for ln,line in enumerate(content,1):
            if line[:11]!=sid: raise RuntimeError('Baked station mismatch')
            y=int(line[11:15]); m=int(line[15:17]); el=line[17:21]
            if y<2010 or y>2023 or el not in ('TMIN','TMAX'): continue
            for d in range(1,calendar.monthrange(y,m)[1]+1):
                off=21+(d-1)*8; val=int(line[off:off+5]); mf=line[off+5].strip(); qf=line[off+6].strip(); sf=line[off+7].strip()
                key=(sid,dt.date(y,m,d).isoformat(),el)
                if key in raw: raise RuntimeError('Duplicate key in baked inputs')
                ok=val!=-9999 and not qf
                raw[key]={'raw_value':val,'value_c':val*.1 if ok else None,'mflag':mf,'qflag':qf,'sflag':sf,'valid':int(ok),'hot_night':int(val>=200) if ok and el=='TMIN' else None,'frost_day':int(val<0) if ok and el=='TMIN' else None,'ice_day':int(val<0) if ok and el=='TMAX' else None,'source_file':filename,'source_line':ln,'status':'source_missing' if val==-9999 else 'incomparable' if qf else 'obtained'}
    expected={}
    for sid in SIDS:
        for d in domain:
            for el in ('TMIN','TMAX'):
                key=(sid,d.isoformat(),el)
                expected[key]=raw.get(key,{'raw_value':None,'value_c':None,'qflag':'','sflag':'','mflag':'','valid':0,'hot_night':None,'frost_day':None,'ice_day':None,'source_file':'noaa_'+sid+'.dly','source_line':None,'status':'source_missing'})
    common=[d.isoformat() for d in domain if all(expected[(s,d.isoformat(),'TMIN')]['valid'] for s in SIDS)]
    annual={}; sensitivity={}
    for sid in SIDS:
        for y in range(2010,2024):
            days=[d.isoformat() for d in domain if d.year==y]; cd=[d for d in common if d.startswith(str(y))]
            for el in ('TMIN','TMAX'):
                rr=[expected[(sid,d,el)] for d in days]; n=sum(r['valid'] for r in rr)
                a={'expected_days':len(days),'valid_n':n,'coverage':n/len(days)}
                for e in ('hot_night','frost_day','ice_day'):
                    applicable=(el=='TMIN' and e!='ice_day') or (el=='TMAX' and e=='ice_day')
                    cnt=sum(r[e] or 0 for r in rr) if applicable else None
                    a[e+'_count']=cnt; a[e+'_rate']=cnt/n if applicable and n else None
                annual[(sid,y,el)]=a
            a=annual[(sid,y,'TMIN')]; z={'expected_days':len(days),'independent_n':a['valid_n'],'common_n':len(cd),'independent_coverage':a['coverage'],'common_coverage':len(cd)/len(days)}
            for e in ('hot_night','frost_day'):
                cnt=sum(expected[(sid,d,'TMIN')][e] for d in cd)
                z['independent_'+e+'_count']=a[e+'_count']; z['independent_'+e+'_rate']=a[e+'_rate']; z['common_'+e+'_count']=cnt; z['common_'+e+'_rate']=cnt/len(cd) if cd else None
            sensitivity[(sid,y)]=z
    return {'expected':expected,'metadata':metadata,'annual':annual,'sensitivity':sensitivity,'hashes':hashes,'manifest':manifest,'readcounts':readcounts,'domain':domain,'common':common}

class Outputs:
    def __init__(self,root):
        self.root=pathlib.Path(root); self.issues=[]; self.workbook=None; self.tables={}; self.texts={}; self.daily={}; self.duplicates=0; self.csv_rows=0; self.doc=None; self.pdf=None; self.audit={}
        p=self.root/'urban_heat_cold.xlsx'
        if p.exists():
            try:
                self.workbook=openpyxl.load_workbook(p,data_only=True,read_only=False,keep_links=True)
                for ws in self.workbook:
                    data=list(ws.values); self.texts[ws.title]=' '.join(str(v) for row in data for v in row if v is not None)
                    if data:
                        # The first table may start below a title, so find a header row by known aliases.
                        best=max(range(min(12,len(data))),key=lambda i:sum(normalize(v) in {normalize(a) for aa in ALIASES.values() for a in aa} for v in data[i]))
                        keys=canonical(data[best]); self.tables[ws.title]=[dict(zip(keys,row)) for row in data[best+1:] if any(v is not None for v in row)]
            except (OSError,ValueError,KeyError,zipfile.BadZipFile,TypeError) as exc: self.issues.append('XLSX: '+str(exc))
        else: self.issues.append('Missing urban_heat_cold.xlsx')
        p=self.root/'clean_data.csv'
        records=[]
        if p.exists():
            try:
                with p.open(newline='',encoding='utf-8-sig') as f:
                    reader=csv.reader(f); headers=canonical(next(reader)); records=[dict(zip(headers,row)) for row in reader]
            except (OSError,UnicodeError,csv.Error,StopIteration) as exc: self.issues.append('CSV: '+str(exc))
        elif (self.root/'clean_data.parquet').exists():
            try:
                import pyarrow.parquet as pq
                records=pq.read_table(self.root/'clean_data.parquet').to_pylist()
                records=[dict(zip(canonical(r.keys()),r.values())) for r in records]
            except (OSError,ValueError) as exc: self.issues.append('Parquet: '+str(exc))
        else: self.issues.append('Missing clean data')
        for r in records:
            # Both long and wide daily representations are legitimate.
            if r.get('element'):
                self.add_daily(r)
            elif 'station' in r and 'date' in r:
                for el in ('TMIN','TMAX'):
                    q={'station':r['station'],'date':r['date'],'element':el}
                    for k in ('raw_value','value_c','qflag','sflag','mflag','valid','status','source_file','source_line'):
                        q[k]=next((v for col,v in r.items() if normalize(col) in (normalize(el+'_'+k),normalize(k+'_'+el))),None)
                    for k in ('hot_night','frost_day','ice_day'): q[k]=r.get(k)
                    self.add_daily(q)
        self.csv_rows=len(records)
        p=self.root/'research_note.docx'
        if p.exists():
            try:
                self.doc=Document(p); self.texts['doc']=' '.join([p.text for p in self.doc.paragraphs]+[c.text for t in self.doc.tables for row in t.rows for c in row.cells])
            except (OSError,ValueError,KeyError,zipfile.BadZipFile) as exc: self.issues.append('DOCX: '+str(exc))
        else: self.issues.append('Missing research_note.docx')
        p=self.root/'research_note.pdf'
        if p.exists():
            try:
                self.pdf=fitz.open(p); self.texts['pdf']=' '.join(p.get_text() for p in self.pdf)
            except (OSError,ValueError,RuntimeError) as exc: self.issues.append('PDF: '+str(exc))
        else: self.issues.append('Missing research_note.pdf')
        p=self.root/'audit.json'
        if p.exists():
            try:
                a=json.loads(p.read_text()); self.audit=a if isinstance(a,dict) else {}
            except (OSError,ValueError,UnicodeError) as exc: self.issues.append('Audit: '+str(exc))
        else: self.issues.append('Missing audit.json')
    def add_daily(self,r):
        key=(str(r.get('station','')).strip(),day(r.get('date','')),str(r.get('element','')).strip().upper())
        if key in self.daily: self.duplicates+=1
        self.daily[key]=r
    def close(self):
        if self.workbook: self.workbook.close()
        if self.pdf: self.pdf.close()

def contains(text,*patterns): return any(re.search(p,text,re.I) for p in patterns)
def allconcepts(text,groups): return all(contains(text,*g) for g in groups)
def keyed(rows,fields):
    out={}
    for r in rows:
        key=[]
        for f in fields:
            v=r.get(f)
            if f=='year':
                n=number(v); v=int(n) if n is not None else None
            if f=='element' and blank(v): v='TMIN'
            key.append(v)
        out[tuple(key)]=r
    return out

def normalized_text(t): return re.sub(r'\s+','',t).replace('–','-').replace('−','-')

def evaluate(output_dir):
    checks=[]; errors=[]
    def score(i,good,total,observations,global_rule=False):
        weight=WEIGHTS[i-1]; frac=(1.0 if good==total and total else 0.0) if global_rule else (good/total if total else 0.0)
        points=round(weight*frac,8); rid=f'C14-R{i:02d}'
        checks.append({'id':rid,'rubric_id':rid,'max_points':weight,'points':points,'category':'normal','outcome':'passed' if points==weight else 'failed','message':f'{good}/{total} public objects satisfy criterion; '+('global closure required' if global_rule else 'proportional public-object credit'),'evidence':[f'Aggregation: {good}/{total}; '+('all-or-none global requirement.' if global_rule else 'points = weight * correct/public objects.')]+[str(x) for x in observations]})
    try: o=oracle()
    except Exception as exc: return {'checks':[],'errors':[{'error':'Independent oracle/setup error: '+str(exc),'traceback':traceback.format_exc()}]}
    try: a=Outputs('/app/out')
    except Exception as exc: return {'checks':[],'errors':[{'error':'Artifact checker implementation error: '+str(exc),'traceback':traceback.format_exc()}]}
    try:
        expected=o['expected']; n=len(expected); delivered=a.daily
        rows=a.tables.get('Stations',[]); identities=keyed(rows,('station',)); correct=0; ev=[]
        for sid,m in o['metadata'].items():
            r=identities.get((sid,),{}); ok=normalize(r.get('name',''))==normalize(m[0]) and all(same(r.get(k),v,1e-6) for k,v in zip(('latitude','longitude','elevation_m'),m[1:4]))
            correct+=ok; ev.append(f'Stations {sid}: expected {m[:4]}, catalog line {m[4]}, observed {r}, matches={ok}')
        score(1,correct,4,ev,True)
        def tally(fields,predicate=None):
            good=0; bad=[]; total=0
            for key,e in expected.items():
                if predicate and not predicate(key,e): continue
                total+=1; r=delivered.get(key,{})
                ok=key in delivered and all((event(r.get(k),e[k]) if k in ('hot_night','frost_day','ice_day','valid') else same(r.get(k),e[k])) for k in fields)
                if ok: good+=1
                elif len(bad)<4: bad.append(f'{key}: expected '+str({k:e[k] for k in fields})+' observed '+str({k:r.get(k) for k in fields}))
            return good,total,bad or [f'All {total} decoded daily objects agree for {fields} with fixed-width NOAA values.']
        score(2,*tally(('raw_value','value_c')))
        defs=a.texts.get('EventDefinitions','')+' '+a.texts.get('ReadMe',''); doc=a.texts.get('doc',''); readme=a.texts.get('ReadMe',''); full=doc+' '+readme
        g,t,ev=tally(('hot_night',),lambda k,e:k[2]=='TMIN')
        semantic=allconcepts(defs,[(r'20',),(r'research|研究',),(r'not.{0,30}(official|NOAA)|非.{0,10}官方|不是.{0,10}官方',)])
        score(3,g if semantic else 0,t,ev+[f'Workbook marks 20 C as research not official threshold: {semantic}; '+defs[:1400]],True)
        g,t,ev=tally(('frost_day','ice_day')); semantic=allconcepts(defs,[(r'TMIN',),(r'TMAX',),(r'frost|冻',),(r'ice|冰',),(r'<\s*0|小于\s*0',)])
        score(4,g if semantic else 0,t,ev+[f'Distinguishes frost TMIN and ice TMAX at <0: {semantic}'],True)
        good=0; bad=[]; source_only=0; qexcluded=0
        for key,e in expected.items():
            r=delivered.get(key,{})
            ok=key in delivered and str(r.get('qflag') or '').strip()==e['qflag'] and str(r.get('sflag') or '').strip()==e['sflag'] and same(r.get('value_c'),e['value_c'])
            if ok: good+=1
            elif len(bad)<3: bad.append(str(key)+': qflag/sflag or filtered value mismatch')
            source_only+=bool(e['sflag'] and not e['qflag'] and e['valid']); qexcluded+=bool(e['qflag'])
        score(5,good,n,bad+[f'Actual source-flag-only usable records={source_only}; quality-flagged={qexcluded}. All records checked, source flags retained not vetoed.'],True)
        missing=[k for k,e in expected.items() if k[2]=='TMIN' and not e['valid']]
        good=sum(k in delivered and all(blank(delivered[k].get(f)) for f in ('value_c','hot_night','frost_day')) for k in missing)
        # The real snapshot has no unusable TMIN: test the disclosed unknown
        # contract and complete obtained domain rather than inventing observations.
        if missing:
            score(6,good,len(missing),[f'Unusable TMIN objects={len(missing)}, propagated unknown={good}; examples {missing[:4]}'],True)
        else:
            disclosure=allconcepts(defs,[(r'unknown|未知',),(r'TMIN',),(r'not zero|not false|不.{0,8}(零|无事件)|unknown.*not zero',)])
            intact=set(delivered)==set(expected) and all(same(delivered[k].get('value_c'),e['value_c']) for k,e in expected.items())
            score(6,int(disclosure and intact),1,[f'Actual baked unusable TMIN count=0 (all {len(expected)//2} requested TMIN observations usable); unknown-not-false disclosure={disclosure}; complete non-imputed domain={intact}. No nonexistent missing fixture asserted.'],True)
        yr=keyed(a.tables.get('YearCoverage',[]),('station','year','element')); good=0; bad=[]
        for key,e in o['annual'].items():
            r=yr.get(key,{}); ok=all(same(r.get(k),e[k]) for k in ('expected_days','valid_n','coverage'))
            good+=ok
            if not ok and len(bad)<4: bad.append(f'YearCoverage {key}: expected {e}, observed {r}')
        score(7,good,len(o['annual']),bad or ['YearCoverage: all 112 station-year-element expected days, valid n and coverage ratios independently verified.'])
        sens=keyed(a.tables.get('CommonDaySensitivity',[]),('station','year')); good=0; bad=[]
        for key,e in o['sensitivity'].items():
            r=sens.get(key,{}); ok=all(same(r.get(k),v) for k,v in e.items()); good+=ok
            if not ok and len(bad)<4: bad.append(f'CommonDaySensitivity {key}: expected {e}, observed {r}')
        score(8,good,len(o['sensitivity']),bad or [f'All 56 station-year comparisons verified; global intersection has {len(o["common"])} dates.'],True)
        hist=allconcepts(full,[(r'relocation|station histor|迁址|站点变迁',),(r'absent|not.{0,50}(eliminat|adjust)|缺|未|没有',)]) and not contains(full,r'(fully eliminated station|完整消除了站点变迁)')
        score(9,int(hist),1,['ReadMe/Word history limitation: '+next((p.text for p in a.doc.paragraphs if contains(p.text,r'relocation|迁址')),full[:1000]) if a.doc else 'Missing Word/history limitation'],True)
        season=allconcepts(readme,[(r'summer|夏',),(r'winter|冬',),(r'JJA|June|6[,，、 ]+7|6,7,8',),(r'DJF|December|12[,，、 ]+1',),(r'assign|归属|属于',),(r'boundar|partial|边界|不完整',)])
        score(10,int(season),1,[f'ReadMe explicit seasonal months, assignment and boundaries={season}; '+readme[:4500]],True)
        den_good=0; den_total=0; bad=[]
        for key,e in o['annual'].items():
            r=yr.get(key,{})
            for field in ('hot_night','frost_day','ice_day'):
                if e[field+'_count'] is None: continue
                den_total+=1; ok=same(r.get(field+'_rate'),e[field+'_rate']) and same(r.get(field+'_count'),e[field+'_count']) and same(r.get('valid_n'),e['valid_n'])
                den_good+=ok
                if not ok and len(bad)<3: bad.append(str(key)+' '+field+' denominator/count/rate mismatch')
        # Counts-only charts must not conceal coverage. Tables may be used instead of plots.
        charts=[ch for ws in a.workbook for ch in ws._charts] if a.workbook else []
        coverage_disclosed=allconcepts(full,[(r'coverage|覆盖',),(r'valid.{0,8}(day|n)|有效日',)])
        chart_ok=not charts or all('coverage' in str(ch).lower() or '覆盖' in str(ch) or contains(full,r'counts.{0,80}coverage|次数.{0,80}覆盖') for ch in charts)
        score(11,den_good if coverage_disclosed and chart_ok else 0,den_total,bad+[f'Inspected {len(charts)} workbook charts and current tables; valid-day rates, coverage disclosure={coverage_disclosed}, chart coverage={chart_ok}.'],True)
        limit=allconcepts(full,[(r'mortality|死亡',),(r'cannot|not.{0,40}(risk|exposure)|不能|不直接',),(r'causal|因果',)])
        score(12,int(limit),1,['Word/ReadMe station-to-population and health inference limits: '+full[-2100:]],True)
        excelgood=0; excelobs=[]
        for name in SHEETS:
            ws=a.workbook[name] if a.workbook and name in a.workbook.sheetnames else None
            ok=ws is not None and ws.max_row>1 and ws.freeze_panes is not None and bool(ws.auto_filter.ref)
            if name=='DailyTemperature' and ok:
                rowsx=a.tables[name]; keysx={(str(r.get('station','')),day(r.get('date','')),str(r.get('element',''))) for r in rowsx}
                typed=all(isinstance(r.get('station'),str) and isinstance(r.get('date'),(dt.datetime,dt.date)) and (blank(r.get('raw_value')) or type(r.get('raw_value')) in (int,float)) for r in rowsx)
                ok=keysx==set(expected) and typed
            excelgood+=ok; excelobs.append(f'{name}: rows={ws.max_row if ws else 0}, freeze={ws.freeze_panes if ws else None}, filter={ws.auto_filter.ref if ws else None}, usable={ok}')
        units=allconcepts(readme,[(r'degC|celsius|摄氏',),(r'unknown|missing|未知|缺失',)])
        score(13,excelgood if units else 0,len(SHEETS),excelobs)
        formulas=[]; formula_errors=[]; external=False
        if a.workbook:
            external=bool(a.workbook._external_links)
            for ws in a.workbook:
                for row in ws:
                    for c in row:
                        if c.data_type=='e' or (isinstance(c.value,str) and c.value in ('#REF!','#VALUE!','#DIV/0!','#NAME?')): formula_errors.append(f'{ws.title}!{c.coordinate}={c.value}')
            # Read formula XML directly to avoid holding a second full workbook in memory.
            with zipfile.ZipFile(a.root/'urban_heat_cold.xlsx') as z:
                for name in z.namelist():
                    if name.startswith('xl/worksheets/sheet') and name.endswith('.xml'):
                        data=z.read(name).decode(); formulas.extend(re.findall(r'<f[^>]*>(.*?)</f>',data))
                        if re.search(r'<f[^>]*>[^<]*\[[^<]*\]',data): external=True
        track=bool(formulas) or allconcepts(readme,[(r'DailyTemperature',),(r'SUM|sum\(|求和',),(r'valid_n|有效日',),(r'script|脚本',)])
        score(14,int(bool(a.workbook) and track and not formula_errors and not external),1,[f'Workbook formulas={len(formulas)}, cached errors={formula_errors[:5]}, unexplained external workbook links={external}; methods include reproducible source grouping={track}'],True)
        tables=a.doc.tables if a.doc else []; result_tables=[]
        for ti,table in enumerate(tables):
            text=' '.join(c.text for row in table.rows for c in row.cells)
            if any(s in text for s in SIDS) and contains(text,r'Hot|热|Frost|冻|Common|共同'): result_tables.append((ti,text))
        period={s:{'n':sum(v['valid'] for k,v in expected.items() if k[0]==s and k[2]=='TMIN'),'hot':sum(v['hot_night'] or 0 for k,v in expected.items() if k[0]==s and k[2]=='TMIN'),'frost':sum(v['frost_day'] or 0 for k,v in expected.items() if k[0]==s and k[2]=='TMIN')} for s in SIDS}
        result_numeric=0
        for s,p in period.items():
            matching=[text for _,text in result_tables if s in text and all(re.search(r'(?<!\d)'+str(p[k])+r'(?!\d)',text) for k in ('n','hot','frost'))]
            result_numeric+=bool(matching)
        required_sections=allconcepts(doc,[(r'question|研究问题',),(r'NOAA',),(r'QFLAG',),(r'limit|限制',),(r'finding|highest|results|发现|结果',)])
        source_in_doc=sum(m['filename'] in doc and m['upstream_url'] in doc for m in o['manifest']['files'])
        doc_ok=bool(a.doc) and len(result_tables)>=2 and result_numeric==4 and required_sections and source_in_doc==6
        score(15,int(doc_ok),1,[f'Editable DOCX: result tables={len(result_tables)}, current independent result rows={result_numeric}/4; sections={required_sections}, source entries={source_in_doc}/6; tables '+str([(i,t[:220]) for i,t in result_tables])],True)
        pdf_ok=False; pdf_ev=[]
        if a.pdf:
            text=a.texts.get('pdf',''); clipped=[]; pageinfo=[]
            for i,page in enumerate(a.pdf):
                words=page.get_text('words'); w,h=page.rect.width,page.rect.height
                for word in words:
                    if word[0]<-1 or word[1]<-1 or word[2]>w+1 or word[3]>h+1: clipped.append([i+1,word[:5]])
                # Real rasterization catches empty pages and validates the PDF drawing pipeline.
                pix=page.get_pixmap(matrix=fitz.Matrix(.5,.5),alpha=False); pageinfo.append({'page':i+1,'words':len(words),'pixels':pix.width*pix.height})
            searchable=len(text)>300 and all(p['words']>0 for p in pageinfo)
            # Independently export the candidate Word to prove current Word/PDF fidelity.
            if a.doc:
                scratch=pathlib.Path(tempfile.mkdtemp(prefix='c14-pdf-',dir='/tmp')); scratch.chmod(0o777)
                shutil.copy2(a.root/'research_note.docx',scratch/'research_note.docx'); (scratch/'research_note.docx').chmod(0o444)
                env=dict(os.environ,HOME=str(scratch),TMPDIR=str(scratch)); cmd=['libreoffice','-env:UserInstallation=file://'+str(scratch/'profile'),'--headless','--convert-to','pdf','--outdir',str(scratch),str(scratch/'research_note.docx')]
                try:
                    result=run_candidate(cmd,timeout=65,cwd=str(scratch),env=env)
                    regenerated=scratch/'research_note.pdf'
                    if regenerated.exists():
                        with fitz.open(regenerated) as other: expectedtext=' '.join(p.get_text() for p in other)
                        # Ignore line wrapping and pagination; do not require identical PDF bytes.
                        pdf_ok=normalized_text(text)==normalized_text(expectedtext) and searchable and not clipped
                    pdf_ev.append(f'Independent current-Word PDF export command={cmd}, exit={result.returncode}, stdout={result.stdout[-1200:]}, stderr={result.stderr[-1200:]}')
                except CandidateFailure as exc: pdf_ev.append(str(exc))
            pdf_ev.extend([f'PDF searchable={searchable}, rendered page observations={pageinfo}; clipped word boxes={clipped[:4]}; normalized current-Word text agreement={pdf_ok}'])
        score(16,int(pdf_ok),1,pdf_ev or ['Missing or unreadable current Word/PDF'],True)
        truth_good=0; truth_bad=[]
        for key,e in expected.items():
            r=delivered.get(key,{})
            ok=key in delivered and same(r.get('raw_value'),e['raw_value']) and str(r.get('source_file') or '')==e['source_file'] and same(r.get('source_line'),e['source_line']) and str(r.get('qflag') or '').strip()==e['qflag']
            truth_good+=ok
            if not ok and len(truth_bad)<3: truth_bad.append(str(key)+' original value/quality/line/file mismatch')
        scope_ok=set(delivered)==set(expected) and a.duplicates==0
        score(17,truth_good if scope_ok else 0,n,truth_bad+[f'Complete source-authenticated domain={scope_ok}, keys {len(delivered)}/{n}, duplicates={a.duplicates}'],True)
        hashes_text=json.dumps(a.audit,ensure_ascii=False)+' '+a.texts.get('Sources','')
        hash_ok=sum(h in hashes_text for h in o['hashes'].values())
        ledger=collections.Counter(e['status'] for e in expected.values())
        state_text=json.dumps(a.audit,ensure_ascii=False)+' '+readme
        gaps=allconcepts(state_text,[(r'obtained|取得',),(r'source_missing|源缺失',),(r'parse_failure|解析失败',),(r'incomparable|不可比',)])
        source_rows=a.tables.get('Sources',[]); srows=keyed(source_rows,('source_file',)); srcgood=0
        for m in o['manifest']['files']:
            r=srows.get((m['filename'],),{}); srcgood+=r.get('sha256')==m['sha256'] and r.get('official_url')==m['upstream_url'] and r.get('retrieved_at_utc')==m['retrieved_at_utc']
        gap_ok=scope_ok and gaps and hash_ok==6 and srcgood==6
        score(18,int(gap_ok),1,[f'Original hashes present={hash_ok}/6; Sources exact URL/time/hash rows={srcgood}/6; full requested domain={scope_ok}; all four gap categories={gaps}; independent status ledger={dict(ledger)}'],True)
        rebuild_ok=False; rebuild_ev=[]; rebuilt=None; invalid_cli=False; invalid_ev=[]
        sub=pathlib.Path('/app/submission'); run=sub/'run.sh'
        if run.is_file():
            # Artifact roots can be mount points: never rename/unmount them.
            scratchsub=pathlib.Path(tempfile.mkdtemp(prefix='c14-source-'))
            scratchsub.rmdir(); shutil.copytree(sub,scratchsub,symlinks=False)
            for path in [scratchsub,*scratchsub.rglob('*')]:
                os.chown(path,65534,65534); path.chmod(0o755 if path.is_dir() or path.suffix=='.sh' else 0o644)
            original=pathlib.Path(tempfile.mkdtemp(prefix='c14-delivered-'))
            a.close()
            for path in pathlib.Path('/app/out').iterdir():
                if path.is_dir(): shutil.copytree(path,original/path.name); shutil.rmtree(path)
                else: shutil.copy2(path,original/path.name); path.unlink()
            os.chmod('/app/out',0o777)
            home=pathlib.Path(tempfile.mkdtemp(prefix='c14-rebuild-')); os.chown(home,65534,65534); home.chmod(0o755)
            env=dict(os.environ,HOME=str(home),XDG_CACHE_HOME=str(home/'cache'),TMPDIR=str(home))
            cmd=['/bin/bash',str(scratchsub/'run.sh')]
            try:
                result=run_candidate(cmd,timeout=95,cwd='/app/materials',env=env)
                rebuild_ev.append(f'Offline source rebuild command={cmd}, exit={result.returncode}, stdout={result.stdout[-1500:]}, stderr={result.stderr[-1500:]}')
                rebuilt=Outputs('/app/out')
                needed=('urban_heat_cold.xlsx','research_note.docx','research_note.pdf','audit.json')
                present=all((rebuilt.root/f).is_file() and (rebuilt.root/f).stat().st_size>0 for f in needed)
                eq=set(rebuilt.daily)==set(expected) and all(same(rebuilt.daily[k].get('raw_value'),e['raw_value']) and same(rebuilt.daily[k].get('value_c'),e['value_c']) and event(rebuilt.daily[k].get('hot_night'),e['hot_night']) and event(rebuilt.daily[k].get('frost_day'),e['frost_day']) for k,e in expected.items())
                # Rebuilt deliverables must contain current tables, not just a successful exit.
                rebuilt_annual=keyed(rebuilt.tables.get('YearCoverage',[]),('station','year','element'))
                summary_ok=all(all(same(rebuilt_annual.get(k,{}).get(f),e[f]) for f in ('valid_n','coverage','expected_days')) for k,e in o['annual'].items())
                rebuild_ok=present and eq and summary_ok and len(rebuilt.tables.get('DailyTemperature',[]))>=n and bool(rebuilt.doc and rebuilt.pdf)
                rebuild_ev.append(f'Fresh outputs={present}; all-source values and events={eq}; all-year summaries={summary_ok}; parser observations={rebuilt.issues}')
                # Unscored robustness scenario: a required original is absent.
                # This is not a new task obligation and cannot change points.
                rebuilt.close(); rebuilt=None
                for path in pathlib.Path('/app/out').iterdir():
                    if path.is_dir(): shutil.rmtree(path)
                    else: path.unlink()
                required=pathlib.Path('/app/materials/material/originals/noaa_USW00094728.dly')
                held=required.with_name('held-noaa_USW00094728.dly')
                required.rename(held)
                try:
                    invalid_ev.append(f'Fixture confirmed: required original exists before move, absent at run time={not required.exists()}; command={cmd}')
                    try:
                        neg=run_candidate(cmd,timeout=20,cwd='/app/materials',env=env)
                        invalid_ev.append(f'Exit={neg.returncode}, stdout={neg.stdout[-1200:]}, stderr={neg.stderr[-1200:]}')
                    except CandidateFailure as exc:
                        invalid_cli=not any(pathlib.Path('/app/out').iterdir())
                        invalid_ev.append(str(exc)+f'; no stale outputs={invalid_cli}')
                finally: held.rename(required)
            except CandidateFailure as exc: rebuild_ev.append(str(exc))
            finally:
                # Keep delivered files for the trusted artifact paths and preserve bounded diagnostics only.
                if rebuilt: rebuilt.close()
                for path in pathlib.Path('/app/out').iterdir():
                    if path.is_dir(): shutil.rmtree(path)
                    else: path.unlink()
                for path in original.iterdir():
                    if path.is_dir(): shutil.copytree(path,pathlib.Path('/app/out')/path.name)
                    else: shutil.copy2(path,pathlib.Path('/app/out')/path.name)
                shutil.rmtree(original); shutil.rmtree(scratchsub)
        else: rebuild_ev.append('Missing /app/submission/run.sh')
        score(19,int(rebuild_ok),1,rebuild_ev,True)
        checks.append({'id':'diagnostic-normal-offline-run','category':'normal','outcome':'passed' if rebuild_ok else 'failed','message':'Actual unprivileged run.sh on public observations','evidence':rebuild_ev})
        edgekeys=[(s,d,el) for s in SIDS for d in ('2010-01-01','2023-12-31','2012-02-29') for el in ('TMIN','TMAX')]
        edgeok=rebuild_ok and all(k in delivered and same(delivered[k].get('value_c'),expected[k]['value_c']) for k in edgekeys)
        actual_threshold=[(k,e['raw_value']) for k,e in expected.items() if k[2]=='TMIN' and e['raw_value'] in (0,199,200,-1)]
        checks.append({'id':'diagnostic-boundary-cli-domain','category':'boundary','outcome':'passed' if edgeok else 'failed','message':'Rebuilt CLI endpoint/leap-day records and actual threshold fixtures','evidence':[f'Normal CLI rebuild covers all {len(edgekeys)} first/last/leap-day keys. Selected threshold records actually exist: {actual_threshold[:12]}; unusable TMIN={len(missing)}.']})
        # Meaningful negative combines actual source-absent CLI with output type controls.
        negative=invalid_cli and not same(None,0) and not event('',0) and not same('NaN',0) and not same(True,1)
        checks.append({'id':'diagnostic-invalid-output-types','category':'invalid','outcome':'passed' if negative else 'failed','message':'Executed missing-source CLI plus missing/null/NaN/boolean-numeric negative controls','evidence':invalid_ev+['number(None), number(NaN), number(True) must be None; unknown event cannot equal false/0. This robustness diagnostic does not change public rubric points.']})
        audit=a.audit; audittext=json.dumps(audit,ensure_ascii=False)
        actualagg={'annual_valid_sum':sum(e['valid_n'] for e in o['annual'].values()),'daily_valid_sum':sum(e['valid'] for e in expected.values()),'common_days':len(o['common']),'common_station_days':4*len(o['common']),'hot_nights':sum(e['hot_night'] or 0 for e in expected.values()),'frost_days':sum(e['frost_day'] or 0 for e in expected.values())}
        agg=audit.get('aggregation',{}) if isinstance(audit.get('aggregation',{}),dict) else {}; aggregate_ok=all(same(agg.get(k),v) for k,v in actualagg.items())
        reads=audit.get('read_counts',{}); read_ok=isinstance(reads,dict) and all(same(reads.get(k),v) for k,v in o['readcounts'].items())
        joins=audit.get('joins',{}); join_ok=isinstance(joins,dict) and same(joins.get('duplicate_keys'),0) and same(joins.get('catalog_matches'),4) and same(joins.get('unique_station_date_element'),n)
        file_entries=audit.get('files',[]); listed={r.get('filename'):r for r in file_entries if isinstance(r,dict)} if isinstance(file_entries,list) else {}
        inventory_ok=True
        for name in ('urban_heat_cold.xlsx','research_note.docx','research_note.pdf','clean_data.csv'):
            p=pathlib.Path('/app/out')/name
            if name=='clean_data.csv' and not p.exists(): name='clean_data.parquet'; p=p.with_name(name)
            r=listed.get(name,{})
            inventory_ok &= p.is_file() and r.get('sha256')==digest(p) and same(r.get('bytes'),p.stat().st_size)
        execution=all(k in audit for k in ('started_utc','finished_utc','command','pdf_conversion')) and bool(audit.get('command'))
        score(20,sum((aggregate_ok,read_ok,join_ok,inventory_ok,execution)),5,[f'audit.json observed aggregates={agg}, independent={actualagg}; read ledger={read_ok}, joins={join_ok}, output hashes/bytes={inventory_ok}, execution record={execution}'])
    except Exception as exc:
        errors.append({'error':'Independent checker error: '+str(exc),'traceback':traceback.format_exc()})
    finally:
        try: a.close()
        except Exception: pass
    return {'checks':checks,'errors':errors}
