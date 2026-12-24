"""Lecture du CSV RAW avec contrôle de l'en-tête et des valeurs illisibles (ADR 0006)."""

from itertools import zip_longest

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import StringType, StructField, StructType

from etl.schema import RAW_SCHEMA

# Highest accepted share of unparsable values among the non-empty values of one column.
MAX_BAD_SHARE = 0.01


def _check_header(found: list[str]) -> None:
    pairs = zip_longest(RAW_SCHEMA.fieldNames(), found)
    diffs = [
        f"colonne {position} : attendu {expected!r}, trouvé {actual!r}"
        for position, (expected, actual) in enumerate(pairs, start=1)
        if expected != actual
    ]
    if diffs:
        raise ValueError("En-tête CSV différent de RAW_SCHEMA. " + " ; ".join(diffs))


def _value_counts(df: DataFrame, columns: list[str]) -> dict[str, int]:
    return df.select([F.count(F.col(c)).alias(c) for c in columns]).collect()[0].asDict()


def read_raw(spark: SparkSession, path: str) -> DataFrame:
    """Retourne le CSV typé par RAW_SCHEMA, ou lève ValueError s'il ne lui correspond pas."""
    _check_header(spark.read.csv(path, header=True).columns)

    df = spark.read.csv(path, header=True, schema=RAW_SCHEMA)
    text_schema = StructType([StructField(name, StringType()) for name in RAW_SCHEMA.fieldNames()])
    df_text = spark.read.csv(path, header=True, schema=text_schema)

    # The CSV parser turns a malformed value into null: compare non-null counts, text vs typed.
    typed = [f.name for f in RAW_SCHEMA.fields if f.dataType != StringType()]
    filled = _value_counts(df_text, typed)
    parsed = _value_counts(df, typed)

    errors = []
    for column in typed:
        bad = filled[column] - parsed[column]
        if bad > MAX_BAD_SHARE * filled[column]:
            errors.append(
                f"{column} : {bad} valeurs illisibles sur {filled[column]} "
                f"({bad / filled[column]:.1%})"
            )
    if errors:
        raise ValueError(
            f"Trop de valeurs illisibles (seuil {MAX_BAD_SHARE:.0%} par colonne). "
            + " ; ".join(errors)
        )
    return df
