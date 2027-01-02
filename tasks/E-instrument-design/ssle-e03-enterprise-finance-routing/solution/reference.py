#!/usr/bin/python3
"""Offline instrument reconstruction. All cases are test fixtures, not survey data."""
import argparse, hashlib, json, re, subprocess, sys, tempfile
from pathlib import Path
import fitz
from docx import Document
from docx.shared import Inches, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

ROOT=Path('/app/materials/material')
OUT=Path('/app/out')
PAGES={2024:{'K.3':39,'K.4':39,'N.5':40,'K.5':40,'K.6':41,'K.7':41,'K.8.2':41,'K.9':41,'K.10':41,'K.11':42,'K.13':42,'K.14':42,'K.15a':42,'K.15b':42,'K.15c':43,'K.15d':43,'K.16.2':43,'K.17':43,'K.20':44,'K.31':44,'K.32':44,'K.21':44,'K.33':45,'K.34.2':45,'K.35':45,'K.36':45,'K.37':46,'K.38':46,'K.39.2':46,'K.40':46,'K.30':47},2025:{'K.3':31,'K.4':31,'N.5':32,'K.5':32,'K.6':33,'K.8.2b':33,'K.8.2a':33,'K.9':34,'K.10':34,'K.11':34,'K.13':34,'K.14':35,'K.15a':35,'K.15d':35,'K.16.2a':35,'K.16.2b':36,'K.17':36,'K.20':36,'K.32':36,'K.21':37,'K.33':37,'K.34.2':37,'K.35':37,'K.36':38,'K.38':38,'K.39.2':38,'K.40':39}}
INTRO='研究编辑访问稿；中文说明不是官方翻译。官方摘录来源为World Bank Enterprise Surveys 2024/2025；新增NEW01—NEW03仅为研究设计提案，未验证、非官方授权题。未提供微观回答，不报告企业融资障碍发生率、比例、均值、响应率或效度结果。访员请先确认版本、经营场所及财政年A.20，按所属版本访问原题，不把两版重复访问。回答者为了解本经营场所财务的经理/财务负责人；非官方指定新增角色。所有大写访员提示与不知道/拒答不读出。'
CHAIN=[('需求','需要外部资金的潜在状态，不由未申请直接推断；K.17=1为足够资本，2手续复杂与6预期拒绝不是无需求。'),('未申请','财政年无贷款及授信提交：2024 K.16.2=4；2025两申请题均2；不知道另列。'),('申请','财政年已提交贷款或授信申请；2024 K.16.2=1/2/3，2025任一申请题=1。'),('拒绝','K.20=3为最近申请被拒；4撤回与-6在审不是拒绝。'),('批准','K.20=1全部批准或2部分批准；不等于实际到账，不等于当前持有。'),('到账','NEW03同一获批贷款首笔资金实际收到，获批未到账单列为删失，不记0天。')]
EST=[['贷款申请率','正式合格经营场所；财政年[a20y]','贷款申请yes的经营场所','贷款申请状态已知的合格经营场所；不只借款人','sum(w*Iloan)/sum(w*Iknown)','缺少微观回答/权重不能估计；未知状态另报缺失，不能当no'],['拒绝率','财政年有申请的经营场所最近一宗贷款或授信申请，不是所有申请次数','K.20=3的最近申请','K.20已知的最近申请：1/2/3/4/-6；撤回与在审保留非拒绝分类','sum(w*Ireject)/sum(w*Iknown_outcome)','没有所有申请逐笔记录，不能估计逐申请总体拒绝率；可另定义已决定分母1/2/3并明确区别'],['实际到账等待时间','NEW01对应最近已提交并获批贷款且已到账者','sum(w*days)，单位日历天，提交至首笔实际到账','同一事件获批且已到账且days已知者；不是全体申请或经营场所','sum(w*days*Ireceived_known)/sum(w*Ireceived_known)','尚未到账右删失、取消、不知道/拒答不记0；不能把K.32决定时间或K.35电子支付到账替代贷款到账；需披露选择性']]
SAM=[['目标总体','非农业、非采掘、正式私营经济；ISIC范围见原件；至少5名雇员，全部或部分私有；排除全政府、合作社','已知','wb_sampling.pdf p2–3'],['分析单位','establishment，独立管理和劳动力控制；排除无生产销售总部，不把多场所firm合并','已知','wb_esmanual.pdf p2；wb_sampling.pdf p8'],['分层','sector × size × region；small 5–19, medium 20–99, large 100+；极大经济体可加top1%','已知','wb_sampling.pdf p3'],['抽选及基本权重','层内随机抽选；pi_h=n_h/N_h，w_h=1/pi_h=N_h/n_h；不得填实际概率','符号公式','wb_sampling.pdf p6–7、10'],['资格调整','如抽样框与总体同源，以eligible/contact的假设调整；strict/median/weak；独立框可能不适用','已知规则，实际待取得','wb_sampling.pdf p7–9'],['非响应','同sector/size/region单元替补；假设需审查，不等于消除偏差；实施报告有非响应统计','已知规则','wb_sampling.pdf p7'],['框N_h','待取得','未知，不是0','未提供国家抽样框'],['响应率、分层PSU数量','待取得','未知，不是0','未提供实施报告/微观记录；不擅设聚类PSU'],['成本、预算','待取得','未知，不是0','未提供'],['权重接口','待取得：establishment_id、sector、size、region、selection_probability、design_weight、eligibility/contact dispositions、nonresponse、panel/fresh、final_weight、stratum、PSU如适用、FPC/replicate weights如提供','未知字段待取得','wb_sampling.pdf p6–12'],['方差接口','分层Taylor线性化或官方复制权重；需真实strata/PSU与有限总体资料；不可假定独立同分布','符号方法','wb_sampling.pdf p6–12'],['规划样本量','n = N*z²*P*(1-P)/((N-1)*d²+z²*P*(1-P)); 仅公式，实际N、响应率、成本待取得','符号公式，非实测','wb_sampling.pdf p4–5']]
DIFF=[['K.3','2024 p39; 2025 p31','2025新增owners/equity与bonds单列；other由k3hd改k3dgh；不能直接把2024残余逐项拆分'],['K.5','2024 p40; 2025 p32–33','2025 bonds单列k5j/j1；other k5hdj改k5dgh；2025百分比与金额模式分开展示，仍不能混填'],['K.7','2024 p41; 2025 p33','2025删除透支题；未问不等于无透支'],['K.8.2','2024 p41; 2025 p33–34','2024单题1loan/2line/3both/4no；2025分成K.8.2a贷款与b授信，1yes/2no/-9unknown；部分未知不能强行转成no'],['K.15b/K.15c','2024 p42–43; 2025 p35','2025删除数量及余额；批准值K.11不是余额'],['K.16.2','2024 p43; 2025 p35–36','2025拆成a贷款、b授信；纸面b的变量标签重复K162a，按题号区分保留原标记并记编辑别名K162b，不改原PDF'],['K.31','2024 p44; 2025 p36','2025删除贷款申请费用'],['K.32','2024 p44; 2025 p36–37','2024贷款申请且非在审；2025额外排除撤回；k20简称映射题号K.20/k20a1。未知结果不自动作已决定，需追问/保留未知'],['K.36/K.40','2024 p45–46; 2025 p38–39','2025新增-5 above 0 below 0.5%与-6 costless；不是负费用'],['K.37','2024 p46; 2025 p38','2025删除月费题'],['K.30','2024 p47; 2025 p39','2025 Finance不再有access to finance obstacle题；不能制造跨版无变化'],['K.4/N.5/K.6/K.9/K.10/K.11/K.13/K.14/K.15a/K.15d/K.17/K.20/K.21/K.33/K.34.2/K.35/K.38/K.39.2','逐题SourceQuestions对应页','核心构念与大部分代码保留；有措辞/卡号/分页变化。K.13否跳转2024到K.15b而2025到K.15d；支付跳转末端2024 K.30、2025 section J。K.35两版0=少于1日；不混为贷款到账。']]

