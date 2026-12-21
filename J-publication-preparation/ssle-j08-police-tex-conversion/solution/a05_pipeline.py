"""A05 source-to-native-Word production pipeline; all inputs are public."""
from pathlib import Path
import json, re, shutil, tempfile, hashlib, subprocess, zipfile
from docx import Document
from docx.shared import Pt, Cm
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from workflows import profile, render, command


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(p, obj):
    Path(p).write_text(json.dumps(obj, ensure_ascii=False, indent=2))

def normalize_tables(source):
    # Discretionary TeX hyphens are layout hints, not scientific punctuation.
    # Do not carry invisible break markers into Word's independent export paths.
    source = source.replace(r'\-', '')
    def fix(match):
        block = match.group()
        cols = block.split('\\caption',1)[0].count('>{')
        start = block.index('\\caption')
        block = '\\begin{longtable}{'+'l'*cols+'}\n'+block[start:]
        # The first-head copy is identical; retain a single header in Word.
        a = block.index('\\endfirsthead')
        b = block.index('\\endhead',a)
        block = block[:a]+block[b+len('\\endhead'):]
        block = re.sub(r'\\(?:toprule|midrule|bottomrule)(?:\\noalign\{\})?', '', block)
        block = block.replace('\\endlastfoot','')
        block = re.sub(r'\\begin\{minipage\}\[b\]\{\\linewidth\}\\raggedright\s*', '', block)
        block = block.replace('\\end{minipage}','')
        block = block.replace('\\tabularnewline',r'\\')
        return block
    source=re.sub(r'\\begin\{longtable\}.*?\\end\{longtable\}',fix,source,flags=re.S)
    source=re.sub(r'\\fontsize\{9\}\{11\}\\selectfont|\\setlength\{\\tabcolsep\}\{3pt\}|\\(?:begin|end)\{landscape\}|\\(?:begingroup|endgroup)', '', source)
    return source


