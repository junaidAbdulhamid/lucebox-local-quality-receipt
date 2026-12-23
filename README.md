# Local Quality Receipt

A standalone, offline experiment inspired by Lucebox's local inference workstation and release model. It is not affiliated with Lucebox and does not connect to its devices or inference engine. It evaluates supplied records only.

## Why

Comparing latency across releases can hide an output regression, a stale test revision, or a cloud fallback. Before calling a candidate a local-only improvement, compare the same cases and revisions, require local provenance for both records, and evaluate output against exact expected strings.

Lucebox describes its local engine and optional cloud advisor in [the platform page](https://www.lucebox.com/platform), publishes benchmark setups in [its open-source engine](https://github.com/Luce-Org/lucebox), and describes release health checks in [its system documentation](https://www.lucebox.com/system). This sample proposes a complementary small receipt for a fixed, exact-output task corpus; it makes no assertion that Lucebox lacks these protections.

## Run

Python 3.9+, standard library only.

```sh
python main.py demo.json
python -m unittest -v
```

The demo intentionally exits 1 (HOLD). Exit 0 is PASS; exit 2 is malformed input. CLI writes one JSON report or an input error to stderr.

## Input and output

The JSON manifest has a nonempty `cases` list and two runs, `baseline` and `candidate`, each with a descriptive `release` and a `records` list. Case entries contain unique `id`, `revision`, and exact nonempty `expected` text. Run entries each contain `id`, `revision`, string `output`, nonnegative integer `latency_ms` (maximum 1 billion), and `route` (`local` or `cloud`). Missing records, stale revisions, or cloud routes are excluded and trigger HOLD. Unexpected IDs, invalid fields and duplicate records are input errors. Release and route labels are supplied metadata, not attestations.

Every pair passing the scope check is classified as preserved, fixed, regression, or both_wrong. The report includes matched coverage, exact-output counts, and median *paired* latency delta (candidate minus baseline), with null when no pairs match. The verdict is PASS only when every case is matched and candidate outputs are all correct. Faster latency is descriptive, not a PASS condition.

## Synthetic fixture

Five fictional library title tasks. Three local-only, revision-matched pairs: one preserved, one fixed, one regression. One candidate revision is stale and one candidate route is cloud. Both matched runs have 2/3 exact matches, hiding the individual regression. Matched median latency delta is -100 ms, yet the verdict is HOLD. All timings and outputs are hand-authored synthetic records; no models, GPUs, live hardware, real costs, energy usage, or actual performance were measured.

## Limits

No claim of semantic correctness, real-world latency, statistical significance, genuine local provenance, or integration with the company's hardware or code. Exact title formatting is intentionally a narrow, reproducible toy task; production evaluation would need its own versioned dataset, independently verified route metadata, repeated trials and workload-specific acceptance checks. No network calls.
