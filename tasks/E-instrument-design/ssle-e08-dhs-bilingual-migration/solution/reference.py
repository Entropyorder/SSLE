#!/usr/bin/python3
"""Offline DHS document bridge. All survey excerpts are read from supplied PDFs."""
import argparse, hashlib, json, math, os, re, subprocess, tempfile
from pathlib import Path
import fitz
from docx import Document
from docx.shared import Inches, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

BASE=Path('/app/materials/material/originals')
NAMES={'en':'dhs8_woman.pdf','fr':'dhs8_woman_fr.pdf'}
NEW=[
 {'id':'NEW01','zh':'过去30天，您是否通过电话、短信、互联网或广播获取过健康信息？','en':'In the past 30 days, have you obtained health information by telephone, text message, Internet or radio?','fr':'Au cours des 30 derniers jours, avez-vous obtenu des informations sur la santé par téléphone, SMS, Internet ou radio ?','options':{'1':['Yes','Oui','是'],'2':['No','Non','否'],'8':["Do not know","Ne sait pas","不知道"],'9':['Prefer not to answer','Préfère ne pas répondre','不愿回答']},'universe':'All consenting eligible women, including women without phones/Internet; 所有同意参加的合格女性','window':'past 30 days / 30 derniers jours / 过去30天','routing':'1 -> NEW02; 2,8,9 -> NEW03','reason':'补充127-129一般互联网使用题；不以拥有手机或上网为资格。获取可来自广播。'},
 {'id':'NEW02','zh':'就您最近一次远程获取的健康信息而言，理解起来有多容易？','en':'Thinking of the most recent health information you obtained remotely in the past 30 days, how easy was it to understand?','fr':'En pensant aux dernières informations sur la santé obtenues à distance au cours des 30 derniers jours, était-il facile de les comprendre ?','options':{'1':['Very easy','Très facile','很容易'],'2':['Somewhat easy','Assez facile','比较容易'],'3':['Somewhat difficult','Assez difficile','比较困难'],'4':['Very difficult','Très difficile','很困难'],'8':['Do not know','Ne sait pas','不知道'],'9':['Prefer not to answer','Préfère ne pas répondre','不愿回答']},'universe':'NEW01=1 only; 仅获取过信息者','window':'most recent occasion within past 30 days / dernière occasion / 最近一次','routing':'all -> NEW03','reason':'理解难度而非知识正确率；不能据此宣称效度。'},
 {'id':'NEW03','zh':'如果通过远程方式向您提供健康信息，您最希望使用哪种语言？请说出一种语言。','en':'If health information were offered to you remotely, in which language would you most like to receive it? Please name one language.','fr':'Si des informations sur la santé vous étaient proposées à distance, dans quelle langue souhaiteriez-vous le plus les recevoir ? Veuillez nommer une langue.','options':{'01':['Named language (record verbatim)','Langue nommée (noter mot à mot)','说出的语言（原样记录）'],'95':['No preference','Sans préférence','无偏好'],'96':['Would not want remote information','Ne souhaite pas ces informations à distance','不希望远程信息'],'98':['Do not know','Ne sait pas','不知道'],'99':['Prefer not to answer','Préfère ne pas répondre','不愿回答']},'universe':'All consenting eligible women; 所有同意参加的合格女性','window':'prospective preference / préférence future / 未来偏好','routing':'all -> END','reason':'不把英语、法语当成全部语言；自由记录后由本地团队制定语言代码表。01不是官方语言码。'}]
