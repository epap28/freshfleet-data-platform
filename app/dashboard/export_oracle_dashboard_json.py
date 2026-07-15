import os
import json
import decimal
import datetime
from pathlib import Path

import oracledb


BASE_DIR = Path.home() / "freshfleet_batch"
ENV_FILE = BASE_DIR / ".env"
OUTPUT_FILE = BASE_DIR / "dashboard_data.json"


QUERIES = {
    "executive": """
        SELECT *
        FROM dwh.v_executive_dashboard
    """,
    "risk": """
        SELECT *
        FROM dwh.v_dashboard_inventory_risk
        ORDER BY
          CASE business_priority
            WHEN 'HIGH' THEN 1
            WHEN 'MEDIUM' THEN 2
            ELSE 3
          END,
          days_until_expiry ASC
    """,
    "sales_product": """
        SELECT *
        FROM dwh.v_sales_by_product
        ORDER BY revenue DESC
    """,
    "sales_restaurant": """
        SELECT *
        FROM dwh.v_sales_by_restaurant
        ORDER BY revenue DESC
    """,
    "lost_demand": """
        SELECT *
        FROM dwh.v_lost_demand_detail
        ORDER BY failure_ts DESC
    """,
    "actions": """
        SELECT *
        FROM dwh.v_action_list
        ORDER BY days_until_expiry ASC, batch_remaining_qty DESC
    """,
}


def load_env_file():
    with open(ENV_FILE, "r") as f:
        for line in f:
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            key, value = line.split("=", 1)
            os.environ[key.strip()] = value.strip()


def json_safe(value):
    if value is None:
        return None

    if isinstance(value, decimal.Decimal):
        return float(value)

    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat()

    return value


def fetch_query(cursor, query):
    cursor.execute(query)

    columns = [col[0] for col in cursor.description]
    rows = cursor.fetchall()

    return [
        {
            columns[i]: json_safe(row[i])
            for i in range(len(columns))
        }
        for row in rows
    ]


def main():
    load_env_file()

    conn = oracledb.connect(
        user=os.environ["ORACLE_USER"],
        password=os.environ["ORACLE_PASSWORD"],
        dsn=os.environ["ORACLE_DSN"],
    )

    data = {}

    try:
        cursor = conn.cursor()

        for name, query in QUERIES.items():
            data[name] = fetch_query(cursor, query)

        cursor.close()

    finally:
        conn.close()

    payload = {
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "data": data,
    }

    with open(OUTPUT_FILE, "w") as f:
        json.dump(payload, f, indent=2)

    print(f"Dashboard data exported to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
