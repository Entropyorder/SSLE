from pathlib import Path
import os, json, shutil, tempfile, traceback, math, re, zipfile
from collections import Counter
from lxml import etree as ET
from docx import Document
from docx.oxml.ns import qn
from verifier_runtime import CandidateFailure, candidate_json, run_candidate
from oracle import (PUBLIC, NS, load, sha, normalize, text, native, grid_signature,
                    math_signature, scripts, section_for, is_landscape, effective_font,
                    actual_tables, feasible, alternatives, best_cost, pdf_data, render)
from glyphs import validate_sc

WEIGHTS=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
NAMES=['Approved Chinese','Complete bilingual content','Actual Chinese fonts','Coupled layout feasibility','Full objective optimum','Native sections and headers','Editorial identity','Scientific wording','Native table fidelity','Math and image fidelity','Mixed script readability','Effective body styles','Implemented budget and widths','Page numbering continuity','Stable amendment','Physical readability','Version audit','Current Word/PDF correspondence','Offline rebuild closure','Truthful input and execution identities']

def strings(obj):
 if isinstance(obj,str):yield obj
 elif isinstance(obj,dict):
  for k,v in obj.items():yield str(k);yield from strings(v)
 elif isinstance(obj,list):
  for v in obj:yield from strings(v)
def dictionaries(obj):
 if isinstance(obj,dict):
  yield obj
  for v in obj.values():yield from dictionaries(v)
 elif isinstance(obj,list):
  for v in obj:yield from dictionaries(v)
def values_contain(obj,needle):return any(needle in s for s in strings(obj))
def boolsample(ok,detail):return bool(ok),detail

def run_rebuild(delivered):
 """Two actual candidate CLI runs: empty-output boundary, then idempotent rerun."""
 evidence=[];ok=False
 entry=Path('/app/submission/run.sh')
 if not entry.is_file():return False,[{'command':['/app/submission/run.sh'],'failure':'Missing executable/source entry point'}]
 with tempfile.TemporaryDirectory(prefix='rebuild-private-') as private:
  os.chmod(private,0o700);priv=Path(private)
  # Native artifacts originally delivered are preserved outside candidate access.
  original_out=Path('/app/out'); original_src=Path('/app/submission')
  saved_out=priv/'out';saved_src=priv/'submission'
  shutil.move(str(original_out),saved_out);shutil.move(str(original_src),saved_src)
  try:
   shutil.copytree(saved_src,original_src)
   for p in [original_src,*original_src.rglob('*')]:
    if p.is_symlink():raise CandidateFailure('Source closure contains a symlink')
    os.chown(p,65534,65534);os.chmod(p,0o755 if p.is_dir() or p.name.endswith('.sh') else 0o644)
   original_out.mkdir();os.chown(original_out,65534,65534);os.chmod(original_out,0o777)
   signatures=[]
   for mode in ['empty-output boundary','repeat normal']:
    with tempfile.TemporaryDirectory(prefix='candidate-home-') as home:
     os.chmod(home,0o777)
     argv=['/bin/bash','/app/submission/run.sh']
     try:
      result=run_candidate(argv,timeout=85,cwd=home,env={**os.environ,'HOME':home,'TMPDIR':home})
      signature=[]
      for sub in ['', 'incremental']:
       folder=original_out/sub
       d,r,media=native(folder/'bilingual.docx');pages=pdf_data(folder/'bilingual.pdf')
       for name in ['language_map.json','execution_report.json','decisions.json','resolution_audit.json','editorial_engineering.json']:candidate_json(folder/name)
       signature.append(([p.text for p in d.paragraphs],[grid_signature(t) for t in d.tables],math_signature(r),media,[normalize(x['text']) for x in pages]))
      signatures.append(signature)
      evidence.append({'case':mode,'command':argv,'returncode':result.returncode,'stdout':result.stdout[-1500:],'stderr':result.stderr[-1500:],'variants':len(signature)})
     except CandidateFailure as exc:
      evidence.append({'case':mode,'command':argv,'failure':str(exc)});return False,evidence
   ok=signatures[0]==signatures[1] and signatures[0]==delivered
   evidence.append({'repeat_identical':signatures[0]==signatures[1],'matches_delivered':signatures[0]==delivered})
  finally:
   if original_out.exists():shutil.rmtree(original_out)
   if original_src.exists():shutil.rmtree(original_src)
   shutil.move(str(saved_out),original_out);shutil.move(str(saved_src),original_src)
 return ok,evidence

