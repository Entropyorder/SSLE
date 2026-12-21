#!/usr/bin/python3
"""Offline NHANES snapshot analysis; run from public materials only."""
import os, json, math, hashlib, subprocess, sys, tempfile
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from scipy.stats import t
from lxml import html
from docx import Document
from docx.shared import Inches, Pt

ROOT=Path('/app/materials/material'); OUT=Path('/app/out')
PERIOD='2017-March 2020 pre-pandemic'
MEASURES={'ACR_recalc': 'mg/g','URXUMA':'ug/mL','URXUCR':'mg/dL','LBXSCR':'mg/dL','LBXSBU':'mg/dL','LBXSUA':'mg/dL','LBXSAL':'g/dL'}

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read_component(name):
    frame=pd.read_sas(ROOT/'originals'/('nh_P_'+name+'.xpt'),format='xport')
    # pandas' IBM XPORT decoder emits ~5.3976e-79 for encoded numeric zero.
    # No NHANES field has legitimate nonzero magnitudes below 1e-70.
    numeric=frame.select_dtypes(include=[np.number]).columns
    frame[numeric]=frame[numeric].mask(frame[numeric].abs()<1e-70,0.0)
    if frame.SEQN.isna().any() or frame.SEQN.duplicated().any(): raise ValueError('Nonunique SEQN in '+name)
    frame['SEQN']=frame.SEQN.map(lambda n:str(int(n)))
    frame[name+'_source']='nh_P_'+name+'.xpt#SEQN='+frame.SEQN
    return frame

def dictionary():
    rows=[]
    for component,minimum in [('ALB_CR',3),('BIOPRO',12)]:
        filename='nhdoc_P_'+component+'.html'; tree=html.parse(str(ROOT/'originals'/filename)); limits={}
        for tr in tree.xpath('//tr'):
            cells=[' '.join(c.text_content().split()) for c in tr.xpath('./td')]
            if len(cells)==3 and cells[0].startswith(('URX','LBX')): limits[cells[0]]=cells[2]
        for node in tree.xpath('//h3[@class="vartitle"]'):
            code=node.get('id'); label=' '.join(node.text_content().split()).split(' - ',1)[-1]
            unit=label.rsplit('(',1)[-1].rstrip(')') if '(' in label else 'code / identifier'
            ll=limits.get(code,'not separately specified; see parent analyte')
            rows.append({'field':code,'component':component,'label':label,'unit':unit,'LLOD':ll,
                'released_value_rule': 'Preserve released values. Urine LC=1: fill already LLOD/sqrt(2); do not substitute again. BIOPRO: retain release; do not infer missing censor codes.',
                'eligibility':f'Examined participants age >= {minimum}; analysis adult age >=20',
                'source_section':filename+'#'+code,'detection_section':filename+'#Analytic_Notes'})
    return pd.DataFrame(rows)

def summarize(allrows, column, mask, domain):
    valid=mask & allrows[column].notna() & (allrows.WTMECPRP>0) & allrows.SDMVSTRA.notna() & allrows.SDMVPSU.notna()
    n=int(valid.sum()); base=allrows[(allrows.WTMECPRP>0)&allrows.SDMVSTRA.notna()&allrows.SDMVPSU.notna()].copy()
    result={'domain':domain,'measure':column,'unit':MEASURES[column],'n':n,'weight':'WTMECPRP','estimate':None,'SE':None,'CI_low':None,'CI_high':None,'df':0,'reason':''}
    if not n: result['reason']='No observed positive-weight domain records'; return result
    denom=allrows.loc[valid,'WTMECPRP'].sum(); mean=(allrows.loc[valid,column]*allrows.loc[valid,'WTMECPRP']).sum()/denom
    base['linear']=0.0
    idx=base.index.intersection(allrows.index[valid]);base.loc[idx,'linear']=base.loc[idx,'WTMECPRP']*(base.loc[idx,column]-mean)/denom
    totals=base.groupby(['SDMVSTRA','SDMVPSU']).linear.sum(); variance=0.;lonely=False
    for _, group in totals.groupby(level=0):
        m=len(group)
        if m<2: lonely=True
        else: variance+=m/(m-1)*float(((group-group.mean())**2).sum())
    domain_psu=allrows.loc[valid,['SDMVSTRA','SDMVPSU']].drop_duplicates()
    df=len(domain_psu)-domain_psu.SDMVSTRA.nunique(); result.update(estimate=float(mean),df=int(df))
    if lonely or df<=0: result['reason']='Insufficient independent PSU/stratum information'; return result
    se=math.sqrt(variance);delta=float(t.ppf(.975,df))*se
    result.update(SE=se,CI_low=float(mean-delta),CI_high=float(mean+delta))
    return result

