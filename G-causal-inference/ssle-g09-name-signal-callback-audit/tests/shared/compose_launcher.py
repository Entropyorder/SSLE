"""Trusted fixed-argv entrypoint; no external receipt or config lookup."""
import os
import sys
sys.path.insert(0, '/tests/shared')
import run_verifier
import runtime_policy
from common import Invalid
from outputs import prepare, publish

CONFIG = '/tests/compose-runtime-config.json'


def main():
    try:
        runtime_policy.preflight(run_verifier.load(CONFIG))
    except Invalid as exc:
        logroot = prepare('/logs/verifier')
        return publish(logroot, {
            'grading_valid': False, 'judge': {'called': False},
            'invalid_reason': {'code': exc.code, 'message': str(exc)},
        }, [{'id': 'compose_runtime_preflight', 'status': 'error', 'message': str(exc)}])
    sys.argv = [sys.argv[0], '--backend', 'landlock', '--runtime-config', CONFIG]
    if all(os.environ.get(k) for k in ('JUDGE_BASE_URL', 'JUDGE_MODEL', 'JUDGE_API_KEY')):
        # These are resolved by the platform for the trusted verifier only. This
        # launcher is emitted only for the externally cleared 14 tasks.
        sys.argv.append('--allow-judge-network')
    return run_verifier.main()


if __name__ == '__main__':
    raise SystemExit(main())
