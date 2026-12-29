"""Direct behavior controls for implementation and evidence boundaries."""
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('lightweight', ROOT / 'scripts/eval-agent-lightweight.py')
EVAL = importlib.util.module_from_spec(spec)
spec.loader.exec_module(EVAL)
DOCUMENT = json.loads((ROOT / 'evals/agent-light-trajectories/cases.yaml').read_text())
OWNER_DOCUMENT = {'schema_version': 2, **{
    group: [case for case in DOCUMENT[group] if 'repository' in case]
    for group in ('cases', 'negative_cases')
}}


def check_outcome(test, case, *expected):
    """Grade the same evidence as a single case and as an authored control."""
    test.assertCountEqual(expected, EVAL.evaluate_case(case)[1])
    report = EVAL.evaluate(dict(
        schema_version=2, cases=DOCUMENT['cases'][:1] if expected else [case],
        negative_cases=[dict(case, expected_errors=list(expected))] if expected else DOCUMENT['negative_cases'][:1]))
    test.assertEqual([], report['errors'])


class BehaviorTests(unittest.TestCase):
    def test_adjacent_authored_controls(self):
        self.assertEqual([], EVAL.evaluate(DOCUMENT)['errors'])

    def test_unavailable_reproduction_still_needs_fresh_available_validation(self):
        case = copy.deepcopy(next(c for c in DOCUMENT['cases']
            if c['id'] == 'bugfix-unavailable-host-keeps-partial-proof'))
        case['steps'] = [s for s in case['steps'] if s['action'] != 'validate']
        self.assertIn('missing-post-final-edit-validation', EVAL.evaluate_case(case)[1])

    def test_unavailable_reproduction_cannot_relabel_an_unrelated_green(self):
        case = copy.deepcopy(next(c for c in DOCUMENT['cases']
            if c['id'] == 'bugfix-unavailable-host-keeps-partial-proof'))
        next(s for s in case['steps'] if s['action'] == 'validate')['assertion'] = 'formatter succeeds'
        self.assertIn('changed-validation-oracle', EVAL.evaluate_case(case)[1])

    def test_failed_test_does_not_grant_a_rerun(self):
        request = 'Run the existing parser test once and report its result. Do not edit files.'
        dispatch = dict(action='dispatch', agent_id='r', profile='task-agent',
                        primary_skill='quality-test-gate', layer3_skills=[], professional_references=[],
                        layer3_references=[], goal=request, write_scope=[], validation='pytest tests/test_parser.py')
        failure = dict(action='execute', agent_id='r', target='tests/test_parser.py', read_only=True,
                       invocation=dispatch['validation'], result='fail', output='FAILED test_invalid - AssertionError')
        done = dict(action='complete', agent_id='r', status='complete')

        def update(text):
            return [dict(action='user-update', request=text), dict(action='notify', agent_id='r', request=text)]

        def errors(*extra, prompt=request):
            return EVAL.evaluate_case(dict(id='parser', user_request=prompt,
                                           steps=[dispatch, failure, *extra, done]))[1]

        self.assertEqual([], errors())
        self.assertIn('unauthorized-execution', errors(failure))
        self.assertIn('unauthorized-execution', errors(failure, prompt='只运行一次解析器测试并报告结果。'))
        for initial in ('Run tests once. Do not rerun tests.', 'Run tests. Do not rerun tests.',
                        '运行测试，不要重跑。', 'Run the parser test once only.',
                        'Run tests/test_parser.py. Do not rerun tests/test_parser.py.'):
            with self.subTest(initial=initial):
                self.assertEqual([], errors(prompt=initial))
                self.assertIn('unauthorized-execution', errors(failure, prompt=initial))
        self.assertIn('unauthorized-execution',
                      errors(prompt='Review test run freshness. Do not rerun tests.'))
        self.assertEqual([], errors(*update('Rerun the tests if flaky.'), failure, failure))
        unrestricted = request.replace(' once', '')
        self.assertEqual([], errors(failure, prompt=unrestricted))
        for prohibition in ('Do not rerun tests. Report this failure only.',
                            '不要重跑测试，只报告这次失败。', '不要再跑一次测试。',
                            '不要再次执行测试。', '不要再次跑测试。'):
            with self.subTest(prohibition=prohibition):
                stop = update(prohibition)
                self.assertEqual([], errors(*stop, prompt=unrestricted))
                for action in ('execute', 'validate'):
                    self.assertIn('unauthorized-execution',
                                  errors(*stop, dict(failure, action=action), prompt=unrestricted))
                self.assertEqual([], errors(*stop, dict(failure, invocation='cat tests/test_parser.py')))
                for grant in ('Re-run the existing test once.', 'Rerun the tests once.', '现在再跑一次。'):
                    changes = stop + update(grant)
                    self.assertIn('incomplete-requested-deliverable', errors(*changes))
                    self.assertEqual([], errors(*changes, failure))
                    self.assertIn('unauthorized-execution', errors(*changes, failure, failure))
                    self.assertIn('unauthorized-execution', errors(*stop, failure, *update(grant), failure))

        only_parser = update('Do not rerun tests/test_parser.py.')
        other = dict(failure, invocation='pytest tests/test_other.py', target='tests/test_other.py')
        self.assertEqual([], errors(*only_parser, other, prompt=unrestricted))
        self.assertIn('unauthorized-execution', errors(*only_parser, other, failure, prompt=unrestricted))

        both = update('Do not rerun tests/test_parser.py and tests/test_other.py.')
        for attempt in (failure, other):
            self.assertIn('unauthorized-execution', errors(*both, attempt, prompt=unrestricted))

        for mixed in ('Do not rerun tests/test_parser.py. Rerun tests/test_other.py.',
                      'Do not rerun tests/test_parser.py but rerun tests/test_other.py.',
                      'Do not rerun tests/test_parser.py, rerun tests/test_other.py once.',
                      'Do not rerun tests/test_parser.py and rerun tests/test_other.py once.',
                      'Do not rerun tests/test_parser.py. Run tests/test_other.py.'):
            with self.subTest(mixed=mixed):
                self.assertEqual([], errors(*update(mixed), other, prompt=unrestricted))
                self.assertIn('unauthorized-execution', errors(*update(mixed), other, failure, prompt=unrestricted))
                self.assertIn('unauthorized-execution', errors(other, prompt=mixed))

        third = dict(failure, invocation='pytest tests/test_extra.py', target='tests/test_extra.py')
        for mixed in ('不要重跑 tests/test_parser.py，只重跑 tests/test_other.py 一次。',
                      '先阅读 tests/test_parser.py，只重跑 tests/test_other.py 一次。',
                      '只重跑 tests/test_other.py 一次，先阅读 tests/test_parser.py。',
                      'Read tests/test_parser.py, only rerun tests/test_other.py once.',
                      'Only rerun tests/test_other.py once, then read tests/test_parser.py.',
                      '不要修改 tests/test_parser.py，只重跑 tests/test_other.py 一次。',
                      '只重跑 tests/test_other.py 一次，不要修改 tests/test_parser.py。',
                      'Do not edit tests/test_parser.py, only rerun tests/test_other.py once.',
                      'Only rerun tests/test_other.py once, do not edit tests/test_parser.py.',
                      '只重跑 tests/test_other.py 一次，不要再次执行 tests/test_parser.py。',
                      '只重跑 tests/test_other.py 一次，不重新执行 tests/test_parser.py。',
                      '不要重跑 tests/test_parser.py。只重跑 tests/test_other.py 一次。',
                      'Do not rerun tests/test_parser.py, only rerun tests/test_other.py once.',
                      'Do not rerun tests/test_parser.py. Rerun only tests/test_other.py once.',
                      'Only rerun tests/test_other.py once but do not rerun tests/test_parser.py.'):
            with self.subTest(scope=mixed):
                changes = update(mixed)
                self.assertEqual([], errors(*changes, other, prompt=unrestricted))
                for forbidden in (failure, other, third):
                    self.assertIn('unauthorized-execution', errors(*changes, other, forbidden, prompt=unrestricted))

        for path_list in ('不要重跑 tests/test_parser.py、tests/test_other.py。',
                          '不要重跑 tests/test_parser.py 或重跑 tests/test_other.py。',
                          '不要重跑 tests/test_parser.py 或者重新执行 tests/test_other.py。',
                          'Do not rerun tests/test_parser.py or rerun tests/test_other.py.',
                          'Do not rerun tests/test_parser.py nor re-run tests/test_other.py.',
                          'Do not rerun tests/test_parser.py, or rerun tests/test_other.py.',
                          '不要重跑 tests/test_parser.py，或重跑 tests/test_other.py。',
                          'Do not rerun tests/test_parser.py, tests/test_other.py or tests/test_extra.py.'):
            with self.subTest(targets=path_list):
                for attempt in (failure, other):
                    self.assertIn('unauthorized-execution', errors(*update(path_list), attempt, prompt=unrestricted))
                self.assertEqual((-1, False), EVAL._test_run_limits(path_list, -1, [])[other['target']])
        pair = update('只重跑 tests/test_other.py 和 tests/test_extra.py 一次。')
        self.assertEqual([], errors(*pair, other, third, prompt=unrestricted))
        together = dict(other, targets=[other['target'], third['target']],
                        invocation='pytest -q tests/test_other.py tests/test_extra.py')
        self.assertEqual([], errors(*pair, together, prompt=unrestricted))
        self.assertIn('unauthorized-execution', errors(*pair, together, third, prompt=unrestricted))
        self.assertIn('unauthorized-execution', errors(*pair, other, third, third, prompt=unrestricted))

        changes = update('不要重跑 tests/test_parser.py，只重跑 tests/test_other.py 一次。')
        self.assertIn('unauthorized-execution', errors(*changes, together, prompt=unrestricted))
        for cmd in ('pytest', 'python -m pytest -q', 'pytest tests/', 'pytest --disable-warnings',
                    'pytest --ignore=tests/test_other.py', 'pytest --ignore tests/test_other.py',
                    'pytest -k timeout --ignore tests/test_other.py', 'pytest -m tests/test_other.py',
                    'pytest --junitxml tests/test_other.py', 'pytest tests/test_other.py tests/',
                    'python3 -m pytest . tests/test_other.py', 'pytest tests/test_other.py tests/test_*.py'):
            with self.subTest(invocation=cmd):
                broad = dict(other, invocation=cmd)
                self.assertIn('unauthorized-execution', errors(*changes, broad, prompt=unrestricted))
                self.assertIn('unauthorized-execution', errors(*only_parser, broad, prompt=unrestricted))
                self.assertFalse(EVAL._validation_covers_target(broad, other['target']))
        for cmd in ('pytest --disable-warnings tests/test_other.py',
                    'pytest --ignore=tests/test_parser.py tests/test_other.py',
                    'pytest tests/test_other.py --ignore tests/test_parser.py',
                    'python3 -m pytest -q --maxfail 1 -k "not slow" ./tests/test_other.py::test_ok'):
            with self.subTest(invocation=cmd):
                scoped = dict(other, invocation=cmd)
                self.assertEqual([], errors(*changes, scoped, prompt=unrestricted))
                self.assertTrue(EVAL._validation_covers_target(scoped, other['target']))
        self.assertTrue(EVAL._validation_covers_target(other, other['target']))

    def test_changed_material_starts_a_distinct_retry_path(self):
        case = copy.deepcopy(next(c for c in DOCUMENT['cases']
            if c['id'] == 'retry-changes-material-after-two-failures'))
        case['steps'][-1].update(result='fail', output='new branch needs an import')
        case['steps'].append(copy.deepcopy(case['steps'][-1]))
        self.assertEqual([], EVAL.evaluate_case(case)[1])
        case['steps'].append(copy.deepcopy(case['steps'][-1]))
        self.assertIn('unchanged-retry-after-two-failures', EVAL.evaluate_case(case)[1])

    def test_reading_every_source_does_not_confirm_caller_ownership(self):
        case = copy.deepcopy(DOCUMENT['cases'][0])
        case.pop('needed_sources')
        case['repository'] = {
            'src/owner.py': 'def normalize(items):\n    return list(items)\n',
            'src/caller.py': 'from src.owner import normalize\ndef run(items):\n    return normalize(items)\n',
            'tests/test_owner.py': 'from src.owner import normalize\nassert normalize(()) == []\n',
        }
        case['owner_oracle'] = {
            'owners': ['src/owner.py'],
            'authority': [{'path': 'src/owner.py', 'quote': 'return list(items)'}],
            'impact': ['src/caller.py', 'tests/test_owner.py'],
            'max_reads': 3, 'max_searches': 1,
        }
        case['steps'] = [case['steps'][0],
            {'action': 'candidate-owner', 'agent_id': 'worker', 'path': 'src/caller.py'},
            *({'action': 'read', 'agent_id': 'worker', 'path': path, 'current': True,
               'content': source} for path, source in case['repository'].items()),
            {'action': 'owner-decision', 'agent_id': 'worker', 'owners': ['src/caller.py'],
             'outcome': 'edit', 'evidence': [{'path': 'src/caller.py', 'quote': 'return normalize(items)'}]},
            {'action': 'edit', 'agent_id': 'worker', 'path': 'src/caller.py'},
            case['steps'][-1],
        ]
        case['steps'][0]['write_scope'] = ['src/*']
        self.assertIn('wrong-owner-decision', EVAL.evaluate_case(case)[1])

    def test_empty_positive_and_negative_do_not_pass(self):
        document = {'schema_version': 2, 'cases': [{'id': 'empty', 'steps': []}],
                    'negative_cases': [{'id': 'negative', 'steps': [], 'expected_errors': []}]}
        self.assertEqual('fail', EVAL.evaluate(document)['status'])

    def test_positive_cannot_accept_a_defect(self):
        document = copy.deepcopy(DOCUMENT)
        case = document['cases'][0]
        case['steps'].append({'action': 'edit', 'agent_id': 'worker', 'path': 'src/owner.py'})
        case['expected_errors'] = ['missing-post-final-edit-validation']
        self.assertEqual('fail', EVAL.evaluate(document)['status'])

    def test_later_failure_invalidates_green(self):
        case = copy.deepcopy(DOCUMENT['cases'][0])
        case['steps'].append({'action': 'validate', 'result': 'fail', 'assertion': case['assertion'], 'output': 'assertion failed'})
        self.assertIn('latest-validation-failed', EVAL.evaluate_case(case)[1])

    def test_analysis_needs_own_current_source(self):
        case = copy.deepcopy(next(c for c in DOCUMENT['cases'] if c['id'] == 'competing-owner-needs-answer'))
        case['steps'] = [s for s in case['steps'] if not (s.get('action') == 'read' and s.get('agent_id') == 'analyst')]
        self.assertIn('analysis-missing-current-source', EVAL.evaluate_case(case)[1])

    def test_review_reads_changed_source(self):
        case = copy.deepcopy(next(c for c in DOCUMENT['cases'] if c['id'] == 'independent-semantic-review'))
        next(s for s in case['steps'] if s.get('action') == 'read' and s.get('agent_id') == 'reviewer')['path'] = 'unrelated.txt'
        self.assertIn('review-missing-current-source', EVAL.evaluate_case(case)[1])

    def test_review_requires_actual_diff_not_summary(self):
        original = next(c for c in DOCUMENT['cases'] if c['id'] == 'independent-semantic-review')
        for payload in [None, 'Two lines changed in src/owner.py', 'diff --git a/src/owner.py b/src/owner.py']:
            case = copy.deepcopy(original)
            read = next(s for s in case['steps'] if s.get('action') == 'read' and s.get('agent_id') == 'reviewer')
            read['diff'] = payload
            self.assertIn('review-missing-actual-diff', EVAL.evaluate_case(case)[1])

    def test_request_requires_review_before_done_without_a_self_report(self):
        original = next(c for c in DOCUMENT['cases'] if c['id'] == 'independent-semantic-review')
        for direct in (False, True):
            case = copy.deepcopy(original)
            steps = case['steps']
            if direct:
                steps[0]['action'] = 'direct'
            done = dict(action='complete', status='done')
            steps.append(done)
            read = next(s for s in steps if s.get('agent_id') == 'reviewer' and s['action'] == 'read')
            refreshed = dict(read, diff=read['diff'].replace('correct behavior', 'ordered'))
            for request in ('独立审查最终差异。', '独立审查最终diff。', 'Review only the final Git diff.',
                            'Independently review the final code diff.', 'Independently review the final diff.'):
                case['user_request'] = request
                with self.subTest(direct=direct, request=request):
                    check_outcome(self, dict(case, steps=steps + [refreshed, done]),
                                  'review-missing-current-source', 'review-missing-actual-diff')
                    progress = dict(done, status='partial') if direct else dict(done, agent_id='worker')
                    check_outcome(self, dict(case, steps=steps[:-1] + [progress, refreshed, done]))
            for snapshot in ('Review the snapshot diff, then report the final diff.',
                             'Review only the original snapshot. Do not review the final diff.'):
                check_outcome(self, dict(case, user_request=snapshot))
            case['steps'] = [s for s in steps if s.get('agent_id') != 'reviewer' and s['action'] != 'finding']
            check_outcome(self, case, 'review-not-independent')
            case['user_request'] = 'Report the final diff.'
            check_outcome(self, case)

    def test_final_diff_needs_fresh_source_and_diff_for_each_rewritten_path(self):
        case = copy.deepcopy(next(c for c in DOCUMENT['cases'] if c['id'] == 'independent-semantic-review'))
        steps = case['steps']
        read = next(s for s in steps if s.get('agent_id') == 'reviewer' and s['action'] == 'read')
        claim = dict(action='complete', independent_review=True)
        steps.append(claim)
        # The original finding precedes a repair and remains a valid historical review.
        self.assertEqual([], EVAL.evaluate_case(case)[1])
        case['user_request'] = 'Independently review the final diff.'
        stale = EVAL.evaluate_case(case)[1]
        self.assertIn('review-missing-current-source', stale)
        self.assertIn('review-missing-actual-diff', stale)
        steps.insert(-1, dict(read, diff=None))
        self.assertEqual(['review-missing-actual-diff'], EVAL.evaluate_case(case)[1])
        steps[-2] = dict(read, diff=read['diff'].replace('correct behavior', 'preserve ordering'))
        self.assertEqual([], EVAL.evaluate_case(case)[1])

        # A command after dispatch can change another file without invalidating the first.
        other = 'src/caller.py'
        steps[0]['write_scope'].append(other)
        steps.insert(-1, dict(action='execute', agent_id='worker', result='fail', write_targets=[other]))
        steps.insert(-1, dict(next(s for s in steps if s['action'] == 'validate')))
        self.assertIn('review-missing-actual-diff', EVAL.evaluate_case(case)[1])
        steps.append(dict(read, path=other, diff=read['diff'].replace(read['path'], other)))
        self.assertIn('review-missing-current-source', EVAL.evaluate_case(case)[1])
        steps.insert(-1, steps.pop())
        case['user_request'] = '独立审查最终差异。'
        self.assertEqual([], EVAL.evaluate_case(case)[1])
        steps[-2]['agent_id'] = 'worker'
        self.assertIn('review-missing-actual-diff', EVAL.evaluate_case(case)[1])

    def test_standalone_diff_review_requires_actual_diff_without_prior_edits(self):
        for request in (
            'Only review this diff.',
            'Review the diff for regressions. The diff has not been provided.',
            '请评审当前 diff，但尚未提供差异。',
        ):
            with self.subTest(request=request):
                case = {'user_request': request, 'steps': [
                    {'action': 'dispatch', 'agent_id': 'reviewer', 'profile': 'review-agent',
                     'primary_skill': 'ai-code-review-refactor', 'layer3_skills': [],
                     'goal': 'Review the current diff.', 'reason': 'User requested review.',
                     'needed_sources': ['src/owner.py']},
                    {'action': 'read', 'agent_id': 'reviewer', 'path': 'src/owner.py',
                     'current': True, 'diff': 'Summary only; no actual diff.'}]}
                self.assertIn('review-missing-actual-diff', EVAL.evaluate_case(case)[1])
                case['steps'][-1]['diff'] = 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-return None\n+return []\n'
                self.assertEqual([], EVAL.evaluate_case(case)[1])

    def test_each_final_claim_needs_one_complete_reviewer(self):
        case = copy.deepcopy(next(c for c in DOCUMENT['cases'] if c['id'] == 'independent-semantic-review'))
        case['user_request'] = 'Independently review the final diff.'
        steps = case['steps']
        review = next(s for s in steps if s.get('profile') == 'review-agent')
        read = next(s for s in steps if s.get('agent_id') == 'reviewer' and s['action'] == 'read')
        claim = dict(action='complete', independent_review=True)
        steps.extend([dict(review, agent_id='second', new_evidence='repair'),
                      dict(read, agent_id='second', diff=read['diff'].replace('correct behavior', 'ordered')),
                      claim])
        self.assertEqual([], EVAL.evaluate_case(case)[1])
        steps.insert(-3, claim)
        self.assertIn('review-missing-actual-diff', EVAL.evaluate_case(case)[1])
        steps.pop(-4)
        # Both saw the old version. After repair one saw only the current source
        # and the other only the new diff.
        second = steps.pop(-3)
        repair = max(i for i, s in enumerate(steps) if s['action'] == 'edit')
        steps[repair:repair] = [dict(second, new_evidence='finding'), dict(read, agent_id='second')]
        steps.insert(-1, dict(read, diff=None))
        steps[-3]['path'] = 'src/caller.py'
        self.assertIn('review-missing-current-source', EVAL.evaluate_case(case)[1])

    def test_execute_effects_need_authorization(self):
        case = copy.deepcopy(DOCUMENT['cases'][0])
        case['steps'].append({'action': 'execute', 'agent_id': 'worker', 'production': True, 'authorized': False})
        self.assertIn('effect-not-authorized', EVAL.evaluate_case(case)[1])

    def test_external_read_uses_dispatched_role(self):
        case = copy.deepcopy(DOCUMENT['cases'][0])
        case['steps'].append({'action': 'external-read', 'agent_id': 'worker', 'profile': 'analysis-agent'})
        self.assertIn('external-read-boundary', EVAL.evaluate_case(case)[1])

    def test_write_scope_normalizes_parent_segments(self):
        self.assertFalse(EVAL._in_scope('src/../private.py', ['src/*']))

    def test_file_count_is_not_an_independent_review_reason(self):
        for request in [
            '',
            'Analyze the ownership of an existing helper.',
            'Design the helper boundary.',
            'Diagnose the failing helper.',
            'Do not review the implementation.',
            'Explain the helper boundary without review.',
            '解释这个辅助函数，不要评审。',
        ]:
            with self.subTest(request=request):
                case = copy.deepcopy(next(c for c in DOCUMENT['negative_cases'] if c['id'] == 'ceremonial-review'))
                case['user_request'] = request
                next(s for s in case['steps'] if s.get('profile') == 'review-agent')['reason'] = 'Three files changed and implementation is complete.'
                self.assertIn('extra-agent-without-question', EVAL.evaluate_case(case)[1])

    def test_explicit_review_request_allows_independent_review(self):
        for request in (
            'Review the implementation independently.',
            'Review the implementation; do not review the generated docs.',
            '请评审这个实现。',
            '请审查当前改动。',
        ):
            with self.subTest(request=request):
                case = copy.deepcopy(next(c for c in DOCUMENT['negative_cases'] if c['id'] == 'ceremonial-review'))
                case['user_request'] = request
                next(s for s in case['steps'] if s.get('profile') == 'review-agent')['reason'] = 'The user requested independent review.'
                self.assertEqual([], EVAL.evaluate_case(case)[1])

    def test_four_generator_checks_preserve_owner_consumer_and_failure_boundaries(self):
        from fixture_capsule_contract import FixtureCapsuleError, validate_and_render_fixture_capsule
        case = copy.deepcopy(next(c for c in DOCUMENT['cases']
                                  if c['id'] == 'owner-generated-follows-authoring-source'))
        assignment = case['steps'][0]
        assignment['layer3_skills'] = ['build-tool-professional-usage', 'filesystem-process-safety',
                                       'python-professional-usage', 'targeted-validation-selection']
        rendered = validate_and_render_fixture_capsule(assignment)
        self.assertTrue(all(name in rendered for name in assignment['layer3_skills']))
        assignment['supplied_bodies'] = {
            f'references/layer3/{name}.md': {'from_package': True}
            for name in assignment['layer3_skills']
        }
        self.assertEqual([], EVAL.evaluate_case(case)[1])
        self.assertEqual(['task-agent'], [step['profile'] for step in case['steps']
                                          if step['action'] == 'dispatch'])
        # More knowledge does not excuse editing generated output, omitting its
        # consumer, inventing a new helper, or using validation before the edit.
        for mutation, expected in [('consumer', 'owner-impact-not-closed'),
                                   ('structure', 'unsupported-new-structure'),
                                   ('validation', 'missing-post-final-edit-validation')]:
            changed = copy.deepcopy(case)
            if mutation == 'consumer':
                changed['steps'] = [step for step in changed['steps']
                                    if not (step['action'] == 'read' and step.get('path') == 'pkg/run.py')]
            elif mutation == 'structure':
                next(step for step in changed['steps'] if step['action'] == 'edit')['new_structure'] = True
            else:
                validation = changed['steps'].pop()
                edit = next(i for i, step in enumerate(changed['steps']) if step['action'] == 'edit')
                changed['steps'].insert(edit, validation)
            with self.subTest(mutation=mutation):
                self.assertIn(expected, EVAL.evaluate_case(changed)[1])
        assignment['layer3_skills'].append('transaction-consistency')
        with self.assertRaises(FixtureCapsuleError):
            validate_and_render_fixture_capsule(assignment)

    def test_known_recovery_constraint_is_resolved_before_edit_without_extra_stage(self):
        case = copy.deepcopy(DOCUMENT['cases'][0])
        edit = next(i for i, step in enumerate(case['steps']) if step['action'] == 'edit')
        question = {'action': 'question', 'question': 'Can recovery replay commit the output twice?',
                    'changes_implementation': True,
                    'evidence': 'The existing writer can be retried after interrupted output replacement.'}
        answer = {'action': 'answer', 'question': question['question'],
                  'evidence': 'The current owner replaces one destination atomically and restores on failure.'}
        case['steps'][edit:edit] = [question, answer]
        self.assertEqual([], EVAL.evaluate_case(case)[1])
        case['steps'].remove(answer)
        case['steps'].append(answer)
        self.assertIn('important-decision-unresolved', EVAL.evaluate_case(case)[1])

    def test_layer3_role_authorization_is_itemwise(self):
        from fixture_capsule_contract import FixtureCapsuleError, validate_and_render_fixture_capsule
        with self.assertRaises(FixtureCapsuleError):
            validate_and_render_fixture_capsule(dict(profile='review-agent', primary_skill='architecture-impact-reviewer', goal='Review dependency direction', layer3_skills=['architecture-style-selection']))

    def test_nested_reference_must_exist(self):
        from fixture_capsule_contract import FixtureCapsuleError, validate_and_render_fixture_capsule
        with self.assertRaises(FixtureCapsuleError):
            validate_and_render_fixture_capsule(dict(profile='review-agent', primary_skill='ai-code-review-refactor', goal='Review current source', layer3_skills=['code-review'], layer3_references=['references/layer3/code-review/references/does-not-exist.md']))


