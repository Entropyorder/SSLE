import sys, json, time, tempfile, subprocess, uuid
from pathlib import Path
import uno
from com.sun.star.beans import PropertyValue

def p(n,v):
 x=PropertyValue();x.Name=n;x.Value=v;return x

def inspect(src,out):
 with tempfile.TemporaryDirectory(prefix='independent-lo-') as profile:
  pipe='check'+uuid.uuid4().hex
  cmd=['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--nologo','--nodefault','--nofirststartwizard','--accept=pipe,name='+pipe+';urp;StarOffice.ComponentContext']
  proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE);doc=None
  try:
   local=uno.getComponentContext();res=local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',local)
   for i in range(120):
    try:ctx=res.resolve('uno:pipe,name='+pipe+';urp;StarOffice.ComponentContext');break
    except Exception:
     if proc.poll() is not None:raise RuntimeError('native server failed '+str(proc.communicate()))
     time.sleep(.25)
   else:raise RuntimeError('native connection timed out')
   desktop=ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop',ctx)
   doc=desktop.loadComponentFromURL(Path(src).resolve().as_uri(),'_blank',0,(p('Hidden',True),p('ReadOnly',False),p('UpdateDocMode',3)))
   if doc is None:raise ValueError('native document not openable')
   fields=[];e=doc.getTextFields().createEnumeration()
   while e.hasMoreElements():
    f=e.nextElement();fields.append({'services':list(f.getSupportedServiceNames()),'display':f.getPresentation(False),'code':f.getPresentation(True)})
   bookmarks={}
   for name in doc.getBookmarks().getElementNames():
    anchor=doc.getBookmarks().getByName(name).getAnchor();bookmarks[name]=anchor.getString()
   result={'notes':[doc.getFootnotes().getByIndex(i).getAnchor().getString() for i in range(doc.getFootnotes().getCount())],'tables':doc.getTextTables().getCount(),'fields':fields,'bookmarks':bookmarks}
   doc.getTextFields().refresh();doc.refresh()
   doc.storeToURL(Path(out).resolve().as_uri(),(p('FilterName','writer_pdf_Export'),p('Overwrite',True),p('FilterData',uno.Any('[]com.sun.star.beans.PropertyValue',(p('ExportBookmarks',True),p('ExportBookmarksToPDFDestination',True))))))
   doc.close(True);doc=None;desktop.terminate();return result
  finally:
   if doc is not None:
    try:doc.close(True)
    except Exception:pass
   if proc.poll() is None:proc.terminate()
   try:proc.communicate(timeout=10)
   except subprocess.TimeoutExpired:proc.kill();proc.communicate()
if __name__=='__main__':
 try:print(json.dumps(inspect(sys.argv[1],sys.argv[2])))
 except Exception as exc:print(str(exc),file=sys.stderr);raise
