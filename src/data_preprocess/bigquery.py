import os
from pathlib import Path
from tqdm import tqdm
from dotenv import load_dotenv
from google.cloud import bigquery
import pyarrow as pa
import pyarrow.parquet as pq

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


def write_query_results_to_parquet(
    sql_text: str,
    output_path: Path,
    client: bigquery.Client,
    use_bqstorage: bool = True,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    print("Executing query...")
    job = client.query(sql_text)

    print("Fetching results...")
    result = job.result()

    bqstorage_client = None
    if use_bqstorage:
        try:
            from google.cloud import bigquery_storage
        except ImportError:
            bigquery_storage = None
        if bigquery_storage is not None:
            bqstorage_client = bigquery_storage.BigQueryReadClient()
        else:
            print("google-cloud-bigquery-storage not installed; falling back to REST.")

    batches = result.to_arrow_iterable(bqstorage_client=bqstorage_client)
    writer = None
    for batch in tqdm(batches):
        if isinstance(batch, pa.RecordBatch):
            table = pa.Table.from_batches([batch])
        else:
            table = batch
        if writer is None:
            writer = pq.ParquetWriter(output_path, table.schema)
        writer.write_table(table)

    if writer is not None:
        writer.close()


def main() -> None:

    parser = ArgumentParser(description="Fetch data from BigQuery and save to parquet.")
    parser.add_argument("sql_path", type=Path, help="Path to the SQL file.")
    parser.add_argument("--output", "-o", type=Path, default=None, help="Output parquet file path.")
    parser.add_argument(
        "--no-bqstorage",
        action="store_true",
        help="Disable the BigQuery Storage API reader.",
    )

    args = parser.parse_args()
    sql_path = args.sql_path
    output_path = args.output

    # create OUTPUT
    if not OUTPUT_DIR.exists():
        OUTPUT_DIR.mkdir(parents=True)
    if not output_path:
        output_path = OUTPUT_DIR / f"{sql_path.stem}.parquet"

    load_dotenv(DOTENV_PATH)
    sql_text = load_sql(sql_path)
    client = get_client()
    write_query_results_to_parquet(sql_text, output_path, client, use_bqstorage=not args.no_bqstorage)
    print(f"Wrote query results to {output_path}")

if __name__ == "__main__":
    main()
