import gen_sample
import pytest

from etl.loading import read_raw


def write_sample(tmp_path, header=None, column=None, bad_rows=0):
    """Copy of the synthetic sample with a new header or with bad values in one column."""
    rows = gen_sample.build_rows()
    for row in rows[:bad_rows]:
        row[gen_sample.HEADER.index(column)] = "n/a"
    path = tmp_path / "raw.csv"
    lines = [",".join(cells) for cells in [header or gen_sample.HEADER, *rows]]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(path)


def test_renamed_column_fails_and_is_named(spark, tmp_path):
    header = ["salary" if name == "annual_salary_usd" else name for name in gen_sample.HEADER]

    with pytest.raises(ValueError, match="attendu 'annual_salary_usd', trouvé 'salary'"):
        read_raw(spark, write_sample(tmp_path, header=header))


def test_unparsable_numbers_fail_with_their_count(spark, tmp_path):
    path = write_sample(tmp_path, column="annual_salary_usd", bad_rows=3)

    with pytest.raises(ValueError, match="annual_salary_usd : 3 valeurs illisibles sur 60"):
        read_raw(spark, path)


def test_bad_values_at_the_threshold_are_accepted(spark, tmp_path, monkeypatch):
    monkeypatch.setattr("etl.loading.MAX_BAD_SHARE", 0.05)
    path = write_sample(tmp_path, column="demand_score", bad_rows=3)  # exactly 5% of 60

    assert read_raw(spark, path).filter("demand_score IS NULL").count() == 3
