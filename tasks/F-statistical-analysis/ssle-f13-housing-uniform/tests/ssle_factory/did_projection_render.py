"""Bounded scientific rendering of certified fixed-cohort joint projections.

No estimation, source downloading or portable-entry creation takes place here.
The caller owns analysis.py and the portable reference bundle.
"""
from pathlib import Path
import csv
import hashlib
import importlib.metadata
import json
import platform
import sys

import numpy as np

from . import did_projection as core

FIGURES = ('support', 'dynamics', 'geometry', 'sensitivity', 'evidence')
TARGETS = ('average', 'first', 'second')
LABELS = {'average': 'Two-period average', 'first': 'First post period',
          'second': 'Second post period'}
BLUE, ORANGE, GREY = '#176578', '#b45b35', '#64727d'
SCOPE = ('Conservative projection of one 95% four-dimensional joint normal ellipsoid '
         'under RM or SD restrictions. This is not an optimal HonestDiD interval, '
         'a population identified set, sampling certainty, or a causal state-policy conclusion.')


def _json(value):
    return json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _validate(r, d):
    """Reject stale endpoint/certificate pairs before creating any output."""
    if r['schema'] != 'did-joint-projection-v1':
        raise ValueError('Unsupported projection schema')
    if (r['event_times'] != [-3, -2, 0, 1] or r['baseline_year'] != 2005
            or r['treated_cohort'] != 2006):
        raise ValueError('Expected the fixed 2006 target and 2005 normalization')
    b, v = np.asarray(r['beta']), np.asarray(r['covariance'])
    if b.shape != (4,) or v.shape != (4, 4) or not np.isfinite(v).all():
        raise ValueError('Four-dimensional finite moments required')
    from scipy.stats import chi2
    if not np.isclose(r['radius'], chi2.ppf(.95, 4), atol=1e-12, rtol=0):
        raise ValueError('Expected one 95% four-dimensional joint normal ellipsoid')
    count = 0
    for target in TARGETS:
        ordinary = r['ordinary'][target]
        contrast = np.asarray(ordinary['l'])
        mean = float(contrast @ b[2:])
        se = float(np.sqrt(contrast @ v[2:, 2:] @ contrast))
        if not np.allclose([ordinary['estimate'], ordinary['se'], *ordinary['ci95']],
                           [mean, se, mean-1.96*se, mean+1.96*se], atol=1e-12, rtol=0):
            raise ValueError('Ordinary contrast does not use full covariance')
        for family in ('rm', 'sd'):
            curve = r['curves'][target][family]
            xs, bounds = curve['parameters'], np.asarray(curve['bounds'])
            certs = d['certificates'][target][family]
            plugin = r['plugin'][target][family]
            if (not xs or xs[0] != 0 or np.any(np.diff(xs) <= 0)
                    or bounds.shape != (len(xs), 2) or not np.isfinite(bounds).all()
                    or np.any(bounds[:, 0] > bounds[:, 1]) or len(certs) != len(xs)
                    or plugin['parameters'] != xs or len(plugin['sets']) != len(xs)):
                raise ValueError('Invalid curve grid or bounds')
            for m, interval, cert, plug in zip(xs, bounds, certs, plugin['sets']):
                if (not core.verify_projection(cert, b, v, family, m,
                        radius=r['radius'], l=r['ordinary'][target]['l'])
                        or not np.allclose(interval, [cert['minimum'], cert['maximum']],
                                           atol=1e-10, rtol=0)):
                    raise ValueError('Curve endpoint disagrees with verified certificate')
                expected = core.identified_set(b, family, m, l=ordinary['l'])
                if ((expected is None) != (plug is None)
                        or (expected is not None and not np.allclose(expected, plug, atol=1e-12, rtol=0))):
                    raise ValueError('Plug-in diagnostic disagrees with the restriction geometry')
                count += 1
    return count


