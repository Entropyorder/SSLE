"""Executable reference for six editorial workflows; reads only public task material."""
from pathlib import Path
import json,re,copy,zipfile,hashlib,argparse,subprocess,tempfile
from lxml import etree as E
from docx import Document
from docx.shared import Cm,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.opc.part import Part
from docx.opc.packuri import PackURI
from base_layout import configure,el,repair
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M='http://schemas.openxmlformats.org/officeDocument/2006/math'

def pt(p):return ''.join(p._p.xpath('.//w:t/text()'))
def role_inventory(doc,plan):
 heads={x['text']:x['role'] for x in plan['headings']};refs=False;items=[]
 fig=0
 for i,p in enumerate(doc.paragraphs):
  text=pt(p);role='body'
  if text==plan['title']:role='title'
  elif text in plan['author_lines']:role='authors'
  elif text in plan['affiliations']:role='affiliation'
  elif text in heads:role=heads[text];refs=text=='References'
  elif p._p.xpath('.//wp:inline'):role='figure'
  elif text in plan['figure_captions']:role='caption'
  elif text in plan['table_captions']:role='table_caption'
  elif text in plan['table_notes']:role='table_note'
  elif p._p.xpath('.//m:oMath') and not text.strip().strip('0123456789() .'):role='equation'
  elif refs:role='reference'
  item={'index':i,'role':role,'text':text}
  if role=='figure':
   from PIL import Image
   # Read actual drawing blob, not a memorized reference dimension.
   rid=p._p.xpath('.//a:blip')[0].get(qn('r:embed'));im=Image.open(__import__('io').BytesIO(doc.part.related_parts[rid].blob));w,h=im.size;scale=min(15.5/w,16/h)
   item['drawing_sizes']=[[int(Cm(w*scale)),int(Cm(h*scale))]];fig+=1
  items.append(item)
 return {'paragraphs':items,'tables':plan['tables']}

def clean_package(doc):
 # Remove comments as a package relationship and all anchors, never accept scientific text changes.
 for part in [doc.part,*[h.part for s in doc.sections for h in [s.header,s.footer]]]:
  for rid,rel in list(part.rels.items()):
   if rel.reltype.endswith('/comments'):part.drop_rel(rid)
 for x in list(doc._element.iter()):
  if E.QName(x).localname in ['commentRangeStart','commentRangeEnd','commentReference']:
   if x.getparent() is not None:x.getparent().remove(x)
 doc.core_properties.author='';doc.core_properties.last_modified_by='';doc.core_properties.comments='';doc.core_properties.identifier='';doc.core_properties.subject='';doc.core_properties.keywords=''
 for p in doc.paragraphs:
  for r in p.runs:
   rp=r._r.find(qn('w:rPr'))
   if rp is not None:
    for x in list(rp):
     if x.tag in [qn('w:highlight'),qn('w:shd')]:rp.remove(x)

def set_width(table,width_cm):
 table.autofit=False;n=len(table.columns)
 for col in table.columns:col.width=Cm(width_cm/n)
 for tr in table._tbl.findall(qn('w:tr')):
  for cell in tr.findall(qn('w:tc')):
   pr=cell.find(qn('w:tcPr'));span=pr.find(qn('w:gridSpan'));nspan=int(span.get(qn('w:val'))) if span is not None else 1
   ww=pr.find(qn('w:tcW'))
   if ww is None:ww=el('tcW');pr.append(ww)
   ww.set(qn('w:w'),str(round(width_cm*567/n*nspan)));ww.set(qn('w:type'),'dxa')

def section_properties(doc,landscape=False):
 sec=copy.deepcopy(doc.sections[-1]._sectPr)
 size=sec.find(qn('w:pgSz'));size.set(qn('w:w'),'16838' if landscape else '11906');size.set(qn('w:h'),'11906' if landscape else '16838');size.set(qn('w:orient'),'landscape' if landscape else 'portrait')
 typ=sec.find(qn('w:type'))
 if typ is None:typ=el('type');sec.insert(0,typ)
 typ.set(qn('w:val'),'nextPage')
 for n in sec.findall(qn('w:pgNumType')):sec.remove(n)
 return sec

def section_break(doc,anchor,landscape):
 p=el('p');pp=el('pPr');pp.append(el('spacing',before='0',after='0',line='240',lineRule='auto'));pp.append(section_properties(doc,landscape));p.append(pp);anchor.addprevious(p)

