"""English academic manuscript with native equations, tables, and embedded figures."""
from io import BytesIO
import os
from pathlib import Path
import re
import numpy as np
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from scipy.stats import norm
from study import ARMS, LABELS, C


def number(x, scale=100, decimals=2):
    return f'{x*scale:.{decimals}f}'.replace('-','−')


def ci(o,i,scale=100):
    return f"{number(o['est'][i],scale)} [{number(o['lo'][i],scale)}, {number(o['hi'][i],scale)}]"


def interval(a,b,scale=100):
    return f"[{number(a,scale)}, {number(b,scale)}]"


def pval(p):
    return '<0.001' if p<.001 else f'{p:.3f}'


def set_font(run,size=10.5,bold=False,east='Songti SC'):
    run.font.name='Liberation Serif'; run.font.size=Pt(size); run.bold=bold
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),east)
    run.font.color.rgb=RGBColor(0,0,0)


def para(doc,text='',style=None):
    p=doc.add_paragraph(style=style)
    r=p.add_run(text);set_font(r)
    p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after=Pt(4)
    p.paragraph_format.line_spacing=1.33
    p.paragraph_format.widow_control=True
    p.paragraph_format.first_line_indent=Cm(.74)
    return p


def heading(doc,text):
    p=doc.add_paragraph(); p.paragraph_format.space_before=Pt(10);p.paragraph_format.space_after=Pt(6)
    p.paragraph_format.keep_with_next=True
    set_font(p.add_run(text),12,True,'Heiti SC')
    return p


def eq(doc,text,num):
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before=Pt(5);p.paragraph_format.space_after=Pt(8)
    p.paragraph_format.keep_together=True
    p.paragraph_format.keep_with_next=(num==7)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(8),WD_TAB_ALIGNMENT.CENTER)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(16),WD_TAB_ALIGNMENT.RIGHT)
    p.add_run('\t')
    def raw_run(text):
        r=OxmlElement('m:r');wp=OxmlElement('w:rPr');fonts=OxmlElement('w:rFonts')
        fonts.set(qn('w:ascii'),'STIX Math');fonts.set(qn('w:hAnsi'),'STIX Math');wp.append(fonts)
        r.append(wp);t=OxmlElement('m:t');t.set(qn('xml:space'),'preserve');t.text=text;r.append(t);return r
    def run(text):
        translation=str.maketrans('₀₁₂₃₄₅₆₇₈₉ₐₜₛᵢᵦ','0123456789atsiB')
        pattern=r'([A-Za-zΑ-Ωα-ω][̂̄]?)([₀₁₂₃₄₅₆₇₈₉ₐₜₛᵢᵦ]+(?:,[₀₁₂₃₄₅₆₇₈₉ₐₜₛᵢᵦ]+)?)'
        result=[];last=0
        for match in re.finditer(pattern,text):
            if match.start()>last:result.append(raw_run(text[last:match.start()]))
            sub=OxmlElement('m:sSub');base=OxmlElement('m:e');index=OxmlElement('m:sub')
            base.append(raw_run(match[1]));index.append(raw_run(match[2].translate(translation)));sub.extend([base,index]);result.append(sub)
            last=match.end()
        if last<len(text):result.append(raw_run(text[last:]))
        return result
    def fraction(top,bottom):
        f=OxmlElement('m:f');nu=OxmlElement('m:num');de=OxmlElement('m:den')
        nu.extend(run(top));de.extend(run(bottom));f.extend([nu,de]);return f
    m=OxmlElement('m:oMath')
    if num==1:
        m.extend(run('q = f(e, k),    '));m.append(fraction('∂²f','∂e ∂k'));m.extend(run(' > 0'))
    elif num==6:
        m.extend(run('μ̂ₐₜ = '));m.append(fraction('Σᵢ 1(Aᵢ=a) Rᵢₜ Yᵢₜ','nₐₜ'))
    elif num==10:
        m.extend(run('Lₐₜ = '));m.append(fraction('Σᵢ 1(Aᵢ=a) RᵢₜYᵢₜ','Nₐ'))
        m.extend(run(' ;    Uₐₜ = Lₐₜ + '));m.append(fraction('mₐₜ','Nₐ'))
    elif num==12:
        m.extend(run('uᵢ,ₐₜ = '));m.append(fraction('1(Aᵢ=a) Rᵢₜ (Yᵢₜ−μ̂ₐₜ)','√[nₐₜ(nₐₜ−1)]'))
    else:
        m.extend(run(text))
    p._p.append(m)
    set_font(p.add_run(f'\t({num})'),10)


def note(doc,text):
    p=doc.add_paragraph();p.paragraph_format.space_after=Pt(7);p.paragraph_format.line_spacing=1.2
    p.paragraph_format.keep_together=True
    if not text.startswith(('Keywords:', 'analysis/', 'Note:')):text='Note: '+text
    set_font(p.add_run(text),9.5)
    return p


def caption(doc,title,text):
    # Keep the figure, title and explanatory note on the same page.
    p=doc.paragraphs[-1];p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next=True
    p.paragraph_format.space_after=Pt(3)
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next=True;p.paragraph_format.space_after=Pt(3)
    set_font(p.add_run(title),10.5)
    note(doc,text)


