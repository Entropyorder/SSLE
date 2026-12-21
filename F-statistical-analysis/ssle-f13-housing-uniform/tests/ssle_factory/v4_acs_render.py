"""Policy-specific figures and an editable research briefing."""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from docx import Document
from docx.shared import Inches, Pt, RGBColor


def render(r,d,out):
    out=Path(out);figdir=out/'figures';figdir.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','svg.fonttype':'none',
                         'axes.spines.top':False,'axes.spines.right':False,'font.size':10})
    colors=['#234c63','#b86944']; bg='#fcfbf7'
    fig,axes=plt.subplots(1,2,figsize=(11,4.7),facecolor=bg)
    for ax,quantity,title in zip(axes,['signed','absolute'],['A. Signed policy gap change','B. Absolute disparity change']):
        ax.set_facecolor(bg)
        for mode,color in zip([False,True],colors):
            rows=[s for s in r['scenarios'] if s['uncertain']==mode]
            yy=np.arange(3)+(0.09 if mode else -.09)
            for y,s in zip(yy,rows):
                low,high=np.array(s[quantity])*100
                ax.plot([low,high],[y,y],color=color,lw=3,marker='o',markersize=4,solid_capstyle='round')
            ax.plot([],[],color=color,lw=4,label='Probability-region projection' if mode else 'Exact observed margins')
        ax.axvline(0,color='#89939a',ls='--',lw=1);ax.set_yticks(range(3),['0','0.01','0.05'])
        ax.set_ylabel('Mean transport budget kappa');ax.set_xlabel('Percentage points')
        ax.set_title(title,loc='left',fontweight='bold');ax.grid(axis='x',alpha=.15)
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='upper center',bbox_to_anchor=(.5,.91),ncol=2,fontsize=9,frameon=False)
    fig.suptitle('A hypothetical BA expansion: what is identified?',x=.07,ha='left',fontsize=17)
    fig.text(.07,.015,'Policy: 25% of current non-graduates in each sex/age stratum. Harm budget: 2%. Fixed pooled age standard.',fontsize=9)
    fig.tight_layout(rect=[0,.05,1,.82]);fig.savefig(figdir/'panel.svg');fig.savefig(figdir/'panel.png',dpi=160);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(11,4.5),facecolor=bg)
    for ax in axes:ax.set_facecolor(bg)
    for mode,color in zip([False,True],colors):
        rows=[s for s in r['scenarios'] if s['uncertain']==mode]
        axes[0].plot([s['kappa'] for s in rows],[100*s['absolute'][1] for s in rows],'-o',color=color,label='Projected region' if mode else 'Exact margins')
    axes[0].axhline(0,color='#89939a',ls='--');axes[0].set(xlabel='Transport budget',ylabel='Upper bound on absolute-gap change (pp)',title='C. Sensitivity at three stated budgets')
    axes[0].legend(fontsize=8)
    text=['D. Certified breakdown','']
    status_labels={'bracketed':'Guarantee lost within the interval below',
                   'already_not_guaranteed':'No narrowing guarantee at κ = 0',
                   'persists_through_domain':'Narrowing guaranteed through κ = 0.05'}
    for key,label in [('frontier','Exact margins'),('uncertainty_frontier','Probability region')]:
        f=d[key];text.extend([label, status_labels[f['status']],f"κ interval: [{f['bracket'][0]:.8f}, {f['bracket'][1]:.8f}]",''])
    text.extend(['Lines in C connect stated scenarios only.', 'The transition is certified separately;', 'it is not inferred by linear interpolation.'])
    axes[1].axis('off');axes[1].text(.03,.96,'\n'.join(text),va='top',fontsize=11,color=colors[0])
    fig.tight_layout();fig.savefig(figdir/'research.svg');fig.savefig(figdir/'research.png',dpi=160);plt.close(fig)
    doc=Document();sec=doc.sections[0];sec.page_width=Inches(8.5);sec.page_height=Inches(11)
    sec.top_margin=sec.bottom_margin=Inches(.7);sec.left_margin=sec.right_margin=Inches(.75)
    normal=doc.styles['Normal'];normal.font.name='Calibri';normal.font.size=Pt(10)
    normal.font.color.rgb=RGBColor.from_string('234C63')
    doc.add_heading('Education policy and employment disparity',0)
    doc.add_paragraph('DC • 2024 ACS person PUMS • Illustrative sensitivity analysis')
    doc.add_heading('Research question and evidence',1)
    doc.add_paragraph(f"The analysis retains {r['audit']['eligible_n']:,} eligible records, representing {r['audit']['weighted_population']:,.0f} residents, and excludes {r['audit']['excluded_n']:,} records. The target is ages 25–64 with ESR 1,2,3,6; employment is ESR 1 or 2; BA+ means SCHL≥21. SEX supplies the female/male categories. The pooled main-weight age standard is {d['observed']['age_standard']}. It stays fixed throughout inference. The baseline common-standard female-minus-male gap is {100*r['baseline_gap']:.4f} percentage points.")
    doc.add_heading('Policy and substantive assumptions',1)
    doc.add_paragraph('The hypothetical intervention changes BA status for 25% of current non-graduates in each sex/age group, independently of latent response type. Consistency, no spillovers and a well-defined attainment intervention are assumed. ACS does not establish these assumptions or describe such an implemented program. The response-type transport constraint and 2% common harm allowance are illustrative restrictions on unobserved outcomes; they are neither fitted causal facts nor an exchangeability claim. Results cannot identify the effect of a real tuition subsidy or education offer without further assumptions.')
    doc.add_paragraph('The transport graph links adjacent age bands within sex and each female/male age pair. Its cost measures response-type differences, not geographical movement. A shared budget couples all seven links. The fixed standard gives each sex the same age distribution. The harm allowance averages sex-specific type masses with equal sex weights and that age standard.')
    doc.add_picture(str(figdir/'panel.png'),width=Inches(6.8))
    doc.add_paragraph('Figure 1. Endpoint sets for signed gap change and change in absolute disparity. Negative absolute change means narrowing. Region projections incorporate sampling uncertainty and partial identification together; they are not conventional endpoint confidence intervals.')
    table=doc.add_table(rows=1,cols=6);table.style='Light Shading Accent 1'
    for c,t in zip(table.rows[0].cells,['Evidence','kappa','B lower (pp)','B upper (pp)','M lower (pp)','M upper (pp)']):c.text=t
    for s in r['scenarios']:
        vals=['Region' if s['uncertain'] else 'Exact',f"{s['kappa']:g}"]+[f'{100*v:.5f}' for q in ['signed','absolute'] for v in s[q]]
        for c,t in zip(table.add_row().cells,vals):c.text=t
    doc.add_heading('Sensitivity and uncertainty',1)
    for key,label in [('frontier','Exact margins'),('uncertainty_frontier','Simultaneous probability region')]:
        f=d[key];doc.add_paragraph(f"{label}: {status_labels[f['status']]}; certified transport bracket {f['bracket']}. This concerns whether every feasible response completion narrows absolute disparity, not whether a positive signed change is possible.")
    doc.add_picture(str(figdir/'research.png'),width=Inches(6.8))
    doc.add_paragraph('Figure 2. Three-budget sensitivity and certified breakdown summary. The plotted lines do not assert linear endpoint behavior between budgets.')
    doc.add_paragraph('Sampling evidence uses 80 supplied replicate weights and SDR variances centered on main-weight probability estimates. Twenty-four Bonferroni intervals, intersected with each probability simplex, define an approximate simultaneous 95% region. Full projection through the latent and transport constraints handles optimized endpoints without assuming their smoothness. Coverage is a normal-approximation design claim, not an exact finite-sample guarantee. Wider uncertainty may remove a guarantee present at exact estimated margins. The estimated age standard is treated as an explicit fixed empirical target; uncertainty for a random population age standard is outside this estimand.')
    doc.add_heading('Verification and research limits',1)
    doc.add_paragraph('The diagnostics contain feasible mass/transport completions and matching LP dual bounds, plus separating rays for infeasible sign regions. These establish computational sharpness under the declared assumptions. They do not validate response homogeneity, the harm allowance or policy implementation. Association between education and employment cannot by itself justify a causal policy recommendation. Distinguish the baseline sex gap, its signed policy change and the change in absolute gap throughout.')
    doc.add_paragraph('Sources: supplied U.S. Census Bureau 2024 ACS 1-year DC person PUMS, its data dictionary and 2024 Accuracy of the PUMS documentation. Input SHA-256: '+d['observed']['source_sha256'])
    doc.save(out/'report.docx')
    return ['figures/panel.svg','figures/panel.png','figures/research.svg','figures/research.png','report.docx']