def dump(p,x): p.write_text(json.dumps(x,ensure_ascii=False,indent=2))
def load_sources():
    manifest=json.loads((ROOT/'source_manifest.json').read_text())
    for f in manifest['files']:
        assert hashlib.sha256((ROOT/'originals'/f['filename']).read_bytes()).hexdigest()==f['sha256']
    return {y:fitz.open(ROOT/'originals'/f'wb_es{y}.pdf') for y in PAGES}

def meta(q,y):
    if q in ['K.3','K.4','N.5','K.5','K.21'] or q.startswith('K.16') or q in ['K.17','K.20','K.31','K.32']:
        window='财政年[a20y]；K.20为此期间最近申请；K.31/K.32条件见原文'
    elif q in ['K.9','K.10','K.11','K.13','K.14','K.15a']:
        window='当前持有贷款/授信中的最近一笔，批准时点/合同'
    elif q in ['K.33','K.34.2','K.35','K.36','K.37','K.38','K.39.2','K.40']:
        window='当前典型月份/典型交易；K.35为电子支付非贷款'
    else: window='当前状态'
    unit='分类代码；-9不知道（仅按原题允许），不擅自添加官方拒答码'
    if q in ['K.3','K.5','K.33','K.36','K.38','K.40']: unit='百分比0–100；缺失/特殊码见原文'+('；可整组改LCU金额，不可混用' if q=='K.5' else '')
    if q in ['N.5','K.11','K.15a','K.15c','K.31','K.37']: unit='LCU本地货币；具体币种待国家信息；-9不知道'+('；-8拒答' if q in ['K.11','K.15c'] else '')
    if q in ['K.32','K.35']: unit='日；-9不知道'+('；0表示少于1日' if q=='K.35' else '')
    if q=='K.10': unit='四位年份；-9不知道'
    if q=='K.15b': unit='笔数；-9不知道'
    return window,unit

