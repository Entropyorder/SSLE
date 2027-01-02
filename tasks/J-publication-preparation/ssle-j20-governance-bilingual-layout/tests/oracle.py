"""Independent source-derived checks. Does not import candidate code."""
from pathlib import Path
from collections import Counter
import json, math, itertools, re, hashlib, zipfile, os, tempfile
import unicodedata
from lxml import etree as ET
from docx import Document
from docx.oxml.ns import qn
from PIL import ImageFont
import fitz
from verifier_runtime import CandidateFailure, candidate_json, run_candidate

PUBLIC=Path('/tests/inputs')
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main','m':'http://schemas.openxmlformats.org/officeDocument/2006/math','a':'http://schemas.openxmlformats.org/drawingml/2006/main','wp':'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'}
def load(name):return json.loads((PUBLIC/name).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def normalize(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s)).replace('\u00ad','')
def text(e):return ''.join(t.text or '' for t in e.iter(qn('w:t')))
def native(path):
 try:
  with zipfile.ZipFile(path) as z:
   root=ET.fromstring(z.read('word/document.xml'))
   media=Counter(hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if n.startswith('word/media/'))
  return Document(path),root,media
 except (OSError,ValueError,KeyError,zipfile.BadZipFile,ET.XMLSyntaxError) as e:raise CandidateFailure('Invalid DOCX '+str(path)+': '+str(e)) from e

def grid_signature(table):
 rows=[]
 for tr in table._tbl.findall(qn('w:tr')):
  cells=[]
  for tc in tr.findall(qn('w:tc')):
   pr=tc.find(qn('w:tcPr')); span=pr.find(qn('w:gridSpan'));vm=pr.find(qn('w:vMerge'))
   cells.append((text(tc),span.get(qn('w:val')) if span is not None else '1',vm.get(qn('w:val'),'continue') if vm is not None else None))
  rows.append(cells)
 return rows

def math_signature(root):
 return [(''.join(x.xpath('.//m:t/text()',namespaces=NS)),tuple(ET.QName(y).localname for y in x.iter() if ET.QName(y).namespace==NS['m'] and ET.QName(y).localname not in ('rPr','ctrlPr'))) for x in root.xpath('//m:oMath',namespaces=NS)]
def scripts(root):
 return [(text(x),x.find('w:rPr/w:vertAlign',NS).get(qn('w:val'))) for x in root.xpath('//w:r[w:rPr/w:vertAlign]',namespaces=NS)]

def section_for(doc,element):
 body=list(doc._element.body);i=body.index(element)
 for node in body[i:]:
  if node.tag==qn('w:sectPr'):return node
  s=node.find('w:pPr/w:sectPr',NS)
  if s is not None:return s
 raise RuntimeError('Native parser found no terminal sectPr')
def is_landscape(sec):
 s=sec.find(qn('w:pgSz'));return int(s.get(qn('w:w')))>int(s.get(qn('w:h')))
def effective_font(run,p):
 if run.font.size is not None:return run.font.size.pt
 style=p.style
 while style is not None:
  if style.font.size is not None:return style.font.size.pt
  style=style.base_style
 return None

def actual_tables(doc):
 result=[]
 for t in doc.tables:
  widths=[c.width/36000 for c in t.columns]
  sizes=[effective_font(r,p) for row in t.rows for c in row.cells for p in c.paragraphs for r in p.runs if r.text]
  result.append({'landscape':is_landscape(section_for(doc,t._tbl)),'widths':widths,'sizes':sizes,'font':sizes[0] if sizes else None})
 return result

def feasible(choices,pol):
 if len(choices)!=6 or any(type(c['landscape']) is not bool or c['font'] not in (9,10) or not c['sizes'] or any(abs(x-c['font'])>.2 for x in c['sizes']) for c in choices):return False
 flags=[c['landscape'] for c in choices]
 if sum(flags)>pol['max_landscape_tables']:return False
 if any(len(list(g))>pol['max_consecutive_landscape'] for k,g in itertools.groupby(flags) if k):return False
 return all((choices[a]['landscape'],choices[a]['font'])==(choices[b]['landscape'],choices[b]['font']) for a,b in pol['linked_table_pairs'])

def cell_cost(grid,widths,size,penalty):
 font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf',int(size*4))
 lines=0; overflow=0.;height=0.
 for row in grid:
  heights=[]
  for j,s in enumerate(row):
   room=widths[j]*72/25.4-6
   if room<=0:return float('inf')
   n=max(1,math.ceil((font.getlength(s)/4)/room));lines+=n;heights.append(n*size*1.15+3)
   overflow+=sum(max(0,font.getlength(word)/4-room) for word in s.split())
  height+=max(heights,default=0)
 return 20*overflow+lines+.02*height+(penalty if size==9 else 0)

