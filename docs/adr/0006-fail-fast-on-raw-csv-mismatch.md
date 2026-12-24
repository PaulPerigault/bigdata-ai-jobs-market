# 0006. Fail fast when the raw CSV does not match the schema

- **Status:** accepted
- **Date:** 2026-12-24

## Context

`spark.read.csv(header=True, schema=RAW_SCHEMA)` applies the schema by position and turns a malformed value into null.
A renamed or moved column, or a changed type, would reach the processed tables unnoticed.

## Decision

`src/etl/loading.py` stops the ETL with a `ValueError` when:

- the header differs from `RAW_SCHEMA` (names and order, exact match);
- in one typed column, more than 1% (`MAX_BAD_SHARE`) of the non-empty values fail to parse.

Unparsable values are counted as the difference between the non-null counts of a text read and of the typed read, so
both use the Spark CSV parser of the job. Empty values are not counted. No row is rejected here: `clean` is unchanged.

## Consequences

- The job reads the file more than once (header, text, typed). The real file has 1500 rows.
- Up to 1% of bad values per column still become null without a message.
- The notebook reads the CSV on its own and is not covered.

## Alternatives rejected

- A share over the whole file: one fully broken column out of 25 weighs only a few percent.
- `mode="FAILFAST"`: stops at the first bad value, without a count or a threshold.
- A cast of text columns: `cast` does not follow the same parsing rules as the CSV reader.
