"""Render an explicitly authored archival study; this library does not design tasks."""
import csv, json, os, subprocess, tempfile
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
study=json.loads((ROOT/'study.json').read_text())
ledger=study['evidence']
(ROOT/'figures').mkdir(exist_ok=True)
(ROOT/'evidence.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2)+'\n')
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
for f in study['figures']:
 fig,ax=plt.subplots(figsize=(9,4.5),layout='constrained')
 rows=f['rows'];xx=np.arange(len(rows));kind=f['kind']
 if kind=='interval':
  y=np.array([r['estimate'] for r in rows]);lo=np.array([r['low'] for r in rows]);hi=np.array([r['high'] for r in rows])
  ax.errorbar(y,xx,xerr=[y-lo,hi-y],fmt='o',capsize=4,color='#174e70');ax.axvline(0,color='#777',lw=.8)
  ax.set_yticks(xx,[r['label'] for r in rows]);ax.invert_yaxis();ax.set_xlabel(f['unit'])
 elif kind=='stack':
  bottom=np.zeros(len(rows))
  for j,k in enumerate(f['series']):
   vals=np.array([r[k] for r in rows]);ax.bar(xx,vals,bottom=bottom,label=k)
   for i,v in enumerate(vals):
    if v>=4:ax.text(i,bottom[i]+v/2,f'{v:g}',ha='center',va='center',fontsize=9)
   bottom+=vals
  ax.set_xticks(xx,[r['label'] for r in rows]);ax.set_ylabel(f['unit']);ax.legend(loc='upper left',bbox_to_anchor=(1,1),fontsize=8)
 else:
  series=f['series'];width=.78/len(series)
  for j,k in enumerate(series):
   vals=[r[k] for r in rows];offset=(j-(len(series)-1)/2)*width
   if kind=='line':ax.plot(xx,vals,marker='o',ms=3,label=k)
   else:ax.bar(xx+offset,vals,width,label=k)
  ax.set_xticks(xx,[r['label'] for r in rows],rotation=45 if len(rows)>10 else 0,ha='right' if len(rows)>10 else 'center');ax.set_ylabel(f['unit']);ax.axhline(0,color='#777',lw=.7);ax.legend(fontsize=8)
 ax.set_title(f['title'],loc='left',fontweight='bold');ax.grid(axis='x' if kind=='interval' else 'y',alpha=.17);ax.set_axisbelow(True)
 for ext in ['png','svg']:fig.savefig(ROOT/'figures'/(f['id']+'.'+ext),dpi=170,bbox_inches='tight')
 plt.close(fig)
 with (ROOT/'figures'/(f['id']+'.csv')).open('w',newline='') as handle:
  writer=csv.DictWriter(handle,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

def refs(items):return '; '.join(f"{x['source_id']} p{x['page']} ({x['anchor']})" for x in items)
def fmt(v):
 if v is None:return '—'
 if isinstance(v,float):return f'{v:.6g}'
 return str(v)
doc=Document();sec=doc.sections[0];sec.top_margin=Inches(.65);sec.bottom_margin=Inches(.6);sec.left_margin=sec.right_margin=Inches(.65)
normal=doc.styles['Normal'];normal.font.name='Liberation Sans';normal.font.size=Pt(10);normal.paragraph_format.space_after=Pt(6)
for s,size in [('Title',23),('Heading 1',17),('Heading 2',12)]:doc.styles[s].font.name='Liberation Sans';doc.styles[s].font.size=Pt(size);doc.styles[s].font.color.rgb=RGBColor.from_string('164D68')
footer=sec.footer.paragraphs[0];footer.text=study['short_title']+'  |  Archival evidence  |  '
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');footer._p.append(fld);footer.style='Caption'
def table(headers,rows):
 t=doc.add_table(rows=1,cols=len(headers));t.style='Light Shading Accent 1'
 for c,h in zip(t.rows[0].cells,headers):c.text=h
 repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
 for row in rows:
  cells=t.add_row().cells
  for c,v in zip(cells,row):
   c.text=fmt(v)
   for p in c.paragraphs:
    for run in p.runs:run.font.size=Pt(8.5)
  trpr=cells[0]._tc.getparent().get_or_add_trPr();no=OxmlElement('w:cantSplit');trpr.append(no)
 return t
for i,chapter in enumerate(study['chapters']):
 if i:doc.add_page_break()
 doc.add_heading(chapter['title'],0 if i==0 else 1)
 for block in chapter['blocks']:
  if 'p' in block:doc.add_paragraph(block['p'])
  elif 'h' in block:doc.add_heading(block['h'],2)
  elif 'table' in block:
   t=ledger['tables'][block['table']];doc.add_paragraph(t['caption'],style='Caption')
   columns=t['columns'];table(['Evidence / scope',*[c['label'] for c in columns],'Source'],[[r['label'],*[r['values'].get(c['key']) for c in columns],refs(r['citations'])] for r in t['rows']])
  elif 'timeline' in block:
   table(['Date / role','Event and institutional meaning','Evidence'],[[r['date']+'\n'+r['date_kind'],r['event'],refs(r['citations'])] for r in ledger['events']])
  elif 'issues' in block:
   for r in ledger['issues']:
    doc.add_heading(r['id']+' — '+r['verdict'],2)
    claim=doc.add_paragraph(r['claim']);claim.paragraph_format.keep_with_next=True
    decision=doc.add_paragraph(r['decision']);decision.paragraph_format.keep_with_next=True
    doc.add_paragraph(refs(r['citations']),style='Caption')
  elif 'sources' in block:
   for r in ledger['sources']:
    doc.add_heading(r['source_id']+' — '+r['title'],2)
    doc.add_paragraph(r['filename']+f" | {r['pages']} physical pages | "+r['edition'])
    doc.add_paragraph('SHA256 '+r['sha256'],style='Caption');doc.add_paragraph(r['use_and_limit'])
  elif 'figure' in block:
   f=next(x for x in study['figures'] if x['id']==block['figure']);doc.add_picture(str(ROOT/'figures'/(f['id']+'.png')),width=Inches(7))
   doc.add_paragraph(f['caption'],style='Caption')
doc.save(ROOT/'report.docx')
profile=Path(tempfile.mkdtemp(prefix='archival-office-'))
proc=subprocess.run(['libreoffice','-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','pdf','--outdir',str(ROOT),str(ROOT/'report.docx')],capture_output=True,text=True,timeout=120)
if proc.returncode or not (ROOT/'report.pdf').is_file():raise RuntimeError('Print rendering failed: '+proc.stderr)
(ROOT/'handoff.md').write_text(study['handoff']+'\n')
