import pandas as pd

def process_data(hits):

    processos = []
    movimentos = []
    assuntos = []

    for item in hits:
        src = item["_source"]
        id_processo = str(src.get("id"))

        processos.append({
            "id_processo": id_processo,
            "numero_processo": src.get("numeroProcesso"),
            "tribunal": src.get("tribunal"),
            "grau": src.get("grau"),
            "data_ajuizamento": src.get("dataAjuizamento"),
            "data_atualizacao": src.get("dataHoraUltimaAtualizacao"),
            "nivel_sigilo": src.get("nivelSigilo"),
            "classe_codigo": src.get("classe", {}).get("codigo"),
            "classe_nome": src.get("classe", {}).get("nome"),
            "orgao_codigo": src.get("orgaoJulgador", {}).get("codigo"),
            "orgao_nome": src.get("orgaoJulgador", {}).get("nome")
        })

        for mov in src.get("movimentos", []):
            movimentos.append({
                "id_processo": id_processo,
                "codigo_movimento": mov.get("codigo"),
                "nome_movimento": mov.get("nome"),
                "data_hora": mov.get("dataHora")
            })

        for ass in src.get("assuntos", []):
            assuntos.append({
                "id_processo": id_processo,
                "codigo_assunto": ass.get("codigo"),
                "nome_assunto": ass.get("nome")
            })

    df_processos = pd.DataFrame(processos)
    df_movimentos = pd.DataFrame(movimentos)
    df_assuntos = pd.DataFrame(assuntos)

    # Ajuste tipos
    if not df_processos.empty:
        df_processos["data_ajuizamento"] = pd.to_datetime(df_processos["data_ajuizamento"], errors="coerce")
        df_processos["data_atualizacao"] = pd.to_datetime(df_processos["data_atualizacao"], errors="coerce")

    if not df_movimentos.empty:
        df_movimentos["data_hora"] = pd.to_datetime(df_movimentos["data_hora"], errors="coerce")

    return df_processos, df_movimentos, df_assuntos