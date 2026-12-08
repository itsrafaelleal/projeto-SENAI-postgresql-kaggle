import psycopg2
import psycopg2.extras
from config import DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD


def conectar_banco():
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )
    return conn


def executar_sql(conn, sql):
    cursor = conn.cursor()
    try:
        cursor.execute(sql)
        conn.commit()
    except Exception as erro:
        conn.rollback()
        raise erro
    finally:
        cursor.close()


def inserir_em_lote(conn, tabela, colunas, dados):
    nomes_colunas = ", ".join(colunas)
    sql = f"INSERT INTO {tabela} ({nomes_colunas}) VALUES %s"

    cursor = conn.cursor()
    try:
        psycopg2.extras.execute_values(cursor, sql, dados)
        conn.commit()
    except Exception as erro:
        conn.rollback()
        raise erro
    finally:
        cursor.close()
