"""Regenerate the expert-authored historical dossier offline."""
import json,hashlib,subprocess,os,tempfile,shutil
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
SUB=Path('/app/submission');MAT=Path('/app/materials')

def citations(refs):
 return '; '.join(x['source_id']+' p'+str(x['pdf_page']) for x in refs)

def no_split(row):
 pr=row._tr.get_or_add_trPr();pr.append(OxmlElement('w:cantSplit'))

def table(doc,headers,rows,widths=None):
 t=doc.add_table(rows=1,cols=len(headers));t.style='Light Shading Accent 1';t.autofit=False
 for c,txt in zip(t.rows[0].cells,headers):c.text=txt
 p=t.rows[0]._tr.get_or_add_trPr();rep=OxmlElement('w:tblHeader');rep.set(qn('w:val'),'true');p.append(rep)
 for row in rows:
  rr=t.add_row();no_split(rr)
  for c,txt in zip(rr.cells,row):c.text=str(txt)
 if widths:
  for rr in t.rows:
   for c,w in zip(rr.cells,widths):c.width=Inches(w)
 for row in t.rows:
  for c in row.cells:
   for p in c.paragraphs:
    p.paragraph_format.space_after=Pt(3)
    for run in p.runs:run.font.size=Pt(10.5)
 return t

def chart(data):
 fig,axes=plt.subplots(1,2,figsize=(11.8,4.0))
 rows=data['series'];ax=axes[0]
 ax.bar([str(r['year']) for r in rows],[r['beneficiaries']/1000 for r in rows],color=['#406d87']*3+['#b67637'])
 for i,r in enumerate(rows):ax.text(i,r['beneficiaries']/1000+5,f"{r['beneficiaries']:,}",ha='center',fontsize=9)
 ax.axvline(2.5,color='#666',ls='--');ax.set_ylabel('Source counts (thousands)');ax.set_title('Pamphlet count series: a payment-regime break',fontsize=10);ax.set_ylim(0,310)
 ax.text(.01,.96,'1937–39: one-time lump sums\n1940: monthly regime introduced',transform=ax.transAxes,va='top',fontsize=9)
 ax.spines[['top','right']].set_visible(False)
 ax=axes[1];ax.barh([1,0],[35,9.9],color=['#628a60','#936a88'])
 ax.set_yticks([1,0],['Pamphlet year-label 1940','Trustees Jan–Jun 1940']);ax.set_xlabel('Benefit dollars (USD millions)');ax.set_xlim(0,42)
 for y,v in [(1,35),(0,9.9)]:ax.text(v+.5,y,str(v),va='center',fontsize=10)
 ax.set_title('Different periods / accounting: no growth ratio',fontsize=10);ax.spines[['top','right']].set_visible(False)
 fig.tight_layout();fig.savefig(SUB/'comparison_chart.png',dpi=170);plt.close(fig)

