"""Reopen native documents with the installed Writer and export the loaded state."""
import json, os, subprocess, sys, tempfile, time, uuid
from pathlib import Path
import uno
from com.sun.star.beans import PropertyValue

def prop(name,value):
    p=PropertyValue();p.Name=name;p.Value=value;return p

def inspect(source,pdf):
    with tempfile.TemporaryDirectory(prefix='writer-profile-') as profile:
        pipe='writer_'+uuid.uuid4().hex
        env=dict(os.environ)
        for key in ('XDG_RUNTIME_DIR','XDG_CACHE_HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','DBUS_SESSION_BUS_ADDRESS','SESSION_MANAGER','DISPLAY','WAYLAND_DISPLAY','URE_BOOTSTRAP','UNO_PATH'):
            env.pop(key,None)
        home=Path(profile)/'home';home.mkdir()
        runtime=Path(profile)/'runtime';runtime.mkdir(mode=0o700)
        env.update(HOME=str(home),USER=__import__('pwd').getpwuid(os.getuid()).pw_name,LOGNAME=__import__('pwd').getpwuid(os.getuid()).pw_name,XDG_RUNTIME_DIR=str(runtime),XDG_CACHE_HOME=str(home/'cache'),XDG_CONFIG_HOME=str(home/'config'),SAL_USE_VCLPLUGIN='svp')
        cmd=['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--norestore','--nodefault','--accept=pipe,name='+pipe+';urp;StarOffice.ComponentContext']
        process=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,env=env)
        doc=None
        try:
            local=uno.getComponentContext();resolver=local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',local)
            for i in range(150):
                try:ctx=resolver.resolve('uno:pipe,name='+pipe+';urp;StarOffice.ComponentContext');break
                except Exception:time.sleep(.1)
            else:
                process.terminate()
                try:_,stderr=process.communicate(timeout=5)
                except subprocess.TimeoutExpired:process.kill();_,stderr=process.communicate()
                diagnostic=stderr.decode(errors='replace')
                raise RuntimeError('Writer UNO startup failed; command='+repr(cmd)+' exit='+str(process.returncode)+' stderr='+diagnostic[:5000]+'\n[tail]\n'+diagnostic[-1000:])
            desktop=ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop',ctx)
            doc=desktop.loadComponentFromURL(Path(source).resolve().as_uri(),'_blank',0,(prop('Hidden',True),prop('ReadOnly',True),prop('UpdateDocMode',0)))
            if doc is None:raise ValueError('Writer did not open '+str(source))
            pages=[];styles=doc.StyleFamilies.getByName('PageStyles')
            for name in styles.ElementNames:
                s=styles.getByName(name)
                if s.isInUse():pages.append({'name':name,'width':s.Width,'height':s.Height,'left':s.LeftMargin,'right':s.RightMargin,'top':s.TopMargin,'bottom':s.BottomMargin})
            tables=[]
            for name in doc.TextTables.ElementNames:
                t=doc.TextTables.getByName(name)
                tables.append({'name':name,'rows':t.Rows.Count,'cells':{c:t.getCellByName(c).String for c in t.CellNames}})
            cursor=doc.CurrentController.getViewCursor();cursor.jumpToLastPage();count=cursor.Page
            result={'writer':subprocess.check_output(['libreoffice','--version'],text=True).strip(),'page_styles':pages,'tables':tables,'pages':count,'shapes':doc.DrawPage.Count,'text':doc.Text.String,'redlines':doc.Redlines.Count,'fields':doc.TextFields.createEnumeration().hasMoreElements(),'export_command':cmd,'source':str(source),'pdf':str(pdf)}
            doc.storeToURL(Path(pdf).resolve().as_uri(),(prop('FilterName','writer_pdf_Export'),prop('Overwrite',True)))
            return result
        finally:
            if doc is not None:doc.close(True)
            process.terminate()
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait()
if __name__=='__main__':
    print(json.dumps(inspect(sys.argv[1],sys.argv[2]),ensure_ascii=False))