def effective_spacing(p):
 if p.paragraph_format.line_spacing is not None:return p.paragraph_format.line_spacing
 style=p.style
 while style is not None:
  if style.paragraph_format.line_spacing is not None:return style.paragraph_format.line_spacing
  style=style.base_style
 return None

def footer_page(sec):
 xml=sec.footer._element
 return bool(xml.xpath('.//w:fldSimple[contains(@w:instr,"PAGE")]|.//w:instrText[contains(text(),"PAGE")]'))

def overlaps(pages):
 bad=[]
 for pi,page in enumerate(pages):
  spans=[s for s in page['spans'] if s['text'].strip()]
  for i,a in enumerate(spans):
   x0,y0,x1,y1=a['bbox']
   for b in spans[i+1:]:
    u0,v0,u1,v1=b['bbox'];w=min(x1,u1)-max(x0,u0);h=min(y1,v1)-max(y0,v0)
    # Exclude touching glyph boxes, superscripts and subscript vertical metrics.
    if w>2 and h>min(y1-y0,v1-v0)*.72 and min(len(a['text']),len(b['text']))>2:
     bad.append({'page':pi+1,'a':a['text'][:90],'b':b['text'][:90],'intersection':[w,h]})
 return bad

def _evaluate_original(output_dir):
 checks=[];errors=[];samples={i:[] for i in range(1,21)}
 def record(i,ok,detail):samples[i].append((bool(ok),detail))
 try:
  source,sroot,smedia=native(PUBLIC/'english_manuscript.docx')
  if len(source.tables)!=6:raise RuntimeError('Baked source fixture must contain six scientific tables')
  versions=load('bilingual_versions.json');approved=[v for v in versions if v['approval']=='signed_off']
  if len(approved)!=1:raise RuntimeError('Public fixture needs exactly one signed_off record')
  chosen=approved[0];front=chosen['content'];pending=[v for v in versions if v['approval']=='pending'];pol=load('layout_budget.json');plan=load('work_order.json');amend=load('late_amendment.json')['front_matter']
  opts=alternatives(source,pol);optimum=best_cost(opts,pol)
  if not math.isfinite(optimum):raise RuntimeError('Public six-table optimization fixture has no feasible solution')
  originals=[p.text for p in source.paragraphs if p.text]
  srcgrids=[grid_signature(t) for t in source.tables];expected_math=math_signature(sroot);expected_scripts=scripts(sroot)
  delivered=[];variant_records=[]
  for variant in ['', 'incremental']:
   folder=Path('/app/out')/variant;label=str(folder);docpath=folder/'bilingual.docx';pdfpath=folder/'bilingual.pdf'
   report={};report_failures={}
   for name in ['language_map','execution_report','decisions','resolution_audit','editorial_engineering']:
    try:report[name]=candidate_json(folder/(name+'.json'))
    except CandidateFailure as exc:report_failures[name]=str(exc)
   try:d,root,media=native(docpath)
   except CandidateFailure as exc:
    for i in [1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,18]:record(i,False,{'file':str(docpath),'failure':str(exc)})
    delivered.append(None);variant_records.append(None)
    # Reports are independently assessable even if the native file is absent.
    for i in [17,20]:record(i,False,{'variant':label,'failure':'Cannot corroborate reports against missing native artifact','reports':list(report)})
    continue
   paras=[p.text for p in d.paragraphs if p.text];joined='\n'.join(paras)
   title_matches=[i for i,p in enumerate(d.paragraphs) if p.text==plan['title']]
   original_start=next((i for i,p in enumerate(paras) if p==plan['title']),None)
   actual_english=paras[original_start:] if original_start is not None else []
   expected_front=[front['zh_title'],front['zh_abstract'],'关键词：'+'；'.join(front['zh_keywords'])]
   # C01 uses exact approved content and explicit rejection of the differing pending phrase.
   unapproved_phrases=['不同因果效应']
   record(1,all(joined.count(s)==1 for s in expected_front) and not any(s in joined for s in unapproved_phrases),{'file':str(docpath),'selected':chosen['version'],'approved_objects_found':[joined.count(s) for s in expected_front],'pending_causal_phrase_found':any(s in joined for s in unapproved_phrases)})
   record(2,actual_english==originals and all(s in joined for s in expected_front),{'file':str(docpath),'english_source_paragraphs':len(originals),'english_delivered_paragraphs':len(actual_english),'ordered_paragraphs_equal':actual_english==originals,'Chinese_objects':len(expected_front)})
   record(7,'编辑' in joined[:joined.find(plan['title'])] and '并非原作者中文摘要' in joined,{'file':str(docpath),'identity_statement':'并非原作者中文摘要','found':'并非原作者中文摘要' in joined})
   record(8,actual_english==originals and front['zh_abstract'] in joined and '不同因果效应' not in joined,{'file':str(docpath),'entire_English_sequence_preserved':actual_english==originals,'approved_association_wording':front['zh_abstract'] in joined})
   for idx in range(max(6,len(d.tables))):
    ok=idx<len(d.tables) and idx<6 and grid_signature(d.tables[idx])==srcgrids[idx]
    record(9,ok,{'file':str(docpath),'table':idx,'native_rows':len(d.tables[idx].rows) if idx<len(d.tables) else None,'grid_text_span_vMerge_equal':ok})
   mathok=math_signature(root)==expected_math;scriptsok=scripts(root)==expected_scripts;imagesok=media==smedia
   for kind,ok,amount in [('math',mathok,len(expected_math)),('scripts',scriptsok,len(expected_scripts)),('images',imagesok,sum(smedia.values()))]:record(10,ok,{'file':str(docpath),'objects':kind,'source_count':amount,'identity_preserved':ok})
   tables=actual_tables(d);feas=feasible(tables,pol)
   record(4,feas,{'file':str(docpath),'orientation_font':[(t['landscape'],t['font']) for t in tables],'budget':3,'linked_pairs':pol['linked_table_pairs'],'global_feasible':feas})
   # Verify actual widths correspond to one allowed strategy; no trust in reported cost.
   matched=[]
   for i,t in enumerate(tables):
    matches=[x for x in opts[i] if x['landscape']==t['landscape'] and x['font']==t['font'] and len(x['widths'])==len(t['widths']) and all(abs(a-b)<.06 for a,b in zip(x['widths'],t['widths']))] if i<6 else []
    matched.append(min(matches,key=lambda c:c['cost']) if matches else None)
   cost=None
   if len(matched)==6 and all(x is not None for x in matched):
    flags=[False]+[t['landscape'] for t in tables]+[False]
    cost=sum(x['cost'] for x in matched)+pol['turn_cost']*sum(a!=b for a,b in zip(flags,flags[1:]))
   record(5,feas and cost is not None and abs(cost-optimum)<.002,{'file':str(docpath),'independent_optimum':optimum,'actual_full_objective':cost,'includes_portrait_boundaries_and_39_per_transition':True,'tolerance':.002})
   decisions=report.get('decisions',{})
   widthrows=[obj for obj in dictionaries(decisions) if any(isinstance(v,list) and len(v)>=2 and all(type(a) in (int,float) and math.isfinite(a) and a>0 for a in v) for k,v in obj.items() if 'width' in str(k).lower())]
   for i,t in enumerate(tables):
    matches=[]
    for row in widthrows:
     for k,v in row.items():
      if 'width' in k.lower() and isinstance(v,list) and len(v)==len(t['widths']) and all(type(a) in (int,float) for a in v) and all(abs(a-b)<.06 for a,b in zip(v,t['widths'])):matches.append(row)
    native_width_ok=abs(sum(t['widths'])-(247 if t['landscape'] else 160))<.15
    cellwidth_ok=True
    for tr in d.tables[i]._tbl.findall(qn('w:tr')):
     cursor=0
     for tc in tr.findall(qn('w:tc')):
      pr=tc.find(qn('w:tcPr'));span=pr.find(qn('w:gridSpan'));n=int(span.get(qn('w:val'))) if span is not None else 1;tw=pr.find(qn('w:tcW'))
      target=sum(t['widths'][cursor:cursor+n]);cursor+=n
      if tw is None or abs(int(tw.get(qn('w:w')))*25.4/1440-target)>.1:cellwidth_ok=False
    record(13,native_width_ok and cellwidth_ok and bool(matches),{'file':str(docpath),'table':i,'actual_widths_mm':t['widths'],'report_width_match':bool(matches),'native_cell_widths_match':cellwidth_ok})
   # Native language boundary, headers and PAGE inheritance.
   secs=list(d.sections);frontsec=section_for(d,d.paragraphs[0]._p);engsec=section_for(d,d.paragraphs[title_matches[0]]._p) if len(title_matches)==1 else None
   language_ok=len(secs)>=2 and engsec is not None and engsec is not frontsec and secs[0]._sectPr is frontsec and secs[1]._sectPr is engsec
   header_observations=[]
   for i,s in enumerate(secs):
    h='\n'.join(p.text for p in s.header.paragraphs);expected='编辑导读' if i==0 else 'Original article';start=s._sectPr.find(qn('w:type'));newpage=start is None or start.get(qn('w:val'))=='nextPage'
    header_observations.append({'section':i,'header':h,'linked':s.header.is_linked_to_previous,'newpage':newpage})
    language_ok=language_ok and expected in h and (not s.header.is_linked_to_previous if i in (0,1) else True) and (newpage if i==1 else True)
   record(6,language_ok,{'file':str(docpath),'native_language_boundary':engsec is not frontsec,'headers':header_observations})
   numobs=[];numok=len(secs)>=2
   for i,s in enumerate(secs):
    n=s._sectPr.find(qn('w:pgNumType'));fmt=n.get(qn('w:fmt')) if n is not None else 'decimal';start=n.get(qn('w:start')) if n is not None else None;field=footer_page(s)
    ok=fmt==('lowerRoman' if i==0 else 'decimal') and (start=='1' if i in (0,1) else start is None) and field
    numok=numok and ok;numobs.append({'section':i,'format':fmt,'start':start,'real_PAGE_field':field})
   # Body paragraph point size/spacing, effective native properties and margins.
   body=[p for p in d.paragraphs if p.style.name=='Normal' and len(p.text)>30]
   styleobs=[]
   for p in body:
    sizes=[effective_font(r,p) for r in p.runs if r.text];spacing=effective_spacing(p)
    ok=bool(sizes) and all(v is not None and abs(v-11)<=.2 for v in sizes) and spacing is not None and abs(float(spacing)-2)<.01
    styleobs.append(ok)
   marginok=all(all(abs(v/36000-25)<=1 for v in [s.top_margin,s.bottom_margin,s.left_margin,s.right_margin]) and s._sectPr.find(qn('w:lnNumType')) is not None for s in secs)
   record(12,bool(styleobs) and all(styleobs) and marginok,{'file':str(docpath),'body_paragraphs_compliant':sum(styleobs),'body_paragraphs_total':len(styleobs),'25mm_margins_and_line_numbers':marginok})
   amendment_ok=joined.count(amend)==(1 if variant else 0) and (not variant or (d.paragraphs and section_for(d,next(p for p in d.paragraphs if p.text==amend)._p) is frontsec))
   record(15,amendment_ok and actual_english==originals and front['zh_abstract'] in joined and len(d.tables)==6,{'file':str(docpath),'amendment_count':joined.count(amend),'belongs_in_front_section':amendment_ok,'English_appears_once':actual_english==originals,'scientific_tables':len(d.tables)})
   # Audit semantics independent of a fixed private JSON key schema.
   audit=report.get('resolution_audit',{});all_decisions=[audit,decisions,report.get('language_map',{})];audittext=' '.join(strings(all_decisions))
   auditok=chosen['version'] in audittext and all(v['version'] in audittext for v in pending) and ('pending' in audittext or '未批准' in audittext) and ('signed_off' in audittext or '批准' in audittext)
   record(17,auditok,{'files':[str(folder/(n+'.json')) for n in ['resolution_audit','decisions','language_map']],'chosen_version':chosen['version'],'rejected_pending':[v['version'] for v in pending],'reason_found':auditok})
   execution=report.get('execution_report',{});reporttexts=list(strings([execution,audit]));hashes={p.name:sha(p) for p in PUBLIC.iterdir() if p.is_file()}
   hashok=all(any(digest in s for s in reporttexts) for digest in hashes.values())
   cmdok=values_contain(execution,'libreoffice') and values_contain(execution,'7.4.7.2') and values_contain(execution,'UserInstallation')
   # Every claimed known artifact digest must actually agree, when present.
   output_hashes={p.name:sha(p) for p in folder.iterdir() if p.is_file() and p.name!='execution_report.json'}
   manifestok=all(values_contain(execution,h) for h in output_hashes.values())
   record(20,hashok and cmdok and manifestok and all(n in report for n in ['language_map','editorial_engineering']),{'file':str(folder/'execution_report.json'),'input_hashes_verified':hashok,'isolated_Writer_command_and_version':cmdok,'current_output_hashes_verified':manifestok,'missing_or_malformed_reports':report_failures})
   pages=None;rendered=None
   try:pages=pdf_data(pdfpath)
   except CandidateFailure as exc:
    for i in [3,11,14,16,18]:record(i,False,{'file':str(pdfpath),'failure':str(exc)})
   if pages is not None:
    try:
     with tempfile.TemporaryDirectory(prefix='native-reopen-') as temp:
      os.chmod(temp,0o755);rendered,renderlog=render(docpath,Path(temp)/'render')
    except CandidateFailure as exc:
     rendered=None;renderlog={'failure':str(exc)}
    chinese=[c for page in pages for c in page['chinese']];missing=[m for p in pages for m in p['missing']];pdft='\n'.join(p['text'] for p in pages)
    glyphok,glyphevidence=validate_sc(pdfpath)
    fontok=bool(chinese) and all('NotoSerifCJK' in c[1].replace('-','') for c in chinese) and glyphok and not missing
    record(3,fontok,{'file':str(pdfpath),'Chinese_glyphs':len(chinese),'actual_fonts':sorted(set(c[1] for c in chinese)),'missing_glyphs':len(missing),'actual_embedded_glyph_validation':glyphevidence})
    mixedok=all(normalize(s) in normalize(pdft) for s in expected_front) and not missing
    record(11,mixedok,{'file':str(pdfpath),'complete_mixed_Chinese_digits_CGSS_punctuation_searchable':mixedok,'missing_glyph_count':len(missing),'Chinese_character_bboxes':[(c[0],list(c[3])) for c in chinese[:4]]})
    # Native numbering corroborated by actual Writer footer progression.
    titlepage=next((i for i,p in enumerate(pages) if normalize(plan['title']) in normalize(p['text'])),None)
    footerobs=[];render_nums_ok=titlepage is not None and titlepage>0
    romans=['i','ii','iii','iv','v','vi','vii','viii','ix','x']
    for i,p in enumerate(pages):
     foot=[s['text'].strip() for s in p['spans'] if s['bbox'][1]>p['height']-60]
     expected=romans[i] if titlepage is not None and i<titlepage and i<len(romans) else str(i-titlepage+1) if titlepage is not None else '?'
     found=any(re.search(r'(?<![\w])'+re.escape(expected)+r'(?![\w])',s) for s in foot)
     render_nums_ok=render_nums_ok and found;footerobs.append({'page':i+1,'footer_text':foot,'expected':expected,'found':found})
    record(14,numok and render_nums_ok,{'file':str(docpath),'native_sections':numobs,'PDF':str(pdfpath),'rendered_footers':footerobs})
    # Actual spans and shapes checked after native Writer reopening, not just reports.
    contentpages=rendered if rendered is not None else pages
    bad=[{'page':i+1,'text':s['text'],'bbox':s['bbox']} for i,p in enumerate(contentpages) for s in p['bad']]
    overlap=overlaps(contentpages)
    imagebounds=[{'page':i+1,'bbox':r} for i,p in enumerate(contentpages) for r in p['images'] if r[0]<0 or r[1]<0 or r[2]>p['width']+.5 or r[3]>p['height']+.5]
    tablemarkers=all(normalize('Table '+str(i)+'.') in normalize('\n'.join(p['text'] for p in contentpages)) for i in range(1,7))
    record(16,rendered is not None and not bad and not overlap and not imagebounds and tablemarkers,{'file':str(pdfpath),'native_reopen':renderlog,'outside_page_spans':bad[:12],'overlapping_spans':overlap[:12],'outside_images':imagebounds,'six_table_captions_searchable':tablemarkers,'rasterized_pages':len(contentpages)})
    same=rendered is not None and [normalize(p['text']) for p in pages]==[normalize(p['text']) for p in rendered]
    search_stream=''.join(normalize(s['text']) for page in pages for s in page['spans'] if s['bbox'][0]>55 and 55<s['bbox'][1]<page['height']-55)
    source_words=[normalize(word) for s in originals for word in s.split() if len(word)>4]
    missing_words=[word for word in source_words if word not in search_stream]
    searchable=all(len(p['text'].strip())>0 for p in pages) and not missing_words
    record(18,same and searchable,{'docx':str(docpath),'pdf':str(pdfpath),'native_reopen':renderlog,'page_text_correspondence':same,'English_source_words_searchable':searchable,'missing_words':missing_words[:20],'pages':len(pages)})
   delivered.append(([p.text for p in d.paragraphs],[grid_signature(t) for t in d.tables],math_signature(root),media,[normalize(x['text']) for x in pages] if pages else []))
   variant_records.append({'tables':tables,'math':len(expected_math)})
  # Empty-output and repeat-output runs of the transferred public candidate entry point.
  rebuildok,rebuild_evidence=run_rebuild(delivered) if all(x is not None for x in delivered) else (False,[{'failure':'Incomplete delivered baseline/incremental prevents full closure'}])
  record(19,rebuildok,{'entry':'/app/submission/run.sh','global_closure':rebuildok,'actual_runs':rebuild_evidence})
  checks.append({'id':'workflow-empty-output-boundary','category':'boundary','outcome':'passed' if rebuildok else 'failed','message':'Executed candidate with empty output and writable isolated HOME; compared native content and PDF text','evidence':rebuild_evidence})
  checks.append({'id':'workflow-repeat-normal','category':'normal','outcome':'passed' if rebuildok else 'failed','message':'Executed same candidate entry twice from original inputs; checked no duplication','evidence':rebuild_evidence})
  # Meaningful invalid samples test our parser and global feasibility guard, no new scored ID.
  invalid_flags=[False,True,True,True,False,False]
  invalid=[{'landscape':v,'font':10,'sizes':[10]} for v in invalid_flags]
  infeasible_rejected=not feasible(invalid,pol)
  with tempfile.TemporaryDirectory(prefix='invalid-native-') as temp:
   os.chmod(temp,0o755);bad=Path(temp)/'invalid.docx';bad.write_bytes(b'');os.chmod(bad,0o444)
   rejected=False
   try:native(bad)
   except CandidateFailure:rejected=True
   render_rejected=False
   try:render(Path(temp)/'missing.docx',Path(temp)/'render')
   except CandidateFailure:render_rejected=True
  checks.append({'id':'invalid-native-and-runlength','category':'invalid','outcome':'passed' if rejected and render_rejected and infeasible_rejected else 'failed','message':'Empty native ZIP rejected by parser, missing input rejected by actual Writer, and three-consecutive-landscape fixture rejected','evidence':[{'empty_native_parser_rejected':rejected,'Writer_missing_input_rejected':render_rejected,'orientations':invalid_flags,'runlength_violation_confirmed':infeasible_rejected}]})
 except Exception as exc:
  errors.append({'error':str(exc),'traceback':traceback.format_exc()[-12000:]})
 # Each exact weighted criterion appears once, even absent/malformed submissions.
 global_ids={4,5,6,14,15,19,20}
 for i,(weight,name) in enumerate(zip(WEIGHTS,NAMES),1):
  obs=samples[i];num=sum(ok for ok,_ in obs);den=len(obs)
  fraction=(1. if den and num==den else 0.) if i in global_ids else (num/den if den else 0.)
  points=weight*fraction;rid='A10-3-C'+str(i).zfill(2)
  checks.append({'id':rid,'rubric_id':rid,'category':'boundary' if i in [14,15,19] else 'normal','max_points':weight,'points':points,'outcome':'passed' if points==weight else 'failed','message':name+': '+str(num)+'/'+str(den)+' evidence samples','evidence':[{'aggregation':'global all-or-nothing' if i in global_ids else 'independently completable object/variant proportion','numerator':num,'denominator':den}]+[detail for _,detail in obs] if obs else [{'file':'/app/out','observation':'No valid delivered object for this obligation','numerator':0,'denominator':1}]})
 return {'checks':checks,'errors':errors}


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
