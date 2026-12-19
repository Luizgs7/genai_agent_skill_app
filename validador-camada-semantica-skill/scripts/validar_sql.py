"""Valida uma query SQL contra o banco olist.duckdb e as regras da ontologia.

Uso:
    python scripts/validar_sql.py query.sql [--executar] [--db olist.duckdb]
    echo "SELECT ..." | python scripts/validar_sql.py -

Etapas:
  1. Parse com json_serialize_sql (só aceita 1 SELECT) -> AST.
  2. EXPLAIN no DuckDB (read-only) -> sintaxe + binding de tabelas/colunas.
  3. Regras estruturais da ontologia sobre a AST (IDs = references/*.md).
Saída: lista de achados [ERRO|AVISO] + veredito. Exit code 1 se houver ERRO.
"""
import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
TABELAS_N = {"order_items", "order_payments", "order_reviews"}  # lado N de orders
COLS_MONETARIAS = {"price", "freight_value", "payment_value"}
AGREGADORES = {"sum", "avg", "mean", "count", "count_star", "min", "max", "median",
               "any_value", "first", "list", "array_agg", "string_agg", "bool_or", "bool_and"}
REF = {
    "FANOUT": "references/regras-anti-fanout.md",
    "CONTAGEM": "references/regras-anti-fanout.md",
    "CLIENTE": "references/ontologia-clientes.md",
    "TICKET": "references/ontologia-vendas.md",
    "STATUS": "references/ontologia-vendas.md",
    "PAGTO": "references/ontologia-financeiro.md",
    "TEMPO": "references/ontologia-logistica.md",
}


@dataclass
class Achado:
    severidade: str  # ERRO | AVISO
    regra: str
    msg: str

    def __str__(self) -> str:
        ref = REF.get(self.regra.split("-")[0], "")
        return f"[{self.severidade}] {self.regra}: {self.msg}" + (f"  (ver {ref})" if ref else "")


# ---------------------------------------------------------------- AST helpers
def filhos(obj, parar_em_subquery=True):
    """Itera nós de expressão sem descer em subqueries (cada SELECT é avaliado à parte)."""
    if isinstance(obj, dict):
        yield obj
        for k, v in obj.items():
            if parar_em_subquery and k in ("subquery", "query_node", "cte_map", "from_table"):
                continue
            yield from filhos(v, parar_em_subquery)
    elif isinstance(obj, list):
        for x in obj:
            yield from filhos(x, parar_em_subquery)


def todos(obj):
    yield from filhos(obj, parar_em_subquery=False)


def colunas(expr):
    return [n["column_names"] for n in filhos(expr) if n.get("class") == "COLUMN_REF"]


def eh_agregado(node) -> bool:
    if node.get("type") == "SET_OPERATION_NODE":
        return False
    if node.get("group_expressions") or any(m.get("type") == "DISTINCT_MODIFIER" for m in node.get("modifiers", [])):
        return True
    return any(f.get("class") == "FUNCTION" and f.get("function_name") in AGREGADORES
               for f in filhos(node.get("select_list", [])))


