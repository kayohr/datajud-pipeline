# Documentação do Projeto — Pipeline de Dados Judiciais TRE-RN
## GCP | BigQuery | Dataform | Dataplex | Knowledge Catalog

---

## VISÃO GERAL

Este projeto implementa um pipeline completo de dados para processos judiciais do **TRE-RN (Tribunal Regional Eleitoral do Rio Grande do Norte)**, utilizando a **API pública DataJud do CNJ** como fonte de dados. A arquitetura segue o modelo **Medallion** (raw → trusted → refined) e inclui governança, qualidade e catalogação de dados na GCP.

```
API DataJud CNJ
      │
      ▼
┌─────────────────┐
│  Cloud Function  │  ← extração e carga automática
│  (Python)        │
└────────┬────────┘
         │
         ▼
┌─────────────────────────────────────────────────────┐
│                    BigQuery                          │
│                                                     │
│  raw_api_quality        trusted_api_quality         │
│  ├── processos    ──►   ├── trs_processos           │
│  ├── movimentos   ──►   ├── trs_movimentos          │
│  └── assuntos     ──►   └── trs_assuntos            │
│                                    │                │
│                                    ▼                │
│                         refined_api_quality         │
│                         ├── rfn_processos_analitico │
│                         └── rfn_movimentos_por_classe│
└─────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────┐
│              Governança (Dataplex)                   │
│  Data Lake → Zonas → Assets                         │
│  Data Quality Scans                                 │
│  Data Profile Scans                                 │
│  Glossário + Metadados + Policy Tags                │
└─────────────────────────────────────────────────────┘
```

**Projeto GCP:** `project-08c72907-e690-4f66-812`
**Região:** `us-central1`
**Fonte:** API pública DataJud CNJ — TRE-RN

---

## ETAPA 1 — EXTRAÇÃO E CARGA (Cloud Functions + BigQuery)

### O que foi feito

Construção de um pipeline Python com 4 módulos implantados no **Cloud Functions**, responsáveis por extrair dados da API DataJud, transformar em DataFrames e carregar no BigQuery na camada raw.

### Módulos do pipeline

#### `config.py`
Centraliza as configurações da API:
```python
API_URL = "https://api-publica.datajud.cnj.jus.br/api_publica_tre-rn/_search"
API_KEY = "APIKey cDZHYzlZa0JadVREZDJCendFbXNreEhH"
SIZE = 5  # quantidade de processos por requisição
```

#### `extract.py`
Faz a requisição `POST` à API DataJud e retorna os dados brutos em JSON.
- Autenticação via API Key no header
- Retorna lista de processos com movimentos e assuntos aninhados (nested JSON)

#### `transform.py`
Transforma o JSON bruto em 3 DataFrames separados:
- **df_processos** — dados do processo (tribunal, grau, classe, órgão, sigilo, datas)
- **df_movimentos** — movimentos processuais (código, nome, data/hora)
- **df_assuntos** — assuntos vinculados ao processo (código, nome)

A separação é necessária porque a API retorna movimentos e assuntos **aninhados** dentro de cada processo (estrutura JSON nested), e o BigQuery trabalha melhor com tabelas normalizadas.

#### `load.py`
Carrega os DataFrames no BigQuery:
- **Projeto:** `project-08c72907-e690-4f66-812`
- **Dataset:** `raw_api_quality`
- **Modo:** `WRITE_TRUNCATE` (substitui os dados a cada execução)
- **Localização:** `us-central1`

#### `main.py`
Orquestrador — chama extract → transform → load em sequência:
```python
def main(request=None):
    data = get_data()
    df_processos, df_movimentos, df_assuntos = process_data(data)
    load_to_bq(df_processos, df_movimentos, df_assuntos)
```

### Datasets criados no BigQuery (camada raw)

| Dataset | Tabela | Descrição |
|---------|--------|-----------|
| raw_api_quality | processos | Dados brutos dos processos judiciais |
| raw_api_quality | movimentos | Movimentos processuais brutos |
| raw_api_quality | assuntos | Assuntos processuais brutos |

