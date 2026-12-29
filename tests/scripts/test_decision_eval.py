import copy
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('decision_eval', ROOT / 'scripts/eval-routing.py')
EVAL = importlib.util.module_from_spec(spec); spec.loader.exec_module(EVAL)
from validation_utils import decision_eval_contract_errors


class DecisionTests(unittest.TestCase):
    def test_compatibility_inventory_matches_unique_current_fixture_ids(self):
        expected = {'routing_cases': 326, 'capability_cases': 62}
        actual = {}
        for key, path in (('routing_cases', EVAL.CASES), ('capability_cases', EVAL.CAPABILITY_CASES)):
            with self.subTest(fixture=key):
                cases = EVAL.load_yaml_file(path)['cases']
                ids = [case['id'] for case in cases]
                self.assertTrue(all(isinstance(value, str) and value.strip() for value in ids))
                self.assertEqual(len(ids), len(set(ids)))
                actual[key] = len(ids)
        self.assertEqual(expected, actual)
        self.assertEqual(expected, EVAL.decision_eval_authority(EVAL.CORE_CONTRACTS)['compatibility_baseline'])

    def test_compatibility_declaration_rejects_missing_or_forged_counts(self):
        for baseline in (
            {}, {'routing_cases': 326}, {'capability_cases': 62},
            {'routing_cases': 249, 'capability_cases': 62},
            {'routing_cases': 307, 'capability_cases': 62},
            {'routing_cases': 324, 'capability_cases': 62},
            {'routing_cases': 327, 'capability_cases': 62},
            {'routing_cases': 325, 'capability_cases': 62},
            {'routing_cases': 326, 'capability_cases': 61},
            {'routing_cases': 326, 'capability_cases': 63},
        ):
            with self.subTest(baseline=baseline):
                data = copy.deepcopy(EVAL.CORE_CONTRACTS)
                data['decision_eval_contract']['compatibility_baseline'] = baseline
                self.assertTrue(any('compatibility_baseline' in error for error in decision_eval_contract_errors(data)))
        data = copy.deepcopy(EVAL.CORE_CONTRACTS)
        del data['decision_eval_contract']['compatibility_baseline']
        self.assertTrue(decision_eval_contract_errors(data))

    def test_adjacent_cases_use_real_oracle(self):
        self.assertEqual([], EVAL.evaluate_decision_cases()['errors'])

    def test_wrong_expertise_is_rejected(self):
        case = {'id': 'wrong', 'prompt': 'Implement a bounded backend service fix.',
                'expected': {'primary_skill': 'frontend-change-builder'}}
        self.assertEqual('fail', EVAL.evaluate_decision_document({'cases': [case]})['status'])

    def test_empty_or_unknown_expectation_cannot_pass(self):
        for expected in ({}, {'missing-field': None}):
            case = {'id': 'empty', 'prompt': 'Implement a bounded backend service fix.', 'expected': expected}
            self.assertEqual('fail', EVAL.evaluate_decision_document({'cases': [case]})['status'])

    def test_required_expertise_is_checked_without_pinning_combination(self):
        case = {'id': 'required', 'prompt': 'Review the actual diff.',
                'expected': {'start_profile': 'review-agent'}, 'required_skills': ['offline-sync-conflict-resolution']}
        self.assertEqual('fail', EVAL.evaluate_decision_document({'cases': [case]})['status'])
        case['required_skills'] = ['code-review']
        self.assertEqual('pass', EVAL.evaluate_decision_document({'cases': [case]})['status'])
        for label, prompt, expected, required, excluded in (
            (
                'usage-review-only-diff',
                'Review only. Do not edit files. Inspect the current diff and every changed file for correctness.',
                {'start_profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor'},
                ['code-review'],
                ['engineering-change-analysis'],
            ),
            (
                'zh-diff-review',
                '请评审当前 diff 的正确性与兼容性。',
                {'start_profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor'},
                ['code-review'],
                ['engineering-change-analysis'],
            ),
            (
                'readme-dup-order-fix',
                'Fix the duplicate order creation on payment retries. Preserve the callback response and add a regression test.',
                {'start_profile': 'task-agent', 'primary_skill': 'backend-change-builder'},
                [],
                ['quality-test-gate'],
            ),
            (
                'zh-pr-review-no-edit',
                '请 review 这个 PR，不要修改',
                {'start_profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor'},
                ['code-review'],
                ['engineering-change-analysis'],
            ),
            (
                'zh-migration-docs-only',
                '只 review 这份数据库迁移说明文档，检查步骤描述是否准确。',
                {'start_profile': 'review-agent', 'primary_skill': 'change-documentation-gate'},
                [],
                ['delivery-release-gate', 'release-rollback', 'version-compatibility'],
            ),
            (
                'zh-high-risk-brief',
                '请评审这份涉及关键路径和核心架构边界的高风险 Engineering Brief。',
                {'start_profile': 'review-agent', 'primary_skill': 'high-risk-design-review'},
                [],
                ['engineering-artifact-review'],
            ),
            (
                'zh-extension-lifecycle',
                '修复浏览器扩展后台生命周期异常导致消息丢失的问题。',
                {'start_profile': 'task-agent', 'primary_skill': 'installed-client-change-builder'},
                ['hosted-app-extension'],
                ['frontend-change-builder'],
            ),
        ):
            with self.subTest(case=label):
                payload = {
                    'id': label,
                    'prompt': prompt,
                    'expected': expected,
                    'required_skills': required,
                    'excluded_skills': excluded,
                }
                self.assertEqual('pass', EVAL.evaluate_decision_document({'cases': [payload]})['status'])

    def test_excluded_expertise_is_checked(self):
        case = {'id': 'excluded', 'prompt': 'Review the actual diff.',
                'expected': {'start_profile': 'review-agent'}, 'excluded_skills': ['code-review']}
        self.assertEqual('fail', EVAL.evaluate_decision_document({'cases': [case]})['status'])
        negated = {
            'id': 'negated-review',
            'prompt': 'Explain the engineering brief and task plan; do not review them.',
            'expected': {'start_profile': 'analysis-agent'},
            'excluded_skills': ['engineering-artifact-review', 'ai-code-review-refactor'],
        }
        self.assertEqual('pass', EVAL.evaluate_decision_document({'cases': [negated]})['status'])


if __name__ == '__main__':
    unittest.main()
