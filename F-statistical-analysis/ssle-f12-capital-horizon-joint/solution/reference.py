from pathlib import Path
import hashlib, importlib.metadata, json, sys
from ssle_factory.v4_grading import family_module
FAMILY = 'capital_horizon_joint'
def main():
    source, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    module = family_module(FAMILY)
    results, diagnostics = module.compute(source)
    for name, value in [('results', results), ('diagnostics', diagnostics)]:
        (out/(name+'.json')).write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False), encoding='utf-8')
    module.render(results, diagnostics, out)
    versions = {'python': sys.version.split()[0]}
    for name in ['numpy','pandas','scipy','matplotlib','Pillow','python-docx','CairoSVG','clarabel']:
        try: versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError: pass
    checksum = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    hashes = {p.name: checksum(p) for p in sorted(source.iterdir()) if p.is_file()} if source.is_dir() else checksum(source)
    original = '/app/input/acs.csv' if FAMILY == 'acs' else '/app/input/materials'
    (out/'run.json').write_text(json.dumps({'source_sha256':hashes,'input':original,'command':['python','analysis.py',original,'/app/submission'],'versions':versions}, indent=2), encoding='utf-8')
if __name__ == '__main__': main()
