"""Injeta os resultados dos testes e os metadados das skills em relatorio/index.html."""
import json, re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SKILLS = RAIZ / ".claude/skills"
html = RAIZ / "relatorio/index.html"

dados = json.loads((RAIZ / "evals/acionamento/resultados/resumo.json").read_text())
dados["skills"] = [
    {"nome": d.name, "descricao": re.search(r"^description: (.*)$", (d / "SKILL.md").read_text(), re.M).group(1)}
    for d in sorted(SKILLS.iterdir())]
skill = SKILLS / "validador-camada-semantica-skill"
dados["arquivos"] = {f.name: f.stat().st_size for f in [skill / "SKILL.md", *sorted((skill / "references").glob("*.md")), skill / "assets/template-parecer.md"]}

json_txt = json.dumps(dados, ensure_ascii=False).replace("</", "<\\/")
t = re.sub(r'(<script id="dados" type="application/json">).*?(</script>)', lambda m: m[1] + json_txt + m[2], html.read_text(), flags=re.S)
html.write_text(t)
print("ok:", html)
