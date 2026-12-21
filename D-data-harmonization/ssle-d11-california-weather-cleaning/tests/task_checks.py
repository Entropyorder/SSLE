"""Independent checks for the public C13 rubric; no solution imports."""
import calendar, collections, csv, datetime as dt, hashlib, json, math, os, pathlib, re, shutil, subprocess, tempfile, traceback, zipfile
import openpyxl
import pandas as pd
import fitz
from docx import Document
from verifier_runtime import run_candidate, CandidateFailure, candidate_json

IDS=['USW00023157','USW00093193','USW00023232','USW00024215']
ELS=['PRCP','TMAX','TMIN']; WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
ROOT=pathlib.Path('/app/materials'); FIRST=dt.date(2010,1,1); LAST=dt.date(2023,12,31)
SHEETS=['ReadMe','Stations','Daily','QualityFlags','SeasonCoverage','AnnualMetrics','Sources']

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def canon(s): return re.sub(r'[^a-z0-9\u4e00-\u9fff]+','',str(s).lower())
ALIASES={
 'station':['station','station_id','stationid','id','站号','站点'], 'date':['date','obs_date','日期','day'], 'element':['element','variable','元素'],
 'raw_value':['raw_value','value_raw','raw','原值','原始值'], 'value':['value','normalized_value','value_normalized','norm_value','value_norm','value_std','value_converted','规范值','标准值'],
 'eligible':['eligible','eligible_for_analysis','valid','retained','保留资格','有效'], 'mflag':['mflag','测量标志'], 'qflag':['qflag','质量标志'], 'sflag':['sflag','来源标志'],
 'name':['name','station_name','站名','站点名称'], 'latitude':['latitude','latitude_deg','lat','纬度'], 'longitude':['longitude','longitude_deg','lon','经度'], 'elevation_m':['elevation_m','elevation','高程'],
 'source_file':['source_file','filename','file','源文件'], 'source_line':['source_line','source_line_no','line_number','line_no','源行号'], 'record_key':['record_key','source_key','月记录键'],
 'unit':['unit','unit_normalized','norm_unit','units','单位'], 'year':['year','年份'], 'season_year':['season_year','winter_year','季节年份'], 'season':['season','season_type','季节'],
 'requested_days':['requested_days','expected_days','requested_n','请求日数'], 'valid_n':['valid_n','valid_days','n_valid','有效n','有效日数'], 'gap_days':['gap_days','missing_days','gap_n','缺口'],
 'coverage':['coverage','completeness','覆盖率','完整性'], 'hot_days':['hot_days','hot_day_count','heat_days','热日数'], 'observed_sum':['observed_sum','sum','total','total_mm','precip_mm'], 'observed_mean':['observed_mean','mean','mean_c'],
 'status':['status','状态'], 'inconsistent':['inconsistent','tmin_gt_tmax','异常'], 'tmax_c':['tmax_c','tmax'], 'tmin_c':['tmin_c','tmin'],
 'sha256':['sha256','sha_256','hash'], 'url':['url','official_url','upstream_url'], 'retrieved_at_utc':['retrieved_at_utc','retrieved_at','抓取时间'],
}
LOOKUP={canon(x):k for k,vals in ALIASES.items() for x in vals}

def header_base(value):
    return re.split(r'[\r\n(（]', str(value), maxsplit=1)[0]

def field(s):
    return LOOKUP.get(canon(s)) or LOOKUP.get(canon(header_base(s))) or str(s).lstrip('\ufeff').strip().lower()
def blank(v): return v is None or (isinstance(v,float) and math.isnan(v)) or str(v).strip()==''
def flag(v): return '' if blank(v) else str(v).strip()
def number(v):
    if isinstance(v,bool): return None
    try:
        x=float(v); return x if math.isfinite(x) else None
    except (TypeError,ValueError): return None
def close(a,b,tol=1e-5):
    if b is None: return blank(a)
    x=number(a); return x is not None and abs(x-b)<=tol

def truth(v):
    if type(v) is bool: return v
    if isinstance(v,(int,float)) and v in (0,1): return bool(v)
    if str(v).strip().lower() in ('true','yes','y','1','有效','是'): return True
    if str(v).strip().lower() in ('false','no','n','0','无效','否'): return False
    return None

def day(v):
    if isinstance(v,dt.datetime): return v.date()
    if isinstance(v,dt.date): return v
    try: return dt.date.fromisoformat(str(v)[:10])
    except (ValueError,TypeError): return None

def rowkey(r): return (str(r.get('station','')).strip(),day(r.get('date')),str(r.get('element','')).strip().upper())

