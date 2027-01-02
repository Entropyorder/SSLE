from pathlib import Path
import sys,json,re,shutil,hashlib,random,zipfile,copy
sys.path.insert(0,str(Path(__file__).parent/'vendor'))
from lxml import etree as E
from docx import Document
from docx.shared import Cm,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from PIL import Image
import mathml2omml
from base_layout import configure,repair,el
R=Path(__file__).resolve().parents[1];B=R/'delivery'
C=[];NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main','m':'http://schemas.openxmlformats.org/officeDocument/2006/math'}
FOCUS=['PDF reconstruction']
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def txt(e):return re.sub(r'\s+',' ',''.join(e.itertext())).strip() if e is not None else ''
def tag(e):return E.QName(e).localname if isinstance(e.tag,str) else ''
def math(e):
 s=E.tostring(e,encoding='unicode',with_tail=False);s=s.replace('mml:','').replace('xmlns:mml=','xmlns=')
 om=mathml2omml.convert(s)
 return E.fromstring(('<root xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'+om+'</root>').encode())[0]
def inline(p,e,bold=False,italic=False,vertical=None):
 if e.text:
  rr=p.add_run(re.sub(r'\s+',' ',e.text));rr.bold=bold or None;rr.italic=italic or None
  if vertical=='sup':rr.font.superscript=True
  if vertical=='sub':rr.font.subscript=True
 for c in e:
  t=tag(c)
  if t=='math':p._p.append(math(c))
  elif t in ['fig','table-wrap','disp-formula','supplementary-material','object-id','graphic','label']:pass
  else:
   before=len(p.runs);inline(p,c,bold or t=='bold',italic or t=='italic',t if t in ['sup','sub'] else vertical)
   for rr in p.runs[before:]:
    if bold or t=='bold':rr.bold=True
    if italic or t=='italic':rr.italic=True
    if t=='sup' or vertical=='sup':rr.font.superscript=True
    if t=='sub' or vertical=='sub':rr.font.subscript=True
  if c.tail:p.add_run(re.sub(r'\s+',' ',c.tail))