def rule(q,y):
    common={'K.4':'1→N.5→K.5；2/-9→K.6','K.5':'百分比整组或LCU整组择一；合计100%或N.5总额；→K.6','K.13':f'1→K.14→K.15a；2/-9→'+('K.15b' if y==2024 else 'K.15d'),'K.17':'仅确认无申请，所有代码→K.21；1足够资本；2/6不是无需求','K.20':'最近申请结果1/2批准、3拒绝、4撤回、-6在审、-9未知；后续贷款资格分支','K.32':'仅贷款申请；2024排除-6；2025排除-6及4；-9仍是未知不是决定','K.33':'0/-9→K.38；正数→K.34.2','K.34.2':'-9→K.38；其他→K.35→K.36','K.38':'0/-9→'+('K.30' if y==2024 else 'END(section J)')+'；正数→K.39.2','K.39.2':'-9→'+('K.30' if y==2024 else 'END(section J)')+'；其他→K.40'}
    seq=list(PAGES[y]); nxt=seq[seq.index(q)+1] if seq.index(q)+1<len(seq) else 'NEW01（先核资格）/NEW02'
    if q=='K.15b': return '-9→K.15d；已知非负笔数→K.15c'
    if q=='K.20': return ('仅贷款申请→K.31；仅授信申请→K.21' if y==2024 else '贷款申请且结果不是-6/4→K.32；否则→K.21')
    if q=='K.31': return '结果不是-6→K.32；在审-6→K.21'
    if q=='K.32': return '资格：'+('贷款申请且非-6' if y==2024 else '贷款申请且非-6/4')+'；所有回答（含-9）→K.21；未知结果不代表已决定'
    if q=='K.8.2': return '1/2/3→K.9；4/-9→K.15d'
    if q=='K.8.2b': return '所有答案→K.8.2a；两题完成后联合判断'
    if q=='K.8.2a': return '任一1→K.9；都2/-9→K.15d'
    if q=='K.16.2': return '1/2/3→K.20；4→K.17；-9→K.21'
    if q=='K.16.2a': return '所有答案→K.16.2b；两题完成后联合判断'
    if q=='K.16.2b': return '任一1→K.20；无1但含-9→K.21；两2→K.17；yes优先于unknown'
    return common.get(q,'所有允许答案→'+nxt+'；若拒绝整个访问则END_REFUSAL。')

