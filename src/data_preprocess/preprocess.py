import argparse
from pathlib import Path

import polars as pl


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = SCRIPT_DIR / "data"
DEFAULT_LAB_PARQUET = "lab_events_sequence.parquet"
DEFAULT_ADM_PARQUET = "all_admissions.parquet"
DEFAULT_VOCAB_CSV = "vocab_labs.csv"
DEFAULT_OUTPUT_WITH_ADM = "lab_events_with_adm.parquet"
DEFAULT_OUTPUT_WITH_LABELS = "lab_events_with_adm_labeled.parquet"


def resolve_path(data_dir: Path, name: str) -> Path:
    path = Path(name)
    if path.is_absolute():
        return path
    return data_dir / path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Preprocess lab events with admissions and vocab labels."
    )
    parser.add_argument(
        "data_dir",
        nargs="?",
        default=str(DEFAULT_DATA_DIR),
        help="Directory containing inputs and where outputs will be written.",
    )
    parser.add_argument(
        "--lab-parquet",
        default=DEFAULT_LAB_PARQUET,
        help="Lab events parquet file.",
    )
    parser.add_argument(
        "--adm-parquet",
        default=DEFAULT_ADM_PARQUET,
        help="Admissions parquet file.",
    )
    parser.add_argument(
        "--vocab-csv",
        default=DEFAULT_VOCAB_CSV,
        help="Lab vocabulary CSV file.",
    )
    parser.add_argument(
        "--output-with-adm",
        default=DEFAULT_OUTPUT_WITH_ADM,
        help="Output parquet after admissions join.",
    )
    parser.add_argument(
        "--output-with-labels",
        default=DEFAULT_OUTPUT_WITH_LABELS,
        help="Output parquet after vocab labels join.",
    )
    parser.add_argument(
        "--join-vocab",
        action="store_true",
        help="Join vocab label join and output.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    data_dir = Path(args.data_dir)
    if not data_dir.is_absolute():
        data_dir = (SCRIPT_DIR / data_dir).resolve()

    lab_path = resolve_path(data_dir, args.lab_parquet)
    adm_path = resolve_path(data_dir, args.adm_parquet)
    vocab_path = resolve_path(data_dir, args.vocab_csv)
    output_with_adm = resolve_path(data_dir, args.output_with_adm)
    output_with_labels = resolve_path(data_dir, args.output_with_labels)

    lab = pl.read_parquet(lab_path, use_pyarrow=True)
    adm = pl.read_parquet(adm_path, use_pyarrow=True)

    # # ed time to admit
    # adm = adm.with_columns(
    #     (pl.col("admittime") - pl.col("edregtime"))
    #     .dt.total_minutes()
    #     .alias("ed_to_admit")
    # )
    # missing_ratio = (adm["edregtime"].is_null().sum() / len(adm)) if len(adm) else 0
    # print(f"Missing data {missing_ratio}")

    # Extract important data from adm
    adm_filtered = adm.select(
        [
            "subject_id",
            "hadm_id",
            "admittime",
            "race",
            "edregtime",
        ]
    )

    # join lab with adm_filtered
    lab_adm = lab.join(adm_filtered, on=["hadm_id"], how="left")

    # sorted by charttime
    print("Sorting lab_adm by subject_id and charttime... (This step takes a while ~ 20 mins)")
    lab_adm = lab_adm.sort(["subject_id", "charttime"])

    # bfill admittime
    lab_adm = lab_adm.with_columns(
        [
            pl.col("admittime")
            .backward_fill()
            .over("subject_id")
            .alias("admittime_filled")
        ]
    )

    lab_adm = lab_adm.with_columns(
        [
            (
                (pl.col("admittime_filled") - pl.col("charttime") >= pl.duration(hours=0))
                & (pl.col("admittime_filled") - pl.col("charttime") <= pl.duration(hours=24))
            ).alias("before_admit_24h")
        ]
    )

    # Backfill the hadm_id when before_admit_24h is True
    lab_adm = lab_adm.with_columns(
        [
            pl.when(pl.col("before_admit_24h") & pl.col("hadm_id").is_null())
            .then(pl.col("hadm_id").backward_fill().over("subject_id"))
            .otherwise(pl.col("hadm_id"))
            .alias("hadm_id_filled")
        ]
    )

    # Drop rows where hadm_id_filled is null and remove the before_admit_24h column
    lab_adm = lab_adm.filter(pl.col("hadm_id_filled").is_not_null())
    lab_adm = lab_adm.drop("before_admit_24h")

    # remove the hadm_id column and rename hadm_id_filled to hadm_id
    lab_adm = lab_adm.drop("hadm_id").rename({"hadm_id_filled": "hadm_id"})
    lab_adm = lab_adm.drop("admittime").rename({"admittime_filled": "admittime"})

    output_with_adm.parent.mkdir(parents=True, exist_ok=True)
    lab_adm.write_parquet(output_with_adm, use_pyarrow=True)
    print(f"Wrote {output_with_adm}")

    if not args.join_vocab:
        return

    lab_vocab = pl.read_csv(vocab_path)
    lab_vocab = lab_vocab.select("itemid", "label")
    lab_labeled = lab_adm.join(
        lab_vocab, left_on="lab_code", right_on="itemid", how="left"
    )

    output_with_labels.parent.mkdir(parents=True, exist_ok=True)
    lab_labeled.write_parquet(output_with_labels, use_pyarrow=True)
    print(f"Wrote {output_with_labels}")


if __name__ == "__main__":
    main()
