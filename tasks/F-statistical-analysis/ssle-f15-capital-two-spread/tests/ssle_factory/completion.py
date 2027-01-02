"""Boundary-score completion evidence for the platform's binary control gate.

Fractional rewards stay fractional in reward.json; this binary feedback schema
must not claim to encode them. A grading exception emits no completion evidence.
"""
import math


def document(metrics):
    reward=metrics['reward']
    if isinstance(reward,bool) or not isinstance(reward,(int,float)) or not math.isfinite(reward) or not 0<=reward<=1:
        raise RuntimeError('Invalid trusted reward')
    checks=metrics['checks']
    ids=[c['id'] for c in checks]
    if not checks or len(ids)!=len(set(ids)) or any(not isinstance(i,str) or not i.strip() for i in ids):
        raise RuntimeError('Missing or duplicate trusted check IDs')
    for c in checks:
        if isinstance(c['score'],bool) or not isinstance(c['score'],(int,float)) or not math.isfinite(c['score']) or not 0<=c['score']<=1:
            raise RuntimeError('Invalid trusted criterion score')
    if reward not in (0,1):return None
    passed=[c['score']==1 for c in checks]
    if int(all(passed))!=reward:raise RuntimeError('Boundary reward contradicts scientific checks')
    return {'status':'completed','errors':[],'reward':float(reward),
            'checks':[{'id':c['id'],'outcome':'passed' if ok else 'failed'} for c,ok in zip(checks,passed)]}
