"""Independent Writer API observer, invoked in a demoted subprocess."""
import json, subprocess, sys, time, uuid
from pathlib import Path
import uno
from com.sun.star.beans import PropertyValue

def p(k,v):
    x=PropertyValue(); x.Name=k; x.Value=v; return x

source=Path(sys.argv[1]).resolve(); out=Path(sys.argv[2]).resolve(); out.mkdir(exist_ok=True)
assert source.is_file() and source.read_bytes()[:2]==b'PK', 'Native observer fixture is not readable ZIP'
pipe='observe_'+uuid.uuid4().hex
cmd=['libreoffice','-env:UserInstallation='+str((out/'profile').as_uri()),'--headless','--norestore','--nodefault','--accept=pipe,name='+pipe+';urp;StarOffice.ComponentContext']
server=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
try:
    c=uno.getComponentContext(); r=c.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',c)
    for i in range(200):
        try: remote=r.resolve('uno:pipe,name='+pipe+';urp;StarOffice.ComponentContext'); break
        except Exception: time.sleep(.1)
    else: raise RuntimeError('Cannot connect to Writer observer')
    desktop=remote.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop',remote)
    def load(path):
        options=[p('Hidden',True),p('ReadOnly',False),p('UpdateDocMode',0)]
        if path.suffix=='.docx':options.append(p('FilterName','Office Open XML Text'))
        d=desktop.loadComponentFromURL(path.as_uri(),'_blank',0,tuple(options))
        if d is None: raise ValueError('Unreadable native artifact')
        return d
    def observe(d):
        c=d.CurrentController.getViewCursor(); c.jumpToLastPage()
        return {'text':d.Text.String,'tables':d.TextTables.Count,'redlines':d.Redlines.Count,'pages':c.Page,
                'table_texts':[[cell.String for cell in [t.getCellByName(n) for n in t.CellNames]] for t in [d.TextTables.getByIndex(i) for i in range(d.TextTables.Count)]]}
    d=load(source); a=observe(d)
    d.storeToURL((out/'render.pdf').as_uri(),(p('FilterName','writer_pdf_Export'),p('Overwrite',True)))
    d.storeAsURL((out/'saved.odt').as_uri(),(p('FilterName','writer8'),p('Overwrite',True))); d.close(True)
    d=load(out/'saved.odt'); b=observe(d)
    d.storeToURL((out/'rerender.pdf').as_uri(),(p('FilterName','writer_pdf_Export'),p('Overwrite',True))); d.close(True)
    desktop.terminate()
    (out/'observation.json').write_text(json.dumps({'command':cmd,'initial':a,'reopened':b},ensure_ascii=False))
finally:
    try: server.wait(timeout=8)
    except subprocess.TimeoutExpired: server.terminate(); server.wait(timeout=8)
