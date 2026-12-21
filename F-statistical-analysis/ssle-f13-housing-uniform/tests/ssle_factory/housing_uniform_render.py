"""Seven evidence-led vector figures and a portable Word research report.

Imports need only NumPy, allowing Word authoring with the bundled runtime.
The numerical engine and figure renderer can run separately from the document
step when a document runtime has no SciPy/Matplotlib installation.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import shutil

import numpy as np

FIGURES = ('estimands', 'thresholds', 'reversals', 'composition', 'uniform_bands', 'domain', 'max_process')
BLUE, GREEN, ORANGE = '#073d50', '#6a9c87', '#bb5825'
PAIR_NAMES = ('Single minus multiple', 'Single minus children', 'Multiple minus children')
SHORT_NAMES = ('HH 0-1', 'HH 0-2', 'HH 1-2', 'RES 0-1', 'RES 0-2', 'RES 1-2')
STYLE = {'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.titlesize': 11,
         'axes.labelsize': 10, 'svg.fonttype': 'none', 'axes.spines.top': False,
         'axes.spines.right': False, 'axes.grid': True, 'grid.alpha': .2,
         'axes.axisbelow': True, 'figure.facecolor': 'white'}


def _figures(r, d, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    from matplotlib.colors import ListedColormap, BoundaryNorm
    import cairosvg

    u, z = r['uniform'], d['uniform']
    if u['contrasts'] != ['household|0-1', 'household|0-2', 'household|1-2',
                           'resident|0-1', 'resident|0-2', 'resident|1-2']:
        raise ValueError('Reference renderer expects canonical contrast axes')
    groups = r['groups']; labels = r['labels']
    values, se = np.asarray(r['estimates']), np.asarray(r['se'])
    def ix(label):
        return labels.index(label)
    figdir = out/'figures'
    figdir.mkdir(parents=True, exist_ok=True)
    def save(fig, name, title, note, top=.83, bottom=.16, hspace=.58, wspace=.38):
        fig.suptitle(title, x=.06, y=.98, ha='left', fontsize=20, color=BLUE, fontweight='bold')
        fig.text(.06, .925, 'DC 2024 ACS PUMS  |  cash renters  |  original observations', fontsize=10, color='#4c565d')
        fig.text(.06, .045, note, fontsize=9, color='#4c565d', va='bottom')
        fig.subplots_adjust(left=.105, right=.975, top=top, bottom=bottom, hspace=hspace, wspace=wspace)
        svg = figdir/f'{name}.svg'
        try:
            fig.savefig(svg, format='svg', metadata={'Date': None})
            cairosvg.svg2png(url=str(svg), write_to=str(svg.with_suffix('.png')), output_width=2400)
        finally:
            plt.close(fig)

    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(2, 2, figsize=(13, 8))
        for row, view in enumerate(('household', 'resident')):
            ax = axes[row, 0]
            for offset, metric, j, color, label in ((-.12, 'ratio', 2, BLUE, 'Ratio >30%'), (.12, 'residual', 4, ORANGE, 'Residual <$18k')):
                ids = [ix(f'{view}|{g}|{metric}|{j}') for g in range(3)]
                ax.errorbar(values[ids]*100, np.arange(3)+offset, xerr=1.96*se[ids]*100,
                            fmt='o', color=color, capsize=3, label=label)
            ax.set(yticks=range(3), yticklabels=groups, xlim=(0, 100),
                   xlabel='Burdened share (%)', title=f'{chr(65+2*row)}  {view.title()} populations')
            ax.legend(frameon=False, fontsize=9, loc='lower right')
            ax = axes[row, 1]
            for offset, metric, color in ((-.12, 'ratio', BLUE), (.12, 'residual', ORANGE)):
                ids = [ix(f'{view}|contrast|{a}-{b}|{metric}') for a, b in ((0, 1), (0, 2), (1, 2))]
                ax.errorbar(values[ids]*100, np.arange(3)+offset, xerr=1.96*se[ids]*100,
                            fmt='o', color=color, capsize=3)
            ax.axvline(0, color='#555', lw=.8)
            ax.set(yticks=range(3), yticklabels=('0 - 1', '0 - 2', '1 - 2'),
                   xlabel='First minus second (percentage points)', title=f'{chr(66+2*row)}  Paired group differences')
        save(fig, 'estimands', '01  Definitions and population contrasts',
             'Pointwise normal 95% SDR intervals. Ratio: positive incomes; residual: all cash renters, alpha=.5 and B=$18,000/year.\nGroups 0 single adult; 1 multiple adults; 2 with children. Resident weights are NP x WGTP.')

        fig, axes = plt.subplots(2, 2, figsize=(13, 8))
        for row, view in enumerate(('household', 'resident')):
            for col, metric in enumerate(('ratio', 'residual')):
                ax = axes[row, col]
                x = np.asarray(r['thresholds'])*100 if col == 0 else np.asarray(r['budgets'])/1000
                for g, color in enumerate((BLUE, GREEN, ORANGE)):
                    ids = [ix(f'{view}|{g}|{metric}|{j}') for j in range(9)]
                    ax.plot(x, values[ids]*100, color=color, label=groups[g], lw=2)
                    ax.fill_between(x, (values[ids]-1.96*se[ids])*100, (values[ids]+1.96*se[ids])*100,
                                    color=color, alpha=.12)
                ax.set(ylim=(0, 100), xlabel='Ratio threshold (%)' if col == 0 else 'Annual residual budget ($000)',
                       ylabel=f'{view.title()} share (%)', title=f'{chr(65+2*row+col)}  {metric.title()} sensitivity')
        fig.legend(*axes[0, 0].get_legend_handles_labels(), loc='upper center', bbox_to_anchor=(.55, .89),
                   ncol=3, frameon=False, fontsize=10)
        save(fig, 'thresholds', '02  Fixed sections of the two definitions',
             'Shading is pointwise normal 95% SDR uncertainty on the legacy grid, not a uniform band.\nResidual section uses alpha=.5. Line segments guide the eye between grid nodes; all-domain results use event states.', top=.79)

        fig, axes = plt.subplots(1, 2, figsize=(13, 7.5))
        ax = axes[0]
        for k in range(6):
            low = u['extrema']['reversal']['minimum'][k]['value']*100
            high = u['extrema']['reversal']['maximum'][k]['value']*100
            ax.hlines(5-k, low, high, lw=7, color=BLUE if k < 3 else GREEN)
            ax.plot(high, 5-k, 'o', color=ORANGE)
        ax.axvline(0, color='#444', lw=1)
        ax.set(yticks=range(6), yticklabels=SHORT_NAMES[::-1], xlabel='Reversal R (percentage points)',
               title='A  Attained full-domain reversal ranges')
        ax = axes[1]
        selected = [u['selection'][name] for name in ('largest_reversal', 'largest_studentized_reversal')]
        for j, row in enumerate(selected):
            center, sigma = row['reversal']*100, row['se']*100
            ax.errorbar(center, 1-j+.08, xerr=u['critical']*sigma, fmt='o', color=GREEN, capsize=5, lw=2.5,
                        label='Simultaneous 95%' if j == 0 else None)
            ax.errorbar(center, 1-j-.08, xerr=u['pointwise_critical']*sigma, fmt='o', color=ORANGE, capsize=4,
                        label='Pointwise comparator' if j == 0 else None)
        ax.axvline(0, color='#444', lw=1)
        ax.set(yticks=[0, 1], yticklabels=['Largest R / SE\n'+selected[1]['contrast'], 'Largest R\n'+selected[0]['contrast']],
               xlabel='Oriented contrast (percentage points)', title='B  Uncertainty at the selected witnesses')
        fig.legend(*ax.get_legend_handles_labels(), frameon=False, fontsize=10,
                   loc='upper center', bbox_to_anchor=(.57, .89), ncol=2)
        save(fig, 'reversals', '03  Selection finds no observed sign reversal',
             'R = -sign(observed ratio contrast) x residual contrast. Ranges cover all 2,940 states and are descriptive, not confidence intervals.\nObserved ratio t=.30 supplies orientation only. The residual band does not jointly cover the unknown ratio sign.', wspace=.55, top=.79)

        fig, axes = plt.subplots(2, 2, figsize=(13, 8))
        q = np.asarray(r['quintiles'])
        for row, view in enumerate(('household', 'resident')):
            ax = axes[row, 0]
            for k, label, color in ((0, 'Ratio >30%', BLUE), (1, 'Residual <$18k', ORANGE)):
                ax.plot(range(1, 6), q[row*5:(row+1)*5, k]*100, 'o-', color=color, label=label)
            ax.set(ylim=(0, 100), xticks=range(1, 6), xlabel='Household income quintile', ylabel='Burdened share (%)',
                   title=f'{chr(65+2*row)}  {view.title()} income composition')
            ax.legend(frameon=False, fontsize=9)
            ax = axes[row, 1]; left = np.zeros(3)
            for a, b, label, color in ((0, 0, 'Neither', '#d8e3df'), (1, 0, 'Ratio only', '#699eae'),
                                       (0, 1, 'Residual only', '#dfad8b'), (1, 1, 'Both', '#984a2d')):
                widths = np.asarray([values[ix(f'{view}|{g}|overlap|{a}{b}')] for g in range(3)])*100
                ax.barh(range(3), widths, left=left, color=color, label=label, height=.65)
                left += widths
            ax.set(xlim=(0, 100), yticks=range(3), yticklabels=groups, xlabel='Positive-income cash renters (%)',
                   title=f'{chr(66+2*row)}  Classification overlap')
        fig.legend(*axes[0, 1].get_legend_handles_labels(), loc='upper center', bbox_to_anchor=(.55, .89),
                   ncol=4, frameon=False, fontsize=10)
        save(fig, 'composition', '04  Population composition and overlap',
             'Both panels use the positive-income universe. Quintile ties stay together; cuts are recalculated in each replicate.\nResident quintiles retain household-defined cuts. Residual classification here uses alpha=.5 and B=$18,000/year.', top=.79)

        fig, axes = plt.subplots(2, 3, figsize=(14, 8.5), sharex=True)
        section = z['section']; x = np.asarray(section['budget'])[::2]/1000
        main, sigma = np.asarray(section['estimate'])[1::2], np.asarray(section['se'])[1::2]
        for k, ax in enumerate(axes.ravel()):
            extend = lambda values: np.r_[values, values[-1]]*100
            ax.fill_between(x, extend(main[:, k]-u['critical']*sigma[:, k]),
                            extend(main[:, k]+u['critical']*sigma[:, k]), step='post', color=GREEN, alpha=.22)
            ax.fill_between(x, extend(main[:, k]-u['pointwise_critical']*sigma[:, k]),
                            extend(main[:, k]+u['pointwise_critical']*sigma[:, k]), step='post', color=ORANGE, alpha=.18)
            ax.stairs(main[:, k]*100, x, color=BLUE, lw=1.5)
            ax.axhline(0, color='#444', lw=.8)
            ax.set(xlim=(12, 24), xlabel='Annual budget ($000)', ylabel='Difference (pp)' if k % 3 == 0 else '',
                   title=f'{chr(65+k)}  {"Household" if k < 3 else "Resident"}: {PAIR_NAMES[k % 3]}')
        fig.legend(handles=[Line2D([0], [0], color=BLUE, lw=2, label='Main contrast'),
                            Patch(color=ORANGE, alpha=.3, label=f'Pointwise critical {u["pointwise_critical"]:.3f}'),
                            Patch(color=GREEN, alpha=.35, label=f'Common uniform critical {u["critical"]:.3f}')],
                   loc='upper center', bbox_to_anchor=(.54, .89), ncol=3, frameon=False, fontsize=10)
        save(fig, 'uniform_bands', '05  One critical value across the event domain',
             'Shown: event-exact alpha=.5 budget section. Uniform calibration includes every alpha, budget and all six contrasts.\nSteps draw open intervals at jumps; strict equality conventions and boundary witnesses are handled in computation.', top=.79, wspace=.32)

        fig, axes = plt.subplots(2, 3, figsize=(14, 8.5), sharex=True, sharey=True)
        display = z['display']; main, sigma = np.asarray(display['estimate']), np.asarray(display['se'])
        t = np.divide(main, sigma, out=np.zeros_like(main), where=sigma > 1e-13)
        code = np.sign(t)*(np.abs(t) > u['pointwise_critical']) + np.sign(t)*(np.abs(t) > u['critical'])
        cmap = ListedColormap([BLUE, '#91b5c0', '#eeeeea', '#dfae8b', ORANGE])
        norm = BoundaryNorm([-2.5, -1.5, -.5, .5, 1.5, 2.5], 5)
        for k, ax in enumerate(axes.ravel()):
            ax.pcolormesh(np.asarray(display['budget'])/1000, display['alpha'], code[:, :, k],
                          cmap=cmap, norm=norm, shading='nearest', rasterized=False)
            for name, marker in (('largest_reversal', 'o'), ('largest_studentized_reversal', '*')):
                row = u['selection'][name]
                if row['contrast'] == u['contrasts'][k]:
                    ax.plot(row['budget']/1000, row['alpha'], marker, color='black', ms=9, mec='white')
            ax.set(xlim=(12, 24), ylim=(.25, .75), xlabel='Annual budget ($000)',
                   ylabel='Equivalence exponent alpha' if k % 3 == 0 else '',
                   title=f'{chr(65+k)}  {"Household" if k < 3 else "Resident"}: pair {u["contrasts"][k].split("|")[1]}')
            ax.grid(False)
        fig.legend(handles=[Patch(color=BLUE, label='Uniform negative'), Patch(color='#91b5c0', label='Pointwise negative only'),
                            Patch(color='#eeeeea', label='Neither'), Patch(color='#dfae8b', label='Pointwise positive only'),
                            Patch(color=ORANGE, label='Uniform positive')], loc='upper center', bbox_to_anchor=(.52, .89),
                   ncol=3, frameon=False, fontsize=9)
        save(fig, 'domain', '06  Directional evidence across policy parameters',
             'Display raster: 41 alpha x 61 budget locations; it is not the coverage or calibration algorithm.\nInference and extrema use all 2,940 distinct event states. Black circle: largest R; black star: largest R/SE.', top=.77, wspace=.22)

        fig, axes = plt.subplots(2, 2, figsize=(13, 9))
        maxima = np.asarray(z['suprema']); ax = axes[0, 0]
        ax.hist(maxima, bins=32, color=GREEN, edgecolor='white')
        ax.axvline(u['critical'], color=ORANGE, lw=2, label=f'95% critical {u["critical"]:.3f}')
        ax.axvspan(*z['mc']['gaussian_quantile_ci95'], color=ORANGE, alpha=.15, label='MC quantile interval')
        ax.set(xlabel='Shared Gaussian maximum |E| / SE', ylabel='Calibration draws', title='A  Global max process distribution')
        ax.legend(frameon=False, fontsize=9)
        ax = axes[0, 1]
        columns = np.asarray(z['maxima_by_contrast'])
        prob = np.arange(1, len(maxima)+1)/len(maxima)
        for k in range(6):
            ax.plot(np.sort(columns[:, k]), prob, lw=1.2, alpha=.75, label=SHORT_NAMES[k])
        ax.plot(np.sort(maxima), prob, color='black', lw=2.2, label='All six, shared')
        ax.set(xlabel='Gaussian maximum |E| / SE', ylabel='Empirical CDF', title='B  Pair maxima versus shared maximum')
        ax.legend(frameon=False, fontsize=8, ncol=2)
        ax = axes[1, 0]
        covariance = np.asarray(z['anchors'][0]['covariance']); sd = np.sqrt(np.diag(covariance))
        corr = covariance/sd[:, None]/sd[None, :]
        image = ax.pcolormesh(np.arange(7)-.5, np.arange(7)-.5, corr,
                              cmap='BrBG', vmin=-1, vmax=1, rasterized=False)
        ax.set_aspect('equal'); ax.invert_yaxis()
        for i in range(6):
            for j in range(6):
                ax.text(j, i, f'{corr[i, j]:.2f}', ha='center', va='center', fontsize=8,
                        color='white' if abs(corr[i, j]) > .7 else 'black')
        ax.set(xticks=range(6), xticklabels=SHORT_NAMES, yticks=range(6), yticklabels=SHORT_NAMES,
               title='C  Synchronized anchor correlation')
        ax.tick_params(axis='x', labelsize=8, rotation=35); ax.tick_params(axis='y', labelsize=8); ax.grid(False)
        colorbar = fig.colorbar(image, ax=ax, fraction=.04, pad=.03)
        if colorbar.solids is not None:
            colorbar.solids.set_rasterized(False)
        ax = axes[1, 1]; change = u['inferential_change']
        ax.barh(np.arange(6), change['lost_directional_states'], color=[BLUE]*3+[GREEN]*3)
        for k, value in enumerate(change['lost_directional_states']):
            ax.text(value+8, k, str(value), va='center', fontsize=9)
        ax.set(xlim=(0, max(change['lost_directional_states'])*1.2), yticks=range(6), yticklabels=SHORT_NAMES,
               xlabel='Distinct states losing pointwise direction', title='D  Material change from simultaneous inference')
        save(fig, 'max_process', '07  Calibration dependence and Monte Carlo precision',
             'SIMULATED Gaussian calibration only: 2,048 shared directions x 80 replicate coordinates; these are not Census observations.\nAnchor: alpha=.5, B=$18,000/year. Counts describe event patterns, not independent tests or policy-domain area.', top=.83, bottom=.19, hspace=.6)


def _table(doc, headings, rows, widths):
    from docx.shared import Inches, Pt, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    table = doc.add_table(rows=1, cols=len(headings))
    table.autofit = False
    for cell, title in zip(table.rows[0].cells, headings):
        cell.text = title
        shade = OxmlElement('w:shd'); shade.set(qn('w:fill'), 'E7ECEB'); cell._tc.get_or_add_tcPr().append(shade)
    for row in rows:
        for cell, value in zip(table.add_row().cells, row):
            cell.text = str(value)
    for row in table.rows:
        for cell, width in zip(row.cells, widths):
            cell.width = Inches(width)
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(5)
                for run in paragraph.runs:
                    run.font.size = Pt(9); run.font.color.rgb = RGBColor(0, 0, 0)
        props = row._tr.get_or_add_trPr(); props.append(OxmlElement('w:cantSplit'))
    return table


def _report(r, d, out):
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    u, z = r['uniform'], d['uniform']; cert = z['coverage_certificate']
    doc = Document(); section = doc.sections[0]
    section.page_width = Inches(8.5); section.page_height = Inches(11)
    section.left_margin = section.right_margin = Inches(.7)
    section.top_margin = section.bottom_margin = Inches(.65)
    for name in ('Normal', 'Title', 'Subtitle', 'Heading 1', 'Heading 2', 'Caption'):
        style = doc.styles[name]; style.font.name = 'Calibri'; style.font.color.rgb = RGBColor(0, 0, 0)
    # The bundled default template carries a blue Title border and bold Caption.
    # Remove that inherited decoration; scientific captions use normal body type.
    for element in doc.styles.element.xpath('.//w:pBdr'):
        element.getparent().remove(element)
    doc.styles['Caption'].font.bold = False
    doc.styles['Caption'].font.italic = False
    doc.styles['Caption'].font.size = Pt(10.5)
    doc.styles['Subtitle'].font.italic = False
    normal = doc.styles['Normal']; normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(7)
    normal.paragraph_format.line_spacing = 1.06
    doc.styles['Title'].font.size = Pt(25)
    doc.styles['Heading 1'].font.size = Pt(17)
    doc.styles['Heading 2'].font.size = Pt(12)
    doc.add_paragraph('Simultaneous uncertainty in DC rental shortfall rankings', 'Title')
    doc.add_paragraph('2024 ACS PUMS   Household and resident perspectives', 'Subtitle')
    lost = sum(u['inferential_change']['lost_directional_states'])
    raw, student = (u['selection'][name] for name in ('largest_reversal', 'largest_studentized_reversal'))
    doc.add_paragraph(f'Across {cert["distinct_states"]:,} distinct event states, none of the six residual-rate contrasts reverses its observed ratio >30% ordering. The selected largest oriented reversal is {raw["reversal"]*100:+.2f} percentage points. Simultaneous uncertainty nevertheless changes the directional conclusion at {lost:,} contrast-state combinations. Only the multiple-adult minus with-children difference is uniformly negative in both weight views under this conditional Gaussian-reference band.')
    doc.add_paragraph(f'The common 95% critical value is {u["critical"]:.5f}, compared with {u["pointwise_critical"]:.5f} for fixed-estimand normal intervals. Its Monte Carlo 95% quantile interval is [{z["mc"]["gaussian_quantile_ci95"][0]:.5f}, {z["mc"]["gaussian_quantile_ci95"][1]:.5f}]. These numbers describe a Gaussian reference calibrated from estimated SDR directions, with finite simulation precision.')
    doc.add_heading('Full domain evidence', 1)
    rows = []
    for k in range(6):
        ext = u['extrema']
        rows.append([SHORT_NAMES[k], f'{ext["estimate"]["minimum"][k]["value"]*100:+.2f}',
                     f'{ext["estimate"]["maximum"][k]["value"]*100:+.2f}',
                     f'{ext["lower"]["minimum"][k]["value"]*100:+.2f}',
                     f'{ext["upper"]["maximum"][k]["value"]*100:+.2f}',
                     str(u['inferential_change']['lost_directional_states'][k])])
    _table(doc, ['Contrast', 'Min D pp', 'Max D pp', 'Min lower pp', 'Max upper pp', 'Lost states'], rows, [1.1, 1.12, 1.12, 1.25, 1.25, 1.15])
    doc.add_paragraph('HH means household WGTP; RES means resident NP x WGTP. Groups are 0 single adult, 1 multiple adults without children and 2 with children. Main extrema describe parameter variation. Lower and upper extrema describe endpoints of one simultaneous band; these are different numerical objects. State counts weight every distinct event pattern once and do not measure domain area or independent tests.')
    doc.add_heading('Population and construction', 1)
    a = r['audit']
    doc.add_paragraph(f'The source contains {a["housing_rows"]:,} housing and {a["person_rows"]:,} person records. The eligible universe has {a["eligible"]:,} cash-renter households, including {a["nonpositive_income"]} with nonpositive income. The three group sample counts are {a["group_n"]}. Person records are aggregated by SERIALNO, joined one-to-one to housing and checked against NP. No-cash renters, owners, vacant housing and group quarters are excluded. Ratio denominators exclude nonpositive incomes; residual denominators retain them. Resident weights describe people living in these same eligible households, not all DC residents.')

    captions = {
        'estimands': ('Definitions and fixed estimands', 'Pointwise normal intervals summarize fixed contrasts. Covariance is paired using the same original 80 replicate columns. Ratio and residual estimates have different denominators, so agreement in ordering does not make them the same estimand.'),
        'thresholds': ('Supporting parameter sections', 'The legacy threshold grid remains supporting evidence. It cannot establish uniform coverage between its nodes. Adjusted annual income is HINCP x ADJINC / 1e6; annual gross rent is 12 x GRNTP x ADJHSG / 1e6. The equivalence exponent and residual budget are declared policy choices.'),
        'reversals': ('Data selection and observed reversal', f'The largest raw oriented reversal occurs for {raw["contrast"]} at alpha={raw["alpha"]:.6f}, B=${raw["budget"]:,.2f}/year. R={raw["reversal"]*100:+.3f} pp, SE={raw["se"]*100:.3f} pp; pointwise lower={raw["pointwise_lower"]*100:+.3f} pp and simultaneous lower={raw["uniform_lower"]*100:+.3f} pp. The largest studentized reversal is {student["standardized_reversal"]:+.4f}, for {student["contrast"]}, alpha={student["alpha"]:.6f}, B=${student["budget"]:,.2f}. Both maxima are negative, so the data provide no observed reversal over this domain. This is not proof that population contrasts agree.'),
        'composition': ('Income composition and classification', 'The positive-income overlap probabilities use a common universe and sum to one within each group. Tied incomes stay together when defining household-weighted quintiles. Every replicate recomputes its cuts and denominators; resident quintiles use those same household-defined income groups.'),
        'uniform_bands': ('Simultaneous uncertainty over event states', f'For each state and contrast, delta is the replicate-minus-main 80-vector. Covariance across two states or contrasts is (4/80) times their delta inner product. One shared Gaussian direction G gives E=sqrt(4/80) delta dot G. Studentization divides by the state-specific SDR SE, and the supremum covers all states and all six contrasts. The common critical {u["critical"]:.5f} exceeds the pointwise critical {u["pointwise_critical"]:.5f}; that widening removes otherwise pointwise directional claims. The Gaussian process is known conditional on these observed directions; its applicability to sampling error remains an SDR/Gaussian approximation.'),
        'domain': ('Coverage and full domain conclusions', f'The numerical arrangement has {cert["unique_positive_curves"]:,} distinct positive curves, {cert["relevant_curves"]} relevant curves, {cert["pair_crossing_events"]:,} in-domain pair intersections and {cert["budget_boundary_events"]} budget-boundary events. The complete {len(cert["critical_alphas"]):,}-alpha numerical set is supplied. Initial prefixes and local adjacent exchanges produce {cert["distinct_states"]:,} distinct strict-event states. Permanent ties move together and equality is unburdened. Internal order maintenance also handles intersections outside the budget rectangle. The displayed raster is illustrative only; every extremum and Gaussian maximum uses the full event enumeration.'),
        'max_process': ('Dependence and calibration accuracy', f'The supplied 2048 x 80 Gaussian bank is SIMULATED CALIBRATION ONLY and is not Census observations. Each row is used jointly over every state, pair and view, preserving covariance rather than multiplying independent marginal coverages. The empirical .95 quantile is ascending rank {z["mc"]["quantile_rank"]}; its Monte Carlo interval uses ranks {z["mc"]["quantile_ci_ranks"]}. The binomial tail-probability standard error is {z["mc"]["tail_probability_se"]:.6f}, about {z["mc"]["tail_probability_se"]*100:.3f} percentage points. This MC interval concerns Gaussian quantile precision, not Census uncertainty. No zero-SE states occur in this sample; generally they are flagged and omitted from studentized calibration, without inferring zero actual sampling variation.')
    }
    for name in FIGURES:
        title, caption = captions[name]
        doc.add_page_break(); doc.add_heading(title, 1)
        doc.add_picture(str(out/'figures'/f'{name}.png'), width=Inches(7.05))
        doc.add_paragraph(caption, 'Caption')
        if name == 'uniform_bands':
            doc.add_paragraph('Simultaneous residual coverage supports choosing a policy parameter, group pair or orientation after inspecting the data within the stated domain. The reference uses six residual contrasts only. The ratio sign is an observed descriptive orientation, not a separately covered random process. A positive oriented residual lower bound would support residual direction against that observed sign; it would still not by itself establish joint confidence in both unknown ratio and residual signs.')
        if name == 'domain':
            doc.add_paragraph('Floating event geometry is checked rather than formally interval-certified. Narrow distinguishable cells are retained; ambiguous events must be declined. Full-domain directional claims concern this rectangle only. An endpoint envelope does not assert that every intermediate numerical value is attained, and no policy effect or causal poverty measure follows from these descriptive choices.')
    doc.add_page_break(); doc.add_heading('Extremum witnesses and interpretation', 1)
    rows = []
    for k in range(6):
        for how in ('minimum', 'maximum'):
            row = u['extrema']['estimate'][how][k]
            rows.append([SHORT_NAMES[k], how, f'{row["alpha"]:.6f}', f'{row["budget"]:,.2f}', f'{row["value"]*100:+.3f}'])
    _table(doc, ['Contrast', 'Extremum', 'Alpha', 'Annual B USD', 'Difference pp'], rows, [1.15, 1.2, 1.2, 1.9, 1.5])
    doc.add_paragraph('These are attained witnesses; other points with the same active pattern can attain the same extremum. All standard-error and band-endpoint witnesses are additionally retained in results.json. The residual budget ranks shortfall under an assumed equivalence scale; it is not a supplied poverty threshold or an estimate of housing-assistance effects.')
    doc.add_heading('Sources and inferential scope', 1)
    doc.add_paragraph('Census 2024 ACS PUMS dictionary and Accuracy of the PUMS, printed pages 12 and 13, define the adjustment scales and the SDR rule SE=sqrt((4/80) sum(replicate minus main)^2). We use the complete original DC records and retain all 80 synchronized household columns. The conditional Gaussian reference is a research extension, not a Census guarantee of finite-sample exact coverage. The empirical critical adds finite Monte Carlo error; covariance estimation, discrete domains, imputation and ACS design approximation remain distinct from that simulation error.')
    doc.add_paragraph('Harvard JCHS America s Rental Housing 2026, Figure 24 printed page 29 and Figure 25 printed page 30, anchor the shared axes, direct units, population comparisons, legends and source notes. Their national/time-series values and exclusion conventions are not transferred into DC estimates. Source https://www.jchs.harvard.edu/sites/default/files/reports/files/Harvard_JCHS_Americas_Rental_Housing_2026.pdf . Original Census links and hashes are retained in sources.json and run.json. The Gaussian innovation bank has its own explicit simulation provenance.')
    doc.save(out/'report.docx')


def _bundle(r, d, out):
    for name, obj in (('results', r), ('diagnostics', d)):
        (out/f'{name}.json').write_text(json.dumps(obj, indent=2, allow_nan=False), encoding='utf8')
    package = out/'ssle_factory'; package.mkdir(exist_ok=True)
    (package/'__init__.py').write_text('', encoding='utf8')
    for name in ('housing_uniform.py', 'housing_uniform_analysis.py', 'housing_uniform_render.py',
                 'housing_figure_analysis.py', 'housing_continuum.py'):
        shutil.copyfile(Path(__file__).with_name(name), package/name)
    (out/'analysis.py').write_text('from ssle_factory.housing_uniform_analysis import main\nif __name__ == "__main__":\n    main()\n', encoding='utf8')
    versions = {'python': platform.python_version()}
    for package_name in ('numpy', 'scipy', 'pandas', 'matplotlib', 'CairoSVG', 'python-docx', 'Pillow'):
        try:
            versions[package_name] = importlib.metadata.version(package_name)
        except importlib.metadata.PackageNotFoundError:
            pass
    manifest = dict(source_sha256=d['source_sha256'], command=['python', 'analysis.py', 'MATERIALS_DIRECTORY', 'OUTPUT_DIRECTORY'],
        versions=versions, simulation_input='gaussian-calibration-only.npy is calibration-only, not Census observations',
        domain='All distinct observed event states, all six contrasts; floating event geometry',
        review_status='Local reference production only; no platform, model or Linux control score is implied')
    (out/'run.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')


def render(r, d, out, *, document=True):
    out = Path(out).resolve(); out.mkdir(parents=True, exist_ok=True)
    _figures(r, d, out)
    _bundle(r, d, out)
    if document:
        _report(r, d, out)
    return out


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--document-only', action='store_true')
    args = parser.parse_args()
    r = json.loads((args.output/'results.json').read_text(encoding='utf8'))
    d = json.loads((args.output/'diagnostics.json').read_text(encoding='utf8'))
    if args.document_only:
        _report(r, d, args.output)
        manifest_path = args.output/'run.json'
        manifest = json.loads(manifest_path.read_text(encoding='utf8'))
        manifest['document_runtime'] = dict(python=platform.python_version(),
            python_docx=importlib.metadata.version('python-docx'))
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf8')
    else:
        render(r, d, args.output)
