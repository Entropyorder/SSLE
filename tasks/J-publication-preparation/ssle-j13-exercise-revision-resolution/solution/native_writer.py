"""Native Writer load, save, reopen and PDF export with an isolated profile."""
import json, os, subprocess, tempfile, time, uuid
from pathlib import Path
import uno
from com.sun.star.beans import PropertyValue

def prop(name, value):
    p = PropertyValue(); p.Name = name; p.Value = value; return p

def inspect(doc):
    page = doc.StyleFamilies.getByName('PageStyles').getByName('Standard')
    cursor = doc.CurrentController.getViewCursor()
    cursor.jumpToLastPage()
    return {'tables': doc.TextTables.Count, 'redlines': doc.Redlines.Count,
            'pages': cursor.Page, 'text': doc.Text.String,
            'page_width_100mm': page.Width, 'page_height_100mm': page.Height,
            'margins_100mm': [page.LeftMargin, page.RightMargin, page.TopMargin, page.BottomMargin]}

def process(path):
    path = Path(path).resolve()
    with tempfile.TemporaryDirectory(prefix='writer-native-') as temp:
        pipe = 'writer_' + uuid.uuid4().hex
        cmd = ['libreoffice', '-env:UserInstallation='+Path(temp, 'profile').as_uri(),
               '--headless', '--norestore', '--nodefault', '--accept=pipe,name='+pipe+';urp;StarOffice.ComponentContext']
        server = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        context = uno.getComponentContext()
        resolver = context.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver', context)
        try:
            for _ in range(150):
                try:
                    remote = resolver.resolve('uno:pipe,name='+pipe+';urp;StarOffice.ComponentContext'); break
                except Exception: time.sleep(.1)
            else: raise RuntimeError('Writer UNO connection timeout')
            desktop = remote.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop', remote)
            args = (prop('Hidden', True), prop('UpdateDocMode', 0), prop('ReadOnly', False))
            doc = desktop.loadComponentFromURL(path.as_uri(), '_blank', 0, args)
            if doc is None: raise RuntimeError('Writer did not load '+str(path))
            before = inspect(doc)
            pdf = path.with_suffix('.pdf')
            doc.storeToURL(pdf.as_uri(), (prop('FilterName', 'writer_pdf_Export'), prop('Overwrite', True)))
            saved = Path(temp, 'roundtrip.odt')
            doc.storeAsURL(saved.as_uri(), (prop('FilterName', 'writer8'), prop('Overwrite', True)))
            doc.close(True)
            doc = desktop.loadComponentFromURL(saved.as_uri(), '_blank', 0, args)
            after = inspect(doc); doc.close(True)
            if before['text'] != after['text'] or before['tables'] != after['tables'] or before['redlines'] != after['redlines']:
                raise RuntimeError('Native save/reopen changed content/state')
            desktop.terminate()
            return {'command': cmd, 'pdf': pdf.name, 'before': before, 'reopened': after,
                    'native_save_format': 'ODF Text', 'pdf_filter': 'writer_pdf_Export'}
        finally:
            try: server.wait(timeout=10)
            except subprocess.TimeoutExpired: server.terminate(); server.wait(timeout=10)

if __name__ == '__main__':
    import sys
    result = process(sys.argv[1])
    Path(sys.argv[2]).write_text(json.dumps(result, ensure_ascii=False, indent=2))
