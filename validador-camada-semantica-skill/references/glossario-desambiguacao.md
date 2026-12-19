# Glossário de Negócio e Desambiguação Semântica

> Leia **antes** de escrever SQL sempre que a pergunta vier em linguagem de negócio.
> Coluna **Ação**: `PADRÃO` = use o mapeamento e declare a premissa no parecer; `PERGUNTAR` = pare e faça a pergunta sugerida antes de gerar SQL.

## 1. Termos → regra da ontologia

| Termo do usuário | Interpretação canônica | Métrica / regra | Ação |
|---|---|---|---|
| "vendas", "quanto vendemos", "volume de vendas" | Valor bruto transacionado | M-GMV (vendas) | PADRÃO (se não houver pista de "quantidade") |
| "quantas vendas", "número de vendas" | Quantidade de pedidos | M-PEDIDOS com filtro do GMV | PADRÃO |
| "faturamento" | Ambíguo: GMV (bruto com frete), Receita (só produto entregue) ou Valor Pago (com juros) | M-GMV / M-RECEITA / M-PAGO | **PERGUNTAR** |
| "receita", "receita líquida" | Produto sem frete, pedidos entregues | M-RECEITA (vendas) | PADRÃO |
| "receita reconhecida", "receita do mês" com foco contábil | M-RECEITA ancorada em `order_delivered_customer_date` | M-RECEITA + logística | PADRÃO, declarando a âncora |
| "valor pago", "recebido", "entrada" | Soma dos pagamentos aprovados | M-PAGO (financeiro) | PADRÃO; se citar "caixa", use M-PAGO-MONETARIO |
| "ticket médio", "valor médio do pedido" | GMV / pedidos | M-TICKET | PADRÃO |
| "preço médio", "valor médio do produto" | `AVG(price)` no grão item, que é diferente de ticket | V-03 | PADRÃO, deixando explícito que não é ticket |
| "clientes", "compradores", "base de clientes" | Pessoas distintas | M-CLIENTES (`customer_unique_id`) | PADRÃO |
| "clientes recorrentes", "fiéis" | ≥ 2 pedidos válidos **na janela** | M-RECORRENTES | PADRÃO se a janela for a base inteira; **PERGUNTAR** se a pergunta for "recompra em um período" (comprou antes e voltou no período?) |
| "clientes novos" | Primeira compra da pessoa na janela | `MIN(order_purchase_timestamp)` por `customer_unique_id` | PADRÃO |
| "pedidos" | Pedidos válidos | M-PEDIDOS, `NOT IN ('canceled','unavailable')` | PADRÃO |
| "pedidos concluídos", "finalizados", "entregues" | Só entregues | `order_status = 'delivered'` | PADRÃO |
| "pedidos em aberto", "em andamento" | Não concluídos e não cancelados | `order_status IN ('created','approved','processing','invoiced','shipped')` | PADRÃO |
| "cancelamentos", "pedidos cancelados" | Só `canceled`, ou `canceled` + `unavailable` (não atendidos) | `order_status` | **PERGUNTAR** (625 vs 1.234 pedidos) |
| "taxa de cancelamento" | Cancelados / **todos** os pedidos | Razão; denominador sem filtro de status | PADRÃO após resolver "cancelamentos" |
| "atraso", "entregas atrasadas", "SLA" | Entregue depois do prazo, em grão de data | M-ATRASO (logística) | PADRÃO |
| "tempo de entrega", "prazo médio" | Dias entre compra e entrega | M-LEADTIME | PADRÃO |
| "nota", "satisfação", "avaliação média" | Média por pedido | M-NOTA (avaliações) | PADRÃO |
| "produtos mais vendidos" | Ranking por unidades **ou** por GMV | V-03 | **PERGUNTAR** se não houver pista ("mais vendidos em quantidade ou em valor?") |
| "categoria" | `products.product_category_name` (nomes em PT; não há tabela de tradução no banco) | - | PADRÃO |
| "região", "estado" | Do **cliente** (`customer_state`) ou do vendedor (tabela não carregada) | Clientes | PADRÃO = cliente; avise que a tabela de vendedores não está no banco |
| "no mês", "em 2018", "último trimestre" | Âncora temporal pela intenção | Logística §2 | PADRÃO; "último" = relativo ao fim do dataset (2018-08), **nunca** a `CURRENT_DATE` |
| "lucro", "margem", "comissão", "devolução", "estorno" | **Não existe no dataset** | - | Responder que não é possível; não aproxime |

## 2. Quando PERGUNTAR (gatilhos obrigatórios)
Pare e pergunte antes de gerar SQL quando:
1. O termo estiver marcado como **PERGUNTAR** na tabela acima.
2. A pergunta misturar métricas de grãos diferentes sem dizer a relação (ex.: "nota média dos produtos mais vendidos": por unidade ou por valor?).
3. A âncora temporal mudar o resultado e a intenção não estiver clara (receita por compra × por entrega).
4. A métrica pedida não existir na ontologia (ofereça uma definição proposta, marcada como **não canônica**).

Formato da pergunta: uma frase, com as opções **e o impacto**. Exemplo:
> "Por *faturamento* você quer (a) GMV: produtos + frete de pedidos não cancelados, R$ 15,7 mi; (b) Receita: só produtos de pedidos entregues, R$ 13,2 mi; ou (c) Valor Pago: o que os clientes pagaram, incluindo juros, R$ 15,7 mi?"

## 3. Premissas padrão (declarar sempre no parecer)
- Status: `NOT IN ('canceled','unavailable')`, salvo indicação da métrica.
- Âncora: `order_purchase_timestamp`, salvo indicação da métrica.
- Janela: base inteira; para séries, `2017-01` a `2018-08`.
- Moeda: BRL, valores nominais (sem correção).
