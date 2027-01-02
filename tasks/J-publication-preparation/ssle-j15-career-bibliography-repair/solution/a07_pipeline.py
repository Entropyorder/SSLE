"""A07 bibliography release, computed only from the public input directory."""
from pathlib import Path
import argparse, json, re, unicodedata, tempfile, subprocess, shutil, hashlib, zipfile
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn
import editorial_resolution as supplied
import workflows as w


def norm(s):
    return ' '.join(unicodedata.normalize('NFKC', s).casefold().split())


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write(p, data):
    Path(p).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))


def resolve(m):
    records = read(m / 'reference_exports.json')['publisher_records']
    groups = {}
    for r in records:
        if not isinstance(r.get('record_id'), str) or not isinstance(r.get('citation'), str):
            raise ValueError('Each capture requires string record_id and citation')
        groups.setdefault(norm(r['citation']), []).append(r)
    doc = Document(m / 'bibliography_draft.docx')
    paras = supplied.v2.refs(doc)
    edges = {}
    before = {}
    for i, p in enumerate(paras, 1):
        text = w.pt(p)
        before[str(i)] = text
        stub = re.sub(r'^\s*\d+\.\s*', '', text).split('[missing')[0].strip()
        edges[str(i)] = [key for key in groups if key.startswith(norm(stub))]
    try:
        assignment = supplied.unique_assignment(edges)
        status = 'unique'
    except ValueError:
        assignment = {}
        status = 'unresolved'
    audit = {
        'normalization': 'NFKC, casefold, collapse Unicode whitespace',
        'identities': [{'identity': key, 'record_ids': [r['record_id'] for r in captures],
                        'citations': [r['citation'] for r in captures]} for key, captures in groups.items()],
        'candidate_relations': edges, 'final_matching': assignment,
        'status': status, 'unused_identities': [key for key in groups if key not in assignment.values()],
        'uniqueness_basis': 'Enumerate injective assignments, stopping after the second; no identity order tie-break.',
    }
    return doc, paras, groups, before, assignment, audit


def execute(argv, events, timeout=100):
    try:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        events.append({'command': argv, 'timeout': timeout, 'error': str(exc)})
        raise
    events.append({'command': argv, 'returncode': result.returncode,
                   'stdout': result.stdout[-6000:], 'stderr': result.stderr[-6000:]})
    if result.returncode:
        raise RuntimeError('Command failed: ' + repr(events[-1]))
    return result.stdout


def native_save_export(path, events):
    # Writer performs a genuine native DOCX reopen/save, then a second isolated
    # invocation exports the exact saved source, never a cached PDF.
    with tempfile.TemporaryDirectory(prefix='writer-native-') as t:
        t = Path(t)
        profile = t / 'profile-save'
        dest = t / 'saved'
        dest.mkdir()
        execute(['libreoffice', '-env:UserInstallation=' + profile.as_uri(), '--headless',
                 '--convert-to', 'docx:Office Open XML Text', '--outdir', str(dest), str(path)], events)
        saved = dest / path.name
        if not saved.exists():
            raise RuntimeError('Writer did not save native document')
        shutil.copyfile(saved, path)
        execute(['libreoffice', '-env:UserInstallation=' + (t / 'profile-pdf').as_uri(), '--headless',
                 '--convert-to', 'pdf:writer_pdf_Export', '--outdir', str(path.parent), str(path)], events)
        if not path.with_suffix('.pdf').exists():
            raise RuntimeError('Writer did not export PDF')


