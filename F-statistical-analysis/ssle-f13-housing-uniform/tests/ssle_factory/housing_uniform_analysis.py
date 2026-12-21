"""Real DC PUMS inputs, calibration-only innovations, and public summaries."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil

import numpy as np

from . import housing_figure_analysis as baseline
from . import housing_uniform as core

ROOT = Path(__file__).resolve().parents[1]/'runtime/materials/housing-uniform-20261113'
BANK_FILE = 'gaussian-calibration-only.npy'
SOURCE_FILES = ('csv_hdc.zip', 'csv_pdc.zip', 'psam_h11.csv', 'psam_p11.csv',
                'dictionary.txt', 'accuracy.pdf', 'accuracy.txt', 'sources.json',
                'source-anchor.md', 'anchor-figure24-page29.png')


def prepare_materials(destination=ROOT, original=baseline.ROOT):
    """Explicit local production step; original observations are copied verbatim."""
    root = Path(destination)
    root.mkdir(parents=True, exist_ok=True)
    for name in SOURCE_FILES:
        target = root/name
        source = Path(original)/name
        if target.exists() and target.read_bytes() != source.read_bytes():
            raise ValueError('Refusing to replace an existing different source: '+name)
        if not target.exists():
            shutil.copyfile(source, target)
    bank = root/BANK_FILE
    if not bank.exists():
        np.save(bank, np.random.default_rng(20261113).standard_normal((2048, 80)), allow_pickle=False)
    values = np.load(bank, allow_pickle=False)
    if values.shape != (2048, 80) or not np.isfinite(values).all():
        raise ValueError('Invalid public Gaussian calibration bank')
    metadata = dict(file=BANK_FILE, shape=[2048, 80], distribution='iid N(0,1)',
        role='SIMULATED GAUSSIAN CALIBRATION ONLY; NOT CENSUS OBSERVATIONS',
        generation='NumPy default_rng(20261113).standard_normal((2048,80)), saved as float64 NPY',
        columns='WGTP1 through WGTP80, synchronized across every state, group and view',
        rows='draw IDs 0 through 2047; one common direction for the whole process',
        sha256=hashlib.sha256(bank.read_bytes()).hexdigest(),
        inference='Known conditional Gaussian-reference process with estimated SDR covariance; '
                  'finite simulation quantile, not true finite-sample Census coverage')
    (root/'gaussian-calibration-only.json').write_text(json.dumps(metadata, indent=2), encoding='utf8')
    return root


def arrays(d):
    return (np.asarray(d['annual_income'])-d['annual_rent'],
            np.rint(np.asarray(d['sqrt_np'])**2), np.asarray(d['group']),
            np.asarray(d['weights']))


def ratio_vector(r):
    quantities = dict(zip(r['labels'], r['estimates']))
    return np.asarray([quantities[f'{view}|contrast|{a}-{b}|ratio']
                       for view in core.VIEWS for a, b in core.PAIRS])


def _display(v, n, g, w):
    """A display raster only. Never used for calibration, extrema or selection."""
    alphas, budgets = np.linspace(*core.ALPHA, 41), np.linspace(*core.BUDGET, 61)
    events = (v[None, None, :]/n[None, None, :]**alphas[:, None, None] < budgets[None, :, None])
    estimates = []
    for ww in (w, w*n[:, None]):
        rates = [events.reshape(-1, len(v))@np.where((g == k)[:, None], ww, 0)/ww[g == k].sum(axis=0)
                 for k in range(3)]
        estimates.extend(rates[a]-rates[b] for a, b in core.PAIRS)
    values = np.stack(estimates, axis=1)
    main = values[:, :, 0].reshape(len(alphas), len(budgets), 6)
    se = np.sqrt(.05*np.sum((values[:, :, 1:]-values[:, :, :1])**2, axis=2))
    return dict(role='Display raster only; not continuum coverage or calibration',
        alpha=alphas.tolist(), budget=budgets.tolist(), estimate=main.tolist(),
        se=se.reshape(len(alphas), len(budgets), 6).tolist())


def compute(materials=ROOT):
    r, d = baseline.compute(materials)
    v, n, g, w = arrays(d)
    arr = core.arrangement(v, n)
    values, denominators = core.state_estimates(arr, v, n, g, w)
    bank_path = Path(materials)/BANK_FILE
    bank = np.load(bank_path, allow_pickle=False)
    if bank.shape != (2048, 80):
        raise ValueError('Use the supplied public 2048 x 80 calibration-only bank')
    calibration = core.calibrate(values[:, :, 1:]-values[:, :, :1], bank)
    ratio = ratio_vector(r)
    summary = core.summarize(arr, values, calibration, ratio)
    r['schema'] = 'housing-uniform-1'
    r['uniform'] = dict(contrasts=list(core.CONTRASTS), alpha_bounds=list(core.ALPHA),
        budget_bounds=list(core.BUDGET), ratio_contrasts=ratio.tolist(),
        critical=calibration['critical'], pointwise_critical=calibration['pointwise_critical'],
        confidence_level=.95, **summary,
        gaussian_reference='Conditional on observed SDR directions; E_c(s)=sqrt(4/80)*delta_c(s) dot G',
        sampling_scope='SDR/Gaussian approximation to ACS sampling uncertainty, with finite MC calibration',
        zero_se_policy='Exclude zero-norm states from studentized sup; retain descriptive estimates and flag them')
    anchors = []
    for alpha, budget in ((.5, 18000.), (.25, 12000.), (.75, 24000.)):
        stat = core.point(v, n, g, w, alpha, budget)
        anchors.append(dict(alpha=alpha, budget=budget, **{k: val.tolist() for k, val in stat.items()}))
    # An event-exact budget section at alpha=.5, for plotting a step function.
    thresholds = np.unique(v/n**.5)
    thresholds = thresholds[(thresholds >= core.BUDGET[0]) & (thresholds < core.BUDGET[1])]
    edges = np.unique(np.r_[core.BUDGET, thresholds])
    budgets = np.unique(np.r_[edges, (edges[:-1]+edges[1:])/2])
    section = [core.point(v, n, g, w, .5, budget) for budget in budgets]
    d['uniform'] = dict(contrasts=list(core.CONTRASTS), coverage_certificate=arr.certificate,
        denominators=denominators.transpose(1, 0, 2).tolist(),
        anchors=anchors, draw_ids=list(range(len(bank))),
        suprema=calibration['suprema'].tolist(),
        maxima_by_contrast=calibration['maxima_by_contrast'].tolist(),
        mc=calibration['mc'], bank=dict(file=BANK_FILE, shape=list(bank.shape),
            role='SIMULATED GAUSSIAN CALIBRATION ONLY; NOT CENSUS OBSERVATIONS',
            sha256=hashlib.sha256(bank_path.read_bytes()).hexdigest()),
        section=dict(alpha=.5, budget=budgets.tolist(),
                     estimate=[s['estimate'].tolist() for s in section], se=[s['se'].tolist() for s in section]),
        display=_display(v, n, g, w))
    # This run's source manifest distinguishes government observations from simulation.
    d['source_sha256'][BANK_FILE] = d['uniform']['bank']['sha256']
    return r, d


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('materials', nargs='?', type=Path, default=ROOT)
    parser.add_argument('output', nargs='?', type=Path)
    parser.add_argument('--prepare', action='store_true')
    args = parser.parse_args()
    if args.prepare:
        prepare_materials(args.materials)
    if args.output is not None:
        from .housing_uniform_render import render
        r, d = compute(args.materials)
        render(r, d, args.output)


if __name__ == '__main__':
    main()
