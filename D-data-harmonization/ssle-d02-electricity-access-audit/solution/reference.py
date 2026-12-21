#!/usr/bin/python3
"""Offline WDI electricity access workbook and research report builder."""
import csv, hashlib, json, math, os, subprocess, sys, tempfile, time
from pathlib import Path
from datetime import datetime, timezone
import xlsxwriter
from docx import Document
from docx.shared import Inches, Pt
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path('/app/materials/material'); OUT=Path('/app/out')
COUNTRIES='BGD BRA COL EGY ETH IND IDN KEN MEX NPL NGA PAK PER PHL ZAF VNM'.split()
CODES=['EG.ELC.ACCS.ZS','EG.ELC.ACCS.UR.ZS','EG.ELC.ACCS.RU.ZS','SP.URB.TOTL.IN.ZS','SP.POP.TOTL']
ROLES=['total','urban','rural','urban_share','population']

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def valid(v,pop=False): return type(v) in (float,int) and math.isfinite(v) and (v>=0 if pop else 0<=v<=100)
def main():
    started=datetime.now(timezone.utc).isoformat(); t0=time.monotonic(); OUT.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((ROOT/'source_manifest.json').read_text()); src=manifest['files']
    originals=ROOT/'originals'; hashes={p.name:sha(p) for p in originals.glob('*.json')}
    for f in src: assert hashes[f['filename']]==f['sha256'], f['filename']
    country_records=json.loads((originals/'wb_countries.json').read_text())[1]
    country_map={r['id']:r for r in country_records}
    assert all(c in country_map and country_map[c]['region']['id']!='NA' for c in COUNTRIES)
    # Role identification uses actual official metadata and each observation's indicator id.
    notes={}; data={}; counts={}; locations={}
    for code,role in zip(CODES,ROLES):
        meta=json.loads((originals/('meta_'+code+'.json')).read_text())[1][0]
        assert meta['id']==code
        if role in ('rural','urban'): assert role in meta['name'].lower() and role+' population' in meta['sourceNote'].lower()
        if role=='total': assert '(% of population)' in meta['name']
        notes[role]=meta
        f='wb_'+code+'.json'; payload=json.loads((originals/f).read_text()); records=payload[1]
        counts[f]={'read':len(records),'non_null':sum(r['value'] is not None for r in records),'selected':0,'outside_domain':0,'duplicates':0}
        index={}
        for i,r in enumerate(records):
            assert r['indicator']['id']==code
            c=r['countryiso3code']; y=int(r['date']); key=(c,y)
            if c in COUNTRIES and 2000<=y<=2023:
                assert key not in index, ('duplicate',f,key)
                index[key]=r; locations[(role,c,y)]=f+'#/1/'+str(i); counts[f]['selected']+=1
            else: counts[f]['outside_domain']+=1
        data[role]=index
    rows=[]; long=[]; prev={}
    for c in COUNTRIES:
        for y in range(2000,2024):
            d={'iso3':c,'country':country_map[c]['name'],'year':y}
            for role,code in zip(ROLES,CODES):
                r=data[role].get((c,y)); v=r['value'] if r else None
                status='source_missing' if r is None or v is None else ('obtained' if valid(v,role=='population') else 'incomparable')
                d[role]=v if status=='obtained' else None
                d[role+'_status']=status; d[role+'_present']=r is not None
                d[role+'_full']=None if d[role] is None or role not in ('total','urban','rural') else v==100
                old=prev.get((c,role)); d[role+'_decline']=bool(d[role] is not None and old is not None and d[role]<old)
                prev[c,role]=d[role]
                long.append({'iso3':c,'country':d['country'],'year':y,'indicator':code,'role':role,'unit':'people' if role=='population' else 'percent','record_present':r is not None,'raw_value':v,'value':d[role],'status':status,'missing_reason':'record_absent' if r is None else ('null_value' if v is None else ('' if status=='obtained' else 'outside_valid_range')),'raw_key':c+'|'+str(y)+'|'+code,'source_file':'wb_'+code+'.json','source_locator':locations.get((role,c,y),''),'raw_record':json.dumps(r,ensure_ascii=False,separators=(',',':')) if r else '', 'obs_status':r.get('obs_status','') if r else '', 'decimal':r.get('decimal') if r else None,'exact_100':d[role+'_full'],'decline':d[role+'_decline']})
            a,u,r,w,p=[d[k] for k in ROLES]
            d['gap_pp']=u-r if u is not None and r is not None else None
            d['weighted_pct']=(w*u+(100-w)*r)/100 if all(v is not None for v in (u,r,w)) else None
            d['residual_pp']=a-d['weighted_pct'] if a is not None and d['weighted_pct'] is not None else None
            d['unserved_people']=p*(1-a/100) if p is not None and a is not None else None
            rows.append(d)
    assert len(rows)==384 and len(long)==1920
    with (OUT/'clean_data.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(long[0])); writer.writeheader(); writer.writerows(long)
    book=xlsxwriter.Workbook(OUT/'electricity_access.xlsx')
    head=book.add_format({'bold':True,'bg_color':'#DCEAF7','text_wrap':True}); num=book.add_format({'num_format':'0.000000'}); text=book.add_format({'text_wrap':True,'valign':'top'})
    def sheet(name,headers,values):
        s=book.add_worksheet(name); s.write_row(0,0,headers,head)
        for i,row in enumerate(values,1):
            for j,v in enumerate(row):
                if v is not None:s.write(i,j,v,num if type(v) in (int,float) and headers[j]!='year' else None)
        s.freeze_panes(1,0); s.autofilter(0,0,len(values),len(headers)-1); s.set_column(0,len(headers)-1,18); s.set_row(0,34)
        return s
    readme=[['Scope','16 countries; 2000–2023 inclusive. One country-year; no aggregate regions.'],['Construct','Electricity access is not reliability, hours of supply or affordability. Coverage is not causal evidence.'],['Units','Official access and urban population share: percent of their named population. Gap and residual: percentage points. Population and estimated unserved: people.'],['Missing','Blank is missing, never zero. source_missing: absent record or null value (record_present distinguishes these). parse_failure: invalid numeric parsing; incomparable: out of bounds/invalid denominator. No such failures are silently repaired.'],['Identity','Roles checked against official metadata id, name, sourceNote; country codes checked against wb_countries. No filename-only inference.'],['Weight denominator','SP.URB.TOTL.IN.ZS = urban population / total population * 100, same country/year. Access urban and rural denominators differ. Weighted value is a diagnostic, not a replacement total.'],['Formula map','CountryYear columns D:H = total, urban, rural, urban_share, population; I=E-F; J=(G*E+(100-G)*F)/100; K=D-J; L=H*(1-D/100). Matching row numbers on all analytical sheets.'],['Eligibility','Unserved is a derived estimate using same country/year SP.POP.TOTL and EG.ELC.ACCS.ZS. No household inference. All necessary components must exist and be finite/in range; otherwise blank. Differences in estimation processes mean not an official headcount.'],['Review','Negative gap and any year-on-year decline flagged, not deleted. Consecutive years only. No arbitrary anomaly threshold is imposed.'],['Sensitivity','No threshold or interpolation in main results. Reconciliation sensitivity: residuals retained at full precision versus three-decimal display; displayed precision is not evidence of exact 100. Review all countries, no residual-based exclusions.'],['Version','Pinned snapshot from source_manifest.json; only one vintage, no historical revision comparison. Metadata contains provider/model notes; no new survey responses.'],['Rebuild','/app/submission/run.sh; all originals read-only. Figures below use every country and year. Sources links resolve to official attachments.'],['Raw provenance','clean_data.csv is long format 16*24*5 rows, raw key/value/record/status/locator; nulls remain blank. All values preserve original precision.'],['Calculation details','TotalReconciliation columns D/E/F/G inputs; H=(G*E+(100-G)*F)/100; I=D-H. UnservedEstimate F=E*(1-D/100). UrbanRuralGap F=D-E. Formulas cached for immediate viewing.']]
    readme.append(['Status classes','obtained = valid observed value; source_missing = record absent or null (presence flag distinguishes); parse_failure = unparseable content; incomparable = invalid range or denominator. These classes are distinct from derived eligibility.'])
    rs=sheet('ReadMe',['topic','explanation'],readme);rs.set_column(0,0,25);rs.set_column(1,1,112,text)
    for i in range(1,len(readme)+1):rs.set_row(i,48)
    headers=['iso3','country','year','total_pct','urban_pct','rural_pct','urban_share_pct','population_people','gap_pp','weighted_pct','residual_pp','unserved_people','total_status','urban_status','rural_status','urban_share_status','population_status','total_exact_100','urban_exact_100','rural_exact_100','total_decline','urban_decline','rural_decline','valid_n','source_basis']
    values=[]
    for d in rows:
        values.append([d[k] for k in ['iso3','country','year']]+[d[k] for k in ROLES]+[d[k] for k in ['gap_pp','weighted_pct','residual_pp','unserved_people']]+[d[k+'_status'] for k in ROLES]+[d[k+'_full'] for k in ROLES[:3]]+[d[k+'_decline'] for k in ROLES[:3]]+[sum(d[k] is not None for k in ROLES),' | '.join(locations.get((k,d['iso3'],d['year']),'absent') for k in ROLES)])
    cy=sheet('CountryYear',headers,values)
    gp=sheet('UrbanRuralGap',['iso3','country','year','urban_pct','rural_pct','gap_pp','negative_review','unit','valid_n','source_basis'],[[d['iso3'],d['country'],d['year'],d['urban'],d['rural'],d['gap_pp'],'negative; inspect original, retained' if d['gap_pp'] is not None and d['gap_pp']<0 else 'no negative gap','percentage points',int(d['urban'] is not None)+int(d['rural'] is not None),f'CountryYear!E{i+2}:F{i+2}; EG.ELC.ACCS.UR.ZS / EG.ELC.ACCS.RU.ZS'] for i,d in enumerate(rows)])
    tr=sheet('TotalReconciliation',['iso3','country','year','total_pct','urban_pct','rural_pct','urban_share_pct','weighted_pct','residual_pp','unit','valid_n','source_basis'],[[d['iso3'],d['country'],d['year'],d['total'],d['urban'],d['rural'],d['urban_share'],d['weighted_pct'],d['residual_pp'],'percentage points',sum(d[k] is not None for k in ROLES[:4]),f'CountryYear!D{i+2}:G{i+2}; SP.URB.TOTL.IN.ZS; official minus weighted'] for i,d in enumerate(rows)])
    us=sheet('UnservedEstimate',['iso3','country','year','total_pct','population_people','unserved_people','eligible','method','valid_n','source_basis'],[[d['iso3'],d['country'],d['year'],d['total'],d['population'],d['unserved_people'],d['unserved_people'] is not None,'derived estimate; same country/year; not official headcount',int(d['total'] is not None)+int(d['population'] is not None),f'CountryYear!D{i+2},H{i+2}; EG.ELC.ACCS.ZS; SP.POP.TOTL'] for i,d in enumerate(rows)])
    for i,d in enumerate(rows,1):
        r=i+1
        for col,key,formula in [(8,'gap_pp',f'E{r}-F{r}'),(9,'weighted_pct',f'(G{r}*E{r}+(100-G{r})*F{r})/100'),(10,'residual_pp',f'D{r}-J{r}'),(11,'unserved_people',f'H{r}*(1-D{r}/100)')]:
            if d[key] is not None:cy.write_formula(i,col,'='+formula,num,d[key])
        for s,col,key,formula in [(gp,5,'gap_pp',f'D{r}-E{r}'),(tr,7,'weighted_pct',f'(G{r}*E{r}+(100-G{r})*F{r})/100'),(tr,8,'residual_pp',f'D{r}-H{r}'),(us,5,'unserved_people',f'E{r}*(1-D{r}/100)')]:
            if d[key] is not None:s.write_formula(i,col,'='+formula,num,d[key])
    cov_headers=['iso3','country','year']+[k+s for k in ROLES for s in ['_present','_valid','_status','_reason']]+['gap_eligible','reconciliation_eligible','unserved_eligible']
    cv=[]
    for d in rows:
        row=[d['iso3'],d['country'],d['year']]
        for k in ROLES: row += [d[k+'_present'],d[k] is not None,d[k+'_status'],'record_absent' if not d[k+'_present'] else ('null_value' if d[k] is None else '')]
        cv.append(row+[d['gap_pp'] is not None,d['residual_pp'] is not None,d['unserved_people'] is not None])
    sheet('Coverage',cov_headers,cv)
    source_sheet=sheet('Sources',['filename','official_url','retrieved_at_utc','sha256','use','attachment'],[[f['filename'],f['upstream_url'],f['retrieved_at_utc'],hashes[f['filename']],'official metadata/country identity' if not f['filename'].startswith('wb_') or f['filename']=='wb_countries.json' else 'official observations',str(originals/f['filename'])] for f in src])
    for i,f in enumerate(src,1): source_sheet.write_url(i,5,'external:'+str(originals/f['filename']),string=f['filename'])
    meta_sheet=sheet('IndicatorMetadata',['role','code','name','sourceNote','sourceOrganization'],[[k,v['id'],v['name'],v['sourceNote'],v.get('sourceOrganization','')] for k,v in notes.items()]);meta_sheet.set_column(2,4,65,text)
    charts=book.add_worksheet('Charts');charts.freeze_panes(1,0)
    for j,c in enumerate(COUNTRIES):
        first=j*24+1; last=first+23
        chart=book.add_chart({'type':'line'})
        for col,title in [(4,'Urban (%)'),(5,'Rural (%)')]:chart.add_series({'name':title,'categories':['CountryYear',first,2,last,2],'values':['CountryYear',first,col,last,col]})
        chart.set_title({'name':c+' urban / rural access'});chart.set_y_axis({'name':'percent'});chart.set_size({'width':600,'height':280});charts.insert_chart(j*16,0,chart)
        rc=book.add_chart({'type':'line'});rc.add_series({'name':'Official minus weighted','categories':['CountryYear',first,2,last,2],'values':['CountryYear',first,10,last,10]});rc.set_title({'name':c+' reconciliation residual'});rc.set_y_axis({'name':'percentage points'});rc.set_size({'width':600,'height':280});charts.insert_chart(j*16,10,rc)
    book.close()
    fig,axes=plt.subplots(4,4,figsize=(12,9),constrained_layout=True)
    for ax,c in zip(axes.flat,COUNTRIES):
        ds=[d for d in rows if d['iso3']==c];ax.plot([d['year'] for d in ds],[d['urban'] for d in ds],label='Urban');ax.plot([d['year'] for d in ds],[d['rural'] for d in ds],label='Rural');ax.set_title(c);ax.set_ylim(0,105);ax.tick_params(labelsize=7)
    axes.flat[0].legend(fontsize=7); fig.suptitle('Electricity access (% of urban/rural population), 2000–2023');fig.savefig(OUT/'urban_rural.png',dpi=150);plt.close(fig)
    fig,axes=plt.subplots(4,4,figsize=(12,8),constrained_layout=True)
    for ax,c in zip(axes.flat,COUNTRIES):
        ds=[d for d in rows if d['iso3']==c];ax.plot([d['year'] for d in ds],[d['residual_pp'] for d in ds]);ax.axhline(0,color='grey',lw=.5);ax.set_title(c);ax.tick_params(labelsize=7)
    fig.suptitle('Official minus population-weighted access (percentage points), 2000–2023');fig.savefig(OUT/'residuals.png',dpi=150);plt.close(fig)
    doc=Document(); section=doc.sections[0];section.top_margin=Inches(.65);section.bottom_margin=Inches(.65)
    doc.styles['Normal'].font.size=Pt(9)
    doc.add_heading('Urban–rural electricity access: source-based research note',0)
    def para(s): doc.add_paragraph(s)
    para('Research question: how do urban and rural electricity access differ in the sixteen requested countries, 2000–2023, and how closely does a same-year population-weighted diagnostic reproduce the official national coverage? This benchmark work order is not a real client commission. The attachments are official World Bank WDI snapshots, not newly collected survey responses. Access does not measure reliability, hours of supply or affordability; descriptive differences do not establish causality.')
    doc.add_heading('Sources, definitions and controlled inclusion',1)
    para('Country identity is resolved against wb_countries.json and each indicator against its actual metadata id, name and sourceNote. Total EG.ELC.ACCS.ZS uses total population; urban EG.ELC.ACCS.UR.ZS uses urban population; rural EG.ELC.ACCS.RU.ZS uses rural population. SP.URB.TOTL.IN.ZS is urban population as a percentage of total population; SP.POP.TOTL is population in people. The data include official estimation/model processes; they are not universally direct measurements. Only one snapshot is supplied: historical revision comparisons are not possible.')
    para('The complete domain is 16 × 24 = 384 country-years and 1,920 requested indicator observations. Each component is keyed by ISO3, calendar year and indicator. Source records remain unchanged; full raw records, value and obs_status are in clean_data.csv. Out-of-domain records are counted in audit.json, never joined. No interpolation, rounding-to-100, deletion of declines or last-year carryback occurs. Missing records and null values are distinguished. Parsing failures and incomparable values would be separately excluded; no arbitrary threshold is used.')
    para('Weighted diagnostic = urban_share/100 × urban + (1−urban_share/100) × rural. Residual = official total − weighted diagnostic, in percentage points. Gap = urban − rural, in percentage points. Estimated unserved = same-year population × (1−official total/100), in people, conditional on same country/year and valid inputs. This is a derived estimate, not an official headcount. Differing estimation processes can create residuals; they are preserved rather than corrected. All required components must be present, finite and in valid percent/population ranges. Near-100 is not exact 100.')
    doc.add_heading('Current results and cell-level citations',1)
    para('Table 1. 2023 coverage; percent. Each row is a separate descriptive conclusion, with indicator code and exact Excel cells. Blank means missing, not zero. Full 2000–2023 observations and decline/negative flags remain inspectable in the workbook.')
    table=doc.add_table(rows=1,cols=5);table.style='Light Shading Accent 1'
    for cell,v in zip(table.rows[0].cells,['Country','Total %','Urban %','Rural %','Code / year / Excel citation']):cell.text=v
    for j,c in enumerate(COUNTRIES):
        i=j*24+23;d=rows[i];r=i+2;cells=table.add_row().cells
        for cell,v in zip(cells,[c]+['missing' if d[k] is None else f'{d[k]:.6f}' for k in ROLES[:3]]+[f'EG.ELC.ACCS.ZS / UR.ZS / RU.ZS; 2023; CountryYear!D{r}:F{r}']):cell.text=v
    para('Table 2. 2023 diagnostic differences and derived unserved estimates. All countries are retained, including large residuals; there is no residual-based exclusion.')
    table=doc.add_table(rows=1,cols=5);table.style='Light Shading Accent 1'
    for cell,v in zip(table.rows[0].cells,['Country','Gap pp','Residual pp','Unserved people (estimate)','Code / year / Excel citation']):cell.text=v
    for j,c in enumerate(COUNTRIES):
        i=j*24+23;d=rows[i];r=i+2;cells=table.add_row().cells
        vals=[c]+['missing' if d[k] is None else f'{d[k]:.6f}' for k in ['gap_pp','residual_pp','unserved_people']]+[f'EG.ELC.ACCS.UR.ZS, EG.ELC.ACCS.RU.ZS, EG.ELC.ACCS.ZS, SP.URB.TOTL.IN.ZS, SP.POP.TOTL; 2023; CountryYear!I{r}:L{r}']
        for cell,v in zip(cells,vals):cell.text=v
    doc.add_page_break();doc.add_heading('Trends across the complete requested domain',1);doc.add_picture(str(OUT/'urban_rural.png'),width=Inches(6.4));para('Figure 1. EG.ELC.ACCS.UR.ZS and EG.ELC.ACCS.RU.ZS; 2000–2023. CountryYear!C2:F385 and Charts. The lines preserve official values, including declines and gaps; missing values are not imputed.')
    doc.add_picture(str(OUT/'residuals.png'),width=Inches(6.4));para('Figure 2. EG.ELC.ACCS.ZS minus weighted EG.ELC.ACCS.UR.ZS / EG.ELC.ACCS.RU.ZS using SP.URB.TOTL.IN.ZS; 2000–2023; CountryYear!C2:C385,K2:K385; TotalReconciliation!D2:I385. Separate panels use their observed scales to expose, not suppress, residuals.')
    doc.add_heading('Limitations and review',1)
    para('Coverage is not reliable or affordable electricity. Annual estimates cannot identify outages, supply hours, household affordability or causal policy effects. Population and electricity series need not share an estimation pipeline. A negative urban-minus-rural gap is retained for source review, not assumed impossible. All year-on-year declines are flagged without altering values. Exact-100 flags use equality to raw 100, never displayed rounded values. The diagnostic is sensitive to input definitions, not a reason to force agreement. As a precision sensitivity, workbook formulas retain full precision while the tables show six decimals; no coverage status or eligibility changes under display rounding. No unsupported threshold is introduced.')
    doc.add_heading('Source-by-source attribution',1)
    for f in src:para(f"{f['filename']}: {f['upstream_url']} Retrieved {f['retrieved_at_utc']}. SHA-256 {hashes[f['filename']]}. Workbook Sources; original attachment retained unchanged.")
    doc.save(OUT/'research_note.docx')
    with tempfile.TemporaryDirectory(prefix='c03-lo-') as profile:
        cmd=['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf','--outdir',str(OUT),str(OUT/'research_note.docx')]
        run=subprocess.run(cmd,text=True,capture_output=True,timeout=90)
    if run.returncode or not (OUT/'research_note.pdf').exists(): raise RuntimeError(str((cmd,run.returncode,run.stdout,run.stderr)))
    audit={'started_utc':started,'finished_utc':datetime.now(timezone.utc).isoformat(),'duration_sec':time.monotonic()-t0,'source_sha256':hashes,'reads':counts,'domain_country_years':384,'domain_components':1920,'join_keys':['iso3','year','indicator'],'unique_keys':len({(r['iso3'],r['year'],r['indicator']) for r in long}),'country_year_unique':len({(r['iso3'],r['year']) for r in rows}),'status_counts':{s:sum(r['status']==s for r in long) for s in ['obtained','source_missing','parse_failure','incomparable']},'valid_counts':{k:sum(d[k] is not None for d in rows) for k in ['gap_pp','residual_pp','unserved_people']},'negative_gap_count':sum(d['gap_pp'] is not None and d['gap_pp']<0 for d in rows),'declines':{k:sum(d[k+'_decline'] for d in rows) for k in ROLES[:3]},'invariants':{'selected_plus_excluded_equals_read':all(v['selected']+v['outside_domain']==v['read'] for v in counts.values()),'no_duplicate_selected_keys':True,'no_imputation':True},'pdf_conversion':{'command':cmd,'exit_code':run.returncode,'stdout':run.stdout[-2000:],'stderr':run.stderr[-2000:]},'files':[{'filename':p.name,'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(OUT.iterdir()) if p.is_file() and p.name!='audit.json']}
    (OUT/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
    print(json.dumps({'country_years':len(rows),'components':len(long),'output':str(OUT)}))
if __name__=='__main__': main()
