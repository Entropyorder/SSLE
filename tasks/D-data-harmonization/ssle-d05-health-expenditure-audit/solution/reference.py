#!/usr/bin/python3
"""Rebuild the C06 current-health-expenditure audit from public snapshots."""
import csv, hashlib, json, math, os, subprocess, tempfile, time
from pathlib import Path
from datetime import datetime, timezone
import xlsxwriter
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Inches, Pt

COUNTRIES = ['BGD','BRA','COL','EGY','ETH','IND','IDN','KEN','MEX','NPL','NGA','PAK','PER','PHL','ZAF','VNM']
CODES = ['SH.XPD.CHEX.GD.ZS','SH.XPD.OOPC.CH.ZS','SH.XPD.CHEX.PC.CD','NY.GDP.MKTP.CD','SP.POP.TOTL']
UNITS = ['% of GDP','% of current health expenditure','current USD/person','current USD','persons']
BASE = Path('/app/materials/material')
OUT = Path('/app/out')

def multiply(a,b,scale=1):
    return None if a is None or b is None else a*b/scale

def main():
    started=datetime.now(timezone.utc).isoformat(); tick=time.monotonic()
    OUT.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((BASE/'source_manifest.json').read_text())
    request=json.loads((BASE/'request.json').read_text())
    countries={c['id']:c for c in json.loads((BASE/'originals/wb_countries.json').read_text())[1]}
    assert all(c in countries and countries[c]['region']['id']!='NA' for c in COUNTRIES)
    sources=[]
    for f in manifest['files']:
        p=BASE/'originals'/f['filename']; h=hashlib.sha256(p.read_bytes()).hexdigest()
        assert h==f['sha256'],p
        sources.append(dict(f,actual_sha256=h))
    meta={code:json.loads((BASE/'originals'/('meta_'+code+'.json')).read_text())[1][0] for code in CODES}
    maps={}; counts={}; duplicates={}
    for code in CODES:
        rows=json.loads((BASE/'originals'/('wb_'+code+'.json')).read_text())[1]
        m={}; dup=0
        for i,r in enumerate(rows):
            assert r['indicator']['id']==code
            if r['countryiso3code'] not in COUNTRIES or not 2000<=int(r['date'])<=2023:
                continue
            key=(r['countryiso3code'],int(r['date']))
            if key in m: dup+=1
            m[key]=(r,i)
        assert dup==0,code
        maps[code]=m; duplicates[code]=dup
        selected=[r for r in rows if r['countryiso3code'] in COUNTRIES and 2000<=int(r['date'])<=2023]
        counts[code]={'read':len(rows),'included':len(selected),'excluded':len(rows)-len(selected),'non_null':sum(r['value'] is not None for r in selected)}
    panel=[]; wide=[]
    for country in COUNTRIES:
        for year in range(2000,2024):
            vals=[]; states=[]
            for code,unit in zip(CODES,UNITS):
                hit=maps[code].get((country,year)); r,idx=hit if hit else ({},None)
                raw=r.get('value'); value=raw
                status='acquired' if raw is not None else ('source_missing' if hit else 'record_absent')
                if raw is not None and (isinstance(raw,bool) or not isinstance(raw,(int,float)) or not math.isfinite(raw)):
                    value=None; status='parse_failure'
                if value is not None and (value<0 or (code==CODES[1] and value>100)):
                    value=None; status='incomparable_out_of_range'
                locator='wb_'+code+'.json'+('#/1/'+str(idx) if idx is not None else '#absent')
                panel.append({'iso3':country,'country':countries[country]['name'],'iso2':countries[country]['iso2Code'],'year':year,'indicator':code,'raw_value':raw,'value':value,'unit':unit,'status':status,'record_present':hit is not None,'source':locator,'raw_country_id':r.get('country',{}).get('id',''),'raw_date':r.get('date',''),'obs_status':r.get('obs_status',''),'decimal':r.get('decimal'),'footnote':r.get('footnote','')})
                vals.append(value); states.append(status)
            g,o,p,d,n=vals
            oop=multiply(p,o,100); a=multiply(d,g,100); b=multiply(p,n)
            residual=None if a is None or b is None else b-a
            wide.append({'iso3':country,'country':countries[country]['name'],'year':year,'che_gdp_pct':g,'oop_che_pct':o,'che_pc_usd':p,'gdp_usd':d,'population':n,'derived_oop_pc_usd':oop,'che_gdp_path_usd':a,'che_population_path_usd':b,'residual_usd':residual,'valid_n':sum(v is not None for v in vals),'gap':'; '.join(c+':'+s for c,s in zip(CODES,states) if s!='acquired') or 'none'})
    assert len(panel)==1920 and len(wide)==384
    with (OUT/'clean_data.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(panel[0]));w.writeheader();w.writerows(panel)
    profiles=[]
    for c in COUNTRIES:
        rs=[r for r in wide if r['iso3']==c]
        complete=[r for r in rs if r['derived_oop_pc_usd'] is not None]
        latest=max(complete,key=lambda r:r['year']) if complete else rs[-1]
        profiles.append(dict(latest,valid_years=len(complete),first_valid=min((r['year'] for r in complete),default=None),last_valid=max((r['year'] for r in complete),default=None)))
    # Explicit semantic and reproducibility notes are part of the usable workbook.
    notes=[
      ('Scope','16 named countries, 2000–2023 inclusive; country-year analysis unit; 384 requested keys and 1920 indicator slots.'),
      ('Identity','Country metadata id/iso2Code and region exclude aggregates; all five indicators joined one-to-one by ISO3/year. No per-capita sums or pooled estimates.'),
      ('CHE definition',meta[CODES[0]]['sourceNote']),
      ('Denominators','CHE/GDP: GDP; OOP/CHE: current health expenditure; CHE/person: population. These ratios cannot be added.'),
      ('Original vs derived','Five WB official estimates retained; derived OOP/person is NOT an official original indicator: CHE/person * OOP/CHE / 100.'),
      ('Current dollars','Current USD are nominal, not inflation adjusted or PPP. Cross-year nominal amount growth is not service-volume growth.'),
      ('Interpretation','High aggregate OOP share does not establish household catastrophic health expenditure incidence, distribution or causality.'),
      ('Validation','OOP share eligible on [0,100]; CHE/GDP nonnegative with no 100 cap (different denominator). Negative amounts/population and nonfinite values excluded, raw values retained. No arbitrary outlier clipping.'),
      ('Missingness','acquired = valid; source_missing = present null; record_absent = no source row; parse_failure = malformed/nonfinite; incomparable_out_of_range = invalid units/range. Source acquisition succeeded for all 11 files. Missing necessary inputs propagate independently.'),
      ('Formula map','DerivedSpending D=Denominators F*E/100; E=G*D/100; F=F*H; G=F-E (all references to same country-year row in Denominators). Panel values feed Denominators D:H in indicator order. Cached values supplied.'),
      ('Choices/sensitivity','CountryProfiles uses each country latest available OOP/person year, explicitly labeled. Comparing levels at common 2023 (where available) avoids latest-year mismatch; no invented eligibility thresholds. Full years retained in DerivedSpending and gaps in Coverage.'),
      ('Sources/version','Fixed 2026-11-17 fetched snapshots; source metadata GHED updated December 12, 2025. No previous release exists here: no historical revision comparison claimed. Official estimates are not a newly collected survey or first-hand measurement.'),
      ('How to reproduce','/app/submission/run.sh from any directory; original inputs remain read-only. Uses Python, XlsxWriter, Matplotlib, python-docx and LibreOffice. PDF exported from this run DOCX.'),
      ('Limitations','CHE excludes capital expenditure. No household catastrophic-incidence microdata, causal design, real-price volumes or historical release vintages supplied. Differences between GDP and population reconstruction are retained, not balanced.')]
    wb=xlsxwriter.Workbook(OUT/'health_financing.xlsx')
    head=wb.add_format({'bold':True,'bg_color':'#DDEBF7','text_wrap':True})
    num=wb.add_format({'num_format':'0.000000'}); wrap=wb.add_format({'text_wrap':True,'valign':'top'})
    def sheet(name,headers,rows):
        ws=wb.add_worksheet(name);ws.write_row(0,0,headers,head)
        for i,row in enumerate(rows,1):
            for j,v in enumerate(row):
                if v is not None: ws.write(i,j,v,num if isinstance(v,float) else None)
        ws.freeze_panes(1,0);ws.autofilter(0,0,max(len(rows),1),len(headers)-1);ws.set_column(0,len(headers)-1,19);ws.set_row(0,32)
        return ws
    rm=sheet('ReadMe',['Topic','Explanation'],notes);rm.set_column(0,0,26);rm.set_column(1,1,115,wrap)
    for i in range(1,len(notes)+1):rm.set_row(i,58)
    sheet('Panel',list(panel[0]),[list(r.values()) for r in panel])
    dn=sheet('Denominators',['iso3','country','year','che_gdp_pct','oop_che_pct','che_pc_usd','gdp_usd','population','valid_n','gap','units'],[[r[k] for k in ['iso3','country','year','che_gdp_pct','oop_che_pct','che_pc_usd','gdp_usd','population','valid_n','gap']]+['% GDP; % CHE; current USD/person; current USD; persons'] for r in wide])
    dr=sheet('DerivedSpending',['iso3','country','year','derived_oop_pc_usd','che_gdp_path_usd','che_population_path_usd','residual_usd','valid_n','gap'],[[r[k] for k in ['iso3','country','year','derived_oop_pc_usd','che_gdp_path_usd','che_population_path_usd','residual_usd','valid_n','gap']] for r in wide])
    dr.write_row(0,9,['oop_eligible','gdp_path_eligible','population_path_eligible','residual_eligible','units','source_basis'],head)
    for i,r in enumerate(wide,1):
        dr.write_row(i,9,[r['derived_oop_pc_usd'] is not None,r['che_gdp_path_usd'] is not None,r['che_population_path_usd'] is not None,r['residual_usd'] is not None,'D: current USD/person (derived); E:G: current USD',f'Denominators!D{i+1}:H{i+1}; original locators: Panel'])
    dr.autofilter(0,0,len(wide),14)
    for i,r in enumerate(wide,1):
        x=i+1
        specs=[(3,'derived_oop_pc_usd',f'Denominators!F{x}*Denominators!E{x}/100'),(4,'che_gdp_path_usd',f'Denominators!G{x}*Denominators!D{x}/100'),(5,'che_population_path_usd',f'Denominators!F{x}*Denominators!H{x}'),(6,'residual_usd',f'F{x}-E{x}')]
        for j,key,formula in specs:
            if r[key] is not None:dr.write_formula(i,j,'='+formula,num,r[key])
    ph=['iso3','country','year','oop_che_pct','che_pc_usd','derived_oop_pc_usd','valid_years','first_valid','last_valid','scope']
    cp=sheet('CountryProfiles',ph,[[r.get(k) if k!='scope' else 'latest available; not catastrophic incidence' for k in ph] for r in profiles])
    cp.write_row(0,10,['units','source_basis'],head)
    for i,r in enumerate(profiles,1):
        row=2+COUNTRIES.index(r['iso3'])*24+r['year']-2000
        cp.write_row(i,10,['D: % CHE; E:F: current USD/person; G: count of eligible years',f'DerivedSpending!D{row}; Denominators!D{row}:H{row}; Panel original locators'])
    cp.autofilter(0,0,len(profiles),11)
    coverage=[]
    for r in panel:coverage.append([r['iso3'],r['year'],r['indicator'],r['record_present'],r['value'] is not None,r['status'],r['source']])
    sheet('Coverage',['iso3','year','indicator','record_present','valid','status','source'],coverage)
    elig=sheet('CalculationCoverage',['iso3','year','oop_valid','gdp_path_valid','population_path_valid','residual_valid','valid_input_n','missing_inputs'],[[r['iso3'],r['year'],r['derived_oop_pc_usd'] is not None,r['che_gdp_path_usd'] is not None,r['che_population_path_usd'] is not None,r['residual_usd'] is not None,r['valid_n'],r['gap']] for r in wide])
    indicator_coverage=[]
    for country in COUNTRIES:
        for code in CODES:
            records=[r for r in panel if r['iso3']==country and r['indicator']==code]
            years=[r['year'] for r in records if r['value'] is not None]
            indicator_coverage.append([country,code,len(records),len(years),min(years) if years else None,max(years) if years else None,','.join(str(r['year']) for r in records if r['value'] is None)])
    sheet('IndicatorCoverage',['iso3','indicator','requested_n','valid_n','first_valid_year','last_valid_year','missing_years'],indicator_coverage)
    ss=sheet('Sources',['filename','official_url','retrieved_at_utc','sha256','use','attachment'],[[f['filename'],f['upstream_url'],f['retrieved_at_utc'],f['actual_sha256'],'identity/definition' if 'meta_' in f['filename'] or f['filename']=='wb_countries.json' else 'original observations',''] for f in sources])
    for i,f in enumerate(sources,1):ss.write_url(i,5,'external:/app/materials/material/originals/'+f['filename'],string=f['filename'])
    for col,title,unit,place in [(3,'OOP share, latest available year','% of current health expenditure','M2'),(5,'Derived OOP per person, latest available year','current USD/person (derived)','M20')]:
        chart=wb.add_chart({'type':'column'});chart.add_series({'name':title,'categories':['CountryProfiles',1,0,16,0],'values':['CountryProfiles',1,col,16,col]});chart.set_title({'name':title});chart.set_x_axis({'name':'Country (year in column C)'});chart.set_y_axis({'name':unit});chart.set_legend({'none':True});cp.insert_chart(place,chart)
    wb.close()
    # Two actual result tables and two charts with explicit workbook cell provenance.
    doc=Document();sec=doc.sections[0];sec.header.paragraphs[0].text='C06 | Current health expenditure audit | fixed snapshot'
    style=doc.styles['Normal'];style.font.name='DejaVu Sans';style.font.size=Pt(10)
    doc.add_heading('Health financing: three different denominators',0)
    doc.add_paragraph('Research question: how do current health spending relative to GDP, household out-of-pocket share of CHE, and current-dollar expenditure per person differ across the 16 requested countries in 2000–2023? This is a benchmark research work order, not a real client commission.')
    doc.add_heading('Definitions, scope and controlled processing',1)
    for topic,text in notes[:9]:doc.add_paragraph(topic+': '+text)
    doc.add_paragraph('Source: WHO GHED via World Bank WDI. Metadata are read from all five meta files. Workbook Sources rows 2–12 gives URLs, SHA-256 and acquisition times for the 11 unchanged originals. The source indicators are official estimates, not new survey responses. Country metadata establishes identity; complete request-domain joins preserve missing cells.')
    doc.add_paragraph('Audit: '+json.dumps(counts,sort_keys=True)+'. Every indicator has zero duplicate keys. Included plus excluded equals read; 1920 slots = 16*24*5; 384 joined keys = 16*24. Panel and clean_data.csv retain original status, raw keys and JSON-array row locators.')
    doc.add_page_break();doc.add_heading('Table 1. Latest available country levels',1)
    doc.add_paragraph('Latest year is selected independently for each country, not a global time restriction. Workbook CountryProfiles!A2:J17; OOP is % of CHE, CHE/person and derived OOP/person are current USD/person. Derived OOP/person = CHE/person * OOP share / 100, not an official original indicator.')
    def fmt(v):return 'NA' if v is None else f'{v:,.2f}'
    t=doc.add_table(rows=1,cols=5);t.style='Light Shading Accent 1'
    for cell,txt in zip(t.rows[0].cells,['ISO3','Year','OOP (% CHE)','CHE USD/person','Derived OOP USD/person']):cell.text=txt
    for r in profiles:
        for cell,txt in zip(t.add_row().cells,[r['iso3'],str(r['year']),fmt(r['oop_che_pct']),fmt(r['che_pc_usd']),fmt(r['derived_oop_pc_usd'])]):cell.text=txt
    doc.add_paragraph('Findings: '+ '; '.join(f"{r['iso3']} ({r['year']}): OOP share {fmt(r['oop_che_pct'])}% and derived OOP/person {fmt(r['derived_oop_pc_usd'])} current USD [CountryProfiles!D{i}:F{i}]" for i,r in enumerate(profiles,2))+'. High OOP share is not household catastrophic expenditure incidence; no such incidence or causal claim can be inferred here.')
    doc.add_page_break();doc.add_heading('Table 2. Reconstruction and gaps, final requested year',1)
    doc.add_paragraph('Country-year endpoints are retained even when unavailable. Units are current USD for all totals and signed residual. Residual = CHE/person * population minus GDP * CHE/GDP / 100, not forced to balance. Workbook DerivedSpending!D:Y is not a new source: the exact row references below identify results.')
    t=doc.add_table(rows=1,cols=5);t.style='Light Shading Accent 1'
    for cell,txt in zip(t.rows[0].cells,['ISO3 / 2023','GDP path USD','Population path USD','Residual USD','Workbook row']):cell.text=txt
    for i,r in enumerate(wide,2):
        if r['year']==2023:
            for cell,txt in zip(t.add_row().cells,[r['iso3'],fmt(r['che_gdp_path_usd']),fmt(r['che_population_path_usd']),fmt(r['residual_usd']),'DerivedSpending!E'+str(i)+':G'+str(i)]):cell.text=txt
    doc.add_paragraph('No imputation: absent required inputs leave derived values blank. Coverage records source presence and validity separately. No data-acquisition failures occurred; source-null, parse-failure and incomparable categories remain distinguishable from retrieval success. Countries with no eligible final-year values are not silently omitted.')
    doc.add_page_break();doc.add_heading('Two views, different axis units',1)
    for key,title,unit,file in [('oop_che_pct','Out-of-pocket share','% of current health expenditure','share.png'),('derived_oop_pc_usd','Derived out-of-pocket per person','Current USD/person (derived)','amount.png')]:
        fig,ax=plt.subplots(figsize=(9,3.3));ax.bar([r['iso3'] for r in profiles],[r[key] if r[key] is not None else float('nan') for r in profiles]);ax.set_ylabel(unit);ax.set_xlabel('Country; latest eligible year listed in Table 1');ax.set_title(title);ax.tick_params(axis='x',rotation=45);fig.tight_layout();fig.savefig(OUT/file,dpi=130);plt.close(fig);doc.add_picture(str(OUT/file),width=Inches(6.2));doc.add_paragraph(title+'; source: CountryProfiles!'+('D2:D17' if key=='oop_che_pct' else 'F2:F17')+'. Missing values are not zero.')
    doc.add_page_break();doc.add_heading('Sensitivity, limitations and reproducibility',1)
    for topic,text in notes[9:]:doc.add_paragraph(topic+': '+text)
    common=[r for r in wide if r['year']==2023 and r['derived_oop_pc_usd'] is not None]
    doc.add_paragraph(f'Sensitivity to latest-year choice: {len(common)}/16 countries have a valid derived OOP/person in common year 2023. If 2023 is incomplete, Table 1 is descriptive of latest eligible years, not a synchronous ranking. Coverage and full Panel permit other explicitly labeled years; no population-weighted per-capita sum is used.')
    doc.add_heading('Sources and workbook traceability',1)
    for f in sources:doc.add_paragraph(f["filename"]+' | '+f['upstream_url']+' | fetched '+f['retrieved_at_utc']+' | SHA-256 '+f['actual_sha256'])
    doc.save(OUT/'research_note.docx')
    with tempfile.TemporaryDirectory(prefix='c06-lo-') as profile:
        cmd=['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf','--outdir',str(OUT),str(OUT/'research_note.docx')]
        result=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=120)
        if result.returncode or not (OUT/'research_note.pdf').exists():raise RuntimeError(str(cmd)+' exit '+str(result.returncode)+' '+result.stdout[-2000:]+result.stderr[-2000:])
    audit={'started_at_utc':started,'finished_at_utc':datetime.now(timezone.utc).isoformat(),'elapsed_sec':time.monotonic()-tick,'command':'/app/submission/run.sh','source_hashes':{f['filename']:f['actual_sha256'] for f in sources},'counts':counts,'duplicates':duplicates,'panel_rows':len(panel),'joined_rows':len(wide),'request_country_count':16,'request_year_count':24,'join':'one-to-one indicator keys, left joined to complete country/year domain','residual_definition':'CHE_pc * population - GDP * CHE_GDP_percent / 100','missing_derived_oop':sum(r['derived_oop_pc_usd'] is None for r in wide),'source_acquisition_failures':0,'parse_failures':sum(r['status']=='parse_failure' for r in panel),'incomparable':sum(r['status']=='incomparable_out_of_range' for r in panel),'pdf_export':{'command':cmd,'exit_code':result.returncode,'stdout':result.stdout,'stderr':result.stderr},'files':{p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in OUT.iterdir() if p.is_file() and p.name!='audit.json'}}
    (OUT/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
