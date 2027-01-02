import argparse,csv,json,hashlib,sys,unicodedata,re
from pathlib import Path
EQ=str.maketrans(dict(zip('眞爲攺囘淸㑹','真為改回清會')))
def norm(s):return ''.join(c for c in unicodedata.normalize('NFC',s).translate(EQ) if not c.isspace() and not unicodedata.category(c).startswith('P') and not '\u302a'<=c<='\u302f')
def main():
 p=argparse.ArgumentParser();p.add_argument('--materials',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();data=json.loads(Path(__file__).with_name('reference_data.json').read_text());scope=json.loads((a.materials/'scope.json').read_text());source=a.materials/'scope.json'
 for item in scope['pages']:
  p=a.materials/item['file']
  if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:raise ValueError('source PNG missing, damaged or SHA256 mismatch')
 if a.out.exists() and (not a.out.is_dir() or any(a.out.iterdir())):raise ValueError('output directory must be empty')
 song=False;seg=[];chapters=[];issues=[];md=[]
 for page in data['pages']:
  pid=page['page_id'];parts=[]
  if song:
   parts=[dict(kind='heading',text=page['headings'][0])]+[dict(kind='body',upper=x['upper'],lower=x['lower'],text=x['upper']+' '+x['lower']) for x in page['couplets']]
  else:
   s=page['text'];headings=page['headings'][:]
   role='牧師連眾㑹友接𠆧入㑹'
   if role in s:headings.append(role)
   positions=sorted((s.index(h),h) for h in headings);cursor=0
   for position,h in positions:
    if s[cursor:position].strip():parts.append(dict(kind='body',text=s[cursor:position].strip()))
    parts.append(dict(kind='heading',text=h));cursor=position+len(h)
   if s[cursor:].strip():parts.append(dict(kind='body',text=s[cursor:].strip()))
  current=[]
  for order,part in enumerate(parts,1):
   record=dict(id=f'{pid}-s{order}',page_id=pid,order=order,**part);current.append(record);seg.append(record);offset=0
   for c in record['text']:
    if c.isspace():continue
    offset+=1
    if c=='〓':issues.append(dict(page_id=pid,segment_id=record['id'],char_index=offset,candidates='',reason='字形或编码未定，保留单字位供复核，不作无据补写。',evidence=f'原件文件页{page["pdf_page"]}，所引段内去空白第{offset}码点；以该段上下文定位。'))
  if song:chapters.append(dict(chapter_id=f'chapter-{page["pdf_page"]}',title=page['headings'][0],page_id=pid,heading_segment_id=current[0]['id'],first_pair_id=current[1]['id'],last_pair_id=current[-1]['id'],pair_count=len(current)-1))
  md.extend([f'<a id="{pid}"></a>',f'## {pid}',*[(('### ' if r['kind']=='heading' else '')+r['text']) for r in current]])
 ids=[r['id'] for r in seg]
 if len(ids)!=len(set(ids)):raise ValueError('duplicate segment id')
 a.out.mkdir(parents=True,exist_ok=True);(a.out/'segments.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in seg));(a.out/'transcription.md').write_text('\n\n'.join(md)+'\n')
 def csvwrite(name,fields,rows):
  with (a.out/name).open('w',newline='',encoding='utf-8') as f:w=csv.DictWriter(f,fieldnames=fields.split(','));w.writeheader();w.writerows(rows)
 csvwrite('issues.csv','page_id,segment_id,char_index,candidates,reason,evidence',issues)
 if song:csvwrite('chapters.csv','chapter_id,title,page_id,heading_segment_id,first_pair_id,last_pair_id,pair_count',chapters)
 else:
  bodies={p['page_id']:norm(''.join(r['text'] for r in seg if r['page_id']==p['page_id'] and r['kind']=='body')) for p in data['pages']};rows=[dict(from_page=x['page_id'],to_page=y['page_id'],tail=bodies[x['page_id']][-8:],head=bodies[y['page_id']][:8]) for x,y in zip(data['pages'],data['pages'][1:])];csvwrite('joins.csv','from_page,to_page,tail,head',rows)
 (a.out/'README.md').write_text(f'''# {data['title']} 数字底本
原始DjVu文件页{data['pages'][0]['pdf_page']}–{data['pages'][-1]['pdf_page']}；逐页锚点对应，保留原版文字与夹注，不作翻译或无据历史判断。竖列右至左，列内上至下；连续正文保留页界而不补句。
来源：{data['source_url']} 。Commons标记Public domain（公有领域）；输入SHA256：{scope['source_sha256']}。
未定字用〓逐字标记，issues.csv登记段内去空白码点位置、原因和图像上下文，未宣称专家复核。字符比较遵守材料CONVENTIONS.md，段落按原文块组织，换页不等于换段。
本参考解使用已取得的社区校对稿制作，作为Oracle已知参考重建；普通求解者须自行观察原图转写。不是训练或实现一个自动OCR模型。来源贡献者、固定修订和CC BY-SA 4.0说明随reference_data.json及ATTRIBUTION.json保留；改动为去wiki显示模板、标示编码未定字和结构化导出。
离线重建：bash /app/submission/run.sh --materials /app/materials --out /app/out （目标须为空）。可用新的空目录复跑。原材料和自己的转写数据是唯一输入，未读取作者评分器或联网。
''')
if __name__=='__main__':
 try:main()
 except (OSError,ValueError,KeyError,TypeError) as e:print(str(e),file=sys.stderr);sys.exit(2)
