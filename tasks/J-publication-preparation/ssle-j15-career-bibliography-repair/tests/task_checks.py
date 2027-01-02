"""Independent public-input oracle; no reference implementation or golden outputs."""
from pathlib import Path
import json, re, unicodedata, hashlib, zipfile, tempfile, shutil, os, subprocess, traceback, collections, io
from lxml import etree as ET
from docx import Document
from docx.oxml.ns import qn
from PIL import Image
import fitz
from verifier_runtime import CandidateFailure, run_candidate, candidate_json

PUBLIC = Path('/tests/inputs')
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS = {'w': W, 'm': 'http://schemas.openxmlformats.org/officeDocument/2006/math'}
WEIGHTS = [8,8,8,8,6,6,6,6,5,5,5,5,4,4,4,4,2,2,2,2]


def norm(s):
    return ' '.join(unicodedata.normalize('NFKC', s).casefold().split())


def compact(s):
    return ''.join(unicodedata.normalize('NFKC', s).replace('\u00ad', '').split())


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ptext(p):
    return ''.join(p._p.xpath('.//w:t/text()'))


def reference_paragraphs(doc):
    active = False
    result = []
    for p in doc.paragraphs:
        if ptext(p).strip() == 'References':
            active = True
            continue
        if active and p.style.name.startswith('Heading'):
            break
        if active and ptext(p).strip():
            result.append(p)
    return result


def independent_assignment(edges):
    # Maximum bipartite matching, then remove each matched edge. If any such
    # removal still covers the entire left side the assignment is not unique.
    def match(banned=None):
        reverse = {}
        def augment(left, seen):
            for right in edges[left]:
                if (left, right) == banned or right in seen:
                    continue
                seen.add(right)
                if right not in reverse or augment(reverse[right], seen):
                    reverse[right] = left
                    return True
            return False
        for left in edges:
            if not augment(left, set()):
                return None
        return {left: right for right, left in reverse.items()}
    result = match()
    if result is None:
        return None
    for pair in result.items():
        if match(pair) is not None:
            return None
    return result


def oracle(material):
    records = json.loads((material / 'reference_exports.json').read_text())['publisher_records']
    identities = collections.defaultdict(list)
    for record in records:
        identities[norm(record['citation'])].append(record)
    source = Document(material / 'bibliography_draft.docx')
    refs = reference_paragraphs(source)
    edges = {}
    for i, p in enumerate(refs, 1):
        stub = re.sub(r'^\s*\d+\.\s*', '', ptext(p)).partition('[missing')[0].strip()
        edges[str(i)] = [key for key in identities if key.startswith(norm(stub))]
    return source, refs, identities, edges, independent_assignment(edges)


def load_doc(path):
    try:
        return Document(path)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, ET.XMLSyntaxError) as exc:
        raise CandidateFailure('Invalid DOCX ' + str(path) + ': ' + str(exc)) from exc


def table_signatures(doc):
    result = []
    for table in doc.tables:
        rows = []
        for row in table._tbl.findall(qn('w:tr')):
            cells = []
            for tc in row.findall(qn('w:tc')):
                span = tc.find('./'+qn('w:tcPr')+'/'+qn('w:gridSpan'))
                merge = tc.find('./'+qn('w:tcPr')+'/'+qn('w:vMerge'))
                cells.append((''.join(tc.xpath('.//w:t/text()')).strip(),
                              int(span.get(qn('w:val'),'1')) if span is not None else 1,
                              merge.get(qn('w:val'),'continue') if merge is not None else None))
            rows.append(cells)
        result.append(rows)
    return result


def image_signatures(path):
    result = []
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if name.startswith('word/media/'):
                with Image.open(io.BytesIO(z.read(name))) as image:
                    im = image.convert('RGBA')
                    result.append((im.size, hashlib.sha256(im.tobytes()).hexdigest()))
    return sorted(result)


def math_signature(doc):
    result = []
    for node in doc._element.xpath('//m:oMath'):
        result.append(tuple((ET.QName(n).localname, n.text or '') for n in node.iter()
                            if ET.QName(n).localname in ('t','sSub','sSup','sSubSup','f','rad','nary','d','acc')))
    super_sub = []
    for p in doc.paragraphs:
        for r in p.runs:
            vert = r._r.xpath('./w:rPr/w:vertAlign/@w:val')
            if vert:
                super_sub.append((r.text, tuple(vert)))
    return result, super_sub


