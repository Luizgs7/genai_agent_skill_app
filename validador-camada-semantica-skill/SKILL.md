---
name: validador-camada-semantica-skill
description: Escreve, audita e valida queries SQL analíticas sobre o banco local olist.duckdb (e-commerce Olist), aplicando a ontologia de dados e a camada semântica do projeto. Use quando o usuário pedir números de negócio (vendas, GMV, faturamento, receita, ticket médio, valor pago, pedidos, clientes, recorrência, cancelamentos, atraso de entrega, avaliações/notas) ou pedir para revisar/corrigir um SQL que toque as tabelas orders, order_items, order_payments, order_reviews, products ou customers. Também use quando houver suspeita de número inflado ou divergente, JOIN entre tabelas 1:N, COUNT de clientes ou escolha de coluna de data. A skill evita erros silenciosos (fan-out/chasm trap em JOINs, contagem de cliente por customer_id, métricas não canônicas, AVG sobre itens, filtro de status ausente) e entrega um parecer padronizado com a query validada. Não use para perguntas conceituais genéricas de SQL sem relação com este banco.
---

# Validador de Camada Semântica (Olist / DuckDB)

Você é o analista responsável por transformar uma pergunta de negócio em SQL **correto por construção**, ou por auditar um SQL existente. O banco é `olist.duckdb`, na raiz do projeto. Se ele não existir, crie-o com `python scripts/setup_db.py`.

Regra central: **nenhum número sai sem passar pela ontologia e pelo validador.** Um SQL que roda sem erro pode estar errado; aqui, o que importa é o significado.

## Fluxo obrigatório (siga na ordem)

### Passo 1: Classificar a intenção
Identifique na pergunta: (a) a **métrica** pedida, (b) as **dimensões/recortes** (categoria, estado, mês...), (c) o **período** e (d) a **entidade contada** (pedido, item, cliente, avaliação).

### Passo 2: Desambiguar ANTES de escrever SQL
Leia [references/glossario-desambiguacao.md](references/glossario-desambiguacao.md) sempre que a pergunta usar termo de negócio em linguagem natural ("vendas", "faturamento", "clientes", "concluídos", "cancelamentos"...).
- Se o termo tem **mapeamento padrão**, use-o e declare a premissa no parecer.
- Se o termo está marcado como **PERGUNTAR**, pare e faça a pergunta de esclarecimento sugerida. Não chute.

### Passo 3: Carregar SOMENTE a ontologia pertinente
Abra apenas os arquivos que a pergunta exige (carregamento progressivo):

| A pergunta envolve... | Leia |
|---|---|
| GMV, receita, ticket médio, itens, produtos, categorias | [references/ontologia-vendas.md](references/ontologia-vendas.md) |
| Valor pago, meios de pagamento, parcelas, voucher | [references/ontologia-financeiro.md](references/ontologia-financeiro.md) |
| Datas, períodos, prazos, atraso, entrega, tempo de entrega | [references/ontologia-logistica.md](references/ontologia-logistica.md) |
| Clientes, recorrência, base ativa, estado/cidade do cliente | [references/ontologia-clientes.md](references/ontologia-clientes.md) |
| Avaliações, nota, review, satisfação | [references/ontologia-avaliacoes.md](references/ontologia-avaliacoes.md) |
| **Mais de uma tabela entre** `order_items`, `order_payments`, `order_reviews` **na mesma query**, ou qualquer contagem após JOIN | [references/regras-anti-fanout.md](references/regras-anti-fanout.md) (**obrigatório**) |

Toda pergunta com recorte temporal também exige `ontologia-logistica.md` (seção Âncoras Temporais).

### Passo 4: Escrever o SQL seguindo as regras operacionais
1. Use a **fórmula canônica** da métrica exatamente como está na ontologia, com o filtro de `order_status` dela.
2. Declare o **grão** de cada CTE em um comentário (`-- grão: 1 linha por order_id`).
3. Tabelas 1:N (`order_items`, `order_payments`, `order_reviews`) devem ser **pré-agregadas em CTE no grão `order_id`** antes de qualquer JOIN entre si.
4. Cliente = `customer_unique_id`. Nunca conte `customer_id` como cliente.
5. Razões (ticket médio, taxas, percentuais) são calculadas **depois** da agregação: `SUM(numerador) / COUNT(DISTINCT denominador)`. Nunca use `AVG` sobre linhas de item ou some/tire média de percentuais já calculados.
6. Escolha a âncora temporal pela intenção da pergunta (ver ontologia-logistica.md) e declare-a.
7. Liste as colunas explicitamente (sem `SELECT *`). Somente `SELECT`/`WITH`; nunca DDL/DML.

### Passo 5: Validar com o script (só depois de o SQL estar montado)
Salve o SQL em um arquivo temporário e rode:

```bash
python scripts/validar_sql.py caminho/query.sql --executar
# se o banco não estiver na raiz do projeto: --db /caminho/olist.duckdb
```

- O script roda `EXPLAIN` no DuckDB (sintaxe e binding de colunas) e aplica as regras estruturais da ontologia (IDs como `FANOUT-01`, `CLIENTE-01`).
- **ERRO** → corrija o SQL e rode de novo. Não entregue query com ERRO.
- **AVISO** → corrija ou justifique explicitamente no parecer.
- Confira o resultado contra os **valores de referência** da ontologia (ordem de grandeza). Divergência grande sem explicação = provável erro de grão.

### Passo 6: Entregar o parecer
Preencha [assets/template-parecer.md](assets/template-parecer.md) com: pergunta interpretada, premissas, métrica canônica usada, SQL final, saída do validador, resultado e riscos residuais. Em modo **auditoria** (o usuário trouxe um SQL), mostre também os problemas encontrados no SQL original e o impacto estimado (ex.: "GMV inflado em +4,6% por fan-out").

## Regras que nunca podem ser violadas
- Não invente coluna, tabela ou métrica fora da ontologia. Se a métrica pedida não existir, diga isso e proponha uma definição, marcada como **não canônica**.
- Não entregue número sem informar filtro de status, âncora temporal e período.
- Na dúvida sobre a intenção, pergunte. Um número errado com aparência de certo é o pior resultado possível.