def alternatives(source,pol):
 options=[]
 for t in source.tables:
  grid=[[c.text for c in row.cells] for row in t.rows]; n=len(t.columns); opts=[]
  for land,size,strategy in itertools.product([False,True],[9,10],pol['width_strategies']):
   total=pol['landscape_table_width_mm'] if land else pol['portrait_table_width_mm']
   weights=[1.]*n if strategy=='equal' else [math.sqrt(max(1,max(len(row[j]) for row in grid))) for j in range(n)]
   if strategy=='first_column_emphasis':weights[0]*=1.8
   widths=[total*w/sum(weights) for w in weights]
   opts.append({'landscape':land,'font':size,'strategy':strategy,'widths':widths,'cost':cell_cost(grid,widths,size,pol['nine_point_penalty'])})
  options.append(opts)
 return options

def best_cost(options,pol):
 # Independent exhaustive search over orientation/font groups; widths minimize locally
 # once the globally coupled orientation/font decisions have been selected.
 local=[{(land,size):min(x['cost'] for x in opts if (x['landscape'],x['font'])==(land,size)) for land,size in itertools.product([False,True],[9,10])} for opts in options]
 best=float('inf')
 for states in itertools.product(list(local[0]),repeat=len(options)):
  cs=[{'landscape':s[0],'font':s[1],'sizes':[s[1]]} for s in states]
  if not feasible(cs,pol):continue
  flags=[False]+[s[0] for s in states]+[False]
  cost=sum(local[i][s] for i,s in enumerate(states))+pol['turn_cost']*sum(a!=b for a,b in zip(flags,flags[1:]))
  best=min(best,cost)
 return best

def pdf_data(path):
 try:
  with fitz.open(path) as pdf:
   if not len(pdf):raise ValueError('no pages')
   result=[]
   for i,p in enumerate(pdf):
    spans=[s for b in p.get_text('dict')['blocks'] for l in b.get('lines',[]) for s in l['spans']]
    raw=p.get_text('rawdict');missing=[];chinese=[]
    for b in raw['blocks']:
     for line in b.get('lines',[]):
      for span in line['spans']:
       for char in span['chars']:
        if char['c'] in ('\ufffd','\u25a1','\u25a0','\x00'):missing.append(char)
        if '\u3400'<=char['c']<='\u9fff':chinese.append((char['c'],span['font'],span['size'],char['bbox']))
    bad=[s for s in spans if s['text'].strip() and (s['bbox'][0]<-.5 or s['bbox'][1]<-.5 or s['bbox'][2]>p.rect.width+.5 or s['bbox'][3]>p.rect.height+.5)]
    # Rasterization is also performed, not merely text extraction.
    pix=p.get_pixmap(matrix=fitz.Matrix(.5,.5)); dark=sum(v<240 for v in pix.samples)
    images=[list(r) for img in p.get_images() for r in p.get_image_rects(img[0])]
    drawings=[list(d['rect']) for d in p.get_drawings() if d['rect'].width>0]
    result.append({'text':p.get_text(),'spans':spans,'chinese':chinese,'missing':missing,'bad':bad,'width':p.rect.width,'height':p.rect.height,'raster_dark_channels':dark,'images':images,'drawings':drawings})
   return result
 except (OSError,ValueError,RuntimeError) as e:raise CandidateFailure('Invalid PDF '+str(path)+': '+str(e)) from e

def render(path,destination):
 destination.mkdir(parents=True,exist_ok=True);os.chmod(destination,0o777)
 with tempfile.TemporaryDirectory(prefix='verify-writer-profile-') as p:
  os.chmod(p,0o777)
  argv=['libreoffice','-env:UserInstallation='+Path(p).as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(destination),str(path)]
  completed=run_candidate(argv,timeout=80,cwd='/tmp',env={**os.environ,'HOME':p,'TMPDIR':'/tmp','FONTCONFIG_FILE':'/opt/sc-fonts/fonts.conf'})
  produced=destination/(Path(path).stem+'.pdf')
  if not produced.is_file():raise CandidateFailure('Writer did not render '+str(argv)+' stdout='+completed.stdout[-1500:]+' stderr='+completed.stderr[-1500:])
  return pdf_data(produced),{'command':argv,'returncode':completed.returncode,'stdout':completed.stdout[-1500:],'stderr':completed.stderr[-1500:]}
