"""Independent source-derived checks for the fixed twenty public criteria.
No solution imports. Candidate processes run only as UID 65534 in public scratch.
"""
from pathlib import Path
from collections import Counter, defaultdict
import hashlib
import json
import math
import os
import posixpath
import re
import shutil
import subprocess
import tempfile
import traceback
import unicodedata
import zipfile
from lxml import etree as ET
from docx import Document
import fitz
from verifier_runtime import CandidateFailure, candidate_json, run_candidate

INPUT = Path('/tests/inputs')
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
NS = {'w': W, 'm': M, 'r': R, 'a': 'http://schemas.openxmlformats.org/drawingml/2006/main', 'wp': 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'}
WEIGHTS = [8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]
PARSER = ET.XMLParser(resolve_entities=False, no_network=True)


def xml(data):
    return ET.fromstring(data, PARSER)


def xp(node, path):
    return node.xpath(path, namespaces=NS)


def txt(node):
    return ''.join(xp(node, './/w:t/text()'))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canon(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s)).replace('\u00ad', '')


def identity(s):
    return re.sub(r'[^\w]+', ' ', unicodedata.normalize('NFKC', re.sub(r'^\s*\d+\s*[.]\s*', '', s)).casefold()).strip()


def table_signature(table):
    return (len(xp(table, './w:tblGrid/w:gridCol')), tuple(tuple((txt(cell), tuple(xp(cell, './w:tcPr/w:gridSpan/@w:val')), tuple(xp(cell, './w:tcPr/w:vMerge/@w:val')), bool(xp(cell, './w:tcPr/w:vMerge'))) for cell in xp(row, './w:tc')) for row in xp(table, './w:tr')))


def math_signature(node):
    # Formatting, line wrapping and transparent containers do not change meaning.
    name = ET.QName(node).localname
    if name.endswith('Pr') or name in ('ctrlPr', 'rPr'): return None
    if name == 't': return ('token', node.text or '')
    children = tuple(y for y in (math_signature(c) for c in node) if y is not None)
    return (name, children)


def semantics(p):
    ans=[]
    for run in xp(p, './/w:r'):
        t=txt(run)
        for prop in ('b','i','vertAlign'):
            values=xp(run, './w:rPr/w:'+prop)
            if values and t:
                value=values[0].get('{'+W+'}val', 'true')
                if value not in ('0','false','off'): ans.append((t,prop,value))
    return ans


