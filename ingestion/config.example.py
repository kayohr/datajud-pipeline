URL = "https://api-publica.datajud.cnj.jus.br/api_publica_tre-rn/_search"

HEADERS = {
    "Authorization": "APIKey <sua-api-key-aqui>",
    "Content-Type": "application/json"
}

PAYLOAD = {
    "size": 5,
    "query": {
        "bool": {
            "must": [
                {"range": {"dataAjuizamento": {"gte": "2024-01-01"}}},
                {"match": {"tribunal": "TRE-RN"}}
            ]
        }
    }
}