def _claim(r, family):
    curve = r['curves']['average'][family]
    included = [lo <= 0 <= hi for lo, hi in curve['bounds']]
    n = sum(included)
    start = ('includes zero; no positive certified robustness radius for sign exclusion'
             if included[0] else 'excludes zero')
    return (f"{family.upper()}: {n}/{len(included)} checked average intervals include zero. "
            f"At parameter {curve['parameters'][0]:g}, the interval {start}. "
            'Zero inclusion does not establish a zero effect. Results refer to the checked grid; '
            'no continuous breakdown threshold is located here.')


def _table(doc, headers, rows):
    from docx.shared import Pt
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = 'Light Shading Accent 1'
    table.autofit = False
    for cell, title in zip(table.rows[0].cells, headers):
        cell.text = title
    for row in rows:
        for cell, value in zip(table.add_row().cells, row):
            cell.text = str(value)
    for row in table.rows:
        pr = row._tr.get_or_add_trPr()
        pr.append(OxmlElement('w:cantSplit'))
        for cell in row.cells:
            cell.width = int(914400 * 7.1 / len(headers))
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(3)
                p.paragraph_format.space_before = Pt(3)
                for run in p.runs:
                    run.font.size = Pt(9)
    repeat = OxmlElement('w:tblHeader')
    repeat.set(qn('w:val'), 'true')
    table.rows[0]._tr.get_or_add_trPr().append(repeat)
    return table


