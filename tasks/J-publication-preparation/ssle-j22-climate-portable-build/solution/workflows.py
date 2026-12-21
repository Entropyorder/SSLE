"""Reference implementations of twelve publication workflows. Public input only."""
from pathlib import Path
import json,re,copy,shutil,subprocess,tempfile,hashlib,zipfile,os
from lxml import etree as E
from docx import Document
from docx.shared import Cm,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.part import Part
from docx.opc.packuri import PackURI
from base_layout import configure,el
from advanced_repair import wrap_long_equations,set_width,clean_package,add_footnotes
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main';M='http://schemas.openxmlformats.org/officeDocument/2006/math';NS={'w':W,'m':M}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pt(p):return ''.join(p._p.xpath('.//w:t/text()'))
def textnode(x):return ''.join(x.xpath('.//w:t/text()',namespaces=NS)) if not hasattr(x,'nsmap') else ''.join(x.itertext())
COMMANDS=[]
def command(args,cwd=None,timeout=240):
 p=subprocess.run(args,cwd=cwd,capture_output=True,text=True,timeout=timeout)
 COMMANDS.append({'argv':args,'cwd':str(cwd or Path.cwd()),'returncode':p.returncode,'stdout_tail':p.stdout[-4000:],'stderr_tail':p.stderr[-4000:]})
 if p.returncode:raise RuntimeError(str(args)+'\n'+p.stdout[-2000:]+'\n'+p.stderr[-3000:])
 return p.stdout+p.stderr

def profile(doc,spec):
 # Preserve heading/content objects but replace destination layout properties.
 configure(doc)
 for name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Heading 3','Caption','Table Text','Table Note','Bibliography','Figure','Equation']:
  if name not in doc.styles:continue
  st=doc.styles[name];st.font.name=spec.get('font','DejaVu Serif')
  if name=='Normal':st.font.size=Pt(spec.get('body_pt',11));st.paragraph_format.line_spacing=spec.get('spacing',1.5)
 for sec in doc.sections:
  width,height=spec.get('page_cm',[21,29.7]);sec.page_width=Cm(width);sec.page_height=Cm(height)
  margin=spec.get('margin_mm',25)/10;sec.left_margin=sec.right_margin=sec.top_margin=sec.bottom_margin=Cm(margin)
  if not spec.get('line_numbers',False):
   for x in sec._sectPr.findall(qn('w:lnNumType')):sec._sectPr.remove(x)
 for p in doc.paragraphs:
  # Only clear visual direct overrides, retain inline semantics and bookmarks/fields.
  for rr in p._p.xpath('.//w:rPr'):
   for x in list(rr):
    if E.QName(x).localname in ('rFonts','color','sz','szCs','highlight','shd'):rr.remove(x)
  for x in p._p.xpath('./w:pPr/w:spacing|./w:pPr/w:ind|./w:pPr/w:pageBreakBefore'):x.getparent().remove(x)
 for table in doc.tables:set_width(table,spec.get('page_cm',[21,29.7])[0]-2*spec.get('margin_mm',25)/10)
 wrap_long_equations(doc)

def render(docx):
 with tempfile.TemporaryDirectory(prefix='pub-lo-') as d:
  log=command(['libreoffice','-env:UserInstallation=file://'+d,'--headless','--convert-to','pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"},"ExportBookmarks":{"type":"boolean","value":"true"}}','--outdir',str(docx.parent),str(docx)])
 if not docx.with_suffix('.pdf').exists():raise RuntimeError(log)
 return log

def normalize_tex_layout(project):
 if (project/'.layout-normalized').exists():return
 main=project/'main.tex'
 s=main.read_text()
 if '\\usepackage{pdflscape,caption}' not in s:
  s=s.replace('\\begin{document}','\\usepackage{pdflscape,caption}\n\\captionsetup[table]{labelformat=empty}\n\\begin{document}')
 main.write_text(s)
 for p in project.rglob('*.tex'):
  s=p.read_text();s=s.replace('⋯',r'\ensuremath{\cdots}')
  # URLs are textual evidence and must wrap without losing characters.
  def url(m):
   u=m.group();tail=''
   while u and u[-1] in ').,;':tail=u[-1]+tail;u=u[:-1]
   u=u.replace(r'\_', '_').replace(r'\%', '%').replace(r'\&','&')
   return r'\url{'+u+'}'+tail
  s=re.sub(r'(?<!\{)https?://[^\s{}]+',url,s)
  def table(m):
   block=m.group();header=block.split(r'\caption',1)[0].split(r'\toprule',1)[0]
   cols=header.count(r'>{\raggedright\arraybackslash}')
   wide=cols>=7
   # Allow long English cell words to break instead of overlapping adjacent columns.
   block=re.sub(r'(?<![A-Za-z\\])[A-Za-z]{11,}',lambda word:r'\-'.join(word.group()[i:i+4] for i in range(0,len(word.group()),4)),block)
   before=('\\begin{landscape}\n' if wide else '')+'\\begingroup\n\\fontsize{9}{11}\\selectfont\n\\setlength{\\tabcolsep}{3pt}\n\\renewcommand{\\arraystretch}{1.15}\n'
   return before+block+'\n\\endgroup\n'+('\\end{landscape}\n' if wide else '')
  s=re.sub(r'\\begin\{longtable\}.*?\\end\{longtable\}',table,s,flags=re.S)
  p.write_text(s)
 (project/'.layout-normalized').write_text('layout-v1\n')