def build(material, output, expand):
    material, output = Path(material).resolve(), Path(output).resolve()
    plan = json.loads((material/'work_order.json').read_text())
    amendment = json.loads((material/'late_amendment.json').read_text())
    versions = {k: command(v).splitlines()[0] for k, v in {
        'libreoffice': ['libreoffice', '--version'], 'pandoc': ['pandoc', '--version'],
        'python': ['/usr/bin/python3', '--version']}.items()}
    original = (material/'latex/sections/body.tex').read_text()
    defs = (material/'latex/macros.tex').read_text()
    expanded = expand(defs+'\n'+original)
    source_calls = [{'file': 'latex/sections/body.tex', 'line': n, 'source': line}
                    for n, line in enumerate(original.splitlines(), 1)
                    if 'CellPair' in line or 'VariantWord' in line]
    inputs = {str(p.relative_to(material)): sha(p) for p in sorted(material.rglob('*')) if p.is_file()}
    output.mkdir(parents=True, exist_ok=True)
    for old in output.iterdir():
        if old.is_dir() and not old.is_symlink():
            shutil.rmtree(old)
        else:
            old.unlink()
    with tempfile.TemporaryDirectory(prefix='a05-source-') as tmp:
        project = Path(tmp)/'latex'
        shutil.copytree(material/'latex', project)
        for copied in project.rglob('*'):
            copied.chmod(0o755 if copied.is_dir() else 0o644)
        (project/'sections/body.tex').write_text(normalize_tables(expanded))
        (project/'macros.tex').write_text('% source macros expanded at lexical call sites\n')
        raw = Path(tmp)/'converted.docx'
        argv = ['pandoc', 'main.tex', '-o', str(raw), '--resource-path=.']
        log = command(argv, cwd=project)
        for variant, note in [('', None), ('incremental', amendment['front_matter'])]:
            dest = output/variant
            dest.mkdir(exist_ok=True)
            doc = Document(raw)
            profile(doc, plan['target_profile'])
            # Pandoc's First Paragraph and Body Text must not override Normal spacing.
            for name in ['Body Text', 'First Paragraph', 'Compact']:
                if name in doc.styles:
                    st = doc.styles[name]
                    st.font.name = 'DejaVu Serif'
                    st.font.size = Pt(11)
                    st.paragraph_format.line_spacing = 1.5
            for table in doc.tables:
                table.autofit = False
                n = len(table.columns)
                widths = [16/n]*n
                if n == 7:
                    widths = [4.3]+[1.95]*6
                if n == 6:
                    widths = [5]+[2.2]*5
                for col, width in zip(table.columns, widths):
                    col.width = Cm(width)
                for ri, row in enumerate(table.rows):
                    props = row._tr.get_or_add_trPr()
                    if ri == 0 and props.find(qn('w:tblHeader')) is None:
                        props.append(OxmlElement('w:tblHeader'))
                    for ci, cell in enumerate(row.cells):
                        cell.width = Cm(widths[ci])
                        for p in cell.paragraphs:
                            p.style = 'Table Text'
                            for r in p.runs:
                                r.font.name = 'DejaVu Serif'
                                r.font.size = Pt(9)
            if note:
                first = doc.paragraphs[0]
                p = first.insert_paragraph_before(note)
                p.style = 'Normal'
                p.paragraph_format.space_after = Pt(12)
            path = dest/'editable.docx'
            doc.save(path)
            render_log = render(path)
            # A real second Writer export establishes repeatability from this DOCX.
            with tempfile.TemporaryDirectory(prefix='a05-reopen-') as rd:
                cmd = ['libreoffice', '-env:UserInstallation=file://'+rd+'/profile', '--headless',
                       '--convert-to', 'pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"},"ExportBookmarks":{"type":"boolean","value":"true"}}', '--outdir', rd, str(path)]
                second_log = command(cmd)
                import fitz
                with fitz.open(path.with_suffix('.pdf')) as a, fitz.open(Path(rd)/'editable.pdf') as b:
                    signatures = [[re.sub(r'\s+','',page.get_text(sort=True)) for page in pdf] for pdf in [a,b]]
                    if signatures[0] != signatures[1]:
                        raise RuntimeError('Repeated Writer export changed page text')
            final = Document(path)
            tables = [[[''.join(c._tc.xpath('.//w:t/text()')) for c in row.cells]
                       for row in t.rows] for t in final.tables]
            objects = {'tables': tables, 'headings': [{'text':p.text, 'style':p.style.name}
                       for p in final.paragraphs if p.style.name.startswith('Heading')],
                       'math_objects':len(final._element.xpath('//m:oMath')),
                       'images':len(final.inline_shapes)}
            save(dest/'decisions.json', {'macro_sources':['latex/macros.tex','latex/sections/body.tex'],
                'binding':'At each call use the current lexical definition. Local groups copy the definition environment; leaving a group restores the outer definition. Optional #1 binds explicit [] or the definition default; mandatory groups stay balanced. Nested CellText expands in the same scope.',
                'source_calls':source_calls,'approved_front_matter':note,
                'scientific_changes':[], 'math_policy':'Preserve actual source math; do not invent Ratio equations absent from this edition.'})
            save(dest/'resolution_audit.json', {'source':'latex/sections/body.tex',
                'macro_call_locations':source_calls,'delivered_objects':objects,
                'table_mapping':[{'source_table':i+1,'docx_table':i,'rows':len(t),'columns':len(t[0])} for i,t in enumerate(tables)],
                'detected_issues':[], 'independent_semantic_verification':'not claimed; object inventory recorded for inspection'})
            save(dest/'editorial_engineering.json', {'target_profile':plan['target_profile'],
                'native_objects':objects,'export':{'application':versions['libreoffice'],
                'isolated_profile':True,'log':render_log,'reopen_command':cmd,'reopen_log':second_log,
                'repeated_page_text_equal':True},'front_matter':note,
                'table_font_pt':9,'scientific_table_count':len(tables),
                'image_relationships':[{'target':r.target_ref,'external':r.is_external}
                    for r in final.part.rels.values() if r.reltype.endswith('/image')]})
            save(dest/'execution_report.json', {'inputs':inputs,'tools':versions,
                'commands':[{'argv':argv,'cwd':'public latex working copy','result':log},
                            {'argv':['libreoffice','isolated profile','--headless','--convert-to','pdf',str(path)],'result':render_log}],
                'outputs':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in sorted(dest.iterdir()) if p.is_file() and p.name!='execution_report.json'},
                'variant':variant or 'baseline','changes':{'front_matter':note},
                'rebuild':'Fresh public input conversion, no previous outputs used'})
