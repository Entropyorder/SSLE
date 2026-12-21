"""Reference repair: consume rough DOCX + public structural inventory, never clean answer."""
from pathlib import Path
import json,re,argparse
from docx import Document
from docx.shared import Cm,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.style import WD_STYLE_TYPE

def el(tag,**attrs):
 x=OxmlElement('w:'+tag)
 for k,v in attrs.items():x.set(qn('w:'+k),str(v))
 return x

def configure(doc):
 specs={'Normal':(11,False,2,0,6),'Title':(17,True,1.2,0,12),'Subtitle':(10,False,1.2,0,6),'Heading 1':(14,True,1.2,12,6),'Heading 2':(12,True,1.2,10,5),'Heading 3':(11,True,1.2,8,4),'Caption':(10,False,1.2,4,6),'Table Text':(9,False,1.15,0,2),'Table Note':(9,False,1.15,0,4),'Bibliography':(10,False,1.2,0,4),'Figure':(11,False,1,6,0),'Equation':(11,False,1.2,6,6)}
 for name,(size,bold,spacing,before,after) in specs.items():
  st=doc.styles[name] if name in doc.styles else doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
  for part in ('pPr','rPr'):
   old=st.element.find(qn('w:'+part))
   if old is not None:st.element.remove(old)
  st.font.name='DejaVu Serif';st.font.size=Pt(size);st.font.bold=bold;st.font.color.rgb=RGBColor(0,0,0)
  f=st.paragraph_format;f.line_spacing=spacing;f.space_before=Pt(before);f.space_after=Pt(after);f.widow_control=True
  if name.startswith('Heading'):
   f.keep_with_next=True
   st.element.get_or_add_pPr().append(el('outlineLvl',val=int(name[-1])-1))
  if name=='Bibliography':f.left_indent=Cm(.65);f.first_line_indent=Cm(-.65)
 for s in doc.sections:
  s.page_width=Cm(21);s.page_height=Cm(29.7)
  s.top_margin=s.bottom_margin=s.left_margin=s.right_margin=Cm(2.5)
  s.header_distance=s.footer_distance=Cm(1.2)
  cols=s._sectPr.find(qn('w:cols'))
  if cols is not None:cols.set(qn('w:num'),'1');[cols.remove(x) for x in list(cols)]
  for x in s._sectPr.findall(qn('w:lnNumType')):s._sectPr.remove(x)
  s._sectPr.append(el('lnNumType',countBy='1',start='0',distance='240',restart='continuous'))
  p=s.footer.paragraphs[0];p.clear();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
  p.add_run('Page ');field=el('fldSimple',instr=' PAGE ');r=el('r');r.append(el('t'));r[-1].text='1';field.append(r);p._p.append(field)
  p.add_run(' / ');field=el('fldSimple',instr=' NUMPAGES ');r=el('r');r.append(el('t'));r[-1].text='1';field.append(r);p._p.append(field)

ROLE={'title':'Title','authors':'Subtitle','affiliation':'Subtitle','body':'Normal','h1':'Heading 1','h2':'Heading 2','h3':'Heading 3','caption':'Caption','table_caption':'Caption','table_note':'Table Note','reference':'Bibliography','figure':'Figure','equation':'Equation'}
def repair(input_doc,inventory,output):
 doc=Document(input_doc);inv=json.loads(Path(inventory).read_text());configure(doc)
 assert len(doc.paragraphs)==len(inv['paragraphs'])
 for p,item in zip(doc.paragraphs,inv['paragraphs']):
  assert ''.join(p._p.xpath('.//w:t/text()'))==item['text'],item['index']
  pp=p._p.get_or_add_pPr()
  for x in list(pp):pp.remove(x)
  p.style=ROLE[item['role']]
  for r in p._p.xpath('.//w:r'):
   rp=r.find(qn('w:rPr'))
   if rp is not None:
    for x in list(rp):
     if x.tag not in {qn('w:b'),qn('w:i'),qn('w:vertAlign')}:rp.remove(x)
  if item['role'] in ['title','authors','affiliation','figure','equation']:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
  if item['role']=='figure':p.paragraph_format.keep_with_next=True
  if item['role']=='table_caption':p.paragraph_format.keep_with_next=True
  for draw in p._p.xpath('.//wp:inline'):
   ext=draw.find(qn('wp:extent'));w,h=item['drawing_sizes'][0]
   ext.set('cx',str(w));ext.set('cy',str(h))
   for e in draw.xpath('.//a:xfrm/a:ext'):e.set('cx',str(w));e.set('cy',str(h))
 for ti,table in enumerate(doc.tables):
  table.style='Table Grid';table.autofit=False
  cols=len(table.columns);total=16*567
  for c in table.columns:c.width=Cm(16/cols)
  for rix,row in enumerate(table.rows):
   trp=row._tr.get_or_add_trPr()
   for x in list(trp):trp.remove(x)
   trp.append(el('cantSplit'))
   if rix<inv['tables'][ti]['header_rows']:trp.append(el('tblHeader'))
   for cell in row.cells:
    for p in cell.paragraphs:
     pp=p._p.get_or_add_pPr()
     for x in list(pp):pp.remove(x)
     p.style='Table Text'
     for run in p.runs:
      run.font.name='DejaVu Serif';run.font.size=Pt(9);run.font.color.rgb=RGBColor(0,0,0)
      if rix<inv['tables'][ti]['header_rows']:run.bold=True
    for x in cell._tc.get_or_add_tcPr().findall(qn('w:shd')):cell._tc.get_or_add_tcPr().remove(x)
 doc.save(output)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--input',required=True);p.add_argument('--inventory',required=True);p.add_argument('--output',required=True);a=p.parse_args();repair(a.input,a.inventory,a.output)
