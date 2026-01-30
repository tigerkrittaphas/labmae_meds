# Lab-MAE Data preprocessing

Source: MIMIC-IV v3.1 on Google BigQuery

1. Run to get download the data (ensure proper gcloud authentication)
```bash
uv run python src/data_preprocess/bigquery.py src/data_preprocess/sql/alllabs.sql
# writes data/alllabs.csv
```

2. Run preprocess.py to clean up the data (this python file will look for .csv files in data/ (default))
```bash
uv run python src/data_preprocess/preprocess.py  # reads data/alllabs.csv and writes X_train.csv / X_test.csv
```

## Admission-level lab sequences (EHR event format)

1. Export lab events with timestamps and values:
```bash
uv run python src/data_preprocess/bigquery.py src/data_preprocess/sql/lab_events_sequence.sql
# writes data/lab_events_sequence.csv
```

2. Build admission-level sequences (one record per admission with event triads):
```bash
uv run python src/data_preprocess/sequence_preprocess.py
# writes data/lab_admission_sequences.jsonl
```
