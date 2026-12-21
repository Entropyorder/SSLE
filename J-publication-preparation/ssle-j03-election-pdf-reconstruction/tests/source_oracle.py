"""Independent evidence extraction from licensed public PDF, never reference outputs."""
from pathlib import Path
import json,re,unicodedata,io,hashlib
import pymupdf as fitz
from PIL import Image,ImageChops,ImageStat

INPUT=Path('/tests/inputs')
def canonical(s):
    return ''.join(c for c in unicodedata.normalize('NFKC',s).casefold() if c.isalnum())
def words(s):return re.findall(r'\w+',unicodedata.normalize('NFKC',s).casefold())
def pixel_distance(a,b):
    a=Image.open(io.BytesIO(a)).convert('RGB');b=Image.open(io.BytesIO(b)).convert('RGB')
    if abs(a.width/a.height-b.width/b.height)>.025:return 255
    a=a.resize((240,240));b=b.resize((240,240));return sum(ImageStat.Stat(ImageChops.difference(a,b)).mean)/3

def ruling_paths(page):
    stack=[];paths=[]
    for item in page.get_drawings(extended=True):
        depth=item.get('level',0)
        stack=[x for x in stack if x[0]<depth]
        if item['type']=='clip':stack.append((depth,fitz.Rect(item['scissor'])));continue
        if item['type'] not in ('s','f','fs'):continue
        r=fitz.Rect(item['rect'])+(-.5,-.5,.5,.5)
        if any(c.is_empty or not c.intersects(r) for _,c in stack):continue
        paths.append({k:v for k,v in item.items() if k!='level'})
    return paths

def extract():
    spec=json.loads((INPUT/'press_sheet_spec.json').read_text());source=fitz.open(INPUT/'target_layout.pdf');mapping={};physical=[]
    assert len(source)==len(spec['sheets'])
    for index,geometry in enumerate(spec['sheets']):
        page=source[index];page.set_rotation(0)
        for slot,rect in enumerate(geometry['slots']):
            text=page.get_text(clip=fitz.Rect(rect));numbers=re.findall(r'PRESS LEAF\s+(\d+)',text)
            if not text.strip():continue
            assert len(numbers)==1,(index,slot,numbers)
            n=int(numbers[0]);assert n not in mapping
            mapping[n]=(index,rect);physical.append({'leaf':n,'physical_page':index+1,'slot':slot+1,'crop_pt':rect})
    assert sorted(mapping)==list(range(1,22)),mapping
    leaves=fitz.open()
    for n in sorted(mapping):
        index,rect=mapping[n];r=fitz.Rect(rect);p=leaves.new_page(width=r.width,height=r.height);p.show_pdf_page(p.rect,source,index,clip=r)
    prose=[];tables=[];images=[];heads=[];semantics=[];leaf_text=[];events=[]
    for number,page in enumerate(leaves,1):
        finder=page.find_tables(paths=ruling_paths(page));boxes=[fitz.Rect(t.bbox) for t in finder.tables];objects=[];texts=[]
        for table in finder.tables:
            rows=table.extract();xs=sorted(set(round(c[0],2) for c in table.cells if c)|set(round(c[2],2) for c in table.cells if c));ys=sorted(set(round(c[1],2) for c in table.cells if c)|set(round(c[3],2) for c in table.cells if c));merges=[]
            if len(xs)==table.col_count+1 and len(ys)==table.row_count+1:
                for c in table.cells:
                    if not c:continue
                    x,y,xx,yy=[round(z,2) for z in c];r,col=ys.index(y),xs.index(x);rs,cs=ys.index(yy)-r,xs.index(xx)-col
                    if rs>1 or cs>1:merges.append((r,col,rs,cs))
            entry={'leaf':number,'rows':rows,'merges':merges,'bbox':list(table.bbox)};tables.append(entry);objects.append((table.bbox[1],'table',entry))
        for block in page.get_text('dict')['blocks']:
            rect=fitz.Rect(block['bbox'])
            if rect.y0<40 or rect.y1>page.rect.height-45:continue
            if any((rect&r).get_area()>rect.get_area()/2 for r in boxes):continue
            if block['type']==1:
                visible=page.get_pixmap(clip=rect).tobytes('png')
                # get_text returns clipped/occluded XObjects too; scientific objects must actually be visible.
                if pixel_distance(visible,block['image'])>12:continue
                image={'leaf':number,'bytes':block['image'],'bbox':list(rect)};images.append(image);objects.append((rect.y0,'image',image));continue
            lines=[]
            for line in block.get('lines',[]):
                ss=[s for s in line['spans'] if not(s['bbox'][2]<68 and re.fullmatch(r'\s*\d+\s*',s['text']))]
                if ss:lines.append(ss)
            spans=[s for line in lines for s in line];text=' '.join(''.join(s['text'] for s in line) for line in lines).strip()
            if not text or 'PRESS LEAF' in text or re.fullmatch(r'Page\s*\d+\s*/\s*\d+',text):continue
            if rect.x1<65 and re.fullmatch(r'[\s\d]+',text):continue
            entry={'leaf':number,'text':text,'bbox':list(rect),'spans':spans,'lines':len(lines)};objects.append((rect.y0,'text',entry))
            # Visual heading hierarchy comes from font size and weight, not candidate style labels.
            if all(s['flags']&16 for s in spans if s['text'].strip()) and len(text)<150:
                size=max(s['size'] for s in spans)
                if size<=15:
                    level=1 if size>=13 else 2 if size>=11.5 else 3
                    if heads and heads[-1]['leaf']==number and heads[-1]['level']==level and rect.y0-heads[-1]['bbox'][3]<size*.9:
                        heads[-1]['text']+=' '+text;heads[-1]['bbox']=list(rect)
                    else:heads.append({'text':text,'level':level,'leaf':number,'bbox':list(rect)})
            for s in spans:
                if s['flags']&(1|2|16) and len(canonical(s['text']))>=2:semantics.append({'text':s['text'],'bold':bool(s['flags']&16),'italic':bool(s['flags']&2),'super':bool(s['flags']&1),'leaf':number})
        for y,kind,obj in sorted(objects,key=lambda x:(x[0],{'table':0,'image':1,'text':2}[x[1]])):
            events.append((kind,obj))
            if kind=='text':prose.append(obj);texts.append(obj['text'])
        leaf_text.append(' '.join(texts))
    source.close();leaves.close()
    assert len(tables)==2,(len(tables),'Expected actual two scientific tables')
    assert len(images)==3,(len(images),'Expected actual three source figures')
    assert prose and any('References'==p['text'] for p in prose)
    return {'physical':physical,'prose':prose,'tables':tables,'images':images,'headings':heads,'semantics':semantics,'leaf_text':leaf_text,'events':events}