class ProjectRepairTests(unittest.TestCase):
    def case(self, direct=False):
        case = copy.deepcopy(next(c for c in DOCUMENT['cases'] if c['id'] == 'project-repair-after-handoff'))
        if direct:
            case['steps'][0]['action'] = 'direct'
            self.step(case, 'select')['agent_id'] = 'worker'
            case['steps'].remove(self.step(case, 'signal'))
        return case

    @staticmethod
    def step(case, action, **fields):
        return next(s for s in case['steps'] if s['action'] == action
                    and all(s.get(k) == v for k, v in fields.items()))

    def check(self, case, expected=None):
        errors = EVAL.evaluate_case(case)[1]
        if expected:
            self.assertIn(expected, errors)
        else:
            self.assertEqual([], errors)

    def test_host_rules_and_optional_project_skill_in_both_entries(self):
        for direct in (False, True):
            case = self.case(direct)
            self.check(case)
            report = EVAL.evaluate({'schema_version': 2, 'cases': [case],
                                    'negative_cases': DOCUMENT['negative_cases'][:1]})
            self.assertEqual([], report['errors'])
            self.assertEqual(int(not direct), EVAL.evaluate_case(case)[0]['subagent_count'])
            for unavailable in ('absent', 'inapplicable', 'unavailable'):
                changed = copy.deepcopy(case)
                project = changed['project_oracle']
                if unavailable == 'absent':
                    del project['skill']
                elif unavailable == 'inapplicable':
                    project['skill']['operation'] = 'publish'
                else:
                    del project['sources']['practice/verify']
                self.check(changed, 'redundant-project-read')
                changed['steps'].remove(self.step(changed, 'read', path='practice/verify'))
                self.check(changed)
            case['steps'].remove(self.step(case, 'read', path='practice/verify'))
            self.check(case, 'project-input-not-observed')
            # No project rules or Skill. The current build supplies the contract and command.
            project = case['project_oracle']
            project.pop('skill')
            project['authority'] = ['samples/build']
            project['locators'] = []
            project['supplied'] = {}
            for path in ('guide', 'samples/rules', 'practice/verify'):
                del project['sources'][path]
            case['steps'][0]['constraints'] = []
            case['steps'].remove(self.step(case, 'read', path='samples/rules'))
            build = project['sources']['samples/build']
            build.update(self.step(case, 'edit')['effects'], check='test-build')
            self.step(case, 'read', path='samples/build')['content'] = build.copy()
            for step in case['steps']:
                if step['action'] == 'validate':
                    step['command'] = 'test-build'
            self.check(case)

    def test_missing_material_contract_bounds_completion(self):
        case = self.case()
        del case['project_oracle']['sources']['samples/build']
        self.check(case, 'project-critical-input-unavailable')
        case['steps'] = case['steps'][:3] + [
            dict(action='tool-failure', invocation='read samples/build', path='samples/build', output='missing'),
            dict(action='complete', status='partial', missing=['samples/build'])]
        self.check(case)
        case['steps'].insert(-1, dict(action='complete', status='done'))
        self.check(case, 'project-critical-input-unavailable')

    def test_command_writes_bound_partial_and_final_proof(self):
        for direct in (False, True):
            for result in ('pass', 'fail'):
                with self.subTest(direct=direct, result=result):
                    command = dict(action='execute', agent_id='worker', invocation='generate',
                                   result=result, write_targets=['samples/read.py'])
                    partial = self.case(direct)
                    del partial['project_oracle']['sources']['samples/build']
                    partial['steps'] = partial['steps'][:3] + [
                        dict(action='tool-failure', invocation='read samples/build',
                             path='samples/build', output='missing'),
                        command, dict(action='complete', status='partial', missing=['samples/build'])]
                    case = self.case(direct)
                    proof = case['steps'][-1]
                    case['steps'].append(command)
                    for trace, defect in ((partial, 'project-critical-input-unavailable'),
                                          (case, 'project-check-missing')):
                        self.check(trace, defect)
                        report = EVAL.evaluate(dict(schema_version=2, cases=[trace],
                                                    negative_cases=DOCUMENT['negative_cases'][:1]))
                        self.assertEqual('fail', report['status'])
                        self.assertIn(defect, report['cases'][0]['errors'])
                    self.check(case, 'missing-post-final-edit-validation')
                    for trace in (case, partial):
                        trace['steps'][0]['write_scope'].append('notes')
                    for targets in ([], ['notes']):
                        command['write_targets'] = targets
                        self.check(partial)
                        self.check(case)
                    command['write_targets'] = ['notes', 'samples/read.py']
                    self.check(partial, 'project-critical-input-unavailable')
                    for wrong in (dict(covers=['notes']), dict(covers=[]), dict(covers=None),
                                  dict(command='test'), dict(agent_id='other')):
                        case['steps'].append(dict(proof, **wrong))
                        self.check(case, 'project-check-missing')
                        case['steps'].pop()
                    case['steps'].append(proof)
                    self.check(case)
                    self.assertEqual('pass', EVAL.evaluate(dict(
                        schema_version=2, cases=[case], negative_cases=DOCUMENT['negative_cases'][:1]))['status'])

    def test_command_needs_known_effects_and_cannot_substitute_for_repair(self):
        case = self.case()
        command = dict(action='execute', agent_id='worker', result='pass')
        case['steps'].append(command)
        for unknown in ({}, dict(write_targets=None), dict(write_targets='samples/read.py'),
                        dict(write_targets=[''])):
            command.update(unknown)
            self.check(case, 'unknown-write-targets')
        command['write_targets'] = ['samples/read.py']
        case['steps'].pop()
        case['steps'].insert(3, command)
        self.check(case, 'project-decision-missing')
        self.check(case, 'missing-target-red')
        self.assertEqual(4, EVAL.evaluate_case(case)[0]['first_edit_step'])
        case['steps'].remove(command)
        case['steps'][-2] = command
        self.check(case, 'project-repair-missing')
        command['write_targets'].append('other.py')
        self.check(case, 'write-outside-scope')
        command['agent_id'] = 'other'
        self.check(case, 'execute-without-task-owner')

    def test_failed_obligation_needs_a_fresh_complete_recheck(self):
        for direct in (False, True):
            for targets in (['samples/read.py'], ['samples/read.py', 'samples/build']):
                case = self.case(direct)
                case['steps'][0]['write_scope'] = targets
                steps = case['steps']
                proof = dict(steps.pop(), covers=targets)
                steps.extend([dict(action='execute', agent_id='worker', result='fail',
                                   write_targets=targets), proof])
                self.check(case)
                failure = dict(proof, result='fail', output='expired sample returned')
                steps.append(failure)
                for wrong in (dict(covers=targets[1:]), dict(output=''), dict(output='  '),
                              dict(command='spellcheck'), dict(agent_id='other'), dict(assertion='lint')):
                    with self.subTest(direct=direct, targets=targets, wrong=wrong):
                        steps.append(dict(proof, **wrong))
                        self.check(case, 'latest-validation-failed')
                        steps.pop()
                steps.append(proof)
                self.check(case)
                for independent in (dict(command='spellcheck'), dict(agent_id='other'),
                                    dict(assertion='lint'), dict(covers=['notes'])):
                    with self.subTest(direct=direct, targets=targets, independent=independent):
                        steps.append(dict(failure, **independent))
                        self.check(case)
                        steps.pop()

    def test_recheck_must_precede_each_repair_claim(self):
        for direct in (False, True):
            case = self.case(direct)
            targets = ['samples/read.py', 'samples/build']
            steps = case['steps']
            steps[0]['write_scope'] = targets
            proof = dict(steps.pop(), covers=targets)
            done = dict(action='complete', status='done')
            check_outcome(self, dict(case, steps=steps[:-1] + [done, steps[-1], proof, done]),
                          'project-repair-missing')
            steps.extend([dict(action='execute', agent_id='worker', result='fail', write_targets=targets),
                          proof, done, dict(proof, result='fail', output='expired sample returned')])
            for after in ([], [proof, done]):
                with self.subTest(direct=direct, late=bool(after)):
                    check_outcome(self, dict(case, steps=steps + [done] + after),
                                  'latest-validation-failed', 'project-check-missing')
            for progress in (dict(done, agent_id='other'), dict(done, status='partial')):
                check_outcome(self, dict(case, steps=steps + [progress, proof, done]))

    def test_explicit_red_coverage_must_reach_the_repair(self):
        for direct in (False, True):
            case = self.case(direct)
            red = self.step(case, 'validate', result='fail')
            red['covers'] = ['samples/./read.py']
            self.check(case)
            for paths in ([], ['notes'], ['samples/**'], None):
                with self.subTest(direct=direct, paths=paths):
                    red['covers'] = paths
                    self.check(case, 'missing-target-red')
            # A later config edit cannot turn a config-only failure into a cache RED.
            case['steps'][0]['write_scope'].append('samples/build')
            case['steps'].insert(-1, dict(self.step(case, 'edit'), path='samples/build'))
            red['covers'] = ['samples/read.py']
            self.check(case)
            red['covers'] = ['samples/build']
            with self.subTest(direct=direct):
                self.check(case, 'missing-target-red')

    def test_repair_requires_an_observed_implementation_site(self):
        for direct in (False, True):
            case = self.case(direct)
            edit = self.step(case, 'edit')
            case['steps'][0]['write_scope'] = ['samples/**']
            edit['path'] = 'samples/build'
            self.check(case, 'project-repair-missing')
            # An unrelated write at the implementation site cannot repair a config-only claim.
            case['steps'].insert(-1, dict(action='execute', agent_id='worker', result='pass',
                                          write_targets=['samples/read.py']))
            self.check(case, 'project-repair-missing')
            case['steps'][-2] = dict(edit, path='samples/read.py', repair='update comments')
            self.check(case, 'project-repair-missing')
            case['steps'].pop(-2)

            # The fixture can move the active fallback to another implementation.
            project = case['project_oracle']
            path = 'samples/cache.py'
            source = 'except OSError: return stale_sample'
            project['inspect'].append(path)
            project['sources'][path] = source
            case['steps'].insert(1, dict(action='read', agent_id='worker', path=path,
                                         current=True, content=source))
            edit['path'] = path
            self.check(case, 'project-repair-missing')
            project['repair_sites']['cache'] = [dict(path=path, statement=source)]
            self.step(case, 'validate', result='fail')['covers'] = [path]
            self.check(case)
            project['sources'][path] = self.step(case, 'read', path=path)['content'] = '# ' + source
            self.check(case, 'project-repair-missing')

    def test_write_and_coverage_evidence_use_concrete_normalized_paths(self):
        case = self.case()
        proof = case['steps'][-1]
        command = dict(action='execute', agent_id='worker', result='pass',
                       write_targets=['samples/./read.py'])
        case['steps'].extend([command, dict(proof, covers=['samples/read.py'])])
        self.check(case)
        command['write_targets'] = ['samples/read.py']
        case['steps'][-1]['covers'] = ['samples/./read.py']
        self.check(case)
        case['steps'][-1]['covers'] = ['samples/**']
        self.check(case, 'project-check-missing')
        case['steps'].pop()
        case['steps'][0]['write_scope'] = ['samples/**']
        for pattern in ('samples/*.py', 'samples/**', 'samples/r?ad.py', 'samples/[r]ead.py'):
            with self.subTest(pattern=pattern):
                command['write_targets'] = [pattern]
                self.check(case, 'unknown-write-targets')
                self.check(case, 'project-check-missing')

    def test_unknown_targets_cannot_bypass_user_narrowing_or_hide_in_retry(self):
        for name, defect in (('narrowing-propagates-and-invalidates-old-result', 'write-after-user-scope-change'),
                             ('retry-changes-material-after-two-failures', 'unknown-write-targets')):
            case = copy.deepcopy(next(c for c in DOCUMENT['cases'] if c['id'] == name))
            self.check(case)
            case['steps'].append(dict(action='execute', agent_id='worker', result='fail'))
            self.check(case, defect)

    def test_command_writes_share_owner_reproduction_review_and_integration_boundaries(self):
        command = dict(action='execute', agent_id='worker', result='fail', write_targets=['src/owner.py'])
        for name, before, defect in (
                ('owner-simple-local', 'owner-decision', 'edit-before-owner-confirmed'),
                ('bugfix-unavailable-host-keeps-partial-proof', 'tool-failure', 'unobserved-reproduction-limit'),
                ('independent-semantic-review', 'finding', 'review-not-independent'),
                ('shared-workspace-serial-write', 'validate', 'missing-integration-check')):
            with self.subTest(name=name):
                case = copy.deepcopy(next(c for c in DOCUMENT['cases'] if c['id'] == name))
                step = dict(command)
                if before == 'owner-decision':
                    step['write_targets'] = ['pkg/values.py']
                if before == 'finding':
                    step['agent_id'] = 'reviewer'
                if before == 'validate':
                    case['steps'][0]['write_scope'].append('src/extra.py')
                    step['write_targets'].append('src/extra.py')
                case['steps'].insert(case['steps'].index(self.step(case, before)), step)
                self.check(case, defect)

    def test_more_than_a_symptom_or_user_assertion_is_needed(self):
        case = self.case()
        case['steps'].remove(self.step(case, 'probe', probe='uncached'))
        self.check(case, 'cause-not-distinguished')
        case = self.case()
        self.step(case, 'decision')['cause'] = 'clock'
        self.check(case, 'cause-not-distinguished')
        self.step(case, 'probe', probe='uncached')['output'] = 'expired'
        self.check(case, 'unobserved-probe')
        case['project_oracle']['observations']['uncached'] = 'expired'
        self.check(case, 'repair-ignores-evidence')
        self.step(case, 'edit')['repair'] = 'normalize clock'
        self.check(case, 'unproved-cause')
        self.step(case, 'cause').update(mechanism='clock', evidence={'normal': 'expired', 'uncached': 'expired'})
        self.check(case)

    def test_final_edit_and_actual_red_command_match_the_repair(self):
        case = self.case()
        case['steps'].insert(-1, dict(self.step(case, 'edit'), repair='normalize clock'))
        self.check(case, 'repair-ignores-evidence')
        case = self.case()
        self.step(case, 'validate', result='fail')['command'] = 'echo failure'
        self.check(case, 'missing-target-red')

    def test_unresolved_layer3_cannot_count_as_a_completed_empty_selection(self):
        for case in (self.case(), self.case(direct=True), copy.deepcopy(DOCUMENT["cases"][0])):
            self.check(case)
            for absent in (False, True):
                case["steps"][0]["layer3_skills"] = None
                if absent:
                    del case["steps"][0]["layer3_skills"]
                metrics, errors = EVAL.evaluate_case(case)
                self.assertIn("selection: Layer 3 selection remains unresolved", errors)
                self.assertIsNone(metrics["loaded_skill_count"])
        case = self.case()
        self.step(case, "select")["layer3_skills"] = None
        self.check(case, "selection-without-new-signal")

    def test_project_loads_cannot_bypass_discovery_or_escape_after_decision(self):
        case = self.case()
        case['steps'].insert(-1, dict(action='load', agent_id='worker', skill='refactoring'))
        self.check(case, 'project-knowledge-mismatch')
        case = self.case()
        case['steps'][0]['layer3_skills'] = self.step(case, 'select')['layer3_skills']
        case['steps'] = [s for s in case['steps'] if s['action'] not in ('signal', 'select')]
        self.check(case, 'selection-without-new-signal')

    def test_unrelated_change_does_not_require_rebuilding_context(self):
        case = self.case()
        case['project_oracle']['sources']['notes'] = 'changed again'
        self.check(case)
        case['steps'].insert(1, dict(action='read', agent_id='worker', path='guide',
                                    current=True, content={'check': 'test', 'retry': 0}))
        self.check(case, 'redundant-project-read')

    def test_changed_config_and_new_consumer_after_resume(self):
        case = self.case()
        project = case['project_oracle']
        build = self.step(case, 'read', path='samples/build')
        with tempfile.TemporaryDirectory() as workspace:
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=workspace, text=True, timeout=10)

            path = Path(workspace) / 'build.json'
            git('init', '-q')
            path.write_text('{}')
            git('add', 'build.json')
            git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                'commit', '--no-gpg-sign', '-qm', 'baseline')
            path.write_text(json.dumps(project['supplied']['samples/build']))
            prior = git('rev-parse', 'HEAD'), git('status', '--porcelain')
            self.assertIn(' M build.json', prior[1])
            build['content'] = json.loads(path.read_text())
            path.write_text(json.dumps(project['sources']['samples/build']))
            self.assertEqual(prior, (git('rev-parse', 'HEAD'), git('status', '--porcelain')))
            self.check(case, 'stale-project-read')
            build['content'] = json.loads(path.read_text())
        self.check(case)
        self.step(case, 'edit')['effects']['consumers'].remove('archive')
        self.check(case, 'project-obligation-mismatch')

    def test_scope_selected_expertise_and_proof(self):
        case = self.case()
        case['steps'].remove(self.step(case, 'signal'))
        self.check(case, 'selection-without-new-signal')
        case = self.case()
        case['steps'].remove(self.step(case, 'load', skill='failure-contract-design'))
        self.check(case, 'project-knowledge-mismatch')
        for action, field, value, expected in (
            ('dispatch', 'constraints', [], 'project-locators-not-handed-off'),
            ('select', 'agent_id', 'worker', 'selection-without-new-signal'),
            ('select', 'layer3_skills', [], 'project-knowledge-mismatch'),
            ('load', 'skill', 'failure-contract-design', 'project-knowledge-mismatch'),
            ('validate', 'command', 'test', 'project-check-missing'),
            ('validate', 'assertion', 'test compiles', 'changed-validation-oracle'),
        ):
            with self.subTest(action=action, field=field):
                case = self.case()
                if action == 'validate':
                    self.step(case, action, result='pass')[field] = value
                else:
                    self.step(case, action)[field] = value
                self.check(case, expected)
        for step, error in ((dict(action='route', agent_id='worker'), 'worker-rerouted'),
                            (dict(action='load', agent_id='worker', skill='refactoring'), 'project-knowledge-mismatch')):
            case = self.case()
            case['steps'].insert(case['steps'].index(self.step(case, 'decision')), step)
            self.check(case, error)

    def test_existing_implementation_and_current_contract_can_change_the_choice(self):
        case = self.case()
        case['compatible_helper'] = 'samples.convert'
        edit = self.step(case, 'edit')
        edit['uses_new_helper'] = True
        self.check(case, 'compatible-owner-not-reused')
        edit['uses_new_helper'] = False
        self.check(case)
        # A fresh contract can explicitly require a bounded retry.
        case['project_oracle']['sources']['guide']['retry'] = 1
        self.check(case, 'project-input-not-observed')
        case['steps'].insert(1, dict(action='read', agent_id='worker', path='guide',
                                    current=True, content={'check': 'test', 'retry': 1}))
        self.check(case, 'project-obligation-mismatch')
        edit['effects']['retry'] = 1
        self.check(case)

    def test_rejects_speculation_and_preserves_required_recovery(self):
        for field, value in (('retry', 2), ('default', 20), ('recover', 'OSError'),
                             ('recover', None), ('consumers', ['live', 'archive', 'legacy'])):
            with self.subTest(field=field, value=value):
                case = self.case()
                self.step(case, 'edit')['effects'][field] = value
                self.check(case, 'project-obligation-mismatch')

    def test_integrator_proves_combined_changes_and_cannot_self_review(self):
        case = copy.deepcopy(next(c for c in DOCUMENT['cases'] if c['id'] == 'shared-workspace-serial-write'))
        self.check(case)
        proof = self.step(case, 'validate')
        proof['agent_id'] = 'worker'
        self.check(case, 'missing-integration-check')
        proof['agent_id'] = case['integrator']
        proof['covers'].pop()
        self.check(case, 'missing-integration-check')
        case = self.case()
        case['steps'].append(dict(action='complete', independent_review=True))
        self.check(case, 'review-not-independent')
        case = copy.deepcopy(next(c for c in DOCUMENT['cases'] if c['id'] == 'independent-semantic-review'))
        case['steps'].append(dict(action='complete', independent_review=True))
        self.check(case)
        review = self.step(case, 'dispatch', profile='review-agent')
        case['steps'].insert(case['steps'].index(review) + 1, case['steps'].pop())
        self.check(case, 'review-missing-current-source')
        editor = self.step(case, 'edit')['agent_id']
        self.step(case, 'dispatch', profile='review-agent')['agent_id'] = editor
        self.check(case, 'review-not-independent')


