"""Independent A09 rubric. Expectations come only from baked public contracts.
Object criteria aggregate successful scientific tables over 20 (two editions).
Global feasibility/optimality and rebuild closure are all-or-nothing.
"""
from pathlib import Path
import os, json, csv, math, hashlib, tempfile, shutil, subprocess, signal, traceback, zipfile, collections, copy
from lxml import etree as ET
from docx import Document
from PIL import ImageFont, Image, ImageChops
import pymupdf as fitz

W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS={'w':W}
def q(s): return '{'+W+'}'+s
def read(p): return json.loads(Path(p).read_text())
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def norm(s): return ''.join(s.split()).replace('\u00ad','')
def text(el): return '\n'.join(''.join(p.xpath('.//w:t/text()',namespaces=NS)) for p in el.findall(q('p')))

def public_matrices(root):
    answer=[]
    for t in read(root/'table_fragments.json')['tables']:
        cells={}
        for part in t['parts']:
            block=read(root/part)
            for row in block['rows']:
                assert len(row['cells'])==len(block['column_indices'])
                for c,value in zip(block['column_indices'],row['cells']):
                    key=(row['source_row'],c)
                    assert key not in cells and isinstance(value,str)
                    cells[key]=value
        assert set(cells)=={(r,c) for r in range(t['rows']) for c in range(t['columns'])}
        answer.append([[cells[r,c] for c in range(t['columns'])] for r in range(t['rows'])])
    assert len(answer)==10
    return answer

def expected_cells(matrix,spec):
    taken=set();answer=[]
    for r,row in enumerate(matrix):
        for c,value in enumerate(row):
            if (r,c) in taken: continue
            bottom=r+1;right=c+1
            if r<spec['header_rows'] and value:
                # A child header may not cross a changed parent header.
                while right<len(row) and row[right]==value and all(matrix[h][right]==matrix[h][c] for h in range(r)):right+=1
            if r>=spec['header_rows'] and c in spec['group_columns'] and value:
                parents=[j for j in spec['group_columns'] if j<c]
                while bottom<len(matrix) and matrix[bottom][c]==value and all(matrix[bottom][j]==matrix[r][j] for j in parents):bottom+=1
            answer.append((r,c,bottom-r,right-c,value))
            taken.update((rr,cc) for rr in range(r,bottom) for cc in range(c,right))
    return answer

def parse_table(table):
    rows=table.findall(q('tr'));n=len(table.findall('w:tblGrid/w:gridCol',NS))
    grid=[['']*n for _ in rows];anchors={};active={};raw=[]
    for r,tr in enumerate(rows):
        c=0
        for tc in tr.findall(q('tc')):
            span=tc.find('w:tcPr/w:gridSpan',NS);cs=int(span.get(q('val'))) if span is not None else 1
            vm=tc.find('w:tcPr/w:vMerge',NS);state=vm.get(q('val'),'continue') if vm is not None else None
            value=text(tc)
            if c+cs>n: raise ValueError('grid exceeds column count')
            if state=='continue':
                if c not in active: raise ValueError('orphan vertical merge')
                key=active[c];anchors[key][2]+=1;value=anchors[key][4]
            else:
                key=(r,c);anchors[key]=[r,c,1,cs,value]
                for cc in range(c,c+cs):active.pop(cc,None)
                if state=='restart':active[c]=key
            for cc in range(c,c+cs):grid[r][cc]=value
            raw.append({'row':r,'col':c,'colspan':cs,'vmerge':state,'text':text(tc),'node':tc})
            c+=cs
        if c!=n: raise ValueError('incomplete row')
    return {'grid':grid,'cells':[tuple(v) for v in anchors.values()],'raw':raw,'rows':rows,'columns':n,'node':table}