def build(m, out, incremental=False):
    out.mkdir(parents=True, exist_ok=True)
    # Remove only known deliverables so every execution starts at original input.
    for name in read(m / 'work_order.json')['required_outputs']:
        (out / name).unlink(missing_ok=True)
    events = []
    doc, paras, groups, before, assignment, audit = resolve(m)
    # A minimal new manuscript may not yet define the native bibliography style.
    w.configure(doc)
    entries = []
    decisions = []
    repairs = []
    for number, p in enumerate(paras, 1):
        key = assignment.get(str(number))
        if key is None:
            decisions.append({'number': number, 'status': 'unresolved', 'before': before[str(number)],
                              'candidates': audit['candidate_relations'][str(number)],
                              'reason': 'No unique injective assignment; no fields inferred.'})
            continue
        captures = groups[key]
        original_citation = re.sub(r'^\s*\d+\.\s*', '', before[str(number)])
        # Capture choice affects representation only, never identity assignment.
        # Keep an intact entry byte-for-byte; otherwise use a real minimally spaced capture.
        rec = next((r for r in captures if r['citation'] == original_citation),
                   min(captures, key=lambda r: len(r['citation'])))
        citation = before[str(number)] if '[missing' not in before[str(number)] else str(number) + '. ' + rec['citation']
        if w.pt(p) != citation:
            w.replace_para(p, citation)
        p.style = 'Bibliography'
        entry = {'number': number, 'citation': citation, 'source_citation': rec['citation'],
                 'evidence_id': rec['record_id'], 'identity': key}
        entries.append(entry)
        decisions.append({'number': number, 'status': 'matched', 'identity': key,
                          'record_id': rec['record_id'], 'supported_candidates': audit['candidate_relations'][str(number)],
                          'reason': 'Unique global injective assignment after equivalent-capture collapse'})
        repairs.append({'number': number, 'before': before[str(number)], 'after': citation,
                        'source_record': rec['record_id'], 'changed': before[str(number)] != citation})
    spec = read(m / 'work_order.json')['target_profile']
    # Reuse the supplied native profile; retain semantic inline runs/math objects.
    w.profile(doc, spec)
    for p in supplied.v2.refs(doc):
        p.style = 'Bibliography'
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.style = 'Table Text'
                    for run in p.runs:
                        if run.font.size is None or run.font.size.pt < 9:
                            run.font.size = Pt(9)
    if incremental:
        amendment = read(m / 'late_amendment.json')
        doc.paragraphs[0].insert_paragraph_before(amendment['front_matter'], 'Normal')
    native = out / 'references_fixed.docx'
    doc.save(native)
    native_save_export(native, events)
    write(out / 'bibliography.json', entries)
    write(out / 'repair_log.json', repairs)
    write(out / 'decisions.json', decisions)
    write(out / 'resolution_audit.json', audit)
    final = Document(native)
    write(out / 'editorial_engineering.json', {
        'approved_modifications': ['Bibliography restoration', 'Native target template profile'] +
                                  (['Approved front matter'] if incremental else []),
        'source': 'bibliography_draft.docx', 'native_document': native.name,
        'references': len(supplied.v2.refs(final)), 'tables': len(final.tables),
        'inline_shapes': len(final.inline_shapes),
        'math_objects': len(final._element.xpath('//m:oMath')),
        'style': spec, 'writer_open_save_export': events,
        'scope': 'Nonbibliography science, table cell strings, inline mathematics and image media retained.'})
    report = {
        'id': 'A07-2', 'source_group': read(m / 'work_order.json')['source_group'],
        'inputs': {str(p.relative_to(m)): sha(p) for p in sorted(m.rglob('*')) if p.is_file()},
        'commands': events,
        'versions': {'libreoffice': execute(['libreoffice', '--version'], events).strip()},
        'failures': [], 'incremental': incremental,
        'outputs': {p.name: {'sha256': sha(p), 'bytes': p.stat().st_size} for p in sorted(out.iterdir())
                    if p.is_file() and p.name != 'execution_report.json'},
    }
    write(out / 'execution_report.json', report)
    return audit['status']


def main(material, output):
    m, o = Path(material).resolve(), Path(output).resolve()
    status = build(m, o)
    if read(m / 'work_order.json').get('incremental_required'):
        build(m, o / 'incremental', True)
    return 0 if status == 'unique' else 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('material', nargs='?', default='/app/materials')
    parser.add_argument('output', nargs='?', default='/app/out')
    args = parser.parse_args()
    raise SystemExit(main(args.material, args.output))
