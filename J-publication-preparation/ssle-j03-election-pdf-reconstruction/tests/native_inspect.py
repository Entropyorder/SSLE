#!/usr/bin/python3
"""Trusted native inspection helper, executed in an unprivileged child."""
import sys,json,time,uuid,subprocess
from pathlib import Path
import uno
from com.sun.star.beans import PropertyValue

def prop(k,v):
    p=PropertyValue();p.Name=k;p.Value=v;return p

def inspect(source,dest):
    dest=Path(dest);dest.mkdir(exist_ok=True);pipe='v_'+uuid.uuid4().hex[:12]
    command=['libreoffice','-env:UserInstallation='+(dest/'profile').as_uri(),'--headless','--nologo','--nodefault','--nofirststartwizard','--accept=pipe,name='+pipe+';urp;StarOffice.ComponentContext']
    log=(dest/'writer.log').open('w');process=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT);desktop=None;loaded=None
    try:
        ctx=uno.getComponentContext();resolver=ctx.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',ctx);deadline=time.monotonic()+30
        while True:
            try:remote=resolver.resolve('uno:pipe,name='+pipe+';urp;StarOffice.ComponentContext');break
            except Exception:
                if process.poll() is not None or time.monotonic()>deadline:
                    log.flush();raise RuntimeError('Native Writer listener unavailable; exit='+str(process.poll())+'; '+(dest/'writer.log').read_text()[-2000:])
                time.sleep(.2)
        desktop=remote.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop',remote)
        loaded=desktop.loadComponentFromURL(Path(source).resolve().as_uri(),'_blank',0,(prop('Hidden',True),prop('ReadOnly',True),prop('UpdateDocMode',0),prop('MacroExecutionMode',4)))
        if loaded is None:raise ValueError('Writer could not open native DOCX')
        tables=[]
        for i in range(loaded.TextTables.Count):
            table=loaded.TextTables.getByIndex(i);names=table.getCellNames();tables.append({'rows':table.Rows.Count,'names':list(names),'cells':{n:table.getCellByName(n).String for n in names}})
        paragraphs=[];e=loaded.Text.createEnumeration()
        while e.hasMoreElements():
            obj=e.nextElement()
            if obj.supportsService('com.sun.star.text.Paragraph'):
                paragraphs.append({'text':obj.String,'style':obj.ParaStyleName,'font':obj.CharFontName,'size':obj.CharHeight})
        pages=loaded.StyleFamilies.getByName('PageStyles');style=pages.getByName(loaded.CurrentController.ViewCursor.PageStyleName)
        result={'text':loaded.Text.String,'tables':tables,'paragraphs':paragraphs,'graphics':loaded.GraphicObjects.Count,'page':{k:getattr(style,k) for k in ['Width','Height','LeftMargin','RightMargin','TopMargin','BottomMargin','FooterIsOn','FooterHeight']}}
        loaded.storeToURL((dest/'rerender.pdf').as_uri(),(prop('FilterName','writer_pdf_Export'),prop('Overwrite',True)))
        (dest/'native.json').write_text(json.dumps(result,ensure_ascii=False))
        print(json.dumps({'native_json':str(dest/'native.json'),'rerender_pdf':str(dest/'rerender.pdf'),'table_count':len(tables)}))
    finally:
        if loaded is not None:loaded.close(True)
        if desktop is not None:desktop.terminate()
        try:process.wait(timeout=10)
        except subprocess.TimeoutExpired:process.kill();process.wait()
        log.close()
if __name__=='__main__':inspect(sys.argv[1],sys.argv[2])
