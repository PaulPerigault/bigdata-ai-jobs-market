"""Hive versus Spark SQL on PERCENTILE_APPROX, from the Hive 2.3.2 source.

`NumericHistogram.quantile`, the median path of `PERCENTILE_APPROX` with 10 000
bins: with at most 10 000 distinct values, each bin holds one distinct value x and
its count y. Hive walks the sorted bins, adding the counts, until the running
count reaches q * n. In that bin b it returns
x[b-1] + (q*n - count_before_b) * (x[b] - x[b-1]) / y[b], or x[0] when b is the
first bin. So Hive interpolates between two neighbouring values, while Spark SQL
returns a value that exists in the data: the smallest one whose rank reaches
q * n. On the real dataset: 179421 on Hive, 180000 on Spark SQL.
"""

import csv
from collections import Counter
from pathlib import Path

import pytest

MAX_BINS = 10_000  # the histogram size of PERCENTILE_APPROX in Hive 2.3.2
SAMPLE = Path(__file__).parents[2] / "data" / "sample" / "ai_jobs_sample.csv"


def hive_percentile_approx(values, q):
    """Percentile of Hive 2.3.2, NumericHistogram.quantile with 10 000 bins.

    With at most 10 000 distinct values each bin holds one distinct value x and
    its count y. Walk the sorted bins, adding the counts, until the running
    count reaches q * n. In that bin b return
    x[b-1] + (q*n - count_before_b) * (x[b] - x[b-1]) / y[b], or x[0] when b is
    the first bin. ValueError on an empty list, or on more distinct values
    than bins.
    """
    if not values:
        raise ValueError("no percentile of an empty list")
    counts = Counter(values)
    distinct = sorted(counts)
    if len(distinct) > MAX_BINS:
        raise ValueError(f"{len(distinct)} distinct values, over {MAX_BINS} bins")
    target = q * len(values)
    before = 0
    for b, x in enumerate(distinct):
        y = counts[x]
        if before + y >= target:
            if b == 0:
                return float(distinct[0])
            return distinct[b - 1] + (target - before) * (x - distinct[b - 1]) / y
        before += y
    return float(distinct[-1])  # only reachable when q > 1


@pytest.mark.parametrize(
    ("values", "q", "expected"),
    [
        # one value: the walk stops in the first bin, which returns x[0] = 10
        ([10], 0.5, 10.0),
        # two values, q = 0.75: n = 2, target = 1.5, reached in bin 1 (x = 20,
        # y = 1): 10 + (1.5 - 1) * (20 - 10) / 1 = 15
        ([10, 20], 0.75, 15.0),
        # even count, q = 0.5: n = 4, target = 2.0, reached in bin 1 (x = 2,
        # y = 1): 1 + (2.0 - 1) * (2 - 1) / 1 = 2
        ([1, 2, 3, 4], 0.5, 2.0),
        # odd count, q = 0.5: n = 3, target = 1.5, reached in bin 1 (x = 2,
        # y = 1): 1 + (1.5 - 1) * (2 - 1) / 1 = 1.5
        ([1, 2, 3], 0.5, 1.5),
        # repeated values at the median, q = 0.5: n = 5, target = 2.5, bins
        # x = [5, 10, 20] and y = [1, 3, 1], reached in bin 1 (x = 10, y = 3):
        # 5 + (2.5 - 1) * (10 - 5) / 3 = 7.5, below 10 by the interpolation
        ([5, 10, 10, 10, 20], 0.5, 7.5),
    ],
)
def test_hive_percentile_approx_hand_computed(values, q, expected):
    assert hive_percentile_approx(values, q) == pytest.approx(expected)


def test_hive_percentile_approx_rejects_outside_its_domain():
    with pytest.raises(ValueError):
        hive_percentile_approx([], 0.5)
    with pytest.raises(ValueError):
        hive_percentile_approx(list(range(MAX_BINS + 1)), 0.5)


def test_hive_formula_against_spark_sql_on_the_sample(spark):
    with SAMPLE.open(newline="", encoding="utf-8") as f:
        salaries = [float(r["annual_salary_usd"]) for r in csv.DictReader(f)]
    frame = spark.createDataFrame([(s,) for s in salaries], ["annual_salary_usd"])
    frame.createOrReplaceTempView("offers")
    row = spark.sql(
        "SELECT AVG(annual_salary_usd) AS avg_salary, COUNT(*) AS n, "
        "PERCENTILE_APPROX(annual_salary_usd, 0.5) AS median FROM offers"
    ).collect()[0]
    assert row["n"] == len(salaries)
    assert row["avg_salary"] == pytest.approx(sum(salaries) / len(salaries))

    spark_median = float(row["median"])
    assert spark_median in set(salaries)  # Spark returns a value from the data

    hive_median = hive_percentile_approx(salaries, 0.5)
    assert hive_median <= spark_median  # Hive lands at or below the Spark value
    distinct = sorted(set(salaries))
    index = distinct.index(spark_median)
    assert index > 0  # the median is not the minimum salary on this data
    assert spark_median - hive_median <= distinct[index] - distinct[index - 1]

    # What this does not prove: the real Hive engine is not started here. The
    # Python port above stands for Hive 2.3.2, Spark runs in local mode, so the
    # test checks the two rules against each other, not against a Hive server.