SEASON_NAMES = {
    'DJF':'Winter', 'MAM':'Spring', 'JJA':'Summer', 'SON':'Autumn',
    'WINTER':'Winter', 'SPRING':'Spring', 'SUMMER':'Summer', 'AUTUMN':'Autumn', 'FALL':'Autumn',
    '冬季':'Winter', '春季':'Spring', '夏季':'Summer', '秋季':'Autumn',
}

def season_name(value):
    text = str(value).strip()
    names = {SEASON_NAMES[token] for token in re.findall(r'[A-Z]+|[冬春夏秋]季', text.upper()) if token in SEASON_NAMES}
    return names.pop() if len(names) == 1 else text

def annual_groups(rows):
    groups = {}
    for row in rows:
        element = str(row.get('element')).strip().upper()
        metric_element = str(row.get('metric_id', '')).strip().upper().split('_', 1)[0]
        if metric_element in (*ELS, 'TMEAN') and metric_element != element:
            continue  # Derived metrics can use a different eligibility domain.
        year = number(row.get('year'))
        groups[(str(row.get('station')), int(year) if year else None, element)] = row
    return groups

def normalized_record(headers, values):
    # Exact canonical columns win over aliases regardless of physical order.
    # In particular date + integer day must never discard the full date.
    result={}; priority={}
    for header,value in zip(headers,values):
        name=field(header)
        base = canon(header_base(header))
        rank = 3 if base == canon(name) else 1 if base == 'day' else 2
        if name not in result or (not blank(value) and (blank(result[name]) or rank>priority[name])):
            result[name]=value; priority[name]=rank
    return result

def records(ws):
    it=ws.iter_rows(values_only=True); headers=next(it,())
    result=[]
    for values in it:
        if not any(not blank(v) for v in values): continue
        row=normalized_record(headers,values)
        if ws.title=='Daily' and all(blank(row.get(k)) for k in ('station','date','element')):
            continue  # A unit/footnote line has no observation identity.
        populated=[v for v in values if not blank(v)]
        if (ws.title=='Daily' and len(populated)==1 and isinstance(populated[0],str)
                and len(populated[0])>40 and re.search(r'\s',populated[0])
                and blank(row.get('date')) and blank(row.get('element'))):
            continue  # A single-cell prose footnote is not a station/date observation.
        result.append(row)
    return result

def oracle():
    """Parse independent of delivered code, retaining actual source locations."""
    src=ROOT/'material/originals'; manifest=json.loads((ROOT/'material/source_manifest.json').read_text())['files']
    for f in manifest:
        assert digest(src/f['filename'])==f['sha256'], 'Corrupt baked oracle input '+f['filename']
    identity={}
    for line in (src/'ghcn_stations.txt').read_text().splitlines():
        if line[:11] in IDS: identity[line[:11]]=(line[41:71].strip(),float(line[12:20]),float(line[21:30]),float(line[31:37]))
    assert len(identity)==4
    found={}; counts={}; total_records=0
    for p in sorted(src.glob('*.dly')):
        lines=p.read_text().splitlines(); counts[p.name]=len(lines); total_records+=len(lines)
        for lineno,line in enumerate(lines,1):
            assert len(line)==269
            sid=line[:11]; y=int(line[11:15]); m=int(line[15:17]); e=line[17:21]
            if sid not in IDS or not 2010<=y<=2023 or e not in ELS: continue
            for d in range(1,32):
                offset=21+(d-1)*8; raw=int(line[offset:offset+5]); flags=tuple(line[offset+j].strip() for j in (5,6,7))
                if d>calendar.monthrange(y,m)[1]: continue
                key=(sid,dt.date(y,m,d),e); assert key not in found
                found[key]=(raw,*flags,p.name,lineno,f'{sid}:{y:04d}{m:02d}:{e}')
    expected={}
    for sid in IDS:
        for off in range((LAST-FIRST).days+1):
            date=FIRST+dt.timedelta(days=off)
            for e in ELS:
                k=(sid,date,e); item=found.get(k)
                raw,m,q,s,fn,ln,rk=item if item else (None,'','','','noaa_'+sid+'.dly',None,None)
                expected[k]=dict(raw=raw,m=m,q=q,s=s,fn=fn,ln=ln,rk=rk,value=raw/10 if raw is not None and raw!=-9999 else None,valid=item is not None and raw!=-9999 and not q)
    # Actual fixture assertions: zero, negative, sentinel and boundary records must really exist.
    assert any(v['raw']==-9999 for v in expected.values())
    assert any(k[2]=='PRCP' and v['raw']==0 for k,v in expected.items())
    assert any(k[2]=='TMIN' and v['raw'] is not None and -9999<v['raw']<0 for k,v in expected.items())
    assert all((sid,dt.date(2012,2,29),'TMAX') in found for sid in IDS)
    return expected,identity,manifest,counts