class Native:
    def __init__(self, path):
        self.path=Path(path)
        try:
            with zipfile.ZipFile(path) as z:
                if sum(i.file_size for i in z.infolist()) > 60_000_000: raise CandidateFailure('DOCX uncompressed size exceeds safe inspection limit')
                self.files={n:z.read(n) for n in z.namelist()}
            self.root=xml(self.files['word/document.xml'])
            self.body=xp(self.root, './w:body')[0]
            self.paras=xp(self.body, './w:p')
            self.texts=[txt(p) for p in self.paras]
            self.tables=xp(self.body, './w:tbl')
            self.math=xp(self.body, './/m:oMath')
            self.rels={r.get('Id'):r for r in xml(self.files['word/_rels/document.xml.rels'])}
            self.ref_start=next((i for i,t in enumerate(self.texts) if t.strip()=='References'), len(self.paras))
            self.references=[(i,t) for i,t in enumerate(self.texts) if i>self.ref_start and re.match(r'^\s*\d+\.\s',t)]
            self.images=[]
            for index,p in enumerate(self.paras):
                for b in xp(p, './/a:blip'):
                    rid=b.get('{'+R+'}embed'); rel=self.rels.get(rid)
                    blob=None
                    if rel is not None and rel.get('Target'):
                        name=posixpath.normpath(posixpath.join('word', rel.get('Target'))).lstrip('/')
                        blob=self.files.get(name)
                    near=next((self.texts[j] for j in range(index+1,len(self.texts)) if self.texts[j].strip()), '')
                    self.images.append((hashlib.sha256(blob).hexdigest() if blob is not None else 'UNRESOLVED_IMAGE:'+str(rid),near))
            note_rels=[r for r in self.rels.values() if r.get('Type','').endswith('/footnotes')]
            self.notes=[]; self.note_ids=[]; self.note_closure=False
            if note_rels:
                try:
                    name=posixpath.normpath(posixpath.join('word', note_rels[0].get('Target',''))).lstrip('/')
                    note_root=xml(self.files[name]); note_nodes=xp(note_root,'./w:footnote')
                    notes={n.get('{'+W+'}id'):n for n in note_nodes if n.get('{'+W+'}type') not in ('separator','continuationSeparator')}
                    for p in self.paras:
                        for n in xp(p,'.//w:footnoteReference'):
                            ident=n.get('{'+W+'}id'); self.note_ids.append(ident)
                            node=notes.get(ident)
                            self.notes.append((txt(p),txt(node) if node is not None else 'MISSING_NATIVE_NOTE',tuple(xp(node,'.//m:t/text()')) if node is not None else ()))
                    self.note_closure=(len(note_rels)==1 and len(notes)==len(self.note_ids)==len(set(self.note_ids)) and set(notes)==set(self.note_ids) and all(int(i)>0 for i in self.note_ids) and len(notes)==len([n for n in note_nodes if n.get('{'+W+'}type') not in ('separator','continuationSeparator')]))
                except (KeyError,ValueError,ET.XMLSyntaxError):
                    self.note_closure=False
            self.signature=(tuple(self.texts),tuple(table_signature(t) for t in self.tables),tuple(math_signature(t) for t in self.math),tuple(self.images),tuple(self.notes))
        except CandidateFailure: raise
        except (OSError,KeyError,ValueError,IndexError,zipfile.BadZipFile,ET.XMLSyntaxError) as exc:
            raise CandidateFailure('Invalid native DOCX '+str(path)+': '+str(exc)) from exc


def json_nodes(x):
    yield x
    if isinstance(x, dict):
        for v in x.values(): yield from json_nodes(v)
    elif isinstance(x, list):
        for v in x: yield from json_nodes(v)


def report_text(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True)


def effective_bool(p, name):
    value=xp(p,'./w:pPr/w:'+name)
    return bool(value) and value[0].get('{'+W+'}val','true') not in ('false','0','off')


def public_dir(path, owned=False):
    path=Path(path)
    for base, dirs, files in os.walk(path):
        os.chmod(base,0o777 if owned else 0o755)
        if owned: os.chown(base,65534,65534)
        for name in files:
            p=Path(base)/name
            if p.is_symlink(): raise CandidateFailure('Symlink not allowed in submitted source')
            os.chmod(p,0o755 if owned else 0o444)
            if owned: os.chown(p,65534,65534)


def child_env(home):
    return {'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8','HOME':str(home),'TMPDIR':str(home),'PYTHONPATH':'/opt/pdf-engine','PYTHONDONTWRITEBYTECODE':'1','SAL_USE_VCLPLUGIN':'svp'}


def render(path, scratch):
    scratch.mkdir(); os.chmod(scratch,0o777)
    source=scratch/'current.docx'; shutil.copyfile(path,source); source.chmod(0o444)
    profile=scratch/'profile'; dest=scratch/'rendered'; dest.mkdir(mode=0o777); os.chmod(dest,0o777)
    command=['libreoffice','-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"},"ExportBookmarks":{"type":"boolean","value":"true"}}','--outdir',str(dest),str(source)]
    result=run_candidate(command,timeout=70,cwd=scratch,env=child_env(scratch))
    pdf=dest/'current.pdf'
    if not pdf.is_file(): raise CandidateFailure('Writer did not open/export native artifact; '+result.stdout[-1000:]+result.stderr[-1000:])
    return pdf, {'command':command,'exit_code':result.returncode,'stdout':result.stdout[-1500:],'stderr':result.stderr[-1500:]}