def main():
 data=json.loads((SUB/'reference_data.json').read_text());cat=json.loads((MAT/'catalogue.json').read_text())
 for s in cat['sources']:
  if hashlib.sha256((MAT/s['filename']).read_bytes()).hexdigest()!=s['sha256']:raise RuntimeError('Original hash mismatch '+s['source_id'])
 SUB.mkdir(exist_ok=True);chart(data)
 d=Document();sec=d.sections[0];sec.top_margin=Inches(.63);sec.bottom_margin=Inches(.6);sec.left_margin=Inches(.62);sec.right_margin=Inches(.62)
 sec.header.paragraphs[0].text='Historical evidence dossier | U.S. old-age social insurance, 1934–1940'
 foot=sec.footer.paragraphs[0];foot.text='Frozen public corpus | Physical PDF pages | Historical rules, not current advice'
 for st in ['Normal']:
  d.styles[st].font.name='Liberation Serif';d.styles[st].font.size=Pt(11)
  d.styles[st].paragraph_format.space_after=Pt(5)
 for st in ['Heading 1','Heading 2']:
  d.styles[st].font.name='Liberation Sans';d.styles[st].font.color.rgb=RGBColor.from_string('234B60')
 def p(txt):d.add_paragraph(txt)
 def page(title):d.add_page_break();d.add_heading(title,1)
 d.add_heading('From enactment to monthly payment',0)
 d.add_paragraph('United States old-age social insurance, 1934–1940',style='Subtitle')
 p('Research briefing for a social-policy historian. The supplied statutes, court reports, reorganization plan, administrative financial report and later institutional histories answer different questions. Their dates and counts must be assigned to the correct legal and administrative stage before being compared.')
 d.add_heading('Principal findings',1)
 p('The 1935 signature established a statutory framework, not immediate universal retirement cheques. Contribution and wage-record operations began in 1937. The original monthly start was 1942; the 1939 amendments brought the replacement system into effect in January 1940 and added conditional family protection. The first monthly cheque was issued later in that month. Title I assistance and Title IX unemployment compensation remain separate from the Title II insurance narrative (1935-act pp1,3–6,17–20; 1939-amendments pp3–8; ssa-history-2005 pp7–8,22–23).')
 p('The decisive interpretive point is to keep four clocks apart: legislative authority, contribution/administrative operation, monthly entitlement, and payment issuance. A fifth distinction is accounting: a Treasury cash-realization table for January–June 1940 and a later year-labelled historical series are not interchangeable evidence of annual programme spending (trustees-1947 p10; ssa-history-2005 p21).')
 p('A retrospective summary is useful for orientation, but exact legal conditions require the enacted provisions. For children, age entitlement and attendance-related withholding are separate statutory steps. Likewise, the $15 earnings threshold is a trigger for benefit deductions, not evidence of a modern dollar-for-dollar earnings-test slope (1939-amendments pp5,8; crs-2001 p15).')
 d.add_heading('How to use this dossier',1)
 p('The timeline distinguishes contemporaneous acts from later descriptions. The comparison tables recover the institutional mechanism, while the issue register states what the corpus does and does not establish. Evidence.json records short source anchors and physical pages for every row. Quotes are locators, not substitutes for interpreting sections in context. The report does not adjudicate present-day claims or evaluate contemporary programme solvency.')
 p('Dates in YYYY-MM retain month-only evidence; exact dates use YYYY-MM-DD. Report references count the cover and blank leaves. Printed Statutes, U.S. Reports and CRS page labels are different locators. The corpus is closed and historical: later facts may clarify context but cannot silently amend the frozen editions.')
 for title,events in [('Timeline I — formation and enactment',data['events'][:6]),('Timeline II — contribution and early operation',data['events'][6:11]),('Timeline III — reorganization and monthly start',data['events'][11:])]:
  page(title)
  table(d,['Date / stage','Finding and distinction','Evidence'],[(x['date']+'\n'+x['phase'],x['claim'],citations(x['citations'])) for x in events],[1.2,3.7,2.0])
  p('Each row is a different historical stage; adjacent rows do not imply immediate benefits or universal coverage. The legal and payment distinctions are developed in the following comparison and issue sections.')
 for title,rows in [('Institutional comparison I — authority, access and benefit base',data['comparisons'][:3]),('Institutional comparison II — rates, lump sums and courts',data['comparisons'][3:])]:
  page(title)
  for x in rows:
   d.add_heading(x['topic'],2);table(d,['Original design / distinction','Amended position / interpretive consequence'],[(x['original'],x['revised'])],[3.45,3.45]);p('Evidence: '+citations(x['citations']))
 for title,rows in [('Source-critical findings I — first, eligible and payable',data['issues'][:3]),('Source-critical findings II — accounting and timing',data['issues'][3:])]:
  page(title)
  for x in rows:
   d.add_heading(x['issue'],2);p(x['finding']);p('Decision: '+x['resolution']);p('Evidence: '+citations(x['citations']))
 page('Early programme data — definitions before trends')
 d.add_picture(str(SUB/'comparison_chart.png'),width=Inches(6.9))
 p('Figure 1. Left: reproduce the pamphlet counts with a visible break in payment type; do not interpret the four bars as a homogeneous beneficiary-growth series. Right: show the two 1940 benefit amounts with their distinct source periods. No annualization or residual is inferred. Sources: ssa-history-2005 p21 and trustees-1947 p10.')
 table(d,['Year label','Beneficiaries','Benefits USD','Payment type'],[(r['year'],f"{r['beneficiaries']:,}",f"{r['benefit_dollars']:,}",r['payment_type']) for r in data['series']],[.8,1.2,1.5,3.4])
 p('The pamphlet labels dollars as benefit payments only. Its count footnotes identify one-time recipients before 1940 and the introduction of monthly retirement benefits in 1940. The table does not specify a fully matching period/accounting convention for comparison with the trustees series.')
 f=data['finance'];table(d,['Trustees period / unit','Benefits','Administration','Total disbursements'],[('1940-01-01 to 1940-06-30\nUSD millions',9.9,12.3,22.2)],[2.5,1.4,1.5,1.5])
 p('Table 2 footnote 1 limits 1940 to January–June; footnote 3 bases benefit disbursements on checks cashed and returned to Treasury. The administrative row is reimbursement accounting: footnote 4 qualifies the marked 1944 amount as including outlays in other fiscal years, and footnote 5 qualifies the marked 1945 amount as adjusted for prior overreimbursements. Do not project those markers onto unmarked 1940, or assume this is a pure service-year cost series. Footnote 2 warns totals may differ from summed rounded components. Benefits are not total disbursements, and assets transferred into the trust fund are not benefit spending (trustees-1947 p10).')
 page('Corpus, method and reproducible handoff')
 table(d,['Source ID','Edition and role','Reading/quality risk'],[(x['source_id'],x['title']+'\n'+x['publication_date'],x['quality']) for x in cat['sources']],[1.25,3.2,2.45])
 p('Source hierarchy: enacted statutes govern the historical rule; court opinions establish holdings within their issues; administration records state their own accounting period and basis. The pamphlet and CRS are later official interpretations, not independent contemporaneous observations of every event. Agreement between those histories does not prove independent corroboration. They guide searches but are checked against the relevant primary page.')
 p('Performed checks: verified all eight original SHA256 values; read the statute fraction and table footnotes in rendered pages; compared event phases across editions; checked the early figures and accounting scopes; regenerated the chart; rendered the DOCX through the local LibreOffice installation. Whole PDFs are preserved. No OCR correction or page rearrangement was applied to the input files. An expert human visual/sign-off review is still required before final acceptance.')
 p('Reproduce offline from /app: bash /app/submission/run.sh. The handoff contains the authored ledger and complete document/figure code. evidence.json contains source hashes and claim-level anchors. Rendering uses local Liberation fonts and LibreOffice. Values are historical source figures, not generated observations or a current forecast. Any source ambiguity identified above remains explicit rather than filled by inference.')
 (SUB/'evidence.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
 d.save(SUB/'report.docx')
 with tempfile.TemporaryDirectory(prefix='ssa-render-') as tmp:
  proc=subprocess.run(['libreoffice','-env:UserInstallation=file://'+tmp+'/profile','--headless','--convert-to','pdf','--outdir',str(SUB),str(SUB/'report.docx')],capture_output=True,text=True,timeout=120)
  if proc.returncode or not (SUB/'report.pdf').exists():raise RuntimeError(proc.stdout+proc.stderr)
 print('Built report.docx, report.pdf, evidence.json and chart from the frozen corpus')
if __name__=='__main__':main()
