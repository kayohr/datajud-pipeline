# Pipeline de Dados Judiciais TRE-RN
## Arquitetura completa na GCP — do raw ao refined com governança

---

## O PROJETO

Construção de um pipeline completo de dados públicos do **TRE-RN (Tribunal Regional Eleitoral do Rio Grande do Norte)** usando a **API DataJud do CNJ**, com arquitetura Medallion na GCP, transformações com Dataform e governança com Dataplex e Knowledge Catalog.

---

## ARQUITETURA

```
┌──────────────────────────────────────────────────────────────┐
│                     API DataJud CNJ                          │
│            api-publica.datajud.cnj.jus.br/tre-rn             │
└───────────────────────┬──────────────────────────────────────┘
                        │ POST /_search
                        ▼
┌──────────────────────────────────────────────────────────────┐
│                  Cloud Functions (Python)                     │
│   extract.py → transform.py → load.py → main.py             │
└───────────────────────┬──────────────────────────────────────┘
                        │
                        ▼
┌──────────────────────────────────────────────────────────────┐
│                       BigQuery                               │
│                                                              │
│  RAW                  TRUSTED               REFINED          │
│  raw_api_quality      trusted_api_quality   refined_api_quality
│  ├── processos   ──►  ├── trs_processos ──► ├── rfn_processos_analitico
│  ├── movimentos  ──►  ├── trs_movimentos    └── rfn_movimentos_por_classe
│  └── assuntos    ──►  └── trs_assuntos                      │
│         ▲                    ▲ Dataform                      │
└─────────┼────────────────────┼──────────────────────────────┘
          │                    │
┌─────────┴────────────────────┴──────────────────────────────┐
│                    Dataplex (Governança)                     │
│  Lake: tre-rn-data-lake                                      │
│  ├── raw-zone    → raw_api_quality                           │
│  ├── trusted-zone → trusted_api_quality                      │
│  └── refined-zone → refined_api_quality                      │
│                                                              │
│  Data Quality Scans  │  Data Profile Scans                  │
│  Knowledge Catalog   │  Policy Tags (mascaramento)          │
└──────────────────────────────────────────────────────────────┘
```

---

## STACK DE TECNOLOGIAS

| Camada | Tecnologia | Função |
|--------|-----------|--------|
| Extração | Python + requests | Consumir API DataJud CNJ |
| Transformação leve | Python + pandas | Normalizar JSON nested em DataFrames |
| Hospedagem | Google Cloud Functions | Executar o pipeline serverless |
| Armazenamento | Google BigQuery | Data warehouse principal |
| Transformação SQL | Google Dataform (SQLX) | Camadas trusted e refined |
| Governança | Google Dataplex | Data Lake, Quality, Profile |
| Catalogação | Google Knowledge Catalog | Glossário, Metadados, Business Terms |
| Segurança | BigQuery Policy Tags | Mascaramento de colunas sensíveis |
| Automação | REST API + gcloud CLI | Provisionamento de recursos |

---

## CAMADAS DE DADOS

### RAW — Dados brutos
> Dados exatamente como vieram da API. Sem transformação. Sem deduplicação.

| Tabela | Linhas | Descrição |
|--------|--------|-----------|
| `processos` | 5+ | Processos judiciais brutos da API |
| `movimentos` | 5+ | Movimentos processuais brutos |
| `assuntos` | 5+ | Assuntos processuais brutos |

---

### TRUSTED — Dados padronizados
> Dados limpos, deduplicados e com tipos corretos. Fonte de verdade do projeto.

| Tabela | Técnicas aplicadas | Partição | Cluster |
|--------|-------------------|----------|---------|
| `trs_processos` | ROW_NUMBER dedup, UPPER/INITCAP/TRIM, CAST de tipos | data_ajuizamento | tribunal, grau |
| `trs_movimentos` | ROW_NUMBER dedup, INITCAP, CAST TIMESTAMP | DATE(data_hora) | id_processo |
| `trs_assuntos` | ROW_NUMBER dedup, INITCAP | — | — |

**Técnicas de deduplicação:**
```sql
ROW_NUMBER() OVER (
  PARTITION BY id_processo
  ORDER BY data_atualizacao DESC
) AS rn
-- WHERE rn = 1  → mantém só o mais recente
```

---

### REFINED — Dados analíticos
> Dados agregados e prontos para consumo por analistas e dashboards.

| Tabela | O que calcula | Partição | Cluster |
|--------|--------------|----------|---------|
| `rfn_processos_analitico` | qtd_movimentos, dias_tramitacao, qtd_assuntos, STRING_AGG de assuntos | data_ajuizamento | tribunal, grau, classe_nome |
| `rfn_movimentos_por_classe` | qtd_ocorrencias, qtd_processos por classe | — | — |

**Métricas calculadas em rfn_processos_analitico:**
```sql
COUNT(DISTINCT m.codigo_movimento)  AS qtd_movimentos
DATE_DIFF(DATE(MAX(data_hora)), DATE(MIN(data_hora)), DAY)  AS dias_tramitacao
STRING_AGG(DISTINCT nome_assunto, ' | ' ORDER BY nome_assunto)  AS assuntos
```

---

## GOVERNANÇA

### Data Lake (Dataplex)

```
Lake: tre-rn-data-lake
├── raw-zone    (Tipo: Raw)     → raw_api_quality
├── trusted-zone (Tipo: Curated) → trusted_api_quality
└── refined-zone (Tipo: Curated) → refined_api_quality
```

### Data Quality — 13 regras em 3 tabelas

