"""Standalone verifier CLI; task science is defined by task_checks.evaluate."""
import argparse
import json
import os
from pathlib import Path
import sys
import traceback

sys.dont_write_bytecode = True
from scoring import score_checks, load_rubric
from verifier_runtime import protect_path, CandidateFailure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=Path(os.environ.get('VERIFIER_OUTPUT_DIR', '/logs/verifier')))
    parser.add_argument('--candidate-root', type=Path, help='Optional additional artifact directory to make read-only')
    args = parser.parse_args()
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    os.umask(0o077)
    reward = out / 'reward.txt'
    # A previous successful run must not survive a failed rerun.
    for stale in (reward, out / 'reward.json', out / 'feedback.json', out / 'metrics.json', out / '.reward.tmp'):
        stale.unlink(missing_ok=True)
    here = Path(__file__).resolve().parent
    policy = None
    score, feedback = None, {'status': 'error', 'reward': None, 'checks': [], 'errors': []}
    try:
        if sys.platform != 'linux' or os.geteuid() != 0:
            raise RuntimeError('Run in the supplied Linux verifier image as root; candidate code runs with reduced privileges')
        protect_path(here, private=True)
        protect_path(out, private=True)
        if args.candidate_root is not None:
            protect_path(args.candidate_root, private=False)
        os.environ['VERIFIER_OUTPUT_DIR'] = str(out)
        os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
        policy = load_rubric(here / "rubric.json")
        if policy is not None:
            reward = out / 'reward.json'
        import task_checks
        if hasattr(task_checks, 'prepare'):
            task_checks.prepare()
        score, feedback = score_checks(task_checks.evaluate(out), policy)
        if score is not None:
            temporary = out / '.reward.tmp'
            temporary.write_text(json.dumps({key: feedback[key] for key in ('reward', 'static', 'rubric', 'hard_gate')}, allow_nan=False) + '\n' if policy is not None else str(score) + '\n')
            temporary.replace(reward)
    except CandidateFailure as exc:
        score,feedback=score_checks({'checks':[{'id':'candidate-execution',
            'outcome':'failed','category':'invalid','message':str(exc)[-1500:]}],'errors':[]})
        temporary=out/'.reward.tmp'
        temporary.write_text(json.dumps({'reward': 0, 'static': 0, 'rubric': 0, 'hard_gate': 0})+'\n' if policy is not None else str(score)+'\n')
        temporary.replace(reward)
    except Exception as exc:
        # Checkers report candidate failures as failed checks. Exceptions here
        # indicate an incomplete evaluation, never an earned zero or a pass.
        feedback = {'status': 'error', 'reward': None, 'checks': [],
                    'errors': [{'error': type(exc).__name__ + ': ' + str(exc),
                                'traceback': traceback.format_exc(limit=12)[-12000:],
                                'frames': [{'file': frame.filename, 'line': frame.lineno,
                                            'function': frame.name}
                                           for frame in traceback.extract_tb(exc.__traceback__)[-12:]]}]}
        score = None
        reward.unlink(missing_ok=True)
    (out / 'metrics.json').write_text(json.dumps(feedback, ensure_ascii=False, indent=2) + '\n')
    (out / 'feedback.json').write_text(json.dumps(feedback, ensure_ascii=False, indent=2) + '\n')
    return 2 if score is None else 0


if __name__ == '__main__':
    sys.exit(main())