def candidate_doc(path):
    if not path.is_file():return None,'missing '+str(path)
    try:
        with zipfile.ZipFile(path) as z:
            root=ET.fromstring(z.read('word/document.xml'))
        tables=[parse_table(t) for t in root.findall('w:body/w:tbl',NS)]
        return {'root':root,'tables':tables,'path':path},None
    except (OSError,zipfile.BadZipFile,KeyError,ET.XMLSyntaxError,ValueError,TypeError) as e:return None,str(e)

def options(matrix,policy):
    n=len(matrix[0]);longest=[max(len(row[c]) for row in matrix) for c in range(n)];result=[]
    for land in [False,True]:
        total=policy['landscape_table_width_mm'] if land else policy['portrait_table_width_mm']
        for strategy in policy['width_strategies']:
            weights=[1]*n if strategy=='equal' else [math.sqrt(max(1,v)) for v in longest]
            if strategy=='first_column_emphasis':weights[0]*=1.8
            widths=[total*v/sum(weights) for v in weights]
            for size in policy['allowed_table_fonts_pt']:
                font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf',size*4)
                lines=0;height=0;overflow=0
                for row in matrix:
                    hh=[]
                    for c,value in enumerate(row):
                        avail=widths[c]*72/25.4-6
                        count=max(1,math.ceil(font.getlength(value)/4/avail));lines+=count;hh.append(count*size*1.15+3)
                        overflow+=sum(max(0,font.getlength(word)/4-avail) for word in value.split())
                    height+=max(hh)
                result.append({'landscape':land,'font_pt':size,'strategy':strategy,'column_widths_mm':widths,'estimated_cost':round(20*overflow+lines+.02*height+(policy['nine_point_penalty'] if size==9 else 0),4)})
    return result

def optimum(all_options,p):
    # Independent recursion over the 2 orientation x 2 font minima per table.
    reduced=[]
    for choices in all_options:
        reduced.append({(land,size):min(c['estimated_cost'] for c in choices if c['landscape']==land and c['font_pt']==size) for land in [False,True] for size in [9,10]})
    best=math.inf
    def visit(i,seq,sizes,cost,used,streak):
        nonlocal best
        if i==len(reduced):best=min(best,cost+(p['turn_cost'] if seq[-1] else 0));return
        for (land,size),cellcost in reduced[i].items():
            run=streak+1 if land else 0
            if used+land>p['max_landscape_tables'] or run>p['max_consecutive_landscape']:continue
            if any(b==i and (seq[a]!=land or sizes[a]!=size) for a,b in p['linked_table_pairs']):continue
            visit(i+1,seq+[land],sizes+[size],cost+cellcost+p['turn_cost']*(land!=(seq[-1] if seq else False)),used+land,run)
    visit(0,[],[],0,0,0)
    return best

def owned(root):
    for p in [root,*root.rglob('*')]:
        if p.is_symlink():raise ValueError('candidate source symlink not accepted')
        os.chown(p,65534,65534);p.chmod(0o755 if p.is_dir() else 0o644)

def command(argv,cwd,home,timeout=240):
    def demote():os.setgroups([]);os.setgid(65534);os.setuid(65534)
    env={'PATH':'/usr/bin:/bin','HOME':str(home),'TMPDIR':str(home),'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','PYTHONPATH':'/opt/pdf-engine'}
    proc=subprocess.Popen(argv,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,preexec_fn=demote,start_new_session=True)
    try:stdout,stderr=proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid,signal.SIGKILL);stdout,stderr=proc.communicate();return {'command':argv,'exit_code':-9,'stdout':stdout[-6000:],'stderr':stderr[-6000:],'timeout':True}
    return {'command':argv,'exit_code':proc.returncode,'stdout':stdout[-6000:],'stderr':stderr[-6000:]}

def render(docx,scratch):
    dest=scratch/'render';dest.mkdir();owned(scratch)
    cmd=['libreoffice','-env:UserInstallation='+(scratch/'lo').as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(dest),str(docx)]
    log=command(cmd,scratch,scratch)
    return dest/(docx.stem+'.pdf'),log