def load_candidate(out):
    info={}; errors=[]
    p=out/'california_station_weather.xlsx'; book=None
    if p.exists():
        try:
            book=openpyxl.load_workbook(p,read_only=False,data_only=False,keep_links=True)
            # Keep formula/style objects for inspection, but compare cached numerical values.
            values=openpyxl.load_workbook(p,read_only=True,data_only=True,keep_links=False)
            try: info={name:records(values[name]) for name in values.sheetnames}
            finally: values.close()
        except (OSError,ValueError,KeyError,zipfile.BadZipFile,TypeError,IndexError) as exc: errors.append('Unreadable workbook: '+str(exc))
    else: errors.append('Missing workbook')
    rows=[]
    try:
        if (out/'clean_data.csv').exists():
            with (out/'clean_data.csv').open(newline='',encoding='utf-8-sig') as f: rows=[normalized_record(r.keys(),r.values()) for r in csv.DictReader(f)]
        elif (out/'clean_data.parquet').exists(): rows=[normalized_record(r.keys(),r.values()) for r in pd.read_parquet(out/'clean_data.parquet').to_dict('records')]
        else: errors.append('Missing clean data')
    except (OSError,ValueError,TypeError,UnicodeError) as exc: errors.append('Unreadable clean data: '+str(exc))
    return book,info,rows,errors

def phrases(text,groups):
    text=text.lower()
    return [any(re.search(p,text) for p in group) for group in groups]

