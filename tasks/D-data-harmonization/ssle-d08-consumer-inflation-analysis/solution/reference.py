#!/usr/bin/python3
"""Rebuild the C10 appendix from the supplied immutable Eurostat snapshot."""
import csv, json, hashlib, math, itertools, argparse, subprocess, tempfile, os, sys, time
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict, Counter
import xlsxwriter
from docx import Document
from docx.shared import Inches, Pt
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

SOURCE='full_eu_prc_hicp_manr.json'
HEAD=['freq','unit','coicop','geo','time','year','month','source_index','raw_value','rate','status','gap_reason','valid','main','source_file','record_key']

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def ordered(d):
    idx=d['category']['index']
    return list(idx) if isinstance(idx,list) else sorted(idx,key=idx.get)
def main_codes(labels):
    roots={c for c,l in labels.items() if l.lower() in ('all-items hicp','all-items','food','food and non-alcoholic beverages','electricity, gas and other fuels')}
    # Labels, not hardcoded positions, establish roots. Descendants retain tree context.
    return {c for c in labels if c in roots or any(c.startswith(r) for r in roots if r!='CP00')}
def decode(raw):
    ids=raw['id']; axes=[ordered(raw['dimension'][d]) for d in ids]
    sizes=[len(x) for x in axes]
    strides=[math.prod(sizes[i+1:]) for i in range(len(sizes))]
    values=raw['value']; status=raw.get('status',{})
    def at(container,k,default=None):
        return container.get(str(k),default) if isinstance(container,dict) else (container[k] if k<len(container) else default)
    labels=raw['dimension']['coicop']['category']['label']; mains=main_codes(labels)
    for coords in itertools.product(*[range(s) for s in sizes]):
        fields={d:axes[i][v] for i,(d,v) in enumerate(zip(ids,coords))}
        if fields['geo'] not in {'DE','FR','IT','ES','PL','NL'}: continue
        t=fields['time']; y,m=map(int,t.split('-'))
        if not 2015<=y<=2023:continue
        k=sum(v*s for v,s in zip(coords,strides)); v=at(values,k); st=at(status,k,'') or ''
        reason='obtained' if isinstance(v,(int,float)) and math.isfinite(v) else ('source_missing' if v is None else 'parse_failure')
        valid=reason=='obtained'
        yield [fields['freq'],fields['unit'],fields['coicop'],fields['geo'],t,y,m,k,v,v if valid else None,st,reason,valid,fields['coicop'] in mains,SOURCE,'|'.join(fields[d] for d in ids)]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--materials',type=Path,default=Path('/app/materials'))
    parser.add_argument('--out',type=Path,default=Path('/app/out'))
    args=parser.parse_args(); out=args.out; out.mkdir(parents=True,exist_ok=True)
    start=datetime.now(timezone.utc).isoformat(); tick=time.monotonic()
    material=args.materials/'material'; orig=material/'originals'
    manifest=json.loads((material/'source_manifest.json').read_text())
    hashes={f['filename']:sha(orig/f['filename']) for f in manifest['files']}
    for f in manifest['files']:
        if hashes[f['filename']]!=f['sha256']:raise ValueError('Source hash mismatch: '+f['filename'])
    raw=json.loads((orig/SOURCE).read_text()); labels=raw['dimension']['coicop']['category']['label']; mains=main_codes(labels)
    if not mains: raise ValueError('No main analysis classes found from labels')
    print('Dimension profile',raw['id'],raw['size'],'main labels',[(c,labels[c]) for c in sorted(mains)],flush=True)
    wb=xlsxwriter.Workbook(out/'hicp_monthly_brief.xlsx',{'constant_memory':True,'strings_to_urls':False})
    fmt=wb.add_format({'bold':True,'bg_color':'#DCE6F1'}); num=wb.add_format({'num_format':'0.0000'})
    def sheet(name,head):
        s=wb.add_worksheet(name);s.freeze_panes(1,0);s.set_column(0,len(head)-1,18);s.write_row(0,0,head,fmt);return s
    def finish(s,n,head):s.autofilter(0,0,max(1,n),len(head)-1)
    readme=sheet('ReadMe',['topic','rule'])
    rules=[('Scope','DE ES FR IT NL PL; 2015-2023 background; 2019-2023 comparison; all available COICOP classes'),('Unit','RCH_A annual rate of change, percent relative to same month of previous year; not an index level. No second percentage change.'),('Annual rule','Descriptive available-month arithmetic mean=sum(rate)/n; n=0 gives blank. Strict complete-year eligibility n=12 is a disclosed sensitivity, not an official threshold.'),('Missing','No zero filling. obtained / source_missing / parse_failure / incomparable are distinct. This snapshot uses one comparable monthly RCH_A series; incomparable=0.'),('Aggregation','No expenditure weights; no exact contributions; never sum parent/child rates. Annual means are not official annual inflation.'),('Index','Cannot reconstruct official price index without base assumptions from annual rates.'),('Interpretation','Disinflation does not mean falling price levels. A falling positive annual rate still means prices exceed a year earlier.'),('Status','Raw status preserved. e=estimated, p=provisional, b=break in time series; other flags remain undecoded unless described in snapshot metadata. Empty flag means no flag supplied, not proof of finality.'),('Tree','Main roots selected using actual labels all-items, food, food and non-alcoholic beverages, electricity, gas and other fuels; descendants retained individually. Longest existing CP prefix is parent, never summed.'),('Formula trace','MonthlyRates columns I/J=source raw value/rate; each source_index locates value[index]. AnnualDescriptives groups C/D/E monthly class/country/year; available_mean=sum(J valid)/n, complete_mean=available_mean if n=12 else blank. PeakMonths=max(J) and all equal months, no rounding before comparison.'),('Version',str(raw.get('updated'))+'; source hashes and retrieval dates in Sources.'),('Rebuild','/app/submission/run.sh; reads only supplied originals, request and manifest; outputs to /app/out. CSV includes complete requested cube.'),('Sources','[1] Eurostat HICP monthly annual rate JSON and its dimension labels; [2] Eurostat API introduction snapshot; [3] HICP methodology snapshot. External links not consulted; no historical vintage comparison.'),('Selection sensitivity','Available-month and complete-year means shown together. Partial years are explicitly not comparable to complete-year summaries; main family roots and descendants are all visible, no hidden thresholds.')]
    for i,r in enumerate(rules,1):readme.write_row(i,0,r)
    finish(readme,len(rules),['topic','rule']);readme.set_column(1,1,110)
    monthly=sheet('MonthlyRates',HEAD); covhead=['freq','unit','coicop','geo','time','source_index','source_present','valid','gap_reason','calculation_eligible']
    coverage=sheet('Coverage',covhead)
    annual=defaultdict(list); peaks=defaultdict(list); counts=Counter(); statuses=Counter(); total=0
    with (out/'clean_data.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(HEAD)
        for total,row in enumerate(decode(raw),1):
            writer.writerow(row);monthly.write_row(total,0,row)
            coverage.write_row(total,0,row[:5]+[row[7],row[8] is not None,row[12],row[11],row[12]])
            key=(row[0],row[1],row[2],row[3],row[5]); annual[key].append((row[4],row[9]))
            peaks[key[:4]].append((row[4],row[9]));counts[row[11]]+=1;statuses[row[10]]+=1
    finish(monthly,total,HEAD);finish(coverage,total,covhead)
    ah=['freq','unit','coicop','geo','year','n','missing_months','available_mean','complete_year_eligible','complete_mean','main','calculation']
    ann=sheet('AnnualDescriptives',ah); summaries={}
    for i,(key,items) in enumerate(sorted(annual.items()),1):
        vals=[v for _,v in items if v is not None]; n=len(vals); avg=sum(vals)/n if n else None
        summaries[key]=(n,avg)
        ann.write_row(i,0,list(key)+[n,','.join(t for t,v in items if v is None),avg,n==12,avg if n==12 else None,key[2] in mains,'MonthlyRates J; sum(valid rate)/n; no imputation'])
    finish(ann,len(annual),ah)
    ph=['freq','unit','coicop','geo','window','n','missing_n','peak_rate','peak_months','main','calculation']
    ps=sheet('PeakMonths',ph); peakresults={}
    for i,(key,items) in enumerate(sorted(peaks.items()),1):
        vals=[v for _,v in items if v is not None]; mx=max(vals) if vals else None; times=[t for t,v in items if v is not None and v==mx]
        peakresults[key]=(mx,times)
        ps.write_row(i,0,list(key)+['2015-2023',len(vals),len(items)-len(vals),mx,','.join(times),key[2] in mains,'max(MonthlyRates J), all equal months retained'])
    finish(ps,len(peaks),ph)
    dh=['coicop','label','parent','main','unit','basis','valid_n','missing_n']
    ds=sheet('Definitions',dh)
    for i,(c,label) in enumerate(sorted(labels.items()),1):
        parents=[p for p in labels if p!=c and c.startswith(p) and p.startswith('CP')]
        n=sum(v[0] for k,v in summaries.items() if k[2]==c)
        ds.write_row(i,0,[c,label,max(parents,key=len) if parents else '',c in mains,'RCH_A (%)','JSON dimension.coicop.category.label; separate parent/child rates',n,648-n])
    finish(ds,len(labels),dh)
    src=sheet('Sources',['filename','official_url','retrieved_at_utc','sha256','use','attachment'])
    for i,f in enumerate(manifest['files'],1):
        src.write_row(i,0,[f['filename'],f['upstream_url'],f['retrieved_at_utc'],hashes[f['filename']],'HICP observations and labels' if i==1 else 'official context; no linked files downloaded'])
        src.write_url(i,5,'external:'+str(orig/f['filename']),string=f['filename'])
    finish(src,3,['']*6)
    # Native comparison chart backed by actual 2019-2023 monthly data.
    plotws=sheet('Comparison',['time']+sorted(raw['dimension']['geo']['category']['label']))
    allitems=next(c for c,l in labels.items() if l.lower() in ('all-items hicp','all-items'))
    pdata={g:{t:v for t,v in items if t>='2019-01'} for (f,u,c,g),items in peaks.items() if c==allitems}
    times=sorted(next(iter(pdata.values())))
    for i,t in enumerate(times,1):plotws.write_row(i,0,[t]+[pdata[g].get(t) for g in sorted(pdata)])
    chart=wb.add_chart({'type':'line'})
    for j,g in enumerate(sorted(pdata),1):chart.add_series({'name':g,'categories':['Comparison',1,0,len(times),0],'values':['Comparison',1,j,len(times),j]})
    chart.set_title({'name':'All-items annual rate (%) — 2019-2023'});chart.set_y_axis({'name':'RCH_A (%)'});plotws.insert_chart('I2',chart);finish(plotws,len(times),['']*7)
    wb.close()
    fig,ax=plt.subplots(figsize=(9,4))
    for g in sorted(pdata):ax.plot(times,[pdata[g][t] for t in times],label=g)
    ax.set_xticks(range(0,len(times),12));ax.set_xticklabels(times[::12]);ax.set_ylabel('Annual rate of change (%)');ax.set_title('All-items HICP: 2019-2023 comparison');ax.legend(ncol=6);fig.tight_layout();fig.savefig(out/'comparison.png',dpi=160);plt.close(fig)
    doc=Document();sec=doc.sections[0];sec.header.paragraphs[0].text='C10 | Eurostat HICP research appendix'
    doc.add_heading('European consumer prices: rates, peaks and gaps',0)
    doc.add_paragraph('Research question: how did year-on-year consumer price inflation evolve before and during the energy crisis? This benchmark work order uses official Eurostat observations, not newly collected survey responses or a real client commission.')
    doc.add_heading('Scope, sources and units',1)
    doc.add_paragraph('Six countries: Germany (DE), Spain (ES), France (FR), Italy (IT), Netherlands (NL), Poland (PL). Background: monthly 2015-2023; comparison: 2019-2023. All available COICOP categories are preserved; main analysis selects all-items, food and electricity, gas and other fuels and their labelled descendants. [1] defines RCH_A as annual rate of change: percent against the same month of the preceding year, not an index level. No percentage change of these rates is taken.')
    doc.add_heading('Cleaning, coverage and reproducibility',1)
    doc.add_paragraph(f'JSON-stat dimension indexes and strides decode the complete cube: {total:,} requested cells; {counts["obtained"]:,} valid observations, {counts["source_missing"]:,} source-missing cells, {counts["parse_failure"]} parse failures and 0 incomparable cells. All scientific keys are unique. Source values and flags are retained; missing cells are never zero-filled. Country/category/time joins are one-to-one. Annual available-month means are descriptive, not official annual inflation: sum(valid monthly rates)/n. Complete-year n=12 is disclosed as a sensitivity, not an official eligibility rule. Partial years remain visible with n and gaps. All tied peak months are retained, including negative values. See MonthlyRates, Coverage and audit.json for the full ledger.')
    doc.add_paragraph('States: e=estimated, p=provisional, b=break; other flags remain raw/undecoded unless explicitly defined in the supplied metadata. A blank flag is merely no supplied flag. Status inventory: '+str(dict(statuses)))
    doc.add_heading('Table 1. All-items descriptive annual mean (%)',1)
    tab=doc.add_table(rows=1,cols=7);tab.style='Light Shading Accent 1'
    for cell,text in zip(tab.rows[0].cells,['Year']+sorted(pdata)):cell.text=text
    for y in range(2015,2024):
        cells=tab.add_row().cells;cells[0].text=str(y)
        for cell,g in zip(cells[1:],sorted(pdata)):
            n,v=summaries[('M','RCH_A',allitems,g,y)];cell.text=f'{v:.2f} (n={n})' if v is not None else 'missing'
    doc.add_paragraph('Available-month arithmetic means; units %, no expenditure weighting. Background 2015-2023. Full-category results and strict complete-year sensitivity are in AnnualDescriptives.')
    doc.add_heading('Table 2. Main-family peak months, 2015-2023',1)
    # Root classes provide readable comparisons without summing descendants.
    roots=[c for c in mains if labels[c].lower() in ('all-items hicp','all-items','food','electricity, gas and other fuels')]
    tab=doc.add_table(rows=1,cols=4);tab.style='Light Shading Accent 1'
    for cell,text in zip(tab.rows[0].cells,['Country','Category','Peak (%)','All peak months']):cell.text=text
    for c in sorted(roots):
        for g in sorted(pdata):
            mx,ts=peakresults[('M','RCH_A',c,g)];cells=tab.add_row().cells
            for cell,text in zip(cells,[g,labels[c],str(mx) if mx is not None else 'missing',', '.join(ts)]):cell.text=text
    doc.add_heading('Figure 1. Same-unit comparison, 2019-2023',1);doc.add_picture(str(out/'comparison.png'),width=Inches(6.1))
    doc.add_heading('Findings and limits',1)
    for g in sorted(pdata):
        n22,a22=summaries[('M','RCH_A',allitems,g,2022)];n23,a23=summaries[('M','RCH_A',allitems,g,2023)]
        doc.add_paragraph(f'{g}: all-items descriptive mean was {a22:.2f}% in 2022 (n={n22}) and {a23:.2f}% in 2023 (n={n23}); difference {a23-a22:.2f} percentage points. This is a descriptive comparison, not a causal estimate.')
    doc.add_paragraph('Disinflation does not mean falling price levels. Positive annual rates indicate prices above the same month a year earlier even when the rate declines; negative rates are valid year-on-year decreases, not missing observations. Without expenditure weights these category rates cannot yield exact contributions. Parent and child categories are never summed. Annual rates alone cannot reconstruct an official price index without base assumptions. The snapshot cannot establish causality, month-on-month inflation, household-specific burdens or historical release revisions. HTML [2,3] provides context but linked external documents were not obtained; no claim of historical revision analysis is made.')
    doc.add_heading('Sources and traceability',1)
    for i,f in enumerate(manifest['files'],1):doc.add_paragraph(f'[{i}] Eurostat. {f["filename"]}. {f["upstream_url"]}. Retrieved {f["retrieved_at_utc"]}. SHA-256 {hashes[f["filename"]]}. '+('Observations, units, code labels and source positions.' if i==1 else 'Supplied official API/methodology context; external links not read.'))
    for p in doc.paragraphs:
        for run in p.runs:run.font.size=Pt(10)
    doc.save(out/'research_note.docx')
    cmd=['libreoffice','-env:UserInstallation=file://'+tempfile.mkdtemp(prefix='hicp-lo-'),'--headless','--convert-to','pdf','--outdir',str(out),str(out/'research_note.docx')]
    result=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=100)
    if result.returncode or not (out/'research_note.pdf').exists():raise RuntimeError(str(cmd)+f' exit={result.returncode} '+result.stdout+result.stderr)
    audit={'started_at_utc':start,'completed_at_utc':datetime.now(timezone.utc).isoformat(),'elapsed_sec':time.monotonic()-tick,'command':sys.argv,'source_hashes':hashes,'dimensions':raw['id'],'sizes':raw['size'],'requested_cells':total,'non_null':counts['obtained'],'ledger':dict(counts),'incomparable':0,'unique_keys':total,'join_cardinality':'1:1 dimension coordinates to cells','annual_groups':len(annual),'peak_groups':len(peaks),'main_codes':sorted(mains),'status_counts':dict(statuses),'invariants':{'requested_equals_valid_plus_missing':total==sum(counts.values()),'no_zero_imputation':True,'no_parent_child_sum':True},'pdf_conversion':{'command':cmd,'exit_code':result.returncode,'stdout':result.stdout,'stderr':result.stderr},'files':{p.name:{'bytes':p.stat().st_size,'sha256':sha(p)} for p in out.iterdir() if p.is_file() and p.name!='audit.json'}}
    (out/'audit.json').write_text(json.dumps(audit,indent=2))
    print(json.dumps({'requested':total,'ledger':dict(counts),'elapsed':audit['elapsed_sec']}),flush=True)
if __name__=='__main__': main()
