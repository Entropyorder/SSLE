#!/usr/bin/env python3
"""Task-specific editable archival dossier; facts manually checked against originals."""
from pathlib import Path
import csv,hashlib,json,os,subprocess,tempfile
from datetime import datetime
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from docx import Document
from docx.shared import Inches,Pt,Cm,RGBColor
from docx.enum.text import WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from research_data import TIMELINE,METRICS,CLAIMS

OUT=Path('/app/submission');MAT=Path('/app/materials')

def csv_write(name,fields,rows):
 with (OUT/name).open('w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)

def figs():
 folder=OUT/'figures';folder.mkdir(exist_ok=True)
 labels={'legislation':0,'administration':1,'market':1,'SO2 operation':2,'NOx operation':2,'phase transition':2,'reconciliation':3,'evidence publication':3}
 fig,ax=plt.subplots(figsize=(8.4,4.8))
 colors=['#244d68','#95712a','#34785f','#70466a']
 for i,(date,precision,kind,event,refs,significance) in enumerate(TIMELINE):
  dt=datetime.strptime(date+('-01' if len(date)==7 else ''),'%Y-%m-%d');y=labels[kind]
  ax.scatter(dt,y,color=colors[y],s=55,zorder=3)
  short={0:'1990 law',1:'ATS rule',2:'first auction',3:'ATS ready / second auction',4:'GAO forecast',5:'SO2 I',6:'NOx I',7:'end I',8:'start II',9:'2000 deadline',10:'2000 report'}[i]
  ax.annotate(short,(dt,y),xytext=(0,18 if i%2 else -29),textcoords='offset points',ha='center',fontsize=10,rotation=0)
 for y in range(4):ax.axhline(y,color='#ddd',lw=.8,zorder=0)
 ax.set_yticks(range(4),['Authority','Market','Operation','Later evidence']);ax.set_ylim(-.9,3.9);ax.set_xlim(datetime(1990,1,1),datetime(2002,4,1));ax.xaxis.set_major_locator(mdates.YearLocator(2));ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'));ax.grid(axis='x',alpha=.18);ax.spines[['top','right','left']].set_visible(False);ax.set_title('Separate clocks: law, market, compliance and publication',loc='left',weight='bold');fig.tight_layout();fig.savefig(folder/'timeline.png',dpi=170);fig.savefig(folder/'timeline.svg');plt.close(fig)
 csv_write('figures/timeline_data.csv',['date','date_precision','track','event','sources'],[dict(date=x[0],date_precision=x[1],track=x[2],event=x[3],sources=x[4]) for x in TIMELINE])
 # Two bars display the same vintage accounting total; offsets are a separately labelled next-vintage item.
 fig,ax=plt.subplots(figsize=(8.4,4.5));vals1=[9966531,11607955,9054];vals2=[11201999,10381541]
 bottom=0
 for v,label,color in zip(vals1,['New 2000 allocation','Incoming 1995–1999 bank','1999 conservation allocated in 2000'],['#5384a2','#82b6a1','#edc47b']):
  ax.barh(1,v/1e6,left=bottom/1e6,height=.46,label=label,color=color,edgecolor='white');bottom+=v
 bottom=0
 for v,label,color in zip(vals2,['Emissions deductions','Outgoing 1995–2000 bank'],['#c46c63','#a59cba']):
  ax.barh(0,v/1e6,left=bottom/1e6,height=.46,label=label,color=color,edgecolor='white');bottom+=v
 ax.text(4.5,1,'9,966,531',ha='center',va='center',fontsize=11);ax.text(15.7,1,'11,607,955',ha='center',va='center',fontsize=11);ax.text(5.6,0,'11,201,999',ha='center',va='center',fontsize=11);ax.text(16.3,0,'10,381,541',ha='center',va='center',fontsize=11)
 ax.set_yticks([0,1],['Use / remaining bank','Available supply']);ax.set_xlabel('Million SO2 allowances (one allowance authorizes one ton)');ax.set_xlim(0,23);ax.set_title('2000 vintage bridge: both bars total 21,583,540',loc='left',weight='bold');ax.text(0,-.75,'Separate: 54 offsets use 2001-vintage allowances; total deductions across vintages = 11,202,053.',fontsize=9);ax.legend(loc='upper center',bbox_to_anchor=(.5,-.32),ncol=2,fontsize=9,frameon=False);ax.spines[['top','right']].set_visible(False);fig.subplots_adjust(left=.22,right=.98,top=.86,bottom=.43);fig.savefig(folder/'allowance_bridge.png',dpi=170);fig.savefig(folder/'allowance_bridge.svg');plt.close(fig)
 csv_write('figures/allowance_bridge_data.csv',['series','component','value','unit','sources'],[dict(series='available',component=k,value=v,unit='allowances',sources='epa2000:10') for k,v in zip(['new_allocation','incoming_bank','prior_vintage_conservation'],vals1)]+[dict(series='disposition',component=k,value=v,unit='allowances',sources='epa2000:11') for k,v in zip(['emissions_deductions','outgoing_bank'],vals2)])

def table(d,headers,rows,widths=None):
 t=d.add_table(rows=1,cols=len(headers));t.style='Light Shading Accent 1';t.autofit=False
 for c,s in zip(t.rows[0].cells,headers):c.text=s
 repeat=OxmlElement('w:tblHeader');repeat.set(qn('w:val'),'true');t.rows[0]._tr.get_or_add_trPr().append(repeat)
 for row in rows:
  cells=t.add_row().cells
  for c,v in zip(cells,row):c.text=str(v)
 for row in t.rows:
  trPr=row._tr.get_or_add_trPr();cant=OxmlElement('w:cantSplit');trPr.append(cant)
  for j,c in enumerate(row.cells):
   if widths:c.width=Inches(widths[j])
   for p in c.paragraphs:
    p.paragraph_format.space_after=Pt(4)
    for run in p.runs:run.font.size=Pt(8)
 return t

def main():
 OUT.mkdir(parents=True,exist_ok=True)
 catalogue=json.loads((MAT/'source_catalogue.json').read_text())
 for x in catalogue:
  if hashlib.sha256((MAT/x['file']).read_bytes()).hexdigest()!=x['sha256']:raise RuntimeError('Source changed: '+x['source_id'])
 csv_write('timeline.csv',['date','date_precision','event_type','event','sources','interpretation'],[dict(date=x[0],date_precision=x[1],event_type=x[2],event=x[3],sources=x[4],interpretation=x[5]) for x in TIMELINE])
 csv_write('evidence.csv',['claim_id','verdict','reasoning','sources','supporting_excerpt'],[dict(claim_id=x[0],verdict=x[1],reasoning=x[2],sources=x[3],supporting_excerpt=x[4]) for x in CLAIMS])
 csv_write('reconciliation.csv',list(METRICS[0]),METRICS);figs()
 d=Document();sec=d.sections[0];sec.page_width=Cm(21);sec.page_height=Cm(29.7);sec.top_margin=Cm(1.8);sec.bottom_margin=Cm(1.8);sec.left_margin=Cm(1.7);sec.right_margin=Cm(1.7)
 normal=d.styles['Normal'];normal.font.name='Liberation Serif';normal.font.size=Pt(10);normal.paragraph_format.space_after=Pt(6)
 for s in ['Heading 1','Heading 2','Title']:d.styles[s].font.name='Liberation Sans'
 sec.header.paragraphs[0].text='Historical policy evidence | Acid Rain Program, 1990–2001'
 footer=sec.footer.paragraphs[0];footer.text='Archival reconstruction · sources are historical, not current legal guidance · '
 fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');footer._p.append(fld)
 d.add_heading('From authorization to reconciliation',0)
 d.add_paragraph('Acid-rain SO2 policy evidence, 1990–2001',style='Subtitle')
 d.add_heading('Finding for the research team',1)
 d.add_paragraph('The archive supports a staged implementation and an accountable SO2 allowance system, not a single 1990 start date or an unchanging cohort. It also contains an unresolved two-unit discrepancy in the 1996 report. Banking and vintage accounting reconcile emissions above newly issued allowances in 2000; six excess-emissions units remain a genuine exception. None of these accounting findings proves that trading alone caused the reductions or that acidified lakes had fully recovered.')
 d.add_paragraph('Authority is tiered: the enacted statute establishes authorization and legal structure; contemporaneous EPA reports describe program populations and reconciliations; GAO supplies external evaluation and cautions. GAO uses EPA data for several trends, so these are not independent replications. All references below are source IDs followed by 1-based physical PDF pages. Printed report labels differ from physical page positions.')
 d.add_heading('1. Four clocks, one implementation history',1)
 d.add_picture(str(OUT/'figures/timeline.png'),width=Inches(6.85))
 d.add_paragraph('Figure 1. Dates retain source precision. Distinct tracks separate legal authority, market preparation, operating obligations and later reconciliation/reporting. Sources: caaa1990 pp.1,194–195; gao1994 pp.22,39–40,58; epa1996 p.2; epa1999 pp.2,4; epa2000 pp.1,4,11,16. Chart data: figures/timeline_data.csv.',style='Caption')
 table(d,['Date / precision','Event and evidence'],[(x[0]+' ('+x[1]+')',x[3]+' ['+x[4]+']') for x in TIMELINE],[1.2,5.5])
 d.add_paragraph('Design-to-observation links: (1) the statute permits valid allowances to be transferred and banked, explaining the later bank bridge; (2) the staged SO2/NOx starts create different coverage sets, so union counts require overlap adjustment; (3) substitution/compensating participation broadens the statutory core in 1995; (4) a transfer deadline after the calendar year separates emissions measurement from final account reconciliation; (5) the 1994 cost forecasts predate observed compliance and require conditional language. The 1995 and 1996 backgrounds describe a 30-day grace period, while the 1999/2000 editions describe 60 days. These edition-specific descriptions must not be flattened into a single timeless rule; the corpus does not establish the legal amendment history of that procedural change. [caaa1990:192–195; epa1995:2,4; epa1996:2; epa1999:2; epa2000:5,11; gao1994:39–40]')
 d.add_heading('2. Units, plants and changing coverage sets',1)
 table(d,['Year','SO2 units','NOx units','Overlap','Union / status'],[
 ('1995','445','Not the 1995 SO2 denominator','Not applicable','263 statutory core units at 110 plants + 182 additional units = 445 [epa1995:4]'),
 ('1996','431','239','223','Components imply 447; report headline states 445; discrepancy +2 unresolved [epa1996:2,4]'),
 ('1999','398','539','236','398 + 539 − 236 = 701, matching headline [epa1999:2,5]'),
 ('2000','2,262 operating/reconciled','1,046 with NOx limits','Not separately inferred here','Expanded Phase II scope; do not infer a union from an unstated overlap [epa2000:4,9,16]')],[.5,.85,.9,.65,3.8])
 d.add_paragraph('The 1996 headline and its components do not close under elementary set arithmetic. The report provides no explanation on the cited pages that licenses replacing 445 with 447, changing the overlap to 225, or claiming two specific boilers were duplicated. We retain the stated figures, calculate 447, and flag the unresolved +2 discrepancy. Similar headlines in 1995 and 1996 therefore do not establish an identical SO2 panel. The 1999 components do close; neither 701 nor 398 should be silently substituted for the other.')
 d.add_heading('3. First-year allowance ledger: scan transcription',1)
 alloc=[x for x in METRICS if x['period']=='1995' and x['population']=='SO2 allowance issuance']
 table(d,['1995 category','Allowances'],[(x['metric'].replace('_',' '),f"{x['value']:,}") for x in alloc],[4.8,1.7])
 d.add_paragraph('Source: epa1995 physical p.5, Exhibit A (printed p.2). The eight issuance categories sum exactly to 8,744,081. The figure is not simply the core units’ initial allocation: extension, substitution, bonus and reserve mechanisms matter. The image-only source was inspected visually to resolve the table columns and the conservation value 12,816; automatic text extraction alone returns no manuscript text.')
 table(d,['Deduction / derived balance','Allowances','Evidence'],[
 ('Emissions deductions','5,298,429','epa1995:3,8'),('All deductions','5,302,509','epa1995:3,8'),('Other deductions: all − emissions','4,080','5,302,509 − 5,298,429'),('Unused issued allowances after all deductions','3,441,572','8,744,081 − 5,302,509'),('If only emissions were subtracted','3,445,652','Not the after-all-deductions balance')],[3.4,1.1,2.2])
 d.add_paragraph('The difference of 4,080 is a compliance-accounting deduction, not extra emitted tons and not a monetary penalty. The source discusses underutilization, state caps and control-by-contract considerations. The derived unused-issued balance here is scoped to the reported 1995 issuance and deduction totals; it is not a universal count of allowances owned by every party. [epa1995:8–10]')
 d.add_heading('4. The 2000 bank bridge and its exception',1)
 d.add_picture(str(OUT/'figures/allowance_bridge.png'),width=Inches(6.85))
 d.add_paragraph('Figure 2. Exact allowance counts; bars share the 21,583,540 total for available 1995–2000 vintages. The 9,054 conservation/renewable allowances are too small for an internal label but retained in data/table. The 54 offsets use 2001 vintage and are separate. Sources: epa2000 pp.10–11. Editable SVG and numeric data accompany the embedded image.',style='Caption')
 table(d,['Step','Allowances / amount','Scope'],[
 ('New allocation','9,966,531','2000 allocation'),('Incoming bank','11,607,955','Earlier 1995–1999 vintages'),('Conservation / renewable','9,054','1999 vintage allocated in 2000'),('Available supply','21,583,540','9,966,531 + 11,607,955 + 9,054'),('Emissions deductions','11,201,999','Deducted 1995–2000 vintages'),('Outgoing bank','10,381,541','21,583,540 − 11,201,999'),('Offsets / all deductions','54 / 11,202,053','54 offsets use 2001 vintage; do not subtract them from the older-vintage bank again'),('Actual excess-emissions exception','6 units; 54 tons','Automatic monetary penalty: 54 × $2,682 = $144,828')],[2,1.4,3.3])
 d.add_paragraph('Sources: epa2000 physical pp.9–11, especially Exhibits 5–6 and footnotes. Exact incoming bank 11,607,955 is more informative than the narrative rounded 11.62 million. Emissions above the new 9,966,531 allocation are possible with valid banked vintages and do not show most units violated requirements. Nevertheless six units did fail to hold sufficient allowances: the observed 54-ton excess and $144,828 penalty must not be erased by a broad success narrative. The allowance is a limited authorization, not a general right to pollute free from other requirements. [caaa1990:193]')
 d.add_heading('5. What the different outcome measures can establish',1)
 table(d,['Measure / evidence','Population, period and conclusion boundary'],[
 ('First-year Phase I SO2 reduction [epa1995:3,6–7]','10.9 million tons in 1980 versus 5.3 million in 1995 for 445 participating units; rounded observations, not all national sources.'),
 ('National utility trend [gao2000:6,9]','15.9 million in 1990; 12.1 million in 1995; 13.2 million in 1998. Footnote attributes later increase primarily to plants outside Phase I. This does not contradict the different Phase I comparison.'),
 ('Deposition [gao2000:6,12–17]','Preliminary contractor analysis at eastern monitoring sites: total sulfur −26%, nitrogen −2%, 1989–1998. Wet/dry components and regions differ; deposition is not stack-emitted tons or the same as rainfall concentration.'),
 ('Ecological recovery [gao2000:17–22]','Sulfates decreased in many Adirondack lakes, but nitrate increases and depleted buffering soils complicate recovery. Chronic aquatic effects may need years–decades, soil reserves decades–centuries; not a date guarantee for every lake.'),
 ('Cost scenarios [gao1994:39–40]','Annual 2002 model costs in billion 1992 dollars: command-and-control 4.5; internal trading 2.6; maximum interutility trading 1.4. Extra modeled savings from the latter comparison = 1.2, conditional on maximum trading.')],[2.2,4.5])
 d.add_paragraph('The 1994 scenarios compare policy designs under model assumptions; neither the forecast levels nor the 1.2 billion difference are an observed 1995 treatment effect. EPA’s contemporaneous narrative reports lower-than-expected costs and prices, but does not make that scenario contrast a causal identification strategy. Compliance, emissions, deposition and ecosystem condition should remain separate rows in an evaluation; the accounting audit can establish internal consistency and evidence limitations, not isolate the market mechanism’s causal contribution.')
 d.add_heading('6. Research-note assessments',1)
 for cid,verdict,reason,refs,excerpt in CLAIMS:
  d.add_heading(cid+' — '+verdict,2);d.add_paragraph(reason);d.add_paragraph('Evidence: '+refs+'. Short locating excerpt: “'+excerpt+'”.')
 d.add_heading('7. Source log and reproducibility',1)
 for x in catalogue:
  d.add_heading(x['source_id']+' — '+x['title'],2);d.add_paragraph(x['edition']+'; published '+x['publication_date']+'. '+x['observed_document_quality']);d.add_paragraph('SHA256 '+x['sha256']);d.add_paragraph(x['url']);d.add_paragraph('Use: '+{'caaa1990':'Enactment, allowance definition, transfer/banking structure and Phase I dates.','epa1995':'Image-only first-year coverage, allocation and deduction exhibits.','epa1996':'Different pollutant starts and unresolved coverage-set discrepancy.','epa1999':'Phase transition, overlap arithmetic and edition-specific procedures.','epa2000':'Actual Phase II counts, vintage bridge, offsets and penalties.','gao1994':'Pre-implementation market chronology and modeled cost scenarios.','gao2000':'Broader national, deposition and ecosystem outcome boundaries.'}[x['source_id']])
 d.add_paragraph('Original PDF bytes remain unchanged. The source catalogue records official acquisition URLs and publication editions; report-year and publication-year differ. Relevant source pages were rendered, the image-only 1995 allocation and deduction pages were visually read, and arithmetic was recalculated. This handoff does not claim human expert sign-off. Inputs are U.S. federal publications; original attribution and third-party credit lines remain with each PDF. No agency endorsement is implied.')
 d.add_paragraph('Rebuild offline: bash /app/submission/run.sh. The code regenerates the DOCX, vector/raster graphics and CSVs, then uses installed LibreOffice to render the PDF. SVGs and companion data support editorial revisions; the DOCX contains native editable text and tables. Read the original cited pages before changing ambiguous findings. The unverified 1996 explanation is intentionally left unresolved.')
 d.save(OUT/'dossier.docx')
 with tempfile.TemporaryDirectory(prefix='dossier-profile-') as tmp:
  cmd=['libreoffice','-env:UserInstallation=file://'+tmp,'--headless','--convert-to','pdf','--outdir',str(OUT),str(OUT/'dossier.docx')]
  p=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
  if p.returncode or not (OUT/'dossier.pdf').is_file():raise RuntimeError(p.stdout+p.stderr)
 print('Built native dossier, exact ledgers, timeline and editable chart originals.')

if __name__=='__main__':main()