def _report(r, d, out, count, versions):
    from docx import Document
    from docx.shared import Inches, Pt
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.top_margin = sec.bottom_margin = Inches(.6)
    sec.left_margin = sec.right_margin = Inches(.7)
    normal = doc.styles['Normal']
    normal.font.name, normal.font.size = 'Calibri', Pt(10)
    normal.paragraph_format.space_after = Pt(7)
    for name in ('Heading 1', 'Heading 2'):
        doc.styles[name].font.name = 'Calibri'
        doc.styles[name].font.size = Pt(17 if name == 'Heading 1' else 12)
    footer = sec.footer.paragraphs[0]
    footer.add_run('Fixed-cohort DID | Conditional research evidence                         ')
    field = OxmlElement('w:fldSimple'); field.set(qn('w:instr'), 'PAGE')
    footer._p.append(field)
    doc.add_heading('Trend restrictions and employment', 0)
    doc.add_paragraph('Fixed 2006 cohort | Original mpdta county panel | Research reference')
    doc.add_paragraph(SCOPE)
    audit = r['audit']; ordinary = r['ordinary']['average']
    doc.add_heading('Target and numerical summary', 1)
    _table(doc, ['Quantity', 'Value', 'Quantity', 'Value'], [
        ['Panel counties', audit['counties'], 'County-years', audit['rows']],
        ['Treated counties', len(d['treated_ids']), 'Comparison counties', len(d['control_ids'])],
        ['Average estimate', f"{ordinary['estimate']:.6f}", 'Average SE', f"{ordinary['se']:.6f}"],
        ['Ordinary 95% lower', f"{ordinary['ci95'][0]:.6f}", 'Ordinary 95% upper', f"{ordinary['ci95'][1]:.6f}"],
        ['Joint dimension', r['normal_calibration']['joint_rank'], 'Certified projections', count],
    ])
    doc.add_paragraph('The target is the equal-county contrast of 40 counties first treated in 2006 '
        'against the same 309 never-treated counties, using 2005 as the common reference. '
        'The stochastic vector is (beta[-3], beta[-2], beta[0], beta[1]); '
        'the normalized beta[-1]=0 is not an estimated observation. '
        'All effect and deviation values use natural-log employment counts.')
    for family in ('rm', 'sd'):
        doc.add_paragraph(_claim(r, family))
    doc.add_heading('Conditions that qualify every figure', 2)
    doc.add_paragraph('Covariance is the sum of group sample covariance matrices divided by their '
        'county counts. It permits within-county correlation over time and assumes independence '
        'between counties, conditional on the fixed groups. Only 40 counties are treated. '
        'State common shocks, interference and state-level policy dependence are unresolved; '
        'countyreal is not treated as a verified state mapping. Normal calibration is approximate.')

    def page(name, title, paragraphs, headers, rows):
        doc.add_page_break(); doc.add_heading(title, 1)
        doc.add_picture(str(out/'figures'/f'{name}.png'), width=Inches(7.1))
        for text in paragraphs:
            doc.add_paragraph(text)
        _table(doc, headers, rows)

    page('support', 'Data support and the fixed target', [
        'Only the 2006 cohort has at least two nonreference pre periods and two post periods '
        'in 2003–2007. The earlier and later cohorts cannot supply missing periods for this target. '
        'The reference period is shown separately and does not count as a second pre period.',
        'Full-population dynamic weights vary by event time; fixed-target weights do not. '
        'These are different estimands. Neither lpop weights nor the ever-treated flag are used '
        'as annual treatment status.'
    ], ['Cohort', 'Counties', 'Nonreference pre', 'Post'], [
        [z['cohort'], z['counties'], len(z['nonreference_pre']), len(z['post'])] for z in r['support']])
    v = np.asarray(r['covariance']); l = np.asarray(ordinary['l'])
    cross = float(2*l[0]*l[1]*v[2, 3])
    dec = r['decomposition']
    page('dynamics', 'Dynamic evidence and joint covariance', [
        f"From event 0 to 1 the full-population dynamic contrast changes by {dec['total']:+.6f}: "
        f"within-cohort change {dec['within']:+.6f} plus composition {dec['composition']:+.6f}. "
        'This decomposition uses the common event-1 cohort weights and is not the fixed-cohort effect path.',
        f"The average uses l=(0.5,0.5) and variance l′V_post l={ordinary['se']**2:.8f}; "
        f"its post cross-covariance contribution is {cross:.8f}. All pre–post cross blocks enter "
        'the projection. Averaging period SEs or interval endpoints would change the calculation. '
        'Pointwise 1.96-SE bars in panel A are reduced-form diagnostics, not the projected sets.'
    ], ['Event', 'Estimate', 'SE', 'Reference year'], [
        [e, f'{b:.6f}', f'{np.sqrt(v[i,i]):.6f}', r['baseline_year']]
        for i, (e, b) in enumerate(zip(r['event_times'], r['beta']))])
    geom_rows = []
    for family in ('rm', 'sd'):
        lo, hi = r['curves']['average'][family]['bounds'][0]
        geom_rows.append([family.upper()+'(0)', f'{lo:.6f}', f'{hi:.6f}',
                          'empty' if r['plugin']['average'][family]['sets'][0] is None else 'nonempty'])
    page('geometry', 'What the trend restrictions allow', [
        'RM bounds post adjacent increments by Mbar times B_pre=max(|p−q|,|p|). '
        'Mbar is dimensionless; RM(0) sets both post deviations to zero while allowing pre deviations. '
        'SD bounds all three second differences by M, in log points per year squared. '
        'SD(0) permits an exact linear deviation with nonzero slope. The plotted paths are feasible '
        'primal witnesses within endpoint tolerance inside the same estimated ellipsoid, not population paths.',
        'The SD plug-in diagnostic is empty when the empirical pre curvature exceeds M. '
        'This plug-in incompatibility can coexist with a nonempty projected confidence set. '
        'Empty plug-in sets imply neither zero effect nor rejection after joint estimation uncertainty.'
    ], ['Restriction', 'Projected lower', 'Projected upper', 'Plug-in set'], geom_rows)
    sensitivity_rows = []
    for family in ('rm', 'sd'):
        c = r['curves']['average'][family]
        for i in (0, len(c['parameters'])-1):
            lo, hi = c['bounds'][i]
            sensitivity_rows.append([family.upper(), f"{c['parameters'][i]:g}", f'{lo:.6f}', f'{hi:.6f}'])
    page('sensitivity', 'Projected sets across trend allowances', [
        'Columns use different targets and rows use different restriction units. Blue endpoints '
        'are the certified conservative joint-region projections. Orange marks show empirical '
        'plug-in identified sets, with empty sets marked at the bottom; grey lines show ordinary '
        'reduced-form 95% endpoints. Interpolating lines guide the eye between checked points.',
        'The average target is projected directly. It is not constructed by averaging the two '
        'single-period intervals. RM and SD cannot be ordered by matching their numerical parameters. '
        'The single joint ellipsoid supplies a common conditional normal-calibration coverage argument '
        'for its projections; the exact joint coverage is not established by counting curves.'
    ], ['Family', 'Parameter', 'Average lower', 'Average upper'], sensitivity_rows)
    diag_rows = []
    for family in ('rm', 'sd'):
        m = r['diagonal'][family]['parameter']
        c = r['curves']['average'][family]
        lo, hi = c['bounds'][c['parameters'].index(m)]
        dl, dh = r['diagonal'][family]['bounds']
        diag_rows.append([family.upper()+f'({m:g})', f'{hi-lo:.6f}', f'{dh-dl:.6f}', f'{dh-hi:+.6f}'])
    page('evidence', 'Evidence and inference limits', [
        _claim(r, 'rm'), _claim(r, 'sd'),
        'The diagonal-covariance comparison is deliberately invalid as inference for these data: '
        'it discards estimated dependence and is displayed only to diagnose its numerical consequences. '
        'Parameter grids are display ranges, not empirical confidence bounds on the correct restriction. '
        'Unit rescaling is an algebra check, not a scientific robustness assumption.'
    ], ['Case', 'Full width', 'Invalid diagonal width', 'Upper change'], diag_rows)
    doc.add_page_break(); doc.add_heading('Methods, sources and reproducibility', 1)
    doc.add_paragraph('Each endpoint is accompanied by primal and weak-dual witnesses. Before drawing, '
        'the renderer independently rechecks those certificates without optimization and compares them '
        'to the supplied curve values. Numerical tolerance is 2e−6 log points, as in the core verifier. '
        'The projection is an interval hull over all feasible branches. It is conservative relative '
        'to the supplied joint normal region; it does not implement the optimal HonestDiD procedure.')
    doc.add_paragraph(f"Joint squared radius: {r['radius']:.8f}. Under the supplied normal calibration, "
        f"the RM(0) scalar projection probability is {r['normal_calibration']['rm_zero_projected_probability']:.6f}, "
        'illustrating why a 95% joint region need not yield an exactly 95% scalar interval.')
    doc.add_heading('Source and rights notes', 2)
    doc.add_paragraph('Data: original did package mpdta, Callaway and Sant’Anna; supplied DESCRIPTION '
        'records version 2.5.1.906 and GPL-3. The supplied source-notes.md records fixed source commit '
        '9ead26b9d37c7f2bc202bebc4f5e8220ab7e8c13, original numeric values and row order, '
        'and the absence of a documented state crosswalk. The complete GPL text is supplied. '
        'Published text and figures remain copyright their respective owners. '
        'All five figures here are newly drawn from the supplied numerical evidence.')
    doc.add_paragraph('Method context: Rambachan and Roth (2023), A More Credible Approach to '
        'Parallel Trends, Review of Economic Studies 90(5), 2555–2591, DOI 10.1093/restud/rdad018. '
        'The supplied source notes identify sections 2.1–2.4 and Figures 1, 5 and 7 (pages 2574, 2585, '
        '2587) as conceptual anchors; their published estimates are not this data’s expected results. '
        'Paper figures and full text are not redistributed. The supplied HonestDiD MIT license '
        'does not license journal figures. This reference uses independent Python projection code, '
        'not an executed R/HonestDiD estimate.')
    doc.add_heading('Actual runtime', 2)
    _table(doc, ['Component', 'Version'], list(versions.items()))
    doc.add_paragraph('results.json and diagnostics.json preserve the input evidence; figure-audit.csv '
        'records plotted coordinates and units. run.json records actual runtime versions, source '
        'SHA-256 values, input and renderer hashes, and output hashes. Full hashes are kept in the '
        'machine-readable ledger to keep this report compact. analysis.py and portable entry creation '
        'belong to the primary builder; rendering never overwrites them.')
    doc.save(out/'report.docx')


