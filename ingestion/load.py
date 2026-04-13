from google.cloud import bigquery
from secrets.credentials import GCP_PROJECT_ID, GCP_LOCATION

def load_to_bq(df_processos, df_movimentos, df_assuntos):

    dataset_id = "raw_api_quality"

    client = bigquery.Client(project=GCP_PROJECT_ID, location=GCP_LOCATION)

    job_config = bigquery.LoadJobConfig(write_disposition="WRITE_APPEND")

    client.load_table_from_dataframe(df_processos, f"{GCP_PROJECT_ID}.{dataset_id}.processos", job_config=job_config).result()
    client.load_table_from_dataframe(df_movimentos, f"{GCP_PROJECT_ID}.{dataset_id}.movimentos", job_config=job_config).result()
    client.load_table_from_dataframe(df_assuntos, f"{GCP_PROJECT_ID}.{dataset_id}.assuntos", job_config=job_config).result()
