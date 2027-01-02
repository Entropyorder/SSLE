"""Trusted, evidence-only rendering for the supplementary capital-share audit.

No estimation, resampling, paper extraction or model calls occur here. The
renderer consumes the JSON-ready analysis/inference contracts and fails closed
on missing or inconsistent evidence before creating output files.
"""
from collections.abc import Mapping
from pathlib import Path

import numpy as np


FIGURES = ('pricing', 'identification', 'calibration')
CASES = tuple((g, h) for g in ('25sizebm', 'longreversal') for h in (4, 8))
BLUE, RUST, INK = '#225C79', '#B15C39', '#263440'


class IntegrationIssue(ValueError):
    """Required computed evidence is absent or contradicts its declared case."""


def _need(obj, path):
    value = obj
    for key in path.split('.'):
        if not isinstance(value, Mapping) or key not in value:
            raise IntegrationIssue(f'Missing required evidence: {path}')
        value = value[key]
    return value


def _number(value, path):
    if isinstance(value, bool) or not isinstance(value, (int, float, np.number)) or not np.isfinite(value):
        raise IntegrationIssue(f'{path}: expected finite computed number')
    return float(value)


def _array(value, shape, path):
    try:
        result = np.asarray(value, dtype=float)
    except (TypeError, ValueError) as exc:
        raise IntegrationIssue(f'{path}: invalid numeric array') from exc
    if result.shape != shape or not np.isfinite(result).all():
        raise IntegrationIssue(f'{path}: expected finite shape {shape}, got {result.shape}')
    return result


def _interval(value, path):
    interval = _array(value, (2,), path)
    if not 0 <= interval[0] <= interval[1] <= 1:
        raise IntegrationIssue(f'{path}: interval must be ordered in [0,1]')
    return interval


