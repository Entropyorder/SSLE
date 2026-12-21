#!/usr/bin/python3
"""Rebuild four-station weather research products from the supplied NOAA snapshot."""
import argparse, calendar, collections, datetime as dt, hashlib, json, os, pathlib, subprocess, tempfile, time
import pandas as pd
import xlsxwriter
from docx import Document
from docx.shared import Inches, Pt

STATIONS = ['USW00023157','USW00093193','USW00023232','USW00024215']
ELEMENTS = ['PRCP','TMAX','TMIN']
START, END = dt.date(2010,1,1), dt.date(2023,12,31)

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def season(d):
    return ('Winter',d.year+(d.month==12)) if d.month in (12,1,2) else (('Spring' if d.month<6 else 'Summer' if d.month<9 else 'Autumn'),d.year)

def rebuild(materials, out):
    started=dt.datetime.now(dt.timezone.utc).isoformat(); tick=time.monotonic()
    originals=materials/'material/originals'
    request=json.loads((materials/'material/request.json').read_text())
    manifest=json.loads((materials/'material/source_manifest.json').read_text())
    out.mkdir(parents=True,exist_ok=True)
    sources=[]
    for m in manifest['files']:
        p=originals/m['filename']; h=sha(p)
        if h!=m['sha256']: raise ValueError('Source hash mismatch: '+p.name)
        sources.append(dict(filename=p.name,url=m['upstream_url'],retrieved_at_utc=m['retrieved_at_utc'],sha256=h,bytes=p.stat().st_size,purpose='station identity' if 'stations' in p.name else 'format, units, flags' if 'readme' in p.name else 'daily observed weather',attachment=str(p)))
    meta={}
    for n,line in enumerate((originals/'ghcn_stations.txt').read_text().splitlines(),1):
        sid=line[:11]
        if sid in STATIONS:
            meta[sid]=dict(station=sid,name=line[41:71].strip(),latitude=float(line[12:20]),longitude=float(line[21:30]),elevation_m=float(line[31:37]),metadata_line=n)
    if set(meta)!=set(STATIONS): raise ValueError('Missing station metadata')
    obs={}; ledgers=[]; excluded_slots=0
    for sid in STATIONS:
        p=originals/('noaa_'+sid+'.dly'); years=[]; counts=collections.Counter(); inperiod=0
        for line_no,line in enumerate(p.read_text().splitlines(),1):
            if len(line)!=269 or line[:11]!=sid: raise ValueError('Malformed monthly record')
            year,month,element=int(line[11:15]),int(line[15:17]),line[17:21]
            years.append(year); counts[element]+=1
            # Parse all 31 groups even where no calendar date exists.
            slots=[(int(line[21+8*i:26+8*i]),line[26+8*i],line[27+8*i],line[28+8*i]) for i in range(31)]
            if not 2010<=year<=2023: continue
            inperiod+=1
            if element not in ELEMENTS: continue
            ndays=calendar.monthrange(year,month)[1]; excluded_slots+=31-ndays
            for day,(raw,m,q,s) in enumerate(slots[:ndays],1):
                date=dt.date(year,month,day); key=(sid,date,element)
                if key in obs: raise ValueError('Duplicate scientific key')
                obs[key]=(raw,m.strip(),q.strip(),s.strip(),p.name,line_no,f'{sid}:{year:04d}{month:02d}:{element}',22+8*(day-1))
        meta[sid].update(file_year_min=min(years),file_year_max=max(years),research_start=START,research_end=END)
        ledgers.append(dict(filename=p.name,monthly_records=len(years),target_monthly_records=inperiod,selected_monthly_records=sum(1 for k in obs if k[0]==sid and k[1].day==1),excluded_elements=dict((e,c) for e,c in counts.items() if e not in ELEMENTS),parse_failures=0))
    rows=[]
    for sid in STATIONS:
        for offset in range((END-START).days+1):
            d=START+dt.timedelta(days=offset); seas,sy=season(d)
            for e in ELEMENTS:
                v=obs.get((sid,d,e)); raw,m,q,s,fn,ln,key,col=v if v else (None,'','','','noaa_'+sid+'.dly',None,None,None)
                valid=v is not None and raw!=-9999 and q==''
                status='source_missing' if v is None or raw==-9999 else 'incomparable' if q else 'obtained'
                rows.append(dict(station=sid,date=d,element=e,raw_value=raw,value=None if raw is None or raw==-9999 else raw/10,unit='mm' if e=='PRCP' else 'C',mflag=m,qflag=q,sflag=s,eligible=valid,status=status,source_file=fn,source_line=ln,record_key=key,value_column=col,year=d.year,season=seas,season_year=sy))
    daily=pd.DataFrame(rows)
    if daily.duplicated(['station','date','element']).any(): raise ValueError('Nonunique domain')
    valid=daily[daily.eligible]
    pairs=valid[valid.element.isin(['TMAX','TMIN'])].pivot(index=['station','date'],columns='element',values='value').dropna()
    consistency=[]
    for (sid,d),r in pairs.iterrows():
        consistency.append(dict(station=sid,date=d,tmax_C=r.TMAX,tmin_C=r.TMIN,inconsistent=bool(r.TMIN>r.TMAX),handling='retained and flagged; no correction'))
    temp=pd.DataFrame(consistency)
    bad=set((r['station'],r['date']) for r in consistency if r['inconsistent'])
    daily['temperature_inconsistent']=[(r.station,r.date) in bad if r.element!='PRCP' else False for r in daily.itertuples()]
    annual=[]; seasonal=[]
    def summarize(g,keys):
        a=g[g.eligible]; values=a.value
        return dict(**keys,unit=g.unit.iloc[0],requested_days=len(g),valid_n=len(a),gap_days=len(g)-len(a),coverage=len(a)/len(g),complete=bool(len(a)==len(g)),observed_sum=round(float(values.sum()),4) if len(a) else None,observed_mean=round(float(values.mean()),6) if len(a) else None,hot_days=int((values>=35).sum()) if g.element.iloc[0]=='TMAX' and len(a) else None,source_missing=int((g.status=='source_missing').sum()),incomparable=int((g.status=='incomparable').sum()),parse_failure=0)
    for (sid,y,e),g in daily.groupby(['station','year','element']): annual.append(summarize(g,dict(station=sid,year=int(y),element=e)))
    for (sid,sy,seas,e),g in daily.groupby(['station','season_year','season','element']):
        seasonal.append(summarize(g,dict(station=sid,season_year=int(sy),season=seas,element=e,first_date=min(g.date),last_date=max(g.date))))
    quality=[]
    for (sid,e,m,q,s,status),g in daily.groupby(['station','element','mflag','qflag','sflag','status'],dropna=False):
        quality.append(dict(station=sid,element=e,mflag=m,qflag=q,sflag=s,status=status,requested_n=len(g),valid_n=int(g.eligible.sum()),gap_days=int((~g.eligible).sum()),unit=g.unit.iloc[0],source_file='noaa_'+sid+'.dly',basis='Daily rows by station/element/three flags/status'))
    annual=pd.DataFrame(annual); seasonal=pd.DataFrame(seasonal)
    readme=[
      ('Scope','Four station/date/element domain; 2010-01-01 through 2023-12-31 inclusive. PRCP, TMAX, TMIN only; other original elements counted but outside this research question.'),
      ('Units','NOAA ghcn_readme.txt III: PRCP tenths mm; TMAX/TMIN tenths degrees C. value=raw_value/10; -9999 => missing, never zero. Raw and normalized values are separate.'),
      ('Eligibility','NOAA readme III QFLAG: blank did not fail QA. eligible=(raw_value != -9999) AND blank qflag AND monthly record present. MFLAG/SFLAG are preserved independently, not used to discard observations. Trace precipitation remains 0 mm with flag T.'),
      ('Seasons','Winter=Dec/Jan/Feb, labelled by January year (December year+1); Spring=Mar/Apr/May; Summer=Jun/Jul/Aug; Autumn=Sep/Oct/Nov. Winter 2010 and 2024 truncated to request domain; no outside days borrowed.'),
      ('Coverage','requested_days = count of legal requested dates; valid_n=sum(eligible); gap_days=requested_days-valid_n; coverage=valid_n/requested_days. No hidden percentage threshold. complete=valid_n==requested_days.'),
      ('Calculation lineage','Daily A=station,B=date,C=element,D=raw,E=value,J=eligible,P=year,Q=season,R=season_year. AnnualMetrics keys A:C select Daily A,P,C; SeasonCoverage keys A:D select Daily A,R,Q,C. SUM/MEAN of Daily E where J TRUE; hot_days=COUNT(value>=35) for eligible TMAX. All aggregates are script-computed cached numbers, no external formulas.'),
      ('Completeness sensitivity','Observed summaries use all valid days and are not whole-year totals when incomplete. Complete-period sensitivity excludes incomplete periods, leaving gaps. Annual and seasonal tables show complete for this sensitivity; zero eligible observations yield blank metrics.'),
      ('Temperature consistency','TemperatureChecks enumerates all same-day eligible pairs, compares TMIN>TMAX. Anomalies retained and marked in Daily, never invented corrections.'),
      ('Heat definition','Hot day: TMAX >= 35 C. Research definition, not an official disaster classification.'),
      ('Spatial limits','These stations only; not a California or county area average. No area weighting, causal agricultural loss claim, or imputation.'),
      ('Gap accounting','obtained=nonmissing blank-QFLAG; source_missing=absent record or -9999; incomparable=nonblank QFLAG; parse_failure=0 after strict parser. Complete requested domain retained.'),
      ('Version and operations','Exact supplied snapshot hashes in Sources; retrieved timestamps are snapshot dates, not observation dates. Run /app/submission/run.sh offline. No historical release comparison possible from one snapshot.'),
      ('Primary keys and provenance','Daily key=(station,date,element); source_line is 1-based original monthly line, value_column is 1-based field start, record_key is station:YYYYMM:element. Missing monthly records have null original keys; never fabricate original observations.'),
    ]
    daily.to_csv(out/'clean_data.csv',index=False,date_format='%Y-%m-%d',float_format='%.8g')
    wb=xlsxwriter.Workbook(out/'california_station_weather.xlsx',{'constant_memory':True})
    head=wb.add_format({'bold':True,'bg_color':'#DCEAF7'}); datefmt=wb.add_format({'num_format':'yyyy-mm-dd'}); numfmt=wb.add_format({'num_format':'0.000000'})
    def sheet(name,frame):
        ws=wb.add_worksheet(name); ws.freeze_panes(1,0); ws.autofilter(0,0,len(frame),len(frame.columns)-1)
        for j,c in enumerate(frame.columns): ws.write(0,j,c,head); ws.set_column(j,j,min(45,max(16,len(c)+2)))
        for i,values in enumerate(frame.itertuples(index=False,name=None),1):
            for j,v in enumerate(values):
                if v is None or (not isinstance(v,(str,dt.date)) and pd.isna(v)): continue
                if isinstance(v,dt.date): ws.write_datetime(i,j,dt.datetime.combine(v,dt.time()),datefmt)
                elif isinstance(v,str) and v.startswith('https://'): ws.write_url(i,j,v)
                else: ws.write(i,j,v)
    sheet('ReadMe',pd.DataFrame(readme,columns=['topic','definition']))
    sheet('Stations',pd.DataFrame(list(meta.values())))
    sheet('Daily',daily); sheet('QualityFlags',pd.DataFrame(quality)); sheet('TemperatureChecks',temp)
    sheet('SeasonCoverage',seasonal); sheet('AnnualMetrics',annual); sheet('Sources',pd.DataFrame(sources)); wb.close()
    summary=[]
    for sid in STATIONS:
        g=valid[valid.station==sid]; t=g[g.element=='TMAX']; p=g[g.element=='PRCP']
        summary.append((sid,meta[sid]['name'],len(t),int((t.value>=35).sum()),round(p.value.sum(),1)))
    doc=Document(); sec=doc.sections[0]; sec.header.paragraphs[0].text='C13 | Supplied NOAA snapshot | Station-scale research'
    sec.top_margin=sec.bottom_margin=Inches(.65); sec.left_margin=sec.right_margin=Inches(.65)
    doc.styles['Normal'].font.name='DejaVu Sans'; doc.styles['Normal'].font.size=Pt(9)
    doc.add_heading('California four-station weather, 2010–2023',0)
    doc.add_paragraph('Research question: How do observed precipitation, temperature coverage and research hot-day counts differ among the four supplied stations? This benchmark work order is not a real client commission. Observations are from the supplied NOAA GHCN-Daily files, not simulated weather.')
    doc.add_heading('Methods and inclusion',1)
    for topic,text in readme:
        if topic in ['Units','Eligibility','Seasons','Coverage','Completeness sensitivity','Temperature consistency','Heat definition','Gap accounting']: doc.add_paragraph(topic+': '+text)
    def table(headers,values):
        t=doc.add_table(rows=1, cols=len(headers)); t.style='Light Shading Accent 1'
        for c,h in zip(t.rows[0].cells,headers): c.text=h
        for row in values:
            for c,v in zip(t.add_row().cells,row): c.text=str(v)
    doc.add_heading('Table 1. Observed period totals (not imputed)',1)
    table(['Station','Official name','TMAX valid n','Hot days >=35 C','PRCP sum mm'],summary)
    doc.add_heading('Table 2. Annual 2023 coverage and observed hot days',1)
    selected=annual[(annual.year==2023)&(annual.element=='TMAX')]
    table(['Station','Requested days','Valid TMAX n','Gap days','Hot days'],[(r.station,r.requested_days,r.valid_n,r.gap_days,r.hot_days) for r in selected.itertuples()])
    doc.add_heading('Findings and limitations',1)
    hottest=max(summary,key=lambda r:r[3]); wettest=max(summary,key=lambda r:r[4])
    doc.add_paragraph(f'{hottest[0]} has the largest observed research hot-day count ({hottest[3]}) in this snapshot; {wettest[0]} has the largest observed period precipitation sum ({wettest[4]:.1f} mm). These are observed counts/sums, not adjusted trends or estimates of missing days. Compare coverage before comparing counts. The workbook retains every annual and seasonal denominator, including truncated boundary winters.')
    doc.add_paragraph(f'The temperature consistency check found {len(bad)} inconsistent eligible station-day pairs among {len(pairs)} paired days. The complete requested domain contains {len(daily)} station-date-element cells, {int(daily.eligible.sum())} eligible. Missing or QA-rejected cells remain explicit gaps. Strict parsing produced zero parse failures; no weather values were generated.')
    doc.add_paragraph('Spatial limits: these stations only, not a California or county area average. No claim of causal agricultural effects, county-wide exposure, future risk, or historical version revisions is supported. No older release is provided. This snapshot cannot answer those questions. Hot day >=35 C is a research definition, not an official disaster classification.')
    doc.add_heading('Sources and reproducibility',1)
    for s in sources: doc.add_paragraph(f"{s['filename']} | {s['purpose']} | retrieved {s['retrieved_at_utc']} | {s['url']} | SHA-256 {s['sha256']}")
    doc.add_paragraph('Rebuild: /app/submission/run.sh; optional --materials and --out paths. Source month line numbers and values are retained in clean_data.csv and Daily. Script formulas and Excel source columns are documented in ReadMe. Sources preserve the exact snapshot; no runtime network is used.')
    doc.save(out/'research_note.docx')
    with tempfile.TemporaryDirectory(prefix='weather-lo-') as profile:
        command=['libreoffice','-env:UserInstallation='+pathlib.Path(profile).as_uri(),'--headless','--convert-to','pdf','--outdir',str(out),str(out/'research_note.docx')]
        result=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=90)
        if result.returncode or not (out/'research_note.pdf').exists(): raise RuntimeError('PDF export failed: '+result.stdout+result.stderr)
    audit=dict(started_utc=started,finished_utc=dt.datetime.now(dt.timezone.utc).isoformat(),elapsed_sec=time.monotonic()-tick,request_id=request['id'],sources=sources,read_ledger=ledgers,parsed_selected_daily_records=len(obs),noncalendar_slots_excluded=excluded_slots,requested_cells=len(daily),unique_keys=len(daily),eligible_cells=int(daily.eligible.sum()),status_counts=daily.status.value_counts().to_dict(),parse_failure=0,metadata_join='4/4 unique station IDs',paired_temperature_days=len(pairs),inconsistent_temperature_days=len(bad),annual_valid_n_sum=int(annual.valid_n.sum()),seasonal_valid_n_sum=int(seasonal.valid_n.sum()),annual_groups=len(annual),seasonal_groups=len(seasonal),pdf_export=dict(command=command,exit_code=result.returncode,stdout=result.stdout,stderr=result.stderr),files=[dict(filename=p.name,bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(out.iterdir()) if p.is_file() and p.name!='audit.json'])
    (out/'audit.json').write_text(json.dumps(audit,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--materials',type=pathlib.Path,default=pathlib.Path('/app/materials')); p.add_argument('--out',type=pathlib.Path,default=pathlib.Path('/app/out'))
    args=p.parse_args(); rebuild(args.materials.resolve(),args.out.resolve())
