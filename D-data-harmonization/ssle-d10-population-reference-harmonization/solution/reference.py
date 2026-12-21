#!/usr/bin/python3
"""Offline population reconciliation from the five public source snapshots."""
import csv, hashlib, itertools, json, os, re, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path
import xlsxwriter
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Inches, Pt

ROOT=Path('/app/materials/material'); OUT=Path('/app/out')
EU='full_eu_demo_pjan.json'; WB='wb_SP.POP.TOTL.json'
MAP={'DE':'DEU','FR':'FRA','IT':'ITA','ES':'ESP','PL':'POL','NL':'NLD'}
YEARS=list(range(2015,2024))
GROUPS={'0-14':['Y_LT1']+['Y'+str(x) for x in range(1,15)],'15-64':['Y'+str(x) for x in range(15,65)],'65+':['Y'+str(x) for x in range(65,100)]+['Y_OPEN']}
KNOWN=sum(GROUPS.values(),[])

def load(name):return json.loads((ROOT/'originals'/name).read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    started=datetime.now(timezone.utc).isoformat(); tick=time.monotonic(); OUT.mkdir(parents=True,exist_ok=True)
    eu=load(EU); wb=load(WB); meta=load('meta_SP.POP.TOTL.json')[1][0]; countries=load('wb_countries.json')[1]
    manifest=json.loads((ROOT/'source_manifest.json').read_text())
    entities={x['iso2Code']:x for x in countries if x['iso2Code'] in MAP}
    assert all(entities[g]['id']==iso for g,iso in MAP.items())
    ids=eu['id']; sizes=eu['size']; cats={d:eu['dimension'][d]['category'] for d in ids}
    codes={d:sorted(cats[d]['index'],key=cats[d]['index'].get) if isinstance(cats[d]['index'],dict) else cats[d]['index'] for d in ids}
    values=eu['value']; flags=eu.get('status',{})
    def cell(coords):
        k=0
        for d,n in zip(ids,sizes):k=k*n+codes[d].index(str(coords[d]))
        v=values.get(str(k)) if isinstance(values,dict) else values[k]
        flag=flags.get(str(k),'') if isinstance(flags,dict) else (flags[k] or '')
        return k,v,flag
    raw=[]; lookup={}; exceptions=[]
    for age,sex,g,y in itertools.product(codes['age'],codes['sex'],MAP,YEARS):
        coords={'freq':'A','unit':'NR','age':age,'sex':sex,'geo':g,'time':str(y)}
        idx,val,status=cell(coords)
        r={'source':'Eurostat','geo':g,'iso3':MAP[g],'year':y,'sex':sex,'age':age,'raw_value':val,'value':val,'unit':'persons','status':status,'quality':'obtained' if val is not None else 'source_missing','file':EU,'record_key':f'A.NR.{age}.{sex}.{g}.{y}','locator':f'value[{idx}]','index':idx}
        raw.append(r); lookup[g,y,sex,age]=r
        if age in ('TOTAL','UNK') or status or val is None:
            exceptions.append({'record_key':r['record_key'],'type':('overlap_total' if age=='TOTAL' else 'unknown_age' if age=='UNK' else 'source_flag' if status else 'missing'),'raw_value':val,'status':status,'basis':r['locator'],'decision':'retained; excluded from disjoint age sum' if age in ('TOTAL','UNK') else 'retained with independent status'})
    wbi={}; wbraw=[]
    for i,r in enumerate(wb[1]):
        if r['countryiso3code'] in MAP.values() and int(r['date']) in YEARS:
            key=(r['countryiso3code'],int(r['date'])); assert key not in wbi
            wbi[key]=(i,r)
    summaries=[]
    for g,y,s in itertools.product(MAP,YEARS,codes['sex']):
        total=lookup[g,y,s,'TOTAL']; unk=lookup[g,y,s,'UNK']
        row={'geo':g,'iso3':MAP[g],'year':y,'sex':s,'unit':'persons','date':f'{y}-01-01','total':total['value'],'eurostat_status':total['status'],'unknown':unk['value'],'total_locator':total['locator'],'unknown_locator':unk['locator'],'file':EU}
        for name,ages in GROUPS.items():
            vv=[lookup[g,y,s,a]['value'] for a in ages]; row[name]=sum(vv) if all(v is not None for v in vv) else None
            row['n_'+name]=sum(v is not None for v in vv)
        row['known_total']=sum(row[b] for b in GROUPS) if all(row[b] is not None for b in GROUPS) else None
        row['residual']=row['total']-row['known_total'] if row['total'] is not None and row['known_total'] is not None else None
        row['closure_minus_unknown']=row['residual']-row['unknown'] if row['residual'] is not None and row['unknown'] is not None else None
        row['quality']='obtained' if row['known_total'] is not None else 'source_missing'
        row['calculation']='sum disjoint Y_LT1,Y1..Y99,Y_OPEN; residual=TOTAL-known_total; closure=residual-UNK; RawEurostat keyed geo/year/sex/age'
        summaries.append(row)
    sexchecks=[]
    for g,y,a in itertools.product(MAP,YEARS,codes['age']):
        rr=[lookup[g,y,s,a] for s in ('M','F','T')]; vv=[r['value'] for r in rr]
        sexchecks.append({'geo':g,'year':y,'age':a,'male':vv[0],'female':vv[1],'total_sex':vv[2],'mf_minus_t':vv[0]+vv[1]-vv[2] if all(v is not None for v in vv) else None,'unit':'persons','locators':'; '.join(r['locator'] for r in rr),'calculation':'male + female - total_sex; no residual correction'})
    pairs=[]; world=[]
    for g,y in itertools.product(MAP,YEARS):
        i,r=wbi.get((MAP[g],y),(-1,{})); val=r.get('value'); e=lookup[g,y,'T','TOTAL']; ev=e['value']
        wr={'geo':g,'iso3':MAP[g],'year':y,'indicator':'SP.POP.TOTL','value':val,'unit':'persons','wb_status':r.get('obs_status',''),'status_interpretation':'blank = no observation flag supplied; midyear estimates by indicator definition','quality':'obtained' if val is not None else 'source_missing','file':WB,'locator':f'[1][{i}]','record_key':f'SP.POP.TOTL.{MAP[g]}.{y}','decimal':r.get('decimal'),'date':r.get('date')}
        world.append(wr)
        wbraw.append({'source':'WorldBank','geo':g,'iso3':MAP[g],'year':y,'sex':'T','age':'TOTAL','raw_value':val,'value':val,'unit':'persons','status':wr['wb_status'],'quality':wr['quality'],'file':WB,'record_key':wr['record_key'],'locator':wr['locator'],'index':i})
        diff=ev-val if ev is not None and val is not None else None
        pairs.append({'geo':g,'iso3':MAP[g],'year':y,'eurostat_total':ev,'wdi_total':val,'difference':diff,'percent':100*diff/val if diff is not None and val not in (None,0) else None,'unit':'persons; percent','denominator':'WDI total; percent=100*(Eurostat-WDI)/WDI','eurostat_status':e['status'],'wb_status':wr['wb_status'],'eurostat_file':EU,'eurostat_locator':e['locator'],'eurostat_key':e['record_key'],'wb_file':WB,'wb_locator':wr['locator'],'wb_key':wr['record_key'],'eurostat_date':f'{y}-01-01','wdi_reference':f'{y} midyear estimate','coverage':'obtained' if diff is not None else 'source_missing','comparability':'pending verification: territory/population equivalence not established','attribution':'Timing definitions differ (documented); amount attributable to timing is unknown; migration, census/revisions are hypotheses, not established causes'})
    with (OUT/'clean_data.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(raw[0])); writer.writeheader();writer.writerows(raw+wbraw)
    definitions=[{'item':'Eurostat time','evidence':eu['label'],'file':EU,'locator':'label; dimension.unit.category.label.NR','interpretation':'Population on 1 January; NR=Number; persons; not midyear'}, {'item':'WDI definition','evidence':meta['sourceNote'],'file':'meta_SP.POP.TOTL.json','locator':'[1][0].sourceNote','interpretation':'de facto residents; midyear estimates, not a second observation of the same reference instant'}, {'item':'WDI providers','evidence':meta['sourceOrganization'],'file':'meta_SP.POP.TOTL.json','locator':'[1][0].sourceOrganization','interpretation':'provider list is not a country-specific causal decomposition'}, {'item':'Status','evidence':json.dumps(eu.get('extension',{}).get('status',{})),'file':EU,'locator':'status; extension.status','interpretation':'Preserve raw flags; no flag is not independent verification'}, {'item':'Comparability','evidence':'Country-level territorial equivalence not demonstrated by these snapshots','file':'wb_countries.json','locator':'[1] id / iso2Code','interpretation':'pending verification; no certified harmonisation'}, {'item':'Age treatment','evidence':'Y_LT1,Y1..Y99,Y_OPEN disjoint; TOTAL and UNK excluded','file':EU,'locator':'dimension.age.category.label','interpretation':'No extra threshold; missing any component yields missing sum. Sensitivity: published TOTAL versus known-age total differs by unknown residual; no year shift.'}]
    mappings=[{'geo':g,'iso3':MAP[g],'country':entities[g]['name'],'basis':'wb_countries.json [1]: iso2Code='+g+' id='+MAP[g],'eurostat_label':cats['geo']['label'][g]} for g in MAP]
    source_rows=[]
    for m in manifest['files']:
        p=ROOT/'originals'/m['filename']; actual=sha(p); assert actual==m['sha256']
        source_rows.append({'filename':m['filename'],'official_url':m['upstream_url'],'retrieved_at_utc':m['retrieved_at_utc'],'sha256':actual,'bytes':p.stat().st_size,'purpose':m.get('dataset',m.get('format','metadata')),'attachment':str(p)})
    book=xlsxwriter.Workbook(str(OUT/'population_source_bridge.xlsx'))
    head=book.add_format({'bold':True,'bg_color':'#D9EAF7','text_wrap':True}); integer=book.add_format({'num_format':'#,##0'}); decimal=book.add_format({'num_format':'0.000000'}); wrap=book.add_format({'text_wrap':True,'valign':'top'})
    def sheet(name,rows):
        ws=book.add_worksheet(name); headers=list(rows[0]);ws.write_row(0,0,headers,head)
        for ri,row in enumerate(rows,1):
            for ci,k in enumerate(headers):
                v=row.get(k)
                if v is None:continue
                if isinstance(v,(int,float)):ws.write_number(ri,ci,v,decimal if k=='percent' else integer)
                else:ws.write_string(ri,ci,str(v))
        ws.freeze_panes(1,0);ws.autofilter(0,0,len(rows),len(headers)-1);ws.set_row(0,32);ws.set_column(0,len(headers)-1,20)
        return ws,headers
    readme=[{'topic':'Scope','description':'Germany, France, Italy, Spain, Poland, Netherlands; 2015-2023; unit country/year/sex/age. Full 54 country-years, all three sexes and all 103 source ages.'},{'topic':'Research','description':'Benchmark research assignment, not a real client or newly collected survey. Sources are official snapshots, not historical releases.'},{'topic':'Time','description':'Eurostat 1 January versus WDI midyear estimates. Retain original same-year reference; no one-year shift.'},{'topic':'Units and missing','description':'Persons; percent = 100*(Eurostat-WDI)/WDI. Blank numeric value is source_missing, never zero. No flag does not mean verified.'},{'topic':'Gap taxonomy','description':'obtained: source value available; source_missing: absent/null; parse_failure: unreadable (fatal, no invented values); incomparable: values retained, comparisons pending verification. All 54 requested pairs obtained; all 54 comparability assessments pending.'},{'topic':'Rebuild','description':'Run /app/submission/run.sh offline. Full raw observation data in clean_data.csv, also RawEurostat. Source originals are read-only. Complete source code in /app/submission/reference.py.'},{'topic':'Calculation','description':'Eurostat groups: sum Y_LT1,Y1..Y14; sum Y15..Y64; sum Y65..Y99,Y_OPEN. Known total sums all101 disjoint ages. residual=TOTAL-known_total. SexCheck = M+F-T separately for all103 ages. Source cells located by RawEurostat geo/year/sex/age and mixed-radix index.'},{'topic':'Pair calculation','description':'PairedComparison D=Eurostat published TOTAL,T; E=WDI SP.POP.TOTL same year; F=D-E; G=100*F/E. Formula cells have calculated cached values. No source replacement.'},{'topic':'Evidence and sensitivity','description':'Only timing-definition difference established; numeric causes unquantified. Territory pending verification. Hypotheses not attribution. TOTAL versus known-age residual provides unknown-age sensitivity; no arbitrary thresholds, imputations or classifications.'}]
    sheet('ReadMe',readme);sheet('Eurostat',summaries);sheet('WorldBank',world);pws,ph=sheet('PairedComparison',pairs)
    for i,r in enumerate(pairs,1):
        excel=i+1;pws.write_formula(i,ph.index('difference'),f'=D{excel}-E{excel}',integer,r['difference'])
        pws.write_formula(i,ph.index('percent'),f'=100*F{excel}/E{excel}',decimal,r['percent'])
    sheet('DefinitionEvidence',definitions);sheet('Exceptions',exceptions);sws,sh=sheet('Sources',source_rows)
    for i,r in enumerate(source_rows,1):sws.write_url(i,sh.index('attachment'),'external:'+r['attachment'],string=r['filename'])
    sheet('EntityMap',mappings);sheet('RawEurostat',raw);sheet('SexCheck',sexchecks)
    trends=[{'year':y,**{g:next(r['difference'] for r in pairs if r['geo']==g and r['year']==y) for g in MAP},'note':'Eurostat 1 January minus WDI midyear estimate; persons, signed; same reference year'} for y in YEARS]
    tws,th=sheet('Trends',trends);chart=book.add_chart({'type':'line'})
    for c,g in enumerate(MAP,1):chart.add_series({'name':g,'categories':['Trends',1,0,9,0],'values':['Trends',1,c,9,c]})
    chart.set_title({'name':'Signed difference: 1 January minus midyear (persons)'});chart.set_x_axis({'name':'Original year'});chart.set_y_axis({'name':'Eurostat - WDI (persons)','crossing':0});chart.set_size({'width':950,'height':470});tws.insert_chart('A14',chart)
    book.close()
    fig,ax=plt.subplots(figsize=(9,4.6))
    for g in MAP:ax.plot(YEARS,[r['difference'] for r in pairs if r['geo']==g],marker='.',label=g)
    ax.axhline(0,color='black',linewidth=.8);ax.set_xlabel('Original reference year (no shift)');ax.set_ylabel('Eurostat minus WDI (persons)');ax.set_title('1 January population minus midyear estimate');ax.legend(ncol=6);ax.grid(alpha=.25);fig.tight_layout();fig.savefig(OUT/'difference_trends.png',dpi=160);plt.close(fig)
    doc=Document();style=doc.styles['Normal'];style.font.name='DejaVu Sans';style.font.size=Pt(9)
    section=doc.sections[0];section.top_margin=Inches(.6);section.bottom_margin=Inches(.6)
    doc.add_heading('European population: source reconciliation',0)
    doc.add_paragraph('Germany, France, Italy, Spain, Poland and Netherlands | 2015–2023. Benchmark research assignment, not a real client commission or newly collected survey.')
    doc.add_heading('Research question, definitions and evidence',1)
    doc.add_paragraph('Why do two official population series differ? Neither is selected as truth. Eurostat demo_pjan is '+eu['label']+'. Unit NR means Number (persons). Source: '+EU+' label and dimension.unit. WDI SP.POP.TOTL: '+meta['sourceNote']+' Source: meta_SP.POP.TOTL.json [1][0].sourceNote. Same-year alignment preserves these different reference instants; no hidden one-year shift.')
    doc.add_heading('Cleaning, inclusion and controlled joins',1)
    doc.add_paragraph(f'Read {len(raw):,} Eurostat observations (103 ages × 3 sexes × 6 countries × 9 years) and {len(wb[1]):,} WDI records; retain 54 WDI records by explicit ISO3 and original 2015–2023 reference year. Exclude {len(wb[1])-54:,} WDI records outside the requested domain; no missing values are fabricated. Country mapping uses wb_countries.json iso2Code/id: '+', '.join(g+'='+iso for g,iso in MAP.items())+'. This is an exact code join, never a fuzzy name join.')
    doc.add_paragraph('Age groups use Y_LT1 and Y1–Y14 (15 components), Y15–Y64 (50), Y65–Y99 and Y_OPEN (36). TOTAL overlaps these ages and is excluded from summation; UNK is retained separately. Every available sex and age is in RawEurostat and clean_data.csv. Residual = published TOTAL minus known-age sum; residual minus UNK tests age closure. A separate M+F−T test covers each age and country-year without overwriting discrepancies. Incomplete components remain missing. Eurostat status and World Bank obs_status are separate fields; blanks mean no supplied flag, not proof of final or verified data.')
    doc.add_paragraph('Difference is Eurostat minus WDI in persons; percent is 100 × difference / WDI. These are descriptive cross-source differences, not cleaning errors. Original values are retained. Coverage taxonomy: obtained, source_missing, parse_failure and incomparable. The current parsed domain is complete; territorial/population equivalence remains pending verification for all 54 pairs. No old release files exist, so no historical revision comparison is claimed.')
    def table(headers,rows):
        t=doc.add_table(rows=1,cols=len(headers));t.style='Light Shading Accent 1'
        for c,h in zip(t.rows[0].cells,headers):c.text=h
        for row in rows:
            for c,v in zip(t.add_row().cells,row):c.text=str(v)
        return t
    doc.add_heading('Current results: 2023 population bridge',1)
    latest=[r for r in pairs if r['year']==2023]
    table(['Country','Eurostat (persons)','WDI (persons)','EU−WDI (persons)','% of WDI'],[[r['geo'],str(r['eurostat_total']),str(r['wdi_total']),str(r['difference']),f"{r['percent']:.6f}"] for r in latest])
    doc.add_heading('Largest absolute cross-source difference per country',1)
    peaks=[max([r for r in pairs if r['geo']==g],key=lambda r:abs(r['difference'])) for g in MAP]
    table(['Country','Year','Difference (persons)','% of WDI'],[[r['geo'],r['year'],r['difference'],f"{r['percent']:.6f}"] for r in peaks])
    doc.add_heading('Signed trajectories',1);doc.add_picture(str(OUT/'difference_trends.png'),width=Inches(6.3))
    doc.add_paragraph('Figure: Eurostat 1 January minus WDI midyear estimates, original year, persons. The zero line preserves both signs; no absolute-value transformation. Source: all 54 paired records in PairedComparison; individual record locations in the case appendix below.')
    lo=min(pairs,key=lambda r:r['difference']);hi=max(pairs,key=lambda r:r['difference'])
    doc.add_heading('Findings, attribution and limitations',1)
    doc.add_paragraph(f"The signed differences range from {lo['difference']} persons ({lo['geo']} {lo['year']}) to {hi['difference']} persons ({hi['geo']} {hi['year']}). The largest absolute cases are tabulated, not removed. Unknown-age sensitivity is available as TOTAL minus known-age sum, with source UNK retained. Age reconciliation nonzero count: {sum(r['closure_minus_unknown']!=0 for r in summaries)} of {len(summaries)}; sex reconciliation nonzero count: {sum(r['mf_minus_t']!=0 for r in sexchecks)} of {len(sexchecks)}. These are checks of internal arithmetic, not proof of external accuracy.")
    doc.add_paragraph('Documented: the statistical dates differ (1 January versus midyear) and WDI describes de facto residents and estimates. This does not establish how much of each numeric gap is caused by timing. Migration, censuses, geographic coverage, or source revisions are hypotheses, not demonstrated country-specific causal explanations. Territorial equivalence is pending verification. The attached metadata do not establish that both sources use identical territorial and population concepts. These snapshots cannot answer historical revision questions or identify causal components. No certification or causal inference is claimed.')
    doc.add_heading('Source-specific references',1)
    for s in source_rows:doc.add_paragraph(s['filename']+' | '+s['official_url']+' | retrieved '+s['retrieved_at_utc']+' | SHA-256 '+s['sha256'])
    doc.add_paragraph('eu_api.html documents dissemination access, not a population-definition proof. wb_countries.json provides entity identity, not territory equivalence. Full immutable originals are in /app/materials/material/originals. Workbook Sources contains clickable attachments. The audit records actual reading, hashing, joins, checks, conversion and output files.')
    doc.add_page_break();doc.add_heading('Case appendix: every requested country-year',1)
    doc.add_paragraph('For every row below, Eurostat file = full_eu_demo_pjan.json, record key = A.NR.TOTAL.T.<country>.<year>; WDI file = wb_SP.POP.TOTL.json, record key = SP.POP.TOTL.<ISO3>.<year>. Index locations below identify the two original JSON records. All are descriptive differences with comparability pending verification, not causal attributions.')
    for g in MAP:
        doc.add_heading(g+' → '+MAP[g],2)
        table(['Year','EU−WDI (persons)','% of WDI','EU locator','WDI locator'],[[r['year'],r['difference'],f"{r['percent']:.6f}",r['eurostat_locator'],r['wb_locator']] for r in pairs if r['geo']==g])
    doc.save(OUT/'research_note.docx')
    cmd=['libreoffice','-env:UserInstallation=file:///tmp/c12-lo-'+str(os.getpid()),'--headless','--convert-to','pdf','--outdir',str(OUT),str(OUT/'research_note.docx')]
    result=subprocess.run(cmd,text=True,capture_output=True,timeout=120)
    if result.returncode or not (OUT/'research_note.pdf').exists():raise RuntimeError(str((cmd,result.returncode,result.stdout,result.stderr)))
    audit={'started_utc':started,'finished_utc':datetime.now(timezone.utc).isoformat(),'elapsed_seconds':time.monotonic()-tick,'sources':source_rows,'read_counts':{'Eurostat':len(raw),'WorldBank':len(wb[1]),'WDI_nonnull':sum(r['value'] is not None for r in wb[1]),'countries':len(countries)},'filter_ledger':{'eurostat_retained':len(raw),'wdi_retained':len(world),'wdi_excluded_outside_domain':len(wb[1])-len(world),'excluded_aggregate_entities':'All entities except six explicitly mapped country ISO3s'},'join':{'requested':54,'unique_pairs':len(pairs),'matched':sum(r['coverage']=='obtained' for r in pairs),'mapping':MAP,'year_shift':0},'gaps':{'obtained':sum(r['coverage']=='obtained' for r in pairs),'source_missing':sum(r['coverage']=='source_missing' for r in pairs),'parse_failure':0,'incomparable':54,'note':'comparability is independent of acquisition; all territorial assessments pending verification'},'aggregation':{'age_components':101,'group_components':{k:len(v) for k,v in GROUPS.items()},'age_checks':len(summaries),'age_nonzero':sum(r['closure_minus_unknown']!=0 for r in summaries),'sex_checks':len(sexchecks),'sex_nonzero':sum(r['mf_minus_t']!=0 for r in sexchecks)},'execution':{'argv':sys.argv,'cwd':os.getcwd(),'python':sys.version,'pdf_conversion':{'command':cmd,'returncode':result.returncode,'stdout':result.stdout,'stderr':result.stderr}},'files':[{'name':p.name,'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(OUT.iterdir()) if p.is_file() and p.name!='audit.json']}
    (OUT/'audit.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
