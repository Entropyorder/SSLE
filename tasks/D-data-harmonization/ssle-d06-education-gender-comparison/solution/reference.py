#!/usr/bin/python3
"""Rebuild the C07 research appendix exclusively from public World Bank snapshots."""
import csv, hashlib, json, math, os, subprocess, tempfile, time
from pathlib import Path
from datetime import datetime, timezone
import xlsxwriter
from docx import Document
from docx.shared import Inches, Pt

ROOT=Path('/app/materials/material'); OUT=Path('/app/out')
CODES=['BGD','BRA','COL','EGY','ETH','IND','IDN','KEN','MEX','NPL','NGA','PAK','PER','PHL','ZAF','VNM']
IND=['SE.SEC.ENRR.FE','SE.SEC.ENRR.MA','SE.SEC.ENRR','SP.POP.TOTL']
NOTES=[
('Identity','Secondary gross enrollment ratio (% gross), not completion or net enrollment.','meta_SE.SEC.ENRR.FE.json'),
('Denominator','Gross enrollment = enrolled students regardless of age / population of the official secondary-school age group * 100. Over-age and under-age enrollment permits values above 100.','meta_SE.SEC.ENRR.FE.json'),
('Official total','Official total is retained separately. Do not simply average female and male rates: sex-specific school-age population denominators are unavailable; total cannot be reconstructed.','meta_SE.SEC.ENRR.json'),
('Calculations','Difference = female - male in percentage points; ratio = female / male, dimensionless, only with both values valid and male nonzero.','wb_SE.SEC.ENRR.FE.json'),
('Calendar','The snapshot gives annual labels, not country-specific school-year start dates. School years need not start on the same day in all countries; no common opening date can be inferred.','meta_SE.SEC.ENRR.json'),
('Endpoints','No interpolation, extrapolation or imputation. Display 2000 and 2023 as observed or missing. Nearest joint valid year minimizes absolute distance; ties choose earlier year; retain actual year.','wb_SE.SEC.ENRR.MA.json'),
('Population','Total population is contextual only, not the official secondary-school-age population denominator and never used to reconstruct gross rates.','meta_SP.POP.TOTL.json'),
('Coverage','All calculations retain the joint valid country-year set and n. No charts are used; result tables explicitly identify their country-year membership.','wb_SE.SEC.ENRR.FE.json'),
('Revision','Only this retrieval snapshot is available; no older release files exist here. No cross-release revision comparison or revision series is claimed.','source_manifest.json'),
('Interpretation','A high gross rate does not imply all school-age children are enrolled. It is not attendance, completion, learning, or evidence of a causal gender effect.','meta_SE.SEC.ENRR.json'),
('Status','obtained = finite nonnegative original value; source_missing = absent record or null value; parse_failure = invalid numerical field; incomparable = negative rate. No such failures are silently replaced.','request.json'),
('Methods','No research threshold or sample eligibility beyond valid nonnegative observations and the stated ratio guard. Sensitivity: endpoint-only and nearest-joint-year tables are both shown without replacing endpoints.','request.json'),
('Provenance','Official World Development Indicators observations, primarily UNESCO UIS for enrollment; not a new survey or a real client commission. Preserve any supplied observation status; do not relabel modeled data as primary measurements.','meta_SE.SEC.ENRR.FE.json')]

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def valid(v):return type(v) in (float,int) and math.isfinite(v) and v>=0

