"""Independent public-contract assessment; no solution imports or golden outputs."""
import os, re, json, zipfile, hashlib, subprocess, tempfile, shutil, traceback, collections
from pathlib import Path
from lxml import etree as E
import fitz
from verifier_runtime import CandidateFailure, run_candidate, candidate_json

W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
import io
from PIL import Image
M='http://schemas.openxmlformats.org/officeDocument/2006/math'
NS={'w':W,'m':M}
WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
VERSIONS=[('baseline',''),('incremental','incremental'),('reordered','reordered')]

def q(s):return '{'+W+'}'+s
def tx(x):return ''.join(x.xpath('.//w:t/text()',namespaces=NS))
def norm(s):return re.sub(r'\s+',' ',s).strip()
def compact(s):return re.sub(r'\s+','',s)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def xml(z,name):return E.fromstring(z.read(name),E.XMLParser(resolve_entities=False,no_network=True))

def image_identity(data):
 try:
  image=Image.open(io.BytesIO(data)).convert('RGBA')
  return (image.size,hashlib.sha256(image.tobytes()).hexdigest())
 except (OSError,ValueError):
  return ('opaque',hashlib.sha256(data).hexdigest())

def load(path):
 try:
  with zipfile.ZipFile(path) as z:
   root=xml(z,'word/document.xml');styles=xml(z,'word/styles.xml')
   notes=xml(z,'word/footnotes.xml') if 'word/footnotes.xml' in z.namelist() else E.Element(q('footnotes'))
   rels=xml(z,'word/_rels/document.xml.rels')
   media=collections.Counter(image_identity(z.read(n)) for n in z.namelist() if n.startswith('word/media/') and not n.endswith('/'))
  return {'path':str(path),'root':root,'body':root.find(q('body')),'styles':styles,'notes':notes,'rels':rels,'media':media}
 except (OSError,zipfile.BadZipFile,E.XMLSyntaxError,KeyError,ValueError) as e:raise CandidateFailure(str(path)+': '+str(e)) from e

def fields(root):
 """Read simple and complex native fields, including nested field results."""
 result=[];stack=[]
 for n in root.iter():
  if n.tag==q('fldSimple'):result.append({'code':n.get(q('instr'),''),'value':tx(n),'node':n})
  elif n.tag==q('fldChar'):
   kind=n.get(q('fldCharType'))
   if kind=='begin':stack.append({'code':'','value':'','node':n,'result':False})
   elif kind=='separate' and stack:stack[-1]['result']=True
   elif kind=='end' and stack:result.append(stack.pop())
  elif n.tag==q('instrText') and stack:stack[-1]['code']+=n.text or ''
  elif n.tag==q('t') and stack:
   for f in stack:
    if f['result']:f['value']+=n.text or ''
 for f in result:
  parts=f['code'].strip().split();f['kind']=parts[0].upper() if parts else '';f['target']=parts[1] if len(parts)>1 else '';f['value']=norm(f['value'])
 return result

def para(node):
 while node is not None and node.tag!=q('p'):node=node.getparent()
 return node

def bookmarks(root):
 nodes=list(root.iter());positions={n:i for i,n in enumerate(nodes)};starts=collections.defaultdict(list);ends=collections.defaultdict(list);names=collections.defaultdict(list)
 for n in nodes:
  if n.tag==q('bookmarkStart'):starts[n.get(q('id'))].append(n);names[n.get(q('name'))].append(n)
  elif n.tag==q('bookmarkEnd'):ends[n.get(q('id'))].append(n)
 ranges={};valid=True
 for name,ss in names.items():
  if len(ss)!=1:valid=False;continue
  s=ss[0];ee=ends.get(s.get(q('id')),[])
  if len(starts[s.get(q('id'))])!=1 or len(ee)!=1 or positions[ee[0]]<=positions[s]:valid=False;continue
  ranges[name]=nodes[positions[s]+1:positions[ee[0]]]
 return ranges,valid

