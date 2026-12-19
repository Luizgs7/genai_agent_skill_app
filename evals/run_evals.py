"""Roda o validador sobre evals/casos/*.sql e compara com a linha '-- esperado: ...'."""
import sys
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "validador-camada-semantica-skill" / "scripts"))
from validar_sql import validar  # noqa: E402

con = duckdb.connect(str(RAIZ / "olist.duckdb"), read_only=True)
falhas = 0
for arq in sorted((RAIZ / "evals" / "casos").glob("*.sql")):
    sql = arq.read_text(encoding="utf-8")
    esperado_txt = sql.splitlines()[0].split("esperado:")[1].strip()
    esperado = set() if esperado_txt == "OK" else {x.strip() for x in esperado_txt.split(",")}
    obtido = {a.regra for a in validar(sql, con)}
    ok = obtido == esperado
    falhas += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {arq.name:<40} esperado={sorted(esperado) or 'OK'} obtido={sorted(obtido) or 'OK'}")
print(f"\n{len(list((RAIZ / 'evals' / 'casos').glob('*.sql'))) - falhas} aprovados, {falhas} falhas")
sys.exit(1 if falhas else 0)
