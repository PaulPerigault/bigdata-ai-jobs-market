# 0007. The metier reference keeps one row per job title

- **Status:** accepted
- **Date:** 2026-12-24

## Context

`build_metiers` (src/etl/tables.py) selected the distinct (job_title, job_category)
pairs. The same title appears under two categories in the cleaned data, so it got
two rows carrying the same `metier_id` (a hash of the title alone). `build_offres`
then joins offers to that reference on `job_title`: every offer of a duplicated
title matched both rows and was counted twice in the processed tables. The unit
test added with this change reproduces it: 3 offers where "AI Engineer" appears
under "Engineering" (J1, J2) and "Data" (J3) came out as 6 rows.

## Decision

- One rule decides the category of a title: the category with the most offers for
  that title (majority count), ties broken alphabetically on `job_category`. The
  reference then has exactly one row per `job_title`.
- `metier_id` is unchanged: `sha2(job_title, 256)` truncated to 16 hex characters.
  It depends on the title only, so deduplicating rows cannot create or lose ids.
- `build_offres` counts the offers before and after the join, prints both numbers,
  and raises when they differ. A one-row-per-title reference makes the left join
  count-preserving, so any difference is a regression.

## Consequences

- Offer counts, salary aggregates and demand metrics no longer double-count the
  titles that span two categories.
- The reference shows a single category per title; the minority signal stays in
  the cleaned layer, where each offer keeps its own `job_category`.
- The two counts in `build_offres` trigger two extra passes over the lineage on
  every run. Accepted: the invariant matters more than the extra passes, and the
  unit tests pin it.

## Alternatives rejected

- Alphabetical minimum category: deterministic but arbitrary, it ignores which
  category carries most offers of the title.
- `dropDuplicates("job_id")` after the join: hides the symptom; the reference
  still has two rows per title and every other consumer of it keeps double
  counting.
- Join on (job_title, job_category): restores the offer count but leaves two
  `metiers` rows with the same `metier_id`, so the dimension stays duplicated and
  downstream joins on `metier_id` (Hive output) still double-count.

## Main risk and mitigation

Risk: a title whose categories have equal counts resolves alphabetically, which
can pick a category no offer majority suggests. Mitigation: the tie-break is
explicit and stable across runs, the unit test pins the majority case
("Engineering" wins 2 against 1), and the count check in `build_offres` fails
loudly if the join ever multiplies rows again.
