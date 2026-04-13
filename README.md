# DataJud Pipeline — TRE-RN

Pipeline de ingestão, transformação e governança de dados judiciais do TRE-RN usando Google Cloud Platform.

## Arquitetura

```
API DataJud (CNJ)
      │
      ▼
┌─────────────────────────────────────────────────────┐
│              CLOUD FUNCTIONS (Python)               │
│  extract.py → transform.py → load.py               │
└─────────────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────────────┐
│           BIGQUERY — raw_api_quality                │
│   processos | movimentos | assuntos                 │
└─────────────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────────────┐
│           DATAFORM (transformações SQL)             │
│                                                     │
│  trusted_api_quality                                │
│   trs_processos | trs_movimentos | trs_assuntos     │
│                                                     │
│  refined_api_quality                                │
│   rfn_processos_analitico                           │
│   rfn_movimentos_por_classe                         │
└─────────────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────────────┐
│        DATAPLEX — api-quality-lake                  │
│   raw-zone | trusted-zone | refined-zone            │
│                                                     │
│   Data Quality (Dataplex Scans)                     │
│   dq-trs-processos                                  │
│   dq-trs-movimentos                                 │
│   dq-rfn-processos-analitico                        │
│                                                     │
│   Knowledge Catalog                                 │
│   Glossário Judicial TRE-RN                         │
└─────────────────────────────────────────────────────┘
```

## Estrutura do Repositório

```
datajud-pipeline/
├── ingestion/              # Cloud Function — ingestão da API
│   ├── main.py             # Entry point
│   ├── config.py           # URL, headers e payload da API
│   ├── extract.py          # Requisição à API DataJud
│   ├── transform.py        # Transformação para DataFrames
│   ├── load.py             # Carga no BigQuery
│   └── requirements.txt
│
├── dataform/               # Transformações SQL (trusted → refined)
│   ├── workflow_settings.yaml
│   └── definitions/
│       ├── trusted/
│       │   ├── sources.js          # Declaração das tabelas raw
│       │   ├── trs_processos.sqlx
│       │   ├── trs_movimentos.sqlx
│       │   └── trs_assuntos.sqlx
│       └── refined/
│           ├── rfn_processos_analitico.sqlx
│           └── rfn_movimentos_por_classe.sqlx
│
└── dataquality/            # Regras de qualidade (Dataplex)
    ├── dq-trs-processos.yaml
    ├── dq-trs-movimentos.yaml
    └── dq-rfn-processos-analitico.yaml
```

## Camadas de Dados

| Camada | Dataset BQ | Descrição |
|--------|-----------|-----------|
| **Raw** | `raw_api_quality` | Dados brutos da API sem transformação |
| **Trusted** | `trusted_api_quality` | Dados deduplicados e padronizados |
| **Refined** | `refined_api_quality` | Dados analíticos agregados |

## Regras de Qualidade

| Verificação | Tabela | Regras |
|-------------|--------|--------|
| `dq-trs-processos` | `trs_processos` | NOT NULL (id, numero, data, tribunal, grau), UNIQUE (id), RANGE (nivel_sigilo 0-5), data não futura |
| `dq-trs-movimentos` | `trs_movimentos` | NOT NULL (id, codigo, data_hora), data não futura |
| `dq-rfn-processos-analitico` | `rfn_processos_analitico` | NOT NULL (id, numero), UNIQUE (id), qtd_movimentos >= 0, dias_tramitacao >= 0 |

## Tecnologias

- **Python 3.8** — ingestão via Cloud Functions
- **Google BigQuery** — armazenamento
- **Dataform** — transformações SQL com linhagem
- **Dataplex** — governança, qualidade e catálogo de dados
- **Knowledge Catalog** — glossário de negócio

## Projeto GCP

- **Project ID**: `project-08c72907-e690-4f66-812`
- **Região**: `us-central1`
- **Fonte**: API Pública DataJud — TRE-RN (`api-publica.datajud.cnj.jus.br`)
