#!/usr/bin/python3
"""Rebuild the energy audit from the supplied Eurostat JSON-stat snapshot."""
import argparse, csv, datetime, hashlib, itertools, json, math, os, pathlib, subprocess, tempfile, time
import xlsxwriter
from docx import Document
from docx.shared import Inches, Pt

NAME='full_eu_nrg_bal_c.json'

def category(label):
    s=label.lower()
    if 'transformation input' in s: return 'Transformation input'
    if 'transformation output' in s: return 'Transformation output'
    if 'final consumption' in s or 'final energy consumption' in s: return 'Final consumption'
    if 'statistical difference' in s: return 'Statistical differences'
    if any(x in s for x in ['production','imports','exports','stock changes','change in stock','available','supply','bunkers']): return 'Supply / availability'
    return 'Other account; retain separately'

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--materials',default=os.environ.get('MATERIALS','/app/materials'))
    ap.add_argument('--out',default=os.environ.get('OUT','/app/out'))
    args=ap.parse_args(); start=time.time()
    root=pathlib.Path(args.materials); out=pathlib.Path(args.out); out.mkdir(parents=True,exist_ok=True)
    src=root/'material/originals'; d=json.loads((src/NAME).read_text()); manifest=json.loads((root/'material/source_manifest.json').read_text())
    ids=d['id']; dims=d['dimension']; sizes=d['size']
    codes={k:[p[0] for p in sorted(dims[k]['category']['index'].items(),key=lambda x:x[1])] for k in ids}
    labels={k:dims[k]['category']['label'] for k in ids}
    values=d.get('value',{}); flags=d.get('status',{})
    def item(obj,i): return obj[i] if isinstance(obj,list) and i<len(obj) else obj.get(str(i)) if isinstance(obj,dict) else None
    rows=[]; bykey={}; nvalid=0
    headers=ids+['source_index','source_present','raw_value','value','flag','quality','eligible','gap_reason','source_file','source_locator','flow_label','account','siec_label','fuel_role']
    for idx,coord in enumerate(itertools.product(*(codes[k] for k in ids))):
        rec=dict(zip(ids,coord)); raw=item(values,idx); flag=item(flags,idx)
        present=(str(idx) in values) if isinstance(values,dict) else idx<len(values)
        valid=isinstance(raw,(int,float)) and not isinstance(raw,bool) and math.isfinite(raw)
        state='obtained' if valid else 'source_missing' if raw is None else 'parse_failure'
        role='Aggregate (overlaps all components)' if rec['siec']=='TOTAL' else 'Secondary energy carrier; source mix not identified' if rec['siec'] in ['E7000','H8000'] else 'Fuel/source group, not a leaf or exhaustive primary-only mix'
        rec.update(source_index=idx,source_present=present,raw_value=raw,value=raw if valid else None,flag=flag,quality=state,eligible=valid,gap_reason='' if valid else 'Absent/null sparse source index' if state=='source_missing' else 'Non-numeric or nonfinite original',source_file=NAME,source_locator=f'{NAME}#/value/{idx}',flow_label=labels['nrg_bal'][rec['nrg_bal']],account=category(labels['nrg_bal'][rec['nrg_bal']]),siec_label=labels['siec'][rec['siec']],fuel_role=role)
        rows.append(rec); bykey[(rec['nrg_bal'],rec['siec'],rec['geo'],rec['time'])]=rec; nvalid+=valid
    with (out/'clean_data.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=headers); w.writeheader(); w.writerows(rows)
    # Label-driven selection of top-level accounts; children retained in AllFlows only.
    wanted=['primary production','imports','exports','change in stock','gross available energy','gross inland consumption','total energy supply','available for final consumption','final consumption','final consumption - energy use','final consumption - non-energy use','final energy consumption','transformation input - energy use','transformation input - non-energy use','transformation output','statistical differences']
    selected=[k for k in codes['nrg_bal'] if labels['nrg_bal'][k].lower() in wanted]
    def find(*text): return next((k for k in codes['nrg_bal'] if labels['nrg_bal'][k].lower() in text),None)
    fc=find('final consumption - energy use'); fe=find('final consumption - energy use','final energy consumption'); fn=find('final consumption - non-energy use'); sd=find('statistical differences'); supply=find('gross available energy','gross inland consumption')
    sectors=[find('final consumption - industry sector - energy use'),find('final consumption - transport sector - energy use'),find('final consumption - other sectors - energy use')]
    notes=[
        ('Scope','Germany DE; France FR; Italy IT; Spain ES; Poland PL; Netherlands NL; 2015-2023; annual; KTOE.'),
        ('Analysis unit','One freq/nrg_bal/siec/unit/geo/time cell. All 142 flows and all seven requested fuel categories retained.'),
        ('Units','KTOE = thousand tonnes of oil equivalent; energy, not tonnes of fuel or MWh. No conversions.'),
        ('Snapshot',f"{d.get('label')} | updated {d.get('updated')} | one release snapshot; no historical revision comparison."),
        ('Missingness','obtained, source_missing, parse_failure are source states. not_comparable applies to derived changes/shares, not invented source rows. Zero is valid. Blank is not zero; source_present and flag distinguish sparse null/absent.'),
        ('Fuel classification','TOTAL is the official aggregate. Solid fossil fuels, natural gas, oil excluding biofuel, renewables/biofuels are separate source groups, not leaf fuels. Electricity and heat are secondary carriers. No sum of these seven codes: overlap with TOTAL and incomplete primary-source coverage (e.g. nuclear is not a separate selected group).'),
        ('No double counting','Parent and child flow rows are never summed together. SelectedAccounts shows each account independently; transformation input/output are not independent additions to final consumption. No cross-flow or cross-fuel grand total.'),
        ('Negative values','All signed original values preserved. Exports are outward flows, not an extra use to add to final consumption. Stock changes are signed movements, not negative demand; exact sign conventions for a physical supply equation are not established by the supplied overview. No clipping or inferred sign reversal.'),
        ('Balance evidence','The supplied methodology HTML links questionnaires/manuals but does not contain a full energy-balance identity. Physical supply-use closure is not computable from this evidence; no external linked document is treated as downloaded. A diagnostic final-energy sector partition uses the actual labels industry, transport and other sectors, not a physical supply-use equation. Available for final consumption is not relabeled as total consumption.'),
        ('Partition formula','Diagnostic = final energy use - industry energy use - transport energy use - other sectors energy use for identical country/year/fuel/unit; missing any operand => not computable. These are disjoint sector labels at the same account level. Cached formulas link AllFlows. Reported statistical differences remain separate source observations, never used to force this residual to zero.'),
        ('Comparisons','AnnualChanges compares consecutive years of identical flow/fuel/country/KTOE. Absolute=current-previous; percent=100*(current/previous-1), undefined for missing/zero previous. 2015 has no 2014 baseline.'),
        ('Shares and identifiability','FuelShares uses final energy use only: each non-TOTAL group / official same-account TOTAL. These are separate non-exhaustive fuel ratios, not shares of electricity sources or primary energy. No normalization to force 100%. Electricity source mix cannot be inferred from E7000.'),
        ('Sensitivity','No thresholds, imputation or exclusions of valid flags. Compare absolute with relative annual changes; zero baselines suppress only relative changes. Energy-only final consumption is the main result; SelectedAccounts retains available-for-final and non-energy accounts as scope sensitivity. Fuel ratios are diagnostic only; all-fuel official TOTAL is the main result.'),
        ('Reproduce','bash /app/submission/run.sh (offline). Raw inputs read-only. clean_data.csv and Coverage contain the full request domain, not only observations. Sources links locate original attachments.'),
        ('Audit use','Filter scientific keys. AllFlows source index is zero-based JSON-stat row-major, time fastest. BalanceChecks formulas explicitly link AllFlows value cells; cached values available on opening. No hidden external workbook dependencies.'),
    ]
    wb=xlsxwriter.Workbook(str(out/'energy_balance_audit.xlsx')); wb.set_properties({'title':'Eurostat energy balance audit','comments':'Official snapshot; no synthetic observations'})
    num=wb.add_format({'num_format':'0.000'}); title=wb.add_format({'bold':True,'bg_color':'#DCE6F1','text_wrap':True}); wrap=wb.add_format({'text_wrap':True,'valign':'top'})
    sheets={}; maps={}
    def sheet(name,cols,data):
        ws=wb.add_worksheet(name); sheets[name]=ws; ws.freeze_panes(1,0); ws.write_row(0,0,cols,title)
        ws.set_column(0,len(cols)-1,18); ws.set_row(0,32)
        for r,row in enumerate(data,1):
            for c,v in enumerate(row):
                if v is not None: ws.write(r,c,v,num if isinstance(v,(int,float)) and not isinstance(v,bool) else None)
        ws.autofilter(0,0,max(1,len(data)),len(cols)-1); return ws
    sheet('ReadMe',['Topic','Explanation'],notes).set_column(1,1,120,wrap)
    sheet('AllFlows',headers,[[r[k] for k in headers] for r in rows]); valcol=xlsxwriter.utility.xl_col_to_name(headers.index('value'))
    cell={k:f"AllFlows!{valcol}{r['source_index']+2}" for k,r in bykey.items()}
    dictionary=[]
    for flow in codes['nrg_bal']:
        rr=[r for r in rows if r['nrg_bal']==flow]; count=sum(r['eligible'] for r in rr)
        dictionary.append([flow,labels['nrg_bal'][flow],category(labels['nrg_bal'][flow]),'Label-driven classification; no hierarchical summing','KTOE',count,len(rr)-count,f'{NAME}#/dimension/nrg_bal/category/label/{flow}'])
    sheet('FlowDictionary',['nrg_bal','label','account','basis','unit','valid_n','missing_n','source_locator'],dictionary).set_column(1,3,48)
    sheet('SelectedAccounts',headers,[[r[k] for k in headers] for r in rows if r['nrg_bal'] in selected])
    sheet('Coverage',ids+['source_index','source_present','eligible','quality','gap_reason','flag','source_locator'],[[r[k] for k in ids+['source_index','source_present','eligible','quality','gap_reason','flag','source_locator']] for r in rows])
    sheet('FuelDictionary',['siec','label','role','aggregation_rule','unit'],[[f,labels['siec'][f],next(r['fuel_role'] for r in rows if r['siec']==f),'Do not add TOTAL to components; no exhaustive primary mix','KTOE'] for f in codes['siec']])
    bdata=[]; formulas=[]
    for f,g,t in itertools.product(codes['siec'],codes['geo'],codes['time']):
        keys=[(flow,f,g,t) for flow in [fe]+sectors]; operands=[bykey.get(k,{}).get('value') for k in keys]; ready=all(v is not None for v in operands)
        refs=[cell.get(k) for k in keys]; reported=bykey.get((sd,f,g,t),{}).get('value'); residual=operands[0]-sum(operands[1:]) if ready else None
        r=len(bdata)+1
        bdata.append([g,int(t),f,'KTOE','Final energy sector partition (not full physical closure)',*operands,residual,reported,sum(x is not None for x in operands),4-sum(x is not None for x in operands),'obtained' if ready else 'not_comparable: missing partition operands','Full physical closure not computable: attached overview has no identity', '; '.join(x or 'absent account' for x in refs)])
        if ready: formulas.append((r,9,'='+refs[0]+'-'+refs[1]+'-'+refs[2]+'-'+refs[3],residual))
    ws=sheet('BalanceChecks',['geo','time','siec','unit','diagnostic','energy_use','industry_energy_use','transport_energy_use','other_energy_use','residual','reported_statistical_difference','valid_n','missing_n','eligibility','physical_balance_gap','source_cells'],bdata)
    for r,c,formula,value in formulas: ws.write_formula(r,c,formula,num,value)
    changes=[]; changeform=[]; shares=[]; shareform=[]
    for flow,f,g,t in itertools.product(selected,codes['siec'],codes['geo'],codes['time']):
        cur=bykey[(flow,f,g,t)]; prev=bykey.get((flow,f,g,str(int(t)-1))); cv=cur['value']; pv=prev['value'] if prev else None; ok=cv is not None and pv is not None
        delta=cv-pv if ok else None; pct=100*(cv/pv-1) if ok and pv!=0 else None; r=len(changes)+1
        changes.append([g,int(t),flow,f,'KTOE',pv,cv,delta,pct,'obtained' if ok else 'not_comparable: no valid previous/current year','Relative change undefined if missing or zero previous',cell[(flow,f,g,t)]])
        if ok:
            a=cell[(flow,f,g,t)]; b=cell[(flow,f,g,str(int(t)-1))]; changeform.append((r,7,f'={a}-{b}',delta))
            if pv!=0: changeform.append((r,8,f'=100*({a}/{b}-1)',pct))
    ws=sheet('AnnualChanges',['geo','time','nrg_bal','siec','unit','previous','current','absolute_change','percent_change','eligibility','relative_gap','source_cell'],changes)
    for r,c,formula,value in changeform: ws.write_formula(r,c,formula,num,value)
    if fe:
        for f,g,t in itertools.product([f for f in codes['siec'] if f!='TOTAL'],codes['geo'],codes['time']):
            a=bykey[(fe,f,g,t)]['value']; b=bykey[(fe,'TOTAL',g,t)]['value']; ratio=a/b if a is not None and b is not None and b!=0 else None; r=len(shares)+1
            shares.append([g,int(t),fe,f,'KTOE',a,b,ratio,'obtained' if ratio is not None else 'not_comparable: zero/missing denominator or numerator','Non-exhaustive same-level fuel ratio; not electricity-source share'])
            if ratio is not None: shareform.append((r,7,f'={cell[(fe,f,g,t)]}/{cell[(fe,"TOTAL",g,t)]}',ratio))
    ws=sheet('FuelShares',['geo','time','nrg_bal','siec','unit','numerator','official_TOTAL','ratio','eligibility','interpretation'],shares)
    for r,c,formula,value in shareform: ws.write_formula(r,c,formula,num,value)
    sources=[]; hashes={}
    for m in manifest['files']:
        p=src/m['filename']; h=hashlib.sha256(p.read_bytes()).hexdigest(); hashes[p.name]=h
        sources.append([m['filename'],m['upstream_url'],m['retrieved_at_utc'],h,'Source values and dimension labels' if p.suffix=='.json' else 'Attached official overview; external linked documents not assumed available',str(p)])
    ws=sheet('Sources',['filename','official_url','retrieved_at_utc','sha256','use','attachment'],sources)
    for i,row in enumerate(sources,1): ws.write_url(i,5,'external:'+row[5],string=row[0])
    wb.close()
    # A compact, editable report with two actual tables; the PDF is exported from this DOCX.
    doc=Document(); sec=doc.sections[0]; sec.top_margin=sec.bottom_margin=Inches(.65)
    normal=doc.styles['Normal']; normal.font.name='DejaVu Sans'; normal.font.size=Pt(10)
    doc.add_heading('Energy balance audit: supply, transformation and final consumption',0)
    doc.add_paragraph('Germany, France, Italy, Spain, Poland and Netherlands | 2015-2023 | KTOE')
    doc.add_heading('Question, sources and method',1)
    doc.add_paragraph(f'What do the official energy accounts show, without double counting flows or fuels? The supplied Eurostat Complete energy balances snapshot was decoded across {len(rows):,} requested cells, with {nvalid:,} finite observations and {len(rows)-nvalid:,} missing/invalid cells. This is an official secondary statistical snapshot, not new survey responses or first-hand measurements. Flagged official observations retain their flags and are not replaced by model simulations.')
    doc.add_paragraph('Scientific key: annual frequency, balance flow, fuel group, KTOE, country and year. JSON-stat row-major indexes (time fastest) link every clean row to its original value. No filtering of numeric zero, negative values or flags; no uncontrolled joins or imputation. All requested cells are in Coverage and clean_data.csv. Each numeric observation joins to exactly one dimension key and one label.')
    doc.add_heading('Table 1. Final energy use (KTOE), matched annual accounts',1)
    def val(flow,g,t,f='TOTAL'): return bykey.get((flow,f,g,str(t)),{}).get('value')
    def fmt(v): return 'Missing' if v is None else f'{v:,.3f}'
    table=doc.add_table(rows=1,cols=4); table.style='Light Shading Accent 1'
    for c,s in zip(table.rows[0].cells,['Country','2015 KTOE','2023 KTOE','Change KTOE']): c.text=s
    results=[]
    for g in codes['geo']:
        a=val(fe,g,2015); b=val(fe,g,2023); diff=b-a if a is not None and b is not None else None; results.append((g,a,b,diff))
        for c,s in zip(table.add_row().cells,[labels['geo'][g],fmt(a),fmt(b),fmt(diff)]): c.text=s
    doc.add_paragraph('Source: full_eu_nrg_bal_c.json, nrg_bal='+str(fe)+', siec=TOTAL, unit=KTOE. Change = 2023 minus 2015; unlike annual changes it spans eight years. No per-capita or cross-country pooled denominator is used.')
    doc.add_heading('Table 2. Distinct 2023 accounts (KTOE); not additive',1)
    table=doc.add_table(rows=1,cols=4); table.style='Light Shading Accent 1'
    for c,s in zip(table.rows[0].cells,['Country','Supply KTOE','Final use KTOE','Stat. diff. KTOE']): c.text=s
    for g in codes['geo']:
        for c,s in zip(table.add_row().cells,[labels['geo'][g],fmt(val(supply,g,2023)),fmt(val(fe,g,2023)),fmt(val(sd,g,2023))]): c.text=s
    doc.add_paragraph(f'Source: same JSON, siec=TOTAL; supply={supply}, final energy use={fe}, statistical differences={sd}. Missing means absent/invalid source, never a statistical difference or assumed zero. Transformation input and output are retained separately in SelectedAccounts and AllFlows, not added as extra final use.')
    doc.add_heading('Findings and sensitivity',1)
    for g,a,b,delta in results:
        if delta is not None: doc.add_paragraph(f'{labels["geo"][g]}: final energy use changed by {fmt(delta)} KTOE between 2015 and 2023 ({fmt(a)} to {fmt(b)} KTOE). This describes accounting levels, not a causal policy effect.')
    doc.add_paragraph('The principal result is official TOTAL at one account level. FuelShares shows six separate final-energy-use fuel ratios to official TOTAL, never a sum including TOTAL. These selected groups do not establish an exhaustive primary-energy mix: electricity and heat are secondary carriers, and electricity-source attribution is not identifiable from aggregate electricity. No threshold was selected. Sensitivity: retain available-for-final and non-energy accounts beside energy-only use; compare absolute with percentage changes and suppress only undefined zero-baseline percentages. Flag inclusion does not change original values.')
    doc.add_heading('Balance evidence and limitations',1)
    doc.add_paragraph(notes[8][1]); doc.add_paragraph(notes[9][1]); doc.add_paragraph(notes[7][1])
    doc.add_paragraph('Reported statistical differences are distinct from sparse missing components and diagnostic residuals. Blank components never become zero or balancing adjustments. A label-supported final-energy sector partition is a diagnostic only. No historical revision analysis is possible from one snapshot. No measured household responses, electricity generation mix, causality or complete physical closure is claimed. All results retain KTOE; no conversion to fuel tonnes or MWh.')
    doc.add_heading('Reproduction and itemized sources',1)
    doc.add_paragraph('Run bash /app/submission/run.sh offline. The workbook contains all required audit sheets, plus annual changes, fuel dictionary and diagnostic fuel ratios; formulas link original flow cells with cached values. audit.json records hashes, actual read counts, uniqueness, source-state totals and execution timings. Full clean data are not truncated.')
    for row in sources: doc.add_paragraph(f'{row[0]} | {row[1]} | Retrieved {row[2]} | SHA-256 {row[3]} | {row[4]}')
    doc.save(str(out/'research_note.docx'))
    with tempfile.TemporaryDirectory(prefix='energy-lo-') as profile:
        cmd=['libreoffice','-env:UserInstallation=file://'+profile,'--headless','--convert-to','pdf','--outdir',str(out),str(out/'research_note.docx')]
        run=subprocess.run(cmd,capture_output=True,text=True,timeout=100)
        if run.returncode or not (out/'research_note.pdf').exists(): raise RuntimeError(f'PDF export failed: {run.returncode} {run.stdout} {run.stderr}')
    audit={'source_hashes':hashes,'read_count':len(rows),'non_null_observations':nvalid,'missing_cells':len(rows)-nvalid,'dimensions':dict(zip(ids,sizes)),'unique_scientific_keys':len(bykey),'source_states':{s:sum(r['quality']==s for r in rows) for s in ['obtained','source_missing','parse_failure']},'not_comparable':'derived rows with missing operands or zero denominator only','invariants':{'full_domain':len(rows)==math.prod(sizes),'one_to_one_dimension_join':len(bykey)==len(rows),'no_observation_imputation':True,'no_cross_flow_fuel_total':True},'selected_accounts':{k:labels['nrg_bal'][k] for k in selected},'execution':{'command':'bash /app/submission/run.sh','started_utc':datetime.datetime.fromtimestamp(start,datetime.timezone.utc).isoformat(),'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'elapsed_seconds':time.time()-start,'pdf_command':cmd,'pdf_exit_code':run.returncode,'pdf_stdout':run.stdout[-2000:],'pdf_stderr':run.stderr[-2000:]},'files':[p.name for p in sorted(out.iterdir()) if p.is_file()]+['audit.json']}
    (out/'audit.json').write_text(json.dumps(audit,indent=2))
    print(json.dumps({'requested_cells':len(rows),'observations':nvalid,'out':str(out)}))

if __name__=='__main__': main()