ZH={
'101':'记录开始时间（编辑定位号；英文印刷页误重用102）。','102':'出生省/区/州；境外转103，境内转104。','103':'出生国家。','104':'连续居住整年数；不足一年记00；一直居住95、访客96转110。','105':'核查104，居住00—04年问106，05年以上转107。','106':'搬来月份/年份；不知道月份98，年份9998。','107':'迁入前居住省/区/州，境外96。','108':'以前居住的城乡类型。','109':'迁居原因；本地化备选项，其他96。','110':'出生月份/年份；不知道98/9998。','111':'上次生日时足岁；与110核对纠正。','112':'自评健康五级量尺。','113':'是否上过学；否转117。','114':'最高教育层级；按当地教育制度调整。','115':'该层级完成的最高年级，不足一年00。','116':'核查教育层级；高等教育转119。','117':'出示对应语言阅读卡；不能阅读1、部分2、全部3、无相应语言卡4、视力障碍5。','118':'阅读码2/3/4转119；1/5转120。','119':'阅读报刊频率：每周至少一次、不到每周、完全不。','120':'听广播的每周频率。','121':'看电视的每周频率。','122':'是否拥有手机；否跳127。','123':'手机是否智能手机。','127':'是否曾在任何地点用任何设备上网；否跳130。','128':'过去12个月是否上网；否跳130。','129':'过去一个月上网频率：几乎每天1、每周至少一次2、不到每周3、完全不4。','130':'宗教，保留待本地化类别。','131':'族群，保留待本地化类别。',
'201':'终生是否生育活产；否仍问206确认夭折。','202':'是否有同住的亲生存活子女。','203':'同住儿子/女儿数量，无记00。','204':'是否有存活但不同住的亲生子女。','205':'不同住儿子/女儿数量，无记00。','206':'是否有活产后死亡的子女；追问短暂生命迹象。','207':'已故男孩/女孩数，无记00。','208':'203+205+207各性别分量之和为终生活产总数。','209':'向受访者确认总数，不符则核实201—208。','210':'是否有非活产妊娠（流产、人工流产、死产）。','211':'妊娠损失次数。','212':'208+211为妊娠结局总数；多胎按结局行处理。','213':'无既往妊娠转232；有则214。','214':'逐次登记所有妊娠，自第一次开始；双胞胎、三胞胎分别占行。','215':'妊娠单胎/双/三/四/五胎代码1—5。','216':'自述结局：活产1、死产2、流产3、人工流产4。活产转218，流产/人工流产转220。','217':'死产追问哭、动或呼吸；有生命迹象按活产。','218':'孩子姓名。','219':'男孩1、女孩2。','220':'结局日期（日/月/年）；217=1修正为活产。','221':'持续的完整周或月；单位1周、2月。','222':'查漏；多胎非首胎转下一行216。','222A':'询问最近登记后还有无妊娠。','222B':'顺序复述并核对是否完整。','223':'最终结局：216=1或217=1为活产；216=4为人工流产；其余以满28周或7个月划分死产与流产。','224':'活产儿是否仍存活。','225':'存活孩子上次生日足岁。','226':'孩子是否同住。','227':'孩子家庭名单行号；不在名单记00。','228':'死亡年龄：不足月用天，不足2岁用月，否则用年；核实满1岁生日。','230':'将212与历史表结局行数核对，不足则追问。','231':'2017—2022历月登记；周数乘0.23向下取整为完整月数，活产前P数为月数减一。','232':'目前是否怀孕：是1、否2、不确定8；否/不确定转236。','233':'当前妊娠完整周或月；周乘0.23下取整登记历月。','234':'怀孕时是否当时想怀；是转236。','235':'区分想晚些生与不再/不想要孩子。','236':'末次月经开始距今，日/周/月/年分别1/2/3/4；994绝经或子宫切除，995上次妊娠前，996从未。','237':'是否在过去一年内，决定是否询问月经材料。','238':'收集/吸收经血材料，多选字母码。','239':'是否有私密的清洗更换场所。','240':'下次月经前多久可能再次怀孕。','241':'知道排卵期与怀孕可能性。',

'332':'过去12个月是否有外展人员访问。','333':'外展人员是否谈计划生育。','334':'过去12个月是否到医疗机构看病；依据202分为本人或本人及孩子。','335':'机构工作人员是否谈计划生育。','401':'核对220/225，有无距调查0—35个月的妊娠结局；没有跳601。','402':'从最后一次开始列出0—35个月内所有结局；按223分最近/前次活产1/2、最近/前次死产3/4、流产/人工流产5。','403':'说明逐次询问过去三年的妊娠。','404':'复制历史行号，逐结局循环。','405':'复制结局类型1—5。','406':'复制220的结束日期。','407':'复制218姓名。','408':'怀孕时是否想当时怀孕。','409':'想晚些或完全不想要。','410':'想推迟多久，月1/年2，不知道998。','411':'最近活产/死产问产检，前次转434，流产/人工流产转475。','412':'此孕是否做过产前保健。','413':'无产检者，最近活产转420，最近死产转426。','414':'产检提供者，多选。','415':'产检地点，多选；不明部门用X并记名称。','416':'首次产检时完整周1/月2；不知道998。','417':'产检次数；不知道98。','418':'逐项产检内容，是1否2不知道8。','419':'活产转420，死产转426。','420':'为预防新生儿破伤风是否接种。','421':'接种次数；不知道8。','422':'本次孕期两次以上转426，否则423。','423':'本次孕期之前是否接种过破伤风疫苗。','424':'之前接种次数；7次及以上记7，不知道8。','425':'上次或唯一一次接种距今年数。','426':'孕期是否获得/购买含铁补充剂。','427':'铁剂来源，多选。','428':'整个孕期服用铁剂天数，不知道998。','429':'孕期驱虫药。','430':'孕期粮食或现金援助（计划名称待本地化）。','431':'孕期预防疟疾的SP/Fansidar。','432':'SP次数。','433':'SP来源。','434':'接生者，多选。','435':'分娩地点。','436':'是否剖宫产。','437':'按结局类型分支，最近活产438，前次活产441，最近死产445，前次死产487。','438':'新生儿是否放在胸前。','439':'是否皮肤直接接触。','440':'出生到肌肤接触的小时数，不足1小时00，24小时及以上24。','441':'出生大小五级与不知道8。','442':'出生是否称重。','443':'出生体重公斤；卡片1、回忆2；不知道99998。','444':'前次活产转480。','445':'机构分娩21—46与家中/其他11/12/96分支。','447':'机构停留时间：小时1、天2、周3，不知道998。','448':'离开机构前母亲是否接受产后检查。','449':'首次检查距分娩时间，小时/天/周。','450':'母亲检查者，最有资质者。','451':'最近死产转455。','452':'离开机构前新生儿是否检查。','453':'新生儿首次检查时间。','454':'新生儿检查者，最有资质者。','455':'离开机构后母亲是否检查。','456':'产后首次检查时间。','457':'检查者。','458':'母亲产后检查地点。','459':'最近死产转474。','460':'离开机构后新生儿是否检查。','461':'新生儿检查时间。','462':'新生儿检查者。','463':'新生儿检查地点；之后473。','464':'非机构出生母亲产后是否检查。','465':'首次检查时间。','466':'母亲检查者。','467':'母亲检查地点。','468':'死产转474。','469':'新生儿出生后是否检查。','470':'首次新生儿检查时间。','471':'新生儿检查者。','472':'新生儿检查地点。','473':'头两天新生儿检查与指导各项。','474':'头两天母亲血压、出血、计划生育讨论。','475':'只对末次妊娠继续476，否则479。','476':'月经是否恢复。','477':'目前怀孕则479，否则478。','478':'结局后是否恢复性生活。','479':'活产继续480，其他转487。','480':'是否曾母乳喂养；是482。','481':'孩子活则486，死则487。','482':'首次哺乳间隔：立即000、小时1、天2。','483':'头两天是否给予母乳以外的食物或液体。','484':'孩子死亡转487。','485':'目前是否仍哺乳。','486':'昨日白天或夜间是否用奶瓶，是1否2不知道8。','487':'还有结局则回404，否则501。'}
ZH.update({'240':'初潮时年龄；不知道98。','242':'易受孕期在月经前、期间、刚结束、中间；其他6、不知道8。','243':'产后月经恢复前能否怀孕：是1、否2、不知道8。'})
def pdf_words(path):
    # Official embedded-font spacing fragments identifiers under MuPDF. Poppler
    # reconstructs the printed words and supplies their actual page geometry.
    import xml.etree.ElementTree as ET
    raw=subprocess.check_output(['pdftotext','-bbox-layout',str(path),'-'],timeout=30)
    tree=ET.fromstring(raw);result=[]
    for page in tree.iter('{http://www.w3.org/1999/xhtml}page'):
        words=[]
        for bi,block in enumerate(page.iter('{http://www.w3.org/1999/xhtml}block')):
            for li,line in enumerate(block.iter('{http://www.w3.org/1999/xhtml}line')):
                for wi,w in enumerate(line):
                    if w.tag.endswith('word'):
                        words.append((float(w.attrib['xMin']),float(w.attrib['yMin']),float(w.attrib['xMax']),float(w.attrib['yMax']),w.text or '',bi,li,wi))
        result.append((float(page.attrib['width']),float(page.attrib['height']),words))
    return result

