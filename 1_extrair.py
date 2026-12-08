import kagglehub
import pandas as pd
import os
from banco import conectar_banco, inserir_em_lote, executar_sql
from config import CHUNK_SIZE, DATE_BLOCK_MAX

COMPETITION = "competitive-data-science-predict-future-sales"


def baixar_dataset():
    caminho = kagglehub.competition_download(
        COMPETITION,
        output_dir="data/raw"
    )
    return caminho


def limpar_tabelas_raw(conn):
    for tabela in ["raw_sales", "raw_items", "raw_categories", "raw_shops"]:
        executar_sql(conn, f"TRUNCATE TABLE {tabela}")


def carregar_dimensao(conn, caminho_arquivo, tabela, colunas):
    df = pd.read_csv(caminho_arquivo)
    df = df[colunas]
    dados = list(df.itertuples(index=False, name=None))
    inserir_em_lote(conn, tabela, colunas, dados)


def carregar_sales(conn, caminho_arquivo):
    colunas = ["date", "date_block_num", "shop_id", "item_id", "item_price", "item_cnt_day"]
    total = 0

    for chunk in pd.read_csv(caminho_arquivo, chunksize=CHUNK_SIZE):
        chunk = chunk[colunas]
        chunk = chunk[chunk["date_block_num"] <= DATE_BLOCK_MAX]

        if chunk.empty:
            continue

        dados = list(chunk.itertuples(index=False, name=None))
        inserir_em_lote(conn, "raw_sales", colunas, dados)
        total += len(dados)


def main():
    caminho_base = baixar_dataset()
    conn = conectar_banco()

    try:
        limpar_tabelas_raw(conn)

        carregar_dimensao(
            conn,
            os.path.join(caminho_base, "shops.csv"),
            "raw_shops",
            ["shop_name", "shop_id"]
        )
        carregar_dimensao(
            conn,
            os.path.join(caminho_base, "item_categories.csv"),
            "raw_categories",
            ["item_category_name", "item_category_id"]
        )
        carregar_dimensao(
            conn,
            os.path.join(caminho_base, "items.csv"),
            "raw_items",
            ["item_name", "item_id", "item_category_id"]
        )

        carregar_sales(conn, os.path.join(caminho_base, "sales_train.csv"))

    finally:
        conn.close()


if __name__ == "__main__":
    main()
