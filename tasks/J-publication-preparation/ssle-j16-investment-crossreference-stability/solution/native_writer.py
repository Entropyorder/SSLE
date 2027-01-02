"""Open, refresh, save and render an editable document with isolated Writer."""
import os, sys, subprocess, tempfile, time, uuid, json
from pathlib import Path
import uno
from com.sun.star.beans import PropertyValue

def prop(name, value):
    p=PropertyValue(); p.Name=name; p.Value=value; return p

def process(source, destination, pdf):
    source=Path(source).resolve(); destination=Path(destination).resolve(); pdf=Path(pdf).resolve()
    with tempfile.TemporaryDirectory(prefix='writer-profile-') as tmp:
        pipe='writer_'+uuid.uuid4().hex
        cmd=['libreoffice','-env:UserInstallation='+Path(tmp).as_uri(),'--headless','--nologo','--nodefault','--nofirststartwizard','--accept=pipe,name='+pipe+';urp;StarOffice.ComponentContext']
        server=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        doc=None
        try:
            local=uno.getComponentContext()
            resolver=local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',local)
            ctx=None
            for _ in range(120):
                try: ctx=resolver.resolve('uno:pipe,name='+pipe+';urp;StarOffice.ComponentContext'); break
                except Exception:
                    if server.poll() is not None: raise RuntimeError('Writer server exited: '+str(server.communicate()))
                    time.sleep(.25)
            if ctx is None: raise RuntimeError('Writer connection deadline exceeded')
            desktop=ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop',ctx)
            doc=desktop.loadComponentFromURL(source.as_uri(),'_blank',0,(prop('Hidden',True),prop('UpdateDocMode',3),prop('ReadOnly',False)))
            if doc is None: raise RuntimeError('Writer could not load '+str(source))
            doc.getTextFields().refresh()
            doc.refresh()
            info={'source':str(source),'destination':str(destination),'pdf':str(pdf),'footnotes':doc.getFootnotes().getCount(),'tables':doc.getTextTables().getCount(),'bookmarks':list(doc.getBookmarks().getElementNames())}
            doc.storeToURL(destination.as_uri(),(prop('FilterName','Office Open XML Text'),prop('Overwrite',True)))
            doc.storeToURL(pdf.as_uri(),(prop('FilterName','writer_pdf_Export'),prop('Overwrite',True),prop('FilterData',uno.Any('[]com.sun.star.beans.PropertyValue',(prop('ExportBookmarks',True),prop('ExportBookmarksToPDFDestination',True),prop('UseTaggedPDF',True))))))
            doc.close(True);doc=None
            desktop.terminate()
            info['command']=cmd;info['status']='opened-refreshed-saved-rendered'
            return info
        finally:
            if doc is not None:
                try: doc.close(True)
                except Exception: pass
            if server.poll() is None:
                server.terminate()
            try: server.communicate(timeout=10)
            except subprocess.TimeoutExpired: server.kill();server.communicate()

if __name__=='__main__':
    if len(sys.argv)!=4: raise SystemExit('usage: native_writer.py INPUT.docx OUTPUT.docx OUTPUT.pdf')
    print(json.dumps(process(*sys.argv[1:]),ensure_ascii=False))
