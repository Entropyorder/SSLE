"""Executable V4 editorial engineering reference: public inputs only."""
from pathlib import Path
import json,copy,re,shutil,tempfile,collections,hashlib,io,csv,unicodedata
from lxml import etree as E
from docx import Document
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.opc.part import Part
from docx.opc.packuri import PackURI
import editorial_resolution as v3
import document_operations as v2
import workflows as w
read=v3.read;write=v3.write;sha=v3.sha
EVENTS={}

def attach_notes(doc,entries):
 root=E.Element(qn('w:footnotes'),nsmap={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'})
 for ident,kind in [(-1,'separator'),(0,'continuationSeparator')]:
  f=E.SubElement(root,qn('w:footnote'));f.set(qn('w:id'),str(ident));f.set(qn('w:type'),kind);p=E.SubElement(f,qn('w:p'));r=E.SubElement(p,qn('w:r'));E.SubElement(r,qn('w:'+kind))
 for ident,node in entries:
  x=copy.deepcopy(node);x.set(qn('w:id'),str(ident));root.append(x)
 for key,rel in list(doc.part.rels.items()):
  if rel.reltype.endswith('/footnotes'):del doc.part.rels[key]
 part=Part(PackURI('/word/footnotes.xml'),'application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml',E.tostring(root,encoding='UTF-8',xml_declaration=True),doc.part.package);doc.part.relate_to(part,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes')

old_merge=v2.merge_chapters
def merge_chapters(m,o,plan):
 result=old_merge(m,o,plan);d=Document(o/'merged.docx');entries=[];trace=[]
 for file in read(m/'editorial_sequence.json')['order']:
  source=Document(m/file);parts=[rel.target_part for rel in source.part.rels.values() if rel.reltype.endswith('/footnotes')]
  if not parts:continue
  notes={x.get(qn('w:id')):x for x in E.fromstring(parts[0].blob)}
  for p in source.paragraphs:
   refs=p._p.xpath('.//w:footnoteReference')
   if not refs:continue
   matches=[q for q in d.paragraphs if w.pt(q)==w.pt(p)];assert len(matches)==1,'Ambiguous footnote host'
   destrefs=matches[0]._p.xpath('.//w:footnoteReference');assert len(destrefs)==len(refs)
   for old,new in zip(refs,destrefs):
    ident=len(entries)+1;new.set(qn('w:id'),str(ident));entries.append((ident,notes[old.get(qn('w:id'))]));trace.append({'file':file,'old':old.get(qn('w:id')),'new':ident,'host_prefix':w.pt(p)[:70]})
 attach_notes(d,entries);d.save(o/'merged.docx');w.render(o/'merged.docx');EVENTS['footnote_remap']=trace;return result
v2.merge_chapters=merge_chapters

def imposition(stage):
 import pymupdf as fitz
 spec=read(stage/'press_sheet_spec.json');d=fitz.open(stage/'target_layout.pdf');leaves={}
 for p,geom in zip(d,spec['sheets']):
  p.set_rotation(0)
  for box in geom['slots']:
   clip=fitz.Rect(box);text=p.get_text(clip=clip);folios=re.findall(r'PRESS LEAF (\d+)',text)
   if not text.strip():continue
   assert len(folios)==1,'Missing/duplicate printed leaf';folio=int(folios[0]);assert folio not in leaves
   leaves[folio]=(p.number,clip)
 assert set(leaves)==set(range(1,spec['leaf_count']+1)),'Incomplete physical leaves'
 out=fitz.open()
 for number,(page,clip) in sorted(leaves.items()):
  target=out.new_page(width=clip.width,height=clip.height);target.show_pdf_page(target.rect,d,page,clip=clip)
 tmp=stage/'normalized-imposition.pdf';out.save(tmp);out.close();d.close();tmp.replace(stage/'target_layout.pdf');EVENTS['imposition']={'leaves':len(leaves),'source_order':[x for x in leaves],'reconstructed_order':sorted(leaves)}
v3.unspread_pdf=imposition

# Optional arguments with lexical scope. This deliberately executes no arbitrary TeX commands.
def macro_expand(text,defs=None):
 defs={} if defs is None else dict(defs);out=[];i=0
 def group(pos,left='{',right='}'):
  assert text[pos]==left;start=pos+1;depth=1;j=start
  while j<len(text):
   if text[j]=='\\':j+=2;continue
   if text[j]==left:depth+=1
   elif text[j]==right:
    depth-=1
    if depth==0:return text[start:j],j+1
   j+=1
  raise ValueError('Unbalanced argument')
 while i<len(text):
  definition=re.match(r'\\(?:newcommand|renewcommand)\s*',text[i:])
  if definition:
   i+=len(definition.group());name,i=group(i);argc=0;default=None
   while i<len(text) and text[i].isspace():i+=1
   if text[i:i+1]=='[':
    count,i=group(i,'[',']');argc=int(count)
    if text[i:i+1]=='[':default,i=group(i,'[',']')
   body,i=group(i);defs[name]=(argc,default,body);continue
  if text[i]=='{':
   body,i=group(i);expanded=macro_expand(body,defs)
   # Pure expansion groups no longer have scope-dependent TeX commands. Removing only these avoids Pandoc treating a grouped plain cell as an unknown construct.
   out.append(expanded if '\\renewcommand' in body and not any(c in expanded for c in '{}\\') else '{'+expanded+'}');continue
  match=re.match(r'\\[A-Za-z]+',text[i:])
  if match and match.group() in defs:
   name=match.group();argc,default,body=defs[name];i+=len(name);args=[]
   while i<len(text) and text[i].isspace():i+=1
   if default is not None:
    if text[i:i+1]=='[':arg,i=group(i,'[',']')
    else:arg=default
    args.append(arg)
   while len(args)<argc:
    while i<len(text) and text[i].isspace():i+=1
    arg,i=group(i);args.append(arg)
   # Substitute in one pass so argument text resembling another parameter isn't rewritten.
   body=re.sub(r'#([1-9])',lambda m:args[int(m[1])-1],body);out.append(macro_expand(body,defs));continue
  if match:out.append(match.group());i+=len(match.group());continue
  out.append(text[i]);i+=1
 return ''.join(out)
v2.macro_expand=macro_expand

old_revision=v2.revision_policy
def revision_policy(m,stage,plan):
 rows=old_revision(m,stage,plan);dec={str(x['id']):x['decision'] for x in rows};deps=read(m/'revision_dependencies.json')['requires_accepted'];base=dict(dec)
 # Resolve only authorization-supported acceptance; cyclic approvals cannot self-authorize.
 active=set()
 def resolve(k):
  if base[k]!='accept':return base[k]
  if k in active:return 'pending'
  active.add(k);values=[resolve(x) for x in deps.get(k,[])];active.remove(k)
  return 'reject' if 'reject' in values else 'pending' if 'pending' in values else 'accept'
 final={k:resolve(k) for k in dec}
 for x in rows:x['decision']=final[str(x['id'])];x['reason']+='; dependency closure';x['base_decision']=base[str(x['id'])]
 plan['decisions']=rows;EVENTS['revision_dependency_closure']={'base':base,'final':final,'requires':deps};return rows
v2.revision_policy=revision_policy

old_bib=v3.repair_bibliography
def bibliography(m,stage,plan):
 original=read(m/'reference_exports.json');identities={};captures={}
 for rec in original['publisher_records']:
  key=' '.join(unicodedata.normalize('NFKC',rec['citation']).casefold().split());captures.setdefault(key,[]).append(rec['record_id'])
  if key not in identities or len(rec['citation'])<len(identities[key]['citation']):identities[key]=rec
 # Collapse true duplicate captures before unique injective matching. Unused real identities are allowed.
 write(stage/'reference_exports.json',{'publisher_records':list(identities.values())});dec=old_bib(stage,stage,plan)
 EVENTS['catalog_identity']={'captures':len(original['publisher_records']),'unique_identities':len(identities),'assigned':len(dec),'duplicate_groups':[x for x in captures.values() if len(x)>1],'unused_identities':len(identities)-len(dec)};return dec
v3.repair_bibliography=bibliography

old_tables=v2.rebuild_data_tables
def tables(m,stage,plan):
 fragments=read(m/'table_fragments.json');counts=[]
 for table in fragments['tables']:
  cells={}
  for path in table['parts']:
   block=read(m/path)
   for row in block['rows']:
    assert len(row['cells'])==len(block['column_indices'])
    for ci,value in zip(block['column_indices'],row['cells']):
     key=(row['source_row'],ci);assert key not in cells;cells[key]=value
  assert set(cells)=={(ri,ci) for ri in range(table['rows']) for ci in range(table['columns'])}
  dest=stage/table['target_file'];dest.parent.mkdir(exist_ok=True,parents=True)
  with dest.open('w',newline='') as f:csv.writer(f).writerows([[cells[ri,ci] for ci in range(table['columns'])] for ri in range(table['rows'])])
  counts.append({'table':table['table_id'],'rows':table['rows'],'columns':table['columns'],'fragments':len(table['parts'])})
 EVENTS['table_reassembly']=counts;return old_tables(stage,stage,plan)
v2.rebuild_data_tables=tables

def errata(m,stage,plan):
 doc=Document(m/'proof_source.docx');tickets=read(m/'copyeditor_tickets.json');dec=[]
 for ticket in tickets:
  if ticket['status']!='approved':dec.append({'ticket':ticket['ticket'],'action':'retain','reason':ticket['status']});continue
  matches=[]
  for p in doc.paragraphs:
   s=w.pt(p)
   for match in re.finditer(re.escape(ticket['from']),s):
    # Contexts locate paragraph; require unique local target, reject ambiguity.
    if ticket['context_left'] in s[:match.start()] and ticket['context_right'] in s[match.end():]:matches.append((p,match.start(),match.end()))
  assert len(matches)==1,('Unresolved correction span',ticket['ticket'],len(matches))
  p,start,end=matches[0];nodes=p._p.xpath('.//w:t');offset=0;covered=[]
  for node in nodes:
   val=node.text or '';a,b=offset,offset+len(val)
   if a<end and b>start:covered.append((node,a,b,val))
   offset=b
  assert covered
  # Replace across text nodes only, preserving runs and neighboring non-text OOXML children.
  for k,(node,a,b,val) in enumerate(covered):
   pre=val[:max(0,start-a)];post=val[max(0,end-a):] if end<b else '';node.text=pre+(ticket['to'] if k==0 else '')+post
   node.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
  dec.append({'ticket':ticket['ticket'],'action':'applied','start':start,'end':end,'text_nodes':len(covered),'old_fragment':ticket['from'],'new_fragment':ticket['to']})
 doc.save(stage/'proof_source.docx');plan['corrections']=[];EVENTS['run_spanning_repairs']=dec;return dec
v2.errata_policy=errata

old_release=v3.resolve_release
def release(m,stage,plan):
 import pymupdf as fitz
 from PIL import Image,ImageChops,ImageStat
 catalog=read(m/'release_candidates.json');requirements=read(m/'release_requirements.json');proof=fitz.open(m/'approved_asset_proof.pdf');winners={};scores=[]
 for page,role in zip(proof,requirements['visual_roles']):
  imgs=page.get_images();assert len(imgs)==1;proofimage=Image.open(io.BytesIO(proof.extract_image(imgs[0][0])['image'])).convert('RGB');ranked=[]
  for x in catalog:
   if x['role']!=role:continue
   image=Image.open(m/x['file']).convert('RGB').resize(proofimage.size,Image.Resampling.LANCZOS);delta=ImageStat.Stat(ImageChops.difference(image,proofimage));error=sum(delta.mean)/3;ranked.append((error,x['candidate']))
  ranked.sort();assert ranked[0][0]<8 and ranked[1][0]-ranked[0][0]>3,('Ambiguous visual resource',role,ranked)
  winners[role]=ranked[0][1];scores.append({'role':role,'selected':ranked[0][1],'candidate_pixel_errors':ranked})
 filtered=[x for x in catalog if x['role'] not in winners or winners[x['role']]==x['candidate']];write(stage/'release_candidates.json',filtered);result=old_release(stage,stage,plan);EVENTS['visual_asset_selection']=scores;return result
v3.resolve_release=release

old_supp=v3.add_supplement
def supplements(m,o,plan):
 result=old_supp(m,o,plan);project=o/'latex';main=project/'main.tex';text=main.read_text();marker='\\clearpage\n\\appendix\n';assert marker in text;text=text.split(marker)[0]
 includes=[]
 for index,source in enumerate(read(m/'supplement_assembly.json')['order']):
  namespace='appendix_'+str(index+1);support=o/('support-'+str(index+1));w.docx_to_tex(m/source,support,plan['target_profile']);tex=(support/'main.tex').read_text();body=tex.split('\\begin{document}',1)[1].rsplit('\\end{document}',1)[0].replace('\\maketitle','');body=re.sub(r'\\(label|ref)\{([^}]+)\}',lambda x:'\\'+x[1]+'{'+namespace+':'+x[2]+'}',body)
  body=re.sub(r'\\caption\{Table\s+\d+\.',r'\\caption{',body)
  fn='supplement_'+str(index+1)+'.tex';(project/fn).write_text(body);letter=chr(65+index)
  includes.append('\\clearpage\n\\section{Editorial supplement '+letter+'}\\label{'+namespace+':entry}\n\\setcounter{table}{0}\\renewcommand{\\thetable}{'+letter+'\\arabic{table}}\n\\input{'+fn+'}\n')
 navigation='\\par Editorial navigation: Supplement A, page~\\pageref{appendix_1:entry}; Supplement B, page~\\pageref{appendix_2:entry}.\\par\n'
 main.write_text(text+navigation+'\\appendix\n'+''.join(includes)+'\\end{document}\n');(project/'supplement_body.tex').write_text('% Superseded body; active bodies are supplement_1.tex and supplement_2.tex.\n');w.compile_tex(project);shutil.copy2(project/'main.pdf',o/'article.pdf')
 # Validate page links by a true reflow operation, not just by presence of pageref tokens.
 def labels(folder):
  s=(folder/'main.aux').read_text();return {m[1]:m[2] for m in re.finditer(r'\\newlabel\{(appendix_\d:entry)\}\{\{[^}]*\}\{([^}]+)\}',s)}
 before=labels(project)
 with tempfile.TemporaryDirectory(prefix='v4-supplement-shift-') as temp:
  test=Path(temp)/'project';shutil.copytree(project,test);p=test/'main.tex';p.write_text(p.read_text().replace('\\appendix','\\clearpage\\null\\newpage\n\\appendix',1))
  for path in test.glob('*'):
   if path.suffix in ['.aux','.log','.pdf','.out','.toc']:path.unlink()
  w.compile_tex(test);after=labels(test);assert len(before)==len(after)==2;assert all(int(after[k])==int(before[k])+1 for k in before),(before,after)
 # Complete final project relocated twice, independent of previous V3 execution.
 import pymupdf as fitz
 signatures=[]
 for _ in range(2):
  with tempfile.TemporaryDirectory(prefix='v4-final-') as tmp:
   dest=Path(tmp)/'project';shutil.copytree(project,dest)
   for p in dest.glob('*'):
    if p.suffix in ['.aux','.log','.pdf','.out','.toc']:p.unlink()
   w.compile_tex(dest);pdf=fitz.open(dest/'main.pdf');signatures.append([p.get_text() for p in pdf])
 assert signatures[0]==signatures[1]
 relocation=read(o/'relocation_report.json');relocation['v4_final_project_rebuilt_twice']=True;write(o/'relocation_report.json',relocation)
 EVENTS['supplement_links']={'before':before,'after_inserted_page':after,'same_content_two_clean_builds':True};return result
v3.add_supplement=supplements

def note_links(path):
 d=Document(path);notes=d._element.xpath('//w:footnoteReference');assert len(notes)==5
 for idx,ref in enumerate(notes,1):
  host=ref.getparent()
  while host.tag!=qn('w:p'):host=host.getparent()
  run=ref.getparent();bid=str(50000+idx);name='editorial_note_'+str(idx);start=w.el('bookmarkStart',id=bid,name=name);end=w.el('bookmarkEnd',id=bid);run.addprevious(start);run.addnext(end)
  para=w.el('p');r=w.el('r');t=w.el('t');t.text='Editorial navigation: see note ';t.set('{http://www.w3.org/XML/1998/namespace}space','preserve');r.append(t);para.append(r);field=w.el('fldSimple',instr=' NOTEREF '+name+' \\h ');r=w.el('r');t=w.el('t');t.text=str(idx);r.append(t);field.append(r);para.append(field);host.addnext(para)
 d.save(path);w.render(path);return len(notes)

def section_setup(path,plan):
 from docx.enum.section import WD_SECTION_START
 from docx.shared import Cm
 d=Document(path);matches=[p for p in d.paragraphs if w.pt(p)==plan['title']];assert len(matches)==1;title=matches[0]
 # A paragraph section boundary before English title closes the Chinese front.
 previous=title._p.getprevious();assert previous is not None and previous.tag==qn('w:p');pr=previous.find(qn('w:pPr'))
 if pr is None:pr=w.el('pPr');previous.insert(0,pr)
 boundary=copy.deepcopy(d.sections[0]._sectPr)
 for x in boundary.findall(qn('w:headerReference'))+boundary.findall(qn('w:footerReference')):boundary.remove(x)
 boundary.find(qn('w:pgSz')).set(qn('w:w'),'11906');boundary.find(qn('w:pgSz')).set(qn('w:h'),'16838');boundary.find(qn('w:pgSz')).attrib.pop(qn('w:orient'),None)
 pr.append(boundary);title.paragraph_format.page_break_before=False
 for i,sec in enumerate(d.sections):
  sec.start_type=WD_SECTION_START.NEW_PAGE
  for x in sec._sectPr.findall(qn('w:pgNumType')):sec._sectPr.remove(x)
  numbering=w.el('pgNumType',fmt='lowerRoman' if i==0 else 'decimal')
  if i in [0,1]:numbering.set(qn('w:start'),'1')
  sec._sectPr.append(numbering);sec.header.is_linked_to_previous=False;sec.footer.is_linked_to_previous=False
  p=sec.header.paragraphs[0];p.text='编辑导读' if i==0 else 'Original article'
  for run in p.runs:
   run.font.name='Noto Serif CJK SC' if i==0 else 'DejaVu Serif';run._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'Noto Serif CJK SC')
  p=sec.footer.paragraphs[0];p.text='';field=w.el('fldSimple',instr=' PAGE ');r=w.el('r');t=w.el('t');t.text='1';r.append(t);field.append(r);p._p.append(field)
 d.save(path);w.render(path);return len(d.sections)

def main(material,output):
 m=Path(material).resolve();o=Path(output).resolve();EVENTS.clear();w.RENDER_EVENTS.clear()
 v3.main(m,o);plan=read(m/'work_order.json');scene=plan['scene']
 if scene!=2:raise ValueError('This delivery implements the A02 chapter merge workflow')
 audit=read(o/'resolution_audit.json')
 audit['source_transactions']=read(m/'editor_transactions.json')
 audit['transactions']['status_policy']='Only approved transactions participate; pending excluded before authority comparison'
 write(o/'resolution_audit.json',audit)
 tx=audit['transactions'];write(o/'decisions.json',tx)
 version=w.command(['libreoffice','--version']).strip()
 inputs={str(p.relative_to(m)):sha(p) for p in sorted(m.rglob('*')) if p.is_file()}
 for folder in (o,o/'incremental'):
  d=Document(folder/'merged.docx')
  inventory={'tables':[], 'math':[], 'images':[]}
  for i,t in enumerate(d.tables):
   inventory['tables'].append({'index':i,'rows':len(t.rows),'grid_columns':len(t.columns),'cells':[[c.text for c in r.cells] for r in t.rows]})
  for i,x in enumerate(d._element.xpath('//m:oMath')):
   inventory['math'].append({'index':i,'tokens':x.xpath('.//m:t/text()',namespaces={'m':'http://schemas.openxmlformats.org/officeDocument/2006/math'})})
  for i,p in enumerate(d.paragraphs):
   for x in p._p.xpath('.//a:blip'):
    rid=x.get(qn('r:embed'));blob=d.part.related_parts[rid].blob
    inventory['images'].append({'paragraph':i,'relationship':rid,'sha256':hashlib.sha256(blob).hexdigest()})
  report=read(folder/'merge_report.json');report['objects']=inventory
  write(folder/'merge_report.json',report);write(folder/'decisions.json',tx);write(folder/'resolution_audit.json',audit)
  write(folder/'editorial_engineering.json',{**EVENTS,'footnotes_relationship':'word/_rels/document.xml.rels -> word/footnotes.xml','footnotes_part':'word/footnotes.xml'})
  artifacts={str(p.relative_to(folder)):{'sha256':sha(p),'bytes':p.stat().st_size} for p in sorted(folder.iterdir()) if p.is_file() and p.name!='execution_report.json'}
  write(folder/'execution_report.json',{'edition':'v4','id':plan['id'],'doi':plan['doi'],'inputs':inputs,'outputs':artifacts,'writer_version':version,'commands':w.RENDER_EVENTS,'correspondence':{'docx':'merged.docx','docx_sha256':sha(folder/'merged.docx'),'pdf':'merged.pdf','pdf_sha256':sha(folder/'merged.pdf')},'resolved_from_public_material':True})
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('material');p.add_argument('output');a=p.parse_args();main(a.material,a.output)