def render(r, d, out):
    """Render five SVG/CairoPNG figures and a compact seven-page Word reference."""
    count = _validate(r, d)
    import matplotlib
    from matplotlib import pyplot as plt
    from matplotlib.colors import ListedColormap
    import cairosvg

    out = Path(out); figures = out/'figures'; figures.mkdir(parents=True, exist_ok=True)
    audit = []
    def record(fig, panel, series, x, y, units, source):
        for a, b in zip(x, y):
            audit.append([fig, panel, series, float(a), float(b), units, source])

    def base(title, rows=1, cols=2):
        fig, axes = plt.subplots(rows, cols, figsize=(13.4, 8.4 if rows > 1 else 6.0),
                                 squeeze=False)
        fig.suptitle(title, x=.045, y=.975, ha='left', fontsize=22, weight='bold')
        fig.subplots_adjust(left=.09, right=.96, top=.82, bottom=.19,
                            wspace=.36 if cols == 2 else .40, hspace=.65)
        for ax in axes.flat:
            ax.grid(axis='y', color='#e1e6e8', linewidth=.7)
            ax.set_axisbelow(True)
        return fig, axes.ravel()

    def save(fig, name, note):
        fig.text(.045, .065, note, fontsize=10, color=GREY, va='bottom')
        path = figures/f'{name}.svg'
        try:
            fig.savefig(path, format='svg', facecolor='white')
            cairosvg.svg2png(url=str(path), write_to=str(path.with_suffix('.png')),
                            output_width=2680)
        finally:
            plt.close(fig)

    style = {'font.family': 'DejaVu Sans', 'font.size': 11, 'axes.titlesize': 13,
             'axes.titleweight': 'bold', 'axes.spines.top': False,
             'axes.spines.right': False, 'svg.fonttype': 'none',
             'text.color': '#243d4b', 'axes.labelcolor': '#243d4b',
             'axes.edgecolor': '#a2afb5'}
    with matplotlib.rc_context(style):
        fig, ax = base('Data support and target composition')
        support = r['support']; years = r['audit']['years']
        matrix = np.array([[0 if e < -1 else 1 if e == -1 else 2 for e in s['events']]
                           for s in support])
        ax[0].pcolormesh(np.arange(len(years)+1)-.5, np.arange(len(support)+1)-.5,
                         matrix, cmap=ListedColormap(['#dbe9ed', '#e5d7bd', BLUE]),
                         vmin=0, vmax=2, shading='flat', rasterized=False)
        ax[0].invert_yaxis()
        for i, s in enumerate(support):
            for j, e in enumerate(s['events']):
                ax[0].text(j, i, f'e={e}', ha='center', va='center',
                           color='white' if e >= 0 else '#243d4b')
            record('support', 'A', f"cohort {s['cohort']} event", years, s['events'],
                   'event years', f'results.support[{i}].events')
        ax[0].set(xticks=range(len(years)), xticklabels=years, yticks=range(len(support)),
                  yticklabels=[f"{s['cohort']} / n={s['counties']}" for s in support],
                  title='A  Observed cohort support', xlabel='Calendar year')
        ax[0].grid(False)
        bottom = np.zeros(len(r['dynamic']))
        for i, s in enumerate(support):
            values = [z['weights'][z['cohorts'].index(s['cohort'])]
                      if s['cohort'] in z['cohorts'] else 0 for z in r['dynamic']]
            events = [z['event'] for z in r['dynamic']]
            ax[1].bar(events, values, bottom=bottom, color=[ORANGE, BLUE, '#849259'][i],
                      width=.65, label=str(s['cohort']))
            bottom += values
            record('support', 'B', f"cohort {s['cohort']} weight", events, values,
                   'county share', 'results.dynamic.weights')
        ax[1].set(title='B  Full-population dynamic weights', xlabel='Event time',
                  ylabel='Share of contributing treated counties', xticks=events, ylim=(0, 1.03))
        ax[1].legend(ncol=3, loc='upper center', bbox_to_anchor=(.5, 1.19), frameon=False)
        save(fig, 'support', 'Fixed target: 2006 cohort versus never-treated, 2005 reference.\n'
             'Light = nonreference pre; sand = reference; teal = post. Panel B is a different target.')

        fig, ax = base('Dynamic evidence and covariance')
        beta = np.asarray(r['beta']); v = np.asarray(r['covariance'])
        events = np.asarray(r['event_times'])
        se = np.sqrt(np.diag(v))
        ax[0].errorbar(events, beta, yerr=1.96*se, fmt='o-', capsize=4, color=BLUE,
                       label='Fixed 2006: pointwise 95%')
        ax[0].plot(-1, 0, 's', color=GREY, label='Normalized reference')
        dyn = r['dynamic']
        ax[0].plot([z['event'] for z in dyn], [z['estimate'] for z in dyn], 'D--',
                   color=ORANGE, label='Changing cohort mix (descriptive)')
        ax[0].axhline(0, color=GREY, lw=.8)
        ax[0].set(title='A  Fixed target and changing composition', xlabel='Event time',
                  ylabel='Reduced-form contrast (log employment)', xticks=range(-3, 4))
        ax[0].legend(frameon=False, fontsize=9, loc='lower left')
        for name, values in [('estimate', beta), ('95% lower', beta-1.96*se),
                             ('95% upper', beta+1.96*se)]:
            record('dynamics', 'A', name, events, values, 'log employment', 'results.beta / covariance')
        record('dynamics', 'A', 'reference', [-1], [0], 'normalized log employment', 'normalization')
        record('dynamics', 'A', 'changing cohort mix', [z['event'] for z in dyn],
               [z['estimate'] for z in dyn], 'log employment', 'results.dynamic.estimate')
        corr = v / np.outer(se, se)
        image = ax[1].pcolormesh(np.arange(5)-.5, np.arange(5)-.5, corr,
                                 vmin=-1, vmax=1, cmap='RdBu_r', rasterized=False)
        ax[1].invert_yaxis(); ax[1].set_aspect('equal')
        for i in range(4):
            for j in range(4):
                ax[1].text(j, i, f'{corr[i,j]:.2f}', ha='center', va='center',
                           color='white' if abs(corr[i,j]) > .65 else '#243d4b')
            record('dynamics', 'B', f'correlation row {events[i]}', events, corr[i],
                   'correlation', 'results.covariance normalized')
        ax[1].set(xticks=range(4), xticklabels=events, yticks=range(4), yticklabels=events,
                  title='B  Full four-dimensional correlation', xlabel='Event time', ylabel='Event time')
        ax[1].grid(False)
        colorbar = fig.colorbar(image, ax=ax[1], fraction=.045, pad=.04)
        colorbar.solids.set_rasterized(False)
        save(fig, 'dynamics', 'County-independent normal approximation; common reference induces covariance.\n'
             'Pre, post and cross blocks are retained. The reference is not a fifth random coefficient.')

        fig, ax = base('Zero allowances imply different paths')
        for i, family in enumerate(('rm', 'sd')):
            cert = d['certificates']['average'][family][0]
            if cert.get('method') == 'analytic_support_slice':
                z = cert['upper_point']
            else:
                branch = min(cert['branches'], key=lambda z: z['upper']['value'])
                z = branch['upper']['point']
            path = [z[0], z[1], 0, z[4], z[5]]
            ax[i].plot(range(-3, 2), path, 'o-', color=[BLUE, ORANGE][i], lw=2,
                       label='Upper-endpoint deviation witness')
            ax[i].axhline(0, lw=.8, color=GREY)
            ax[i].axvline(-.5, lw=.8, color=GREY, ls=':')
            ax[i].set(title=f"{chr(65+i)}  {family.upper()}(0)", xlabel='Event time',
                      ylabel='Deviation from parallel trends (log points)', xticks=range(-3, 2))
            record('geometry', chr(65+i), 'certified deviation witness', range(-3, 2), path,
                   'log employment', f'diagnostics.certificates.average.{family}[0].upper.point')
        save(fig, 'geometry', 'RM(0): zero post increments. SD(0): zero second differences, with a potentially nonzero slope.\n'
             'Upper-endpoint primal witnesses (within tolerance) vary moments inside the joint region; neither is a population estimate.')

        fig, ax = base('Sensitivity of projected effect sets', rows=2, cols=3)
        for row, family in enumerate(('rm', 'sd')):
            for col, target in enumerate(TARGETS):
                a = ax[row*3+col]; c = r['curves'][target][family]
                xs = np.asarray(c['parameters']); bounds = np.asarray(c['bounds'])
                a.fill_between(xs, bounds[:, 0], bounds[:, 1], color=BLUE, alpha=.13)
                for j, label in enumerate(('lower', 'upper')):
                    a.plot(xs, bounds[:, j], 'o-', ms=4, color=BLUE,
                           label='Joint projection' if j == 0 else None)
                    record('sensitivity', f'{family}/{target}', 'projection '+label, xs, bounds[:, j],
                           'log effect', f'results.curves.{target}.{family}.bounds')
                sets = r['plugin'][target][family]['sets']
                valid = np.array([z is not None for z in sets])
                for j, label in enumerate(('lower', 'upper')):
                    vals = [z[j] if z is not None else np.nan for z in sets]
                    a.plot(xs, vals, 's--', color=ORANGE, ms=3,
                           label='Plug-in diagnostic' if j == 0 else None)
                    record('sensitivity', f'{family}/{target}', 'plug-in '+label,
                           xs[valid], np.asarray(vals)[valid], 'log effect',
                           f'results.plugin.{target}.{family}.sets')
                for bound in r['ordinary'][target]['ci95']:
                    a.axhline(bound, color=GREY, ls=':', lw=1)
                record('sensitivity', f'{family}/{target}', 'ordinary lower', xs,
                       [r['ordinary'][target]['ci95'][0]]*len(xs), 'log contrast', 'results.ordinary.ci95')
                record('sensitivity', f'{family}/{target}', 'ordinary upper', xs,
                       [r['ordinary'][target]['ci95'][1]]*len(xs), 'log contrast', 'results.ordinary.ci95')
                if (~valid).any():
                    a.plot(xs[~valid], [.02]*sum(~valid), 'x', transform=a.get_xaxis_transform(),
                           color=ORANGE, clip_on=False)
                    record('sensitivity', f'{family}/{target}', 'plug-in empty flag', xs[~valid],
                           [1]*sum(~valid), 'indicator', 'results.plugin sets is None')
                a.axhline(0, color=GREY, lw=.7)
                a.set(title=f'{family.upper()} | {LABELS[target]}', ylabel='Log effect',
                      xlabel='Mbar (dimensionless)' if family == 'rm' else 'M (log points / year²)')
        ax[0].legend(frameon=False, fontsize=8, loc='upper left')
        save(fig, 'sensitivity', 'Blue: conservative joint projection. Orange: empirical plug-in set (× = empty). Grey dotted: ordinary 95%.\n'
             'Connected points are a display guide; only the marked parameters are certified.')

        fig, ax = base('What the checked evidence supports')
        labels, full, diagonal = [], [], []
        for family in ('rm', 'sd'):
            m = r['diagonal'][family]['parameter']; c = r['curves']['average'][family]
            bounds = c['bounds'][c['parameters'].index(m)]
            labels.append(f'{family.upper()}({m:g})'); full.append(bounds)
            diagonal.append(r['diagonal'][family]['bounds'])
        for i, (label, values, color, offset) in enumerate([
                ('Full covariance', full, BLUE, .08),
                ('Invalid diagonal diagnostic', diagonal, ORANGE, -.12)]):
            for j, (lo, hi) in enumerate(values):
                ax[0].plot([lo, hi], [j+offset]*2, '|-', color=color, lw=3, ms=12,
                           label=label if j == 0 else None)
                record('evidence', 'A', label+' '+labels[j], [j, j], [lo, hi],
                       'log effect', 'results.curves.average / results.diagonal')
        ax[0].axvline(0, lw=.8, color=GREY)
        ax[0].set(yticks=range(2), yticklabels=labels, ylim=(-.5, 1.6),
                  xlabel='Average effect (log points)', title='A  Dependence matters')
        ax[0].legend(frameon=False, fontsize=9, loc='upper left')
        categories, included, totals = [], [], []
        for target in TARGETS:
            for family in ('rm', 'sd'):
                bounds = r['curves'][target][family]['bounds']
                categories.append(f'{family.upper()} / {target}')
                included.append(sum(lo <= 0 <= hi for lo, hi in bounds)); totals.append(len(bounds))
        yy = np.arange(len(categories))
        ax[1].barh(yy, totals, color='#e4e9ec', label='Checked grid points')
        ax[1].barh(yy, included, color=BLUE, label='Interval includes zero')
        for i, (n, total) in enumerate(zip(included, totals)):
            ax[1].text(total+.1, i, f'{n}/{total}', va='center', fontsize=10)
        ax[1].set(yticks=yy, yticklabels=categories, xlim=(0, max(totals)+1.5),
                  xlabel='Number of checked parameters', title='B  Zero inclusion by target')
        ax[1].legend(frameon=False, fontsize=9, loc='upper center', bbox_to_anchor=(.5, 1.20))
        record('evidence', 'B', 'zero-including intervals', yy, included, 'grid count', 'results.curves bounds')
        record('evidence', 'B', 'checked parameters', yy, totals, 'grid count', 'results.curves parameters')
        save(fig, 'evidence', 'Diagonal covariance is deliberately INVALID as inference here; shown only as a numerical diagnostic.\n'
             'Zero inclusion is not evidence of zero effect. No continuous breakdown threshold or state-policy claim is established.')

    with (out/'figure-audit.csv').open('w', newline='', encoding='utf-8') as handle:
        writer = csv.writer(handle)
        writer.writerow(['figure', 'panel', 'series', 'x', 'value', 'units', 'provenance'])
        writer.writerows(audit)
    versions = {'python': platform.python_version()}
    for package in ('numpy', 'scipy', 'pandas', 'matplotlib', 'CairoSVG', 'python-docx', 'Pillow'):
        versions[package] = importlib.metadata.version(package)
    _report(r, d, out, count, versions)
    for name, value in [('results.json', r), ('diagnostics.json', d)]:
        (out/name).write_text(_json(value), encoding='utf-8')
    provenance = {
        'schema': 'did-projection-render-v1', 'command': [sys.executable, *sys.argv],
        'versions': versions, 'scope': SCOPE, 'certified_projections': count,
        'source_sha256': d['source_sha256'],
        'code_sha256': {p.name: _sha(p) for p in (
            Path(__file__), Path(core.__file__), Path(__file__).with_name('did_projection_analysis.py'))
            if p.is_file()},
        'output_sha256': {str(p.relative_to(out)): _sha(p) for p in
            [*(figures/f'{n}.{ext}' for n in FIGURES for ext in ('svg', 'png')),
             out/'report.docx', out/'figure-audit.csv', out/'results.json', out/'diagnostics.json']},
        'rasterizer': 'CairoSVG, directly rasterized from each corresponding SVG',
        'portable_entry_owner': 'primary reference builder; analysis.py is never written by render',
        'source_notes': 'did authors: data attribution and GPL-3; Rambachan and Roth (2023): method context; supplied source-notes.md',
    }
    (out/'run.json').write_text(_json(provenance), encoding='utf-8')
    return out