def main():
    started=datetime.now(timezone.utc).isoformat(); t0=time.monotonic(); OUT.mkdir(parents=True,exist_ok=True)
    request=json.loads((ROOT/'request.json').read_text()); assert request['id']=='C07'
    manifest=json.loads((ROOT/'source_manifest.json').read_text()); src=[]; hashes={}; reads={}
    originals=ROOT/'originals'; country_rows=json.loads((originals/'wb_countries.json').read_text())[1]
    countries={r['id']:r for r in country_rows}
    assert all(c in countries and countries[c]['region']['id']!='NA' for c in CODES)
    for f in manifest['files']:
        p=originals/f['filename']; h=digest(p); assert h==f['sha256'],p
        hashes[p.name]=h
        src.append({'filename':p.name,'url':f['upstream_url'],'retrieved_at_utc':f['retrieved_at_utc'],'sha256':h,'purpose':'country identity' if p.name=='wb_countries.json' else ('definition and provenance' if p.name.startswith('meta') else 'observations'),'attachment':str(p)})
    maps={}; metas={}; panel=[]
    for indicator in IND:
        meta=json.loads((originals/('meta_'+indicator+'.json')).read_text())[1][0]
        assert meta['id']==indicator; metas[indicator]=meta
        if indicator!='SP.POP.TOTL':assert 'secondary' in meta['name'].lower() and 'gross' in meta['name'].lower()
        file='wb_'+indicator+'.json'; data=json.loads((originals/file).read_text()); mapping={}
        for i,r in enumerate(data[1]):
            if r['countryiso3code'] in CODES and 2000<=int(r['date'])<=2023:
                assert r['indicator']['id']==indicator
                k=(r['countryiso3code'],int(r['date'])); assert k not in mapping,('duplicate',k)
                mapping[k]=(r,i)
        maps[indicator]=mapping
        reads[file]={'read_rows':len(data[1]),'non_null':sum(r['value'] is not None for r in data[1]),'selected_records':len(mapping),'excluded_records':len(data[1])-len(mapping),'duplicate_selected_keys':0,'lastupdated':data[0].get('lastupdated')}
        for c in CODES:
            for year in range(2000,2024):
                entry=mapping.get((c,year)); r,i=entry if entry else ({},None); v=r.get('value')
                status=('source_missing' if v is None else ('obtained' if valid(v) else ('incomparable' if type(v) in (float,int) and v<0 else 'parse_failure')))
                panel.append({'country':c,'country_name':countries[c]['name'],'country_iso2':countries[c]['iso2Code'],'year':year,'indicator':indicator,'indicator_name':meta['name'],'raw_value':v,'value':v if valid(v) else None,'unit':'persons' if indicator=='SP.POP.TOTL' else '% gross','record_exists':bool(entry),'status':status,'missing_reason':('' if status=='obtained' else ('absent source record' if not entry else 'null source value' if v is None else status)),'obs_status':r.get('obs_status',''),'decimal':r.get('decimal'),'source_file':file,'source_index':i,'source_locator':f'$[1][{i}]' if i is not None else 'absent','raw_key':f"{r.get('country',{}).get('id','')}|{r.get('date','')}|{r.get('indicator',{}).get('id','')}"})
    lookup={(r['country'],r['year'],r['indicator']):r for r in panel}
    gaps=[]
    for c in CODES:
        for y in range(2000,2024):
            f,m,total,pop=[lookup[c,y,k]['value'] for k in IND]; joint=f is not None and m is not None
            gaps.append({'country':c,'year':y,'female':f,'male':m,'official_total':total,'population_context_only':pop,'gap_pp':f-m if joint else None,'ratio':f/m if joint and m!=0 else None,'joint_valid':joint,'valid_n':int(joint),'gap_unit':'percentage points','ratio_unit':'dimensionless','gap_reason':'' if joint else 'female or male missing/invalid','ratio_reason':'' if joint and m!=0 else 'male zero' if joint and m==0 else 'female or male missing/invalid','calculation':'female - male; female / male only when joint_valid and male != 0','input_keys':f'{c}|{y}|SE.SEC.ENRR.FE;{c}|{y}|SE.SEC.ENRR.MA'})
    selected=[]
    for c in CODES:
        available=[r for r in gaps if r['country']==c and r['joint_valid']]
        for target in (2000,2023):
            endpoint=next(r for r in gaps if r['country']==c and r['year']==target)
            nearest=min(available,key=lambda r:(abs(r['year']-target),r['year'])) if available else None
            for kind,r in [('endpoint',endpoint),('nearest_joint_valid',nearest)]:
                selected.append({'country':c,'target_year':target,'selection':kind,'actual_year':r['year'] if r else None,'female':r['female'] if r else None,'male':r['male'] if r else None,'gap_pp':r['gap_pp'] if r else None,'ratio':r['ratio'] if r else None,'valid_n':r['valid_n'] if r else 0,'reason':r['gap_reason'] if r else 'no joint valid year','rule':'min(abs(actual_year-target_year)), then earlier; endpoint never replaced','unit':'female/male % gross; gap percentage points; ratio dimensionless'})
    fields=list(panel[0])
    with (OUT/'clean_data.csv').open('w',newline='') as handle:
        w=csv.DictWriter(handle,fieldnames=fields);w.writeheader();w.writerows(panel)
    book=xlsxwriter.Workbook(OUT/'secondary_enrolment.xlsx',{'strings_to_formulas':False,'strings_to_urls':False})
    header=book.add_format({'bold':True,'bg_color':'#DCE6F1','text_wrap':True}); num=book.add_format({'num_format':'0.000000'}); wrap=book.add_format({'text_wrap':True,'valign':'top'})
    def sheet(name,rows):
        ws=book.add_worksheet(name);keys=list(rows[0]);ws.write_row(0,0,keys,header)
        for ri,row in enumerate(rows,1):
            for ci,k in enumerate(keys):
                v=row.get(k)
                if v is not None:ws.write(ri,ci,v,num if type(v) is float else None)
        ws.freeze_panes(1,0);ws.autofilter(0,0,len(rows),len(keys)-1);ws.set_column(0,len(keys)-1,20);ws.set_row(0,32)
        return ws
    readme=[{'topic':'Scope','explanation':'16 countries: '+', '.join(CODES)+'; 2000–2023 inclusive. Long panel country/year/indicator, 1536 domain rows; gaps country/year, 384 rows.','source':'request.json'}]
    readme += [{'topic':a,'explanation':b,'source':c} for a,b,c in NOTES]
    readme += [{'topic':'Reproduction','explanation':'Run /app/submission/run.sh from the offline image. /app/materials inputs are read-only; /app/out is rebuilt. source_index is zero-based in the second JSON array. Raw values and clean values remain separate; blanks mean not computable, not zero. Panel columns and GenderGap input_keys trace calculations.','source':'/app/submission/analysis.py'}, {'topic':'Version','explanation':'Snapshot source retrieval dates and file digests in Sources; no historical revision comparison.','source':'material/source_manifest.json'}]
    ws=sheet('ReadMe',readme);ws.set_column(1,1,110,wrap)
    sheet('Panel',panel)
    definitions=[{'indicator':k,'name':v['name'],'definition':v['sourceNote'],'organization':v['sourceOrganization'],'unit':'persons' if k=='SP.POP.TOTL' else '% gross','source':'meta_'+k+'.json','valid_n':sum(r['value'] is not None for r in panel if r['indicator']==k),'missing_n':sum(r['value'] is None for r in panel if r['indicator']==k)} for k,v in metas.items()]
    definitions += [{'indicator':a,'name':a,'definition':b,'source':c} for a,b,c in NOTES]
    definitions += [{'indicator':r['indicator'],'name':r['country']+' '+str(r['year']),'definition':'Observed gross enrollment above 100, retained without capping; see official age-group definition above.','unit':'% gross','value':r['value'],'source':r['source_file']+':'+r['source_locator'],'valid_n':1} for r in panel if r['indicator']!='SP.POP.TOTL' and r['value'] is not None and r['value']>100]
    # Include optional fields in a stable union so actual over-100 values are visible.
    keys=list(dict.fromkeys(k for r in definitions for k in r));definitions=[{k:r.get(k) for k in keys} for r in definitions]
    sheet('DefinitionEvidence',definitions)
    gw=sheet('GenderGap',gaps)
    # Cached values make formulas auditable without requiring spreadsheet recalculation.
    for row,r in enumerate(gaps,1):
        excel=row+1
        if r['joint_valid']:gw.write_formula(row,6,f'=C{excel}-D{excel}',num,r['gap_pp'])
        if r['ratio'] is not None:gw.write_formula(row,7,f'=C{excel}/D{excel}',num,r['ratio'])
    sheet('SelectedYears',selected)
    sheet('Coverage',[{k:r[k] for k in ['country','year','indicator','record_exists','status','missing_reason','source_file','source_index']}|{'value_valid':r['value'] is not None,'gap_eligible':next(g['joint_valid'] for g in gaps if g['country']==r['country'] and g['year']==r['year']),'ratio_eligible':next(g['ratio'] is not None for g in gaps if g['country']==r['country'] and g['year']==r['year'])} for r in panel])
    sw=sheet('Sources',src)
    for i,r in enumerate(src,1):sw.write_url(i,5,'external:'+r['attachment'],string=r['attachment'])
    book.close()
    doc=Document();sec=doc.sections[0];sec.top_margin=sec.bottom_margin=Inches(.65);sec.left_margin=sec.right_margin=Inches(.65)
    doc.styles['Normal'].font.name='DejaVu Sans';doc.styles['Normal'].font.size=Pt(9)
    doc.add_heading('Secondary gross enrollment: gender gaps, 2000–2023',0)
    doc.add_paragraph('Research question: how do female and male secondary gross enrollment rates differ across the sixteen specified countries, and what comparisons can the snapshot support? This benchmark research assignment is not an actual client commission or a newly collected survey.')
    for a,b,c in NOTES:doc.add_heading(a,2);doc.add_paragraph(b+' Source: '+c+'.')
    joint=[g for g in gaps if g['joint_valid']]
    doc.add_heading('Cleaning, joins and inclusion',1)
    doc.add_paragraph(f'Read all four observation arrays and all five metadata/code files, checked hashes against source_manifest.json. Select country identity from the country code table; keep only the 16 named non-aggregate countries and years 2000–2023. Each indicator is unique by ISO3/year. Left join onto 1536 requested indicator rows (384 country-years); retain nulls and absence separately. {len(joint)} of 384 country-years are jointly valid. No imputation, rate capping, averaging of sexes, or population-based reconstruction is performed. The long CSV and Panel preserve status, raw keys and zero-based source-array locations. Source missing, parse failure and incomparable statuses are distinct. See audit.json for observed counts, excluded records and invariants.')
    def result_table(title,rows,cols):
        doc.add_heading(title,1);table=doc.add_table(rows=1, cols=len(cols));table.style='Light Shading Accent 1'
        for cell,col in zip(table.rows[0].cells,cols):cell.text=col[1]
        for r in rows:
            cells=table.add_row().cells
            for cell,(k,_) in zip(cells,cols):
                v=r.get(k);cell.text='missing' if v is None else (f'{v:.3f}' if type(v) is float else str(v))
        doc.add_paragraph('Membership: each displayed ISO3 and actual year identifies the country-year; valid n=1 for each joint-valid row and 0 otherwise. Missing values are not zero. Female/male rates are % gross, gap is percentage points, ratio is dimensionless. Source: wb_SE.SEC.ENRR.FE.json and wb_SE.SEC.ENRR.MA.json; keyed Panel and GenderGap contain exact values and locations.')
    end=[g for g in gaps if g['year']==2023]
    result_table('Table 1. Exact 2023 endpoints (not substituted)',end,[('country','ISO3'),('year','Year'),('female','Female %'),('male','Male %'),('gap_pp','Gap pp'),('ratio','F/M')])
    nearest=[r for r in selected if r['target_year']==2023 and r['selection']=='nearest_joint_valid']
    result_table('Table 2. Nearest joint-valid comparison to 2023',nearest,[('country','ISO3'),('actual_year','Actual year'),('female','Female %'),('male','Male %'),('gap_pp','Gap pp'),('ratio','F/M')])
    doc.add_heading('Findings and limits',1)
    if joint:
        low=min(joint,key=lambda g:g['gap_pp']);high=max(joint,key=lambda g:g['gap_pp'])
        doc.add_paragraph(f'Across the complete joint-valid set (n={len(joint)}), the lowest female-minus-male gap is {low["gap_pp"]:.3f} pp in {low["country"]} {low["year"]}; the highest is {high["gap_pp"]:.3f} pp in {high["country"]} {high["year"]}. This describes observed gross rates, not causal effects or enrollment probabilities. Exact country-year membership is GenderGap filtered to joint_valid=true.')
    over=[r for r in panel if r['indicator']!='SP.POP.TOTL' and r['value'] is not None and r['value']>100]
    if over:
        r=over[0];doc.add_paragraph(f'A real uncapped example is {r["country"]} {r["year"]}, {r["indicator"]}: {r["value"]:.6f}% gross ({r["source_file"]}, {r["source_locator"]}). All {len(over)} over-100 indicator observations are listed in DefinitionEvidence. Age-independent enrollment in the numerator explains why these need not be errors.')
    doc.add_paragraph('Endpoint and nearest-year tables are sensitivity views, not comparable common-year replacements. Differences in availability and country school systems limit cross-country inference. This snapshot cannot answer individual attendance, completion, school-age universal participation, causal drivers, country opening dates, or historical data revisions. No unavailable denominators or missing years are invented.')
    doc.add_heading('File-by-file sources and retrieval versions',1)
    for r in src:doc.add_paragraph(f'{r["filename"]} — {r["purpose"]}. World Bank official API: {r["url"]}. Retrieved {r["retrieved_at_utc"]}. SHA-256 {r["sha256"]}.')
    doc.save(OUT/'research_note.docx')
    (OUT/'research_note.pdf').unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(prefix='c07-lo-') as profile:
        cmd=['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf','--outdir',str(OUT),str(OUT/'research_note.docx')]
        p=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
    if p.returncode or not (OUT/'research_note.pdf').exists():raise RuntimeError(str((cmd,p.returncode,p.stdout,p.stderr)))
    statuses={s:sum(r['status']==s for r in panel) for s in ['obtained','source_missing','parse_failure','incomparable']}
    audit={'started_at_utc':started,'finished_at_utc':datetime.now(timezone.utc).isoformat(),'elapsed_sec':time.monotonic()-t0,'command':'/app/submission/run.sh','source_hashes':hashes,'reads':reads,'domain_countries':CODES,'domain_years':[2000,2023],'panel_rows':len(panel),'unique_panel_keys':len(lookup),'country_year_rows':len(gaps),'joint_valid_n':len(joint),'statuses':statuses,'join_invariants':{'domain_equals_panel':len(panel)==16*24*4,'unique_keys':len(lookup)==len(panel),'gap_domain':len(gaps)==384,'no_duplicate_selected_source_keys':True,'status_sum':sum(statuses.values())==len(panel)},'conversion':{'command':cmd,'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr},'files':[{'filename':f.name,'bytes':f.stat().st_size,'sha256':digest(f)} for f in sorted(OUT.iterdir()) if f.is_file() and f.name!='audit.json']}
    (OUT/'audit.json').write_text(json.dumps(audit,indent=2,allow_nan=False))

if __name__=='__main__':main()