def grid(table):
 return tuple(tuple((norm(tx(c)),c.xpath('./w:tcPr/w:gridSpan/@w:val',namespaces=NS)[0] if c.xpath('./w:tcPr/w:gridSpan/@w:val',namespaces=NS) else '1',c.xpath('./w:tcPr/w:vMerge/@w:val',namespaces=NS)[0] if c.xpath('./w:tcPr/w:vMerge/@w:val',namespaces=NS) else ('continue' if c.find('w:tcPr/w:vMerge',NS) is not None else '')) for c in r.findall(q('tc'))) for r in table.findall(q('tr')))

def table_blocks(doc):
 ans=[];body=list(doc['body'])
 for i,t in enumerate(body):
  if t.tag!=q('tbl'):continue
  # Find nearest preceding caption, not implementation-dependent style names.
  cap=body[i-1] if i else None
  if cap is None or cap.tag!=q('p'):cap=None
  notes=[]
  for n in body[i+1:]:
   if n.tag!=q('p'):break
   style=n.find('w:pPr/w:pStyle',NS)
   if style is None or 'tablenote' not in style.get(q('val'),'').lower():break
   notes.append(norm(tx(n)))
  ans.append({'table':t,'grid':grid(t),'caption':cap,'text':norm(tx(cap)) if cap is not None else '', 'notes':notes})
 return ans

def expected_number(variant,old):
 if variant=='baseline':return old
 if variant=='incremental':return old+1
 return 2 if old==8 else old+2

def canonical_paragraphs(doc,variant,plan):
 inv={expected_number(variant,i):i for i in range(1,9)}
 skip={n['endnote_text'] for n in plan['notes']}|{'Editorial endnotes'}
 result=[]
 for p in doc['body'].findall(q('p')):
  s=norm(tx(p))
  if not s or s in skip or s.startswith('Editorial navigation: see note ') or s.startswith('Editorial release note:') or 'Editorial distribution checklist' in s:continue
  for n in plan['notes']:s=s.replace(n['manual_marker'],'')
  for r in plan['crossrefs']:s=s.replace(r['marker'],r['label'])
  if variant!='source':s=re.sub(r'\bTable\s+([1-9])\b',lambda m:'Table '+str(inv.get(int(m[1]),int(m[1]))),s)
  result.append(norm(s))
 return collections.Counter(result)

def semantic_signature(folder):
 sig={}
 for v,sub in VERSIONS:
  doc=load(folder/sub/'linked.docx');sig[v]={'paragraphs':collections.Counter(norm(tx(p)) for p in doc['body'].findall(q('p'))),'tables':[b['grid'] for b in table_blocks(doc)],'fields':[(f['kind'],f['target'],f['value']) for f in fields(doc['root'])],'notes':[norm(tx(n)) for n in doc['notes'] if n.get(q('type')) is None],'media':doc['media']}
 return sig

def writable_tree(root):
 for p in [root,*root.rglob('*')]:
  if p.is_symlink():raise CandidateFailure('symlink in candidate source '+str(p))
  p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
  os.chown(p,65534,65534)

def native(doc_path,scratch):
 # Demoted Writer worker has only public candidate input and its own output dir.
 helper=scratch/'native_check.py';shutil.copyfile('/tests/native_check.py',helper);helper.chmod(0o644)
 public_copy=scratch/'candidate.docx';shutil.copyfile(doc_path,public_copy);public_copy.chmod(0o644);os.chown(public_copy,65534,65534);os.chown(scratch,65534,65534)
 out=scratch/'render.pdf'
 proc=run_candidate(['/usr/bin/python3',str(helper),str(public_copy),str(out)],timeout=80,cwd=str(scratch),env={**os.environ,'HOME':str(scratch),'TMPDIR':str(scratch)})
 try:info=json.loads(proc.stdout)
 except ValueError as e:raise RuntimeError('Native inspection worker produced malformed JSON: '+proc.stdout[-1000:]) from e
 return info,out

