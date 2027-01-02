import sys,json,subprocess,tempfile,time,uuid
from pathlib import Path
import uno
from com.sun.star.beans import PropertyValue

def prop(n,v):
    p=PropertyValue();p.Name=n;p.Value=v;return p

def main():
    source=Path(sys.argv[1]).resolve();dest=Path(sys.argv[2]).resolve()
    with tempfile.TemporaryDirectory(prefix='writer-check-') as tmp:
        pipe='a05_'+uuid.uuid4().hex
        cmd=['libreoffice','-env:UserInstallation='+Path(tmp).as_uri(),'--headless','--norestore','--nodefault','--accept=pipe,name='+pipe+';urp;StarOffice.ComponentContext']
        p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            local=uno.getComponentContext();resolver=local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',local)
            ctx=None
            for _ in range(80):
                try:ctx=resolver.resolve('uno:pipe,name='+pipe+';urp;StarOffice.ComponentContext');break
                except Exception:time.sleep(.15)
            if ctx is None:raise RuntimeError('Writer UNO listener unavailable')
            desktop=ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop',ctx)
            try:
                d=desktop.loadComponentFromURL(source.as_uri(),'_blank',0,(prop('Hidden',True),prop('ReadOnly',True),prop('MacroExecutionMode',4),prop('UpdateDocMode',0)))
            except Exception as exc:
                print('Candidate document rejected by Writer: '+str(exc),file=sys.stderr)
                raise SystemExit(3)
            if d is None:
                print('Writer cannot open submitted document',file=sys.stderr)
                raise SystemExit(3)
            tables=[]
            for name in d.TextTables.ElementNames:
                t=d.TextTables.getByName(name)
                tables.append({'name':name,'width':t.Width,'relative':t.IsWidthRelative,
                               'cells':{c:t.getCellByName(c).String for c in t.CellNames}})
            ps=[];enum=d.Text.createEnumeration()
            while enum.hasMoreElements():
                x=enum.nextElement()
                if x.supportsService('com.sun.star.text.Paragraph'):
                    ps.append({'text':x.String,'style':x.ParaStyleName,'font':x.CharFontName,'size':x.CharHeight,
                               'outline':x.OutlineLevel,'line_mode':x.ParaLineSpacing.Mode,'line_height':x.ParaLineSpacing.Height})
            pages=[];styles=d.StyleFamilies.getByName('PageStyles')
            for n in styles.ElementNames:
                s=styles.getByName(n)
                pages.append({'name':n,'width':s.Width,'height':s.Height,'left':s.LeftMargin,'right':s.RightMargin,'top':s.TopMargin,'bottom':s.BottomMargin})
            forms=[]
            for n in d.EmbeddedObjects.ElementNames:
                ob=d.EmbeddedObjects.getByName(n)
                forms.append({'name':n,'formula':getattr(ob.EmbeddedObject,'Formula','')})
            d.storeToURL(dest.as_uri(),(prop('FilterName','writer_pdf_Export'),prop('Overwrite',True),
                                      prop('FilterData',(prop('UseTaggedPDF',True),prop('ExportBookmarks',True)))))
            out={'tables':tables,'paragraphs':ps,'page_styles':pages,'embedded':forms,'graphics':d.GraphicObjects.Count,'text':d.Text.String}
            d.close(True);desktop.terminate()
            print(json.dumps(out,ensure_ascii=False))
        finally:
            if p.poll() is None:p.terminate()
            try:p.communicate(timeout=5)
            except subprocess.TimeoutExpired:p.kill();p.communicate()
if __name__=='__main__':main()