def landscape_tables(doc,indices):
 tables=list(doc.tables)
 for idx in indices:
  t=tables[idx];start=t._tbl.getprevious()
  if start is None or start.tag!=qn('w:p'):start=t._tbl
  section_break(doc,start,False)
  end=t._tbl
  while end.getnext() is not None and end.getnext().tag==qn('w:p'):
   nex=end.getnext();style=nex.find('w:pPr/w:pStyle',namespaces={'w':W})
   if style is not None and style.get(qn('w:val'))=='TableNote':end=nex
   else:break
  marker=el('p');end.addnext(marker);section_break(doc,marker,True);marker.getparent().remove(marker)
  set_width(t,24.7)


def bookmark(p,name,number):
 a=el('bookmarkStart',id=number,name=name);b=el('bookmarkEnd',id=number);p._p.insert(1 if p._p.find(qn('w:pPr')) is not None else 0,a);p._p.append(b)

def link(p,name,label):
 h=el('hyperlink',anchor=name,history='1');r=el('r');rp=el('rPr');rp.append(el('color',val='1155AA'));rp.append(el('u',val='single'));r.append(rp);tt=el('t');tt.text=label;r.append(tt);h.append(r);p._p.append(h)

def navigation(doc,plan):
 headings=[p for p in doc.paragraphs if p.style.name.startswith('Heading')]
 for i,p in enumerate(headings):bookmark(p,'sec_'+str(i+1),1000+i)
 anchor=next(p for p in doc.paragraphs if p.text=='Abstract')
 title=anchor.insert_paragraph_before('Contents','Heading 1')
 for i,p in enumerate(headings):
  entry=anchor.insert_paragraph_before();entry.paragraph_format.line_spacing=1.1;link(entry,'sec_'+str(i+1),p.text)
 for p in doc.paragraphs:
  for drawing in p._p.xpath('.//wp:docPr'):
   after=p._p.getnext();caption=''.join(after.xpath('.//w:t/text()')) if after is not None else 'Figure'
   alt=next((x['alt'] for x in plan['figures'] if caption.startswith(x['label']+'.')),caption)
   drawing.set('descr',alt);drawing.set('title',caption[:120])
 doc.core_properties.language='en-US'
 for style in doc.styles:
  if style.type==1:
   rp=style.element.get_or_add_rPr();lang=el('lang',val='en-US');rp.append(lang)


