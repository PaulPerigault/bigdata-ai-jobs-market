from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F


def build_metiers(df_cleaned: DataFrame) -> DataFrame:
    """Référentiel des métiers distincts, une ligne par job_title.

    metier_id est un hash déterministe (sha2(job_title, 256) tronqué à 16
    caractères hex) et non monotonically_increasing_id() : ce dernier
    n'est stable ni entre exécutions ni entre partitions (docs/project-notes.md).

    Un même titre peut apparaître sous deux catégories dans les données
    nettoyées. La catégorie retenue est celle qui couvre le plus d'offres du
    titre, départagée par l'ordre alphabétique en cas d'égalité
    (docs/adr/0007) : sans cette règle le titre joint deux lignes du
    référentiel et ses offres sont comptées deux fois dans build_offres.
    """
    per_category = df_cleaned.groupBy("job_title", "job_category").count()
    rank = Window.partitionBy("job_title").orderBy(
        F.col("count").desc(), F.col("job_category").asc()
    )
    return (
        per_category.withColumn("rank", F.row_number().over(rank))
        .filter(F.col("rank") == 1)
        .select(
            "job_title",
            "job_category",
            F.substring(F.sha2(F.col("job_title"), 256), 1, 16).alias("metier_id"),
        )
    )


def build_offres(df_cleaned: DataFrame, df_metiers: DataFrame) -> DataFrame:
    """Une ligne par offre, avec son metier_id joint sur le titre.

    Le nombre d'offres est imprimé avant et après la jointure puis vérifié :
    le référentiel a une ligne par titre (docs/adr/0007), donc la jointure
    left ne doit jamais multiplier ni perdre de lignes.
    """
    df_offres = df_cleaned.join(
        df_metiers.select("job_title", "metier_id"), on="job_title", how="left"
    ).select(
        "job_id",
        "metier_id",
        "experience_level",
        "years_of_experience",
        "annual_salary_usd",
        "salary_min_usd",
        "salary_max_usd",
        "city",
        "country",
        "remote_work",
        "company_size",
        "industry",
        "ai_salary_premium_pct",
        "demand_score",
        "posting_year",
        "posting_month",
    )
    before = df_cleaned.count()
    after = df_offres.count()
    print(f"build_offres: {before} offres avant la jointure, {after} après")
    if after != before:
        raise ValueError(f"jointure multiplie les offres: {before} avant, {after} après")
    return df_offres


def build_competences(df_cleaned: DataFrame) -> DataFrame:
    """Une ligne par couple (job_id, compétence).

    dropDuplicates() : `required_skills` liste parfois deux fois la même
    compétence pour une offre (ex. "Python|SQL|SQL") — sans dédoublonnage,
    `explode()` produit une ligne en double par occurrence (trouvé lors de
    l'audit HDFS/Hive du 18/09/2026 : 9548 lignes pour seulement 9428
    couples distincts, voir docs/project-notes.md).
    """
    return df_cleaned.select(
        F.col("job_id"),
        F.explode(F.split(F.col("required_skills"), "\\|")).alias("competence"),
    ).dropDuplicates(["job_id", "competence"])
