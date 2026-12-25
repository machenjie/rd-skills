# Form Validation Design Checklist

- Select mode: basic field contract, async validation, side-effecting submit, error mapping, multi-step/bulk, or security-sensitive form.
- Inspect current form, backend schema/handler, API error contract, tests, stories, repository inspection, prior task evidence, and validation freshness.
- Treat prior source, diff, or validation assumptions as confirmed facts once current source and validation verify them; otherwise record them as unverified residual risk.
- For changed form rules, separate UX feedback from correctness, security, and business rules. For authoritative rules, name the backend schema, handler, or policy owner plus bypass or denied-case proof.
- Keep authoritative policy enforcement at the backend schema or trusted server boundary. Frontend validation may mirror disclosure-safe UX hints from that schema without diverging or replacing server-side authorization and correctness checks.
- Define validation timing for change, blur, submit, async check, and server response.
- Cancel or ignore stale async validation results.
- Prevent duplicate submits and define idempotency where side effects are possible.
- Specify CSRF/session protection for browser mutation forms.
- After failure or timeout, recover non-sensitive input that the current identity and retention policy still permit. Exercise recovery across session or permission loss and verify credentials and newly inaccessible fields are cleared.
- Map backend errors to field-level or form-level messages.
- Define partial failure behavior for batch or multi-step submissions.
- Map every field rule, async check, submit state, backend error, CSRF/idempotency control, and partial-failure path to validation evidence or residual risk.
- Add tests for invalid input, async validation, duplicate submit, and partial failure recovery.
- Name handoff boundaries and evidence limits so form-design output is not over-claimed as backend implementation, browser/a11y validation, legal copy approval, or production race proof.
