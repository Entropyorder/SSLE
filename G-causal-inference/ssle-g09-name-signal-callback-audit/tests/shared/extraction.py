"""Artifact parsing worker. Run this ONLY in an offline, unprivileged sandbox.
Never executes notebooks, Rmd, macros, or candidate source. Preserves all text and
figure bytes: the broker must refuse an over-budget packet, not truncate it.
"""
from __future__ import annotations
import base64
from html.parser import HTMLParser
import io
import json
import re
import zipfile
from pathlib import Path
from common import CandidateFailure, Invalid, inventory, canonical

MAX_EXPANDED = 512 * 1024**2
MAX_MEMBER = 128 * 1024**2
SOURCE = {'.py', '.r', '.rmd', '.qmd', '.md', '.txt', '.csv', '.sh', '.toml', '.yaml', '.yml', '.tex', '.bib', '.json', '.css', '.html', '.js', '.c', '.cpp', '.h', '.f', '.f90', '.lock'}


def safe_zip(path):
    try:
        z = zipfile.ZipFile(path)
        names = set()
        total = 0
        for m in z.infolist():
            if m.filename.startswith('/') or '\\' in m.filename or '..' in m.filename.split('/'):
                raise CandidateFailure('unsafe OOXML archive path')
            if m.filename in names:
                raise CandidateFailure('duplicate OOXML member')
            names.add(m.filename)
            total += m.file_size
            if total > MAX_EXPANDED or m.file_size > MAX_MEMBER or len(names) > 20000:
                raise CandidateFailure('OOXML expansion budget exceeded')
            if m.flag_bits & 1 or (m.external_attr >> 16) & 0o170000 == 0o120000:
                raise CandidateFailure('encrypted/symbolic OOXML member')
            if 'vbaproject' in m.filename.lower() or '/embeddings/' in m.filename.lower():
                raise CandidateFailure('embedded executable/object content forbidden')
        from defusedxml import ElementTree as ET
        for name in names:
            if name.endswith('.rels'):
                for relation in xml(z, name):
                    if relation.attrib.get('TargetMode', '').lower() == 'external':
                        # Hyperlinks are evidence only, but disallow external resource loading.
                        if not relation.attrib.get('Type', '').endswith('/hyperlink'):
                            raise CandidateFailure('external OOXML resource relationship')
        return z
    except (zipfile.BadZipFile, KeyError, ValueError) as e:
        raise CandidateFailure('invalid OOXML ZIP') from e


def xml(z, name):
    from defusedxml import ElementTree as ET
    from defusedxml.common import DefusedXmlException
    try:
        return ET.fromstring(z.read(name))
    except (KeyError, ValueError, ET.ParseError, DefusedXmlException) as e:
        raise CandidateFailure('missing or malformed OOXML part ' + name) from e


def add_record(records, location, text, kind='text'):
    rid = 'R' + str(len(records) + 1).zfill(6)
    records[rid] = {'location': location, 'text': str(text), 'kind': kind}
    return rid


def add_image(images, records, location, data):
    from PIL import Image
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.width * im.height > 40_000_000:
                raise CandidateFailure('figure pixel budget exceeded')
            im.verify()
        with Image.open(io.BytesIO(data)) as im:
            out = io.BytesIO()
            im.convert('RGB').save(out, format='PNG')
            raw = out.getvalue()
            rid = add_record(records, location, 'Figure image; see attached image with this record_id.', 'image')
            images.append({'record_id': rid, 'location': location, 'mime': 'image/png',
                           'base64': base64.b64encode(raw).decode()})
    except CandidateFailure:
        raise
    except Exception as e:
        raise Invalid('evidence_extraction_unsupported', 'unsupported/corrupt figure image') from e


