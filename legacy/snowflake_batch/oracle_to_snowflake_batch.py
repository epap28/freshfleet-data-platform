import os
import csv
import pandas as pd
import oracledb
import snowflake.connector
from pathlib import Path


BASE_DIR = Path.home() / "freshfleet_batch"
CSV_DIR = BASE_DIR / "csv"
CSV_DIR.mkdir(parents=True, exist_ok=True)


def load_env_file(env_path):
    if not env_path.exists():
        raise FileNotFoundError(f"Missing env file: {env_path}")

    with open(env_path, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            key, value = line.split("=", 1)
            os.environ[key.strip()] = value.strip()


TABLES = [
    "PRODUCTS",
    "RESTAURANTS",
    "INVENTORY",
    "SUPPLIER_BATCHES",
    "ORDERS",
    "ORDER_LINES",
    "ORDER_FAILURES",
]


def export_oracle_tables():
    print("Connecting to Oracle...")

    oracle_conn = oracledb.connect(
        user=os.environ["ORACLE_USER"],
        password=os.environ["ORACLE_PASSWORD"],
        dsn=os.environ["ORACLE_DSN"],
    )

    try:
        for table in TABLES:
            query = f"SELECT * FROM DWH.{table}"
            csv_path = CSV_DIR / f"{table}.csv"

            print(f"Exporting Oracle DWH.{table} -> {csv_path}")

            df = pd.read_sql(query, oracle_conn)
            df.to_csv(
                csv_path,
                index=False,
                quoting=csv.QUOTE_MINIMAL,
                date_format="%Y-%m-%d %H:%M:%S",
            )

            print(f"Exported {len(df)} rows from {table}")

    finally:
        oracle_conn.close()


def load_snowflake_tables():
    print("Connecting to Snowflake...")

    sf_conn = snowflake.connector.connect(
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
    )

    stage = os.environ["SNOWFLAKE_STAGE"]

    try:
        cur = sf_conn.cursor()

        for table in TABLES:
            csv_path = CSV_DIR / f"{table}.csv"
            stage_file = f"@{stage}/{table}.csv"

            print(f"Loading {table} into Snowflake...")

            # Full refresh strategy for the lab
            cur.execute(f"TRUNCATE TABLE {table}")

            # Upload local CSV to Snowflake internal stage
            cur.execute(
                f"PUT file://{csv_path} @{stage} "
                f"AUTO_COMPRESS=FALSE OVERWRITE=TRUE"
            )

            # Load CSV from stage into the Snowflake table
            cur.execute(
                f"""
                COPY INTO {table}
                FROM {stage_file}
                FILE_FORMAT = (FORMAT_NAME = FF_CSV)
                ON_ERROR = 'ABORT_STATEMENT'
                """
            )

            print(f"Loaded {table}")

        cur.close()

    finally:
        sf_conn.close()


def main():
    load_env_file(BASE_DIR / ".env")
    export_oracle_tables()
    load_snowflake_tables()
    print("Batch completed successfully.")


if __name__ == "__main__":
    main()
