"""Closed replay environment grammar; never inherits controller/Judge secrets."""
from __future__ import annotations
import re
from common import Invalid

ALIASES = {'candidate_dir':'candidate','submission_dir':'candidate','source_dir':'candidate',
 'trusted_input_dir':'workspace','trusted_workspace':'workspace','workspace_dir':'workspace','input_dir':'workspace',
 'trusted_input_root':'workspace','empty_replay_output':'output','replay_output_dir':'output','replay_output':'output',
 'output_dir':'output','empty_output_root':'output','scratch_dir':'scratch'}
ENV_ROOTS = {'WORKSPACE': 'workspace', 'WORKSPACE_DIR':'workspace', 'OUTPUT_DIR':'output',
 'REOPENING_WORKSPACE':'workspace','REOPENING_OUTPUT':'output','AUDIT_DATA':'workspace',
 'AUDIT_OUTPUT':'output','CANDIDATE_RMD':'candidate'}

# Exact preinstalled public font constants, no arbitrary environment literals.
FONT_CONSTANTS={
 'REOPENING_SONG_FONT':'/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf',
 'REOPENING_LATIN_FONT':'/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf',
 'REOPENING_HEI_FONT':'/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf',
 'REOPENING_MATH_FONT':'/opt/venv/lib/python3.12/site-packages/matplotlib/mpl-data/fonts/ttf/STIXGeneral.ttf',
}

def template(value):
    for old,new in ALIASES.items():value=value.replace('{'+old+'}','{'+new+'}')
    for old,new in [('/app/workspace','{workspace}'),('/app/output','{output}'),('/app/scratch','{scratch}')]:
        value=value.replace(old,new)
    return value

def environment(mapping):
    if not isinstance(mapping,dict):raise Invalid('contract_invalid','replay environment must be a mapping')
    result={}
    for key,value in mapping.items():
        if key in FONT_CONSTANTS:
            if value!=FONT_CONSTANTS[key]:raise Invalid('contract_invalid','unapproved runtime font constant')
            result[key]=value;continue
        if key not in ENV_ROOTS or not isinstance(value,str):
            raise Invalid('contract_invalid','unapproved replay environment key/value')
        value=template(value);root='{'+ENV_ROOTS[key]+'}'
        suffix=value[len(root):] if value.startswith(root) else None
        if suffix is None or (suffix and not suffix.startswith('/')) or any(p in {'.','..'} for p in (suffix or '').split('/')) or not re.fullmatch(r'[A-Za-z0-9_./ -]*',suffix or ''):
            raise Invalid('contract_invalid','unsafe replay environment path template')
        result[key]=value
    return result

def resolve_environment(mapping,paths):
    result=environment(mapping)
    for key,value in result.items():
        for root in {'candidate','workspace','output','scratch'}:value=value.replace('{'+root+'}',str(paths[root]))
        result[key]=value
    return result
