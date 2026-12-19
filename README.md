# Deadline Warning Audit

A request can finish its HTTP exchange in less than a millisecond and still miss a 250 ms deadline. This GitHub Action compares each tagged k6 HTTP duration with the time from **scheduled arrival to response receipt**. The check fails when scheduled misses exceed your budget or the required timing pairs are incomplete.

## Try four requests

Save this workflow in `.github/workflows/deadline-example.yml` on the default branch and run it from the Actions tab. The bundled synthetic capture needs no checkout, k6 installation, credentials or live service.

```yaml
name: Try Deadline Warning Audit
on: workflow_dispatch
permissions: {}
jobs:
  replay:
    runs-on: ubuntu-24.04
    timeout-minutes: 3
    steps:
      - name: Compare both clocks
        id: audit
        uses: manpreet712/deadline-warning-audit-action@c84cee0733e60be5a1a3277dfe647a1b77ee89fc
        with:
          sample: 'true'
          max-misses: '1'
```

Open the job summary. All four HTTP durations fall below 250 ms. One request was due at 150 ms and its response arrived at 552 ms. The HTTP duration was 0.908 ms, yet **402 ms** elapsed from scheduled arrival. The budget of one passes. Change `max-misses` to `'0'` and the same capture fails.

## Check a capture you control

Use a Linux runner with Bash and Python 3.11 or newer available as `python3`. After a successful instrumented k6 test, point the action at the workspace directory containing both input files. For example, place the files in a separate review job without deployment credentials and add this step.

```yaml
- name: Check my scheduled deadline
  id: audit
  uses: manpreet712/deadline-warning-audit-action@c84cee0733e60be5a1a3277dfe647a1b77ee89fc
  with:
    capture: local/run
    max-misses: '0'
    summary: 'false'
```

1. Write [plan.json](https://github.com/manpreet712/deadline-warning-audit-action/blob/main/examples/plan.json) before the run. Include the run ID, deadline in whole milliseconds, workload names, groups and scheduled slots. Keep the plan independent of the requests that finish.
2. Use the [k6 timing module](https://github.com/manpreet712/deadline-warning-audit-toolkit/blob/v1.1.0/examples/k6/ADAPTER.md) in a single local k6 process. Start the clock at the planned workload origin, before any queueing. Record one successful HTTP 200 exchange and one receipt per planned slot.
3. Save the full tagged k6 JSON stream as `raw.ndjson` beside the plan. The [single-run guide](https://github.com/manpreet712/deadline-warning-audit-toolkit/blob/v1.1.0/examples/k6/single/README.md) explains the tags and clock. A summary alone cannot provide the required pairs.

## Inputs

| Input | Default | Purpose |
| --- | --- | --- |
| `max-misses` | Required | Inclusive count of allowed scheduled misses. Supply a nonnegative whole number without signs, spaces or leading zeros. |
| `capture` | Empty | Workspace-relative directory with both files. Required unless you select the sample. |
| `sample` | `'false'` | Set to `'true'` to run only the built-in example. Omit `capture` in this mode. |
| `summary` | `'true'` | Set to `'false'` to suppress the job summary. Step outputs remain available. |

## Interpret the result

A request is late **at or above** the deadline. Only scheduled misses count toward the budget. Read `steps.audit.outputs.decision` and `steps.audit.outputs.exit-code` for the result when using `id: audit`.

| Decision | Exit | Step | Meaning |
| --- | ---: | --- | --- |
| PASS | 0 | Succeeds | Scheduled misses are within budget. |
| FAIL | 1 | Fails | Scheduled misses exceed the budget. |
| INVALID | 2 | Fails | No score. Check inputs, missing or duplicate timing pairs, tag mismatches, reported failures or dropped iterations. |

For a scored capture the action also emits `requests`, `deadline-ms`, `max-misses`, `http-misses`, `scheduled-misses` and `scheduled-only-misses`. The last count covers late requests whose HTTP durations are below the deadline. Those six outputs are empty on INVALID. The `synthetic` flag indicates selection of the built-in sample. It cannot establish the origin of a supplied capture.

## Security and scope

- The evaluator reads local files offline, uses the Python standard library and never starts a load test or changes a deployment. It requires no token or secrets. Pin the action to a reviewed full commit SHA and give the job only the permissions its other steps require.
- Use trusted plans and bounded captures. Confirm k6 exited successfully and the test collected all scheduled work. The check cannot detect requests omitted from the plan or verify the clock origin. A pass covers only this timing budget.
- Keep raw exports, service URLs and private identifiers out of shared repositories and logs. Reports contain aggregate numbers and fixed messages. The runner may display input paths. Use an isolated job without deployment credentials and treat absent outputs as an incomplete check.

## Source and support

The single-run calculation and synthetic example come from [Deadline Warning Audit Toolkit v1.1.0](https://github.com/manpreet712/deadline-warning-audit-toolkit/tree/73663cf73b84a669445554083ba628f769c33d88). The toolkit also covers capacity warnings and intervention trade-offs. Run `python3 -B -m unittest discover -v` from this action's checkout to verify the wrapper locally.

[Report a functional problem](https://github.com/manpreet712/deadline-warning-audit-action/issues) with a synthetic reproduction, expected result and observed decision. Keep actual captures private. For security concerns, use the [private reporting instructions](https://github.com/manpreet712/deadline-warning-audit-action/security/policy).

Apache-2.0 · Manpreet Singh Sachdeva, independent researcher. OpenAI Codex assisted with implementation, tests and documentation. No affiliation with Grafana Labs is implied.
