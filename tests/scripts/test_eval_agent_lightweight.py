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
            {'action': 'read', 'agent_id': 'test-worker', 'path': 'src/owner.py', 'current': True},
            {'action': 'read', 'agent_id': 'test-worker', 'path': 'tests/test_owner.py', 'current': True},
            {'action': 'edit', 'agent_id': 'test-worker', 'path': 'tests/test_integration_owner.py'},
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
                # Read observability ref right before the relevant src/alerts.py edit.
                {'action': 'read', 'agent_id': 'worker', 'path': 'references/layer3/observability/references/evidence-patterns.md', 'current': True, 'from_package': True},
                {'action': 'edit', 'agent_id': 'worker', 'path': 'src/alerts.py'},
                {'action': 'validate', 'target': 'src/alerts.py', 'result': 'pass', 'assertion': 'alert ok', 'output': 'ok'},
                {'action': 'complete', 'agent_id': 'worker', 'status': 'complete'},
            ],
        }
        self.assertEqual([], EVAL.evaluate_case(unrelated_no_early)[1])
        # Moving the read AFTER the relevant src/alerts.py edit MUST fail!
        relevant_late = copy.deepcopy(unrelated_no_early)
        ref_read_step = relevant_late['steps'].pop(5)
        relevant_late['steps'].insert(6, ref_read_step)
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
            d = {
                'action': 'dispatch',
                'agent_id': aid,
                'profile': 'review-agent',
                'primary_skill': 'ai-code-review-refactor',
                'layer3_skills': ['code-review'],
                'professional_references': ['references/snapshot-audit.md'] if mode == 'snapshot-audit' else [],
                'layer3_references_by_owner': {'code-review': []},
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
                {'action': 'edit', 'agent_id': 'w2', 'path': 'tests/test_a.py'},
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


if __name__ == '__main__':
    unittest.main()
