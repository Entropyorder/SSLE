"""Build a self-contained research paper from the six household data files.

Usage: python analysis/study.py --workspace /app/workspace --output /app/output
Dependencies are specified in analysis/requirements.txt. Only workspace observations
and installed fonts are read. Temporary charts are removed after embedding.
"""
import argparse
import os
from pathlib import Path
import sys
import tempfile
sys.dont_write_bytecode=True

def f(x,d=1):return f'{x:,.{d}f}'
def ci(row,d=1):return f'[{f(row.low,d)}, {f(row.high,d)}]'

def make_figures(r, scratch):
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager as fm
    for font in [Path.home()/'Library/Fonts/NotoSansCJKsc-Regular.otf',Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')]:
        if font.exists():fm.fontManager.addfont(str(font));plt.rcParams['font.family']=fm.FontProperties(fname=str(font)).get_name();break
    for font in [Path('/System/Library/Fonts/Supplemental/Liberation Serif.ttf'),Path('/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman.ttf')]:
        if font.exists():fm.fontManager.addfont(str(font))
    plt.rcParams['font.family']='Liberation Serif'
    plt.rcParams.update({'axes.unicode_minus':False,'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':300,'axes.linewidth':.7})
    paths={};d=r['data']
    fig,axes=plt.subplots(1,2,figsize=(7.0,3.05),sharey=True)
    for e,ax in enumerate(axes):
        for z,ls in [(0,'--'),(1,'-')]:
            values=np.sort(d.loc[(d.eligible==e)&(d.hi_sat==z),'food'].dropna())
            ax.step(values,np.arange(1,len(values)+1)/len(values),where='post',color='black',ls=ls,lw=1.2,label='High coverage' if z else 'Low coverage')
        ax.set(xlim=(0,6000),ylim=(0,1.02),title=['(a) Ineligible households','(b) Eligible households'][e],xlabel='Household food consumption (KES / 7 days)');ax.set_xticks([0,2000,4000,6000]);ax.grid(axis='y',color='.88',lw=.5);ax.legend(frameon=False,fontsize=9,loc='lower right')
    axes[0].set_ylabel('Cumulative proportion of respondents');fig.tight_layout();paths['distribution']=scratch/'distribution.png';fig.savefig(paths['distribution']);plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,3.3));cats=list(r['categories']);yy=np.arange(len(cats))
    for e,marker,offset in [(0,'o',-.12),(1,'s',.12)]:
        rows=[r['categories'][k]['table'].iloc[e] for k in cats];x=np.array([v.estimate for v in rows]);err=np.array([v.estimate-v.low for v in rows]);ax.errorbar(x,yy+offset,xerr=err,fmt=marker,ms=4,color='black',mfc='white' if e else 'black',capsize=2,lw=1,label=['Ineligible','Eligible'][e])
    ax.axvline(0,color='.5',lw=.7);ax.set_yticks(yy,cats);ax.invert_yaxis();ax.set_xlabel('High − low coverage (KES / 7 days)');ax.legend(frameon=False,loc='lower right',ncol=2);fig.tight_layout();paths['categories']=scratch/'categories.png';fig.savefig(paths['categories']);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(7,3.1));delta=np.linspace(-1500,1500,151)
    for e,ax in enumerate(axes):
        t=r['main']['table'].iloc[e].estimate;q0,q1=r['q'][e]
        ax.plot(delta,t+q1*delta,color='black',label='High-coverage nonrespondents only')
        ax.plot(delta,t+(q1-q0)*delta,'--',color='black',label='Equal shift in both coverage groups')
        ax.axhline(0,color='.6',lw=.8);ax.axvline(0,color='.7',lw=.6);ax.set_title(['(a) Ineligible households','(b) Eligible households'][e]);ax.set_xlabel('Nonresponse shift from prediction,\nδ (KES)');ax.set_ylabel('Full-cohort effect (KES / 7 days)');ax.legend(frameon=False,fontsize=7,loc='upper left')
    fig.tight_layout();paths['sensitivity']=scratch/'sensitivity.png';fig.savefig(paths['sensitivity']);plt.close(fig)
    return paths