def _validate(results, diagnostics):
    if _need(results, 'schema') != 'ssle-capital-audit-v5':
        raise IntegrationIssue('results.schema: expected ssle-capital-audit-v5')
    if _need(diagnostics, 'schema') != 'ssle-capital-audit-diagnostics-v5':
        raise IntegrationIssue('diagnostics.schema: expected ssle-capital-audit-diagnostics-v5')
    baseline = _need(results, 'baseline')
    for field in ('workbook_sha256', 'units', 'conventions.exact_author_table_replication_verified'):
        _need(baseline, field)
    if baseline['conventions']['exact_author_table_replication_verified'] is not False:
        raise IntegrationIssue('Exact author replication is not verified by this renderer contract')
    rows = _need(diagnostics, 'cases')
    if not isinstance(rows, list) or len(rows) != 4:
        raise IntegrationIssue('diagnostics.cases: require exactly four cases')
    index = {}
    for row in rows:
        key = (_need(row, 'group'), _need(row, 'horizon'))
        if key not in CASES or key in index:
            raise IntegrationIssue(f'diagnostics.cases: unexpected/duplicate case {key}')
        index[key] = row
    prepared = []
    for group, h in CASES:
        b = _need(baseline, f'baselines.{group}.{h}')
        d = index[group, h]
        names = _need(b, 'asset_names')
        n_assets = len(names)
        beta = _array(_need(b, 'first_pass.beta'), (n_assets,), 'first_pass.beta')
        mean = _array(_need(b, 'pricing.mean_quarterly_excess_returns'), (n_assets,), 'pricing.mean_quarterly_excess_returns')
        fitted = _array(_need(b, 'pricing.fitted'), (n_assets,), 'pricing.fitted')
        if n_assets < 2 or len(set(names)) != n_assets:
            raise IntegrationIssue('asset_names: require distinct portfolio names')
        for key in ('first_pass_n', 'mean_return_n', 'mean_return_first', 'mean_return_last',
                    'first_window_origin', 'first_window_end', 'last_window_origin', 'last_window_end'):
            _need(b, f'effective_samples.{key}')
        for key in ('beta_mean', 'beta_centered_norm', 'common_beta_energy_fraction',
                    'largest_eigenvalue_to_largest_diagonal_ratio'):
            _number(_need(b, f'identification.{key}'), f'identification.{key}')
        if not np.isclose(b['identification']['beta_mean'], beta.mean()):
            raise IntegrationIssue('identification.beta_mean contradicts first_pass.beta')
        for field in ('r_squared', 'adjusted_r_squared', 'rmse'):
            _number(_need(b, f'pricing.{field}'), f'pricing.{field}')
        identified = _need(b, 'pricing.identified_numerically')
        for field in ('intercept', 'risk_price'):
            value = _need(b, f'pricing.{field}')
            if identified:
                _number(value, f'pricing.{field}')
            elif value is not None:
                raise IntegrationIssue('Rank-deficient pricing coefficients must be null')
        if identified and not np.allclose(fitted, b['pricing']['intercept'] + beta*b['pricing']['risk_price']):
            raise IntegrationIssue('pricing.fitted contradicts computed coefficients')
        hac = _need(b, 'uncertainty.hac')
        covariance = {_need(row, 'lag'): row for row in hac}
        for lag in (h, 2*h):
            if lag not in covariance:
                raise IntegrationIssue(f'uncertainty.hac: missing lag {lag}')
            _array(_need(covariance[lag], 'beta_covariance'), (n_assets, n_assets), 'beta_covariance')
        for field, block in (('inference', h), ('sensitivity', 2*h)):
            inf = _need(d, field)
            for key, expected in (('H', h), ('N', n_assets), ('n', b['effective_samples']['first_pass_n']), ('block', block)):
                if _need(inf, key) != expected:
                    raise IntegrationIssue(f'{group}/H={h}/{field}.{key}: inconsistent case')
            for key in ('seed', 'sampling', 'B', 'mc_confidence', 'pvalue_rule', 'mc_interval_target'):
                _need(inf, key)
            p = _number(_need(inf, 'pvalue'), f'{field}.pvalue')
            if not 0 <= p <= 1 or inf['B'] < 1:
                raise IntegrationIssue(f'{field}: invalid p-value or draw count')
            _interval(_need(inf, 'mc_interval'), f'{field}.mc_interval')
            obs = _need(inf, 'observed')
            for key in ('statistic', 'asymptotic_pvalue', 'df', 'rank', 'bandwidth'):
                _number(_need(obs, key), f'{field}.observed.{key}')
            if obs['df'] != n_assets-1 or obs['rank'] != n_assets-1 or obs['bandwidth'] != h:
                raise IntegrationIssue(f'{field}: incompatible contrast rank or HAC bandwidth')
            if not np.allclose(_array(_need(obs, 'beta'), beta.shape, 'observed.beta'), beta):
                raise IntegrationIssue(f'{field}: inference and baseline betas disagree')
            _array(_need(obs, 'theta'), (n_assets-1,), 'observed.theta')
            _array(_need(obs, 'cov'), (n_assets-1, n_assets-1), 'observed.cov')
        cal = _need(d, 'calibration')
        for key, expected in (('H', h), ('N', n_assets), ('n', b['effective_samples']['first_pass_n']), ('alpha', .05)):
            if _need(cal, key) != expected:
                raise IntegrationIssue(f'calibration.{key}: incompatible with empirical design / alpha=.05')
        for key in ('R', 'B', 'seed', 'mc_confidence', 'mechanism.name', 'mechanism.rho',
                    'mechanism.primitive_compounding_validated', 'mechanism.population_target_proof'):
            _need(cal, key)
        if cal['R'] < 1 or cal['B'] < 1:
            raise IntegrationIssue('calibration: positive R and B required')
        seen = set()
        for cell in _need(cal, 'cases'):
            scenario = _need(cell, 'scenario')
            c = _number(_need(cell, 'common_beta'), 'calibration.common_beta')
            block = _need(cell, 'block')
            key = (scenario, c, block)
            if scenario not in ('null', 'alternative') or block not in (h, 2*h) or key in seen:
                raise IntegrationIssue(f'calibration: unsupported/duplicate scenario {key}')
            seen.add(key)
            distance = _number(_need(cell, 'contrast_norm'), 'calibration.contrast_norm')
            if (scenario == 'null' and distance != 0) or (scenario == 'alternative' and distance <= 0):
                raise IntegrationIssue('calibration: scenario contradicts population contrast norm')
            for method in ('asymptotic', 'bootstrap'):
                count = _need(cell, f'{method}.rejection_count')
                rate = _number(_need(cell, f'{method}.rate'), f'{method}.rate')
                _interval(_need(cell, f'{method}.mc_interval'), f'{method}.mc_interval')
                if not 0 <= count <= cal['R'] or not np.isclose(rate, count/cal['R']):
                    raise IntegrationIssue('calibration: rate contradicts rejection_count/R')
        for block in (h, 2*h):
            cells = [x for x in cal['cases'] if x['block'] == block]
            if not (any(x['scenario'] == 'null' and x['common_beta'] == 0 for x in cells)
                    and any(x['scenario'] == 'null' and x['common_beta'] != 0 for x in cells)
                    and any(x['scenario'] == 'alternative' for x in cells)):
                raise IntegrationIssue('calibration: require zero/common-nonzero null and power at H and 2H')
        prepared.append((group, h, b, d, beta, mean, fitted, covariance[h]))
    return baseline, prepared


