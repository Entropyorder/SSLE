import math
"""Pure scoring and reference rendering. Copied unchanged into generated tasks."""
import csv
import html
import json
import re
import unicodedata
from html.parser import HTMLParser
from pathlib import Path

EQ = str.maketrans(dict(zip('眞爲攺囘淸㑹', '真為改回清會')))


def norm(value):
    if not isinstance(value, str):
        return ''
    return ''.join(c for c in unicodedata.normalize('NFC', value).translate(EQ)
                   if not c.isspace() and not unicodedata.category(c).startswith('P')
                   and not '\u302a' <= c <= '\u302f')


def distance(gold, candidate):
    if len(candidate) > max(2000, 5 * len(gold)):
        return max(len(gold), len(candidate))
    previous = list(range(len(candidate) + 1))
    for i, x in enumerate(gold, 1):
        current = [i]
        for j, y in enumerate(candidate, 1):
            current.append(min(current[-1] + 1, previous[j] + 1,
                               previous[j - 1] + int(x != y and x != '〓')))
        previous = current
    return previous[-1]


def match(gold, candidate):
    return distance(norm(gold), norm(candidate)) == 0


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def markdown_text(source):
    from markdown_it import MarkdownIt
    parser = VisibleText()
    parser.feed(MarkdownIt('commonmark', {'html': True}).render(source))
    return ''.join(parser.parts)