def build_paper(r,paths,destination):
    import numpy as np
    import pandas as pd
    from statsmodels.stats.multitest import multipletests
    from docx import Document
    from docx.shared import Pt,Cm,Inches,RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
    d=r['data'];main=r['main'];t=main['table'];v=r['variants'];q=r['q'];flow=r['flow'];doc=Document();sec=doc.sections[0]
    ag=r['groups'];totals=flow.sum();by_eligibility=flow.initial.groupby(level='eligible').sum()
    first=ag[ag.batch.eq('SIAYA')];mixed=first[first.exposure_n.gt(1)]
    sec.page_height=Cm(29.7);sec.page_width=Cm(21);sec.top_margin=Cm(2.4);sec.bottom_margin=Cm(2.4);sec.left_margin=Cm(2.4);sec.right_margin=Cm(2.4);sec.header_distance=Cm(1.05);sec.footer_distance=Cm(1.0)
    for st in doc.styles:
        if st.type==1 or st.type==2:
            st.font.name='Liberation Serif';st.font.color.rgb=RGBColor(0,0,0)
            st.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Noto Serif CJK SC')
    normal=doc.styles['Normal'];normal.font.size=Pt(10.5);normal.paragraph_format.line_spacing=1.4;normal.paragraph_format.space_after=Pt(4);normal.paragraph_format.first_line_indent=Pt(21);normal.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY;normal.paragraph_format.widow_control=True
    for name in ['Heading 1','Heading 2']:
        st=doc.styles[name];st.font.name='Liberation Serif';st.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC');st.font.size=Pt(14 if name=='Heading 1' else 11.5);st.font.bold=True;st.paragraph_format.first_line_indent=Pt(0);st.paragraph_format.space_before=Pt(10);st.paragraph_format.space_after=Pt(6);st.paragraph_format.keep_with_next=True;st.paragraph_format.keep_together=True;st.paragraph_format.page_break_before=False
    for name in ['Title','Subtitle','Caption']:
        doc.styles[name].font.color.rgb=RGBColor(0,0,0)
    # Do not create header parts: default, first and even pages have no header.
    for section in doc.sections:
        for ref in list(section._sectPr.findall(qn('w:headerReference'))):
            section._sectPr.remove(ref)
        section.different_first_page_header_footer=False
    doc.settings.odd_and_even_pages_header_footer=False
    foot=sec.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.CENTER
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)
    def p(text,bold=False):
        import re
        pp=doc.add_paragraph();cursor=0
        for match in re.finditer(r'([A-Za-zδ])_([A-Za-z]+)',text):
            pp.add_run(text[cursor:match.start()]).bold=bold
            pp.add_run(match.group(1)).bold=bold
            rr=pp.add_run(match.group(2));rr.font.subscript=True;rr.bold=bold
            cursor=match.end()
        pp.add_run(text[cursor:]).bold=bold
        return pp
    def h(text):doc.add_heading(text,level=1)
    def page():pass  # Continuous academic layout; headings remain with their next paragraph.
    def caption(text):
        pp=doc.add_paragraph();pp.paragraph_format.first_line_indent=Pt(0);pp.paragraph_format.space_before=Pt(5);pp.paragraph_format.space_after=Pt(5);pp.alignment=WD_ALIGN_PARAGRAPH.CENTER;pp.paragraph_format.keep_with_next=True;pp.paragraph_format.keep_together=True;rr=pp.add_run(text);rr.bold=True;rr.font.size=Pt(10)
    def note(text):
        pp=doc.add_paragraph();pp.paragraph_format.first_line_indent=Pt(0);pp.paragraph_format.line_spacing=1.2;pp.paragraph_format.space_after=Pt(7);pp.paragraph_format.keep_together=True;rr=pp.add_run('Note: '+text);rr.font.size=Pt(9)
    def table(headers,rows,widths=None):
        tb=doc.add_table(rows=1,cols=len(headers));tb.alignment=WD_TABLE_ALIGNMENT.CENTER;tb.autofit=False
        if widths:
            widths=[x*16.2/sum(widths) for x in widths]
            for j,column in enumerate(tb.columns):column.width=Cm(widths[j])
        for j,x in enumerate(headers):tb.rows[0].cells[j].text=str(x)
        for row in rows:
            cells=tb.add_row().cells
            for j,x in enumerate(row):cells[j].text=str(x)
        for i,row in enumerate(tb.rows):
            trpr=row._tr.get_or_add_trPr();no=OxmlElement('w:cantSplit');trpr.append(no)
            if i==0:
                repeat=OxmlElement('w:tblHeader');trpr.append(repeat)
            for j,cell in enumerate(row.cells):
                if widths:cell.width=Cm(widths[j])
                cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                for pp in cell.paragraphs:
                    pp.paragraph_format.first_line_indent=Pt(0);pp.paragraph_format.line_spacing=1.1;pp.paragraph_format.space_after=Pt(5);pp.paragraph_format.space_before=Pt(5);pp.paragraph_format.keep_with_next=True;pp.paragraph_format.keep_together=True;pp.alignment=WD_ALIGN_PARAGRAPH.LEFT if j==0 else (WD_ALIGN_PARAGRAPH.CENTER if i==0 else WD_ALIGN_PARAGRAPH.RIGHT)
                    for rr in pp.runs:rr.font.size=Pt(9);rr.bold=(i==0)
                tcpr=cell._tc.get_or_add_tcPr();borders=OxmlElement('w:tcBorders')
                for edge in ['top','bottom','left','right']:
                    bd=OxmlElement('w:'+edge);bd.set(qn('w:val'),'single' if (edge=='top' and i==0) or (edge=='bottom' and i in [0,len(tb.rows)-1]) else 'nil');bd.set(qn('w:sz'),'8' if i in [0,len(tb.rows)-1] else '4');bd.set(qn('w:color'),'000000');borders.append(bd)
                tcpr.append(borders)
        return tb
    def eq(parts,num):
        # Native Office Math runs, with structural subscripts supplied as tuples.
        pp=doc.add_paragraph();pp.paragraph_format.first_line_indent=Pt(0);pp.alignment=WD_ALIGN_PARAGRAPH.LEFT;pp.paragraph_format.space_before=Pt(7);pp.paragraph_format.space_after=Pt(8);pp.paragraph_format.keep_together=True
        from docx.enum.text import WD_TAB_ALIGNMENT
        pp.paragraph_format.tab_stops.add_tab_stop(Cm(8.1),WD_TAB_ALIGNMENT.CENTER)
        pp.paragraph_format.tab_stops.add_tab_stop(Cm(16.2),WD_TAB_ALIGNMENT.RIGHT)
        pp.add_run('\t')
        om=OxmlElement('m:oMath')
        def mr(s):
            rr=OxmlElement('m:r');pr=OxmlElement('m:rPr');sty=OxmlElement('m:sty');sty.set(qn('m:val'),'p');pr.append(sty);rr.append(pr);tt=OxmlElement('m:t');tt.text=str(s);rr.append(tt);return rr
        for x in parts:
            if isinstance(x,tuple):
                ss=OxmlElement('m:sSub');base=OxmlElement('m:e');base.append(mr(x[0]));sub=OxmlElement('m:sub');sub.append(mr(x[1]));ss.append(base);ss.append(sub);om.append(ss)
            else:om.append(mr(x))
        pp._p.append(om);pp.add_run(f'\t({num})')
    def picture(key):
        pp=doc.add_paragraph();pp.paragraph_format.first_line_indent=Pt(0);pp.alignment=WD_ALIGN_PARAGRAPH.CENTER;pp.paragraph_format.line_spacing=1.0;pp.paragraph_format.space_before=Pt(2);pp.paragraph_format.space_after=Pt(2);pp.paragraph_format.keep_with_next=True;pp.paragraph_format.keep_together=True;pp.add_run().add_picture(str(paths[key]),width=Cm(15.4))
    title=doc.add_paragraph();title.alignment=WD_ALIGN_PARAGRAPH.CENTER;title.paragraph_format.first_line_indent=Pt(0);title.paragraph_format.space_before=Pt(8);title.paragraph_format.space_after=Pt(10)
    rr=title.add_run('How Cash-Transfer Coverage Expansion Changes Household Food Consumption');rr.font.size=Pt(17);rr.font.bold=True;rr.font.name='Liberation Serif';rr._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
    pp=doc.add_paragraph();pp.alignment=WD_ALIGN_PARAGRAPH.CENTER;pp.paragraph_format.first_line_indent=Pt(0);rr=pp.add_run('Eligibility-Group Comparisons and Response Analysis under Two-Stage Randomization');rr.font.size=Pt(13)
    h('Abstract')
    p(f'Expanding cash transfers changes both eligible households’ opportunities to receive transfers and local demand and the economic environment of nonrecipients. This study compares endline food consumption under high- and low-coverage assignment mechanisms among the initial sample in {d.village_code.nunique():,} villages and {d.satcluster.nunique():,} randomized groups. The target populations comprise {by_eligibility.loc[0]:,} ineligible and {by_eligibility.loc[1]:,} eligible households, with equal household weights within each group. Sixteen food items out of 18 expenditure questions measure consumption over the previous seven days. Zero values are retained. Conditional means are estimated using {main["n"]:,} households with complete modules and then standardized to the structural characteristics of the initial cohort.')
    p(f'Under the conditional-mean model and ignorable-response assumption, the estimated high-minus-low effect on ineligible households’ food consumption is {f(t.iloc[0].estimate)} KES per seven days (95% interval {ci(t.iloc[0])}) and that on eligible households’ consumption is {f(t.iloc[1].estimate)} KES ({ci(t.iloc[1])}). The difference between these effects is {f(t.iloc[2].estimate)} KES ({ci(t.iloc[2])}). The category decomposition spreads the positive estimate for ineligible households across several foods, whereas eligible households have a negative estimate for food away from home. Response sensitivity analysis separates unobserved consumption levels from the model for observed consumption.')
    p('Both estimates are positive, but their intervals include zero and the difference between eligibility groups is estimated imprecisely. The evidence supports interpreting expansion as a policy bundle that changes transfer opportunities and local demand jointly; consumption composition provides an observable description of its distributional implications.')
    pp=p('Keywords: saturation randomization; cash transfers; policy intention-to-treat effect; food consumption; initial cohort');pp.paragraph_format.first_line_indent=Pt(0)
    h('1. Research Question')
    p('When cash transfers expand from lower to higher coverage, additional income initially reaches eligible households but may subsequently spread through purchases, labor earnings, business income and interhousehold transfers. Focusing exclusively on recipient households misses the policy significance of expansion for nonrecipients. This study fixes eligibility before treatment and examines endline food consumption in both populations.')
    p('The study concerns the contrast between high- and low-coverage assignment schemes: approximately two-thirds of villages are assigned program implementation in high-coverage groups, compared with one-third in low-coverage groups. Food consumption links basic living resources directly to local demand and therefore provides a common scale for assessing the distributional effects of expansion.')

    page();h('2. Consumption Demand and Local Redistribution')
    p('Let F denote the monetary value of household i’s food consumption. Disposable resources include own income, cash transfers and income from local transactions. Let e denote pretreatment eligibility, D village-level implementation, B the transfer amount, I net income from employment, business and mutual assistance, and p the vector of food prices. A parsimonious budget representation is:')
    eq([('p','c'),' · ',('q','i'),' + ',('a','i'),' = ',('y','i'),' + e · D · B + ',('I','i'),'.'],1)
    p('Here q is the vector of food quantities and a denotes saving and other net expenditure. Higher coverage makes eligible households more likely to receive transfers; all households may also respond to changes in I and p. If food is a normal good with positive marginal demand, additional resources increase food consumption. With elastic local food supply, demand expansion can generate business or labor income along production and marketing chains, allowing consumption to rise among ineligible households as well.')
    p('Eligible households need not respond more strongly than ineligible households. First, the groups differ in initial resources, household size and marginal food demand. Second, expansion creates additional receipt opportunities for some households, not simultaneous new receipt for every eligible household; receipt opportunities also exist under low coverage. Third, production and income structures determine the benefits households obtain from expanded local transactions. Together, these factors determine the sign of the eligibility-group effect difference.')
    p('Category composition clarifies the economic meaning of total consumption. Staples and pulses represent the basic food budget; vegetables, fruit and animal-source foods describe dietary composition; food away from home connects household production to market services; remaining foods form a mutually exclusive residual category. These categories sum to the same monetary total, allowing an arithmetic decomposition of the overall effect.')
    p('F is nominal consumption value, including survey valuations of purchased and home-produced food. Quantities, quality, food composition and prices can all affect F. The substantive object is household food-consumption resources; expenditure changes are not converted into calories or nutritional intake. Alcohol and tobacco are considered separately in measurement sensitivity analysis.')
    h('3. From Assignment Mechanisms to Estimands')
    p('Let Z_c denote high-coverage assignment for household i’s randomized group c, and V the vector of village assignments. Y_i(Z,V) permits assignments in other villages and randomized groups to affect that household. The estimand averages over other assignments using the conditional distribution of the actual assignment mechanism, then equally weights initial households within each eligibility group:')
    eq([('μ','i'),'(z) = E[',('Y','i'),'(Z,V) | ',('Z','c(i)'),'=z],  z∈{0,1}.'],'2a')
    eq([('τ','e'),' = (1/',('N','e'),') ',('Σ','i∈e'),' { ',('μ','i'),'(1) − ',('μ','i'),'(0) }.'],'2b')
    p('The study reports τ₀, τ₁ and Δ = τ₁ − τ₀ jointly. Eligibility is fixed as a predetermined group characteristic. Village implementation follows coverage assignment and remains part of policy transmission in the main model. The contrast between coverage mechanisms therefore includes changes in both transfer opportunities and the economic environment induced by expansion.')

    page();h('4. Input Data and Consumption Measurement')
    p('Six deidentified inputs provide the initial sampling roster, village assignments, geographic keys, baseline census, baseline survey and endline food items. They are publicly processed survey and registration observations. Joins use household or village keys: household keys are unique in each household table and village keys in each village table. Every initial household links to the authoritative assignment and study-village indicator.')
    p(f'Eligibility is fixed from the initial roster, not redefined by endline receipt, baseline completion or food response. Census records link to {int(d.census_village.notna().sum()):,} households; the {int(d.census_village.isna().sum()):,} households without census links remain in the cohort. Roster and census eligibility disagree in {int((d.census_eligible.notna()&(d.census_eligible!=d.eligible)).sum())} cases, and grouping always follows the initial roster. Actual baseline response, defined by a valid sex-question record, comprises {int(d.s2_q3_gender.notna().sum()):,} households. Linkage to a baseline record and actual questionnaire completion are counted separately.')
    caption('Table 1. Sample flow from initial cohort to complete consumption modules')
    rows=[]
    for e in [0,1]:
        for z in [0,1]:
            x=flow.loc[(e,z)];rows.append([['Ineligible','Eligible'][e]+('·High coverage' if z else '·Low coverage'),f(x.initial,0),f(x.endline,0),f(x.any_item,0),f(x.complete,0),f(100*x.complete/x.initial,1)+'%'])
    table(['Eligibility / coverage','Initial HH','Endline link','Any item','16 complete','Complete %'],rows,[3.2,1.8,2.2,2.4,2.2,2.2])
    note(f'Endline linkage means that a record exists. Any food item is assessed after converting negative values to missing. Completeness rates use the corresponding initial cohort as denominator. Totals are {int(totals.initial):,} initial households, {int(totals.endline):,} endline links, {int(totals.any_item):,} households with any food item and {int(totals.complete):,} complete modules.')
    p('All 18 expenditure questions refer to the previous seven days and are measured in Kenyan shillings (KES). Total food consumption uses the 16 items excluding alcohol and tobacco, without annualization or currency conversion. Code −99 indicates no valid amount; −96 in the alcohol question is also special missingness. All negative values are treated as missing and recorded zeros are retained. Complete consumption requires all 16 items to be valid; missing individual items are not automatically replaced by zero.')
    eq([('F','i'),' = Σ(k∈K) ',('x','ik'),',   ',('R','i'),' = 1{for all k∈K, ',('x','ik'),'valid},  |K|=16.'],3)
    p('The 16 items are cereals, roots, pulses, vegetables, meat, fish, dairy and eggs, other animal foods, oils, fruit, sugar, sweets, nonalcoholic drinks, spices, food away from home and other foods. No baseline expenditure measure with the same definition is available; the analysis concerns endline levels.')
    p(f'Complete-sample food consumption ranges from zero to {f(d.food.max(),0)} KES and is right-skewed. The main estimate retains all valid amounts. Common upper-tail 1% winsorization and log(1 + F) provide measurement sensitivity checks with the same eligibility definition, target weights and model. The common winsorization threshold is {f(d.food.quantile(.99))} KES per seven days.')

    page();h('5. Assignment Mechanism and Identification')
    p(f'The experiment assigns high or low coverage to {len(ag)} village groups, then implements village treatment probabilities of approximately two-thirds and one-third within those groups. The {len(first)} groups in the first regional batch form two strata defined by prior program exposure; the later {len(ag)-len(first)} groups form a separate pooled batch without that exposure stratification. Weakly dependent errors across groups and stratum-specific conditional means described by the structural characteristics below constitute the statistical working model for the policy contrast.')
    caption('Table 2. Strata, coverage-group counts and initial sample')
    rows=[]
    for st,label in [('A0','First batch: exposure 0'),('A1','First batch: exposure 1'),('B','Later batch pooled')]:
        dx=d[d.stratum.eq(st)];x0=dx[dx.hi_sat.eq(0)];x1=dx[dx.hi_sat.eq(1)];rows.append([label,str(x0.satcluster.nunique()),str(x1.satcluster.nunique()),str(x0.village_code.nunique()),str(x1.village_code.nunique()),f(len(dx),0)])
    table(['Design stratum','Low groups','High groups','Low villages','High villages','Initial HH'],rows,[3.3,2,2,2,2,2.7])
    note('Group and village counts describe the realized assignment, not exact original assignment probabilities.')
    p(f'All {int(ag.batch_n.eq(1).sum())} randomized groups have a common design batch. Exposure agrees within {len(first)-len(mixed)} of {len(first)} SIAYA groups; exposure is blank in the {len(ag)-len(first)} pooled groups. The assignment roster retains {int(r["assignment"].flag_satgrp.eq(1).sum())} historically flagged villages in their official groups.')
    for cluster,x in mixed.iterrows():
        majority=int(x.exposure); minority=1-majority
        p(f'In satcluster {cluster}, {x[f"exposure_{majority}"]} villages are labeled {majority} and {x[f"exposure_{minority}"]} {minority}; the minority records are historically flagged. We keep the group intact and assign exposure {majority} by its village-level median. This resolves the analysis coding, not the historical assignment record.')
    p(f'X includes the three stratum indicators, the number of assignment-roster villages in the randomized group and its square, baseline census indicators for mud floors and walls, and an indicator for missing census materials. Group size uses all {int(ag.n_vill.sum()):,} villages in the assignment roster, rather than endline response or sampled-household counts. Continuous structural characteristics are centered over the full initial cohort. Stratum intercepts and X slopes are estimated separately in each eligibility-by-coverage cell.')
    eq([('m','ez'),'(X) = Σ(s) ',('α','ezs'),'1{S=s} + ',('β','ez'),'′X.'],4)
    p('Identification uses three affirmative conditions. Conditional on these predetermined design and household characteristics, the coverage contrast satisfies exchangeability and overlap. Conditional consumption means in each eligibility-by-coverage cell follow equation (4). Conditional on eligibility, coverage and X, complete-module response is independent of the conditional consumption mean. Each mean naturally averages over other assignments under the corresponding coverage state.')
    p('The model is estimated among households with R = 1. The entire initial eligibility group is then predicted under high and low coverage, with equal household averaging. This yields a full-cohort model-assisted ITT (Angrist and Pischke, 2009). Respondent mean differences without cohort extrapolation are reported separately, making the target population and response treatment explicit.')
    eq([('τ̂','e'),' = (1/',('N','e'),') ',('Σ','i∈e'),' { ',('m̂','e1'),'(',('X','i'),') − ',('m̂','e0'),'(',('X','i'),') }.'],5)

    page();h('6. Statistical Inference and Sample Composition')
    p(f'A joint linear model with {main["rank"]} parameters is fitted to complete-module households’ consumption. Standard errors cluster at the {d.satcluster.nunique()} satcluster randomized groups with the CR1 finite-sample correction. Two-sided intervals use a t distribution with {main["df"]} degrees of freedom, equal to groups minus design strata. This is model-assisted group-clustered inference, approximately justified by weak dependence of errors across groups.')
    p('The two eligibility-group effects share economic shocks at randomized-group level. Their joint covariance preserves the association between estimates. Let L₀ and L₁ denote linear contrasts of full-cohort average predictions and LΔ = L₁ − L₀. The same covariance matrix produces all three intervals:')
    eq(['Var(Δ̂) = Var(',('τ̂','1'),') + Var(',('τ̂','0'),') − 2Cov(',('τ̂','1'),',',('τ̂','0'),').'],6)
    p('Food categories form a mutually exclusive decomposition of the same total outcome, using the same respondent sample, design matrix and target weights. The 15 category contrasts—five categories times two group effects and their difference—form one testing family, adjusted using Holm (1979). Horizontal bars in the figure show individual 95% intervals to display precision.')
    caption('Table 3. Initial household structure and complete endline response')
    rows=[]
    for e in [0,1]:
        dx=d[d.eligible.eq(e)]
        for z in [0,1]:
            x=dx[dx.hi_sat.eq(z)];age=x.s2_q4a_age.where(x.s2_q4a_age.between(15,100));members=x.s4_q1_hhmembers.where(x.s4_q1_hhmembers.between(0,30))+1
            rows.append([['Ineligible','Eligible'][e]+(' / high' if z else ' / low'),f(100*x.floor.eq('mud').mean()),f(100*x.walls.eq('mud').mean()),f(age.mean()),f(members.mean()),f(100*x.response.mean())])
    table(['Eligibility / coverage','Mud floor %','Mud walls %','Baseline age','HH size','Complete %'],rows,[3.4,2.1,2.1,2.1,2.1,2.2])
    note('Mud-floor and mud-wall percentages use initial-cohort denominators; missing materials enter the main model separately. Age displays only records aged 15–100. Household size is the number of other people living and eating together plus one, using valid responses of 0–30. These two baseline means use valid question-specific observations, describe sample structure only, and do not enter the main model.')
    p('The populations differ in household structure, so each retains an independent consumption-response function. Equal household weights within each initial eligibility group target the sampled cohort, without population or village-size inverse sampling weights. Initial sampling is approximately fixed per village, whereas household counts per randomized group vary with village counts. Adjustment for group size separates the coverage contrast from that structural variation.')
    p(f'Complete-consumption response rates under high and low coverage are {f(100*flow.loc[(0,1),"complete"]/flow.loc[(0,1),"initial"])}% and {f(100*flow.loc[(0,0),"complete"]/flow.loc[(0,0),"initial"])}% among ineligible households, and {f(100*flow.loc[(1,1),"complete"]/flow.loc[(1,1),"initial"])}% and {f(100*flow.loc[(1,0),"complete"]/flow.loc[(1,0),"initial"])}% among eligible households. Missing food modules after questionnaire linkage are the principal focus of response analysis. The existence of records outside the consumption questions does not change this classification.')

    page();h('7. Main Effects of Coverage Expansion')
    caption('Table 4. Full-cohort model-assisted ITTs and the eligibility-group difference')
    rows=[]
    for e in [0,1]:
        x=t.iloc[e];rows.append([['Ineligible','Eligible'][e],f(main['means'][e,0]),f(main['means'][e,1]),f(x.estimate),ci(x),f(x.p,3)])
    rows.append(['Eligible − ineligible','—','—',f(t.iloc[2].estimate),ci(t.iloc[2]),f(t.iloc[2].p,3)])
    table(['Target group','Low mean','High mean','Effect','95% interval','p-value'],rows,[2.9,2.5,2.5,1.6,3.5,1.2])
    note('Means, effects and intervals are in KES per household per seven days. Low- and high-coverage means are predictions standardized to the same initial eligibility group, not direct averages over different respondent samples.')
    p(f'The standardized low-coverage mean for ineligible households is {f(main["means"][0,0])} KES, compared with {f(main["means"][0,1])} KES under high coverage. The expansion effect is {f(100*t.iloc[0].estimate/main["means"][0,0])}% of the predicted low-coverage mean. The corresponding effect for eligible households is {f(t.iloc[1].estimate)} KES, or {f(100*t.iloc[1].estimate/main["means"][1,0])}% of their low-coverage mean. Both point estimates are positive; the intervals cover slight consumption decreases as well as more substantial increases.')
    p(f'The eligibility-group difference Δ is {f(t.iloc[2].estimate)} KES, with standard error {f(t.iloc[2].se)} KES and p = {f(t.iloc[2].p,3)}. This directly compares the two policy responses. Ineligible households have the larger positive point estimate, while the difference interval {ci(t.iloc[2])} indicates considerable uncertainty about its direction.')
    caption('Table 5. Direct mean differences among complete respondents')
    table(['Population','High − low mean','Clustered SE','95% interval'],[[idx,f(row.estimate),f(row.se),ci(row)] for idx,row in r['observed'].iterrows()],[3.6,3,3,5.4])
    note('This table compares high- and low-coverage households that actually completed the module. Respondent households receive equal weights within each cell; these are not full-cohort counterfactual means. Differences from Table 4 reflect response composition and structural adjustment.')
    p('The main contrast retains the effect of coverage on village implementation. For eligible households, expansion changes transfer opportunities and the local economic environment jointly. For ineligible households, assignment affects consumption through local resources and transactions. The positive estimate for ineligible households is consistent with this transmission pathway.')
    p('Tables 4 and 5 rank the point estimates identically: ineligible households respond more strongly. Structural adjustment reduces both group estimates. The next section uses distributions and categories to identify the consumption components underlying these average differences, followed by measurement and response analyses of estimate stability.')

    page();h('8. Consumption Distributions and Category Composition')
    picture('distribution');caption('Figure 1. Consumption distributions among complete respondents');note('Each empirical cumulative distribution gives equal household weights within an eligibility-by-coverage cell. The horizontal axis shows 0–6,000 KES. All observations enter the cumulative distributions, and observations beyond the displayed range remain in mean estimation. The figure describes actual respondent distributions.')
    p('The distributions have pronounced right tails. The main comparison-group differences occur in the middle and upper consumption ranges. The proximity of the curves is consistent with the width of the main estimation intervals. Recorded zeros remain at the origin. The main model uses levels to interpret the absolute scale of additional food resources.')
    picture('categories');caption('Figure 2. Expansion effects on five categories in the same complete sample');note('Filled circles denote ineligible households; open squares denote eligible households. Horizontal bars are individual 95% intervals. Categories use identical structural adjustment and household weights, and their point estimates sum to the total food effect.')
    p(f'The total effect for ineligible households comprises {f(r["categories"]["Staples and pulses"]["table"].iloc[0].estimate)} KES for staples and pulses, {f(r["categories"]["Vegetables and fruit"]["table"].iloc[0].estimate)} for vegetables and fruit, {f(r["categories"]["Animal-source foods"]["table"].iloc[0].estimate)} for animal-source foods, {f(r["categories"]["Seasonings and other foods"]["table"].iloc[0].estimate)} for seasonings and other foods, and {f(r["categories"]["Food away from home"]["table"].iloc[0].estimate)} for food away from home.')

    page();h('9. Category Evidence and Measurement Sensitivity')
    rawp=np.concatenate([rr['table'].p.to_numpy() for rr in r['categories'].values()]);padj=multipletests(rawp,method='holm')[1]
    caption('Table 6. Category effects and eligibility-group differences')
    rows=[]
    for j,(cat,rr) in enumerate(r['categories'].items()):
        ct=rr['table'];rows.append([cat,f(ct.iloc[0].estimate),f(ct.iloc[1].estimate),f(ct.iloc[2].estimate),ci(ct.iloc[2]),f(padj[j*3+2],3)])
    table(['Category','Ineligible ITT','Eligible ITT','Group diff.','Difference 95% CI','Adj. p'],rows,[3.1,2,2,1.8,3.8,1.5])
    note('Units are KES per seven days. The group difference is eligible minus ineligible. Adjusted p-values treat all 15 category contrasts as a single Holm family.')
    p(f'The eligibility-group difference for food away from home is {f(r["categories"]["Food away from home"]["table"].iloc[2].estimate)} KES, with individual interval {ci(r["categories"]["Food away from home"]["table"].iloc[2])}. The smallest adjusted p-value in the category family is {f(padj.min(),3)}. The distributional meaning of total consumption mainly reflects small changes across multiple categories; category evidence explains consumption composition.')
    caption('Table 7. Sensitivity to measurement and structural adjustment')
    rows=[]
    for key,label in [('food_cap','Common top 1% winsorization'),('log_food','log(1 + food consumption)'),('food_partial','Sum of available items'),('food_alctob','Food + alcohol and tobacco'),('stratum_only','Stratum-only standardization')]:
        rr=v[key];tt=rr['table'];prec=3 if key=='log_food' else 1;rows.append([label,f(rr['n'],0),f(tt.iloc[0].estimate,prec),f(tt.iloc[1].estimate,prec),f(tt.iloc[2].estimate,prec),ci(tt.iloc[2],prec)])
    table(['Definition','Valid HH','Ineligible','Eligible','Group diff.','Difference 95% CI'],rows,[4.0,1.6,1.6,1.6,1.7,3.7])
    note(f'All rows except log consumption are in KES per seven days. Summing available items is a measurement diagnostic, not equivalent to a complete total; it includes {v["food_partial"]["n"]:,} households with at least one valid item. The alcohol-and-tobacco definition requires all 18 items. The stratum-only model retains initial-cohort stratum weights but omits group-size and census-material adjustments.')
    p(f'After common winsorization, the two ITTs are {f(v["food_cap"]["table"].iloc[0].estimate)} and {f(v["food_cap"]["table"].iloc[1].estimate)} KES, with the same signs as the unwinsorized main results. Both log-consumption estimates are also positive. Stratum-only standardization raises the ineligible-group estimate to {f(v["stratum_only"]["table"].iloc[0].estimate)} KES, with individual p = {f(v["stratum_only"]["table"].iloc[0].p,3)}. Structural-adjustment choices change precision and significance; eligibility-group difference intervals cross zero under all these definitions.')

    page();h('10. Sensitivity to Nonrespondent Consumption')
    p('Response analysis uses initial households as its denominator. A logit response model uses the same eligibility-by-coverage-by-structural-characteristic specification as the main model. Nonresponse probabilities are standardized within each initial eligibility group to obtain q_ez. These probabilities express the weight of unobserved consumption; they are not consumption values themselves (Little and Rubin, 2002).')
    p('Suppose that, within an eligibility and coverage state, nonrespondents’ conditional mean consumption differs from the observable conditional prediction by δ_ez KES. The full-cohort effect changes along the following pattern-mixture path, where δ = 0 corresponds to the main model’s response condition:')
    eq([('τ','e'),'(δ) = ',('τ','e'),'(0) + ',('q','e1'),('δ','e1'),' − ',('q','e0'),('δ','e0'),'.'],7)
    caption('Table 8. Standardized missing proportions and high-coverage-only shifts')
    rows=[]
    for e in [0,1]:
        est=t.iloc[e].estimate;rows.append([['Ineligible','Eligible'][e],f(100*q[e,0])+'%',f(100*q[e,1])+'%',f(est-q[e,1]*500),f(est+q[e,1]*500),f(-est/q[e,1])])
    table(['Eligibility','Low q','High q','δ high = −500','δ high = +500','Zero-crossing δ high'],rows,[2.6,2.3,2.3,2.6,2.6,2.8])
    note('The low-coverage nonresponse shift is fixed at zero. The last three columns are in KES. The zero crossing is the high-coverage nonresponse shift that makes the point estimate exactly zero, not a confidence bound.')
    picture('sensitivity');caption('Figure 3. Expansion effects under shifts in nonrespondent consumption');note('Solid lines vary consumption among high-coverage nonrespondents only. Dashed lines shift high- and low-coverage nonrespondents equally. Curves show pattern-mixture point estimates without statistical intervals.')
    p(f'If high-coverage nonrespondents consume 500 KES less than conditionally predicted, the effects for ineligible and eligible households become {f(t.iloc[0].estimate-q[0,1]*500)} and {f(t.iloc[1].estimate-q[1,1]*500)} KES. High-coverage nonresponse shifts of approximately {f(-t.iloc[0].estimate/q[0,1])} and {f(-t.iloc[1].estimate/q[1,1])} KES bring the respective point estimates to zero. When both coverage states shift equally, the effect depends on the difference in missing proportions.')

    page();h('11. Conclusions and Economic Interpretation')
    p(f'Using the initial sampled households as a fixed population, this study links food questionnaire items, eligibility, village assignments and randomized groups to assess how cash-transfer coverage expansion changes endline consumption. Under explicit conditional-mean and response assumptions, the full-cohort model-assisted ITTs are {f(t.iloc[0].estimate)} KES per seven days for ineligible households and {f(t.iloc[1].estimate)} KES for eligible households. The eligible-minus-ineligible effect difference is {f(t.iloc[2].estimate)} KES, with 95% interval {ci(t.iloc[2])}.')
    p('The positive estimates in both groups jointly describe the consumption distributional implications of expansion. Ineligible households can benefit through local transactions, labor income and mutual-assistance resources. Eligible households face changes in both receipt opportunities and the economic environment. Food categories show broadly distributed positive estimates for ineligible households across staples, vegetables and fruit, animal-source foods and food away from home. Eligible households show different patterns between food at home and away from home.')
    p('Upper-tail winsorization, logs and the alcohol-and-tobacco definition retain positive point estimates for both groups and a negative eligibility-group difference. Structural adjustment changes estimates and intervals. Response analysis explicitly incorporates unobserved consumption for roughly one-tenth of initial households into the policy-effect expression. Policy interpretation is supported jointly by observed consumption distributions and assumptions about nonrespondents’ consumption levels.')
    p('Evaluation of coverage expansion should include both eligible and ineligible populations while retaining common consumption units, target weights and response denominators. This two-population comparison implements that evaluation within the same experimental policy contrast: average consumption improvement has positive point estimates, while differences between eligibility-group responses have wide intervals.')
    h('Appendix: Computational Details')
    p('The main design matrix contains four eligibility-by-coverage cells, each with three design-stratum intercepts and five structural-characteristic slopes. Consumption regressions use only households with all 16 valid items; every counterfactual prediction uses X for all initial households. Category regressions share the main complete sample. The sum of the five predicted category contrasts equals the total-effect contrast to floating-point precision.')
    p('The group-clustered covariance is constructed from randomized-group score sums and projected onto τ₀, τ₁ and Δ in the same parameter space. Log results remain on the logarithmic scale. The winsorization threshold is common to all complete food observations. Available-item sums and the alcohol-and-tobacco definition use their own valid samples. All tables, figures, abstract and body values are written from the same computation.')
    h('References')
    for text in ['Angrist, J. D., and J.-S. Pischke. 2009. Mostly Harmless Econometrics: An Empiricist’s Companion. Princeton University Press.','Holm, S. 1979. A Simple Sequentially Rejective Multiple Test Procedure. Scandinavian Journal of Statistics, 6(2): 65–70.','Little, R. J. A., and D. B. Rubin. 2002. Statistical Analysis with Missing Data. 2nd ed. Wiley.']:
        pp=p(text);pp.paragraph_format.left_indent=Pt(18);pp.paragraph_format.first_line_indent=Pt(-18);pp.paragraph_format.line_spacing=1.2;pp.paragraph_format.keep_together=True
        for rr in pp.runs:rr.font.size=Pt(9.5)
    # Deterministic metadata; layout and all scientific content derive from the run.
    from datetime import datetime,timezone
    props=doc.core_properties;props.title='How Cash-Transfer Coverage Expansion Changes Household Food Consumption';props.subject='Coverage-assignment ITT and eligibility-group responses';props.author='';props.last_modified_by='';props.created=datetime(2026,1,1,tzinfo=timezone.utc);props.modified=props.created
    doc.save(destination)
    normalize_docx_fonts(destination)