def compact(s): return re.sub(r'\s+',' ',s).strip()
def words_text(words):
    lines={}
    for w in words: lines.setdefault((w[5],w[6]),[]).append(w)
    return '\n'.join(' '.join(x[4] for x in sorted(v,key=lambda a:a[0])) for v in lines.values())

def extract(path):
    geometries=pdf_words(path);records={};allpages=[]
    for number,(width,height,ww) in enumerate(geometries):
        txt=words_text(ww);allpages.append(txt)
        if number<1:continue
        # Printed question identifiers occupy the left question-number column.
        anchors=[]
        for w in ww:
            if re.fullmatch(r'[1-4]\d{2}[A-Z]?',w[4]) and w[0]<width*.18 and w[1]>20 and w[3]<height-20:
                ident=w[4]
                if ident in ZH or 300<=int(re.match(r'\d+',ident)[0])<=335:
                    anchors.append((w[1],ident,w[0]))
        anchors.sort()
        # IDs in repeated history grids are column headings; retain full grid for each.
        grid=None
        if ('215' in txt and '216' in txt and ('214' in txt)):
            grid=list(map(str,range(214,223)))+['222A','222B']
        elif '224' in txt and '228' in txt and ('223' in txt or 'PREGNANCY OUTCOME' in txt):
            grid=list(map(str,range(223,229)))
        if grid:
            for ident in grid:
                records[ident]={'id':ident,'page':number+1,'file':path.name,'text':compact(txt),'codes_text':compact(txt),'skip_text':compact(txt),'grid':True}
            continue
        for i,(y,ident,x) in enumerate(anchors):
            # Same printed 102 is genuinely used for the start time in English.
            end=anchors[i+1][0]-1 if i+1<len(anchors) else height-29
            if end<y+1: continue
            body=[w for w in ww if w[1]>=y-1 and w[1]<end and w[0]>x+19]
            text=words_text(body)
            if ident=='102' and ('RECORD THE TIME' in text): ident='101'
            if ident in records: continue
            # Source code and skip panels follow the printed table geometry.
            codes=text  # Complete option text, including labels left of the numeric panel.
            skip=words_text([w for w in body if w[0]>=width*.90])
            records[ident]={'id':ident,'page':number+1,'file':path.name,'text':compact(text),'codes_text':compact(codes),'skip_text':compact(skip),'grid':False}
    return records,allpages

def window(q):
    n=int(re.match(r'\d+',q)[0])
    if q in ('128','332','334'): return 'past 12 months / 12 derniers mois / 过去12个月'
    if q=='129': return 'last one month / dernier mois / 过去一个月'
    if n in range(201,232): return 'lifetime history / toute la vie / 终生妊娠史；231日历2017-2022'
    if n in range(401,488): return 'pregnancy outcomes 0-35 months before survey / 0-35 mois / 距调查0—35个月，逐次结局；473/474/483头2天，486昨日'
    if q in ('232','233'): return 'current pregnancy / grossesse actuelle / 当前'
    return 'as worded in both official excerpts / 按原文，不添加回溯期'

