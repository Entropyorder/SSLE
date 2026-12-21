"""Disposable environment capability check; not an article reconstruction."""
import json
import re
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

import docx
import fitz
import uno
from com.sun.star.beans import PropertyValue


def prop(name, value):
    p = PropertyValue()
    p.Name, p.Value = name, value
    return p


def main():
    version = subprocess.check_output(['libreoffice', '--version'], text=True).strip()
    assert 'LibreOffice 7.4.7.2' in version, version
    assert fitz.VersionBind == '1.26.7'
    for command in (['pandoc', '--version'], ['xelatex', '--version']):
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, timeout=20)
    for family in ('DejaVu Serif', 'DejaVu Sans', 'Noto Serif CJK SC'):
        matched = subprocess.check_output(['fc-match', '-f', '%{family}', family], text=True)
        assert family in matched, (family, matched)
    root = Path('/app/materials')
    order = json.loads((root / 'work_order.json').read_text())
    assert order['id'] == 'A03-1'
    spec = json.loads((root / 'press_sheet_spec.json').read_text())
    assert spec['leaf_count'] == 21
    with fitz.open(root / 'target_layout.pdf') as source:
        assert len(source) == len(spec['sheets'])
        assert any('PRESS LEAF' in page.get_text() for page in source)
        assert source[0].get_pixmap(matrix=fitz.Matrix(0.2, 0.2)).width > 0
    from PIL import Image
    for name in ('pone.0324794.g001.png', 'pone.0324794.g002.png', 'pone.0324794.g003.png'):
        with Image.open(root / 'figures' / name) as im:
            im.verify()

    with tempfile.TemporaryDirectory(prefix='seed-native-smoke-') as temporary:
        directory = Path(temporary)
        candidate = directory / 'capability.docx'
        roundtrip = directory / 'roundtrip.docx'
        pdf = directory / 'roundtrip.pdf'
        document = docx.Document()
        section = document.sections[0]
        section.page_width, section.page_height = docx.shared.Mm(210), docx.shared.Mm(297)
        section.top_margin = section.bottom_margin = docx.shared.Mm(25)
        section.left_margin = section.right_margin = docx.shared.Mm(25)
        style = document.styles['Normal']
        style.font.name, style.font.size = 'DejaVu Serif', docx.shared.Pt(11)
        document.add_heading('Native capability probe', level=1)
        document.add_paragraph('Editable smoke text 123.45, not article content.')
        table = document.add_table(rows=3, cols=2)
        table.cell(0, 0).merge(table.cell(0, 1)).text = 'Merged native heading'
        table.cell(1, 0).text, table.cell(1, 1).text = 'Alpha', '123.45'
        table.cell(2, 0).text, table.cell(2, 1).text = 'Beta', '6.70'
        document.save(candidate)
        pipe = 'seed_' + uuid.uuid4().hex
        command = ['libreoffice', '-env:UserInstallation=' + (directory / 'profile').as_uri(),
                   '--headless', '--nologo', '--nodefault', '--nofirststartwizard',
                   '--accept=pipe,name=' + pipe + ';urp;StarOffice.ComponentContext']
        with (directory / 'writer.log').open('w') as log:
            process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
            desktop = None
            loaded = None
            try:
                local = uno.getComponentContext()
                resolver = local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver', local)
                deadline = time.monotonic() + 35
                while True:
                    try:
                        context = resolver.resolve('uno:pipe,name=' + pipe + ';urp;StarOffice.ComponentContext')
                        break
                    except Exception:
                        if time.monotonic() >= deadline or process.poll() is not None:
                            raise RuntimeError('Writer UNO start failed: ' + (directory / 'writer.log').read_text())
                        time.sleep(0.25)
                desktop = context.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop', context)
                options = (prop('Hidden', True), prop('ReadOnly', False), prop('UpdateDocMode', 0))
                loaded = desktop.loadComponentFromURL(candidate.as_uri(), '_blank', 0, options)
                assert loaded is not None
                assert 'Editable smoke text 123.45' in loaded.Text.String
                assert loaded.TextTables.Count == 1
                native_table = loaded.TextTables.getByIndex(0)
                assert native_table.Rows.Count == 3
                assert 'B1' not in native_table.getCellNames(), native_table.getCellNames()
                assert native_table.getCellByName('B2').String == '123.45'
                pages = loaded.StyleFamilies.getByName('PageStyles')
                page_style = pages.getByName(loaded.CurrentController.ViewCursor.PageStyleName)
                assert abs(page_style.Width - 21000) < 100
                assert abs(page_style.Height - 29700) < 100
                assert abs(page_style.LeftMargin - 2500) < 100
                loaded.storeAsURL(roundtrip.as_uri(), (prop('FilterName', 'Office Open XML Text'), prop('Overwrite', True)))
                loaded.close(True)
                loaded = desktop.loadComponentFromURL(roundtrip.as_uri(), '_blank', 0, options)
                assert loaded.TextTables.Count == 1
                assert loaded.TextTables.getByIndex(0).getCellByName('B3').String == '6.70'
                assert 'Merged native heading' in loaded.TextTables.getByIndex(0).getCellByName('A1').String
                loaded.storeToURL(pdf.as_uri(), (prop('FilterName', 'writer_pdf_Export'), prop('Overwrite', True)))
                loaded.close(True)
                loaded = None
                with fitz.open(pdf) as rendered:
                    text = '\n'.join(page.get_text() for page in rendered)
                    assert 'Editable smoke text 123.45' in text
                    assert 'Merged native heading' in text and '6.70' in text
                    assert abs(rendered[0].rect.width - 595.28) < 2
                    assert abs(rendered[0].rect.height - 841.89) < 2
                reopened = docx.Document(roundtrip)
                assert len(reopened.tables) == 1
                assert reopened.tables[0].cell(1, 1).text == '123.45'
                assert reopened.paragraphs[0].style.style_id == 'Heading1'
                print(json.dumps({'native_software': version, 'writer_reopen': True,
                                  'editable_table_and_merge': True, 'a4_geometry': True,
                                  'searchable_pdf': True, 'source_readable': True}))
            finally:
                if loaded is not None:
                    loaded.close(True)
                if desktop is not None:
                    desktop.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)


if __name__ == '__main__':
    main()
