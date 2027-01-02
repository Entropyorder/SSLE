#!/usr/bin/python3
"""Rebuild C08 country-year analysis from supplied World Bank snapshots."""
import csv, hashlib, json, math, os, subprocess, time
from pathlib import Path
from datetime import datetime, timezone
import xlsxwriter
from docx import Document
from docx.shared import Inches, Pt

ROOT = Path('/app/materials/material')
OUT = Path('/app/out')
CODES = ['BGD','BRA','COL','EGY','ETH','IND','IDN','KEN','MEX','NPL','NGA','PAK','PER','PHL','ZAF','VNM']
INDICATORS = ['SP.POP.TOTL','SP.URB.TOTL.IN.ZS','SP.POP.0014.TO.ZS','SP.POP.65UP.TO.ZS']
METRICS = ['urban_pct','young_pct','old_pct','working_pct']
LABELS = ['Urban','Ages 0-14','Ages 65+','Ages 15-64 (residual)']

def read(path):
    return json.loads(path.read_text())

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def valid(x, percent=False):
    return type(x) in (int,float) and math.isfinite(x) and (0 <= x <= 100 if percent else x > 0)

def build():
    started = datetime.now(timezone.utc).isoformat(); clock = time.monotonic()
    OUT.mkdir(parents=True, exist_ok=True)
    request = read(ROOT/'request.json')
    assert request['id'] == 'C08'
    manifest = read(ROOT/'source_manifest.json')['files']
    countries = {r['id']:r for r in read(ROOT/'originals/wb_countries.json')[1]}
    for code in CODES:
        assert code in countries and countries[code]['region']['id'] != 'NA', code
    metadata = {i:read(ROOT/('originals/meta_'+i+'.json'))[1][0] for i in INDICATORS}
    indexes = {}; ledger = {}; hashes = {}
    for entry in manifest:
        f = ROOT/'originals'/entry['filename']; h = digest(f)
        hashes[f.name] = {'sha256':h,'manifest_sha256':entry['sha256'],'unchanged':h==entry['sha256']}
    for indicator in INDICATORS:
        filename = 'wb_'+indicator+'.json'; data = read(ROOT/'originals'/filename)
        ix = {}; selected = 0; outside = 0
        for k,r in enumerate(data[1]):
            assert r['indicator']['id'] == indicator
            key = (r['countryiso3code'],int(r['date']))
            if key[0] in CODES and 2000 <= key[1] <= 2023:
                assert key not in ix, ('Duplicate country-year',key)
                ix[key]=(r,k); selected += 1
            else: outside += 1
        indexes[indicator] = ix
        ledger[indicator] = {'read':len(data[1]),'non_null':sum(r['value'] is not None for r in data[1]),'included':selected,'excluded_outside_scope_or_aggregate':outside,'unique_selected_keys':len(ix),'lastupdated':data[0].get('lastupdated')}
    panel = []; derived = []; panelpos={}; status_counts={s:0 for s in ['acquired','source_missing','parse_failure','incomparable']}
    for c in CODES:
        for year in range(2000,2024):
            values=[]; positions=[]
            for j,indicator in enumerate(INDICATORS):
                located=indexes[indicator].get((c,year)); r,k=located if located else ({},None)
                raw=r.get('value'); status='acquired'; reason=''
                if raw is None: status='source_missing'; reason='No source value or record'
                elif type(raw) not in (int,float) or not math.isfinite(raw): status='parse_failure'; reason='Non-finite or nonnumeric source'
                elif not valid(raw,j>0): status='incomparable'; reason='Outside valid range'
                clean=raw if status=='acquired' else None
                row=[c,countries[c]['name'],year,indicator,metadata[indicator]['name'],raw,'persons' if j==0 else '% of total population',clean,status,reason,'wb_'+indicator+'.json',k, r.get('country',{}).get('id',''),r.get('date',str(year)),r.get('obs_status',''),r.get('decimal',''),f"{c}|{year}|{indicator}"]
                panel.append(row); panelpos[c,year,indicator]=len(panel)+1; positions.append(len(panel)+1); values.append(clean);status_counts[status]+=1
            p,u,a,b=values
            w=100-a-b if a is not None and b is not None and a+b<=100 else None
            residual_status='acquired' if w is not None else ('incomparable' if a is not None and b is not None else 'source_missing')
            dep=100*(a+b)/w if w is not None and w>0 else None
            counts=[p*x/100 if p is not None and x is not None else None for x in [u,a,b,w]]
            derived.append({'iso3':c,'country':countries[c]['name'],'year':year,'population':p,'urban_pct':u,'young_pct':a,'old_pct':b,'working_pct':w,'urban_count':counts[0],'young_count':counts[1],'old_count':counts[2],'working_count':counts[3],'dependency_per_100':dep,'residual_status':residual_status,'valid_n':int(w is not None),'gap_reason':'' if w is not None else 'Missing/invalid age components or age sum exceeds 100','source_rows':','.join('Panel!H'+str(n) for n in positions),'count_basis':'Estimated population × share / 100; not independently published counts','dependency_basis':'Age proxy, not actual economic burden; undefined if working share is zero'})
    means=[]; weighted=[]
    for year in range(2000,2024):
        for metric in METRICS:
            rows=[r for r in derived if r['year']==year and r[metric] is not None]
            support=[r for r in rows if r['population'] is not None and r['population']>0]
            n=len(rows); ws=sum(r['population'] for r in support); num=sum(r['population']*r[metric] for r in support)
            means.append({'year':year,'metric':metric,'mean_pct':sum(r[metric] for r in rows)/n if n else None,'valid_n':n,'included_iso3':','.join(r['iso3'] for r in rows),'missing_iso3':','.join(c for c in CODES if c not in [r['iso3'] for r in rows]),'unit':'% of total population','basis':'sum(valid country shares)/n; DerivedCounts by year and metric'})
            weighted.append({'year':year,'metric':metric,'weighted_pct':num/ws if ws else None,'valid_n':len(support),'numerator':num,'denominator_population':ws,'included_iso3':','.join(r['iso3'] for r in support),'missing_iso3':','.join(c for c in CODES if c not in [r['iso3'] for r in support]),'unit':'% of total population','basis':'sum(population × share)/sum(population), identical valid country support; no missing weight = 1'})
    with (OUT/'clean_data.csv').open('w',newline='') as f:
        w=csv.writer(f); w.writerow(['iso3','country','year','indicator','indicator_name','raw_value','unit','clean_value','status','missing_reason','source_file','record_index_zero_based','original_country_id','original_date','obs_status','decimal','original_key']);w.writerows(panel)
    wb=xlsxwriter.Workbook(str(OUT/'population_structure.xlsx'))
    header=wb.add_format({'bold':True,'bg_color':'#D9EAF7','text_wrap':True,'valign':'top'})
    numfmt=wb.add_format({'num_format':'0.0000000000'}); countfmt=wb.add_format({'num_format':'#,##0'})
    def sheet(name, columns, rows):
        ws=wb.add_worksheet(name);ws.freeze_panes(1,0);ws.autofilter(0,0,max(1,len(rows)),len(columns)-1)
        ws.write_row(0,0,columns,header);ws.set_row(0,32);ws.set_column(0,len(columns)-1,22)
        for n,row in enumerate(rows,1):
            for col,value in enumerate(row):
                if value is not None: ws.write(n,col,value)
        return ws
    explanations=[
        ['Scope','16 requested countries; 2000–2023 inclusive; country-year analysis; see Panel.'],
        ['Inputs','World Development Indicators supplied snapshot; metadata and country codes verified by record content, not filename alone.'],
        ['Population','SP.POP.TOTL: de facto residents, midyear estimates; denominator for all shares.'],
        ['Age','SP.POP.0014.TO.ZS = ages 0-14; SP.POP.65UP.TO.ZS = ages 65+; working_pct = 100-young_pct-old_pct only for valid inputs and sum<=100.'],
        ['Urban','Urban areas are defined by national statistical offices; collected and smoothed by UN Population Division; no unified density threshold. Individual national definition details are not supplied.'],
        ['Counts','Estimated population × share / 100, not independently published counts. Dependency = 100×(young+old)/working when working>0; age proxy is not actual economic burden.'],
        ['Weighting','CountryMeans = sum(valid shares)/n; PopulationWeighted = sum(population×share)/sum(population). Numerator and denominator use identical support. Missing weights are excluded, never set to 1.'],
        ['Missingness','acquired = valid source; source_missing = absent/null; parse_failure = nonnumeric/nonfinite; incomparable = invalid range. No simulated or interpolated observations. Original obs_status retained without reinterpretation.'],
        ['Precision','Shares and ratios retain unrounded arithmetic; count display rounds to whole persons only. Formula cached results are the same unrounded computation.'],
        ['Formulas','Panel H = clean input; DerivedCounts D:G reference Panel H. H=100-F-G; I:L=D×(E:H)/100. M=100×(F+G)/H if H>0. Rows record exact source cells. Summary basis includes year, metric and support.'],
        ['Sensitivity','Equal-country versus population-weighted means are sensitivity to the estimand, not a robustness claim about definitions. No discretionary eligibility threshold. Endpoint tables compare the same 16-country domain.'],
        ['Interpretation','Urbanization and aging co-change is descriptive, not causal. Country definitions differ. No historic vintage exists here, so no revision comparison. These official estimates are not newly collected first-hand observations.'],
        ['Rebuild','bash /app/submission/run.sh; offline; source input: /app/materials/material/originals and request.json; outputs /app/out.'],
        ['Version',started],['Request',json.dumps(request,ensure_ascii=False)],
        ['Aggregation','Only the selected 16 countries are averaged. Published World/region/income-group aggregates are excluded and are not equivalent to these selected-country estimands.']]
    sheet('ReadMe',['topic','explanation'],explanations).set_column(1,1,110)
    ps=sheet('Panel',['iso3','country','year','indicator','indicator_name','raw_value','unit','clean_value','status','missing_reason','source_file','record_index_zero_based','original_country_id','original_date','obs_status','decimal','original_key'],panel)
    ps.set_column(5,7,24,numfmt)
    dkeys=list(derived[0]); ds=sheet('DerivedCounts',dkeys,[[r[k] for k in dkeys] for r in derived]); ds.set_column(3,7,22,numfmt);ds.set_column(8,11,22,countfmt)
    for n,r in enumerate(derived,1):
        excel=n+1
        for j,ind in enumerate(INDICATORS):
            if r[['population','urban_pct','young_pct','old_pct'][j]] is not None:
                ds.write_formula(n,j+3,'=Panel!H'+str(panelpos[r['iso3'],r['year'],ind]),numfmt,r[['population','urban_pct','young_pct','old_pct'][j]])
        if r['working_pct'] is not None:ds.write_formula(n,7,f'=100-F{excel}-G{excel}',numfmt,r['working_pct'])
        for j,metric in enumerate(METRICS):
            if r[metric.replace('_pct','_count')] is not None:
                ds.write_formula(n,8+j,f'=D{excel}*{chr(69+j)}{excel}/100',countfmt,r[metric.replace('_pct','_count')])
        if r['dependency_per_100'] is not None:ds.write_formula(n,12,f'=100*(F{excel}+G{excel})/H{excel}',numfmt,r['dependency_per_100'])
    for name,records in [('CountryMeans',means),('PopulationWeighted',weighted)]:
        keys=list(records[0]);s=sheet(name,keys,[[r[k] for k in keys] for r in records]);s.set_column(2,2,24,numfmt)
    limits=[]
    for c in CODES:
        limits.append([c,countries[c]['name'],'2000–2023','% of total population',24,0,'National statistical office definition applies; exact national threshold absent from attachments. Not a unified density threshold.','meta_SP.URB.TOTL.IN.ZS.json',metadata[INDICATORS[1]]['sourceNote']])
    for i in INDICATORS:
        limits.append(['all selected countries',metadata[i]['name'],'2000–2023','persons' if i==INDICATORS[0] else '% of total population',384,0,metadata[i]['sourceNote'],'meta_'+i+'.json',metadata[i]['sourceOrganization']])
    sheet('DefinitionLimits',['scope_iso3','name','period','unit','requested_n','definition_details_available_n','limit','source_file','source_note'],limits).set_column(6,8,65)
    source_rows=[]
    for e in manifest:
        source_rows.append([e['filename'],e['upstream_url'],e['retrieved_at_utc'],hashes[e['filename']]['sha256'],'source observations' if e['filename'].startswith('wb_SP') else 'definitions and country identification',str(ROOT/'originals'/e['filename'])])
    ss=sheet('Sources',['filename','official_url','retrieved_at_utc','sha256','use','attachment'],source_rows)
    for n,e in enumerate(manifest,1):ss.write_url(n,5,'external:'+str(ROOT/'originals'/e['filename']),string=e['filename'])
    wb.close()
    doc=Document();section=doc.sections[0];section.top_margin=Inches(.65);section.bottom_margin=Inches(.65)
    section.left_margin=Inches(.7);section.right_margin=Inches(.7)
    doc.styles['Normal'].font.name='DejaVu Sans';doc.styles['Normal'].font.size=Pt(10)
    doc.add_heading('Urbanization and aging: sixteen-country background study',0)
    doc.add_paragraph('Scope: Bangladesh, Brazil, Colombia, Egypt, Ethiopia, India, Indonesia, Kenya, Mexico, Nepal, Nigeria, Pakistan, Peru, Philippines, South Africa and Viet Nam. Annual country-year observations, 2000–2023 inclusive. This benchmark work order is not a real client commission or a new survey.')
    doc.add_heading('Sources, units and processing',1)
    for idx in [1,2,3,4,5,6,7,8]:doc.add_paragraph(explanations[idx][1])
    doc.add_paragraph(f'Nine original files were hashed and read. The controlled one-to-one country-year joins retain {len(panel)} requested component rows and {len(derived)} country-years; excluded observations are outside the requested country domain, including official aggregates. All four status counts: {json.dumps(status_counts)}. This is one snapshot, not a historical vintage comparison.')
    def result_table(title,records,key):
        doc.add_heading(title,1);t=doc.add_table(rows=1, cols=5);t.style='Light Shading Accent 1'
        for cell,txt in zip(t.rows[0].cells,['Year','Urban (%)','Ages 0-14 (%)','Ages 65+ (%)','Ages 15-64 (%)']):cell.text=txt
        for y in [2000,2023]:
            cells=t.add_row().cells;cells[0].text=str(y)
            for j,m in enumerate(METRICS,1):
                rec=next(r for r in records if r['year']==y and r['metric']==m);v=rec[key];cells[j].text='NA' if v is None else f'{v:.6f}'
        doc.add_paragraph('Unit: percent of total population. Each cell uses the valid country support recorded in the matching workbook sheet; no missing weight is set to one.')
    result_table('Table 1. Equal-country means (CountryMeans)',means,'mean_pct')
    result_table('Table 2. Population-weighted means (PopulationWeighted)',weighted,'weighted_pct')
    doc.add_heading('Findings and sensitivity',1)
    for m,label in zip(METRICS,LABELS):
        def val(rs,y,k):return next(r[k] for r in rs if r['year']==y and r['metric']==m)
        e0,e1=val(means,2000,'mean_pct'),val(means,2023,'mean_pct');w0,w1=val(weighted,2000,'weighted_pct'),val(weighted,2023,'weighted_pct')
        if all(v is not None for v in [e0,e1,w0,w1]):doc.add_paragraph(f'{label}: equal-country mean {e0:.6f}% to {e1:.6f}% ({e1-e0:+.6f} percentage points); population-weighted {w0:.6f}% to {w1:.6f}% ({w1-w0:+.6f} points). The endpoint equal-minus-weighted sensitivity is {e1-w1:+.6f} points.')
    doc.add_heading('Limitations and unanswered questions',1)
    doc.add_paragraph('Urbanization and aging co-change is descriptive, not causal: these aggregates cannot identify whether urbanization causes aging. Urban definitions differ by country and the attachments contain no detailed country-specific thresholds; no uniform density threshold is asserted. Derived persons are estimates from population times shares, not independent published headcounts. The age-dependency proxy is not actual economic burden, labor participation or household support. Official estimates and UN-smoothed urban series are not newly measured survey responses. Missing observations are not imputed. Country-group aggregates are not the same estimand as these selected-country averages. No earlier vintage is supplied; historical revisions, causal mechanisms and within-country inequalities cannot be answered here.')
    doc.add_heading('Source references and reproducibility',1)
    doc.add_paragraph('Workbook Sources gives SHA-256, actual retrieval times and clickable original paths. Record locators are zero-based indexes in the second JSON array; original country IDs, years and obs_status are retained. Rebuild offline with bash /app/submission/run.sh. ReadMe documents formulas and choices; audit.json records counts and invariants.')
    for e in manifest:doc.add_paragraph(e['filename']+' | '+e['upstream_url']+' | retrieved '+e['retrieved_at_utc']+' | SHA-256 '+hashes[e['filename']]['sha256'])
    doc.save(str(OUT/'research_note.docx'))
    cmd=['libreoffice','-env:UserInstallation=file:///tmp/c08-lo-'+str(os.getpid()),'--headless','--convert-to','pdf','--outdir',str(OUT),str(OUT/'research_note.docx')]
    result=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=90)
    if result.returncode or not (OUT/'research_note.pdf').is_file():raise RuntimeError(str(cmd)+' '+str(result.returncode)+' '+result.stdout+' '+result.stderr)
    artifacts={p.name:{'bytes':p.stat().st_size,'sha256':digest(p)} for p in OUT.iterdir() if p.is_file() and p.name!='audit.json'}
    audit={'task':'C08','started_utc':started,'finished_utc':datetime.now(timezone.utc).isoformat(),'elapsed_seconds':time.monotonic()-clock,'command':'bash /app/submission/run.sh','sources':hashes,'read_counts':ledger,'status_counts':status_counts,'join':{'key':'iso3/year','expected_country_years':384,'actual_country_years':len(derived),'component_rows':len(panel),'unique_component_keys':len({(r[0],r[2],r[3]) for r in panel}),'duplicate_keys':0},'aggregation':{'years':24,'metrics':4,'rows_per_method':96,'common_support':all(r['denominator_population']>=0 for r in weighted),'official_aggregates_excluded':True,'support_by_year_metric':weighted},'execution':{'pdf_command':cmd,'pdf_exit_code':result.returncode,'pdf_stdout':result.stdout,'pdf_stderr':result.stderr},'artifacts':artifacts}
    (OUT/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2,allow_nan=False))

if __name__=='__main__':build()