def _evaluate_original(output_dir):
 checks=[];errors=[];samples=collections.defaultdict(list)
 def add(n,ok,where,detail=''):
  samples[n].append((bool(ok),str(where)+': '+str(detail)))
 def score():
  out=[]
  for n,weight in enumerate(WEIGHTS,1):
   ss=samples[n] or [(False,'No candidate evidence')];num=sum(ok for ok,_ in ss);den=len(ss);points=weight*num/den
   if n in (7,12,19):points=weight if num==den else 0
   ident='A08-1-C'+str(n).zfill(2)
   out.append({'id':ident,'rubric_id':ident,'max_points':weight,'points':points,'category':'boundary' if n in (4,5,6,11,19) else ('invalid' if n==9 else 'normal'),'outcome':'passed' if points==weight else 'failed','message':str(num)+'/'+str(den)+' evidence obligations satisfied','evidence':['Aggregation: '+('global all-or-nothing' if n in (7,12,19) else 'proportional independent objects')+'; numerator='+str(num)+' denominator='+str(den)]+[s for _,s in ss]})
  return {'checks':out,'errors':errors}
 try:
  inputs=Path('/tests/inputs');plan=json.loads((inputs/'work_order.json').read_text());source=load(inputs/'manual_notes.docx');original=table_blocks(source)
  if len(original)!=8:raise RuntimeError('Public fixture must contain exactly eight original scientific tables')
  for i,n in enumerate(plan['notes'],1):
   hosts=[p for p in source['body'].findall(q('p')) if tx(p).startswith(n['anchor_prefix'])]
   if len(hosts)!=1 or n['manual_marker'] not in tx(hosts[0]):raise RuntimeError('Public note fixture does not reach specified host '+str(i))
  if [re.match(r'^Table\s+(\d+)\.',b['text']).group(1) for b in original]!=list(map(str,range(1,9))):raise RuntimeError('Public table identity fixture invalid')
  root=Path('/app/out');docs={};pdfs={};infos={};blocks={};refok={}
  with tempfile.TemporaryDirectory(prefix='assessment-') as tmp:
   scratch=Path(tmp);scratch.chmod(0o755)
   for v,sub in VERSIONS:
    path=root/sub/'linked.docx';pdfpath=root/sub/'linked.pdf'
    try:doc=load(path);docs[v]=doc
    except CandidateFailure as exc:
     for n in (1,2,3,7,9,10,11,12,16):add(n,False,path,str(exc))
     if v=='incremental':add(4,False,path,'missing insertion native artifact')
     if v=='reordered':
      for n in (5,6,15):add(n,False,path,'missing reordered native artifact')
     if v=='baseline':add(8,False,path,'missing baseline native footnotes')
     continue
    refs=doc['root'].xpath('//w:footnoteReference',namespaces=NS);note_lookup={n.get(q('id')):n for n in doc['notes'] if n.get(q('type')) is None};rr,paired=bookmarks(doc['root']);ff=fields(doc['root']);bs=table_blocks(doc);blocks[v]=bs
    # Native relationships and exact source host identities, independent of old IDs.
    rel=any(n.get('Type','').endswith('/footnotes') for n in doc['rels'])
    add(1,len(refs)==5 and len(note_lookup)==5 and rel,path,'native reference/body counts '+str((len(refs),len(note_lookup))) )
    for note in plan['notes']:
     hosts=[p for p in doc['body'].findall(q('p')) if tx(p).startswith(note['anchor_prefix'])]
     local=hosts[0].xpath('.//w:footnoteReference',namespaces=NS) if len(hosts)==1 else []
     add(1,len(local)==1 and local[0].get(q('id')) in note_lookup,path,'source note '+note['id']+' correct host/relationship')
     if v=='baseline':add(8,len(local)==1 and local[0].get(q('id')) in note_lookup and norm(tx(note_lookup[local[0].get(q('id'))]))==norm(note['text']),path,'note '+note['id']+' exact original body')
    # Match tables by all cell strings and merge structure, not report claims.
    match={};used=set()
    for i,orig in enumerate(original,1):
     hits=[b for b in bs if b['grid']==orig['grid']]
     if len(hits)==1:match[i]=hits[0];used.add(id(hits[0]))
    for i in range(1,9):
     b=match.get(i);seq=fields(b['caption']) if b and b['caption'] is not None else []
     targetseq=[f for f in seq if f['kind']=='SEQ' and f['target']=='Table'];expected=expected_number(v,i)
     add(2,len(targetseq)==1 and targetseq[0]['value']==str(expected),path,'original table '+str(i)+' expected SEQ '+str(expected))
     if v in ('incremental','reordered'):
      criterion=4 if v=='incremental' else 5
      physical=[next((j for j,x in match.items() if x is b2),0) for b2 in bs]
      expected_order=[0,*range(1,9)] if v=='incremental' else [0,8,*range(1,8)]
      add(criterion,b is not None and physical==expected_order and len(targetseq)==1 and targetseq[0]['value']==str(expected),path,'physical order '+str(physical)+' original '+str(i))
     if v=='reordered':
      add(6,b is not None and b['notes']==original[i-1]['notes'] and re.sub(r'^Table\s+\d+','Table #',b['text'])==re.sub(r'^Table\s+\d+','Table #',original[i-1]['text']),path,'table '+str(i)+' grid/merges/caption/notes preserved')
    ref_flags=[]
    for f in ff:
     if f['kind']!='REF':continue
     enclosed=rr.get(f['target'],[]);cap=next((b for b in bs if b['caption'] is not None and any(n in set(b['caption'].iter()) for n in enclosed)),None)
     old=next((i for i,b in match.items() if b is cap),None)
     valid=old is not None and any(g['kind']=='SEQ' for g in fields(cap['caption']))
     add(3,valid,path,'REF '+f['target']+' binds scientific caption '+str(old))
     current=valid and f['value'] in (str(expected_number(v,old)),'Table '+str(expected_number(v,old)))
     ref_flags.append(current)
     if v=='incremental':add(4,current,path,'REF '+f['target']+' current value='+f['value'])
     if v=='reordered':add(5,current,path,'REF '+f['target']+' current value='+f['value'])
    if not ref_flags:add(3,False,path,'no live table REF fields')
    # Require at least the six public authored pointers at their original paragraphs.
    for cross in plan['crossrefs']:
     old=int(cross['label'].split()[-1]);src=next(p for p in source['body'].findall(q('p')) if cross['marker'] in tx(p));prefix=tx(src).split(cross['marker'])[0]
     hosts=[p for p in doc['body'].findall(q('p')) if tx(p).startswith(prefix)]
     fs=fields(hosts[0]) if len(hosts)==1 else []
     valid=any(f['kind']=='REF' and f['value'] in (str(expected_number(v,old)),'Table '+str(expected_number(v,old))) and any(n in set(match[old]['caption'].iter()) for n in rr.get(f['target'],[])) for f in fs) if old in match else False
     add(3,valid,path,'authored pointer '+cross['marker']+' stable original object '+str(old))
    noterefs=[f for f in ff if f['kind']=='NOTEREF'];global_notes=paired and len(noterefs)==5
    for ordinal,ref in enumerate(refs,1):
     hosts=para(ref);ranges=[name for name,nodes in rr.items() if ref in nodes]
     targeted=[f for f in noterefs if f['target'] in ranges]
     unique=len(ranges)==1 and len(targeted)==1 and all(sum(n.tag==q('footnoteReference') for n in rr.get(name,[]))==1 for name in ranges)
     global_notes=global_notes and unique
     f=targeted[0] if len(targeted)==1 else None
     add(3,unique,path,'footnote marker ordinal '+str(ordinal)+' true NOTEREF target')
     add(11,f is not None and '\\h' in f['code'] and f['value']==str(ordinal),path,'NOTEREF current ordinal '+str(ordinal)+' cache '+str(f['value'] if f else None))
     nav=hosts.getnext();nav_ok=nav is not None and nav.tag==q('p') and norm(tx(nav))=='Editorial navigation: see note '+str(ordinal) and f is not None and para(f['node']) is nav
     sourcehost=next((p for p in source['body'].findall(q('p')) if tx(p).startswith(plan['notes'][ordinal-1]['anchor_prefix'])),None)
     originalmath=[''.join(x.itertext()) for x in sourcehost.xpath('.//m:t',namespaces=NS)] if sourcehost is not None else []
     currentmath=[''.join(x.itertext()) for x in hosts.xpath('.//m:t',namespaces=NS)]
     # Inline semantic run properties must survive; layout-only font overrides may change.
     semantic=lambda p:collections.Counter((E.QName(n).localname,n.get(q('val'),'true')) for n in p.xpath('.//w:rPr/*',namespaces=NS) if E.QName(n).localname in ('b','i','u','strike'))
     sourceprops=semantic(sourcehost) if sourcehost is not None else collections.Counter()
     add(7,nav_ok and originalmath==currentmath and not (sourceprops-semantic(hosts)),path,'host '+str(ordinal)+' immediate live navigation, math and semantic run properties')
    add(12,global_notes,path,'global unique marker bookmark/NOTEREF bijection; paired='+str(paired))
    if len(noterefs)!=5:add(11,False,path,'expected five NOTEREF fields, found '+str(len(noterefs)))
    bodytext=tx(doc['root']);oldgone=not re.search(r'\[(?:NOTE|CROSSREF)-',bodytext) and not any(n['endnote_text'] in bodytext for n in plan['notes']) and 'Editorial endnotes' not in bodytext
    add(9,oldgone,path,'obsolete markers and duplicate endnotes absent')
    # Compare scientific prose as a multiset since table block movement is authorized.
    sourceprose=canonical_paragraphs(source,'source',plan);candidateprose=canonical_paragraphs(doc,v,plan)
    add(10,sourceprose==candidateprose,path,'paragraph differences missing='+str(list((sourceprose-candidateprose).items())[:3])+' added='+str(list((candidateprose-sourceprose).items())[:3]))
    add(10,len(match)==8 and doc['media']==source['media'],path,'all original grids/merges and decoded media identities preserved; grids='+str(len(match))+' media missing='+str(source['media']-doc['media'])+' media added='+str(doc['media']-source['media']))
    smath=collections.Counter(compact(''.join(n.xpath('.//m:t/text()',namespaces=NS))) for n in source['root'].xpath('//m:oMath',namespaces=NS));dmath=collections.Counter(compact(''.join(n.xpath('.//m:t/text()',namespaces=NS))) for n in doc['root'].xpath('//m:oMath',namespaces=NS));add(10,smath==dmath,path,'math expression token content preserved; missing='+str(list((smath-dmath).elements())[:3])+' added='+str(list((dmath-smath).elements())[:3]))
    if smath!=dmath:
     checks.append({'id':'diagnostic-math-'+v,'category':'normal','outcome':'failed','message':'Native roundtrip expression mismatch','evidence':['source math XML='+str([E.tostring(n,encoding="unicode") for n in source['root'].xpath('//m:oMath',namespaces=NS)])[-18000:],'native math XML='+str([E.tostring(n,encoding="unicode") for n in doc['root'].xpath('//m:oMath',namespaces=NS)])[-18000:]]})
    # Native Writer actually reopens each candidate file. Malformed native docs fail candidate checks.
    local=scratch/v;local.mkdir();local.chmod(0o777)
    try:
     info,render=native(path,local);infos[v]=info
     add(1,len(info['notes'])==5,path,'Writer API sees '+str(len(info['notes']))+' notes')
     add(7,len(info['bookmarks'])>=13 and any('GetReference' in ' '.join(f['services']) for f in info['fields']),path,'Writer API live reference fields/bookmark targets')
     rendered=fitz.open(render)
    except CandidateFailure as e:
     if any(token in str(e) for token in ('native server failed','native connection timed out','Candidate could not start','Candidate timed out')):raise RuntimeError('Independent native infrastructure failed: '+str(e)) from e
     add(7,False,path,'Writer reopen failed: '+str(e));rendered=None
    try:pdf=fitz.open(pdfpath);pdfs[v]=pdf
    except (OSError,RuntimeError,ValueError) as e:
     for n in (13,14,16):add(n,False,pdfpath,'missing/malformed PDF '+str(e))
     if v=='reordered':add(15,False,pdfpath,'no readable reordered PDF')
     continue
    pagetext=[p.get_text() for p in pdf];flat=compact(''.join(pagetext))
    add(13,bool(flat) and rendered is not None and [compact(p.get_text()) for p in rendered]==[compact(s) for s in pagetext],pdfpath,'independent Writer render agrees page-by-page searchable content; pages='+str(len(pdf)))
    for old,b in match.items():
     add(13,compact(b['text']) in flat,pdfpath,'rendered original caption '+str(old)+' current label '+str(expected_number(v,old)))
    # PDF field displays at authored pointer locations.
    for cross in plan['crossrefs']:
     old=int(cross['label'].split()[-1]);add(13,compact('Editorial layout pointer: Table '+str(expected_number(v,old))+'.') in flat,pdfpath,'pointer to original '+str(old))
    for ordinal,n in enumerate(plan['notes'],1):
     # Full note text must occur on the page containing its native marker/nav; use trailing
     # source host words to locate the end of the (possibly split) paragraph.
     host=next(p for p in source['body'].findall(q('p')) if tx(p).startswith(n['anchor_prefix']))
     tail=compact(tx(host).replace(n['manual_marker'],''))[-90:]
     candidates=[j for j,s in enumerate(pagetext) if compact(n['text']) in compact(s)]
     ok=len(candidates)==1 and tail in compact(pagetext[candidates[0]])
     detail='note '+str(ordinal)+' pages='+str([j+1 for j in candidates])
     if ok:
      page=pdf[candidates[0]];spans=[sp for b in page.get_text('dict')['blocks'] if 'lines' in b for ln in b['lines'] for sp in ln['spans']]
      starts=[sp for sp in spans if 'Editorial note '+str(ordinal)+':' in sp['text']]
      ok=bool(starts) and all(sp['bbox'][1]>25 and sp['bbox'][3]<page.rect.height-28 for sp in starts)
      if starts:detail+=' start bbox='+str(starts[0]['bbox'])
     add(14,ok,pdfpath,detail+' complete note on host-end page, within page body')
    # Actual page dimensions, text extents and source layout properties.
    for j,page in enumerate(pdf):
     add(16,abs(page.rect.width-595.276)<3 and abs(page.rect.height-841.89)<3,pdfpath,'page '+str(j+1)+' A4 '+str(tuple(page.rect)))
    for sec in doc['root'].xpath('//w:sectPr',namespaces=NS):
     margins=sec.find(q('pgMar'));size=sec.find(q('pgSz'));line=sec.find(q('lnNumType'))
     add(16,margins is not None and all(abs(int(margins.get(q(side),'0'))-1417)<=57 for side in ('top','bottom','left','right')) and size is not None and abs(int(size.get(q('w'),'0'))-11906)<60 and abs(int(size.get(q('h'),'0'))-16838)<60 and line is not None,path,'section A4, 25mm margins and native line numbering')
    styles={s.get(q('styleId')):s for s in doc['styles'].findall(q('style'))};normal=styles.get('Normal');default=doc['styles'].find('w:docDefaults/w:rPrDefault/w:rPr',NS)
    def val(style,tag,attr):
     n=style.find('w:rPr/w:'+tag,NS) if style is not None else None
     if n is None and default is not None:n=default.find(q(tag))
     return n.get(q(attr)) if n is not None else None
    spacing=normal.find('w:pPr/w:spacing',NS) if normal is not None else None
    add(16,val(normal,'rFonts','ascii')=='DejaVu Serif' and val(normal,'sz','val') is not None and abs(float(val(normal,'sz','val'))/2-11)<=.2 and spacing is not None and spacing.get(q('line'))=='480',path,'effective Normal DejaVu Serif 11pt double spacing')
    if v=='reordered':
     for old,b in match.items():
      header=b['table'].find('w:tr/w:trPr/w:tblHeader',NS)
      sizes=b['table'].xpath('.//w:rPr/w:sz/@w:val',namespaces=NS)
      add(15,header is not None and all(float(s)>=18 for s in sizes) and b['grid']==original[old-1]['grid'],path,'table '+str(old)+' native repeated header, >=9pt, exact values')
      # Long table repeated headers and complete note text in searchable rendered PDF.
      words=[norm(tx(c)) for c in b['table'].findall('w:tr/w:tc',NS) if norm(tx(c))]
      notes_ok=all(compact(s) in flat for s in b['notes'])
      add(15,notes_ok and all(compact(s) in flat for s in words),pdfpath,'table '+str(old)+' header and following notes searchable')
    refok[v]=all(ref_flags) and bool(ref_flags)
   # Reports: no hidden schema, verify identity relationships and factual manifests.
   reports={}
   for name in ('link_map','resolution_audit','execution_report','decisions','editorial_engineering'):
    try:reports[name]=candidate_json(root/(name+'.json'))
    except CandidateFailure as exc:add(17 if name in ('link_map','resolution_audit') else 20,False,root/(name+'.json'),exc)
   for name in ('link_map','resolution_audit'):
    if name not in reports:continue
    serialized=json.dumps(reports[name],ensure_ascii=False)
    # Accept both version-first maps and object-first records, arrays, or
    # narrative evidence. Only public variant names and observed native targets
    # are used, never private JSON property names.
    def sections(x,trail=()):
     if isinstance(x,(dict,list)):
      yield norm(' '.join(trail)+' '+json.dumps(x,ensure_ascii=False))
      children=x.items() if isinstance(x,dict) else enumerate(x)
      for key,value in children:yield from sections(value,trail+(str(key),))
    chunks=list(sections(reports[name]))
    for v,_ in VERSIONS:
     for old in range(1,9):
      targets=[]
      if v in docs:
       ranges,_=bookmarks(docs[v]['root'])
       block=next((b for b in blocks[v] if b['grid']==original[old-1]['grid']),None)
       if block is not None:
        targets=[target for target,nodes in ranges.items() if any(para(n) is block['caption'] for n in nodes)]
      others=[target for target in targets if target]
      foreign=[]
      if v in docs:
       foreign=[target for target,nodes in ranges.items() if target not in targets and any(para(n) is b['caption'] for b in blocks[v] if b is not block for n in nodes)]
      ok=any(v in s.lower() and re.search(r'(?<!\d)'+str(old)+r'(?!\d)',s) and re.search(r'(?<!\d)'+str(expected_number(v,old))+r'(?!\d)',s) and any(t in s for t in others) and not any(t in s for t in foreign) for s in chunks)
      add(17,ok,root/(name+'.json'),v+' original table '+str(old)+' -> '+str(expected_number(v,old))+' with observed native target '+str(targets))
   add(18,bool(docs) and bool(pdfs),root,'acceptance uses public geometry/semantic rules, no reference hash/page-count/internal-module-name constraint')
   if 'execution_report' in reports:
    rep=reports['execution_report'];s=json.dumps(rep,ensure_ascii=False);actual_inputs=sha(inputs/'manual_notes.docx')
    add(20,'manual_notes.docx' in s or actual_inputs in s,root/'execution_report.json','actual source manuscript identified by public filename or digest')
    for v,sub in VERSIONS:
     dp=root/sub/'linked.docx';pp=root/sub/'linked.pdf'
     if dp.is_file() and pp.is_file():
      manifests=(str(dp.relative_to(root)) in s or sha(dp) in s) and (str(pp.relative_to(root)) in s or sha(pp) in s)
      # Logs may be inline or named arbitrarily, at root or under a variant.
      # A JSON native log is evidence just as a text process log is.
      lognames=[str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.suffix not in ('.docx','.pdf') and p.stat().st_size>0 and str(p.relative_to(root)) in s and p.name not in {n+'.json' for n in reports}]
      inline=any(token in s.lower() for token in ('stdout','stderr','command','opened-refreshed','exit_code'))
      add(20,manifests and (bool(lognames) or inline),root/'execution_report.json',v+' current input/output manifest and located or inline execution logs '+str(lognames))
     else:add(20,False,root/'execution_report.json',v+' outputs absent')
   for name in ('decisions','editorial_engineering'):
    if name in reports:add(20,isinstance(reports[name],(dict,list)) and bool(reports[name]),root/(name+'.json'),'parseable nonempty process evidence')
   # Missing/malformed negative control: parser must reject rather than silently score.
   bad=scratch/'invalid.docx';bad.write_bytes(b'not a document')
   try:load(bad);raise RuntimeError('Malformed native negative fixture unexpectedly parsed')
   except CandidateFailure:pass
   checks.append({'id':'diagnostic-invalid-native','category':'invalid','outcome':'passed','message':'Malformed native artifact rejected by the same candidate parser; empty outputs earn explicit failed criteria.'})
   # Reexecute the public no-argument entry, normal and sequence-end/idempotence boundary.
   entry=Path('/app/submission/run.sh')
   if not entry.is_file():add(19,False,entry,'missing public entry; clean rebuild not possible')
   else:
    expected=semantic_signature(root) if len(docs)==3 else None
    saved=scratch/'delivered';shutil.copytree(root,saved)
    shutil.rmtree(root);root.mkdir();root.chmod(0o777);os.chown(root,65534,65534)
    writable_tree(Path('/app/submission'))
    runenv={**os.environ,'HOME':'/tmp/candidate-home','TMPDIR':'/tmp/candidate-home'}
    signatures=[]
    for attempt,category in [(1,'normal'),(2,'boundary')]:
     try:
      result=run_candidate(['bash',str(entry)],timeout=240,cwd='/app/submission',env=runenv)
      log=scratch/('rebuild-'+str(attempt)+'.log');log.write_text('command=bash /app/submission/run.sh\nexit='+str(result.returncode)+'\nstdout:\n'+result.stdout[-8000:]+'\nstderr:\n'+result.stderr[-8000:])
      sig=semantic_signature(root);signatures.append(sig)
      ok=expected is not None and sig==expected
      add(19,ok,entry,'clean no-argument run '+str(attempt)+' semantic comparison; command bash '+str(entry)+' exit 0; '+category)
      checks.append({'id':'diagnostic-rebuild-'+category,'category':category,'outcome':'passed' if ok else 'failed','message':'Actual no-argument CLI run '+str(attempt)+'; exit=0; all three native variants compared to transferred semantics.'})
     except CandidateFailure as exc:
      add(19,False,entry,'actual CLI '+category+' failure: '+str(exc));checks.append({'id':'diagnostic-rebuild-'+category,'category':category,'outcome':'failed','message':str(exc)})
     # Second run deliberately retains first output: must not accumulate extra notes/fields/tables.
    if len(signatures)==2:add(19,signatures[0]==signatures[1],entry,'repeated rebuild has identical semantic content, including first/last table and five note endpoints')
 except Exception as exc:
  errors.append({'error':'Independent verifier defect: '+str(exc),'traceback':traceback.format_exc()})
 result=score();result['checks'].extend(checks);return result