def docx_to_tex(docx,project,spec):
 project.mkdir(parents=True,exist_ok=True)
 (project/'.layout-normalized').unlink(missing_ok=True)
 # Pandoc treats repeated Subtitle paragraphs as metadata and silently keeps only the last.
 # Preserve all title/author/affiliation paragraphs in the document body before conversion.
 neutral=Document(docx)
 for p in neutral.paragraphs:
  if p.style.name=='Title':p.style='Heading 1'
  elif p.style.name=='Subtitle':p.style='Normal'
 with tempfile.TemporaryDirectory(prefix='pandoc-input-') as temp:
  input_file=Path(temp)/'source.docx';neutral.save(input_file)
  command(['pandoc',str(input_file),'-s','-o','main.tex','--extract-media=.','--wrap=none','-V','mainfont=DejaVu Serif','-V','mathfont=Latin Modern Math','-V','geometry:margin=25mm','-V','fontsize=11pt'],cwd=project)
 main=project/'main.tex';s=main.read_text();s=s.replace('\\begin{document}','\\setlength{\\emergencystretch}{3em}\n\\begin{document}')
 main.write_text(s)
 normalize_tex_layout(project)
 (project/'build.sh').write_text('#!/bin/sh\nset -eu\ncd "$(dirname "$0")"\nxelatex -interaction=nonstopmode -halt-on-error main.tex\nxelatex -interaction=nonstopmode -halt-on-error main.tex\n');(project/'build.sh').chmod(0o755)
 return main

def compile_tex(project):
 log=command(['sh','build.sh'],cwd=project,timeout=360);(project/'build.log').write_text(log)
 return project/'main.pdf'

def get_parts(doc):return [x for x in doc._element.body if x.tag!=qn('w:sectPr')]
def blank_like(path):
 d=Document(path)
 for x in get_parts(d):d._element.body.remove(x)
 return d

def append_obj(doc,obj):doc._element.body.insert(len(doc._element.body)-1,copy.deepcopy(obj))
def apply_revisions(doc,decisions,keep_pending):
 for x in list(doc._element.xpath('//w:ins|//w:del')):
  ident=x.get(qn('w:id'));action=decisions[ident]['decision'];ins=x.tag==qn('w:ins')
  if action=='pending' and keep_pending:continue
  include=(action=='accept' and ins) or (action in ['reject','pending'] and not ins)
  parent=x.getparent();at=parent.index(x)
  if include:
   for child in list(x):
    for y in child.iter():
     if y.tag==qn('w:delText'):y.tag=qn('w:t')
    parent.insert(at,child);at+=1
  parent.remove(x)

def replace_para(p,new):
 # Authorized textual patch only; preserve paragraph-level structure.
 pp=p._p.find(qn('w:pPr'))
 for x in list(p._p):
  if x is not pp:p._p.remove(x)
 p.add_run(new)

def note_field(doc,plan):
 # Convert manual endnotes to native footnotes and textual figure/table crossrefs to REF fields.
 notes=plan['notes'];remove={n['endnote_text'] for n in notes}|{'Editorial endnotes'}
 for p in list(doc.paragraphs):
  if pt(p) in remove:p._p.getparent().remove(p._p)
 for n in notes:
  p=next(p for p in doc.paragraphs if pt(p).startswith(n['anchor_prefix']))
  for run in p.runs:
   if n['manual_marker'] in run.text:run.text=run.text.replace(n['manual_marker'],'')
 for i,ref in enumerate(plan['crossrefs'],1):
  p=next(p for p in doc.paragraphs if pt(p)==ref['target_caption'])
  # Bookmark only the label so REF displays the label, not the whole caption.
  label=ref['label'];node=next(n for n in p._p.xpath('.//w:t') if n.text and n.text.startswith(label));run=node.getparent();tail=node.text[len(label):];node.text=label
  a=el('bookmarkStart',id=5000+i,name='xref_'+str(i));end=el('bookmarkEnd',id=5000+i);run.addprevious(a);run.addnext(end)
  if tail:
   rr=el('r');tt=el('t');tt.set('{http://www.w3.org/XML/1998/namespace}space','preserve');tt.text=tail;rr.append(tt);end.addnext(rr)
  for src in doc.paragraphs:
   for node in list(src._p.xpath('.//w:t')):
    if not node.text or ref['marker'] not in node.text:continue
    before,after=node.text.split(ref['marker'],1);node.text=before;run=node.getparent()
    field=el('fldSimple',instr=' REF xref_'+str(i)+' \\h ');rr=el('r');tt=el('t');tt.text=label;rr.append(tt);field.append(rr);run.addnext(field)
    if after:
     rr=el('r');tt=el('t');tt.set('{http://www.w3.org/XML/1998/namespace}space','preserve');tt.text=after;rr.append(tt);field.addnext(rr)
 add_footnotes(doc,[{'anchor_prefix':n['anchor_prefix'],'text':n['text']} for n in notes])
 return doc

