from extract import get_data
from transform import process_data
from load import load_to_bq

def main(request=None):

    data = get_data()

    if not data:
        return "Erro ao extrair dados"

    df_processos, df_movimentos, df_assuntos = process_data(data)

    load_to_bq(df_processos, df_movimentos, df_assuntos)

    return {
        "processos": df_processos.head().to_dict(orient="records"),
        "movimentos": df_movimentos.head().to_dict(orient="records"),
        "assuntos": df_assuntos.head().to_dict(orient="records")
    }