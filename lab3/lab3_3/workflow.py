import luigi
from pathlib import Path
import subprocess
import sys
import glob
import pandas as pd
import datetime
import os
import shutil


PROJECT_ROOT = Path(r"C:\Users\nemort\Documents\Code\study\bigdata")
RAW_PATH = PROJECT_ROOT / "song_lyrics.csv"
LAB3_DATA_DIR = PROJECT_ROOT / "lab3" / "data"

TMP_SPARK_DIR = LAB3_DATA_DIR / "tmp" / "spark_music"
TMP_HADOOP_DIR = LAB3_DATA_DIR / "tmp" / "hadoop_music"

MART_SPARK_PATH = LAB3_DATA_DIR / "marts" / "music_genres_spark.csv"
MART_HADOOP_PATH = LAB3_DATA_DIR / "marts" / "music_genres_hadoop.csv"

PYSPARK_SCRIPT = PROJECT_ROOT / "lab3" / "lab3_3" / "spark_music_job.py"

HADOOP_SCRIPTS_DIR = PROJECT_ROOT / "lab3" / "lab3_1"
MAPPER_PATH = HADOOP_SCRIPTS_DIR / "mapper.py"
REDUCER_PATH = HADOOP_SCRIPTS_DIR / "reducer.py"


PYTHON_EXE = sys.executable  

HADOOP_HOME = os.environ.get("HADOOP_HOME")

if HADOOP_HOME is None:
    print("ВНИМАНИЕ: Переменная HADOOP_HOME не найдена!")
    print("Скрипт попытается продолжить, но возможна ошибка.")

HADOOP_STREAMING_JAR = None
if HADOOP_HOME:
    potential_jars = list((Path(HADOOP_HOME) / "share/hadoop/tools/lib").glob("hadoop-streaming-*.jar"))
    if potential_jars:
        HADOOP_STREAMING_JAR = potential_jars[0]
    else:
        print("ВНИМАНИЕ: Не найден hadoop-streaming-*.jar")

HADOOP_CMD = Path(HADOOP_HOME) / "bin" / "hadoop.cmd" if HADOOP_HOME else "hadoop"


class RunSparkMusicJob(luigi.Task):
    run_date = luigi.DateParameter(default=datetime.date.today())

    def output(self):
        return luigi.LocalTarget(TMP_SPARK_DIR / "_SUCCESS")

    def run(self):
        if TMP_SPARK_DIR.exists():
            shutil.rmtree(TMP_SPARK_DIR)
        TMP_SPARK_DIR.parent.mkdir(parents=True, exist_ok=True)

        # Проверка существования скрипта перед запуском
        if not PYSPARK_SCRIPT.exists():
            raise FileNotFoundError(f"Не найден скрипт Spark: {PYSPARK_SCRIPT}")

        cmd = [
            PYTHON_EXE,
            str(PYSPARK_SCRIPT),
            str(RAW_PATH),
            str(TMP_SPARK_DIR),
        ]

        print(f"[Spark] Запуск: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            print("[Spark] ОШИБКА!")
            print(result.stderr)
            raise RuntimeError("PySpark job failed")

        print("[Spark] Успешно.")
        with self.output().open("w") as f:
            f.write("ok\n")



class RunHadoopMusicJob(luigi.Task):
    run_date = luigi.DateParameter(default=datetime.date.today())

    def output(self):
        return luigi.LocalTarget(TMP_HADOOP_DIR / "_SUCCESS")

    def run(self):
        print("[Hadoop] Запуск...")

        if TMP_HADOOP_DIR.exists():
            shutil.rmtree(TMP_HADOOP_DIR)

        if not MAPPER_PATH.exists() or not REDUCER_PATH.exists():
            raise FileNotFoundError(f"Не найден mapper или reducer в {HADOOP_SCRIPTS_DIR}")

        cmd = [
            str(HADOOP_CMD),
            "jar",
            str(HADOOP_STREAMING_JAR),
            "-D", "mapreduce.framework.name=local",
            "-D", "fs.defaultFS=file:///",
            "-D", "mapreduce.job.reduces=1",
            "-input", str(RAW_PATH),
            "-output", str(TMP_HADOOP_DIR),
            "-mapper", f"python {MAPPER_PATH}",
            "-reducer", f"python {REDUCER_PATH}",
        ]

        print(f"[Hadoop] Команда: {' '.join(cmd)}")
        
        # Запускаем из папки со скриптами map/reduce, чтобы Python их точно нашел
        result = subprocess.run(
            cmd,
            cwd=str(HADOOP_SCRIPTS_DIR), 
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:
            print("[Hadoop] ОШИБКА!")
            print(result.stderr)
            print(result.stdout) # Иногда ошибки Hadoop попадают в stdout
            raise RuntimeError("Hadoop job failed")

        print("[Hadoop] Успешно.")
        
        # Создаем маркер успеха, если Hadoop его не создал (в локал моде бывает)
        if not (TMP_HADOOP_DIR / "_SUCCESS").exists():
             with self.output().open("w") as f:
                f.write("ok\n")



class BuildSparkMusicMart(luigi.Task):
    run_date = luigi.DateParameter(default=datetime.date.today())

    def requires(self):
        return RunSparkMusicJob(run_date=self.run_date)

    def output(self):
        MART_SPARK_PATH.parent.mkdir(parents=True, exist_ok=True)
        return luigi.LocalTarget(MART_SPARK_PATH)

    def run(self):
        pattern = str(TMP_SPARK_DIR / "part-*.csv")
        files = glob.glob(pattern)

        if not files:
            raise FileNotFoundError(f"Spark output not found: {pattern}")

        df = pd.read_csv(files[0])
        df = df.rename(columns={"tag": "genre", "song_count": "count"})
        df = df.sort_values("count", ascending=False)
        df["date"] = self.run_date
        df["tool"] = "spark"

        df.to_csv(self.output().path, index=False)
        print(f"[Mart] Spark витрина готова: {MART_SPARK_PATH}")




class BuildHadoopMusicMart(luigi.Task):
    run_date = luigi.DateParameter(default=datetime.date.today())

    def requires(self):
        return RunHadoopMusicJob(run_date=self.run_date)

    def output(self):
        MART_HADOOP_PATH.parent.mkdir(parents=True, exist_ok=True)
        return luigi.LocalTarget(MART_HADOOP_PATH)

    def run(self):
        pattern = str(TMP_HADOOP_DIR / "part-*")
        files = glob.glob(pattern)

        if not files:
            raise FileNotFoundError(f"Hadoop output not found: {pattern}")

        df = pd.read_csv(files[0], sep="\t", header=None, names=["genre", "count"])
        df = df.sort_values("count", ascending=False)
        df["date"] = self.run_date
        df["tool"] = "hadoop"

        df.to_csv(self.output().path, index=False)
        print(f"[Mart] Hadoop витрина готова: {MART_HADOOP_PATH}")



class BuildAllMarts(luigi.WrapperTask):
    run_date = luigi.DateParameter(default=datetime.date.today())

    def requires(self):
        return [
            BuildSparkMusicMart(run_date=self.run_date),
            BuildHadoopMusicMart(run_date=self.run_date),
        ]

if __name__ == "__main__":
    luigi.run()