### Problema encontrado e solução
- **Erro:** `google.auth.exceptions.DefaultCredentialsError` ao testar localmente
- **Causa:** Application Default Credentials (ADC) não configurado
- **Solução:** `gcloud auth application-default login`

---

## ETAPA 2 — TRANSFORMAÇÃO (Dataform)

### O que é o Dataform

Dataform é um serviço da GCP para transformação de dados dentro do BigQuery usando arquivos `.sqlx` (SQL + configuração). Permite criar pipelines de transformação com dependências entre tabelas, documentação embutida por coluna e execução orquestrada.

### Estrutura de arquivos no Dataform (console GCP)

```
definitions/
├── trusted/
│   ├── sources.js              ← declara as tabelas raw como fontes
│   ├── trs_processos.sqlx
│   ├── trs_movimentos.sqlx
│   └── trs_assuntos.sqlx
└── refined/
    ├── rfn_processos_analitico.sqlx
    └── rfn_movimentos_por_classe.sqlx

workflow_settings.yaml
```

#### `workflow_settings.yaml`
```yaml
defaultProject: project-08c72907-e690-4f66-812
defaultLocation: us-central1
defaultDataset: trusted_api_quality
defaultAssertionDataset: dataform_assertions
dataformCoreVersion: 3.0.0
```

#### `sources.js` — arquivo crítico
Declara as tabelas raw como fontes para o Dataform poder referenciá-las com `${ref()}`:
```js
declare({ schema: "raw_api_quality", name: "processos" });
declare({ schema: "raw_api_quality", name: "movimentos" });
declare({ schema: "raw_api_quality", name: "assuntos" });
```

### Tabelas da camada Trusted

#### `trs_processos`
- **Deduplicação:** `ROW_NUMBER() OVER (PARTITION BY id_processo ORDER BY data_atualizacao DESC)` — mantém o registro mais recente de cada processo
- **Padronização:** `UPPER(TRIM())` em tribunal e grau, `INITCAP(TRIM())` em nomes, `CAST` em datas
- **Partição:** `data_ajuizamento` (DATE)
- **Cluster:** `tribunal`, `grau`

#### `trs_movimentos`
- **Deduplicação:** `PARTITION BY id_processo, codigo_movimento, data_hora`
- **Padronização:** `INITCAP(TRIM())` no nome, `CAST AS TIMESTAMP` na data
- **Partição:** `DATE(data_hora)`
- **Cluster:** `id_processo`

#### `trs_assuntos`
- **Deduplicação:** `PARTITION BY id_processo, codigo_assunto`
- **Padronização:** `INITCAP(TRIM())` no nome

### Tabelas da camada Refined

#### `rfn_processos_analitico`
Visão consolidada por processo com métricas calculadas:
- `qtd_movimentos` — tipos distintos de movimentos
- `primeiro_movimento` / `ultimo_movimento` — timestamps
- `dias_tramitacao` — `DATE_DIFF` entre primeiro e último movimento
- `qtd_assuntos` — assuntos distintos
- `assuntos` — `STRING_AGG` com todos os assuntos separados por ` | `
- **Partição:** `data_ajuizamento` | **Cluster:** `tribunal`, `grau`, `classe_nome`

#### `rfn_movimentos_por_classe`
Agregação de movimentos por classe processual e tribunal:
- `qtd_ocorrencias` — total de ocorrências do movimento naquela classe
- `qtd_processos` — processos distintos com aquele movimento
- `primeira_ocorrencia` / `ultima_ocorrencia` — range temporal

### Problemas encontrados e soluções

| Problema | Causa | Solução |
|----------|-------|---------|
| "Could not resolve" nas tabelas raw | Tabelas raw não declaradas como fontes | Criar `sources.js` com `declare()` |
| Erro de PARTITION BY | `DATE(data_ajuizamento)` mas coluna já era DATE após CAST | Mudar para `partitionBy: "data_ajuizamento"` |
| Projeto errado selecionado | Usuário estava em outro projeto GCP | Selecionar `project-08c72907-e690-4f66-812` |