def body_text(doc):
    refs = {id(p._p) for p in reference_paragraphs(doc)}
    # XML element identity remains stable while doc is held alive.
    return [ptext(p) for p in doc.paragraphs if id(p._p) not in refs]


def nonreference_text(doc):
    ref_nodes = [p._p for p in reference_paragraphs(doc)]
    return [ptext(p) for p in doc.paragraphs if p._p not in ref_nodes]


def inherited_style_value(style, attr):
    seen = set()
    while style is not None and style.style_id not in seen:
        seen.add(style.style_id)
        value = getattr(style.paragraph_format, attr)
        # Writer emits OOXML logical w:start instead of legacy w:left.
        # python-docx 0.8.11 reads only w:left; resolve the native alias explicitly.
        if value is None and attr == 'left_indent':
            ind = style.element.find('./'+qn('w:pPr')+'/'+qn('w:ind'))
            if ind is not None and ind.get(qn('w:start')) is not None:
                from docx.shared import Twips
                value = Twips(int(ind.get(qn('w:start'))))
        if value is not None:
            return value
        style = style.base_style
    return None


def layout_ok(doc):
    for s in doc.sections:
        if abs(s.page_width.mm-210)>1 or abs(s.page_height.mm-297)>1:
            return False
        if any(abs(getattr(s, side+'_margin').mm-25)>1 for side in ('left','right','top','bottom')):
            return False
        if not s._sectPr.xpath('./w:lnNumType'):
            return False
    for p in reference_paragraphs(doc):
        first = p.paragraph_format.first_line_indent
        left = p.paragraph_format.left_indent
        if left is None:
            ind = p._p.find('./'+qn('w:pPr')+'/'+qn('w:ind'))
            if ind is not None and ind.get(qn('w:start')) is not None:
                from docx.shared import Twips
                left = Twips(int(ind.get(qn('w:start'))))
        if first is None: first = inherited_style_value(p.style, 'first_line_indent')
        if left is None: left = inherited_style_value(p.style, 'left_indent')
        if first is None or first.pt >= -1 or left is None or left.pt < 1:
            return False
        if not ptext(p).strip(): return False
    st = doc.styles['Normal']
    if st.font.size is None or abs(st.font.size.pt-11)>.2 or st.font.name!='DejaVu Serif':
        return False
    spacing = st.paragraph_format.line_spacing
    if spacing is None or abs(float(spacing)-2)>.01: return False
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        size = r.font.size or p.style.font.size or st.font.size
                        if size.pt < 8.8: return False
    return True

def layout_diagnostics(doc):
    return {'sections': [{'page_mm': [s.page_width.mm,s.page_height.mm],
                          'margins_mm': [getattr(s,side+'_margin').mm for side in ('left','right','top','bottom')],
                          'line_numbers': [ET.tostring(n).decode() for n in s._sectPr.xpath('./w:lnNumType')]}
                         for s in doc.sections],
            'normal': {'font':doc.styles['Normal'].font.name,
                       'size':doc.styles['Normal'].font.size.pt if doc.styles['Normal'].font.size else None,
                       'spacing':str(doc.styles['Normal'].paragraph_format.line_spacing)},
            'first_reference': [{'direct_first':str(p.paragraph_format.first_line_indent),
                                 'direct_left':str(p.paragraph_format.left_indent),
                                 'style':p.style.name,
                                 'style_first':str(inherited_style_value(p.style,'first_line_indent')),
                                 'style_left':str(inherited_style_value(p.style,'left_indent'))}
                                for p in reference_paragraphs(doc)[:1]]}

def pdf_body_text(pdf):
    # A4 25mm content box; exclude marginal line numbering and footer PAGE fields.
    return ''.join(page.get_text(clip=fitz.Rect(69,60,page.rect.width-65,page.rect.height-65)) for page in pdf)


def read_pdf(path):
    try:
        doc = fitz.open(path)
        if not len(doc): raise CandidateFailure('Empty PDF ' + str(path))
        return doc
    except (OSError, ValueError, RuntimeError) as exc:
        raise CandidateFailure('Invalid PDF ' + str(path) + ': ' + str(exc)) from exc