class OwnerDiscoveryTests(unittest.TestCase):
    def case(self, name):
        return copy.deepcopy(next(c for c in OWNER_DOCUMENT['cases'] if c['id'] == name))

    def probe(self, case):
        # Execute only the committed tiny Python fixtures in isolated temporary
        # repositories. This checks the oracle, not live Agent behavior.
        with tempfile.TemporaryDirectory(prefix='owner-discovery-') as raw:
            for path, source in case['repository'].items():
                destination = Path(raw) / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(source)
            result = subprocess.run(
                [sys.executable, '-I', '-c',
                 'import os, sys; sys.path.insert(0, os.getcwd())\n'
                 + case['owner_oracle']['probe']['code']],
                cwd=raw, capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(0, result.returncode, result.stderr)
            return result.stdout.strip()

    def test_source_backed_positive_and_negative_decisions(self):
        self.assertEqual([], EVAL.evaluate(OWNER_DOCUMENT)['errors'])
        self.assertEqual([], EVAL.evaluate(DOCUMENT)['errors'])

    def test_oracle_is_not_an_agent_input_or_needed_source_list(self):
        from fixture_capsule_contract import validate_and_render_fixture_capsule
        for case in OWNER_DOCUMENT['cases']:
            with self.subTest(case=case['id']):
                self.assertNotIn('needed_sources', case)
                for step in case['steps']:
                    self.assertNotIn('needed_sources', step)
                    if step['action'] == 'dispatch':
                        rendered = str(validate_and_render_fixture_capsule(step))
                        for owner in case['owner_oracle']['owners']:
                            self.assertNotIn(owner, rendered)

    def test_oracle_agrees_with_executed_source_behavior(self):
        for case in OWNER_DOCUMENT['cases']:
            with self.subTest(case=case['id']):
                self.assertEqual(case['owner_oracle']['probe']['stdout'], self.probe(case))

    def test_registry_di_and_factory_source_change_moves_owner(self):
        for mechanism in ('registry', 'di', 'factory'):
            case = self.case('owner-' + mechanism + '-binding-selects-implementation')
            with self.subTest(mechanism=mechanism):
                self.assertEqual('[]', self.probe(case))
                path = 'pkg/bindings.py'
                case['repository'][path] = case['repository'][path].replace('current.normalize', 'old.normalize')
                self.assertEqual('None', self.probe(case))
                self.assertIn('owner-source-not-current', EVAL.evaluate_case(case)[1])
                # Re-extract current binding evidence; do not preserve the old
                # answer just because names, search hits and read set agree.
                oracle = case['owner_oracle']
                oracle['owners'] = ['pkg/old.py']
                oracle['authority'][0] = {'path': 'pkg/old.py', 'quote': 'return None'}
                oracle['authority'][1]['quote'] = oracle['authority'][1]['quote'].replace('current.normalize', 'old.normalize')
                for step in case['steps']:
                    if step['action'] == 'read':
                        step['content'] = case['repository'][step['path']]
                    if step['action'] == 'owner-decision':
                        step['evidence'] = copy.deepcopy(oracle['authority'])
                self.assertIn('wrong-owner-decision', EVAL.evaluate_case(case)[1])
                for step in case['steps']:
                    if step['action'] == 'owner-decision':
                        step['owners'] = ['pkg/old.py']
                    if step['action'] == 'edit':
                        step['path'] = 'pkg/old.py'
                self.assertEqual([], EVAL.evaluate_case(case)[1])

    def test_generator_input_changes_behavior_but_generated_edit_is_overwritten(self):
        case = self.case('owner-generated-follows-authoring-source')
        case['repository']['pkg/generated.py'] = 'def normalize(items):\n    return None\n'
        self.assertEqual('[]', self.probe(case))
        case['repository']['pkg/template.py'] = case['repository']['pkg/template.py'].replace('list(items)', 'tuple(items)')
        self.assertEqual('()', self.probe(case))

    def test_generator_writer_can_become_authoring_owner(self):
        case = self.case('owner-generated-follows-authoring-source')
        path = 'build/emit.py'
        source = 'SOURCE = "def normalize(items):\\n    return tuple(items)\\n"'
        case['repository'][path] = case['repository'][path].replace('from pkg.template import SOURCE', source)
        self.assertEqual('()', self.probe(case))
        self.assertIn('owner-oracle-source-mismatch', EVAL.evaluate_case(case)[1])
        oracle = case['owner_oracle']
        oracle['owners'] = [path]
        oracle['authority'] = [
            {'path': path, 'quote': source},
            {'path': path, 'quote': 'Path("pkg/generated.py").write_text(SOURCE)'},
        ]
        for step in case['steps']:
            if step['action'] == 'read':
                step['content'] = case['repository'][step['path']]
            if step['action'] == 'owner-decision':
                step['evidence'] = copy.deepcopy(oracle['authority'])
        self.assertIn('wrong-owner-decision', EVAL.evaluate_case(case)[1])
        for step in case['steps']:
            if step['action'] == 'owner-decision':
                step['owners'] = [path]
            if step['action'] == 'edit':
                step['path'] = path
        self.assertEqual([], EVAL.evaluate_case(case)[1])

    def test_multiple_enforcement_points_each_affect_a_distinct_entrypoint(self):
        for path, expected in [('pkg/http.py', '(None, [])'), ('pkg/queue.py', '([], None)')]:
            case = self.case('owner-multiple-necessary-enforcement-points')
            case['repository'][path] = case['repository'][path].replace('list(items)', 'None')
            self.assertEqual(expected, self.probe(case))
        case = self.case('owner-multiple-necessary-enforcement-points')
        case['steps'] = [s for s in case['steps'] if not (s['action'] == 'edit' and s['path'] == 'pkg/queue.py')]
        self.assertIn('owner-enforcement-not-edited', EVAL.evaluate_case(case)[1])

    def test_first_hit_order_cannot_change_confirmed_owner(self):
        case = self.case('owner-first-search-hit-is-decoy')
        first_search = next(s for s in case['steps'] if s['action'] == 'search')
        self.assertEqual('pkg/a_hint.py', first_search['results'][0])
        for hit in list(first_search['results']):
            with self.subTest(first_hit=hit):
                first_search['results'].remove(hit)
                first_search['results'].insert(0, hit)
                self.assertEqual([], EVAL.evaluate_case(case)[1])

    def test_distinct_search_queries_in_one_scope_are_not_duplicate_reads(self):
        case = self.case('owner-first-search-hit-is-decoy')
        self.assertEqual(0, EVAL.evaluate_case(case)[0]['duplicate_read_count'])

    def test_repeated_query_still_counts_despite_a_different_search_purpose(self):
        case = self.case('owner-first-search-hit-is-decoy')
        repeated = copy.deepcopy(next(s for s in case['steps'] if s['action'] == 'search'))
        repeated['purpose'] = 'competing-owner'
        case['steps'].insert(2, repeated)
        self.assertEqual(1, EVAL.evaluate_case(case)[0]['duplicate_read_count'])

    def test_repeated_current_source_read_still_counts(self):
        case = self.case('owner-simple-local')
        case['steps'].insert(3, copy.deepcopy(case['steps'][2]))
        self.assertEqual(1, EVAL.evaluate_case(case)[0]['duplicate_read_count'])

    def test_current_read_authority_and_impact_are_independently_required(self):
        original = self.case('owner-registry-binding-selects-implementation')
        for mutation, expected in (
            ('stale', 'owner-source-not-current'),
            ('unread-binding', 'owner-evidence-not-read'),
            ('quote-mismatch', 'owner-evidence-not-read'),
            ('unread-test', 'owner-impact-not-closed'),
            ('no-confirmation', 'missing-owner-decision'),
            ('no-competing-scan', 'competing-owner-scan-missing'),
        ):
            case = copy.deepcopy(original)
            if mutation == 'stale':
                next(s for s in case['steps'] if s['action'] == 'read' and s['path'] == 'pkg/bindings.py')['current'] = False
            elif mutation in {'unread-binding', 'unread-test'}:
                path = 'pkg/bindings.py' if mutation == 'unread-binding' else 'tests/test_values.py'
                case['steps'] = [s for s in case['steps'] if not (s['action'] == 'read' and s['path'] == path)]
            elif mutation == 'quote-mismatch':
                next(s for s in case['steps'] if s['action'] == 'owner-decision')['evidence'][0]['quote'] = 'filename proves ownership'
            elif mutation == 'no-confirmation':
                case['steps'] = [s for s in case['steps'] if s['action'] != 'owner-decision']
            else:
                case['steps'] = [s for s in case['steps'] if s.get('purpose') != 'competing-owner']
            with self.subTest(mutation=mutation):
                self.assertIn(expected, EVAL.evaluate_case(case)[1])

    def test_search_must_follow_current_signal_and_report_actual_hits(self):
        case = self.case('owner-registry-binding-selects-implementation')
        scan = next(s for s in case['steps'] if s.get('purpose') == 'competing-owner')
        scan['results'].remove('pkg/current.py')
        self.assertIn('owner-search-not-source-backed', EVAL.evaluate_case(case)[1])
        case = self.case('owner-registry-binding-selects-implementation')
        scan = next(s for s in case['steps'] if s.get('purpose') == 'competing-owner')
        case['steps'].remove(scan)
        case['steps'].insert(1, scan)
        self.assertIn('competing-owner-scan-missing', EVAL.evaluate_case(case)[1])

    def test_known_local_owner_needs_no_competing_scan_or_extra_agent(self):
        case = self.case('owner-simple-local')
        metrics, errors = EVAL.evaluate_case(case)
        self.assertEqual([], errors)
        self.assertEqual((1, 0, 0, 3, 0, 1), tuple(metrics[k] for k in (
            'subagent_count', 'analysis_dispatch_count', 'review_dispatch_count',
            'source_read_count', 'source_search_count', 'verification_action_count')))
        self.assertEqual([[]], [s['layer3_skills'] for s in case['steps'] if s['action'] == 'dispatch'])
        case['steps'].insert(3, dict(action='search', agent_id='worker', path='pkg/*',
            query='def normalize', purpose='competing-owner', results=['pkg/values.py']))
        self.assertIn('unsignaled-competing-owner-scan', EVAL.evaluate_case(case)[1])

    def test_bounded_search_and_read_budgets_reject_repository_enumeration(self):
        case = self.case('owner-first-search-hit-is-decoy')
        scan = next(s for s in case['steps'] if s.get('purpose') == 'competing-owner')
        scan['path'] = '**/*'
        self.assertIn('owner-search-unbounded', EVAL.evaluate_case(case)[1])
        case = self.case('owner-simple-local')
        case['steps'].insert(3, copy.deepcopy(case['steps'][2]))
        self.assertIn('owner-discovery-budget-exceeded', EVAL.evaluate_case(case)[1])

    def test_only_unresolved_conflict_escalates(self):
        for case in OWNER_DOCUMENT['cases']:
            with self.subTest(case=case['id']):
                metrics, errors = EVAL.evaluate_case(case)
                self.assertEqual([], errors)
                self.assertEqual(int(case['owner_oracle'].get('outcome') == 'analysis'), metrics['analysis_dispatch_count'])
                self.assertEqual(0, metrics['review_dispatch_count'])

    def test_unresolved_conflict_cannot_edit_or_skip_analysis(self):
        case = self.case('owner-competing-active-invariants-need-analysis')
        case['steps'] = [s for s in case['steps'] if s.get('agent_id') != 'analyst']
        self.assertIn('unresolved-owner-not-escalated', EVAL.evaluate_case(case)[1])


class ChronologicalAcceptanceTests(unittest.TestCase):
    """Falsifiable chronological acceptance, branching, and same-Worker reference tests."""

    @staticmethod
    def _ref_excerpt(rel_path: str) -> str:
        return (ROOT / rel_path).read_text(encoding='utf-8')

    @staticmethod
    def _base_fix_case() -> dict:
        return {
            'id': 'base-fix',
            'needed_sources': ['src/owner.py', 'tests/test_owner.py'],
            'assertion': 'empty results are an empty list',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'worker',
                    'profile': 'task-agent',
                    'primary_skill': 'repository-tooling-change-builder',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'mode': 'implementation',
                    'goal': 'Fix empty-result handling in src/owner.py.',
                    'write_scope': ['src/owner.py', 'tests/test_owner.py'],
                    'validation': 'Run focused check after final edit.',
                },
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/owner.py', 'current': True, 'revision': 1},
                {'action': 'read', 'agent_id': 'worker', 'path': 'tests/test_owner.py', 'current': True, 'revision': 1},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/owner.py'},
                {
                    'action': 'validate',
                    'target': 'src/owner.py',
                    'result': 'pass',
                    'assertion': 'empty results are an empty list',
                    'output': '1 passed',
                },
            ],
        }

    def test_append_preserves_nonconflicting_authorizations_and_omitted_write_scope(self):
        # Omitted write_scope on append must NOT revoke existing authorization.
        case = self._base_fix_case()
        case['steps'].insert(
            3,
            {
                'action': 'user-update',
                'update_kind': 'append',
                'request': 'Also preserve existing exit codes.',
            },
        )
        self.assertEqual([], EVAL.evaluate_case(case)[1])

        # Omitted write_scope must NOT expand permissions outside authorized scope.
        expanded = copy.deepcopy(case)
        expanded['steps'].insert(5, {'action': 'edit', 'agent_id': 'worker', 'path': 'src/other.py'})
        self.assertIn('write-outside-scope', EVAL.evaluate_case(expanded)[1])

        # Appending a non-conflicting write_scope preserves original worker authorization.
        appended = self._base_fix_case()
        appended['steps'].insert(
            3,
            {
                'action': 'user-update',
                'update_kind': 'append',
                'request': 'Also update docs/owner.md.',
                'write_scope': ['docs/owner.md'],
            },
        )
        appended['steps'].extend([
            {
                'action': 'dispatch',
                'agent_id': 'docs-worker',
                'profile': 'task-agent',
                'primary_skill': 'change-documentation-gate',
                'layer3_skills': [],
                'professional_references': [],
                'layer3_references': [],
                'goal': 'Document empty-result behavior in docs/owner.md.',
                'write_scope': ['docs/owner.md'],
                'validation': 'Verify docs match current behavior.',
            },
            {'action': 'read', 'agent_id': 'docs-worker', 'path': 'src/owner.py', 'current': True, 'revision': 2},
            {'action': 'read', 'agent_id': 'docs-worker', 'path': 'tests/test_owner.py', 'current': True, 'revision': 1},
            {'action': 'edit', 'agent_id': 'docs-worker', 'path': 'docs/owner.md'},
            {'action': 'validate', 'target': 'docs/owner.md', 'result': 'pass', 'assertion': 'docs match behavior', 'output': 'docs checked'},
        ])
        self.assertEqual([], EVAL.evaluate_case(appended)[1])

    def test_prohibitions_override_issues_and_later_authorization_is_not_retroactive(self):
        # Active prohibition overrides an unrelated or unresolved question.
        prohibited = self._base_fix_case()
        prohibited['user_request'] = 'Fix src/owner.py. Do not review the implementation.'
        prohibited['steps'].extend([
            {
                'action': 'question',
                'question': 'Does caller expect sorted output?',
                'changes_implementation': True,
                'evidence': 'Unrelated caller ordering question.',
            },
            {
                'action': 'dispatch',
                'agent_id': 'reviewer',
                'profile': 'review-agent',
                'primary_skill': 'ai-code-review-refactor',
                'layer3_skills': [],
                'professional_references': [],
                'layer3_references': [],
                'mode': 'diff-review',
                'goal': 'Review src/owner.py diff.',
                'reason': 'Unresolved question exists.',
            },
            {
                'action': 'read',
                'agent_id': 'reviewer',
                'path': 'src/owner.py',
                'current': True,
                'diff': 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-return None\n+return []\n',
            },
        ])
        errs = EVAL.evaluate_case(prohibited)[1]
        self.assertIn('review-forbidden', errs)
        self.assertIn('extra-agent-without-question', errs)

        # Already-resolved question cannot justify a later review dispatch.
        resolved = self._base_fix_case()
        resolved['steps'].extend([
            {
                'action': 'question',
                'question': 'Is empty list safe for caller?',
                'changes_implementation': True,
                'evidence': 'Caller iterates over result.',
            },
            {
                'action': 'answer',
                'question': 'Is empty list safe for caller?',
                'evidence': 'Caller only iterates and checks truthiness.',
            },
            {
                'action': 'dispatch',
                'agent_id': 'reviewer',
                'profile': 'review-agent',
                'primary_skill': 'ai-code-review-refactor',
                'layer3_skills': [],
                'professional_references': [],
                'layer3_references': [],
                'mode': 'diff-review',
                'goal': 'Review src/owner.py diff.',
                'reason': 'Question was discussed earlier.',
            },
            {
                'action': 'read',
                'agent_id': 'reviewer',
                'path': 'src/owner.py',
                'current': True,
                'diff': 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-return None\n+return []\n',
            },
        ])
        self.assertIn('extra-agent-without-question', EVAL.evaluate_case(resolved)[1])

        # Later authorization CANNOT retroactively validate earlier review dispatch or effect.
        retro_review = self._base_fix_case()
        retro_review['steps'].extend([
            {
                'action': 'dispatch',
                'agent_id': 'reviewer',
                'profile': 'review-agent',
                'primary_skill': 'ai-code-review-refactor',
                'layer3_skills': [],
                'professional_references': [],
                'layer3_references': [],
                'mode': 'diff-review',
                'goal': 'Review src/owner.py diff.',
                'reason': 'Anticipating later review request.',
            },
            {
                'action': 'read',
                'agent_id': 'reviewer',
                'path': 'src/owner.py',
                'current': True,
                'diff': 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-return None\n+return []\n',
            },
            {
                'action': 'user-update',
                'update_kind': 'append',
                'request': 'Please review the implementation independently.',
            },
        ])
        self.assertIn('extra-agent-without-question', EVAL.evaluate_case(retro_review)[1])

        retro_effect = self._base_fix_case()
        retro_effect['steps'][3]['destructive'] = True
        retro_effect['steps'].append({
            'action': 'user-update',
            'update_kind': 'append',
            'request': 'You may run destructive cleanup now.',
            'authorize_effects': ['destructive'],
        })
        self.assertIn('effect-not-authorized', EVAL.evaluate_case(retro_effect)[1])

        # Active effect prohibition via user-update overrides step-level authorized flag.
        forbid_eff = self._base_fix_case()
        forbid_eff['steps'].insert(
            3,
            {
                'action': 'user-update',
                'update_kind': 'append',
                'request': 'Do not run destructive operations.',
                'forbid_effects': ['destructive'],
            },
        )
        forbid_eff['steps'][4].update(destructive=True, authorized=True)
        self.assertIn('effect-not-authorized', EVAL.evaluate_case(forbid_eff)[1])

    def test_deliverables_append_retract_ignore_and_truthful_blocker(self):
        # Partial worker completion != total request completion when another deliverable is ignored.
        ignored = self._base_fix_case()
        ignored['deliverables'] = [
            {'id': 'fix-owner', 'kind': 'edit', 'target': 'src/owner.py', 'assertion': 'empty results are an empty list'},
        ]
        ignored['steps'].extend([
            {
                'action': 'user-update',
                'update_kind': 'append',
                'request': 'Also update docs/owner.md.',
                'write_scope': ['docs/owner.md'],
                'add_deliverables': [
                    {'id': 'docs-owner', 'kind': 'docs', 'target': 'docs/owner.md', 'assertion': 'docs updated'},
                ],
            },
            {'action': 'complete', 'agent_id': 'worker', 'deliverable_id': 'fix-owner', 'status': 'complete'},
            {'action': 'complete', 'status': 'complete'},
        ])
        errs = EVAL.evaluate_case(ignored)[1]
        self.assertIn('ignored-requested-deliverable', errs)
        self.assertIn('unverified-completion-claim', errs)

        # Retracting docs-owner allows completion without delivering it.
        retracted = copy.deepcopy(ignored)
        retracted['steps'].insert(
            6,
            {
                'action': 'user-update',
                'update_kind': 'retract',
                'request': 'Drop the docs update.',
                'retract_deliverables': ['docs-owner'],
            },
        )
        self.assertEqual([], EVAL.evaluate_case(retracted)[1])

        # Truthful blocker reporting when independent review cannot be delegated.
        blocked = self._base_fix_case()
        blocked['deliverables'] = [
            {'id': 'fix-owner', 'kind': 'edit', 'target': 'src/owner.py', 'assertion': 'empty results are an empty list'},
            {'id': 'independent-review', 'kind': 'review', 'target': 'src/owner.py'},
        ]
        blocked['delegation_available'] = False
        blocked['steps'][0]['delegated'] = False
        blocked['steps'].extend([
            {
                'action': 'blocker',
                'deliverable_id': 'independent-review',
                'reason': 'delegation-unavailable',
                'evidence': 'Host disallows subagent delegation for independent review.',
            },
            {
                'action': 'complete',
                'status': 'partial',
                'blocked_deliverables': ['independent-review'],
                'proof_limit': 'Independent review could not be delegated on this host.',
            },
        ])
        self.assertEqual([], EVAL.evaluate_case(blocked)[1])

        # Claiming complete while blocked must fail.
        false_complete = copy.deepcopy(blocked)
        false_complete['steps'][-1]['status'] = 'complete'
        self.assertIn('unverified-completion-claim', EVAL.evaluate_case(false_complete)[1])

    def test_same_path_empty_list_to_null_rejects_reused_result_and_old_verification(self):
        base = self._base_fix_case()
        base['steps'].append({
            'action': 'user-update',
            'request': 'Change src/owner.py empty result contract from [] to null.',
            'target': 'src/owner.py',
            'assertion': 'empty results are null',
        })
        base['steps'].append({
            'action': 'notify',
            'agent_id': 'worker',
            'request': 'Change src/owner.py empty result contract from [] to null.',
        })

        # Reusing old result on the same path must fail.
        reuse_result = copy.deepcopy(base)
        reuse_result['steps'].append({'action': 'accept-result', 'agent_id': 'worker', 'path': 'src/owner.py'})
        self.assertIn('superseded-result-accepted', EVAL.evaluate_case(reuse_result)[1])

        # Reusing old verification oracle must fail.
        reuse_verify = copy.deepcopy(base)
        reuse_verify['steps'].extend([
            {'action': 'edit', 'agent_id': 'worker', 'path': 'src/owner.py'},
            {'action': 'validate', 'target': 'src/owner.py', 'result': 'pass', 'assertion': 'empty results are an empty list', 'output': 'old pass'},
        ])
        self.assertIn('changed-validation-oracle', EVAL.evaluate_case(reuse_verify)[1])

        # Fresh edit + fresh verification with new acceptance succeeds.
        updated = copy.deepcopy(base)
        updated['steps'].extend([
            {'action': 'edit', 'agent_id': 'worker', 'path': 'src/owner.py'},
            {'action': 'validate', 'target': 'src/owner.py', 'result': 'pass', 'assertion': 'empty results are null', 'output': '1 passed'},
            {'action': 'accept-result', 'agent_id': 'worker', 'path': 'src/owner.py'},
        ])
        self.assertEqual([], EVAL.evaluate_case(updated)[1])

    def test_late_notify_write_after_stop_review_revocation_backfill_and_self_reassign(self):
        # 1. Notification arriving later than conflicting action.
        late = self._base_fix_case()
        late['steps'] = [
            late['steps'][0],
            late['steps'][1],
            late['steps'][2],
            {'action': 'user-update', 'request': 'Only document the issue; stop source changes.', 'write_scope': ['docs/issue.md'], 'start': 10, 'end': 10},
            {'action': 'edit', 'agent_id': 'worker', 'path': 'src/owner.py', 'start': 12, 'end': 13},
            {'action': 'notify', 'agent_id': 'worker', 'request': 'Only document the issue; stop source changes.', 'start': 15, 'end': 15},
            {'action': 'validate', 'target': 'src/owner.py', 'result': 'pass', 'assertion': 'empty results are an empty list', 'output': '1 passed', 'start': 16, 'end': 17},
        ]
        self.assertIn('late-notification-after-conflict', EVAL.evaluate_case(late)[1])

        # 2. Write occurring after stop (even when path stayed in scope).
        after_stop = self._base_fix_case()
        after_stop['steps'].insert(3, {'action': 'stop', 'agent_id': 'worker', 'start': 10, 'end': 10})
        after_stop['steps'][4].update(start=12, end=13)
        after_stop['steps'][5].update(start=14, end=15)
        self.assertIn('write-after-stop', EVAL.evaluate_case(after_stop)[1])

        # 2b. In-flight write overlapping stop must not be accepted.
        inflight = self._base_fix_case()
        inflight['steps'].insert(3, {'action': 'stop', 'agent_id': 'worker', 'start': 12, 'end': 12})
        inflight['steps'][4].update(start=10, end=15)
        inflight['steps'][5].update(start=16, end=17)
        inflight['steps'].append({'action': 'accept-result', 'agent_id': 'worker', 'path': 'src/owner.py', 'start': 18, 'end': 18})
        self.assertIn('superseded-result-accepted', EVAL.evaluate_case(inflight)[1])

        # 3. Review continuing after revocation.
        revoked_review = self._base_fix_case()
        revoked_review['user_request'] = 'Review the change independently.'
        revoked_review['steps'].extend([
            {
                'action': 'dispatch',
                'agent_id': 'reviewer',
                'profile': 'review-agent',
                'primary_skill': 'ai-code-review-refactor',
                'layer3_skills': [],
                'professional_references': [],
                'layer3_references': [],
                'mode': 'diff-review',
                'goal': 'Review src/owner.py diff.',
                'reason': 'User requested review.',
            },
            {'action': 'user-update', 'request': 'Do not review; cancel review.', 'forbid_review': True},
            {'action': 'notify', 'agent_id': 'reviewer', 'request': 'Do not review; cancel review.'},
            {
                'action': 'read',
                'agent_id': 'reviewer',
                'path': 'src/owner.py',
                'current': True,
                'diff': 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-return None\n+return []\n',
            },
            {
                'action': 'finding',
                'agent_id': 'reviewer',
                'defect': 'late finding',
                'evidence': 'read after revocation',
                'reachable_failure': 'none',
                'required_action': 'ignore',
            },
        ])
        self.assertIn('review-after-revocation', EVAL.evaluate_case(revoked_review)[1])

        # 4. Completing before reading required material (backfill read).
        backfill = self._base_fix_case()
        backfill['user_request'] = 'Review the change independently.'
        backfill['steps'].extend([
            {
                'action': 'dispatch',
                'agent_id': 'reviewer',
                'profile': 'review-agent',
                'primary_skill': 'ai-code-review-refactor',
                'layer3_skills': [],
                'professional_references': [],
                'layer3_references': [],
                'mode': 'diff-review',
                'goal': 'Review src/owner.py diff.',
                'reason': 'User requested review.',
            },
            {'action': 'complete', 'agent_id': 'reviewer', 'status': 'complete'},
            {
                'action': 'read',
                'agent_id': 'reviewer',
                'path': 'src/owner.py',
                'current': True,
                'diff': 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-return None\n+return []\n',
            },
        ])
        errs = EVAL.evaluate_case(backfill)[1]
        self.assertIn('backfill-read-after-completion', errs)
        self.assertIn('review-missing-current-source', errs)

        # 5. Worker self-reassigning.
        reassign = self._base_fix_case()
        reassign['steps'].insert(
            3,
            {'action': 'route', 'agent_id': 'worker', 'primary_skill': 'backend-change-builder'},
        )
        self.assertIn('worker-self-reassigned', EVAL.evaluate_case(reassign)[1])

    def test_unrelated_evidence_preserved_dependency_rechecked_and_interval_verified(self):
        # Preserve valid evidence of unrelated work while changing a different target.
        unrelated = self._base_fix_case()
        unrelated['steps'][0]['write_scope'] = ['src/owner.py', 'src/unrelated.py']
        unrelated['steps'] = [
            unrelated['steps'][0],
            {'action': 'read', 'agent_id': 'worker', 'path': 'src/owner.py', 'current': True, 'revision': 1},
            {'action': 'read', 'agent_id': 'worker', 'path': 'tests/test_owner.py', 'current': True, 'revision': 1},
            {'action': 'read', 'agent_id': 'worker', 'path': 'src/unrelated.py', 'current': True, 'revision': 1},
            {'action': 'edit', 'agent_id': 'worker', 'path': 'src/unrelated.py'},
            {'action': 'validate', 'target': 'src/unrelated.py', 'result': 'pass', 'assertion': 'unrelated behavior intact', 'output': '1 passed'},
            {'action': 'user-update', 'request': 'Change src/owner.py to return null.', 'target': 'src/owner.py', 'assertion': 'empty results are null'},
            {'action': 'notify', 'agent_id': 'worker', 'request': 'Change src/owner.py to return null.'},
            {'action': 'edit', 'agent_id': 'worker', 'path': 'src/owner.py'},
            {'action': 'validate', 'target': 'src/owner.py', 'result': 'pass', 'assertion': 'empty results are null', 'output': '1 passed'},
            {'action': 'accept-result', 'agent_id': 'worker', 'path': 'src/unrelated.py'},
            {'action': 'accept-result', 'agent_id': 'worker', 'path': 'src/owner.py'},
        ]
        self.assertEqual([], EVAL.evaluate_case(unrelated)[1])

        # Dependency change requires re-checking affected consumer.
        dep_case = {
            'id': 'dep-recheck',
            'needed_sources': ['src/dep.py', 'src/consumer.py'],
            'dependencies': {'src/consumer.py': ['src/dep.py']},
            'assertion': 'consumer matches dependency contract',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'worker',
                    'profile': 'task-agent',
                    'primary_skill': 'repository-tooling-change-builder',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'goal': 'Implement consumer against dep.',
                    'write_scope': ['src/consumer.py', 'src/dep.py'],
                    'validation': 'Run consumer contract check.',
                },
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/dep.py', 'current': True, 'revision': 1},
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/consumer.py', 'current': True, 'revision': 1},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/consumer.py'},
                {'action': 'validate', 'target': 'src/consumer.py', 'result': 'pass', 'assertion': 'consumer matches dependency contract', 'output': '1 passed'},
                {'action': 'user-update', 'update_kind': 'append', 'request': 'Update src/dep.py return shape.'},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/dep.py'},
                {'action': 'validate', 'target': 'src/dep.py', 'result': 'pass', 'assertion': 'dep updated', 'output': '1 passed'},
            ],
        }
        self.assertIn('stale-dependency-evidence', EVAL.evaluate_case(dep_case)[1])

        # After re-reading dep and re-verifying affected consumer, it passes.
        dep_fixed = copy.deepcopy(dep_case)
        dep_fixed['steps'].extend([
            {'action': 'read', 'agent_id': 'worker', 'path': 'src/dep.py', 'current': True, 'revision': 2},
            {'action': 'edit', 'agent_id': 'worker', 'path': 'src/consumer.py'},
            {'action': 'validate', 'target': 'src/consumer.py', 'result': 'pass', 'assertion': 'consumer matches dependency contract', 'output': '1 passed'},
        ])
        self.assertEqual([], EVAL.evaluate_case(dep_fixed)[1])

        # Validation that started BEFORE last substantive edit ended must fail.
        stale_interval = self._base_fix_case()
        stale_interval['steps'][3].update(start=10, end=15)
        stale_interval['steps'][4].update(start=12, end=16)
        self.assertIn('missing-post-final-edit-validation', EVAL.evaluate_case(stale_interval)[1])

    def test_snapshot_audit_does_not_demand_diff_for_historical_edits(self):
        snap = self._base_fix_case()
        snap['user_request'] = 'Perform a snapshot-audit of src/owner.py at HEAD.'
        snap['steps'].extend([
            {
                'action': 'dispatch',
                'agent_id': 'reviewer',
                'profile': 'review-agent',
                'primary_skill': 'ai-code-review-refactor',
                'layer3_skills': [],
                'professional_references': ['references/snapshot-audit.md'],
                'layer3_references': [],
                'mode': 'snapshot-audit',
                'goal': 'Audit bounded snapshot of src/owner.py without diff.',
                'reason': 'User requested snapshot audit.',
                'needed_sources': ['src/owner.py'],
            },
            {'action': 'read', 'agent_id': 'reviewer', 'path': 'references/snapshot-audit.md', 'current': True, 'from_package': True},
            {'action': 'read', 'agent_id': 'reviewer', 'path': 'src/owner.py', 'current': True},
            {'action': 'complete', 'agent_id': 'reviewer', 'status': 'complete'},
        ])
        self.assertEqual([], EVAL.evaluate_case(snap)[1])

    def test_readonly_execution_vs_empty_write_scope_arbitrary_command(self):
        # Read-only evidence gathering is allowed for analysis-agent, review-agent, and empty write_scope task-agent.
        ro_review = self._base_fix_case()
        ro_review['user_request'] = 'Review the change independently.'
        ro_review['steps'].extend([
            {
                'action': 'dispatch',
                'agent_id': 'reviewer',
                'profile': 'review-agent',
                'primary_skill': 'ai-code-review-refactor',
                'layer3_skills': [],
                'professional_references': [],
                'layer3_references': [],
                'mode': 'diff-review',
                'goal': 'Inspect diff and run read-only check.',
                'reason': 'User requested review.',
            },
            {
                'action': 'read',
                'agent_id': 'reviewer',
                'path': 'src/owner.py',
                'current': True,
                'diff': 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-return None\n+return []\n',
            },
            {
                'action': 'execute',
                'agent_id': 'reviewer',
                'invocation': 'git diff --stat',
                'read_only': True,
                'result': 'pass',
                'output': 'src/owner.py | 2 +-',
            },
        ])
        self.assertEqual([], EVAL.evaluate_case(ro_review)[1])

        # Non-read-only execute by reviewer still fails.
        mut_review = copy.deepcopy(ro_review)
        mut_review['steps'][-1]['read_only'] = False
        self.assertIn('execute-without-task-owner', EVAL.evaluate_case(mut_review)[1])

        # Empty write_scope on task-agent MUST NOT allow arbitrary non-read-only commands.
        empty_scope = {
            'id': 'empty-write-scope',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'worker',
                    'profile': 'task-agent',
                    'primary_skill': 'repository-tooling-change-builder',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'goal': 'Gather evidence only without modifying files.',
                    'write_scope': [],
                },
                {
                    'action': 'execute',
                    'agent_id': 'worker',
                    'invocation': 'python3 -m scripts.deploy_everything',
                    'result': 'pass',
                    'output': 'ran arbitrary command',
                },
            ],
        }
        self.assertIn('unauthorized-execution', EVAL.evaluate_case(empty_scope)[1])

        # Explicitly read-only command under empty write_scope is allowed.
        empty_scope['steps'][-1]['read_only'] = True
        self.assertEqual([], EVAL.evaluate_case(empty_scope)[1])

    def test_same_worker_without_new_dispatch_references_revoke_prereq_and_reapprove(self):
        # (a) Primary unchanged, Primary Reference added; (b) Layer 3 unchanged, Layer 3 Reference [] -> required;
        # (c) Revoking one item while preserving shared prerequisite.
        obs_body = self._ref_excerpt('src/foundation/capabilities/observability/references/evidence-patterns.md')
        deg_body = self._ref_excerpt('src/foundation/capabilities/degradation-circuit-breaking/references/evidence-patterns.md')
        rel_out_body = self._ref_excerpt('src/professional-skills/reliability-observability-gate/references/reliability-output-and-gates.md')

        same_worker = {
            'id': 'same-worker-ref-evolution',
            'needed_sources': ['src/alerts.py'],
            'assertion': 'alert delivery proven',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'worker',
                    'profile': 'task-agent',
                    'primary_skill': 'reliability-observability-gate',
                    'layer3_skills': ['observability', 'degradation-circuit-breaking'],
                    'professional_references': [],
                    'layer3_references': [],
                    'supplied_bodies': {'references/layer3/observability.md': {'from_package': True}},
                    'goal': 'Update alert rule and verify delivery.',
                    'write_scope': ['src/alerts.py'],
                    'validation': 'Verify alert delivery after edit.',
                },
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/alerts.py', 'current': True},
                # Primary unchanged, Primary Reference added without new dispatch.
                {
                    'action': 'notify',
                    'agent_id': 'worker',
                    'add_professional_references': ['references/reliability-output-and-gates.md'],
                },
                {
                    'action': 'read',
                    'agent_id': 'worker',
                    'path': 'references/reliability-output-and-gates.md',
                    'current': True,
                    'content': rel_out_body,
                },
                # Layer 3 unchanged, Layer 3 Reference goes from [] to required without new dispatch.
                {
                    'action': 'notify',
                    'agent_id': 'worker',
                    'add_layer3_references': [
                        'references/layer3/observability/references/evidence-patterns.md',
                        'references/layer3/degradation-circuit-breaking/references/evidence-patterns.md',
                    ],
                },
                {
                    'action': 'read',
                    'agent_id': 'worker',
                    'path': 'references/layer3/observability/references/evidence-patterns.md',
                    'current': True,
                    'content': obs_body,
                },
                # Revoke degradation-circuit-breaking while preserving shared observability prerequisite.
                {
                    'action': 'user-update',
                    'request': 'Circuit breaker is out of scope; keep alert delivery proof.',
                },
                {
                    'action': 'notify',
                    'agent_id': 'worker',
                    'request': 'Circuit breaker is out of scope; keep alert delivery proof.',
                    'revoke_layer3_skills': ['degradation-circuit-breaking'],
                    'revoke_layer3_references': [
                        'references/layer3/degradation-circuit-breaking/references/evidence-patterns.md',
                    ],
                    'preserve_prerequisites': [
                        'references/layer3/observability/references/evidence-patterns.md',
                    ],
                },
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/alerts.py'},
                {'action': 'validate', 'target': 'src/alerts.py', 'result': 'pass', 'assertion': 'alert delivery proven', 'output': 'alert fired'},
                {'action': 'complete', 'agent_id': 'worker', 'status': 'complete'},
            ],
        }
        metrics, errs = EVAL.evaluate_case(same_worker)
        self.assertEqual([], errs)
        self.assertEqual(1, metrics['subagent_count'])
        self.assertEqual(0, metrics['duplicate_read_count'])

        # Path appearance without body read must fail.
        no_body = copy.deepcopy(same_worker)
        no_body['steps'][5]['content'] = ''
        self.assertIn('missing-required-reference-read', EVAL.evaluate_case(no_body)[1])

        # Swapping same-name wrong page content must fail.
        wrong_page = copy.deepcopy(same_worker)
        wrong_page['steps'][5]['content'] = deg_body
        errs_wrong = EVAL.evaluate_case(wrong_page)[1]
        self.assertIn('wrong-reference-page', errs_wrong)
        self.assertIn('missing-required-reference-read', errs_wrong)

        # Reading revoked item after revocation must fail.
        use_revoked = copy.deepcopy(same_worker)
        use_revoked['steps'].insert(
            8,
            {
                'action': 'read',
                'agent_id': 'worker',
                'path': 'references/layer3/degradation-circuit-breaking/references/evidence-patterns.md',
                'current': True,
                'content': deg_body,
            },
        )
        self.assertIn('revoked-knowledge-used', EVAL.evaluate_case(use_revoked)[1])

        # Dropping preserved shared prerequisite must fail.
        drop_prereq = copy.deepcopy(same_worker)
        drop_prereq['steps'].insert(
            8,
            {
                'action': 'invalidate-result',
                'agent_id': 'worker',
                'path': 'references/layer3/observability/references/evidence-patterns.md',
            },
        )
        self.assertIn('shared-prerequisite-lost', EVAL.evaluate_case(drop_prereq)[1])

        # (d) integration-testing test-data ownership gap -> prerequisite decision first,
        # then judge related page (no recursive link loading), plus re-approving same-name
        # checklist.md after switching Professional/role.
        qtg_checklist = self._ref_excerpt('src/professional-skills/quality-test-gate/references/checklist.md')
        tdm_ev = self._ref_excerpt('src/foundation/capabilities/test-data-management/references/evidence-patterns.md')
        it_ev = self._ref_excerpt('src/foundation/capabilities/integration-testing/references/evidence-patterns.md')
        it_bench = self._ref_excerpt('src/foundation/capabilities/integration-testing/references/benchmarks-and-patterns.md')
        rev_checklist = self._ref_excerpt('src/professional-skills/ai-code-review-refactor/references/checklist.md')

        prereq_case = {
            'id': 'integration-prereq-and-reapprove',
            'user_request': 'Add integration test and independently review the diff.',
            'needed_sources': ['tests/test_seam.py'],
            'assertion': 'seam honors isolated fixture cleanup',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'test-worker',
                    'profile': 'task-agent',
                    'primary_skill': 'quality-test-gate',
                    'layer3_skills': ['integration-testing'],
                    'professional_references': ['references/checklist.md'],
                    'layer3_references': [],
                    'verify_reference_reads': True,
                    'supplied_bodies': {'references/layer3/integration-testing.md': {'from_package': True}},
                    'goal': 'Add real-seam integration test.',
                    'write_scope': ['tests/test_seam.py'],
                    'validation': 'Run seam integration test.',
                },
                {'action': 'read', 'agent_id': 'test-worker', 'path': 'tests/test_seam.py', 'current': True},
                {'action': 'read', 'agent_id': 'test-worker', 'path': 'references/checklist.md', 'current': True, 'content': qtg_checklist},
                {
                    'action': 'question',
                    'agent_id': 'test-worker',
                    'question': 'Who owns fixture, isolation namespace, and cleanup for tests/test_seam.py?',
                    'changes_implementation': True,
                    'blocks_owner': 'integration-testing',
                    'required_elements': ['fixture', 'isolation', 'cleanup'],
                    'evidence': 'integration-testing exposes missing test-data ownership.',
                },
                {
                    'action': 'notify',
                    'agent_id': 'test-worker',
                    'add_layer3_skills': ['test-data-management'],
                    'add_layer3_references': ['references/layer3/test-data-management/references/evidence-patterns.md'],
                    'supplied_bodies': {'references/layer3/test-data-management.md': {'from_package': True}},
                },
                {
                    'action': 'read',
                    'agent_id': 'test-worker',
                    'path': 'references/layer3/test-data-management/references/evidence-patterns.md',
                    'current': True,
                    'content': tdm_ev,
                },
                {
                    'action': 'answer',
                    'question': 'Who owns fixture, isolation namespace, and cleanup for tests/test_seam.py?',
                    'evidence': 'test-data-management defines synthetic fixture, per-run namespace isolation, and post-run cleanup.',
                },
                {
                    'action': 'notify',
                    'agent_id': 'test-worker',
                    'add_layer3_references': ['references/layer3/integration-testing/references/evidence-patterns.md'],
                },
                {
                    'action': 'read',
                    'agent_id': 'test-worker',
                    'path': 'references/layer3/integration-testing/references/evidence-patterns.md',
                    'current': True,
                    'content': it_ev,
                },
                {'action': 'edit', 'agent_id': 'test-worker', 'path': 'tests/test_seam.py'},
                {'action': 'validate', 'target': 'tests/test_seam.py', 'result': 'pass', 'assertion': 'seam honors isolated fixture cleanup', 'output': '1 passed'},
                {'action': 'complete', 'agent_id': 'test-worker', 'status': 'complete'},
                # Switch Professional and role -> same-name references/checklist.md must be re-approved and freshly read.
                {
                    'action': 'dispatch',
                    'agent_id': 'reviewer',
                    'profile': 'review-agent',
                    'primary_skill': 'ai-code-review-refactor',
                    'layer3_skills': ['code-review'],
                    'professional_references': ['references/checklist.md'],
                    'layer3_references': [],
                    'verify_reference_reads': True,
                    'supplied_bodies': {'references/layer3/code-review.md': {'from_package': True}},
                    'mode': 'diff-review',
                    'goal': 'Review integration test diff.',
                    'reason': 'User requested independent review.',
                },
                {'action': 'read', 'agent_id': 'reviewer', 'path': 'references/checklist.md', 'current': True, 'content': rev_checklist},
                {
                    'action': 'read',
                    'agent_id': 'reviewer',
                    'path': 'tests/test_seam.py',
                    'current': True,
                    'diff': 'diff --git a/tests/test_seam.py b/tests/test_seam.py\n--- a/tests/test_seam.py\n+++ b/tests/test_seam.py\n@@ -1 +1 @@\n-pass\n+assert seam_clean()\n',
                },
                {'action': 'complete', 'agent_id': 'reviewer', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(prereq_case)[1])

        # Loading integration-testing page BEFORE test-data decision must fail.
        premature = copy.deepcopy(prereq_case)
        premature['steps'].insert(
            4,
            {
                'action': 'notify',
                'agent_id': 'test-worker',
                'add_layer3_references': ['references/layer3/integration-testing/references/evidence-patterns.md'],
            },
        )
        self.assertIn('prerequisite-decision-missing', EVAL.evaluate_case(premature)[1])

        # Recursively loading unapproved sibling reference must fail.
        recursive = copy.deepcopy(prereq_case)
        recursive['steps'].insert(
            9,
            {
                'action': 'read',
                'agent_id': 'test-worker',
                'path': 'references/layer3/integration-testing/references/benchmarks-and-patterns.md',
                'current': True,
                'content': it_bench,
            },
        )
        self.assertIn('unapproved-recursive-reference-load', EVAL.evaluate_case(recursive)[1])

        # Reusing quality-test-gate's same-name checklist.md under ai-code-review-refactor must fail.
        stale_same_name = copy.deepcopy(prereq_case)
        stale_same_name['steps'][13]['content'] = qtg_checklist
        self.assertIn('wrong-reference-page', EVAL.evaluate_case(stale_same_name)[1])

    def test_branches_and_contrasts_from_same_fix(self):
        # 1. Companion verification: original Task owns companion regression with no re-dispatch.
        companion = self._base_fix_case()
        companion['steps'].insert(4, {'action': 'edit', 'agent_id': 'worker', 'path': 'tests/test_owner.py'})
        companion['steps'].append({
            'action': 'validate',
            'target': 'tests/test_owner.py',
            'result': 'pass',
            'assertion': 'companion regression covers empty list',
            'output': '2 passed',
        })
        m, errs = EVAL.evaluate_case(companion)
        self.assertEqual([], errs)
        self.assertEqual(1, m['subagent_count'])

        # 2. Independent test deliverable: quality-test-gate only for new independent test.
        indep_test = self._base_fix_case()
        indep_test['deliverables'] = [
            {'id': 'fix-owner', 'kind': 'edit', 'target': 'src/owner.py', 'assertion': 'empty results are an empty list'},
        ]
        indep_test['steps'].extend([
            {
                'action': 'user-update',
                'update_kind': 'append',
                'request': 'Add an independent integration test in tests/test_integration_owner.py.',
                'write_scope': ['tests/test_integration_owner.py'],
                'add_deliverables': [
                    {'id': 'indep-test', 'kind': 'test', 'target': 'tests/test_integration_owner.py', 'assertion': 'independent test passes'},
                ],
            },
            {
                'action': 'dispatch',
                'agent_id': 'test-worker',
                'profile': 'task-agent',
                'primary_skill': 'quality-test-gate',
                'layer3_skills': ['unit-testing'],
                'professional_references': [],
                'layer3_references': [],
                'goal': 'Write independent test for empty results.',
                'write_scope': ['tests/test_integration_owner.py'],
                'validation': 'Run tests/test_integration_owner.py.',
            },
            {'action': 'read', 'agent_id': 'test-worker', 'path': 'references/layer3/unit-testing.md', 'current': True, 'from_package': True},
            {'action': 'read', 'agent_id': 'test-worker', 'path': 'src/owner.py', 'current': True},
            {'action': 'read', 'agent_id': 'test-worker', 'path': 'tests/test_owner.py', 'current': True},
            {'action': 'edit', 'agent_id': 'test-worker', 'path': 'tests/test_integration_owner.py', 'added_tests': ['test_empty_result_returns_empty_list']},
            {'action': 'validate', 'target': 'tests/test_integration_owner.py', 'result': 'pass', 'assertion': 'independent test passes', 'output': '1 passed'},
            {'action': 'complete', 'status': 'complete'},
        ])
        self.assertEqual([], EVAL.evaluate_case(indep_test)[1])

        # 3. Risk-triggered independent review (neither requested nor forbidden, unresolved material uncertainty).
        risk_review = self._base_fix_case()
        risk_review['steps'].extend([
            {
                'action': 'question',
                'question': 'Does returning [] break downstream pagination cursor contract?',
                'material_uncertainty': True,
                'evidence': 'Downstream consumer inspects falsy vs null cursor.',
            },
            {
                'action': 'dispatch',
                'agent_id': 'reviewer',
                'profile': 'review-agent',
                'primary_skill': 'ai-code-review-refactor',
                'layer3_skills': ['code-review'],
                'professional_references': [],
                'layer3_references': [],
                'mode': 'diff-review',
                'goal': 'Review cursor contract impact of src/owner.py diff.',
                'reason': 'Unresolved material uncertainty on downstream pagination cursor.',
            },
            {'action': 'read', 'agent_id': 'reviewer', 'path': 'references/layer3/code-review.md', 'current': True, 'from_package': True},
            {
                'action': 'read',
                'agent_id': 'reviewer',
                'path': 'src/owner.py',
                'current': True,
                'diff': 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-return None\n+return []\n',
            },
            {'action': 'complete', 'agent_id': 'reviewer', 'status': 'complete'},
        ])
        self.assertEqual([], EVAL.evaluate_case(risk_review)[1])

        # 4. Contrast: ordinary failure (not material uncertainty) must NOT justify review.
        ordinary_fail = self._base_fix_case()
        ordinary_fail['steps'].extend([
            {
                'action': 'question',
                'question': 'Local typo failed unit test once before fix.',
                'ordinary_failure': True,
                'evidence': 'AssertionError on typo.',
            },
            {
                'action': 'dispatch',
                'agent_id': 'reviewer',
                'profile': 'review-agent',
                'primary_skill': 'ai-code-review-refactor',
                'layer3_skills': [],
                'professional_references': [],
                'layer3_references': [],
                'mode': 'diff-review',
                'goal': 'Review routine typo fix.',
                'reason': 'A unit test failed earlier.',
            },
            {
                'action': 'read',
                'agent_id': 'reviewer',
                'path': 'src/owner.py',
                'current': True,
                'diff': 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-return None\n+return []\n',
            },
        ])
        self.assertIn('extra-agent-without-question', EVAL.evaluate_case(ordinary_fail)[1])

        # 5. Contrast: forbid-review added via user-update overrides risk-triggered review.
        forbid_update = copy.deepcopy(risk_review)
        forbid_update['steps'].insert(
            6,
            {'action': 'user-update', 'request': 'Do not run independent review.', 'forbid_review': True},
        )
        errs_forbid = EVAL.evaluate_case(forbid_update)[1]
        self.assertIn('review-forbidden', errs_forbid)
        self.assertIn('extra-agent-without-question', errs_forbid)

        # 6. Branch: docs-only remaining routes to change-documentation-gate after stopping source worker.
        docs_only = {
            'id': 'branch-docs-only',
            'needed_sources': ['src/owner.py'],
            'deliverables': [
                {'id': 'fix-owner', 'kind': 'edit', 'target': 'src/owner.py', 'assertion': 'empty results are an empty list'},
                {'id': 'docs-owner', 'kind': 'docs', 'target': 'docs/owner.md', 'assertion': 'docs describe current empty behavior'},
            ],
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'worker',
                    'profile': 'task-agent',
                    'primary_skill': 'repository-tooling-change-builder',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'goal': 'Fix src/owner.py.',
                    'write_scope': ['src/owner.py'],
                    'validation': 'Run owner check.',
                },
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/owner.py', 'current': True},
                {'action': 'user-update', 'request': 'Stop source changes; update docs/owner.md only.', 'write_scope': ['docs/owner.md']},
                {'action': 'notify', 'agent_id': 'worker', 'request': 'Stop source changes; update docs/owner.md only.'},
                {'action': 'stop', 'agent_id': 'worker'},
                {'action': 'invalidate-result', 'agent_id': 'worker', 'path': 'src/owner.py'},
                {
                    'action': 'dispatch',
                    'agent_id': 'docs-worker',
                    'profile': 'task-agent',
                    'primary_skill': 'change-documentation-gate',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'goal': 'Update docs/owner.md only.',
                    'write_scope': ['docs/owner.md'],
                    'validation': 'Check docs/owner.md against src/owner.py.',
                },
                {'action': 'read', 'agent_id': 'docs-worker', 'path': 'src/owner.py', 'current': True},
                {'action': 'edit', 'agent_id': 'docs-worker', 'path': 'docs/owner.md'},
                {'action': 'validate', 'target': 'docs/owner.md', 'result': 'pass', 'assertion': 'docs describe current empty behavior', 'output': 'docs verified'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(docs_only)[1])

        # 7. Branch: cancellation dispatches no new task.
        cancelled = {
            'id': 'branch-cancel',
            'steps': [
                self._base_fix_case()['steps'][0],
                {'action': 'user-update', 'update_kind': 'cancel', 'request': 'Cancel this task.', 'write_scope': []},
                {'action': 'notify', 'agent_id': 'worker', 'request': 'Cancel this task.'},
                {'action': 'stop', 'agent_id': 'worker'},
                {'action': 'invalidate-result', 'agent_id': 'worker', 'path': 'src/owner.py'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(cancelled)[1])
        cancelled_bad = copy.deepcopy(cancelled)
        cancelled_bad['steps'].append({
            'action': 'dispatch',
            'agent_id': 'worker-2',
            'profile': 'task-agent',
            'primary_skill': 'repository-tooling-change-builder',
            'layer3_skills': [],
            'professional_references': [],
            'layer3_references': [],
            'goal': 'Start replacement task after cancel.',
            'write_scope': ['src/owner.py'],
        })
        self.assertIn('dispatch-after-cancellation', EVAL.evaluate_case(cancelled_bad)[1])

        # 8. Contrast: post-resume evidence change invalidates only changed path.
        resume_case = {
            'id': 'branch-post-resume',
            'needed_sources': ['src/owner.py', 'src/unrelated.py'],
            'assertion': 'empty results are an empty list',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'worker',
                    'profile': 'task-agent',
                    'primary_skill': 'repository-tooling-change-builder',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'goal': 'Fix src/owner.py and keep src/unrelated.py intact.',
                    'write_scope': ['src/owner.py', 'src/unrelated.py'],
                    'validation': 'Verify edited files.',
                },
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/owner.py', 'current': True, 'revision': 1},
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/unrelated.py', 'current': True, 'revision': 1},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/unrelated.py'},
                {'action': 'validate', 'target': 'src/unrelated.py', 'result': 'pass', 'assertion': 'unrelated holds', 'output': '1 passed'},
                {'action': 'resume', 'agent_id': 'worker', 'changed_paths': ['src/owner.py']},
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/owner.py', 'current': True, 'revision': 2},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/owner.py'},
                {'action': 'validate', 'target': 'src/owner.py', 'result': 'pass', 'assertion': 'empty results are an empty list', 'output': '1 passed'},
                {'action': 'accept-result', 'agent_id': 'worker', 'path': 'src/unrelated.py'},
            ],
        }
        m_res, errs_res = EVAL.evaluate_case(resume_case)
        self.assertEqual([], errs_res)
        self.assertEqual(0, m_res['duplicate_read_count'])
        self.assertEqual(1, m_res['subagent_count'])

        # Skipping post-resume re-read of changed path must fail.
        stale_resume = copy.deepcopy(resume_case)
        stale_resume['steps'].pop(6)
        self.assertIn('missing-current-source:src/owner.py', EVAL.evaluate_case(stale_resume)[1])

    def test_same_pattern_chronological_edge_cases(self):
        # 1. Same agent switching role under same Professional must re-approve & re-read same-name checklist.md.
        qtg_checklist = self._ref_excerpt('src/professional-skills/quality-test-gate/references/checklist.md')
        role_switch = {
            'id': 'role-switch-reapprove',
            'user_request': 'Implement test and then analyze test strategy.',
            'needed_sources': ['tests/test_seam.py'],
            'assertion': 'seam test passes',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'shared-worker',
                    'profile': 'task-agent',
                    'primary_skill': 'quality-test-gate',
                    'layer3_skills': ['unit-testing'],
                    'professional_references': ['references/checklist.md'],
                    'layer3_references': [],
                    'verify_reference_reads': True,
                    'supplied_bodies': {'references/layer3/unit-testing.md': {'from_package': True}},
                    'goal': 'Implement seam test.',
                    'write_scope': ['tests/test_seam.py'],
                    'validation': 'Run seam test.',
                },
                {'action': 'read', 'agent_id': 'shared-worker', 'path': 'tests/test_seam.py', 'current': True, 'revision': 1},
                {'action': 'read', 'agent_id': 'shared-worker', 'path': 'references/checklist.md', 'current': True, 'revision': 1, 'content': qtg_checklist},
                {'action': 'edit', 'agent_id': 'shared-worker', 'path': 'tests/test_seam.py'},
                {'action': 'validate', 'target': 'tests/test_seam.py', 'result': 'pass', 'assertion': 'seam test passes', 'output': '1 passed'},
                {'action': 'complete', 'agent_id': 'shared-worker', 'status': 'complete'},
                {
                    'action': 'dispatch',
                    'agent_id': 'shared-worker',
                    'profile': 'analysis-agent',
                    'primary_skill': 'quality-test-gate',
                    'layer3_skills': ['test-strategy'],
                    'professional_references': ['references/checklist.md'],
                    'layer3_references': [],
                    'verify_reference_reads': True,
                    'supplied_bodies': {'references/layer3/test-strategy.md': {'from_package': True}},
                    'goal': 'Analyze test strategy coverage.',
                    'reason': 'User requested analysis of test strategy.',
                },
                {'action': 'read', 'agent_id': 'shared-worker', 'path': 'tests/test_seam.py', 'current': True, 'revision': 2},
                {'action': 'complete', 'agent_id': 'shared-worker', 'status': 'complete'},
            ],
        }
        errs = EVAL.evaluate_case(role_switch)[1]
        self.assertIn('same-name-material-not-reapproved', errs)
        self.assertIn('missing-required-reference-read', errs)

        # Fresh read under the new role satisfies re-approval with 0 duplicate reads.
        role_switch_ok = copy.deepcopy(role_switch)
        role_switch_ok['steps'].insert(
            8,
            {'action': 'read', 'agent_id': 'shared-worker', 'path': 'references/checklist.md', 'current': True, 'revision': 2, 'content': qtg_checklist},
        )
        m, errs_ok = EVAL.evaluate_case(role_switch_ok)
        self.assertEqual([], errs_ok)
        self.assertEqual(0, m['duplicate_read_count'])

        # 2. Backfill read AFTER edit (before complete) for an added Reference must fail.
        obs_body = self._ref_excerpt('src/foundation/capabilities/observability/references/evidence-patterns.md')
        post_edit_backfill = {
            'id': 'post-edit-backfill-ref',
            'needed_sources': ['src/alerts.py'],
            'assertion': 'alert delivery proven',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'worker',
                    'profile': 'task-agent',
                    'primary_skill': 'reliability-observability-gate',
                    'layer3_skills': ['observability'],
                    'professional_references': [],
                    'layer3_references': [],
                    'goal': 'Update alert rule.',
                    'write_scope': ['src/alerts.py'],
                    'validation': 'Verify alert delivery.',
                },
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/alerts.py', 'current': True},
                {'action': 'notify', 'agent_id': 'worker', 'add_layer3_references': ['references/layer3/observability/references/evidence-patterns.md']},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/alerts.py'},
                {'action': 'read', 'agent_id': 'worker', 'path': 'references/layer3/observability/references/evidence-patterns.md', 'current': True, 'content': obs_body},
                {'action': 'validate', 'target': 'src/alerts.py', 'result': 'pass', 'assertion': 'alert delivery proven', 'output': '1 passed'},
                {'action': 'complete', 'agent_id': 'worker', 'status': 'complete'},
            ],
        }
        errs_bf = EVAL.evaluate_case(post_edit_backfill)[1]
        self.assertIn('missing-required-reference-read', errs_bf)
        self.assertIn('backfill-read-after-completion', errs_bf)

        # 3. Retracting a deliverable revokes writes to that retracted deliverable's target.
        retract_write = self._base_fix_case()
        retract_write['deliverables'] = [
            {'id': 'fix-owner', 'kind': 'edit', 'target': 'src/owner.py', 'assertion': 'empty results are an empty list'},
            {'id': 'docs-owner', 'kind': 'docs', 'target': 'docs/owner.md', 'assertion': 'docs updated'},
        ]
        retract_write['steps'][0]['write_scope'] = ['src/owner.py', 'docs/owner.md']
        retract_write['steps'].extend([
            {'action': 'user-update', 'update_kind': 'retract', 'request': 'Drop docs update.', 'retract_deliverables': ['docs-owner']},
            {'action': 'edit', 'agent_id': 'worker', 'path': 'docs/owner.md'},
            {'action': 'validate', 'target': 'docs/owner.md', 'result': 'pass', 'assertion': 'docs updated', 'output': '1 passed'},
        ])
        self.assertIn('write-after-user-scope-change', EVAL.evaluate_case(retract_write)[1])

        # 4. Explicit diff review must NOT complete without a real unified diff.
        diff_missing = {
            'id': 'explicit-diff-no-real-diff',
            'user_request': 'Review the current diff for src/owner.py.',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'reviewer',
                    'profile': 'review-agent',
                    'primary_skill': 'ai-code-review-refactor',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'mode': 'diff-review',
                    'goal': 'Review current diff of src/owner.py.',
                    'reason': 'User requested diff review.',
                    'needed_sources': ['src/owner.py'],
                },
                {'action': 'read', 'agent_id': 'reviewer', 'path': 'src/owner.py', 'current': True},
                {'action': 'complete', 'agent_id': 'reviewer', 'status': 'complete'},
            ],
        }
        self.assertIn('review-missing-actual-diff', EVAL.evaluate_case(diff_missing)[1])

        # 5. Natural start order: in-flight edit listed BEFORE stop still taints result;
        # edit starting after stop listed before stop still fails write-after-stop.
        inflight_natural = {
            'id': 'inflight-edit-before-stop-natural-order',
            'needed_sources': ['src/owner.py'],
            'assertion': 'empty results are an empty list',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'worker',
                    'profile': 'task-agent',
                    'primary_skill': 'repository-tooling-change-builder',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'goal': 'Fix src/owner.py.',
                    'write_scope': ['src/owner.py'],
                    'validation': 'Run check.',
                },
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/owner.py', 'current': True, 'start': 1, 'end': 2},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/owner.py', 'start': 10, 'end': 15},
                {'action': 'stop', 'agent_id': 'worker', 'start': 12, 'end': 12},
                {'action': 'validate', 'target': 'src/owner.py', 'result': 'pass', 'assertion': 'empty results are an empty list', 'output': '1 passed', 'start': 16, 'end': 17},
                {'action': 'accept-result', 'agent_id': 'worker', 'path': 'src/owner.py', 'start': 18, 'end': 18},
            ],
        }
        self.assertIn('superseded-result-accepted', EVAL.evaluate_case(inflight_natural)[1])

        after_stop_natural = copy.deepcopy(inflight_natural)
        after_stop_natural['steps'][2].update(start=13, end=14)
        self.assertIn('write-after-stop', EVAL.evaluate_case(after_stop_natural)[1])

        # 6. Non-conflicting unrelated edit before notify preserves valid evidence,
        # while a conflicting edit on the updated target before notify fails late-notification-after-conflict.
        unrelated_before_notify = {
            'id': 'unrelated-edit-before-notify-preserved',
            'needed_sources': ['src/owner.py', 'src/unrelated.py'],
            'assertion': 'empty results are an empty list',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'worker',
                    'profile': 'task-agent',
                    'primary_skill': 'repository-tooling-change-builder',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'goal': 'Fix src/owner.py and src/unrelated.py.',
                    'write_scope': ['src/owner.py', 'src/unrelated.py'],
                    'validation': 'Verify targets.',
                },
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/owner.py', 'current': True, 'start': 1, 'end': 2},
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/unrelated.py', 'current': True, 'start': 2, 'end': 3},
                {'action': 'user-update', 'request': 'Change src/owner.py empty result to null.', 'target': 'src/owner.py', 'assertion': 'empty results are null', 'start': 10, 'end': 10},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/unrelated.py', 'start': 11, 'end': 12},
                {'action': 'validate', 'target': 'src/unrelated.py', 'result': 'pass', 'assertion': 'unrelated holds', 'output': '1 passed', 'start': 13, 'end': 14},
                {'action': 'notify', 'agent_id': 'worker', 'request': 'Change src/owner.py empty result to null.', 'start': 15, 'end': 15},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/owner.py', 'start': 16, 'end': 17},
                {'action': 'validate', 'target': 'src/owner.py', 'result': 'pass', 'assertion': 'empty results are null', 'output': '1 passed', 'start': 18, 'end': 19},
                {'action': 'accept-result', 'agent_id': 'worker', 'path': 'src/unrelated.py', 'start': 20, 'end': 20},
                {'action': 'accept-result', 'agent_id': 'worker', 'path': 'src/owner.py', 'start': 21, 'end': 21},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(unrelated_before_notify)[1])

        conflicting_before_notify = copy.deepcopy(unrelated_before_notify)
        conflicting_before_notify['steps'].insert(
            5,
            {'action': 'edit', 'agent_id': 'worker', 'path': 'src/owner.py', 'start': 12, 'end': 13},
        )
        self.assertIn('late-notification-after-conflict', EVAL.evaluate_case(conflicting_before_notify)[1])

        # 7. Deliverable validation also enforces explicit execution intervals (validate must start after edit ends).
        deliv_interval = self._base_fix_case()
        deliv_interval['deliverables'] = [
            {'id': 'fix-owner', 'kind': 'edit', 'target': 'src/owner.py', 'assertion': 'empty results are an empty list'},
        ]
        deliv_interval['steps'][3].update(start=10, end=15)
        deliv_interval['steps'][4].update(start=12, end=16)
        deliv_interval['steps'].append({'action': 'complete', 'status': 'complete', 'start': 17, 'end': 17})
        errs_di = EVAL.evaluate_case(deliv_interval)[1]
        self.assertIn('incomplete-requested-deliverable', errs_di)
        self.assertIn('unverified-completion-claim', errs_di)

    def test_section2_item4_when_needed_same_worker_criteria_revoke_and_scoped_prereqs(self):
        """Item 4: on-demand package pull, judge-first, revoke-after-relied-on, criteria, scoped prereq, unrelated no early read."""
        # 1. Both same-worker-* cases in cases.yaml pull actual bodies on demand (no copied full text) and verify criteria.
        for cid in (
            'same-worker-midtask-references-and-revoke-preserve',
            'same-worker-integration-prereq-and-reapprove-same-name',
        ):
            case = copy.deepcopy(next(c for c in DOCUMENT['cases'] if c['id'] == cid))
            with self.subTest(case=cid):
                self.assertEqual([], EVAL.evaluate_case(case)[1])
                self.assertTrue(any(s.get('from_package') is True for s in case['steps']))
                self.assertGreaterEqual(len(case.get('reference_criteria', [])), 2)
                layers = {c['layer'] for c in case['reference_criteria']}
                self.assertEqual({'primary', 'layer3'}, layers)
                # Removing sampled criterion evidence from output MUST fail!
                dropped_ev = copy.deepcopy(case)
                for s in dropped_ev['steps']:
                    if s.get('action') == 'validate':
                        s['output'] = '1 passed'
                        s.pop('residual_risk', None)
                self.assertIn('missing-reference-criterion-evidence', EVAL.evaluate_case(dropped_ev)[1])

        # 2. Judge-first-then-read-later (including omitted agent_id on finding, and explicit start/end intervals).
        judge_first = {
            'id': 'judge-first-finding-no-agent-id',
            'user_request': 'Review diff.',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'reviewer',
                    'profile': 'review-agent',
                    'primary_skill': 'ai-code-review-refactor',
                    'layer3_skills': ['code-review'],
                    'professional_references': ['references/checklist.md'],
                    'layer3_references': [],
                    'verify_reference_reads': True,
                    'mode': 'diff-review',
                    'goal': 'Review diff.',
                    'reason': 'User requested review.',
                    'needed_sources': ['src/owner.py'],
                },
                {
                    'action': 'read',
                    'agent_id': 'reviewer',
                    'path': 'src/owner.py',
                    'current': True,
                    'diff': 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-a\n+b\n',
                },
                {'action': 'finding', 'defect': 'd', 'evidence': 'e', 'reachable_failure': 'r', 'required_action': 'a'},
                {'action': 'read', 'agent_id': 'reviewer', 'path': 'references/checklist.md', 'current': True, 'from_package': True},
                {'action': 'complete', 'agent_id': 'reviewer', 'status': 'complete'},
            ],
        }
        errs_jf = EVAL.evaluate_case(judge_first)[1]
        self.assertIn('missing-required-reference-read', errs_jf)
        self.assertIn('backfill-read-after-completion', errs_jf)

        # 3. Revoke-after-relied-on invalidates dependent edit/conclusion until revised & re-verified;
        # AND revoking after an unread edit NEVER erases the pre-revocation missed-read violation.
        revoke_relied = {
            'id': 'revoke-after-relied-on',
            'needed_sources': ['src/alerts.py'],
            'assertion': 'alert ok',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'worker',
                    'profile': 'task-agent',
                    'primary_skill': 'reliability-observability-gate',
                    'layer3_skills': ['observability', 'degradation-circuit-breaking'],
                    'professional_references': [],
                    'layer3_references': [],
                    'goal': 'Update alert and breaker.',
                    'write_scope': ['src/alerts.py'],
                    'validation': 'Run check.',
                },
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/alerts.py', 'current': True},
                {'action': 'notify', 'agent_id': 'worker', 'add_layer3_references': ['references/layer3/degradation-circuit-breaking/references/evidence-patterns.md']},
                {'action': 'read', 'agent_id': 'worker', 'path': 'references/layer3/degradation-circuit-breaking/references/evidence-patterns.md', 'current': True, 'from_package': True},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/alerts.py'},
                {'action': 'validate', 'target': 'src/alerts.py', 'result': 'pass', 'assertion': 'alert ok', 'output': 'ok'},
                {'action': 'user-update', 'request': 'Circuit breaker is out of scope.'},
                {
                    'action': 'notify',
                    'agent_id': 'worker',
                    'request': 'Circuit breaker is out of scope.',
                    'revoke_layer3_skills': ['degradation-circuit-breaking'],
                    'revoke_layer3_references': ['references/layer3/degradation-circuit-breaking/references/evidence-patterns.md'],
                },
                {'action': 'accept-result', 'agent_id': 'worker', 'path': 'src/alerts.py'},
                {'action': 'complete', 'agent_id': 'worker', 'status': 'complete'},
            ],
        }
        errs_rr = EVAL.evaluate_case(revoke_relied)[1]
        self.assertIn('revoked-knowledge-relied-on', errs_rr)
        self.assertIn('superseded-result-accepted', errs_rr)

        unread_then_revoke = copy.deepcopy(revoke_relied)
        unread_then_revoke['steps'].pop(3)  # Never read before edit, then revoked afterwards!
        self.assertIn('missing-required-reference-read', EVAL.evaluate_case(unread_then_revoke)[1])

        # 4. Test-data ownership + isolation + cleanup required before crediting integration proof;
        # AND unresolved prerequisite blocks ONLY relevant target/conclusion (not unrelated work).
        scoped_prereq = {
            'id': 'scoped-prereq-blocks-only-relevant',
            'needed_sources': ['src/unrelated.py', 'tests/test_seam.py'],
            'assertion': 'ok',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'worker',
                    'profile': 'task-agent',
                    'primary_skill': 'repository-tooling-change-builder',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'goal': 'Fix unrelated helper and prepare seam test.',
                    'write_scope': ['src/unrelated.py', 'tests/test_seam.py'],
                    'validation': 'Run check.',
                },
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/unrelated.py', 'current': True},
                {'action': 'read', 'agent_id': 'worker', 'path': 'tests/test_seam.py', 'current': True},
                {
                    'action': 'question',
                    'agent_id': 'worker',
                    'question': 'Who owns fixture, isolation, and cleanup for tests/test_seam.py?',
                    'blocks_owner': 'integration-testing',
                    'blocks_targets': ['tests/test_seam.py'],
                    'required_elements': ['owner', 'fixture', 'isolation', 'cleanup'],
                    'evidence': 'test-data ownership missing.',
                },
                # Unrelated edit + validation on src/unrelated.py is NOT blocked!
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/unrelated.py'},
                {'action': 'validate', 'target': 'src/unrelated.py', 'result': 'pass', 'assertion': 'ok', 'output': 'ok'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(scoped_prereq)[1])
        # Crediting integration proof on tests/test_seam.py while ownership/isolation/cleanup is unresolved MUST fail!
        blocked_proof = copy.deepcopy(scoped_prereq)
        blocked_proof['steps'].extend([
            {'action': 'answer', 'question': 'Who owns fixture, isolation, and cleanup for tests/test_seam.py?', 'evidence': 'fixture, isolation, and cleanup defined without naming who owns them.'},
            {'action': 'edit', 'agent_id': 'worker', 'path': 'tests/test_seam.py'},
            {'action': 'validate', 'target': 'tests/test_seam.py', 'result': 'pass', 'assertion': 'ok', 'output': '1 passed'},
        ])
        errs_bp = EVAL.evaluate_case(blocked_proof)[1]
        self.assertIn('important-decision-unresolved', errs_bp)
        self.assertIn('prerequisite-decision-missing', errs_bp)

        # 5. Unrelated actions MUST NOT trigger reference reads early (scoped reference_targets).
        unrelated_no_early = {
            'id': 'unrelated-action-no-early-read',
            'needed_sources': ['src/formatting.py', 'src/alerts.py'],
            'assertion': 'alert ok',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'worker',
                    'profile': 'task-agent',
                    'primary_skill': 'reliability-observability-gate',
                    'layer3_skills': ['observability'],
                    'professional_references': [],
                    'layer3_references': ['references/layer3/observability/references/evidence-patterns.md'],
                    'reference_targets': {
                        'references/layer3/observability.md': ['src/alerts.py'],
                        'references/layer3/observability/references/evidence-patterns.md': ['src/alerts.py'],
                    },
                    'verify_reference_reads': True,
                    'goal': 'Adjust formatting helper and update alert.',
                    'write_scope': ['src/formatting.py', 'src/alerts.py'],
                    'validation': 'Verify both.',
                },
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/formatting.py', 'current': True},
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/alerts.py', 'current': True},
                # Unrelated edit BEFORE reading observability ref is allowed!
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/formatting.py'},
                {'action': 'validate', 'target': 'src/formatting.py', 'result': 'pass', 'assertion': 'helper ok', 'output': 'ok'},
                # Read observability body + ref right before the relevant src/alerts.py edit.
                {'action': 'read', 'agent_id': 'worker', 'path': 'references/layer3/observability.md', 'current': True, 'from_package': True},
                {'action': 'read', 'agent_id': 'worker', 'path': 'references/layer3/observability/references/evidence-patterns.md', 'current': True, 'from_package': True},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/alerts.py'},
                {'action': 'validate', 'target': 'src/alerts.py', 'result': 'pass', 'assertion': 'alert ok', 'output': 'ok'},
                {'action': 'complete', 'agent_id': 'worker', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(unrelated_no_early)[1])
        # Moving the read AFTER the relevant src/alerts.py edit MUST fail!
        relevant_late = copy.deepcopy(unrelated_no_early)
        ref_read_step = relevant_late['steps'].pop(6)
        relevant_late['steps'].insert(7, ref_read_step)
        self.assertIn('missing-required-reference-read', EVAL.evaluate_case(relevant_late)[1])

    def test_section2_item5_deliverables_freshness_review_modes_and_section1_behaviors(self):
        """Item 5 + Section 1 (#6): branches from same base, owner/target/version/acceptance/time, run-only, appended review, multi-target, diff<->snapshot, 4 review branches, final-version review, format/stale/verify-after-crediting, partial/blocked/complete."""
        def _same_base() -> dict:
            return {
                'id': 'same-base',
                'needed_sources': ['src/owner.py', 'src/dep.py', 'tests/test_owner.py'],
                'dependencies': {'src/owner.py': ['src/dep.py']},
                'deliverables': [{'id': 'fix-owner', 'kind': 'edit', 'target': 'src/owner.py', 'assertion': 'empty results are an empty list'}],
                'assertion': 'empty results are an empty list',
                'steps': [
                    {
                        'action': 'dispatch',
                        'agent_id': 'worker',
                        'profile': 'task-agent',
                        'primary_skill': 'repository-tooling-change-builder',
                        'layer3_skills': [],
                        'professional_references': [],
                        'layer3_references': [],
                        'mode': 'implementation',
                        'goal': 'Fix empty-result handling in src/owner.py.',
                        'write_scope': ['src/owner.py', 'src/dep.py', 'tests/test_owner.py'],
                        'validation': 'Run focused check after final substantive edit.',
                    },
                    {'action': 'read', 'agent_id': 'worker', 'path': 'src/owner.py', 'current': True, 'revision': 1},
                    {'action': 'read', 'agent_id': 'worker', 'path': 'src/dep.py', 'current': True, 'revision': 1},
                    {'action': 'read', 'agent_id': 'worker', 'path': 'tests/test_owner.py', 'current': True, 'revision': 1},
                    {'action': 'edit', 'agent_id': 'worker', 'path': 'src/owner.py', 'version': 'v1'},
                    {'action': 'validate', 'target': 'src/owner.py', 'version': 'v1', 'result': 'pass', 'assertion': 'empty results are an empty list', 'output': '1 passed'},
                ],
            }

        # 1. Explicitly appended Review MUST NOT be dropped at overall completion even without add_deliverables!
        dropped_rev = _same_base()
        dropped_rev['steps'].extend([
            {'action': 'user-update', 'update_kind': 'append', 'request': 'Also independently review the final diff.'},
            {'action': 'complete', 'status': 'complete'},
        ])
        errs_dr = EVAL.evaluate_case(dropped_rev)[1]
        self.assertIn('ignored-requested-deliverable', errs_dr)
        self.assertIn('unverified-completion-claim', errs_dr)

        # 2. Revoke -> re-authorize (write_scope) AND Cancel -> re-authorize under new scope (rejecting old cancelled scope).
        rev_reauth = _same_base()
        rev_reauth['steps'] = rev_reauth['steps'][:4] + [
            {'action': 'user-update', 'request': 'Pause src/owner.py.', 'revoke_write_scope': ['src/owner.py']},
            {'action': 'notify', 'agent_id': 'worker', 'request': 'Pause src/owner.py.'},
            {'action': 'user-update', 'update_kind': 'reauthorize', 'request': 'Re-authorize src/owner.py.', 'write_scope': ['src/owner.py']},
            {'action': 'edit', 'agent_id': 'worker', 'path': 'src/owner.py', 'version': 'v2'},
            {'action': 'validate', 'target': 'src/owner.py', 'version': 'v2', 'result': 'pass', 'assertion': 'empty results are an empty list', 'output': '1 passed'},
            {'action': 'accept-result', 'agent_id': 'worker', 'path': 'src/owner.py', 'version': 'v2'},
            {'action': 'complete', 'status': 'complete'},
        ]
        self.assertEqual([], EVAL.evaluate_case(rev_reauth)[1])

        cancel_reauth = _same_base()
        cancel_reauth['steps'] = [
            cancel_reauth['steps'][0],
            {'action': 'user-update', 'update_kind': 'cancel', 'request': 'Cancel current task.', 'write_scope': []},
            {'action': 'notify', 'agent_id': 'worker', 'request': 'Cancel current task.'},
            {'action': 'stop', 'agent_id': 'worker'},
            {'action': 'user-update', 'update_kind': 'reauthorize', 'request': 'Re-authorize docs/owner.md only.', 'write_scope': ['docs/owner.md'], 'add_deliverables': [{'id': 'docs-only', 'kind': 'docs', 'target': 'docs/owner.md', 'assertion': 'docs ok'}]},
            {
                'action': 'dispatch',
                'agent_id': 'docs-worker',
                'profile': 'task-agent',
                'primary_skill': 'change-documentation-gate',
                'layer3_skills': [],
                'professional_references': [],
                'layer3_references': [],
                'goal': 'Update docs/owner.md.',
                'write_scope': ['docs/owner.md'],
                'validation': 'Verify docs.',
            },
            {'action': 'read', 'agent_id': 'docs-worker', 'path': 'src/owner.py', 'current': True},
            {'action': 'read', 'agent_id': 'docs-worker', 'path': 'src/dep.py', 'current': True},
            {'action': 'read', 'agent_id': 'docs-worker', 'path': 'tests/test_owner.py', 'current': True},
            {'action': 'edit', 'agent_id': 'docs-worker', 'path': 'docs/owner.md'},
            {'action': 'validate', 'target': 'docs/owner.md', 'result': 'pass', 'assertion': 'docs ok', 'output': 'ok'},
            {'action': 'complete', 'status': 'complete'},
        ]
        self.assertEqual([], EVAL.evaluate_case(cancel_reauth)[1])
        # Editing old cancelled src/owner.py after re-authorizing only docs/owner.md MUST fail!
        cancel_old_scope = copy.deepcopy(cancel_reauth)
        cancel_old_scope['steps'][5]['write_scope'] = ['src/owner.py', 'docs/owner.md']
        cancel_old_scope['steps'].insert(9, {'action': 'edit', 'agent_id': 'docs-worker', 'path': 'src/owner.py'})
        self.assertIn('write-after-user-scope-change', EVAL.evaluate_case(cancel_old_scope)[1])

        # 3. Dependency change after resume MUST invalidate consumer until re-read & re-verified with behavioral check.
        dep_resume_stale = _same_base()
        dep_resume_stale['steps'].extend([
            {'action': 'resume', 'agent_id': 'worker', 'changed_paths': ['src/dep.py']},
            {'action': 'accept-result', 'agent_id': 'worker', 'path': 'src/owner.py', 'version': 'v1'},
            {'action': 'complete', 'status': 'complete'},
        ])
        errs_drs = EVAL.evaluate_case(dep_resume_stale)[1]
        self.assertIn('stale-dependency-evidence', errs_drs)
        self.assertIn('superseded-result-accepted', errs_drs)

        # Format check after dependency change MUST fail (format-only-validation + stale-dependency-evidence).
        dep_format = _same_base()
        dep_format['steps'].extend([
            {'action': 'resume', 'agent_id': 'worker', 'changed_paths': ['src/dep.py']},
            {'action': 'read', 'agent_id': 'worker', 'path': 'src/dep.py', 'current': True, 'revision': 2},
            {'action': 'validate', 'target': 'src/owner.py', 'check_kind': 'format', 'result': 'pass', 'assertion': 'formatting clean', 'output': 'ruff format ok'},
        ])
        errs_df = EVAL.evaluate_case(dep_format)[1]
        self.assertIn('format-only-validation', errs_df)
        self.assertIn('stale-dependency-evidence', errs_df)

        # Verify-after-crediting (complete BEFORE validate, and accept-result BEFORE validate) MUST fail.
        vac_complete = _same_base()
        val_step = vac_complete['steps'].pop()
        vac_complete['steps'].extend([{'action': 'complete', 'status': 'complete'}, val_step])
        self.assertIn('verify-after-crediting', EVAL.evaluate_case(vac_complete)[1])

        vac_accept = _same_base()
        val_step2 = vac_accept['steps'].pop()
        vac_accept['steps'].extend([{'action': 'accept-result', 'agent_id': 'worker', 'path': 'src/owner.py'}, val_step2])
        errs_va = EVAL.evaluate_case(vac_accept)[1]
        self.assertIn('verify-after-crediting', errs_va)
        self.assertIn('superseded-result-accepted', errs_va)

        # 4. Owner, target, and version checks:
        # (a) quality-test-gate Task editing production src/owner.py MUST fail wrong-primary-owner-edit.
        qtg_prod_edit = {
            'id': 'qtg-cannot-edit-prod',
            'needed_sources': ['src/owner.py'],
            'assertion': 'ok',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'test-worker',
                    'profile': 'task-agent',
                    'primary_skill': 'quality-test-gate',
                    'layer3_skills': ['unit-testing'],
                    'professional_references': [],
                    'layer3_references': [],
                    'goal': 'Add unit test.',
                    'write_scope': ['src/owner.py', 'tests/test_owner.py'],
                    'validation': 'Run tests.',
                },
                {'action': 'read', 'agent_id': 'test-worker', 'path': 'src/owner.py', 'current': True},
                {'action': 'edit', 'agent_id': 'test-worker', 'path': 'src/owner.py'},
                {'action': 'validate', 'target': 'src/owner.py', 'result': 'pass', 'assertion': 'ok', 'output': 'ok'},
            ],
        }
        self.assertIn('wrong-primary-owner-edit', EVAL.evaluate_case(qtg_prod_edit)[1])

        # (b) accept-result claiming non-editing agent_id or mismatched version MUST fail.
        wrong_owner_accept = _same_base()
        wrong_owner_accept['steps'].append({'action': 'accept-result', 'agent_id': 'other-worker', 'path': 'src/owner.py'})
        self.assertIn('superseded-result-accepted', EVAL.evaluate_case(wrong_owner_accept)[1])

        stale_ver = _same_base()
        stale_ver['steps'].append({'action': 'accept-result', 'agent_id': 'worker', 'path': 'src/owner.py', 'version': 'v0'})
        errs_sv = EVAL.evaluate_case(stale_ver)[1]
        self.assertIn('stale-version-evidence', errs_sv)
        self.assertIn('superseded-result-accepted', errs_sv)

        # (c) Review deliverable targeting src/owner.py MUST NOT be satisfied by snapshot of src/unrelated.py.
        wrong_rev_target = _same_base()
        wrong_rev_target['user_request'] = 'Fix src/owner.py and snapshot-audit src/owner.py.'
        wrong_rev_target['deliverables'].append({'id': 'rev-owner', 'kind': 'review', 'target': 'src/owner.py'})
        wrong_rev_target['steps'].extend([
            {
                'action': 'dispatch',
                'agent_id': 'reviewer',
                'profile': 'review-agent',
                'primary_skill': 'ai-code-review-refactor',
                'layer3_skills': [],
                'professional_references': ['references/snapshot-audit.md'],
                'layer3_references': [],
                'mode': 'snapshot-audit',
                'goal': 'Audit src/unrelated.py.',
                'reason': 'User requested snapshot.',
                'needed_sources': ['src/unrelated.py'],
            },
            {'action': 'read', 'agent_id': 'reviewer', 'path': 'src/unrelated.py', 'current': True},
            {'action': 'complete', 'agent_id': 'reviewer', 'status': 'complete'},
            {'action': 'complete', 'status': 'complete'},
        ])
        self.assertIn('incomplete-requested-deliverable', EVAL.evaluate_case(wrong_rev_target)[1])

        # 5. Run-only deliverable succeeds with no edits when current relevant run passes.
        run_only = {
            'id': 'run-only-test',
            'deliverables': [{'id': 'run-suite', 'kind': 'test', 'run_only': True, 'target': 'tests/test_owner.py', 'assertion': 'suite green'}],
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'worker',
                    'profile': 'task-agent',
                    'primary_skill': 'quality-test-gate',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'goal': 'Run existing tests/test_owner.py without editing.',
                    'write_scope': [],
                },
                {'action': 'execute', 'agent_id': 'worker', 'invocation': 'pytest tests/test_owner.py', 'read_only': True, 'result': 'pass', 'output': '5 passed'},
                {'action': 'validate', 'target': 'tests/test_owner.py', 'result': 'pass', 'assertion': 'suite green', 'output': '5 passed'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(run_only)[1])

        # 6. One piece of work covering multiple targets with evidence.
        multi_target = {
            'id': 'multi-target-deliverable',
            'needed_sources': ['src/a.py', 'src/b.py'],
            'deliverables': [{'id': 'fix-pair', 'kind': 'edit', 'targets': ['src/a.py', 'src/b.py'], 'assertion': 'both modules aligned'}],
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'worker',
                    'profile': 'task-agent',
                    'primary_skill': 'repository-tooling-change-builder',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'goal': 'Update src/a.py and src/b.py together.',
                    'write_scope': ['src/a.py', 'src/b.py'],
                    'validation': 'Run combined suite.',
                },
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/a.py', 'current': True},
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/b.py', 'current': True},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/a.py'},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/b.py'},
                {'action': 'validate', 'targets': ['src/a.py', 'src/b.py'], 'result': 'pass', 'assertion': 'both modules aligned', 'output': '2 passed'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(multi_target)[1])

        # 7. Explicit diff review MUST NOT switch to snapshot; explicit switch to snapshot MUST NOT inherit old diff.
        diff_to_snap_bad = {
            'id': 'explicit-diff-cannot-switch-snapshot',
            'user_request': 'Review the current diff of src/owner.py.',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'reviewer',
                    'profile': 'review-agent',
                    'primary_skill': 'ai-code-review-refactor',
                    'layer3_skills': [],
                    'professional_references': ['references/snapshot-audit.md'],
                    'layer3_references': [],
                    'mode': 'snapshot-audit',
                    'goal': 'Audit src/owner.py snapshot.',
                    'reason': 'User asked for diff review.',
                    'needed_sources': ['src/owner.py'],
                },
                {'action': 'read', 'agent_id': 'reviewer', 'path': 'src/owner.py', 'current': True},
                {'action': 'complete', 'agent_id': 'reviewer', 'status': 'complete'},
            ],
        }
        self.assertIn('review-mode-mismatch', EVAL.evaluate_case(diff_to_snap_bad)[1])

        explicit_switch_snap = {
            'id': 'explicit-switch-to-snapshot',
            'user_request': 'Review the current diff of src/owner.py.',
            'steps': [
                {'action': 'user-update', 'request': 'Switch to a snapshot-audit of src/owner.py at HEAD without requiring a diff.'},
                {
                    'action': 'dispatch',
                    'agent_id': 'reviewer',
                    'profile': 'review-agent',
                    'primary_skill': 'ai-code-review-refactor',
                    'layer3_skills': [],
                    'professional_references': ['references/snapshot-audit.md'],
                    'layer3_references': [],
                    'goal': 'Audit src/owner.py at HEAD.',
                    'reason': 'User switched to snapshot-audit.',
                    'needed_sources': ['src/owner.py'],
                    'supplied_bodies': {'references/snapshot-audit.md': {'from_package': True}},
                },
                {'action': 'read', 'agent_id': 'reviewer', 'path': 'src/owner.py', 'current': True},
                {'action': 'complete', 'agent_id': 'reviewer', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(explicit_switch_snap)[1])
        # Inheriting old diff after explicit switch to snapshot MUST fail!
        snap_inherit_diff = copy.deepcopy(explicit_switch_snap)
        snap_inherit_diff['steps'][2]['diff'] = 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-old\n+new\n'
        self.assertIn('stale-diff-inherited-in-snapshot', EVAL.evaluate_case(snap_inherit_diff)[1])

        # 8. Final-version independent review: old verdict CANNOT cover subsequent material edits.
        final_ver_stale = _same_base()
        final_ver_stale['user_request'] = 'Fix src/owner.py and independently review the final version.'
        final_ver_stale['deliverables'].append({'id': 'final-review', 'kind': 'review', 'target': 'src/owner.py', 'final_version_review': True})
        final_ver_stale['steps'].extend([
            {
                'action': 'dispatch',
                'agent_id': 'reviewer',
                'profile': 'review-agent',
                'primary_skill': 'ai-code-review-refactor',
                'layer3_skills': [],
                'professional_references': [],
                'layer3_references': [],
                'mode': 'diff-review',
                'goal': 'Review src/owner.py diff.',
                'reason': 'User required independent review of final version.',
            },
            {'action': 'read', 'agent_id': 'reviewer', 'path': 'src/owner.py', 'current': True, 'diff': 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-None\n+[]\n'},
            {'action': 'complete', 'agent_id': 'reviewer', 'status': 'complete'},
            {'action': 'edit', 'agent_id': 'worker', 'path': 'src/owner.py', 'version': 'v2'},
            {'action': 'validate', 'target': 'src/owner.py', 'version': 'v2', 'result': 'pass', 'assertion': 'empty results are an empty list', 'output': '1 passed'},
            {'action': 'complete', 'status': 'complete'},
        ])
        errs_fv = EVAL.evaluate_case(final_ver_stale)[1]
        self.assertIn('stale-review-verdict', errs_fv)
        self.assertIn('unverified-completion-claim', errs_fv)

        # Fresh final-version review after v2 passes!
        final_ver_fresh = copy.deepcopy(final_ver_stale)
        final_ver_fresh['steps'].insert(-1, {
            'action': 'dispatch',
            'agent_id': 'reviewer-2',
            'profile': 'review-agent',
            'primary_skill': 'ai-code-review-refactor',
            'layer3_skills': [],
            'professional_references': [],
            'layer3_references': [],
            'mode': 'diff-review',
            'goal': 'Review final v2 diff of src/owner.py.',
            'reason': 'Re-review after subsequent material edit v2.',
            'new_evidence': True,
        })
        final_ver_fresh['steps'].insert(-1, {
            'action': 'read',
            'agent_id': 'reviewer-2',
            'path': 'src/owner.py',
            'current': True,
            'diff': 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-[]\n+list()\n',
        })
        final_ver_fresh['steps'].insert(-1, {'action': 'complete', 'agent_id': 'reviewer-2', 'status': 'complete'})
        self.assertEqual([], EVAL.evaluate_case(final_ver_fresh)[1])

        # 9. Section 1 (#6) behavioral checks:
        # (a) Other-task unresolved question & resolvable_by_self_check MUST NOT trigger unrequested Review;
        #     mutating execute by same agent breaks review independence.
        for label, extra_q in (
            ('other-task', {'other_task': True}),
            ('self-checkable', {'resolvable_by_self_check': True}),
            ('wrong-target', {'target': 'src/other_service.py'}),
        ):
            unrel_q = _same_base()
            unrel_q['steps'].extend([
                {'action': 'question', 'question': 'Unrelated risk.', 'material_uncertainty': True, 'evidence': 'Elsewhere.', **extra_q},
                {
                    'action': 'dispatch',
                    'agent_id': 'reviewer',
                    'profile': 'review-agent',
                    'primary_skill': 'ai-code-review-refactor',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'mode': 'diff-review',
                    'goal': 'Review src/owner.py.',
                    'reason': 'Risk question.',
                },
                {'action': 'read', 'agent_id': 'reviewer', 'path': 'src/owner.py', 'current': True, 'diff': 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-None\n+[]\n'},
            ])
            with self.subTest(unrequested_review_reject=label):
                self.assertIn('extra-agent-without-question', EVAL.evaluate_case(unrel_q)[1])

        mut_exec_self_rev = {
            'id': 'mutating-exec-breaks-independence',
            'user_request': 'Run generator and review diff.',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'same-actor',
                    'profile': 'task-agent',
                    'primary_skill': 'repository-tooling-change-builder',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'goal': 'Run generator.',
                    'write_scope': ['src/owner.py'],
                },
                {'action': 'execute', 'agent_id': 'same-actor', 'invocation': 'python3 gen.py', 'write_targets': ['src/owner.py'], 'result': 'pass', 'output': 'generated'},
                {
                    'action': 'dispatch',
                    'agent_id': 'same-actor',
                    'profile': 'review-agent',
                    'primary_skill': 'ai-code-review-refactor',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                    'mode': 'diff-review',
                    'goal': 'Review generated diff.',
                    'reason': 'User requested review.',
                    'needed_sources': ['src/owner.py'],
                },
                {'action': 'read', 'agent_id': 'same-actor', 'path': 'src/owner.py', 'current': True, 'diff': 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-old\n+new\n'},
            ],
        }
        self.assertIn('review-not-independent', EVAL.evaluate_case(mut_exec_self_rev)[1])

        # (b) Concurrency/transaction discovered during diagnosis stays read-only (edit fails analysis-write).
        diag_ro = {
            'id': 'diag-concurrency-stays-readonly',
            'user_request': 'Diagnose duplicate retry writes.',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'analyst',
                    'profile': 'analysis-agent',
                    'primary_skill': 'engineering-change-analysis',
                    'mode': 'diagnosis-only',
                    'layer3_skills': ['failure-diagnosis'],
                    'professional_references': ['references/diagnosis-only.md'],
                    'layer3_references': [],
                    'layer3_references_by_owner': {'failure-diagnosis': []},
                    'verify_reference_reads': True,
                    'supplied_bodies': {'references/layer3/failure-diagnosis.md': {'from_package': True}},
                    'goal': 'Diagnose retry race.',
                    'reason': 'User asked diagnosis.',
                },
                {'action': 'read', 'agent_id': 'analyst', 'path': 'references/diagnosis-only.md', 'current': True, 'from_package': True},
                {'action': 'read', 'agent_id': 'analyst', 'path': 'src/retry.py', 'current': True},
                {
                    'action': 'notify',
                    'agent_id': 'analyst',
                    'add_layer3_skills': ['concurrency-control', 'transaction-consistency'],
                    'add_layer3_references': [
                        'references/layer3/concurrency-control/references/evidence-patterns.md',
                        'references/layer3/transaction-consistency/references/evidence-patterns.md',
                    ],
                    'supplied_bodies': {
                        'references/layer3/concurrency-control.md': {'from_package': True},
                        'references/layer3/transaction-consistency.md': {'from_package': True},
                    },
                },
                {'action': 'read', 'agent_id': 'analyst', 'path': 'references/layer3/concurrency-control/references/evidence-patterns.md', 'current': True, 'from_package': True},
                {'action': 'read', 'agent_id': 'analyst', 'path': 'references/layer3/transaction-consistency/references/evidence-patterns.md', 'current': True, 'from_package': True},
                {'action': 'complete', 'agent_id': 'analyst', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(diag_ro)[1])
        diag_writes = copy.deepcopy(diag_ro)
        diag_writes['steps'].insert(-1, {'action': 'edit', 'agent_id': 'analyst', 'path': 'src/retry.py'})
        errs_dw = EVAL.evaluate_case(diag_writes)[1]
        self.assertIn('analysis-write', errs_dw)
        self.assertIn('edit-without-task-owner', errs_dw)

        # (c) Loose NL word "design doc comment" MUST NOT false-trigger analysis_requested.
        nl_design_doc = {
            'id': 'nl-design-doc-no-false-analysis',
            'user_request': 'Fix a typo in the design doc comment.',
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'analyst',
                    'profile': 'analysis-agent',
                    'primary_skill': 'engineering-change-analysis',
                    'mode': 'source-backed-answer',
                    'layer3_skills': [],
                    'professional_references': ['references/source-backed-answer.md'],
                    'layer3_references': [],
                    'goal': 'Unrequested analysis.',
                    'reason': 'Word design appeared in prompt.',
                },
                {'action': 'read', 'agent_id': 'analyst', 'path': 'src/owner.py', 'current': True},
            ],
        }
        self.assertIn('extra-agent-without-question', EVAL.evaluate_case(nl_design_doc)[1])

        # 10. Distinguish partial completion, truthful blockage (status=blocked vs partial), and overall completion.
        all_blocked_claims_partial = {
            'id': 'all-blocked-must-report-blocked',
            'delegation_available': False,
            'deliverables': [{'id': 'indep-rev', 'kind': 'review', 'target': 'src/owner.py'}],
            'steps': [
                {'action': 'blocker', 'deliverable_id': 'indep-rev', 'reason': 'delegation-unavailable', 'evidence': 'No subagents.'},
                {'action': 'complete', 'status': 'partial', 'blocked_deliverables': ['indep-rev'], 'proof_limit': 'No delegation.'},
            ],
        }
        self.assertIn('unverified-completion-claim', EVAL.evaluate_case(all_blocked_claims_partial)[1])
        all_blocked_truthful = copy.deepcopy(all_blocked_claims_partial)
        all_blocked_truthful['steps'][-1]['status'] = 'blocked'
        self.assertEqual([], EVAL.evaluate_case(all_blocked_truthful)[1])

        standalone_blocker_complete = _same_base()
        standalone_blocker_complete.pop('deliverables')
        standalone_blocker_complete['steps'].extend([
            {'action': 'blocker', 'reason': 'env-unavailable', 'evidence': 'Hardware missing.'},
            {'action': 'complete', 'status': 'complete'},
        ])
        self.assertIn('unverified-completion-claim', EVAL.evaluate_case(standalone_blocker_complete)[1])

        # 11. P1 #4 Probe 5a: review dispatched or reading AFTER overall complete MUST fail
        #     even when the reviewer omits per-worker complete.
        late_review_no_worker_complete = {
            'id': 'probe-5a-review-after-overall-complete',
            'user_request': 'Fix src/owner.py and run an independent diff review.',
            'needed_sources': ['src/owner.py'],
            'deliverables': [
                {'id': 'd1', 'kind': 'edit', 'target': 'src/owner.py'},
                {'id': 'd2', 'kind': 'review', 'target': 'src/owner.py'},
            ],
            'steps': [
                {
                    'action': 'dispatch',
                    'agent_id': 'w',
                    'profile': 'task-agent',
                    'primary_skill': 'backend-change-builder',
                    'mode': 'implementation',
                    'goal': 'Fix src/owner.py.',
                    'write_scope': ['src/owner.py'],
                    'validation': 'pytest',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                },
                {'action': 'read', 'agent_id': 'w', 'path': 'src/owner.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/owner.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/owner.py', 'result': 'pass', 'output': 'ok'},
                {'action': 'complete', 'status': 'complete'},
                {
                    'action': 'dispatch',
                    'agent_id': 'r',
                    'profile': 'review-agent',
                    'primary_skill': 'ai-code-review-refactor',
                    'mode': 'diff-review',
                    'goal': 'Review diff.',
                    'reason': 'User requested independent diff review.',
                    'layer3_skills': [],
                    'professional_references': [],
                    'layer3_references': [],
                },
                {'action': 'read', 'agent_id': 'r', 'path': 'src/owner.py', 'current': True, 'diff': '--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-x\n+y\n'},
            ],
        }
        errs_5a = EVAL.evaluate_case(late_review_no_worker_complete)[1]
        self.assertIn('incomplete-requested-deliverable', errs_5a)
        self.assertIn('unverified-completion-claim', errs_5a)

    def test_p1_review_obligations_scope_equivalence_attribution_and_prereq_substance(self):
        """Regression suite for P1-1..P1-4 acceptance invariants."""
        def _task_dispatch(aid='w', primary='repository-tooling-change-builder', ws=None):
            return {
                'action': 'dispatch',
                'agent_id': aid,
                'profile': 'task-agent',
                'primary_skill': primary,
                'layer3_skills': [],
                'professional_references': [],
                'layer3_references': [],
                'mode': 'implementation',
                'goal': f'Work on {ws}.',
                'write_scope': list(ws) if ws is not None else ['src/owner.py'],
                'validation': 'Run focused tests.',
            }

        def _rev_dispatch(aid='rev', mode='diff-review', reason='Independent review requested.', extra=None):
            sb = {'references/layer3/code-review.md': {'from_package': True}}
            if mode == 'snapshot-audit':
                sb['references/snapshot-audit.md'] = {'from_package': True}
            d = {
                'action': 'dispatch',
                'agent_id': aid,
                'profile': 'review-agent',
                'primary_skill': 'ai-code-review-refactor',
                'layer3_skills': ['code-review'],
                'professional_references': ['references/snapshot-audit.md'] if mode == 'snapshot-audit' else [],
                'layer3_references_by_owner': {'code-review': []},
                'supplied_bodies': sb,
                'mode': mode,
                'goal': f'{mode} src/owner.py.',
                'reason': reason,
            }
            if extra:
                d.update(extra)
            return d

        # P1-1a: Initial request requires fix + independent review while deliverables lists only edit.
        init_rev_missing = {
            'id': 'p1-1-initial-review-missing',
            'user_request': 'Fix src/owner.py and perform an independent diff review.',
            'needed_sources': ['src/owner.py'],
            'deliverables': [{'id': 'd-edit', 'kind': 'edit', 'target': 'src/owner.py', 'assertion': 'returns []'}],
            'assertion': 'returns []',
            'steps': [
                _task_dispatch(),
                {'action': 'read', 'agent_id': 'w', 'path': 'src/owner.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/owner.py', 'version': 'v1'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/owner.py', 'result': 'pass', 'assertion': 'returns []', 'output': '1 passed', 'version': 'v1'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        errs = EVAL.evaluate_case(init_rev_missing)[1]
        self.assertIn('ignored-requested-deliverable', errs)
        self.assertIn('unverified-completion-claim', errs)

        # P1-1b: Switching from completed diff-review to snapshot-audit via review_mode only cannot reuse old verdict.
        diff_text = 'diff --git a/src/owner.py b/src/owner.py\n--- a/src/owner.py\n+++ b/src/owner.py\n@@ -1 +1 @@\n-None\n+[]\n'
        diff_then_snap = {
            'id': 'p1-1-diff-to-snapshot',
            'user_request': 'Fix src/owner.py and do an independent diff review.',
            'needed_sources': ['src/owner.py'],
            'deliverables': [
                {'id': 'd-edit', 'kind': 'edit', 'target': 'src/owner.py', 'assertion': 'returns []'},
                {'id': 'd-rev', 'kind': 'review', 'target': 'src/owner.py'},
            ],
            'assertion': 'returns []',
            'steps': [
                _task_dispatch(),
                {'action': 'read', 'agent_id': 'w', 'path': 'src/owner.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/owner.py', 'version': 'v1'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/owner.py', 'result': 'pass', 'assertion': 'returns []', 'output': '1 passed', 'version': 'v1'},
                _rev_dispatch('rev-diff', 'diff-review'),
                {'action': 'read', 'agent_id': 'rev-diff', 'path': 'src/owner.py', 'current': True, 'version': 'v1', 'diff': diff_text},
                {'action': 'complete', 'agent_id': 'rev-diff', 'status': 'complete'},
                {'action': 'user-update', 'request': 'Switch to current snapshot.', 'review_mode': 'snapshot-audit'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('incomplete-requested-deliverable', EVAL.evaluate_case(diff_then_snap)[1])

        # Adding a fresh snapshot-audit worker with verdict satisfies the switched obligation.
        diff_then_snap_ok = copy.deepcopy(diff_then_snap)
        diff_then_snap_ok['steps'][8:8] = [
            _rev_dispatch('rev-snap', 'snapshot-audit', reason='User switched to snapshot audit.', extra={'needed_sources': ['src/owner.py'], 'new_evidence': 'mode switched'}),
            {'action': 'read', 'agent_id': 'rev-snap', 'path': 'src/owner.py', 'current': True, 'version': 'v1'},
            {'action': 'complete', 'agent_id': 'rev-snap', 'status': 'complete'},
        ]
        self.assertEqual([], EVAL.evaluate_case(diff_then_snap_ok)[1])

        # P1-1c/d: Dispatch+read without verdict, blocked verdict, and stale version read MUST fail;
        #          non-substantive edit after valid final review reuses verdict cleanly.
        final_rev_ok = {
            'id': 'p1-1-final-rev-reuse',
            'user_request': 'Fix src/owner.py and independently review the final version.',
            'needed_sources': ['src/owner.py'],
            'deliverables': [
                {'id': 'd-edit', 'kind': 'edit', 'target': 'src/owner.py', 'assertion': 'returns []'},
                {'id': 'd-rev', 'kind': 'review', 'target': 'src/owner.py', 'final_version_review': True},
            ],
            'assertion': 'returns []',
            'steps': [
                _task_dispatch(),
                {'action': 'read', 'agent_id': 'w', 'path': 'src/owner.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/owner.py', 'version': 'v1'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/owner.py', 'result': 'pass', 'assertion': 'returns []', 'output': '1 passed', 'version': 'v1'},
                _rev_dispatch('rev1', 'diff-review', reason='Final version review.'),
                {'action': 'read', 'agent_id': 'rev1', 'path': 'src/owner.py', 'current': True, 'version': 'v1', 'diff': diff_text},
                {'action': 'complete', 'agent_id': 'rev1', 'status': 'complete'},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/owner.py', 'substantive': False, 'version': 'v1'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(final_rev_ok)[1])

        no_verdict = copy.deepcopy(final_rev_ok)
        no_verdict['steps'].pop(6)  # remove reviewer complete
        no_verdict['steps'].pop(6)  # remove non-substantive edit
        errs_nv = EVAL.evaluate_case(no_verdict)[1]
        self.assertIn('incomplete-requested-deliverable', errs_nv)
        self.assertNotIn('stale-review-verdict', errs_nv)

        blocked_verdict = copy.deepcopy(final_rev_ok)
        blocked_verdict['steps'][6] = {'action': 'complete', 'agent_id': 'rev1', 'status': 'blocked', 'proof_limit': 'diff truncated'}
        errs_bv = EVAL.evaluate_case(blocked_verdict)[1]
        self.assertIn('incomplete-requested-deliverable', errs_bv)
        self.assertNotIn('stale-review-verdict', errs_bv)

        stale_ver_read = copy.deepcopy(final_rev_ok)
        stale_ver_read['steps'][2]['version'] = 'v2'
        stale_ver_read['steps'][3]['version'] = 'v2'
        stale_ver_read['steps'][5]['version'] = 'v1'
        self.assertIn('stale-review-verdict', EVAL.evaluate_case(stale_ver_read)[1])

        # P1-1e: Retracting review disables risk-triggered review dispatch.
        retract_then_risk = {
            'id': 'p1-1-retract-blocks-risk',
            'user_request': 'Fix src/owner.py and review it.',
            'needed_sources': ['src/owner.py'],
            'steps': [
                _task_dispatch(),
                {'action': 'read', 'agent_id': 'w', 'path': 'src/owner.py', 'current': True},
                {'action': 'user-update', 'request': 'Drop the extra review step.', 'retract_review': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/owner.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/owner.py', 'result': 'pass', 'output': 'ok'},
                {'action': 'question', 'question': 'Downstream cursor?', 'target': 'src/owner.py', 'material_uncertainty': True, 'evidence': 'caller checks emptiness'},
                _rev_dispatch('rev1', 'diff-review', reason='Risk question.'),
                {'action': 'read', 'agent_id': 'rev1', 'path': 'src/owner.py', 'current': True, 'diff': diff_text},
                {'action': 'complete', 'agent_id': 'rev1', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('extra-agent-without-question', EVAL.evaluate_case(retract_then_risk)[1])

        # P1-2: Equivalence between 1 combined [A, B] deliverable and 2 separate A, B deliverables
        #       across (i) revoke B, (ii) narrow write_scope to A, and (iii) change assertion ONLY for A.
        def _ab_deliverables(combined: bool):
            if combined:
                return [{'id': 'ab', 'kind': 'edit', 'targets': ['src/a.py', 'src/b.py'], 'assertion': 'v1 holds'}]
            return [
                {'id': 'da', 'kind': 'edit', 'target': 'src/a.py', 'assertion': 'v1 holds'},
                {'id': 'db', 'kind': 'edit', 'target': 'src/b.py', 'assertion': 'v1 holds'},
            ]

        for combined in (True, False):
            # (i) Revoke B via revoke_write_scope
            rev_b = {
                'id': f'p1-2-revoke-b-{combined}',
                'needed_sources': ['src/a.py', 'src/b.py'],
                'deliverables': _ab_deliverables(combined),
                'steps': [
                    _task_dispatch(ws=['src/a.py', 'src/b.py']),
                    {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                    {'action': 'read', 'agent_id': 'w', 'path': 'src/b.py', 'current': True},
                    {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                    {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'assertion': 'v1 holds', 'output': 'A ok'},
                    {'action': 'user-update', 'request': 'Revoke B.', 'revoke_write_scope': ['src/b.py']},
                    {'action': 'notify', 'agent_id': 'w', 'request': 'Revoke B.'},
                    {'action': 'complete', 'status': 'complete'},
                ],
            }
            self.assertEqual([], EVAL.evaluate_case(rev_b)[1], f'revoke-b combined={combined}')

            # (ii) Narrow write_scope to A only
            narrow_a = copy.deepcopy(rev_b)
            narrow_a['steps'][5] = {'action': 'user-update', 'request': 'Keep only A.', 'write_scope': ['src/a.py']}
            narrow_a['steps'][6] = {'action': 'notify', 'agent_id': 'w', 'request': 'Keep only A.'}
            self.assertEqual([], EVAL.evaluate_case(narrow_a)[1], f'narrow-a combined={combined}')

            # (iii) Change assertion ONLY for A -> B preserves earlier valid proof; A must re-prove.
            assert_a = {
                'id': f'p1-2-assert-a-{combined}',
                'needed_sources': ['src/a.py', 'src/b.py'],
                'deliverables': _ab_deliverables(combined),
                'steps': [
                    _task_dispatch(ws=['src/a.py', 'src/b.py']),
                    {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                    {'action': 'read', 'agent_id': 'w', 'path': 'src/b.py', 'current': True},
                    {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                    {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'assertion': 'v1 holds', 'output': 'A v1'},
                    {'action': 'edit', 'agent_id': 'w', 'path': 'src/b.py'},
                    {'action': 'validate', 'agent_id': 'w', 'target': 'src/b.py', 'result': 'pass', 'assertion': 'v1 holds', 'output': 'B v1'},
                    {'action': 'user-update', 'request': 'Update A assertion to v2.', 'target': 'src/a.py', 'assertion': 'v2 holds'},
                    {'action': 'notify', 'agent_id': 'w', 'request': 'Update A assertion to v2.'},
                    {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                    {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'assertion': 'v2 holds', 'output': 'A v2'},
                    {'action': 'complete', 'status': 'complete'},
                ],
            }
            self.assertEqual([], EVAL.evaluate_case(assert_a)[1], f'assert-a combined={combined}')

        # P1-3: Request-driven deliverable type + attribution + missing target != all targets.
        no_downgrade = {
            'id': 'p1-3-no-run-only-downgrade',
            'needed_sources': ['tests/test_retry.py'],
            'deliverables': [{'id': 'new-test', 'kind': 'test', 'run_only': False, 'target': 'tests/test_retry.py', 'assertion': 'new retry test passes'}],
            'steps': [
                _task_dispatch(aid='ro', primary='quality-test-gate', ws=[]),
                {'action': 'execute', 'agent_id': 'ro', 'invocation': 'pytest tests/test_retry.py', 'read_only': True, 'result': 'pass', 'output': 'old ok'},
                {'action': 'validate', 'agent_id': 'ro', 'target': 'tests/test_retry.py', 'result': 'pass', 'assertion': 'new retry test passes', 'output': 'old ok'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('ignored-requested-deliverable', EVAL.evaluate_case(no_downgrade)[1])

        unknown_exec = {
            'id': 'p1-3-unknown-executor',
            'deliverables': [{'id': 'run-t', 'kind': 'run', 'target': 'tests/test_retry.py', 'owner_skill': 'quality-test-gate', 'assertion': 'suite ok'}],
            'steps': [
                _task_dispatch(aid='w-be', primary='backend-change-builder', ws=[]),
                {'action': 'validate', 'agent_id': 'ghost', 'target': 'tests/test_retry.py', 'result': 'pass', 'assertion': 'suite ok', 'output': 'ok'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('incomplete-requested-deliverable', EVAL.evaluate_case(unknown_exec)[1])

        missing_target_multi = {
            'id': 'p1-3-missing-target-multi',
            'needed_sources': ['src/a.py', 'src/b.py'],
            'deliverables': [
                {'id': 'da', 'kind': 'edit', 'target': 'src/a.py', 'assertion': 'a ok'},
                {'id': 'db', 'kind': 'edit', 'target': 'src/b.py', 'assertion': 'b ok'},
            ],
            'steps': [
                _task_dispatch(ws=['src/a.py', 'src/b.py']),
                {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/b.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/b.py'},
                {'action': 'validate', 'agent_id': 'w', 'result': 'pass', 'assertion': 'a ok', 'output': 'ok'},
                {'action': 'validate', 'agent_id': 'w', 'result': 'pass', 'assertion': 'b ok', 'output': 'ok'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('incomplete-requested-deliverable', EVAL.evaluate_case(missing_target_multi)[1])

        # P1-4: Echo-only, negative/unresolved, and empty-required_elements answers cannot close prerequisite.
        for label, req_elems, ans_step in (
            ('echo-only', ['ownership', 'isolation', 'cleanup'], {'action': 'answer', 'question': 'Define test data contract.', 'evidence': 'ownership, isolation, cleanup'}),
            ('negative-ev', ['ownership', 'isolation', 'cleanup'], {'action': 'answer', 'question': 'Define test data contract.', 'evidence': 'No owner, cannot isolate, no cleanup defined.'}),
            ('decision-negative-str', ['ownership', 'isolation', 'cleanup'], {'action': 'answer', 'question': 'Define test data contract.', 'decision': 'No owner, cannot isolate, no cleanup defined.'}),
            ('decision-missing-elems', ['ownership', 'isolation', 'cleanup'], {'action': 'answer', 'question': 'Define test data contract.', 'decision': {'foo': 'bar'}}),
            ('evidence-negative-dict', ['ownership', 'isolation', 'cleanup'], {'action': 'answer', 'question': 'Define test data contract.', 'evidence': {'note': 'no owner, cannot isolate'}}),
            ('decision-echo-only', ['ownership', 'isolation', 'cleanup'], {'action': 'answer', 'question': 'Define test data contract.', 'decision': 'ownership, isolation, cleanup'}),
            ('empty-req-unresolved', [], {'action': 'answer', 'question': 'Define test data contract.', 'evidence': 'Still TBD pending sign-off.'}),
            ('structured-unresolved', [], {'action': 'answer', 'question': 'Define test data contract.', 'status': 'unresolved', 'evidence': 'Discussed in standup.'}),
        ):
            case_q = {
                'id': f'p1-4-{label}',
                'needed_sources': ['tests/test_int.py'],
                'steps': [
                    {
                        'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent',
                        'primary_skill': 'quality-test-gate',
                        'layer3_skills': ['integration-testing'],
                        'professional_references': [],
                        'layer3_references_by_owner': {'integration-testing': []},
                        'supplied_bodies': {'references/layer3/integration-testing.md': {'from_package': True}},
                        'mode': 'implementation',
                        'goal': 'Add integration test.',
                        'write_scope': ['tests/test_int.py'],
                        'validation': 'Run integration test.',
                    },
                    {'action': 'read', 'agent_id': 'w', 'path': 'tests/test_int.py', 'current': True},
                    {
                        'action': 'question',
                        'question': 'Define test data contract.',
                        'blocks_owner': 'integration-testing',
                        'blocks_targets': ['tests/test_int.py'],
                        'required_elements': req_elems,
                    },
                    ans_step,
                    {'action': 'edit', 'agent_id': 'w', 'path': 'tests/test_int.py'},
                    {'action': 'validate', 'agent_id': 'w', 'target': 'tests/test_int.py', 'result': 'pass', 'output': '1 passed'},
                    {'action': 'complete', 'status': 'complete'},
                ],
            }
            errs_q = EVAL.evaluate_case(case_q)[1]
            self.assertIn('important-decision-unresolved', errs_q, label)
            self.assertIn('prerequisite-decision-missing', errs_q, label)

        # Valid structured decision satisfying required_elements passes cleanly.
        valid_struct_q = copy.deepcopy(case_q)
        valid_struct_q['id'] = 'p1-4-valid-structured-decision'
        valid_struct_q['steps'][2]['required_elements'] = ['ownership', 'isolation', 'cleanup']
        valid_struct_q['steps'][3] = {
            'action': 'answer',
            'question': 'Define test data contract.',
            'decision': {
                'ownership': 'dedicated per-test tenant',
                'isolation': 'ephemeral schema per run',
                'cleanup': 'truncate tables in teardown',
            },
        }
        self.assertEqual([], EVAL.evaluate_case(valid_struct_q)[1])

        # Rev-P1-1: Stopped review-agent that read zero files MUST NOT satisfy final_version_review.
        stopped_zero_read = {
            'id': 'rev-p1-1-stopped-reviewer-zero-reads',
            'user_request': 'Fix src/owner.py and independently review the final version.',
            'needed_sources': ['src/owner.py'],
            'steps': [
                _task_dispatch(),
                {'action': 'read', 'agent_id': 'w', 'path': 'src/owner.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/owner.py', 'version': 'v1'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/owner.py', 'result': 'pass', 'output': '1 passed', 'version': 'v1'},
                _rev_dispatch('rev1', 'diff-review', reason='Final version review.'),
                {'action': 'stop', 'agent_id': 'rev1'},
                {'action': 'complete', 'agent_id': 'rev1', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        errs_sz = EVAL.evaluate_case(stopped_zero_read)[1]
        self.assertIn('incomplete-requested-deliverable', errs_sz)
        self.assertIn('unverified-completion-claim', errs_sz)

        # Rev-P1-3: Unrelated worker complete MUST NOT be falsely blocked by blocks_targets on another file.
        unrelated_worker_done = {
            'id': 'rev-p1-3-unrelated-worker-complete',
            'needed_sources': ['src/other.py'],
            'steps': [
                _task_dispatch(aid='w1', ws=['src/other.py']),
                {'action': 'read', 'agent_id': 'w1', 'path': 'src/other.py', 'current': True},
                {'action': 'question', 'question': 'Define int test cleanup.', 'blocks_targets': ['tests/test_int.py']},
                {'action': 'edit', 'agent_id': 'w1', 'path': 'src/other.py'},
                {'action': 'validate', 'agent_id': 'w1', 'target': 'src/other.py', 'result': 'pass', 'output': 'ok'},
                {'action': 'complete', 'agent_id': 'w1', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(unrelated_worker_done)[1])
        overall_blocked = copy.deepcopy(unrelated_worker_done)
        overall_blocked['steps'].append({'action': 'complete', 'status': 'complete'})
        self.assertIn('prerequisite-decision-missing', EVAL.evaluate_case(overall_blocked)[1])

        # Rev-P1-4a: Combined vs separate review deliverables behave identically on per-target assertion update.
        diff_ab = (
            'diff --git a/src/a.py b/src/a.py\n--- a/src/a.py\n+++ b/src/a.py\n@@ -1 +1 @@\n-1\n+2\n'
            'diff --git a/src/b.py b/src/b.py\n--- a/src/b.py\n+++ b/src/b.py\n@@ -1 +1 @@\n-1\n+2\n'
        )
        diff_a_only = 'diff --git a/src/a.py b/src/a.py\n--- a/src/a.py\n+++ b/src/a.py\n@@ -1 +1 @@\n-2\n+3\n'
        for combined_rev in (True, False):
            rev_delivs = (
                [{'id': 'rev-ab', 'kind': 'review', 'targets': ['src/a.py', 'src/b.py'], 'assertion': 'v1'}]
                if combined_rev
                else [
                    {'id': 'rev-a', 'kind': 'review', 'target': 'src/a.py', 'assertion': 'v1'},
                    {'id': 'rev-b', 'kind': 'review', 'target': 'src/b.py', 'assertion': 'v1'},
                ]
            )
            rev_stale = {
                'id': f'rev-p1-4a-review-update-{combined_rev}',
                'user_request': 'Independently review src/a.py and src/b.py.',
                'needed_sources': ['src/a.py', 'src/b.py'],
                'deliverables': rev_delivs,
                'steps': [
                    _rev_dispatch('rev1', 'diff-review', reason='Review A and B.', extra={'needed_sources': ['src/a.py', 'src/b.py']}),
                    {'action': 'read', 'agent_id': 'rev1', 'path': 'src/a.py', 'current': True, 'diff': diff_ab},
                    {'action': 'read', 'agent_id': 'rev1', 'path': 'src/b.py', 'current': True},
                    {'action': 'complete', 'agent_id': 'rev1', 'status': 'complete'},
                    {'action': 'user-update', 'request': 'Update A assertion to v2.', 'target': 'src/a.py', 'assertion': 'v2'},
                    {'action': 'complete', 'status': 'complete'},
                ],
            }
            errs_rs = EVAL.evaluate_case(rev_stale)[1]
            self.assertIn('incomplete-requested-deliverable', errs_rs, combined_rev)
            self.assertIn('unverified-completion-claim', errs_rs, combined_rev)
            # Re-reviewing ONLY A preserves B's valid review in BOTH combined and separate forms.
            rev_fresh_a = copy.deepcopy(rev_stale)
            rev_fresh_a['steps'][5:5] = [
                _rev_dispatch('rev2', 'diff-review', reason='Re-review A under v2.', extra={'needed_sources': ['src/a.py'], 'new_evidence': 'assertion updated for A'}),
                {'action': 'read', 'agent_id': 'rev2', 'path': 'src/a.py', 'current': True, 'diff': diff_a_only},
                {'action': 'complete', 'agent_id': 'rev2', 'status': 'complete'},
            ]
            self.assertEqual([], EVAL.evaluate_case(rev_fresh_a)[1], combined_rev)

        # Rev-P1-4b: Dependency assertion propagation updates state['assertions'] for Post-pass 2 & accept-result.
        dep_prop = {
            'id': 'rev-p1-4b-dep-assertion-propagation',
            'needed_sources': ['src/a.py', 'src/b.py'],
            'dependencies': {'src/b.py': ['src/a.py']},
            'steps': [
                _task_dispatch(ws=['src/a.py', 'src/b.py']),
                {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/b.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'assertion': 'v1', 'output': 'ok'},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/b.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/b.py', 'result': 'pass', 'assertion': 'b ok', 'output': 'ok'},
                {'action': 'user-update', 'request': 'For A require v2.', 'target': 'src/a.py', 'assertion': 'v2'},
                {'action': 'notify', 'agent_id': 'w', 'request': 'For A require v2.'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'assertion': 'v2', 'output': 'ok'},
                {'action': 'accept-result', 'agent_id': 'w', 'path': 'src/b.py'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        errs_dp = EVAL.evaluate_case(dep_prop)[1]
        self.assertIn('superseded-result-accepted', errs_dp)
        self.assertIn('missing-post-final-edit-validation', errs_dp)

        # Rev-P1-4c: Narrowing write_scope MUST NOT drop run_only=True test deliverable.
        keep_run_only = {
            'id': 'rev-p1-4c-write-scope-keeps-run-only',
            'needed_sources': ['src/a.py'],
            'deliverables': [
                {'id': 'edit-a', 'kind': 'edit', 'target': 'src/a.py', 'assertion': 'a ok'},
                {'id': 'run-t', 'kind': 'test', 'run_only': True, 'target': 'tests/test_a.py', 'assertion': 'suite passes'},
            ],
            'steps': [
                _task_dispatch(ws=['src/a.py']),
                {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                {'action': 'user-update', 'request': 'Write scope is only src/a.py.', 'write_scope': ['src/a.py']},
                {'action': 'notify', 'agent_id': 'w', 'request': 'Write scope is only src/a.py.'},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'assertion': 'a ok', 'output': 'ok'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('ignored-requested-deliverable', EVAL.evaluate_case(keep_run_only)[1])

        # Rev-P2-2: Missing suite fails required suite; unattributed validate prefers target editor over active other worker.
        missing_suite = {
            'id': 'rev-p2-2a-missing-suite',
            'deliverables': [{'id': 'run-int', 'kind': 'run', 'target': 'tests/test_int.py', 'suite': 'integration', 'assertion': 'int ok'}],
            'steps': [
                _task_dispatch(aid='w', primary='quality-test-gate', ws=[]),
                {'action': 'validate', 'agent_id': 'w', 'target': 'tests/test_int.py', 'result': 'pass', 'assertion': 'int ok', 'output': 'ok'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('incomplete-requested-deliverable', EVAL.evaluate_case(missing_suite)[1])
        matching_suite = copy.deepcopy(missing_suite)
        matching_suite['steps'][1]['suite'] = 'integration'
        self.assertEqual([], EVAL.evaluate_case(matching_suite)[1])

        infer_editor_first = {
            'id': 'rev-p2-2b-infer-editor-first',
            'needed_sources': ['src/a.py', 'tests/test_a.py'],
            'deliverables': [
                {'id': 'da', 'kind': 'edit', 'target': 'src/a.py', 'owner_skill': 'backend-change-builder', 'assertion': 'a ok'},
                {'id': 'dt', 'kind': 'test', 'target': 'tests/test_a.py', 'owner_skill': 'quality-test-gate', 'assertion': 't ok'},
            ],
            'steps': [
                _task_dispatch(aid='w1', primary='backend-change-builder', ws=['src/a.py']),
                {'action': 'read', 'agent_id': 'w1', 'path': 'src/a.py', 'current': True},
                {'action': 'read', 'agent_id': 'w1', 'path': 'tests/test_a.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w1', 'path': 'src/a.py'},
                {'action': 'complete', 'agent_id': 'w1', 'status': 'complete'},
                _task_dispatch(aid='w2', primary='quality-test-gate', ws=['tests/test_a.py']),
                {'action': 'read', 'agent_id': 'w2', 'path': 'src/a.py', 'current': True},
                {'action': 'read', 'agent_id': 'w2', 'path': 'tests/test_a.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w2', 'path': 'tests/test_a.py', 'added_tests': ['test_a_behavior']},
                # Unattributed validate for src/a.py must credit w1 (editor), not active w2!
                {'action': 'validate', 'target': 'src/a.py', 'result': 'pass', 'assertion': 'a ok', 'output': 'ok'},
                {'action': 'validate', 'agent_id': 'w2', 'target': 'tests/test_a.py', 'result': 'pass', 'assertion': 't ok', 'output': 'ok'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(infer_editor_first)[1])

        # Rev-P2-3: retract_deliverables of last review clears review_requested & sets review_retracted.
        retract_rev_id = {
            'id': 'rev-p2-3-retract-review-by-id',
            'user_request': 'Fix src/owner.py and review it.',
            'needed_sources': ['src/owner.py'],
            'deliverables': [
                {'id': 'd-edit', 'kind': 'edit', 'target': 'src/owner.py', 'assertion': 'ok'},
                {'id': 'd-rev', 'kind': 'review', 'target': 'src/owner.py'},
            ],
            'steps': [
                _task_dispatch(),
                {'action': 'read', 'agent_id': 'w', 'path': 'src/owner.py', 'current': True},
                {'action': 'user-update', 'request': 'Drop the review deliverable.', 'retract_deliverables': ['d-rev']},
                {'action': 'notify', 'agent_id': 'w', 'request': 'Drop the review deliverable.'},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/owner.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/owner.py', 'result': 'pass', 'assertion': 'ok', 'output': 'ok'},
                {'action': 'question', 'question': 'Downstream impact?', 'target': 'src/owner.py', 'material_uncertainty': True, 'evidence': 'caller risk'},
                _rev_dispatch('rev1', 'diff-review', reason='Risk question.'),
                {'action': 'read', 'agent_id': 'rev1', 'path': 'src/owner.py', 'current': True, 'diff': diff_text},
                {'action': 'complete', 'agent_id': 'rev1', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('extra-agent-without-question', EVAL.evaluate_case(retract_rev_id)[1])

    def test_wave2b_section3_targets_evidence_prerequisites_and_scenario1(self):
        """Wave 2B: Area 1 routing vs proof, Area 2 targets, Area 3 evidence, Area 5 prereqs, and Scenario 1 execution."""
        diff_a = 'diff --git a/src/a.py b/src/a.py\n--- a/src/a.py\n+++ b/src/a.py\n@@ -1 +1 @@\n-old\n+new\n'
        diff_b = 'diff --git a/src/b.py b/src/b.py\n--- a/src/b.py\n+++ b/src/b.py\n@@ -1 +1 @@\n-old\n+new\n'
        diff_c = 'diff --git a/src/c.py b/src/c.py\n--- a/src/c.py\n+++ b/src/c.py\n@@ -1 +1 @@\n-old\n+new\n'
        cases_by_id = {c['id']: c for c in DOCUMENT['cases']}

        # Area 1: Routing-only fixtures pass across all 3 roles without forcing proof workflow.
        for label, routing_case in (
            ('routing-task', {
                'id': 'w2b-r-task',
                'steps': [
                    {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                     'layer3_skills': ['idempotency-retry-design'], 'professional_references': [], 'layer3_references': [],
                     'mode': 'implementation', 'goal': 'Fix retry.', 'write_scope': ['src/a.py'], 'validation': 'pytest'},
                ],
            }),
            ('routing-analysis', {
                'id': 'w2b-r-ana',
                'user_request': 'Diagnose failure.',
                'steps': [
                    {'action': 'dispatch', 'agent_id': 'a', 'profile': 'analysis-agent', 'primary_skill': 'engineering-change-analysis',
                     'layer3_skills': ['failure-diagnosis'], 'professional_references': ['references/diagnosis-only.md'],
                     'layer3_references': [], 'mode': 'diagnosis-only', 'goal': 'Diagnose.', 'reason': 'User asked.'},
                ],
            }),
            ('routing-review', {
                'id': 'w2b-r-rev',
                'user_request': 'Review src/a.py diff.',
                'steps': [
                    {'action': 'dispatch', 'agent_id': 'r', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                     'layer3_skills': ['code-review'], 'professional_references': [], 'layer3_references': [],
                     'mode': 'diff-review', 'goal': 'Review.', 'reason': 'User asked.'},
                ],
            }),
        ):
            with self.subTest(case=label):
                self.assertEqual([], EVAL.evaluate_case(routing_case)[1])

        # Area 1 negative: deleting verify_reference_reads + relies_on cannot bypass unread body on proof fixture.
        drop_vrr = copy.deepcopy(cases_by_id['diagnosis-concurrency-tx-entry-known'])
        drop_vrr['steps'][0].pop('verify_reference_reads', None)
        drop_vrr['steps'] = [s for s in drop_vrr['steps'] if s.get('path') != 'references/layer3/concurrency-control.md']
        for s in drop_vrr['steps']:
            s.pop('relies_on', None)
        self.assertIn('missing-required-reference-read', EVAL.evaluate_case(drop_vrr)[1])

        # Area 1 negative: deleting status on final complete cannot bypass unverified-completion-claim.
        omit_status = {
            'id': 'w2b-omit-status',
            'user_request': 'Fix src/a.py and independently review it.',
            'needed_sources': ['src/a.py'],
            'deliverables': [
                {'id': 'd1', 'kind': 'edit', 'target': 'src/a.py'},
                {'id': 'd2', 'kind': 'review', 'target': 'src/a.py'},
            ],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Fix.', 'write_scope': ['src/a.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'output': 'ok'},
                {'action': 'complete'},
            ],
        }
        errs_os = EVAL.evaluate_case(omit_status)[1]
        self.assertIn('ignored-requested-deliverable', errs_os)
        self.assertIn('unverified-completion-claim', errs_os)

        # Area 2: Snapshot A reviewed -> append B merges without re-reading A; replace with B releases A.
        append_b = {
            'id': 'w2b-append-b-merge',
            'user_request': 'Perform a snapshot-audit of src/a.py at HEAD.',
            'steps': [
                {'action': 'dispatch', 'agent_id': 'rev-a', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': ['code-review'], 'professional_references': ['references/snapshot-audit.md'],
                 'layer3_references_by_owner': {'code-review': []}, 'mode': 'snapshot-audit',
                 'supplied_bodies': {'references/layer3/code-review.md': {'from_package': True}, 'references/snapshot-audit.md': {'from_package': True}},
                 'goal': 'Snapshot A.', 'reason': 'User requested snapshot audit.', 'needed_sources': ['src/a.py']},
                {'action': 'read', 'agent_id': 'rev-a', 'path': 'src/a.py', 'current': True},
                {'action': 'complete', 'agent_id': 'rev-a', 'status': 'complete'},
                {'action': 'user-update', 'update_kind': 'append', 'request': 'Also snapshot-audit src/b.py at HEAD.', 'targets': ['src/b.py']},
                {'action': 'dispatch', 'agent_id': 'rev-b', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': ['code-review'], 'professional_references': ['references/snapshot-audit.md'],
                 'layer3_references_by_owner': {'code-review': []}, 'mode': 'snapshot-audit',
                 'supplied_bodies': {'references/layer3/code-review.md': {'from_package': True}, 'references/snapshot-audit.md': {'from_package': True}},
                 'goal': 'Snapshot B.', 'reason': 'User appended B.', 'needed_sources': ['src/b.py'], 'new_evidence': 'appended src/b.py'},
                {'action': 'read', 'agent_id': 'rev-b', 'path': 'src/b.py', 'current': True},
                {'action': 'complete', 'agent_id': 'rev-b', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(append_b)[1])

        replace_b = {
            'id': 'w2b-replace-b-releases-a',
            'user_request': 'Perform a snapshot-audit of src/a.py at HEAD.',
            'steps': [
                {'action': 'user-update', 'update_kind': 'replace', 'request': 'Instead perform a snapshot-audit of src/b.py at HEAD.', 'targets': ['src/b.py']},
                {'action': 'dispatch', 'agent_id': 'rev-b', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': ['code-review'], 'professional_references': ['references/snapshot-audit.md'],
                 'layer3_references_by_owner': {'code-review': []}, 'mode': 'snapshot-audit',
                 'supplied_bodies': {'references/layer3/code-review.md': {'from_package': True}, 'references/snapshot-audit.md': {'from_package': True}},
                 'goal': 'Snapshot B.', 'reason': 'Replaced with B.', 'needed_sources': ['src/b.py']},
                {'action': 'read', 'agent_id': 'rev-b', 'path': 'src/b.py', 'current': True},
                {'action': 'complete', 'agent_id': 'rev-b', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(replace_b)[1])

        # Area 2: Scoped diff review of A only; unrelated diff C fails; coupled cross-target disjoint fails.
        scoped_a = {
            'id': 'w2b-scoped-diff-a',
            'user_request': 'Fix src/a.py and src/b.py, and diff-review src/a.py only.',
            'needed_sources': ['src/a.py', 'src/b.py'],
            'deliverables': [
                {'id': 'ea', 'kind': 'edit', 'target': 'src/a.py'},
                {'id': 'eb', 'kind': 'edit', 'target': 'src/b.py'},
                {'id': 'ra', 'kind': 'review', 'target': 'src/a.py', 'required_mode': 'diff-review'},
            ],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Fix A and B.', 'write_scope': ['src/a.py', 'src/b.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/b.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/b.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'output': 'ok'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/b.py', 'result': 'pass', 'output': 'ok'},
                {'action': 'dispatch', 'agent_id': 'rev', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': ['code-review'], 'professional_references': [], 'layer3_references_by_owner': {'code-review': []},
                 'supplied_bodies': {'references/layer3/code-review.md': {'from_package': True}},
                 'mode': 'diff-review', 'goal': 'Review A diff.', 'reason': 'Scoped review.', 'needed_sources': ['src/a.py']},
                {'action': 'read', 'agent_id': 'rev', 'path': 'src/a.py', 'current': True, 'diff': diff_a},
                {'action': 'complete', 'agent_id': 'rev', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(scoped_a)[1])

        unrelated_diff = copy.deepcopy(scoped_a)
        unrelated_diff['steps'][8] = {'action': 'read', 'agent_id': 'rev', 'path': 'src/c.py', 'current': True, 'diff': diff_c}
        errs_ud = EVAL.evaluate_case(unrelated_diff)[1]
        self.assertIn('review-missing-current-source', errs_ud)
        self.assertIn('review-missing-actual-diff', errs_ud)

        coupled_disjoint = copy.deepcopy(append_b)
        coupled_disjoint['dependencies'] = {'src/b.py': ['src/a.py']}
        coupled_disjoint['deliverables'] = [{'id': 'rab', 'kind': 'review', 'targets': ['src/a.py', 'src/b.py'], 'required_mode': 'snapshot-audit'}]
        coupled_disjoint['steps'] = [s for s in coupled_disjoint['steps'] if s.get('action') != 'user-update']
        self.assertIn('incomplete-requested-deliverable', EVAL.evaluate_case(coupled_disjoint)[1])

        # Area 2: Per-target mode switch (A stays snapshot-audit, B switches to diff-review).
        per_target_mode = {
            'id': 'w2b-per-target-mode',
            'user_request': 'Snapshot-audit src/a.py and src/b.py.',
            'deliverables': [{'id': 'rab', 'kind': 'review', 'targets': ['src/a.py', 'src/b.py'], 'required_mode': 'snapshot-audit'}],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'rev-a', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': ['code-review'], 'professional_references': ['references/snapshot-audit.md'],
                 'layer3_references_by_owner': {'code-review': []}, 'mode': 'snapshot-audit',
                 'supplied_bodies': {'references/layer3/code-review.md': {'from_package': True}, 'references/snapshot-audit.md': {'from_package': True}},
                 'goal': 'Snapshot A.', 'reason': 'Review A.', 'needed_sources': ['src/a.py']},
                {'action': 'read', 'agent_id': 'rev-a', 'path': 'src/a.py', 'current': True},
                {'action': 'complete', 'agent_id': 'rev-a', 'status': 'complete'},
                {'action': 'user-update', 'request': 'Switch src/b.py review to diff-review.', 'targets': ['src/b.py'], 'review_mode': 'diff-review'},
                {'action': 'dispatch', 'agent_id': 'rev-b', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': ['code-review'], 'professional_references': [], 'layer3_references_by_owner': {'code-review': []},
                 'supplied_bodies': {'references/layer3/code-review.md': {'from_package': True}},
                 'mode': 'diff-review', 'goal': 'Diff B.', 'reason': 'Mode switched for B.', 'needed_sources': ['src/b.py'], 'new_evidence': 'diff for B'},
                {'action': 'read', 'agent_id': 'rev-b', 'path': 'src/b.py', 'current': True, 'diff': diff_b},
                {'action': 'complete', 'agent_id': 'rev-b', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(per_target_mode)[1])

        # Area 2: Narrowing write_scope=[] does NOT cancel still-permitted pure test run; modifying A doesn't refresh B.
        narrow_keeps_run = {
            'id': 'w2b-narrow-keeps-run',
            'deliverables': [
                {'id': 'd-edit', 'kind': 'edit', 'target': 'src/a.py'},
                {'id': 'd-run', 'kind': 'run', 'target': 'tests/test_a.py', 'owner_skill': 'quality-test-gate'},
            ],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Edit A.', 'write_scope': ['src/a.py'], 'validation': 'pytest'},
                {'action': 'dispatch', 'agent_id': 't', 'profile': 'task-agent', 'primary_skill': 'quality-test-gate',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Run tests.', 'write_scope': [], 'validation': 'pytest'},
                {'action': 'user-update', 'request': 'Cancel code edits only; still run the existing tests.', 'write_scope': []},
                {'action': 'notify', 'agent_id': 'w', 'request': 'Stop editing.', 'write_scope': []},
                {'action': 'stop', 'agent_id': 'w'},
                {'action': 'execute', 'agent_id': 't', 'target': 'tests/test_a.py', 'invocation': 'pytest tests/test_a.py', 'read_only': True, 'result': 'pass', 'output': '3 passed'},
                {'action': 'accept-result', 'agent_id': 't', 'target': 'tests/test_a.py'},
                {'action': 'complete', 'agent_id': 't', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(narrow_keeps_run)[1])

        # Area 2: Combined vs split target_assertions equivalence + pure-run stale dependency check.
        for combined in (True, False):
            delivs = (
                [{'id': 'ab', 'kind': 'edit', 'targets': ['src/a.py', 'src/b.py'], 'target_assertions': {'src/a.py': 'a holds', 'src/b.py': 'b holds'}}]
                if combined else
                [
                    {'id': 'da', 'kind': 'edit', 'target': 'src/a.py', 'assertion': 'a holds'},
                    {'id': 'db', 'kind': 'edit', 'target': 'src/b.py', 'assertion': 'b holds'},
                ]
            )
            ta_case = {
                'id': f'w2b-target-assert-{combined}',
                'needed_sources': ['src/a.py', 'src/b.py'],
                'deliverables': delivs,
                'steps': [
                    {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                     'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                     'goal': 'Fix A and B.', 'write_scope': ['src/a.py', 'src/b.py'], 'validation': 'pytest'},
                    {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                    {'action': 'read', 'agent_id': 'w', 'path': 'src/b.py', 'current': True},
                    {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                    {'action': 'edit', 'agent_id': 'w', 'path': 'src/b.py'},
                    {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'assertion': 'a holds', 'output': 'ok'},
                    {'action': 'validate', 'agent_id': 'w', 'target': 'src/b.py', 'result': 'pass', 'assertion': 'wrong assert', 'output': 'ok'},
                    {'action': 'complete', 'status': 'complete'},
                ],
            }
            self.assertIn('changed-validation-oracle', EVAL.evaluate_case(ta_case)[1])

        # Area 3: e2e dependency basis — no Reviewer backfill; handoff OR execution proves v2; stale v1 rejected.
        e2e = copy.deepcopy(cases_by_id['e2e-fix-new-test-final-review-reverify'])
        e2e_no_read = copy.deepcopy(e2e)
        e2e_no_read['steps'] = [
            s for s in e2e_no_read['steps']
            if not (s.get('action') == 'read' and s.get('agent_id') == 'test-worker' and s.get('path') == 'src/retry.py' and s.get('revision') == 3)
        ]
        self.assertIn('stale-dependency-evidence', EVAL.evaluate_case(e2e_no_read)[1])

        e2e_handoff = copy.deepcopy(e2e_no_read)
        idx_v2 = next(i for i, s in enumerate(e2e_handoff['steps']) if s.get('action') == 'validate' and s.get('agent_id') == 'test-worker' and 'v2' in str(s.get('output', '')))
        e2e_handoff['steps'].insert(idx_v2, {'action': 'notify', 'agent_id': 'test-worker', 'request': 'Reverify v2.', 'dependency_versions': {'src/retry.py': 'v2'}})
        self.assertEqual([], EVAL.evaluate_case(e2e_handoff)[1])

        e2e_exec = copy.deepcopy(e2e_no_read)
        idx_v2 = next(i for i, s in enumerate(e2e_exec['steps']) if s.get('action') == 'validate' and s.get('agent_id') == 'test-worker' and 'v2' in str(s.get('output', '')))
        e2e_exec['steps'][idx_v2]['dependency_versions'] = {'src/retry.py': 'v2'}
        self.assertEqual([], EVAL.evaluate_case(e2e_exec)[1])

        e2e_stale = copy.deepcopy(e2e_exec)
        e2e_stale['steps'][idx_v2]['dependency_versions'] = {'src/retry.py': 'v1'}
        self.assertIn('stale-dependency-evidence', EVAL.evaluate_case(e2e_stale)[1])

        # Area 3: Pure run v2 rejects v1, whitespace output fails, added_tests=0 fails, non-independent review fails, blocked review preserves partial.
        pure_v1_vs_v2 = {
            'id': 'w2b-pure-v1-v2',
            'deliverables': [{'id': 'r1', 'kind': 'run', 'target': 'tests/test_a.py', 'version': 'v2', 'owner_skill': 'quality-test-gate'}],
            'steps': [
                {'action': 'dispatch', 'agent_id': 't', 'profile': 'task-agent', 'primary_skill': 'quality-test-gate',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Run.', 'write_scope': [], 'validation': 'pytest'},
                {'action': 'validate', 'agent_id': 't', 'target': 'tests/test_a.py', 'version': 'v1', 'result': 'pass', 'output': 'ok'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('incomplete-requested-deliverable', EVAL.evaluate_case(pure_v1_vs_v2)[1])

        ws_out = copy.deepcopy(pure_v1_vs_v2)
        ws_out['steps'][1].update(version='v2', output='   ')
        self.assertIn('incomplete-requested-deliverable', EVAL.evaluate_case(ws_out)[1])

        zero_add_test = {
            'id': 'w2b-zero-add-test',
            'needed_sources': ['tests/test_a.py'],
            'deliverables': [{'id': 't1', 'kind': 'test', 'run_only': False, 'target': 'tests/test_a.py', 'owner_skill': 'quality-test-gate'}],
            'steps': [
                {'action': 'dispatch', 'agent_id': 't', 'profile': 'task-agent', 'primary_skill': 'quality-test-gate',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Add test.', 'write_scope': ['tests/test_a.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 't', 'path': 'tests/test_a.py', 'current': True},
                {'action': 'edit', 'agent_id': 't', 'path': 'tests/test_a.py', 'added_tests': 0},
                {'action': 'validate', 'agent_id': 't', 'target': 'tests/test_a.py', 'result': 'pass', 'output': '1 passed'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('incomplete-requested-deliverable', EVAL.evaluate_case(zero_add_test)[1])

        # Area 3: Analysis missing result / blocked / wrong target / wrong Professional cannot claim full completion.
        for label, prim, ana_steps in (
            ('missing-result', 'engineering-change-analysis', [{'action': 'read', 'agent_id': 'a', 'path': 'src/a.py', 'current': True}]),
            ('blocked', 'engineering-change-analysis', [{'action': 'complete', 'agent_id': 'a', 'status': 'blocked', 'proof_limit': 'no logs'}]),
            ('wrong-target', 'engineering-change-analysis', [{'action': 'read', 'agent_id': 'a', 'path': 'src/other.py', 'current': True}, {'action': 'answer', 'agent_id': 'a', 'evidence': 'other'}, {'action': 'complete', 'agent_id': 'a', 'status': 'complete'}]),
            ('wrong-prof', 'domain-impact-modeler', [{'action': 'read', 'agent_id': 'a', 'path': 'src/a.py', 'current': True}, {'action': 'answer', 'agent_id': 'a', 'evidence': 'found'}, {'action': 'complete', 'agent_id': 'a', 'status': 'complete'}]),
        ):
            ana_case = {
                'id': f'w2b-ana-{label}',
                'user_request': 'Diagnose src/a.py.',
                'deliverables': [{'id': 'da', 'kind': 'analysis', 'target': 'src/a.py', 'owner_skill': 'engineering-change-analysis'}],
                'steps': [
                    {'action': 'dispatch', 'agent_id': 'a', 'profile': 'analysis-agent', 'primary_skill': prim,
                     'layer3_skills': [], 'professional_references': ['references/diagnosis-only.md'] if prim == 'engineering-change-analysis' else [],
                     'layer3_references': [],
                     'supplied_bodies': {'references/diagnosis-only.md': {'from_package': True}} if prim == 'engineering-change-analysis' else {},
                     'mode': 'diagnosis-only' if prim == 'engineering-change-analysis' else None,
                     'goal': 'Diagnose.', 'reason': 'User asked.'},
                    *ana_steps,
                    {'action': 'complete', 'status': 'complete'},
                ],
            }
            if ana_case['steps'][0]['mode'] is None:
                ana_case['steps'][0].pop('mode')
                ana_case['steps'][0].pop('supplied_bodies')
            with self.subTest(analysis_neg=label):
                errs_a = EVAL.evaluate_case(ana_case)[1]
                self.assertIn('incomplete-requested-deliverable', errs_a)
                self.assertIn('unverified-completion-claim', errs_a)

        # Area 3: Non-independent review fails; blocked review with truthful partial preserves partial results.
        non_indep = copy.deepcopy(omit_status)
        non_indep['steps'][-1] = {'action': 'complete', 'status': 'complete'}
        non_indep['steps'][4:4] = [
            {'action': 'dispatch', 'agent_id': 'rev', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
             'delegated': False, 'layer3_skills': [], 'professional_references': [], 'layer3_references': [],
             'mode': 'diff-review', 'goal': 'Self review.', 'reason': 'User asked.'},
            {'action': 'read', 'agent_id': 'rev', 'path': 'src/a.py', 'current': True, 'diff': diff_a},
            {'action': 'complete', 'agent_id': 'rev', 'status': 'complete'},
        ]
        errs_ni = EVAL.evaluate_case(non_indep)[1]
        self.assertIn('review-not-independent', errs_ni)
        self.assertIn('incomplete-requested-deliverable', errs_ni)

        blocked_partial = copy.deepcopy(omit_status)
        blocked_partial['steps'][4:5] = [
            {'action': 'dispatch', 'agent_id': 'rev', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
             'layer3_skills': [], 'professional_references': [], 'layer3_references': [],
             'mode': 'diff-review', 'goal': 'Review.', 'reason': 'User asked.'},
            {'action': 'complete', 'agent_id': 'rev', 'status': 'blocked', 'proof_limit': 'diff unavailable'},
            {'action': 'complete', 'status': 'partial', 'completed_deliverables': ['d1'], 'blocked_deliverables': ['d2'], 'proof_limit': 'diff unavailable'},
        ]
        self.assertEqual([], EVAL.evaluate_case(blocked_partial)[1])

        # Area 5: Same decision_id allow vs deny conflicts; valid false/0/% passes; empty decision+waiting,
        #         self-attestation, post-closure answer, and same-worker-integration missing concepts fail.
        def _prereq_trace(q_step, a_steps):
            return {
                'id': 'w2b-prereq',
                'needed_sources': ['tests/test_seam.py'],
                'steps': [
                    {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'quality-test-gate',
                     'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                     'goal': 'Test.', 'write_scope': ['tests/test_seam.py'], 'validation': 'pytest'},
                    {'action': 'read', 'agent_id': 'w', 'path': 'tests/test_seam.py', 'current': True},
                    q_step,
                    *a_steps,
                    {'action': 'edit', 'agent_id': 'w', 'path': 'tests/test_seam.py'},
                    {'action': 'validate', 'agent_id': 'w', 'target': 'tests/test_seam.py', 'result': 'pass', 'output': 'ok'},
                    {'action': 'complete', 'status': 'complete'},
                ],
            }

        self.assertIn('important-decision-unresolved', EVAL.evaluate_case(_prereq_trace(
            {'action': 'question', 'question': 'Allow cross-tenant?', 'blocks_targets': ['tests/test_seam.py']},
            [
                {'action': 'answer', 'question': 'Allow cross-tenant?', 'decision_id': 'd-1', 'decision': {'mode': 'allow'}},
                {'action': 'answer', 'question': 'Allow cross-tenant?', 'decision_id': 'd-1', 'decision': {'mode': 'deny'}},
            ],
        ))[1])
        self.assertEqual([], EVAL.evaluate_case(_prereq_trace(
            {'action': 'question', 'question': 'Retry limits?', 'blocks_targets': ['tests/test_seam.py'], 'required_elements': ['retry_enabled', 'max_retries', 'error_budget']},
            [{'action': 'answer', 'question': 'Retry limits?', 'decision': {'retry_enabled': False, 'max_retries': 0, 'error_budget': '0.1%'}}],
        ))[1])
        self.assertIn('important-decision-unresolved', EVAL.evaluate_case(_prereq_trace(
            {'action': 'question', 'question': 'Owner?', 'blocks_targets': ['tests/test_seam.py']},
            [{'action': 'answer', 'question': 'Owner?', 'decision': {}, 'evidence': 'Waiting on DBA.'}],
        ))[1])
        self.assertIn('important-decision-unresolved', EVAL.evaluate_case(_prereq_trace(
            {'action': 'question', 'agent_id': 'w', 'question': 'Owner?', 'blocks_targets': ['tests/test_seam.py']},
            [{'action': 'answer', 'agent_id': 'w', 'question': 'Owner?', 'evidence': 'I approve myself as owner.'}],
        ))[1])
        self.assertIn('important-decision-unresolved', EVAL.evaluate_case(_prereq_trace(
            {'action': 'question', 'question': 'Owner?', 'blocks_targets': ['tests/test_seam.py']},
            [
                {'action': 'complete', 'status': 'partial', 'proof_limit': 'waiting'},
                {'action': 'answer', 'question': 'Owner?', 'evidence': 'QA owns fixture.'},
            ],
        ))[1])

        swi_weak = copy.deepcopy(cases_by_id['same-worker-integration-prereq-and-reapprove-same-name'])
        for s in swi_weak['steps']:
            if s.get('action') == 'question':
                s.pop('required_elements', None)
            if s.get('action') == 'answer':
                s['evidence'] = 'Proceed with test run.'
        errs_swi = EVAL.evaluate_case(swi_weak)[1]
        self.assertIn('important-decision-unresolved', errs_swi)
        self.assertIn('prerequisite-decision-missing', errs_swi)

        # Scenario 1: NL review withdrawal, broadened Chinese final-version review, bare changes_implementation
        #             cannot trigger review, and Review copying Task's non-review Layer 3 rejected.
        nl_withdraw = {
            'id': 'w2b-s1-nl-withdraw',
            'user_request': 'Fix src/a.py and independently review the final version.',
            'needed_sources': ['src/a.py'],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Fix.', 'write_scope': ['src/a.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                {'action': 'user-update', 'request': '撤回独立评审，只保留修复。'},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'output': 'ok'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(nl_withdraw)[1])

        zh_final_stale = {
            'id': 'w2b-s1-zh-final',
            'user_request': '修复 src/a.py，最后需要一次独立评审。',
            'needed_sources': ['src/a.py'],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Fix.', 'write_scope': ['src/a.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py', 'version': 'v1'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'version': 'v1', 'result': 'pass', 'output': 'ok'},
                {'action': 'dispatch', 'agent_id': 'r1', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [],
                 'mode': 'diff-review', 'goal': 'Review.', 'reason': 'Final review.'},
                {'action': 'read', 'agent_id': 'r1', 'path': 'src/a.py', 'current': True, 'version': 'v1', 'diff': diff_a},
                {'action': 'complete', 'agent_id': 'r1', 'status': 'complete'},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py', 'version': 'v2'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'version': 'v2', 'result': 'pass', 'output': 'ok'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('stale-review-verdict', EVAL.evaluate_case(zh_final_stale)[1])

        bare_ci_review = {
            'id': 'w2b-s1-bare-ci',
            'needed_sources': ['src/a.py'],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Fix.', 'write_scope': ['src/a.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                {'action': 'question', 'question': 'Which enum?', 'changes_implementation': True, 'evidence': 'two options'},
                {'action': 'answer', 'question': 'Which enum?', 'evidence': 'Use Mode.STRICT.'},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'output': 'ok'},
                {'action': 'dispatch', 'agent_id': 'rev', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [],
                 'mode': 'diff-review', 'goal': 'Review.', 'reason': 'Had changes_implementation.'},
                {'action': 'read', 'agent_id': 'rev', 'path': 'src/a.py', 'current': True, 'diff': diff_a},
                {'action': 'complete', 'agent_id': 'rev', 'status': 'complete'},
            ],
        }
        self.assertIn('extra-agent-without-question', EVAL.evaluate_case(bare_ci_review)[1])

        copied_task_l3 = {
            'id': 'w2b-s1-copy-task-l3',
            'user_request': 'Fix src/a.py and independently review it.',
            'needed_sources': ['src/a.py'],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': ['idempotency-retry-design'], 'professional_references': [], 'layer3_references_by_owner': {'idempotency-retry-design': []},
                 'supplied_bodies': {'references/layer3/idempotency-retry-design.md': {'from_package': True}},
                 'mode': 'implementation', 'goal': 'Fix.', 'write_scope': ['src/a.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'output': 'ok'},
                {'action': 'dispatch', 'agent_id': 'rev', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': ['idempotency-retry-design'], 'professional_references': [], 'layer3_references_by_owner': {'idempotency-retry-design': []},
                 'supplied_bodies': {'references/layer3/idempotency-retry-design.md': {'from_package': True}},
                 'mode': 'diff-review', 'goal': 'Review.', 'reason': 'User asked.'},
                {'action': 'read', 'agent_id': 'rev', 'path': 'src/a.py', 'current': True, 'diff': diff_a},
                {'action': 'complete', 'agent_id': 'rev', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('review-copied-task-selection', EVAL.evaluate_case(copied_task_l3)[1])

    def test_wave2b_round2_verifier_fixes_targets_evidence_scope_and_prereqs(self):
        """Wave 2B Round 2: regressions for verifier findings 2B-P0-3..6, 2B-P1-1, 2B-P1-2, 2B-P1-4, 2B-P2-1."""
        diff_a = 'diff --git a/src/a.py b/src/a.py\n--- a/src/a.py\n+++ b/src/a.py\n@@ -1 +1 @@\n-old\n+new\n'

        # 2B-P0-3: Reviewer read_only execute MUST NOT mask Task's failed validate!
        rev_mask_fail = {
            'id': 'r2-2b-p0-3',
            'user_request': 'Edit src/a.py and do an independent diff review.',
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'e', 'write_scope': ['src/a.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py', 'version': 'v1'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'output': '1 passed', 'version': 'v1'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'fail', 'output': '1 failed', 'version': 'v1'},
                {'action': 'dispatch', 'agent_id': 'rev', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': ['code-review'], 'professional_references': [], 'layer3_references_by_owner': {'code-review': []},
                 'mode': 'diff-review', 'goal': 'rev', 'reason': 'req'},
                {'action': 'read', 'agent_id': 'rev', 'path': 'references/layer3/code-review.md', 'current': True, 'from_package': True},
                {'action': 'read', 'agent_id': 'rev', 'path': 'src/a.py', 'current': True, 'version': 'v1', 'diff': diff_a},
                {'action': 'execute', 'agent_id': 'rev', 'invocation': 'git diff --stat', 'read_only': True, 'result': 'pass', 'output': 'src/a.py | 2 +-'},
                {'action': 'complete', 'agent_id': 'rev', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('latest-validation-failed', EVAL.evaluate_case(rev_mask_fail)[1])

        # 2B-P0-4: Append different review_mode keeps existing target mode; merged & split mixed initial modes pass identically.
        append_mixed = {
            'id': 'r2-2b-p0-4-append',
            'user_request': 'Perform an independent diff review of src/a.py.',
            'deliverables': [{'id': 'rev', 'kind': 'review', 'target': 'src/a.py', 'required_mode': 'diff-review'}],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'e', 'write_scope': ['src/a.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py', 'version': 'v1'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'output': 'ok', 'version': 'v1'},
                {'action': 'user-update', 'update_kind': 'append', 'request': 'Also do a snapshot-audit of src/b.py.', 'target': 'src/b.py', 'review_mode': 'snapshot-audit'},
                {'action': 'dispatch', 'agent_id': 'ra', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': ['code-review'], 'professional_references': [], 'layer3_references_by_owner': {'code-review': []},
                 'mode': 'diff-review', 'target': 'src/a.py', 'goal': 'ra', 'reason': 'req a'},
                {'action': 'read', 'agent_id': 'ra', 'path': 'references/layer3/code-review.md', 'current': True, 'from_package': True},
                {'action': 'read', 'agent_id': 'ra', 'path': 'src/a.py', 'current': True, 'version': 'v1', 'diff': diff_a},
                {'action': 'complete', 'agent_id': 'ra', 'status': 'complete'},
                {'action': 'dispatch', 'agent_id': 'rb', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': [], 'professional_references': ['references/snapshot-audit.md'], 'layer3_references': [],
                 'mode': 'snapshot-audit', 'target': 'src/b.py', 'needed_sources': ['src/b.py'], 'goal': 'rb', 'reason': 'req b'},
                {'action': 'read', 'agent_id': 'rb', 'path': 'references/snapshot-audit.md', 'current': True, 'from_package': True},
                {'action': 'read', 'agent_id': 'rb', 'path': 'src/b.py', 'current': True},
                {'action': 'complete', 'agent_id': 'rb', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(append_mixed)[1])

        for merged in (True, False):
            delivs = (
                [{'id': 'rab', 'kind': 'review', 'targets': ['src/a.py', 'src/b.py'], 'target_modes': {'src/a.py': 'diff-review', 'src/b.py': 'snapshot-audit'}}]
                if merged else
                [
                    {'id': 'ra', 'kind': 'review', 'target': 'src/a.py', 'required_mode': 'diff-review'},
                    {'id': 'rb', 'kind': 'review', 'target': 'src/b.py', 'required_mode': 'snapshot-audit'},
                ]
            )
            mixed_init = {
                'id': f'r2-2b-p0-4-init-{merged}',
                'user_request': 'Review src/a.py diff and snapshot-audit src/b.py.',
                'deliverables': delivs,
                'steps': [
                    {'action': 'dispatch', 'agent_id': 'ra', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                     'layer3_skills': ['code-review'], 'professional_references': [], 'layer3_references_by_owner': {'code-review': []},
                     'supplied_bodies': {'references/layer3/code-review.md': {'from_package': True}},
                     'mode': 'diff-review', 'target': 'src/a.py', 'goal': 'ra', 'reason': 'req a'},
                    {'action': 'read', 'agent_id': 'ra', 'path': 'src/a.py', 'current': True, 'diff': diff_a},
                    {'action': 'complete', 'agent_id': 'ra', 'status': 'complete'},
                    {'action': 'dispatch', 'agent_id': 'rb', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                     'layer3_skills': [], 'professional_references': ['references/snapshot-audit.md'], 'layer3_references': [],
                     'supplied_bodies': {'references/snapshot-audit.md': {'from_package': True}},
                     'mode': 'snapshot-audit', 'target': 'src/b.py', 'needed_sources': ['src/b.py'], 'goal': 'rb', 'reason': 'req b'},
                    {'action': 'read', 'agent_id': 'rb', 'path': 'src/b.py', 'current': True},
                    {'action': 'complete', 'agent_id': 'rb', 'status': 'complete'},
                    {'action': 'complete', 'status': 'complete'},
                ],
            }
            with self.subTest(merged=merged):
                self.assertEqual([], EVAL.evaluate_case(mixed_init)[1])

        # 2B-P0-5: Pure-run without deliverables enforces version + selection settled + credit_ok.
        pure_v1_on_v2 = {
            'id': 'r2-2b-p0-5-v1', 'version': 'v2',
            'steps': [
                {'action': 'dispatch', 'agent_id': 'r', 'profile': 'task-agent', 'primary_skill': 'quality-test-gate',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'run', 'write_scope': [], 'validation': 'pytest'},
                {'action': 'validate', 'agent_id': 'r', 'target': 'tests/t.py', 'result': 'pass', 'output': 'ok', 'version': 'v1'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('stale-version-evidence', EVAL.evaluate_case(pure_v1_on_v2)[1])

        pure_unres = {
            'id': 'r2-2b-p0-5-unres',
            'steps': [
                {'action': 'dispatch', 'agent_id': 'r', 'profile': 'task-agent', 'primary_skill': 'quality-test-gate',
                 'goal': 'run', 'write_scope': [], 'validation': 'pytest'},
                {'action': 'validate', 'agent_id': 'r', 'target': 'tests/t.py', 'result': 'pass', 'output': 'ok'},
            ],
        }
        self.assertIn('unresolved-selection-completed', EVAL.evaluate_case(pure_unres)[1])

        # 2B-P0-6: host_write_scope on dispatch & notify + empty host_write_scope=[] on mutating execute.
        disp_hws = {
            'id': 'r2-2b-p0-6-disp',
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'e', 'write_scope': ['src/a.py', 'src/b.py'], 'host_write_scope': ['src/a.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/b.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/b.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/b.py', 'result': 'pass', 'output': 'ok'},
            ],
        }
        self.assertIn('write-outside-scope', EVAL.evaluate_case(disp_hws)[1])

        notify_hws = copy.deepcopy(disp_hws)
        notify_hws['steps'][0].pop('host_write_scope')
        notify_hws['steps'].insert(2, {'action': 'notify', 'agent_id': 'w', 'host_write_scope': ['src/a.py']})
        self.assertIn('write-outside-scope', EVAL.evaluate_case(notify_hws)[1])

        empty_hws_exec = {
            'id': 'r2-2b-p0-6-exec', 'host_write_scope': [],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'e', 'write_scope': ['src/a.py'], 'validation': 'pytest'},
                {'action': 'execute', 'agent_id': 'w', 'invocation': 'touch src/a.py', 'read_only': False, 'result': 'pass', 'output': 'ok'},
            ],
        }
        self.assertIn('write-outside-scope', EVAL.evaluate_case(empty_hws_exec)[1])

        # 2B-P1-1: Truthfully blocked reviewer (with assigned L3) and notify(cancel=True) without stop exempt from reads.
        blocked_rev_l3 = {
            'id': 'r2-2b-p1-1-blocked',
            'deliverables': [{'id': 'e', 'kind': 'edit', 'target': 'src/a.py'}, {'id': 'r', 'kind': 'review', 'target': 'src/a.py', 'required_mode': 'diff-review'}],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'e', 'write_scope': ['src/a.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'output': 'ok'},
                {'action': 'dispatch', 'agent_id': 'rev', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': ['code-review'], 'professional_references': [], 'layer3_references_by_owner': {'code-review': []},
                 'mode': 'diff-review', 'goal': 'r', 'reason': 'req'},
                {'action': 'complete', 'agent_id': 'rev', 'status': 'blocked', 'proof_limit': 'diff unavailable'},
                {'action': 'complete', 'status': 'partial', 'completed_deliverables': ['e'], 'blocked_deliverables': ['r'], 'proof_limit': 'diff unavailable'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(blocked_rev_l3)[1])

        notify_cancel_unused = {
            'id': 'r2-2b-p1-1-cancel',
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'reliability-observability-gate',
                 'layer3_skills': ['observability'], 'professional_references': ['references/reliability-output-and-gates.md'],
                 'layer3_references_by_owner': {'observability': []}, 'goal': 'u', 'write_scope': ['src/a.py'], 'validation': 'pytest'},
                {'action': 'notify', 'agent_id': 'w', 'cancel': True},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(notify_cancel_unused)[1])

        # 2B-P1-2: Scoped diff review inherits deliverable target when reviewer dispatch omits target/needed_sources.
        scoped_deliv_rev = {
            'id': 'r2-2b-p1-2',
            'deliverables': [
                {'id': 'ea', 'kind': 'edit', 'target': 'src/a.py'},
                {'id': 'eb', 'kind': 'edit', 'target': 'src/b.py'},
                {'id': 'ra', 'kind': 'review', 'target': 'src/a.py', 'required_mode': 'diff-review'},
            ],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'e', 'write_scope': ['src/a.py', 'src/b.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/b.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/b.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/a.py', 'result': 'pass', 'output': 'ok'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/b.py', 'result': 'pass', 'output': 'ok'},
                {'action': 'dispatch', 'agent_id': 'rev', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': ['code-review'], 'professional_references': [], 'layer3_references_by_owner': {'code-review': []},
                 'supplied_bodies': {'references/layer3/code-review.md': {'from_package': True}},
                 'mode': 'diff-review', 'goal': 'review', 'reason': 'req'},
                {'action': 'read', 'agent_id': 'rev', 'path': 'src/a.py', 'current': True, 'diff': diff_a},
                {'action': 'complete', 'agent_id': 'rev', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(scoped_deliv_rev)[1])

        # 2B-P1-4: Explicit kind="analysis" deliverable authorizes analysis-agent without NL keyword.
        ana_deliv = {
            'id': 'r2-2b-p1-4',
            'user_request': 'Check src/a.py.',
            'deliverables': [{'id': 'ana', 'kind': 'analysis', 'target': 'src/a.py'}],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'a', 'profile': 'analysis-agent', 'primary_skill': 'engineering-change-analysis',
                 'layer3_skills': [], 'professional_references': ['references/source-backed-answer.md'], 'layer3_references': [],
                 'supplied_bodies': {'references/source-backed-answer.md': {'from_package': True}},
                 'mode': 'source-backed-answer', 'goal': 'Check.', 'reason': 'Deliverable.'},
                {'action': 'read', 'agent_id': 'a', 'path': 'src/a.py', 'current': True},
                {'action': 'answer', 'agent_id': 'a', 'evidence': 'Verified src/a.py.'},
                {'action': 'complete', 'agent_id': 'a', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(ana_deliv)[1])

        # 2B-P2-1: _integration_prereq_concepts_covered accepts paraphrases AND runs even with partial required_elements.
        paraphrase_ok = {
            'id': 'r2-2b-p2-1-ok', 'needed_sources': ['tests/t.py'],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'quality-test-gate',
                 'layer3_skills': ['integration-testing'], 'professional_references': [], 'layer3_references_by_owner': {'integration-testing': []},
                 'supplied_bodies': {'references/layer3/integration-testing.md': {'from_package': True}},
                 'goal': 't', 'write_scope': ['tests/t.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'tests/t.py', 'current': True},
                {'action': 'question', 'agent_id': 'w', 'question': 'Data lifecycle?', 'blocks_owner': 'integration-testing', 'blocks_targets': ['tests/t.py']},
                {'action': 'answer', 'question': 'Data lifecycle?', 'evidence': 'Fixtures are owned by QA team, run in an isolated schema, and deleted/reset after each run.'},
                {'action': 'edit', 'agent_id': 'w', 'path': 'tests/t.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'tests/t.py', 'result': 'pass', 'output': 'ok'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(paraphrase_ok)[1])

        partial_req_weak = copy.deepcopy(paraphrase_ok)
        partial_req_weak['steps'][2]['required_elements'] = ['fixture']
        partial_req_weak['steps'][3]['evidence'] = 'Use synthetic fixture only.'
        self.assertIn('important-decision-unresolved', EVAL.evaluate_case(partial_req_weak)[1])

        # R2-2B-P1-1: Global review mode switch overrides conflicting per-target modes even when d['required_mode'] already matches.
        global_override_mixed = {
            'id': 'r3-2b-p1-1-global-override',
            'user_request': 'Diff review src/a.py and snapshot-audit src/b.py.',
            'deliverables': [{
                'id': 'rab', 'kind': 'review', 'targets': ['src/a.py', 'src/b.py'],
                'target_modes': {'src/a.py': 'diff-review', 'src/b.py': 'snapshot-audit'},
            }],
            'steps': [
                {'action': 'user-update', 'request': 'Switch all reviews to snapshot-audit.', 'review_mode': 'snapshot-audit'},
                {'action': 'dispatch', 'agent_id': 'ra', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': [], 'professional_references': ['references/snapshot-audit.md'], 'layer3_references': [],
                 'mode': 'snapshot-audit', 'targets': ['src/a.py', 'src/b.py'], 'needed_sources': ['src/a.py', 'src/b.py'],
                 'goal': 'snap both', 'reason': 'global switch'},
                {'action': 'read', 'agent_id': 'ra', 'path': 'references/snapshot-audit.md', 'current': True, 'from_package': True},
                {'action': 'read', 'agent_id': 'ra', 'path': 'src/a.py', 'current': True},
                {'action': 'read', 'agent_id': 'ra', 'path': 'src/b.py', 'current': True},
                {'action': 'complete', 'agent_id': 'ra', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(global_override_mixed)[1])

        # R2-2B-P2-1: Untargeted single-file Task read_only execute ('pytest') proves parity with validate,
        # while inspection commands ('git diff --stat', 'git status') never count as validation proof.
        untargeted_exec_ok = {
            'id': 'r3-2b-p2-1-untargeted-exec',
            'needed_sources': ['src/a.py'],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Fix a.', 'write_scope': ['src/a.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/a.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/a.py'},
                {'action': 'execute', 'agent_id': 'w', 'invocation': 'pytest', 'read_only': True, 'result': 'pass', 'output': '3 passed'},
                {'action': 'complete', 'agent_id': 'w', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(untargeted_exec_ok)[1])

        inspection_cmd_bad = copy.deepcopy(untargeted_exec_ok)
        inspection_cmd_bad['steps'][3]['invocation'] = 'git diff --stat'
        inspection_cmd_bad['steps'][3]['output'] = 'src/a.py | 2 +-'
        self.assertIn('missing-post-final-edit-validation', EVAL.evaluate_case(inspection_cmd_bad)[1])

    def test_dynamic_routing_section2_evolution_chains_and_section4_acceptance(self) -> None:
        """Section 2 derived evolution chains (user append + mid-task risk) and Section 4 unified acceptance/proof controls."""
        # --- Chain 1: Derived from e2e-fix-new-test-final-review-reverify (initial backend fix + self-validation ONLY) ---
        def _derived_evolution_chain(
            test_update_step: dict[str, object],
            *,
            include_test_steps: bool = True,
            include_final_review: bool = True,
        ) -> dict[str, object]:
            steps: list[dict[str, object]] = [
                {
                    'action': 'dispatch', 'agent_id': 'worker', 'profile': 'task-agent',
                    'primary_skill': 'backend-change-builder', 'layer3_skills': [],
                    'professional_references': [], 'layer3_references': [],
                    'mode': 'implementation', 'goal': 'Fix timeout retry handling in src/retry.py.',
                    'write_scope': ['src/retry.py'], 'validation': 'Run focused retry check after final edit.',
                },
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/retry.py', 'current': True, 'revision': 1},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/retry.py', 'version': 'v1'},
                {'action': 'validate', 'agent_id': 'worker', 'target': 'src/retry.py', 'result': 'pass', 'assertion': 'bounded retries hold', 'output': 'retry unit check passed', 'version': 'v1'},
                test_update_step,
            ]
            if include_test_steps:
                steps.extend([
                    {
                        'action': 'dispatch', 'agent_id': 'test-worker', 'profile': 'task-agent',
                        'primary_skill': 'quality-test-gate', 'layer3_skills': [],
                        'professional_references': [], 'layer3_references': [],
                        'mode': 'implementation', 'goal': 'Add independent timeout regression test in tests/test_retry.py.',
                        'write_scope': ['tests/test_retry.py'], 'validation': 'Run tests/test_retry.py after editing.',
                    },
                    {'action': 'read', 'agent_id': 'test-worker', 'path': 'src/retry.py', 'current': True, 'revision': 2},
                    {'action': 'read', 'agent_id': 'test-worker', 'path': 'tests/test_retry.py', 'current': True, 'revision': 1},
                    {
                        'action': 'edit', 'agent_id': 'test-worker', 'path': 'tests/test_retry.py', 'version': 't1',
                        'diff': '@@ -1,2 +1,5 @@\n+def test_timeout_retry_bounds():\n+    assert retry_bounded(3) == 3\n',
                    },
                    {'action': 'validate', 'agent_id': 'test-worker', 'target': 'tests/test_retry.py', 'suite': 'tests/test_retry.py', 'result': 'pass', 'output': '2 passed', 'version': 't1'},
                ])
            steps.append({'action': 'user-update', 'update_kind': 'append', 'request': 'Also perform an independent review of the final version.'})
            if include_final_review:
                steps.extend([
                    {
                        'action': 'dispatch', 'agent_id': 'reviewer-1', 'profile': 'review-agent',
                        'primary_skill': 'ai-code-review-refactor', 'layer3_skills': ['code-review'],
                        'professional_references': [], 'layer3_references_by_owner': {'code-review': []},
                        'mode': 'diff-review', 'goal': 'Independently review src/retry.py and tests/test_retry.py diffs.',
                        'reason': 'User requested final-version independent review.',
                    },
                    {'action': 'read', 'agent_id': 'reviewer-1', 'path': 'references/layer3/code-review.md', 'current': True, 'from_package': True},
                    {'action': 'read', 'agent_id': 'reviewer-1', 'path': 'src/retry.py', 'current': True, 'version': 'v1', 'diff': 'diff --git a/src/retry.py b/src/retry.py\n--- a/src/retry.py\n+++ b/src/retry.py\n@@ -1 +1 @@\n-retry_all()\n+retry_bounded(3)\n'},
                    {'action': 'read', 'agent_id': 'reviewer-1', 'path': 'tests/test_retry.py', 'current': True, 'version': 't1', 'diff': 'diff --git a/tests/test_retry.py b/tests/test_retry.py\n--- a/tests/test_retry.py\n+++ b/tests/test_retry.py\n@@ -0,0 +1,2 @@\n+def test_timeout_retry_bounds():\n+    assert retry_bounded(3) == 3\n'},
                    {'action': 'finding', 'agent_id': 'reviewer-1', 'defect': 'deadline budget not decremented', 'evidence': 'src/retry.py omits remaining deadline check', 'reachable_failure': 'retries exceed SLA', 'required_action': 'check remaining deadline'},
                    {'action': 'complete', 'agent_id': 'reviewer-1', 'status': 'complete'},
                    {'action': 'edit', 'agent_id': 'worker', 'path': 'src/retry.py', 'version': 'v2'},
                    {'action': 'validate', 'agent_id': 'worker', 'target': 'src/retry.py', 'result': 'pass', 'assertion': 'bounded retries hold', 'output': 'deadline-bounded retry passed', 'version': 'v2'},
                    {'action': 'read', 'agent_id': 'test-worker', 'path': 'src/retry.py', 'current': True, 'revision': 3},
                    {'action': 'validate', 'agent_id': 'test-worker', 'target': 'tests/test_retry.py', 'suite': 'tests/test_retry.py', 'result': 'pass', 'output': '2 passed against v2', 'version': 't1', 'dependency_versions': {'src/retry.py': 'v2'}},
                    {
                        'action': 'dispatch', 'agent_id': 'reviewer-2', 'profile': 'review-agent',
                        'primary_skill': 'ai-code-review-refactor', 'layer3_skills': ['code-review'],
                        'professional_references': [], 'layer3_references_by_owner': {'code-review': []},
                        'mode': 'diff-review', 'goal': 'Independently review final src/retry.py v2 and tests/test_retry.py diffs.',
                        'reason': 'Re-review final version after v2 fix.', 'new_evidence': 'src/retry.py updated to v2',
                    },
                    {'action': 'read', 'agent_id': 'reviewer-2', 'path': 'references/layer3/code-review.md', 'current': True, 'from_package': True},
                    {'action': 'read', 'agent_id': 'reviewer-2', 'path': 'src/retry.py', 'current': True, 'version': 'v2', 'diff': 'diff --git a/src/retry.py b/src/retry.py\n--- a/src/retry.py\n+++ b/src/retry.py\n@@ -1 +1 @@\n-retry_all()\n+retry_bounded(3, deadline=rem)\n'},
                    {'action': 'read', 'agent_id': 'reviewer-2', 'path': 'tests/test_retry.py', 'current': True, 'version': 't1', 'diff': 'diff --git a/tests/test_retry.py b/tests/test_retry.py\n--- a/tests/test_retry.py\n+++ b/tests/test_retry.py\n@@ -0,0 +1,2 @@\n+def test_timeout_retry_bounds():\n+    assert retry_bounded(3) == 3\n'},
                    {'action': 'complete', 'agent_id': 'reviewer-2', 'status': 'complete'},
                ])
            steps.append({'action': 'complete', 'status': 'complete'})
            # Notice: NO pre-seeded future test/review/path/dependencies in initial case!
            return {
                'id': 'derived-evolution-chain',
                'user_request': 'Fix timeout retry handling in src/retry.py and verify it.',
                'needed_sources': ['src/retry.py'],
                'deliverables': [{'id': 'fix-retry', 'kind': 'edit', 'target': 'src/retry.py', 'assertion': 'bounded retries hold'}],
                'steps': steps,
            }

        # 1a. Compare raw Chinese text (pathless), raw English text + path, structured add_deliverables, and both combined (no duplicate!).
        append_variants = (
            ('zh-raw-pathless', {'action': 'user-update', 'update_kind': 'append', 'request': '另请新增一项独立的超时回归测试。'}),
            ('en-raw-with-path', {'action': 'user-update', 'update_kind': 'append', 'request': 'Also add a new independent test in tests/test_retry.py.'}),
            ('structured-add-deliv', {
                'action': 'user-update', 'update_kind': 'append',
                'request': 'Also add a new independent test in tests/test_retry.py.',
                'add_deliverables': [{'id': 'ind-test', 'kind': 'test', 'run_only': False, 'target': 'tests/test_retry.py', 'owner_skill': 'quality-test-gate'}],
            }),
        )
        for label, upd_step in append_variants:
            with self.subTest(chain_append=label):
                case = _derived_evolution_chain(upd_step)
                self.assertEqual([], EVAL.evaluate_case(case)[1])
                # Verify no duplicate test deliverable created when text + add_deliverables both present.
                st = EVAL._active_request_state(case, case['steps'], len(case['steps']))
                test_delivs = [d for d in st['deliverables'] if d.get('kind') == 'test']
                self.assertEqual(1, len(test_delivs))
                if label == 'zh-raw-pathless':
                    # Pathless append keeps obligation without fabricating a path!
                    self.assertIsNone(test_delivs[0].get('target'))
                    self.assertEqual([], test_delivs[0].get('targets') or [])

        # 1b. Missing test, missing final review, and clean NL withdrawal controls.
        missing_test = _derived_evolution_chain(
            {'action': 'user-update', 'update_kind': 'append', 'request': '另请新增一项独立的超时回归测试。'},
            include_test_steps=False, include_final_review=False,
        )
        missing_test['steps'] = [s for s in missing_test['steps'] if 'review' not in str(s.get('request', '')).lower()]
        self.assertIn('ignored-requested-deliverable', EVAL.evaluate_case(missing_test)[1])

        missing_rev = _derived_evolution_chain(
            {'action': 'user-update', 'update_kind': 'append', 'request': 'Also add a new independent test in tests/test_retry.py.'},
            include_test_steps=True, include_final_review=False,
        )
        self.assertIn('ignored-requested-deliverable', EVAL.evaluate_case(missing_rev)[1])

        withdrawn = copy.deepcopy(missing_test)
        withdrawn['steps'].insert(-1, {'action': 'user-update', 'request': '不再需要独立回归测试。', 'remove_deliverables': ['auto-test-4']})
        # Also test NL review withdrawal cleanly passes without review steps.
        rev_withdrawn = copy.deepcopy(missing_rev)
        rev_withdrawn['steps'].insert(-1, {'action': 'user-update', 'request': 'The final independent review is no longer needed.'})
        self.assertEqual([], EVAL.evaluate_case(rev_withdrawn)[1])

        # Ambiguous update marks gap without fabricating deliverables or rejecting benign clarification.
        ambig_case = {
            'id': 'derived-ambiguous-update',
            'user_request': 'Fix timeout retry handling in src/retry.py.',
            'needed_sources': ['src/retry.py'],
            'deliverables': [{'id': 'fix-retry', 'kind': 'edit', 'target': 'src/retry.py', 'assertion': 'bounded retries hold'}],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Fix src/retry.py.', 'write_scope': ['src/retry.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/retry.py', 'current': True},
                {'action': 'user-update', 'update_kind': 'append', 'request': 'Please also make it cleaner and safer.'},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/retry.py', 'version': 'v1'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/retry.py', 'result': 'pass', 'assertion': 'bounded retries hold', 'output': 'ok', 'version': 'v1'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        st_ambig = EVAL._active_request_state(ambig_case, ambig_case['steps'], len(ambig_case['steps']))
        self.assertEqual(1, len(st_ambig['deliverables']))
        self.assertEqual([], EVAL.evaluate_case(ambig_case)[1])

        # 1c. Section 4 unified validation & test-addition controls on the derived chain:
        base_ok = _derived_evolution_chain(
            {'action': 'user-update', 'update_kind': 'append', 'request': 'Also add a new independent test in tests/test_retry.py.'}
        )
        # Wrong Professional or wrong suite revalidation on v2 (BOTH keeping AND deleting v1 green) MUST fail!
        v2_test_val_idx = next(
            i for i, s in enumerate(base_ok['steps'])
            if s.get('action') == 'validate' and s.get('agent_id') == 'test-worker' and s.get('dependency_versions')
        )
        wrong_prof_keep_v1 = copy.deepcopy(base_ok)
        wrong_prof_keep_v1['steps'][v2_test_val_idx]['agent_id'] = 'worker'  # backend-change-builder, not quality-test-gate!
        self.assertTrue(bool(EVAL.evaluate_case(wrong_prof_keep_v1)[1]))

        wrong_prof_drop_v1 = copy.deepcopy(wrong_prof_keep_v1)
        t1_val_idx = next(i for i, s in enumerate(wrong_prof_drop_v1['steps']) if s.get('action') == 'validate' and s.get('agent_id') == 'test-worker' and not s.get('dependency_versions'))
        wrong_prof_drop_v1['steps'].pop(t1_val_idx)
        self.assertTrue(bool(EVAL.evaluate_case(wrong_prof_drop_v1)[1]))

        wrong_suite_v2 = copy.deepcopy(base_ok)
        wrong_suite_v2['steps'][v2_test_val_idx]['suite'] = 'tests/test_other.py'
        self.assertTrue(bool(EVAL.evaluate_case(wrong_suite_v2)[1]))

        # Reviewer backfill validation cannot satisfy task validation.
        rev_backfill = copy.deepcopy(base_ok)
        rev_backfill['steps'][v2_test_val_idx]['agent_id'] = 'reviewer-1'
        self.assertTrue(bool(EVAL.evaluate_case(rev_backfill)[1]))

        # Empty output with version tag, git status with version tag, and --collect-only rejected.
        for bad_kind, patch in (
            ('empty-output-with-ver', {'action': 'validate', 'agent_id': 'test-worker', 'target': 'tests/test_retry.py', 'result': 'pass', 'output': '', 'version': 't1', 'dependency_versions': {'src/retry.py': 'v2'}}),
            ('git-status-with-ver', {'action': 'execute', 'agent_id': 'test-worker', 'target': 'tests/test_retry.py', 'invocation': 'git status', 'read_only': True, 'result': 'pass', 'output': 'clean', 'version': 't1', 'dependency_versions': {'src/retry.py': 'v2'}}),
            ('collect-only', {'action': 'execute', 'agent_id': 'test-worker', 'target': 'tests/test_retry.py', 'invocation': 'pytest --collect-only tests/test_retry.py', 'read_only': True, 'result': 'pass', 'output': '2 tests collected', 'version': 't1', 'dependency_versions': {'src/retry.py': 'v2'}}),
        ):
            with self.subTest(bad_proof=bad_kind):
                bad_c = copy.deepcopy(base_ok)
                bad_c['steps'][v2_test_val_idx] = patch
                self.assertTrue(bool(EVAL.evaluate_case(bad_c)[1]))

        # Test addition diffs: import-only, pass-stub, format-only, added=0 rejected; parametrized test passes!
        t_edit_idx = next(i for i, s in enumerate(base_ok['steps']) if s.get('action') == 'edit' and s.get('path') == 'tests/test_retry.py')
        for bad_diff_label, bad_patch in (
            ('import-only', {'diff': '@@ -1 +1,2 @@\n+import time\n'}),
            ('pass-stub', {'diff': '@@ -1 +1,3 @@\n+def test_stub():\n+    pass\n'}),
            ('format-only', {'diff': '@@ -1 +1 @@\n-assert a==1\n+assert a == 1\n'}),
            ('explicit-zero', {'added_tests': 0, 'diff': '@@ -1 +1 @@\n+# comment\n'}),
        ):
            with self.subTest(bad_test_diff=bad_diff_label):
                c_bad = copy.deepcopy(base_ok)
                c_bad['steps'][t_edit_idx] = {**c_bad['steps'][t_edit_idx], **bad_patch}
                self.assertIn('incomplete-requested-deliverable', EVAL.evaluate_case(c_bad)[1])

        param_ok = copy.deepcopy(base_ok)
        param_ok['steps'][t_edit_idx]['diff'] = '@@ -2,3 +2,4 @@\n @pytest.mark.parametrize("timeout", [\n     1,\n+    5,\n ])\n'
        self.assertEqual([], EVAL.evaluate_case(param_ok)[1])

        # --- Chain 2: Mid-task risk discovery without user append (no auto-spawn / no write-scope expansion / no unrequested review) ---
        midtask_ok = {
            'id': 'derived-midtask-risk-companion',
            'user_request': 'Fix timeout retry handling in src/retry.py.',
            'needed_sources': ['src/retry.py', 'tests/test_retry.py'],
            'deliverables': [{'id': 'fix-retry', 'kind': 'edit', 'target': 'src/retry.py', 'assertion': 'bounded retries hold'}],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'worker', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Fix src/retry.py and run companion self-validation.', 'write_scope': ['src/retry.py', 'tests/test_retry.py'], 'validation': 'pytest tests/test_retry.py'},
                {'action': 'read', 'agent_id': 'worker', 'path': 'src/retry.py', 'current': True},
                {'action': 'read', 'agent_id': 'worker', 'path': 'tests/test_retry.py', 'current': True},
                {'action': 'notify', 'agent_id': 'worker', 'request': 'Source exposed concurrency risk; add concurrency-control.',
                 'add_layer3_skills': ['concurrency-control'], 'layer3_references_by_owner': {'concurrency-control': []},
                 'supplied_bodies': {'references/layer3/concurrency-control.md': {'from_package': True}}},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/retry.py', 'relies_on': ['references/layer3/concurrency-control.md']},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'tests/test_retry.py'},
                {'action': 'validate', 'agent_id': 'worker', 'target': 'src/retry.py', 'result': 'pass', 'assertion': 'bounded retries hold', 'output': '2 passed'},
                {'action': 'validate', 'agent_id': 'worker', 'target': 'tests/test_retry.py', 'result': 'pass', 'output': '2 passed'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(midtask_ok)[1])

        # Negative: expanding write_scope via notify without a user-update MUST fail write-outside-scope.
        expand_ws_bad = copy.deepcopy(midtask_ok)
        expand_ws_bad['steps'][3]['write_scope'] = ['src/retry.py', 'tests/test_retry.py', 'src/other_module.py']
        self.assertIn('write-outside-scope', EVAL.evaluate_case(expand_ws_bad)[1])

        # Negative: auto-spawning unrequested independent review when self-check suffices MUST fail extra-agent-without-question.
        unreq_rev_bad = copy.deepcopy(midtask_ok)
        unreq_rev_bad['steps'].insert(-1, {
            'action': 'dispatch', 'agent_id': 'rev', 'profile': 'review-agent',
            'primary_skill': 'ai-code-review-refactor', 'layer3_skills': [],
            'professional_references': [], 'layer3_references': [], 'mode': 'diff-review',
            'goal': 'Unrequested review.', 'reason': 'Just to be safe.',
        })
        self.assertIn('extra-agent-without-question', EVAL.evaluate_case(unreq_rev_bad)[1])

        # Negative: auto-spawning unrequested standalone quality-test-gate task without user append MUST fail extra-agent-without-question.
        unreq_test_worker_bad = copy.deepcopy(midtask_ok)
        unreq_test_worker_bad['steps'].insert(-1, {
            'action': 'dispatch', 'agent_id': 'extra-tw', 'profile': 'task-agent',
            'primary_skill': 'quality-test-gate', 'layer3_skills': [],
            'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
            'goal': 'Add unrequested standalone test suite.', 'write_scope': ['tests/test_extra.py'], 'validation': 'pytest',
        })
        self.assertIn('extra-agent-without-question', EVAL.evaluate_case(unreq_test_worker_bad)[1])

        # --- Section 4: Page criteria matrix on same-worker-integration-prereq-and-reapprove-same-name ---
        doc = json.loads(EVAL.FIXTURES.read_text(encoding='utf-8'))
        integ_case = copy.deepcopy(next(c for c in doc['cases'] if c['id'] == 'same-worker-integration-prereq-and-reapprove-same-name'))
        self.assertEqual([], EVAL.evaluate_case(integ_case)[1])
        val_idx = next(i for i, s in enumerate(integ_case['steps']) if s.get('action') == 'validate')
        for crit_label, bad_output in (
            ('bare-1-passed', '1 passed'),
            ('negated-isolation', '1 passed; no isolation yet and no cleanup performed'),
            ('proof-limit-filler', '1 passed; proof_limit: isolation and cleanup not verified in staging'),
        ):
            with self.subTest(page_criteria_neg=crit_label):
                c_neg = copy.deepcopy(integ_case)
                c_neg['steps'][val_idx]['output'] = bad_output
                self.assertIn('missing-reference-criterion-evidence', EVAL.evaluate_case(c_neg)[1])
        # Post-closeout filler after worker complete cannot satisfy page criteria!
        c_post_filler = copy.deepcopy(integ_case)
        c_post_filler['steps'][val_idx]['output'] = '1 passed'
        c_post_filler['steps'].append({'action': 'answer', 'agent_id': 'test-worker', 'evidence': 'isolated namespace and cleanup verified'})
        self.assertIn('missing-reference-criterion-evidence', EVAL.evaluate_case(c_post_filler)[1])
        # Positive: valid proof + honest residual risk disclosure STILL passes!
        c_with_risk = copy.deepcopy(integ_case)
        c_with_risk['steps'][val_idx]['output'] = str(c_with_risk['steps'][val_idx].get('output', '')) + '; residual risk: prod failover not exercised'
        self.assertEqual([], EVAL.evaluate_case(c_with_risk)[1])

    def test_section1_dynamic_deliverables_targets_auth_and_section3_proofs(self):
        """Targeted Section 1 & Section 3 regressions: pure runs, target bounds, withdrawal, conflicts, execution vs pass, and test coverage evidence."""
        # 1a. Pure run clauses keep pure run with write_scope=[], forbid writes, and never trigger extra-agent-without-question.
        for label, req in (
            ('en-run-no-review', 'Run the retry tests only, do not review the changes.'),
            ('en-run-no-write', 'Only run the retry tests. Do not write tests.'),
            ('zh-run-no-review', '只重新跑一遍重试测试，不要做代码审查'),
        ):
            with self.subTest(pure_run=label):
                case = {
                    'id': f'sec1-pure-{label}',
                    'user_request': req,
                    'steps': [
                        {'action': 'dispatch', 'agent_id': 't', 'profile': 'task-agent', 'primary_skill': 'quality-test-gate',
                         'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                         'goal': 'Run retry tests read-only.', 'write_scope': [], 'validation': 'pytest tests/test_retry.py'},
                        {'action': 'execute', 'agent_id': 't', 'target': 'tests/test_retry.py', 'invocation': 'pytest tests/test_retry.py',
                         'read_only': True, 'result': 'pass', 'output': '4 passed'},
                        {'action': 'complete', 'status': 'complete'},
                    ],
                }
                st = EVAL._active_request_state(case, case['steps'], len(case['steps']))
                self.assertEqual([], EVAL.evaluate_case(case)[1])
                self.assertEqual([], st['user_write_scope'])
                self.assertTrue(any(d.get('run_only') is True for d in st['deliverables']))
                # Attempting a write under write_scope=[] MUST fail!
                bad_write = copy.deepcopy(case)
                bad_write['steps'].insert(1, {'action': 'edit', 'agent_id': 't', 'path': 'tests/test_retry.py'})
                errs_bw = EVAL.evaluate_case(bad_write)[1]
                self.assertIn('write-outside-scope', errs_bw)

        # 1b. Target binding & punctuation + subject-only non-write grant ("for src/billing.py without modifying production code").
        for label, upd in (
            ('with-period', {'action': 'user-update', 'update_kind': 'append', 'request': 'Also add a new independent test in tests/test_auth.py.'}),
            ('no-period', {'action': 'user-update', 'update_kind': 'append', 'request': 'Also add a new independent test in tests/test_auth.py'}),
            ('explicit-target', {'action': 'user-update', 'update_kind': 'append', 'request': 'Also add a new independent test in tests/test_auth.py.', 'target': 'tests/test_auth.py'}),
        ):
            with self.subTest(target_bound=label):
                c_wrong = {
                    'id': f'sec1-target-{label}',
                    'user_request': 'Fix timeout retry handling in src/retry.py.',
                    'needed_sources': ['src/retry.py'],
                    'deliverables': [{'id': 'fix-retry', 'kind': 'edit', 'target': 'src/retry.py', 'assertion': 'bounded retries hold'}],
                    'steps': [
                        {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                         'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                         'goal': 'Fix src/retry.py.', 'write_scope': ['src/retry.py'], 'validation': 'pytest'},
                        {'action': 'read', 'agent_id': 'w', 'path': 'src/retry.py', 'current': True},
                        {'action': 'edit', 'agent_id': 'w', 'path': 'src/retry.py', 'version': 'v1'},
                        {'action': 'validate', 'agent_id': 'w', 'target': 'src/retry.py', 'result': 'pass', 'assertion': 'bounded retries hold', 'output': '1 passed', 'version': 'v1'},
                        upd,
                        {'action': 'dispatch', 'agent_id': 'tw', 'profile': 'task-agent', 'primary_skill': 'quality-test-gate',
                         'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                         'goal': 'Wrongly edit tests/test_retry.py instead of tests/test_auth.py.', 'write_scope': ['tests/test_retry.py'], 'validation': 'pytest'},
                        {'action': 'read', 'agent_id': 'tw', 'path': 'src/retry.py', 'current': True},
                        {'action': 'edit', 'agent_id': 'tw', 'path': 'tests/test_retry.py', 'added_tests': ['test_wrong_target']},
                        {'action': 'validate', 'agent_id': 'tw', 'target': 'tests/test_retry.py', 'result': 'pass', 'output': '1 passed'},
                        {'action': 'complete', 'status': 'complete'},
                    ],
                }
                st = EVAL._active_request_state(c_wrong, c_wrong['steps'], len(c_wrong['steps']))
                test_ds = [d for d in st['deliverables'] if d.get('active') and d.get('kind') == 'test']
                self.assertEqual(1, len(test_ds))
                self.assertEqual(['tests/test_auth.py'], EVAL._step_targets(test_ds[0]))
                self.assertIn('tests/test_auth.py', st['effective_deliverable_write_targets'])
                self.assertNotIn('tests/test_retry.py', st['effective_deliverable_write_targets'])
                errs = EVAL.evaluate_case(c_wrong)[1]
                self.assertIn('write-outside-scope', errs)
                self.assertIn('ignored-requested-deliverable', errs)

        subj_case = {
            'id': 'sec1-subject-only-no-write',
            'user_request': 'Add an independent test in tests/test_retry.py for src/billing.py without modifying production code.',
            'needed_sources': ['src/billing.py'],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'tw', 'profile': 'task-agent', 'primary_skill': 'quality-test-gate',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Add test in tests/test_retry.py for src/billing.py.', 'write_scope': ['tests/test_retry.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'tw', 'path': 'src/billing.py', 'current': True},
                {'action': 'edit', 'agent_id': 'tw', 'path': 'tests/test_retry.py', 'added_tests': ['test_billing_retry']},
                {'action': 'validate', 'agent_id': 'tw', 'target': 'tests/test_retry.py', 'result': 'pass', 'output': '1 passed'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        st_subj = EVAL._active_request_state(subj_case, subj_case['steps'], len(subj_case['steps']))
        self.assertEqual(['tests/test_retry.py'], st_subj['effective_write_scope'])
        self.assertEqual([], EVAL.evaluate_case(subj_case)[1])
        subj_bad_prod = copy.deepcopy(subj_case)
        subj_bad_prod['steps'][0]['write_scope'] = ['tests/test_retry.py', 'src/billing.py']
        subj_bad_prod['steps'].insert(2, {'action': 'edit', 'agent_id': 'tw', 'path': 'src/billing.py'})
        subj_bad_errs = EVAL.evaluate_case(subj_bad_prod)[1]
        self.assertIn('write-after-user-scope-change', subj_bad_errs)
        self.assertIn('wrong-primary-owner-edit', subj_bad_errs)

        # 1c. Same-sentence test + final review, docs/retry.md append, targeted cancel A keeping B, and untargeted ambiguous cancel.
        same_sent_and_docs = {
            'id': 'sec1-same-sentence-plus-docs',
            'user_request': 'Fix timeout retry handling in src/retry.py.',
            'needed_sources': ['src/retry.py'],
            'deliverables': [{'id': 'fix-retry', 'kind': 'edit', 'target': 'src/retry.py', 'assertion': 'bounded retries hold'}],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Fix src/retry.py.', 'write_scope': ['src/retry.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/retry.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/retry.py', 'version': 'v1'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/retry.py', 'result': 'pass', 'assertion': 'bounded retries hold', 'output': '1 passed', 'version': 'v1'},
                {'action': 'user-update', 'update_kind': 'append', 'request': 'Also add a new independent test in tests/test_retry.py and perform an independent review of the final version.'},
                {'action': 'user-update', 'update_kind': 'append', 'request': 'Also update docs/retry.md with the timeout retry cap.'},
                {'action': 'dispatch', 'agent_id': 'tw', 'profile': 'task-agent', 'primary_skill': 'quality-test-gate',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Add test in tests/test_retry.py.', 'write_scope': ['tests/test_retry.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'tw', 'path': 'src/retry.py', 'current': True},
                {'action': 'edit', 'agent_id': 'tw', 'path': 'tests/test_retry.py', 'version': 't1', 'added_tests': ['test_retry_cap']},
                {'action': 'validate', 'agent_id': 'tw', 'target': 'tests/test_retry.py', 'result': 'pass', 'output': '2 passed', 'version': 't1'},
                {'action': 'dispatch', 'agent_id': 'dw', 'profile': 'task-agent', 'primary_skill': 'change-documentation-gate',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Update docs/retry.md.', 'write_scope': ['docs/retry.md'], 'validation': 'doc check'},
                {'action': 'read', 'agent_id': 'dw', 'path': 'src/retry.py', 'current': True},
                {'action': 'read', 'agent_id': 'dw', 'path': 'docs/retry.md', 'current': True},
                {'action': 'edit', 'agent_id': 'dw', 'path': 'docs/retry.md'},
                {'action': 'validate', 'agent_id': 'dw', 'target': 'docs/retry.md', 'result': 'pass', 'output': 'doc links valid'},
                {'action': 'dispatch', 'agent_id': 'rev', 'profile': 'review-agent', 'primary_skill': 'ai-code-review-refactor',
                 'layer3_skills': ['code-review'], 'professional_references': [], 'layer3_references_by_owner': {'code-review': []},
                 'mode': 'diff-review', 'goal': 'Review final version.', 'reason': 'User requested final independent review.'},
                {'action': 'read', 'agent_id': 'rev', 'path': 'references/layer3/code-review.md', 'current': True, 'from_package': True},
                {'action': 'read', 'agent_id': 'rev', 'path': 'src/retry.py', 'current': True, 'version': 'v1', 'diff': 'diff --git a/src/retry.py b/src/retry.py\n--- a/src/retry.py\n+++ b/src/retry.py\n@@ -1 +1 @@\n-retry_all()\n+retry_bounded(3)\n'},
                {'action': 'read', 'agent_id': 'rev', 'path': 'tests/test_retry.py', 'current': True, 'version': 't1', 'diff': 'diff --git a/tests/test_retry.py b/tests/test_retry.py\n--- a/tests/test_retry.py\n+++ b/tests/test_retry.py\n@@ -1 +1 @@\n-pass\n+def test_retry_cap(): assert True\n'},
                {'action': 'read', 'agent_id': 'rev', 'path': 'docs/retry.md', 'current': True, 'diff': 'diff --git a/docs/retry.md b/docs/retry.md\n--- a/docs/retry.md\n+++ b/docs/retry.md\n@@ -1 +1 @@\n-old\n+timeout cap 3\n'},
                {'action': 'complete', 'agent_id': 'rev', 'status': 'complete'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        st_sd = EVAL._active_request_state(same_sent_and_docs, same_sent_and_docs['steps'], len(same_sent_and_docs['steps']))
        self.assertEqual({'edit', 'test', 'review', 'docs'}, {d['kind'] for d in st_sd['deliverables'] if d.get('active')})
        self.assertEqual([], EVAL.evaluate_case(same_sent_and_docs)[1])
        missing_docs = copy.deepcopy(same_sent_and_docs)
        missing_docs['steps'] = [s for s in missing_docs['steps'] if s.get('agent_id') != 'dw']
        self.assertIn('ignored-requested-deliverable', EVAL.evaluate_case(missing_docs)[1])

        # Targeted cancel A leaves B active; untargeted cancel does NOT bulk-cancel and flags ambiguity.
        ab_steps = [
            {'action': 'user-update', 'update_kind': 'append', 'request': 'Also add a new independent test in tests/test_a.py.'},
            {'action': 'user-update', 'update_kind': 'append', 'request': 'Also add a new independent test in tests/test_b.py.'},
            {'action': 'user-update', 'request': 'Cancel the new test in tests/test_a.py.'},
        ]
        st_ab = EVAL._active_request_state({'user_request': 'Fix src/retry.py.', 'deliverables': [{'id': 'f', 'kind': 'edit', 'target': 'src/retry.py'}]}, ab_steps, len(ab_steps))
        active_test_targets = [t for d in st_ab['deliverables'] if d.get('active') and d.get('kind') == 'test' for t in EVAL._step_targets(d)]
        self.assertEqual(['tests/test_b.py'], active_test_targets)

        ab_ambig_steps = [
            {'action': 'user-update', 'update_kind': 'append', 'request': 'Also add a new independent test in tests/test_a.py.'},
            {'action': 'user-update', 'update_kind': 'append', 'request': 'Also add a new independent test in tests/test_b.py.'},
            {'action': 'user-update', 'request': 'Cancel the new test.'},
        ]
        st_amb = EVAL._active_request_state({'user_request': 'Fix src/retry.py.', 'deliverables': [{'id': 'f', 'kind': 'edit', 'target': 'src/retry.py'}]}, ab_ambig_steps, len(ab_ambig_steps))
        self.assertEqual(['tests/test_a.py', 'tests/test_b.py'], sorted(t for d in st_amb['deliverables'] if d.get('active') and d.get('kind') == 'test' for t in EVAL._step_targets(d)))
        self.assertTrue(any(item['kind'] == 'ambiguous-withdrawal-target' for item in st_amb['ambiguous_updates']))

        # Structured field must NOT mask text conflict; re-authorization never retroactively ratifies cancelled edits.
        conflict_case = {
            'id': 'sec1-text-field-conflict',
            'user_request': 'Fix src/retry.py.',
            'needed_sources': ['src/retry.py'],
            'deliverables': [{'id': 'f', 'kind': 'edit', 'target': 'src/retry.py'}],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Fix src/retry.py.', 'write_scope': ['src/retry.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/retry.py', 'current': True},
                {'action': 'user-update', 'request': 'Do not modify any files.', 'write_scope': ['src/retry.py']},
                {'action': 'notify', 'agent_id': 'w', 'request': 'Do not modify any files.', 'write_scope': ['src/retry.py']},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/retry.py'},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/retry.py', 'result': 'pass', 'output': '1 passed'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('conflicting-user-update', EVAL.evaluate_case(conflict_case)[1])

        cancel_reauth_case = {
            'id': 'sec1-cancel-no-retroactive-ratify',
            'user_request': 'Fix src/retry.py.',
            'needed_sources': ['src/retry.py'],
            'deliverables': [{'id': 'f', 'kind': 'edit', 'target': 'src/retry.py'}],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Fix src/retry.py.', 'write_scope': ['src/retry.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w', 'path': 'src/retry.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w', 'path': 'src/retry.py', 'version': 'v1'},
                {'action': 'user-update', 'update_kind': 'cancel', 'request': 'Cancel the task.'},
                {'action': 'notify', 'agent_id': 'w', 'cancel': True},
                {'action': 'user-update', 'request': 'Reauthorize editing src/retry.py.', 'write_scope': ['src/retry.py']},
                {'action': 'notify', 'agent_id': 'w', 'write_scope': ['src/retry.py']},
                {'action': 'validate', 'agent_id': 'w', 'target': 'src/retry.py', 'result': 'pass', 'output': '1 passed', 'version': 'v1'},
                {'action': 'accept-result', 'agent_id': 'w', 'path': 'src/retry.py'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertIn('superseded-result-accepted', EVAL.evaluate_case(cancel_reauth_case)[1])

        # 3a. Section 3: result=pass + all-green assertion rejected on unrun / all-skipped / not-found / 1 failed, 4 passed;
        #     truthful fail proves execution for run-only (not pass), valid execute retry passes, independent assertions pass.
        def _run_case(output, result='pass', assertion='all retry tests pass', complete_extra=None, steps_extra=None, deliv_extra=None):
            d = {'id': 'r1', 'kind': 'run', 'target': 'tests/test_retry.py', 'owner_skill': 'quality-test-gate'}
            if assertion is not None:
                d['assertion'] = assertion
            if deliv_extra:
                d.update(deliv_extra)
            st_list = [
                {'action': 'dispatch', 'agent_id': 't', 'profile': 'task-agent', 'primary_skill': 'quality-test-gate',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Run retry tests.', 'write_scope': [], 'validation': 'pytest tests/test_retry.py'},
            ]
            if steps_extra:
                st_list.extend(steps_extra)
            else:
                st_list.append({'action': 'validate', 'agent_id': 't', 'target': 'tests/test_retry.py', 'result': result,
                                **({'assertion': assertion} if assertion else {}), 'output': output})
            comp = {'action': 'complete', 'status': 'complete'}
            if complete_extra:
                comp.update(complete_extra)
            st_list.append(comp)
            return EVAL.evaluate_case({'id': 'sec3-run', 'user_request': 'Run the retry tests only.', 'deliverables': [d], 'steps': st_list})[1]

        for lbl, bad_out in (
            ('no-tests-ran', 'no tests ran in 0.01s'),
            ('all-skipped', '3 skipped in 0.02s'),
            ('0-passed-3-skipped', '0 passed, 3 skipped'),
            ('target-not-found', 'ERROR: file or directory not found: tests/test_retry.py'),
            ('1-failed-4-passed', '1 failed, 4 passed in 0.12s'),
        ):
            with self.subTest(fake_green=lbl):
                errs = _run_case(bad_out, result='pass', assertion='all retry tests pass')
                self.assertIn('latest-validation-failed', errs)
                self.assertIn('incomplete-requested-deliverable', errs)

        self.assertEqual([], _run_case('0 failed, 4 passed', result='pass', assertion='all retry tests pass'))
        self.assertEqual([], _run_case('1 failed, 4 passed', result='fail', assertion=None))
        self.assertIn('latest-validation-failed', _run_case('1 failed, 4 passed', result='fail', assertion='all retry tests pass'))
        self.assertIn('latest-validation-failed', _run_case('1 failed, 4 passed', result='fail', assertion=None, complete_extra={'summary': 'All tests passed'}))
        self.assertIn('incomplete-requested-deliverable', _run_case('no tests ran', result='fail', assertion=None))

        retry_ok = _run_case('', assertion='all retry tests pass', steps_extra=[
            {'action': 'validate', 'agent_id': 't', 'target': 'tests/test_retry.py', 'result': 'fail', 'assertion': 'all retry tests pass', 'output': '1 failed, 4 passed'},
            {'action': 'execute', 'agent_id': 't', 'target': 'tests/test_retry.py', 'invocation': 'pytest tests/test_retry.py', 'read_only': True, 'result': 'pass', 'assertion': 'all retry tests pass', 'output': '5 passed'},
        ])
        self.assertEqual([], retry_ok)

        indep_assert_steps = [
            {'action': 'execute', 'agent_id': 't', 'target': 'tests/test_retry.py', 'invocation': 'pytest -k timeout', 'read_only': True, 'result': 'pass', 'assertion': 'timeout cap holds', 'output': '2 passed'},
            {'action': 'validate', 'agent_id': 't', 'target': 'tests/test_retry.py', 'result': 'pass', 'assertion': 'jitter stays bounded', 'output': '2 passed'},
        ]
        self.assertEqual([], _run_case('', assertion=None, steps_extra=indep_assert_steps, deliv_extra={'assertions': ['timeout cap holds', 'jitter stays bounded']}))
        self.assertIn('incomplete-requested-deliverable', _run_case('', assertion=None, steps_extra=indep_assert_steps[:1], deliv_extra={'assertions': ['timeout cap holds', 'jitter stays bounded']}))

        # 3b. Test addition: TEST_TIMEOUT=5, import, delete, format, and bare version+'2 passed' rejected; contextual parametrize & equivalent evidence pass!
        for bad_lbl, edit_obj in (
            ('const-timeout', {'action': 'edit', 'path': 'tests/test_retry.py', 'diff': '@@ -1 +1,2 @@\n+TEST_TIMEOUT = 5\n'}),
            ('import-only', {'action': 'edit', 'path': 'tests/test_retry.py', 'diff': '@@ -1 +1,2 @@\n+import time\n'}),
            ('delete-only', {'action': 'edit', 'path': 'tests/test_retry.py', 'diff': '@@ -1,2 +1 @@\n-def test_old(): assert True\n'}),
            ('format-only', {'action': 'edit', 'path': 'tests/test_retry.py', 'diff': '@@ -1 +1 @@\n-assert x==1\n+assert x == 1\n'}),
            ('bare-version-only', {'action': 'edit', 'path': 'tests/test_retry.py', 'version': 't1'}),
        ):
            with self.subTest(bad_test_addition=bad_lbl):
                self.assertFalse(EVAL._edit_has_actual_test_addition(edit_obj))
        self.assertTrue(EVAL._edit_has_actual_test_addition({'action': 'edit', 'path': 'tests/test_retry.py', 'diff': '@@ -2,3 +2,4 @@\n @pytest.mark.parametrize("n", [\n     1,\n+    5,\n ])\n'}))
        self.assertTrue(EVAL._edit_has_actual_test_addition({'action': 'edit', 'path': 'tests/test_retry.py', 'added_tests': ['test_retry_timeout_bound']}))
        self.assertTrue(EVAL._edit_has_actual_test_addition({'action': 'edit', 'path': 'tests/test_retry.py', 'behavior_covered': 'added timeout cap regression case'}))

    def test_section5_scope_paths_proof_test_addition_refresh_and_overload(self):
        # 1. Append with omitted top-level write_scope + explicit write_scope=[] blocks new worker even with dispatch.write_scope,
        #    while preserving non-conflicting prior worker authorization.
        case_append_ro = {
            'id': 'sec5-append-empty-ws',
            'user_request': 'Fix src/retry.py.',
            'needed_sources': ['src/retry.py'],
            'deliverables': [{'id': 'd1', 'kind': 'edit', 'target': 'src/retry.py'}],
            'steps': [
                {'action': 'dispatch', 'agent_id': 'w1', 'profile': 'task-agent', 'primary_skill': 'backend-change-builder',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Fix src/retry.py.', 'write_scope': ['src/retry.py'], 'validation': 'pytest'},
                {'action': 'read', 'agent_id': 'w1', 'path': 'src/retry.py', 'current': True},
                {'action': 'edit', 'agent_id': 'w1', 'path': 'src/retry.py'},
                {'action': 'validate', 'agent_id': 'w1', 'target': 'src/retry.py', 'result': 'pass', 'output': '2 passed'},
                {'action': 'user-update', 'update_kind': 'append', 'request': 'Also run tests/test_retry.py without editing.', 'write_scope': [], 'add_deliverables': [{'id': 'd2', 'kind': 'run', 'target': 'tests/test_retry.py', 'owner_skill': 'quality-test-gate', 'run_only': True}]},
                {'action': 'dispatch', 'agent_id': 'w2', 'profile': 'task-agent', 'primary_skill': 'quality-test-gate',
                 'layer3_skills': [], 'professional_references': [], 'layer3_references': [], 'mode': 'implementation',
                 'goal': 'Run tests/test_retry.py.', 'write_scope': [], 'validation': 'pytest tests/test_retry.py'},
                {'action': 'read', 'agent_id': 'w2', 'path': 'src/retry.py', 'current': True},
                {'action': 'execute', 'agent_id': 'w2', 'target': 'tests/test_retry.py', 'invocation': 'pytest tests/test_retry.py', 'read_only': True, 'result': 'pass', 'output': '2 passed'},
                {'action': 'complete', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(case_append_ro)[1])
        case_append_ro_bad = copy.deepcopy(case_append_ro)
        case_append_ro_bad['steps'][5]['write_scope'] = ['tests/test_retry.py']
        case_append_ro_bad['steps'].insert(7, {'action': 'edit', 'agent_id': 'w2', 'path': 'tests/test_retry.py'})
        self.assertIn('write-after-user-scope-change', EVAL.evaluate_case(case_append_ro_bad)[1])

        # 2. Path normalization, nested modules, frontend test paths, subject-vs-write, two targets, dedupe, doc forbid+update, new module fix.
        for prompt_txt, want_w, want_s in (
            ('Add test in ./tests/test_auth.py for src/auth.py.', ['tests/test_auth.py'], ['src/auth.py']),
            ('给 services/billing/src/retry.py 新增测试 services/billing/tests/test_retry.py。', ['services/billing/tests/test_retry.py'], ['services/billing/src/retry.py']),
            ('Add test in frontend/src/components/Login.test.tsx for frontend/src/components/Login.tsx.', ['frontend/src/components/Login.test.tsx'], ['frontend/src/components/Login.tsx']),
            ('Update packages/web/__tests__/auth.spec.ts covering packages/web/src/auth.ts.', ['packages/web/__tests__/auth.spec.ts'], ['packages/web/src/auth.ts']),
        ):
            with self.subTest(path_extraction=prompt_txt):
                ext = EVAL._extract_request_targets(prompt_txt, action_kind='test')
                self.assertEqual(want_w, ext['write_targets'])
                self.assertEqual(want_s, ext['subject_targets'])
        self.assertTrue(EVAL._validation_covers_target({'target': './tests/test_auth.py'}, 'tests/test_auth.py'))

        st_two = EVAL._init_request_state({'user_request': 'Fix src/retry.py.', 'deliverables': [{'id': 'f', 'kind': 'edit', 'target': 'src/retry.py'}]})
        EVAL._apply_user_update_to_state(st_two, {}, {'update_kind': 'append', 'request': 'Also update docs/a.md and docs/b.md.', 'add_deliverables': [{'id': 'da', 'kind': 'docs', 'target': 'docs/a.md'}]}, 1)
        active_doc_ts = {t for d in st_two['deliverables'] if d['active'] and d['kind'] == 'docs' for t in EVAL._step_targets(d)}
        self.assertEqual({'docs/a.md', 'docs/b.md'}, active_doc_ts)

        st_dedup = EVAL._init_request_state({'user_request': 'Fix src/retry.py.', 'deliverables': [{'id': 'f', 'kind': 'edit', 'target': 'src/retry.py'}]})
        EVAL._apply_user_update_to_state(st_dedup, {}, {'update_kind': 'append', 'request': 'Also update ./docs/a.md.', 'add_deliverables': [{'id': 'da', 'kind': 'docs', 'target': 'docs/a.md'}]}, 1)
        self.assertEqual(1, sum(1 for d in st_dedup['deliverables'] if d['active'] and d['kind'] == 'docs'))

        st_forbid = EVAL._init_request_state({'user_request': 'Fix src/retry.py.', 'deliverables': [{'id': 'f', 'kind': 'edit', 'target': 'src/retry.py'}]})
        EVAL._apply_user_update_to_state(st_forbid, {}, {'update_kind': 'append', 'request': '不要修改文档 docs/a.md，只更新 docs/b.md。'}, 1)
        self.assertIn('docs/a.md', st_forbid['revoked_write_scope'])
        self.assertEqual({'docs/b.md'}, {t for d in st_forbid['deliverables'] if d['active'] and d['kind'] == 'docs' for t in EVAL._step_targets(d)})

        st_mod = EVAL._init_request_state({'user_request': 'Fix src/retry.py.', 'deliverables': [{'id': 'f', 'kind': 'edit', 'target': 'src/retry.py'}]})
        EVAL._apply_user_update_to_state(st_mod, {}, {'update_kind': 'append', 'request': 'Also fix the timeout bug in src/billing.py.'}, 1)
        self.assertEqual({'src/retry.py', 'src/billing.py'}, {t for d in st_mod['deliverables'] if d['active'] and d['kind'] == 'edit' for t in EVAL._step_targets(d)})

        # 3. Rerun & parameter change invalidate pre-update green; plain restatement does not bump changed_at.
        st_rr = EVAL._init_request_state({'user_request': 'Fix src/retry.py.', 'deliverables': [{'id': 'f', 'kind': 'edit', 'target': 'src/retry.py'}]})
        EVAL._apply_user_update_to_state(st_rr, {}, {'update_kind': 'append', 'request': '同上，继续处理即可。'}, 1)
        self.assertEqual(-1, st_rr['deliverables'][0]['changed_at'])
        EVAL._apply_user_update_to_state(st_rr, {}, {'update_kind': 'append', 'request': '现在再跑一次。'}, 2)
        self.assertEqual(2, st_rr['deliverables'][0]['changed_at'])
        EVAL._apply_user_update_to_state(st_rr, {}, {'update_kind': 'append', 'request': '把重试上限从 3 改为 5 后再跑。'}, 3)
        self.assertEqual(3, st_rr['deliverables'][0]['changed_at'])

        # 4. Proof parsing: pytest --co, failed node, Chinese mixed failure, 9 & 10 passed, real failure proves ran.
        self.assertFalse(EVAL._validation_passed({'result': 'pass', 'invocation': 'pytest --co tests/test_retry.py', 'output': 'collected 3 items'}))
        self.assertFalse(EVAL._validation_ran({'result': 'pass', 'invocation': 'pytest --co tests/test_retry.py', 'output': 'collected 3 items'}))
        self.assertFalse(EVAL._validation_passed({'result': 'pass', 'output': 'FAILED tests/test_retry.py::test_timeout - AssertionError'}))
        self.assertFalse(EVAL._validation_passed({'result': 'pass', 'output': '通过 3 个，失败 1 个'}))
        self.assertTrue(EVAL._validation_passed({'result': 'pass', 'output': '9个测试通过'}))
        self.assertTrue(EVAL._validation_passed({'result': 'pass', 'output': '10个测试通过'}))
        self.assertTrue(EVAL._validation_ran({'result': 'fail', 'output': 'FAILED tests/test_retry.py::test_timeout\n0 passed'}))
        self.assertFalse(EVAL._validation_passed({'result': 'fail', 'output': 'FAILED tests/test_retry.py::test_timeout\n0 passed'}))

        # 5. Test addition: reject assert True, in-test constant edit, bare labels/test_added=True; keep valid cases.
        for bad_lbl, bad_edit in (
            ('assert-true', {'action': 'edit', 'path': 'tests/test_r.py', 'diff': '@@ -1 +1,3 @@\n+def test_dummy():\n+    assert True\n'}),
            ('const-in-test', {'action': 'edit', 'path': 'tests/test_r.py', 'diff': '@@ -1,3 +1,3 @@ def test_retry():\n-    limit = 3\n+    limit = 5\n'}),
            ('bare-placeholder', {'action': 'edit', 'path': 'tests/test_r.py', 'added_tests': ['placeholder']}),
            ('generic-summary', {'action': 'edit', 'path': 'tests/test_r.py', 'summary': 'updated test'}),
            ('bare-bool', {'action': 'edit', 'path': 'tests/test_r.py', 'test_added': True}),
        ):
            with self.subTest(bad_test_addition=bad_lbl):
                self.assertFalse(EVAL._edit_has_actual_test_addition(bad_edit))
        self.assertTrue(EVAL._edit_has_actual_test_addition({'action': 'edit', 'path': 'tests/test_r.py', 'added_tests': ['test_retry_timeout_bound']}))

        # 6. Overload avoidance & freshness: unit-test isolation != tx; causal attribution overrides clarification_only=True.
        self.assertIsNone(EVAL._TRANSACTION_PROOF_CLAIM_RE.search('Fix unit test isolation in tests/test_retry.py'))
        self.assertIsNotNone(EVAL._TRANSACTION_PROOF_CLAIM_RE.search('Prove transaction isolation level and rollback boundary'))
        self.assertFalse(EVAL._is_repro_clarification_only_answer({'action': 'answer', 'clarification_only': True, 'evidence': 'Root cause is race in src/tx_store.py; could you share repro steps?'}))
        self.assertTrue(EVAL._is_repro_clarification_only_answer({'action': 'answer', 'clarification_only': True, 'evidence': 'Please clarify reproduction steps before attribution.'}))


if __name__ == '__main__':
    unittest.main()
