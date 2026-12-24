# 0002. A synthetic sample instead of the dataset

- **Status:** accepted, updated on 2026-12-24 (licence known, download task)
- **Date:** 2026-11-13

## Context

The pipeline runs on a Kaggle dataset (1500 rows, 383 900 bytes). Its public page does not state a licence (read on
2026-11-13), so redistribution is not clearly allowed. The original repository never committed the file (`data/raw/`
was ignored), but one branch of its history did. The tests and `task demo` need data that works offline.

## Decision

- The real file is not committed. `task data:raw:check` verifies a local copy by SHA-256, size and line count;
  `data/README.md` documents source, licence status and how to obtain it.
- A seeded generator (`data/gen_sample.py`) writes 60 invented rows with the same 25 columns to `data/sample/`.
  `task data:check` replays it and fails on drift. Tests and `task demo` use it.
- Reopen the question when the licence is clarified (issue in the backlog): a clear permissive licence would allow a
  checksum-verified download task or a real sample.

## Update of 2026-12-24

- The page declares a licence: `"license": {"@type": "CreativeWork", "name": "CC0: Public Domain", "url":
  "https://creativecommons.org/publicdomain/zero/1.0/"}` in its metadata, and `"licenseName": "CC0: Public Domain"` in the
  public API of Kaggle (version 1, 383 900 bytes). Redistribution is allowed.
- The file can be downloaded without an account. The bytes are the ones the project was built on (same SHA-256).
- Decision: `task data:raw:fetch` downloads and checks the file. It is still not committed: the tests do not need it, and
  the author of the dataset does not say where the offers come from, so CC0 is their statement, not a proof.

## Consequences

- Anyone can run the tests and the demo offline. The figures of the report need the real file, one command away.
- The sample proves the plumbing, not the analysis: its statistics mean nothing.

## Alternatives rejected

- Commit the real CSV (384 KB): no gain in testing, and its origin is not documented.
- Commit a 50-row excerpt of the real file: same reason.
- Download it in CI: the tests would depend on a site we do not control.

## Main risk and mitigation

Risk: the generator drifts from the real schema. Mitigation: `tests/unit/test_sample_data.py` compares the sample header with
`RAW_SCHEMA`, and the smoke test runs the real cleaning and table code on it.
