"""Trusted standalone Writer probe, executed in an unprivileged subprocess."""
import sys,subprocess,time,json,tempfile
from pathlib import Path
import uno
from com.sun.star.beans import PropertyValue

def prop(k,v):
    p=PropertyValue();p.Name=k;p.Value=v;return p

def main():
    src=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='verify-writer-') as profile:
        import socket
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        transport='socket,host=127.0.0.1,port='+str(port)+';urp;StarOffice.ComponentContext'
        cmd=['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--accept='+transport,'--norestore','--nodefault','--nofirststartwizard']
        proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        doc=None
        try:
            local=uno.getComponentContext();resolver=local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',local)
            ctx=None
            for _ in range(150):
                try:ctx=resolver.resolve('uno:'+transport);break
                except Exception:time.sleep(.1)
            if ctx is None:
                proc.terminate();stdout,stderr=proc.communicate(timeout=5)
                raise RuntimeError('Writer UNO connection failed; command='+str(cmd)+' exit='+str(proc.returncode)+' stdout='+stdout[-1500:]+' stderr='+stderr[-1500:])
            desktop=ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop',ctx)
            doc=desktop.loadComponentFromURL(src.as_uri(),'_blank',0,(prop('Hidden',True),prop('ReadOnly',True),prop('UpdateDocMode',0)))
            if doc is None:raise ValueError('Writer could not open candidate DOCX')
            vc=doc.getCurrentController().getViewCursor();tables=[]
            for name in doc.TextTables.getElementNames():
                t=doc.TextTables.getByName(name);cells=[]
                for cn in t.getCellNames():
                    cell=t.getCellByName(cn);text=cell.getString()
                    vc.gotoRange(cell.getStart(),False);p1=vc.getPage();pos1=vc.getPosition()
                    vc.gotoRange(cell.getEnd(),False);p2=vc.getPage();pos2=vc.getPosition()
                    cells.append({'name':cn,'text':text,'start_page':p1,'end_page':p2,'start_xy_100mm':[pos1.X,pos1.Y],'end_xy_100mm':[pos2.X,pos2.Y]})
                tables.append({'name':name,'cells':cells,'width_100mm':t.Width,'repeat_header':t.RepeatHeadline,'header_rows':t.HeaderRowCount})
            doc.storeToURL((out/'statistical_appendix.pdf').as_uri(),(prop('FilterName','writer_pdf_Export'),prop('Overwrite',True)))
            (out/'native.json').write_text(json.dumps({'tables':tables,'pages':doc.getCurrentController().PageCount,'writer_version':'7.4.7.2','command':cmd},ensure_ascii=False))
            doc.close(True);doc=None;desktop.terminate()
        finally:
            if doc is not None:
                try:doc.close(True)
                except Exception:pass
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=5)
if __name__=='__main__':main()