def main():
    start=datetime.now(timezone.utc).isoformat();OUT.mkdir(parents=True,exist_ok=True)
    request=json.loads((ROOT/'request.json').read_text()); manifest=json.loads((ROOT/'source_manifest.json').read_text())
    sources=[]
    for f in manifest['files']:
        digest=sha(ROOT/'originals'/f['filename'])
        if digest!=f['sha256']:raise ValueError('Source hash changed: '+f['filename'])
        sources.append({'filename':f['filename'],'URL':f['upstream_url'],'retrieved_at_utc':f['retrieved_at_utc'],'sha256':digest,'use':'Original observations' if f['format']=='xpt' else 'Dictionary / analytic guidance','status':'obtained','local_link':'file:///app/materials/material/originals/'+f['filename']})
    demo=read_component('DEMO'); urine=read_component('ALB_CR'); bio=read_component('BIOPRO')
    merged=demo.merge(urine,on='SEQN',how='left',validate='one_to_one').merge(bio,on='SEQN',how='left',validate='one_to_one')
    assert len(merged)==len(demo)
    merged['ACR_recalc']=np.where(merged.URXUCR>0,100*merged.URXUMA/merged.URXUCR,np.nan)
    merged['ACR_delta']=merged.ACR_recalc-merged.URDACT
    merged['ratio_status']=np.select([merged.URXUMA.isna(),merged.URXUCR.isna(),merged.URXUCR<=0,merged.URDACT.isna(),merged.ACR_delta.abs()<=.0050001],['missing albumin','missing urine creatinine','nonpositive denominator','missing published ratio','rounding-compatible'],default='review discrepancy')
    merged['urine_component_status']=np.where(merged.ALB_CR_source.isna(),'source_missing','obtained')
    merged['bio_component_status']=np.where(merged.BIOPRO_source.isna(),'source_missing','obtained')
    for c in list(urine.columns)+list(bio.columns):
        if c=='SEQN' or c.endswith('_source'):continue
        merged[c+'_status']=np.where(merged[c].isna(),'source_missing','obtained')
    for c,lc in [('URXUMA','URDUMALC'),('URXUCR','URDUCRLC')]:
        merged.loc[merged[lc]==1,c+'_status']='released_below_LLOD_fill_unchanged'
    merged['adult']=merged.RIDAGEYR>=20
    merged['analysis_eligible']=merged.adult & (merged.RIDSTATR==2) & (merged.WTMECPRP>0)
    merged['exclusion_reason']=np.select([~merged.adult,merged.RIDSTATR!=2,merged.WTMECPRP<=0],['under age 20','not MEC examined','no positive MEC weight'],default='retained; analyte-specific availability applies')
    adults=merged[merged.adult].copy()
    adults.to_csv(OUT/'clean_data.csv',index=False,float_format='%.12g')
    joint=merged.analysis_eligible & merged.ACR_recalc.notna() & merged.LBXSCR.notna()
    summaries=[]
    for c in MEASURES:
        for domain,mask in [('Adults 20+ available-case',merged.analysis_eligible),('Adults 20+ joint ACR/serum creatinine sensitivity',joint)]:
            summaries.append(summarize(merged,c,mask,domain))
    no_censor=merged.analysis_eligible & (merged.URDUMALC==0)&(merged.URDUCRLC==0)
    summaries.append(summarize(merged,'ACR_recalc',no_censor,'Adults 20+ omit below-LLOD urine sensitivity'))
    summary=pd.DataFrame(summaries)
    ratio_cols=['SEQN','URXUMA','URXUCR','URDACT','ACR_recalc','ACR_delta','ratio_status','URDUMALC','URDUCRLC','ALB_CR_source']
    ratio=adults[ratio_cols].copy()
    units=ratio.copy();units['albumin_mg_L']=units.URXUMA;units['creatinine_g_L']=units.URXUCR/100
    units['creatinine_umol_L_calc']=units.URXUCR*88.4
    units['URXUMS']=adults.URXUMS;units['URXCRS']=adults.URXCRS
    units['formula']='100*URXUMA/URXUCR = (ug/mL -> mg/L)/(mg/dL -> g/L); urine creatinine SI=88.4*mg/dL'
    stages=[];previous=pd.Series(True,index=merged.index)
    for name,mask in [('Adult age >=20',merged.adult),('MEC positive weight',merged.analysis_eligible),('Available urine ratio',merged.analysis_eligible & merged.ACR_recalc.notna()),('Joint serum sensitivity',joint)]:
        current=previous&mask;stages.append({'step':name,'input_n':int(previous.sum()),'excluded_n':int((previous&~current).sum()),'retained_n':int(current.sum()),'excluded_keys':';'.join(merged.loc[previous&~current,'SEQN'])});previous=current
    # Split long key lists across rows, preserving Excel's cell size limit.
    exclusion_rows=[]
    for s in stages:
        keys=s.pop('excluded_keys').split(';')
        for offset in range(0,len(keys),1000):exclusion_rows.append(dict(s,excluded_keys=';'.join(keys[offset:offset+1000]),key_chunk=offset//1000+1))
    exclusions=pd.DataFrame(exclusion_rows)
    readme=[
      ('Scope',PERIOD+'; adults >=20; one person / SEQN. Benchmark research work order, not client-collected new data.'),
      ('Inputs','Eight original CDC snapshots; use their metadata content and SHA-256, not filenames alone. No historical releases available; no revision comparison or annual trends.'),
      ('Raw versus derived','AdultMerge and clean_data retain every original field. Derived ACR_recalc=100*URXUMA/URXUCR (mg/g). ACR_delta=ACR_recalc-URDACT. Missing remains blank / NaN, never zero.'),
      ('XPORT normalization','The installed pandas IBM XPORT decoder returns approximately 5.397605346934028e-79 for encoded zero. Numeric magnitudes <1e-70 are normalized to exact 0 (including LC=0 and zero examination weights). This is a transport-decoding correction, not clinical censoring or imputation; no substantive measured values are changed. All original files remain unchanged.'),
      ('Rounding','Official URDACT rounded to two decimals: abs(ACR_delta)<=0.0050001 is rounding-compatible; all other available discrepancies flagged, not deleted.'),
      ('Detection','Urine URDUMALC / URDUCRLC: 0 at/above LLOD; 1 released below-LLOD substitution. URXUMA LLOD 0.30 ug/mL, URXUCR 5.00 mg/dL. LLOD/sqrt(2) already applied by publisher: preserve released values, no repeat replacement.'),
      ('Biochemistry','All released BIOPRO fields preserved and individually documented. Primary renal descriptions: serum creatinine LBXSCR mg/dL (LLOD 0.10), BUN LBXSBU mg/dL, uric acid LBXSUA mg/dL, albumin LBXSAL g/dL. BUN LLOD table has g/dL typo; field codebook and SI conversion support mg/dL. No clinical conclusions from BIOPRO glucose, cholesterol or triglycerides; official analytic notes recommend separate assay components not supplied here.'),
      ('Weights','WTMECPRP full-sample MEC examination weights: urine age>=3 and biochemistry age>=12 are examined-participant components, not fasting subsamples. DEMO WTMECPRP and Analytic Notes; weighting tutorial least common denominator. Do not use interview weights or divide special pre-pandemic weights by years. No additional item-nonresponse adjustment; missingness can bias available-case estimates.'),
      ('Design','Full positive-weight MEC design support; domain indicator for adults with each analyte. SDMVPSU identifies masked pseudo-PSUs and SDMVSTRA identifies masked strata. Taylor WR ratio mean: mu=sum(w*I*y)/sum(w*I); z=w*I*(y-mu)/sum(w*I). Sum z by PSU within SDMVSTRA. Variance=sum_h m_h/(m_h-1)*sum_j(Z_hj-mean_h Z)^2. Non-domain contributions zero. SE=sqrt(variance); 95% t interval, df=domain PSUs-domain strata. No FPC; lonely PSU => not estimable.'),
      ('Sensitivity','Compare available-case and joint ACR/serum-creatinine domains and omit urine LC=1 for sensitivity, without modifying raw release. No arbitrary trimming or pathological-value exclusions. All extreme values retained.'),
      ('Clinical limits','Single cross-sectional laboratory observations cannot prove persistence for three months. No chronic kidney disease diagnosis prevalence, no causal conclusions, no eGFR equation or ranking computed.'),
      ('Gaps','Complete adult demographic domain retained even if not examined or missing labs. obtained: released observed; source_missing: absent record/item; parse_failed: none after successful reads; incomparable: annual periods / alternate recommended assay components unavailable. No invented respondents or imputation.'),
      ('Rebuild','bash /app/submission/run.sh with /usr/bin/python3 offline. Outputs /app/out. Source original records indexed by filename#SEQN=key. Run log and inventory in audit.json.'),
      ('Workbook calculation trace','AdultMerge header row 1 contains original columns plus derived columns; UnitChecks row r uses URXUMA and URXUCR at same key; RatioAudit row r delta = ACR_recalc minus URDACT. All displayed numbers are script-computed values, not uncached Excel formulas; reference.py functions main/summarize contain full formulas. WeightedSummary rows are directly computed by summarize; n = count(valid adult positive-weight values). Sources file hyperlinks are public local attachments.')]
    dictframe=dictionary()
    with pd.ExcelWriter(OUT/'nhanes_renal_lab.xlsx',engine='xlsxwriter',engine_kwargs={'options':{'strings_to_urls':False}}) as writer:
        tables={'ReadMe':pd.DataFrame(readme,columns=['topic','explanation']),'LabDictionary':dictframe,'AdultMerge':adults,'UnitChecks':units,'RatioAudit':ratio,'WeightedSummary':summary,'Exclusions':exclusions,'Sources':pd.DataFrame(sources),'PersonLedger':merged[['SEQN','RIDAGEYR','RIDSTATR','WTMECPRP','adult','analysis_eligible','exclusion_reason','urine_component_status','bio_component_status']]}
        for name,frame in tables.items():
            frame.to_excel(writer,sheet_name=name,index=False);ws=writer.sheets[name];ws.freeze_panes(1,0);ws.autofilter(0,0,len(frame),len(frame.columns)-1)
            ws.set_row(0,30);ws.set_column(0,len(frame.columns)-1,20)
            if name=='ReadMe':ws.set_column(1,1,115,writer.book.add_format({'text_wrap':True}));[ws.set_row(i+1,90) for i in range(len(frame))]
            if 'SEQN' in frame.columns:ws.set_column(frame.columns.get_loc('SEQN'),frame.columns.get_loc('SEQN'),15,writer.book.add_format({'num_format':'@'}))
            if name=='Sources':
                for i,s in enumerate(sources):ws.write_url(i+1,6,s['local_link'],string='Open original')
    doc=Document();sec=doc.sections[0];sec.header.paragraphs[0].text='NHANES renal laboratory evidence | CDC snapshot analysis'
    sec.left_margin=sec.right_margin=Inches(.75)
    doc.styles['Normal'].font.name='DejaVu Sans';doc.styles['Normal'].font.size=Pt(9)
    doc.add_heading('Renal laboratory evidence and identifiable limits',0)
    doc.add_paragraph(PERIOD+' | Adults aged 20 and older | One person per SEQN')
    for title,body in readme[:12]:doc.add_heading(title,2);doc.add_paragraph(body)
    doc.add_heading('Table 1. Inclusion and availability (persons)',1)
    table=doc.add_table(rows=1,cols=4);table.style='Light Shading Accent 1'
    for cell,text in zip(table.rows[0].cells,['Step','Input n','Excluded n','Retained n']):cell.text=text
    for row in stages:
        for cell,text in zip(table.add_row().cells,[row['step'],row['input_n'],row['excluded_n'],row['retained_n']]):cell.text=str(text)
    doc.add_heading('Table 2. Adult available-case weighted laboratory means',1)
    table=doc.add_table(rows=1,cols=5);table.style='Light Shading Accent 1'
    for cell,text in zip(table.rows[0].cells,['Measure (unit)','Unweighted n','Mean','Design SE','95% CI']):cell.text=text
    for row in summaries[:14:2]:
        vals=[row['measure']+' ('+row['unit']+')',str(row['n']),f"{row['estimate']:.4f}" if row['estimate'] is not None else 'Not estimable',f"{row['SE']:.4f}" if row['SE'] is not None else row['reason'],f"{row['CI_low']:.4f} to {row['CI_high']:.4f}" if row['SE'] is not None else 'Not estimable']
        for cell,text in zip(table.add_row().cells,vals):cell.text=text
    doc.add_heading('Findings and reconciliation',1)
    doc.add_paragraph(f"The adult demographic domain contains {len(adults)} persons; {int(merged.analysis_eligible.sum())} have positive MEC weight and examination eligibility. Adult ratio audit statuses: "+'; '.join(f'{k}: {v}' for k,v in ratio.ratio_status.value_counts().items())+'. All discrepancies remain traceable by SEQN in RatioAudit; no pathological value was discarded.')
    for c in ['ACR_recalc','LBXSCR']:
        observed=adults.loc[adults[c].notna()];peak=observed.loc[observed[c].idxmax()]
        doc.add_paragraph(f"Maximum {c}: {peak[c]:.4f} {MEASURES[c]}, SEQN {peak.SEQN}; retained unchanged. This is an observed concentration/ratio, not proof of chronic disease.")
    doc.add_paragraph('Sensitivity to analyte-specific availability and below-LLOD omission is tabulated in WeightedSummary. Differences reflect changing observed domains, not causal effects. No historical comparison, annual trend, CKD diagnostic prevalence, or eGFR ranking is identifiable from the provided scope.')
    doc.add_heading('Sources and reproducibility',1)
    for s in sources:doc.add_paragraph(s['filename']+' | '+s['URL']+' | retrieved '+s['retrieved_at_utc']+' | SHA-256 '+s['sha256'])
    doc.add_paragraph('Use LabDictionary named field sections, ALB_CR Data Processing and Analytic Notes, BIOPRO Analytic Notes, DEMO Sample Weights, weighting tutorial and variance tutorial. All source bytes are unchanged. Complete source and run.sh accompany the workbook; audit records actual hashes, read counts, invariants and export command.')
    doc.save(OUT/'research_note.docx')
    with tempfile.TemporaryDirectory(prefix='renal-lo-') as profile:
        cmd=['libreoffice','-env:UserInstallation=file://'+profile,'--headless','--convert-to','pdf','--outdir',str(OUT),str(OUT/'research_note.docx')]
        exported=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
        if exported.returncode or not (OUT/'research_note.pdf').exists():raise RuntimeError(str(cmd)+': '+str(exported.returncode)+' '+exported.stdout+exported.stderr)
    audit={'started_utc':start,'finished_utc':datetime.now(timezone.utc).isoformat(),'command':'/usr/bin/python3 /app/submission/reference.py','sources':sources,'read_counts':{'DEMO':len(demo),'ALB_CR':len(urine),'BIOPRO':len(bio)},'join':{'key':'SEQN','unique_inputs':True,'type':'demographic left one-to-one','input_n':len(demo),'output_n':len(merged)},'adult_n':len(adults),'stages':stages,'summaries':summaries,'gap_counts':{'obtained':len(sources),'source_missing':int(adults.URXUMA.isna().sum()),'parse_failed':0,'incomparable':'Annual years, historical versions, alternative assay components not supplied'},'pdf_export':{'command':cmd,'exit_code':exported.returncode,'stdout':exported.stdout[-2000:],'stderr':exported.stderr[-2000:]},'files':[{'filename':p.name,'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(OUT.iterdir()) if p.is_file() and p.name!='audit.json']}
    (OUT/'audit.json').write_text(json.dumps(audit,indent=2,allow_nan=False))
if __name__=='__main__':main()
