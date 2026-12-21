"""Artifact-only scientific grading for immutable research revisions.

Candidate programs are never imported here. Nonunique scientific witnesses are
checked by the family validator against the mathematical constraints.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image, ImageChops, ImageStat

RUBRIC_VERSION = '4.0.1'

def family_module(family):
    if family == 'acs':
        from . import v4_acs as module
    elif family == 'monetary':
        from . import v4_monetary as module
    elif family == 'capital':
        from . import capital_task as module
    elif family == 'monetary_regime':
        from . import monetary_regime_task as module
    elif family == 'capital_projection':
        from . import capital_projection_task as module
    elif family == 'wage_figure':
        from . import wage_figure_task as module
    elif family == 'housing_figure':
        from . import housing_figure_task as module
    elif family == 'housing_continuum':
        from . import housing_continuum_task as module
    elif family == 'did_projection':
        from . import did_projection_task as module
    elif family == 'fuzzy_rd':
        from . import fuzzy_rd_task as module
    elif family == 'fuzzy_affine':
        from . import fuzzy_affine_task as module
    elif family == 'capital_horizon_joint':
        from . import capital_horizon_joint_task as module
    elif family == 'housing_uniform':
        from . import housing_uniform_task as module
    elif family == 'capital_ratio_plane':
        from . import capital_ratio_plane_task as module
    elif family == 'capital_two_spread':
        from . import capital_two_spread_task as module
    else:
        raise ValueError('Unknown research family')
    return module


def read(root, name, limit=32 * 1024**2):
    root = Path(root)
    if root.is_symlink():
        raise ValueError('Linked artifact directory')
    root = root.resolve()
    path = root/name
    if any(p.is_symlink() for p in [path, *path.parents] if p != root.parent):
        raise ValueError('Linked artifact')
    if not path.is_file() or path.stat().st_size > limit:
        raise ValueError('Missing or oversized artifact: '+name)
    return path.read_bytes()


def parse(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise ValueError('Duplicate JSON key')
            out[k] = v
        return out
    def nonfinite(value):
        raise ValueError('Nonfinite JSON')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


ARTIFACTS = [
    ('C21', 'presentation', 'Static editable SVG figures and matching rendered PNGs.',
     'figures/*.svg; figures/*.png',
     'Every requested figure contains visible text and vector data marks; its PNG agrees with an actual SVG rasterization.'),
    ('C22', 'presentation', 'The research briefing visibly embeds the submitted figures.',
     'report.docx: document.xml, relationships and media',
     'All requested PNGs are visibly embedded in the document body.'),
    ('C23', 'reproducibility', 'The input provenance is tied to runnable source.',
     'analysis.py; run.json: source_sha256',
     'Nonempty analysis source and matching original input hashes are present.'),
    ('C24', 'reproducibility', 'The independently isolated analysis reproduces scientifically valid results.',
     'Verifier-controlled replay: results.json and diagnostics.json',
     'The low-privilege no-network Linux replay completes and its scientific values and witnesses satisfy the same published research targets.'),
    ('C25', 'presentation', 'The research briefing exposes numerical evidence in visible tables.',
     'report.docx: visible table cells and paragraphs',
     'A numerical table supports the scientific briefing; at least four numerical cells and substantive report text are visible.'),
    ('C26', 'reproducibility', 'The invocation and actual software are declared.',
     'run.json: command and versions',
     'A nonempty invocation and nonempty strings for the declared software versions are provided; software choice is unrestricted.'),
]


def rubric(family):
    import copy
    result = copy.deepcopy(family_module(family).SCIENTIFIC_RUBRIC)
    for ident, dimension, description, source, condition in ARTIFACTS:
        if ident == 'C24' and getattr(family_module(family),'REPLAY_CONSISTENCY',False):
            description='The independently isolated executable faithfully regenerates the submitted scientific quantities.'
            condition='The no-network low-privilege entry executes and regenerates declared scientific content within public tolerances; consistently reproduced scientific errors retain local scientific partial credit.'
        result.append(dict(id=ident, dimension=dimension, weight=2,
                           description=description, evidence_source=source,
                           pass_condition=condition, score='binary', judge='program',
                           equivalence='Equivalent static scientific layouts, nested SVG groups, normal plotting-library exports and software choices are accepted.'))
    if getattr(family_module(family), 'NARRATIVE_JUDGE', False):
        from .narrative_judge import CRITERIA3
        provider = getattr(family_module(family), 'get_review_criteria', None)
        result.extend(provider() if provider else copy.deepcopy(CRITERIA3))
    assert 20 <= len(result) <= 30 and len({r['id'] for r in result}) == len(result)
    assert all(r['weight'] in (1, 2, 4, 8, 16) for r in result)
    assert max(r['weight'] for r in result) <= sum(r['weight'] for r in result)*.2
    return result


def figure_names(module):
    return list(getattr(module, 'FIGURES', ['research']))


def _png(raw):
    with Image.open(io.BytesIO(raw)) as im:
        if im.format != 'PNG' or im.width*im.height > 36_000_000:
            raise ValueError('Unsafe figure size or encoding')
        image = im.convert('RGBA')
        white = Image.new('RGBA', image.size, 'white')
        white.alpha_composite(image)
        return white.convert('RGB')


def figures(submission, module):
    import cairosvg
    details = []
    for name in figure_names(module):
        svg = read(submission, 'figures/'+name+'.svg', 8*1024**2)
        if b'<!ENTITY' in svg or b'<!DOCTYPE' in svg:
            # A conventional SVG public DTD is harmless but unnecessary; never
            # resolve one. ElementTree itself does not fetch external resources.
            if b'<!ENTITY' in svg:
                raise ValueError('SVG entity declarations')
        root = ET.fromstring(svg)
        marks = 0
        text = []
        for node in root.iter():
            tag = node.tag.rsplit('}', 1)[-1]
            if tag in {'script', 'foreignObject', 'image', 'iframe', 'animate', 'set'}:
                raise ValueError('Active or raster SVG content')
            if tag in {'path', 'line', 'polyline', 'polygon', 'circle', 'rect'}:
                marks += 1
            if tag == 'text':
                text.append(''.join(node.itertext()).strip())
            if tag == 'style':
                import re
                css = ''.join(node.itertext())
                if '@import' in css or any(not value.strip(' \"\'').startswith('#')
                    for value in re.findall(r'url\(([^)]+)\)', css)):
                    raise ValueError('External SVG stylesheet resource')
            for key, value in node.attrib.items():
                local = key.rsplit('}', 1)[-1].lower()
                if local.startswith('on'):
                    raise ValueError('SVG event handler')
                if local in {'href', 'src'} and value and not value.startswith('#'):
                    raise ValueError('External SVG resource')
                if 'url(' in value and 'url(#' not in value:
                    raise ValueError('External SVG paint')
        if marks < 3 or len(' '.join(text)) < 30:
            raise ValueError('No readable scientific figure')
        candidate = _png(read(submission, 'figures/'+name+'.png'))
        if candidate.width < 500 or candidate.height < 250:
            raise ValueError('Unreadable raster figure')
        rendered = _png(cairosvg.svg2png(bytestring=svg,
                        output_width=candidate.width, output_height=candidate.height))
        # Anti-aliasing/font rasterization differences do not define difficulty.
        thumb = (min(1200, candidate.width), min(1200, candidate.height))
        a = candidate.resize(thumb)
        b = rendered.resize(thumb)
        difference = sum(ImageStat.Stat(ImageChops.difference(a, b)).mean)/3/255
        ink_a = sum(1 for p in a.getdata() if min(p) < 235)/(a.width*a.height)
        ink_b = sum(1 for p in b.getdata() if min(p) < 235)/(b.width*b.height)
        if min(ink_a, ink_b) < .008 or difference > .075 or abs(ink_a-ink_b) > .08:
            raise ValueError('PNG and SVG disagree')
        details.append({'figure': name, 'raster_mae': difference,
                        'visible_text_nodes': len(text), 'vector_marks': marks})
    return details


def report(submission, module, tables_only=False):
    raw = read(submission, 'report.docx')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if sum(x.file_size for x in archive.infolist()) > 96*1024**2:
            raise ValueError('Oversized document')
        ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
              'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
              'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
        document = ET.fromstring(archive.read('word/document.xml'))
        rels = {e.get('Id'): e.get('Target') for e in
                ET.fromstring(archive.read('word/_rels/document.xml.rels'))
                if e.get('TargetMode') != 'External'}
        images = []
        for node in document.findall('.//a:blip', ns):
            target = rels.get(node.get('{'+ns['r']+'}embed'), '')
            if not target.startswith('media/') or '..' in target:
                continue
            images.append(_png(archive.read('word/'+target)))
        if not tables_only:
            for name in figure_names(module):
                wanted = _png(read(submission, 'figures/'+name+'.png'))
                if not any(im.size == wanted.size and
                           ImageChops.difference(im, wanted).getbbox() is None for im in images):
                    raise ValueError('Submitted figure absent from visible Word content')
            return {'embedded_images': len(images)}
        tables = document.findall('.//w:tbl', ns)
        import re
        numeric_cells = 0
        for table in tables:
            for cell in table.findall('.//w:tc', ns):
                text = ''.join(n.text or '' for n in cell.findall('.//w:t', ns))
                if re.search(r'(?<![\w.])[+\-−]?(?:\d{1,3}(?:,\d{3})+|\d+|\.\d+)(?:\.\d*)?(?:[eE][+\-−]?\d+)?(?![\w.])', text):
                    numeric_cells += 1
        paragraphs = [''.join(p.itertext()) for p in document.findall('.//w:p', ns)]
        if numeric_cells < 4 or sum(map(len, paragraphs)) < 600:
            raise ValueError('Missing numerical research briefing')
        return {'numeric_table_cells': numeric_cells}


def provenance(submission, expected):
    if not read(submission, 'analysis.py').strip():
        raise ValueError('Empty analysis source')
    run = parse(read(submission, 'run.json'))
    hashes=expected['source_sha256']
    declared=[run.get(key) for key in ['input_sha256','source_sha256','input_hashes','source_hashes']]
    if not any(value==hashes for value in declared):
        raise ValueError('Input provenance differs')
    return {'source_hashes_match': True}


def invocation(submission):
    run = parse(read(submission, 'run.json'))
    versions = run.get('versions', run.get('software_versions', run.get('software', {})))
    if isinstance(versions,dict) and isinstance(versions.get('packages'),dict):
        versions={**versions['packages'],**({'python':versions['python']} if 'python' in versions else {})}
    command=run.get('command',run.get('invocation'))
    if isinstance(command,dict):
        command=command.get('argv',command.get('command_line'))
    valid_command=(isinstance(command,str) and bool(command.strip())) or (
        isinstance(command,list) and bool(command) and
        all(isinstance(part,str) and part.strip() for part in command))
    if (not isinstance(versions, dict) or not versions or
            not all(isinstance(v, str) and v.strip() for v in versions.values()) or
            not valid_command):
        raise ValueError('No invocation/software declarations')
    return {'software_versions_declared': True}


def grade(submission, expected, replay_result=None, narrative=None):
    family = expected['family']
    module = family_module(family)
    declared = rubric(family)
    science_count = len(module.SCIENTIFIC_RUBRIC)
    parsed = {'results.json': {}, 'diagnostics.json': {}}
    errors = []
    for filename in parsed:
        try:
            parsed[filename] = parse(read(submission, filename))
        except (OSError, ValueError, TypeError, RecursionError) as exc:
            errors.append(filename+': '+str(exc))
    r, d = parsed['results.json'], parsed['diagnostics.json']
    # Family validators must turn malformed candidate values into failed checks;
    # an unexpected implementation exception is a verifier failure, not reward0.
    checks = module.scientific_checks(r, d, expected)
    if len(checks) != science_count or [c['id'] for c in checks] != [c['id'] for c in declared[:science_count]]:
        raise RuntimeError('Scientific validator coverage mismatch')
    for index, check in enumerate(checks):
        value = check.get('score')
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
            raise RuntimeError('Invalid scientific score')
        checks[index] = {**declared[index], 'score': float(value),
                         'evidence': check.get('evidence', '')}
    artifact_calls = [lambda: figures(submission, module),
                      lambda: report(submission, module),
                      lambda: provenance(submission, expected),
                      lambda: replay_result if isinstance(replay_result, dict) and
                          replay_result.get('passed') is True else False,
                      lambda: report(submission, module, tables_only=True),
                      lambda: invocation(submission)]
    for item, call in zip(declared[science_count:science_count+6], artifact_calls):
        try:
            evidence = call()
            score = float(evidence is not False)
        except (ValueError, OSError, TypeError, KeyError, ET.ParseError,
                zipfile.BadZipFile, OverflowError) as exc:
            evidence = {'reason': str(exc)}
            score = 0.
        checks.append({**item, 'score': score, 'evidence': evidence})
    if len(declared) > science_count+6:
        if not isinstance(narrative, dict):
            raise RuntimeError('Required independent narrative assessment missing')
        for item in declared[science_count+6:]:
            entry = narrative['criteria'][item['id']]
            value = entry['median']
            valid_fraction = (getattr(module,'RENDERED_REVIEW',False) and
                type(value) in (int,float) and math.isfinite(value) and 0 <= value <= 1)
            if value not in (0, .5, 1) and not valid_fraction:
                raise RuntimeError('Invalid independent narrative assessment')
            checks.append({**item, 'score': value, 'evidence': entry})
    total = sum(c['weight'] for c in checks)
    raw_reward = sum(c['weight']*c['score'] for c in checks)/total
    replay_passed = isinstance(replay_result, dict) and replay_result.get('passed') is True
    # Difficulty assessment independently requires low raw and scientific
    # scores, so a mechanical replay cap cannot establish task difficulty.
    failure_cap=getattr(module,'REPLAY_FAILURE_CAP',.49)
    reward = raw_reward if replay_passed or failure_cap is None else min(raw_reward, failure_cap)
    return {'reward': reward, 'raw_reward': raw_reward,
            'hard_gate': {'replay_passed': replay_passed, 'failure_cap': failure_cap},
            'checks': checks, 'revision': 'v4',
            'rubric_version': getattr(module, 'RUBRIC_VERSION', RUBRIC_VERSION), 'family': family, 'parsing_errors': errors,
            'scope': 'Deterministic scientific constraints and declared evidence; unrestricted prose aesthetics are not semantically certified.'}
