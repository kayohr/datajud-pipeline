# Guia Completo — Dataplex e Data Quality
## Passo a passo pelo Console GCP e Terminal

---

## POR QUE FAZER ISSO?

Antes de começar, entenda o problema que o Dataplex e o Data Quality resolvem:

Imagine que você tem dados espalhados em vários datasets do BigQuery — raw, trusted, refined. Sem governança:
- Não há como saber **quem é responsável** por cada tabela
- Não há como garantir **que os dados estão corretos**
- Não há como saber **se uma coluna tem nulos demais**
- Qualquer pessoa pode acessar **dados sensíveis** sem restrição
- Não há **documentação** de onde os dados vieram

O **Dataplex** resolve a organização e governança. O **Data Quality** resolve a confiabilidade. Juntos, eles transformam dados em ativos confiáveis e rastreáveis.

---

## PARTE 1 — DATAPLEX

### O que é?

Dataplex é o serviço da GCP que cria uma **camada de governança** sobre dados que já existem no BigQuery (ou GCS). Ele não move dados — apenas organiza, cataloga e monitora.

A estrutura é:
```
Lake (o data lake inteiro)
└── Zona (agrupamento por camada/domínio)
    └── Asset (o dataset BigQuery real)
```

### Por que ter um Data Lake organizado?

- **Organização:** dados de diferentes camadas ficam separados logicamente
- **Descoberta:** o Dataplex faz discovery automático das tabelas e as registra no Catalog
- **Governança:** você pode aplicar políticas de acesso por zona
- **Base para Quality e Profile:** os scans de qualidade e perfil dependem do Dataplex para rodar

---

### PASSO 1 — Habilitar a API do Dataplex

**Por que:** sem a API habilitada, o serviço não aparece no console e nenhum recurso pode ser criado.

