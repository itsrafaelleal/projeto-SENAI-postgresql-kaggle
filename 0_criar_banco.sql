-- Arquitetura Medallion: Raw (dados brutos) + Silver (dados limpos e tipados)
-- Executar uma vez antes de rodar 1_extrair.py

-- ============================================================
-- CAMADA RAW
-- Colunas em TEXT/VARCHAR, sem constraints.
-- Preserva o dado exatamente como veio do CSV.
-- ============================================================

CREATE TABLE IF NOT EXISTS raw_sales (
    date           VARCHAR,
    date_block_num VARCHAR,
    shop_id        VARCHAR,
    item_id        VARCHAR,
    item_price     VARCHAR,
    item_cnt_day   VARCHAR
);

CREATE TABLE IF NOT EXISTS raw_items (
    item_name        VARCHAR,
    item_id          VARCHAR,
    item_category_id VARCHAR
);

CREATE TABLE IF NOT EXISTS raw_categories (
    item_category_name VARCHAR,
    item_category_id   VARCHAR
);

CREATE TABLE IF NOT EXISTS raw_shops (
    shop_name VARCHAR,
    shop_id   VARCHAR
);

-- ============================================================
-- CAMADA SILVER
-- Tipos corretos, PK, FK, NOT NULL, CHECK e UNIQUE.
-- Ordem de criacao respeita integridade referencial:
--   categories -> shops -> items -> sales
-- ============================================================

CREATE TABLE IF NOT EXISTS silver_categories (
    item_category_id   INTEGER      PRIMARY KEY NOT NULL,
    item_category_name VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS silver_shops (
    shop_id   INTEGER      PRIMARY KEY NOT NULL,
    shop_name VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS silver_items (
    item_id          INTEGER      PRIMARY KEY NOT NULL,
    item_name        VARCHAR(255) NOT NULL,
    item_category_id INTEGER      NOT NULL REFERENCES silver_categories(item_category_id),
    CONSTRAINT chk_item_name_nao_vazio CHECK (char_length(trim(item_name)) > 0)
);

CREATE TABLE IF NOT EXISTS silver_sales (
    id_venda       BIGSERIAL    PRIMARY KEY,
    data_venda     DATE         NOT NULL,
    date_block_num INTEGER      NOT NULL,
    shop_id        INTEGER      NOT NULL REFERENCES silver_shops(shop_id),
    item_id        INTEGER      NOT NULL REFERENCES silver_items(item_id),
    item_price     NUMERIC(12,2) NOT NULL,
    item_cnt_day   NUMERIC(10,3) NOT NULL,
    receita_linha  NUMERIC(14,2) NOT NULL,
    CONSTRAINT chk_item_price_positivo CHECK (item_price >= 0),
    CONSTRAINT uq_venda_unica UNIQUE (data_venda, shop_id, item_id)
);