def prepare():
    """Verify native export works as the same UID used for rebuilding."""
    with tempfile.TemporaryDirectory(prefix='c13-native-') as root:
        root=pathlib.Path(root); root.chmod(0o755)
        env={k:os.environ[k] for k in ('PATH','LANG','LC_ALL','PYTHONPATH') if k in os.environ}
        for variable,folder in [('HOME','home'),('XDG_CACHE_HOME','cache'),('XDG_CONFIG_HOME','config'),('XDG_DATA_HOME','data'),('TMPDIR','tmp')]:
            p=root/folder; p.mkdir(mode=0o700); os.chown(p,65534,65534); env[variable]=str(p)
        env.update(USER='nobody',LOGNAME='nobody',SAL_USE_VCLPLUGIN='svp')
        work=root/'work'; work.mkdir(mode=0o755); os.chown(work,65534,65534)
        doc=Document(); doc.add_paragraph('Native offline export preflight'); doc.save(work/'preflight.docx')
        (work/'preflight.docx').chmod(0o644)
        cmd=['libreoffice','-env:UserInstallation='+(work/'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',str(work),str(work/'preflight.docx')]
        try:
            result=run_candidate(cmd,timeout=60,cwd=str(work),env=env)
            if not (work/'preflight.pdf').is_file(): raise CandidateFailure('No PDF: '+result.stdout+result.stderr)
        except CandidateFailure as exc:
            modes=[]
            for base in ['/var/lib/libreoffice','/usr/lib/libreoffice/share/extensions','/usr/share/libreoffice']:
                base=pathlib.Path(base)
                for p in [base,*base.rglob('*')]:
                    if p.exists() and ((p.is_dir() and p.stat().st_mode & 0o005 != 0o005) or (p.is_file() and not p.stat().st_mode & 0o004)):
                        modes.append(f'{p}: mode={oct(p.stat().st_mode & 0o777)} uid={p.stat().st_uid} gid={p.stat().st_gid}')
            raise RuntimeError(f'Native demoted export infrastructure failed; cmd={cmd}; {exc}; inaccessible shared resources={modes[:100]}') from exc

def evaluate(output_dir):
    checks=[]; errors=[]
    def emit(n,samples,evidence,category='normal',global_rule=False):
        good=sum(bool(x) for x in samples); den=len(samples) or 1
        frac=(1 if good==den else 0) if global_rule else good/den
        w=WEIGHTS[n-1]; pts=round(w*frac,6); rid=f'C13-R{n:02d}'
        checks.append(dict(id=rid,rubric_id=rid,max_points=w,points=pts,category=category,outcome='passed' if pts==w else 'failed',message=f'{good}/{den} public obligations/objects satisfied',evidence=[f'Aggregation: {"global all-or-nothing" if global_rule else "correct eligible objects / all eligible objects"}; numerator={good}; denominator={den}',*evidence]))
    try:
        expected,identity,manifest,counts=oracle()
        out=pathlib.Path('/app/out'); book,sheets,clean,load_errors=load_candidate(out)
        daily=sheets.get('Daily',[]); bykey={rowkey(r):r for r in daily}; cleanmap={rowkey(r):r for r in clean}
        text='\n'.join(str(v) for name,rs in sheets.items() if name=='ReadMe' for r in rs for v in r.values() if not blank(v))
        station_rows={str(r.get('station','')).strip():r for r in sheets.get('Stations',[])}
        ident=[]
        for sid,(name,lat,lon,elev) in identity.items():
            r=station_rows.get(sid,{})
            ident.extend([r.get('name')==name,close(r.get('latitude'),lat,1e-4),close(r.get('longitude'),lon,1e-4),close(r.get('elevation_m'),elev,.1)])
        emit(1,ident,[f'Stations rows={len(station_rows)}; identity compared to ghcn_stations.txt fixed fields; '+str(identity)],global_rule=True)
        rawtests=[]; flagtests=[]; valuetests=[]; miss=[]; provenance=[]
        for k,v in expected.items():
            r=bykey.get(k,{}); c=cleanmap.get(k,{})
            rawok=close(r.get('raw_value'),v['raw'],0)
            rawtests.append(bool(r) and rawok)
            flagtests.append(bool(r) and all(flag(r.get(f))==v[a] for f,a in [('mflag','m'),('qflag','q'),('sflag','s')]) and truth(r.get('eligible'))==v['valid'])
            valuetests.append(bool(r) and close(r.get('value'),v['value'],1e-6) and str(r.get('unit','')).lower().replace('°','') in (['mm','millimeters','毫米'] if k[2]=='PRCP' else ['c','degc','celsius','摄氏度']))
            if v['raw']==-9999 or (v['raw'] is not None and v['raw']>-9999 and (v['raw']==0 or v['raw']<0)):
                miss.append(bool(r) and rawok and close(r.get('value'),v['value'],1e-6) and truth(r.get('eligible'))==v['valid'])
            provenance.append(bool(c) and close(c.get('raw_value'),v['raw'],0) and close(c.get('value'),v['value']) and c.get('source_file')==v['fn'] and (v['ln'] is None or close(c.get('source_line'),v['ln'],0)))
        emit(2,rawtests,[f'Daily {len(daily)} rows; independently parsed {len(expected)} calendar-valid requested cells; raw values checked across all 31 positions. First={next(iter(expected.items()))}'])
        domain=set(expected); dates_ok=len(bykey)==len(daily) and all(k in domain for k in bykey)
        leap=[(sid,dt.date(y,2,29),e) for sid in IDS for y in (2012,2016,2020) for e in ELS]
        emit(3,[dates_ok,all(k in bykey for k in leap),all((sid,FIRST,e) in bykey and (sid,LAST,e) in bykey for sid in IDS for e in ELS)],[f'Calendar validity={dates_ok}; leap-day keys={sum(k in bykey for k in leap)}/{len(leap)}; date endpoints 2010-01-01 and 2023-12-31'],category='boundary',global_rule=True)
        emit(4,miss,[f'Actual sentinel/zero/negative-value objects={len(miss)}; -9999 is null normalized, negative temperature and zero precipitation remain numerical.'])
        emit(5,valuetests,['NOAA readme III specifies tenths of mm and degrees C; all normalized values checked against independent raw/10 with absolute tolerance 1e-6.'])
        policy=all(phrases(text,[[r'qflag.*blank',r'blank.*qflag',r'质量.*空'],[r'mflag',r'测量标志'],[r'sflag',r'来源标志']]))
        quality=sheets.get('QualityFlags',[])
        emit(6,[*flagtests,policy,bool(quality)],[f'Independent M/Q/S fields plus eligibility checked on {len(flagtests)} cells; QualityFlags rows={len(quality)}; documented QA policy={policy}.'])
        emit(7,[len(bykey)>0,all(k[0] in IDS and k[1] is not None and FIRST<=k[1]<=LAST for k in bykey),all(k[0] in IDS and k[1] is not None and FIRST<=k[1]<=LAST for k in cleanmap)],[f'Analysis keys={len(bykey)}; clean keys={len(cleanmap)}; fixed years 2010–2023, no out-of-domain dates.'],global_rule=True)
        pairs={}; anomalies=[]
        for (sid,d,e),v in expected.items():
            if e=='TMAX' and v['valid'] and expected[(sid,d,'TMIN')]['valid']:
                low=expected[(sid,d,'TMIN')]['value']; pairs[(sid,d)]=(v['value'],low); 
                if low>v['value']: anomalies.append((sid,d))
        tc=sheets.get('TemperatureChecks',[])
        # Any equivalent explicit pair table or per-daily anomaly flag is accepted.
        tcmap={(str(r.get('station')),day(r.get('date'))):r for r in tc}
        pairchecks=[]
        for key,(hi,lo) in pairs.items():
            r=tcmap.get(key,{})
            pairchecks.append((close(r.get('tmax_c'),hi) and close(r.get('tmin_c'),lo) and truth(r.get('inconsistent'))==(lo>hi)) or (truth(bykey.get((*key,'TMAX'),{}).get('temperature_inconsistent'))==(lo>hi)))
        emit(8,[*pairchecks,bool(phrases(text,[[r'tmin.*tmax',r'最低.*最高']])[0])],[f'Independent eligible pairs={len(pairs)}, TMIN>TMAX anomalies={len(anomalies)}; explicit retained pair evidence checked.'])
        seasontext=all(phrases(text,[[r'winter.*dec.*jan.*feb',r'冬.*12.*1.*2'],[r'spring.*mar',r'春.*3'],[r'summer.*jun',r'夏.*6'],[r'autumn.*sep',r'秋.*9'],[r'year\+1',r'january year',r'次年'],[r'truncat',r'边界',r'截断']]))
        def skey(d):
            if d.month in [12,1,2]: return d.year+(d.month==12),'Winter'
            return d.year, 'Spring' if d.month in [3,4,5] else 'Summer' if d.month in [6,7,8] else 'Autumn'
        seasonal_expected=collections.defaultdict(list); annual_expected=collections.defaultdict(list)
        for k,v in expected.items():
            sid,d,e=k; sy,s= skey(d); seasonal_expected[(sid,sy,s,e)].append(v); annual_expected[(sid,d.year,e)].append(v)
        sr={}
        for r in sheets.get('SeasonCoverage',[]):
            sy=number(r.get('season_year')); sr[(str(r.get('station')),int(sy) if sy else None,season_name(r.get('season')),str(r.get('element')))]=r
        emit(9,[seasontext,bool(sr),all(k in sr for k in seasonal_expected)],[f'Season groups={len(sr)}; independently expected={len(seasonal_expected)}; Winter 2010 has 59 requested days, Winter 2024 has 31 for each station/element; mapping disclosure={seasontext}.'],category='boundary')
        ar=annual_groups(sheets.get('AnnualMetrics',[]))
        coverage=[]; heat=[]; aggregate=[]
        for groups,actual in [(seasonal_expected,sr),(annual_expected,ar)]:
            for k,vs in groups.items():
                r=actual.get(k,{}); n=sum(v['valid'] for v in vs); vals=[v['value'] for v in vs if v['valid']]
                coverage.append(bool(r) and close(r.get('requested_days'),len(vs),0) and close(r.get('valid_n'),n,0) and close(r.get('gap_days'),len(vs)-n,0) and close(r.get('coverage'),n/len(vs),1e-6))
                if k[-1]=='TMAX': heat.append(bool(r) and close(r.get('hot_days'),sum(v>=35 for v in vals) if n else None,0))
                aggregate.append(bool(r) and close(r.get('observed_sum'),sum(vals) if n else None,1e-4) and close(r.get('observed_mean'),sum(vals)/n if n else None,1e-5))
        emit(10,coverage,[f'All annual+seasonal groups={len(coverage)}; denominators built from full requested calendar; valid uses blank-QFLAG nonmissing values.'])
        heatdisclose=all(phrases(text,[[r'35',r'三十五'],[r'research definition',r'研究定义'],[r'not.*official.*disaster',r'非官方',r'不是官方']]))
        emit(11,[*heat,heatdisclose],[f'Hot-day aggregate groups={len(heat)}; threshold inclusive raw >=350; disclosure={heatdisclose}.'])
        spatial=all(phrases(text,[[r'stations only',r'仅.*站'],[r'not.*california.*county.*average',r'不能.*平均',r'不代表.*平均']]))
        emit(12,[spatial],['ReadMe spatial scope statement: '+text[text.lower().find('spatial'):text.lower().find('spatial')+350]],global_rule=True)
        ui=[]
        if book:
            for name in SHEETS:
                ws=book[name] if name in book.sheetnames else None
                ui.append(ws is not None and ws.max_row>1 and ws.freeze_panes is not None and bool(ws.auto_filter.ref))
            numericdates=bool(daily) and all(isinstance(r.get('date'),(dt.date,dt.datetime)) and number(r.get('raw_value')) is not None for r in daily if not blank(r.get('raw_value')))
            ui.append(numericdates); ui.append('unit' in daily[0] if daily else False)
        else: ui=[False]*9
        emit(13,ui,[f'Workbook sheets={list(sheets)}; required filter/freeze/header/native types checked; loader observations={load_errors}'])
        formula_errors=[]; external=False
        if book:
            external=bool(book._external_links)
            for ws in book:
                for row in ws.iter_rows():
                    for c in row:
                        if c.data_type=='e' or (c.data_type=='f' and ('#REF!' in c.value or '[' in c.value)): formula_errors.append(f'{ws.title}!{c.coordinate}={c.value}')
        lineage=all(phrases(text,[[r'daily.*[a-z]=',r'单元格',r'daily.*column'],[r'sum',r'求和'],[r'mean',r'均值'],[r'valid_n',r'有效']]))
        emit(14,[*aggregate,bool(book) and not formula_errors and not external,lineage],[f'Independent cached aggregate tests={len(aggregate)}; formula errors={formula_errors[:8]}; external={external}; source-column/script formula disclosure={lineage}.'])
        doc=None; doctext=''; tables=[]
        try:
            if (out/'research_note.docx').exists():
                doc=Document(out/'research_note.docx'); tables=doc.tables; doctext='\n'.join([p.text for p in doc.paragraphs]+[c.text for t in tables for row in t.rows for c in row.cells])
        except (OSError,ValueError,KeyError,zipfile.BadZipFile) as exc: load_errors.append('DOCX unreadable '+str(exc))
        summary={}
        for sid in IDS:
            ts=[v['value'] for k,v in expected.items() if k[0]==sid and k[2]=='TMAX' and v['valid']]
            ps=[v['value'] for k,v in expected.items() if k[0]==sid and k[2]=='PRCP' and v['valid']]
            summary[sid]=(len(ts),sum(v>=35 for v in ts),round(sum(ps),1))
        tabletext='\n'.join(c.text for t in tables for row in t.rows for c in row.cells)
        resultobjects=[]
        for sid,(n,h,p) in summary.items(): resultobjects.append(sid in tabletext and str(n) in tabletext and str(h) in tabletext and f'{p:.1f}' in tabletext)
        docsemantic=all(phrases(doctext,[[r'research question',r'研究问题'],[r'noaa',r'ghcn'],[r'qflag',r'质量标志'],[r'missing',r'缺测'],[r'limitation',r'限制'],[r'not.*county.*average',r'不.*县.*平均'],[r'35'],[r'not.*official.*disaster',r'非官方']]))
        sourcecitations=all(m['filename'] in doctext and m['upstream_url'] in doctext for m in manifest)
        emit(15,[bool(doc),len(tables)>=2,docsemantic,sourcecitations,*resultobjects],[f'DOCX paragraphs={len(doc.paragraphs) if doc else 0}; result tables={len(tables)}; independent station summary={summary}; per-station current numbers checked in tables.'])
        pdf=None; pdftext=''; geometry=[]; fidelity=False; render=[]
        try:
            if (out/'research_note.pdf').exists():
                pdf=fitz.open(out/'research_note.pdf'); pdftext='\n'.join(p.get_text() for p in pdf)
                for i,page in enumerate(pdf):
                    words=page.get_text('words'); rect=page.rect
                    geometry.append(bool(words) and all(x0>=-1 and y0>=-1 and x1<=rect.width+1 and y1<=rect.height+1 for x0,y0,x1,y1,*_ in words))
                    pix=page.get_pixmap(matrix=fitz.Matrix(.5,.5),alpha=False); render.append(dict(page=i+1,width=pix.width,height=pix.height,text_words=len(words)))
                # Re-export the delivered current DOCX; comparing searchable tokens tolerates layout/pagination.
                if doc:
                    with tempfile.TemporaryDirectory(prefix='c13-print-') as t:
                        t=pathlib.Path(t); t.chmod(0o755)
                        env={k:os.environ[k] for k in ('PATH','LANG','LC_ALL','PYTHONPATH') if k in os.environ}
                        for variable,folder in [('HOME','home'),('XDG_CACHE_HOME','cache'),('XDG_CONFIG_HOME','config'),('XDG_DATA_HOME','data'),('TMPDIR','tmp')]:
                            p=t/folder; p.mkdir(mode=0o700); os.chown(p,65534,65534); env[variable]=str(p)
                        env.update(USER='nobody',LOGNAME='nobody',SAL_USE_VCLPLUGIN='svp')
                        work=t/'work'; work.mkdir(mode=0o755); os.chown(work,65534,65534)
                        shutil.copyfile(out/'research_note.docx',work/'research_note.docx'); (work/'research_note.docx').chmod(0o644)
                        cmd=['libreoffice','-env:UserInstallation='+(work/'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',str(work),str(work/'research_note.docx')]
                        try: proc=run_candidate(cmd,timeout=60,cwd=str(work),env=env)
                        except CandidateFailure as exc: raise RuntimeError(f'Verifier DOCX export infrastructure failed; cmd={cmd}; {exc}') from exc
                        if not (work/'research_note.pdf').exists(): raise RuntimeError('Verifier DOCX export infrastructure failed: '+proc.stdout+proc.stderr)
                        exported=fitz.open(work/'research_note.pdf'); exptext='\n'.join(p.get_text() for p in exported)
                        normalize=lambda s: re.sub(r'\s+','',s).replace('–','-').replace('−','-')
                        fidelity=normalize(pdftext)==normalize(exptext)
        except (fitz.FileDataError,fitz.EmptyFileError,ValueError) as exc: load_errors.append('PDF unreadable '+str(exc))
        pdfnums=[all(str(n) in pdftext for n in (s[0],s[1])) and f'{s[2]:.1f}' in pdftext for s in summary.values()]
        emit(16,[bool(pdf),len(pdftext)>500,fidelity,bool(geometry) and all(geometry),*pdfnums],[f'PDF rendered pages={render}; bounding boxes within page={geometry}; text fidelity to independent export of current DOCX={fidelity}; current Excel-derived station numbers checked.'],global_rule=True)
        emit(17,[len(cleanmap)==len(clean)==len(expected),set(cleanmap)==domain,all(provenance)],[f'Clean data records={len(clean)}, unique={len(cleanmap)}, full domain={len(expected)}; every source raw/value/file/line checked, matched={sum(provenance)}/{len(provenance)}.'],global_rule=True)
        audit={}
        try: audit=candidate_json(out/'audit.json')
        except CandidateFailure as exc: load_errors.append(str(exc))
        if not isinstance(audit,dict): audit={}; load_errors.append('audit must be a JSON object')
        srcrows=sheets.get('Sources',[])
        sourcemap={str(r.get('source_file',r.get('filename',''))):r for r in srcrows}
        sourcechecks=[]
        for m in manifest:
            r=sourcemap.get(m['filename'],{}); sourcechecks.append(r.get('sha256')==m['sha256'] and r.get('url')==m['upstream_url'] and bool(r.get('retrieved_at_utc')))
        audsources={r.get('filename'):r for r in audit.get('sources',[]) if isinstance(r,dict)} if isinstance(audit.get('sources',[]),list) else {}
        hashok=all(audsources.get(m['filename'],{}).get('sha256')==m['sha256'] for m in manifest)
        gapdisclose=all(phrases(text,[[r'obtained',r'取得'],[r'source_missing',r'源缺失'],[r'parse_failure',r'解析失败'],[r'incomparable',r'不可比']]))
        emit(18,[all(sourcechecks),hashok,set(bykey)==domain,gapdisclose],[f'Sources sheet hashes/URLs/timestamps={sum(sourcechecks)}/6; audit hashes={hashok}; full requested cells={len(expected)}; four-way gap disclosure={gapdisclose}.'],global_rule=True)
        rebuildok=False; rebuildmsg='Missing run.sh or submitted source'; normal=False; boundary=False; invalidmsg='No executable submission'
        script=pathlib.Path('/app/submission/run.sh')
        if script.exists():
            with tempfile.TemporaryDirectory(prefix='c13-rebuild-') as temp:
                temp=pathlib.Path(temp); temp.chmod(0o755); scratch=temp/'submission'; shutil.copytree('/app/submission',scratch)
                for p in [scratch,*scratch.rglob('*')]:
                    if not p.is_symlink(): os.chown(p,65534,65534); p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
                backup=temp/'delivered-output'; shutil.copytree(out,backup); backup.chmod(0o700)
                def empty_output():
                    for p in out.iterdir():
                        if p.is_dir() and not p.is_symlink(): shutil.rmtree(p)
                        else: p.unlink()
                empty_output(); out.chmod(0o777); os.chown(out,65534,65534)
                env={k:os.environ[k] for k in ('PATH','LANG','LC_ALL','PYTHONPATH') if k in os.environ}
                for variable,folder in [('HOME','home'),('XDG_CACHE_HOME','cache'),('XDG_CONFIG_HOME','config'),('XDG_DATA_HOME','data'),('TMPDIR','tmp')]:
                    p=temp/folder; p.mkdir(mode=0o700); os.chown(p,65534,65534); env[variable]=str(p)
                env.update(USER='nobody',LOGNAME='nobody',SAL_USE_VCLPLUGIN='svp')
                try:
                    cmd=['bash',str(scratch/'run.sh')]
                    try:
                        proc=run_candidate(cmd,timeout=150,cwd='/app/materials',env=env)
                        rb,rs,rc,rl=load_candidate(out); rm={rowkey(r):r for r in rc}
                        allrows=set(rm)==domain and len(rc)==len(expected) and all(close(rm[k].get('raw_value'),v['raw'],0) and close(rm[k].get('value'),v['value']) for k,v in expected.items())
                        files=all((out/f).exists() for f in ['california_station_weather.xlsx','research_note.docx','research_note.pdf','audit.json'])
                        normal=allrows and files
                        boundarykeys=[(sid,d,e) for sid in IDS for d in [FIRST,dt.date(2012,2,29),LAST] for e in ELS]
                        boundary=all(k in rm and close(rm[k].get('raw_value'),expected[k]['raw'],0) for k in boundarykeys)
                        rebuildok=normal and boundary
                        rebuildmsg=f'cmd={cmd}; exit={proc.returncode}; stdout={proc.stdout[-600:]}; stderr={proc.stderr[-600:]}; full raw/normalized reconstruction={allrows}; normal files={files}; endpoint/leap objects={sum(k in rm for k in boundarykeys)}/{len(boundarykeys)}; loader={rl}'
                        if rb: rb.close()
                    except CandidateFailure as exc: rebuildmsg=f'cmd={cmd}; '+str(exc)
                    try:
                        proc=run_candidate(['bash',str(scratch/'run.sh'),'--c13-invalid-option'],timeout=10,cwd='/app/materials',env=env)
                        invalidmsg=f'Unscored unsupported-argument diagnostic exit={proc.returncode}, stdout={proc.stdout[-300:]}'
                    except CandidateFailure as exc: invalidmsg='Unscored unsupported-argument diagnostic: '+str(exc)
                finally:
                    empty_output(); shutil.copytree(backup,out,dirs_exist_ok=True); os.chown(out,0,0); out.chmod(0o755)
        emit(19,[rebuildok],[rebuildmsg],global_rule=True)
        expectedvalid=sum(v['valid'] for v in expected.values())
        readledger=audit.get('read_ledger',[])
        ledger={r.get('filename'):r for r in readledger if isinstance(r,dict)} if isinstance(readledger,list) else {}
        ledgerok=all(close(ledger.get(fn,{}).get('monthly_records'),n,0) for fn,n in counts.items())
        avalid=close(audit.get('eligible_cells'),expectedvalid,0); joins=close(audit.get('requested_cells'),len(expected),0) and close(audit.get('unique_keys'),len(expected),0)
        aggregation=close(audit.get('annual_valid_n_sum'),expectedvalid,0) and close(audit.get('seasonal_valid_n_sum'),expectedvalid,0)
        actualfiles=audit.get('files',[]); inventory=[]
        if isinstance(actualfiles,list):
            for r in actualfiles:
                if isinstance(r,dict) and isinstance(r.get('filename'),str) and pathlib.Path(r['filename']).name==r['filename']:
                    p=out/r['filename']; inventory.append(p.is_file() and r.get('sha256')==digest(p) and close(r.get('bytes'),p.stat().st_size,0))
        runlog=bool(audit.get('started_utc')) and bool(audit.get('finished_utc')) and number(audit.get('elapsed_sec')) is not None
        emit(20,[ledgerok,avalid,joins,aggregation,runlog,len(inventory)>=4 and all(inventory)],[f'Input monthly ledger={counts}; eligible independently={expectedvalid}; ledger={ledgerok}, counts={avalid}, join={joins}, aggregation closure={aggregation}, real run timestamps={runlog}; inventory verified {sum(inventory)}/{len(inventory)}. Independent rebuild scored only in R19 to avoid duplicate penalty.'])
        checks.extend([
          dict(id='diagnostic-normal-rebuild',category='normal',outcome='passed' if normal else 'failed',message=rebuildmsg),
          dict(id='diagnostic-boundary-rebuild',category='boundary',outcome='passed' if boundary else 'failed',message='Actual rebuilt FIRST/leap day/LAST fixture: '+rebuildmsg),
          dict(id='diagnostic-invalid-argument',category='invalid',outcome='passed' if 'Candidate exited' in invalidmsg else 'failed',message=invalidmsg)])
        if book: book.close()
    except Exception:
        errors.append({'error':traceback.format_exc()})
    return {'checks':checks,'errors':errors}