def json_candidate(path):
    try:return read(path)
    except (OSError,ValueError,UnicodeError):return None

def selection_from_native(parsed,choices):
    selected=[]
    for t,opts in zip(parsed['tables'],choices):
        node=t['node'];body=parsed['root'].find(q('body'));following=list(body)[list(body).index(node)+1:];section=None
        for el in following:
            section=el if el.tag==q('sectPr') else el.find('w:pPr/w:sectPr',NS)
            if section is not None:break
        if section is None: return None
        sz=section.find(q('pgSz'));land=int(sz.get(q('w')))>int(sz.get(q('h')))
        widths=[int(c.get(q('w')))/ (1440/25.4) for c in node.findall('w:tblGrid/w:gridCol',NS)]
        sizes=[int(s.get(q('val')))/2 for s in node.findall('.//w:rPr/w:sz',NS)]
        if not sizes or max(sizes)-min(sizes)>.2:return None
        matches=[c for c in opts if c['landscape']==land and abs(c['font_pt']-sizes[0])<=.2 and len(widths)==len(c['column_widths_mm']) and all(abs(a-b)<.15 for a,b in zip(widths,c['column_widths_mm']))]
        if not matches:return None
        selected.append(min(matches,key=lambda c:c['estimated_cost']))
    return selected if len(selected)==10 else None

