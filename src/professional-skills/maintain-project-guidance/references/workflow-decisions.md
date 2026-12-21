# Choosing and testing a local workflow

Start with the consumer outcome and the nearest working procedure.

## Workflow decisions

- **Responsibility.** Identify the independent deliverable. Reuse an existing command, manual or workflow when it already covers the outcome. Keep general engineering methods upstream.
- **Trigger.** Describe the desired outcome in natural task language. Make the distinguishing action visible among adjacent workflows without relying on the Skill name.
- **Exclusion.** Contrast a near miss with the real task. Exclude explanation-only edits from generation even when they mention the same contract.
- **Inputs.** Locate the authoritative source and validated parameters. Stop the dependent step for missing input instead of guessing a version or module.
- **Prerequisites.** Confirm environment, versions, dependencies and permissions. With a missing generator, report the blocked output and preserve existing bindings.
- **Method.** Verify the working directory, actual command, arguments and sequence against project sources. Generator input edits precede consumer rebuilds.
- **Branches.** Map observable signals to continue, switch, skip or stop. If the source is unchanged, skip regeneration unless a relevant tool or output changed.
- **Rationale.** Could a fresh executor tell from the workflow why a choice matters, what it costs and which evidence would switch it? Repair a correct action that leaves its material rationale or reversal condition in review notes.
- **Recovery.** Diagnose the failure signal before retry. Partial writes require reconciliation first. Forbid blind retries, limit restoration to owned changes and seek help for unknown effects or authority.
- **Output.** Name the artifact, location, success signal and protected behavior. Check that unrelated clients and hand-maintained sections remain unchanged.
- **Verification.** Compare normal, boundary and failure results with independent expectations. A successful exit proves little if bindings lack the field or a forbidden version passes.

Check reliability, scope, freshness and conflicts against current project obligations. Preserve working branches outside the change and verify the combined entry and workflow after edits.
