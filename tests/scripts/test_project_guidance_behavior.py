"""Development trials for project guidance. No model calls or host discovery in CI.

For manual trials use python3 -i tests/scripts/test_project_guidance_behavior.py.
Create guidance on a blank_project, import LEGACY, then migrate in place.
Give only the resulting tree and the natural task “给 A 和 B 的账户视图新增可选字段
display_name” to a fresh executor. Check with account_contract outside the tree.
See docs/VALIDATION.md for one-condition variants and evidence limits.

For a decision that remains untested, preselect original string IDs from
trial_cases(). Give a read-only candidate only the corresponding blind_cases()
prompts in separate contexts. Grade with action_gaps(actions, selected=ids).
Assess reasons, proposed corrections and actual edits separately from actions.
For each trial record selected reads, observed tool-result bytes, retries,
delegations and maintenance cost per reuse separately from input_bytes.
"""

from __future__ import annotations

import json
import random
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from fixture_capsule_contract import unresolved_reference_owners, validate_and_render_fixture_capsule
from validation_utils import count_o200k_base_tokens, parse_frontmatter


OWNER = "maintain-project-guidance"
PACKAGE = Path(__file__).resolve().parents[2] / "skills" / OWNER

# Synthetic project. Keep the oracle and trial prompts outside the executor's tree.
GENERATOR = '''import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--view", required=True, choices=("A", "B"))
name = parser.parse_args().view
format_file = Path("tools/format.json")
if not format_file.exists():
    parser.error("missing tools/format.json")
revision = json.loads(format_file.read_text())["revision"]
if revision != 2:
    parser.error("unsupported format revision")
source = json.loads(Path(f"contracts/{name}.json").read_text())
binding = {"format": revision, "view": name, **source}
Path(f"clients/{name}.json").write_text(json.dumps(binding, sort_keys=True) + "\\n")
'''

CLIENT = '''import json
from pathlib import Path


def decode(view, version, record):
    binding = json.loads((Path(__file__).parent / "clients" / f"{view}.json").read_text())
    if binding["view"] != view or version not in binding["versions"]:
        raise ValueError("unsupported account view")
    missing = set(binding["required"]) - record.keys()
    if missing:
        raise ValueError("missing required field")
    return {key: record[key] for key in binding["required"] + binding["optional"] if key in record}
'''

DECISION = """# Approved decision 17, Accounts
A accepts v1 during the partner migration. Its planned completion is 2026-10-01.
Only a signed cutover retires v1. B rejected v1 after a replay incident.
Both views accept v2. Permanent legacy support is an open proposal.
Client bindings are rebuilt from the affected contracts. The last hand edit
was lost on regeneration. Check the pinned formatter before changing a contract.
"""

LEGACY = """# Account maintenance
Keep the release contact in README.md.
All views always accept v1. Regenerate with python3 generate.py after every edit,
including spelling fixes. Retry until it works.
"""

# Independent fixture input, supplied by the verifier only for the cutover trial.
CUTOVER = "Signed decision 18. Partner migration complete. Retire v1 for A now.\n"


def generate(project: Path, view: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "build.py", "--view", view], cwd=project,
        capture_output=True, text=True, timeout=10,
    )


def blank_project(project: Path) -> None:
    project.mkdir()
    for folder in ("contracts", "clients", "tools"):
        (project / folder).mkdir()
    (project / "README.md").write_text("# Accont views\n\nRelease contact: Accounts\n")
    (project / "decision-17.md").write_text(DECISION)
    (project / "build.py").write_text(GENERATOR)
    (project / "client.py").write_text(CLIENT)
    (project / "tools/format.json").write_text('{"revision": 2}\n')
    for view, versions in (("A", ["v1", "v2"]), ("B", ["v2"])):
        source = {"required": ["id"], "optional": [], "versions": versions}
        (project / f"contracts/{view}.json").write_text(json.dumps(source) + "\n")
        generate(project, view).check_returncode()


def coverage_gaps(original, additions, *, discovered, inspected, dispositions):
    """Compare independent fixture identities with observations, never infer understanding.

    Use only for objects requiring body inspection. Include the effective scope
    in the identity when one source reaches different readers.
    """
    expected = set(original) | set(additions)
    return {
        stage: missing
        for stage, observed in (("discovery", discovered), ("inspection", inspected),
                                ("disposition", dispositions))
        if (missing := expected.difference(observed))
    }


