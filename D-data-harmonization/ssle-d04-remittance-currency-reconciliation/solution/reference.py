#!/usr/bin/python3
"""Rebuild the requested snapshot study from official inputs only."""
import argparse, collections, csv, datetime, hashlib, json, math, os, pathlib, subprocess, tempfile, time
import xlsxwriter
from docx import Document
from docx.shared import Inches, Pt

CODES=['BGD','BRA','COL','EGY','ETH','IND','IDN','KEN','MEX','NPL','NGA','PAK','PER','PHL','ZAF','VNM']
INDICATORS={'amount':'BX.TRF.PWKR.CD.DT','official_ratio':'BX.TRF.PWKR.DT.GD.ZS','gdp':'NY.GDP.MKTP.CD','population':'SP.POP.TOTL'}
UNITS={'amount':'current USD','official_ratio':'% GDP','gdp':'current USD','population':'persons'}
def load(path): return json.loads(path.read_text())
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(); p.add_argument('--materials',default='/app/materials'); p.add_argument('--out',default='/app/out'); a=p.parse_args()
    started=datetime.datetime.now(datetime.timezone.utc).isoformat(); tick=time.monotonic()
    root=pathlib.Path(a.materials)/'material'; orig=root/'originals'; out=pathlib.Path(a.out); out.mkdir(parents=True,exist_ok=True)
    request=load(root/'request.json'); manifest=load(root/'source_manifest.json')
    countries={c['id']:c for c in load(orig/'wb_countries.json')[1]}
    assert all(c in countries and countries[c]['region']['value']!='Aggregates' for c in CODES)
    datasets={}; metadata={}; ledger={}; hashes={f.name:digest(f) for f in sorted(orig.glob('*.json'))}
    for label,indicator in INDICATORS.items():
        meta=load(orig/('meta_'+indicator+'.json'))[1][0]; assert meta['id']==indicator; metadata[label]=meta
        data=load(orig/('wb_'+indicator+'.json')); rows=data[1]; idx={}
        for i,r in enumerate(rows):
            assert r['indicator']['id']==indicator
            key=(r['countryiso3code'],int(r['date']))
            if key[0] in CODES and 2000<=key[1]<=2023:
                if key in idx: raise ValueError('Duplicate key '+str(key))
                idx[key]=(r,i)
        datasets[label]=idx
        ledger[label]={'read':len(rows),'selected':len(idx),'excluded':len(rows)-len(idx),'lastupdated':data[0].get('lastupdated')}
    panel=[]; wide=[]
    for code in CODES:
        for year in range(2000,2024):
            row={'iso3':code,'country':countries[code]['name'],'year':year}
            for label,indicator in INDICATORS.items():
                found=datasets[label].get((code,year)); r,loc=found if found else ({},None); raw=r.get('value'); status='obtained'
                if not found or raw is None: value=None; status='source_missing'
                elif not isinstance(raw,(int,float)) or not math.isfinite(raw): value=None; status='parse_failure'
                elif raw<0: value=None; status='not_comparable'
                else: value=raw
                source='wb_'+indicator+'.json'; locator=f'{source}#/1/{loc}' if found else source+'#absent:'+code+':'+str(year)
                row[label]=value; row[label+'_raw']=raw; row[label+'_status']=status; row[label+'_source']=locator
                panel.append([code,countries[code]['name'],year,indicator,raw,value,UNITS[label],status,locator,r.get('country',{}).get('id',''),r.get('obs_status',''),r.get('decimal','')])
            amount,gdp,pop,official=[row[k] for k in ['amount','gdp','population','official_ratio']]
            row['recalculated_ratio']=amount/gdp*100 if amount is not None and gdp is not None and gdp>0 else None
            row['residual_pp']=row['recalculated_ratio']-official if row['recalculated_ratio'] is not None and official is not None else None
            row['per_capita']=amount/pop if amount is not None and pop is not None and pop>0 else None
            row['ratio_reason']='obtained' if row['recalculated_ratio'] is not None else ('gdp_zero' if gdp==0 else 'amount_or_gdp_'+row['amount_status']+'_'+row['gdp_status'])
            row['per_capita_reason']='obtained' if row['per_capita'] is not None else ('population_zero' if pop==0 else 'amount_or_population_'+row['amount_status']+'_'+row['population_status'])
            wide.append(row)
    rankings=[]
    for year in range(2000,2024):
        yr=[r for r in wide if r['year']==year]
        for kind,field,unit in [('dependency','official_ratio','% GDP'),('amount','amount','current USD')]:
            eligible=sorted([r for r in yr if r[field] is not None],key=lambda r:(-r[field],r['iso3']))
            members=','.join(sorted(r['iso3'] for r in eligible)); n=len(eligible)
            for r in yr:
                value=r[field]; rank=1+sum(x[field]>value for x in eligible) if value is not None else None
                rankings.append([r['iso3'],r['country'],year,kind,value,rank,n,members,unit,r[field+'_status'],r[field+'_source']])
                r[kind+'_rank']=rank; r[kind+'_n']=n; r[kind+'_members']=members
    with (out/'clean_data.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(wide[0])); w.writeheader(); w.writerows(wide)
    book=xlsxwriter.Workbook(out/'remittances_reconciliation.xlsx'); header=book.add_format({'bold':True,'bg_color':'#DDEBF7','text_wrap':True}); num=book.add_format({'num_format':'0.0000000000'}); sheets={}
    def sheet(name,heads,rows):
        s=book.add_worksheet(name); sheets[name]=s; s.freeze_panes(1,0); s.autofilter(0,0,max(1,len(rows)),len(heads)-1); s.write_row(0,0,heads,header); s.set_column(0,len(heads)-1,22); s.set_row(0,32)
        for i,row in enumerate(rows,1):
            for j,v in enumerate(row):
                if isinstance(v,float): s.write_number(i,j,v,num)
                elif v is not None: s.write(i,j,v)
        return s
    notes=[['Scope','16 named countries, 2000–2023 inclusive; 384 country-years; no aggregates.'],['Unit of analysis','country-year; Panel has four indicator rows per country-year.'],['Definitions',metadata['amount']['sourceNote']],['Definition boundary','Personal transfers plus compensation of employees; not all cross-border capital flows.'],['Units','Amount and GDP: current USD, not constant prices. Per capita: current USD/person. Official share and recalculation: percent GDP. Residual: percentage points.'],['Formula','RatioRecalculation E=100*C/D (GDP>0); G=E-F; PerCapita E=C/D (population>0). Blank means not computable, never zero imputation.'],['Status codes','obtained; source_missing (absent record or API null); parse_failure (invalid/nonfinite); not_comparable (negative value). GDP/population zero retained; division suppressed.'],['Ranking choice','Annual competition ranks (1 + count strictly greater); ties share rank, ISO3 only sorts display. Dependency ranks use official % GDP, amount ranks use current USD.'],['Sensitivity','Compare official dependency rank with recalculated share in RatioRecalculation; report amount ranking separately. No trimming, winsorisation, threshold or imputation.'],['Interpretation','Nominal USD changes are not real purchasing-power growth. Residuals are not evidence of causal effects or demonstrated revisions. No old vintage is supplied.'],['Provenance','World Bank WDI API snapshot; see Sources for URLs, retrieval timestamps and exact hashes; retained original keys and JSON pointers in Panel.'],['Rebuild','/app/submission/run.sh; defaults /app/materials -> /app/out; --materials and --out permit independent local rebuild.'],['Version',started],['Coverage',json.dumps(ledger,sort_keys=True)],['Selection','ISO3 identified using wb_countries.json and region != Aggregates; metadata IDs, names and sourceNote checked before using records.']]
    sheet('ReadMe',['topic','description'],notes).set_column(1,1,115)
    sheet('Panel',['iso3','country','year','indicator','raw_value','clean_value','unit','status','source_locator','country_id','obs_status','decimal'],panel)
    rr=[]; pc=[]
    for r in wide:
        rr.append([r['iso3'],r['year'],r['amount'],r['gdp'],r['recalculated_ratio'],r['official_ratio'],r['residual_pp'],'percent GDP / residual pp',r['ratio_reason'],r['amount_source'],r['gdp_source'],r['official_ratio_source'],sum(x['recalculated_ratio'] is not None for x in wide if x['year']==r['year'])])
        pc.append([r['iso3'],r['year'],r['amount'],r['population'],r['per_capita'],'current USD/person',r['per_capita_reason'],r['amount_source'],r['population_source'],sum(x['per_capita'] is not None for x in wide if x['year']==r['year'])])
    rs=sheet('RatioRecalculation',['iso3','year','amount','gdp','recalculated_ratio','official_ratio','residual_pp','unit','status','amount_source','gdp_source','official_ratio_source','valid_n'],rr)
    ps=sheet('PerCapita',['iso3','year','amount','population','per_capita','unit','status','amount_source','population_source','valid_n'],pc)
    for i,r in enumerate(wide,2):
        if r['recalculated_ratio'] is not None: rs.write_formula(i-1,4,f'=C{i}/D{i}*100',num,r['recalculated_ratio'])
        if r['residual_pp'] is not None: rs.write_formula(i-1,6,f'=E{i}-F{i}',num,r['residual_pp'])
        if r['per_capita'] is not None: ps.write_formula(i-1,4,f'=C{i}/D{i}',num,r['per_capita'])
    sheet('CountryRanking',['iso3','country','year','kind','value','rank','valid_n','valid_members','unit','status','source_locator'],rankings)
    sheet('Discrepancies',['iso3','year','amount','gdp','recalculated_ratio','official_ratio','residual_pp','unit','status','amount_source','gdp_source','official_ratio_source','valid_n'],rr)
    srcrows=[]
    for f in manifest['files']:
        srcrows.append([f['filename'],f['upstream_url'],f['retrieved_at_utc'],hashes[f['filename']],'metadata/selection' if f['filename'].startswith('meta_') or f['filename']=='wb_countries.json' else 'observations','file://'+str(orig/f['filename'])])
    ss=sheet('Sources',['filename','official_url','retrieved_at_utc','sha256','purpose','attachment'],srcrows)
    for i,row in enumerate(srcrows,1): ss.write_url(i,5,row[5],string=row[0])
    book.close()
    doc=Document(); sec=doc.sections[0]; sec.top_margin=sec.bottom_margin=Inches(.65); sec.left_margin=sec.right_margin=Inches(.65); doc.styles['Normal'].font.size=Pt(10)
    doc.add_heading('Personal remittances: reconciliation and dependency',0)
    for title,text in [('Question and scope',notes[0][1]+' We compare dependency (% GDP), nominal amounts and per-person receipts.'),('Definitions and sources',metadata['amount']['sourceNote']+' These are WDI official statistical observations and estimates, not a new household survey. GDP is GDP (current US$); population is total same-year population.'),('Cleaning and inclusion','Selected by official country ISO3 codes after excluding Aggregates. Four independent indicators are left-joined to all 384 requested country-years. Raw keys, values, status codes and source pointers are retained in Panel. '+notes[6][1]),('Methods',notes[4][1]+' '+notes[5][1]+' '+notes[7][1]),('Interpretation and limits',notes[9][1]+' No historical release comparison, exchange-rate decomposition or causal identification is possible. High dependency observations are retained unchanged. Official and recalculated shares may differ because sources or definitions differ; this snapshot cannot identify why.')]:
        doc.add_heading(title,1); doc.add_paragraph(text)
    latest=[r for r in wide if r['year']==2023]
    for kind,field,unit in [('dependency','official_ratio','% GDP'),('amount','amount','current USD')]:
        doc.add_page_break(); doc.add_heading('2023 '+kind+' ranking',1)
        vals=sorted([r for r in latest if r[field] is not None],key=lambda r:(-r[field],r['iso3']))
        doc.add_paragraph('Valid n='+str(len(vals))+'; eligible countries: '+','.join(sorted(r['iso3'] for r in vals))+'. Missing countries are unranked. Source: CountryRanking rows for 2023 and kind='+kind+'.')
        table=doc.add_table(rows=1, cols=4); table.style='Light Shading Accent 1'
        for cell,t in zip(table.rows[0].cells,['Country','Rank',unit,'Workbook reference']): cell.text=t
        for r in vals:
            rankrow=next(i+2 for i,x in enumerate(rankings) if x[0]==r['iso3'] and x[2]==2023 and x[3]==kind)
            cells=table.add_row().cells
            for cell,t in zip(cells,[r['iso3'],str(r[kind+'_rank']),f'{r[field]:.6f}',f'CountryRanking!E{rankrow}:F{rankrow}']): cell.text=t
        if vals: doc.add_paragraph(f"Highest {kind}: {vals[0]['country']} ({vals[0][field]:.6f} {unit}); this ordering is not interchangeable with the other measure.")
    doc.add_page_break(); doc.add_heading('Reconciliation findings and sensitivity',1)
    residuals=[r for r in wide if r['residual_pp'] is not None]
    if residuals:
        worst=max(residuals,key=lambda r:abs(r['residual_pp'])); idx=wide.index(worst)+2
        doc.add_paragraph(f"{len(residuals)} computable same-year residuals. Largest absolute residual: {worst['iso3']} {worst['year']}, signed {worst['residual_pp']:.10f} percentage points (RatioRecalculation!G{idx}). Amounts were not modified to force agreement.")
    changes=0
    for year in range(2000,2024):
        yr=[r for r in wide if r['year']==year and r['recalculated_ratio'] is not None and r['official_ratio'] is not None]
        for r in yr:
            if sum(x['official_ratio']>r['official_ratio'] for x in yr)!=sum(x['recalculated_ratio']>r['recalculated_ratio'] for x in yr): changes+=1
    doc.add_paragraph(f'Sensitivity to using recalculated rather than official share: {changes} country-year ranks differ on the common valid domain. No eligibility threshold is introduced. Full precision values and inputs are in the workbook.')
    doc.add_heading('Coverage and audit',1)
    for label in INDICATORS:
        counts=dict(collections.Counter(r[label+'_status'] for r in wide)); doc.add_paragraph(label+': '+json.dumps(counts)+'. Read/selected/excluded: '+json.dumps(ledger[label]))
    doc.add_heading('Sources (nine original files)',1)
    for f in manifest['files']:
        doc.add_paragraph(f['filename']+'; '+f['upstream_url']+'; retrieved '+f['retrieved_at_utc']+'; SHA-256 '+hashes[f['filename']])
    doc.save(out/'research_note.docx')
    with tempfile.TemporaryDirectory(prefix='remittance-lo-') as profile:
        cmd=['libreoffice','-env:UserInstallation=file://'+profile,'--headless','--convert-to','pdf','--outdir',str(out),str(out/'research_note.docx')]
        result=subprocess.run(cmd,text=True,capture_output=True,timeout=90)
        if result.returncode or not (out/'research_note.pdf').exists(): raise RuntimeError(str(cmd)+' '+str(result.returncode)+' '+result.stdout+' '+result.stderr)
    audit={'started_utc':started,'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'elapsed_seconds':time.monotonic()-tick,'command':'run.sh --materials '+a.materials+' --out '+a.out,'request':request,'source_sha256':hashes,'ledger':ledger,'invariants':{'country_years':len(wide),'unique_keys':len({(r['iso3'],r['year']) for r in wide}),'panel_rows':len(panel),'join_fanout':1,'aggregates_selected':0},'status_counts':{k:dict(collections.Counter(r[k+'_status'] for r in wide)) for k in INDICATORS},'pdf_conversion':{'argv':cmd,'exit_code':result.returncode,'stdout':result.stdout,'stderr':result.stderr},'files':{f.name:{'sha256':digest(f),'bytes':f.stat().st_size} for f in out.iterdir() if f.is_file() and f.name!='audit.json'}}
    (out/'audit.json').write_text(json.dumps(audit,indent=2,allow_nan=False))
if __name__=='__main__': main()
