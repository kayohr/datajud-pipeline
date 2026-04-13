import requests
from config import URL, HEADERS, PAYLOAD

def get_data():

    response = requests.post(URL, headers=HEADERS, json=PAYLOAD)

    if response.status_code != 200:
        print("Erro API:", response.status_code)
        return None

    return response.json()["hits"]["hits"]