def records(docs):
    result=[]
    for y,d in docs.items():
        pages=[p.get_text() for p in d]
        text='\n'.join(pages)
        # Extract exact blocks between question identifiers, retaining all printed options.
        matches=list(re.finditer(r'(?m)^\s*((?:K|N)\.\s*\d+(?:\.\d+)?[a-z]?)\s',text))
        for q,p in PAGES[y].items():
            idx=next((i for i,m in enumerate(matches) if re.sub(r'\s','',m.group(1)).lower()==q.lower()),None)
            if idx is None:
                excerpt=pages[p-1]
            else:
                start=matches[idx].start(); end=matches[idx+1].start() if idx+1<len(matches) else len(text)
                excerpt=text[start:end].strip()
                if len(excerpt)>9000: excerpt=pages[p-1]
            window,unit=meta(q,y)
            result.append(dict(id=q,version=y,file=f'wb_es{y}.pdf',page=p,text=excerpt,window=window,unit=unit,eligibility=rule(q,y),respondent='本经营场所经理/财务知情人（研究访问安排）'))
    return result

def route(a):
    if not isinstance(a,dict): raise ValueError('fixture must be an object')
    y=a.get('version',2025)
    if type(y)!=int or y not in (2024,2025): raise ValueError('version must be 2024/2025')
    if a.get('refusal',False): return ['START','END_REFUSAL']
    if a.get('eligible',True) is False: return ['START','END_INELIGIBLE']
    if y==2025:
        loan=a.get('loan',2); line=a.get('line',2)
        if any(type(v)!=int or v not in [1,2,-9] for v in [loan,line]): raise ValueError('invalid application code')
        applied=1 in [loan,line]; unknown=-9 in [loan,line]; hasloan=loan==1
    else:
        v=a.get('application',4)
        if type(v)!=int or v not in [1,2,3,4,-9]: raise ValueError('invalid application code')
        applied=v in [1,2,3]; unknown=v==-9; hasloan=v in [1,3]
    def code(name,default,allowed):
        v=a.get(name,default)
        if type(v)!=int or v not in allowed: raise ValueError('invalid '+name)
        return v
    prefix=['START','K.3','K.4']
    if code('fixed_assets',2,[1,2,-9])==1: prefix += ['N.5','K.5']
    prefix += ['K.6']+(['K.7','K.8.2'] if y==2024 else ['K.8.2b','K.8.2a'])
    held=code('holding',4,[1,2,3,4,-9]) in [1,2,3] if y==2024 else 1 in [code('held_loan',2,[1,2,-9]),code('held_line',2,[1,2,-9])]
    if held:
        prefix += ['K.9','K.10','K.11','K.13']
        if code('collateral',2,[1,2,-9])==1: prefix += ['K.14','K.15a']
        if y==2024:
            prefix.append('K.15b')
            count=a.get('outstanding_count',1)
            if type(count)!=int or count<0 and count!=-9: raise ValueError('invalid outstanding_count')
            if count!=-9: prefix.append('K.15c')
    prefix.append('K.15d')
    path=prefix+['K.16.2' if y==2024 else 'K.16.2a']
    if y==2025: path.append('K.16.2b')
    if applied:
        path.append('K.20'); k=a.get('outcome',-9)
        if type(k)!=int or k not in [1,2,3,4,-6,-9]: raise ValueError('invalid outcome')
        if hasloan and y==2024: path.append('K.31')
        if hasloan and k!=-6 and (y==2024 or k!=4): path.append('K.32')
    elif not unknown: path.append('K.17')
    path.append('K.21')
    path.append('K.33')
    def percent(name):
        v=a.get(name,0)
        if type(v) not in [int,float] or not (v==-9 or 0<=v<=100): raise ValueError('invalid '+name)
        return v
    if percent('epay_sales')>0:
        path.append('K.34.2')
        if code('epay_receive_method',1,[1,2,3,4,-9])!=-9:
            path += ['K.35','K.36']+(['K.37'] if y==2024 else [])
    path.append('K.38')
    if percent('epay_purchases')>0:
        path.append('K.39.2')
        if code('epay_pay_method',1,[1,2,3,4,-9])!=-9: path.append('K.40')
    if y==2024: path.append('K.30')
    if hasloan: path.append('NEW01')
    path.append('NEW02')
    stage=a.get('stage',0)
    if type(stage)!=int or stage not in [0,1,2,-8,-9]: raise ValueError('invalid abandonment stage')
    if stage in [1,2]:
        reason=a.get('reason',-9)
        if type(reason)!=int or reason not in [1,2,3,4,5,6,7,8,-8,-9]: raise ValueError('invalid abandonment reason')
        path.append('NEW02.reason')
    # Independent event confirmation is necessary: K20 may be a credit-line outcome.
    approved=a.get('same_loan_approved',False)
    if type(approved)!=bool: raise ValueError('approval confirmation must be bool')
    if approved and not hasloan: raise ValueError('approved event requires loan application')
    if hasloan and approved:
        path.append('NEW03'); receipt=a.get('receipt',-9)
        if type(receipt)!=int or receipt not in [1,2,3,-8,-9]: raise ValueError('invalid receipt')
        if receipt==1:
            days=a.get('days',-9)
            if type(days)!=int or days<0 and days!=-9: raise ValueError('days must be nonnegative integer or -9')
            path.append('NEW03.days')
        elif a.get('days') is not None: raise ValueError('unreceived loan cannot have days')
    path.append('END'); return path

