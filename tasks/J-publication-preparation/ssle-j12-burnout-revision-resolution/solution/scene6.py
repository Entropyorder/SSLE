"""Native scene-6 production entry point; all decisions derive from public inputs."""
from pathlib import Path
import copy, json, tempfile, shutil, subprocess, datetime, uuid
from docx import Document
from docx.oxml.ns import qn
import reference_pipeline as supplied
import editorial_resolution as v3
import document_operations as v2
import workflows as w


def write(p, obj):
    Path(p).write_text(json.dumps(obj, ensure_ascii=False, indent=2))


def closure(m, stage, plan):
    rows = supplied.old_revision(m, stage, plan)
    deps = v3.read(m/'revision_dependencies.json')['requires_accepted']
    base = {str(r['id']): r['decision'] for r in rows}
    if any(k not in base or any(x not in base for x in vs) for k, vs in deps.items()):
        raise ValueError('Unknown revision dependency')
    # Least authorization-supported fixed point: no cycle can bootstrap approval.
    final = {k: ('reject' if v == 'reject' else 'pending') for k, v in base.items()}
    while True:
        new = dict(final)
        for k in base:
            prerequisites = [final[x] for x in deps.get(k, [])]
            if base[k] == 'reject' or 'reject' in prerequisites:
                new[k] = 'reject'
            elif base[k] == 'accept' and all(x == 'accept' for x in prerequisites):
                new[k] = 'accept'
            else:
                new[k] = 'pending'
        if new == final:
            break
        final = new
    doc = Document(m/'reviewed.docx')
    policy = v3.read(m/'review_authorizations.json')
    for row in rows:
        k = str(row['id'])
        node = doc._element.xpath('//w:ins[@w:id="'+k+'"]|//w:del[@w:id="'+k+'"]')[0]
        context = ''.join(node.getparent().xpath('.//w:t/text()|.//w:delText/text()'))
        protected = [s for s in policy['protected_contexts'] if s in context]
        row.update(base_decision=base[k], decision=final[k], dependencies=deps.get(k, []),
                   dependency_chain=dependency_chain(k, deps),
                   authorization={'author': row['author'], 'role_decision': policy['roles'].get(row['author'], 'pending'), 'protected_matches': protected},
                   reason=('protected-context veto' if protected else 'author role authorization') + ('; dependency propagation to '+final[k] if final[k] != base[k] else '; base decision retained'))
    return rows, {'base': base, 'final': final, 'requires': deps, 'rows': rows}


def dependency_chain(k, deps, seen=None):
    seen = set() if seen is None else set(seen)
    if k in seen:
        return [{'cycle': k}]
    seen.add(k)
    return [{'id': x, 'requires': dependency_chain(x, deps, seen)} for x in deps.get(k, [])]


def render(path):
    with tempfile.TemporaryDirectory(prefix='writer-profile-') as temp:
        cmd = ['libreoffice', '-env:UserInstallation='+Path(temp).as_uri(), '--headless', '--convert-to', 'pdf:writer_pdf_Export', '--outdir', str(path.parent), str(path)]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=150)
        if result.returncode or not path.with_suffix('.pdf').is_file():
            raise RuntimeError(json.dumps({'command':cmd,'exit_code':result.returncode,'stdout':result.stdout[-3000:],'stderr':result.stderr[-3000:]}))
        return {'source':path.name, 'output':path.with_suffix('.pdf').name, 'command':cmd, 'exit_code':result.returncode,'stdout':result.stdout[-3000:],'stderr':result.stderr[-3000:]}


def produce(m, o, incremental=False):
    o.mkdir(parents=True, exist_ok=True)
    plan = v3.read(m/'work_order.json')
    with tempfile.TemporaryDirectory(prefix='editor-stage-') as temp:
        stage = Path(temp)/'material'
        shutil.copytree(m, stage)
        # Preserve original input permissions; only this owned working copy is edited.
        for path in [stage, *stage.rglob('*')]:
            path.chmod(0o755 if path.is_dir() else 0o644)
        audit = v3.transaction_merge(m, stage, plan)
        audit['candidates'] = v3.read(m/'editor_transactions.json')['transactions']
        rows, decisions = closure(stage, stage, plan)
        amendment = v3.read(m/'late_amendment.json') if incremental else None
        logs = []
        for name, keep in [('clean', False), ('pending_review', True)]:
            d = Document(stage/'reviewed.docx')
            w.apply_revisions(d, {str(r['id']):r for r in rows}, keep)
            w.profile(d, plan['target_profile'])
            # Native direct pagination fields must survive general style normalization.
            for action in audit['applied']:
                if action['key'][2] not in ('keep_with_next', 'page_break_before'):
                    continue
                matches = [p for p in d.paragraphs if w.pt(p).startswith(action['key'][1])]
                if len(matches) != 1:
                    raise ValueError('Ambiguous post-resolution transaction anchor')
                setattr(matches[0].paragraph_format, action['key'][2], action['value'])
            if amendment:
                p = d.paragraphs[0].insert_paragraph_before(amendment['front_matter'], 'Normal')
                p.paragraph_format.keep_with_next = True
                if amendment.get('insert_editorial_table'):
                    t = d.add_table(rows=2, cols=2)
                    t.cell(0,0).text = 'Editorial distribution'
                    t.cell(0,1).text = 'Non-scientific note'
                    t.cell(1,0).text = 'Release'
                    t.cell(1,1).text = amendment['front_matter']
                    p._p.addnext(t._tbl)
            if not keep:
                w.clean_package(d)
            path = o/(name+'.docx')
            d.save(path)
            logs.append(render(path))
        write(o/'disposition.json', rows)
        write(o/'decisions.json', rows)
        write(o/'resolution_audit.json', {'transactions':audit, 'revision_dependency_closure': decisions})
        write(o/'editorial_engineering.json', {'revision_dependency_closure':decisions, 'transactions':audit, 'incremental':incremental, 'amendment':amendment})
        outputs = {str(p.relative_to(o)):{'sha256':v3.sha(p),'bytes':p.stat().st_size} for p in sorted(o.iterdir()) if p.is_file() and p.name!='execution_report.json'}
        write(o/'execution_report.json', {'id':plan['id'],'edition':plan['edition'], 'run_id':str(uuid.uuid4()), 'started_at':datetime.datetime.now(datetime.timezone.utc).isoformat(), 'inputs':{str(p.relative_to(m)):v3.sha(p) for p in sorted(m.rglob('*')) if p.is_file()}, 'outputs':outputs,'render_logs':logs, 'command':['/app/submission/run.sh',str(m),str(o)], 'libreoffice':subprocess.check_output(['libreoffice','--version'],text=True).strip(), 'incremental':incremental})


def main(material, output):
    m, o = Path(material).resolve(), Path(output).resolve()
    if not (m/'reviewed.docx').is_file():
        raise ValueError('Missing original reviewed.docx')
    if o == m or m in o.parents:
        raise ValueError('Output must not overwrite public inputs')
    if o.exists():
        shutil.rmtree(o)
    produce(m, o)
    produce(m, o/'incremental', True)


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('material')
    p.add_argument('output')
    a = p.parse_args()
    main(a.material, a.output)