def reference(doc,text):
    p=doc.add_paragraph();p.paragraph_format.left_indent=Cm(.7)
    p.paragraph_format.first_line_indent=Cm(-.7)
    p.paragraph_format.line_spacing=1.2;p.paragraph_format.space_after=Pt(4)
    p.paragraph_format.keep_together=True
    set_font(p.add_run(text),9.5)


def table(doc,title,headers,rows,widths=None):
    p=doc.add_paragraph();p.paragraph_format.keep_with_next=True;p.paragraph_format.space_before=Pt(5)
    p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run(title),10.5,True)
    t=doc.add_table(rows=1,cols=len(headers));t.autofit=False
    if widths:
        widths=[w*16/sum(widths) for w in widths]
        for cell,w in zip(t.rows[0].cells,widths):cell.width=Cm(w)
        for col,w in zip(t.columns,widths):col.width=Cm(w)
    pr=t._tbl.tblPr
    bord=OxmlElement('w:tblBorders')
    for edge in ['top','left','bottom','right','insideH','insideV']:
        e=OxmlElement('w:'+edge);e.set(qn('w:val'),'nil');bord.append(e)
    pr.append(bord)
    for i,h in enumerate(headers):t.rows[0].cells[i].text=str(h)
    for row in rows:
        cells=t.add_row().cells
        for i,v in enumerate(row):cells[i].text=str(v)
    for j,row in enumerate(t.rows):
        trpr=row._tr.get_or_add_trPr();cant=OxmlElement('w:cantSplit');trpr.append(cant)
        for k,cell in enumerate(row.cells):
            for p in cell.paragraphs:
                p.paragraph_format.space_after=Pt(2);p.paragraph_format.space_before=Pt(2)
                p.paragraph_format.line_spacing=1.08
                # Preserve the modifier block labels in the compact interaction table.
                p.paragraph_format.keep_with_next=(j==0 or j==len(t.rows)-1 or title.startswith(('Table 8 ', 'Table 9 ')))
                p.alignment=WD_ALIGN_PARAGRAPH.LEFT if k==0 else WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs:set_font(r,9,j==0)
            tcpr=cell._tc.get_or_add_tcPr();b=OxmlElement('w:tcBorders')
            for edge in (['top','bottom'] if j==0 else ['bottom'] if j==len(t.rows)-1 else []):
                e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'9' if edge=='top' or j==len(t.rows)-1 else '5');e.set(qn('w:color'),'000000');b.append(e)
            tcpr.append(b)
    repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
    return t


def figure(r,kind):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.font_manager import FontProperties
    # Use installed families; no font files or document templates are external inputs.
    fp=FontProperties(family='Liberation Serif')
    plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False,
                         'axes.unicode_minus':False,'text.color':'black','axes.labelcolor':'black'})
    if kind=='dynamics':
        f,axs=plt.subplots(1,2,figsize=(6.35,2.75),sharex=True,sharey=True)
        o=r['outcomes']['standing']['effects']
        for year,ax in enumerate(axs):
            idx=np.arange(6)+6*year
            ax.errorbar(o['est'][idx]*100,np.arange(6)[::-1],xerr=1.95996398454*o['se'][idx]*100,
                        fmt='o',color='black',capsize=2,markersize=4,lw=.9)
            ax.axvline(0,color='.5',ls='--',lw=.7);ax.set_title(f'Year {year+1}',fontproperties=fp)
            ax.set_yticks(np.arange(6)[::-1],LABELS,fontproperties=fp)
            ax.set_xlabel('Good-standing effect (percentage points)',fontproperties=fp);ax.grid(axis='x',color='.9',lw=.4)
        f.tight_layout(pad=1.0,w_pad=1.0)
    else:
        f,ax=plt.subplots(figsize=(6.2,1.95))
        h=r['heterogeneity'];sg=h['subgroups']; yy=np.array([3,2,1,0])
        est=np.array([s['est'][2] for s in sg])*100;se=np.array([s['se'][2] for s in sg])*100
        ax.errorbar(est,yy,xerr=1.95996398454*se,fmt='s',color='black',lw=1,capsize=3,markersize=4)
        ax.set_yticks(yy,['Year 1: men','Year 1: women','Year 2: men','Year 2: women'],fontproperties=fp)
        ax.axvline(0,color='.5',lw=.7,ls='--');ax.set_xlabel('Adjusted combined−control effect (percentage points)',fontproperties=fp)
        ax.grid(axis='x',color='.9',lw=.4);ax.set_ylim(-.6,3.6);f.tight_layout()
    buf=BytesIO();f.savefig(buf,format='png',dpi=320,facecolor='white');plt.close(f);buf.seek(0);return buf


def newpage(doc,title):
    return heading(doc,title)