def validate():
    cases=[('approved_received',dict(loan=1,line=2,outcome=1,same_loan_approved=True,receipt=1,days=7)),('same_day',dict(loan=1,outcome=2,same_loan_approved=True,receipt=1,days=0)),('approved_unreceived',dict(loan=1,outcome=1,same_loan_approved=True,receipt=2)),('cancelled',dict(loan=1,outcome=1,same_loan_approved=True,receipt=3)),('withdrawn',dict(loan=1,outcome=4,stage=2,reason=2)),('rejected',dict(loan=1,outcome=3)),('pending',dict(loan=1,outcome=-6)),('credit_only',dict(loan=2,line=1,outcome=1)),('no_need',dict(loan=2,line=2,stage=0)),('discouraged',dict(loan=2,line=2,stage=1,reason=6)),('unknown',dict(loan=-9,line=2)),('yes_over_unknown',dict(loan=1,line=-9,outcome=3)),('refusal',dict(refusal=True)),('ineligible',dict(eligible=False)),('2024_withdrawal',dict(version=2024,application=1,outcome=4,stage=2,reason=2))]
    rows=[]
    cases += [('full_core_2024',dict(version=2024,application=3,outcome=1,fixed_assets=1,holding=3,collateral=1,epay_sales=50,epay_purchases=30)),('full_core_2025',dict(loan=1,line=1,outcome=2,fixed_assets=1,held_loan=1,collateral=1,epay_sales=100,epay_purchases=100)),('skip_balance',dict(version=2024,holding=1,outstanding_count=-9)),('unknown_epay',dict(epay_sales=-9,epay_purchases=-9)),('unknown_collateral',dict(held_line=1,collateral=-9))]
    for name,a in cases:
        path=route(a); assert path[-1].startswith('END') and len(path)==len(set(path))
        rows.append(dict(name=name,test_fixture=True,input=a,path=path,result='passed'))
    for name,a in [('negative_days',dict(loan=1,same_loan_approved=True,receipt=1,days=-1)),('false_receipt',dict(loan=1,same_loan_approved=True,receipt=2,days=0)),('bad_code',dict(loan=77)),('boolean_days',dict(loan=1,same_loan_approved=True,receipt=1,days=True))]:
        try: route(a)
        except ValueError as e: rows.append(dict(name=name,test_fixture=True,input=a,rejected=True,message=str(e)))
        else: raise AssertionError(name)
    for y in [2024,2025]:
        relevant=[row for row in rows if row.get('input',{}).get('version',2025)==y and 'path' in row]
        assert set(PAGES[y]) <= {q for row in relevant for q in row['path']}
    return dict(test_fixture=True,description='题图路径自检，不是受访者数据',cases=rows)