def _title(group, h):
    return f'{"Size / book-to-market" if group == "25sizebm" else "Long-term reversal"} · H = {h}'


def _fmt(value, digits=4):
    return f'{value:.{digits}f}'


def _ci(interval):
    return f'[{interval[0]:.3f}, {interval[1]:.3f}]'


def _decision(p):
    return 'rejects common loadings' if p <= .05 else 'does not reject common loadings'


def _size_reading(cell):
    """Interpret calibration only at the resolution of its computed MC interval."""
    lo, hi = cell['bootstrap']['mc_interval']
    if lo > .05:
        reading = 'overrejects relative to .05 in this mechanism'
    elif hi < .05:
        reading = 'is conservative relative to .05 in this mechanism'
    else:
        reading = 'does not resolve deviation from .05 at this MC precision'
    return f'At c={cell["common_beta"]:g}, the bootstrap {reading}'


def _save(fig, directory, name, plt):
    fig.savefig(directory / f'{name}.svg')
    fig.savefig(directory / f'{name}.png', dpi=190)
    plt.close(fig)


def _charts(rows, directory):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    style = {'font.family': 'DejaVu Sans', 'font.size': 9, 'svg.fonttype': 'none',
             'axes.spines.top': False, 'axes.spines.right': False,
             'axes.labelcolor': INK, 'text.color': INK, 'figure.facecolor': 'white',
             'axes.titleweight': 'bold', 'axes.titlesize': 10, 'legend.frameon': False}
    with plt.rc_context(style):
        fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.6), layout='constrained')
        for ax, (g, h, b, d, beta, mean, fitted, cov) in zip(axes.flat, rows):
            order = np.argsort(beta)
            ax.scatter(beta, 100*mean, color=BLUE, s=26, zorder=3, label='Observed one-quarter means')
            ax.plot(beta[order], 100*fitted[order], color=RUST, lw=1.8, label='Second-pass OLS fit')
            # Fixed portfolio labels identify points; no post-hoc selection of extremes.
            for i in dict.fromkeys((0, len(beta)-1)):
                ax.annotate(b['asset_names'][i], (beta[i], 100*mean[i]), xytext=(4, 5),
                            textcoords='offset points', fontsize=7)
            ax.set(title=_title(g, h), xlabel='H-quarter capital-share beta',
                   ylabel='Mean quarterly excess return (pp)')
            ax.grid(alpha=.18)
            ax.text(.03, .96, f'R² = {b["pricing"]["r_squared"]:.3f}\n'
                    f'n long = {b["effective_samples"]["first_pass_n"]}; T short = {b["effective_samples"]["mean_return_n"]}',
                    transform=ax.transAxes, va='top', fontsize=8,
                    bbox={'facecolor': 'white', 'edgecolor': 'none', 'alpha': .85})
        axes.flat[0].legend(loc='lower right', fontsize=7)
        fig.suptitle('Pricing fit | long-horizon exposures, one-quarter expected returns', fontsize=14)
        _save(fig, directory, 'pricing', plt)

        fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.8), layout='constrained')
        for ax, (g, h, b, d, beta, mean, fitted, cov) in zip(axes.flat, rows):
            center = np.eye(len(beta))-np.ones((len(beta), len(beta)))/len(beta)
            V = center @ np.asarray(cov['beta_covariance']) @ center
            se = np.sqrt(np.maximum(np.diag(V), 0))
            x = np.arange(1, len(beta)+1)
            ax.axhline(0, color=INK, lw=.8)
            ax.errorbar(x, beta-beta.mean(), yerr=se, fmt='o', ms=3, lw=.9,
                        color=BLUE, ecolor='#9CB7C6', capsize=2)
            inf, alt = d['inference'], d['sensitivity']
            text = (f'Common β̄ = {beta.mean():.3f}; common energy = {b["identification"]["common_beta_energy_fraction"]:.1%}\n'
                    f'Joint p: χ² {"<.001" if inf["observed"]["asymptotic_pvalue"]<.001 else format(inf["observed"]["asymptotic_pvalue"], ".3f")} | M=H {inf["pvalue"]:.3f} | M=2H {alt["pvalue"]:.3f}')
            ax.set_title(_title(g, h), loc='left')
            ax.text(.02, .98, text, transform=ax.transAxes, va='top', fontsize=7.4,
                    bbox={'facecolor': 'white', 'edgecolor': 'none', 'alpha': .92})
            ax.margins(y=.45)
            ax.set(xlabel='Portfolio index (source column order)', ylabel='βᵢ − β̄, ±1 joint-HAC marginal SE')
            ax.grid(axis='y', alpha=.18)
        fig.suptitle('Identification | common component versus centered beta dispersion', fontsize=14)
        _save(fig, directory, 'identification', plt)

        fig, axes = plt.subplots(2, 2, figsize=(11.2, 8), layout='constrained')
        for ax, (g, h, b, d, *_) in zip(axes.flat, rows):
            cal = d['calibration']
            cells = sorted(cal['cases'], key=lambda c: (c['scenario'] != 'null', c['common_beta'], c['block']))
            labels = []
            for x, cell in enumerate(cells):
                label = f'Null c={cell["common_beta"]:g}' if cell['scenario'] == 'null' else f'Power ‖Cβ‖={cell["contrast_norm"]:g}'
                labels.append(f'{label}\nM={cell["block"]}')
                for method, shift, color in (('asymptotic', -.12, RUST), ('bootstrap', .12, BLUE)):
                    rate, bounds = cell[method]['rate'], cell[method]['mc_interval']
                    ax.vlines(x+shift, bounds[0], bounds[1], color=color, lw=1.5)
                    ax.scatter([x+shift], [rate], color=color, s=22,
                               label=method.capitalize() if x == 0 else None, zorder=3)
            ax.axhline(.05, color=INK, ls='--', lw=.9, label='Nominal α = .05')
            ax.set_xticks(range(len(cells)), labels, rotation=30, ha='right', fontsize=7)
            ax.set(ylim=(-.02, 1.04), ylabel='Rejection rate; binomial MC interval',
                   title=_title(g, h)+f'\nR={cal["R"]}; inner B={cal["B"]}; MC confidence {cal["mc_confidence"]:.0%}')
            ax.grid(axis='y', alpha=.18)
        axes.flat[0].legend(loc='center left', fontsize=7)
        fig.suptitle('Calibration | simulated known-null size and known-alternative power', fontsize=14)
        _save(fig, directory, 'calibration', plt)