def pdf_info(path):
    try:
        if not Path(path).is_file():raise CandidateFailure('PDF missing: '+str(path))
        d=fitz.open(path)
        pages=[]; spans=[]; bad=[]; boxes=[]; images=[]
        for pi,page in enumerate(d):
            pages.append(canon(page.get_text()))
            images.append(tuple(sorted(page.get_image_info(hashes=True)[i]['digest'].hex() for i in range(len(page.get_image_info(hashes=True))))))
            line_boxes=[]
            for block in page.get_text('dict')['blocks']:
                if block['type']!=0: continue
                for line in block['lines']:
                    if not line['spans']: continue
                    content=''.join(s['text'] for s in line['spans'])
                    rect=fitz.Rect(line['bbox'])
                    if content.strip(): line_boxes.append((rect,content))
                    for s in line['spans']:
                        r=fitz.Rect(s['bbox']); spans.append((pi+1,s['text'],s['size'],s['font'],tuple(r)))
                        if not all(math.isfinite(v) for v in r) or r.x0 < -1 or r.y0 < -1 or r.x1>page.rect.width+1 or r.y1>page.rect.height+1:
                            bad.append((pi+1, s['text'],tuple(r)))
            # Separate lines may share a baseline (table columns), but not ink area.
            for i,(a,ta) in enumerate(line_boxes):
                for b,tb in line_boxes[i+1:]:
                    inter=a&b
                    if inter.width>2 and inter.height>min(a.height,b.height)*.72 and inter.get_area()>min(a.get_area(),b.get_area())*.5:
                        bad.append((pi+1,'overlap',ta[:50],tb[:50]))
            boxes.append((round(page.rect.width,1),round(page.rect.height,1),len(page.get_images())))
            page.get_pixmap(matrix=fitz.Matrix(.3,.3),alpha=False)  # real page rasterization, not a screenshot-only verdict
        d.close()
        if not pages or not ''.join(pages): raise CandidateFailure('PDF has no searchable content')
        return {'pages':pages,'spans':spans,'bad':bad,'boxes':boxes,'images':images}
    except CandidateFailure: raise
    except (OSError,ValueError,RuntimeError) as exc: raise CandidateFailure('Missing/malformed PDF '+str(path)+': '+str(exc)) from exc


def corresponding_pdf(a,b):
    if any(a[key]!=b[key] for key in ('pages','boxes','images')) or len(a['spans'])!=len(b['spans']):return False
    return all(x[:2]==y[:2] and abs(x[2]-y[2])<=.2 and all(abs(p-q)<=.75 for p,q in zip(x[4],y[4])) for x,y in zip(a['spans'],b['spans']))

def anchored_annotations(native, note_values, wanted):
    """Match each editorial paragraph to an adjacent approved host, either side.

    Assignment is global: identical note text cannot satisfy two different hosts.
    This accepts equivalent before/after anchor layout, not a private insertion rule.
    """
    slots=list(wanted.elements()); edges=[]; items=[]
    for pi,value in enumerate(native.texts):
        if value not in note_values:continue
        before=next((t for t in reversed(native.texts[:pi]) if t.strip() and t not in note_values),'')
        after=next((t for t in native.texts[pi+1:] if t.strip() and t not in note_values),'')
        items.append((value,before,after))
        edges.append([j for j,(host,v) in enumerate(slots) if value==v and host in (before,after)])
    assigned={}
    def augment(i,seen):
        for j in edges[i]:
            if j in seen:continue
            seen.add(j)
            if j not in assigned or augment(assigned[j],seen):assigned[j]=i;return True
        return False
    for i in range(len(items)):augment(i,set())
    result=Counter(slots[j] for j in assigned)
    used=set(assigned.values())
    for i,(v,before,after) in enumerate(items):
        if i not in used:result[('UNMATCHED ANNOTATION: '+before[:50]+' / '+after[:50],v)]+=1
    return result

