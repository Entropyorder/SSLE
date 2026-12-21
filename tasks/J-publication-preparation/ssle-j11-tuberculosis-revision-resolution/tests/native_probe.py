"""Independent native application inspection, executed outside the scorer process."""
import sys,json,time,tempfile,subprocess,uuid
from pathlib import Path
import uno
from com.sun.star.beans import PropertyValue

def pv(n,v):
    x=PropertyValue();x.Name=n;x.Value=v;return x

def main(src,pdf):
    with tempfile.TemporaryDirectory(prefix='verify-writer-') as profile:
        pipe='verify'+uuid.uuid4().hex
        cmd=['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--norestore','--nodefault','--accept=pipe,name='+pipe+';urp;StarOffice.ComponentContext']
        process=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        doc=None
        try:
            local=uno.getComponentContext();r=local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',local)
            for _ in range(200):
                try:ctx=r.resolve('uno:pipe,name='+pipe+';urp;StarOffice.ComponentContext');break
                except Exception:time.sleep(.1)
            else:raise RuntimeError('native verifier Writer failed to start')
            desktop=ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop',ctx)
            doc=desktop.loadComponentFromURL(Path(src).resolve().as_uri(),'_blank',0,(pv('Hidden',True),pv('ReadOnly',True),pv('UpdateDocMode',0)))
            if doc is None:raise ValueError('Invalid native document')
            tabs=[]
            for name in doc.TextTables.ElementNames:
                t=doc.TextTables.getByName(name);tabs.append({'rows':t.Rows.Count,'cells':{n:t.getCellByName(n).String for n in t.CellNames}})
            pages=[]
            for n in doc.StyleFamilies.getByName('PageStyles').ElementNames:
                s=doc.StyleFamilies.getByName('PageStyles').getByName(n)
                if s.isInUse():pages.append({k:getattr(s,k) for k in ['Width','Height','LeftMargin','RightMargin','TopMargin','BottomMargin','HeaderIsOn','HeaderHeight','FooterIsOn','FooterHeight']})
            obj=doc.EmbeddedObjects;math=[]
            for n in obj.ElementNames:
                x=obj.getByName(n).EmbeddedObject
                try:math.append(x.Formula)
                except Exception:math.append(x.ImplementationName)
            red=[];e=doc.Redlines.createEnumeration()
            while e.hasMoreElements():
                x=e.nextElement();red.append({'author':x.RedlineAuthor,'type':x.RedlineType})
            fields=[];e=doc.TextFields.createEnumeration()
            while e.hasMoreElements():fields.append(e.nextElement().getPresentation(False))
            doc.storeToURL(Path(pdf).resolve().as_uri(),(pv('FilterName','writer_pdf_Export'),pv('Overwrite',True)))
            print(json.dumps({'tables':tabs,'page_styles':pages,'math':math,'redlines':red,'fields':fields,'shapes':doc.DrawPage.Count,'text':doc.Text.String},ensure_ascii=False))
        finally:
            if doc is not None:doc.close(True)
            process.terminate()
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait()
if __name__=='__main__':main(sys.argv[1],sys.argv[2])
