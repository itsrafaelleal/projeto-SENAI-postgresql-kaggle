import pandas as pd
from banco import conectar_banco, inserir_em_lote, executar_sql
from config import CHUNK_SIZE, DATE_BLOCK_MAX


def limpar_tabelas_silver(conn):
    for tabela in ["silver_sales", "silver_items", "silver_shops", "silver_categories"]:
        executar_sql(conn, f"TRUNCATE TABLE {tabela} RESTART IDENTITY CASCADE")


def converter_data(serie):
    return pd.to_datetime(serie, format="%d.%m.%Y", errors="coerce")


def remover_espacos(serie):
    return serie.str.strip()


def transformar_categories(conn):
    df = pd.read_sql("SELECT item_category_id, item_category_name FROM raw_categories", conn)

    df["item_category_id"] = pd.to_numeric(df["item_category_id"], errors="coerce")
    df = df.dropna(subset=["item_category_id"])
    df["item_category_id"] = df["item_category_id"].astype(int)
    df["item_category_name"] = remover_espacos(df["item_category_name"])

    # Regra de deduplicacao: mantém o primeiro registro de cada item_category_id
    # (PRIMARY KEY nao aceita duplicidade; a ordem original do CSV é preservada)
    df = df.drop_duplicates(subset=["item_category_id"], keep="first")

    dados = list(df[["item_category_id", "item_category_name"]].itertuples(index=False, name=None))
    inserir_em_lote(conn, "silver_categories", ["item_category_id", "item_category_name"], dados)


def transformar_shops(conn):
    df = pd.read_sql("SELECT shop_id, shop_name FROM raw_shops", conn)

    df["shop_id"] = pd.to_numeric(df["shop_id"], errors="coerce")
    df = df.dropna(subset=["shop_id"])
    df["shop_id"] = df["shop_id"].astype(int)
    df["shop_name"] = remover_espacos(df["shop_name"])

    # Regra de deduplicacao: mantém o primeiro registro de cada shop_id
    df = df.drop_duplicates(subset=["shop_id"], keep="first")

    dados = list(df[["shop_id", "shop_name"]].itertuples(index=False, name=None))
    inserir_em_lote(conn, "silver_shops", ["shop_id", "shop_name"], dados)


def transformar_items(conn):
    df = pd.read_sql("SELECT item_id, item_name, item_category_id FROM raw_items", conn)

    df["item_id"] = pd.to_numeric(df["item_id"], errors="coerce")
    df["item_category_id"] = pd.to_numeric(df["item_category_id"], errors="coerce")
    df = df.dropna(subset=["item_id", "item_category_id"])
    df["item_id"] = df["item_id"].astype(int)
    df["item_category_id"] = df["item_category_id"].astype(int)
    df["item_name"] = remover_espacos(df["item_name"])

    # Remove itens com nome vazio apos strip (violaria o CHECK da tabela)
    df = df[df["item_name"].str.len() > 0]

    # Regra de deduplicacao: mantém o primeiro registro de cada item_id
    df = df.drop_duplicates(subset=["item_id"], keep="first")

    # Garante integridade referencial: descarta itens com categoria inexistente em silver_categories
    ids_categorias = pd.read_sql("SELECT item_category_id FROM silver_categories", conn)["item_category_id"].tolist()
    df = df[df["item_category_id"].isin(ids_categorias)]

    dados = list(df[["item_id", "item_name", "item_category_id"]].itertuples(index=False, name=None))
    inserir_em_lote(conn, "silver_items", ["item_id", "item_name", "item_category_id"], dados)


def transformar_sales(conn):
    ids_shops = pd.read_sql("SELECT shop_id FROM silver_shops", conn)["shop_id"].tolist()
    ids_items = pd.read_sql("SELECT item_id FROM silver_items", conn)["item_id"].tolist()

    colunas_silver = [
        "data_venda", "date_block_num", "shop_id",
        "item_id", "item_price", "item_cnt_day", "receita_linha"
    ]
    offset = 0

    while True:
        df = pd.read_sql(
            f"SELECT date, date_block_num, shop_id, item_id, item_price, item_cnt_day "
            f"FROM raw_sales LIMIT {CHUNK_SIZE} OFFSET {offset}",
            conn
        )

        if df.empty:
            break

        df["date_block_num"] = pd.to_numeric(df["date_block_num"], errors="coerce")
        df["shop_id"]        = pd.to_numeric(df["shop_id"],        errors="coerce")
        df["item_id"]        = pd.to_numeric(df["item_id"],        errors="coerce")
        df["item_price"]     = pd.to_numeric(df["item_price"],     errors="coerce")
        df["item_cnt_day"]   = pd.to_numeric(df["item_cnt_day"],   errors="coerce")

        df = df.dropna()

        df["data_venda"]     = converter_data(df["date"])
        df["date_block_num"] = df["date_block_num"].astype(int)
        df["shop_id"]        = df["shop_id"].astype(int)
        df["item_id"]        = df["item_id"].astype(int)

        df = df.dropna(subset=["data_venda"])

        # Filtro de escopo (ja foi feito na extracao, mas garantimos aqui)
        df = df[df["date_block_num"] <= DATE_BLOCK_MAX]

        # item_price deve ser >= 0 (CHECK da tabela); item_cnt_day negativo e valido (devolucao)
        df = df[df["item_price"] >= 0]

        df = df[df["shop_id"].isin(ids_shops)]
        df = df[df["item_id"].isin(ids_items)]

        # Calcula receita_linha: price * cnt (negativo para devolucao, zero se price=0)
        df["receita_linha"] = (df["item_price"] * df["item_cnt_day"]).round(2)

        # Regra de deduplicacao: a constraint UNIQUE(data_venda, shop_id, item_id) nao permite
        # duas vendas do mesmo item na mesma loja no mesmo dia.
        # Mantemos o primeiro registro de cada combinacao (ordem do CSV original).
        df = df.drop_duplicates(subset=["data_venda", "shop_id", "item_id"], keep="first")

        if not df.empty:
            dados = list(df[colunas_silver].itertuples(index=False, name=None))
            inserir_em_lote(conn, "silver_sales", colunas_silver, dados)

        offset += CHUNK_SIZE


def main():
    conn = conectar_banco()

    try:
        limpar_tabelas_silver(conn)

        # Ordem obrigatoria por integridade referencial
        transformar_categories(conn)
        transformar_shops(conn)
        transformar_items(conn)
        transformar_sales(conn)

    finally:
        conn.close()


if __name__ == "__main__":
    main()
