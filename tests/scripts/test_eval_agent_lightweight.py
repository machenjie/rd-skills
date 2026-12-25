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
        case = {'user_request': 'Only review this diff.', 'steps': [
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
        for request in ['', 'Analyze the ownership of an existing helper.',
                        'Design the helper boundary.', 'Diagnose the failing helper.']:
            with self.subTest(request=request):
                case = copy.deepcopy(next(c for c in DOCUMENT['negative_cases'] if c['id'] == 'ceremonial-review'))
                case['user_request'] = request
                next(s for s in case['steps'] if s.get('profile') == 'review-agent')['reason'] = 'Three files changed and implementation is complete.'
                self.assertIn('extra-agent-without-question', EVAL.evaluate_case(case)[1])

    def test_explicit_review_request_allows_independent_review(self):
        case = copy.deepcopy(next(c for c in DOCUMENT['negative_cases'] if c['id'] == 'ceremonial-review'))
        case['user_request'] = 'Review the implementation independently.'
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


if __name__ == '__main__':
    unittest.main()
