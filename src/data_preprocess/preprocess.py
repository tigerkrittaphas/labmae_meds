import argparse
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = SCRIPT_DIR / "data"
DEFAULT_INPUT = "alllabs.csv"
DEFAULT_LAN_CNT = 100
TRAIN_OUT = "X_train.csv"
TEST_OUT = "X_test.csv"


def load_alllabs(data_dir: Path, filename: str) -> pd.DataFrame:
    path = data_dir / filename
    if not path.is_file():
        raise FileNotFoundError(f"Input file not found: {path}")
    df = pd.read_csv(path)
    return df.astype({
        "hadm_id": "int64",
        "first_race": "string",
        "itemid": "int64",
        "chartyear": "int64",
        "charthour": "int64",
        "charttime_diff_days": "int64",
        "valuenum": "float64"
        })


def filter_alllabs(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["valuenum"].notna() & (df["valuenum"] > 0)].copy()


def top_labitems(df: pd.DataFrame, top_k: int) -> Tuple[List[int], Dict[int, int]]:
    counts = df["itemid"].value_counts().head(top_k)
    items = counts.index.to_list()
    mapping = {item: idx for idx, item in enumerate(items)}
    return items, mapping


def prepare_indices(
    df: pd.DataFrame,
    labitem_map: Dict[int, int],
    lan_cnt: int,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    unique_adm_year_day = (
        df[["first_race", "hadm_id", "chartyear", "charttime_diff_days"]]
        .drop_duplicates()
        .reset_index(drop=True)
    )
    unique_adm_year_day["rowinx"] = unique_adm_year_day.index

    rawdata_index = df.merge(
        unique_adm_year_day,
        on=["first_race", "hadm_id", "chartyear", "charttime_diff_days"],
        how="left",
    )
    rawdata_index["colinx"] = rawdata_index["itemid"].map(labitem_map)
    rawdata_index = rawdata_index.dropna(subset=["colinx"])
    rawdata_index["colinx"] = rawdata_index["colinx"].astype(int)
    rawdata_index = rawdata_index[rawdata_index["colinx"] < lan_cnt]
    return unique_adm_year_day, rawdata_index


def build_current_matrices(
    unique_index: pd.DataFrame,
    rawdata_index: pd.DataFrame,
    lan_cnt: int,
) -> Tuple[np.ndarray, np.ndarray]:
    rows = len(unique_index)
    npval = np.full((rows, lan_cnt), np.nan, dtype=float)
    nptime = np.full((rows, lan_cnt), np.nan, dtype=float)

    rowidx = rawdata_index["rowinx"].to_numpy(dtype=int)
    colidx = rawdata_index["colinx"].to_numpy(dtype=int)
    values = rawdata_index["valuenum"].to_numpy(dtype=float)
    hours = rawdata_index["charthour"].to_numpy(dtype=float)

    npval[rowidx, colidx] = values
    nptime[rowidx, colidx] = 24.0 - hours
    return npval, nptime


def cap_quantiles(matrix: np.ndarray, q_low: float = 0.05, q_high: float = 0.95) -> None:
    for col in range(matrix.shape[1]):
        column = matrix[:, col]
        mask = ~np.isnan(column)
        if not mask.any():
            continue
        clean = column[mask]
        q05 = np.quantile(clean, q_low)
        q95 = np.quantile(clean, q_high)
        column[mask & (column <= q05)] = q05
        column[mask & (column >= q95)] = q95
        matrix[:, col] = column


def admission_ranges(unique_index: pd.DataFrame) -> Dict[int, Dict[str, int]]:
    ranges = (
        unique_index.groupby("hadm_id")["rowinx"]
        .agg(start_index="min", end_index="max")
        .reset_index()
    )
    ranges["end_index"] = ranges["end_index"] + 1
    return {
        int(row["hadm_id"]): {
            "start_index": int(row["start_index"]),
            "end_index": int(row["end_index"]),
        }
        for _, row in ranges.iterrows()
    }


def build_last_matrices(
    npval: np.ndarray,
    nptime: np.ndarray,
    hadm_ranges: Dict[int, Dict[str, int]],
) -> Tuple[np.ndarray, np.ndarray]:
    rows, cols = npval.shape
    npval_last = np.full((rows, cols), np.nan, dtype=float)
    nptime_last = np.full((rows, cols), np.nan, dtype=float)

    for _, idx in hadm_ranges.items():
        start = idx["start_index"]
        end = idx["end_index"]
        if end - start <= 1:
            continue

        npval_last[start + 1, :] = npval[start, :]
        nptime_last[start + 1, :] = nptime[start, :] + 24

        for i in range(start + 2, end):
            prev_val = npval[i - 1, :]
            mask_nan = np.isnan(prev_val)
            npval_last[i, :] = np.where(mask_nan, npval_last[i - 1, :], prev_val)
            nptime_last[i, :] = np.where(
                mask_nan, nptime_last[i - 1, :] + 24, nptime[i - 1, :] + 24
            )

    return npval_last, nptime_last


def build_feature_frame(
    npval: np.ndarray,
    nptime: np.ndarray,
    npval_last: np.ndarray,
    nptime_last: np.ndarray,
    top_items: List[int],
    unique_index: pd.DataFrame,
) -> pd.DataFrame:
    lan_cnt = len(top_items)
    rows = len(unique_index)
    X_all = np.full((rows, lan_cnt * 4), np.nan, dtype=float)

    X_all[:, 0 : lan_cnt * 2 : 2] = npval[:, :lan_cnt]
    X_all[:, 1 : lan_cnt * 2 : 2] = nptime[:, :lan_cnt]
    X_all[:, lan_cnt * 2 : lan_cnt * 4 : 2] = npval_last[:, :lan_cnt]
    X_all[:, lan_cnt * 2 + 1 : lan_cnt * 4 : 2] = nptime_last[:, :lan_cnt]

    col_names: List[str] = []
    for item in top_items:
        col_names.append(f"npval_{item}")
        col_names.append(f"nptime_{item}")
    for item in top_items:
        col_names.append(f"npval_last_{item}")
        col_names.append(f"nptime_last_{item}")

    data = {name: X_all[:, idx] for idx, name in enumerate(col_names)}
    data["first_race"] = unique_index["first_race"].to_list()
    data["chartyear"] = unique_index["chartyear"].to_list()
    data["hadm_id"] = unique_index["hadm_id"].to_list()
    return pd.DataFrame(data)


def find_split_year(df: pd.DataFrame, train_frac: float = 0.8) -> int:
    counts = (
        df.groupby("chartyear")["hadm_id"]
        .nunique()
        .reset_index(name="hadm_count")
        .sort_values("chartyear")
    )
    total = counts["hadm_count"].sum()
    if total == 0:
        raise ValueError("No admissions found to determine split year.")

    cumulative = counts["hadm_count"].cumsum()
    cutoff = train_frac * total
    split_idx = cumulative.ge(cutoff).idxmax()
    return int(counts.iloc[split_idx]["chartyear"])


def split_and_save(
    df: pd.DataFrame, split_year: int, data_dir: Path, train_name: str, test_name: str
) -> None:
    train_df = df[df["chartyear"] <= split_year]
    test_df = df[df["chartyear"] > split_year]
    data_dir.mkdir(parents=True, exist_ok=True)
    train_df.to_csv(data_dir / train_name, index=False)
    test_df.to_csv(data_dir / test_name, index=False)


def preprocess(
    data_dir: Path,
    input_file: str = DEFAULT_INPUT,
    lan_cnt: int = DEFAULT_LAN_CNT,
) -> None:
    df = load_alllabs(data_dir, input_file)
    df = filter_alllabs(df)

    top_items, labitem_map = top_labitems(df, lan_cnt)
    unique_index, rawdata_index = prepare_indices(df, labitem_map, lan_cnt)

    print(f"Number of unique admissions: {len(unique_index)}")
    print("Initializing matrices...")
    npval, nptime = build_current_matrices(unique_index, rawdata_index, lan_cnt)
    cap_quantiles(npval)

    ranges = admission_ranges(unique_index)
    npval_last, nptime_last = build_last_matrices(npval, nptime, ranges)

    print("Building feature frame...")
    features = build_feature_frame(
        npval, nptime, npval_last, nptime_last, top_items, unique_index
    )
    split_year = find_split_year(features)
    split_and_save(features, split_year, data_dir, TRAIN_OUT, TEST_OUT)
    print(f"Preprocessing complete. Split year: {split_year}")
    print(f"Wrote train to {data_dir / TRAIN_OUT}")
    print(f"Wrote test to {data_dir / TEST_OUT}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Preprocess lab events data for Lab-MAE.")
    parser.add_argument(
        "data_dir",
        nargs="?",
        default=str(DEFAULT_DATA_DIR),
        help="Directory containing alllabs.csv and where outputs will be written.",
    )
    parser.add_argument(
        "--input-file",
        default=DEFAULT_INPUT,
        help="Name of the input CSV file within data_dir.",
    )
    parser.add_argument(
        "--lan-cnt",
        type=int,
        default=DEFAULT_LAN_CNT,
        help="Number of most frequent lab items to keep.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    data_dir = Path(args.data_dir)
    if not data_dir.is_absolute():
        data_dir = (SCRIPT_DIR / data_dir).resolve()
    preprocess(data_dir, input_file=args.input_file, lan_cnt=args.lan_cnt)


if __name__ == "__main__":
    main()