---

## ETAPA 3 — GOVERNANÇA (Dataplex)

### O que é o Dataplex

Dataplex é o serviço de governança de dados da GCP. Ele organiza dados distribuídos em datasets do BigQuery em uma estrutura lógica de **Lake → Zona → Asset**, sem mover os dados. Sobre essa estrutura, oferece Data Quality, Data Profile e Discovery automático.

### Estrutura criada

```
Lake: tre-rn-data-lake (us-central1)
├── Zona: raw-zone      (Tipo: Raw)      → Asset: raw_api_quality
├── Zona: trusted-zone  (Tipo: Curated)  → Asset: trusted_api_quality
└── Zona: refined-zone  (Tipo: Curated)  → Asset: refined_api_quality
```

### Problema encontrado e solução
- **Erro:** "does not have sufficient permission on BigQuery dataset"
- **Causa:** Service account do Dataplex sem acesso ao dataset
- **Solução:**
```bash
gcloud projects add-iam-policy-binding project-08c72907-e690-4f66-812 \
  --member="serviceAccount:SERVICE_ACCOUNT" \
  --role="roles/bigquery.dataViewer"
```

---

## ETAPA 4 — DATA QUALITY

### Scans criados e regras

#### `dq-trs-processos` — 5 regras
| Coluna | Tipo de Regra | Dimensão |
|--------|--------------|----------|
| id_processo | Non-null | COMPLETENESS |
| numero_processo | Non-null | COMPLETENESS |
| id_processo | Uniqueness | UNIQUENESS |
| nivel_sigilo | Range (0 a 5) | VALIDITY |
| data_ajuizamento | Non-null | COMPLETENESS |

#### `dq-trs-movimentos` — 4 regras
| Coluna | Tipo de Regra | Dimensão |
|--------|--------------|----------|
| id_processo | Non-null | COMPLETENESS |
| codigo_movimento | Non-null | COMPLETENESS |
| data_hora | Non-null | COMPLETENESS |
| — | Row condition: `data_hora <= CURRENT_TIMESTAMP()` | VALIDITY |

#### `dq-rfn-processos-analitico` — 4 regras
| Coluna | Tipo de Regra | Dimensão |
|--------|--------------|----------|
| id_processo | Non-null | COMPLETENESS |
| id_processo | Uniqueness | UNIQUENESS |
| — | Row condition: `qtd_movimentos >= 0` | VALIDITY |
| — | Row condition: `dias_tramitacao >= 0 OR IS NULL` | VALIDITY |

**Resultado:** Todos os 3 scans com status **Aprovado**.

---

## ETAPA 5 — DATA PROFILE

### Scans criados

| Scan | Tabela | Status |
|------|--------|--------|
| profile-trs-processos | trs_processos | Concluído |
| profile-trs-movimentos | trs_movimentos | Concluído |
| profile-trs-assuntos | trs_assuntos | Concluído |
| profile-rfn-processos-analitico | rfn_processos_analitico | Concluído |

Cada scan gera por coluna: % nulos, valores únicos, mín/máx, média, quartis, comprimento de strings e top 10 valores mais frequentes.

---

## ETAPA 6 — KNOWLEDGE CATALOG

### Glossário de Negócio

**Glossário Judicial TRE-RN** com 3 categorias e 12 termos:

```
├── Processo Judicial
│   ├── ID do Processo
│   ├── Número do Processo
│   ├── Tribunal
│   ├── Grau
│   ├── Data de Ajuizamento
│   └── Nível de Sigilo
├── Classificação Processual
│   ├── Classe Processual
│   ├── Assunto
│   └── Órgão Julgador
└── Movimentação
    ├── Código do Movimento
    ├── Nome do Movimento
    └── Data do Movimento
```

### Template de Metadados (Aspect Type)

**"Governanca Judicial TRE-RN"** — 6 campos aplicados nas 8 tabelas do projeto:

| Campo | Tipo | Valor aplicado |
|-------|------|---------------|
| proprietario | string | kayogcp@gmail.com |
| dominio | string | Judicial |
| camada | enum | raw / trusted / refined |
| fonte | string | API DataJud CNJ |
| classificacao | enum | Publico |
| contem_pii | bool | false |

### Business Terms linkados às colunas (trs_processos)

| Coluna | Termo |
|--------|-------|
| id_processo | ID do Processo |
| numero_processo | Número do Processo |
| tribunal | Tribunal |
| grau | Grau |
| data_ajuizamento | Data de Ajuizamento |

---

## ETAPA 7 — SEGURANÇA (Policy Tags)

### Estrutura criada

```
Taxonomia: Seguranca TRE-RN (us-central1)
└── Policy Tag: Sensivel
    ├── Aplicada em: trs_processos.nivel_sigilo
    └── Aplicada em: rfn_processos_analitico.nivel_sigilo
```

**Quem vê os dados reais:** `kayogcp@gmail.com` (`categoryFineGrainedReader`)
**Quem vê NULL:** qualquer usuário sem essa permissão

Criado via API REST:
```bash
# Criar taxonomia
curl -X POST .../taxonomies -d '{"displayName": "Seguranca TRE-RN", ...}'

# Criar policy tag
curl -X POST .../policyTags -d '{"displayName": "Sensivel", ...}'

# Conceder acesso
curl -X POST .../policyTags/ID:setIamPolicy -d '{"role": "categoryFineGrainedReader", ...}'
```

---

## ETAPA 8 — DOCUMENTAÇÃO DE COLUNAS NO DATAFORM

Adicionadas descrições (`columns: {}`) em todos os 5 arquivos `.sqlx` no console do Dataform. As descrições aparecem automaticamente no BigQuery e no Knowledge Catalog.

| Arquivo | Colunas documentadas |
|---------|---------------------|
| trs_processos.sqlx | 12 |
| trs_movimentos.sqlx | 5 |
| trs_assuntos.sqlx | 4 |
| rfn_processos_analitico.sqlx | 18 |
| rfn_movimentos_por_classe.sqlx | 11 |

---

## RESUMO GERAL

| Etapa | Recurso | Status |
|-------|---------|--------|
| Extração | Pipeline Python no Cloud Functions | ✓ |
| Raw | 3 tabelas no BigQuery | ✓ |
| Trusted | 3 tabelas Dataform (dedup + padronização) | ✓ |
| Refined | 2 tabelas Dataform (métricas calculadas) | ✓ |
| Data Lake | Dataplex Lake + 3 Zonas + 3 Assets | ✓ |
| Data Quality | 3 scans — 13 regras — todos aprovados | ✓ |
| Data Profile | 4 scans estatísticos — todos concluídos | ✓ |
| Glossário | 12 termos em 3 categorias | ✓ |
| Metadados | Template com 6 campos em 8 tabelas | ✓ |
| Business Terms | Termos linkados às colunas | ✓ Parcial |
| Segurança | Policy Tag mascarando nivel_sigilo | ✓ |
| Docs colunas | Descriptions em 5 arquivos SQLX | ✓ |

---

## TECNOLOGIAS UTILIZADAS

| Tecnologia | Para que foi usada |
|------------|-------------------|
| Python 3 | Pipeline de extração e carga |
| requests | Chamadas à API DataJud |
| pandas | Transformação dos dados |
| google-cloud-bigquery | Carga no BigQuery |
| Google Cloud Functions | Hospedagem do pipeline |
| Google Cloud BigQuery | Armazenamento e processamento SQL |
| Google Dataform | Transformação SQL (trusted + refined) |
| Google Dataplex | Data Lake, Quality, Profile, Governança |
| Google Knowledge Catalog | Glossário, Metadados, Business Terms |
| REST API (Python/curl) | Automação de recursos GCP |
| gcloud CLI | Autenticação e gestão de recursos |