def docx(path, rel, records, images):
    w = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    m = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'
    with safe_zip(path) as z:
        root = xml(z, 'word/document.xml')
        paras = [''.join(e.itertext()) for e in root.iter(w + 'p')]
        # itertext includes MathML/OMML components instead of dropping equations.
        text = '\n'.join(paras)
        tables = []
        for table in root.iter(w + 'tbl'):
            tables.append([[''.join(cell.itertext()) for cell in row.findall(w + 'tc')]
                           for row in table.findall(w + 'tr')])
        equations = list(root.iter(m + 'oMath'))
        add_record(records, rel + ':body', text)
        for i, table in enumerate(tables):
            add_record(records, f'{rel}:table:{i+1}', canonical(table), 'table')
        for i, equation in enumerate(equations):
            from xml.etree.ElementTree import tostring
            add_record(records, f'{rel}:equation:{i+1}', tostring(equation, encoding='unicode'), 'equation')
        figures = 0
        for name in sorted(z.namelist()):
            if name.startswith('word/media/') and not name.endswith('/'):
                add_image(images, records, rel + ':' + name, z.read(name))
                figures += 1
        # Header/footer/footnotes/comments can carry scientific or injection text.
        for name in sorted(z.namelist()):
            if re.match(r'word/(header\d+|footer\d+|footnotes|endnotes|comments)\.xml$', name):
                extra = ''.join(xml(z, name).itertext())
                text += '\n' + extra
                add_record(records, rel + ':' + name, extra)
        return {'text': text, 'tables': tables, 'equation_count': len(equations), 'figure_count': figures}


def pdf(path, rel, records, images):
    import fitz
    try:
        document = fitz.open(path)
        if not document.is_pdf or document.is_encrypted or not len(document):
            raise CandidateFailure('PDF has no valid unencrypted page tree')
        if len(document) > 200:
            raise CandidateFailure('PDF page budget exceeded')
        # Reject active JavaScript/launch actions and attachments; never follow URLs.
        for i in range(1, document.xref_length()):
            obj = document.xref_object(i)
            if re.search(r'/(JavaScript|JS|Launch|EmbeddedFile)\b', obj):
                raise CandidateFailure('active PDF content forbidden')
        texts, tables = [], []
        for i, page in enumerate(document):
            text = page.get_text(sort=True)
            texts.append(text)
            add_record(records, f'{rel}:page:{i+1}', text)
            if hasattr(page, 'find_tables'):
                found = page.find_tables()
                for j, table in enumerate(found.tables):
                    cells = table.extract()
                    tables.append(cells)
                    add_record(records, f'{rel}:page:{i+1}:table:{j+1}', canonical(cells), 'table')
            # Entire page is evidence, including vector plots and non-text equations.
            pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
            add_image(images, records, f'{rel}:page:{i+1}:render', pix.tobytes('png'))
        return {'text': '\n'.join(texts), 'tables': tables, 'equation_count': 0,
                'figure_count': sum(len(p.get_images()) for p in document), 'page_count': len(document)}
    except CandidateFailure:
        raise
    except Exception as e:
        raise CandidateFailure('PDF parsing failed') from e