class Analisador:
    def __init__(self, ast, schema):
        self.schema = schema  # tabela -> set(colunas)
        self.ctes = {}
        for n in todos(ast):
            if isinstance(n, dict) and "cte_map" in n:
                for item in n["cte_map"]["map"]:
                    self.ctes[item["key"]] = item["value"]["query_node"]

    def itens_from(self, ft):
        """Folhas do FROM: (alias, tabela_real | None, tabelas_N_efetivas)."""
        if not ft or ft.get("type") == "EMPTY_FROM":
            return []
        if ft["type"] == "JOIN":
            return self.itens_from(ft["left"]) + self.itens_from(ft["right"])
        if ft["type"] == "BASE_TABLE":
            nome = ft["table_name"]
            if nome in self.ctes:
                return [(ft["alias"] or nome, None, self.n_efetivas(self.ctes[nome]))]
            return [(ft["alias"] or nome, nome, {nome} & (TABELAS_N | {"orders"}))]
        if ft["type"] == "SUBQUERY":
            return [(ft.get("alias", ""), None, self.n_efetivas(ft["subquery"]["node"]))]
        return []

    def n_efetivas(self, node):
        """Tabelas N 'cruas' que um nó repassa adiante (vazio se ele agrega/reduz o grão)."""
        if node.get("type") == "SET_OPERATION_NODE":
            return self.n_efetivas(node["left"]) | self.n_efetivas(node["right"])
        if eh_agregado(node):
            return set()
        out = set()
        for _, _, ns in self.itens_from(node.get("from_table")):
            out |= ns
        return out

    def dono(self, col, itens):
        if len(col) >= 2:
            for alias, real, _ in itens:
                if alias == col[-2]:
                    return real
            return None
        cand = [real for _, real, _ in itens if real and col[0] in self.schema.get(real, ())]
        return cand[0] if len(cand) == 1 else None

    def analisar(self, ast):
        achados = []
        nodes = [n for n in todos(ast) if isinstance(n, dict) and n.get("type") == "SELECT_NODE"]
        for node in nodes:
            itens = self.itens_from(node.get("from_table"))
            n_no_from = set()
            for _, _, ns in itens:
                n_no_from |= ns & TABELAS_N
            tem_orders = any("orders" in ns for _, _, ns in itens)
            exprs = [node.get(k) for k in ("select_list", "where_clause", "having", "qualify", "group_expressions")]
            funcs = [f for f in filhos(exprs) if f.get("class") == "FUNCTION"]

            if any(n.get("class") == "STAR" for n in filhos(node.get("select_list", []))):
                achados.append(Achado("ERRO", "ESTILO-01", "SELECT * proibido: liste as colunas explicitamente."))

            if len(n_no_from) >= 2:
                achados.append(Achado("ERRO", "FANOUT-01",
                    f"Chasm trap: {sorted(n_no_from)} no mesmo FROM sem pré-agregação. "
                    "Agregue cada tabela 1:N em CTE no grão order_id antes do JOIN."))

            for f in funcs:
                nome, cols = f["function_name"], colunas(f.get("arguments", []))
                nomes_cols = {c[-1] for c in cols}
                if n_no_from and tem_orders and nome in ("sum", "avg", "mean", "median"):
                    if any(self.dono(c, itens) == "orders" for c in cols):
                        achados.append(Achado("ERRO", "FANOUT-02",
                            f"{nome.upper()} sobre coluna de orders após JOIN com {sorted(n_no_from)}: "
                            "o pedido é repetido por linha do lado N."))
                if n_no_from and (nome == "count_star" or (nome == "count" and not f.get("distinct"))):
                    achados.append(Achado("AVISO", "CONTAGEM-01",
                        f"COUNT sem DISTINCT com {sorted(n_no_from)} no FROM conta linhas do lado N, não pedidos. "
                        "Use COUNT(DISTINCT order_id) se a intenção for pedidos."))
                if nome == "count" and "customer_id" in nomes_cols:
                    achados.append(Achado("ERRO", "CLIENTE-01",
                        "Contagem de customer_id: é 1 por pedido. Cliente real = COUNT(DISTINCT customer_unique_id)."))
                if nome in ("avg", "mean") and nomes_cols & COLS_MONETARIAS:
                    achados.append(Achado("AVISO", "TICKET-01",
                        f"AVG sobre {sorted(nomes_cols & COLS_MONETARIAS)} é média por linha (item/pagamento). "
                        "Ticket médio = SUM(price+freight_value)/COUNT(DISTINCT order_id)."))
                if f.get("is_operator") and nome == "*" and {"payment_value", "payment_installments"} <= nomes_cols:
                    achados.append(Achado("ERRO", "PAGTO-01",
                        "payment_value já é o total do meio de pagamento; não multiplique por payment_installments."))
                if nome in ("current_date", "now", "today", "get_current_timestamp", "current_timestamp"):
                    achados.append(Achado("AVISO", "TEMPO-02",
                        "Data relativa a hoje: o dataset termina em 2018-10. Use datas absolutas."))

            for n in filhos(exprs):
                if n.get("class") == "COMPARISON":
                    lados = [n.get("left", {}), n.get("right", {})]
                    nomes = [l.get("column_names", [""])[-1] for l in lados if l.get("class") == "COLUMN_REF"]
                    if "order_delivered_customer_date" in nomes and any(
                        "order_estimated_delivery_date" in {c[-1] for c in colunas(l)} for l in lados):
                        achados.append(Achado("AVISO", "TEMPO-01",
                            "Atraso comparado em timestamp: o prazo é sempre 00:00, então entregas no próprio dia "
                            "viram 'atraso'. Use CAST(... AS DATE) nos dois lados."))

        # Regras globais
        todas_cols = {n["column_names"][-1] for n in todos(ast)
                      if isinstance(n, dict) and n.get("class") == "COLUMN_REF"}
        soma_monetaria = any(f.get("function_name") == "sum" and {c[-1] for c in colunas(f.get("arguments", []))} & COLS_MONETARIAS
                             for f in todos(ast) if isinstance(f, dict) and f.get("class") in ("FUNCTION", "WINDOW"))
        if soma_monetaria and "order_status" not in todas_cols:
            achados.append(Achado("ERRO", "STATUS-01",
                "Métrica monetária sem filtro de order_status. GMV: NOT IN ('canceled','unavailable'); "
                "Receita: = 'delivered'; Valor Pago: NOT IN (...) AND order_approved_at IS NOT NULL."))

        # dedup preservando ordem
        vistos, unicos = set(), []
        for a in achados:
            if (a.regra, a.msg) not in vistos:
                vistos.add((a.regra, a.msg))
                unicos.append(a)
        return unicos