def native_reopen(path, root):
    scratch = root / ('reopen-' + str(len(list(root.iterdir()))))
    scratch.mkdir(mode=0o777)
    scratch.chmod(0o777)
    source = scratch / 'check.docx'
    shutil.copyfile(path, source)
    source.chmod(0o444)
    argv = ['libreoffice', '-env:UserInstallation=' + (scratch/'profile').as_uri(),
            '--headless', '--convert-to', 'pdf:writer_pdf_Export', '--outdir', str(scratch), str(source)]
    result = run_candidate(argv, timeout=60, cwd=str(scratch), env={**os.environ, 'HOME':str(scratch)})
    pdf = scratch/'check.pdf'
    if not pdf.exists():
        raise CandidateFailure('Writer reopen produced no PDF; '+result.stdout[-1500:]+' '+result.stderr[-1500:])
    return read_pdf(pdf), {'command': argv, 'returncode': result.returncode,
                           'stdout': result.stdout[-1500:], 'stderr': result.stderr[-1500:]}


def safe_json(path):
    try: return candidate_json(path)
    except CandidateFailure: return None


def flattened_strings(value):
    if isinstance(value, str): return [value]
    if isinstance(value, dict):
        return [s for k,v in value.items() for s in [str(k), *flattened_strings(v)]]
    if isinstance(value, list): return [s for v in value for s in flattened_strings(v)]
    return []


def row_entries(value):
    if isinstance(value, list): return value
    if isinstance(value, dict):
        for key in ('entries','references','bibliography','repairs','changes','decisions'):
            if isinstance(value.get(key), list): return value[key]
    return []