def add_footnotes(doc,notes):
 root=E.Element(qn('w:footnotes'),nsmap={'w':W})
 for ident,kind in [(-1,'separator'),(0,'continuationSeparator')]:
  fn=el('footnote',id=ident,type=kind);p=el('p');r=el('r');r.append(el(kind));p.append(r);fn.append(p);root.append(fn)
 for i,n in enumerate(notes,1):
  matches=[p for p in doc.paragraphs if pt(p).startswith(n['anchor_prefix'])]
  assert len(matches)==1,(n,len(matches))
  r=matches[0].add_run();r.font.superscript=True;r._r.append(el('footnoteReference',id=i))
  fn=el('footnote',id=i);p=el('p');pp=el('pPr');pp.append(el('spacing',line='240',lineRule='auto',after='80'));p.append(pp)
  r=el('r');r.append(el('footnoteRef'));p.append(r);r=el('r');rp=el('rPr');rp.append(el('sz',val='18'));rp.append(el('rFonts',ascii='DejaVu Serif',hAnsi='DejaVu Serif'));r.append(rp);tt=el('t');tt.set('{http://www.w3.org/XML/1998/namespace}space','preserve');tt.text=' '+n['text'];r.append(tt);p.append(r);fn.append(p);root.append(fn)
 part=Part(PackURI('/word/footnotes.xml'),'application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml',E.tostring(root,xml_declaration=True,encoding='UTF-8'),doc.part.package)
 doc.part.relate_to(part,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes')


def wrap_long_equations(doc):
 for math in doc._element.xpath('.//m:oMath'):
  tokens=math.xpath('.//m:t/text()',namespaces={'m':M})
  if len(''.join(tokens))<90:continue
  def unwrap(node):
   name=E.QName(node).localname
   if name=='box':
    args=node.findall('{'+M+'}e')
    if len(args)==1:return [c for e in list(args[0]) for c in unwrap(e)]
   if name=='m':
    rows=node.findall('{'+M+'}mr')
    if len(rows)==1:
     args=rows[0].findall('{'+M+'}e')
     if len(args)==1:return [c for e in list(args[0]) for c in unwrap(e)]
    # JATS alignment tables can encode one equation across several rows.
    # Only unwrap explicit additive continuations, never a general matrix.
    texts=[''.join(row.itertext()).strip() for row in rows]
    if len(rows)>1 and '=' in texts[0] and all(texts[i].startswith(('+','-','−')) or texts[i-1].endswith(('+','-','−')) for i in range(1,len(rows))):
     return [c for row in rows for arg in row.findall('{'+M+'}e') for e in list(arg) for c in unwrap(e)]
   return [node]
  children=[c for node in list(math) for c in unwrap(node)]
  if sum(1 for x in children if ''.join(x.itertext()).strip() in ('+','−','-','='))<3:continue
  lines=[];line=[];length=0
  for x in children:
   val=''.join(x.itertext())
   if length>=40 and val.strip() in ('+','−','-','=') and line:
    lines.append(line);line=[];length=0
   line.append(x);length+=len(val)
  if line:lines.append(line)
  if len(lines)<2:continue
  array=OxmlElement('m:eqArr')
  for line in lines:
   row=OxmlElement('m:e')
   for x in line:row.append(x)
   array.append(row)
  for original in list(math):math.remove(original)
  math.append(array)


def render(path):
 with tempfile.TemporaryDirectory(prefix='lo-') as profile:
  filter='pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"},"ExportBookmarks":{"type":"boolean","value":"true"}}'
  result=subprocess.run(['libreoffice','-env:UserInstallation=file://'+profile,'--headless','--convert-to',filter,'--outdir',str(path.parent),str(path)],capture_output=True,text=True,timeout=150)
  if result.returncode or not path.with_suffix('.pdf').exists():raise RuntimeError(result.stdout+result.stderr)
 return result.stdout+result.stderr


def restore_pdf_navigation(path):
 # LO 7.4 retains heading destinations but drops some DOCX anchor annotations.
 # Add only clickable rectangles targeting its actual rendered heading positions.
 import fitz
 pdf=fitz.open(path);toc=pdf.get_toc(False)
 targets=[x for x in toc if x[1]!='Contents'];assert targets
 first=targets[0][3];cutpage=first['page'];cuty=first['to'].y
 used=set();linked=[]
 for _,title,_,dest in targets:
  matches=[]
  for pi in range(cutpage+1):
   for rect in pdf[pi].search_for(title):
    if pi==cutpage and rect.y1>=cuty-1:continue
    key=(pi,round(rect.x0,1),round(rect.y0,1))
    if key not in used:matches.append((pi,rect,key))
  if not matches:raise ValueError('Cannot locate rendered contents entry: '+title)
  pi,rect,key=matches[0];used.add(key)
  pdf[pi].insert_link({'kind':fitz.LINK_GOTO,'from':rect,'page':dest['page'],'to':dest['to']})
  linked.append({'title':title,'contents_page':pi+1,'destination_page':dest['page']+1})
 temp=path.with_suffix('.nav.pdf');pdf.save(temp);pdf.close();temp.replace(path)
 return linked


def appendix_split(doc,plan):
 appendix=Document();configure(appendix);appendix.add_heading('Figure and table appendix',0)
 body=doc._element.body;blocks=list(body);groups=[];group=None
 for elem in blocks:
  if elem.tag==qn('w:sectPr'):continue
  text=''.join(elem.xpath('.//w:t/text()'));style=elem.find('w:pPr/w:pStyle',namespaces={'w':W})
  name=style.get(qn('w:val'),'') if style is not None else ''
  start=(name=='Figure' or name=='Caption' and re.match(r'^Table\s+\d',text))
  if start:
   group=[];groups.append(group)
  isfloat=start or (group is not None and (elem.tag==qn('w:tbl') or name in ['Caption','TableNote']))
  if isfloat:
   group.append(elem)
  else:group=None
 maps=[]
 for i,g in enumerate(groups):
  cap=next((''.join(x.xpath('.//w:t/text()')) for x in g if ''.join(x.xpath('.//w:t/text()')).startswith(('Fig','Table'))),'')
  assert cap, 'Caption not found for float'
  label=re.match(r'^(?:Fig(?:ure)?|Table)\s+\d+',cap).group()
  p=el('p');pr=el('pPr');pr.append(el('pStyle',val='Caption'));p.append(pr);rr=el('r');tt=el('t');tt.text='['+label+' — see separate appendix.]';rr.append(tt);p.append(rr);g[0].addprevious(p)
  # Copy relationships for embedded figures into the independent appendix part.
  for elem in g:
   for blip in elem.xpath('.//a:blip'):
    rid=blip.get(qn('r:embed'));part=doc.part.related_parts[rid]
    new=appendix.part.relate_to(part,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/image');blip.set(qn('r:embed'),new)
   body.remove(elem);appendix._element.body.insert(len(appendix._element.body)-1,elem)
  maps.append({'label':label,'order':i+1,'destination':'appendix.docx','caption':cap})
 return appendix,maps


def main(material,out):
 material=Path(material);out=Path(out);out.mkdir(parents=True,exist_ok=True);plan=json.loads((material/'editorial_plan.json').read_text())
 source=Document(material/'rough_manuscript.docx');inv=role_inventory(source,plan)
 with tempfile.TemporaryDirectory() as tmp:
  invfile=Path(tmp)/'roles.json';invfile.write_text(json.dumps(inv));repair(material/'rough_manuscript.docx',invfile,out/'formatted.docx')
 doc=Document(out/'formatted.docx');clean_package(doc)
 for t in doc.tables:set_width(t,16)
 doc.core_properties.title=plan['title'][:250]
 wrap_long_equations(doc)
 group=plan['group'];produced=[]
 if group=='landscape':landscape_tables(doc,plan['landscape_table_indices'])
 if group=='accessible':navigation(doc,plan)
 if group=='footnotes':add_footnotes(doc,plan['editorial_notes'])
 if group=='appendix':
  appendix,maps=appendix_split(doc,plan);clean_package(appendix);appendix.save(out/'appendix.docx');produced.append('appendix.docx');(out/'crosswalk.json').write_text(json.dumps(maps,ensure_ascii=False,indent=2))
 doc.save(out/'formatted.docx');produced.insert(0,'formatted.docx')
 if group=='blind':
  blind=Document(out/'formatted.docx');title=Document();configure(title);title.add_heading(plan['title'],0)
  for p in list(blind.paragraphs):
   if pt(p) in plan['author_lines']+plan['affiliations']:
    title.add_paragraph(pt(p));p._p.getparent().remove(p._p)
  clean_package(blind);blind.save(out/'anonymous.docx');clean_package(title);title.save(out/'title_page.docx');produced+=['anonymous.docx','title_page.docx']
 if group=='dual':
  compact=Document(out/'formatted.docx');compact.styles['Normal'].font.size=Pt(10);compact.styles['Normal'].paragraph_format.line_spacing=1.15;compact.styles['Normal'].paragraph_format.space_after=Pt(4)
  for sec in compact.sections:sec.top_margin=sec.bottom_margin=sec.left_margin=sec.right_margin=Cm(2)
  for table in compact.tables:set_width(table,17)
  for sec in compact.sections:
   for x in sec._sectPr.findall(qn('w:lnNumType')):sec._sectPr.remove(x)
  compact.save(out/'compact.docx');produced.append('compact.docx')
 if group=='footnotes':
  (out/'comment_disposition.json').write_text(json.dumps([{'id':n['id'],'action':'resolved_as_native_footnote','anchor_prefix':n['anchor_prefix'],'note':n['text']} for n in plan['editorial_notes']],ensure_ascii=False,indent=2))
 logs={name:render(out/name) for name in produced}
 if group=='accessible':
  nav=restore_pdf_navigation(out/'formatted.pdf');(out/'navigation-map.json').write_text(json.dumps(nav,ensure_ascii=False,indent=2))
 report={'task':plan['id'],'profile':group,'input_sha256':hashlib.sha256((material/'rough_manuscript.docx').read_bytes()).hexdigest(),'outputs':{},'render_logs':logs,'libreoffice_version':subprocess.check_output(['libreoffice','--version'],text=True).strip()}
 for name in produced:
  for f in [out/name,(out/name).with_suffix('.pdf')]:report['outputs'][f.name]={'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'bytes':f.stat().st_size}
 (out/'production_report.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('material');p.add_argument('output');a=p.parse_args();main(a.material,a.output)