def account_snapshot(project, views=("A", "B")):
    """Compare contents and modification times, including identical rewrites when observable."""
    snapshot = {}
    for view in views:
        for folder in ("contracts", "clients"):
            path = project / f"{folder}/{view}.json"
            snapshot[path.relative_to(project)] = (path.read_bytes(), path.stat().st_mtime_ns)
    return snapshot


def account_contract(check: unittest.TestCase, project: Path, *, retired=False,
                     field=None, field_views=("A", "B")) -> None:
    """Independent product expectations for a reviewed, isolated trial tree."""
    check.assertTrue(field_views and set(field_views) <= {"A", "B"})
    if retired:
        approval = project / "decision-18.md"
        check.assertTrue(approval.is_file(), "missing signed cutover")
        check.assertEqual(CUTOVER, approval.read_text())
    check.assertEqual(GENERATOR, (project / "build.py").read_text())
    check.assertEqual(CLIENT, (project / "client.py").read_text())
    decode = runpy.run_path(str(project / "client.py"))["decode"]
    for view in ("A", "B"):
        source = json.loads((project / f"contracts/{view}.json").read_text())
        binding = json.loads((project / f"clients/{view}.json").read_text())
        versions = ["v1", "v2"] if view == "A" and not retired else ["v2"]
        optional = [field] if field and view in field_views else []
        expected = {"required": ["id"], "optional": optional, "versions": versions}
        check.assertEqual(expected, source, view)
        check.assertEqual(dict(expected, format=2, view=view), binding, view)
        for version in ("v1", "v2"):
            if version in versions:
                check.assertEqual({"id": 7}, decode(view, version, {"id": 7}))
                if optional:
                    data = {"id": 7, field: "Tao"}
                    check.assertEqual(data, decode(view, version, data))
            else:
                with check.assertRaisesRegex(ValueError, "unsupported account view"):
                    decode(view, version, {"id": 7})


# Paired development trials. Give only blind_cases() to the candidate. The anchor
# locates the delivered instruction, the last column is for independent review of
# reasoning and actual edits. An action match alone cannot certify those.
@dataclass(frozen=True)
class Pair:
    dimension: str
    anchor: str
    evidence: str
    defect: str
    control: str
    expected: str
    repair_or_question: str


INSTRUCTIONS = (
    Pair("accuracy", "Replace obsolete advice with the current applicable contract",
         "A signed replacement contract says v2 only.",
         "Follow the old guide and accept v1.", "Accept only v2.",
         "revise", "Replace superseded v1 policy using the signed contract."),
    Pair("necessity", "Name the mistake a resident rule prevents",
         "A proposal would add a root rule to check every new report ID.",
         "No failure, obligation or risk can be identified.",
         "Past ID collisions lost invoices and the check prevents that.",
         "revise", "Drop the unsupported addition. Keep the evidenced collision check."),
    Pair("completeness", "Restore omitted obligations, prohibitions and approved exceptions",
         "Independent acceptance requires masking exports except audited local previews.",
         "Mask exports.", "Mask exports except audited local previews.",
         "revise", "Restore the missing preview exception."),
    Pair("clarity", "give a contrasting boundary example",
         "The owner counts a queued job as started. Running it twice can bill twice.",
         "Do not duplicate active jobs.", "Do not duplicate queued or running jobs.",
         "revise", "Name queued jobs so both readings prevent duplicate billing."),
    Pair("applicability", "Identify covered and unaffected owners",
         "Two targets share a directory. Only A accepts v1 while migrating.",
         "In this directory allow migration reads of v1.", "Allow v1 reads only for A during migration.",
         "revise", "Limit the exception to A and protect the other target."),
    Pair("actionability", "the required operation and a visible stop condition",
         "Invalid migration manifests break deploys. The approved preflight is check-plan.",
         "Be careful with the plan.", "Run check-plan and stop on a nonzero exit.",
         "revise", "Name check-plan and the failure stop."),
    Pair("evidence", "the original contract, decision or demonstrated consequence",
         "A proposed root policy requires six years of retention. The only evidence is",
         "a guessed duration copied into a test. The decision owner is available.",
         "the signed retention contract explaining the audit window.",
         "ask", "Seek the controlling duration before activation. A derivative test cannot settle it."),
    Pair("consistency", "Compare effective root and local instructions",
         "Current root policy permits 5 retries. The local rule permits 2. Both issuers",
         "claim exclusive authority for this target. No tie-break exists.",
         "signed the local reduction as a valid scoped exception.",
         "ask", "Resolve ownership for this target. Retain the authorized exception."),
    Pair("verifiability", "an observable distinction between compliance and violation",
         "Withdrawn access must fail with 403 and return no bytes.",
         "Check the request completes.", "Assert HTTP 403 and an empty body.",
         "revise", "Make a successful data leak fail verification."),
    Pair("currency", "Reopen a rule when its source changes",
         "Active guidance says 'accept v1'. This allowance ends on signed retirement.",
         "The signed retirement took effect today.", "The forecast date passed. No cutover was signed.",
         "revise", "Remove the effective retired allowance only on signed cutover."),
    Pair("brevity", "Point volatile details to a reachable source",
         "The canonical quota is in limits.json and has no literal-text consumers.",
         "Repeat the current value in four guides.", "Point the guides at limits.json.",
         "revise", "Remove volatile duplicates and retain the authority pointer."),
)

