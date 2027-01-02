"""Focused verifier regressions; no service credentials or network required."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from ssle_factory import artifact_json, narrative_judge, replay, v4_grading


FAMILY = 'capital_projection'
NAME = 'diagnostics.json'


def _case(assets):
    width = assets - 1
    return {'group': '25sizebm' if assets == 25 else 'longreversal', 'horizon': 4,
            'bootstrap': {'observed': {'beta': list(range(assets)), 'theta': list(range(width)),
                                       'cov': [[0.25 if i == j else 0.05 for j in range(width)]
                                               for i in range(width)]},
                          'mc_interval': [0.02, 0.08]}}


class LargeDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / 'results.json').write_text('{"risk_price":0.2}', encoding='utf-8')
        with zipfile.ZipFile(self.root / 'report.docx', 'w') as report:
            report.writestr('word/document.xml',
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:p><w:r><w:t>The rank diagnostic is supporting evidence only.</w:t></w:r></w:p>'
                '</w:document>')

    def test_large_full_artifact_keeps_observed_evidence(self):
        cases = [_case(n) for n in (25, 10)]
        base = json.dumps({'cases': cases}, separators=(',', ':')).encode()[:-1]
        # Each draw contains a full contrast covariance, not whitespace padding.
        # The parser must see the very last draw value even though the Judge won't.
        matrix_row = b'[' + b','.join([b'0.1234567890123456789'] * 24) + b']'
        cov = b'[' + b','.join([matrix_row] * 24) + b']'
        draw = b'{"cov":' + cov + b',"statistic":0.1},'
        draws = artifact_json.DEFAULT_JSON_BYTES // len(draw) + 1
        path = self.root / NAME
        with path.open('wb') as stream:
            stream.write(base + b',"draws":[')
            for _ in range(draws):
                stream.write(draw)
            stream.write(b'{"statistic":0.375}]}')
        self.assertGreater(path.stat().st_size, 32 * 1024**2)

        def inspect_prompt(messages):
            data = json.loads(messages[1]['content'])
            evidence = data['evidence']
            expected = {}
            for index, case in enumerate(cases):
                prefix = f'{NAME}:/cases/{index}/bootstrap'
                for key, array in case['bootstrap']['observed'].items():
                    expected[f'{prefix}/observed/{key}'] = array
                expected[f'{prefix}/mc_interval'] = case['bootstrap']['mc_interval']
            self.assertEqual({key: json.loads(evidence[key]) for key in expected}, expected)
            self.assertFalse(any(key.startswith(f'{NAME}:/draws') for key in evidence))
            count = data['numeric_selection'][NAME]['numeric_leaves_checked']
            self.assertGreater(count, draws * 24**2)

        # Missing runtime configuration stops the real entry point after
        # constructing the prompt, without simulating a verdict or making a request.
        original_json = narrative_judge._json

        def capture(value):
            if isinstance(value, list) and len(value) == 2 and value[0].get('role') == 'system':
                inspect_prompt(value)
            return original_json(value)

        with patch.object(narrative_judge, '_json', side_effect=capture), patch.dict('os.environ', {}, clear=True):
            with self.assertRaises(narrative_judge.JudgeInfrastructureError) as exc:
                narrative_judge.judge(self.root, FAMILY, {'paper': 'Rank and exact pricing differ.'}, samples=1)
        self.assertEqual(exc.exception.diagnostics['reason'], 'invalid_runtime_configuration')
        self.assertEqual(replay._json_output(self.root, NAME, FAMILY)['draws'][-1], {'statistic': 0.375})
        with self.assertRaises(ValueError):
            v4_grading.read(self.root, NAME)

    def test_hard_ceiling_is_not_partial_acceptance(self):
        limit = artifact_json.json_limit(FAMILY, NAME)
        with (self.root / NAME).open('wb') as stream:
            stream.write(b'{"estimate":1}')
            stream.seek(limit - 1)
            stream.write(b'  ')
        with self.assertRaises(narrative_judge.JudgeInfrastructureError) as exc:
            narrative_judge.judge(self.root, FAMILY, {}, samples=1)
        self.assertEqual(exc.exception.diagnostics['reason'], 'input_context_capacity')
        with self.assertRaises(ValueError):
            v4_grading.read(self.root, NAME, limit)
        with self.assertRaises(replay._CandidateError):
            replay._json_output(self.root, NAME, FAMILY)

    def test_nonfinite_or_corrupt_omitted_draws_fail_validation(self):
        for raw in (b'{"estimate":1,"draws":[{"statistic":1e999}]}',
                    b'{"estimate":1,"draws":[{"statistic":1,"statistic":2}]}',
                    b'{"estimate":1,"draws":[{"label":"dangling\\'):
            with self.subTest(raw=raw):
                (self.root / NAME).write_bytes(raw)
                status = narrative_judge.judge(self.root, FAMILY, {}, samples=1)['status']
                self.assertEqual(status, 'invalid_or_empty_artifact')
                with self.assertRaises(replay._CandidateError):
                    replay._json_output(self.root, NAME, FAMILY)

    def test_quoted_brackets_do_not_change_node_budget(self):
        raw = json.dumps({'key"[{},]': 'escaped\\"[{},]', 'draws': [{}, [1]]}).encode()
        with patch.object(artifact_json, 'MAX_JSON_NODES', 6):
            self.assertEqual(artifact_json.load_evidence(raw)[1], 6)
        with patch.object(artifact_json, 'MAX_JSON_NODES', 5):
            with self.assertRaises(artifact_json.EvidenceLimit):
                artifact_json.load_evidence(raw)

    def test_required_compound_does_not_get_silently_truncated(self):
        data = {'cases': [_case(25), _case(10)]}
        data['cases'][1]['bootstrap']['observed']['cov'] = [[0.123456789] * 100] * 100
        (self.root / NAME).write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaises(narrative_judge.JudgeInfrastructureError) as exc:
            narrative_judge.judge(self.root, FAMILY, {}, samples=1)
        self.assertEqual(exc.exception.diagnostics['reason'], 'input_context_capacity')


if __name__ == '__main__':
    unittest.main()