def make(row,idx):
 code,slug,pmc,doi=row;src=R/'source-archive'/code;meta=json.loads((src/'metadata.json').read_text());tree=E.parse(str(src/'article.xml')).getroot()
 root=B/'tasks'/(code+'-'+slug);pub=root/'input';m=pub/'materials';gold=root/'golden';author=root/'author';env=root/'environment'
 for p in [m,gold,author,env]:p.mkdir(parents=True,exist_ok=True)
 doc=Document();configure(doc);roles=[];drawings={};tables=[];placed=set();floats={x.get('id'):x for x in tree.findall('./body//fig')+tree.findall('./body//table-wrap')}
 def para(role,node=None,text=None):
  p=doc.add_paragraph();roles.append(role)
  if node is not None:inline(p,node)
  elif text is not None:p.add_run(text)
  return p
 para('title',text=meta['title'])
 authors=[]
 for c in tree.findall('./front/article-meta/contrib-group/contrib'):
  if c.get('contrib-type')=='author' or c.getparent().get('content-type')=='author':
   n=c.find('name');authors.append(' '.join(filter(None,[txt(n.find('given-names')),txt(n.find('surname'))])) if n is not None else txt(c.find('collab')))
 para('authors',text=', '.join(authors))
 author_affs={rid for c in tree.findall('./front/article-meta/contrib-group/contrib') if c.get('contrib-type')=='author' or c.getparent().get('content-type')=='author' for x in c.findall('xref') if x.get('ref-type')=='aff' for rid in x.get('rid','').split()}
 for a in tree.findall('./front/article-meta/aff'):
  if not author_affs or a.get('id') in author_affs:para('affiliation',text=txt(a))
 def emit(fid):
  if fid in placed or fid not in floats:return
  placed.add(fid);f=floats[fid];kind=tag(f);label=txt(f.find('label'));cap=f.find('caption')
  if kind=='fig':
   image=src/(fid+'.png');p=para('figure');im=Image.open(image);w,h=im.size;scale=min(15.5/w,16/h);width=Cm(w*scale);height=Cm(h*scale)
   p.add_run().add_picture(str(image),width=width,height=height);drawings[len(roles)-1]=[int(width),int(height)]
   caption=para('caption',text=label+'. ');inline(caption,cap);dest=m/'figures'/image.name;dest.parent.mkdir(exist_ok=True);shutil.copy2(image,dest)
  else:
   caption=para('table_caption',text=label+'. ');inline(caption,cap);table=f.find('.//table')
   if table is None:raise ValueError('Missing native table '+fid)
   trs=table.findall('./thead/tr')+table.findall('./tbody/tr')+table.findall('./tfoot/tr')+table.findall('./tr')
   occupied={};cells=[];ncol=0
   for ri,tr in enumerate(trs):
    ci=0
    for cell in tr:
     if tag(cell) not in ('td','th'):continue
     while (ri,ci) in occupied:ci+=1
     rs=int(cell.get('rowspan','1'));cs=int(cell.get('colspan','1'));cells.append((ri,ci,rs,cs,cell))
     for rr in range(ri,ri+rs):
      for cc in range(ci,ci+cs):occupied[rr,cc]=True
     ci+=cs;ncol=max(ncol,ci)
   tb=doc.add_table(rows=len(trs),cols=ncol);tb.style='Table Grid';tb.autofit=False
   for col in tb.columns:col.width=Cm(16/ncol)
   for ri,ci,rs,cs,cell in cells:
    dest=tb.cell(ri,ci)
    if rs>1 or cs>1:dest=dest.merge(tb.cell(ri+rs-1,ci+cs-1))
    p=dest.paragraphs[0];p.clear();inline(p,cell);dest.width=Cm(16*cs/ncol)
   tables.append({'id':fid,'rows':len(trs),'columns':ncol,'header_rows':len(table.findall('./thead/tr')) or 1,'cells':[{'row':a,'col':b,'rowspan':c,'colspan':d,'text':txt(e)} for a,b,c,d,e in cells]})
   foot=f.find('table-wrap-foot')
   if foot is not None:
    for x in foot:
     if tag(x) in ['fn','p']:para('table_note',node=x)
 def walk(parent,level=1):
  for x in parent:
   t=tag(x)
   if t=='sec':
    st=x.get('sec-type','');title=txt(x.find('title'))
    if st in ('ref-list','associated-data') or title.lower()=='associated data':continue
    walk(x,level+1)
   elif t=='title':para('h'+str(min(3,max(1,level-1))),node=x)
   elif t=='p':
    p=para('body',node=x)
    for ref in x.findall('.//xref'):
     if ref.get('ref-type') in ('fig','table'):
      for fid in ref.get('rid','').split():emit(fid)
    for flo in x.findall('.//fig')+x.findall('.//table-wrap'):emit(flo.get('id'))
    for formula in x.findall('.//disp-formula'):
     p=para('equation');mm=formula.find('.//{http://www.w3.org/1998/Math/MathML}math')
     if mm is not None:p._p.append(math(mm))
     p.add_run(' '+txt(formula.find('label')))
   elif t in ('fig','table-wrap'):emit(x.get('id'))
   elif t=='disp-formula':
    p=para('equation');mm=x.find('.//{http://www.w3.org/1998/Math/MathML}math')
    if mm is not None:p._p.append(math(mm))
    else:p.add_run(txt(x))
    p.add_run(' '+txt(x.find('label')))
   elif t=='def-list':
    for definition in x.findall('def-item'):para('body',text=txt(definition))
   elif t in ('list','list-item','disp-quote','boxed-text','statement','abstract','ack','supplementary-material'):walk(x,level)
   elif t=='caption':para('body',text=txt(x))
   elif t in ('media','label','object-id','graphic','ext-link','ref-list','fn-group'):pass
   elif isinstance(x.tag,str) and txt(x):raise ValueError('Unmapped block '+t+' '+txt(x)[:80])
 absnode=tree.find('./front/article-meta/abstract')
 if absnode is not None:
  if absnode.find('title') is None:para('h1',text='Abstract')
  walk(absnode,2)
 walk(tree.find('./body'))
 back=tree.find('./back')
 if back is not None:
  for ack in back.findall('ack'):walk(ack,2)
 for fid in floats:emit(fid)
 refs=tree.findall('./back/ref-list/ref')+tree.findall('./body//ref-list/ref')
 if refs:
  para('h1',text='References')
  for ref in refs:
   label=txt(ref.find('label'));content=next((x for x in ref if tag(x) in ('mixed-citation','element-citation','citation')),None)
   reference=para('reference',text=label+' ');inline(reference,content)
 fn=[]
 for x in tree.findall('./back/fn-group/fn'):fn.append(txt(x))
 if fn:
  para('h1',text='Article notes')
  for s in fn:para('body',text=s)
 inv={'schema':'editorial-structure-v1','article_title':meta['title'],'paragraphs':[],'tables':tables,'note':'Semantic inventory of the reconstructed manuscript; does not contain reference output bytes. Native table cell inventory preserves mergers and values. Original source is JATS main article, excluding peer reviews and duplicate associated-data sections.'}
 for i,(p,role) in enumerate(zip(doc.paragraphs,roles)):
  item={'index':i,'role':role,'text':''.join(p._p.xpath('.//w:t/text()'))}
  if i in drawings:item['drawing_sizes']=[drawings[i]]
  inv['paragraphs'].append(item)
 (m/'structure.json').write_text(json.dumps(inv,ensure_ascii=False,indent=2))
 doc.save(root/'reconstructed.docx')
 return root/'reconstructed.docx',inv

def reconstruct(material,output):
 import tempfile
 global R,B
 material=Path(material)
 with tempfile.TemporaryDirectory() as temp:
  R=Path(temp);B=R/'delivery';src=R/'source-archive/source';src.mkdir(parents=True)
  shutil.copy2(material/'author_content.xml',src/'article.xml')
  meta=json.loads((material/'publication.json').read_text());(src/'metadata.json').write_text(json.dumps(meta))
  if (material/'figures').exists():
   for p in (material/'figures').iterdir():shutil.copy2(p,src/p.name)
  path,inv=make(('source','source','source',meta['doi']),0)
  from base_layout import repair
  invpath=Path(temp)/'inventory.json';invpath.write_text(json.dumps(inv));repair(path,invpath,output)