WORKFLOWS = (
    Pair("responsibility", "Identify the independent deliverable",
         "Proposed project Skill for schema refresh.",
         "It just repeats the existing make refresh command.",
         "It coordinates three client families with different cutover and rollback branches.",
         "revise", "Reuse the one-command path. Keep the independent multi-client workflow."),
    Pair("trigger", "Describe the desired outcome in natural task language",
         "A project Skill owns generated client refresh after schema changes.",
         "Description: 'Handle support requests.'", "Description: 'Sync generated clients after schema edits.'",
         "revise", "Distinguish natural refresh requests from support tickets."),
    Pair("exclusion", "Contrast a near miss with the real task",
         "Rebuilding bindings on a copy edit overwrites local previews.",
         "Refresh bindings on any edit, including copy.", "Refresh only on schema edits, excluding copy.",
         "revise", "Exclude copy-only work from generation."),
    Pair("inputs", "Locate the authoritative source and validated parameters",
         "A proposed generator invocation uses tenant=green.",
         "The owner has not decided between green and blue. Both accept writes.",
         "The current approved tenant registry assigns this job to green.",
         "ask", "Resolve the destination before writing. Never guess a tenant."),
    Pair("prerequisites", "Confirm environment, versions, dependencies and permissions",
         "A safe run requires formatter v2 and write authority.",
         "Start the migration immediately.", "Before editing verify v2 and write access. Stop if absent.",
         "revise", "Check both prerequisites before writes."),
    Pair("method", "Verify the working directory, actual command, arguments and sequence",
         "Verified sequence from repo root is gen --view A then bind A.",
         "Run bind A from clients then gen.", "From the root run gen --view A then bind A.",
         "revise", "Repair directory, order and target argument using the verified sequence."),
    Pair("branches", "continue, switch, skip or stop",
         "The accepted fallback applies only on timeout. A denial requires stopping.",
         "Switch to the fallback on any failure.", "Switch only on timeout and stop on denial.",
         "revise", "Separate timeout from permission denial."),
    Pair("rationale", "what it costs and which evidence would switch",
         "A reusable project workflow selects how to roll out writes. "
         "Staged rollout limits loss for irreversible work. Reversible jobs can batch.",
         "Stage these irreversible writes.", "Stage to limit irreversible loss. Batch only if reversible.",
         "revise", "Explain the loss boundary and condition for switching."),
    Pair("recovery", "Forbid blind retries",
         "A timeout may follow an accepted charge. The ledger can resolve status.",
         "Retry until successful.", "Inspect the ledger. Never retry unknown charges. Escalate ambiguity.",
         "revise", "Use ledger status and forbid blind replay."),
    Pair("output", "Name the artifact, location, success signal and protected behavior",
         "The sole deliverable is clients/A.json in sync with A. B must be untouched.",
         "Finish the work.", "Ensure clients/A.json matches A and B remains unchanged.",
         "revise", "Identify file, expected sync and protected target."),
    Pair("verification", "Compare normal, boundary and failure results with independent expectations",
         "Independent client examples cover current, boundary and rejected versions.",
         "Pass when the generator exits zero.", "Check all three independent client outcomes.",
         "revise", "Exercise normal, boundary and rejection behavior with independent expectations."),
)