def reweight_evaluation(evaluation):
    """Use only public rubric weights; keep every underlying observation unchanged."""
    import json, math
    from pathlib import Path
    contract=json.loads(Path(__file__).with_name('scoring-contract.json').read_text())
    weights={item['id']:item['max_points'] for item in contract['criteria']}
    checks=evaluation.get('checks',[])
    scored=[check for check in checks if check.get('rubric_id') is not None]
    if len(scored)!=len(weights) or {c.get('rubric_id') for c in scored}!=set(weights):
        raise ValueError('Reweighting requires exactly the original public criterion set')
    for check in scored:
        old_max=check.get('max_points');old_points=check.get('points')
        if type(old_max) not in (int,float) or type(old_points) not in (int,float) or not math.isfinite(old_max) or not math.isfinite(old_points) or old_max<=0 or not 0<=old_points<=old_max:
            raise ValueError('Cannot reweight invalid original points')
        fraction=old_points/old_max;weight=weights[check['rubric_id']]
        check['original_points']=old_points;check['original_max_points']=old_max
        check['points']=weight if old_points==old_max else fraction*weight
        check['max_points']=weight;check['outcome']='passed' if old_points==old_max else 'failed'
        check['message']=f"{check['points']:.10g}/{weight} revised points; original completion fraction {fraction:.10g}"
        check['evidence']=list(check.get('evidence',[]))+[f'Published scoring revision: weight {old_max} -> {weight}; original object fraction and validity unchanged.']
    return evaluation


def evaluate(output_dir):
    return reweight_evaluation(_evaluate_original(output_dir))
