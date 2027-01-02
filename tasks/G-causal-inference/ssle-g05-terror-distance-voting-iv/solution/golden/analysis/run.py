"""Build the identification note from district observations.
Usage: python analysis/run.py --workspace ../Workspace --output . --work-dir /path/to/scratch
Numerical and rendering scratch is explicit and separate from final deliverables.
"""
import os
os.environ.setdefault('MPLBACKEND','Agg')
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
from estimate import analyze,confidence_set,GAMMA_BOUNDS,BOOTSTRAPS,SEED
from write_note import figures,write_note


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workspace',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--work-dir',type=Path,required=True)
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    args.work_dir.mkdir(parents=True,exist_ok=True)
    r,s,data=analyze(pd.read_csv(args.workspace/'districts.csv'))
    r.update(bootstrap_draws=BOOTSTRAPS,bootstrap_seed=SEED)
    (args.work_dir/'estimates.json').write_text(json.dumps(r,indent=2),encoding='utf8')
    images=figures(r,s,data,args.work_dir)
    write_note(r,s,data,images,args.output/'distance_identification_note.docx')
    print('Completed: distance_identification_note.docx')
    print(f'N={r["n"]}; G={r["g"]}; beta={r["beta"]:.10f}; F={r["F"]:.8f}')
    print(f'AR-t set={r["ar_set"]}; wild-cluster AR p={r["wild_ar_zero_p"]}')

if __name__=='__main__': main()
