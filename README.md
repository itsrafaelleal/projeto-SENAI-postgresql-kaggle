# Pipeline de Dados — Predict Future Sales

Pipeline completo em Python + PostgreSQL com Arquitetura Medallion (Raw → Silver → Gold) sobre a base pública [Predict Future Sales](https://www.kaggle.com/competitions/competitive-data-science-predict-future-sales) da 1C Company (Kaggle).

---

## Problema de negócio e objetivo

Uma rede de varejo precisa organizar seu histórico de vendas para responder perguntas comerciais com confiança. Os arquivos brutos chegam com datas como texto, preços como string e sem nenhuma validação de integridade. O objetivo deste pipeline é transformar esses arquivos em dados confiáveis e reproduzíveis, modelados no PostgreSQL e prontos para análise.

---

## Fonte dos dados

- Competição: [Predict Future Sales — Kaggle](https://www.kaggle.com/competitions/competitive-data-science-predict-future-sales)
- Arquivos utilizados: `sales_train.csv`, `items.csv`, `item_categories.csv`, `shops.csv`
- Dados históricos diários de vendas de jan/2013 a out/2015 (1C Company, Rússia)

**Escopo do projeto:** `date_block_num` de 0 a 11 (jan/2013 a dez/2013 — primeiro ano da série). O filtro é aplicado na extração para reduzir volume de processamento sem perda de representatividade analítica.

---

## Arquitetura Medallion

```
Raw (VARCHAR/TEXT)  →  Silver (tipos + FK + constraints)  →  Gold (agregações + VIEWs)
```

| Camada | Onde fica | O que é |
|---|---|---|
| Raw | `raw_sales`, `raw_items`, `raw_categories`, `raw_shops` | Cópia fiel do CSV, tudo como VARCHAR, sem constraints |
| Silver | `silver_sales`, `silver_items`, `silver_categories`, `silver_shops` | Dados limpos, tipados, com PK, FK, NOT NULL, CHECK e UNIQUE |
| Gold | `gold_sales_monthly_shop`, `vw_gold_category_performance` | Agregações e VIEWs analíticas para responder perguntas de negócio |

---

## Diagrama de relações (Silver)

```
silver_categories
    └── item_category_id (PK)
            ▲
silver_items
    ├── item_id (PK)
    └── item_category_id (FK → silver_categories)
            ▲
silver_sales
    ├── id_venda (PK)
    ├── item_id  (FK → silver_items)
    └── shop_id  (FK → silver_shops)

silver_shops
    └── shop_id (PK)
```

---

## Tecnologias

- Python 3.12+
- PostgreSQL
- pandas, psycopg2-binary, python-dotenv, kagglehub, matplotlib, seaborn, jupyter
- uv (gerenciador de pacotes)

---

## Configuração

### 1. Credenciais do PostgreSQL

```bash
cp .env.example .env
```

Edite `.env` com seus dados:

```
DB_HOST=localhost
DB_PORT=5432
DB_NAME=nome_do_banco
DB_USER=seu_usuario
DB_PASSWORD=sua_senha
```

### 2. Autenticação no Kaggle

Gere seu token em [kaggle.com → Account → API → Create New Token](https://www.kaggle.com/settings) e configure:

```bash
mkdir -p ~/.kaggle
echo "SEU_TOKEN_AQUI" > ~/.kaggle/access_token
chmod 600 ~/.kaggle/access_token
```

### 3. Instalar dependências

```bash
uv sync
```

---

## Como executar

```bash
# 1. Criar as tabelas no PostgreSQL
psql -U seu_usuario -d nome_do_banco -f 0_criar_banco.sql

# 2. Baixar dataset do Kaggle e carregar camada Raw
uv run python 1_extrair.py

# 3. Transformar Raw → Silver
uv run python 2_transformar.py

# 4. Análise Gold (perguntas de negócio + gráficos)
uv run jupyter notebook 3_analise.ipynb
```

---

## Perguntas de negócio respondidas

| # | Pergunta | Onde |
|---|---|---|
| 1 | 5 lojas com maior receita líquida | `gold_sales_monthly_shop` + gráfico |
| 2 | 10 itens com maior quantidade líquida vendida | `silver_sales` JOIN `silver_items` + gráfico |
| 3 | Mês com maior receita líquida | `gold_sales_monthly_shop` + gráfico |
| 4 | 5 categorias com maior receita líquida | `vw_gold_category_performance` + gráfico |
| 5 | Loja com maior diversidade de itens distintos | `gold_sales_monthly_shop` + gráfico |
| 6 | Categorias com maior volume de devoluções | `vw_gold_category_performance` + gráfico |

**Principais insights:**
- As vendas são fortemente sazonais: dezembro concentra a maior receita do ano.
- Poucas lojas respondem por grande parte do faturamento total (concentração).
- Devoluções são relevantes em categorias de alto volume e precisam ser monitoradas pelo percentual, não só pelo absoluto.

---

## Limitações e melhorias futuras

- O escopo cobre apenas 2013. Expandir para todos os 34 meses permitiria análises de tendência interanual.
- A constraint `UNIQUE(data_venda, shop_id, item_id)` descarta múltiplas transações do mesmo item na mesma loja no mesmo dia — um comportamento real possível. Uma modelagem mais fiel usaria `item_cnt_day` acumulado por dia antes da carga Silver.
- A camada Gold está implementada como tabela materializada e VIEW. Em produção, valeria usar ferramentas de orquestração (Airflow, dbt) para atualização incremental.
