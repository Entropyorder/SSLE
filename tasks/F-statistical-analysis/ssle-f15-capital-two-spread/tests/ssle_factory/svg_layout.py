"""Candidate SVG paint-order locators for review of the actual delivered PNG.

This deliberately small reader executes nothing and supplies no scores. It
handles untransformed rectangular user-space clips and solid opaque rectangles.
Unsupported geometry supplies no locator. There are no figure names, expected
values, task labels, or reference artifacts in this module.
"""
from __future__ import annotations

from collections import defaultdict
import hashlib
import math
import re
from xml.etree import ElementTree as ET


VERSION = 'svg-paint-order-locator-1.0.0'
_NUMBER = re.compile(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\Z')
_CLIP = re.compile(r'url\(#([^\s()]{1,160})\)\Z')
_SOLID = re.compile(r'(?:#[0-9a-f]{3}|#[0-9a-f]{6}|white|black|red|blue|green|tan|gray|grey|yellow|orange|purple|navy|beige|brown)\Z')
_NONPAINT = {'defs', 'clipPath', 'mask', 'marker', 'pattern', 'symbol', 'metadata', 'style'}


def _tag(element):
    return element.tag.rsplit('}', 1)[-1]


def _float(value):
    if not isinstance(value, str) or not _NUMBER.fullmatch(value.strip()):
        raise ValueError('Unsupported SVG coordinate')
    result = float(value)
    if not math.isfinite(result):
        raise ValueError('Nonfinite SVG coordinate')
    return result


def _rect(element):
    x, y = (_float(element.get(k, '0')) for k in ('x', 'y'))
    width, height = (_float(element.get(k, '')) for k in ('width', 'height'))
    if width <= 0 or height <= 0:
        raise ValueError('Empty SVG rectangle')
    return x, y, x + width, y + height


def _style(element, inherited):
    style = dict(inherited)
    for key in ('fill', 'fill-opacity', 'visibility', 'clip-path'):
        if key in element.attrib:
            style[key] = element.get(key)
    for part in element.get('style', '').split(';'):
        if ':' in part:
            key, value = part.split(':', 1)
            style[key.strip()] = value.strip()
    if 'opacity' in element.attrib:
        style['opacity'] = element.get('opacity')
    if 'display' in element.attrib:
        style['display'] = element.get('display')
    return style


def describe(raw):
    """Return bounded, hash-bound geometric locators, or None when unsupported.

    A locator means that a late solid rectangle intersects at least 60% of a
    rectangular clip that already contained at least two painted paths/uses.
    The visual reviewer must inspect the PNG: a locator is neither a judgment
    that the object is a legend nor a conclusion that important data is hidden.
    """
    if not isinstance(raw, bytes) or len(raw) > 8 * 1024**2:
        return None
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
        return None
    try:
        root = ET.fromstring(raw)
        if _tag(root) != 'svg':
            return None
        view = [_float(x) for x in root.get('viewBox', '').replace(',', ' ').split()]
        if len(view) != 4 or view[2] <= 0 or view[3] <= 0:
            return None
        nodes = list(root.iter())
        if len(nodes) > 50000:
            return None
        clips = {}
        for element in nodes:
            if (_tag(element) != 'clipPath' or not element.get('id')
                    or element.get('transform')
                    or element.get('clipPathUnits', 'userSpaceOnUse') != 'userSpaceOnUse'):
                continue
            children = list(element)
            if len(children) == 1 and _tag(children[0]) == 'rect' and not children[0].get('transform'):
                box = _rect(children[0])
                if (box[2] - box[0]) / view[2] >= .08 and (box[3] - box[1]) / view[3] >= .08:
                    clips[element.get('id')] = box
        counts, overlays = defaultdict(int), []
        order = 0

        def normalized(box):
            return [round((box[i] - view[i % 2]) / view[2 + i % 2], 6) for i in range(4)]

        def walk(element, inherited, opacity=1., depth=0):
            nonlocal order
            order += 1
            tag = _tag(element)
            if depth > 40 or tag in _NONPAINT or element.get('transform'):
                return
            style = _style(element, inherited)
            if (style.get('display') == 'none' or style.get('visibility') == 'hidden'
                    or style.get('transform', 'none') != 'none'):
                return
            # Opacity is multiplicative; reset the inherited declaration before
            # descending so it is not multiplied again on every child.
            opacity *= _float(style.pop('opacity', '1'))
            if opacity <= 0:
                return
            fill = style.get('fill', 'black').strip().lower()
            painted = opacity * _float(style.get('fill-opacity', '1'))
            if tag == 'rect' and painted >= .999 and _SOLID.fullmatch(fill):
                box = _rect(element)
                for clip_id, clip in clips.items():
                    if counts[clip_id] < 2:
                        continue
                    area = max(0., min(box[2], clip[2]) - max(box[0], clip[0])) * max(
                        0., min(box[3], clip[3]) - max(box[1], clip[1]))
                    fraction = area / ((clip[2] - clip[0]) * (clip[3] - clip[1]))
                    if fraction >= .6 and len(overlays) < 12:
                        overlays.append({'clip_id': clip_id, 'clipped_region_bbox': normalized(clip),
                            'opaque_object_bbox': normalized(box), 'clip_coverage_fraction': round(fraction, 6),
                            'prior_clipped_painted_objects': counts[clip_id], 'opaque_object_order': order,
                            'fill': fill})
            match = _CLIP.fullmatch(style.get('clip-path', ''))
            if (match and match[1] in clips and tag in {'path', 'use', 'polygon', 'circle', 'ellipse'}
                    and fill != 'none' and painted > 0):
                counts[match[1]] += 1
            for child in element:
                walk(child, style, opacity, depth + 1)

        walk(root, {})
        if not overlays:
            return None
        return {'kind': 'candidate_svg_paint_order_locator', 'version': VERSION,
                'svg_sha256': hashlib.sha256(raw).hexdigest(), 'overlays': overlays,
                'scope': 'Untransformed rectangular clips and later solid opaque rectangles only; '
                         'inspect the actual PNG at these normalized boxes. This is candidate geometry, '
                         'not a reference answer, score, or claim that every overlay obscures required data.'}
    except (ET.ParseError, ValueError, TypeError, RecursionError, OverflowError):
        return None
