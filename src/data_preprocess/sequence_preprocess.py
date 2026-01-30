import argparse
import gzip
import json
from pathlib import Path
from typing import Any, Dict, Iterable

import numpy as np
import pandas as pd


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = SCRIPT_DIR / "data"
DEFAULT_INPUT = "lab_events_sequence.csv"
DEFAULT_OUTPUT = "lab_admission_sequences.jsonl"

REQUIRED_COLUMNS = {"hadm_id", "subject_id", "lab_code", "charttime", "value"}
ORDERED_COLUMNS = ["hadm_id", "subject_id", "lab_code", "charttime", "value"]


def resolve_path(data_dir: Path, name: str) -> Path:
    path = Path(name)
    if path.is_absolute():
        return path
    return data_dir / path


def open_text(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "wt", encoding="utf-8")
    return path.open("w", encoding="utf-8")


def to_python_value(value: Any) -> Any:
    if pd.isna(value):
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    return value


def format_timestamp(ts: pd.Timestamp, mode: str) -> Any:
    if mode == "unix":
        return int(ts.timestamp())
    return ts.isoformat().replace("+00:00", "Z")


def coerce_lab_code(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return series.astype("int64")
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().all():
        return numeric.astype("int64")
    return series.astype("string")


def load_events(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"Input file not found: {path}")
    df = pd.read_csv(path)
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        missing_str = ", ".join(sorted(missing))
        raise ValueError(f"Missing required columns: {missing_str}")

    df = df[ORDERED_COLUMNS].copy()
    df["charttime"] = pd.to_datetime(df["charttime"], utc=True, errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["hadm_id", "subject_id", "lab_code", "charttime", "value"])

    df["hadm_id"] = df["hadm_id"].astype("int64")
    df["subject_id"] = df["subject_id"].astype("int64")
    df["lab_code"] = coerce_lab_code(df["lab_code"])
    return df


def iter_admission_records(
    df: pd.DataFrame, timestamp_mode: str
) -> Iterable[Dict[str, Any]]:
    df = df.sort_values(["hadm_id", "charttime", "lab_code"])
    for hadm_id, group in df.groupby("hadm_id", sort=False):
        subject_id = group["subject_id"].iloc[0]
        if group["subject_id"].nunique() > 1:
            raise ValueError(
                f"Multiple subject_id values found for hadm_id={hadm_id}."
            )
        events = []
        for row in group.itertuples(index=False):
            events.append(
                {
                    "lab_code": to_python_value(row.lab_code),
                    "timestamp": format_timestamp(row.charttime, timestamp_mode),
                    "value": to_python_value(row.value),
                }
            )
        yield {
            "hadm_id": int(hadm_id),
            "subject_id": int(subject_id),
            "events": events,
        }


def write_jsonl(records: Iterable[Dict[str, Any]], output_path: Path) -> int:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with open_text(output_path) as handle:
        for record in records:
            handle.write(json.dumps(record) + "\n")
            count += 1
    return count


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build admission-level lab sequences from BigQuery export."
    )
    parser.add_argument(
        "data_dir",
        nargs="?",
        default=str(DEFAULT_DATA_DIR),
        help="Directory containing the input CSV and where outputs will be written.",
    )
    parser.add_argument(
        "--input-file",
        default=DEFAULT_INPUT,
        help="CSV file produced from lab_events_sequence.sql.",
    )
    parser.add_argument(
        "--output-file",
        default=DEFAULT_OUTPUT,
        help="JSONL output path (use .gz to gzip).",
    )
    parser.add_argument(
        "--timestamp-format",
        choices=["iso", "unix"],
        default="iso",
        help="Timestamp format for events.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    data_dir = Path(args.data_dir)
    if not data_dir.is_absolute():
        data_dir = (SCRIPT_DIR / data_dir).resolve()
    input_path = resolve_path(data_dir, args.input_file)
    output_path = resolve_path(data_dir, args.output_file)

    df = load_events(input_path)
    records = iter_admission_records(df, args.timestamp_format)
    count = write_jsonl(records, output_path)
    print(f"Wrote {count} admission records to {output_path}")


if __name__ == "__main__":
    main()