def _table(doc, headers, rows, widths):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor

    table = doc.add_table(rows=1, cols=len(headers))
    table.autofit = False
    for column, width in zip(table.columns, widths):
        column.width = Inches(width)
    for cell, label in zip(table.rows[0].cells, headers):
        cell.text = label
    repeat = OxmlElement('w:tblHeader')
    table.rows[0]._tr.get_or_add_trPr().append(repeat)
    for values in rows:
        for cell, value in zip(table.add_row().cells, values):
            cell.text = str(value)
    for i, row in enumerate(table.rows):
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for cell, width in zip(row.cells, widths):
            cell.width = Inches(width)
            tcpr = cell._tc.get_or_add_tcPr()
            shade = OxmlElement('w:shd')
            shade.set(qn('w:fill'), '225C79' if i == 0 else ('EFF4F7' if i % 2 else 'FFFFFF'))
            tcpr.append(shade)
            margins = OxmlElement('w:tcMar')
            for side in ('top', 'bottom', 'left', 'right'):
                element = OxmlElement(f'w:{side}')
                element.set(qn('w:w'), '65')
                element.set(qn('w:type'), 'dxa')
                margins.append(element)
            tcpr.append(margins)
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.keep_with_next = False
                for run in p.runs:
                    run.font.size = Pt(8)
                    if i == 0:
                        run.bold = True
                        run.font.color.rgb = RGBColor(255, 255, 255)
    return table


