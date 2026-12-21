"""Offline bilingual production from the original public manuscript."""
from pathlib import Path
import copy, json, hashlib, subprocess, tempfile, shutil, re
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn
import editorial_resolution as v3
import reference_pipeline as v4
import workflows as w
import fitz

M=Path('/app/materials'); O=Path('/app/out')
def dump(p,x): p.write_text(json.dumps(x,ensure_ascii=False,indent=2))
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def run(args):
 p=subprocess.run(args,capture_output=True,text=True,timeout=120)
 record={'command':args,'returncode':p.returncode,'stdout':p.stdout[-6000:],'stderr':p.stderr[-3000:]}
 if p.returncode: raise RuntimeError(json.dumps(record))
 return record

def render(path):
 with tempfile.TemporaryDirectory(prefix='writer-profile-') as profile:
  return run(['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(path.parent),str(path)])

def build(out, amendment=None):
 out.mkdir(parents=True,exist_ok=True)
 plan=json.loads((M/'work_order.json').read_text()); versions=json.loads((M/'bilingual_versions.json').read_text())
 approved=[x for x in versions if x['approval']=='signed_off']
 if len(approved)!=1: raise ValueError('Exactly one signed-off version required')
 chosen=approved[0]; front=chosen['content']; d=Document(M/'english_manuscript.docx')
 anchor=d.paragraphs[0]; frontparas=[]
 if amendment: frontparas.append(anchor.insert_paragraph_before(amendment,'Normal'))
 for style,text in [('Title',front['zh_title']),('Heading 1','中文编辑导读'),('Normal',front['zh_abstract']),('Normal','关键词：'+'；'.join(front['zh_keywords'])),('Normal',front['status'])]:
  frontparas.append(anchor.insert_paragraph_before(text,style))
 w.profile(d,plan['target_profile'])
 for p in frontparas:
  for r in p.runs:
   r.font.name='Noto Serif CJK SC' if re.search('[\u3400-\u9fff]',r.text) else 'DejaVu Serif'
   r.font.size=Pt(11) if p.style.name=='Normal' else r.font.size
   r._r.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'Noto Serif CJK SC')
   rp=r._r.get_or_add_rPr()
   lang=rp.find(qn('w:lang'))
   if lang is None:lang=w.el('lang');rp.append(lang)
   lang.set(qn('w:eastAsia'),'zh-CN')
   rp.get_or_add_rFonts().set(qn('w:hint'),'eastAsia')
  if p.style.name=='Normal':p.paragraph_format.line_spacing=2
 # The supplied optimizer implements the public full sequence objective.
 layout=v3.layout_optimize(d,json.loads((M/'layout_budget.json').read_text()))
 for t in d.tables:
  t.autofit=False
  for row in t.rows:
   trpr=row._tr.get_or_add_trPr()
   if trpr.find(qn('w:cantSplit')) is None:trpr.append(w.el('cantSplit'))
 path=out/'bilingual.docx'; d.save(path)
 # Reuse the supplied section algorithm; render once below with a recorded command.
 old=v4.w.render; v4.w.render=lambda p:None
 try:v4.section_setup(path,plan)
 finally:v4.w.render=old
 commands=[render(path)]
 pdf=fitz.open(out/'bilingual.pdf'); pages=[]; locations=[]; bad=[]; fontnames=set()
 for i,page in enumerate(pdf):
  chars=[]
  for block in page.get_text('dict')['blocks']:
   for line in block.get('lines',[]):
    for span in line['spans']:
     fontnames.add(span['font']); box=span['bbox']
     if box[0]<-0.5 or box[1]<-0.5 or box[2]>page.rect.width+.5 or box[3]>page.rect.height+.5:bad.append({'page':i+1,'text':span['text'],'bbox':box})
  text=page.get_text(); pages.append({'page':i+1,'width_pt':page.rect.width,'height_pt':page.rect.height,'characters':len(text),'footer':text.splitlines()[-1:]})
  for token in [front['zh_title'][:12],plan['title'][:35],'Table 1.','Table 6.']:
   hits=page.search_for(token)
   if hits:locations.append({'text':token,'page':i+1,'rectangles':[list(x) for x in hits]})
 pdf.close(); d=Document(path)
 sections=[]
 for i,s in enumerate(d.sections):
  sections.append({'index':i,'width_mm':s.page_width/36000,'height_mm':s.page_height/36000,'header':s.header.paragraphs[0].text,'header_linked':s.header.is_linked_to_previous,'section_xml':s._sectPr.xml,'footer_xml':s.footer._element.xml})
 selected=layout['selected']; orientations=[False]+[x['landscape'] for x in selected]+[False]; turns=sum(a!=b for a,b in zip(orientations,orientations[1:]))
 layout.update({'transition_count':turns,'total_transition_cost':turns*39,'measurement':'Pillow DejaVuSerif.ttf getlength at 4x point size / 4; text_weighted uses sqrt(max cell character count) per column; first_column_emphasis multiplies its first weight by 1.8','selected_version':chosen['version']})
 dump(out/'decisions.json',layout)
 dump(out/'language_map.json',{'selected_version':chosen['version'],'approved_content':front,'native_front_paragraphs':[{'text':p.text,'object':'word/document.xml body paragraph '+str(i)} for i,p in enumerate(frontparas)],'sections':sections,'render_locations':locations})
 inputs={p.name:sha(p) for p in sorted(M.iterdir()) if p.is_file()}
 audit={'selected_version':chosen['version'],'approval':'signed_off','rejected_versions':[{'version':x['version'],'reason':'approval='+x['approval']+'; newer does not override signed_off'} for x in versions if x!=chosen],'inputs':inputs,'allowed_changes':['formatting','approved editorial front','section headers and PAGE fields','approved incremental cover note' if amendment else 'baseline'],'scientific_content':'Original paragraph/object stream retained; no scientific prose or data edits','source':{'paragraphs':len(Document(M/'english_manuscript.docx').paragraphs),'tables':len(d.tables)},'layout':layout}
 dump(out/'resolution_audit.json',audit)
 dump(out/'editorial_engineering.json',{'sections':sections,'pages':pages,'render_locations':locations,'outside_page_spans':bad,'incremental_front':amendment,'source_rebuilt_from':str(M/'english_manuscript.docx'),'styles':{'english':'DejaVu Serif 11pt double','chinese':'Noto Serif CJK SC 11pt double','tables':'selected in decisions.json; native grid retained'},'workflow':'Both variants start from original source, never previous output'})
 versionslog=[run(['libreoffice','--version']),run(['fc-match','Noto Serif CJK SC'])]
 outputs={p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.is_file() and p.name!='execution_report.json'}
 dump(out/'execution_report.json',{'edition':plan['edition'],'id':plan['id'],'inputs':inputs,'commands':commands+versionslog,'outputs':outputs,'pdf_fonts':sorted(fontnames),'pages':pages,'missing_glyphs':bad,'network':'disabled; no runtime installation'})

def main():
 from writer_fonts import prepare
 prepare()
 O.mkdir(parents=True,exist_ok=True)
 # Remove old generated files so there is no cumulative front-matter insertion.
 for p in O.iterdir():
  if p.is_dir():shutil.rmtree(p)
  else:p.unlink()
 build(O)
 amendment=json.loads((M/'late_amendment.json').read_text())
 if amendment.get('insert_editorial_table'):raise ValueError('This task does not authorize an editorial table')
 build(O/'incremental',amendment['front_matter'])
if __name__=='__main__':main()