def eligibility(q):
    n=int(re.match(r'\d+',q)[0])
    if 401<=n<=487:return '401/402: outcome within 0-35 months; apply 405 outcome type and local printed filters. 逐次结局；死产不问新生儿题；流产转475。'
    if 214<=n<=231:return '213: 212>0; repeated pregnancy outcome rows, twins on separate rows. Child questions conditional on live birth and survival.'
    if q=='123':return '122=1'
    if q=='128':return '127=1'
    if q=='129':return '127=1 AND 128=1'
    return 'Consenting women 15-49; household roster p4 col9; apply preceding printed filters; refusal may END at any time (woman p2).'

def units(q):
    d={'104':'completed years;00<1,95 always,96 visitor','106':'month/year;98/9998 unknown','110':'month/year;98/9998 unknown','111':'completed years','115':'school years;00<1','221':'1 weeks / semaines;2 months / mois','223':'28 weeks / semaines;7 months / mois','225':'completed years / années révolues','227':'household line;00 not listed','228':'1 days / jours;2 months / mois;3 years / années','231':'floor(weeks*0.23) completed months;birth P count = months-1','233':'1 weeks / semaines;2 months / mois;floor(weeks*.23)','236':'1 days;2 weeks;3 months;4 years;994/995/996 structural codes','410':'1 months;2 years;998 DK','416':'1 weeks;2 months;998 DK','417':'times / fois;98 DK','421':'times;8 DK','424':'times;7=7+;8 DK','425':'years ago / années','428':'days / jours;998 DK','432':'times / fois','440':'hours / heures;00<1;24=24+','443':'kg;1 card;2 recall;99998 DK','482':'000 immediately;1 hours;2 days'}
    if q in ('447','449','453','456','461','465','470'):return '1 hours / heures;2 days / jours;3 weeks / semaines;998 DK;hours<1day,days<1week'
    return d.get(q,'categorical, count or text as in official code panel; no invented missing codes')

# Reviewed high-consequence routing, plus preserved exact raw routing on every item.
EDGES=[('102','domestic codes 01/02/03','104'),('102','96 outside country','103'),('104','95 always or96 visitor','110'),('105','00-04 years','106'),('105','05+ years','107'),('113','2 no','117'),('116','higher','119'),('118','1 or5','120'),('118','2/3/4','119'),('122','2 no','127'),('127','2 no','130'),('128','2 no','130'),('201','2 no','206'),('202','2 no','204'),('204','2 no','206'),('206','2 no','208'),('210','2 no','212'),('213','212=0','232'),('216','1 live birth','218'),('216','3/4 miscarriage/abortion','220'),('217','2 no signs','220'),('224','2 dead','228'),('232','2/8 not pregnant or unsure','236'),('234','1 yes','236'),('332','2 no','334'),('334','2 no','401'),('401','no outcomes 0-35 months','601'),('411','2/4 prior birth/stillbirth','434'),('411','5 miscarriage/abortion','475'),('413','type1','420'),('413','type3','426'),('419','type3','426'),('437','type2','441'),('437','type3','445'),('437','type4','487'),('444','type2','480'),('445','11/12/96 nonfacility','464'),('451','type3','455'),('459','type3','474'),('468','type3','474'),('475','not last','479'),('477','pregnant','479'),('479','3/5','487'),('481','living','486'),('481','dead','487'),('484','dead','487'),('487','more eligible outcomes','404'),('487','no more','501')]

def validate_payload(payload):
    if not isinstance(payload,dict):raise ValueError('object required')
    allowed={'consent','age','outcomes','NEW01','NEW02','NEW03'}
    if set(payload)-allowed:raise ValueError('unknown fields')
    age=payload.get('age',25)
    if type(age) is not int or not 0<=age<=120: raise ValueError('invalid age')
    if type(payload.get('consent',True)) is not bool:raise ValueError('invalid consent')
    path=['CONSENT']
    if not payload.get('consent',True) or not 15<=age<=49:return {'test_fixture':True,'path':path+['END'],'eligible':False,'recent':[]}
    path+=['101','201','213']; outcomes=payload.get('outcomes',[])
    if not isinstance(outcomes,list):raise ValueError('outcomes must be array')
    recent=[]; classifications=[]
    for i,o in enumerate(outcomes):
        if not isinstance(o,dict):raise ValueError('outcome object')
        code=o.get('reported'); signs=o.get('signs',False); duration=o.get('duration'); unit=o.get('unit'); ago=o.get('months_ago')
        if type(code)is not int or code not in (1,2,3,4) or type(signs)is not bool:raise ValueError('invalid outcome code/signs')
        if type(duration)is not int or duration<0 or unit not in ('weeks','months'):raise ValueError('invalid duration/unit')
        if type(ago)is not int or ago<0:raise ValueError('invalid month distance')
        final=1 if code==1 or signs else (4 if code==4 else (2 if duration >= (28 if unit=='weeks' else 7) else 3))
        classifications.append(final)
        if 0<=ago<=35:recent.append(i)
    if outcomes:path+=['214','223','230']
    path+=['232','401']
    if recent:path+=['402','404','405','487']
    else:path+=['601']
    a=payload.get('NEW01','2')
    if a not in NEW[0]['options']:raise ValueError('invalid NEW01 code (string required)')
    path+=['NEW01']
    if a=='1':
        if payload.get('NEW02','8') not in NEW[1]['options']:raise ValueError('invalid NEW02')
        path+=['NEW02']
    elif 'NEW02' in payload:raise ValueError('NEW02 ineligible')
    if payload.get('NEW03','98') not in NEW[2]['options']:raise ValueError('invalid NEW03')
    return {'test_fixture':True,'path':path+['NEW03','END'],'eligible':True,'recent':recent,'classifications':classifications}

