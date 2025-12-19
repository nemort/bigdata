import sys
import socketserver
from pathlib import Path
from pyspark.sql import SparkSession
from pyspark.sql.functions import col, trim, lower, count, desc


if not hasattr(socketserver, "UnixStreamServer"):
    socketserver.UnixStreamServer = socketserver.TCPServer


def main(input_path: str, output_dir: str):
    spark = (
        SparkSession.builder
        .appName("GeniusMusicGenres")
        .master("local[*]")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.sql.shuffle.partitions", "8")
        .getOrCreate()
    )

    # Читаем CSV с опцией multiLine=true для корректной обработки текстов песен
    df = (
        spark.read
        .option("header", "true")
        .option("escape", '"')
        .option("quote", '"')
        .option("multiLine", "true") 
        .csv(input_path)
        .select("id", "tag")
    )

    # Валидные жанры для фильтрации (опционально, но полезно для чистоты)
    VALID_GENRES = ["pop", "rap", "rock", "rb", "country", "misc"]

    df_genres = (
        df
        .where(col("tag").isNotNull() & col("id").isNotNull())
        .withColumn("tag", lower(trim(col("tag"))))
        .dropDuplicates(["id"]) # Убираем дубликаты песен
        .where(col("tag").isin(VALID_GENRES))
    )

    result = (
        df_genres
        .groupBy("tag")
        .agg(count("id").alias("song_count"))
        .orderBy(desc("song_count"))
    )

    out_dir = Path(output_dir)
    (
        result
        .coalesce(1)
        .write
        .option("header", "true")
        .mode("overwrite")
        .csv(str(out_dir))
    )

    print("=== TOP 5 GENRES (SPARK) ===")
    result.show(5, truncate=False)

    spark.stop()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: spark_music_job.py <input_csv> <output_dir>")
        sys.exit(1)

    input_csv = sys.argv[1]
    output_dir = sys.argv[2]
    main(input_csv, output_dir)