def write_manuscript(df,r,path):
    d=Document();sec=d.sections[0];sec.page_height=Cm(29.7);sec.page_width=Cm(21)
    sec.top_margin=Cm(2.5);sec.bottom_margin=Cm(2.5);sec.left_margin=Cm(2.5);sec.right_margin=Cm(2.5)
    sec.header_distance=Cm(.9);sec.footer_distance=Cm(.9)
    normal=d.styles['Normal'];normal.font.name='Liberation Serif';normal.font.size=Pt(11)
    normal._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'Songti SC')
    for section in d.sections:
        for header in (section.header,section.first_page_header,section.even_page_header):
            for child in list(header._element):header._element.remove(child)
            header._element.append(OxmlElement('w:p'))
    foot=sec.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.CENTER
    fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');foot._p.append(fld)
    d.core_properties.title='Learning Support and Performance Awards: Complementarity, Persistence, and Heterogeneous Responses'
    d.core_properties.author='';d.core_properties.last_modified_by=''
    from datetime import datetime,timezone
    d.core_properties.created=datetime(2026,1,1,tzinfo=timezone.utc);d.core_properties.modified=datetime(2026,1,1,tzinfo=timezone.utc)
    o=r['outcomes']['standing'];e=o['effects'];bd=r['bounds'];he=r['heterogeneity'];de=o['delta']
    p=d.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run('Learning Support and Performance Awards\nComplementarity, Persistence, and Heterogeneous Responses'),18,True,'Heiti SC')
    p.paragraph_format.space_after=Pt(16)
    heading(d,'Abstract')
    para(d,f"Academic difficulties among first-year university students may involve both study skills and effort incentives. Using public student-level observations from a four-arm randomized program, this study examines the offer effects of first-year learning support, performance awards, and their combination. The analysis retains all {r['n']:,} initially randomized students. Good academic standing over two years is the primary outcome. Program–control contrasts, gains from combining programs, and additive complementarity are estimated jointly, while within-student covariance across years informs tests of persistence.")
    para(d,f"The combined program–control difference in good standing is {ci(e,2)} percentage points in year 1 and {ci(e,8)} in year 2; additive complementarity is {number(e['est'][5])} and {number(e['est'][11])} percentage points, respectively. None of the 12 primary contrasts reaches the 5% level after Holm adjustment; the joint Wald test of the six program–year ITTs yields p={pval(o['omnibus']['p'])}. The change in the combined effect across years is {ci(de,2)} percentage points. Overall credit and GPA estimates are also close to zero. Direct interactions with gender and pre-entry achievement suggest some directional differences, with a minimum adjusted p-value of {pval(min(he['ph']))} across the common family of 16 interactions.")
    para(d,'Separating genuinely missing values from withdrawal-related zeros, full-cohort missing-outcome bounds for good standing and sampling uncertainty support the same assessment: average academic improvements from these offers are weak, and estimates of combined-program gains and complementarity are imprecise. Educational support should be evaluated through direct combined-program contrasts and tests of changes over time.')
    note(d,'Keywords: multi-arm randomized trial; learning support; performance awards; intention-to-treat effect; repeated outcomes; bounded missing outcomes')
    heading(d,'1. Research Questions')
    para(d,'Universities can expand learning resources or increase rewards for meeting performance targets. The effect of either input depends on the constraints students face: without effective study methods, awards may not translate into academic progress; without motivation to invest effort, available services may go unused. A combined program is therefore attractive for policy, but its value depends on the marginal returns to additional support and additional awards.')
    para(d,'This study addresses three linked questions: do the two offers generate improvements beyond the sum of their separate effects; how do differences induced by first-year offers evolve in year 2; and can pretreatment characteristics explain systematic response differences? Good academic standing combines course load with satisfactory academic status, credits measure actual progress, and GPA adds information on achievement quality.')

    newpage(d,'2. Constraints, Counterfactuals, and Estimands')
    para(d,'Suppose students produce academic progress q=f(e,k) jointly through effort e and study skills k. Support increases available study skills or lowers the cost of obtaining help; performance awards increase the marginal payoff to meeting an achievement threshold. If skills increase the marginal product of effort, so that the cross-partial derivative of f is positive, awards can more readily translate into effective effort and the combined program may exhibit complementarity. If either program alone already removes the same bottleneck, the additional return to combining them may instead fall below the sum of their separate effects.')
    eq(d,'q = f(e, k),    ∂²f / (∂e ∂k) > 0',1)
    para(d,'Let S indicate an offer of support, I an offer of awards, and t∈{1,2} the outcome year. Yᵢₜ(s,i) is the potential outcome for the same student under the specified offer, and μₛᵢ,ₜ is its mean in the initially randomized cohort. The four offer arms are (0,0), (1,0), (0,1), and (1,1). Year-2 treatment continues to refer to the offer made in year 1.')
    eq(d,'τₛ,ₜ = μ₁₀,ₜ − μ₀₀,ₜ ;    τᵢ,ₜ = μ₀₁,ₜ − μ₀₀,ₜ',2)
    eq(d,'τᵦ,ₜ = μ₁₁,ₜ − μ₀₀,ₜ',3)
    para(d,'The combined-versus-support gain Gₛ measures adding awards to support, while the combined-versus-awards gain Gᵢ measures adding support to awards. Additive complementarity κ places both increments within the four counterfactual means.')
    eq(d,'Gₛ,ₜ = μ₁₁,ₜ − μ₁₀,ₜ ;    Gᵢ,ₜ = μ₁₁,ₜ − μ₀₁,ₜ',4)
    eq(d,'κₜ = μ₁₁,ₜ − μ₁₀,ₜ − μ₀₁,ₜ + μ₀₀,ₜ',5)
    para(d,'κ>0 indicates additive complementarity at the offer level; κ=0 corresponds to additivity. The primary family contains three ITTs, two combined-program gains, and one complementarity contrast per year, or 12 contrasts over both years. Δθ=θ₂−θ₁ directly measures the change in a given contrast. Persistence is assessed through both the year-2 effect level and the change across years: a change near zero together with effects near zero describes a consistently weak trajectory.')
    para(d,'Heterogeneity is examined along two pretreatment dimensions. Pre-entry achievement captures academic preparation and can distinguish compensatory support from incentives to reach an award threshold; gender is used to examine joint variation in responses and service contact. Both are estimated directly through treatment interactions, rather than by comparing the significance of separate subgroup tests.')

    newpage(d,'3. Experiment, Measurement, and the Full Cohort')
    para(d,'The study population is an entering university cohort; students in the highest pre-entry achievement quartile were outside the experiment. Support offered upper-year peer mentoring and study groups, awards used performance thresholds set by pre-entry achievement, the combined arm offered both, and controls received ordinarily available services. Additional support and awards were offered only in year 1. Identification rests on random assignment, stable treatment meanings, and the absence of cross-student interference that would affect the comparisons.')
    rows=[]
    for a in range(4):
        s=df[r['arm']==a]
        rows.append([ARMS[a],len(s),f'{100*s.woman.mean():.1f}',f'{s.entry_score.mean():.2f}',f'{s.entry_age.mean():.2f}',f'{100*s.english_first_language.mean():.1f}',int(s.no_show.sum())])
    table(d,'Table 1  Randomized Cohort and Pretreatment Characteristics',['Program','N','Women %','Entry score','Age','English first language %','No-show'],rows,[2.2,1.3,1.8,2.4,1.7,2.8,2.0])
    note(d,'Entry score is high-school achievement on a 100-point scale; age is in years. No-show includes students not registered at entry or taking very few courses by early November; it is a post-assignment status.')
    para(d,'The observations are a public-use student-level wide table, with both years recorded in each released row; the code links repeated measures by released row position. All released records and the multiplicity of duplicate rows are retained, without identity deduplication. Initial no-shows remain in each randomized-arm denominator.')
    rows=[]
    for out,label in [('standing','Good standing'),('credits','Credits'),('gpa','GPA')]:
        z=r['outcomes'][out]
        for year in range(2):
            rows.append([f'{label}: year {year+1}',int(z['obs'][year].sum()),r['n']-int(z['obs'][year].sum()),int(z['zeros'][year].sum())])
    table(d,'Table 2  Outcome Observability and Genuine Zeros',['Outcome','Observed','Truly missing','Observed zeros'],rows,[5.5,3.3,3.3,3.3])
    para(d,'Good standing means attempting at least four full-year course credits and not being on academic probation; year-2 withdrawals are coded zero. One full-year course is worth 1 credit and a single-semester course 0.5 credits; year-2 withdrawal credits are also zero. GPA ranges from 0 to 4, and zero is valid. Empty values remain genuinely missing and are handled separately for each outcome.')

    newpage(d,'4. Estimation and Joint Inference')
    para(d,'The primary estimates compare observed outcome means by arm and year. Interpreting these as full-cohort ITTs requires that the observed mean within each offer arm equal that arm’s potential-outcome mean; the same response condition applies to credits and GPA. For good standing, the binary outcome range also provides direct full-cohort bounds allowing arbitrary missing outcomes. The response conditions support interpretation of the point estimates, while bounded analysis incorporates genuine missingness through intervals.')
    eq(d,'μ̂ₐₜ = Σᵢ 1(Aᵢ=a)RᵢₜYᵢₜ / nₐₜ',6)
    para(d,'R is the observation indicator and n the observed count in that arm and year. Means and variances are calculated separately by arm, so the smaller combined arm contributes its own sampling uncertainty. The six contrasts are written jointly as θₜ=Cμₜ, with C ordered as in Table 4. This retains correlations from the shared control and the linear dependence of combined-program gains and complementarity.')
    eq(d,'C = [ (−1,1,0,0); (−1,0,1,0); (−1,0,0,1);',7)
    eq(d,'          (0,−1,0,1); (0,0,−1,1); (1,−1,−1,1) ]',8)
    para(d,'An arm-mean influence contribution is constructed for each student; the two years are placed side by side before taking outer products. This uses all available observations in each year and incorporates covariance across years for the same released row into inference on changes. Standard errors apply within-arm finite-sample corrections; the variance of Δ includes minus twice the covariance between years.')
    eq(d,'Var(Δθ̂) = Var(θ̂₂) + Var(θ̂₁) − 2 Cov(θ̂₁, θ̂₂)',9)
    para(d,'Each effect table reports two-sided 95% marginal intervals. The 12 primary good-standing contrasts form one family for Holm (1979) adjustment, while the six across-year changes form a separate family. The 12 auxiliary contrasts for credits and for GPA are adjusted within their respective outcome families. The code also uses a Bonferroni critical value for simultaneous good-standing intervals, and simultaneous one-sided coverage of all missing-bound endpoints.')
    para(d,'Precision analysis uses fully interacted regression adjustment (Lin, 2013): outcomes are regressed separately within each arm on the female indicator, standardized entry score, English first language, and age, all centered on the full cohort. Intercepts at that center are compared using HC2 influence contributions. Heterogeneity comes from between-arm slope differences in the same model: three ITT interactions and one complementarity interaction for each of gender and entry score over two years, a common family of 16 with Holm adjustment. The entry-score standard deviation is '+f"{r['gsd']:.3f}"+' points. Achievement bands are background information only and are not treated as assignment strata.')
    para(d,'Signup and service use describe reach only. Every causal treatment variable is the randomized offer. Outcome regressions do not control for signup, service use, no-show status, or post-treatment achievement.')

    newpage(d,'5. Offer Effects, Combined-Program Gains, and Complementarity')
    means=o['means']
    same_counts=np.array_equal(o['obs'][0],o['obs'][1])
    observed_header='Observed / randomized, each year' if same_counts else 'Observed Y1; Y2 / randomized'
    rows=[]
    for a in range(4):
        counts=str(o['obs'][0,a]) if same_counts else f"{o['obs'][0,a]}; {o['obs'][1,a]}"
        rows.append([ARMS[a],number(means[0,a]),number(means[1,a]),f"{counts} / {r['counts'][a]}"])
    table(d,'Table 3  Mean Good Standing by Arm',['Program','Year 1 %','Year 2 %',observed_header],rows,[3.8,3.1,3.1,6.0])
    rows=[[LABELS[i],ci(e,i),pval(e['ph'][i]),ci(e,i+6),pval(e['ph'][i+6])] for i in range(6)]
    table(d,'Table 4  Primary Good-Standing Contrasts (Percentage Points)',['Contrast','Year 1: estimate [95% CI]','pᴴ','Year 2: estimate [95% CI]','pᴴ'],rows,[3.6,4.9,1.3,4.9,1.3])
    note(d,'pᴴ denotes Holm-adjusted p-values for the 12 primary contrasts over both years; intervals are marginal. Means and effects use observed denominators in each year; Table 5 gives full-cohort missing-outcome bounds.')
    para(d,f"In year 1, support increases good standing by {number(e['est'][0])} percentage points relative to control, awards by {number(e['est'][1])}, and the combined program by {number(e['est'][2])}. The combined-versus-support point estimate is {number(e['est'][3])} percentage points and the combined-versus-awards estimate is {number(e['est'][4])}. Thus, year-1 sample means do not rank the combined program above the individual programs.")
    para(d,f"In year 2, the awards and combined point estimates are {number(e['est'][7])} and {number(e['est'][8])} percentage points, respectively, and support is {number(e['est'][6])}. The combined-versus-support gain becomes {number(e['est'][9])} percentage points, while the combined-versus-awards gain remains {number(e['est'][10])}.")
    para(d,f"Complementarity is {ci(e,5)} percentage points in year 1 and {ci(e,11)} in year 2. Its standard errors are {number(e['se'][5])} and {number(e['se'][11])} percentage points, larger than those of the individual ITTs because complementarity combines mean uncertainty from all four arms. The adjusted p-values range from {pval(min(e['ph']))} to {pval(max(e['ph']))}; the joint test of six program–year ITTs yields χ²({o['omnibus']['df']})={o['omnibus']['stat']:.2f}, p={pval(o['omnibus']['p'])}. This evidence indicates weak overall offer effects and wide complementarity intervals.")

    newpage(d,'6. Full-Cohort Good-Standing Bounds with Genuine Missingness')
    missing=r['counts']-o['obs']
    missing_arms=[' / '.join(map(str,row)) for row in missing]
    para(d,f'Good standing has {missing[0].sum():,} and {missing[1].sum():,} genuinely missing observations in years 1 and 2, with arm counts of {missing_arms[0]} and {missing_arms[1]}, respectively. Let Nₐ be the randomized-arm size and mₐₜ the genuinely missing count. Setting missing outcomes to 0 and 1 gives lower and upper endpoints for the full-cohort arm mean. Recorded withdrawal zeros remain zero at both endpoints.')
    eq(d,'Lₐₜ = Σᵢ∈ₐ RᵢₜYᵢₜ / Nₐ ;    Uₐₜ = Lₐₜ + mₐₜ / Nₐ',10)
    para(d,'Following nonparametric bounds for bounded outcomes (Manski, 1990), the lower bound for any contrast weights c multiplies positive weights by lower endpoints and negative weights by upper endpoints; reversing these choices gives the upper bound. This applies to ITTs, combined-program gains, and additive complementarity alike.')
    eq(d,'Lθ = Σ c⁺ₐ Lₐ + Σ c⁻ₐ Uₐ ;    Uθ = Σ c⁺ₐ Uₐ + Σ c⁻ₐ Lₐ',11)
    rows=[]
    for i in range(6):
        rows.append([LABELS[i],interval(bd['lo'][i],bd['hi'][i]),interval(bd['outerlo'][i],bd['outerhi'][i]),interval(bd['lo'][i+6],bd['hi'][i+6]),interval(bd['outerlo'][i+6],bd['outerhi'][i+6])])
    table(d,'Table 5  Full-Cohort Bounds and 95% Simultaneous Outer Intervals (Percentage Points)',['Contrast','Year 1 bounds','Simultaneous outer CI','Year 2 bounds','Simultaneous outer CI'],rows,[3.6,3.1,3.1,3.1,3.1])
    note(d,'Bounds are sharp-bound estimates for the sample distribution. Simultaneous outer intervals add a one-sided Bonferroni extension for endpoint sampling error, jointly covering 24 endpoints for 12 contrasts under a normal approximation. Bounds and confidence intervals address distinct layers of uncertainty.')
    para(d,f"In the sample distribution, the year-1 complementarity bounds are {interval(bd['lo'][5],bd['hi'][5])} percentage points: every completion of genuinely missing values still gives negative sample complementarity. Year-2 bounds are {interval(bd['lo'][11],bd['hi'][11])}, crossing zero. After allowing for sampling error, both years’ outer intervals include zero, leaving a wide interval for the population direction of complementarity.")
    para(d,f"Combined-versus-control bounds are {interval(bd['lo'][2],bd['hi'][2])} and {interval(bd['lo'][8],bd['hi'][8])} percentage points in the two years. In year 1 the combined arm has {missing[0,3]:,} missing out of {r['counts'][3]:,}, yielding an arm-mean endpoint width of {number(missing[0,3]/r['counts'][3])} percentage points; the control has {missing[0,0]:,} missing out of {r['counts'][0]:,}, a width of {number(missing[0,0]/r['counts'][0])}. Using the original arm sizes aligns the impact of missingness with randomized program scale.")
    para(d,'The bounds retain the full-cohort population and genuine observed zeros, placing response-conditional point estimates and evidence under arbitrary missing-value completions within one counterfactual framework.')

    newpage(d,'7. Across-Year Trajectories of First-Year Offers')
    rows=[[LABELS[i],number(de['est'][i]),number(de['se'][i]),interval(de['lo'][i],de['hi'][i]),pval(de['ph'][i])] for i in range(6)]
    table(d,'Table 6  Year 2−Year 1 Changes in Good-Standing Effects (Percentage Points)',['Contrast','Change','SE','95% CI','pᴴ'],rows,[3.4,2.5,2.5,5.0,2.6])
    note(d,'Standard errors use differences in the same student’s influence contributions over two years; the six change tests share a Holm adjustment.')
    para(d,f"The support effect falls by {number(-de['est'][0])} percentage points, with marginal p={pval(de['p'][0])} and adjusted p={pval(de['ph'][0])}. The combined effect changes by {ci(de,2)} percentage points and complementarity by {ci(de,5)}. Mean control good standing rises from {number(means[0,0])}% in year 1 to {number(means[1,0])}% in year 2, a time change experienced across arms; Table 6 instead compares changes in treatment differences.")
    d.add_picture(figure(r,'dynamics'),width=Cm(16))
    caption(d,'Figure 1  Six Good-Standing Contrasts over Two Years','Points are mean contrasts and horizontal lines are 95% marginal intervals; effects are in percentage points.')
    db=r['delta_bounds']
    para(d,f"Full-cohort missing-outcome bounds for the combined ITT change are {interval(db['lo'][2],db['hi'][2])} percentage points, with a 95% simultaneous outer interval of {interval(db['outerlo'][2],db['outerhi'][2])}. The trajectory is therefore characterized by small average levels in both years and a wide interval for change.")

    newpage(d,'8. Credit Progress and Observable Achievement')
    credit=r['outcomes']['credits'];gpa=r['outcomes']['gpa']
    cr=credit['effects'];gp=gpa['effects']
    credit_n=credit['obs'].sum(axis=1);gpa_n=gpa['obs'].sum(axis=1)
    rows=[]
    for year in [0,1]:
        for i in range(6):
            j=6*year+i
            rows.append([f'Year {year+1}: {LABELS[i]}',ci(cr,j,1),pval(cr['ph'][j]),ci(gp,j,1),pval(gp['ph'][j])])
    table(d,'Table 7  Program Contrasts for Auxiliary Outcomes',['Year and contrast','Credits: estimate [95% CI]','pᴴ','GPA: estimate [95% CI]','pᴴ'],rows,[4.0,4.7,1.3,4.7,1.3])
    note(d,f'The 12 contrasts over both years are adjusted separately for each outcome. Credits are full-year course credits; GPA ranges from 0 to 4. Year-1 and year-2 observed credit counts are {credit_n[0]:,} and {credit_n[1]:,}; GPA counts are {gpa_n[0]:,} and {gpa_n[1]:,}. Full-cohort interpretation of both auxiliary outcomes uses the response conditions in Section 4.')
    para(d,f"Control mean credits are {r['outcomes']['credits']['means'][0,0]:.3f} in year 1 and {r['outcomes']['credits']['means'][1,0]:.3f} in year 2. Combined-versus-control credit differences are {ci(cr,2,1)} and {ci(cr,8,1)}, respectively. All program credit intervals cover zero, consistent with weak average responses in the primary good-standing outcome. The {credit['zeros'][1].sum():,} observed zeros in year 2 remain in the credit mean, incorporating withdrawals as well as course progress.")
    para(d,f"Combined-program GPA differences are {ci(gp,2,1)} points in year 1 and {ci(gp,8,1)} in year 2; additive complementarity is {number(gp['est'][5],1)} and {number(gp['est'][11],1)} points. Year-2 GPA coverage declines, so interpretation concerns observable achievement and the response conditions in Section 4. Table 10 also reports assignment effects on GPA observability.")

    newpage(d,'9. Pretreatment Characteristics and Heterogeneous Responses')
    rows=[]
    for mod,label in [(0,'Women − men'),(1,'Entry score +1 SD')]:
        for i in range(4):
            a=mod*8+i;b=a+4
            rows.append([label if i==0 else '',['Support ITT','Awards ITT','Combined ITT','Complementarity'][i],ci(he,a),pval(he['ph'][a]),ci(he,b),pval(he['ph'][b])])
    table(d,'Table 8  Good-Standing Treatment Interactions (Percentage Points)',['Modifier','Interaction','Year 1: estimate [95% CI]','pᴴ','Year 2: estimate [95% CI]','pᴴ'],rows,[2.4,3.2,3.9,1.3,3.9,1.3])
    note(d,'The 16 direct interactions form one Holm family. Gender terms are women’s effects minus men’s; score terms are effect changes per one full-cohort standard deviation of entry score. Other characteristics are centered and adjusted in separate arm regressions.')
    para(d,f"Year-1 women−men effect differences for support, awards, and the combined program are {number(he['est'][0])}, {number(he['est'][1])}, and {number(he['est'][2])} percentage points. The year-2 combined-program interaction is {ci(he,6)} percentage points. Gender complementarity interactions change from {number(he['est'][3])} in year 1 to {number(he['est'][7])} percentage points in year 2; all direct intervals cover zero.")
    para(d,f"For a {r['gsd']:.2f}-point increase in entry score, the combined ITT changes by {ci(he,10)} percentage points in year 1 and {ci(he,14)} in year 2. The negative year-1 slope is consistent with the hypothesis that less-prepared students benefit more; the year-2 slope is near zero. The minimum of the 16 adjusted p-values is {pval(min(he['ph']))}, and overall precision is insufficient to establish a stable ranking of group responses.")
    d.add_picture(figure(r,'subgroup'),width=Cm(15.8))
    caption(d,'Figure 2  Standardized Combined-Program Effects by Gender','Other covariates are held at full-cohort means; horizontal lines are 95% marginal intervals, in percentage points. Table 8 directly tests women−men effect differences.')

    newpage(d,'10. Precision Adjustment, GPA Response, and Program Reach')
    ad=o['adjusted'];rows=[]
    for i in range(6):rows.append([LABELS[i],ci(ad,i),ci(ad,i+6)])
    table(d,'Table 9  Covariate-Adjusted Good-Standing Contrasts (Percentage Points)',['Contrast','Year 1: estimate [95% CI]','Year 2: estimate [95% CI]'],rows,[3.6,6.2,6.2])
    note(d,'Separate linear regressions by arm standardize outcomes to full-cohort covariate means, with HC2 standard errors. Adjustment examines precision and response patterns; Table 4 supplies the primary multiple-testing conclusions.')
    para(d,f"Adjusted combined ITTs are {number(ad['est'][2])} percentage points in year 1 and {number(ad['est'][8])} in year 2; complementarity is {number(ad['est'][5])} and {number(ad['est'][11])}, respectively. Pretreatment adjustment changes some point estimates, but both years’ complementarity and program intervals continue to cover zero.")
    response=r['gpa_response'];rows=[]
    for a in range(4):
        z=r['outcomes']['gpa']['obs'][:,a]
        rows.append([ARMS[a],f'{z[0]}/{r["counts"][a]} ({100*z[0]/r["counts"][a]:.1f}%)',f'{z[1]}/{r["counts"][a]} ({100*z[1]/r["counts"][a]:.1f}%)'])
    table(d,'Table 10  GPA Observed Counts and Rates',['Program','Year 1','Year 2'],rows,[3.6,6.2,6.2])
    para(d,f"The joint test of six assignment ITTs on GPA observability yields χ²({response['joint']['df']})={response['joint']['stat']:.2f}, p={pval(response['joint']['p'])}. Relative to control, year-2 observability changes by {number(response['est'][3])}, {number(response['est'][4])}, and {number(response['est'][5])} percentage points for support, awards, and the combined arm. These measured response differences are presented alongside GPA outcomes; the primary conclusions remain centered on good standing and credits.")
    arm=r['arm'];take=[float(df.loc[arm==a,'programme_signup'].mean()) for a in range(4)]
    use=[float(df.loc[arm==a,'support_used'].mean()) for a in range(4)]
    para(d,f"Relative to initial offer-arm sizes, signup rates are {number(take[1])}%, {number(take[2])}%, and {number(take[3])}% for support, awards, and the combined program. Support-use rates are {number(use[1])}% in the support arm and {number(use[3])}% in the combined arm. Greater service reach in the combined arm is compatible with awards altering help-seeking incentives; treatment in Tables 4 and 8 remains the program offer throughout.")

    newpage(d,'11. Interpretation and Conclusions')
    para(d,'The complementary-constraints hypothesis has clear testable implications: the combined program should outperform both individual programs and exhibit a positive additive interaction. In the year-1 sample, combined-program good standing is below both individual arms; in year 2 it lies between support and awards. Complementarity shifts from negative to near zero. Credits and GPA likewise show no uniform combined-program advantage. Common directions across outcomes make small average combined gains the central finding of this study.')
    para(d,f"For resource allocation, the most direct quantities are combined-program gains over each individual program. In year 1, the combined-versus-support 95% interval is {interval(e['lo'][3],e['hi'][3])} percentage points and the combined-versus-awards interval is {interval(e['lo'][4],e['hi'][4])}; year-2 intervals are {interval(e['lo'][9],e['hi'][9])} and {interval(e['lo'][10],e['hi'][10])}. These ranges can inform the scale of future studies and indicate substantial uncertainty in the observed average ordering.")
    para(d,'The value of studying successive years is to separate outcome levels from temporal changes. Year 2 is a follow-up outcome of the year-1 offer: the combined ITT is close to zero in both years, as is its change. The support point estimate moves from positive to negative, awards remain slightly positive, and the combined program’s position relative to individual programs changes. With inference accounting for within-student covariance, all changes across years retain wide intervals after familywise adjustment.')
    para(d,'Higher service use in the combined arm indicates that the two offers can jointly alter actual contact patterns. Yet academic complementarity point estimates remain weak, suggesting that attracting students to services and helping them meet academic progress standards are distinct links in the policy chain. Reach descriptions help interpret pathways; core causal conclusions come from contrasts between randomized offers and outcomes.')
    para(d,'Pretreatment gender and entry score provide limited clues about response patterns. The year-1 support interaction is more favorable toward low-entry-score students, while the year-2 combined gender difference is larger in direction. All interaction intervals and multiple-testing adjustments indicate substantial uncertainty. Including these dimensions in one model and reporting direct slope differences keeps group comparisons on the same inferential footing as overall offer effects.')
    para(d,'The study retains the full randomized cohort, distinguishes genuine zeros from missingness, and organizes four-arm means, combined-program gains, complementarity, and changes across years into mutually constraining evidence. Learning support and performance awards have weak average offer effects in this cohort; current estimates yield wide intervals for additive complementarity, sustained improvement, and stable group response rankings. Educational intervention evaluation can thus assess whether programs work, what combining them adds, and how effects evolve within a common counterfactual framework.')

    newpage(d,'Appendix. Computational Definitions and Implementation')
    heading(d,'A. Within-Student Joint Covariance')
    para(d,'For the observed mean in arm a and year t, a single-row influence contribution is defined below; missing outcomes and other arms contribute zero to that column. Stack all mean columns in U. The single-year variance equals the within-arm sample variance divided by the observed count.')
    eq(d,'uᵢ,ₐₜ = 1(Aᵢ=a)Rᵢₜ(Yᵢₜ−μ̂ₐₜ) / √[nₐₜ(nₐₜ−1)]',12)
    eq(d,'V̂μ = U′U ;    V̂θ = C V̂μ C′',13)
    para(d,'A block-diagonal contrast matrix over both years yields the joint covariance for all 12 contrasts. Row-by-row subtraction of annual influence contributions yields changes, and their outer products automatically retain within-student correlation. The six contrasts are linearly dependent, so the joint Wald test uses only the three independent ITTs over two years, or six dimensions. Table 4 intervals and Table 6 changes come from the same mean influences.')
    heading(d,'B. Precision and Interaction Model')
    eq(d,'Yᵢₜ = αₐₜ + (Xᵢ−X̄)′βₐₜ + εᵢₜ ,    Aᵢ=a',14)
    para(d,'X includes the female indicator, standardized entry score, English first language, and age; all arms share the same full-cohort center. Standardized means are arm intercepts α. Interactions are linear contrasts of corresponding arm slopes β. Influence contributions are (X′X)⁻¹xᵢε̂ᵢ/√(1−hᵢ), joined across years by released row. The gender figure sets the female indicator to 0 or 1 and all other centered characteristics to zero; score interactions are per one full-cohort standard deviation.')
    heading(d,'C. Multiple Comparisons and Missing-Outcome Endpoints')
    para(d,'Holm’s procedure orders m raw p-values from smallest to largest, takes the cumulative maximum of (m−j+1)p₍ⱼ₎, and truncates at 1. The primary family has m=12, across-year changes m=6, and interactions m=16. Missing-outcome endpoints set unobserved binary outcomes to 0 or 1 and recompute means and influences using total randomized-arm sizes. Outer intervals extend the lower and upper endpoints of 12 contrasts using Φ⁻¹(1−0.05/24). Across-year missing-outcome bounds subtract year-1 upper bounds from year-2 lower bounds, and pair the opposite endpoints for upper bounds.')
    heading(d,'D. Executable Research Materials')
    note(d,'analysis/study.py reads student_records.csv and computes every mean, contrast, joint covariance, bound, and interaction; analysis/manuscript.py lays out values from the same computation and embeds both figures. analysis/requirements.txt fixes the scientific and document dependencies. The complete entry point accepts --workspace and --output; the manuscript does not depend on stored result tables.')
    heading(d,'References')
    reference(d,'Holm, S. (1979). A simple sequentially rejective multiple test procedure. Scandinavian Journal of Statistics, 6(2), 65–70.')
    reference(d,'Lin, W. (2013). Agnostic notes on regression adjustments to experimental data: Reexamining Freedman’s critique. Annals of Applied Statistics, 7(1), 295–318.')
    reference(d,'Manski, C. F. (1990). Nonparametric bounds on treatment effects. American Economic Review, 80(2), 319–323.')
    # Word's default East Asian page grid otherwise overrides the stated spacing.
    # Let each paragraph use its proportional line height, including math and figures.
    for p in d.element.body.iter(qn('w:p')):
        pr=p.find(qn('w:pPr'))
        if pr is None:
            pr=OxmlElement('w:pPr');p.insert(0,pr)
        snap=OxmlElement('w:snapToGrid');snap.set(qn('w:val'),'0');pr.append(snap)
    d.save(path)
    normalize_docx_fonts(path)


"""Explicit Word font normalization; no external fonts or templates required.
Embedded in the existing manuscript generator for a self-contained entry point.
"""
def normalize_docx_fonts(path):
    """Normalize font *selection* only, preserving all other ZIP parts/content.

    Liberation Serif body/headings, Noto Serif CJK SC/Noto Sans CJK SC fallback, STIX Math OMML.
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

