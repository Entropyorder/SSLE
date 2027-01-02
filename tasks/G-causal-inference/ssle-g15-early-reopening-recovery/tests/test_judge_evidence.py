import unittest

from common import Invalid, canonical, digest, strict_json
from judge import BINARY_VERSION, _encode_review_context, response_schema, validate_response


class JudgeEvidenceTests(unittest.TestCase):
    def test_repeat_replay_evidence_fits_without_losing_citation_or_digest(self):
        rows = [{'criterion_id': 'causal_15.CO1'}]
        # A long scientific table published in both the submission and the replay.
        table = '\n'.join(f'Mississippi spending window {i:06}: effect α = 1.26' for i in range(12_000))
        records = {
            'submitted.R000001': {'location': 'submitted:analysis.ipynb:cell:7:output:1',
                                  'kind': 'table', 'text': table},
            'rebuilt.R000001': {'location': 'rebuilt:analysis.ipynb:cell:7:output:2',
                                'kind': 'table', 'text': table},
            'rebuilt.R000002': {'location': 'rebuilt:analysis.ipynb:cell:9:output:1',
                                'kind': 'table', 'text': table[:500] + 'different donor'},
        }
        registry = {'records': records, 'images': []}
        context = {'schema_version': BINARY_VERSION, 'rubric_revision': BINARY_VERSION,
                   'evaluation_id': 'g15-test', 'task_id': 'causal_15',
                   'evidence_digest': digest(registry), 'rubric_digest': digest(rows)}
        packet = {**context, 'checklist': rows, **registry}
        schema = response_schema(context, rows)
        cap = 1_000_000
        self.assertGreater(len(canonical({'trusted_review_context': packet,
                                          'required_response_schema': schema}).encode()), cap)
        wire = strict_json(_encode_review_context(packet, schema, cap))['trusted_review_context']
        wire_records = wire['records']
        replay = wire_records['rebuilt.R000001']
        self.assertNotIn('text', replay)
        reconstructed = {}
        for rid, record in wire_records.items():
            record = dict(record)
            if 'text_ref' in record:
                record['text'] = wire_records[record.pop('text_ref')]['text']
            reconstructed[rid] = record
        self.assertEqual(digest({**registry, 'records': reconstructed}), wire['evidence_digest'])

        ref = {'record_id': 'rebuilt.R000001', 'location': replay['location'],
               'quote': 'Mississippi spending window 000000: effect α = 1.26'}
        response = {**context, 'assessment_status': 'scored',
                    'criteria': [{**rows[0], 'passed': True, 'evidence_refs': [ref],
                                  'rationale': 'The replay records the spending estimate.'}]}
        validate_response(canonical(response), context, rows, records)
        ref['location'] = wire_records[replay['text_ref']]['location']
        with self.assertRaises(Invalid) as wrong_location:
            validate_response(canonical(response), context, rows, records)
        self.assertEqual(wrong_location.exception.code, 'judge_hallucinated_reference')

    def test_unique_utf8_evidence_still_fails_when_over_budget(self):
        records = {'submitted.R000001': {'location': 'submitted:analysis.ipynb:cell:7:output:1',
                                         'kind': 'table', 'text': 'α' * 550_000}}
        with self.assertRaises(Invalid) as over_budget:
            _encode_review_context({'records': records}, {}, 1_000_000)
        self.assertEqual(over_budget.exception.code, 'judge_context_budget_exceeded')


if __name__ == '__main__':
    unittest.main()