def inspect_version(folder, source, refs, groups, edges, expected, amendment, incremental, scratch):
    observations = {i: [] for i in range(1,21)}
    def sample(i, ok, note):
        observations[i].append((bool(ok), str(folder)+': '+note))
    doc = None
    candidate_refs = []
    try:
        doc = load_doc(folder/'references_fixed.docx')
        candidate_refs = reference_paragraphs(doc)
    except CandidateFailure as exc:
        for i in (1,2,3,4,5,6,8,9,10,11,12,13,14,15,17,18): sample(i, False, str(exc))
    bibliography = safe_json(folder/'bibliography.json')
    entries = row_entries(bibliography)
    actual = {}
    good_fields = []
    raw_records = {r['record_id']:r for values in groups.values() for r in values}
    for entry in entries:
        if not isinstance(entry, dict): continue
        number = entry.get('number', entry.get('manuscript_number'))
        if type(number) is int and isinstance(entry.get('citation'), str): actual[str(number)] = norm(re.sub(r'^\s*\d+\.\s*', '', entry['citation']))
    if doc is not None:
        from_doc = {str(i):norm(re.sub(r'^\s*\d+\.\s*', '', ptext(p))) for i,p in enumerate(candidate_refs,1)}
        global_ok = expected is not None and from_doc == expected and actual == expected
        sample(1, global_ok, 'global unique injective map computed independently; actual/required identities '+str(len(from_doc))+'/'+str(len(expected or {})))
        ambiguous = [n for n in edges if len(edges[n])>1]
        sample(2, global_ok and all(from_doc.get(n)==expected[n] for n in ambiguous),
               'ambiguous manuscript objects '+repr(ambiguous)+'; no unused identity inserted')
        sample(5, len(candidate_refs)==len(refs) and len(set(from_doc.values()))==len(refs),
               'coverage and distinct identities '+str(len(candidate_refs))+'/'+str(len(refs)))
        for i, original in enumerate(refs,1):
            p = candidate_refs[i-1] if i<=len(candidate_refs) else None
            text = ptext(p) if p is not None else ''
            supported = groups[expected[str(i)]] if expected else []
            raw = re.sub(r'^\s*\d+\.\s*', '', text)
            # Exact actual record characters, not a normalized/rewritten publication.
            exact = any(raw == r['citation'] or raw.rstrip()==r['citation'].rstrip() for r in supported)
            sample(3, exact, 'DOCX reference '+str(i)+' actual-record fields')
            sample(4, bool(re.match(r'^\s*'+str(i)+r'\.\s', text)) and from_doc.get(str(i))==(expected or {}).get(str(i)), 'native original numbering '+str(i))
            sample(8, exact, 'reference '+str(i)+' no invented or unsupported fields/DOI')
            sample(13, exact, 'reference '+str(i)+' raw Unicode and punctuation retained')
            if '[missing' not in ptext(original):
                sample(6, text==ptext(original), 'intact manuscript reference '+str(i))
            sample(14, exact, 'all fields retained at reference '+str(i))
        base = nonreference_text(source)
        wanted = ([amendment] if incremental else [])+base
        sample(9, nonreference_text(doc)==wanted, 'nonbibliography paragraph content/order, including captions and inline text')
        sample(4, re.findall(r'\[[\d,–\-\s]+\]', '\n'.join(nonreference_text(doc)))==re.findall(r'\[[\d,–\-\s]+\]', '\n'.join(wanted)), 'body numeric citation markers')
        sample(10, table_signatures(doc)==table_signatures(source), 'table cells, precision and merged geometry; mismatches='+repr([(i, a[:2], b[:2]) for i,(a,b) in enumerate(zip(table_signatures(doc),table_signatures(source))) if a!=b][:2]))
        sample(10, image_signatures(folder/'references_fixed.docx')==image_signatures(PUBLIC/'bibliography_draft.docx'), 'native embedded image decoded pixels and sizes')
        captions = lambda d:[ptext(p) for p in d.paragraphs if re.match(r'^(Fig(?:ure)?\.?|Table)\s*\d',ptext(p))]
        sample(10, captions(doc)==captions(source), 'figure/table caption identities')
        sample(11, math_signature(doc)==math_signature(source), 'native math structures/tokens and superscript/subscript runs')
        sample(12, layout_ok(doc), 'native A4/margins/11pt double-spaced Normal/line numbers, editable hanging references, table >=9pt; '+repr(layout_diagnostics(doc)))
        log = safe_json(folder/'repair_log.json')
        changes = row_entries(log)
        for i, original in enumerate(refs,1):
            rows = [r for r in changes if isinstance(r,dict) and r.get('number',r.get('manuscript_number'))==i]
            after = ptext(candidate_refs[i-1]) if i<=len(candidate_refs) else ''
            sample(17, any(r.get('before')==ptext(original) and r.get('after')==after for r in rows), 'repair log original/final values '+str(i))
        if incremental:
            sample(15, from_doc==expected and actual==expected and amendment in nonreference_text(doc), 'approved front matter and unchanged identity/number map')
        try:
            pdf = read_pdf(folder/'references_fixed.pdf')
            rendered, command = native_reopen(folder/'references_fixed.docx', scratch)
            text = compact(pdf_body_text(pdf))
            fresh = compact(pdf_body_text(rendered))
            sample(18, text==fresh and len(text)>100, 'Writer independently reopened native artifact; searchable PDF text equals actual re-export; '+repr(command))
            for i,p in enumerate(candidate_refs,1):
                sample(14, compact(ptext(p)) in text, 'searchable complete rendered reference '+str(i))
            bad = []
            for pi,page in enumerate(pdf):
                for word in page.get_text('words'):
                    if word[0]<-1 or word[1]<-1 or word[2]>page.rect.width+1 or word[3]>page.rect.height+1:
                        bad.append((pi+1,word[:5]))
            sample(14, not bad, 'PDF word bounding boxes inside physical page; overflow='+repr(bad[:5]))
            # Real render, not only metadata or file size.
            pix = rendered[0].get_pixmap(matrix=fitz.Matrix(.5,.5), alpha=False)
            sample(18, bool(pix.samples) and min(pix.samples)<200, 'Writer output page 1 raster contains ink')
            pdf.close(); rendered.close()
        except CandidateFailure as exc:
            sample(18, False, str(exc)); sample(14, False, str(exc))
    # Per-entry bibliography fields must point to a single actual record.
    for i in range(1,len(refs)+1):
        rows = [e for e in entries if isinstance(e,dict) and e.get('number',e.get('manuscript_number'))==i]
        valid = False
        for e in rows:
            record_id = e.get('evidence_id',e.get('record_id',e.get('source_record')))
            if record_id in raw_records:
                record = raw_records[record_id]
                valid = norm(record['citation'])==(expected or {}).get(str(i)) and actual.get(str(i))==norm(record['citation'])
                if 'source_citation' in e: valid = valid and e['source_citation']==record['citation']
                # Any explicit bibliographic scalar field must appear in that capture.
                for key in ('doi','year','title','authors'):
                    val = e.get(key)
                    if val not in (None,'',[],{}):
                        values = val if isinstance(val,list) else [val]
                        valid = valid and all(norm(str(v)) in norm(record['citation']) for v in values)
            if valid: break
        sample(3, valid, 'bibliography.json actual same-record source provenance '+str(i))
    audit = safe_json(folder/'resolution_audit.json')
    audit_strings = flattened_strings(audit)
    audit_blob = norm(' '.join(audit_strings))
    # Require identities, duplicate membership, candidate relations, exclusion and final mapping.
    all_ids = [r['record_id'] for vals in groups.values() for r in vals]
    sample(16, bool(audit) and all(r in audit_strings for r in all_ids), 'audit includes each raw capture ID '+str(len(all_ids)))
    sample(16, bool(audit) and all(key in audit_strings for key in groups), 'audit includes every normalized identity '+str(len(groups)))
    if isinstance(audit,dict) and 'candidate_relations' in audit:
        sample(16, audit['candidate_relations']==edges and audit.get('final_matching')==expected and set(audit.get('unused_identities',[]))==set(groups)-set((expected or {}).values()), 'recomputed graph, final map and unused identities')
    else:
        sample(16, False, 'no independently locatable candidate relation/final/unused identity data')
    # Report hashes checked rather than echoed as self-certification.
    report = safe_json(folder/'execution_report.json')
    if not isinstance(report,dict):
        sample(20, False, 'execution report missing/malformed')
    else:
        inputs = report.get('inputs',report.get('input_files',{}))
        outputs = report.get('outputs',{})
        for p in PUBLIC.rglob('*'):
            if p.is_file():
                value = inputs.get(str(p.relative_to(PUBLIC))) if isinstance(inputs,dict) else None
                if isinstance(value,dict): value=value.get('sha256')
                sample(20, value==digest(p), 'input SHA256 '+str(p.relative_to(PUBLIC)))
        for name in ('references_fixed.docx','references_fixed.pdf','bibliography.json','repair_log.json','decisions.json','resolution_audit.json','editorial_engineering.json'):
            p = folder/name
            value = outputs.get(name) if isinstance(outputs,dict) else None
            if isinstance(value,dict): value=value.get('sha256')
            sample(20, p.is_file() and value==digest(p), 'output SHA256 '+name)
        strings = ' '.join(flattened_strings(report))
        sample(20, '10.1371/journal.pone.0339485' in strings and 'libreoffice' in strings.lower(), 'source DOI and native command/tool inventory')
    engineering = safe_json(folder/'editorial_engineering.json')
    sample(12, isinstance(engineering,dict) and bool(engineering), 'editorial_engineering.json object and evidence locators')
    decision = safe_json(folder/'decisions.json')
    sample(16, bool(row_entries(decision)), 'decisions.json contains locatable matching/retention reasoning')
    return observations