# ---------------------------------------------------------------- pipeline
def validar(sql: str, con) -> list[Achado]:
    sql = sql.strip().rstrip(";").strip()
    sem_coment = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.S).split()
    primeira = sem_coment[0].upper() if sem_coment else ""
    if primeira not in ("SELECT", "WITH", "FROM"):
        return [Achado("ERRO", "SEGURANCA-01", f"Apenas SELECT/WITH são permitidos (recebido: {primeira or 'vazio'}).")]
    ast = json.loads(con.execute("SELECT json_serialize_sql(?)", [sql]).fetchone()[0])
    if ast.get("error"):
        return [Achado("ERRO", "SINTAXE-01", ast.get("error_message", "erro de parse"))]
    if len(ast["statements"]) != 1:
        return [Achado("ERRO", "SEGURANCA-01", "Envie exatamente uma instrução SELECT.")]
    try:
        con.execute("EXPLAIN " + sql).fetchall()
    except duckdb.Error as e:
        return [Achado("ERRO", "BINDING-01", str(e).splitlines()[0])]
    schema = {}
    for t, c in con.execute("SELECT table_name, column_name FROM information_schema.columns").fetchall():
        schema.setdefault(t, set()).add(c)
    return Analisador(ast, schema).analisar(ast)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("arquivo", help="arquivo .sql ou '-' para stdin")
    p.add_argument("--db", default=ROOT / "olist.duckdb", type=Path)
    p.add_argument("--executar", action="store_true", help="executa a query se não houver ERRO (até 20 linhas)")
    a = p.parse_args()

    sql = sys.stdin.read() if a.arquivo == "-" else Path(a.arquivo).read_text(encoding="utf-8")
    if not a.db.exists():
        sys.exit(f"Banco não encontrado em {a.db}. Rode: python scripts/setup_db.py")
    con = duckdb.connect(str(a.db), read_only=True)
    achados = validar(sql, con)

    print("## Resultado do validador")
    for x in achados:
        print(f"- {x}")
    erros = [x for x in achados if x.severidade == "ERRO"]
    veredito = "REPROVADO" if erros else ("APROVADO COM AVISOS" if achados else "APROVADO")
    if not achados:
        print("- Nenhuma violação estrutural encontrada.")
    print(f"\nVEREDITO: {veredito}")

    if a.executar and not erros:
        cur = con.execute(sql.strip().rstrip(";"))
        cols = [d[0] for d in cur.description]
        linhas = cur.fetchmany(20)
        print("\n## Amostra do resultado (até 20 linhas)")
        print("| " + " | ".join(cols) + " |\n|" + "---|" * len(cols))
        for r in linhas:
            print("| " + " | ".join(f"{v:,.2f}" if isinstance(v, float) else str(v) for v in r) + " |")
    sys.exit(1 if erros else 0)


if __name__ == "__main__":
    main()
