from pathlib import Path
import json,math,functools,zipfile,re
from lxml import etree as E
from PIL import ImageFont
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS={'w':W}
def q(s):return '{'+W+'}'+s
def load(p):return json.loads(Path(p).read_text())
def public(root):
    metadata={s['id']:s for s in load(root/'table_semantics.json')};tables=[]
    for t in load(root/'table_fragments.json')['tables']:
        a=[[None]*t['columns'] for _ in range(t['rows'])]
        for file in t['parts']:
            block=load(root/file)
            for row in block['rows']:
                assert len(row['cells'])==len(block['column_indices'])
                for j,text in zip(block['column_indices'],row['cells']):
                    i=row['source_row'];assert 0<=i<t['rows'] and 0<=j<t['columns'] and a[i][j] is None and type(text)==str
                    a[i][j]=text
        assert all(v is not None for row in a for v in row)
        s=metadata[t['table_id']];assert len(a[0])==s['columns']
        tables.append({'id':t['table_id'],'matrix':a,'spec':s,'regions':regions(a,s)})
    assert len(tables)==16 and tables[2]['id'].endswith('t004') and tables[3]['id'].endswith('t003')
    return tables

def regions(a,s):
    """Find semantic rectangles with ancestor-delimited horizontal header bands."""
    H=s['header_rows'];R=len(a);C=len(a[0]);taken=set();out=[]
    for r in range(R):
        for c in range(C):
            if (r,c) in taken:continue
            text=a[r][c];right=c+1;bottom=r+1
            if r<H and text:
                while right<C and a[r][right]==text and [a[k][right] for k in range(r)]==[a[k][c] for k in range(r)]:right+=1
                # A label repeated in exactly the same column interval is a vertical stub.
                while bottom<H and all(a[bottom][j]==text for j in range(c,right)) and (c==0 or a[bottom][c-1]!=text) and (right==C or a[bottom][right]!=text):bottom+=1
            elif r>=H and c in s['group_columns'] and text:
                parents=[j for j in s['group_columns'] if j<c]
                while bottom<R and a[bottom][c]==text and all(a[bottom][j]==a[r][j] for j in parents):bottom+=1
            coords={(i,j) for i in range(r,bottom) for j in range(c,right)}
            assert not coords&taken; taken|=coords
            out.append((r,c,bottom-r,right-c,text))
    return out