| Tabela | Regras | Score |
|--------|--------|-------|
| trs_processos | id_processo not null, numero_processo not null, id_processo unique, nivel_sigilo range(0-5), data_ajuizamento not null | ✅ 100% |
| trs_movimentos | id_processo not null, codigo_movimento not null, data_hora not null, data_hora <= CURRENT_TIMESTAMP() | ✅ 100% |
| rfn_processos_analitico | id_processo not null, id_processo unique, qtd_movimentos >= 0, dias_tramitacao >= 0 OR NULL | ✅ 100% |

### Data Profile — 4 tabelas analisadas

Geração automática de estatísticas por coluna: % nulos, valores únicos, mín/máx, média, quartis, top 10 valores.

| Tabela | Status |
|--------|--------|
| trs_processos | ✅ Concluído |
| trs_movimentos | ✅ Concluído |
| trs_assuntos | ✅ Concluído |
| rfn_processos_analitico | ✅ Concluído |

---

## CATALOGAÇÃO

### Glossário — 12 termos em 3 categorias

```
Glossário Judicial TRE-RN
├── Processo Judicial (6 termos)
│   ID do Processo · Número do Processo · Tribunal
│   Grau · Data de Ajuizamento · Nível de Sigilo
├── Classificação Processual (3 termos)
│   Classe Processual · Assunto · Órgão Julgador
└── Movimentação (3 termos)
    Código do Movimento · Nome do Movimento · Data do Movimento
```

### Template de Metadados — aplicado em 8 tabelas

| Campo | Tipo | Exemplo |
|-------|------|---------|
| proprietario | string | kayogcp@gmail.com |
| dominio | enum | Judicial |
| camada | enum | raw / trusted / refined |
| fonte | string | API DataJud CNJ |
| classificacao | enum | Publico |
| contem_pii | bool | false |

**Tabelas com metadados:**
`processos` · `movimentos` · `assuntos` · `trs_processos` · `trs_movimentos` · `trs_assuntos` · `rfn_processos_analitico` · `rfn_movimentos_por_classe`

### Business Terms linkados às colunas (trs_processos)

| Coluna | Termo |
|--------|-------|
| id_processo | ID do Processo |
| numero_processo | Número do Processo |
| tribunal | Tribunal |
| grau | Grau |
| data_ajuizamento | Data de Ajuizamento |

---

## SEGURANÇA

### Policy Tags — Mascaramento de colunas sensíveis

```
Taxonomia: Seguranca TRE-RN
└── Policy Tag: Sensivel
    ├── trs_processos.nivel_sigilo       → NULL para não autorizados
    └── rfn_processos_analitico.nivel_sigilo → NULL para não autorizados
```

Usuários sem permissão `categoryFineGrainedReader` veem `NULL` no lugar do valor real.

---

## DOCUMENTAÇÃO DE COLUNAS (Dataform)

Todas as colunas de todas as tabelas documentadas diretamente nos arquivos `.sqlx`:

| Arquivo | Colunas documentadas |
|---------|---------------------|
| trs_processos.sqlx | 12 |
| trs_movimentos.sqlx | 5 |
| trs_assuntos.sqlx | 4 |
| rfn_processos_analitico.sqlx | 18 |
| rfn_movimentos_por_classe.sqlx | 11 |

---

## CHECKLIST COMPLETO

| # | O que foi feito | Ferramenta | Status |
|---|----------------|-----------|--------|
| 1 | Pipeline de extração da API DataJud | Python + Cloud Functions | ✅ |
| 2 | Normalização de JSON nested em 3 tabelas | pandas | ✅ |
| 3 | Carga no BigQuery (camada raw) | google-cloud-bigquery | ✅ |
| 4 | Declaração de fontes no Dataform | sources.js | ✅ |
| 5 | Deduplicação e padronização (trusted) | Dataform + SQL | ✅ |
| 6 | Particionamento e clustering (trusted) | BigQuery | ✅ |
| 7 | Métricas analíticas (refined) | Dataform + SQL | ✅ |
| 8 | Data Lake com 3 zonas e 3 assets | Dataplex | ✅ |
| 9 | 3 scans de Data Quality — 13 regras | Dataplex | ✅ |
| 10 | 4 scans de Data Profile | Dataplex | ✅ |
| 11 | Glossário com 12 termos em 3 categorias | Knowledge Catalog | ✅ |
| 12 | Template de metadados em 8 tabelas | Knowledge Catalog | ✅ |
| 13 | Business Terms linkados às colunas | Knowledge Catalog | ✅ |
| 14 | Mascaramento de coluna sensível (nivel_sigilo) | Policy Tags | ✅ |
| 15 | Documentação de colunas nos arquivos SQLX | Dataform | ✅ |

---

## CONCEITOS APLICADOS

| Conceito | Onde foi aplicado |
|----------|------------------|
| Arquitetura Medallion (raw/trusted/refined) | BigQuery + Dataform |
| Deduplicação com ROW_NUMBER() OVER PARTITION | trs_processos, trs_movimentos, trs_assuntos |
| Particionamento e Clustering | trs_processos, trs_movimentos, rfn_processos_analitico |
| Normalização de dados nested (JSON → tabelas) | transform.py |
| Column-level Security (mascaramento) | nivel_sigilo via Policy Tags |
| Data Quality Rules (Completeness, Uniqueness, Validity) | 3 tabelas — 13 regras |
| Data Profiling estatístico | 4 tabelas |
| Business Glossary linkado a colunas | Knowledge Catalog |
| Metadata templates (Aspect Types) | 8 tabelas |
| Automação via REST API | aspectos, policy tags, profile scans |
| Infrastructure as Code | SQLX, YAML, sources.js |
