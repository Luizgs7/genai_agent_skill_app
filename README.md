# Agent Skill: `validador-camada-semantica-skill`

Agent Skill que orienta um agente autônomo a **escrever, auditar e validar SQL analítico** sobre o dataset público *Brazilian E-Commerce by Olist* (DuckDB local), usando uma **ontologia de dados / camada semântica** para evitar erros silenciosos de negócio: fan-out em JOINs, contagem errada de clientes, métricas fora da definição canônica e âncoras temporais erradas.

## Estrutura e carregamento progressivo

```text
validador-camada-semantica-skill/
├── SKILL.md                         # Camada 1 (YAML: name + description) + Camada 2 (fluxo em 6 passos)
├── references/                      # Camada 3: ontologia por domínio (lida sob demanda)
│   ├── glossario-desambiguacao.md   #   termos de negócio → métrica; quando PERGUNTAR
│   ├── ontologia-vendas.md          #   orders, order_items, products · GMV, Receita, Ticket
│   ├── ontologia-financeiro.md      #   order_payments · Valor Pago Realizado
│   ├── ontologia-logistica.md       #   âncoras temporais, nulos, cobertura · Taxa de Atraso
│   ├── ontologia-clientes.md        #   customer_id × customer_unique_id · Recorrência
│   ├── ontologia-avaliacoes.md      #   order_reviews · Nota média
│   └── regras-anti-fanout.md        #   grafo, cardinalidades, fan-out/chasm traps, padrão CTE
├── scripts/
│   ├── setup_db.py                  # CSVs de data/ → olist.duckdb
│   └── validar_sql.py               # EXPLAIN + regras estruturais via AST do DuckDB
└── assets/
    └── template-parecer.md          # formato padronizado de entrega
skills-concorrentes/                 # 3 skills rivais (qualidade, gráficos, schema) para testar a escolha
.claude/skills/                      # links para as 4 skills (onde o Claude Code as descobre)
evals/
├── casos/*.sql                      # 15 queries (11 com erro, 4 canônicas) com veredito esperado
├── run_evals.py                     # testa o validador automaticamente
├── perguntas-teste.md               # 10 perguntas para testar o comportamento do agente
└── acionamento/                     # teste de acionamento: prompts.json, rodar.py, resultados/
relatorio/                           # relatório interativo (index.html) + gerar.py
```

## Validação do acionamento (foco da atividade)

22 prompts rodados no Claude Code em modo headless (Sonnet, `--setting-sources project`), com 4 skills disputando os mesmos pedidos: 8 prompts da skill de ontologia, 10 das concorrentes e 4 que não devem acionar nenhuma skill.

| Teste | Resultado |
|---|---|
| Acionamento com a `description` detalhada (v1) | **22/22** corretos |
| Acionamento com a `description` mínima "Valida queries SQL." (v0, ablação) | 18/22: a skill da ontologia deixou de ser acionada em 4 dos seus 8 prompts |
| Fluxo completo dos 8 prompts da skill: referências certas abertas | **8/8** |
| Fluxo completo: SQL validado pelo script, ou pergunta de esclarecimento nos termos ambíguos | **8/8** |

```bash
python evals/acionamento/rodar.py --variante v1      # e --variante v0, --modo completo
python evals/acionamento/rodar.py --resumo
python relatorio/gerar.py
```

| Camada | O que o agente carrega | Quando |
|---|---|---|
| 1. Metadados | `name` + `description` do YAML | Sempre (decide se aciona a skill) |
| 2. Instrução | Corpo do `SKILL.md` | Quando a skill é acionada |
| 3. Recursos | Só o arquivo de `references/` que a pergunta exige (tabela de roteamento no Passo 3); `validar_sql.py` só depois que o SQL está pronto; template só na entrega | Sob demanda |

Cada arquivo da ontologia segue a mesma estrutura legível por agente: **entidades / grão / chave → colunas semânticas → métricas canônicas** (ID, fórmula, filtro obrigatório, aditividade, âncora, SQL canônico, **valor de referência**) **→ armadilhas com ID**. Os IDs de regra (`FANOUT-01`, `CLIENTE-01`...) são os mesmos que o validador reporta, o que liga cada erro ao trecho da ontologia que o explica.

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python validador-camada-semantica-skill/scripts/setup_db.py        # cria olist.duckdb (CSVs em data/)
python evals/run_evals.py                                           # 15/15 PASS esperado
python validador-camada-semantica-skill/scripts/validar_sql.py evals/casos/12_ok_cte_preagregada.sql --executar
```

Para usar com Claude Code, copie ou crie um link de `validador-camada-semantica-skill/` em `.claude/skills/` e faça perguntas como as de `evals/perguntas-teste.md`.

## Validação das regras propostas contra os dados

Antes de virar ontologia, cada regra foi testada no banco. Resultado:

| Regra proposta | Status | Evidência |
|---|---|---|
| Grão de `orders`, `order_items`, `order_payments` | ✅ Confirmada | PKs `order_id`, (`order_id`,`order_item_id`), (`order_id`,`payment_sequential`) sem duplicatas |
| `customer_id` é transacional; cliente = `customer_unique_id` | ✅ Confirmada | 0 `customer_id` com mais de 1 pedido; 99.441 ids → 96.096 pessoas |
| Fan-out itens × pagamentos | ✅ Confirmada | GMV +4,6%; valor pago +26,9% |
| GMV exclui `canceled`/`unavailable`; Receita só `delivered` | ✅ Confirmada | Pagamentos existem em pedidos cancelados (R$ 269 mil), então o filtro é necessário |
| Ticket médio ≠ `AVG` de itens | ✅ Confirmada | R$ 160,24 (correto) × R$ 120,65 (`AVG(price)`) |
| **`order_reviews` = 1 avaliação por pedido** | ⚠️ **Ajustada** | PK é composta (`review_id`,`order_id`); 547 pedidos têm mais de 1 review e 768 não têm nenhuma. A relação é 1:0..N, e a nota média passa a ser calculada por pedido |
| **Atraso = `delivered_date > estimated_date`** | ⚠️ **Ajustada** | O prazo é sempre `00:00`; comparar timestamp marca como atrasada a entrega feita no dia do prazo. 8,11% → **6,77%** com `CAST AS DATE` |
| **Valor pago com múltiplos meios/vouchers** | ⚠️ **Detalhada** | `payment_value` já é o total do meio (parcelas não geram linhas); juros fazem o pago superar o GMV em 291 pedidos. Criada a variante sem voucher |
| Fan-out itens × reviews | ✅ Confirmada, com nuance | O erro líquido é só −0,4%, porque descartes e duplicações se compensam. É o caso mais perigoso por parecer plausível |
| Âncoras temporais | ✅ + achado | Meses incompletos (2016-09..12, 2018-09..10; 2016-11 vazio). Janela confiável: 2017-01 a 2018-08 |
