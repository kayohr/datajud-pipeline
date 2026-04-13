from google.cloud import bigquery

def load_to_bq(df_processos, df_movimentos, df_assuntos):

    project_id = "project-08c72907-e690-4f66-812"
    dataset_id = "raw_api_quality"

    client = bigquery.Client(project=project_id, location="us-central1")

    job_config = bigquery.LoadJobConfig(write_disposition="WRITE_APPEND")

    client.load_table_from_dataframe(df_processos, f"{project_id}.{dataset_id}.processos", job_config=job_config).result()
    client.load_table_from_dataframe(df_movimentos, f"{project_id}.{dataset_id}.movimentos", job_config=job_config).result()
    client.load_table_from_dataframe(df_assuntos, f"{project_id}.{dataset_id}.assuntos", job_config=job_config).result()