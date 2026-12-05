# Language Idiom Enforcement Checklist

- Identify the selected language, repository-local conventions, and applicable standard-library and established ecosystem conventions.
- Review error handling, type modeling, resource ownership, and module boundaries.
- Check concurrency style and lifecycle management.
- Detect hallucinated APIs and copied patterns from other languages.
- Verify formatter, linter, and static checks.
- Document justified deviations.
- Link language-specific usage capability when applicable.

## Comment Syntax And Clarity Handoff

- When current repository or toolchain authority requires documentation for a changed public API, use its language-standard format: godoc, rustdoc, JSDoc, Javadoc/KDoc, Python docstrings, or the project C++ convention.
- Apply only repository-required public contract fields and examples; do not invent universal comment coverage from a generic style guide.
- Verify the required public documentation with the repository's documentation build, linter, or public-surface check.
- Refer discretionary explanations of tests, fixtures, private code, and invariants to `code-clarity-maintainability`. That owner decides whether naming, extraction, or a comment best explains the behavior.