def new_doc(title):
    d=Document(); s=d.sections[0]; s.top_margin=s.bottom_margin=Inches(.65); s.left_margin=s.right_margin=Inches(.7)
    normal=d.styles['Normal']; normal.font.name='DejaVu Sans'; normal.font.size=Pt(10)
    normal._element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
    normal.paragraph_format.space_after=Pt(1)
    normal.paragraph_format.space_before=Pt(0)
    d.add_heading(title,0); return d

def pdf(d,path):
    doc=OUT/(path+'.docx'); d.save(doc)
    with tempfile.TemporaryDirectory(prefix='h11-lo-') as profile:
        result=subprocess.run(['libreoffice','-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf','--outdir',str(OUT),str(doc)],capture_output=True,text=True,timeout=100)
    if result.returncode or not (OUT/(path+'.pdf')).exists(): raise RuntimeError(str(result))

def build():
    OUT.mkdir(parents=True,exist_ok=True); docs=load_sources(); rs=records(docs); new=json.loads(Path(__file__).with_name('new_items.json').read_text())
    d=new_doc('企业融资路径访问模块 / Research editing draft')
    d.add_paragraph(INTRO)
    d.add_heading('访问规则和资格',1)
    d.add_paragraph('每个版本保持独立题序，A.20先定末个完整财政年日期。经营场所须独立管理及控制劳动力；原问卷B.2全政府100%结束，B.6b未注册-7终止。2025 p1列总部生产销售与独立财务字段；2019手册不替代2025新题。源页是物理PDF页，原印刷页码如有不同以附件页脚核对。')
    for label,desc in CHAIN: d.add_paragraph(label+'：'+desc)
    d.add_paragraph('实际到账只在研究附加NEW03测量；批准值K.11是合同批准额度，授信可未提款，不是实际借款额或余额；2024余额另见K.15c；所有者个人贷款K.15d独立，不合并到经营场所贷款。LCU具体币种待取得。')
    for y in [2024,2025]:
        d.add_page_break(); d.add_heading(f'{y} 官方原文摘录：仅选择对应版本访问',1)
        for p in ([1,2,3,4] if y==2024 else [1,2,4,5]):
            d.add_heading(f'前置依据 wb_es{y}.pdf 物理页{p}',2)
            for line in docs[y][p-1].get_text().splitlines():
                if line.strip(): d.add_paragraph(line)
        for r in [r for r in rs if r['version']==y]:
            d.add_heading(f"{r['id']} | {r['file']} 物理页{r['page']}",2)
            d.paragraphs[-1].paragraph_format.page_break_before=True
            d.add_paragraph('研究编辑提示：'+r['window']+'；'+r['unit']+'；资格/跳转：'+r['eligibility'])
            for line in r['text'].splitlines():
                if line.strip():
                    para=d.add_paragraph(line)
                    para.paragraph_format.keep_with_next=True
            d.paragraphs[-1].paragraph_format.keep_with_next=False
    d.add_page_break(); d.add_heading('研究提案附加模块：在官方Finance结束后访问',1)
    for n in new:
        d.add_heading(n['id']+' '+n['status'],2)
        for k in ['stem','eligibility','window','hint','reason','link']: d.add_paragraph(k+'：'+n[k])
        for code,text in n['options'].items(): d.add_paragraph(code+' = '+text)
    pdf(d,'questionnaire')
    report=new_doc('方法审查与抽样交接 / Not empirical results')
    report.add_paragraph(INTRO)
    report.add_heading('需求链与分析口径',1)
    for label,desc in CHAIN: report.add_paragraph(label+'：'+desc)
    for row in EST: report.add_heading(row[0],2); report.add_paragraph(' | '.join(row[1:]))
    report.add_paragraph('三种指标不共用分母。已知状态分母不是全体总体的无偏保证：需披露缺失和非响应假设；全体经营场所率须取得状态并进行合理缺失处理。无微观回答无法估计。贷款申请率单独区分授信；可另报告贷款或授信合并申请率但标明口径。')
    report.add_heading('工具、单位、时间窗',1)
    report.add_paragraph('依据wb_esmanual.pdf p22–23：授信是可用额度可不提款，贷款为固定金额/期限；K.11为批准时合同值，不能作为实际到账或余额。K.15d所有者个人借款独立记录；所有者抵押物K.14d也不意味着个人贷款。百分比记0–100整数，-9不是负比例；2019手册p5–6说明四舍五入及单位转换，货币由回答者以LCU报告，访员不自行换汇。2025 K.36/K.40的-5/-6是类别，不是负费用。A.20财政年不同于当前K.6/K.8.2和典型月份支付题；K.32决定延迟与K.35支付延迟不能替代NEW03。')
    report.add_heading('逐项版本审查及取舍',1)
    for row in DIFF: report.add_heading(row[0],2); report.add_paragraph(' | '.join(row[1:]))
    report.add_paragraph('真实发现：2025 p36的K.16.2b下变量印成K162a，与p35贷款变量重复。交付保留题ID和原文，用明确编辑别名区分，不默改原件。K.32将k20用作简称，按K.20/k20a1解释；若贷款与授信都申请，最近申请可能不同，NEW03要求确认同一贷款事件，避免错误联结。拒答整个访问→END_REFUSAL，不向官方未列码题目随意添-8。')
    report.add_heading('已知抽样输入与未取得参数',1)
    for row in SAM: report.add_paragraph(' | '.join(row))
    report.add_paragraph('权重公式是符号接口，不是实际概率。层单元n/N与资格调整须结合国家实施报告；不直接把非响应调整乘两次。正式企业经营场所与户主个人贷款分开；panel/fresh混合权重见wb_sampling.pdf p9–12，不能用简单新样本权重代替。未知框N、响应率、分层PSU数量、成本、权重及国家参数全部待取得。没有微观回答，不能做融资障碍发生率或效度结论。')
    report.add_paragraph('金额以LCU本地货币记录，具体币种待取得国家资料，不能擅设美元或换汇。每个指标另需同一真实设计的stratum、PSU（如适用）、final_weight和非响应记录；方差方法与未知接口见SamplingInputs。')
    report.add_heading('后续可行验证与复建说明',1)
    report.add_paragraph('建议未来开展认知访谈，检查贷款/授信区分、申请事件联结、数字渠道理解及到账日期回忆；尚未执行。之后用授权试调查检验跳转与缺失机制，取得国家框与实施报告后做设计加权及敏感性分析。原PDF不改；新题独立提案，官方出版不等于授权。run.sh离线从原件提取并重建全部成品；questionnaire.pdf由当前DOCX经LibreOffice导出。questionnaire_spec的questions保存逐题来源和条件，route_schema说明公开逻辑CLI；validation全部test_fixture。')
    pdf(report,'review_and_sampling')
    wb=Workbook(); wb.remove(wb.active)
    def sheet(name,headers,rows):
        ws=wb.create_sheet(name); ws.append(headers)
        for row in rows: ws.append([json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for v in row])
        ws.freeze_panes='A2'; ws.auto_filter.ref=ws.dimensions
        for c in ws[1]: c.font=Font(bold=True)
        for row in ws.iter_rows(min_row=2):
            for c in row: c.alignment=Alignment(wrap_text=True,vertical='top')
        for col in range(1,len(headers)+1): ws.column_dimensions[get_column_letter(col)].width=26 if col<3 else 65
        return ws
    sheet('ReadMe',['项目','说明'],[['边界',INTRO],['已提供','四份官方PDF及manifest/reading-index，非受访数据'],['未知','国家框N、响应率、PSU、成本、权重、微观回答待取得'],['使用','选择2024或2025版本，不混合访问；筛选version/id；来源页为物理页；英文摘录为官方原文，中文是研究编辑'],['JSON','questions逐题；routing为条件说明；route CLI接收单个test_fixture JSON并返回path；validation不含人口结果']])
    src=sheet('SourceQuestions',['id','version','file','physical_pdf_page','official_text_and_codes','construct','respondent','window'],[[r['id'],r['version'],r['file'],r['page'],r['text'],r['id']+' 财务构念，见原文',r['respondent'],r['window']] for r in rs])
    for row in src.iter_rows(min_row=2): row[2].hyperlink='../materials/material/originals/'+str(row[2].value)+'#page='+str(row[3].value)
    sheet('Eligibility',['id','version','population','condition','boundary','source'],[[r['id'],r['version'],'正式合格经营场所',r['eligibility'],'未知单列；整访拒答终止；不假定无需求',r['file']+' p'+str(r['page'])] for r in rs])
    sheet('Routing',['id','version','condition/answer','target/type','termination','validation'],[[r['id'],r['version'],r['eligibility'],'条件跳转；其余顺序下一题','END/END_REFUSAL；官方模块外到下一section','原文核对；贷款申请研究附加图见validation.json'] for r in rs]+[[n['id'],'研究提案',n['eligibility'],n['link'],'END','可执行route/validation'] for n in new])
    sheet('Codebook',['id','version','actual_options_codes','unit','missing_codes_meanings'],[[r['id'],r['version'],r['text'],r['unit'],'按原文：-9不知道；仅列有时-8拒答/-7不适用/-6在审或零费用/-5低费用；不可跨题复用'] for r in rs])
    sheet('NewItems',['id','status','stem','options','eligibility','window','hint','reason','link'],[[n[k] for k in ['id','status','stem','options','eligibility','window','hint','reason','link']] for n in new])
    sheet('VersionCrosswalk',['question','evidence','comparison'],DIFF)
    sheet('SamplingInputs',['parameter','value/formula','status','source'],SAM)
    sheet('Estimands',['indicator','target_population','numerator','denominator','formula','not_estimable'],EST)
    wb['Estimands'].cell(1,7,'weight_variance_interface')
    for row in range(2,5): wb['Estimands'].cell(row,7,'真实final_weight + strata + PSU（如适用）+ 非响应/资格处置；框N/FPC及复制权重如提供；未知待取得，不假设iid')
    wb['Estimands'].auto_filter.ref=wb['Estimands'].dimensions
    sheet('Evidence',['finding','file/page','observation','certainty','recommendation'],[[r[0],r[1],r[2],'原件直接核对','保留官方；研究提案另列'] for r in DIFF]+[['无微观回答','提供文件清单','只有调查工具','确定','不能计算企业比例/均值/响应率'],['抽样口径','wb_sampling.pdf p3,7–12','分层设计和资格/权重规则，非本次国家参数','确定规则；实际数值未知','待取得框及实施报告']])
    wb.save(OUT/'finance_routing.xlsx')
    spec=dict(description='可执行逻辑CLI: python3 reference.py route INPUT.json，返回path；输入为test_fixture，非经验数据。官方核心按version独立。',questions=rs,new_items=new,routing=[dict(id=r['id'],version=r['version'],condition=r['eligibility']) for r in rs],route_schema={'version':'2024|2025','loan/line':'2025:1/2/-9','application':'2024:1/2/3/4/-9','outcome':'K20:1/2/3/4/-6/-9','stage':'NEW02 0/1/2/-8/-9','same_loan_approved':'boolean event confirmation','receipt':'1/2/3/-8/-9','days':'nonnegative integer or -9 only if receipt=1'},source_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'originals').glob('*.pdf')})
    dump(OUT/'questionnaire_spec.json',spec); dump(OUT/'validation.json',validate())

if __name__=='__main__':
    try:
        if len(sys.argv)>1 and sys.argv[1]=='route': print(json.dumps({'test_fixture':True,'path':route(json.loads(Path(sys.argv[2]).read_text()))},ensure_ascii=False))
        elif len(sys.argv)==1: build()
        else: raise ValueError('usage: reference.py [route fixture.json]')
    except (ValueError,AssertionError) as exc:
        print(str(exc),file=sys.stderr); sys.exit(2)
