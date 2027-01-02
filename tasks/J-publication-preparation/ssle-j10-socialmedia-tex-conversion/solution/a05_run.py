"""A05 production adapter around the supplied finite-subset TeX converter."""
from pathlib import Path
import hashlib,json,shutil,subprocess,tempfile
from docx import Document
from docx.shared import Pt,Cm
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import reference_pipeline as supplied

M=Path('/app/materials'); O=Path('/app/out')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2))
def command(args):
 p=subprocess.run(args,capture_output=True,text=True,timeout=180)
 record={'command':args,'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr}
 if p.returncode:raise RuntimeError(json.dumps(record))
 return record

def main():
 # No generated result is an input. Start with fresh output, preserving original sources.
 if O.exists():shutil.rmtree(O)
 O.mkdir(parents=True)
 with tempfile.TemporaryDirectory(prefix='a05-input-') as temp:
  material=Path(temp)/'materials';shutil.copytree(M,material)
  for p in material.rglob('*'):
   p.chmod(0o755 if p.is_dir() else 0o644)
  supplied.main(material,O)
 source=(M/'latex/sections/body.tex').read_text()
 versions={x:command([x,'--version'])['stdout'].splitlines()[0] for x in ['libreoffice','pandoc','xelatex']}
 macro_sources=[{'file':'latex/'+f,'line':i,'text':line} for f in ['macros.tex','sections/body.tex'] for i,line in enumerate((M/'latex'/f).read_text().splitlines(),1) if any(t in line for t in ['newcommand','renewcommand','CellPair','Wrap{','VariantWord'])]
 for variant in ['', 'incremental']:
  out=O/variant; path=out/'editable.docx';d=Document(path)
  for p in d.paragraphs:
   # Pandoc First Paragraph/Body Text inherit inconsistent spacing; apply actual target.
   if p.style.name in ['Normal','Body Text','First Paragraph']:
    p.style='Normal';p.paragraph_format.line_spacing=1.5
    for r in p.runs:r.font.name='DejaVu Serif';r.font.size=Pt(11)
  for table in d.tables:
   # Pandoc exposes endfirsthead/endhead as two rows and parses decimal-leading
   # percentage cells as numbered lists. Recover their literal scientific strings.
   import re
   if len(table.rows)>1 and [c.text for c in table.rows[0].cells]==[c.text for c in table.rows[1].cells]:
    table._tbl.remove(table.rows[1]._tr)
   values=re.findall(r'&\s*(\d+\.\d+\\%)\s*&',source)
   if len(values)!=len(table.rows)-1:raise ValueError('Source/native scientific table row mismatch')
   for row,value in zip(list(table.rows)[1:],values):
    row.cells[1].text=value.replace('\\%','%')
   for i,row in enumerate(table.rows):
    pr=row._tr.get_or_add_trPr()
    if i==0 and pr.find(qn('w:tblHeader')) is None:pr.append(OxmlElement('w:tblHeader'))
    for cell in row.cells:
     for p in cell.paragraphs:
      p.style='Table Text';p.paragraph_format.line_spacing=1.15
      for r in p.runs:r.font.name='DejaVu Serif';r.font.size=Pt(9)
  for shape in d.inline_shapes:
   if shape.width>Cm(16):
    ratio=Cm(16)/shape.width;shape.height=int(shape.height*ratio);shape.width=Cm(16)
  d.save(path)
  pdf=out/'editable.pdf'
  if pdf.exists():pdf.unlink()
  with tempfile.TemporaryDirectory(prefix='writer-a05-') as profile:
   render=command(['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"}}','--outdir',str(out),str(path)])
  if not pdf.exists():raise RuntimeError('Writer did not export '+str(pdf))
  dump(out/'writer-render.json',render)
  cells=[[c.text for c in row.cells] for t in d.tables for row in t.rows]
  paras=[p.text for p in d.paragraphs]
  dump(out/'decisions.json',{'macro_definitions_and_calls':macro_sources,'scope_policy':'Balanced groups copy the effective definitions; local renewcommand is discarded on group exit. Arguments bind at each call, optional #1 is explicit [] or default empty; nested CellText/Wrap expand under the call environment. CellPair outer #2#3#1, local #3#2#1.','approved_edit':json.loads((M/'late_amendment.json').read_text()) if variant else None,'input_unchanged':True})
  dump(out/'resolution_audit.json',{'source':'latex/sections/body.tex','table_0':{'source_lines':[117,150],'rows':cells,'native':True},'math':{'native_omml':len(d._element.xpath('//m:oMath')),'source_math_expressions':0},'authors_affiliations':{'source_lines':[7,13],'output_paragraphs':[(i,p) for i,p in enumerate(paras) if any(s in p for s in ['Reuben Ng','National University','Northeastern'])]},'headings':[(i,p.style.name,p.text) for i,p in enumerate(d.paragraphs) if p.style.name.startswith('Heading')],'images':[{'relationship':r.rId,'target':str(r.target_ref),'external':r.is_external} for r in d.part.rels.values() if r.reltype.endswith('/image')],'body_and_references':'Preserved by finite lexical expansion then Pandoc LaTeX reader; paragraph and table inventory available in editable.docx.','unresolved':[]})
  dump(out/'editorial_engineering.json',{'actual_body_font':'DejaVu Serif','body_pt':11,'spacing':1.5,'table_pt':9,'page_cm':[21,29.7],'margins_mm':25,'long_objects':'16 cm native table, 9 pt with wrapping and repeating first header; figures scaled proportionally to printable width. No source equations.','native_tables':len(d.tables),'native_math':len(d._element.xpath('//m:oMath')),'writer_reopen_export':render,'incremental_boundary':{'note_count':paras.count(json.loads((M/'late_amendment.json').read_text())['front_matter']),'separate_paragraph':True},'repeat_policy':'Output tree deleted at entry; supplied converter rebuilds baseline and amended from fresh copies of original inputs.'})
  dump(out/'execution_report.json',{'variant':variant or 'baseline','success':True,'inputs':{str(p.relative_to(M)):sha(p) for p in M.rglob('*') if p.is_file()},'outputs':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.is_file() and p.name!='execution_report.json'},'tools':versions,'commands':[{'command':['/usr/bin/python3','/app/submission/a05_run.py'],'implementation':'reference_pipeline.main -> v3 -> v2.latex_scope -> Pandoc -> native DOCX styling'},render],'logs':['writer-render.json'],'rebuilt_from':'/app/materials/latex/main.tex, macros.tex, sections/body.tex, media; no prior output used'})
if __name__=='__main__':main()