def _report(baseline, rows, out):
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor

    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = section.bottom_margin = Inches(.62)
    section.left_margin = section.right_margin = Inches(.7)
    normal = doc.styles['Normal']
    normal.font.name, normal.font.size = 'Calibri', Pt(8.5)
    normal.paragraph_format.space_after = Pt(3)
    normal.paragraph_format.line_spacing = 1.0
    for name in ('Title', 'Heading 1', 'Heading 2'):
        doc.styles[name].font.name = 'Calibri'
        doc.styles[name].font.color.rgb = RGBColor.from_string('263440')
    doc.styles['Title'].font.size = Pt(23)
    doc.styles['Heading 1'].font.size = Pt(15)
    doc.styles['Heading 2'].font.size = Pt(11)
    footer = section.footer.paragraphs[0]
    footer.add_run('Capital-share evidence audit  |  Independent reconstruction     ')
    field = OxmlElement('w:fldSimple')
    field.set(qn('w:instr'), 'PAGE')
    footer._p.append(field)
    for run in footer.runs:
        run.font.size = Pt(8)

    def paragraph(text, style=None):
        return doc.add_paragraph(text, style)

    def page(title, *, new_page=True):
        p = doc.add_paragraph(title, 'Heading 1')
        p.paragraph_format.page_break_before = new_page

    def image(name):
        doc.add_picture(str(out/'figures'/f'{name}.png'), width=Inches(7.1))

    paragraph('Capital-share risk compensation', 'Title')
    paragraph('Supplementary research audit | 1963Q3–2013Q4 | Four group–horizon cases')
    paragraph('Claim, computed evidence and citation judgment', 'Heading 2')
    evidence = []
    for g, h, b, d, *_ in rows:
        p, s = d['inference']['pvalue'], d['sensitivity']['pvalue']
        pricing = b['pricing']
        price = f'λ={100*pricing["risk_price"]:.3f} pp' if pricing['identified_numerically'] else 'λ not unique (numerical rank loss)'
        judgment = ('Evidence of heterogeneous exposures; price uncertainty still requires validation.' if p <= .05
                    else 'Common exposures remain compatible; this does not establish zero economic compensation.')
        evidence.append((f'{g}\nH={h}',
                         f'{price}; R²={pricing["r_squared"]:.3f}. Joint p={p:.4f}; M=2H p={s:.4f}.',
                         judgment))
    _table(doc, ['Case / claim', 'Independent computed evidence', 'Conclusion, source and prospective repair'], evidence, [.85, 2.05, 4.2])
    paragraph('The estimates reconstruct a two-pass projection with a free zero-beta rate. '
              'A good cross-sectional fit is descriptive evidence for the original pricing relation; '
              'the joint contrast test addresses whether its slope is separable from the intercept. '
              'No exact author-table replication has been verified. Published results are source evidence, not values substituted into this run.')
    paragraph('Sources: original PDF p.19, eq.10; reappraisal PDF pp.5–7, 12–14. '
              'Next: validate an H-specific price confidence procedure and a wider set of dependent DGPs for each case.')
    paragraph('Reading key: all cited pages are physical PDF pages starting at 1. “Original” is the supplied '
              'Lettau–Ludvigson–Ma working paper; “appendix” is its supplied journal internet appendix; '
              '“reappraisal” is the supplied Gospodinov–Robotti paper. Printed-page offsets differ.')

    page('1  |  Long-horizon exposures and quarterly pricing')
    image('pricing')
    _table(doc, ['Case', 'a (pp)', 'λ (pp / β)', 'R² / adj. R²', 'RMSE (pp)', 'n long / T short'],
           [(f'{g}, H={h}', *([_fmt(100*b['pricing'][k], 4) for k in ('intercept', 'risk_price')]
                              if b['pricing']['identified_numerically'] else ['Not unique', 'Not unique']),
             f'{b["pricing"]["r_squared"]:.4f} / {b["pricing"]["adjusted_r_squared"]:.4f}',
             _fmt(100*b['pricing']['rmse'], 4), f'{b["effective_samples"]["first_pass_n"]} / {b["effective_samples"]["mean_return_n"]}')
            for g, h, b, *_ in rows], [1.2, .8, .9, 1.3, 1.0, 1.9])
    paragraph('Pricing relation and its interpretation', 'Heading 2')
    paragraph('The original PDF p.19, eq.(10), relates H-period beta to one-quarter mean excess return; '
              'original PDF pp.20–21 defines the fit measures. Fit alone cannot establish an economically '
              'compensated risk. Next: test maintained pricing restrictions and validate generated-beta '
              'price uncertainty separately for each group and horizon.')
    pricing_readings = []
    for g, h, b, d, *_ in rows:
        pr = b['pricing']
        coefficient = (f'a={100*pr["intercept"]:.4f} pp and λ={100*pr["risk_price"]:.4f} pp per beta'
                       if pr['identified_numerically'] else 'a and λ not separately unique numerically')
        stable = (d['inference']['pvalue'] <= .05) == (d['sensitivity']['pvalue'] <= .05)
        pricing_readings.append((f'{g}, H={h}',
            f'{coefficient}; R²={pr["r_squared"]:.4f}, adjusted {pr["adjusted_r_squared"]:.4f}; '
            f'RMSE={100*pr["rmse"]:.4f} pp. Joint p={d["inference"]["pvalue"]:.4f} '
            f'{_decision(d["inference"]["pvalue"])}; M=2H p={d["sensitivity"]["pvalue"]:.4f} '
            f'{"preserves" if stable else "changes"} the .05 decision.'))
    _table(doc, ['Case', 'Conditional pricing reading / block sensitivity'], pricing_readings, [1.2, 5.9])

    page('2  |  Joint identification, common variation and sensitivity')
    image('identification')
    paragraph('What the rank diagnosis establishes', 'Heading 2')
    paragraph('Reappraisal PDF p.5 and Appendix A, PDF pp.12–14, require β=c1 with unrestricted c, '
              'including common nonzero loadings; β=0 is only a subset. The plotted ±1 SE bands are marginal '
              'descriptions, not a joint rank test. Nonrejection is not proof of rank failure or zero economic '
              'premium; rejection does not certify regular price intervals (reappraisal PDF pp.6–7). '
              'Next: investigate additional dependence mechanisms and identification-robust price inference at each H.')
    rank_readings = []
    for g, h, b, d, *_ in rows:
        inf, alt = d['inference'], d['sensitivity']
        stable = (inf['pvalue'] <= .05) == (alt['pvalue'] <= .05)
        rank_readings.append((f'{g}, H={h}',
                  f'The unrestricted common beta is {b["identification"]["beta_mean"]:.4f}, '
                  f'with common-component energy {b["identification"]["common_beta_energy_fraction"]:.2%}. '
                  f'Centered norm={b["identification"]["beta_centered_norm"]:.3f}; '
                  f'eig / max diag={b["identification"]["largest_eigenvalue_to_largest_diagonal_ratio"]:.3f}. '
                  f'The joint W={inf["observed"]["statistic"]:.3f} on {inf["observed"]["df"]} contrasts '
                  f'gives block-bootstrap p={inf["pvalue"]:.4f} (MC interval {_ci(inf["mc_interval"])}); '
                  f'block 2H gives p={alt["pvalue"]:.4f} (MC interval {_ci(alt["mc_interval"])}), '
                  f'so the .05 decision {"is stable" if stable else "changes"}. '
                  f'The primary diagnostic {_decision(inf["pvalue"])}.'))
    _table(doc, ['Case', 'Joint rank evidence / block sensitivity'], rank_readings, [1.2, 5.9])

    page('3  |  Known-mechanism operating characteristics')
    image('calibration')
    paragraph('Size, power and scope of the evidence', 'Heading 2')
    paragraph('At α=.05, compare empirical nonrejection with the measured ability to detect the stated '
              'alternative. Reappraisal PDF p.21, Table A.I, motivates comparing asymptotic size with '
              'bootstrap size; its published rejection rates are not this run’s calibration. The Gaussian '
              'H-period MA(H−1) experiment has analytically known common-zero, common-nonzero and noncommon '
              'betas, but does not validate primitive monthly compounding or uniform validity. '
              'Next: expand outer repetitions and add primitive-return DGPs with verified H-period targets '
              'and alternative serial/cross-asset dependence. The complete ledger below retains both methods '
              'and M=H / 2H, including every binomial MC interval.')
    calibration_readings = []
    for g, h, b, d, *_ in rows:
        cal = d['calibration']
        nulls = [x for x in cal['cases'] if x['scenario'] == 'null' and x['block'] == h]
        powers = [x for x in cal['cases'] if x['scenario'] == 'alternative' and x['block'] == h]
        size = '; '.join(f'c={x["common_beta"]:g}: {x["bootstrap"]["rate"]:.3f} '
                         f'{_ci(x["bootstrap"]["mc_interval"])}' for x in nulls)
        power = '; '.join(f'‖Cβ‖={x["contrast_norm"]:g}: bootstrap power {x["bootstrap"]["rate"]:.3f} '
                          f'{_ci(x["bootstrap"]["mc_interval"])}' for x in powers)
        unresolved = [x for x in nulls if x['bootstrap']['mc_interval'][0] <= .05 <= x['bootstrap']['mc_interval'][1]]
        reading = ('Neither null MC interval resolves deviation from .05' if len(unresolved) == len(nulls)
                   else '; '.join(_size_reading(x) for x in nulls))
        misses = '; '.join(f'at contrast norm {x["contrast_norm"]:g}, '
                           f'{cal["R"]-x["bootstrap"]["rejection_count"]}/{cal["R"]} '
                           'known-alternative repetitions do not reject' for x in powers)
        sensitivity = '; '.join(
            f'{"null c="+format(x["common_beta"], "g") if x["scenario"] == "null" else "power ‖Cβ‖="+format(x["contrast_norm"], "g")}: '
            f'{x["bootstrap"]["rate"]:.3f} {_ci(x["bootstrap"]["mc_interval"])}'
            for x in cal['cases'] if x['block'] == 2*h)
        calibration_readings.append((f'{g}, H={h}',
                  f'n={cal["n"]}, N={cal["N"]}, R={cal["R"]}, B={cal["B"]}: '
                  f'M=H bootstrap null rates: {size}; {power}. '
                  f'{reading}; {misses}. M=2H bootstrap: {sensitivity}.'))
    _table(doc, ['Case', 'Known-target size / power and tuning sensitivity'], calibration_readings, [1.2, 5.9])

    page('4  |  Numerical calibration ledger and reproducibility', new_page=False)
    _table(doc, ['Case / M', 'Target', 'χ² count/R; rate [MC interval]', 'Bootstrap count/R; rate [MC interval]'],
           [(f'{g}, H={h}\nM={x["block"]}',
             f'Null c={x["common_beta"]:g}' if x['scenario'] == 'null' else f'Power ‖Cβ‖={x["contrast_norm"]:g}',
             f'{x["asymptotic"]["rejection_count"]}/{d["calibration"]["R"]}; {x["asymptotic"]["rate"]:.3f} {_ci(x["asymptotic"]["mc_interval"])}',
             f'{x["bootstrap"]["rejection_count"]}/{d["calibration"]["R"]}; {x["bootstrap"]["rate"]:.3f} {_ci(x["bootstrap"]["mc_interval"])}')
            for g, h, b, d, *_ in rows for x in d['calibration']['cases']], [1.1, 1.15, 2.425, 2.425])
    paragraph('Random configuration (replay seeds remain in diagnostics.json)', 'Heading 2')
    _table(doc, ['Case', 'Primary B / seed', '2H B / seed', 'Calibration R / B / seed'],
           [(f'{g}, H={h}', f'{d["inference"]["B"]} / {d["inference"]["seed"]}',
             f'{d["sensitivity"]["B"]} / {d["sensitivity"]["seed"]}',
             f'{d["calibration"]["R"]} / {d["calibration"]["B"]} / {d["calibration"]["seed"]}')
            for g, h, b, d, *_ in rows], [1.3, 1.5, 1.5, 2.8])

    page('5  |  Samples, units, source map and research repairs', new_page=False)
    _table(doc, ['Case', 'First-pass origins', 'First-pass ends', 'n / quarterly-mean sample'],
           [(f'{g}, H={h}', f'{b["effective_samples"]["first_window_origin"]} to {b["effective_samples"]["last_window_origin"]}',
             f'{b["effective_samples"]["first_window_end"]} to {b["effective_samples"]["last_window_end"]}',
             f'{b["effective_samples"]["first_pass_n"]} / {b["effective_samples"]["mean_return_n"]}, '
             f'{b["effective_samples"]["mean_return_first"]}–{b["effective_samples"]["mean_return_last"]}')
            for g, h, b, *_ in rows], [1.25, 1.65, 1.65, 2.55])
    paragraph('Construction and units', 'Heading 2')
    paragraph('Workbook Description labels portfolio Rp and labor share LS in percentage points: r=Rp/100 and '
              'KS=1−LS/100. RF wording says “percent,” but its worked formula uses '
              '(1+RFJan)(1+RFFeb)(1+RFMar), without /100; the reference follows this operational formula '
              'and leaves RF unchanged. Compound each calendar quarter’s three monthly gross returns '
              '(appendix PDF p.2, section I.C). Then Rᵉᵢ,H=∏(1+rᵢ,q)−∏(1+rfq), '
              'fH=KS(end)/KS(origin)−1. It is neither a product of excess returns nor log growth '
              '(original PDF p.16, eq.7 and footnote 13). First-pass betas use these same H-period windows; '
              'the second pass uses all in-scope one-quarter excess-return means '
              '(original PDF p.19, eq.10; appendix PDF pp.14–15, IA5). Returns, a, λ and RMSE are displayed '
              'in quarterly percentage points where labelled; beta is decimal H-return per unit decimal capital-share growth. No annualization.')
    paragraph('Overlap and uncertainty', 'Heading 2')
    paragraph('Overlapping row counts are not independent sample sizes. Centered beta bars use the full-calendar '
              'joint delta-HAC beta covariance at lag H, projected by I−11′/N. Cross-asset covariance is retained; '
              'the leading-eigenvalue / maximum-diagonal ratio is descriptive, not a critical value '
              '(reappraisal PDF p.7, footnote 10). The rank statistic instead uses contrast-space LRV V '
              'with W=nθ′V⁻¹θ. The restricted bootstrap resamples shared complete factor/contrast-return rows '
              'and reestimates slopes and HAC covariance, using Bartlett weights 1−j/(H+1). '
              'Its aggregated-observation approximation is motivated by reappraisal PDF pp.12–14; '
              'the declared circular-block implementation and finite-B add-one p rule are independent choices. '
              'Doubling M leaves the HAC bandwidth H fixed; it is a tuning sensitivity, not proof of calibration.')
    configurations = {}
    for g, h, b, d, *_ in rows:
        description = (f'{d["inference"]["sampling"]}; p rule {d["inference"]["pvalue_rule"]}. '
                  f'The {d["inference"]["mc_confidence"]:.0%} p MC interval targets '
                  f'{d["inference"]["mc_interval_target"]}. Calibration: {d["calibration"]["mechanism"]["name"]}, '
                  f'ρ={d["calibration"]["mechanism"]["rho"]:g}; '
                  f'{d["calibration"]["mechanism"]["population_target_proof"]}.')
        configurations.setdefault(description, []).append(f'{g}, H={h}')
    for description, labels in configurations.items():
        paragraph('; '.join(labels)+': '+description)
    paragraph('Provenance and prospective use', 'Heading 2')
    paragraph('Workbook SHA256: '+str(baseline['workbook_sha256']))
    paragraph('This independent reconstruction retains every complete H-return window inside the nominal history '
              'and uses the preceding supplied capital-share quarter as its origin. The finite-sample convention '
              'is explicit rather than asserted to recover author indexing (original PDF p.8 sample statement). '
              'Capital-share quarter assignments are ex-post measurements, not a real-time investment rule. '
              'The original pricing interpretation, joint-rank criticism and this run’s independent evidence '
              'must be cited separately. Before a stronger compensation claim, repair the relevant case with '
              'validated H-specific price inference and explicit treatment of pricing errors; before extrapolating '
              'a rank result, extend known-target calibration beyond this MA mechanism. Reappraisal PDF pp.6–7 '
              'distinguishes weak identification from no economic value; appendix PDF p.18, section V.B, '
              'and p.25, Table IA.VII, combines common H=1 beta with λ=0 and is not a general H=4/8 rank or price-coverage validation.')
    doc.save(out/'report.docx')


def render(results, diagnostics, out):
    """Write report.docx and three SVG/PNG pairs; return their stable paths.

    ``results`` and ``diagnostics`` must be decoded JSON objects. The trusted
    inference objects are those returned by capital_inference.infer/calibrate.
    This is a renderer, not a substitute for numerical artifact verification.
    """
    baseline, rows = _validate(results, diagnostics)
    out = Path(out)
    directory = out/'figures'
    directory.mkdir(parents=True, exist_ok=True)
    _charts(rows, directory)
    _report(baseline, rows, out)
    return {'report': str(out/'report.docx'),
            'figures': {name: {ext: str(directory/f'{name}.{ext}') for ext in ('svg', 'png')}
                        for name in FIGURES}}