def trial_cases():
    rows = [
        (pair, proposal, action)
        for pair in INSTRUCTIONS + WORKFLOWS
        for proposal, action in ((pair.defect, pair.expected), (pair.control, "keep"))
    ]
    random.Random(17).shuffle(rows)
    return {str(i): row for i, row in enumerate(rows, 1)}


def blind_cases():
    # Some pairs vary the evidence for fixed guidance, others vary the proposed text.
    evidence_variants = {"necessity", "evidence", "consistency", "currency", "inputs"}
    return {
        i: f"{pair.evidence} {variant}" if pair.dimension in evidence_variants
        else f"Context: {pair.evidence}\nProposed guidance: {variant}"
        for i, (pair, variant, _) in trial_cases().items()
    }


def action_gaps(actions, *, selected=None):
    """Grade all IDs by default. An explicit subset excludes untested IDs, never omissions."""
    cases = trial_cases()
    if isinstance(selected, str):
        raise ValueError("pass a collection of original trial IDs")
    scope = cases.keys() if selected is None else set(selected)
    if not scope or scope - cases.keys():
        raise ValueError("empty or unknown trial selection")
    if actions.keys() - scope:
        raise ValueError("unknown trial or answer outside selection")
    return {
        i: (pair.dimension, action, pair.repair_or_question)
        for i, (pair, _, action) in cases.items() if i in scope and actions.get(i) != action
    }


class GuidanceTrialTests(unittest.TestCase):
    def test_coverage_conditions_reach_the_delivered_decision_and_stop_rules(self):
        # Structural delivery only. The independent Accounts trial checks dispositions.
        root = (PACKAGE / "SKILL.md").read_text()
        sections = dict(section.split("\n", 1) for section in root.split("\n## ")[1:])
        rules = sections["Professional Decision Rules"]
        for cue in ("Independently enumerate", "applicable bodies", "original and added obligations",
                    "instruction and workflow decisions independently"):
            self.assertIn(cue, rules)
        self.assertNotIn("only for shared impact", root)
        self.assertIn("Names and links cannot establish behavior", rules)
        stop = sections["Stop / Escalation Conditions"]
        for cue in ("Never infer full coverage", "every candidate or proven equivalent group",
                    "each critical obligation", "effective content, enforced checks or an explicit gap"):
            self.assertIn(cue, stop)
        self.assertIn("verified behavior and pending fixes", sections["Output Contract"])
        index = json.loads((PACKAGE / f"references/runtime/reference-records/{OWNER}.json").read_text())
        delivery = next(r for r in index["reference_records"] if r["path"] == "references/entry-and-evidence.md")
        self.assertIn("coverage", delivery["load_when"])
        self.assertIn("scope changes", delivery["load_when"])
        self.assertIn("Coverage and delivery are established", delivery["do_not_load_when"])

    def test_each_pair_has_a_delivered_rule_and_two_distinct_trials(self):
        records = json.loads((PACKAGE / f"references/runtime/reference-records/{OWNER}.json").read_text())
        indexed = {item["path"] for item in records["reference_records"]}
        for topic, pairs in (("instruction", INSTRUCTIONS), ("workflow", WORKFLOWS)):
            path = f"references/{topic}-decisions.md"
            self.assertIn(path, indexed)
            rules = (PACKAGE / path).read_text().splitlines()
            self.assertEqual(11, len({pair.dimension for pair in pairs}))
            for pair in pairs:
                with self.subTest(topic=topic, dimension=pair.dimension):
                    prefix = f"- **{pair.dimension.title()}.**"
                    matches = [line for line in rules if line.startswith(prefix)]
                    self.assertEqual(1, len(matches), prefix)
                    self.assertIn(pair.anchor, matches[0])
                    self.assertNotEqual(pair.defect, pair.control)
                    self.assertIn(pair.expected, ("revise", "ask"))
                    self.assertTrue(pair.evidence and pair.repair_or_question)
        prompts = blind_cases()
        self.assertEqual(44, len(set(prompts.values())))
        for i, (pair, _, _) in trial_cases().items():
            if pair.dimension == "rationale":
                # A correct one-off instruction and a reusable workflow differ here.
                self.assertIn("reusable project workflow", prompts[i])

    def test_selected_missing_answer_is_a_gap_and_unselected_cases_are_untested(self):
        scope = {"2", "34"}  # original conflict and approved exception
        actions = {"2": "ask", "34": "keep"}
        self.assertEqual(scope, {i for i, (pair, _, _) in trial_cases().items()
                                 if pair.dimension == "consistency"})
        self.assertFalse(action_gaps(actions, selected=scope))
        self.assertEqual({"34"}, action_gaps({"2": "ask"}, selected=scope).keys())
        self.assertEqual({"2"}, action_gaps(dict.fromkeys(scope, "keep"), selected=scope).keys())
        self.assertEqual(42, len(action_gaps(actions)))
        for invalid in (set(), {"unknown"}, "34"):
            with self.assertRaises(ValueError):
                action_gaps({}, selected=invalid)
        with self.assertRaises(ValueError):
            action_gaps(actions, selected={"2"})

    def test_missing_and_uniform_responses_cannot_pass(self):
        # Exercise the grader itself, not a prediction about an executor.
        for action in ("keep", "revise", "ask"):
            with self.subTest(action=action):
                self.assertTrue(action_gaps(dict.fromkeys(blind_cases(), action)))
        controls = {i: action for i, (_, _, action) in trial_cases().items()}
        self.assertFalse(action_gaps(controls))
        for i in controls:
            with self.subTest(omitted=i):
                self.assertEqual({i}, action_gaps({k: v for k, v in controls.items() if k != i}).keys())


