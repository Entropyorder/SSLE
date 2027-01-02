import math,csv,json,hashlib,unicodedata,re,tempfile,os,sys
from pathlib import Path
from rewardkit import criterion,criteria
sys.path.insert(0,'/opt/taskgen')
from markdown_it import MarkdownIt
from html.parser import HTMLParser
class TextOnly(HTMLParser):
 def __init__(self):super().__init__();self.parts=[]
 def handle_data(self,data):self.parts.append(data)
def markdown_text(source):
 parser=TextOnly();parser.feed(MarkdownIt("commonmark", {"html":True}).render(source));return "".join(parser.parts)
G=json.loads(Path('/tests/trusted/reference.json').read_text());PAGES=[p['page_id'] for p in G['pages']];SONG='song' in G['task_id'];OUT=Path('/app/out');EQ=str.maketrans(dict(zip('眞爲攺囘淸㑹','真為改回清會')))
def norm(s):
 if not isinstance(s,str):return ''
 return ''.join(c for c in unicodedata.normalize('NFC',s).translate(EQ) if not c.isspace() and not unicodedata.category(c).startswith('P') and not '\u302a'<=c<='\u302f')
def load(name):
 try:
  p=OUT/name
  if p.is_symlink() or p.stat().st_size>4_000_000:return None
  text=p.read_text(encoding='utf-8');bad=lambda x:(_ for _ in ()).throw(ValueError(x))
  if name.endswith('.jsonl'):return [json.loads(s,parse_constant=bad) for s in text.splitlines() if s.strip()]
  if name.endswith('.csv'):return list(csv.DictReader(text.splitlines()))
  return text
 except (OSError,ValueError,UnicodeError):return None
raw=load('segments.jsonl');S=raw if isinstance(raw,list) and all(isinstance(s,dict) for s in raw) else []
def segments(page,kind=None):return [s for s in S if s.get('page_id')==page and (kind is None or s.get('kind')==kind)]
def text(page,kind=None):return ''.join(s.get('text','') for s in segments(page,kind) if isinstance(s.get('text'),str))
def dist(a,b):
 if len(b)>max(2000,len(a)*5):return max(len(a),len(b))
 previous=list(range(len(b)+1))
 for i,x in enumerate(a,1):
  current=[i]
  for j,y in enumerate(b,1):current.append(min(current[-1]+1,previous[j]+1,previous[j-1]+int(x!=y and x!='〓')))
  previous=current
 return previous[-1]
def match(g,c):return dist(norm(g),norm(c))==0
N=[sum(c!='〓' for c in norm(p['text'])) for p in G['pages']]
@criterion(description='Source page {idx} character-number-weighted editorial fidelity: exp(-character error rate / 0.03) with single-slot reference wildcards')
def characters(workspace,idx):
 actual=norm(text(PAGES[idx]));
 if not actual:return 0.
 gold=norm(G['pages'][idx]['text']);return math.exp(-dist(gold,actual)/(0.03*N[idx])) if N[idx] else 0.
for i,n in enumerate(N):criteria.characters(i,name=f'characters-{PAGES[i]}',weight=70*n/sum(N))
def schema(workspace):
 if not S or len(S)>5000:return False
 ids=[];orders={p:0 for p in PAGES};last=(-1,0)
 for s in S:
  if not {'id','page_id','order','kind','text'}<=s.keys():return False
  p=s.get('page_id')
  if p not in PAGES or type(s.get('order'))!=int or s.get('kind') not in ['heading','body'] or not isinstance(s.get('text'),str) or not s['text'].strip() or not isinstance(s.get('id'),str) or not s['id']:return False
  orders[p]+=1
  if s['order']!=orders[p] or (PAGES.index(p),s['order'])<=last:return False
  last=(PAGES.index(p),s['order']);ids.append(s['id'])
 return len(ids)==len(set(ids)) and all(segments(p,'body') for p in PAGES)
# Schema remains an unscored integrity prerequisite for structural criteria.
@criterion(description='Per-page printed headings match the source reference and are classified as heading')
def headings(workspace):
 if not S or not schema(workspace):return 0.
 good=0
 for p,g in zip(PAGES,G['pages']):
  expected=g['headings'][:]
  if not SONG and '牧師連眾㑹友接𠆧入㑹' in g['text']:expected.append('牧師連眾㑹友接𠆧入㑹')
  good+=match(''.join(expected),text(p,'heading'))
 return good/len(PAGES)
