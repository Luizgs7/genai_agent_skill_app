# Agent Skill: validador de camada semântica

Uma **Agent Skill** que ensina um agente de IA a responder perguntas de negócio com SQL correto sobre o dataset público de e-commerce da Olist (DuckDB local), e um experimento que mede **se o agente aciona a skill certa para cada prompt**.

**[▶ Abrir o relatório interativo](https://luizgs7.github.io/genai_agent_skill_app/)**

**Resultado:** com a descrição detalhada, o agente escolheu a skill correta nos **22 de 22** prompts testados, entre 4 skills concorrentes. Com uma descrição de uma frase, a skill principal deixou de ser acionada em metade dos seus casos.

## Como a skill funciona

A skill usa carregamento progressivo: o agente lê só o necessário em cada etapa.

```mermaid
flowchart LR
    A["Prompt do usuário"] --> B["1 · Metadados<br/>nome + description<br/>(sempre no contexto)"]
    B -->|skill acionada| C["2 · Instrução<br/>SKILL.md: 6 passos"]
    C --> D["3 · Recursos sob demanda<br/>só a referência do domínio"]
    D --> E["validar_sql.py<br/>EXPLAIN + regras"]
    E --> F["Parecer com SQL validado"]
```

| Camada | Arquivos | Quando entra no contexto |
|---|---|---|
| Metadados | cabeçalho do `SKILL.md` | Sempre: é o que decide o acionamento |
| Instrução | corpo do `SKILL.md` | Quando a skill é acionada |
| Recursos | `references/` (ontologia por domínio), `scripts/validar_sql.py`, `assets/template-parecer.md` | Só o que a pergunta exige |

## Experimento de acionamento

22 prompts rodados no Claude Code em modo não interativo (Sonnet), com 4 skills disputando os mesmos pedidos: a skill principal (ontologia), 3 skills concorrentes (qualidade de dados, gráficos, documentação de schema) e 4 prompts que não devem acionar nenhuma skill.

| Teste | Resultado |
|---|---|
| Acionamento com a descrição detalhada (v1) | **22/22** corretos |
| Acionamento com a descrição mínima (v0) | 18/22 |
| Execução completa: abriu as referências certas | **8/8** |
| Execução completa: validou o SQL, ou perguntou antes nos termos ambíguos | **8/8** |

### A descrição decide o acionamento

v0 e v1 são a mesma skill. Só muda a linha `description` do cabeçalho:

- **v0:** `Valida queries SQL.`
- **v1:** diz quais perguntas a skill cobre (GMV, receita, clientes, atraso...), quais tabelas, quais erros ela evita e quando **não** usá-la.

| Prompt | v0 | v1 |
|---|---|---|
| Qual foi o GMV de novembro de 2017? | ✓ | ✓ |
| Quantos clientes compraram mais de uma vez? | ✓ | ✓ |
| Qual o ticket médio por estado do cliente? | ✓ | ✓ |
| Esse SQL está certo para o valor pago total? | ✓ | ✓ |
| Qual a taxa de atraso das entregas por mês em 2018? | ✗ | ✓ |
| Qual foi o faturamento de 2017? | ✗ | ✓ |
| Me dá a nota média das avaliações por categoria de produto | ✗ | ✓ |
| Quantos cancelamentos tivemos? | ✗ | ✓ |

Sem a skill, o agente responde por conta própria: sem ontologia, sem validador e sem pedir esclarecimento.

## Caso de uso: erros que a skill impede

A ontologia em `references/` define o que cada linha significa, por onde é seguro fazer JOIN e a fórmula oficial de cada métrica. Ela existe para barrar erros que **não geram mensagem de erro**. Medidos na base:

| Armadilha | Query ingênua → correto | Erro |
|---|---|---|
| Valor pago com JOIN de itens (fan-out) | R$ 20,31 mi → R$ 16,01 mi | +26,9% |
| Ticket médio com `AVG` sobre itens | R$ 120,65 → R$ 160,24 | −24,7% |
| Taxa de atraso comparando hora em vez de data | 8,11% → 6,77% | +19,8% |
| GMV com JOIN de pagamentos | R$ 16,57 mi → R$ 15,84 mi | +4,6% |
| Clientes contados por `customer_id` | 98.207 → 94.990 | +3,4% |

O validador (`validar_sql.py`) lê a árvore sintática do DuckDB e reprova esses padrões. Em 15 queries de teste, ele acertou o veredito de todas.

Veja tudo isso de forma interativa no **[relatório](https://luizgs7.github.io/genai_agent_skill_app/)**.

## Estrutura

```text
validador-camada-semantica-skill/   skill principal
├── SKILL.md                        metadados + fluxo em 6 passos
├── references/                     ontologia por domínio (vendas, financeiro, logística, clientes, avaliações, anti-fan-out, glossário)
├── scripts/                        setup_db.py · validar_sql.py
└── assets/                         template-parecer.md
skills-concorrentes/                3 skills rivais para testar a escolha
.claude/skills/                     links para as 4 skills
evals/                              15 queries do validador + experimento de acionamento
docs/                               relatório interativo (GitHub Pages) + gerar.py
```

## Como rodar

Requer Python 3 e os 6 CSVs da [Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) em `data/`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python validador-camada-semantica-skill/scripts/setup_db.py   # cria olist.duckdb
python evals/run_evals.py                                      # testa o validador

# experimento de acionamento (usa o Claude Code da sua conta)
python evals/acionamento/rodar.py --variante v1
python evals/acionamento/rodar.py --variante v0
python evals/acionamento/rodar.py --modo completo
python evals/acionamento/rodar.py --resumo
python docs/gerar.py
```

Dados: Brazilian E-Commerce Public Dataset by Olist (CC BY-NC-SA 4.0).