def parse_doc(path):
    with zipfile.ZipFile(path) as z:
        root=E.fromstring(z.read('word/document.xml'));styles=E.fromstring(z.read('word/styles.xml'))
    tables=[];body=root.find(q('body'));children=list(body)
    for node in body.findall(q('tbl')):
        trs=node.findall(q('tr'));widths=[int(x.get(q('w')))/(1440/25.4) for x in node.findall('w:tblGrid/w:gridCol',NS)];C=len(widths)
        matrix=[['']*C for _ in trs];rects=[];active={};font=[];headers=[];nosplit=[];cellwidth=True;hidden=False
        for r,tr in enumerate(trs):
            c=0;headers.append(tr.find('w:trPr/w:tblHeader',NS) is not None);nosplit.append(tr.find('w:trPr/w:cantSplit',NS) is not None)
            for tc in tr.findall(q('tc')):
                gs=tc.find('w:tcPr/w:gridSpan',NS);cs=int(gs.get(q('val'))) if gs is not None else 1
                assert c+cs<=C and cs>0
                ps=tc.findall(q('p'));text='\n'.join(''.join(p.xpath('.//w:t/text()',namespaces=NS)) for p in ps)
                vm=tc.find('w:tcPr/w:vMerge',NS)
                if vm is not None and vm.get(q('val'))!='restart':
                    if c not in active:raise ValueError('orphan vertical continuation')
                    ix=active[c];rr,cc,rs,span,value=rects[ix]
                    if span!=cs:raise ValueError('vertical width mismatch')
                    rects[ix]=(rr,cc,rs+1,span,value);text=value
                else:
                    rects.append((r,c,1,cs,text))
                    if vm is not None:active[c]=len(rects)-1
                    else:active.pop(c,None)
                for j in range(c,c+cs):matrix[r][j]=text
                tw=tc.find('w:tcPr/w:tcW',NS)
                if tw is None or abs(int(tw.get(q('w'),'0'))/(1440/25.4)-sum(widths[c:c+cs]))>.15:cellwidth=False
                for run in tc.findall('.//'+q('r')):
                    if not run.xpath('.//w:t',namespaces=NS):continue
                    size=run.find('w:rPr/w:sz',NS);rf=run.find('w:rPr/w:rFonts',NS)
                    font.append((float(size.get(q('val')))/2 if size is not None else None,rf.get(q('ascii')) if rf is not None else None))
                    if run.find('w:rPr/w:vanish',NS) is not None:hidden=True
                    scale=run.find('w:rPr/w:w',NS)
                    if scale is not None and scale.get(q('val'))!='100':hidden=True
                c+=cs
            if c!=C:raise ValueError('row grid coverage')
        idx=children.index(node);before=[];after=[]
        for x in reversed(children[:idx]):
            if x.tag==q('tbl'):break
            if x.tag==q('p'):before.insert(0,''.join(x.xpath('.//w:t/text()',namespaces=NS)))
        for x in children[idx+1:]:
            if x.tag==q('tbl'):break
            if x.tag==q('p'):after.append(''.join(x.xpath('.//w:t/text()',namespaces=NS)))
        sec=None
        for x in children[idx+1:]:
            if x.tag==q('sectPr'):sec=x;break
            cand=x.find('w:pPr/w:sectPr',NS)
            if cand is not None:sec=cand;break
        if sec is None:raise ValueError('table has no section')
        sz=sec.find(q('pgSz'));marg=sec.find(q('pgMar'))
        tables.append({'matrix':matrix,'regions':sorted(rects),'widths':widths,'fonts':font,'cellwidth':cellwidth,'hidden':hidden,'headers':headers,'nosplit':nosplit,'before':before,'after':after,'landscape':int(sz.get(q('w')))>int(sz.get(q('h'))),'margins':[int(marg.get(q(e)))/(1440/25.4) for e in ('top','bottom','left','right')],'line_numbers':sec.find(q('lnNumType')) is not None,'node':node})
    return {'tables':tables,'text':'\n'.join(root.xpath('//w:t/text()',namespaces=NS)),'root':root,'styles':styles}

@functools.lru_cache(maxsize=2)
def font(size):return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf',int(size*4))
@functools.lru_cache(maxsize=50000)
def advance(s,size):return font(size).getlength(s)/4

def cost(a,widths,size):
    if len(widths)!=len(a[0]) or not all(type(v) in (int,float) and math.isfinite(v) and v*72/25.4>6 for v in widths):raise ValueError('bad widths')
    avail=[v*72/25.4-6 for v in widths];lines=0;heights=0;over=0
    for row in a:
        counts=[max(1,math.ceil(advance(s,size)/v)) for s,v in zip(row,avail)]
        lines+=sum(counts);heights+=max(counts)*size*1.15+3
        over+=sum(max(0,advance(word,size)-v) for s,v in zip(row,avail) for word in s.split())
    return 20*over+lines+.02*heights+(21 if size==9 else 0)

def options(a):
    out=[];C=len(a[0]);lengths=[max(len(row[j]) for row in a) for j in range(C)]
    for land in (False,True):
        for strategy in ('equal','text_weighted','first_column_emphasis'):
            weights=[1.]*C if strategy=='equal' else [max(1,math.sqrt(n)) for n in lengths]
            if strategy=='first_column_emphasis':weights[0]*=1.8
            widths=[(247 if land else 160)*w/sum(weights) for w in weights]
            for size in (9,10):out.append({'landscape':land,'font_pt':size,'strategy':strategy,'column_widths_mm':widths,'estimated_cost':cost(a,widths,size)})
    return out

def optimal(opts,policy):
    pairs={b:a for a,b in policy['linked_table_pairs']}
    @functools.lru_cache(None)
    def dp(i,used,streak,last,size):
        if i==len(opts):return 39*last
        best=float('inf')
        for c in opts[i]:
            land=c['landscape'];f=c['font_pt'];n=streak+1 if land else 0
            if used+land>8 or n>2 or (i in pairs and (land!=last or f!=size)):continue
            best=min(best,c['estimated_cost']+39*(land!=last)+dp(i+1,used+land,n,land,f))
        return best
    return dp(0,0,0,False,10)
