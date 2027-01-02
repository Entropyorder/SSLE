#!/usr/bin/python3
"""Rebuild a WDI/ILO gender labour audit from the supplied official snapshot."""
import argparse, csv, hashlib, json, math, os, subprocess, tempfile, time
from pathlib import Path
from datetime import datetime, timezone
import xlsxwriter
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Inches, Pt

ISO = 'BGD BRA COL EGY ETH IND IDN KEN MEX NPL NGA PAK PER PHL ZAF VNM'.split()
CODES = ['SL.TLF.CACT.FE.ZS','SL.TLF.CACT.MA.ZS','SL.UEM.TOTL.FE.ZS','SL.UEM.TOTL.MA.ZS']
YEARS = list(range(2000,2024))

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p): return json.loads(p.read_text())
def diff(a,b): return None if a is None or b is None else a-b

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--materials',default=os.environ.get('MATERIALS_DIR','/app/materials'))
    parser.add_argument('--out',default=os.environ.get('OUT_DIR','/app/out'))
    args=parser.parse_args()
    start=datetime.now(timezone.utc).isoformat(); tick=time.monotonic()
    base=Path(args.materials); raw=base/'material/originals'; out=Path(args.out); out.mkdir(parents=True,exist_ok=True)
    request=load(base/'material/request.json')
    manifest=load(base/'material/source_manifest.json')['files']
    country_records=load(raw/'wb_countries.json')[1]
    countries={r['id']:r for r in country_records if r.get('region',{}).get('id') != 'NA'}
    if any(c not in countries for c in ISO): raise ValueError('Requested country missing or aggregate in metadata')
    maps=[]; series={}; reads=[]; sources=[]
    for item in manifest:
        path=raw/item['filename']
        sources.append({'filename':path.name,'url':item['upstream_url'],'retrieved_at_utc':item['retrieved_at_utc'],'sha256':sha(path),'purpose':'official observations' if path.name.startswith('wb_SL') else 'official definitions / country selection','attachment':str(path)})
    for code in CODES:
        m=load(raw/('meta_'+code+'.json'))[1][0]
        if m['id'] != code or 'modeled ILO estimate' not in m['name']: raise ValueError('Unexpected series identity')
        female='female' in m['name'].lower(); participation='participation' in m['name'].lower()
        maps.append({'indicator':code,'official_name':m['name'],'definition':m['sourceNote'],'age':'15+ (population ages 15 and older)' if participation else 'not specified in supplied unemployment metadata','sex':'female' if female else 'male','construct':'participation' if participation else 'unemployment','denominator':('female' if female else 'male')+(' population ages 15+' if participation else ' labor force'),'unit':'percent','geography':'country, aggregates excluded using region.id != NA','time':'annual 2000–2023','source':m['source']['value'],'sourceOrganization':m['sourceOrganization']})
        records=load(raw/('wb_'+code+'.json'))[1]; index={}; selected=0
        for n,r in enumerate(records):
            if r['indicator']['id'] != code: raise ValueError('Mixed indicators')
            key=(r['countryiso3code'] or 'raw:'+r['country']['id'],int(r['date']))
            if key in index: raise ValueError('Duplicate country/year in '+code+': '+repr(key))
            index[key]=(r,n)
            if key[0] in ISO and key[1] in YEARS: selected+=1
        series[code]=index
        reads.append({'filename':'wb_'+code+'.json','read_rows':len(records),'non_null':sum(r['value'] is not None for r in records),'selected_rows':selected,'excluded_rows':len(records)-selected,'unique_keys':len(index),'duplicate_keys':0})
    panel=[]; wide={}; lookup={}; missing=[]
    for c in ISO:
        for year in YEARS:
            wide[c,year]={}
            for code in CODES:
                record=series[code].get((c,year)); value=None; status='source_missing'; reason='unknown'; locator='requested key absent'
                if record:
                    r,n=record; value=r['value']; locator='/1/'+str(n)
                    if value is None: reason='unknown (official null)'
                    elif type(value) not in (int,float) or not math.isfinite(value): value=None; status='parse_failure'; reason='not a finite number'
                    elif not 0<=value<=100: value=None; status='incomparable'; reason='outside percentage range'
                    else: status='obtained'; reason='not missing'
                m=next(m for m in maps if m['indicator']==code)
                row={'country':c,'country_name':countries[c]['name'],'year':year,'indicator':code,'raw_value':record[0]['value'] if record else None,'value':value,'unit':'percent','status':status,'missing_reason':reason,'source_file':'wb_'+code+'.json','source_locator':locator,'raw_country_id':record[0]['country']['id'] if record else None,'raw_year':record[0]['date'] if record else str(year),'obs_status':record[0].get('obs_status','') if record else '', 'decimal':record[0].get('decimal') if record else None}
                panel.append(row); lookup[c,year,code]=len(panel)+1; wide[c,year][code]=value
                missing.append({'country':c,'year':year,'indicator':code,'missing_count':int(value is None),'status':status,'reason':reason})
    gaps=[]
    for c in ISO:
        for y in YEARS:
            vals=wide[c,y]
            gaps.append({'country':c,'year':y,'participation_gap_pp':diff(vals[CODES[0]],vals[CODES[1]]),'unemployment_gap_pp':diff(vals[CODES[2]],vals[CODES[3]]),'unit':'percentage points','formula':'female - male; null if either component null'})
    comparisons=[]
    for c in ISO:
        for code in CODES:
            vals=[(y,wide[c,y][code]) for y in YEARS if wide[c,y][code] is not None]
            first=wide[c,2000][code]; last=wide[c,2023][code]
            comparisons.append({'country':c,'country_name':countries[c]['name'],'indicator':code,'start_year':2000,'end_year':2023,'start_value':first,'end_value':last,'change_pp':diff(last,first),'eligible':first is not None and last is not None,'valid_years':len(vals),'alternative_start_year':vals[0][0] if vals else None,'alternative_end_year':vals[-1][0] if vals else None,'alternative_change_pp':diff(vals[-1][1],vals[0][1]) if vals else None,'rank':None,'unit':'percentage points','start_cell':'Panel!F'+str(lookup[c,2000,code]),'end_cell':'Panel!F'+str(lookup[c,2023,code]),'formula':'end_value - start_value; only if both endpoints valid'})
    for code in CODES:
        eligible=sorted([r for r in comparisons if r['indicator']==code and r['eligible']],key=lambda r:(-r['change_pp'],r['country']))
        for r in eligible:r['rank']=1+sum(s['change_pp']>r['change_pp'] for s in eligible)
    joins=[]
    for code in CODES:
        keys={(c,y) for c in ISO for y in YEARS}; right=set(series[code]); matched=len(keys & right)
        joins.append({'indicator':code,'key':'country/year','left_rows':384,'left_unique_keys':384,'right_rows':len(right),'right_unique_keys':len(right),'matched':matched,'left_unmatched':384-matched,'right_unmatched':len(right-keys),'multiple_matches':0,'action':'one-to-one left join from complete requested domain; duplicate raises ValueError'})
    with (out/'clean_data.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(panel[0])); writer.writeheader(); writer.writerows(panel)
    wb=xlsxwriter.Workbook(out/'labour_gender_audit.xlsx'); number=wb.add_format({'num_format':'0.00'}); head=wb.add_format({'bold':True,'bg_color':'#d9e8f5','text_wrap':True})
    def sheet(name,rows):
        ws=wb.add_worksheet(name); keys=list(rows[0]); ws.write_row(0,0,keys,head)
        for i,row in enumerate(rows,1):
            for j,k in enumerate(keys):
                value=row[k]
                if value is not None:ws.write(i,j,value,number if isinstance(value,float) else None)
        ws.freeze_panes(1,0); ws.autofilter(0,0,len(rows),len(keys)-1); ws.set_column(0,len(keys)-1,21); ws.set_row(0,30)
        return ws
    readme=[{'topic':'Scope','detail':request['scope']},
      {'topic':'Analysis unit','detail':'Panel: country/year/indicator, 16 countries x 24 years x 4 series; Gaps: country/year. Raw and clean values separate.'},
      {'topic':'Identity','detail':'WDI / ILO modeled estimates, not national survey observations or newly collected responses.'},
      {'topic':'Denominators','detail':'Participation: same-sex population ages 15+. Unemployment: same-sex labor force. Do not subtract rates to construct an employment rate.'},
      {'topic':'Missing states','detail':'obtained / source_missing / parse_failure / incomparable; unknown cause retained. Null is never zero. Full requested domain preserved.'},
      {'topic':'Calculations','detail':'Gaps = female - male within same country/year/construct; changes = 2023 - 2000; null if any component missing. Values in percentage points (pp). Panel F contains unrounded clean values; E raw values. Gaps columns C/D and CountryComparison H use cached Excel formulas referencing Panel F.'},
      {'topic':'Ranking','detail':'Only valid 2000 and 2023 endpoints ranked within the same indicator, descending change, tied changes share minimum rank; display sorted ISO3 for ties. Alternative observed endpoints are explicitly separate and never ranked with fixed-window changes.'},
      {'topic':'Sensitivity','detail':'No invented thresholds, imputations or smoothing. Compare fixed-window eligibility with complete 24-year coverage: see valid_years in CountryComparison. Alternative first/last observed changes are reported separately; when endpoints and full coverage agree these checks give identical eligibility.'},
      {'topic':'Precision','detail':'Raw precision retained. Spreadsheet formats and prose display 2 decimals; arithmetic uses original floats without intermediate rounding.'},
      {'topic':'Rebuild','detail':'bash /app/submission/run.sh; input /app/materials/material/originals; output /app/out. This is one snapshot, not a historical revision comparison. Version: SHA-256 in Sources.'},
      {'topic':'Limitations','detail':'Descriptive, not causal. Model estimates are not direct survey observations; availability, care work, policy mechanisms and causal effects cannot be inferred. No old release files, so no historical revision analysis.'}]
    sheet('ReadMe',readme); sheet('Panel',panel); sheet('IndicatorMap',maps); cw=sheet('CountryComparison',comparisons); sheet('Missingness',missing); sheet('JoinAudit',joins); sw=sheet('Sources',sources); gw=sheet('Gaps',gaps)
    for i,r in enumerate(sources,1): sw.write_url(i,5,Path(r['attachment']).as_uri(),string=r['attachment'])
    for i,r in enumerate(comparisons,1):
        a=r['start_cell']; b=r['end_cell']; cw.write_formula(i,7,'=IF(COUNT('+a+','+b+')=2,'+b+'-'+a+',"")',number,r['change_pp'] if r['change_pp'] is not None else '')
    for i,r in enumerate(gaps,1):
        for j,(female,male) in enumerate([(CODES[0],CODES[1]),(CODES[2],CODES[3])],2):
            a='Panel!F'+str(lookup[r['country'],r['year'],female]); b='Panel!F'+str(lookup[r['country'],r['year'],male]); value=r['participation_gap_pp' if j==2 else 'unemployment_gap_pp']
            gw.write_formula(i,j,'=IF(COUNT('+a+','+b+')=2,'+a+'-'+b+',"")',number,value if value is not None else '')
    # Two native Excel charts, sourced from numeric tables, not screenshots.
    charts=wb.add_worksheet('Charts')
    trend=wb.add_chart({'type':'line'})
    for k,c in enumerate(ISO):
        trend.add_series({'name':c,'categories':['Gaps',1+k*24,1,24+k*24,1],'values':['Gaps',1+k*24,2,24+k*24,2]})
    trend.set_title({'name':'Participation gap: female minus male (pp)'}); trend.set_x_axis({'name':'Year'}); trend.set_y_axis({'name':'Percentage points'}); charts.insert_chart('A1',trend,{'x_scale':1.6,'y_scale':1.6})
    endpoint=wb.add_chart({'type':'column'})
    # Contiguous summary table for endpoint plot.
    endpoint_rows=[r for r in comparisons if r['indicator']==CODES[0]]
    cs=sheet('EndpointPlot',[{'country':r['country'],'change_pp':r['change_pp'],'eligible':r['eligible']} for r in endpoint_rows])
    endpoint.add_series({'name':'Female participation change 2000–2023 (pp)','categories':['EndpointPlot',1,0,16,0],'values':['EndpointPlot',1,1,16,1]}); endpoint.set_y_axis({'name':'Percentage points'}); charts.insert_chart('A28',endpoint,{'x_scale':1.6,'y_scale':1.6}); charts.write('A55','Source: WDI / ILO modeled estimates, supplied snapshot. Descriptive association, not causal. Missing changes omitted, not zero.'); wb.close()
    # Matching report plots, all 16-country results computed above.
    plt.figure(figsize=(9,5))
    for c in ISO:
        rr=[r for r in gaps if r['country']==c]; plt.plot(YEARS,[r['participation_gap_pp'] for r in rr],label=c)
    plt.xlabel('Year'); plt.ylabel('Female - male (percentage points)'); plt.title('Participation gender gaps, 2000–2023'); plt.legend(ncol=4,fontsize=7); plt.figtext(.05,.01,'Source: WDI / ILO modeled estimates. Descriptive, not causal.',fontsize=8); plt.tight_layout(rect=(0,.04,1,1)); plt.savefig(out/'gap_trend.png',dpi=150); plt.close()
    plt.figure(figsize=(9,5)); valid=[r for r in endpoint_rows if r['eligible']]
    plt.bar([r['country'] for r in valid],[r['change_pp'] for r in valid]); plt.ylabel('Change (percentage points)'); plt.title('Female participation: comparable 2000–2023 endpoint changes'); plt.xticks(rotation=45); plt.figtext(.05,.01,'Source: WDI / ILO modeled estimates. Valid fixed endpoints only; not causal.',fontsize=8); plt.tight_layout(rect=(0,.04,1,1)); plt.savefig(out/'endpoint_change.png',dpi=150); plt.close()
    doc=Document(); section=doc.sections[0]; section.header.paragraphs[0].text='C01 | Labour participation and unemployment audit'
    style=doc.styles['Normal']; style.font.name='DejaVu Sans'; style.font.size=Pt(10)
    doc.add_heading('Gender and labour: comparable country changes',0)
    doc.add_paragraph('Research question: how did female and male participation and unemployment change between 2000 and 2023 in the sixteen requested countries? This benchmark research assignment is not a real client commission. Analysis is descriptive, not causal.')
    doc.add_heading('Sources, populations and units',1)
    doc.add_paragraph('The nine supplied official WDI files relay ILO modeled estimates (ILOEST), not national survey raw observations or newly collected survey responses. Participation is a percentage of the corresponding female or male population ages 15+. Unemployment is a percentage of the corresponding labor force; the supplied unemployment metadata do not specify a numeric age cutoff. The two denominators differ: subtracting these rates does not yield an employment rate. Gender gaps are female minus male, in percentage points; endpoint changes are 2023 minus 2000 in percentage points. No 15–64 substitution is made.')
    doc.add_heading('Cleaning, inclusion and uncertainty',1)
    doc.add_paragraph('Official country metadata select ISO3 countries and reject region.id=NA aggregates. A complete 16 x 24 x 4 requested grid is left-joined one-to-one to four series. Duplicate country/year keys raise an error; none are silently aggregated. Raw values, keys, source record array indexes and obs_status are retained in Panel and clean_data.csv. Source nulls and absent records remain source_missing with unknown cause; parse_failure and incomparable are distinct states. There is no imputation. Values are not rounded before calculation. A missing endpoint excludes a country from that indicator’s fixed-window ranking. Alternative endpoints have their own window and cannot enter the fixed ranking. Sensitivity: valid_years records the stricter complete-24-year condition alongside endpoint eligibility; first/last observed changes are separately recorded.')
    doc.add_heading('Female participation: comparable endpoint table',1)
    table=doc.add_table(rows=1, cols=6); table.style='Light Shading Accent 1'
    for cell,text in zip(table.rows[0].cells,['ISO3','2000 (%)','2023 (%)','Change (pp)','Years','Excel cell']):cell.text=text
    for r in endpoint_rows:
        idx=comparisons.index(r)+2
        for cell,text in zip(table.add_row().cells,[r['country'],fmt(r['start_value']),fmt(r['end_value']),fmt(r['change_pp']),str(r['valid_years']),'CountryComparison!H'+str(idx)]):cell.text=text
    doc.add_heading('Findings and explicit reconciliation',1)
    for code in CODES:
        rr=[r for r in comparisons if r['indicator']==code and r['eligible']]
        if not rr:doc.add_paragraph(code+': no eligible fixed-window changes.');continue
        lo=min(rr,key=lambda r:(r['change_pp'],r['country'])); hi=max(rr,key=lambda r:(r['change_pp'],r['country']))
        for label,r in [('Largest',hi),('Smallest',lo)]:
            idx=comparisons.index(r)+2
            doc.add_paragraph(f"{label} {code} change: {r['country_name']} ({r['country']}), {fmt(r['change_pp'])} pp, 2000–2023. Excel CountryComparison!H{idx} = {r['end_cell']} - {r['start_cell']}. Eligible countries: {len(rr)}; equal extrema share this value.")
    doc.add_page_break(); doc.add_heading('Observed gap trajectories',1); doc.add_picture(str(out/'gap_trend.png'),width=Inches(6.2)); doc.add_paragraph('Figure 1. Participation gender gaps, female minus male (percentage points). Source: WDI / ILO modeled estimates, supplied snapshot. Descriptive, not causal.')
    doc.add_heading('Comparable fixed-endpoint changes',1); doc.add_picture(str(out/'endpoint_change.png'),width=Inches(6.2)); doc.add_paragraph('Figure 2. Female participation change, 2000–2023 (percentage points). Only two-valid-endpoint countries. Source: WDI / ILO modeled estimates. Descriptive, not causal.')
    doc.add_heading('What cannot be answered',1); doc.add_paragraph('These modeled annual series do not identify individual employment transitions, care-work burdens, policy effects or causal mechanisms. No earlier release is supplied, so historical version revisions cannot be compared. Null reasons are unknown unless evidenced in the source; no fabricated respondents or years are added. This is not a claim of regulatory certification.')
    doc.add_heading('File-by-file references',1)
    for s in sources:doc.add_paragraph(s['filename']+' — '+s['url']+'; retrieved '+s['retrieved_at_utc']+'; SHA-256 '+s['sha256'])
    doc.save(out/'research_note.docx')
    with tempfile.TemporaryDirectory(prefix='lo-profile-') as profile:
        command=['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf','--outdir',str(out),str(out/'research_note.docx')]
        result=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=90)
        if result.returncode or not (out/'research_note.pdf').exists():raise RuntimeError('DOCX export failed: '+result.stdout+result.stderr)
    audit={'started_at_utc':start,'finished_at_utc':datetime.now(timezone.utc).isoformat(),'duration_sec':time.monotonic()-tick,'command':'/app/submission/run.sh','request_id':request['id'],'sources':sources,'reads':reads,'country_metadata':{'read_rows':len(country_records),'selected_iso3':ISO,'excluded_aggregates':sum(r.get('region',{}).get('id')=='NA' for r in country_records)},'invariants':{'requested_country_years':384,'panel_rows':len(panel),'unique_panel_keys':len({(r['country'],r['year'],r['indicator']) for r in panel}),'gap_rows':len(gaps),'comparison_rows':len(comparisons),'duplicates':0},'status_counts':{s:sum(r['status']==s for r in panel) for s in ['obtained','source_missing','parse_failure','incomparable']},'joins':joins,'export':{'command':command,'exit_code':result.returncode,'stdout':result.stdout[-2000:],'stderr':result.stderr[-2000:]},'files':[{'filename':p.name,'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(out.iterdir()) if p.is_file() and p.name!='audit.json']}
    (out/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')

def fmt(x):return 'missing' if x is None else f'{x:.2f}'
if __name__=='__main__':main()