def style_samples(path, scientific_body):
    try: d=Document(path)
    except (OSError,ValueError,KeyError,zipfile.BadZipFile) as exc: raise CandidateFailure('Cannot parse styles: '+str(exc)) from exc
    samples=[]
    for si,s in enumerate(d.sections):
        if s.page_width is None or s.page_height is None or any(v is None for v in (s.top_margin,s.bottom_margin,s.left_margin,s.right_margin)):
            samples.append((False,f'section {si}: required page/margin geometry missing'));continue
        dims=(s.page_width.mm,s.page_height.mm)
        margins=[s.top_margin.mm,s.bottom_margin.mm,s.left_margin.mm,s.right_margin.mm]
        samples.append((abs(dims[0]-210)<=1 and abs(dims[1]-297)<=1 and all(abs(v-28)<=1 for v in margins) and bool(s._sectPr.xpath('./w:lnNumType')),f'section {si}: page={dims}, margins={margins}, line_numbers={bool(s._sectPr.xpath("./w:lnNumType"))}'))
    def inherited(run,attr):
        val=getattr(run.font,attr)
        if val is not None:return val
        st=run.style
        seen=set()
        while st is not None and st.style_id not in seen:
            seen.add(st.style_id);val=getattr(st.font,attr)
            if val is not None:return val
            st=st.base_style
        st=run._parent.style;seen=set()
        while st is not None and st.style_id not in seen:
            seen.add(st.style_id);val=getattr(st.font,attr)
            if val is not None:return val
            st=st.base_style
        return None
    normal=0;bad=[]
    for pi,p in enumerate(d.paragraphs):
        if not p.text.strip() or (p.style.name!='Normal' and p.text not in scientific_body):continue
        normal+=1
        spacing=p.paragraph_format.line_spacing
        if spacing is None:spacing=p.style.paragraph_format.line_spacing
        good=spacing is not None and abs(float(spacing)-2)<.01
        for r in p.runs:
            if not r.text.strip():continue
            size=inherited(r,'size');name=inherited(r,'name')
            good=good and size is not None and abs(size.pt-12)<=.2 and name=='DejaVu Serif'
        if not good:bad.append(pi)
    samples.append((normal>0 and not bad,f'body paragraphs {normal}; wrong effective font/size/spacing at {bad[:12]}'))
    sizes=[];small=[]
    for ti,t in enumerate(d.tables):
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    for r in p.runs:
                        if r.text.strip():
                            size=inherited(r,'size');sizes.append(size.pt if size else 0)
                            if size is None or size.pt<8.99:small.append(ti)
    samples.append((bool(sizes) and not small,f'table font minimum={min(sizes) if sizes else None}; small table indexes={sorted(set(small))}'))
    return samples