criteria.headings(name='printed-headings',weight=5)
@criterion(description='Editable Markdown has the complete ordered page anchors and agrees with the submitted per-page transcription')
def markdown(workspace):
 md=load('transcription.md')
 if not md or not S or not schema(workspace):return False
 pattern=re.compile(r'^.*(?:id=["\x27](page-\d{3})["\x27]|^#{1,6}\s+(page-\d{3})\s*$).*$',re.M);parts={};order=[];current=None;cursor=0
 for m in pattern.finditer(md):
  if current is not None:parts[current]=parts.get(current,'')+md[cursor:m.start()]
  p=m.group(1) or m.group(2)
  if p!=current:order.append(p)
  current=p;cursor=m.end()
 if current is not None:parts[current]=parts.get(current,'')+md[cursor:]
 if order!=PAGES:return False
 return sum(norm(markdown_text(parts.get(p,'')))==norm(text(p)) for p in PAGES)/len(PAGES)
criteria.markdown(name='editable-page-anchors',weight=2)
if SONG:
 @criterion(description='Upper and lower halves are correctly paired and ordered on the source page, with consistent segment text')
 def pairs(workspace):
  good=0;total=sum(len(g['couplets']) for g in G['pages'])
  for p,g in zip(PAGES,G['pages']):
   rows=segments(p,'body')
   for row,expected in zip(rows,g['couplets']):
    u,l=row.get('upper'),row.get('lower')
    good+=bool(isinstance(u,str) and isinstance(l,str) and match(expected['upper'],u) and match(expected['lower'],l) and norm(row.get('text',''))==norm(u+l))
  return good/total
 criteria.pairs(name='upper-lower-pair-order',weight=20)
 @criterion(description='Per-chapter title and submitted heading/pair references are correct, with unique IDs')
 def index(workspace):
  rows=load('chapters.csv')
  if not isinstance(rows,list) or not S:return 0.
  good=0;chapterids=[r.get('chapter_id') for r in rows]
  for p,g in zip(PAGES,G['pages']):
   rr=[r for r in rows if r.get('page_id')==p];hs=segments(p,'heading');bs=segments(p,'body')
   if len(rr)!=1 or len(hs)!=1 or not bs:continue
   r=rr[0]
   try:count=int(r.get('pair_count'))
   except (ValueError,TypeError):continue
   good+=bool(r.get('chapter_id') and chapterids.count(r['chapter_id'])==1 and match(g['headings'][0],r.get('title')) and r.get('heading_segment_id')==hs[0]['id'] and r.get('first_pair_id')==bs[0]['id'] and r.get('last_pair_id')==bs[-1]['id'] and count==len(bs))
  return good/max(len(PAGES),len(rows))
 criteria.index(name='chapter-index-links',weight=3)

else:
 @criterion(description='Adjacent source-page edges are correctly recorded and agree with the submitted body without adding text across page breaks')
 def joins(workspace,idx):
  rows=load('joins.csv') or [];p,q=PAGES[idx:idx+2];r=[r for r in rows if r.get('from_page')==p and r.get('to_page')==q]
  if len(r)!=1:return False
  def goldbody(g):
   s=g['text']
   for h in g['headings']:s=s.replace(h,'',1)
   return norm(s.replace('牧師連眾㑹友接𠆧入㑹','',1))
  a,b=norm(text(p,'body')),norm(text(q,'body'));return r[0].get('tail')==a[-8:] and r[0].get('head')==b[:8] and match(goldbody(G['pages'][idx])[-8:],a[-8:]) and match(goldbody(G['pages'][idx+1])[:8],b[:8])
 for i in range(len(PAGES)-1):criteria.joins(i,name=f'join-{PAGES[i]}-{PAGES[i+1]}',weight=20/(len(PAGES)-1))
 @criterion(description='Adjacent-page index links are unique, ordered and agree with the actual submitted body edges')
 def joincoverage(workspace):
  rows=load('joins.csv')
  if not isinstance(rows,list) or not S:return 0.
  good=0
  for i,(p,q) in enumerate(zip(PAGES,PAGES[1:])):
   rr=[r for r in rows if r.get('from_page')==p and r.get('to_page')==q]
   if len(rr)!=1 or i>=len(rows) or rows[i] is not rr[0]:continue
   a,b=norm(text(p,'body')),norm(text(q,'body'));r=rr[0]
   good+=bool(a and b and r.get('tail')==a[-8:] and r.get('head')==b[:8])
  return good/max(len(PAGES)-1,len(rows))
 criteria.joincoverage(name='join-index-integrity',weight=3)
