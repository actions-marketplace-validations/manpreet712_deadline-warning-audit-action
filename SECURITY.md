# Security policy for Deadline Warning Audit

## Report a concern privately

Use [GitHub private reporting](https://github.com/manpreet712/deadline-warning-audit-action/security/advisories/new) to reach the maintainer. Include the action version or commit, runner and Python versions, expected behavior and potential impact. Use a minimal synthetic example. Omit credentials, internal names, operational records and workflow logs. Keep security reports out of public issues.

## Use the action in CI

- Review and pin the full commit SHA. Check the release notes and changes before updating. The maintainer evaluates reports against the latest 1.x release.
- Use a separate, short-lived Linux job. The action needs no network service, cloud account or deployment credentials. Use `permissions: {}` for the bundled example, or `contents: read` for a checkout with `persist-credentials: false`.
- Supply trusted inputs from one run. Avoid privileged jobs with unreviewed pull request content. Workflow inputs and file paths may appear in runner logs. Use neutral names and restrict access to sensitive results.
- The optional job summary contains aggregate results. Set `summary: 'false'` to suppress it. The step still emits outputs and a status message. Review who can see those outputs before recording or exporting them.
- Preserve a failed step and treat an absent result as incomplete. Use `continue-on-error` only in an isolated rehearsal that explicitly checks the expected outcome.

## Limits

Use a predeclared plan and a complete, authorized single-run k6 export. Verify that k6 completed successfully. Keep endpoints, raw metrics and tags private. An invalid capture cannot establish compliance with the miss budget.
