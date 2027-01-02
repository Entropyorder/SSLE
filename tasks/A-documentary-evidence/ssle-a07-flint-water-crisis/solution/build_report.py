"""Local source-based dossier generator. The JSON is authored evidence, not source truth."""
from pathlib import Path
import json,subprocess,tempfile,os,shutil,re
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Inches,Pt,RGBColor,Cm
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
ROOT=Path(__file__).resolve().parent
D=json.loads((ROOT/'reference_data.json').read_text())

def citation(rows):return '; '.join(f"[{c['source_id']} p{c['page']}: {c['anchor']}]" for c in rows)

def readable(t):
 # Improve ordinary editorial spacing without rewriting source IDs, URLs,
 # hashes, citation anchors or the machine-readable ledger.
 pieces=re.split(r'(\[[^\]]*\]|https?://\S+|\b[0-9a-f]{64}\b|\b[a-z]+(?:-[a-z]+)*-\d{4}\b)',str(t))
 for i in range(0,len(pieces),2):
  pieces[i]=re.sub(r'(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z])',' ',pieces[i])
  pieces[i]=re.sub(r';(?=\S)','; ',pieces[i])
 return ''.join(pieces)

def main():
 doc=Document();sec=doc.sections[0];sec.page_width=Cm(21);sec.page_height=Cm(29.7);sec.top_margin=Cm(1.7);sec.bottom_margin=Cm(1.7);sec.left_margin=Cm(1.8);sec.right_margin=Cm(1.8)
 normal=doc.styles['Normal'];normal.font.name='Liberation Sans';normal.font.size=Pt(10)
 normal.paragraph_format.space_after=Pt(5)
 normal.paragraph_format.line_spacing=1.04
 for n in ['Heading 1','Heading 2']:
  doc.styles[n].font.name='Liberation Sans';doc.styles[n].font.color.rgb=RGBColor.from_string('143D59')
  doc.styles[n].paragraph_format.space_before=Pt(5);doc.styles[n].paragraph_format.space_after=Pt(6)
 sec.header.paragraphs[0].text='POLICY RESEARCH  /  FLINT OFFICIAL EVIDENCE DOSSIER'
 sec.header.paragraphs[0].style='Caption'
 footer=sec.footer.paragraphs[0];footer.alignment=2;footer.add_run('Evidence review • ')
 field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
 def p(t,style=None):return doc.add_paragraph(readable(t),style)
 def title(t,sub=None):doc.add_heading(t,0 if len(doc.paragraphs)<3 else 1);sub and p(sub,'Subtitle')
 def page(t):doc.add_page_break();doc.add_heading(t,1)
 def table(headers,rows,size=8.8):
  t=doc.add_table(rows=1,cols=len(headers));t.style='Light Shading Accent 1'
  for c,v in zip(t.rows[0].cells,headers):c.text=str(v)
  for row in rows:
   for c,v in zip(t.add_row().cells,row):c.text=readable(v)
  for r in t.rows:
   trPr=r._tr.get_or_add_trPr();no=OxmlElement('w:cantSplit');trPr.append(no)
   for c in r.cells:
    for a in c.paragraphs:
     a.paragraph_format.space_after=Pt(3);a.paragraph_format.space_before=Pt(2)
     for run in a.runs:run.font.size=Pt(size)
  return t
 def issue(ident):
  x=next(x for x in D['issues'] if x['id']==ident);doc.add_heading(readable(x['claim']),2);p(x['decision']);p(citation(x['citations']),'Caption')
 def events(items):table(['Date / role','Evidence and decision relevance','Source'],[[x['date']+'\n'+x['date_kind'],x['event'],citation(x['citations'])] for x in items],8.6)
 # Charts are regenerated from extracted ledger values, not screenshots.
 b=D['blood']['periods'];fig,ax=plt.subplots(figsize=(8,3.35));labels=['Before','Early switch','Late switch','After return'];rates=[100*r['elevated']/r['tests'] for r in b];bars=ax.bar(labels,rates,color=['#487A9A','#B34C36','#C98B53','#487A9A'])
 for bar,r,rate in zip(bars,b,rates):ax.text(bar.get_x()+bar.get_width()/2,rate+.1,f"{r['elevated']}/{r['tests']:,}\n{rate:.2f}%",ha='center',fontsize=9)
 ax.set_ylim(0,6.3);ax.set_ylabel('Elevated analyzed test records (%)');ax.set_title('Blood lead ≥5 µg/dL in four unequal observation windows',fontsize=11);ax.spines[['top','right']].set_visible(False);fig.tight_layout();fig.savefig(ROOT/'blood_periods.png',dpi=170);plt.close(fig)
 f=D['filters']['groups'];fig,ax=plt.subplots(figsize=(8,3.55));y=list(range(6));
 for key,marker,color in [('mean','o','#276678'),('p90','s','#D18B30'),('maximum','D','#A14039')]:ax.scatter([r[key] for r in f],y,marker=marker,color=color,label=key,s=38)
 ax.set_yticks(y,[f"{r['program']} {r['condition']}  (n={r['taps']} taps)" for r in f]);ax.invert_yaxis();ax.set_xscale('log');ax.set_xlabel('Lead in collected water (ppb; log scale)');ax.set_title('Selected filter-assessment observations: distributions and unequal groups',fontsize=10);ax.axvline(15,ls='--',color='#666666',lw=.8,label='Historical action level (context)');ax.legend(loc='upper center',bbox_to_anchor=(.5,-.18),ncol=4,fontsize=8);ax.grid(axis='x',alpha=.2);fig.tight_layout();fig.savefig(ROOT/'filter_groups.png',dpi=170,bbox_inches='tight');plt.close(fig)
 title('Flint: what the evidence could support','Water, institutional response and child blood lead • retrospective research dossier')
 p('Decision summary', 'Heading 1')
 p('The record supports a serious household and system hazard, missed opportunities for intervention, and an association between the early Flint River period and elevated child blood lead. It does not make every reported measure a population exposure rate or identify a single causal effect of switching water, installing filters or replacing a service line.')
 p('The most important distinction is between information available at the time and a later audit’s reconstruction. Early household measurements, reports of absent corrosion control and the interim technical report preceded both the final technical report and the federal emergency order. Finalization and publication dates are not dates when the hazard first became knowable. [oig-2018 pp38–43; residences-2015 pp1,3,13]')
 p('The compliance 90th percentiles and the extreme selected-household samples answer different questions. A system-level percentile does not cap every tap, and the action level is not a guarantee of health safety. Corrosion-control duties and emergency protection were not exhausted by one threshold comparison. [oig-2018 pp10–11,19,30–31; emergency-order-2016 pp1,10]')
 p('Low filter-study concentrations support conditional use of approved filters correctly installed and maintained, as the signed health letter states. Unequal selected groups and different protocols prohibit a population removal percentage or a claim about every unfiltered tap. Blood-test records likewise cannot be relabeled as unique children. [filter-2016 pp2–6; cdc-2016 pp1–4]')
 p('Research-use decisions', 'Heading 2')
 for t in ['Retain source disagreements and exact document roles in the chronology; do not silently repair official dates or typographical errors.','Preserve units, populations, protocols, denominators and analysis windows beside every table and graphic.','Use the blood study as observational surveillance with repeated children and changing selection/season/behavior; do not claim exclusive causal attribution.','Treat the dossier as evidence for historical policy analysis, not current medical guidance or a legal liability judgment.']:p(t,'List Bullet')
 p('Corpus and method: five unmodified official PDFs,131 physical pages. Signed legal and technical scans were read from rendered pages, with OCR used for navigation. Original redactions are respected. All citations count physical pages from one; graph values were read visually. Each source ID resolves in the final register and the accompanying evidence.json. The build regenerates native tables and original graphics locally. No external evidence is introduced.')
 page('1 / Early observations and agency knowledge')
 events(D['events'][:8])
 p('Reading chronology as evidence', 'Heading 2');p('Sampling, notification and reporting are distinct acts. The February18 concentration cannot be assigned to EPA knowledge on that date merely because a later report contains it; the technical report gives February26 notification. The April24 communication about absent corrosion control carries a different informational meaning from earlier assurances. [residences-2015 p3; emergency-order-2016 p3; oig-2018 pp38–39]')
 p('April28 VirginiaTech measurements are an investigation of one unusually severe home, not another routine compliance round. Extended service shutoff, reopening, prior low-flow flushing and overnight stagnation matter for interpretation. Preserve the test protocol and the discrepancy in the AppendixB year rather than turning the laboratory results into a normal daily water intake. [residences-2015 pp5,13–14]')
 page('2 / Reporting, intervention and retrospective authority')
 events(D['events'][8:])
 issue('contemporaneous-knowledge')
 page('3 / Conflicting dates and regulatory decisions')
 issue('date-conflicts')
 r=D['regulation'];table(['Monitoring period','90th-percentile lead (ppb)','Source'],[[x['period_start']+' to '+x['period_end'],x['lead_90th_ppb'],citation(x['citations'])] for x in r['compliance']])
 p('Historical action level:15ppb. PQL discussed in the audit’s large-system corrosion-control exemption framework:5ppb. These are different regulatory concepts; neither is a universal individual safe-dose threshold. ppb is equivalent to µg/L for these aqueous lead results. [oig-2018 pp10–11]')
 issue('regulatory-risk')
 page('4 / The signed emergency order and its reach')
 p('The January21,2016 signed instrument names the City of Flint, Michigan Department of Environmental Quality and State of Michigan as respondents. Its first paragraph finds ongoing inadequate protection; Section1431 is invoked to protect against imminent and substantial endangerment. The order does not wait for a population study demonstrating harm to every person. Its legal effect is immediate upon respondents’ receipt, under paragraph75. [emergency-order-2016 pp1–2,10,18]')
 table(['Paragraph / relative deadline','Operative requirement','Physical-page support'],[[str(x['paragraph'])+' / '+(str(x['deadline_days'])+' calendar days' if x['deadline_days'] is not None else 'continuing/conditional'),x['requirement'],citation(x['citations'])] for x in r['order']['requirements']],9)
 p('The reporting website is not permission to reveal personal identifiers. Paragraph54 sends inventories and addresses directly to EPA without public disclosure. Sampling transparency, technical capacity, treatment continuity and new-source planning are separate obligations. [emergency-order-2016 pp11–14]')
 p('The administrative order records EPA findings and commands. The later OIG audit assesses management and regulatory failures with records and interviews assembled retrospectively. Neither document alone is a randomized causal design, a judicial damages finding, or proof that a particular resident’s entire lead burden came from one source. The order’s endangerment standard and OIG’s conclusion that authorities/tools could have been used earlier have different functions. [oig-2018 pp29–32; emergency-order-2016 pp1–2,10]')
 p('A sound historical chapter can say that hazard evidence warranted protection without claiming that every uncertainty had already been resolved. Formal compliance, corrosion control and emergency protection must be kept as related but distinct decision routes. [oig-2018 pp10–11,19,30–31]')
 page('5 / A selected home: measurements, testimony and intervention')
 h=D['household'];table(['City sample date','Lead (µg/L)','Evidence'],[[x['date'],x['lead'],citation(x['citations'])] for x in h['city_samples']])
 p('These are three city samples at the investigated home, not three independent homes. The third result’s AppendixB footnote says it had not been provided to the resident when the interim report was written. The record does not authorize assigning knowledge of every later measurement to the date of collection. [residences-2015 pp3,13]')
 issue('household-protocol')
 p('EPA’s April27 inspection describes NSF-approved CPVC interior piping, a sediment cartridge and a bypassed nonfunctioning water processor. The report’s distinction between the resident’s account and FWD’s account is essential: calling both an iron-removal intervention would overwrite conflicting testimony with an incorrect device identification. [residences-2015 pp4–5]')
 p('EPA’s subsequent work compared selected other homes and samples after service-line removal/replacement, and discussed scale release and disturbance. Those observations support a plausible physical mechanism and concern beyond a single faucet. They do not isolate the effect of replacing one line from prior stagnation, distribution conditions or the experimental sampling procedure. Notifications about disturbance risk remain relevant even after corrosion treatment resumes. [residences-2015 pp6–9]')
 page('6 / Laboratory table reconstruction and weighting')
 p('VirginiaTech AppendixB first results table: low-flow series. Each value below is the printed Pb row, not a reconstructed coordinate from the preceding graph. Physical p14 (printed12of25) distinguishes seven1L bottles and three125mL bottles. [residences-2015 pp13–14]')
 table(['Bottle ID','Collected volume (mL)','Lead (µg/L)'],[[x['sample_id'],x['volume_ml'],x['lead']] for x in h['vt_low_flow']],9.5)
 p(f"Equal-bottle arithmetic mean = Σconcentration/10 = {h['arithmetic_mean']:.3f} µg/L. Volume-weighted mean = Σ(volume×concentration)/Σvolume = {h['volume_weighted_mean']:.6f} µg/L, using7375mL total collected volume. Source cells are concentrations, so volume weighting must precede division; averaging the two bottle-size groups equally is a third, unjustified weighting. [residences-2015 p14; own calculations]")
 p(h['calculation_scope'])
 p('The larger bottles carry more collected volume and, here, higher average concentration; therefore the volume-weighted mean exceeds the equal-bottle mean. This is a statement about the sampled volumes, not evidence that a resident drank them in those proportions. Neither statistic supplies a six-month representative household distribution or the LCR90th percentile. There is no valid conversion from these water concentrations into the child’s blood lead without a defensible exposure model and individual linkage. [residences-2015 pp5,13–14; cdc-2016 pp2–3]')
 page('7 / Filter assessment: six groups, not six matched arms')
 f=D['filters'];table(['Program / condition','Taps n','Maximum','Mean','90th percentile'],[[x['program']+' / '+x['condition'],x['taps'],x['maximum'],x['mean'],x['p90']] for x in f['groups']],9.5)
 p('All concentrations are ppb (µg/L). FG combines chart FG/FGC/FGW; FH is the health-request sample. Chart values are reported rounded summaries, not raw observations. The FH chart’s label “MCL” at15 must not be adopted as the regulatory meaning of lead’s historical action level. [filter-2016 pp4–5; oig-2018 pp10–11]')
 issue('filter-comparability')
 p(f['protocol']);p(citation(f['citations']),'Caption')
 p('The high unfiltered maxima establish that the field assessment challenged the filters at selected problematic taps. They cannot determine the proportion of all homes with those levels. Different denominators alone defeat a calculation that assumes each new/used/unfiltered chart bar is a matched measurement at the same set of taps. Even where a local comparison was collected, summary means do not provide the joint distribution needed for individual reduction percentages. [filter-2016 pp2–5]')
 page('8 / Distribution summary and conditional public-health advice')
 doc.add_picture(str(ROOT/'filter_groups.png'),width=Cm(17.2))
 p('Figure1. Original reconstruction of filter-study summaries. Log scale is required to display the wide range; each marker is a rounded source summary, not a person or an independently paired test. Vertical15ppb line is regulatory context only, not a pass/fail population or health-safety boundary. Source:filter-2016 physicalpp4–5. No pooling or causal-removal estimate is made.','Caption')
 issue('conditional-advice')
 p('The approximately80% nondetect statement and substitution of detection limits explain why an arithmetic mean near0.3 is not a set of measured zeros. The report gives insufficient raw censoring information to calculate a replacement censored-distribution estimate. An honest handoff reports the convention and its limit rather than inventing unobserved values. [filter-2016 p2]')
 page('9 / Blood surveillance: reconstruct the records before the rates')
 flow=D['blood']['record_flow'];table(['Quantity / population','Count','Meaning'],[['Estimated service-area children under6',flow['estimated_children'],'Estimated eligible population during assessment'],['Children tested',flow['tested_children'],'Unique tested children, before longitudinal result exclusions'],['Tests before exclusion',flow['pre_exclusion_tests'],'Record count described in CDC narrative'],['Subsequent tests excluded',flow['excluded_subsequent_tests'],'After a previously detected elevated result'],['Analyzed tests',flow['analyzed_tests'],'9672−250; children may recur across periods'],['Elevated analyzed results',flow['elevated_results'],'284/9422≈3.0%; not all exposed residents']],9.3)
 p(citation(flow['citations']),'Caption')
 issue('blood-denominators')
 p('The report defines a confirmed elevated result as one venous result or two capillary results within12weeks, but its analytic selection is separately described as highest result within period with venous preference. These definitions should not be collapsed into an assertion that every analytic record is a newly confirmed clinical case. Age is age at test, children exit at6, and96% of addresses were geocoded. Restriction is the FWS service area, not all Flint addresses or Genesee County. [cdc-2016 pp1–2]')
 p('This is targeted surveillance rather than universal random sampling. The estimated population is useful for context;7306/9622≈75.9% describes tested coverage under that definition, not an estimate of the proportion ever exposed or the complement remaining safe. Selection and later-result exclusions can change risk composition between periods. [cdc-2016 pp1–3]')
 page('10 / Four periods: descriptive counts and fitted comparisons')
 table(['Period / dates','Tests','≥5µg/dL n (%)','Published OR [95%CI]','Adjusted OR [95%CI]'],[[x['id']+'\n'+x['start']+'\n'+x['end'],x['tests'],str(x['elevated'])+' ('+str(x['reported_percent'])+')',('Referent' if x['published_OR'] is None else str(x['published_OR'])+' '+str(x['published_OR_CI'])),('Referent' if x['adjusted_OR'] is None else str(x['adjusted_OR'])+' '+str(x['adjusted_OR_CI']))] for x in b],8.6)
 p('Source:CDC physicalp3 Table1 counts/percentages; physicalp4 Tables2–3 modeled odds ratios. Period definitions come from physicalp1. Percentages above are the reported rounded values. Confidence intervals belong to the fitted ORs, not to the chart’s unadjusted descriptive proportions.','Caption')
 doc.add_picture(str(ROOT/'blood_periods.png'),width=Cm(17.2))
 p('Figure2. Elevated analyzed test-period records, with numerators/denominators and different windows shown. No binomial independence interval is added because some children recur and surveillance is selected. The bars describe an association and do not identify the effect of water-source change, filters or any single intervention. [cdc-2016 pp1–4]','Caption')
 page('11 / What the odds and subsequent decline do not establish')
 calc=D['blood']['early_vs_before'];table(['Own calculation, early vs before','Value','Definition'],[['Risk difference (percentage points)',f"{calc['risk_difference_pp']:.6f}",'100×(84/1694−74/2408)'],['Crude risk ratio',f"{calc['crude_risk_ratio']:.6f}",'(84/1694)/(74/2408)'],['Crude odds ratio',f"{calc['crude_odds_ratio']:.6f}",'(84/1610)/(74/2334)']],9.2)
 p('Calculated fromCDC Table1,physicalp3. These are unadjusted empirical ratios of analyzed records. The crude OR approximately reproduces rounded1.65 but cannot reproduce a correlation-aware fitted standard error or confidence interval from aggregate counts.','Caption')
 issue('odds-not-risk');issue('attribution')
 p('The letter about filtered-water use is a prospective exposure-reduction judgment conditional on filter performance; the blood surveillance report describes retrospective distributions. The two are consistent with protective action but cannot be joined into a person-level effect estimate from aggregate charts. No cross-source individual linkage is supplied. [filter-2016 p6; cdc-2016 pp1–4]')
 page('12 / Source register and reproducible handoff')
 p('Source identity is part of the evidence. The technical scan is already redacted; do not infer suppressed names or medical values. Publisher authority does not eliminate internal typographical errors or differing analytic definitions. All five sources below were supplied unchanged from official public endpoints.')
 cats=json.loads((Path('/app/materials')/'catalogue.json').read_text())
 for x in cats:
  doc.add_heading(x['source_id']+' • '+str(x['pages'])+' physical pages',2);p(x['title']+' — '+x['publisher']+'; publication/transmittal date '+x['publication_date']+'. '+x['quality']);p('SHA256 '+x['sha256'],'Caption');p(x['url'],'Caption')
 p('Rights and provenance:official US federal publications, with federal-authored material generally public domain under17USC105. Credited third-party laboratory content retains original rights; reproduce with attribution for research evidence analysis. Logos do not imply endorsement. No artificial degradation, re-pagination or document editing was applied to the supplied PDFs.')
 p('Rebuild:run bash /app/submission/run.sh offline. Python3 with python-docx/matplotlib builds charts and native DOCX; LibreOffice exports the print PDF. The evidence ledger remains traceable to original pages. Readings from chart labels and the scanned laboratory row were checked visually; calculations are separately labeled. Formal agent benchmarks and human expert signoff are not claimed by this dossier.')
 doc.save(ROOT/'report.docx');(ROOT/'evidence.json').write_text(json.dumps(D,indent=2)+'\n')
 profile=tempfile.mkdtemp(prefix='flint-lo-',dir='/tmp')
 p2=subprocess.run(['libreoffice','-env:UserInstallation=file://'+profile,'--headless','--convert-to','pdf','--outdir',str(ROOT),str(ROOT/'report.docx')],capture_output=True,text=True,timeout=100);shutil.rmtree(profile,ignore_errors=True)
 if p2.returncode or not (ROOT/'report.pdf').is_file():raise RuntimeError(p2.stdout+p2.stderr)
 (ROOT/'handoff.md').write_text('# Flint evidence dossier handoff\n\nBuild: `bash /app/submission/run.sh`, offline. Python3/python-docx/matplotlib; LibreOffice Writer for PDF export. Source PDFs are unmodified and their SHA256 values are in evidence.json and the report register. Scans were rendered/OCRed only for reading; chart and laboratory cells were visually checked. Native tables, original charts and conclusions are regenerated from local authored evidence data.\n\nUncertainties retained:April25/April30 source-switch conflict;OIG Table3 January20 vs signedJanuary21 order;AppendixB impossible2014 stagnation endpoint;resident/FWD filter-state testimony;unlinked filter counts;nonindependent/selected blood records and causal attribution limits. No official redactions are reconstructed.\n')
 print('Built editable report, print export, ledger and charts')
if __name__=='__main__':main()