**Manual (Console GCP):**
1. Acesse [console.cloud.google.com](https://console.cloud.google.com)
2. Confirme o projeto: **project-08c72907-e690-4f66-812** (canto superior esquerdo)
3. Menu lateral → **"APIs e serviços"** → **"Biblioteca"**
4. Pesquise **"Dataplex"**
5. Clique em **"Cloud Dataplex API"** → **"Ativar"**

**Terminal:**
```bash
gcloud services enable dataplex.googleapis.com \
  --project=project-08c72907-e690-4f66-812

# Verificar se está ativo
gcloud services list --enabled \
  --filter="name:dataplex" \
  --project=project-08c72907-e690-4f66-812
```

---

### PASSO 2 — Acessar o Dataplex

**Por que:** é o painel central de onde você cria e gerencia todos os recursos de governança.

**Manual (Console GCP):**
1. No menu lateral esquerdo, role até **"Analytics"**
2. Clique em **"Dataplex"**
3. Você verá o menu com: Manage, Profile, Quality, Catalog, etc.

> Dica: se não encontrar, use a barra de pesquisa no topo e digite "Dataplex"

---

### PASSO 3 — Criar o Data Lake

**Por que:** o Lake é o container principal. Tudo — zonas, assets, scans — fica dentro dele. É o nome lógico do seu data lake inteiro.

**Manual (Console GCP):**
1. No Dataplex, clique em **"Manage"** no menu lateral
2. Clique em **"+ Create Lake"**
3. Preencha:
   - **Display name:** `TRE-RN Data Lake`
   - **ID:** `tre-rn-data-lake` (preenchido automaticamente)
   - **Region:** `us-central1`
   - **Description:** `Data lake para dados judiciais do TRE-RN extraídos da API DataJud CNJ`
4. Clique em **"Create"**
5. Aguarde o status mudar para **"Active"** (1-2 minutos)

**Terminal:**
```bash
gcloud dataplex lakes create tre-rn-data-lake \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1 \
  --display-name="TRE-RN Data Lake" \
  --description="Data lake para dados judiciais do TRE-RN extraídos da API DataJud CNJ"
```

---

### PASSO 4 — Criar as Zonas

**Por que:** as zonas separam os dados por camada de maturidade (raw, trusted, refined). Isso permite aplicar políticas de acesso diferentes por camada — por exemplo, só engenheiros acessam raw, analistas acessam refined.

Existem dois tipos de zona:
- **Raw (Zona bruta):** para dados não processados, sem estrutura garantida
- **Curated (Zona selecionada):** para dados tratados e confiáveis

**Manual (Console GCP) — repita para cada zona:**
1. Clique no lake **"TRE-RN Data Lake"**
2. Clique na aba **"Zones"**
3. Clique em **"+ Add Zone"**
4. Preencha conforme a tabela abaixo
5. Em **"Resource specification"** → selecione **"BigQuery dataset"**
6. Em **"Data locations"** → `us-central1`
7. Clique em **"Create"**

| Campo | raw-zone | trusted-zone | refined-zone |
|-------|----------|-------------|-------------|
| Display name | Raw Zone | Trusted Zone | Refined Zone |
| ID | raw-zone | trusted-zone | refined-zone |
| Type | **Raw** | **Curated** | **Curated** |
| Description | Dados brutos da API DataJud | Dados padronizados via Dataform | Dados agregados e analíticos |

**Terminal:**
```bash
# Raw Zone
gcloud dataplex zones create raw-zone \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1 \
  --lake=tre-rn-data-lake \
  --type=RAW \
  --display-name="Raw Zone" \
  --description="Dados brutos da API DataJud" \
  --resource-spec-type=BIGQUERY_DATASET \
  --resource-spec-locations=us-central1

# Trusted Zone
gcloud dataplex zones create trusted-zone \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1 \
  --lake=tre-rn-data-lake \
  --type=CURATED \
  --display-name="Trusted Zone" \
  --description="Dados padronizados via Dataform" \
  --resource-spec-type=BIGQUERY_DATASET \
  --resource-spec-locations=us-central1

# Refined Zone
gcloud dataplex zones create refined-zone \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1 \
  --lake=tre-rn-data-lake \
  --type=CURATED \
  --display-name="Refined Zone" \
  --description="Dados agregados e analíticos" \
  --resource-spec-type=BIGQUERY_DATASET \
  --resource-spec-locations=us-central1
```

---

### PASSO 5 — Adicionar Assets (vincular datasets BigQuery)

**Por que:** o Asset é o vínculo entre a zona do Dataplex e o dataset real do BigQuery. Sem isso, o Dataplex não sabe quais dados pertencem a qual zona. Após vincular, o Dataplex faz **discovery automático** das tabelas e as registra no Knowledge Catalog.

**Manual (Console GCP) — repita para cada zona:**
1. Clique na zona desejada (ex: **"Raw Zone"**)
2. Clique na aba **"Assets"**
3. Clique em **"+ Add Asset"**
4. Preencha:
   - **Display name:** ex. `raw_api_quality`
   - **Type:** `BigQuery dataset`
5. Em **"BigQuery dataset"** → clique em **"Browse"** → selecione o dataset
6. Em **"Discovery settings"** → marque **"Enable discovery"**
7. Clique em **"Continue"** → **"Submit"**

| Zona | Asset Name | Dataset BigQuery |
|------|-----------|-----------------|
| raw-zone | raw_api_quality | raw_api_quality |
| trusted-zone | trusted_api_quality | trusted_api_quality |
| refined-zone | refined_api_quality | refined_api_quality |

> **Erro comum:** "does not have sufficient permission on BigQuery dataset"
>
> **Causa:** O service account do Dataplex não tem acesso ao dataset do BigQuery.
>
> **Solução:**
> ```bash
> # Descobrir o service account do Dataplex
> gcloud projects get-iam-policy project-08c72907-e690-4f66-812 \
>   --flatten="bindings[].members" \
>   --filter="bindings.role:roles/dataplex.serviceAgent" \
>   --format="value(bindings.members)"
>
> # Conceder acesso (substitua SERVICE_ACCOUNT pelo valor retornado)
> gcloud projects add-iam-policy-binding project-08c72907-e690-4f66-812 \
>   --member="serviceAccount:SERVICE_ACCOUNT" \
>   --role="roles/bigquery.dataViewer"
> ```

> **Outro erro comum:** "resource already has Dataplex labels"
>
> **Causa:** O dataset já está vinculado a outra zona.
>
> **Solução:** Remova o asset da zona errada primeiro, depois adicione à zona correta.

**Terminal:**
```bash
# Asset na Raw Zone
gcloud dataplex assets create raw-api-quality \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1 \
  --lake=tre-rn-data-lake \
  --zone=raw-zone \
  --display-name="raw_api_quality" \
  --resource-spec-type=BIGQUERY_DATASET \
  --resource-spec-name=projects/project-08c72907-e690-4f66-812/datasets/raw_api_quality

# Asset na Trusted Zone
gcloud dataplex assets create trusted-api-quality \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1 \
  --lake=tre-rn-data-lake \
  --zone=trusted-zone \
  --display-name="trusted_api_quality" \
  --resource-spec-type=BIGQUERY_DATASET \
  --resource-spec-name=projects/project-08c72907-e690-4f66-812/datasets/trusted_api_quality

# Asset na Refined Zone
gcloud dataplex assets create refined-api-quality \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1 \
  --lake=tre-rn-data-lake \
  --zone=refined-zone \
  --display-name="refined_api_quality" \
  --resource-spec-type=BIGQUERY_DATASET \
  --resource-spec-name=projects/project-08c72907-e690-4f66-812/datasets/refined_api_quality
```

---

## PARTE 2 — DATA QUALITY

### O que é?

Data Quality Scans são verificações automáticas que o Dataplex executa sobre as tabelas para garantir que os dados atendem a regras de negócio definidas. Cada regra é classificada por uma **dimensão de qualidade**.

### Por que ter Data Quality?

Sem verificação de qualidade você não sabe:
- Se chegaram dados nulos em colunas obrigatórias
- Se um processo está duplicado
- Se uma data é inválida (ex: data futura em campo de passado)
- Se um valor está fora do range esperado

Com Data Quality você tem **alertas automáticos** e um **score de qualidade** por tabela, por dimensão e por coluna.

### Dimensões de qualidade

| Dimensão | O que verifica | Exemplo |
|----------|---------------|---------|
| **COMPLETENESS** | Campos obrigatórios não podem ser nulos | `id_processo` não pode ser NULL |
| **UNIQUENESS** | Valores não podem se repetir | `id_processo` deve ser único |
| **VALIDITY** | Valores devem obedecer regras de negócio | `nivel_sigilo` entre 0 e 5 |
| **CONSISTENCY** | Consistência entre campos | `data_fim >= data_inicio` |
| **ACCURACY** | Valores corretos comparados a uma referência | Código existe na tabela de referência |

### Tipos de regras disponíveis

| Tipo | Quando usar |
|------|------------|
| `Non-null expectation` | Coluna obrigatória — não pode ter nulos |
| `Uniqueness expectation` | Chave primária — não pode ter duplicatas |
| `Range expectation` | Valor numérico deve estar entre min e max |
| `Row condition expectation` | Condição SQL livre — ex: `data_hora <= CURRENT_TIMESTAMP()` |
| `Set expectation` | Valor deve estar em uma lista de valores válidos |
| `Regex expectation` | Valor deve seguir um padrão (ex: formato CPF) |
| `Statistic range expectation` | Média/mediana/desvio dentro de um range |

---

### PASSO 6 — Criar o Scan de Qualidade para trs_processos

**Por que esta tabela:** é a tabela central do projeto. Se `id_processo` for nulo ou duplicado, toda a cadeia de transformação produz resultados errados. O `nivel_sigilo` entre 0 e 5 garante que nenhum valor inválido passou pela carga.

**Manual (Console GCP):**
1. No Dataplex (ou Knowledge Catalog), clique em **"Qualidade e perfilamento de dados"** no menu lateral
2. Clique em **"+ Criar verificação de qualidade de dados"**
3. Em **"Tabela"** → clique em **"Procurar"**
   - Dataset: `trusted_api_quality` → Table: `trs_processos`
4. Preencha:
   - **Nome de exibição:** `DQ - trs_processos`
   - **ID:** `dq-trs-processos`
   - **Region:** `us-central1`
5. Clique em **"Continuar"**
6. **Escopo:** `Dados completos`
7. **Programação:** `Sob demanda`
8. Clique em **"Continuar"**
9. Adicione as regras clicando em **"+ Adicionar regra"**:

**Regra 1 — id_processo não nulo:**
- Tipo: `Non-null expectation` | Coluna: `id_processo` | Dimensão: `COMPLETENESS`

**Regra 2 — numero_processo não nulo:**
- Tipo: `Non-null expectation` | Coluna: `numero_processo` | Dimensão: `COMPLETENESS`

**Regra 3 — id_processo único:**
- Tipo: `Uniqueness expectation` | Coluna: `id_processo` | Dimensão: `UNIQUENESS`

**Regra 4 — nivel_sigilo entre 0 e 5:**
- Tipo: `Range expectation` | Coluna: `nivel_sigilo` | Min: `0` | Max: `5` | Dimensão: `VALIDITY`

**Regra 5 — data_ajuizamento não nulo:**
- Tipo: `Non-null expectation` | Coluna: `data_ajuizamento` | Dimensão: `COMPLETENESS`

10. Clique em **"Criar"**
11. Clique em **"Executar agora"**
12. Aguarde ~2 minutos e clique em **"Atualizar"**

**Terminal:**
```bash
# Criar arquivo de spec
cat > /tmp/dq-processos.yaml << 'EOF'
rules:
  - column: id_processo
    dimension: COMPLETENESS
    nonNullExpectation: {}
  - column: numero_processo
    dimension: COMPLETENESS
    nonNullExpectation: {}
  - column: id_processo
    dimension: UNIQUENESS
    uniquenessExpectation: {}
  - column: nivel_sigilo
    dimension: VALIDITY
    rangeExpectation:
      minValue: "0"
      maxValue: "5"
  - column: data_ajuizamento
    dimension: COMPLETENESS
    nonNullExpectation: {}
EOF

# Criar o scan
gcloud dataplex datascans create data-quality dq-trs-processos \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1 \
  --display-name="DQ - trs_processos" \
  --data-source-resource=//bigquery.googleapis.com/projects/project-08c72907-e690-4f66-812/datasets/trusted_api_quality/tables/trs_processos \
  --data-quality-spec-file=/tmp/dq-processos.yaml

# Executar
gcloud dataplex datascans run dq-trs-processos \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1
```

---

### PASSO 7 — Criar o Scan de Qualidade para trs_movimentos

**Por que esta tabela:** movimentos sem `id_processo` ficam órfãos — impossível relacionar com o processo. `data_hora` futura indica dado corrompido na origem.

**Manual (Console GCP):**
1. Repita os passos 1-8 do Passo 6, selecionando `trs_movimentos`
2. **Nome:** `DQ - trs_movimentos` | **ID:** `dq-trs-movimentos`
3. Adicione as regras:

**Regra 1:** `Non-null` | `id_processo` | `COMPLETENESS`

**Regra 2:** `Non-null` | `codigo_movimento` | `COMPLETENESS`

**Regra 3:** `Non-null` | `data_hora` | `COMPLETENESS`

**Regra 4 — data não pode ser futura:**
- Tipo: `Row condition expectation`
- Expressão SQL: `data_hora <= CURRENT_TIMESTAMP()`
- Dimensão: `VALIDITY`

4. Clique em **"Criar"** → **"Executar agora"**

**Terminal:**
```bash
cat > /tmp/dq-movimentos.yaml << 'EOF'
rules:
  - column: id_processo
    dimension: COMPLETENESS
    nonNullExpectation: {}
  - column: codigo_movimento
    dimension: COMPLETENESS
    nonNullExpectation: {}
  - column: data_hora
    dimension: COMPLETENESS
    nonNullExpectation: {}
  - dimension: VALIDITY
    rowConditionExpectation:
      sqlExpression: "data_hora <= CURRENT_TIMESTAMP()"
EOF

gcloud dataplex datascans create data-quality dq-trs-movimentos \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1 \
  --display-name="DQ - trs_movimentos" \
  --data-source-resource=//bigquery.googleapis.com/projects/project-08c72907-e690-4f66-812/datasets/trusted_api_quality/tables/trs_movimentos \
  --data-quality-spec-file=/tmp/dq-movimentos.yaml

gcloud dataplex datascans run dq-trs-movimentos \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1
```

---

### PASSO 8 — Criar o Scan de Qualidade para rfn_processos_analitico

**Por que esta tabela:** é a tabela consumida por analistas e dashboards. Se `id_processo` estiver duplicado aqui, relatórios contarão processos em dobro. `qtd_movimentos` e `dias_tramitacao` negativos indicam bug na transformação.

**Manual (Console GCP):**
1. Repita os passos 1-8, selecionando `refined_api_quality` → `rfn_processos_analitico`
2. **Nome:** `DQ - rfn_processos_analitico` | **ID:** `dq-rfn-processos-analitico`
3. Adicione as regras:

**Regra 1:** `Non-null` | `id_processo` | `COMPLETENESS`

**Regra 2:** `Uniqueness` | `id_processo` | `UNIQUENESS`

**Regra 3 — qtd_movimentos não pode ser negativo:**
- Tipo: `Row condition expectation`
- SQL: `qtd_movimentos >= 0`
- Dimensão: `VALIDITY`

**Regra 4 — dias_tramitacao não pode ser negativo:**
- Tipo: `Row condition expectation`
- SQL: `dias_tramitacao >= 0 OR dias_tramitacao IS NULL`
- Dimensão: `VALIDITY`

4. Clique em **"Criar"** → **"Executar agora"**

**Terminal:**
```bash
cat > /tmp/dq-refined.yaml << 'EOF'
rules:
  - column: id_processo
    dimension: COMPLETENESS
    nonNullExpectation: {}
  - column: id_processo
    dimension: UNIQUENESS
    uniquenessExpectation: {}
  - dimension: VALIDITY
    rowConditionExpectation:
      sqlExpression: "qtd_movimentos >= 0"
  - dimension: VALIDITY
    rowConditionExpectation:
      sqlExpression: "dias_tramitacao >= 0 OR dias_tramitacao IS NULL"
EOF

gcloud dataplex datascans create data-quality dq-rfn-processos-analitico \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1 \
  --display-name="DQ - rfn_processos_analitico" \
  --data-source-resource=//bigquery.googleapis.com/projects/project-08c72907-e690-4f66-812/datasets/refined_api_quality/tables/rfn_processos_analitico \
  --data-quality-spec-file=/tmp/dq-refined.yaml

gcloud dataplex datascans run dq-rfn-processos-analitico \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1
```

---

### PASSO 9 — Ver os Resultados dos Scans

**Por que verificar:** o resultado mostra exatamente quais regras passaram, quais falharam, e qual % de linhas está em conformidade. É o insumo para decidir se os dados podem ser usados.

**Manual (Console GCP):**
1. No menu lateral → **"Qualidade e perfilamento de dados"**
2. Você verá a lista de scans com status: `Aprovado` / `Reprovado`
3. Clique em um scan para ver os detalhes
4. Na aba **"Resultados dos jobs mais recentes"** você verá:
   - **Score geral** (ex: 100% = todas as regras passaram)
   - **Por dimensão:** Completeness, Uniqueness, Validity
   - **Por coluna:** quais colunas falharam e % de linhas conformes
   - **Por regra:** passou / falhou individualmente

**Terminal:**
```bash
# Listar jobs de um scan
gcloud dataplex datascans jobs list \
  --datascan=dq-trs-processos \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1

# Ver resultado detalhado de um job (substitua JOB_ID)
gcloud dataplex datascans jobs describe JOB_ID \
  --datascan=dq-trs-processos \
  --project=project-08c72907-e690-4f66-812 \
  --location=us-central1
```

---

## PARTE 3 — DATA PROFILE

### O que é?

Data Profile é um scan que analisa estatisticamente cada coluna da tabela e gera métricas automáticas. Diferente do Data Quality (que verifica regras que você definiu), o Profile **descobre** características dos dados sem você precisar definir nada.

### Por que ter Data Profile?

- **Entender os dados** antes de criar regras de qualidade
- **Detectar anomalias** — ex: coluna com 80% de nulos que deveria ser obrigatória
- **Documentação automática** — as estatísticas aparecem na aba "Perfil de dados" do Catalog
- **Base para decisões** — ex: ver que `nivel_sigilo` só tem valores 0 e 1, nunca 5

### O que o Profile gera por coluna

| Métrica | Para colunas numéricas | Para colunas texto |
|---------|----------------------|-------------------|
| % nulos | ✓ | ✓ |
| Valores únicos | ✓ | ✓ |
| Top 10 valores | ✓ | ✓ |
| Mínimo / Máximo | ✓ | Comprimento mín/máx |
| Média | ✓ | Comprimento médio |
| Quartis | ✓ | — |

---

### PASSO 10 — Criar os Scans de Perfil

**Manual (Console GCP):**
1. No menu lateral → **"Qualidade e perfilamento de dados"**
2. Clique em **"+ Criar verificação de perfil de dados"**
3. Preencha:
   - **Nome:** `Profile - trs_processos`
   - **ID:** `profile-trs-processos`
   - **Tabela:** `trusted_api_quality` → `trs_processos`
   - **Modo:** `Padrão`
   - **Escopo:** `Dados completos`
   - **Publicação:** marque **"Publish results to Knowledge Catalog"**
   - **Programação:** `Sob demanda`
4. Clique em **"Criar"**
5. Clique em **"Executar agora"**
6. Repita para as outras tabelas:

| Nome | ID | Tabela |
|------|----|--------|
| Profile - trs_movimentos | profile-trs-movimentos | trusted_api_quality.trs_movimentos |
| Profile - trs_assuntos | profile-trs-assuntos | trusted_api_quality.trs_assuntos |
| Profile - rfn_processos_analitico | profile-rfn-processos-analitico | refined_api_quality.rfn_processos_analitico |

**Terminal:**
```bash
# Criar os 3 scans de perfil via API
TOKEN=$(gcloud auth print-access-token)
PROJECT="project-08c72907-e690-4f66-812"
LOCATION="us-central1"

for SCAN_CONFIG in \
  "profile-trs-movimentos|Profile - trs_movimentos|trusted_api_quality|trs_movimentos" \
  "profile-trs-assuntos|Profile - trs_assuntos|trusted_api_quality|trs_assuntos" \
  "profile-rfn-processos-analitico|Profile - rfn_processos_analitico|refined_api_quality|rfn_processos_analitico"
do
  ID=$(echo $SCAN_CONFIG | cut -d'|' -f1)
  NAME=$(echo $SCAN_CONFIG | cut -d'|' -f2)
  DATASET=$(echo $SCAN_CONFIG | cut -d'|' -f3)
  TABLE=$(echo $SCAN_CONFIG | cut -d'|' -f4)

  curl -s -X POST \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    "https://dataplex.googleapis.com/v1/projects/${PROJECT}/locations/${LOCATION}/dataScans?dataScanId=${ID}" \
    -d "{
      \"displayName\": \"${NAME}\",
      \"data\": {\"resource\": \"//bigquery.googleapis.com/projects/${PROJECT}/datasets/${DATASET}/tables/${TABLE}\"},
      \"dataProfileSpec\": {\"samplingPercent\": 100}
    }" > /dev/null && echo "Criado: $ID"
done

# Executar todos
for SCAN in profile-trs-movimentos profile-trs-assuntos profile-rfn-processos-analitico; do
  gcloud dataplex datascans run $SCAN \
    --project=$PROJECT \
    --location=$LOCATION 2>/dev/null && echo "Executando: $SCAN"
done
```

---

## ERROS COMUNS E SOLUÇÕES

| Erro | Causa | Solução |
|------|-------|---------|
| "does not have sufficient permission on BigQuery dataset" | Service account do Dataplex sem acesso | Conceder `roles/bigquery.dataViewer` ao SA |
| "resource already has Dataplex labels" | Dataset já está em outra zona | Remover da zona errada antes de adicionar |
| Scan com 0 linhas processadas | Tabela vazia | Executar o pipeline para popular a tabela |
| Status "Reprovado" no scan | Regra violada pelos dados | Ver detalhes do job para identificar a regra e as linhas |
| Asset criado na zona errada | Seleção incorreta durante a criação | Deletar o asset e recriar na zona correta |

---

## RESUMO — O QUE FOI CRIADO NESTE PROJETO

### Dataplex
| Recurso | Nome | Detalhes |
|---------|------|----------|
| Lake | tre-rn-data-lake | Região us-central1 |
| Zona | raw-zone | Tipo Raw → raw_api_quality |
| Zona | trusted-zone | Tipo Curated → trusted_api_quality |
| Zona | refined-zone | Tipo Curated → refined_api_quality |
| Asset | raw_api_quality | Dataset BQ raw_api_quality |
| Asset | trusted_api_quality | Dataset BQ trusted_api_quality |
| Asset | refined_api_quality | Dataset BQ refined_api_quality |

### Data Quality
| Scan | Tabela | Regras | Resultado |
|------|--------|--------|-----------|
| dq-trs-processos | trs_processos | 5 | Aprovado |
| dq-trs-movimentos | trs_movimentos | 4 | Aprovado |
| dq-rfn-processos-analitico | rfn_processos_analitico | 4 | Aprovado |

### Data Profile
| Scan | Tabela | Resultado |
|------|--------|-----------|
| profile-trs-processos | trs_processos | Concluído |
| profile-trs-movimentos | trs_movimentos | Concluído |
| profile-trs-assuntos | trs_assuntos | Concluído |
| profile-rfn-processos-analitico | rfn_processos_analitico | Concluído |
