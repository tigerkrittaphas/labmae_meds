# Lab-MAE Data Preprocessing

Source: MIMIC-IV v3.1 on Google BigQuery

This pipeline now exports **Parquet** from BigQuery and uses `preprocess.py` to join admissions + lab vocab.

## 1) Export from BigQuery (Parquet)

Ensure gcloud authentication is set up (ADC).

```bash
uv run src/data_preprocess/bigquery.py src/data_preprocess/sql/lab_events_sequence.sql
# writes src/data_preprocess/data/lab_events_sequence.parquet

uv run src/data_preprocess/bigquery.py src/data_preprocess/sql/all_admissions.sql
# writes src/data_preprocess/data/all_admissions.parquet
```

If you want to control the output location:

```bash
uv run src/data_preprocess/bigquery.py src/data_preprocess/sql/lab_events_sequence.sql \
  --output /path/to/lab_events_sequence.parquet
```

## 2) Run preprocessing (Parquet in, Parquet out)

`preprocess.py` reads the lab events + admissions parquet files, backfills admission IDs, and joins lab labels.

```bash
uv run src/data_preprocess/preprocess.py src/data_preprocess/data
# writes:
# - src/data_preprocess/data/lab_events_with_adm.parquet
# - src/data_preprocess/data/lab_events_with_adm_labeled.parquet
```

Custom input/output paths:

```bash
uv run src/data_preprocess/preprocess.py \
  --lab-parquet /path/to/lab_events_sequence.parquet \
  --adm-parquet /path/to/all_admissions.parquet \
  --vocab-csv /path/to/vocab_labs.csv \
  --output-with-adm /path/to/lab_events_with_adm.parquet \
  --output-with-labels /path/to/lab_events_with_adm_labeled.parquet
```

Skip the vocab join:

```bash
uv run src/data_preprocess/preprocess.py --skip-vocab
```