def workbook(path, rel, records, images):
    import openpyxl
    with safe_zip(path) as z:
        xml(z, 'xl/workbook.xml')
        for name in sorted(z.namelist()):
            if name.startswith('xl/charts/') and name.endswith('.xml'):
                # Complete chart XML includes data series, axis definitions and cached values.
                chart = xml(z, name)
                from xml.etree.ElementTree import tostring
                add_record(records, rel + ':' + name, tostring(chart, encoding='unicode'), 'chart')
            if name.startswith('xl/media/') and not name.endswith('/'):
                add_image(images, records, rel + ':' + name, z.read(name))
    try:
        values = openpyxl.load_workbook(path, data_only=True, read_only=True, keep_links=False)
        formulas = openpyxl.load_workbook(path, data_only=False, read_only=True, keep_links=False)
        matrices = {}
        for sheet in values:
            # LibreOffice can leave dimension ref='A1' despite hundreds of real
            # cells. Never trust producer dimensions: stream actual cell records
            # to recalculate bounds, then enforce the rectangular expansion budget
            # BEFORE materializing values or formulas. No read_only=False heap
            # expansion and no silently clipped numeric tables.
            formula_sheet=formulas[sheet.title]
            for current in [sheet,formula_sheet]:
                current.reset_dimensions()
                current.calculate_dimension(force=True)
                if (current.max_row or 0)*(current.max_column or 0)>2_000_000:
                    raise CandidateFailure('worksheet cell budget exceeded')
            if (sheet.max_row or 0) * (sheet.max_column or 0) > 2_000_000:
                raise CandidateFailure('worksheet cell budget exceeded')
            matrix = [[v.isoformat() if hasattr(v, 'isoformat') else v for v in row]
                      for row in sheet.iter_rows(values_only=True)]
            while matrix and all(v is None for v in matrix[-1]):
                matrix.pop()
            matrices[sheet.title] = matrix
            add_record(records, f'{rel}:sheet:{sheet.title}:values', canonical(matrix), 'table')
            fs = [[v for v in row] for row in formulas[sheet.title].iter_rows(values_only=True)]
            fs = [[v.isoformat() if hasattr(v, 'isoformat') else v for v in row] for row in fs]
            add_record(records, f'{rel}:sheet:{sheet.title}:formulas', canonical(fs), 'formula_cells')
        names = values.sheetnames
        values.close(); formulas.close()
        return {'sheets': names, 'value_matrices': matrices}
    except CandidateFailure:
        raise
    except Exception as e:
        raise CandidateFailure('invalid workbook') from e


class InertHTMLTables(HTMLParser):
    """Extract table-cell text only; never render/fetch/execute HTML or scripts.
    Raw full HTML remains in records/outputs_text, including all original values.
    Nested tables are retained separately, with nested text also in outer cells.
    """
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables=[];self.stack=[];self.hidden=[]

    def handle_starttag(self,tag,attrs):
        if tag in {'script','style'}:self.hidden.append(tag)
        if self.hidden:return
        if tag=='table':
            table=[];self.tables.append(table)
            self.stack.append({'table':table,'row':None,'cell':None})
        elif self.stack:
            state=self.stack[-1]
            if tag=='tr':
                state['row']=[];state['table'].append(state['row']);state['cell']=None
            elif tag in {'th','td'}:
                if state['row'] is None:state['row']=[];state['table'].append(state['row'])
                state['cell']=len(state['row']);state['row'].append('')
            elif tag=='br':self.handle_data('\n')

    def handle_endtag(self,tag):
        if tag in {'script','style'} and self.hidden:
            if self.hidden[-1]==tag:self.hidden.pop()
            return
        if self.hidden:return
        if tag=='table' and self.stack:self.stack.pop()
        elif self.stack and tag in {'th','td','tr'}:
            self.stack[-1]['cell']=None
            if tag=='tr':self.stack[-1]['row']=None

    def handle_data(self,data):
        if self.hidden:return
        for state in self.stack:
            if state['row'] is not None and state['cell'] is not None:
                state['row'][state['cell']]+=data


def inert_html_tables(text):
    parser=InertHTMLTables();parser.feed(text);parser.close()
    return [[[cell.strip() for cell in row] for row in table] for table in parser.tables if table]