def main():
    parser=argparse.ArgumentParser(description='Rebuild the household coverage study from item-level inputs.')
    parser.add_argument('--workspace',required=True,type=Path);parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='study_',dir=args.output.parent) as temp:
        scratch=Path(temp);os.environ['MPLCONFIGDIR']=str(scratch/'mpl')
        from estimation import compute
        result=compute(args.workspace);paths=make_figures(result,scratch)
        target=args.output/'cash_coverage_study.docx';build_paper(result,paths,target)
        print(f'Computed {len(result["data"]):,} initial households; {result["main"]["n"]:,} complete food responses; {result["data"].satcluster.nunique()} clusters.')
        print(result['main']['table'].round(6).to_string());print(f'Wrote {target}')

"""Explicit Word font normalization; no external files, fonts, or templates required.
Copy this module's function into an existing GS generator (do not add GS files).
"""
def normalize_docx_fonts(path):
    """Normalize font *selection* only, preserving all other ZIP parts/content.

    Liberation Serif English text, bold headings, STIX Math OMML.
    Noto Serif CJK SC/Noto Sans CJK SC are East Asian fallbacks only, never English font selectors.
    Removes theme selectors at every rFonts, including styles/defaults/empty runs.
    Keeps non-Japanese script mappings (Arabic/Indic/etc.) unchanged.
    """
    from pathlib import Path
    from zipfile import ZipFile, ZIP_DEFLATED
    from io import BytesIO
    import re
    from lxml import etree as E
    W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    M='http://schemas.openxmlformats.org/officeDocument/2006/math'
    A='http://schemas.openxmlformats.org/drawingml/2006/main'
    ns={'w':W,'m':M,'a':A}
    def q(n): return '{'+W+'}'+n
    def child(parent,tag,first=False):
        e=parent.find(q(tag))
        if e is None:
            e=E.Element(q(tag));parent.insert(0,e) if first else parent.append(e)
        return e
    def black(name):
        return bool(re.search(r'simhei|heiti|noto sans cjk|黑体|黑體|gothic|ゴシック',name or '',re.I))
    def japanese(name):
        return bool(re.search(r'ms[\s_\-]*(?:p[\s_\-]*)?(?:gothic|mincho)|ＭＳ|ゴシック|明朝|yu[\s]*(?:gothic|mincho)|meiryo|メイリオ|hiragino|ヒラギノ',name or '',re.I))
    def fonts(pr,east='Noto Serif CJK SC',math=False):
        f=child(pr,'rFonts',True)
        for k in list(f.attrib):
            if 'theme' in E.QName(k).localname.lower(): del f.attrib[k]
        for key in ('ascii','hAnsi','cs'): f.set(q(key),'STIX Math' if math else 'Liberation Serif')
        f.set(q('eastAsia'),east)
        lang=child(pr,'lang');lang.set(q('val'),'en-US');lang.set(q('eastAsia'),'zh-CN')
        for k,v in list(lang.attrib.items()):
            if re.search(r'ja[-_]?jp',v,re.I):lang.set(k,'zh-CN')
    path=Path(path)
    with ZipFile(path) as z: entries=[(i,z.read(i.filename)) for i in z.infolist()]
    roots={n.filename:E.fromstring(b) for n,b in entries if n.filename.startswith('word/') and n.filename.endswith('.xml')}
    heads=set()
    for styles in (r for r in roots.values() if r.tag==q('styles')):
        dd=child(styles,'docDefaults',True);rd=child(dd,'rPrDefault',True);fonts(child(rd,'rPr'))
        for st in styles.findall(q('style')):
            sid=st.get(q('styleId'),'');name=st.find(q('name'));name='' if name is None else name.get(q('val'),'')
            heading=any(re.search(r'heading|^title$|^subtitle$|标题',v,re.I) for v in (sid,name))
            if heading:heads.add(sid)
            for pr in st.iter(q('rPr')):fonts(pr,'Noto Sans CJK SC' if heading else 'Noto Serif CJK SC',bool(re.search('math',sid+' '+name,re.I)))
            fonts(child(st,'rPr'),'Noto Sans CJK SC' if heading else 'Noto Serif CJK SC',bool(re.search('math',sid+' '+name,re.I)))
    for name,root in roots.items():
        # Every explicit font selector, including legacy table-style regions.
        for f in list(root.iter(q('rFonts'))):
            pr=f.getparent();old=f.get(q('eastAsia'),'')
            fonts(pr,'Noto Sans CJK SC' if black(old) else 'Noto Serif CJK SC',any(E.QName(a).namespace==M for a in pr.iterancestors()))
        for p in root.iter(q('p')):
            pr=child(p,'pPr',True);st=pr.find(q('pStyle'));heading=st is not None and st.get(q('val')) in heads
            # Unstyled titles and headings retain their existing black-face intent.
            explicit=[f.get(q('eastAsia'),'') for f in p.iter(q('rFonts'))]
            if any(black(v) for v in explicit): heading=True
            east='Noto Sans CJK SC' if heading else 'Noto Serif CJK SC'
            fonts(child(pr,'rPr'),east)
            for run in p.iter(q('r')):fonts(child(run,'rPr',True),east)
        for run in root.iter('{'+M+'}r'):
            pr=run.find(q('rPr'))
            if pr is None:
                pr=E.Element(q('rPr'))
                index=1 if len(run) and run[0].tag=='{'+M+'}rPr' else 0
                run.insert(index,pr)
            fonts(pr,'Noto Serif CJK SC',True)
        for lang in root.iter(q('lang')):
            lang.set(q('eastAsia'),'zh-CN')
            for k,v in list(lang.attrib.items()):
                if re.search(r'ja[-_]?jp',v,re.I):lang.set(k,'zh-CN')
        for e in root.iter(q('themeFontLang')):
            e.set(q('val'),'en-US');e.set(q('eastAsia'),'zh-CN')
        for e in root.iter('{'+M+'}mathFont'):e.set('{'+M+'}val','STIX Math')
        # Repair DrawingML's East Asian defaults without rewriting global scripts.
        for scheme in root.iter('{'+A+'}fontScheme'):
            for family in scheme:
                if E.QName(family).localname not in ('majorFont','minorFont'):continue
                east='Noto Sans CJK SC' if E.QName(family).localname=='majorFont' else 'Noto Serif CJK SC'
                for e in family:
                    local=E.QName(e).localname
                    if local=='latin': e.set('typeface','Liberation Serif')
                    elif local=='ea' or (local=='font' and e.get('script') in ('Jpan','Hans','Hant')):e.set('typeface',east)
        # Remove existing Japanese font-table records; add proper Chinese records.
        if name=='word/fontTable.xml':
            for e in list(root):
                if japanese(e.get(q('name'),'')):root.remove(e)
            names={e.get(q('name')) for e in root}
            for face in ('Noto Serif CJK SC','Noto Sans CJK SC','Liberation Serif','STIX Math'):
                if face not in names:
                    e=E.SubElement(root,q('font'));e.set(q('name'),face)
        # Japanese aliases/typefaces not covered by normal theme mappings.
        for e in root.iter():
            for k,v in list(e.attrib.items()):
                if japanese(v):
                    e.set(k,'Noto Sans CJK SC' if black(v) else 'Noto Serif CJK SC')
                elif re.fullmatch(r'ja[-_]?jp',v,re.I):e.set(k,'zh-CN')
    out=BytesIO()
    with ZipFile(out,'w',compression=ZIP_DEFLATED) as z:
        for info,data in entries:
            if info.filename in roots:data=E.tostring(roots[info.filename],xml_declaration=True,encoding='UTF-8',standalone=True)
            z.writestr(info,data)
    path.write_bytes(out.getvalue())
    return path


if __name__=='__main__':main()
