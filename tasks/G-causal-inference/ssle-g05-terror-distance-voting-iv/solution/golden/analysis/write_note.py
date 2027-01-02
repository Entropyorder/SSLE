"""Compose a monochrome scientific note with editable Office Math equations."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from docx import Document
from docx.shared import Cm,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from estimate import confidence_set,GAMMA_BOUNDS,CONTROLS,BOOTSTRAPS,SEED


def configure_fonts():
    plt.rcParams['font.family']=['Liberation Serif','DejaVu Serif']
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                         'axes.unicode_minus':False,'figure.dpi':150,'savefig.dpi':320,'axes.titlesize':10,
                         'axes.labelsize':9,'xtick.labelsize':8.5,'ytick.labelsize':8.5})


def figures(r,s,data,work):
    configure_fonts(); paths={}
    fig,ax=plt.subplots(1,2,figsize=(7.0,3.2),layout='constrained')
    ax[0].scatter(s['zr'],s['dr'],s=12,facecolors='none',edgecolors='black',linewidths=.55)
    z=np.array([min(s['zr']),max(s['zr'])]); ax[0].plot(z,s['pi']*z,'k',lw=1)
    ax[0].set(xlabel='Residual historical distance (10 km)',ylabel='Residual recent distance (10 km)',title='(a) First stage')
    ax[1].scatter(s['zr'],s['yr'],s=12,facecolors='none',edgecolors='black',linewidths=.55)
    ax[1].plot(z,s['rho']*z,'k',lw=1)
    ax[1].set(xlabel='Residual historical distance (10 km)',ylabel='Residual Remain vote (pp)',title='(b) Reduced form')
    for a in ax: a.axhline(0,color='.7',lw=.5);a.axvline(0,color='.7',lw=.5)
    paths['moments']=work/'moments.png';fig.savefig(paths['moments']);plt.close(fig)
    fig,ax=plt.subplots(1,2,figsize=(7.0,3.5),layout='constrained')
    gs=np.linspace(-.4,.4,401)
    vals=(s['rho']-gs)/s['pi']
    bounds=[confidence_set(s,float(g),float(g)) for g in gs]
    # Values are drawn only when bounded; the set formatter handles other topologies.
    lows=np.array([x[0][0] if len(x)==1 else np.nan for x in bounds])
    highs=np.array([x[0][1] if len(x)==1 else np.nan for x in bounds])
    ax[0].fill_between(gs,lows,highs,color='.87',label='95% AR-t confidence set')
    ax[0].plot(gs,vals,'k',label='Conditional point estimate')
    ax[0].axvline(r['point_flip_gamma'],color='k',ls=':',lw=1)
    ax[0].set(xlabel='Direct path γ (pp / historical 10 km)',ylabel='β (pp / recent 10 km)',title='(a) Fixed direct path')
    hs=np.linspace(0,.4,301)
    bounds=[confidence_set(s,-float(h),float(h)) for h in hs]
    ax[1].fill_between(hs,[x[0][0] for x in bounds],[x[0][1] for x in bounds],color='.87',label='95% union confidence set')
    ax[1].plot(hs,(s['rho']-hs)/s['pi'],'k',lw=1,label='Plug-in effect-set bounds')
    ax[1].plot(hs,(s['rho']+hs)/s['pi'],'k',lw=1)
    ax[1].axvline(r['zero_first_gamma'],color='k',ls='--',lw=1)
    ax[1].axvline(abs(r['point_flip_gamma']),color='k',ls=':',lw=1)
    ax[1].set(xlabel='Symmetric path bound h (pp / historical 10 km)',ylabel='β (pp / recent 10 km)',title='(b) γ ∈ [−h, h]')
    for a in ax: a.axhline(0,color='k',lw=.7);a.legend(fontsize=7.6,loc='lower left',frameon=False)
    paths['sensitivity']=work/'sensitivity.png';fig.savefig(paths['sensitivity']);plt.close(fig)
    loo=r['leave_one_out']; ids=np.array([x['cluster'] for x in loo])
    fig,ax=plt.subplots(1,2,figsize=(7.,3.5),layout='constrained')
    for row in loo:
        x=row['cluster']; ints=row['ar_set']
        for l,h in ints:
            if np.isfinite(l+h): ax[0].plot([x,x],[l,h],color='.6',lw=.8)
    ax[0].scatter(ids,[x['beta'] for x in loo],c='k',s=9)
    ax[0].axhline(r['beta'],color='k',ls='--',lw=1);ax[0].axhline(0,color='k',lw=.7)
    ax[0].set(xlabel='Omitted attack-cluster ID',ylabel='β (pp / 10 km)',title='(a) Leave-one-cluster-out estimates and AR-t sets')
    ax[1].scatter(ids,[x['F'] for x in loo],c='k',s=10)
    ax[1].axhline(r['F'],color='k',ls='--',lw=1)
    ax[1].set(xlabel='Omitted attack-cluster ID',ylabel='Cluster-robust first-stage F',title='(b) Relevance strength')
    paths['influence']=work/'influence.png';fig.savefig(paths['influence']);plt.close(fig)
    return paths


def f(x,digits=3):
    if np.isneginf(x): return '−∞'
    if np.isposinf(x): return '+∞'
    return f'{x:.{digits}f}'.replace('-','−')


def interval(xs):
    if not xs: return '∅'
    return ' ∪ '.join('['+f(a)+', '+f(b)+']' for a,b in xs)


def math_run(text):
    r=OxmlElement('m:r');p=OxmlElement('m:rPr');sty=OxmlElement('m:sty');sty.set(qn('m:val'),'p');p.append(sty);r.append(p)
    wp=OxmlElement('w:rPr');fonts=OxmlElement('w:rFonts')
    for name in ['ascii','hAnsi','cs']: fonts.set(qn('w:'+name),'STIX Math')
    wp.append(fonts);r.append(wp)
    t=OxmlElement('m:t');t.text=text;r.append(t);return r



def mr(text):
    # Represent combining hats as editable accents, rather than detached glyphs.
    if '\u0302' not in text:
        return math_run(text)
    box=OxmlElement('m:box');content=OxmlElement('m:e');box.append(content)
    chunk=''
    for i,char in enumerate(text):
        if char=='\u0302':
            continue
        if i+1<len(text) and text[i+1]=='\u0302':
            if chunk: content.append(math_run(chunk));chunk=''
            acc=OxmlElement('m:acc');pr=OxmlElement('m:accPr');mark=OxmlElement('m:chr')
            mark.set(qn('m:val'),'\u0302');pr.append(mark);acc.append(pr)
            base=OxmlElement('m:e');base.append(math_run(char));acc.append(base);content.append(acc)
        else:
            chunk+=char
    if chunk: content.append(math_run(chunk))
    return box


def frac(a,b):
    x=OxmlElement('m:f');n=OxmlElement('m:num');de=OxmlElement('m:den');n.append(mr(a));de.append(mr(b));x.append(n);x.append(de);return x


def sub(base,label):
    x=OxmlElement('m:sSub');e=OxmlElement('m:e');e.append(mr(base))
    v=OxmlElement('m:sub');v.append(mr(label));x.append(e);x.append(v);return x


def sup(base,label):
    x=OxmlElement('m:sSup');e=OxmlElement('m:e');e.append(mr(base))
    v=OxmlElement('m:sup');v.append(mr(label));x.append(e);x.append(v);return x


def subsup(base,lower,upper):
    x=OxmlElement('m:sSubSup');e=OxmlElement('m:e');e.append(mr(base))
    l=OxmlElement('m:sub');l.append(mr(lower));u=OxmlElement('m:sup');u.append(mr(upper))
    x.append(e);x.append(l);x.append(u);return x


def equation(doc,parts,num):
    p=doc.add_paragraph();p.paragraph_format.space_after=Pt(8)
    p.paragraph_format.first_line_indent=Cm(0)
    p.paragraph_format.keep_together=True
    p.paragraph_format.keep_with_next=(num==1)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(7.95),WD_ALIGN_PARAGRAPH.CENTER)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(15.9),WD_ALIGN_PARAGRAPH.RIGHT)
    p.add_run('\t')
    m=OxmlElement('m:oMath')
    for part in parts: m.append(mr(part) if isinstance(part,str) else part)
    p._p.append(m);p.add_run('\t('+str(num)+')')


def para(doc,text,bold=False,size=None):
    p=doc.add_paragraph();run=p.add_run(text);run.bold=bold
    if size:run.font.size=Pt(size)
    return p


def heading(doc,text):
    doc.add_heading(text,level=2 if text=='7.1 Computational implementation' else 1)


def note(doc,text):
    p=para(doc,'Note: '+text,size=9.5)
    p.paragraph_format.first_line_indent=Cm(0)
    p.paragraph_format.space_after=Pt(6)


def table(doc,headers,rows,widths=None,title=''):
    cap=para(doc,title,bold=True,size=10.5)
    cap.alignment=WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.first_line_indent=Cm(0)
    cap.paragraph_format.keep_with_next=True
    tab=doc.add_table(rows=1,cols=len(headers));tab.autofit=False
    if widths:
        for col,w in zip(tab.columns,widths):col.width=Cm(w)
    for c,txt in zip(tab.rows[0].cells,headers): c.text=txt
    for row in rows:
        cells=tab.add_row().cells
        for c,txt in zip(cells,row):c.text=str(txt)
    for ri,row in enumerate(tab.rows):
        trpr=row._tr.get_or_add_trPr();cant=OxmlElement('w:cantSplit');trpr.append(cant)
        if ri==0:
            repeat=OxmlElement('w:tblHeader');trpr.append(repeat)
        for ci,c in enumerate(row.cells):
            if widths:c.width=Cm(widths[ci])
            tcpr=c._tc.get_or_add_tcPr();borders=OxmlElement('w:tcBorders')
            for side in ['top','left','bottom','right']:
                e=OxmlElement('w:'+side)
                visible=(ri==0 and side in ['top','bottom']) or (ri==len(tab.rows)-1 and side=='bottom')
                e.set(qn('w:val'),'single' if visible else 'nil')
                if visible:
                    e.set(qn('w:sz'),'4' if ri==0 and side=='bottom' else '8')
                    e.set(qn('w:color'),'000000')
                borders.append(e)
            tcpr.append(borders)
            for p in c.paragraphs:
                p.paragraph_format.first_line_indent=Cm(0);p.paragraph_format.line_spacing=1.08
                p.paragraph_format.space_after=Pt(4);p.paragraph_format.space_before=Pt(4)
                p.paragraph_format.keep_with_next=(ri==0 or ri==len(tab.rows)-1)
                p.alignment=WD_ALIGN_PARAGRAPH.LEFT if ci==0 else WD_ALIGN_PARAGRAPH.CENTER
                for run in p.runs:run.font.size=Pt(9.5);run.bold=ri==0
    return tab


def image(doc,path,caption):
    p=doc.add_paragraph();p.paragraph_format.first_line_indent=Cm(0);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next=True
    p.add_run().add_picture(str(path),width=Cm(15.8))
    p=para(doc,caption,size=10.5);p.paragraph_format.first_line_indent=Cm(0);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next=True


def newpage(doc,title):
    heading(doc,title)


def write_note(r,s,data,images,path):
    doc=Document();sec=doc.sections[0]
    sec.page_height=Cm(29.7);sec.page_width=Cm(21)
    sec.top_margin=Cm(2.4);sec.bottom_margin=Cm(2.4);sec.left_margin=Cm(2.55);sec.right_margin=Cm(2.55)
    normal=doc.styles['Normal'];normal.font.name='Liberation Serif';normal.font.size=Pt(11)
    normal._element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Serif CJK SC')
    normal.paragraph_format.line_spacing=1.25;normal.paragraph_format.first_line_indent=Pt(22)
    normal.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
    normal.paragraph_format.widow_control=True
    normal.paragraph_format.space_after=Pt(5)
    for name in ['Title','Heading 1','Heading 2']:
        sty=doc.styles[name];sty.font.name='Liberation Serif';sty._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC');sty.font.color.rgb=RGBColor(0,0,0)
        sty.paragraph_format.first_line_indent=Cm(0)
        fonts=sty._element.get_or_add_rPr().rFonts
        for attr in ['asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme']:
            fonts.attrib.pop(qn('w:'+attr),None)
        for border in list(sty._element.iter(qn('w:pBdr'))): border.getparent().remove(border)
    doc.styles['Title'].font.size=Pt(17);doc.styles['Heading 1'].font.size=Pt(12)
    doc.styles['Heading 2'].font.size=Pt(11)
    for name in ['Title','Heading 1','Heading 2']: doc.styles[name].font.bold=True
    doc.styles['Title'].paragraph_format.alignment=WD_ALIGN_PARAGRAPH.CENTER
    for name in ['Title','Heading 1','Heading 2']:
        doc.styles[name].paragraph_format.keep_with_next=True
        doc.styles[name].paragraph_format.keep_together=True
    doc.styles['Heading 1'].paragraph_format.space_before=Pt(10)
    doc.styles['Heading 1'].paragraph_format.space_after=Pt(5)
    # No default, first-page or even-page header parts or decoration.
    for section in doc.sections:
        for ref in list(section._sectPr.findall(qn('w:headerReference'))):
            section._sectPr.remove(ref)
    foot=sec.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.CENTER
    foot.paragraph_format.first_line_indent=Cm(0)
    foot.style=doc.styles['Footer']
    doc.styles['Footer'].font.size=Pt(9)
    fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');foot._p.append(fld)
    doc.core_properties.title='Terrorism Distance, Remain Voting, and Identification with a Historical Instrument'
    doc.core_properties.author='';doc.core_properties.subject='Continuous instruments and sensitivity to exclusion restrictions'
    doc.add_heading('Terrorism Distance, Remain Voting,\nand Identification with a Historical Instrument',level=0)
    p=para(doc,'A study of the district-level linear distance response',size=12);p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Cm(0)
    heading(doc,'1. Research question and main findings')
    para(doc,f'The study covers {r["n"]} districts that had not themselves experienced an attack before the referendum. How does the Remain vote change with each additional 10 km of distance from recent terrorist attacks? How strong is the relevance evidence for historical attack distance as a candidate instrument, and what departures from exclusion change the sign and interval assessment when the instrument retains a direct voting pathway? The answer is expressed as effect sets that vary with the direct path γ.')
    para(doc,f'Conditional on census backgrounds and attack clusters, the first-stage coefficient is {f(r["pi"])}, with cluster-robust F = {f(r["F"],1)}. Under exclusion, γ = 0, the IV point estimate per additional 10 km is {f(r["beta"])} percentage points, with 95% AR-t confidence set {interval(r["ar_set"])}. The finite-cluster wild bootstrap p-value for a zero response is {f(r["wild_ar_zero_p"],4)}, retaining zero in the 5% acceptance region.')
    para(doc,f'The sign and magnitude of the direct path govern distinct conclusions. The plug-in point estimate reaches zero when negative γ reaches {f(r["point_flip_gamma"])} percentage points per historical 10 km; the AR-t union confidence set first touches zero when the allowed two-sided path magnitude h reaches {f(r["zero_first_gamma"],4)}. Instrument relevance and sensitivity to exclusion thus receive separate quantitative answers.')
    table(doc,['Object','Definition and units'],[
        ['Outcome Y','2016 referendum Remain vote percentage; coefficients are in percentage points'],
        ['Exposure D','Centroid distance to the nearest district attacked between January 2013 and referendum day, divided by 10'],
        ['Candidate instrument Z','Distance to the nearest district attacked in 1970–1979, divided by 10'],
        ['Comparison structure','Districts not themselves attacked; districts sharing the nearest attacked district form an attack cluster'],
        ['Target β','Linear structural distance response conditional on backgrounds and attack cluster, within observed support']
    ],[2.7,13.1],title='Table 1. Study population, variables, and units')
    note(doc,'Greater distance means weaker geographic exposure. The counterfactual changes distance exposure while holding backgrounds and attack environment fixed; 10 km is the coefficient scale.')

    newpage(doc,'2. Conditional structure, adjustment, and support')
    para(doc,'Let c(i) index the attack cluster associated with the nearest attacked district, and let X denote prior district characteristics. The linear structure includes both recent distance and the direct path of historical distance:')
    equation(doc,[sub('Y','i'),' = β',sub('D','i'),' + γ',sub('Z','i'),' + ',sub('X','i'),'′θ + ',sub('α','c(i)'),' + ',sub('u','i')],1)
    equation(doc,[sub('D','i'),' = π',sub('Z','i'),' + ',sub('X','i'),'′η + ',sub('δ','c(i)'),' + ',sub('v','i')],2)
    para(doc,'Identification assumes that historical distance is orthogonal to the structural error conditional on X and attack cluster, with nonzero π; the distance mapping and conditional linear response are stable within observed support. Arbitrary within-cluster correlation is allowed, with errors independent across clusters. Following the direct-path sensitivity approach of Conley et al. (2012), the range of γ is specified through substantive scenarios: γ = 0 imposes exclusion, while other ranges represent retained pathways through historical geography, long-term security memories, and related channels.')
    para(doc,'X includes 2001–2011 changes in the shares of higher education, manufacturing, three migrant-origin groups, Muslims, and older people, plus an indicator for an attack in 1996–2012. These measures precede the recent exposure window and capture social structure, economic and demographic change, and prior security conditions. Census controls are only centered and standardized; the outcome and distances retain their original units.')
    para(doc,'Income, density, crime, and trade-dependence measures with unverified measurement years are excluded from this adjustment set, as are recent political support and social-media use. Because historical distance predates these backgrounds, orthogonality and γ are defined within a background-conditional structure: β answers this conditional comparison, whereas the full pathway from historical geography through background evolution has a different interpretation.')
    sizes=r['cluster_sizes'];ranges=r['ranges']
    para(doc,f'The full district table has 380 rows; selecting districts not themselves attacked yields {r["n"]} rows with no missing core fields or included controls. Every estimate and sensitivity scenario uses the same districts. The {r["g"]} clusters range from {sizes["min"]} to {sizes["max"]} districts, with median {sizes["median"]:.0f} and {sizes["singletons"]} singleton clusters. Recent and historical distances vary within {r["varying"]["dist_cent"]} and {r["varying"]["dist_hist7079"]} clusters, respectively.')
    para(doc,f'Recent distance ranges from {f(ranges["dist_cent"][0],2)} to {f(ranges["dist_cent"][1],2)} km, and historical distance from {f(ranges["dist_hist7079"][0],2)} to {f(ranges["dist_hist7079"][1],2)} km. Support is defined by the observed distance interval in each cluster; {r["ten_km_support_clusters"]} clusters ({r["ten_km_support_units"]} districts) span at least 10 km. Singleton clusters supply no within-cluster distance variation; other districts contribute only variation within their own intervals. The reported slope is not extrapolated beyond these intervals.')
    note(doc,'The target is a common linear slope. A binary-treatment complier average effect is not attributed to the continuous instrument, nor is the slope used to calculate the total policy effect of preventing an attack.')

    newpage(doc,'3. Relevance, key estimates, and weak-identification inference')
    ci=lambda b,se: '['+f(b-r['critical']*se)+', '+f(b+r['critical']*se)+']'
    table(doc,['Equation / statistic','Estimate','Cluster-robust SE / 95% interval'],[
        ['First stage π: D on Z',f(r['pi']),f(r['se_pi'])+' / '+ci(r['pi'],r['se_pi'])],
        ['Reduced form ρ: Y on Z',f(r['rho']),f(r['se_rho'])+' / '+ci(r['rho'],r['se_rho'])],
        ['OLS: Y on D',f(r['ols']),f(r['se_ols'])+' / '+ci(r['ols'],r['se_ols'])],
        ['IV: ρ / π, γ = 0',f(r['beta']),f(r['se_beta'])+' / '+ci(r['beta'],r['se_beta'])],
        ['First-stage F; partial R²',f(r['F'],1)+'; '+f(r['partial_R2']),'337 districts; 42 attack clusters'],
        ['AR-t: β = 0', 'p = '+f(r['ar_zero_p'],4),interval(r['ar_set'])],
        ['Wild cluster: β = 0','p = '+f(r['wild_ar_zero_p'],4),f'{BOOTSTRAPS} draws; common within-cluster sign'],
        ['Wild cluster: π = 0','p = '+f(r['wild_first_stage_p'],4),f'{BOOTSTRAPS} draws; fixed design matrix']
    ],[5.1,2.8,7.9],title='Table 2. First stage, key estimates, and weak-identification tests')
    note(doc,'Conventional intervals use t(41). The first stage and reduced form include the same adjustment set and cluster fixed effects; F = (π / SEπ)² is the single-instrument cluster-robust Wald statistic. The IV standard error uses structural residuals.')
    image(doc,images['moments'],'Figure 1. First stage and reduced form after removing the same controls and attack clusters')
    note(doc,'Each point is a district and displays conditional moments only; inference is clustered by attack cluster. The simulation standard error of the wild p-value is approximately '+f(np.sqrt(r['wild_ar_zero_p']*(1-r['wild_ar_zero_p'])/(BOOTSTRAPS+1)),4)+'.')
    para(doc,'Historical and recent distance have a clear positive within-cluster relationship, while the reduced form is negative. The AR test of Anderson and Rubin (1949) directly tests the instrument coefficient in the transformed outcome for a given β, avoiding a null statistic constructed with an estimated first-stage denominator. Table 2 reports both CR1–t and finite-cluster wild calibrations, which lie on opposite sides of the 5% threshold.')

    newpage(doc,'4. Effect sets and confidence sets with a direct path')
    para(doc,'Let W collect the adjustment variables and attack-cluster indicators, with Mᵂ its residualization operator and tildes denoting residualization. Taking the instrument moment in equation (1) defines the population first stage π and reduced form ρ:')
    equation(doc,['ρ = βπ + γ,   β(γ) = ',frac('ρ − γ','π'),',   π ≠ 0'],3)
    para(doc,'If the direct path is restricted to Γ = [−h, h], the population identified set contains all β satisfying this moment condition. For positive π, its endpoints are (ρ−h)/π and (ρ+h)/π; the plug-in effect set replaces population moments with sample moments. At h = 0 the population set collapses to one point, but the sampling confidence set retains width.')
    equation(doc,['B(Γ) = { (ρ − γ) / π : γ ∈ Γ }'],4)
    para(doc,'For any given (b, g), regress Y−bD−gZ on W and Z. The instrument coefficient is ρ̂−bπ̂−g, and the residual is the reduced-form residual minus b times the first-stage residual, so its variance does not depend on g. Let A, B, and C denote cluster-robust Var(ρ̂), Cov(ρ̂, π̂), and Var(π̂), respectively. Then:')
    equation(doc,[sup('T','2'),'(b,g) = ',frac('(ρ̂ − bπ̂ − g)²','A − 2bB + b²C'),' ≤ ',subsup('t','G − 1, 0.975','2')],5)
    equation(doc,[sub('C','0.95'),'(Γ) = { b : ∃ g ∈ Γ, ',sup('T','2'),'(b,g) ≤ ',subsup('t','G − 1, 0.975','2'),' }'],6)
    para(doc,'The confidence set unions the acceptance regions over all g in the specified path range. When the true path lies in Γ, this union contains the acceptance region for that true path and therefore inherits its approximate coverage. Equivalently, replace the absolute residual in the numerator with the distance from ρ̂−bπ̂ to Γ. The code enumerates the entire real line using quadratic-inequality roots and path-interval breakpoints, retaining empty, disconnected, and unbounded sets. Γ is a prespecified parameter range, B is the population identified set, and the tabulated plug-in set and C distinguish estimation from sampling uncertainty.')
    table(doc,['h: pp / historical 10 km','Plug-in effect set','95% AR-t union confidence set'],[
        [f(x['h'],2),interval([x['estimate_set']]),interval(x['confidence_set'])] for x in r['scenarios']
    ],[5.0,5.0,5.8],title='Table 3. Effect sets and confidence sets by direct-path scenario')
    note(doc,'The scenarios h = 0.05, 0.10, 0.20, and 0.40 allow the direct path to generate at most 0.5, 1, 2, and 4 percentage points of conditional voting difference, respectively, between districts 100 km apart in historical distance. In every set, β is measured in percentage points per recent 10 km.')

    newpage(doc,'5. Boundaries at which conclusions change')
    para(doc,f'For fixed γ, the slope of β̂(γ) is −1/π̂ = {f(-1/r["pi"])}. A negative direct path of historical distance absorbs part of the negative reduced form, moving the recent-distance effect toward zero; a positive direct path requires a larger negative recent-distance response.')
    para(doc,f'The sign boundary for the point estimate satisfies γ* = ρ̂ = {f(r["point_flip_gamma"])}. In original units, a retained path that reduces the Remain vote by {f(abs(r["point_flip_gamma"])*10,2)} percentage points per additional historical 100 km absorbs the entire sample reduced form, making β̂ exactly zero. The h = 0.20 plug-in set remains negative, whereas h = 0.40 includes positive values.')
    image(doc,images['sensitivity'],'Figure 2. Fixed-path curves and set expansion under symmetric path ranges')
    note(doc,'Gray bands denote confidence sets; solid lines denote plug-in estimates or plug-in effect-set bounds. The coverage interpretation is conditional on the specified Γ containing the true direct path.')
    para(doc,f'The interval first touches zero earlier. Setting b = 0 in equation (5) gives h₀ = max{{0, |ρ̂|−t₄₁,₀.₉₇₅ SE(ρ̂)}} = {f(r["zero_first_gamma"],4)}. For fixed γ, the first zero-touch point is γ = {f(-r["zero_first_gamma"],4)}, equivalent to approximately {f(r["zero_first_gamma"]*10,3)} percentage points of negative direct difference per historical 100 km.')
    para(doc,'These are distinct boundaries: the former describes the sign of the plug-in estimate; the latter describes whether the CR1–t acceptance region contains zero. In Figure 2(b), the dashed line marks the confidence set touching zero and the dotted line marks the plug-in set touching zero. The baseline wild-cluster calibration already accepts a zero response at γ = 0; this finite-cluster result and the sensitivity curves jointly inform the conclusion.')
    para(doc,'Long-term geography and population security experiences carried by historical distance provide substantive interpretations for either sign of γ. Scenario magnitudes are specified in original units, and the results directly display the associated causal-response range. Sample correlation does not substitute for choosing the path range.')

    newpage(doc,'6. Attack-cluster influence and adjustment structure')
    loo=r['leave_one_out'];lo=min(loo,key=lambda x:x['beta']);hi=max(loo,key=lambda x:x['beta'])
    minf=min(loo,key=lambda x:x['F']);maxf=max(loo,key=lambda x:x['F'])
    crosses=sum(any(a<=0<=b for a,b in x['ar_set']) for x in loo)
    image(doc,images['influence'],'Figure 3. Estimates and first stage after omitting each attack cluster')
    note(doc,'Points are leave-one-cluster-out estimates; vertical lines in the left panel are 95% AR-t confidence sets. Dashed lines show full-sample estimates, and the solid horizontal line marks zero. The adjustment projection is rebuilt after every deletion; the main analysis sample and scenarios are unchanged.')
    para(doc,f'Fixed effects and adjustment projections are rebuilt after each cluster deletion, for {len(loo)} calculations. IV point estimates range from {f(lo["beta"])} to {f(hi["beta"])}, with extremes from omitting clusters {int(lo["cluster"])} and {int(hi["cluster"])}, respectively; all point estimates are negative. First-stage F ranges from {f(minf["F"],1)} to {f(maxf["F"],1)}. In {crosses} deletions, the AR-t set contains zero; each interval is plotted using its actual endpoints.')
    para(doc,'Leave-one-cluster-out analysis checks concentration of the identifying moments. Each deletion changes the population and distance support, so these results are presented separately; the main γ-scenario table always uses the original 337 districts.')
    m=r['minimal']
    table(doc,['Same-sample specification','Attack clusters only','Attack clusters + prior backgrounds'],[
        ['First stage π',f(m['pi']),f(r['pi'])],
        ['Reduced form ρ',f(m['rho']),f(r['rho'])],
        ['IV point estimate, γ = 0',f(m['beta']),f(r['beta'])],
        ['95% AR-t set',interval(m['ar_set']),interval(r['ar_set'])],
        ['First-stage F',f(m['F'],1),f(r['F'],1)]
    ],[5.4,5.2,5.2],title='Table 4. Same-sample comparison of adjustment structures')
    para(doc,'The two adjustment structures yield similar first stages, but the reduced form and interval endpoints change with background adjustment. The cluster-fixed-effects-only interval includes zero; adding prior demographic and social structure moves the CR1–t upper endpoint below zero. This comparison demonstrates how the conditional target depends on adjustment structure; the main adjustment set is chosen by timing and causal role.')

    newpage(doc,'7. Substantive answer and computational conventions')
    para(doc,f'For unattacked districts with given backgrounds and the same attack environment, the structural response under γ = 0 implies that an additional 10 km reduces the Remain vote by {f(abs(r["beta"]))} percentage points. Shorter distance is associated with higher Remain support. Identification strength chiefly reflects the strong relationship between historical and recent distance; precision also depends on reduced-form variation, the number of clusters, and direct-path scenarios.')
    para(doc,f'Three quantities summarize the findings: first-stage F = {f(r["F"],1)}, point-estimate sign-flip path γ* = {f(r["point_flip_gamma"])}, and AR-t zero-touch magnitude h₀ = {f(r["zero_first_gamma"],4)}. The two baseline inference calibrations yield p = {f(r["ar_zero_p"],4)} and p = {f(r["wild_ar_zero_p"],4)}, respectively. Stronger relevance evidence thus coexists with sensitivity to small direct paths and finite-cluster calibration.')
    heading(doc,'7.1 Computational implementation')
    para(doc,'The analysis reads district observations only. It first selects districts not themselves attacked and constructs both distances in 10 km units, then removes the adjustment set and attack clusters by orthogonal projection. The first stage, reduced form, and structural IV share the same projection and sample; OLS provides a conditional-association benchmark.')
    para(doc,f'Cluster-robust variances use the CR1 factor [G/(G−1)] [(N−1)/(N−K)], where K is the regression rank including all cluster fixed effects, equal to {r["k"]} in this specification. IV uses structural errors and instrument scores; AR uses transformed-outcome regression residuals. AR-t constructs the instrument-moment test under the null even with a weak first stage; t(41) is an approximate finite-cluster calibration.')
    para(doc,f'The wild-cluster test follows the clustered-bootstrap approach of Cameron et al. (2008). Background terms are fitted under the null, a common Rademacher sign is applied to every member of each cluster, and the instrument coefficient and its CR1 standard error are re-estimated. There are {BOOTSTRAPS} draws, with random seed {SEED}, and a plus-one p-value correction. The main confidence set inverts the CR1–t test in equation (5); wild results separately calibrate β = 0 and π = 0 and do not replace the full set curve.')
    para(doc,'The sensitivity code expresses each fixed-γ acceptance region as a quadratic inequality and takes the union over Γ. Set endpoints are obtained by root solving; sampled curve points are used only for plotting. All reported numbers, scenarios, and cluster-influence figures are rebuilt through one entry point.')
    heading(doc,'References')
    references=[
        'Anderson, T. W., and H. Rubin. 1949. Estimation of the Parameters of a Single Equation in a Complete System of Stochastic Equations. Annals of Mathematical Statistics 20(1): 46–63.',
        'Cameron, A. C., J. B. Gelbach, and D. L. Miller. 2008. Bootstrap-Based Improvements for Inference with Clustered Errors. Review of Economics and Statistics 90(3): 414–427.',
        'Conley, T. G., C. B. Hansen, and P. E. Rossi. 2012. Plausibly Exogenous. Review of Economics and Statistics 94(1): 260–272.'
    ]
    for entry in references:
        p=para(doc,entry,size=9.5)
        p.paragraph_format.left_indent=Cm(.65)
        p.paragraph_format.first_line_indent=Cm(-.65)
        p.paragraph_format.line_spacing=1.15
        p.paragraph_format.keep_together=True
    doc.save(path)
    normalize_docx_fonts(path)


"""Explicit Word font normalization; no external files, fonts, or templates required.
Copy this module's function into an existing GS generator (do not add GS files).
"""
def normalize_docx_fonts(path):
    """Normalize font *selection* only, preserving all other ZIP parts/content.

    Liberation Serif body/headings, Chinese fallback, and STIX Math OMML.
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

