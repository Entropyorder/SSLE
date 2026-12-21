#!/usr/bin/python3
"""Offline reconstruction of the requested World Bank WASH snapshot."""
import argparse, csv, datetime, hashlib, json, math, os, pathlib, subprocess, sys, tempfile
import xlsxwriter
from docx import Document
from docx.shared import Inches, Pt

COUNTRIES = 'BGD BRA COL EGY ETH IND IDN KEN MEX NPL NGA PAK PER PHL ZAF VNM'.split()
CODES = ['SH.H2O.BASW.ZS','SH.H2O.SMDW.ZS','SH.STA.BASS.ZS','SP.POP.TOTL']
LABELS = ['At least basic drinking water','Safely managed drinking water','At least basic sanitation','Population']
FIXED = [2000,2010,2020,2023]

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def mean(x): return sum(x)/len(x) if x else None
def text(x): return 'missing' if x is None else (f'{x:.3f}' if isinstance(x,float) else str(x))

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--materials',default='/app/materials'); ap.add_argument('--out',default='/app/out'); args=ap.parse_args()
    started=datetime.datetime.now(datetime.timezone.utc).isoformat()
    root=pathlib.Path(args.materials)/'material'; original=root/'originals'; out=pathlib.Path(args.out); out.mkdir(parents=True,exist_ok=True)
    request=json.loads((root/'request.json').read_text())
    manifest=json.loads((root/'source_manifest.json').read_text())['files']
    sources=[]
    for f in manifest:
        p=original/f['filename']; actual=sha(p)
        if actual!=f['sha256']: raise ValueError('Source hash changed: '+p.name)
        sources.append({'filename':p.name,'url':f['upstream_url'],'retrieved_at':f['retrieved_at_utc'],'sha256':actual,'bytes':p.stat().st_size,'purpose':'Country codes' if p.name=='wb_countries.json' else ('Definition' if p.name.startswith('meta_') else 'Observation')})
    countrymeta={c['id']:c for c in json.loads((original/'wb_countries.json').read_text())[1]}
    for c in COUNTRIES:
        if c not in countrymeta or countrymeta[c]['region']['id']=='NA': raise ValueError('Invalid country '+c)
    records={}; stats={}; meta={}; status_counts={}; rows=[]; panel=[]; gaps=[]; anomalies=[]
    for code in CODES:
        meta[code]=json.loads((original/('meta_'+code+'.json')).read_text())[1][0]
        if meta[code]['id']!=code: raise ValueError('Metadata indicator mismatch')
        data=json.loads((original/('wb_'+code+'.json')).read_text())[1]
        index={}; excluded=0
        for i,r in enumerate(data):
            if r['indicator']['id']!=code: raise ValueError('Indicator mismatch')
            k=(r['countryiso3code'],int(r['date']))
            if k[0] not in COUNTRIES or not 2000<=k[1]<=2023: excluded+=1; continue
            if k in index: raise ValueError('Duplicate country-year '+str(k))
            index[k]=(r,i)
        records[code]=index
        stats[code]={'read':len(data),'non_null_all':sum(r['value'] is not None for r in data),'included_records':len(index),'excluded_records':excluded,'duplicate_keys':0}
    for c in COUNTRIES:
        for year in range(2000,2024):
            values=[]; rr=[]
            for code in CODES:
                found=records[code].get((c,year)); r,ix=found if found else ({},None); raw=r.get('value')
                status='source_missing' if raw is None else 'obtained'; val=None
                if raw is not None:
                    try:
                        val=float(raw)
                        if not math.isfinite(val): raise ValueError('Non-finite')
                        if (code!=CODES[3] and not 0<=val<=100) or (code==CODES[3] and val<0): status='incomparable'; val=None
                    except (ValueError,TypeError): status='parse_failure'; val=None
                status_counts[status]=status_counts.get(status,0)+1
                item={'country_iso3':c,'country_name':countrymeta[c]['name'],'year':year,'indicator':code,'raw_value':raw,'value':val,'status':status,'source_status':r.get('obs_status',''),'decimal':r.get('decimal'),'source_file':'wb_'+code+'.json','source_index':ix,'record_key':f'{c}|{year}|{code}','unit':'people' if code==CODES[3] else '% of population','valid_n':int(val is not None),'gap_n':int(val is None)}
                rows.append(item); rr.append(item); values.append(val)
            basic,safe,san,pop=values; common=all(x is not None for x in values[:3])
            ladder=None if basic is None or safe is None else safe<=basic
            panel.append({'country_iso3':c,'country_name':countrymeta[c]['name'],'year':year,'basic_water_pct':basic,'safe_water_pct':safe,'basic_sanitation_pct':san,'population':pop,'common_valid':common,'ladder_ok':ladder,'valid_n':sum(v is not None for v in values[:3]),'gap_n':sum(v is None for v in values[:3]),'unit':'% of population; population in people','source_keys':'; '.join(r['record_key'] for r in rr)})
            for i,code in enumerate(CODES[:3]):
                v=values[i]; deficit=None if v is None else 100-v; people=None if deficit is None or pop is None else deficit*pop/100
                gaps.append({'country_iso3':c,'year':year,'indicator':code,'coverage_pct':v,'population':pop,'gap_pp':deficit,'gap_people':people,'estimate_type':'derived estimate','unit':'percentage points; people','formula':'gap_pp=100-coverage_pct; gap_people=gap_pp*population/100','source_key':rr[i]['record_key'],'population_key':rr[3]['record_key'],'source_file':rr[i]['source_file'],'source_index':rr[i]['source_index'],'population_source_index':rr[3]['source_index'],'status':rr[i]['status'],'valid_n':int(people is not None),'gap_n':int(people is None)})
            anomalies.append({'country_iso3':c,'year':year,'kind':'hierarchy_check','basic_water_pct':basic,'safe_water_pct':safe,'difference_pp':None if basic is None or safe is None else basic-safe,'result':'not_comparable' if ladder is None else ('pass' if ladder else 'violation'),'unit':'percentage points','rule':'safe_water_pct <= basic_water_pct; original values retained','source_keys':rr[0]['record_key']+'; '+rr[1]['record_key']})
            for r in rr:
                if r['status']!='obtained': anomalies.append({'country_iso3':c,'year':year,'kind':r['indicator']+': '+r['status'],'basic_water_pct':basic,'safe_water_pct':safe,'difference_pp':None,'result':r['status'],'unit':r['unit'],'rule':'Missing is not zero, not substituted','source_keys':r['record_key']})
    with (out/'clean_data.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    coverage=[]; comparisons=[]
    for year in range(2000,2024):
        ps=[p for p in panel if p['year']==year]; common=[p for p in ps if p['common_valid']]
        for i,key in enumerate(['basic_water_pct','safe_water_pct','basic_sanitation_pct']):
            full=[p for p in ps if p[key] is not None]
            for subset,valid in [('indicator_full',full),('common_three',common)]:
                totalpop=sum(p['population'] for p in valid if p['population'] is not None)
                weighted=sum(p[key]*p['population'] for p in valid if p['population'] is not None)/totalpop if totalpop else None
                item={'year':year,'indicator':CODES[i],'subset':subset,'requested_n':16,'valid_n':len(valid),'gap_n':16-len(valid),'mean_pct':mean([p[key] for p in valid]),'population_weighted_pct':weighted,'unit':'% of population; unweighted country mean','country_keys':';'.join(p['country_iso3'] for p in valid),'fixed_comparison_year':year in FIXED,'basis':'Country means, not regional pooled observations; common requires all three services'}
                coverage.append(item)
                if year in FIXED: comparisons.append(item)
    changes=[]
    for c in COUNTRIES:
        for i,key in enumerate(['basic_water_pct','safe_water_pct','basic_sanitation_pct']):
            for start,end in [(2000,2010),(2010,2020),(2020,2023),(2000,2023)]:
                a=next(p[key] for p in panel if p['country_iso3']==c and p['year']==start); b=next(p[key] for p in panel if p['country_iso3']==c and p['year']==end)
                changes.append({'country_iso3':c,'indicator':CODES[i],'start_year':start,'end_year':end,'start_pct':a,'end_pct':b,'change_pp':None if a is None or b is None else b-a,'relative_change_percent':None if a is None or b is None or a==0 else 100*(b-a)/a,'formula':'change_pp=end_pct-start_pct; relative_change_percent=100*(end_pct-start_pct)/start_pct; missing/zero baseline => undefined relative change','unit':'percentage points; percent change'})
    cross=[]
    for i,code in enumerate(CODES):
        valid=sum(r['value'] is not None for r in rows if r['indicator']==code)
        cross.append({'indicator':code,'name':meta[code]['name'],'definition':meta[code]['sourceNote'],'denominator':'Total population; midyear population level' if i==3 else 'Total population, not households or users of improved services','unit':'people' if i==3 else '% of population','source_organization':meta[code]['sourceOrganization'],'source_file':'meta_'+code+'.json','valid_n':valid,'gap_n':384-valid,'field':'value; countryiso3code; date'})
    readme=[
        {'topic':'Scope','explanation':'16 named countries, 2000–2023 inclusive; country-year-indicator records. Domain 384 country-years, 1536 requested values; aggregates excluded. Original values are official snapshot estimates, not a newly collected survey.'},
        {'topic':'Units and constructs','explanation':'Basic drinking water: improved source with round-trip collection <=30 minutes, including safely managed users. Safely managed drinking water additionally on premises, available when needed and free from contamination. Basic sanitation: improved facilities not shared with other households; distinct construct, not water.'},
        {'topic':'Missing states','explanation':'obtained = valid source value; source_missing = null or absent original record; parse_failure = failed numeric parse; incomparable = out-of-range/invalid domain. Missing cells remain blank, never zero or filled from basic water.'},
        {'topic':'Derivation','explanation':'Coverage percent uses total population denominator. ServiceGaps gap_pp=100-coverage_pct and gap_people=(100-coverage_pct)*population/100 in people, a derived estimate, not a count of surveyed individuals. Source keys/indexes refer to zero-based original JSON second-array records. Gap values are not rounded before computation.'},
        {'topic':'Cell audit','explanation':'ServicesPanel contains original inputs by country/year; ServiceGaps contains exact input coverage_pct/population and source indexes. Each gap uses those named columns. Changes states both formulas and endpoints. CoverageMatrix mean_pct=sum(valid country percentages)/valid_n; population_weighted_pct=sum(pct*population)/sum(population) on the SAME selected subset.'},
        {'topic':'Comparison and sensitivity','explanation':'FixedYears separates 2000, 2010, 2020, 2023. indicator_full uses every valid observation for that indicator; common_three requires all three services. Country means are unweighted descriptive summaries; population-weighted sensitivity is shown, not a substitute for matched country-level comparison.'},
        {'topic':'Limits','explanation':'Descriptive associations are not causal effects: no evidence that sanitation investment caused health improvement. No health outcome or investment series supplied. No historical release comparison possible without older snapshots; missing safely managed data does not imply absence of service.'},
        {'topic':'Reproduction/version','explanation':'Run /app/submission/run.sh offline; source hashes and retrieval dates are in Sources/audit.json. This is the supplied 2026-11-17 snapshot, years 2000–2023. Empty cells mean not calculable; zero is only a genuine numeric zero. All calculations are executed by the submitted source.'}
    ]
    book=xlsxwriter.Workbook(str(out/'wash_service_levels.xlsx'))
    head=book.add_format({'bold':True,'bg_color':'#17365D','font_color':'white','text_wrap':True}); wrap=book.add_format({'text_wrap':True,'valign':'top'}); number=book.add_format({'num_format':'0.000000'})
    def sheet(name,items):
        ws=book.add_worksheet(name); keys=list(items[0]); ws.freeze_panes(1,0); ws.autofilter(0,0,len(items),len(keys)-1); ws.set_row(0,32); ws.set_column(0,len(keys)-1,20)
        for j,k in enumerate(keys): ws.write(0,j,k,head)
        for r,item in enumerate(items,1):
            for j,k in enumerate(keys):
                v=item.get(k)
                if v is None: continue
                ws.write(r,j,v,number if isinstance(v,float) else wrap)
        if name in ['ReadMe','DefinitionCrosswalk']: ws.set_column(1,3,65); [ws.set_row(i,115) for i in range(1,len(items)+1)]
        if name=='Sources':
            for i,item in enumerate(items,1): ws.write_url(i,len(keys),'file:///app/materials/material/originals/'+item['filename'],string=item['filename'])
            ws.write(0,len(keys),'attachment',head)
    for name,data in [('ReadMe',readme),('ServicesPanel',panel),('DefinitionCrosswalk',cross),('ServiceGaps',gaps),('CoverageMatrix',coverage),('Anomalies',anomalies),('Sources',sources),('FixedYears',comparisons),('Changes',changes)]: sheet(name,data)
    book.close()
    doc=Document(); sec=doc.sections[0]; sec.top_margin=Inches(.65); sec.bottom_margin=Inches(.65); sec.left_margin=Inches(.65); sec.right_margin=Inches(.65)
    doc.styles['Normal'].font.name='DejaVu Sans'; doc.styles['Normal'].font.size=Pt(9)
    doc.add_heading('Drinking water and sanitation: service levels',0)
    doc.add_paragraph('Research brief | 16 countries | 2000–2023 | supplied World Bank snapshot')
    doc.add_heading('Question, definitions and sources',1)
    doc.add_paragraph('How do at least basic drinking water, safely managed drinking water and at least basic sanitation differ in coverage? This benchmark work order is not an actual client commission. World Bank API records and WHO/UNICEF JMP definitions are secondary official estimates, not newly collected survey responses. The denominator for all three service percentages is total population.')
    for item in cross[:3]: doc.add_heading(item['name'],2); doc.add_paragraph(item['definition']); doc.add_paragraph('Source: '+item['source_file']+'; '+item['source_organization'])
    doc.add_heading('Domain, cleaning and analytical choices',1)
    doc.add_paragraph('Countries: '+', '.join(countrymeta[c]['name']+' ('+c+')' for c in COUNTRIES)+'. Complete 16 x 24 = 384 country-years; four indicators yield 1536 requested values. Retain original country/date/indicator keys, values, status and JSON indexes. Every indicator has a unique country-year key. Country aggregates are excluded using the country code table. No input is modified. Numeric parsing and range validation distinguish obtained, source_missing, parse_failure and incomparable. Missing is never zero or a basic-water substitution. All derived estimates use matching national annual population, without intermediate rounding.')
    doc.add_paragraph('Descriptive country means are unweighted; population-weighted sensitivity appears in the workbook. Common-three comparisons use only countries with all three service values in the same year. The indicator-full denominator differs and must not be treated as matched coverage. Changes are percentage points (end-start), versus relative percent change (end-start)/start*100; missing endpoints and a zero relative-change baseline are undefined. No unpublished threshold is applied.')
    doc.add_heading('Table 1. Fixed-year coverage and gaps (countries; denominator 16)',1)
    table=doc.add_table(rows=1,cols=5); table.style='Light Shading Accent 1'
    for cell,s in zip(table.rows[0].cells,['Year','Basic water n','Safe water n','Sanitation n','Common n']): cell.text=s
    for y in FIXED:
        ps=[p for p in panel if p['year']==y]; ns=[sum(p[k] is not None for p in ps) for k in ['basic_water_pct','safe_water_pct','basic_sanitation_pct']]; cn=sum(p['common_valid'] for p in ps)
        for cell,s in zip(table.add_row().cells,[y,*ns,cn]): cell.text=str(s)
    doc.add_heading('Table 2. Fixed-year means (% of population; unweighted countries)',1)
    table=doc.add_table(rows=1,cols=5); table.style='Light Shading Accent 1'
    for cell,s in zip(table.rows[0].cells,['Year','Service','Subset','Valid n','Mean (%)']): cell.text=s
    for x in comparisons:
        for cell,s in zip(table.add_row().cells,[x['year'],LABELS[CODES.index(x['indicator'])],x['subset'],x['valid_n'],text(x['mean_pct'])]): cell.text=str(s)
    missing_safe=sum(r['value'] is None for r in rows if r['indicator']==CODES[1]); unmatched=sum(not p['common_valid'] for p in panel); missing_people=sum(g['gap_people'] is None for g in gaps); violations=sum(a['result']=='violation' for a in anomalies)
    doc.add_heading('Findings and actual gaps',1)
    doc.add_paragraph(f'Safely managed water observations are missing for {missing_safe} of 384 country-years. This is an information gap, not zero service. Common-three comparison excludes {unmatched} of 384 country-years, a comparability gap. Derived service-gap headcounts cannot be calculated for {missing_people} of 1152 service-country-years; these are a derived-estimate availability gap. These three related gaps have different units and denominators and are not independent causes. Hierarchy violations observed: {violations}; checks preserve both original inputs and do not truncate values.')
    for i,code in enumerate(CODES[:3]):
        a=next(x for x in comparisons if x['year']==2000 and x['indicator']==code and x['subset']=='indicator_full'); b=next(x for x in comparisons if x['year']==2023 and x['indicator']==code and x['subset']=='indicator_full')
        doc.add_paragraph(f'{LABELS[i]}: indicator-full country mean {text(a["mean_pct"])}% in 2000 (n={a["valid_n"]}) and {text(b["mean_pct"])}% in 2023 (n={b["valid_n"]}). These changing-coverage means are not a matched-country causal trend. See common_three and population-weighted sensitivity in CoverageMatrix.')
    doc.add_heading('Limitations and unanswered questions',1)
    doc.add_paragraph('Basic sanitation is not basic drinking water. Safely managed water is not a synonym for basic water: location, availability and contamination conditions matter. Associations do not establish causal effects; these inputs cannot show that sanitation investment caused health improvement. National percentages conceal subnational inequality and sampling/model uncertainty. No older release is supplied, so historical revisions cannot be assessed. Missing source data must not be interpolated or presented as absent service. The difference between basic and safely managed water is descriptive; it is not a count of unsafe individual households.')
    doc.add_heading('Source inventory and reproducibility',1)
    for s in sources: doc.add_paragraph(s['filename']+' | '+s['url']+' | retrieved '+s['retrieved_at']+' | SHA-256 '+s['sha256'])
    doc.add_paragraph('Workbook formulas are explicit named-column script formulas with retained numerical inputs and source row indexes; all displayed derived values are calculated, not formula placeholders. Rebuild all outputs offline with /app/submission/run.sh. audit.json records actual source counts, exclusions, join checks, execution and produced files.')
    doc.save(out/'research_note.docx')
    with tempfile.TemporaryDirectory(prefix='wash-lo-') as profile:
        cmd=['libreoffice','-env:UserInstallation=file://'+profile,'--headless','--convert-to','pdf','--outdir',str(out),str(out/'research_note.docx')]
        p=subprocess.run(cmd,text=True,capture_output=True,timeout=100)
        if p.returncode or not (out/'research_note.pdf').exists(): raise RuntimeError(str(cmd)+' '+str(p.returncode)+' '+p.stdout+' '+p.stderr)
    files=[{'filename':p.name,'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(out.iterdir()) if p.is_file() and p.name!='audit.json']
    audit={'started_at':started,'finished_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'command':sys.argv,'source_files':sources,'read_counts':stats,'status_counts':status_counts,'join':{'requested_country_years':384,'requested_values':1536,'panel_rows':len(panel),'clean_rows':len(rows),'unique_keys':len({r['record_key'] for r in rows}),'one_to_one':True,'aggregates_included':0},'aggregation':{'method':'unweighted country means and population-weighted sensitivity, same selected subset','common_country_years':sum(p['common_valid'] for p in panel),'missing_safe':missing_safe,'missing_derived_people':missing_people,'hierarchy_violations':violations},'execution':{'pdf_command':cmd,'returncode':p.returncode,'stdout':p.stdout,'stderr':p.stderr},'files':files,'request_id':request['id']}
    (out/'audit.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False))

if __name__=='__main__': main()