def _evaluate_original(output_dir):
    weights=[8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
    samples={i:[] for i in range(1,21)};errors=[]
    def add(i,ok,evidence):samples[i].append((bool(ok),evidence))
    try:
        public=Path('/tests/inputs');matrices=public_matrices(public);specs=read(public/'table_semantics.json');manifest=read(public/'table_fragments.json')['tables'];policy=read(public/'layout_budget.json')
        expected=[expected_cells(g,s) for g,s in zip(matrices,specs)];choices=[options(g,policy) for g in matrices];best=optimum(choices,policy)
        # Verify private fixture logic on explicit empty-string and parent boundaries.
        assert expected_cells([['a','a'],['x','1'],['x','1']],{'header_rows':1,'group_columns':[0]})==[(0,0,1,2,'a'),(1,0,2,1,'x'),(1,1,1,1,'1'),(2,1,1,1,'1')]
        assert (3,1,1,1,'same') in expected_cells([['h','h'],['A','same'],['A','same'],['B','same']],{'header_rows':1,'group_columns':[0,1]})
        out=Path('/app/out');docs=[];signatures=[]
        with tempfile.TemporaryDirectory(prefix='a09-verify-') as tmp:
            temp=Path(tmp);temp.chmod(0o755)
            for edition in ['', 'incremental']:
                folder=out/edition;native=folder/'statistical_appendix.docx';doc,issue=candidate_doc(native);docs.append(doc)
                pdfpath=folder/'statistical_appendix.pdf';pdf=None
                if pdfpath.is_file():
                    try:pdf=fitz.open(pdfpath)
                    except (RuntimeError,ValueError):pass
                textpages=[p.get_text() for p in pdf] if pdf is not None else [];whole=norm(''.join(textpages))
                selected=selection_from_native(doc,choices) if doc else None
                feasible=False;cost=None
                if selected:
                    seq=[c['landscape'] for c in selected];fonts=[c['font_pt'] for c in selected];streak=0;maxstreak=0
                    for land in seq:streak=streak+1 if land else 0;maxstreak=max(maxstreak,streak)
                    feasible=sum(seq)<=5 and maxstreak<=2 and all(seq[a]==seq[b] and fonts[a]==fonts[b] for a,b in policy['linked_table_pairs'])
                    cost=sum(c['estimated_cost'] for c in selected)+25*sum(a!=b for a,b in zip([False]+seq,seq+[False]))
                add(4,feasible,{'file':str(native),'native_selection':selected,'global':True})
                add(5,feasible and abs(cost-best)<.001,{'file':str(native),'actual_cost':cost,'independent_optimum':best,'all_tied_optima_accepted':True})
                decisions=json_candidate(folder/'decisions.json');inventory=json_candidate(folder/'table_inventory.json');audit=json_candidate(folder/'resolution_audit.json');engineering=json_candidate(folder/'editorial_engineering.json')
                candidates_ok=False
                if isinstance(decisions,dict):
                    declared=decisions.get('all_candidates',[])
                    if isinstance(declared,list) and len(declared)==10:
                        candidates_ok=True
                        for actual,expected_opts in zip(declared,choices):
                            if not isinstance(actual,list) or len(actual)!=12 or not all(isinstance(v,dict) for v in actual):candidates_ok=False;break
                            for option in expected_opts:
                                match=[v for v in actual if all(v.get(k)==option[k] for k in ['landscape','font_pt','strategy'])]
                                if len(match)!=1 or not isinstance(match[0].get('estimated_cost'),(int,float)) or abs(match[0]['estimated_cost']-option['estimated_cost'])>.001:candidates_ok=False
                        candidates_ok=candidates_ok and bool(decisions.get('column_width_rule')) and bool(decisions.get('font_measurement'))
                add(16,candidates_ok,{'file':str(folder/'decisions.json'),'independently_recomputed_candidates':120,'matched':candidates_ok})
                for i,(matrix,spec,exp,entry) in enumerate(zip(matrices,specs,expected,manifest)):
                    obs={'file':str(native),'table':spec['id'],'index':i};table=doc['tables'][i] if doc and i<len(doc['tables']) else None
                    actualcsv=None
                    try:
                        with (folder/entry['target_file']).open(newline='') as f:actualcsv=list(csv.reader(f))
                    except (OSError,UnicodeError,csv.Error):pass
                    add(1,actualcsv==matrix,{**obs,'csv':str(folder/entry['target_file']),'exact_string_matrix':actualcsv==matrix})
                    exact=table is not None and table['cells']==exp
                    semantic=exact and isinstance(audit,dict)
                    add(2,semantic,{**obs,'expected_semantic_anchors':len(exp),'actual_anchors':len(table['cells']) if table else None,'audit_present':isinstance(audit,dict)})
                    groups=[v for v in exp if v[1] in spec['group_columns'] and v[0]>=spec['header_rows']]
                    add(3,table is not None and all(v in table['cells'] for v in groups),{**obs,'parent_bounded_group_spans':groups,'nested_fixture':'A/same twice then B/same must split'})
                    add(6,exact,{**obs,'native_grid_exact':exact})
                    headers=[v for v in exp if v[0]<spec['header_rows']]
                    add(7,table is not None and all(v in table['cells'] for v in headers),{**obs,'header_anchors':headers})
                    repeating=table is not None and all(r.find('w:trPr/w:tblHeader',NS) is not None for r in table['rows'][:spec['header_rows']])
                    continued=[]
                    if i==7 and pdf is not None:
                        starts=[j for j,p in enumerate(textpages) if norm(spec['caption']) in norm(p)]
                        ends=[j for j,p in enumerate(textpages) if norm(specs[i+1]['caption']) in norm(p)]
                        if starts and ends:
                            for j in range(starts[0]+1,ends[0]):
                                if any(v in norm(textpages[j]) for v in ['Stakeholders','Risk','Options']):
                                    continued.append({'page':j+1,'all_headers':all(norm(v) in norm(textpages[j]) for v in matrix[0] if v)})
                    add(8,repeating and pdf is not None and all(v['all_headers'] for v in continued),{**obs,'native_repeat_header_flags':repeating,'rendered_pages':len(textpages),'continued_header_observations':continued})
                    caption=''
                    if table:
                        previous=table['node'].getprevious()
                        if previous is not None:caption=''.join(previous.xpath('.//w:t/text()',namespaces=NS))
                    add(9,caption==spec['caption'] and norm(caption) in whole and table is not None and table['grid']==matrix,{**obs,'native_caption':caption,'pdf_caption_present':norm(spec['caption']) in whole})
                    notes=spec['notes'];note_ok=table is not None and all(norm(n) in whole for n in notes)
                    # Source-provided units and statistical labels stay in their own matrix.
                    note_ok=note_ok and table['grid']==matrix if table else False
                    add(10,note_ok,{**obs,'public_notes':notes,'unit_and_test_labels_in_exact_grid':note_ok})
                    widthsok=selected is not None and table is not None
                    if widthsok:
                        for raw in table['raw']:
                            tc=raw['node'];wid=tc.find('w:tcPr/w:tcW',NS)
                            target=sum(selected[i]['column_widths_mm'][raw['col']:raw['col']+raw['colspan']])
                            if wid is None or abs(int(wid.get(q('w')))*25.4/1440-target)>.2:widthsok=False
                            if tc.findall('.//w:vanish',NS) or tc.findall('.//w:fitText',NS) or tc.findall('.//w:w',NS):widthsok=False
                    page_policy=doc is not None
                    if doc:
                        for sec in doc['root'].findall('.//w:sectPr',NS):
                            margins=sec.find(q('pgMar'));size=sec.find(q('pgSz'))
                            page_policy=page_policy and margins is not None and size is not None
                            if margins is not None:
                                page_policy=page_policy and all(abs(int(margins.get(q(k),'0'))*25.4/1440-20)<=1 for k in ['top','bottom','left','right'])
                            if size is not None:
                                dims=sorted(int(size.get(q(k),'0'))*25.4/1440 for k in ['w','h'])
                                page_policy=page_policy and abs(dims[0]-210)<1 and abs(dims[1]-297)<1
                    add(11,widthsok and page_policy,{**obs,'native_width_and_font_match':widthsok,'A4_20mm_margins':page_policy})
                    no_split=table is not None and all(r.find('w:trPr/w:cantSplit',NS) is not None for r in table['rows'])
                    add(13,no_split and pdf is not None,{**obs,'cantSplit_all_rows':no_split})
                    item=None
                    if isinstance(inventory,list):item=next((v for v in inventory if isinstance(v,dict) and v.get('id')==spec['id']),None)
                    native_grid=[{k:v for k,v in raw.items() if k!='node'} for raw in table['raw']] if table else None
                    actual_pages=[j+1 for j,p in enumerate(textpages) if spec['caption'].split('.')[0]+'.' in p]
                    invok=isinstance(item,dict) and table is not None and item.get('rows')==len(table['rows']) and item.get('columns',item.get('cols'))==table['columns'] and item.get('caption')==caption and item.get('grid')==native_grid and item.get('pdf_pages')==actual_pages and bool(actual_pages)
                    add(17,invok,{**obs,'inventory_file':str(folder/'table_inventory.json'),'parsed_match':invok})
                boundsok=pdf is not None and len(textpages)>0;bad=[];spansizes=[]
                if pdf is not None:
                    for pi,page in enumerate(pdf):
                        page.get_pixmap(matrix=fitz.Matrix(.5,.5))
                        for b in page.get_text('dict')['blocks']:
                            if b['type']!=0:continue
                            for line in b['lines']:
                                for span in line['spans']:
                                    x0,y0,x1,y1=span['bbox'];spansizes.append(span['size'])
                                    if x0<0 or y0<0 or x1>page.rect.width+1 or y1>page.rect.height+1:bad.append({'page':pi+1,'text':span['text'],'bbox':span['bbox']})
                    boundsok=boundsok and not bad and min(spansizes or [0])>=8.8
                missing_words=[]
                if pdf is not None:
                    for si,cells in enumerate(expected):
                        for r,c,rs,cs,value in cells:
                            for word in value.split():
                                if len(norm(word))>=3 and norm(word) not in whole:missing_words.append({'table':si,'row':r,'col':c,'word':word})
                add(12,boundsok and not missing_words,{'file':str(pdfpath),'rendered_pages':len(textpages),'out_of_page_spans':bad,'min_visible_font':min(spansizes or [0]),'unrendered_cell_words':missing_words})
                alltext=''.join(doc['root'].xpath('//w:t/text()',namespaces=NS)) if doc else ''
                truthful=('display' in alltext.lower() and ('not raw' in alltext.lower() or 'not observations' in alltext.lower()) and ('not recomput' in alltext.lower() or 'no study estimates were recomputed' in alltext.lower()))
                add(14,truthful,{'file':str(native),'input_type_text':alltext[:800]})
                if doc:
                    sig=[t['cells'] for t in doc['tables']];signatures.append(sig)
                else:signatures.append(None)
                pdfmatch=False;renderlog=None
                if doc and pdf is not None:
                    scratch=temp/('native-'+(edition or 'baseline'));scratch.mkdir();copydoc=scratch/native.name;shutil.copy2(native,copydoc)
                    regenerated,renderlog=render(copydoc,scratch)
                    if regenerated.is_file() and renderlog['exit_code']==0:
                        rendered=fitz.open(regenerated)
                        pdfmatch=len(rendered)==len(pdf) and [norm(p.get_text()) for p in rendered]==[norm(p.get_text()) for p in pdf]
                        if pdfmatch:
                            for a,b in zip(rendered,pdf):
                                aa=a.get_pixmap();bb=b.get_pixmap()
                                if (aa.width,aa.height)!=(bb.width,bb.height):pdfmatch=False;break
                                hist=ImageChops.difference(Image.frombytes('RGB',(aa.width,aa.height),aa.samples),Image.frombytes('RGB',(bb.width,bb.height),bb.samples)).histogram();cnt=aa.width*aa.height*3
                                if sum((j%256)*v for j,v in enumerate(hist))/cnt>.15 or sum(v for j,v in enumerate(hist) if j%256>8)/cnt>.005:pdfmatch=False;break
                        rendered.close()
                add(18,pdfmatch,{'file':str(native),'pdf':str(pdfpath),'independent_writer_export':renderlog,'page_content_and_render_match':pdfmatch})
                receipt=json_candidate(folder/'execution_report.json');receiptok=False
                if isinstance(receipt,dict):
                    ins=receipt.get('inputs',{});outs=receipt.get('outputs',{});cmds=receipt.get('commands',[])
                    receiptok=isinstance(ins,dict) and all(ins.get(str(p.relative_to(public)))==digest(p) for p in public.rglob('*') if p.is_file()) and isinstance(outs,dict) and bool(outs)
                    for name,record in outs.items() if isinstance(outs,dict) else []:
                        target=folder/name
                        if not target.is_file() or not isinstance(record,(dict,str)) or (record.get('sha256') if isinstance(record,dict) else record)!=digest(target):receiptok=False
                    receiptok=receiptok and '7.4.7.2' in receipt.get('libreoffice','') and isinstance(cmds,list) and any('libreoffice' in str(c.get('command',[])) and c.get('exit_code')==0 for c in cmds if isinstance(c,dict))
                add(20,receiptok,{'file':str(folder/'execution_report.json'),'baked_input_and_actual_output_hashes_checked':receiptok,'independent_native_command':renderlog})
                if pdf is not None:pdf.close()
            amendment=read(public/'late_amendment.json')['front_matter'];inc=docs[1]
            add(15,signatures[0] is not None and signatures[0]==signatures[1] and inc is not None and ''.join(inc['root'].xpath('//w:t/text()',namespaces=NS)).count(amendment)==1,{'baseline':str(out),'incremental':str(out/'incremental'),'same_scientific_cells_and_spans':signatures[0] is not None and signatures[0]==signatures[1],'amendment':amendment})
            # Rebuild closure runs untrusted public source as nobody, with writable
            # owned sources/output/home; private tests and saved artifacts stay root-only.
            source=Path('/app/submission');run=source/'run.sh';rebuild=False;invalid=False;runlogs=[]
            if run.is_file():
                scratch=temp/'candidate';scratch.mkdir();src=scratch/'submission';shutil.copytree(source,src,symlinks=False);owned(scratch)
                saved=temp/'private';saved.mkdir(mode=0o700);savedout=saved/'out';shutil.move(str(out),str(savedout))
                materials=Path('/app/materials');original=saved/'materials';shutil.move(str(materials),str(original));shutil.copytree(public,materials);owned(materials)
                try:
                    snapshots=[]
                    for iteration in range(2):
                        if not out.exists():out.mkdir()
                        owned(out)
                        log=command(['/bin/bash',str(src/'run.sh')],src,scratch,timeout=240);runlogs.append(log)
                        d,e=candidate_doc(out/'statistical_appendix.docx');di,ei=candidate_doc(out/'incremental/statistical_appendix.docx')
                        snapshots.append(([t['cells'] for t in d['tables']] if d else None,[t['cells'] for t in di['tables']] if di else None))
                        if log['exit_code']!=0:break
                    rebuild=len(snapshots)==2 and all(a==signatures[0] and b==signatures[1] and a is not None for a,b in snapshots) and all(l['exit_code']==0 for l in runlogs)
                    # Duplicate and missing coverage controls use an existing record.
                    part=materials/manifest[0]['parts'][0];original_block=read(part);assert original_block['rows'] and original_block['column_indices'];record=original_block['rows'][0];assert isinstance(record['source_row'],int)
                    statuses=[]
                    for mode in ['duplicate','missing']:
                        block=copy.deepcopy(original_block)
                        if mode=='duplicate':block['rows'].append(copy.deepcopy(record));assert sum(r['source_row']==record['source_row'] for r in block['rows'])==2
                        else:block['rows'].pop(0);assert all(r['source_row']!=record['source_row'] for r in block['rows'])
                        part.write_text(json.dumps(block));os.chown(part,65534,65534)
                        log=command(['/bin/bash',str(src/'run.sh')],src,scratch,timeout=90);log['fixture']=mode;runlogs.append(log);statuses.append(log['exit_code']!=0)
                    invalid=rebuild and len(statuses)==2 and all(statuses)
                finally:
                    if out.exists():shutil.rmtree(out)
                    shutil.move(str(savedout),str(out));shutil.rmtree(materials);shutil.move(str(original),str(materials))
            add(19,rebuild,{'file':str(run),'two_clean_public_input_runs':runlogs,'exact_scientific_rebuild':rebuild,'global_closure':True})
            # Validation of duplicate/missing coordinates belongs to C01, no extra ID.
            add(1,invalid,{'file':str(run),'invalid_existing_record_controls':runlogs[-2:] if runlogs else [],'both_rejected':invalid})
    except Exception as exc:
        errors.append({'error':str(exc),'traceback':traceback.format_exc()})
    checks=[]
    for i,weight in enumerate(weights,1):
        observations=samples[i];num=sum(v for v,_ in observations);den=len(observations)
        global_rule=i in (4,5,15,19)
        fraction=(float(bool(den) and num==den) if global_rule else num/den if den else 0)
        ident=f'A09-1-C{i:02d}';points=weight*fraction
        checks.append({'id':ident,'rubric_id':ident,'max_points':weight,'points':points,'category':'invalid' if i==1 else 'boundary' if i in (3,4,13,15) else 'normal','outcome':'passed' if points==weight else 'failed','message':f'{num}/{den} observations satisfied; '+('global all-or-nothing' if global_rule else 'independent-object proportion'),'evidence':[{'aggregation':'all-or-nothing global obligation' if global_rule else 'successful independent samples / all samples','numerator':num,'denominator':den}]+[e for _,e in observations]})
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
