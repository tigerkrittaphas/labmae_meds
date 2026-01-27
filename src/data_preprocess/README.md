# Lab-MAE Data preprocessing

Source: MIMIC-IV v3.1 on Google BigQuery

1. Run to get download the data (ensure proper gcloud authentication)
```bash
uv run python src/data_preprocess/bigquery.py  # writes data/alllabs.csv
```

2. Run preprocess.py to clean up the data (this python file will look for .csv files in data/ (default))
```bash
uv run python src/data_preprocess/preprocess.py  # reads data/alllabs.csv and writes X_train.csv / X_test.csv
```
