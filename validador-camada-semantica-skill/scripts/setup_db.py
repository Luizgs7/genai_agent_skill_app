"""Cria o banco local olist.duckdb a partir dos CSVs da Olist em data/.

Uso:  python validador-camada-semantica-skill/scripts/setup_db.py [--data data] [--db olist.duckdb]
"""
import argparse
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]

# tabela lógica -> arquivo CSV
TABELAS = {
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "products": "olist_products_dataset.csv",
    "customers": "olist_customers_dataset.csv",
}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--data", default=ROOT / "data", type=Path)
    p.add_argument("--db", default=ROOT / "olist.duckdb", type=Path)
    a = p.parse_args()

    con = duckdb.connect(str(a.db))
    for tabela, arquivo in TABELAS.items():
        csv = (a.data / arquivo).as_posix()
        # zip_code como texto para preservar zeros à esquerda
        opts = ", types={'customer_zip_code_prefix': 'VARCHAR'}" if tabela == "customers" else ""
        con.execute(
            f"CREATE OR REPLACE TABLE {tabela} AS "
            f"SELECT * FROM read_csv('{csv}', header=true{opts})"
        )
        n = con.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]
        print(f"{tabela:<15} {n:>8} linhas")
    con.close()
    print(f"OK -> {a.db}")


if __name__ == "__main__":
    main()
