# AGENTS.md

Rules of this repository, for humans and coding agents; `CLAUDE.md` imports this file. In a conflict: this file, then house
skills, then `encre-*` skills, then third-party skills. A skill is method, not authority.

`bigdata-ai-jobs-market` is a Big Data chain (HDFS, Hive, Spark, Jupyter) over a public AI job-market dataset, a course project
rebuilt to be reproducible. The Go code in `dev/` and `tools/` is tooling only: a Go file elsewhere is a review
stop (ADR 0001).

## Checks

- Run `task test` first to know the baseline, and finish with `task verify`, which is what CI runs. `task --list` shows the rest. Never raise a limit or weaken a rule, a test or a check to get a
  green build: fix the cause.
- Spark tests need Java 11 or 17. `task test` finds or installs it (`task jdk`, ADR 0005) and sets `REQUIRE_SPARK=1`, so they
  fail instead of skipping. On Windows, use Python 3.11 (ADR 0003).
- Report Spark and Docker results as run or not run, never assumed.
- README output is captured from a real run, with its date. `task check:docs` checks the documentation.

## Code

- Transformations are functions on DataFrames in `src/etl/`, with an injected Spark session. The notebook calls them or
  reproduces their steps traceably; it is never the only place where logic lives, and its outputs are not committed.
- Each rule that drops or fixes rows is counted and printed. `metier_id` stays deterministic (`sha2`).
- Test data is synthetic with a fixed seed (`task data:gen`, replayed by `task data:check`). No public network in tests, nothing left open.
- Real data is never committed. Before using it: `task data:raw:check`.
- Compose images are pinned by digest, workflow actions by SHA. No script of any kind: tooling is Go run by Task.

## README context

The `Context` section states the period, the origin, the motivation and what the modernization changed, with cited evidence.
Write "undocumented motivation" rather than an invention. Never write the name of a team member, a teacher or a client: say
"the team" or "the course supervisor".

## Git

- Branch, pull request, green `ci`, squash merge. Never push to `main`.
- Conventional Commits, lower-case subject of at most 72 characters, no tool signature.
- An agent may push branches, open pull requests, manage issues and merge a pull request once every check has finished and is
  green, under the rules of the owner's harness. Releases, tags, settings and visibility stay the owner's, and so does any
  `plan` or `apply`. Reading with `gh` is fine. Never merge a release pull request.

## Guardrails

- Do not read or write `.env*`.
- A refusal from `.claude/settings.json` or a hook is a stop, not something to work around.
- The skills of `.claude/skills/` are locked copies of the workspace catalogue, checked by `task skills:verify`: fix the
  catalogue, never a copy. A third-party skill is audited before it enters the catalogue.