def notebook(path, rel, records, images):
    import nbformat
    try:
        nb = nbformat.read(path, as_version=4)
        nbformat.validate(nb)
        markdown, code, outputs, errors, counts = [], [], [], [], []
        output_tables=[]
        for i, cell in enumerate(nb.cells):
            loc = f'{rel}:cell:{i+1}'
            if cell.cell_type == 'markdown':
                markdown.append(cell.source)
                add_record(records, loc + ':markdown', cell.source)
                for name, attachment in cell.get('attachments', {}).items():
                    if 'image/png' not in attachment:
                        raise Invalid('evidence_extraction_unsupported', 'unsupported notebook attachment')
                    add_image(images, records, loc + ':attachment:' + name, base64.b64decode(attachment['image/png'], validate=True))
            elif cell.cell_type == 'code':
                code.append(cell.source)
                add_record(records, loc + ':code', cell.source, 'code')
                if cell.get('execution_count') is not None:
                    counts.append(cell.execution_count)
                for j, output in enumerate(cell.get('outputs', [])):
                    if output.output_type == 'error':
                        errors.append(output.get('ename', '') + ': ' + output.get('evalue', ''))
                    txt = output.get('text', '') or output.get('data', {}).get('text/plain', '')
                    if txt:
                        if isinstance(txt, list): txt = ''.join(txt)
                        outputs.append(txt)
                        add_record(records, loc + f':output:{j+1}', txt)
                    for mime, data in output.get('data', {}).items():
                        if mime == 'image/png':
                            add_image(images, records, loc + f':image:{j+1}', base64.b64decode(data, validate=True))
                        elif mime not in {'text/plain', 'text/html', 'text/markdown', 'text/latex', 'application/json'}:
                            raise Invalid('evidence_extraction_unsupported', 'unsupported notebook output MIME ' + mime)
                        elif mime != 'text/plain':
                            text=(''.join(data) if isinstance(data,list) else data) if mime.startswith('text/') else canonical(data)
                            # Preserve all scientific output alternatives, not only
                            # repr '<IPython.core.display.HTML object>'. Inert data:
                            # no browser/rendering/network/script execution here.
                            outputs.append(text)
                            add_record(records, loc + f':output:{j+1}:{mime}', text)
                            if mime=='text/html':
                                for k,table in enumerate(inert_html_tables(text)):
                                    output_tables.append(table)
                                    add_record(records,loc+f':output:{j+1}:html:table:{k+1}',canonical(table),'table')
        return {'markdown': '\n'.join(markdown), 'code': '\n'.join(code), 'outputs_text': '\n'.join(outputs),
                'output_tables': output_tables, 'executed_cells': len(counts), 'error_outputs': errors}
    except (CandidateFailure, Invalid):
        raise
    except Exception as e:
        raise CandidateFailure('invalid notebook') from e


def extract(root):
    manifest = inventory(root)
    result = {'files': list(manifest), 'documents': {}, 'notebooks': {}, 'workbooks': {},
              'source_text': {}, 'all_text': ''}
    records, images = {}, []
    for rel in manifest:
        path = Path(root, rel)
        suffix = path.suffix.lower()
        if suffix == '.docx': result['documents'][rel] = docx(path, rel, records, images)
        elif suffix == '.pdf': result['documents'][rel] = pdf(path, rel, records, images)
        elif suffix == '.xlsx': result['workbooks'][rel] = workbook(path, rel, records, images)
        elif suffix == '.ipynb': result['notebooks'][rel] = notebook(path, rel, records, images)
        elif suffix in SOURCE:
            try: text = path.read_text(encoding='utf-8')
            except UnicodeError as e: raise CandidateFailure('source is not UTF-8') from e
            result['source_text'][rel] = text
            add_record(records, rel + ':source', text, 'code' if suffix in {'.py','.r','.sh'} else 'text')
        elif suffix in {'.png', '.jpg', '.jpeg', '.webp'}:
            add_image(images, records, rel, path.read_bytes())
        else:
            raise CandidateFailure('unsupported artifact type ' + suffix)
    result['all_text'] = '\n'.join(record['text'] for record in records.values())
    return {'extracted': result, 'records': records, 'images': images, 'manifest': manifest}


if __name__ == '__main__':
    import sys
    try:
        packet = {'status': 'ok', 'result': extract(sys.argv[1])}
    except CandidateFailure as e:
        packet = {'status': 'candidate_failure', 'error': str(e)}
    except Invalid as e:
        packet = {'status': 'invalid', 'code': e.code, 'error': str(e)}
    except ImportError:
        packet = {'status': 'invalid', 'code': 'parser_dependency_missing', 'error': 'required parser dependency unavailable'}
    except Exception:
        packet = {'status': 'invalid', 'code': 'parser_internal_error', 'error': 'trusted parser failed'}
    Path(sys.argv[2]).write_text(canonical(packet), encoding='utf-8')