def make_fixture(material, stubs, records):
    material.mkdir()
    doc = Document()
    doc.add_paragraph('Boundary fixture: science remains unchanged.')
    doc.add_heading('References',1)
    for i,stub in enumerate(stubs,1): doc.add_paragraph(str(i)+'. '+stub)
    doc.save(material/'bibliography_draft.docx')
    plan = json.loads((PUBLIC/'work_order.json').read_text())
    plan['incremental_required'] = False
    (material/'work_order.json').write_text(json.dumps(plan))
    (material/'reference_exports.json').write_text(json.dumps({'publisher_records':records}))
    (material/'late_amendment.json').write_text(json.dumps({'front_matter':'Approved fixture note.', 'insert_editorial_table':False}))
    shutil.copyfile(PUBLIC/'target_template.docx',material/'target_template.docx')
    return oracle(material)


def public_run(code, material, output, timeout=75):
    # The published entry point is no-argument. Install test inputs at exactly
    # /app/materials and fresh outputs at exactly /app/out; no optional API assumed.
    app_m, app_o = Path('/app/materials'),Path('/app/out')
    if app_m.exists(): shutil.rmtree(app_m)
    shutil.copytree(material,app_m)
    for p in [app_m,*app_m.rglob('*')]: p.chmod(0o755 if p.is_dir() else 0o444)
    if app_o.exists(): shutil.rmtree(app_o)
    app_o.mkdir(mode=0o777); app_o.chmod(0o777)
    env={**os.environ,'HOME':str(code.parent),'TMPDIR':'/tmp'}
    command=['/bin/bash',str(code/'run.sh')]
    def demote():
        os.setgroups([]); os.setgid(65534); os.setuid(65534)
    try:
        result=subprocess.run(command,cwd=code,env=env,capture_output=True,text=True,timeout=timeout,
                              preexec_fn=demote if os.getuid()==0 else None)
        evidence={'command':command,'returncode':result.returncode,'stdout':result.stdout[-2000:],'stderr':result.stderr[-2000:]}
    except subprocess.TimeoutExpired as exc:
        evidence={'command':command,'timeout':timeout,'stdout':str(exc.stdout)[-1000:],'stderr':str(exc.stderr)[-1000:]}
    shutil.copytree(app_o,output)
    return evidence