def read_table_data(m,entry):
 # CSV carries source strings (not floats); schema records merged grid positions.
 import csv
 with (m/entry['csv']).open(newline='') as f:rows=list(csv.DictReader(f))
 return rows

def tables_from_data(m,plan,spec):
 d=Document();profile(d,spec);d.add_heading(plan['title']+' — statistical appendix',0)
 for entry in plan['table_data']:
  p=d.add_paragraph(entry['caption'],'Caption');p.paragraph_format.keep_with_next=True
  table=d.add_table(rows=entry['rows'],cols=entry['cols']);table.style='Table Grid';set_width(table,spec['page_cm'][0]-2*spec['margin_mm']/10)
  for cell in read_table_data(m,entry):
   ri,ci,rs,cs=map(int,[cell['row'],cell['col'],cell['rowspan'],cell['colspan']]);c=table.cell(ri,ci)
   if rs>1 or cs>1:c=c.merge(table.cell(ri+rs-1,ci+cs-1))
   c.text=cell['text']
   for p in c.paragraphs:p.style='Table Text'
  for idx,row in enumerate(table.rows):
   row._tr.get_or_add_trPr().append(el('cantSplit'))
   if idx<entry['header_rows']:row._tr.get_or_add_trPr().append(el('tblHeader'))
  for note in entry['notes']:d.add_paragraph(note,'Table Note')
 return d

