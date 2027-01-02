"""Independent artifact rubric: public SHARE sources, not reference outputs.
All scored IDs are fixed. Local object obligations use correct/eligible fractions;
identity, direction, denominator, authenticity and closure are global conjunctions.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import traceback
import zipfile
import fitz
from docx import Document
import openpyxl
from verifier_runtime import CandidateFailure, candidate_json, run_candidate

WEIGHTS=[8,8,8,8,6,6,6,6,4,4,4,4,4,4,4,4,3,3,3,3]
SHEETS=['ReadMe','SourceQuestions','Eligibility','Routing','Codebook','NewItems','VersionCrosswalk','SamplingInputs','Estimands','Evidence']
CORE=['SP002','SP003','SP004','SP005','SP007','SP008','SP009','SP010','SP011','SP013','SP014','SP015','SP016','SP018','SP019','SP020','SP021','SP022','SP023','SP024','SP025','SP026','SP027','SP028','SP029','SP030','SP031','SP032','SP033','SP034']
RELATED=['SN014','SN002','SN005','SN006','CH001','CH007','PH048','PH049','HC116','HC127','HC033','HC034','HC035','HC036','HC037','HC029','HC031','HC696','HC097','HC063']
IDS=re.compile(r'\b(?:SP|SN|CH|HC|PH|DN|MH|FT|XT)\d{3}[a-z]?\b')

# Rule 17 needs explicit denials, not keywords joined across sentences, rows or artifacts.
_R17_GAP = r'[ \t\u00a0]{1,8}'
_R17_NOT = rf'\bnot{_R17_GAP}(?:(?:an?|the|be|been|yet){_R17_GAP}){{0,3}}'
_R17_AUTHORIZED = rf'official(?:ly)?{_R17_GAP}authori[sz]ed'
_NOT_OFFICIALLY_AUTHORIZED = re.compile(
    rf'{_R17_NOT}{_R17_AUTHORIZED}\b'
    rf'|(?:{_R17_NOT}|\b(?:no|without|not{_R17_GAP}(?:confer|constitute|grant)){_R17_GAP})official{_R17_GAP}authori[sz]ation\b'
    r'|(?:非|不是|未经|未获(?:得)?)官方授权',
    re.I,
)
_NOT_VALIDATED = re.compile(
    rf'{_R17_NOT}(?:{_R17_AUTHORIZED}(?:{_R17_GAP}(?:items?|questions?))?{_R17_GAP}(?:or|nor){_R17_GAP})?'
    rf'(?:(?:an?|the|yet|formally|empirically|independently){_R17_GAP}){{0,2}}validated\b'
    r'|(?:非|不是)(?:官方授权(?:题(?:目|项)?|量表)或)?(?:已|经过)验证|未(?:经)?验证',
    re.I,
)


def norm(s):return re.sub(r'\s+','',str(s)).lower()
def has(s,*patterns):return all(re.search(p,re.sub(r'\s+',' ',s),re.I|re.S) is not None for p in patterns)
def anyof(s,*patterns):return any(re.search(p,re.sub(r'\s+',' ',s),re.I|re.S) for p in patterns)
def jsontxt(x):return json.dumps(x,ensure_ascii=False)


def pdf_info(path):
    try:
        d=fitz.open(path)
        if not d.page_count:raise CandidateFailure('Empty PDF '+str(path))
        pages=[];bad=[];visual=[]
        for i,p in enumerate(d):
            pages.append(p.get_text())
            # Test real glyph positions, not only PDF headers or filename.
            for b in p.get_text('dict')['blocks']:
                if 'lines' not in b:continue
                for line in b['lines']:
                    for span in line['spans']:
                        x0,y0,x1,y1=span['bbox']
                        if span['text'].strip() and (x0 < -1 or y0 < -1 or x1>p.rect.width+1 or y1>p.rect.height+1):bad.append((i+1,span['text'][:60]))
            # Rasterize every page at bounded resolution; retain content occupancy.
            pix=p.get_pixmap(matrix=fitz.Matrix(.25,.25),alpha=False)
            ink=sum(v<230 for v in pix.samples)
            visual.append({'page':i+1,'width':pix.width,'height':pix.height,'ink_channels':ink})
        return {'text':'\n'.join(pages),'pages':pages,'clipped':bad,'visual':visual,'producer':str(d.metadata.get('producer',''))}
    except (OSError,RuntimeError,ValueError) as e:raise CandidateFailure('Cannot parse PDF '+str(path)+': '+str(e)) from e


def load_outputs(root):
    data={'root':str(root),'failures':[],'word':'','sheets':{},'spec':{},'validation':{},'pdf':{},'review':{}}
    try:
        d=Document(root/'questionnaire.docx')
        data['word']='\n'.join([p.text for p in d.paragraphs]+[c.text for t in d.tables for row in t.rows for c in row.cells])
        data['word_xml']=d._element.xml
    except (OSError,ValueError,KeyError,zipfile.BadZipFile, __import__('docx.opc.exceptions',fromlist=['PackageNotFoundError']).PackageNotFoundError) as exc:data['failures'].append('DOCX: '+str(exc))
    try:
        w=openpyxl.load_workbook(root/'care_network_crosswalk.xlsx',data_only=False)
        data['external_links']=len(w._external_links)
        for s in w:
            data['sheets'][s.title]={'rows':[list(row) for row in s.values], 'filter':bool(s.auto_filter.ref or s.tables),'max_row':s.max_row}
        data['formula_errors']=[str(c.coordinate) for s in w for row in s for c in row if c.data_type=='e']
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,openpyxl.utils.exceptions.InvalidFileException) as exc:data['failures'].append('XLSX: '+str(exc))
    for field,name in [('spec','questionnaire_spec.json'),('validation','validation.json')]:
        try:
            obj=candidate_json(root/name)
            if not isinstance(obj,(dict,list)):raise CandidateFailure('JSON root is not object/array '+name)
            data[field]=obj
        except CandidateFailure as exc:data['failures'].append(str(exc))
    for field,name in [('pdf','questionnaire.pdf'),('review','review_and_sampling.pdf')]:
        try:data[field]=pdf_info(root/name)
        except CandidateFailure as exc:data['failures'].append(str(exc))
    return data


def source_index():
    result={}
    for lang in ['en','de']:
        doc=fitz.open('/app/materials/material/originals/share9_'+lang+'.pdf')
        pages=[p.get_text() for p in doc]
        found={}
        for i,text in enumerate(pages):
            for q in IDS.findall(re.sub(r'_(?=[A-Za-z])',' ',text)):
                found.setdefault(q,[]).append(i+1)
            # Identifier word boundary before underscore is not a regex word boundary.
            for q in re.findall(r'\b((?:SP|SN|CH|HC|PH|DN|MH|FT|XT)\d{3}[a-z]?)_',text):found.setdefault(q,[]).append(i+1)
        result[lang]={'pages':pages,'ids':found}
    for q in CORE+RELATED:
        if q not in result['en']['ids']:raise RuntimeError('Private source fixture ID not found in baked official PDF: '+q)
    return result


def workbook_text(data,sheet=None):
    sheets=data['sheets']
    return '\n'.join(' | '.join('' if c is None else str(c) for c in row) for name,s in sheets.items() if sheet is None or name==sheet for row in s['rows'])

def related_rows(data,sheet,q):
    return [row for row in data['sheets'].get(sheet,{}).get('rows',[])[1:] if any(re.match(re.escape(q)+r'(?:_|\b)',str(c)) for c in row if c is not None)]


def source_rows_correct(data,src):
    details=[]
    for q in CORE+RELATED:
        rows=related_rows(data,'SourceQuestions',q)
        ok=False;obs='no source row'
        for row in rows:
            t=' | '.join(str(c) for c in row if c is not None)
            # Require a genuine source citation and enough source words, not an ID alone.
            nums=[c for c in row if type(c) is int]
            nums += [int(x) for x in re.findall(r'(?:\bp(?:age)?\.?\s*|PDF\s*)(\d{1,3})\b',t,re.I)]
            pg=next((p for p in src['en']['ids'][q] if p in nums),None)
            if pg is None:continue
            original=src['en']['pages'][pg-1]
            words=set(re.findall(r'[a-zA-Z]{4,}',original.lower()))
            got=set(re.findall(r'[a-zA-Z]{4,}',t.lower()))
            # Precise summaries in Chinese remain valid when they include substantive item scope.
            overlap=len(words&got)
            substantive=overlap>=4 or len(re.findall(r'[\u4e00-\u9fff]',t))>=25
            if 'share9_en.pdf' in t and substantive:ok=True;obs=f'EN PDF p{pg}; source row with {overlap} matching source words';break
        details.append((q,ok,obs))
    return details


def run_rebuild(source,delivered):
    """No shared agent filesystem: source is transferred, originals baked separately."""
    evidence=[];normal=False;boundary=False;invalid=False;rebuilt=None
    if not (source/'run.sh').is_file():return False,False,False,None,['/app/submission/run.sh absent']
    linked=[str(p) for p in source.rglob('*') if p.is_symlink()]
    if linked:return False,False,False,None,[{'candidate_failure':'Submission contains symlinks unsafe for isolated source copy','paths':linked}]
    scratch=Path(tempfile.mkdtemp(prefix='h19-public-',dir='/tmp'));os.chmod(scratch,0o755)
    work=scratch/'submission';shutil.copytree(source,work,symlinks=False)
    for p in [work,*work.rglob('*')]:
        if p.is_dir():os.chmod(p,0o755)
        else:os.chmod(p,0o755 if (p.stat().st_mode & 0o111 or p.suffix=='.sh') else 0o644)
        os.chown(p,65534,65534)
    # Candidate may follow literal public /app/out; move delivered output out of the way.
    held=scratch/'delivered';shutil.move('/app/out',held)
    os.chmod(held,0o700)
    out=Path('/app/out');out.mkdir(mode=0o777);os.chmod(out,0o777)
    home=scratch/'home';home.mkdir(mode=0o777);os.chmod(home,0o777)
    env=dict(os.environ,HOME=str(home),TMPDIR=str(home),XDG_CACHE_HOME=str(home/'cache'))
    cmd=['/bin/bash',str(work/'run.sh')]
    try:
        result=run_candidate(cmd,cwd=work,env=env,timeout=160)
        evidence.append({'command':cmd,'exit_code':result.returncode,'stdout':result.stdout[-1800:],'stderr':result.stderr[-1800:]})
        rebuilt=load_outputs(out)
        normal=all((out/f).is_file() for f in ['questionnaire.docx','questionnaire.pdf','care_network_crosswalk.xlsx','review_and_sampling.pdf','questionnaire_spec.json','validation.json'])
        ids=set(re.findall(r'\b(?:SP\d{3}|NEW0[123])',rebuilt['word']))
        normal=normal and all(q in ids for q in CORE+['NEW01','NEW02','NEW03'])
        evidence.append({'scenario':'normal source rebuild into initially empty /app/out','fresh_six_artifacts':normal,'word_core_ids':len(ids),'parse_failures':rebuilt['failures']})
        # Execute a declared optional fixture interface only when present in public source;
        # equivalent submissions without it are judged by their executable validation script.
        code='\n'.join(p.read_text(errors='replace') for p in work.rglob('*.py'))
        if '--case' in code and '--result' in code:
            fixtures=[('normal',{'kind':'test_fixture','receive':1,'give':2,'household_size':2,'adl':True,'iadl':True,'recipients':2,'methods':['1']},['SP001','SP002','SP003','SP004','SP005','SP007','SP008','SP009','SP010','SP011','SP013','SP009','SP010','SP011','SP013','SP018','SP020','SP022','NEW01','NEW02','NEW01','NEW02','END']),('boundary',{'kind':'test_fixture','receive':0,'give':0,'household_size':1,'recipients':0},['SP001','SP002','SP008','SP022','END']),('boundary-cap',{'kind':'test_fixture','receive':3,'give':3,'household_size':2,'recipients':3,'methods':['95']},None),('invalid',{'kind':'test_fixture','give':4},None),('invalid-exclusive',{'kind':'test_fixture','give':1,'methods':['95','1']},None),('identity',{'kind':'test_fixture','receive':1,'give':1,'household_size':2,'adl':True,'iadl':True,'give_household':True,'receive_household':True,'receive_identity':[{'relationship':10,'child':96}],'give_identity':[{'relationship':21,'potential_sn_match':True}],'hh_give_identity':[{'relationship':10,'child':2}],'hh_receive_identity':[{'relationship':23,'potential_sn_match':True}],'grandchildren':True,'care_grandchildren':True,'grandchild_parent_keys':[1,21],'methods':['2'],'coordinating_helpers':2},['SP001','SP002','SP003','SP027','SP023','SP004','SP005','SP007','SP008','SP009','SP030','SP010','SP011','SP013','SP014','SP015','SP016','SP018','SP019','SP031','SP020','SP021','SP034','SP022','NEW01','NEW02','NEW02','END'])]
            outcomes=[]
            for name,obj,expected in fixtures:
                inp=home/(name+'.json');res=home/(name+'-result.json');inp.write_text(json.dumps(obj));inp.chmod(0o444)
                argv=cmd+['--case',str(inp),'--result',str(res)]
                try:
                    r=run_candidate(argv,cwd=work,env=env,timeout=15)
                    if name.startswith('invalid'):ok=False
                    else:
                        answer=candidate_json(res);path=answer.get('path') if isinstance(answer,dict) else None
                        ok=isinstance(answer,dict) and answer.get('kind')=='test_fixture' and isinstance(path,list)
                        if expected is not None:ok=ok and path==expected
                        if name=='boundary-cap':ok=ok and path.count('SP003')==3 and path.count('SP009')==3 and path.count('SP007')==2 and path.count('SP013')==2 and path.count('NEW03')==3 and path.count('NEW01')==3 and 'NEW02' not in path
                    evidence.append({'scenario':name,'command':argv,'exit_code':r.returncode,'passed':ok,'stdout':r.stdout[-500:],'stderr':r.stderr[-500:]})
                except CandidateFailure as exc:
                    ok=name.startswith('invalid') and not res.exists()
                    evidence.append({'scenario':name,'command':argv,'passed':ok,'candidate_failure':str(exc)})
                outcomes.append((name,ok))
            normal=normal and outcomes[0][1];boundary=outcomes[1][1] and outcomes[2][1] and outcomes[5][1];invalid=outcomes[3][1] and outcomes[4][1]
        else:
            # Do not impose an unpublished interface. Independently re-export current Word
            # as a boundary executable scenario (no pre-existing PDF/cache/profile).
            fresh=home/'export';fresh.mkdir();fresh.chmod(0o777)
            dfile=home/'questionnaire.docx';shutil.copyfile(out/'questionnaire.docx',dfile);dfile.chmod(0o444)
            argv=['libreoffice','-env:UserInstallation=file://'+str(home/'empty-profile'),'--headless','--convert-to','pdf','--outdir',str(fresh),str(dfile)]
            r=run_candidate(argv,cwd=home,env=env,timeout=60)
            boundary=(fresh/'questionnaire.pdf').is_file()
            # Actual invalid office parse, no candidate answers or code are privileged imports.
            bad=home/'invalid.docx';bad.write_bytes(b'not an OOXML document');bad.chmod(0o444)
            rr=run_candidate(['libreoffice','-env:UserInstallation=file://'+str(home/'invalid-profile'),'--headless','--convert-to','pdf','--outdir',str(fresh),str(bad)],cwd=home,env=env,timeout=30)
            invalid=not (fresh/'invalid.pdf').exists()
            evidence.append({'scenario':'equivalent native office boundary and invalid export','boundary':boundary,'invalid':invalid,'stdout':r.stdout[-600:],'invalid_stderr':rr.stderr[-600:]})
    except CandidateFailure as exc:evidence.append({'command':cmd,'failure':str(exc)})
    finally:
        if out.exists():shutil.rmtree(out)
        shutil.move(held,out)
    return normal,boundary,invalid,rebuilt,evidence


def evaluate(output_dir):
    checks=[];errors=[]
    try:
        src=source_index()
        data=load_outputs(Path('/app/out'))
        w=data['word'];book=workbook_text(data);review=data['review'].get('text','');pdf=data['pdf'].get('text','')
        spec=jsontxt(data['spec']);val=jsontxt(data['validation'])
        combined='\n'.join([w,book,review,spec])
        # Every observation references actual artifacts or source pages; never candidate metrics.
        sourceproof=source_rows_correct(data,src)
        corepresent=[(q,bool(related_rows(data,'SourceQuestions',q)) and q in w and q in pdf) for q in CORE]
        allpresent=bool(w and book and review and data['spec'])
        results={}
        def global_rule(n,conditions,description,observations=None):
            ok=bool(conditions) and all(bool(c) for c in conditions)
            results[n]=(1 if ok else 0,1,description,[{'artifact':'/app/out','global_obligations':len(conditions),'satisfied':sum(bool(c) for c in conditions),'observations':observations or description}])
        def local_rule(n,objects,description):
            results[n]=(sum(bool(o[1]) for o in objects),len(objects),description,[{'object':o[0],'correct':bool(o[1]),'observation':o[2] if len(o)>2 else description} for o in objects] or [{'artifact':'/app/out','observation':'No eligible objects delivered'}])
        identity=has(combined,r'respondent_id|受访者.{0,12}键',r'helper_id|帮助者.{0,12}键',r'recipient_id|受助者.{0,12}键',r'event_id|事件.{0,12}键',r'person_id|人物.{0,12}键')
        global_rule(1,[allpresent,identity,anyof(combined,r'foreign|外键|连接|链接|→'),anyof(combined,r'not.*relationship alone|不能.*关系.*身份|关系码.*唯一')],'Global distinct person/role/event keys and linked relational model')
        global_rule(2,[allpresent,has(combined,r'GIVE|提供帮助',r'RECEIVE|接受帮助'),anyof(combined,r'GIVE.{0,120}RECEIVE|方向.{0,30}(不同|区分|不可同码)'),all(q in w for q in ['SP002','SP008','SP018','SP020'])],'Global direction distinction in both inside/outside household loops')
        global_rule(3,[allpresent,has(combined,r'relationship|关系',r'residence|居住|地点'),anyof(combined,r'outside.*(friend|network)|外户.*网络|家庭名单.*不能|unmatched persons'),all(q in w for q in ['SN006','SP003','SP009'])],'Global relation/proximity separation and coverage beyond household roster')
        local_rule(4,[('SP005/011/016 frequencies',all(q in w and q in book for q in ['SP005','SP011','SP016']) and has(combined,r'About daily|每天|每日|Täglich',r'About every week|每周|wöchentlich',r'About every month|每月|monatlich',r'Less often|较少|Weniger'),'Official EN pp91,94–96; four ordinal frequencies'),('SP018/020 regular care',has(combined,r'at least.{0,10}three months|至少三个月|至少3个月|mindestens drei',r'short.term|短期|短暂'),'Official EN pp96–97; not annual daily extrapolation'),('No annual extrapolation',anyof(combined,r'不把经常帮助推为全年每天|not.{0,60}(365|count of days)|not.{0,50}calendar.year|不.*全年.*每天'),'Explicit non-extrapolation rule'),('HC quantities',has(combined,r'four weeks|4 weeks|四周|4周',r'round up|向上|full hours'),'EN p71 weeks convention and upward hour rounding')],'Fraction of four explicit recall/quantity obligations')
        global_rule(5,[allpresent,has(combined,r'event|事件',r'denominator|分母'),anyof(combined,r'collapse.{0,100}respondent|不复制个人权重|不.*重复.*权重|去重'),anyof(combined,r'w_i.*I\(|w_R|权重.*指示'),anyof(review,r'event count.{0,5}2|事件数.{0,5}2|E1.{0,30}E2')],'Global person denominator distinct from events; personal weight counted once, with auditable example')
        local_rule(6,[('HC097 own OOP',has(combined,r'HC097',r'personal|个人|yourself|自己',r'FLCurr|currency|货币|币种'),'EN p72 own nursing-home payment, last12months'),('Household transfer scope',has(combined,r'FT002|FT009',r'partner|配偶|家庭|household',r'FL250|250',r'shared housing|共享|共同.*(食|住)|shared food'),'EN pp99,101 transfer threshold and exclusions'),('Institution/insurance gap',has(combined,r'institution|机构|insurance|保险',r'not identified|not supplied|未提供|待取得|不能推'),'Do not convert own OOP to insurer or institution total')],'Fraction of three payer-scope obligations')
        cross=data['sheets'].get('VersionCrosswalk',{}).get('rows',[])[1:]
        compared=[]
        for q in ['SP005','SP011','HC116']:
            rows=related_rows(data,'VersionCrosswalk',q);ok=False
            for row in rows:
                t=' | '.join(str(c) for c in row if c is not None)
                nums=[c for c in row if type(c)is int]
                pg_en=any(p in nums for p in src['en']['ids'].get(q,[]));pg_de=any(p in nums for p in src['de']['ids'].get(q,[]))
                ok |= pg_en and pg_de and has(t,r'share9_en',r'share9_de') and anyof(t,r'Täglich|Pflege|gesetz|privat|Unterstütz|Monat')
            compared.append((q,ok,'Actual English/German PDF pages and wording must be present; same ID is not historical evidence'))
        local_rule(7,compared,'Current language-specific comparison, including insurance options; three public comparable constructs')
        local_rule(8,[('Objective proxy',has(combined,r'SP022',r'HC063',r'proxy only|仅.*代理|Nur Stellvertreter'),'EN pp72,98 proxy provenance'),('Subjective non-proxy',has(combined,r'SN014|MH001',r'non.proxy|不允许代理|不能代理|No proxy',r'CTRL.K|STRG.K|跳过'),'EN pp5,67 non-proxy limits'),('Caregiver stress gap',anyof(combined,r'caregiver.stress.{0,100}(not|未提供)|主观.*(压力|负担).{0,80}(未提供|不.*官方)|not provide.{0,80}caregiver.stress'),'No invented official stress scale')],'Fraction of three respondent/proxy obligations')
        newok=[]
        for q in ['NEW01','NEW02','NEW03']:
            rows=related_rows(data,'NewItems',q);t=' '.join(str(c) for row in rows for c in row if c is not None)
            ok=q in w and q in pdf and has(t,r'十二个月|12 months|twelve months',r'recipient|受助|对象',r'proposal|提案|新编')
            if q=='NEW01':ok=ok and anyof(t,r'电话|phone|视频|video')
            elif q=='NEW02':ok=ok and anyof(t,r'地点|哪里|location|同城|所在')
            else:ok=ok and anyof(t,r'原因|reason|无法|失败')
            newok.append((q,ok,'Full proposed item with window, identified object, options and qualification in native documents'))
        global_rule(9,[all(o[1] for o in newok),anyof(combined,r'数字协调不等同直接照护时间|not.{0,30}direct.care.{0,15}(hours|time)|not.{0,30}直接照护')],'Global three-item coordination design; must not count digital coordination as direct care time',newok)
        no_empirical=anyof(combined,r'no microdata|未提供受访者微观|没有受访者微观') and anyof(review,r'cannot.*(prevalence|estimate)|No European caregiver prevalence|不能.*估计|不可估计')
        # Detect actual claims presented as empirical estimates, not labelled formulas/fixtures.
        badclaims=re.findall(r'(?:欧洲照护者比例为|European caregiver prevalence is|actual response rate\s*(?:is|=))\s*\d+(?:\.\d+)?\s*%',combined,re.I)
        global_rule(10,[bool(review),no_empirical,not badclaims],'Global no unsupported empirical rates/means; explicit no-microdata boundary',badclaims or 'No asserted empirical caregiver rate detected')
        sampling=workbook_text(data,'SamplingInputs')
        global_rule(11,[bool(review),has(combined,r'household|家庭',r'PSU|初级抽样',r'strata|分层',r'variance|方差',r'待取得|unknown'),has(sampling,r'frame N|框\s*N',r'response rate|响应率',r'cost|成本',r'weight|权重'),anyof(combined,r'1/pi|1/π|逆概率|1 /')],'Global household/respondent/event clustering and genuine unknown sampling design parameters')
        denominator_example=has(review,r'event|事件',r'respondent|受访者',r'denominator|分母') and anyof(review,r'sum.*I\(|Σ|\\sum|分子.{0,100}分母|numerator.{0,100}denominator')
        global_rule(12,[bool(w and book and review),all(v for _,v in corepresent),all(q in spec for q in CORE),anyof(book,r'event_id|事件.*键'),denominator_example],'Global Word/Excel/spec loop ID correspondence plus method PDF denominator example',corepresent)
        editable=bool(data.get('word_xml')) and '<w:t>' in data.get('word_xml','')
        code_obligations=[]
        for q,expected_codes in [('SP004',{'1','2','3'}),('SP010',{'1','2','3'}),('SP005',{'1','2','3','4'}),('SP011',{'1','2','3','4'}),('SP016',{'1','2','3','4'})]:
            rows=related_rows(data,'Codebook',q)
            header=data['sheets'].get('Codebook',{}).get('rows',[[]])[0]
            cols=[i for i,c in enumerate(header) if anyof(str(c),r'code|代码|编码|取值') and not anyof(str(c),r'missing|缺失')]
            actual=set()
            for row in rows:
                cells=[row[i] for i in cols if i<len(row)] if cols else row
                for cell in cells:
                    text=str(cell).strip()
                    if re.fullmatch(r'\d+(?:\.0)?',text):actual.add(str(int(float(text))))
                    elif re.match(r'\s*\d+\s*[=:：.]',text):actual.update(re.findall(r'(?:^|[;,；\n])\s*(\d+)\s*[=:：.]',text))
            code_obligations.append((q+' official option codes',actual==expected_codes,{'expected':sorted(expected_codes),'actual':sorted(actual),'official_source':'share9_en.pdf pp91,94,96'}))
        local_rule(13,[(q,ok and bool(related_rows(data,'Codebook',q)),'Editable source core ID/options present in DOCX, PDF and workbook') for q,ok in corepresent]+newok+[('Interview guidance',editable and has(w,r'资格|eligib|IF',r'跳|routing|SP007',r'官方|official',r'提案|proposal'),'Editable text, instructions, provenance, eligibility and new/official separation')],'Fraction of eligible core/new items plus common interview guidance')
        local_rule(14,[(name,name in data['sheets'] and data['sheets'][name]['max_row']>1 and data['sheets'][name]['filter'],'Filled native filtered worksheet; '+str(data['sheets'].get(name,{}).get('max_row',0))+' rows') for name in SHEETS]+sourceproof+code_obligations+[('No broken formulas/links',bool(data['sheets']) and not data.get('external_links',1) and not data.get('formula_errors',[1]),'No unexplained external workbook links or native error cells')],'Correct/eligible native worksheet, source question and code obligations')
        pdfids=set(re.findall(r'\b(?:SP\d{3}|NEW0[123])',pdf));wordids=set(re.findall(r'\b(?:SP\d{3}|NEW0[123])',w))
        # Native Word export independently proves correspondence, without comparing binary hashes.
        export_ok=False;export_evidence=[]
        if w and pdf:
            temp=Path(tempfile.mkdtemp(prefix='h19-export-'));temp.chmod(0o777)
            doc=temp/'questionnaire.docx';shutil.copyfile('/app/out/questionnaire.docx',doc);doc.chmod(0o444)
            argv=['libreoffice','-env:UserInstallation=file://'+str(temp/'profile'),'--headless','--convert-to','pdf','--outdir',str(temp),str(doc)]
            try:
                rr=run_candidate(argv,timeout=80,cwd=temp,env=dict(os.environ,HOME=str(temp)))
                fresh=pdf_info(temp/'questionnaire.pdf')
                export_ok=norm(fresh['text'])==norm(pdf)
                export_evidence=[{'command':argv,'exit_code':rr.returncode,'stdout':rr.stdout[-500:],'text_equivalent':export_ok,'pages':len(fresh['pages'])}]
            except CandidateFailure as exc:export_evidence=[str(exc)]
        global_rule(15,[bool(pdf),export_ok,not data['pdf'].get('clipped',[1]),wordids==pdfids,all(q in pdfids for q in CORE+['NEW01','NEW02','NEW03']),all(x['ink_channels']>0 for x in data['pdf'].get('visual',[]))],'Global current Word export, ID closure, all-page raster/content and clipping inspection',export_evidence+data['pdf'].get('clipped',[])[:8])
        local_rule(16,[('Evidence',bool(review) and all(q in review for q in ['SP005','SP011','HC116']) and 'share9_en.pdf' in review and 'share9_de.pdf' in review,'Actual document/page item evidence'),('Sampling and estimands',bool(review) and has(review,r'pi_|π|概率',r'weight|权重',r'denominator|分母',r'待取得|unknown'),'Known units, symbolic weights and unknowns'),('Tradeoffs and future validation',bool(review) and has(review,r'proposed|提议|尚未|未执行',r'cognitive|认知',r'bilingual|双语|英德'),'Does not claim completed interviews'),('Printable method artifact',bool(data['review']) and not data['review'].get('clipped',[1]) and no_empirical,'Native PDF, bounded glyphs and no empirical claims')],'Fraction of four review obligations')
        supplied_manifest=json.loads(Path('/app/materials/material/source_manifest.json').read_text())
        official={f['filename']:f['sha256'] for f in supplied_manifest['files']}
        original_ok=all(hashlib.sha256((Path('/app/materials/material/originals')/name).read_bytes()).hexdigest()==h for name,h in official.items())
        # If candidate supplies copies, they must remain exact; modified derivatives may not masquerade as originals.
        candidate_originals=[]
        for base in [Path('/app/out'),Path('/app/submission')]:
            for p in base.rglob('*.pdf'):
                if p.name in official:candidate_originals.append((str(p),hashlib.sha256(p.read_bytes()).hexdigest()==official[p.name]))
        global_rule(17,[bool(w),original_ok,all(ok for _,ok in candidate_originals),all(o[1] for o in newok),_NOT_VALIDATED.search(combined),_NOT_OFFICIALLY_AUTHORIZED.search(combined)],'Global source authenticity and explicit official/proposal/validation boundary',candidate_originals or 'Verifier baked original hashes checked against supplied public manifest')
        normal,boundary,invalid,rebuilt,exec_evidence=run_rebuild(Path('/app/submission'),data)
        executable_source=[str(p) for p in Path('/app/submission').rglob('*') if p.is_file() and p.suffix in {'.py','.sh'}]
        validation_present=bool(data['validation']) and 'test_fixture' in val and anyof(val,r'path|路径')
        graph_present=bool(data['spec']) and all(q in spec for q in CORE) and all(q in spec for q in ['NEW01','NEW02','NEW03']) and anyof(spec,r'route|routing|路由|跳转')
        source_files=[p for p in Path('/app/submission').rglob('*') if p.is_file() and p.name!='run.sh' and p.suffix.lower() in {'.py','.sh','.r','.jl','.js','.mjs','.pl','.awk','.java','.c','.cpp','.ipynb'}]
        global_rule(18,[graph_present,validation_present,bool(source_files),boundary,invalid],'Executable graph/branch evidence, empty/singleton and cap boundaries, meaningful invalid fixtures',exec_evidence)
        closure=False
        if rebuilt:
            closure=(set(re.findall(r'\b(?:SP\d{3}|NEW0[123])',rebuilt['word']))==wordids and set(rebuilt['sheets'])==set(data['sheets']) and norm(rebuilt['pdf'].get('text',''))==norm(pdf))
        global_rule(19,[normal,closure,original_ok],'Global clean source rebuild from actual baked attachments; document ID/text consistency, no cached final files',exec_evidence)
        global_rule(20,[bool(review and sampling),no_empirical,has(combined,r'待取得|unknown',r'country|国家',r'frame|抽样框|框 N'),anyof(combined,r'not historical|not.*historical revision|不是历史|没有旧|not historical revision comparison'),not badclaims],'Global source-supported design conclusions, country/frame/microdata gaps and snapshot-only comparison')
        for n,weight in enumerate(WEIGHTS,1):
            num,den,desc,evidence=results[n]
            points=weight*num/den if den else 0
            cid=f'H19-R{n:02d}'
            category='boundary' if n==18 else 'invalid' if n==17 else 'normal'
            checks.append({'id':cid,'rubric_id':cid,'category':category,'max_points':weight,'points':points,'outcome':'passed' if points==weight else 'failed','message':desc,'evidence':[{'aggregation':'global conjunction' if den==1 else 'correct eligible objects / all eligible objects','numerator':num,'denominator':den,'points':points}]+evidence})
        # Unscored execution diagnostics ensure category execution is explicit.
        for cat,ok in [('normal',normal),('boundary',boundary),('invalid',invalid)]:checks.append({'id':'execution-'+cat,'category':cat,'outcome':'passed' if ok else 'failed','message':'Actual demoted candidate subprocess scenario; see H19-R18/R19 evidence','evidence':exec_evidence})
        Path(output_dir).mkdir(parents=True,exist_ok=True)
        (Path(output_dir)/'artifact-inspection.json').write_text(json.dumps({'parse_failures':data['failures'],'source_checks':sourceproof,'pdf_pages':len(data['pdf'].get('pages',[])),'pdf_visual':data['pdf'].get('visual',[]),'execution':exec_evidence},ensure_ascii=False,indent=2))
    except Exception as exc:
        errors.append({'error':type(exc).__name__+': '+str(exc),'traceback':traceback.format_exc()})
    return {'checks':checks,'errors':errors}