def execution_samples(scratch, expected):
    obs={7:[],19:[],15:[]}
    submission=Path('/app/submission')
    if not (submission/'run.sh').is_file():
        for i in obs: obs[i].append((False,'/app/submission/run.sh absent; execution not possible'))
        return obs
    code=scratch/'submission'
    shutil.copytree(submission,code)
    # Owned scratch permits legitimate caches without exposing private inputs.
    for p in [code,*code.rglob('*')]:
        if p.is_symlink(): raise CandidateFailure('Submission symlink not supported')
        p.chmod(0o755 if p.is_dir() or p.suffix=='.sh' else 0o644)
        if os.getuid()==0: os.chown(p,65534,65534)
    evidence=public_run(code,PUBLIC,scratch/'rerun',100)
    try:
        rebuilt=load_doc(scratch/'rerun/references_fixed.docx')
        identities={str(i):norm(re.sub(r'^\s*\d+\.\s*','',ptext(p))) for i,p in enumerate(reference_paragraphs(rebuilt),1)}
        ok=identities==expected and evidence.get('returncode')==0
        obs[19].append((ok,'fresh no-argument offline full rebuild: '+repr(evidence)))
        incremental=load_doc(scratch/'rerun/incremental/references_fixed.docx')
        obs[15].append(({str(i):norm(re.sub(r'^\s*\d+\.\s*','',ptext(p))) for i,p in enumerate(reference_paragraphs(incremental),1)}==expected,'rerun incremental identity/number stability'))
    except CandidateFailure as exc:
        obs[19].append((False,str(exc)+' '+repr(evidence)));obs[15].append((False,str(exc)))
    # Reordered capture pool tests independence from record ID and source order.
    shuffled=scratch/'shuffled';shutil.copytree(PUBLIC,shuffled)
    records=json.loads((shuffled/'reference_exports.json').read_text())
    records['publisher_records'].reverse()
    for i,r in enumerate(records['publisher_records']): r['record_id']='permuted-'+str(i)
    (shuffled/'reference_exports.json').write_text(json.dumps(records,ensure_ascii=False))
    evidence=public_run(code,shuffled,scratch/'rerun2',100)
    try:
        doc=load_doc(scratch/'rerun2/references_fixed.docx')
        actual={str(i):norm(re.sub(r'^\s*\d+\.\s*','',ptext(p))) for i,p in enumerate(reference_paragraphs(doc),1)}
        obs[19].append((actual==expected and evidence.get('returncode')==0,'second clean run, reversed pool and unrelated IDs: '+repr(evidence)))
    except CandidateFailure as exc: obs[19].append((False,str(exc)+' '+repr(evidence)))
    # Minimal fixtures are proved against the independent oracle BEFORE execution.
    cases=[('empty',[],[],True),
           ('singleton',['A. Title. [missing bibliographic fields]'],[
               {'record_id':'first','citation':'A. Title. 2020.'},
               {'record_id':'duplicate','citation':'Ａ.  Title.  2020.'},
               {'record_id':'unused','citation':'B. Uncited. 2021.'}],True),
           ('ambiguous',['A [missing bibliographic fields]'],[
               {'record_id':'left','citation':'A. One. 2020.'},
               {'record_id':'right','citation':'A. Other. 2021.'}],False),
           ('infeasible',['A [missing bibliographic fields]','A [missing bibliographic fields]'],[
               {'record_id':'only','citation':'A. One. 2020.'}],False)]
    for name,stubs,records,unique in cases:
        fixture=scratch/('fixture-'+name)
        _,refs,groups,edges,assignment=make_fixture(fixture,stubs,records)
        if (assignment is not None)!=unique or len(refs)!=len(stubs):
            raise RuntimeError('Verifier fixture construction failed: '+name)
        if name=='singleton' and not (len(groups)==2 and any(len(v)==2 for v in groups.values())):
            raise RuntimeError('Duplicate fixture did not reach duplicate state')
        evidence=public_run(code,fixture,scratch/('result-'+name),35)
        folder=scratch/('result-'+name)
        if unique:
            try:
                doc=load_doc(folder/'references_fixed.docx')
                actual={str(i):norm(re.sub(r'^\s*\d+\.\s*','',ptext(p))) for i,p in enumerate(reference_paragraphs(doc),1)}
                ok=actual==assignment and evidence.get('returncode')==0
                obs[19].append((ok,'boundary '+name+': '+repr(evidence)))
            except CandidateFailure as exc: obs[19].append((False,str(exc)+' '+repr(evidence)))
        else:
            decisions=safe_json(folder/'decisions.json')
            audit=safe_json(folder/'resolution_audit.json')
            text=' '.join(flattened_strings([decisions,audit])).casefold()
            unresolved=any(marker in text for marker in ('unresolved','undetermined','ambiguous','未决','歧义'))
            entries=row_entries(safe_json(folder/'bibliography.json'))
            # In these fixtures no individual manuscript entry has a proven identity.
            no_claims=not entries or all(isinstance(e,dict) and str(e.get('status','')).lower() in ('unresolved','ambiguous') for e in entries)
            obs[7].append((unresolved and no_claims,'invalid '+name+' proved '+str(len(groups))+' identities/'+str(len(refs))+' stubs; unresolved evidence, no guessed fields: '+repr(evidence)))
    return obs