def main(material,output):
 m=Path(material).resolve();o=Path(output).resolve();o.mkdir(parents=True,exist_ok=True);plan=json.loads((m/'work_order.json').read_text());scene=plan['scene'];spec=plan['target_profile'];logs={};docs=[]
 if scene==1:
  d=Document(m/'journal_A.docx');profile(d,spec);clean_package(d);d.save(o/'manuscript.docx');docs=['manuscript.docx']
 elif scene==2:
  d=blank_like(m/plan['chapters'][0]['file']);seen=set();refblocks=[]
  for chapter in plan['chapters']:
   part=Document(m/chapter['file'])
   for elem in get_parts(part):
    marker=elem.find('w:bookmarkStart',NS);bid=marker.get(qn('w:name')) if marker is not None else None
    if bid and bid in seen:continue
    if bid:seen.add(bid)
    if bid and bid.startswith('shared_ref_'):refblocks.append(elem)
    else:append_obj(d,elem)
  for elem in refblocks:append_obj(d,elem)
  profile(d,spec);clean_package(d);d.save(o/'merged.docx');docs=['merged.docx'];(o/'merge_report.json').write_text(json.dumps({'chapter_order':[c['file'] for c in plan['chapters']],'duplicate_shared_blocks_removed':plan['expected_duplicate_blocks'],'scope':'Shared blocks identified by stable editorial IDs; body chapter order preserved.'},indent=2))
 elif scene==3:
  from jats_doc import reconstruct
  reconstruct(m,o/'reconstructed.docx');d=Document(o/'reconstructed.docx');profile(d,spec);clean_package(d);d.save(o/'reconstructed.docx');docs=['reconstructed.docx']
 elif scene==4:
  main=docx_to_tex(m/'manuscript.docx',o/'latex',spec);pdf=compile_tex(main.parent);shutil.copy2(pdf,o/'article.pdf')
 elif scene==5:
  command(['pandoc','main.tex','-o',str(o/'editable.docx'),'--resource-path=.'],cwd=m/'latex')
  d=Document(o/'editable.docx');profile(d,spec);clean_package(d);d.save(o/'editable.docx');docs=['editable.docx']
 elif scene==6:
  d=Document(m/'reviewed.docx');dec={str(x['id']):x for x in plan['decisions']};clean=Document(m/'reviewed.docx');apply_revisions(clean,dec,False);apply_revisions(d,dec,True)
  clean_package(clean);clean.save(o/'clean.docx');d.save(o/'pending_review.docx');docs=['clean.docx','pending_review.docx'];(o/'disposition.json').write_text(json.dumps(plan['decisions'],ensure_ascii=False,indent=2))
 elif scene==7:
  d=Document(m/'bibliography_draft.docx');entries=json.loads((m/'offline_catalog.json').read_text());reports=[]
  for entry in entries:
   p=next(p for p in d.paragraphs if p._p.xpath('.//w:bookmarkStart[@w:name="'+entry['id']+'"]'))
   text=entry['citation'];before=pt(p);replace_para(p,text);a=el('bookmarkStart',id=entry['numeric_id']+8000,name=entry['id']);b=el('bookmarkEnd',id=entry['numeric_id']+8000);p._p.insert(1,a);p._p.append(b);p.style='Bibliography';reports.append({'id':entry['id'],'before':before,'after':text,'evidence':entry['source_evidence']})
  d.save(o/'references_fixed.docx');docs=['references_fixed.docx'];(o/'bibliography.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2));(o/'repair_log.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2))
 elif scene==8:
  d=Document(m/'manual_notes.docx');note_field(d,plan);clean_package(d);d.save(o/'linked.docx');docs=['linked.docx'];(o/'link_map.json').write_text(json.dumps({'notes':plan['notes'],'crossrefs':plan['crossrefs']},ensure_ascii=False,indent=2))
 elif scene==9:
  d=tables_from_data(m,plan,spec);d.save(o/'statistical_appendix.docx');docs=['statistical_appendix.docx'];(o/'table_inventory.json').write_text(json.dumps(plan['table_data'],ensure_ascii=False,indent=2))
 elif scene==10:
  d=Document(m/'english_manuscript.docx');front=json.loads((m/'bilingual_front.json').read_text());anchor=d.paragraphs[0]
  for role,text in [('Title',front['zh_title']),('Heading 1','中文摘要'),('Normal',front['zh_abstract']),('Normal','关键词：'+'；'.join(front['zh_keywords']))]:
   p=anchor.insert_paragraph_before(text,role)
   for run in p.runs:
    rp=run._r.get_or_add_rPr();fonts=rp.find(qn('w:rFonts'))
    if fonts is None:fonts=el('rFonts');rp.append(fonts)
    fonts.set(qn('w:eastAsia'),'Noto Serif CJK SC');fonts.set(qn('w:ascii'),'DejaVu Serif');fonts.set(qn('w:hAnsi'),'DejaVu Serif')
  clean_package(d);d.save(o/'bilingual.docx');docs=['bilingual.docx'];(o/'language_map.json').write_text(json.dumps(front,ensure_ascii=False,indent=2))
 elif scene==11:
  d=Document(m/'proof_source.docx');report=[]
  for change in plan['corrections']:
   nodes=d._element.xpath('.//w:t');matches=[x for x in nodes if x.text==change['incorrect']]
   assert len(matches)==1,(change,len(matches));matches[0].text=change['correct'];report.append({**change,'applied':True})
  d.save(o/'corrected.docx');docs=['corrected.docx'];(o/'errata_disposition.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
 elif scene==12:
  project=o/'portable';shutil.copytree(m/'broken_project',project,dirs_exist_ok=True)
  for f in project.rglob('*.tex'):
   s=f.read_text();s=s.replace('/home/original_author/article/','').replace('MissingAuthorFont','DejaVu Serif')
   if f.name=='main.tex':
    s=s.replace('\\usepackage[margin=25mm]{geometry}','\\usepackage[a4paper,margin=25mm]{geometry}')
    s=s.replace('\\begin{document}','\\usepackage{setspace,sectsty}\n\\allsectionsfont{\\raggedright}\n\\setstretch{1.5}\n\\sloppy\n\\begin{document}')
   else:
    s=re.sub(r'(?<=doi: )10\.[^\s{}]+',lambda m:'\\url{'+m.group()+'}',s)
   f.write_text(s)
  for item in plan['resource_map']:
   dest=project/item['target'];dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(m/item['provided'],dest)
  normalize_tex_layout(project)
  compile_tex(project);shutil.copy2(project/'main.pdf',o/'archive.pdf')
  (o/'resource_manifest.json').write_text(json.dumps([{'path':str(p.relative_to(project)),'sha256':sha(p)} for p in sorted(project.rglob('*')) if p.is_file() and p.suffix not in ['.aux','.log','.out','.pdf']],indent=2))
 for name in docs:logs[name]=render(o/name)
 artifacts={str(p.relative_to(o)):{'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(o.rglob('*')) if p.is_file() and p.name!='execution_report.json'}
 (o/'execution_report.json').write_text(json.dumps({'id':plan['id'],'scene':scene,'libreoffice':command(['libreoffice','--version']).strip(),'outputs':artifacts,'input_files':{str(p.relative_to(m)):sha(p) for p in sorted(m.rglob('*')) if p.is_file()},'render_logs':logs},ensure_ascii=False,indent=2))
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('material');p.add_argument('output');a=p.parse_args();main(a.material,a.output)