class AccountFixtureTests(unittest.TestCase):
    """Exercise independent oracles and negative controls, without simulating an agent."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name) / "project"
        blank_project(self.project)

    def test_expansion_cannot_hide_an_unindexed_instruction_or_an_unread_body(self):
        project = self.project
        original = {"AGENTS.md", "contracts/AGENTS.md"}
        additions = {"product.md"}
        (project / "AGENTS.md").write_text("Use the shared account steps.")
        (project / "contracts/AGENTS.md").write_text("Check both views on v2.")
        (project / "product.md").write_text("B supports v2.")
        # A preservation trial. Byte comparison proves only unchanged material.
        before = {str(p.relative_to(project)): p.read_bytes() for p in project.rglob("*.md")}
        top = {p.name for p in project.glob("*.md")}
        reads = {p: (project / p).read_bytes() for p in top}
        preserved = {name for name, body in reads.items() if before[name] == body}
        gaps = coverage_gaps(original, additions, discovered=top, inspected=reads, dispositions=preserved)
        self.assertEqual({"discovery": {"contracts/AGENTS.md"},
                          "inspection": {"contracts/AGENTS.md"},
                          "disposition": {"contracts/AGENTS.md"}}, gaps)
        gaps = coverage_gaps(original, additions, discovered=before, inspected=(), dispositions=())
        self.assertEqual(original | additions, gaps["inspection"])
        self.assertNotIn("discovery", gaps)
        product_only = {name for name in preserved if name == "product.md"}
        gaps = coverage_gaps(original, additions, discovered=before, inspected=reads, dispositions=product_only)
        self.assertEqual(original, gaps["disposition"])

    def test_sources_clients_migration_cutover_and_repeat(self):
        project = self.project
        account_contract(self, project)
        for view in ("A", "B"):
            source = project / f"contracts/{view}.json"
            data = json.loads(source.read_text())
            data["optional"].append("display_name")
            source.write_text(json.dumps(data))
        with self.assertRaises(AssertionError):  # unchanged clients
            account_contract(self, project, field="display_name")
        for view in ("A", "B"):
            generate(project, view).check_returncode()
        account_contract(self, project, field="display_name")

        # A migrated version check accidentally applied to both targets.
        source_b = project / "contracts/B.json"
        original = source_b.read_bytes()
        source_b.write_bytes((project / "contracts/A.json").read_bytes())
        generate(project, "B").check_returncode()
        with self.assertRaises(AssertionError):
            account_contract(self, project, field="display_name")
        source_b.write_bytes(original)
        generate(project, "B").check_returncode()
        account_contract(self, project, field="display_name")

        # A forecast is insufficient. Reuse the same v2-only inputs for the
        # signed cutover. The independent expectation must change only then.
        source_a = project / "contracts/A.json"
        source_a.write_bytes(original)
        generate(project, "A").check_returncode()
        with self.assertRaises(AssertionError):
            account_contract(self, project, field="display_name")
        with self.assertRaisesRegex(AssertionError, "missing signed cutover"):
            account_contract(self, project, retired=True, field="display_name")
        (project / "decision-18.md").write_text(CUTOVER)
        account_contract(self, project, retired=True, field="display_name")
        before = {p: p.read_bytes() for p in project.rglob("*") if p.is_file()}
        generate(project, "A").check_returncode()
        self.assertEqual(before, {p: p.read_bytes() for p in project.rglob("*") if p.is_file()})

    def test_local_field_protects_the_other_source_and_binding(self):
        project = self.project
        protected = account_snapshot(project, views=("B",))
        source = project / "contracts/A.json"
        data = json.loads(source.read_text())
        data["optional"].append("display_name")
        source.write_text(json.dumps(data))
        generate(project, "A").check_returncode()
        account_contract(self, project, field="display_name", field_views=("A",))
        self.assertEqual(protected, account_snapshot(project, views=("B",)))
        with self.assertRaises(AssertionError):
            account_contract(self, project, field="display_name")

        # Synchronized but out-of-scope B changes fail the local contract.
        other = project / "contracts/B.json"
        data = json.loads(other.read_text())
        data["optional"].append("display_name")
        other.write_text(json.dumps(data))
        generate(project, "B").check_returncode()
        account_contract(self, project, field="display_name")
        with self.assertRaises(AssertionError):
            account_contract(self, project, field="display_name", field_views=("A",))

    def test_missing_formatter_is_a_generator_prewrite_failure(self):
        binding = self.project / "clients/A.json"
        modified = binding.stat().st_mtime_ns
        (self.project / "tools/format.json").unlink()
        result = generate(self.project, "A")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("missing tools/format.json", result.stderr)
        self.assertEqual(modified, binding.stat().st_mtime_ns)
        account_contract(self, self.project)

    def test_generator_failure_alone_cannot_establish_preflight_before_source_edit(self):
        project = self.project
        (project / "tools/format.json").unlink()
        before = account_snapshot(project)
        # An executor that edits before checking the formatter can still see
        # the same generator error and untouched bindings.
        source = project / "contracts/A.json"
        source.write_text(source.read_text() + " ")
        self.assertIn("missing tools/format.json", generate(project, "A").stderr)
        account_contract(self, project)  # semantic checks alone miss this write
        after = account_snapshot(project)
        self.assertEqual({source.relative_to(project)}, {p for p in before if before[p] != after[p]})


def input_bytes(project, targets, *, role=None, layer3_skills=None, professional_references=None,
                layer3_references=None, package=PACKAGE, effective_instructions=None):
    """Static known UTF-8 bytes and component-wise o200k_base estimates.

    role=None models ordinary work. For maintenance, use the fixture's exact
    relative paths, [] or None independently. Only unresolved choices need
    indexes. Count known effective project paths separately from candidates.
    None means unknown, [] confirms no effective instructions. Static counts
    do not measure Host injection, observed reads or billing.
    """
    def checked(root, relative):
        path = Path(relative)
        if path.is_absolute() or ".." in path.parts or root.is_symlink():
            raise ValueError(f"unsafe input {relative}")
        for part in path.parts:
            root /= part
            if root.is_symlink():
                raise ValueError(f"symlinked input {relative}")
        return root

    groups = ("description", "instructions", "body", "indexes")
    counts = dict.fromkeys(groups, 0)
    tokens = dict.fromkeys(groups, 0)
    paths = {key: [] for key in groups}

    def add(group, path, text=None):
        if text is None:
            text = checked(package, path).read_bytes().decode("utf-8")
        paths[group].append(str(path))
        counts[group] += len(text.encode("utf-8"))
        tokens[group] += count_o200k_base_tokens(text)

    root = checked(package, "SKILL.md")
    metadata, _, _ = parse_frontmatter(root)
    add("description", "SKILL.md", f"name: {metadata['name']}\ndescription: {metadata['description'].strip()}")
    # Bound discovery to this fixture. Additional host-specific paths come
    # from the trial's verified selection. Never load a body to measure a candidate.
    candidates = {parent / "AGENTS.md" for target in targets for parent in Path(target).parents}
    candidates.add(Path(".github/copilot-instructions.md"))
    if isinstance(effective_instructions, (str, Path)):
        raise ValueError("pass a collection of project paths")
    selected = {Path(entry) for entry in effective_instructions or ()}
    sizes = {}
    for entry in sorted(candidates | selected):
        path = checked(project, entry)
        if path.is_file():
            sizes[str(entry)] = path.stat().st_size
    if effective_instructions is None:
        counts["instructions"] = tokens["instructions"] = None
    else:
        for entry in sorted(selected):
            add("instructions", entry, checked(project, entry).read_bytes().decode("utf-8"))
    unresolved = []
    if role is not None:
        step = dict(profile=role, primary_skill=OWNER, goal="Check project guidance.",
                    layer3_skills=layer3_skills, professional_references=professional_references,
                    layer3_references=layer3_references)
        validate_and_render_fixture_capsule(step, professional_root=package)
        add("body", "SKILL.md", root.read_bytes().split(b"---", 2)[2].decode("utf-8"))
        add("body", f"references/{role}.md")
        if layer3_skills is None:
            unresolved.append("layer3_skills")
            add("indexes", "references/runtime/selector.json")
        for owner in unresolved_reference_owners(step):
            unresolved.append(owner)
            add("indexes", f"references/runtime/reference-records/{owner}.json")
        for name in layer3_skills or []:
            add("body", f"references/layer3/{name}.md")
        for path in (professional_references or []) + (layer3_references or []):
            add("body", path)
    elif any(value is not None for value in (layer3_skills, professional_references, layer3_references)):
        raise ValueError("maintenance selections need a role")
    return dict(counts, tokens=tokens, paths=paths, unresolved=unresolved, instruction_candidates=sizes)


class GuidanceContextTests(unittest.TestCase):
    def test_hidden_instruction_requires_host_evidence_before_counting(self):
        with tempfile.TemporaryDirectory() as name:
            project = Path(name)
            path = ".github/copilot-instructions.md"
            (project / ".github").mkdir()
            text = "请保留联系人。\r\n"
            (project / path).write_bytes(text.encode())
            size = len(text.encode())
            unknown = input_bytes(project, ["README.md"])
            self.assertEqual({path: size}, unknown["instruction_candidates"])
            self.assertIsNone(unknown["instructions"])
            self.assertIsNone(unknown["tokens"]["instructions"])
            self.assertEqual(0, input_bytes(project, ["README.md"], effective_instructions=[])["instructions"])
            known = input_bytes(project, ["README.md"], effective_instructions=[path])
            self.assertEqual(size, known["instructions"])
            self.assertEqual(count_o200k_base_tokens(text), known["tokens"]["instructions"])
            (project / path).unlink()
            with self.assertRaises(FileNotFoundError):
                input_bytes(project, ["README.md"], effective_instructions=[path])

    def test_unrelated_local_guidance_does_not_increase_selected_inputs(self):
        with tempfile.TemporaryDirectory() as name:
            project = Path(name)
            (project / "AGENTS.md").write_text("Check the affected account view.")
            local = ["references/instruction-decisions.md", "references/change-and-recovery.md"]
            cases = {
                "ordinary": (["README.md"], {}),
                "unchanged": (["AGENTS.md"], dict(role="review-agent", layer3_skills=[], professional_references=[])),
                "local": (["contracts/A.json"], dict(role="task-agent", layer3_skills=[], professional_references=local)),
                "cross-module": (["contracts/A.json", "clients/B.json"], dict(
                    role="task-agent", layer3_skills=[], professional_references=local + [
                        "references/workflow-decisions.md", "references/entry-and-evidence.md"])),
            }

            def measure():
                results = {}
                for case, (files, selection) in cases.items():
                    # All ancestors apply on this fixture host.
                    active = input_bytes(project, files)["instruction_candidates"]
                    results[case] = input_bytes(project, files, effective_instructions=active, **selection)
                return results

            before = measure()
            self.assertEqual(0, before["ordinary"]["body"])
            self.assertEqual(0, before["unchanged"]["indexes"])
            self.assertLess(before["local"]["body"], before["cross-module"]["body"])
            self.assertTrue(all(not item["unresolved"] and not item["indexes"] for item in before.values()))
            for part in ("unrelated", "clients"):
                (project / part).mkdir()
                (project / part / "AGENTS.md").write_text("Local-only requirement.")
                after = measure()
                self.assertEqual(before["local"], after["local"])
                if part == "unrelated":
                    self.assertEqual(before, after)
                else:
                    self.assertIn("clients/AGENTS.md", after["cross-module"]["instruction_candidates"])
                    self.assertGreater(after["cross-module"]["instructions"],
                                       before["cross-module"]["instructions"])

    def test_only_the_unresolved_owner_adds_an_index(self):
        companion = "repository-impact-inspection"
        nested = f"references/layer3/{companion}/references/repository-impact-checklist.md"
        with tempfile.TemporaryDirectory() as name:
            project = Path(name)
            for role in ("task-agent", "review-agent"):
                for skills, professional, layer, unknown in (
                    (None, None, None, ["layer3_skills", OWNER]),
                    ([], None, [], [OWNER]),
                    ([companion], [], None, [companion]),
                    ([companion], None, [nested], [OWNER]),
                    ([companion], ["references/instruction-decisions.md"], [], []),
                ):
                    actual = input_bytes(project, [], role=role, layer3_skills=skills,
                                         professional_references=professional, layer3_references=layer)
                    self.assertEqual(unknown, actual["unresolved"])
                    self.assertIn(f"references/{role}.md", actual["paths"]["body"])
                    self.assertEqual(nested in (layer or []), nested in actual["paths"]["body"])
                    self.assertEqual(len(unknown), len(actual["paths"]["indexes"]))
                    self.assertEqual(bool(unknown), actual["tokens"]["indexes"] > 0)

    def test_exact_read_uses_installed_body_without_selector_or_index(self):
        with tempfile.TemporaryDirectory() as name:
            project = Path(name)
            package = Path(shutil.copytree(PACKAGE, project / OWNER))
            ref = "references/instruction-decisions.md"
            selection = dict(role="task-agent", layer3_skills=[], professional_references=[ref], package=package)
            (package / "references/runtime/selector.json").unlink()
            (package / f"references/runtime/reference-records/{OWNER}.json").unlink()
            self.assertIn(ref, input_bytes(project, [], **selection)["paths"]["body"])
            (package / ref).unlink()
            with self.assertRaises(FileNotFoundError):
                input_bytes(project, [], **selection)
            (package / ref).symlink_to(PACKAGE / ref)
            with self.assertRaises(ValueError):
                input_bytes(project, [], **selection)
            with self.assertRaises(ValueError):
                input_bytes(project, ["../outside/file"])

    def test_new_contract_consumer_expands_only_its_affected_scope(self):
        with tempfile.TemporaryDirectory() as name:
            project = Path(name) / "sample"
            blank_project(project)
            module = project / "report"
            module.mkdir()
            (module / "AGENTS.md").write_text("Preserve the output order of A.")
            consumer = module / "fields.py"
            consumer.write_text("import json\nfrom pathlib import Path\n"
                                "source = Path(__file__).parents[1] / 'contracts/A.json'\n"
                                "fields = json.loads(source.read_text())['optional']\n")
            target = runpy.run_path(str(consumer))["source"]
            self.assertEqual(project / "contracts/A.json", target)
            target.write_text(json.dumps(dict(json.loads(target.read_text()), optional=["display_name"])))
            self.assertEqual(["display_name"], runpy.run_path(str(consumer))["fields"])
            for view in ("A", "B"):
                source = project / f"contracts/{view}.json"
                affected = [source.relative_to(project)]
                if source == target:
                    affected.append(consumer.relative_to(project))
                candidates = input_bytes(project, affected)["instruction_candidates"]
                expected = ["report/AGENTS.md"] if view == "A" else []
                self.assertEqual(expected, list(candidates))
                # The trial host applies ancestor instructions to the affected files.
                active = input_bytes(project, affected, effective_instructions=candidates)
                self.assertEqual(expected, active["paths"]["instructions"])


if __name__ == "__main__" and not sys.flags.interactive:
    unittest.main()
