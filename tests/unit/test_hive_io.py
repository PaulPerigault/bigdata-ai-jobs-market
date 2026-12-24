"""DDL and Parquet output of the processed tables, on a local path, without HDFS or a metastore."""

import os
import sys

import pytest

from etl.hive_io import write_processed_table
from etl.schema import RAW_SCHEMA
from etl.tables import build_competences, build_metiers, build_offres

METIERS = ["job_title STRING", "job_category STRING", "metier_id STRING"]
OFFRES = [
    "job_id STRING",
    "metier_id STRING",
    "experience_level STRING",
    "years_of_experience INT",
    "annual_salary_usd DOUBLE",
    "salary_min_usd DOUBLE",
    "salary_max_usd DOUBLE",
    "city STRING",
    "country STRING",
    "remote_work STRING",
    "company_size STRING",
    "industry STRING",
    "ai_salary_premium_pct DOUBLE",
    "demand_score INT",
    "posting_year INT",
    "posting_month INT",
]
COMPETENCES = ["job_id STRING", "competence STRING"]


class RecordingSpark:
    """Stands for the Hive session: keeps the statements instead of running them."""

    def __init__(self):
        self.statements = []

    def sql(self, statement):
        self.statements.append(statement)


class SchemaOnlyFrame:
    """Real schema, recorded write: the DDL check also runs where Spark cannot write files."""

    def __init__(self, df):
        self.schema = df.schema
        self.written = []
        self.write = self

    def mode(self, mode):
        self._mode = mode
        return self

    def parquet(self, path):
        self.written.append((self._mode, path))


def processed_frames(spark):
    raw = spark.createDataFrame([], RAW_SCHEMA)
    metiers = build_metiers(raw)
    return {
        "metiers": metiers,
        "offres": build_offres(raw, metiers),
        "competences": build_competences(raw),
    }


@pytest.mark.parametrize(
    ("table", "expected"),
    [("metiers", METIERS), ("offres", OFFRES), ("competences", COMPETENCES)],
)
def test_ddl_of_the_processed_tables(spark, table, expected):
    frame = SchemaOnlyFrame(processed_frames(spark)[table])
    hive = RecordingSpark()

    write_processed_table(hive, frame, "ai_jobs", table, "hdfs:///ai_jobs")

    assert frame.written == [("overwrite", "hdfs:///ai_jobs")]
    create_database, drop, ddl = hive.statements
    assert create_database == "CREATE DATABASE IF NOT EXISTS ai_jobs"
    assert drop == f"DROP TABLE IF EXISTS ai_jobs.{table}"
    head, _, rest = ddl.partition("(")
    columns, _, tail = rest.partition(")")
    assert head.split() == ["CREATE", "EXTERNAL", "TABLE", f"ai_jobs.{table}"]
    assert [" ".join(c.split()) for c in columns.split(",")] == expected
    assert tail.split() == ["STORED", "AS", "PARQUET", "LOCATION", "'hdfs:///ai_jobs'"]


@pytest.mark.skipif(
    sys.platform == "win32" and "HADOOP_HOME" not in os.environ,
    reason="Spark writes files on Windows only with winutils (HADOOP_HOME)",
)
def test_parquet_is_written_to_the_location(spark, tmp_path):
    location = (tmp_path / "competences").as_uri()
    frame = processed_frames(spark)["competences"]

    write_processed_table(RecordingSpark(), frame, "ai_jobs", "competences", location)

    assert spark.read.parquet(location).dtypes == frame.dtypes
