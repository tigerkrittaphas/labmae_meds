# LAB-MAE

codes for working on Lab Masked Autoencoding Models and family on MIMIC-IV Dataset

### Google Bigquery Authentication
Use Application Default Credentials via gcloud:
`gcloud auth application-default login`

### Environment setup with uv
1. Create a virtualenv: `uv venv`
2. Activate it: `source .venv/bin/activate`
3. Install deps from `pyproject.toml`: `uv pip install -e .`

### Configure environment variables
1. Copy `.env.example` to `.env`
2. Optionally set `GOOGLE_CLOUD_PROJECT` if you want to override the project from gcloud auth

### Run the BigQuery export
`uv run python src/data_preprocess/bigquery.py`

The script auto-loads `.env`, runs `sql/alllabs.sql` against the PhysioNet MIMIC-IV dataset, and writes `src/data_preprocess/data/alllabs.csv`.

### TODO
- reconfigure the charttime scaling in alllabs.sql from day --> hour
- remove quantile outlier in `preprocess.py`
- Remove lab for ABG (ventilator setting parameters)