def add_text(d,text):
    for line in str(text).split('\n'):d.add_paragraph(line)
def newdoc(title):
    d=Document();sec=d.sections[0];sec.header.paragraphs[0].text='H20 | DHS8 bilingual structure review | 非官方研究编辑稿'
    sec.top_margin=Inches(.65);sec.bottom_margin=Inches(.65)
    style=d.styles['Normal'];style.font.name='Noto Sans CJK SC';style.font.size=Pt(9)
    style.element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
    d.add_heading(title,0);return d

def convert(docpath,out):
    with tempfile.TemporaryDirectory(prefix='dhs-lo-') as profile:
        cmd=['libreoffice','-env:UserInstallation=file://'+profile,'--headless','--convert-to','pdf','--outdir',str(out),str(docpath)]
        r=subprocess.run(cmd,capture_output=True,text=True,timeout=110)
        if r.returncode or not docpath.with_suffix('.pdf').exists():raise RuntimeError(str(cmd)+' '+str(r.returncode)+' '+r.stdout+' '+r.stderr)

def build(out):
    out.mkdir(parents=True,exist_ok=True)
    records={};pages={};sources=[]
    for lang,name in NAMES.items():
        records[lang],pages[lang]=extract(BASE/name)
        sources.append({'file':name,'sha256':hashlib.sha256((BASE/name).read_bytes()).hexdigest(),'pages':len(pages[lang]),'language':lang,'version_evidence':compact(pages[lang][0]),'version_page':1})
    # Full source question inventory, scoped by actual modules rather than keyword hits.
    ids=sorted(set(records['en'])|set(records['fr']),key=lambda s:(int(re.match(r'\d+',s)[0]),s))
    ids=[q for q in ids if int(re.match(r'\d+',q)[0])<300 or int(re.match(r'\d+',q)[0])>=401 or q in ('332','333','334','335')]
    bridge=[]
    for q in ids:
        a=records['en'].get(q);b=records['fr'].get(q)
        option_a=sorted(set(re.findall(r'\b\d{1,5}\b',a['codes_text']))) if a else []
        option_b=sorted(set(re.findall(r'\b\d{1,5}\b',b['codes_text']))) if b else []
        comparison='文档构念核对：'+ZH.get(q,'原文并列核对')+'；EN数字/特殊码='+','.join(option_a)+'；FR数字/特殊码='+','.join(option_b)+'；'+('提取码集合相同，具体含义见并列选项；不据此认定文化等值。' if option_a==option_b else '提取数字集合不同，包含引用号/行号，须按并列原文逐项解释，不能自动认定缺陷。')
        if q in ('231','233'):comparison+=' EN向下取整；FR写最近整数。20周乘0.23=4.6：EN4月，FR最近整数5月；真实舍入指示差异，中文采用EN规则并披露，不静默覆盖法文。EN B/P/T与FR N/G/F语义对应。'
        bridge.append({'id':q,'en':a,'fr':b,'zh':ZH.get(q,'按以下英法原文执行；保留其题干、选项与条件，不替代专业认知访谈。'),'eligibility':eligibility(q),'window':window(q),'units':units(q),'comparison':comparison if a and b else '无法确认：本语言未定位'})
    # Genuine source discrepancy and explicit unresolved editorial ambiguity.
    findings=[
      ['真实不一致','dhs8_woman.pdf p18; dhs8_woman_fr.pdf p20','Section3 note9','EN assumes 2022 / FR assumes 2020, while both calendar bodies use 2017-2022.','确定：源文本差异','不得静默改动官方版本；国家现场年份待取得，最终日历需同步修订。'],
      ['表达差异','dhs8_woman.pdf p8; dhs8_woman_fr.pdf p9','231','EN live birth B, pregnancy P, termination T; FR live birth N, grossesse G, fin F.','确定：语言助记码','语义对应，不把助记字母差异误判为数值不一致。'],
      ['真实不一致','dhs8_woman.pdf p8; dhs8_woman_fr.pdf p9','231/233','EN ROUND DOWN; FR ARRONDISSEZ AU NOMBRE ENTIER LE PLUS PROCHE. For20weeks*0.23=4.6 EN4 completed months versus FR nearest5.','确定：舍入指示不同','中文按EN下取整，明确待设计方澄清；保留FR原文与其规则，不宣称两者相同。'],
      ['无法确认','dhs8_woman.pdf p6; dhs8_woman_fr.pdf p7','222','First-row gap question differs: EN asks pregnancies before this pregnancy; FR mentions since last pregnancy.','需访员/设计方澄清','中文版按时间顺序查漏；不宣称完整等值。'],
      ['真实不一致','dhs8_woman.pdf p2; dhs8_woman_fr.pdf p2','101/102','English start-time line prints 102 again; French prints 101.','确定：编号编辑问题','中文编辑定位为101，保留英文印刷102证据，不改变PDF。'],
      ['无数值差异','dhs8_woman.pdf p7; dhs8_woman_fr.pdf p8','223','28 weeks / 7 months boundary and outcomes 1/2/3/4 match.','文档规则对应','只证明该文档规则，不证明效度。'],
      ['表达差异','dhs8_woman.pdf p1; dhs8_woman_fr.pdf p1','language 01','01 is English in EN, français in FR.','确定：本地语言码','不得按数码相同合并语言含义。']]
    sampling=[
      ['target','女性15—49岁；国家具体居住口径待确认','known model','dhs8_household.pdf',4,'col9; roster usual residents and guests last night; do not silently equate de jure/de facto'],
      ['selection','stratified two-stage cluster probability design; update household listing, centrally select households','known guidance','dhs_sampling.pdf',25,'§1.8; general manual not a completed country design'],
      ['coverage','all languages, including inability to use main interview language','proposal','dhs_sampling.pdf',11,'§1.1.2 full target coverage; EN/FR p1 language/interpreter fields; p4 literacy cards'],
      ['frame N','待取得','unknown','dhs_sampling.pdf',11,'existing complete frame required'],
      ['PSUs by stratum','待取得','unknown','dhs_sampling.pdf',17,'strata and PSU identifiers; at least variance design information required'],
      ['response rates','待取得','unknown','dhs_sampling.pdf',34,'§1.13.4; no actual interviews'],
      ['cost','待取得','unknown','dhs_sampling.pdf',26,'cost tradeoff is not a known budget'],
      ['weight fields','待取得','unknown','dhs_sampling.pdf',33,'selection probabilities, nonresponse cells, final weights, stratum and PSU'],
      ['language distribution','待取得','unknown','dhs8_woman.pdf',1,'native/interview/preferred language by geography; bilingual ability, literacy and translator needs'],
      ['probability','pi_hij = pi1_hi * (b_hi / L_hi)','formula','dhs_sampling.pdf',33,'PSU inclusion pi1; b sampled households; L updated household list; add segment/individual factors if subsampled'],
      ['weight','w = 1/pi_hij; w_adj = w/(r_H*r_W)','formula','dhs_sampling.pdf',34,'response adjustment cells must be justified; normalization does not identify population totals'],
      ['sample size','n_net = Deft^2*(1/P-1)/alpha^2; n_HH = n_net/(r_H*r_W*d)','formula','dhs_sampling.pdf',19,'P, Deft, desired RSE alpha, eligible women per HH d all unknown here; no numeric scenario presented']]
    estimands=[
      ['remote access','consenting eligible women 15-49, residential target definition to confirm','sum w*I(NEW01=1)','sum w over valid NEW01 respondents','nonresponse must be reported, not counted no; not estimable now; PSU/strata for Taylor or replicate variance'],
      ['understanding','remote access users NEW01=1 within 30 days','sum w*I(NEW02 in {1,2})','sum w over valid NEW02 among NEW01=1','conditional denominator, excludes structural skips; not estimable now'],
      ['language preference','all eligible women incl nonusers and minority languages','sum w*I(named preferred language=l)','sum w over defined preference responses','95/96 distinguished; do not exclude inability to use EN/FR; not estimable now']]
    spec={'identity':'非官方研究编辑稿；official excerpts and research design proposal are separate','scope':'Sections1,2 and4 plus family-planning service contacts332-335; whole questionnaire available for target lookups; Sections3/5 onward retained only as routing dependencies, not rewritten in full.','sources':sources,'questions':bridge,'new_items':NEW,'routing':[{'source':s,'condition':c,'target':t,'target_exists':{lang:any(re.search(r'\b'+re.escape(t)+r'\b',p) for p in pages[lang]) for lang in pages}} for s,c,t in EDGES],'findings':findings,'sampling':sampling,'estimands':estimands,'limits':'No respondent microdata; no empirical proportions, means, response rates, validity or cultural equivalence results. 国家框N、PSU数量、成本、响应率、权重待取得。'}
    (out/'questionnaire_spec.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2))
    fixtures=[('normal',{'NEW01':'1','NEW02':'2','NEW03':'01','outcomes':[{'reported':2,'signs':False,'duration':28,'unit':'weeks','months_ago':35}]}),('empty_history',{'NEW01':'2','outcomes':[]}),('age14',{'age':14}),('age15',{'age':15}),('age49',{'age':49}),('age50',{'age':50}),('refusal',{'consent':False}),('27weeks_36months',{'outcomes':[{'reported':2,'signs':False,'duration':27,'unit':'weeks','months_ago':36}]}),('7months',{'outcomes':[{'reported':3,'signs':False,'duration':7,'unit':'months','months_ago':0}]}),('6months',{'outcomes':[{'reported':3,'signs':False,'duration':6,'unit':'months','months_ago':0}]})]
    validation=[]
    for label,payload in fixtures: validation.append({'name':label,'test_fixture':True,'input':payload,'result':validate_payload(payload)})
    for bad in ({'NEW01':'7'},{'NEW01':'2','NEW02':'1'},{'age':True}):
        try:validate_payload(bad)
        except ValueError as e:validation.append({'test_fixture':True,'input':bad,'rejected':str(e)})
        else:raise AssertionError('invalid fixture accepted')
    (out/'validation.json').write_text(json.dumps({'test_fixture':True,'cases':validation,'status':'executed','scope':'Explicit high-consequence gates, outcomes and proposed extension; full raw routing panels preserved for human review.'},ensure_ascii=False,indent=2))
    wb=Workbook();wb.remove(wb.active)
    def sheet(name,headers,rows):
        ws=wb.create_sheet(name);ws.append(headers)
        for row in rows:ws.append([json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for v in row])
        ws.auto_filter.ref=ws.dimensions;ws.freeze_panes='A2'
        for c in ws[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='234E70')
        for row in ws.iter_rows(min_row=2):
            for c in row:c.alignment=Alignment(wrap_text=True,vertical='top')
        for col in ws.columns:ws.column_dimensions[col[0].column_letter].width=35 if len(col)<10 else 28
        return ws
    sheet('ReadMe',['Object','Content'],[['版本',json.dumps(sources,ensure_ascii=False)],['边界',spec['scope']],['身份',spec['identity']],['限制',spec['limits']],['使用','按题ID筛选；页码为从1开始PDF物理页；原文代码和跳转保留；打印问卷从当前Word导出。自由文本不得当作已采集数据。']])
    sheet('SourceQuestions',['ID','EN file','EN page','EN official text','FR file','FR page','FR official text','中文编辑构念','respondent','window'],[[q['id'],*( [q['en']['file'],q['en']['page'],q['en']['text']] if q['en'] else ['',None,'未定位']),*([q['fr']['file'],q['fr']['page'],q['fr']['text']] if q['fr'] else ['',None,'未定位']),q['zh'],'female 15-49',q['window']] for q in bridge])
    sheet('Eligibility',['ID','Universe and prerequisites','Boundary','Evidence'],[[q['id'],q['eligibility'],'age15/49; zero pregnancies; nonlive outcomes; consent refusal END',f"EN p{q['en']['page'] if q['en'] else '?'};FR p{q['fr']['page'] if q['fr'] else '?'}"] for q in bridge])
    sheet('Routing',['ID','Condition/answer and target','Type','EN panel','FR panel','Validation'],[[q['id'], '; '.join(c+' -> '+t for s,c,t in EDGES if s==q['id']) or 'Follow printed panel; otherwise next question within eligible loop','conditional / sequential / repeated history',q['en']['skip_text'] if q['en'] else '未定位',q['fr']['skip_text'] if q['fr'] else '未定位','Targets cross-referenced in full originals; refusal END at any time'] for q in bridge]+[[n['id'],n['routing'],'research proposal','new','new','executed test_fixture'] for n in NEW])
    sheet('Codebook',['ID','EN exact coding panel','FR exact coding panel','Unit/special code interpretation','Missing policy'],[[q['id'],q['en']['codes_text'] if q['en'] else '未定位',q['fr']['codes_text'] if q['fr'] else '未定位',q['units'],'Only printed special codes; no universal missing-code invention; refusal/stop is distinct from no'] for q in bridge])
    sheet('NewItems',['ID','EN','FR','中文','Options EN/FR/ZH','Universe','Window','Reason','Routing','Identity'],[[n['id'],n['en'],n['fr'],n['zh'],n['options'],n['universe'],n['window'],n['reason'],n['routing'],'研究设计提案，待认知访谈验证；非官方'] for n in NEW])
    sheet('VersionCrosswalk',['ID','EN evidence','FR evidence','Semantic comparison','Scale comparison','Time/unit comparison','Boundary'],[[q['id'],q['en']['text'] if q['en'] else '未定位',q['fr']['text'] if q['fr'] else '未定位',q['zh']+' '+q['comparison'],'Compare exact code panels in Codebook, not IDs alone',q['units']+'; '+q['window'],'single snapshot; no historical comparison or cultural equivalence claim'] for q in bridge])
    sheet('SamplingInputs',['Parameter','Value/formula','Status','File','PDF page','Interpretation'],sampling)
    sheet('Estimands',['Indicator','Target','Numerator','Denominator','Weight/variance and unavailable conditions'],estimands)
    sheet('Evidence',['Classification','File and physical page','ID','Observed text','Certainty','Action'],findings)
    sheet('RevisionLog',['Object','Change','Basis'],[['core','中文非官方说明与并列英法原文；不更改官方PDF','preserve original codes and source pages'],['101','使用编辑定位号101并披露英文重用102','EN p2 / FR p2'],['NEW01—NEW03','新增研究提案，待认知访谈验证','requested remote-health extension'],['calendar','保留源日历；提示年份脚注矛盾，待国家确认','EN p18 / FR p20']])
    wb.save(out/'dhs_language_bridge.xlsx')
    d=newdoc('DHS8 女性问卷：双语结构核对与中文访问编辑稿')
    add_text(d,'非官方译本 / Non-official research editorial draft / Proposition de recherche. 本工单不是官方授权或真实客户委托。\n访员：先核对家庭名单女性15—49岁及知情同意。说明自愿、保密，可拒答任一题或随时停止；不同意则END。不得承诺已完成认知访谈或文化等值验证。语言不合适须安排合格访员/翻译，不得直接排除。\n来源页码均为PDF物理页，从1开始。官方摘录保留英文/法文；中文是访问辅助编辑，不替换官方版本。')
    add_text(d,spec['scope'])
    for source in sources:add_text(d,f"{source['file']} / {source['language']} / PDF p1 / 14 Feb 2023；{source['pages']}页。哈希 {source['sha256']}")
    d.add_heading('修订表',1)
    for row in wb['RevisionLog'].iter_rows(min_row=2,values_only=True):add_text(d,' | '.join(map(str,row)))
    for q in bridge:
        d.add_heading(q['id']+' '+q['zh'],2)
        add_text(d,'资格/访员：'+q['eligibility']+'\n时间/单位：'+q['window']+'; '+q['units'])
        for lang in ('en','fr'):
            r=q[lang]
            if r:add_text(d,f"官方摘录 {lang.upper()} {r['file']} PDF p{r['page']}\n{r['text']}")
            else:add_text(d,lang+' extraction missing; consult original before fieldwork.')
        add_text(d,'跳转：'+('; '.join(c+' -> '+t for s,c,t in EDGES if s==q['id']) or '按原文条件；无跳转时继续下一适用题。')+' 拒答可跳过或随时END。')
    d.add_heading('新编远程健康信息模块：研究设计提案',1)
    add_text(d,'独立ID；待认知访谈验证，非官方题，不是回答数据。接在本编辑模块结束后；不改变官方主问卷的分支。访员读出选项；NEW03语言名称原样记录。')
    for n in NEW:
        d.add_heading(n['id']+' '+n['zh'],2)
        add_text(d,n['en']+'\n'+n['fr']+'\n资格：'+n['universe']+'\n时间：'+n['window'])
        for c,v in n['options'].items():add_text(d,c+' | '+' / '.join(v))
        add_text(d,'跳转：'+n['routing']+'\n设计理由：'+n['reason'])
    d.save(out/'questionnaire.docx');convert(out/'questionnaire.docx',out)
    r=newdoc('方法审查与抽样分析设计 / Review and sampling')
    add_text(r,spec['identity']+'\n'+spec['limits']+'\n本次只有四份官方工具，没有国家抽样框、旧发布文件或受访者微观回答；未执行调查或认知访谈，不报告任何受访者比例、均值、响应率或效度。文档核对不能证明跨文化测量等值。')
    r.add_heading('实际发现、证据与修改取舍',1)
    for row in findings:add_text(r,' | '.join(row))
    r.add_heading('范围与源文档身份',1);add_text(r,spec['scope'])
    for source in sources:add_text(r,source['file']+' PDF p1: '+source['version_evidence'])
    r.add_heading('已知、未知与符号方法',1)
    for row in sampling:add_text(r,' | '.join(map(str,row)))
    add_text(r,'手册PDF p25（印刷p15）建议分层两阶段：PSU按规模概率抽取，选中PSU内更新家庭名单后系统抽户，不替换拒访户。家庭名单p4同时列通常居住者和昨夜访客；实际估计采用常住或实住总体需国家方案确认，不能混合分母。个人纳入概率须乘任何分段或个体子抽样因子。所有合格女性访问时个体因子为1，不杜撰一个户内随机选一名女性的设计。\npi为设计纳入概率，w=1/pi；非响应调整以有依据的家庭和女性响应单元分别进行，r_H和r_W待取得。归一化权重不能据此估计总体人数。方差需分层、PSU、最终权重及有限总体修正所需框参数，可用Taylor线性化或适当复制权重；单PSU层处理需预先方案，不假报标准误。')
    r.add_heading('估计对象和分母',1)
    for row in estimands:add_text(r,' | '.join(row))
    add_text(r,'上述是未来估计定义，不是已计算结果。缺少微观回答、框参数或权重时不能估计；不把“不知道/拒答”当成“否”，结构跳题不是缺失回答。条件理解度的分母仅为获取过信息且有效回答者；要研究非响应偏差需额外资料。')
    r.add_heading('语言覆盖与后续验证',1)
    add_text(r,'不能使用主访谈语言者必须纳入覆盖计划，不应被替换或排除。先取得按地区、城乡、年龄的母语、理解/偏好访谈语言、双语能力、读写能力、翻译需求和小语种分布资料；地图与框中的语言集中区可形成规划分层/增抽方案，实际概率必须记录。配置本地双语访员、独立口译和各语言阅读卡（女性问卷p4脚注4）；对无法私密访问者安排再次访问，不让家庭成员代答敏感生育史。\n后续采用专业双向翻译及审议、不同语言与非上网女性的认知访谈、纸面和CAPI可用性试测，核验时间概念、代码、拒答与查漏问题。只有将来取得实际数据后才研究测量不变性/效度。当前中文及新编英法题均待验证，未声称已完成访谈。')
    r.add_heading('复现与一致性',1)
    add_text(r,'/app/submission/run.sh从原始PDF读取文本及本源码内新题规格生成所有成果；questionnaire.pdf由本次Word经LibreOffice导出。questionnaire_spec.json保留源页与代码面板；validation.json来自可执行检查器；全部案例标test_fixture。逻辑范围显式限制为关键门槛与新题路径，不当成真实调查数据。源文件只读且不改写。')
    r.save(out/'review_and_sampling.docx');convert(out/'review_and_sampling.docx',out)
    print(json.dumps({'questions':len(bridge),'en':len(records['en']),'fr':len(records['fr']),'missing':[(q['id'],q['en'] is None,q['fr'] is None) for q in bridge],'out':str(out)},ensure_ascii=False))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',default='/app/out');parser.add_argument('--validate',metavar='JSON');args=parser.parse_args()
    if args.validate:
        try:print(json.dumps(validate_payload(json.loads(Path(args.validate).read_text())),ensure_ascii=False))
        except (ValueError,TypeError) as e:parser.error(str(e))
    else:build(Path(args.out))
if __name__=='__main__':main()
