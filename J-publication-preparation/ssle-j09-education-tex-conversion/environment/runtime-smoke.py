#!/usr/bin/python3
"""Disposable capability checks; not a manuscript converter or grader."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import uuid

import docx
from docx.oxml import parse_xml
import fitz
import lxml.etree
import openpyxl
import PIL.Image
import pymupdf
import uno
from com.sun.star.beans import PropertyValue


def run(args, **kwargs):
    result = subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=120, **kwargs)
    print(result.stdout, flush=True)
    return result.stdout


def prop(name, value):
    p = PropertyValue()
    p.Name, p.Value = name, value
    return p


def main():
    assert 'LibreOffice 7.4.7.2' in run(['libreoffice', '--version'])
    assert run(['pandoc', '--version']).splitlines()[0] == 'pandoc 3.11'
    run(['xelatex', '--version'])
    assert pymupdf.VersionBind == fitz.VersionBind == '1.26.7'
    for family in ('DejaVu Serif', 'DejaVu Sans', 'Noto Serif CJK SC'):
        assert family in run(['fc-match', '-f', '%{family}', family])
    materials = Path('/app/materials')
    for name in ('work_order.json', 'macro_scope_contract.json', 'scoring_contract.json',
                 'late_amendment.json', 'environment.json'):
        json.loads((materials / name).read_text())
    docx.Document(materials / 'target_template.docx')
    for name in ('main.tex', 'macros.tex', 'sections/body.tex'):
        assert (materials / 'latex' / name).stat().st_size > 0
    for image in (materials / 'figures').glob('*.png'):
        with PIL.Image.open(image) as opened:
            opened.verify()

    with tempfile.TemporaryDirectory(prefix='writer-native-smoke-') as temporary:
        root = Path(temporary)
        source = root / 'probe.docx'
        document = docx.Document()
        document.styles['Normal'].font.name = 'DejaVu Serif'
        document.add_heading('Native runtime probe', level=1)
        document.add_paragraph('Searchable Writer content 2026')
        table = document.add_table(rows=2, cols=2)
        for cell, text in zip((c for row in table.rows for c in row.cells),
                              ('Label', 'Value', 'probe', '1.25')):
            cell.text = text
        document.add_paragraph()._p.append(parse_xml(
            '<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
            '<m:f><m:num><m:r><m:t>1</m:t></m:r></m:num>'
            '<m:den><m:r><m:t>2</m:t></m:r></m:den></m:f></m:oMath>'))
        document.save(source)
        pipe = 'smoke_' + uuid.uuid4().hex
        process = subprocess.Popen([
            'libreoffice', '--headless', '--nologo', '--nodefault', '--norestore',
            '-env:UserInstallation=' + (root / 'profile').as_uri(),
            '--accept=pipe,name=' + pipe + ';urp;StarOffice.ComponentContext'],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        loaded = None
        try:
            local = uno.getComponentContext()
            resolver = local.ServiceManager.createInstanceWithContext(
                'com.sun.star.bridge.UnoUrlResolver', local)
            remote = None
            for attempt in range(100):
                try:
                    remote = resolver.resolve(
                        'uno:pipe,name=' + pipe + ';urp;StarOffice.ComponentContext')
                    break
                except Exception:
                    if process.poll() is not None:
                        raise RuntimeError('Writer exited before UNO became available')
                    time.sleep(0.2)
            assert remote is not None, 'Writer UNO connection timed out'
            desktop = remote.ServiceManager.createInstanceWithContext(
                'com.sun.star.frame.Desktop', remote)
            loaded = desktop.loadComponentFromURL(source.as_uri(), '_blank', 0,
                                                   (prop('Hidden', True),))
            assert loaded is not None
            assert 'Searchable Writer content 2026' in loaded.Text.String
            assert loaded.TextTables.Count == 1
            native_table = loaded.TextTables.getByIndex(0)
            assert native_table.Rows.Count == 2 and native_table.Columns.Count == 2
            assert native_table.getCellByName('B2').String == '1.25'
            assert loaded.EmbeddedObjects.Count >= 1, 'OMML not imported as native math'
            embedded = loaded.EmbeddedObjects.getByIndex(0).Model
            assert embedded.getPropertySetInfo().hasPropertyByName('Formula'), 'Missing native formula model'
            print('Writer native formula:', embedded.Formula, flush=True)
            assert 'over' in embedded.Formula, embedded.Formula
            pdf = root / 'probe.pdf'
            loaded.storeToURL(pdf.as_uri(), (prop('FilterName', 'writer_pdf_Export'),))
            with fitz.open(pdf) as rendered:
                text = ''.join(page.get_text() for page in rendered)
                assert 'Searchable Writer content 2026' in text
                assert '1.25' in text
                assert all(page.rect.width > 500 for page in rendered)
            loaded.close(True)
            loaded = None
            desktop.terminate()
        finally:
            if loaded is not None:
                loaded.close(True)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=10)
        markdown = root / 'probe.md'
        markdown.write_text('# Converter probe\n\nNative math $x^2$ and editable text.\n')
        run(['pandoc', str(markdown), '-o', str(root / 'pandoc.docx')])
        assert docx.Document(root / 'pandoc.docx').paragraphs
        tex = root / 'probe.tex'
        tex.write_text('\\documentclass{article}\n\\usepackage{fontspec}\n'
                       '\\setmainfont{DejaVu Serif}\n\\begin{document}\n'
                       'Offline XeLaTeX probe $x^2$\n\\end{document}\n')
        run(['xelatex', '-interaction=nonstopmode', '-halt-on-error',
             '-output-directory', str(root), str(tex)], cwd=root)
        with fitz.open(root / 'probe.pdf') as rendered:
            assert 'Offline XeLaTeX probe' in ''.join(p.get_text() for p in rendered)
    print('Offline native Writer reopen, table/math structure, searchable PDF, Pandoc and XeLaTeX smoke passed.')


if __name__ == '__main__':
    main()
