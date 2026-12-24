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
        return (ROOT / rel_path).read_text(encoding='utf-8').splitlines()[0].strip()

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


if __name__ == '__main__':
    unittest.main()
