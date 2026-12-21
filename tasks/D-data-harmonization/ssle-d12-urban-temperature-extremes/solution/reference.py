#!/usr/bin/python3
"""Rebuild the C14 station study from the six public NOAA snapshots."""
import calendar, collections, csv, datetime as dt, hashlib, json, os, pathlib, subprocess, sys, tempfile, time
import xlsxwriter
from docx import Document
from docx.shared import Inches, Pt

STATIONS = ['USW00094728','USW00014739','USW00094846','USW00013874']
START, END = dt.date(2010,1,1), dt.date(2023,12,31)
ROOT = pathlib.Path('/app/materials/material')
OUT = pathlib.Path('/app/out')

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def dates():
    return [START+dt.timedelta(days=i) for i in range((END-START).days+1)]
def ratio(a,b): return a/b if b else None

def main():
    started = dt.datetime.now(dt.timezone.utc).isoformat(); tick=time.monotonic()
    manifest=json.loads((ROOT/'source_manifest.json').read_text())
    source=[]
    for m in manifest['files']:
        p=ROOT/'originals'/m['filename']; h=sha(p)
        if h!=m['sha256']: raise ValueError('Source hash mismatch: '+p.name)
        source.append(dict(m, actual_sha256=h))
    request=json.loads((ROOT/'request.json').read_text())
    if request.get('id')!='C14': raise ValueError('Not the C14 request')
    meta={}
    for ln,line in enumerate((ROOT/'originals/ghcn_stations.txt').read_text().splitlines(),1):
        s=line[:11]
        if s in STATIONS:
            if s in meta: raise ValueError('Duplicate station identity')
            meta[s]={'station':s,'name':line[41:71].strip(),'latitude':float(line[12:20]),'longitude':float(line[21:30]),'elevation_m':float(line[31:37]),'catalog_line':ln}
    if set(meta)!=set(STATIONS): raise ValueError('Missing station identity')
    obs={}; readcounts={}; spans={}; failures=[]
    for s in STATIONS:
        file='noaa_'+s+'.dly'; lines=(ROOT/'originals'/file).read_text().splitlines(); readcounts[file]=len(lines)
        years=[]
        for ln,line in enumerate(lines,1):
            if line[:11]!=s: raise ValueError('Station ID mismatch')
            y,m=int(line[11:15]),int(line[15:17]); years.append(y); element=line[17:21]
            if not (2010<=y<=2023 and element in ('TMIN','TMAX')): continue
            for day in range(1,calendar.monthrange(y,m)[1]+1):
                d=dt.date(y,m,day); block=line[21+8*(day-1):29+8*(day-1)]
                key=(s,d,element)
                if key in obs: raise ValueError('Duplicate scientific key')
                try:
                    raw=int(block[:5]); mf,qf,sf=block[5:8]
                    state='source_missing' if raw==-9999 else ('incomparable' if qf.strip() else 'obtained')
                except (ValueError,IndexError):
                    raw=None; mf=qf=sf=''; state='parse_failure'; failures.append([file,ln,day])
                obs[key]=(raw,mf,qf,sf,state,ln,21+8*(day-1)+1)
        spans[s]=(min(years),max(years))
    domain=dates(); rows=[]; lookup={}
    for s in STATIONS:
        for d in domain:
            for el in ('TMIN','TMAX'):
                raw,mf,qf,sf,state,ln,col=obs.get((s,d,el),(None,'','','','source_missing',None,None))
                c=raw/10 if raw is not None and raw!=-9999 else None
                valid=state=='obtained'; value=c if valid else None
                hot=int(value>=20) if valid and el=='TMIN' else None
                frost=int(value<0) if valid and el=='TMIN' else None
                ice=int(value<0) if valid and el=='TMAX' else None
                row={'station':s,'date':d.isoformat(),'element':el,'raw_value':raw,'raw_unit':'0.1 degC','value_c':value,'unfiltered_c':c,'mflag':mf.strip(),'qflag':qf.strip(),'sflag':sf.strip(),'status':state,'valid':int(valid),'hot_night':hot,'frost_day':frost,'ice_day':ice,'source_file':'noaa_'+s+'.dly','source_line':ln,'source_column':col,'record_key':f'{s}:{d.year:04d}:{d.month:02d}:{el}:{d.day:02d}'}
                rows.append(row); lookup[(s,d,el)]=row
    common={d:all(lookup[(s,d,'TMIN')]['valid'] for s in STATIONS) for d in domain}
    annual=[]; sensitivity=[]; seasonal=[]
    def summarize(s,ds,el):
        rr=[lookup[(s,d,el)] for d in ds]; n=sum(r['valid'] for r in rr)
        a={'station':s,'element':el,'expected_days':len(ds),'valid_n':n,'missing_or_excluded':len(ds)-n,'coverage':ratio(n,len(ds))}
        for field in ('hot_night','frost_day','ice_day'):
            applicable=(el=='TMIN' and field!='ice_day') or (el=='TMAX' and field=='ice_day')
            a[field+'_count']=sum(r[field] or 0 for r in rr) if applicable else None
            a[field+'_rate']=ratio(a[field+'_count'],n) if applicable else None
        return a
    for s in STATIONS:
        for y in range(2010,2024):
            ds=[d for d in domain if d.year==y]
            for el in ('TMIN','TMAX'): annual.append(dict(summarize(s,ds,el),year=y))
            independent=summarize(s,ds,'TMIN'); cd=[d for d in ds if common[d]]; joint=summarize(s,cd,'TMIN')
            sensitivity.append({'station':s,'year':y,'expected_days':len(ds),'independent_n':independent['valid_n'],'common_n':len(cd),'independent_coverage':independent['coverage'],'common_coverage':ratio(len(cd),len(ds)),**{mode+'_'+k:a[k] for mode,a in [('independent',independent),('common',joint)] for k in ('hot_night_count','frost_day_count','hot_night_rate','frost_day_rate')}})
        for y in range(2010,2025):
            for season,months in [('summer',(6,7,8)),('winter',(12,1,2))]:
                ds=[d for d in domain if d.month in months and (d.year+(d.month==12 and season=='winter'))==y]
                if ds:
                    for el in ('TMIN','TMAX'):
                        a=summarize(s,ds,el); a.update(season=season,season_year=y,partial_boundary=(season=='winter' and y in (2010,2024)),common_tmin_n=sum(common[d] for d in ds)); seasonal.append(a)
    period=[summarize(s,domain,'TMIN') for s in STATIONS]
    states=collections.Counter(r['status'] for r in rows)
    assert len(rows)==len(STATIONS)*len(domain)*2
    assert len({(r['station'],r['date'],r['element']) for r in rows})==len(rows)
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'clean_data.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    methods=[
        ('Scope','Four NOAA GHCN-Daily stations; 2010-01-01 through 2023-12-31 inclusive. Unit: station-calendar-day-element, not residents. Complete requested domain; no generated observations.'),
        ('Identity','Join first 11 characters of station directory to each DLY ID; one directory row per station. Coordinates degrees; elevation metres. Actual source spans include years outside analysis.'),
        ('Units','TMIN and TMAX raw values are tenths degC (ghcn_readme section III); value_c = raw_value / 10 only when valid. raw -9999 means missing; unfiltered_c preserves nonmissing flagged readings.'),
        ('Quality','Blank QFLAG means usable. Nonblank QFLAG excluded as incomparable; SFLAG is source, not a veto. MFLAG and SFLAG retained. parse_failure is separate from source_missing and incomparable; no imputation.'),
        ('Hot nights','TMIN >= 20 degC. Public research definition, NOT an official NOAA event threshold.'),
        ('Frost and ice','Frost day: TMIN < 0 degC. Ice day: TMAX < 0 degC. Different elements and denominators. Unknown TMIN produces unknown hot_night and frost_day, not zero.'),
        ('Denominators','YearCoverage valid_n counts usable observations separately by element; coverage = valid_n / calendar expected_days. Event rate = event_count / valid_n; zero denominator => blank/unknown, not zero rate. No complete-year eligibility cutoff.'),
        ('Common days','Four-station common TMIN-valid dates are intersection, independently within each calendar year. CommonDaySensitivity compares counts and rates on independent valid dates and common dates. common_coverage = common_n / expected_days.'),
        ('Summer / winter','Summer JJA = June, July, August (6,7,8); winter DJF = December, January, February (12,1,2), assigned to Jan/Feb year. December 2010 belongs to winter 2011. December 2009 is outside scope; winter 2010 and winter 2024 are partial boundaries, retained, not padded. SeasonalSensitivity shows window sensitivity alongside annual primary analysis.'),
        ('Recompute','DailyTemperature rows 2 onward mirror clean_data.csv. YearCoverage groups station + year(date) + element; SUM(valid) gives valid_n, SUM(hot_night/frost_day/ice_day) gives counts over valid observations. CommonDaySensitivity filters dates with all four TMIN valid before identical sums; rates are counts/n. See /app/submission/reference.py summarize(). Cached Excel formulas show coverage and rates.'),
        ('Missing and provenance','Blank value/event means unknown or not applicable to the element. Scientific key = station,date,element. record_key is station:year:month:element:day. source_line is 1-based monthly record, source_column 1-based raw-value field. All six Sources rows link to originals. Four gap categories: obtained, source_missing, parse_failure, incomparable.'),
        ('Limitations','Station history/relocation metadata are absent: station changes have not been fully eliminated. Station extreme differences cannot be interpreted as city mortality risk differences or population exposure. This snapshot cannot support historical release revision comparisons. No causal or health outcome estimates.'),
        ('Rebuild','Run /app/submission/run.sh offline from public inputs. Produces workbook, current editable Word, searchable PDF via LibreOffice, complete clean CSV, audit. Script-derived summaries and cached formulas are not manual edits.')]
    wb=xlsxwriter.Workbook(OUT/'urban_heat_cold.xlsx'); head=wb.add_format({'bold':True,'bg_color':'#DCE8F4','text_wrap':True}); datefmt=wb.add_format({'num_format':'yyyy-mm-dd'}); pct=wb.add_format({'num_format':'0.00%'}); wrap=wb.add_format({'text_wrap':True,'valign':'top'})
    def sheet(name,data):
        ws=wb.add_worksheet(name); keys=list(data[0]); ws.write_row(0,0,keys,head); ws.freeze_panes(1,0); ws.autofilter(0,0,len(data),len(keys)-1); ws.set_column(0,len(keys)-1,19); ws.set_row(0,32)
        for i,r in enumerate(data,1):
            for j,k in enumerate(keys):
                v=r.get(k)
                if v is None: continue
                if k=='date': ws.write_datetime(i,j,dt.datetime.fromisoformat(v),datefmt)
                elif isinstance(v,str): ws.write_string(i,j,v)
                else: ws.write(i,j,v,pct if 'rate' in k or 'coverage' in k else None)
                if k in ('coverage',) and 'valid_n' in keys and 'expected_days' in keys and r['expected_days']:
                    a=xlsxwriter.utility.xl_col_to_name(keys.index('valid_n')); b=xlsxwriter.utility.xl_col_to_name(keys.index('expected_days'))
                    ws.write_formula(i,j,f'={a}{i+1}/{b}{i+1}',pct,v)
                if k.endswith('_rate') and k[:-5]+'_count' in keys and r.get('valid_n'):
                    a=xlsxwriter.utility.xl_col_to_name(keys.index(k[:-5]+'_count')); b=xlsxwriter.utility.xl_col_to_name(keys.index('valid_n'))
                    ws.write_formula(i,j,f'={a}{i+1}/{b}{i+1}',pct,v)
        return ws
    ws=sheet('ReadMe',[{'topic':k,'explanation':v} for k,v in methods]); ws.set_column(0,0,24); ws.set_column(1,1,120,wrap)
    for i in range(1,len(methods)+1): ws.set_row(i,65)
    stationrows=[]
    for s in STATIONS:
        stationrows.append(dict(meta[s],source_year_min=spans[s][0],source_year_max=spans[s][1],study_start=START.isoformat(),study_end=END.isoformat(),study_expected_days=len(domain),study_tmin_valid_n=sum(lookup[(s,d,'TMIN')]['valid'] for d in domain),source_file='ghcn_stations.txt'))
    sheet('Stations',stationrows); sheet('DailyTemperature',rows)
    sheet('EventDefinitions',[{'event':'hot_night','element':'TMIN','rule':'value_c >= 20','unit':'degC','definition_origin':'Public research definition, NOT NOAA official threshold','unknown':'blank if TMIN unavailable','valid_n':sum(r['valid'] for r in rows if r['element']=='TMIN')},{'event':'frost_day','element':'TMIN','rule':'value_c < 0','unit':'degC','definition_origin':'Public research definition; distinct from ice day','unknown':'blank if TMIN unavailable','valid_n':sum(r['valid'] for r in rows if r['element']=='TMIN')},{'event':'ice_day','element':'TMAX','rule':'value_c < 0','unit':'degC','definition_origin':'Public research definition','unknown':'blank if TMAX unavailable','valid_n':sum(r['valid'] for r in rows if r['element']=='TMAX')}])
    sheet('YearCoverage',annual); sheet('CommonDaySensitivity',sensitivity); sheet('SeasonalSensitivity',seasonal); sheet('PeriodSummary',period)
    sr=[{'filename':m['filename'],'official_url':m['upstream_url'],'retrieved_at_utc':m['retrieved_at_utc'],'sha256':m['actual_sha256'],'purpose':'Station identities' if 'stations' in m['filename'] else ('Format units flags' if 'readme' in m['filename'] else 'Daily station temperature observations'),'attachment':'../materials/material/originals/'+m['filename']} for m in source]
    ws=sheet('Sources',sr)
    for i,r in enumerate(sr,1): ws.write_url(i,5,'external:'+r['attachment'],string=r['filename'])
    wb.close()
    doc=Document(); sec=doc.sections[0]; sec.top_margin=Inches(.65); sec.bottom_margin=Inches(.65); sec.left_margin=Inches(.65); sec.right_margin=Inches(.65)
    style=doc.styles['Normal']; style.font.name='DejaVu Sans'; style.font.size=Pt(10)
    doc.add_heading('Urban station hot nights and frost days',0); doc.add_paragraph('C14 | Four US NOAA stations | 2010–2023 | Snapshot descriptive study')
    doc.add_heading('Question, evidence and analysis',1)
    doc.add_paragraph('How do station hot-night and frost-day frequencies differ, and how sensitive are comparisons to common valid days? This benchmark study describes station measurements, not individual or citywide exposure. Six official snapshots were read without alteration; station directory identities were joined by exact station ID.')
    for k,v in methods[2:9]: doc.add_paragraph(k+': '+v)
    doc.add_paragraph(f'Complete domain: {len(rows)} station-date-element rows; {len(domain)} calendar days per station. Status ledger: '+json.dumps(dict(states),sort_keys=True)+'. The source records are not imputed.')
    doc.add_page_break(); doc.add_heading('Results 1: full-period independent valid TMIN',1)
    def table(headers,values):
        t=doc.add_table(rows=1, cols=len(headers)); t.style='Light Shading Accent 1'
        for c,v in zip(t.rows[0].cells,headers): c.text=str(v)
        for row in values:
            for c,v in zip(t.add_row().cells,row): c.text=str(v)
    table(['Station','Valid n (days)','Hot nights (days)','Hot rate','Frost days','Frost rate'],[[a['station'],a['valid_n'],a['hot_night_count'],f"{a['hot_night_rate']:.6f}" if a['valid_n'] else 'unknown',a['frost_day_count'],f"{a['frost_day_rate']:.6f}" if a['valid_n'] else 'unknown'] for a in period])
    for a in period:
        doc.add_paragraph(f"{a['station']} ({meta[a['station']]['name']}): {a['hot_night_count']} hot nights and {a['frost_day_count']} frost days over {a['valid_n']} valid days of {len(domain)} expected; coverage {a['coverage']:.6f}." if a['valid_n'] else f"{a['station']}: no usable TMIN; event rates unknown.")
    if all(a['valid_n'] for a in period):
        hot=max(period,key=lambda a:a['hot_night_rate']); cold=max(period,key=lambda a:a['frost_day_rate'])
        doc.add_paragraph(f"Highest independent hot-night rate: {hot['station']}. Highest independent frost-day rate: {cold['station']}. These are descriptive rankings, not health risks; differing denominators require the common-day comparison.")
    doc.add_page_break(); doc.add_heading('Results 2: common-day sensitivity, calendar 2023',1)
    latest=[a for a in sensitivity if a['year']==2023]
    table(['Station','Independent n','Common n','Independent hot count','Common hot count','Common frost count'],[[a['station'],a['independent_n'],a['common_n'],a['independent_hot_night_count'],a['common_hot_night_count'],a['common_frost_day_count']] for a in latest])
    for a in latest:
        doc.add_paragraph(f"{a['station']}: independent coverage {a['independent_coverage']:.6f}; common coverage {a['common_coverage']:.6f}. Hot-night rates independent/common: {a['independent_hot_night_rate']} / {a['common_hot_night_rate']}; frost-day rates: {a['independent_frost_day_rate']} / {a['common_frost_day_rate']}.")
    doc.add_paragraph('Counts in these tables are in days. Rates use the displayed valid-day denominator, never all requested days. No counts-only plot obscures coverage. Workbook CommonDaySensitivity contains every calendar year; SeasonalSensitivity supplies JJA/DJF comparison, with the partial first/last winter explicitly marked. Seasons are an alternative window, not an additional annual eligibility filter.')
    doc.add_heading('Limits and unanswered questions',1)
    doc.add_paragraph(methods[11][1]); doc.add_paragraph('We cannot infer resident heat exposure, mortality effects, citywide causal contrasts, relocation-adjusted trends, or historical release revisions. No relocation history or health outcomes are supplied. QFLAG filtering changes eligibility, not the meaning of source flags. No simulation fills gaps.')
    doc.add_page_break(); doc.add_heading('Station identities and reproducibility',1)
    table(['Station','Official name','Latitude deg','Longitude deg','Elevation m'],[[s,meta[s]['name'],meta[s]['latitude'],meta[s]['longitude'],meta[s]['elevation_m']] for s in STATIONS])
    doc.add_paragraph('Rebuild: /app/submission/run.sh; source code reference.py. Workbook DailyTemperature corresponds to clean_data.csv. Annual and common sums use the station/date/element key; coverage and rates are cached auditable formulas. Audit records original hashes, observed read counts, gap ledger, join and aggregation invariants, conversion command and final file hashes. All files are offline, with no private answer dependencies.')
    doc.add_heading('Sources: one entry for each actual attachment',1)
    for m in source:
        doc.add_paragraph(m['filename']+' | NOAA NCEI | '+m['upstream_url']+' | retrieved '+m['retrieved_at_utc']+' | SHA-256 '+m['actual_sha256'])
    doc.save(OUT/'research_note.docx')
    profile=tempfile.mkdtemp(prefix='c14-lo-'); command=['libreoffice','-env:UserInstallation=file://'+profile,'--headless','--convert-to','pdf','--outdir',str(OUT),str(OUT/'research_note.docx')]
    proc=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=90)
    if proc.returncode or not (OUT/'research_note.pdf').exists(): raise RuntimeError('PDF conversion failed: '+proc.stdout+proc.stderr)
    audit={'task':'C14','started_utc':started,'finished_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'elapsed_seconds':time.monotonic()-tick,'command':['/app/submission/run.sh'],'request_id':request['id'],'sources':[{k:m[k] for k in ('filename','actual_sha256','retrieved_at_utc','upstream_url')} for m in source],'read_counts':readcounts,'domain':{'stations':4,'days_per_station':len(domain),'elements':2,'rows':len(rows)},'states':{k:states[k] for k in ('obtained','source_missing','parse_failure','incomparable')},'parse_failures':failures,'joins':{'catalog_matches':len(meta),'unique_station_date_element':len(rows),'duplicate_keys':0},'aggregation':{'annual_valid_sum':sum(a['valid_n'] for a in annual),'daily_valid_sum':sum(r['valid'] for r in rows),'common_days':sum(common.values()),'common_station_days':sum(a['common_n'] for a in sensitivity),'hot_nights':sum(a['hot_night_count'] for a in period),'frost_days':sum(a['frost_day_count'] for a in period)},'pdf_conversion':{'argv':command,'returncode':proc.returncode,'stdout':proc.stdout[-4000:],'stderr':proc.stderr[-4000:]},'files':[{'filename':p.name,'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(OUT.iterdir()) if p.is_file() and p.name!='audit.json']}
    (OUT/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
    print(json.dumps({'rows':len(rows),'states':dict(states),'output':str(OUT)}))

if __name__=='__main__':
    try: main()
    except Exception as exc:
        print(type(exc).__name__+': '+str(exc),file=sys.stderr); sys.exit(1)
