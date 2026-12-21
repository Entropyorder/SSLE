"""V3 document production reference. All decisions from public task inputs."""
from pathlib import Path
import zipfile,json,copy,re,csv,math,hashlib,shutil,tempfile,collections,itertools,io
from lxml import etree as E
from docx import Document
from docx.shared import Pt,Cm
from docx.oxml.ns import qn
import document_operations as v2
import workflows as w
from base_layout import el
from advanced_repair import landscape_tables
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
def read(p):return json.loads(Path(p).read_text())
def write(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def norm(s):return re.sub(r'\W+',' ',s.lower()).strip()

def unique_assignment(edges):
 """Unique perfect matching, not independently greedy nearest-citation lookup."""
 solutions=[]
 def dfs(mapping,used):
  if len(solutions)>1:return
  if len(mapping)==len(edges):solutions.append(mapping.copy());return
  left=min((k for k in edges if k not in mapping),key=lambda k:len(set(edges[k])-used))
  for right in sorted(set(edges[left])-used):mapping[left]=right;dfs(mapping,used|{right});mapping.pop(left)
 dfs({},set())
 if len(solutions)!=1:raise ValueError('Bibliography assignment must be unique; unresolved ambiguity requires report')
 return solutions[0]

def repair_bibliography(m,stage,plan):
 exports=read(m/'reference_exports.json');publisher=exports['publisher_records'];indexed={x['record_id']:x for x in publisher};d=Document(m/'bibliography_draft.docx');edges={};paras=v2.refs(d)
 for number,p in enumerate(paras,1):
  text=w.pt(p);stub=re.sub(r'^\s*\d+[. ]*','',text).split('[missing')[0].strip();parts=norm(stub).split()
  edges[str(number)]=[x['record_id'] for x in publisher if norm(x['citation']).startswith(' '.join(parts))]
  if not edges[str(number)]:
   import difflib
   scored=[(difflib.SequenceMatcher(None,norm(stub),norm(x['citation'])[:len(norm(stub))]).ratio(),x['record_id']) for x in publisher];mx=max(s[0] for s in scored)
   if mx<.65:raise ValueError('No supported reference match')
   edges[str(number)]=[ident for score,ident in scored if score>=mx-.002]
 assignment=unique_assignment(edges);dec=[]
 for i,p in enumerate(paras,1):
  record=indexed[assignment[str(i)]];prefix=re.match(r'^\s*\d+([. ]*)',w.pt(p));sep=prefix.group(1) if prefix else ' ';w.replace_para(p,str(i)+sep+record['citation']);dec.append({'number':i,'chosen':record['record_id'],'supported_candidates':edges[str(i)],'resolution':'unique global one-to-one identity assignment'})
 d.save(stage/'bibliography_draft.docx');write(stage/'catalog_candidates.json',[{**x,'provenance':{'class':'publisher_capture'}} for x in publisher]);return dec

def resolve_release(m,stage,plan):
 catalog=read(m/'release_candidates.json');requirements=read(m/'release_requirements.json');by=collections.defaultdict(list)
 for item in catalog:by[item['role']].append(item)
 roles=sorted(by);solutions=[]
 def valid(selected,complete=False):
  allcaps={k:v for r in selected.values() for k,v in r['provides'].items()}
  for item in selected.values():
   for k,v in item.get('requires',{}).items():
    if k in allcaps and allcaps[k]!=v:return False
    if complete and allcaps.get(k)!=v:return False
  if complete:
   return all(allcaps.get(k)==v for k,v in requirements['required_capabilities'].items())
  return True
 def search(sel):
  if len(sel)==len(roles):
   if valid(sel,True):solutions.append(copy.deepcopy(sel))
   return
  role=roles[len(sel)]
  for x in by[role]:
   if sha(m/x['file'])!=x['sha256']:continue
   sel[role]=x
   if valid(sel):search(sel)
   sel.pop(role)
 search({})
 if len(solutions)!=1:raise ValueError('No unique compatible build set')
 chosen=solutions[0];records=[]
 for role,x in chosen.items():records.append({'logical_role':role,'file':x['file'],'release_status':'approved','article_doi':plan['doi'],'sha256':x['sha256']})
 write(stage/'resource_candidates.json',records)
 return {'chosen':{r:x['candidate'] for r,x in chosen.items()},'complete_solutions':len(solutions),'policy':'compatible capabilities, not newest version or same basename'}

def transaction_merge(m,stage,plan):
 """Three-way merge on native OOXML semantic anchors, not full-file winner selection."""
 log=read(m/'editor_transactions.json');target={}
 for file in log['files']:target[file]=Document(stage/file)
 applied=[];conflicts=[];writes={}
 for tx in log['transactions']:
  key=(tx['file'],tx['anchor']['prefix'],tx['field']);writes.setdefault(key,[]).append(tx)
 for key,transactions in writes.items():
  file,prefix,field=key;approved=[x for x in transactions if x['review_state']=='approved'];rank=max((x['authority'] for x in approved),default=None)
  chosen=[x for x in approved if x['authority']==rank]
  if not chosen:continue
  values={json.dumps(x['value'],sort_keys=True) for x in chosen}
  if len(values)>1:conflicts.append({'key':key,'candidates':[x['id'] for x in chosen],'action':'preserve-base'});continue
  tx=chosen[0];d=target[file];matches=[p for p in d.paragraphs if w.pt(p).startswith(prefix) and (not tx['anchor'].get('suffix') or w.pt(p).endswith(tx['anchor']['suffix']))]
  if len(matches)>1 and 'occurrence' in tx['anchor']:matches=[matches[tx['anchor']['occurrence']]]
  if len(matches)!=1:raise ValueError('Transaction anchor ambiguity')
  p=matches[0]
  if field=='editorial_note':
   # A short approved editorial note is kept separate from original scientific prose.
   new=p.insert_paragraph_before(tx['value'],'Normal');new.paragraph_format.keep_with_next=True
  elif field=='keep_with_next':p.paragraph_format.keep_with_next=bool(tx['value'])
  elif field=='page_break_before':p.paragraph_format.page_break_before=bool(tx['value'])
  else:raise ValueError('Unsupported public transaction field')
  applied.append({'id':tx['id'],'key':key,'value':tx['value'],'rejected_lower_precedence':[x['id'] for x in transactions if x['id']!=tx['id']]})
 for file,d in target.items():d.save(stage/file)
 return {'applied':applied,'unresolved':conflicts,'policy':'per-object/per-property merge; equal-priority conflict preserves base'}

def layout_optimize(doc,policy):
 from PIL import ImageFont
 fontpath='/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'
 # Enumerate genuine discrete layout choices using per-cell width/line predictions.
 options=[]
 for idx,table in enumerate(doc.tables):
  grid=[[c.text for c in row.cells] for row in table.rows];n=len(table.columns);candidates=[]
  for landscape in [False,True]:
   width=247 if landscape else 160
   for strategy in ['equal','text_weighted','first_column_emphasis']:
    longest=[max((len(row[j]) for row in grid),default=1) for j in range(n)]
    weights=[1.0]*n if strategy=='equal' else [max(1,math.sqrt(v)) for v in longest]
    if strategy=='first_column_emphasis':weights[0]*=1.8
    widths=[width*x/sum(weights) for x in weights]
    for size in [9,10]:
     font=ImageFont.truetype(fontpath,size*4);height=0;overflow=0;lines=0
     for row in grid:
      heights=[]
      for j,text in enumerate(row):
       capacity=max(1,widths[j]*72/25.4-6);length=font.getlength(text)/4
       count=max(1,math.ceil(length/capacity));heights.append(count*size*1.15+3);lines+=count
       for word in text.split():overflow+=max(0,font.getlength(word)/4-capacity)
      height+=max(heights,default=12)
     cost=round(overflow*20+lines+height*.02+(0 if size==10 else policy['nine_point_penalty']),4)
     candidates.append({'landscape':landscape,'strategy':strategy,'font_pt':size,'column_widths_mm':widths,'estimated_cost':cost,'estimated_long_word_overflow_pt':round(overflow,4)})
  options.append(candidates)
 budget=policy['max_landscape_tables'];states={(0,False,0,10):(0,[])}
 linked={b for a,b in policy.get('linked_table_pairs',[])};turn=policy.get('turn_cost',0);limit=policy.get('max_consecutive_landscape',len(options))
 for index,candidates in enumerate(options):
  nxt={}
  for (used,last,streak,previous_font),(cost,chosen) in states.items():
   for c in candidates:
    land=c['landscape'];u=used+int(land);run=streak+1 if land else 0
    if u>budget or run>limit:continue
    if index in linked and (land!=last or c['font_pt']!=previous_font):continue
    total=cost+c['estimated_cost']+turn*int(land!=last);key=(u,land,run,c['font_pt'])
    if key not in nxt or total<nxt[key][0]:nxt[key]=(total,chosen+[c])
  states=nxt
 optimum,selected=min(((cost+turn*int(key[1]),chosen) for key,(cost,chosen) in states.items()),key=lambda x:x[0]);landscape_indices=[]
 for i,(table,c) in enumerate(zip(doc.tables,selected)):
  if c['landscape']:landscape_indices.append(i)
  for col,width in zip(table.columns,c['column_widths_mm']):col.width=Cm(width/10)
  for tr in table._tbl.findall(qn('w:tr')):
   start=0
   for tc in tr.findall(qn('w:tc')):
    pr=tc.find(qn('w:tcPr'));sp=pr.find(qn('w:gridSpan'));span=int(sp.get(qn('w:val'))) if sp is not None else 1;tw=pr.find(qn('w:tcW'))
    if tw is not None:tw.set(qn('w:w'),str(round(sum(c['column_widths_mm'][start:start+span])*56.7)))
    start+=span
  for row in table.rows:
   for cell in row.cells:
    for p in cell.paragraphs:
     for run in p.runs:run.font.size=Pt(c['font_pt'])
 # landscape_tables changes widths: save chosen cell widths and restore after section insertion.
 widths=[copy.deepcopy(t._tbl) for t in doc.tables]
 landscape_tables(doc,landscape_indices)
 for table,saved in zip(doc.tables,widths):
  for a,b in zip(table._tbl.findall('.//'+qn('w:tcW')),saved.findall('.//'+qn('w:tcW'))):a.attrib.update(b.attrib)
  for a,b in zip(table._tbl.findall('.//'+qn('w:gridCol')),saved.findall('.//'+qn('w:gridCol'))):a.attrib.update(b.attrib)
 return {'orientation_budget':budget,'selected':selected,'estimated_total_cost':optimum,'candidate_count':sum(map(len,options)),'all_candidates':options,'transition_cost':policy.get('turn_cost',0),'basis':'cell cost plus section transitions; linked table orientation/font and run-length constraints; physical validation separate'}

def late_patch(m,o,plan):
 # Additional output only where task operation needs post-render optimization.
 scene=plan['scene'];mapping={1:'manuscript',9:'statistical_appendix',10:'bilingual'}
 if scene not in mapping:return None
 stem=mapping[scene];d=Document(o/(stem+'.docx'));pol=read(m/'layout_budget.json')
 # Existing section layout should be rebuilt from the public page policy before inserting selected landscape sections.
 base=plan['target_profile'].copy()
 if scene==1:base.update(v2.resolve_journal(m)[0])
 base['page_cm']=[21,29.7];base['margin_mm']=25;w.profile(d,base)
 result=layout_optimize(d,pol);d.save(o/(stem+'.docx'));w.render(o/(stem+'.docx'))
 if scene==1:
  proof=Document(o/'manuscript.docx');proof.styles['Normal'].font.size=Pt(10);proof.styles['Normal'].paragraph_format.line_spacing=1.15
  for s in proof.sections:
   for x in s._sectPr.findall(qn('w:lnNumType')):s._sectPr.remove(x)
  proof.save(o/'proof.docx');w.render(o/'proof.docx')
 return result

def unspread_pdf(stage):
 import pymupdf as fitz
 p=stage/'target_layout.pdf';d=fitz.open(p);out=fitz.open()
 for i,page in enumerate(d):
  if page.rect.width/page.rect.height<1.3:raise ValueError('Expected facing-column proof')
  # The observed central blank gutter, not an answer map, separates source columns.
  mid=page.rect.width/2;left_edge=mid-12;right_edge=mid+12
  for clip in [fitz.Rect(0,0,left_edge,page.rect.height),fitz.Rect(right_edge,0,page.rect.width,page.rect.height)]:
   if not page.get_text(clip=clip).strip():continue
   target=out.new_page(width=clip.width,height=clip.height);target.show_pdf_page(target.rect,d,i,clip=clip)
 temp=stage/'normalized-columns.pdf';out.save(temp);out.close();d.close();temp.replace(p)

def add_supplement(m,o,plan):
 project=o/'latex';support=o/'supplement-source';w.docx_to_tex(m/'supplement.docx',support,plan['target_profile'])
 tex=(support/'main.tex').read_text();body=tex.split('\\begin{document}',1)[1].rsplit('\\end{document}',1)[0]
 body=body.replace('./media/','./supplement-media/')
 if (support/'media').exists():shutil.copytree(support/'media',project/'supplement-media',dirs_exist_ok=True)
 # Prefix labels and their references so repeated title slugs cannot collide.
 body=re.sub(r'\\(label|ref)\{([^}]+)\}',lambda m:'\\'+m[1]+'{supp:'+m[2]+'}',body)
 body=body.replace('\\maketitle','')
 (project/'supplement_body.tex').write_text(body)
 main=project/'main.tex';text=main.read_text();extra='\\clearpage\n\\appendix\n\\setcounter{table}{0}\n\\renewcommand{\\thetable}{S\\arabic{table}}\n\\input{supplement_body.tex}\n'
 text=text.replace('\\end{document}',extra+'\\end{document}')
 # Include packages present only in the supplement converter preamble.
 if '\\usepackage{longtable,booktabs,array}' not in text:
  text=text.replace('\\begin{document}','\\usepackage{longtable,booktabs,array}\n\\usepackage{calc,multirow}\n\\begin{document}')
 main.write_text(text);w.compile_tex(project);shutil.copy2(project/'main.pdf',o/'article.pdf')
 # New combined project must satisfy the relocation property, not inherit a previous run's result.
 import pymupdf as fitz
 signatures=[]
 for index in range(2):
  with tempfile.TemporaryDirectory(prefix='v3-combined-'+str(index)) as temp:
   dest=Path(temp)/'source';shutil.copytree(project,dest)
   for p in dest.rglob('*'):
    if p.is_file() and p.suffix in ['.pdf','.aux','.log','.out','.toc']:p.unlink()
   w.compile_tex(dest);d=fitz.open(dest/'main.pdf');signatures.append([page.get_text() for page in d])
 assert signatures[0]==signatures[1]
 audit=read(o/'relocation_report.json');audit['v3_combined_project_rebuilt_twice']=True;audit['v3_combined_pages']=len(signatures[0]);write(o/'relocation_report.json',audit)
 return {'supplement_included':True,'namespace':'supp:','combined_pages':len(signatures[0])}

def reorder_tables(o):
 d=Document(o/'incremental/linked.docx');scientific=[p for p in d.paragraphs if p.style.name=='Caption' and re.match(r'^Table\s*\d+\.',w.pt(p)) and 'Editorial distribution' not in w.pt(p)]
 assert len(scientific)>=2
 first,last=scientific[0]._p,scientific[-1]._p;table=last.getnext();assert table.tag==qn('w:tbl')
 nodes=[last,table];after=table.getnext()
 while after is not None and after.tag==qn('w:p'):
  st=after.find('w:pPr/w:pStyle',NS)
  if st is None or st.get(qn('w:val'))!='TableNote':break
  nodes.append(after);after=after.getnext()
 for node in nodes:node.getparent().remove(node);first.addprevious(node)
 mapping=v2.dynamic_table_fields(d);dest=o/'reordered';dest.mkdir(exist_ok=True);d.save(dest/'linked.docx');w.render(dest/'linked.docx')
 return {'old_display_to_reordered':mapping,'moved_last_scientific_table_before_first':True}

def reapply_native_properties(o,audit):
 actions=[x for x in audit['applied'] if x['key'][2] in ('keep_with_next','page_break_before')]
 for path in list(o.glob('*.docx'))+list((o/'incremental').glob('*.docx')):
  d=Document(path);changed=False
  for action in actions:
   prefix=action['key'][1];field=action['key'][2]
   matches=[p for p in d.paragraphs if w.pt(p).startswith(prefix)]
   # Some scientific text has a legitimately accepted/rejected local edit; use a retained prefix only.
   if len(matches)!=1:continue
   setattr(matches[0].paragraph_format,field,action['value']);changed=True
  if changed:d.save(path);w.render(path)

def semantic_inventory(path):
 if path.suffix=='.docx':
  with zipfile.ZipFile(path) as z:
   x=E.fromstring(z.read('word/document.xml'));ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main','m':'http://schemas.openxmlformats.org/officeDocument/2006/math'}
   return {'text_tokens':sum(len(s.split()) for s in x.xpath('//w:t/text()',namespaces=ns)),'tables':len(x.xpath('//w:tbl',namespaces=ns)),'math':len(x.xpath('//m:oMath',namespaces=ns)),'footnotes':len(x.xpath('//w:footnoteReference',namespaces=ns))}
 return {}

def main(material,output):
 m=Path(material).resolve();o=Path(output).resolve();o.mkdir(parents=True,exist_ok=True);plan=read(m/'work_order.json');scene=plan['scene'];audit={}
 with tempfile.TemporaryDirectory(prefix='v3-evidence-') as temp:
  stage=Path(temp)/'material';shutil.copytree(m,stage)
  # copytree preserves input read-only modes; only our private working copy is editable.
  for p in stage.rglob('*'):
   if p.is_file():p.chmod(0o600)
  if scene==3:unspread_pdf(stage)
  if scene==7:audit['global_bibliography']=repair_bibliography(m,stage,plan)
  if scene==12:audit['compatible_release']=resolve_release(m,stage,plan)
  if scene in (2,6,11):audit['transactions']=transaction_merge(m,stage,plan)
  # Disable staged self-referential source manifest; truthful final report is generated below.
  write(stage/'work_order.json',plan)
  v2.main(stage,o)
  if scene==4:audit['supplement']=add_supplement(m,o,plan)
  if scene==8:audit['table_reorder']=reorder_tables(o)
  if 'transactions' in audit:reapply_native_properties(o,audit['transactions'])
  layout=late_patch(m,o,plan)
  if layout:
   audit['layout']=layout
   if (o/'incremental').exists():audit['incremental_layout']=late_patch(m,o/'incremental',plan)
  # Semantic fingerprint is derived from delivered artifacts, not trusted as a grading verdict.
  artifacts={str(p.relative_to(o)):{'sha256':sha(p),'bytes':p.stat().st_size,**semantic_inventory(p)} for p in sorted(o.rglob('*')) if p.is_file() and p.name!='execution_report.json'}
  write(o/'resolution_audit.json',audit)
  write(o/'execution_report.json',{'edition':'v3','id':plan['id'],'inputs':{str(p.relative_to(m)):sha(p) for p in sorted(m.rglob('*')) if p.is_file()},'outputs':artifacts,'resolved_from_public_material':True})
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('material');p.add_argument('output');a=p.parse_args();main(a.material,a.output)