def _evaluate_original(output_dir):
    checks=[];errors=[];samples=defaultdict(list)
    def add(i,ok,detail):samples[i].append((bool(ok),str(detail)))
    def load(path):
        try:return Native(path)
        except CandidateFailure as exc:return str(exc)
    try:
        plan=json.loads((INPUT/'work_order.json').read_text())
        order=json.loads((INPUT/'editorial_sequence.json').read_text())['order']
        amendments=json.loads((INPUT/'late_amendment.json').read_text())
        transactions=json.loads((INPUT/'editor_transactions.json').read_text())['transactions']
        source=[Native(INPUT/f) for f in order]  # exceptions here are verifier fixture errors
        assert sum(len(s.tables) for s in source)==6
        assert sum(len(s.notes) for s in source)==6 and all(len(s.note_ids)==2 for s in source)
        assert set(source[0].note_ids)==set(source[1].note_ids)==set(source[2].note_ids), 'collision fixture did not reach local ID collision'
        expected_body=[t for s in source for t in s.texts[:s.ref_start] if t.strip()]
        source_body_texts={p.text for file in order for p in Document(INPUT/file).paragraphs if p.style.name in ('Normal','Body Text','First Paragraph','Body Text 2','Body Text 3') and p.text.strip()}
        expected_refs={identity(t):t for s in source for _,t in s.references}
        assert len(expected_refs)>0 and sum(len(s.references) for s in source)>len(expected_refs), 'duplicate bibliography fixture absent'
        expected_tables=[table_signature(t) for s in source for t in s.tables]
        expected_math=[math_signature(t) for s in source for t in s.math]
        expected_images=[x for s in source for x in s.images]
        expected_notes=[x for s in source for x in s.notes]
        grouped=defaultdict(list)
        for t in transactions:grouped[(t['file'],t['anchor']['prefix'],t['field'])].append(t)
        decisions=[]
        for key,rows in grouped.items():
            s=source[order.index(key[0])];matches=[p for p in s.paras if txt(p).startswith(key[1])]
            assert len(matches)==1, 'source transaction fixture anchor not unique: '+str(key)
            valid=[t for t in rows if t['review_state']=='approved']
            rank=max((t['authority'] for t in valid),default=-1)
            top=[t for t in valid if t['authority']==rank]
            values={json.dumps(t['value'],sort_keys=True) for t in top}
            conflict=len(values)>1
            value=top[0]['value'] if len(values)==1 else None
            decisions.append({'key':key,'rows':rows,'top':top,'value':value,'conflict':conflict,'host':txt(matches[0]),'base':effective_bool(matches[0],{'keep_with_next':'keepNext','page_break_before':'pageBreakBefore'}.get(key[2],'keepNext'))})
        assert sum(d['conflict'] for d in decisions)==3, 'tie fixture mismatch'
        note_values={t['value'] for t in transactions if t['field']=='editorial_note'}
        wanted_notes=Counter((d['host'],d['value']) for d in decisions if d['key'][2]=='editorial_note' and d['value'] is not None)
        assert len(wanted_notes)==6 and len({v for _,v in wanted_notes})==1, 'same-text distinct-anchor fixture absent'
        out=Path('/app/out')
        delivered=[load(out/'merged.docx'),load(out/'incremental/merged.docx')]
        reports=[]
        for folder in (out,out/'incremental'):
            rep={}
            for name in ('merge_report','execution_report','decisions','resolution_audit','editorial_engineering'):
                try:rep[name]=candidate_json(folder/(name+'.json'))
                except CandidateFailure as exc:rep[name]={'_invalid':str(exc)}
            reports.append(rep)
        with tempfile.TemporaryDirectory(prefix='a02-private-') as temp:
            root=Path(temp);root.chmod(0o755)
            # Native Writer reopening and layout validation of each delivered variant.
            for vi,native in enumerate(delivered):
                label='baseline' if vi==0 else 'incremental'
                rep=reports[vi];audit=report_text(rep['resolution_audit']); dec=report_text(rep['decisions'])
                if isinstance(native,str):
                    for i in range(1,19):add(i,False,label+': '+native)
                    add(20,False,label+': native output unavailable')
                    continue
                body=[t for t in native.texts[:native.ref_start] if t.strip() and t not in note_values and t!=amendments['front_matter']]
                add(1,body==expected_body,f'{label} body paragraph sequence expected={len(expected_body)}, actual={len(body)}; first difference='+str(next((i for i,(a,b) in enumerate(zip(body,expected_body)) if a!=b),None)))
                found=Counter(identity(t) for _,t in native.references)
                add(2,found==Counter({k:1 for k in expected_refs}),f'{label} full citation identities {len(found)}/{len(expected_refs)}; duplicate counts={[v for v in found.values() if v!=1]}')
                for index,want in enumerate(expected_images):
                    add(3,index<len(native.images) and native.images[index]==want,f'{label} image {index}: expected hash/caption={want}; actual={native.images[index] if index<len(native.images) else None}')
                if len(native.images)!=len(expected_images):add(3,False,label+': unexpected image count')
                add(4,native.note_closure and Counter(native.notes)==Counter(expected_notes),f'{label} footnote hosts/content and global closure: ids={native.note_ids}, expected six anchor-note pairs, actual={len(native.notes)}')
                observed_notes=anchored_annotations(native,note_values,wanted_notes)
                for d in decisions:
                    field=d['key'][2];host=d['host'];indices=[i for i,t in enumerate(native.texts) if t==host]
                    if field=='editorial_note':
                        got=[(v,n) for (h,v),n in observed_notes.items() if h==host]
                        ok=(got==[] if d['value'] is None else got==[(d['value'],1)])
                    else:
                        xmlname={'keep_with_next':'keepNext','page_break_before':'pageBreakBefore'}[field]
                        want=d['base'] if d['conflict'] or d['value'] is None else d['value']
                        ok=len(indices)==1 and type(want) is bool and effective_bool(native.paras[indices[0]],xmlname)==want
                    evidence=f'{label} {d["key"]}: expected={d["value"]}, conflict={d["conflict"]}, matching hosts={indices}, actual property/annotation correct={ok}'
                    if any(t['review_state']!='approved' for t in d['rows']):add(5,ok,evidence)
                    if not d['conflict']:add(6,ok,evidence)
                    if d['conflict']:
                        recorded=any(all(t['id'] in report_text(n) for t in d['top']) and (d['key'][1] in report_text(n)) for n in json_nodes(rep['resolution_audit']) if isinstance(n,dict))
                        add(7,ok and recorded,evidence+'; audit tie IDs/anchor='+str(recorded))
                    if field!='editorial_note' and any(x['host']==host and x['conflict'] for x in decisions):add(8,ok,evidence)
                for ti,want in enumerate(expected_tables):
                    add(9,ti<len(native.tables) and table_signature(native.tables[ti])==want,f'{label} native table {ti} grid/cell strings/merged-cell topology')
                add(9,native.note_closure and Counter(native.notes)==Counter(expected_notes),label+': complete native note relationship conservation')
                if len(native.tables)!=len(expected_tables):add(9,False,label+': unexpected table count')
                add(10,[math_signature(n) for n in native.math]==expected_math,f'{label} ordered native OMML semantic trees {len(native.math)}/{len(expected_math)}')
                scientific=Counter(expected_body+[v for v in expected_refs.values()])
                actual=Counter(t for t in native.texts if t.strip() and t not in note_values and t!=amendments['front_matter'] and t!='References')
                allowed=Counter(t for t in expected_body if t!='References');allowed.update(expected_refs.values())
                add(11,actual==allowed,label+': all scientific paragraph strings unchanged; editorial paragraphs separate; unexpected='+str(list((actual-allowed).items())[:3]))
                add(12,observed_notes==wanted_notes,f'{label}: anchor-local annotation multiplicities {sum(observed_notes.values())}/{sum(wanted_notes.values())}; wrong pairs={list((observed_notes-wanted_notes).items())[:3]}')
                try:
                    for ok,detail in style_samples(native.path,source_body_texts):add(13,ok,label+': '+detail)
                except CandidateFailure as exc:add(13,False,label+': '+str(exc))
                for s in source:
                    for p in s.paras:
                        if not semantics(p):continue
                        matches=[q for q in native.paras if txt(q)==txt(p)]
                        add(13,bool(matches) and all(item in semantics(matches[0]) for item in semantics(p)),label+': inline bold/italic/superscript at '+txt(p)[:60])
                labels={int(re.match(r'^\s*(\d+)',t).group(1)):identity(t) for _,t in native.references}
                expected_labels={int(re.match(r'^\s*(\d+)',t).group(1)):identity(t) for s in source for _,t in s.references}
                cited=[t for t in expected_body if re.search(r'\[\d|\b(?:Table|Fig)\s*\d',t)]
                add(14,labels==expected_labels and all(native.texts.count(t)==expected_body.count(t) for t in cited) and native.images==expected_images,f'{label}: citation label-to-identity mapping={len(labels)}/{len(expected_labels)}, cross-referencing paragraphs={len(cited)}, figure-caption map checked')
                merge=report_text(rep['merge_report']);engineering=rep['editorial_engineering'];eng=report_text(engineering)
                remaps=[]
                for s,file in zip(source,order):
                    for host,note,_ in s.notes:
                        found_notes=[(ident,n) for ident,n in zip(native.note_ids,native.notes) if n[0]==host and n[1]==note]
                        old=next((ident for ident,n in zip(s.note_ids,s.notes) if n[0]==host),None)
                        found_record=bool(found_notes) and any(file in report_text(n) and host[:60] in report_text(n) and str(old) in report_text(n) and str(found_notes[0][0]) in report_text(n) for n in json_nodes(engineering) if isinstance(n,dict))
                        remaps.append(found_record)
                add(17,all(t['id'] in audit for t in transactions) and all(d['key'][1] in dec for d in decisions) and all(remaps) and all(f in merge for f in order) and all(word in merge.lower() for word in ('image','table','math','reference')) and 'footnote' in eng.lower() and 'relationship' in eng.lower(),f'{label}: source transaction IDs {sum(t["id"] in audit for t in transactions)}/{len(transactions)}, remap evidence {sum(remaps)}/6, reports parsed')
                try:
                    fresh,receipt=render(native.path,root/('render-'+str(vi)))
                    pdf=pdf_info(native.path.with_suffix('.pdf')); reopened=pdf_info(fresh)
                    add(18,corresponding_pdf(pdf,reopened),f'{label}: fresh Writer reopen/export {receipt}; delivered pages={len(pdf["pages"])}, reopened pages={len(reopened["pages"])}; page text, decoded image digests, text geometry and page boxes compared')
                    alltext=''.join(pdf['pages'])
                    visible=[]
                    for table in native.tables:
                        for cell in xp(table,'.//w:tc'):
                            value=canon(txt(cell))
                            if value:visible.append(value in alltext)
                    captions=[t for t in native.texts if re.match(r'^(Table\s*\d+\.|Fig\s*\d+\.)',t)]
                    visible.extend(canon(t) in alltext for t in captions)
                    add(16,not pdf['bad'] and all(visible),f'{label}: {len(pdf["pages"])} rasterized/searchable pages; table cells/captions visible {sum(visible)}/{len(visible)}; geometry faults={pdf["bad"][:10]}')
                except CandidateFailure as exc:
                    add(18,False,label+': '+str(exc));add(16,False,label+': '+str(exc))
                execution=rep['execution_report'];et=report_text(execution)
                input_hashes={str(p.relative_to(INPUT)):sha(p) for p in INPUT.rglob('*') if p.is_file()}
                add(20,plan['doi'] in et and all(h in et for h in input_hashes.values()) and '7.4.7.2' in et and 'libreoffice' in et and sha(native.path) in et and native.path.with_suffix('.pdf').is_file() and sha(native.path.with_suffix('.pdf')) in et,f'{label}: DOI, all {len(input_hashes)} actual input hashes, Writer version/command, current DOCX/PDF hashes checked')
            if all(isinstance(n,Native) for n in delivered):
                a,b=delivered
                expected_incremental=list(a.texts);expected_incremental.insert(0,amendments['front_matter'])
                add(15,b.texts==expected_incremental and b.signature[1:]==a.signature[1:],f'incremental versus baseline: paragraphs {len(b.texts)}={len(a.texts)}+1; table/math/image/footnote conservation checked globally')
            else:add(15,False,'one or both native variants missing')
            # Actual public entry point on normal and empty-output boundary inputs.
            submission=Path('/app/submission');run=submission/'run.sh'
            if run.is_file():
                work=root/'public-execution';work.mkdir();work.chmod(0o755)
                code=work/'source';shutil.copytree(submission,code,symlinks=False);public_dir(code,owned=True)
                materials=work/'materials';shutil.copytree(INPUT,materials);public_dir(materials)
                home=work/'home';home.mkdir();home.chmod(0o777)
                previous=None
                for ri,category in enumerate(('normal','boundary')):
                    target=work/('clean-output-'+str(ri));target.mkdir();target.chmod(0o777)
                    before={str(p.relative_to(materials)):sha(p) for p in materials.rglob('*') if p.is_file()}
                    command=['/bin/bash',str(code/'run.sh'),str(materials),str(target)]
                    try:
                        assert not list(target.iterdir()), 'rebuild fixture is not empty'
                        result=run_candidate(command,timeout=150,cwd=code,env=child_env(home))
                        rebuilt=[Native(target/'merged.docx'),Native(target/'incremental/merged.docx')]
                        sig=[n.signature for n in rebuilt]
                        expected=[n.signature if isinstance(n,Native) else None for n in delivered]
                        after={str(p.relative_to(materials)):sha(p) for p in materials.rglob('*') if p.is_file()}
                        pdfs=[pdf_info(target/'merged.pdf'),pdf_info(target/'incremental/merged.pdf')]
                        delivered_pdfs=[pdf_info(out/'merged.pdf'),pdf_info(out/'incremental/merged.pdf')]
                        required=('merge_report.json','execution_report.json','decisions.json','resolution_audit.json','editorial_engineering.json')
                        rebuilt_reports=[candidate_json(folder/name) for folder in (target,target/'incremental') for name in required]
                        ok=sig==expected and before==after and (previous is None or previous==sig) and all(corresponding_pdf(p,q) for p,q in zip(pdfs,delivered_pdfs)) and all(isinstance(r,dict) and r for r in rebuilt_reports)
                        add(19,ok,f'{category} empty-output CLI {command}: exit={result.returncode}, stdout={result.stdout[-1000:]}, stderr={result.stderr[-1000:]}; native semantic signatures, PDFs and unchanged inputs compared')
                        checks.append({'id':'rebuild-'+category,'category':category,'outcome':'passed' if ok else 'failed','message':'Real submitted CLI clean-directory execution; native baseline and incremental signatures compared'})
                        previous=sig
                    except CandidateFailure as exc:
                        add(19,False,f'{category} CLI {command}: {exc}')
                        checks.append({'id':'rebuild-'+category,'category':category,'outcome':'failed','message':str(exc)})
                # Public missing-input invocation: it must not fabricate a complete output.
                invalid=work/'absent-materials';badout=work/'invalid-output';badout.mkdir();badout.chmod(0o777)
                try:
                    result=run_candidate(['/bin/bash',str(code/'run.sh'),str(invalid),str(badout)],timeout=20,cwd=code,env=child_env(home))
                    ok=not (badout/'merged.docx').exists()
                    message='Missing-input CLI returned '+str(result.returncode)+'; native output absent='+str(ok)
                except CandidateFailure as exc:
                    ok=not (badout/'merged.docx').exists();message='Missing-input CLI rejection: '+str(exc)
                checks.append({'id':'missing-input-negative','category':'invalid','outcome':'passed' if ok else 'failed','message':message})
            else:
                add(19,False,'/app/submission/run.sh absent')
                for cat in ('normal','boundary','invalid'):checks.append({'id':'entry-'+cat,'category':cat,'outcome':'failed','message':'Submitted public entry point missing'})
    except Exception:
        errors.append({'error':'Verifier fixture/checker infrastructure error', 'traceback':traceback.format_exc()})
    for index,weight in enumerate(WEIGHTS,1):
        rows=samples[index]
        if not rows:rows=[(False,'Required artifact/evidence unavailable')]
        numerator=sum(ok for ok,_ in rows); denominator=len(rows)
        # Fixed global closure/identity criteria are binary, object samples proportional.
        global_check=index in (1,2,4,7,10,11,12,14,15,17,19,20)
        ratio=float(numerator==denominator) if global_check else numerator/denominator
        points=weight*ratio;rid=f'A02-3-C{index:02d}'
        checks.append({'id':rid,'rubric_id':rid,'max_points':weight,'points':points,'category':'boundary' if index in (7,8,15,19) else 'normal','outcome':'passed' if points==weight else 'failed','message':f'{numerator}/{denominator} public obligation samples; '+('global all-or-nothing' if global_check else 'independent objects proportional'),'evidence':[f'Aggregation: {numerator}/{denominator}; '+('global closure all-or-nothing' if global_check else 'completed independent objects / all objects')]+[('PASS ' if ok else 'FAIL ')+detail for ok,detail in rows]})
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