def render(reference, output):
    """Oracle-only materialization; author-provided text is never public input."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    records, chapters, md = [], [], []
    paired = reference['layout'] == 'paired-columns'
    for page in reference['pages']:
        pid = page['page_id']
        current = [dict(part, id=f'{pid}-s{i}', page_id=pid, order=i)
                   for i, part in enumerate(page['segments'], 1)]
        records.extend(current)
        md.append(f'<a id="{pid}"></a>')
        md.extend(('### ' if row['kind'] == 'heading' else '') + row['text'] for row in current)
        if paired:
            hs = [r for r in current if r['kind'] == 'heading']
            bs = [r for r in current if r['kind'] == 'body']
            chapters.append(dict(chapter_id=pid, title=hs[0]['text'], page_id=pid,
                                 heading_segment_id=hs[0]['id'], first_pair_id=bs[0]['id'],
                                 last_pair_id=bs[-1]['id'], pair_count=len(bs)))
    (output/'segments.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in records), encoding='utf-8')
    (output/'transcription.md').write_text('\n\n'.join(md) + '\n', encoding='utf-8')
    if paired:
        name, fields, rows = 'chapters.csv', list(chapters[0]), chapters
    else:
        bodies = {p['page_id']: norm(''.join(s['text'] for s in p['segments'] if s['kind'] == 'body'))
                  for p in reference['pages']}
        rows = [dict(from_page=p['page_id'], to_page=q['page_id'],
                     tail=bodies[p['page_id']][-8:], head=bodies[q['page_id']][:8])
                for p, q in zip(reference['pages'], reference['pages'][1:])]
        name, fields = 'joins.csv', ['from_page', 'to_page', 'tail', 'head']
    with (output/name).open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


class Scorer:
    def __init__(self, reference, output):
        self.gold = reference
        self.output = Path(output)
        self.pages = [p['page_id'] for p in reference['pages']]
        self.paired = reference['layout'] == 'paired-columns'
        raw = self.load('segments.jsonl')
        self.records = raw if isinstance(raw, list) and all(isinstance(r, dict) for r in raw) else []

    def load(self, name):
        try:
            path = self.output/name
            if path.is_symlink() or path.stat().st_size > 4_000_000:
                return None
            source = path.read_text(encoding='utf-8')
            def reject(value):
                raise ValueError(value)
            if name.endswith('.jsonl'):
                return [json.loads(s, parse_constant=reject) for s in source.splitlines() if s.strip()]
            if name.endswith('.csv'):
                return list(csv.DictReader(source.splitlines()))
            return source
        except (OSError, ValueError, UnicodeError, csv.Error):
            return None

    def segments(self, page, kind=None):
        return [r for r in self.records if r.get('page_id') == page
                and (kind is None or r.get('kind') == kind)]

    def text(self, page, kind=None):
        return ''.join(r['text'] for r in self.segments(page, kind) if isinstance(r.get('text'), str))

    def schema(self):
        if not self.records or len(self.records) > 5000:
            return False
        ids, orders, last = [], dict.fromkeys(self.pages, 0), (-1, 0)
        for row in self.records:
            p, sid = row.get('page_id'), row.get('id')
            if (not isinstance(p, str) or p not in self.pages or not isinstance(sid, str) or not sid
                    or type(row.get('order')) is not int or row.get('kind') not in ('heading', 'body')
                    or not isinstance(row.get('text'), str) or not row['text'].strip()):
                return False
            orders[p] += 1
            position = (self.pages.index(p), row['order'])
            if row['order'] != orders[p] or position <= last:
                return False
            last = position
            ids.append(sid)
        return len(ids) == len(set(ids)) and all(self.segments(p, 'body') for p in self.pages)

    def characters(self):
        total, earned = 0, 0
        for page in self.gold['pages']:
            gold = norm(''.join(s['text'] for s in page['segments']))
            n = sum(c != '〓' for c in gold)
            total += n
            actual = norm(self.text(page['page_id']))
            earned += n * math.exp(-distance(gold, actual) / (0.03 * n)) if n and actual else 0.
        return earned / total if total else 0.

    def headings(self):
        if not self.schema():
            return 0.
        return sum(match(''.join(s['text'] for s in p['segments'] if s['kind'] == 'heading'),
                         self.text(p['page_id'], 'heading')) for p in self.gold['pages']) / len(self.pages)

    def edge(self, i, gold=False):
        def body(page):
            if gold:
                return norm(''.join(s['text'] for s in page['segments'] if s['kind'] == 'body'))
            return norm(self.text(page['page_id'], 'body'))
        p, q = self.gold['pages'][i:i+2]
        return body(p)[-8:], body(q)[:8]

    def structure(self):
        if not self.schema():
            return 0.
        if self.paired:
            good, total = 0, 0
            for page in self.gold['pages']:
                expected = [s for s in page['segments'] if s['kind'] == 'body']
                rows = self.segments(page['page_id'], 'body')
                total += max(len(expected), len(rows))
                for gold, row in zip(expected, rows):
                    u, l = row.get('upper'), row.get('lower')
                    good += bool(isinstance(u, str) and isinstance(l, str)
                                 and match(gold['upper'], u) and match(gold['lower'], l)
                                 and norm(row['text']) == norm(u+l))
            return good / total if total else 0.
        rows = self.load('joins.csv') or []
        good = 0
        for i, (p, q) in enumerate(zip(self.pages, self.pages[1:])):
            found = [r for r in rows if r.get('from_page') == p and r.get('to_page') == q]
            if len(found) != 1:
                continue
            r = found[0]
            a, b = self.edge(i)
            x, y = self.edge(i, gold=True)
            good += bool(r.get('tail') == a and r.get('head') == b and match(x, a) and match(y, b))
        return good / max(len(self.pages)-1, len(rows))

    def index(self):
        if not self.schema():
            return 0.
        rows = self.load('chapters.csv' if self.paired else 'joins.csv') or []
        good = 0
        if self.paired:
            ids = [r.get('chapter_id') for r in rows]
            for page in self.gold['pages']:
                p = page['page_id']
                found = [r for r in rows if r.get('page_id') == p]
                hs, bs = self.segments(p, 'heading'), self.segments(p, 'body')
                if len(found) != 1 or len(hs) != 1 or not bs:
                    continue
                r = found[0]
                try:
                    count = int(r.get('pair_count'))
                except (ValueError, TypeError):
                    continue
                title = next(s['text'] for s in page['segments'] if s['kind'] == 'heading')
                good += bool(r.get('chapter_id') and ids.count(r['chapter_id']) == 1
                             and match(title, r.get('title')) and r.get('heading_segment_id') == hs[0]['id']
                             and r.get('first_pair_id') == bs[0]['id'] and r.get('last_pair_id') == bs[-1]['id']
                             and count == len(bs))
            return good / max(len(self.pages), len(rows))
        for i, (p, q) in enumerate(zip(self.pages, self.pages[1:])):
            found = [r for r in rows if r.get('from_page') == p and r.get('to_page') == q]
            if len(found) != 1 or i >= len(rows) or rows[i] is not found[0]:
                continue
            a, b = self.edge(i)
            good += bool(a and b and found[0].get('tail') == a and found[0].get('head') == b)
        return good / max(len(self.pages)-1, len(rows))

    def markdown(self):
        source = self.load('transcription.md')
        if not source or not self.schema():
            return 0.
        pattern = re.compile(r'^.*(?:id=["\x27](page-\d{3})["\x27]|^#{1,6}\s+(page-\d{3})\s*$).*$', re.M)
        parts, order, current, cursor = {}, [], None, 0
        for m in pattern.finditer(source):
            if current is not None:
                parts[current] = parts.get(current, '') + source[cursor:m.start()]
            p = m.group(1) or m.group(2)
            if p != current:
                order.append(p)
            current, cursor = p, m.end()
        if current is not None:
            parts[current] = parts.get(current, '') + source[cursor:]
        if order != self.pages:
            return 0.
        return sum(norm(markdown_text(parts.get(p, ''))) == norm(self.text(p)) for p in self.pages) / len(self.pages)
