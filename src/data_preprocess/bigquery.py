import csv
import os
from pathlib import Path

from dotenv import load_dotenv
from google.cloud import bigquery

from argparse import ArgumentParser

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent.parent
DOTENV_PATH = PROJECT_ROOT / ".env"
OUTPUT_DIR = SCRIPT_DIR / "data"

def get_client() -> bigquery.Client:
    project_id = os.environ.get("GOOGLE_CLOUD_PROJECT") or None
    # Uses Application Default Credentials (e.g., gcloud auth application-default login).
    return bigquery.Client(project=project_id)


def load_sql(sql_path: Path) -> str:
    if not sql_path.is_file():
        raise FileNotFoundError(f"SQL file not found: {sql_path}")
    return sql_path.read_text()


def write_query_results_to_csv(sql_text: str, output_path: Path, client: bigquery.Client) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    job = client.query(sql_text)
    result = job.result()

    field_names = [field.name for field in result.schema]
    with output_path.open("w", newline="") as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(field_names)
        for row in result:
            writer.writerow([row[field] for field in field_names])


def main() -> None:

    parser = ArgumentParser(description="Fetch data from BigQuery and save to CSV.")
    parser.add_argument("sql_path", type=Path, help="Path to the SQL file.")
    parser.add_argument("--output", "-o", type=Path, default=None, help="Output CSV file path.")

    args = parser.parse_args()
    sql_path = args.sql_path
    output_path = args.output

    # create OUTPUT
    if not OUTPUT_DIR.exists():
        OUTPUT_DIR.mkdir(parents=True)
    if not output_path:
        output_path = OUTPUT_DIR / f"{sql_path.stem}.csv"

    load_dotenv(DOTENV_PATH)
    sql_text = load_sql(sql_path)
    client = get_client()
    write_query_results_to_csv(sql_text, output_path, client)
    print(f"Wrote query results to {output_path}")


if __name__ == "__main__":
    main()
