"""Testa se o agente aciona a skill certa para cada prompt (Claude Code em modo headless).

Uso:
  python evals/acionamento/rodar.py --variante v1 --modo acionamento --reps 3
  python evals/acionamento/rodar.py --variante v1 --modo completo           # só prompts da skill
  python evals/acionamento/rodar.py --resumo                                # gera resultados/resumo.json

Variantes da description da validador-camada-semantica-skill:
  v1 = description atual do SKILL.md;  v0 = description mínima (ablação).
Modos: acionamento = até 3 turnos (só a escolha da skill); completo = fluxo inteiro, com validador.
"""
import argparse, json, os, re, shutil, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
AQUI = Path(__file__).parent
SAIDA = AQUI / "resultados"
PROMPTS = json.loads((AQUI / "prompts.json").read_text())
SKILL = "validador-camada-semantica-skill"
V0 = "Valida queries SQL."


def workspace(variante: str) -> Path:
    if variante == "v1":
        return RAIZ
    tmp = Path(tempfile.mkdtemp(prefix=f"skills-{variante}-"))
    shutil.copytree(RAIZ / ".claude/skills", tmp / ".claude/skills", symlinks=False)
    md = tmp / ".claude/skills" / SKILL / "SKILL.md"
    md.write_text(re.sub(r"^description: .*$", f"description: {V0}", md.read_text(), count=1, flags=re.M))
    return tmp


def rodar(p: dict, cwd: Path, modo: str, model: str) -> dict:
    completo = modo == "completo"
    tools = "Skill Read Glob Grep" + (" Bash(python:*) Bash(python3:*)" if completo else "")
    cmd = ["claude", "-p", p["prompt"], "--output-format", "stream-json", "--verbose",
           "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence",
           "--model", model, "--max-turns", "25" if completo else "3", "--allowedTools", tools]
    env = {**os.environ, "PATH": f"{RAIZ / '.venv/bin'}:{os.environ['PATH']}"}
    out = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=900).stdout
    r = {"id": p["id"], "skills": [], "lidos": [], "bash": [], "texto": "", "custo": 0}
    for linha in out.splitlines():
        try:
            e = json.loads(linha)
        except json.JSONDecodeError:
            continue
        if e.get("type") == "assistant":
            for c in e["message"]["content"]:
                if c["type"] == "tool_use":
                    i = c["input"]
                    if c["name"] == "Skill": r["skills"].append(i.get("skill"))
                    elif c["name"] == "Read": r["lidos"].append(Path(i.get("file_path", "")).name)
                    elif c["name"] == "Bash": r["bash"].append(i.get("command", ""))
                elif c["type"] == "text":
                    r["texto"] = c["text"]
        elif e.get("type") == "result":
            r["custo"] = e.get("total_cost_usd", 0)
    return r


def acertou(p: dict, skills: list) -> bool:
    if p["esperada"] is None:
        return not skills
    return p["esperada"] in skills and set(skills) <= {p["esperada"], *p.get("aceitas", [])}


def resumo() -> None:
    por_id = {p["id"]: p for p in PROMPTS}
    res = {"prompts": PROMPTS, "acionamento": {}, "completo": []}
    for arq in sorted(SAIDA.glob("*-acionamento.jsonl")):
        variante = arq.name.split("-")[0]
        linhas = [json.loads(l) for l in arq.read_text().splitlines()]
        res["acionamento"][variante] = [
            {"id": l["id"], "skills": l["skills"], "ok": acertou(por_id[l["id"]], l["skills"])} for l in linhas]
    arq = SAIDA / "v1-completo.jsonl"
    if arq.exists():
        for l in map(json.loads, arq.read_text().splitlines()):
            p = por_id[l["id"]]
            refs = [x for x in dict.fromkeys(l["lidos"]) if x.endswith(".md") and x != "SKILL.md"]
            validou = any("validar_sql.py" in b for b in l["bash"])
            res["completo"].append({
                "id": l["id"], "skills": l["skills"], "refs": refs,
                "refs_ok": set(p["refs"]) <= set(refs), "validou": validou,
                "fim_ok": validou if p["fim"] == "sql" else (not validou and "?" in l["texto"]),
                "bash": [b for b in l["bash"] if "validar_sql" in b][:3], "texto": l["texto"][:1500]})
    (SAIDA / "resumo.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    for v, ls in res["acionamento"].items():
        print(f"{v}: {sum(x['ok'] for x in ls)}/{len(ls)} execuções com acionamento correto")
    c = res["completo"]
    if c:
        print(f"completo: refs {sum(x['refs_ok'] for x in c)}/{len(c)} · desfecho {sum(x['fim_ok'] for x in c)}/{len(c)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variante", default="v1", choices=["v0", "v1"])
    ap.add_argument("--modo", default="acionamento", choices=["acionamento", "completo"])
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--resumo", action="store_true")
    a = ap.parse_args()
    if a.resumo:
        return resumo()
    SAIDA.mkdir(exist_ok=True)
    alvo = [p for p in PROMPTS if a.modo == "acionamento" or p["esperada"] == SKILL] * a.reps
    cwd = workspace(a.variante)
    with ThreadPoolExecutor(4) as ex, open(SAIDA / f"{a.variante}-{a.modo}.jsonl", "a") as f:
        for r in ex.map(lambda p: rodar(p, cwd, a.modo, a.model), alvo):
            f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
            print(r["id"], r["skills"] or "-", f"US$ {r['custo']:.3f}")


if __name__ == "__main__":
    main()