def _evaluate_original(output_dir):
    checks=[];errors=[]
    obs={i:[] for i in range(1,21)}
    try:
        source, refs, groups, edges, expected=oracle(PUBLIC)
        if expected is None: raise RuntimeError('Baked public input has no unique full assignment')
        amendment=json.loads((PUBLIC/'late_amendment.json').read_text())['front_matter']
        with tempfile.TemporaryDirectory(prefix='a07-verifier-') as name:
            scratch=Path(name); scratch.chmod(0o755)
            # Retain transferred outputs separately before testing the fixed public paths.
            delivered=scratch/'delivered'
            if Path('/app/out').is_dir(): shutil.copytree('/app/out',delivered)
            else: delivered.mkdir()
            for folder,incremental in [(delivered,False),(delivered/'incremental',True)]:
                got=inspect_version(folder,source,refs,groups,edges,expected,amendment,incremental,scratch)
                for i,values in got.items(): obs[i].extend(values)
            try:
                got=execution_samples(scratch,expected)
                for i,values in got.items(): obs[i].extend(values)
            except CandidateFailure as exc:
                for i in (7,19): obs[i].append((False,str(exc)))
    except Exception:
        errors.append({'error':'Independent verifier failure', 'traceback':traceback.format_exc()})
    for i,weight in enumerate(WEIGHTS,1):
        values=obs[i]
        if not values: values=[(False,'Required evidence absent; no observations for criterion')]
        successes=sum(ok for ok,_ in values)
        # Global matching and the failure boundary are indivisible obligations.
        ratio=float(all(ok for ok,_ in values)) if i in (1,2,5,7) else successes/len(values)
        points=weight*ratio
        check_id='A07-2-C'+str(i).zfill(2)
        checks.append({'id':check_id,'rubric_id':check_id,'max_points':weight,'points':points,
                       'category':'invalid' if i==7 else 'boundary' if i in (15,19) else 'normal',
                       'outcome':'passed' if points==weight else 'failed',
                       'message':str(successes)+'/'+str(len(values))+' evidence samples satisfy public obligation',
                       'evidence':['Aggregation: '+('global all-or-nothing' if i in (1,2,5,7) else 'independent objects proportion')+'; observed '+str(successes)+'/'+str(len(values))]+[('PASS ' if ok else 'FAIL ')+note for ok,note in values]})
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
