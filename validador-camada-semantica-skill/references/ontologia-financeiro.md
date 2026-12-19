# Domínio: Financeiro (Pagamentos)

> Bounded context: liquidação financeira do pedido. Tabela: `order_payments` (+ `orders` para status/datas).
> Ler junto: `regras-anti-fanout.md` se cruzar com `order_items` ou `order_reviews`.

## 1. Entidade, grão e identidade

| Entidade | Tabela | Grão (1 linha =) | Chave primária | Linhas |
|---|---|---|---|---|
| Pagamento | `order_payments` | 1 meio de pagamento usado no pedido | (`order_id`, `payment_sequential`) | 103.886 |

Regras de identidade:
- Um pedido pode ter **vários pagamentos** (2.961 pedidos), por exemplo cartão + voucher ou vários vouchers. `payment_sequential` numera esses meios.
- **`payment_installments` NÃO gera linhas.** Uma compra em 8x é **1 linha** com `payment_installments = 8` e `payment_value` = valor **total** daquele meio. Nunca multiplique `payment_value * payment_installments`.
- 1 pedido não tem pagamento registrado; 9 linhas têm `payment_value = 0` (incluindo os 3 `payment_type = 'not_defined'`).
- Pedidos `canceled`/`unavailable` **têm pagamentos registrados** (R$ 269,7 mil). O dataset não informa estorno, então eles precisam ser excluídos por filtro de status.

## 2. Colunas semânticas

| Coluna | Significado | Tipo semântico |
|---|---|---|
| `payment_type` | `credit_card`, `boleto`, `voucher`, `debit_card`, `not_defined` | Dimensão |
| `payment_installments` | Nº de parcelas do meio (informativo) | Atributo, **não aditivo** |
| `payment_value` | Valor total pago naquele meio | Monetário, aditivo |

## 3. Métricas canônicas

### M-PAGO: Valor Pago Realizado
- **Definição:** total efetivamente pago pelos clientes, somando todos os meios (inclusive voucher), em pedidos aprovados e não cancelados.
- **Fórmula:** `SUM(order_payments.payment_value)`
- **Filtro obrigatório:** `orders.order_status NOT IN ('canceled','unavailable') AND orders.order_approved_at IS NOT NULL`
- **Aditividade:** aditiva.
- **Âncora temporal padrão:** `order_approved_at` (aprovação financeira).
- **Valor de referência:** R$ 15.736.494,31.

### M-PAGO-MONETARIO: Valor Pago Monetário (variante)
- Igual a M-PAGO, **excluindo** `payment_type = 'voucher'`. Use quando a pergunta for sobre "entrada de caixa" ou "dinheiro novo", porque voucher é crédito/cupom já emitido.
- **Valor de referência:** R$ 15.386.619,91.

```sql
-- grão: 1 linha por meio de pagamento; seguro porque não há outra tabela 1:N no JOIN
SELECT
    SUM(p.payment_value)                                          AS valor_pago_realizado,
    SUM(p.payment_value) FILTER (WHERE p.payment_type <> 'voucher') AS valor_pago_monetario
FROM order_payments p
JOIN orders o ON o.order_id = p.order_id
WHERE o.order_status NOT IN ('canceled', 'unavailable')
  AND o.order_approved_at IS NOT NULL;
```

### M-MIX-PAGAMENTO: Participação por meio de pagamento
- `SUM(payment_value)` por `payment_type` / `SUM(payment_value)` total. É uma **razão**: calcule numerador e denominador no mesmo nível de agregação.
- Para "% de **pedidos** que usaram cartão", conte `COUNT(DISTINCT order_id)`, porque um pedido pode ter 2 meios.

## 4. Valor Pago ≠ GMV (reconciliação)
Por pedido, `SUM(payment_value)` bate com `SUM(price + freight_value)` em 99,6% dos casos. As divergências são esperadas:
- **291 pedidos com pago > itens:** juros de parcelamento no cartão (média de 5,9 parcelas).
- **89 pedidos com pago < itens:** descontos e arredondamentos.

Portanto, **nunca use `payment_value` como proxy de GMV**, nem `price` como proxy de valor pago. Se o usuário pedir "faturamento", ver glossário.

## 5. Armadilhas do domínio
- **F-01:** `JOIN order_payments` com `order_items` sem pré-agregar multiplica os dois lados (ver FANOUT-01). Medido: valor pago inflado de R$ 16,0 mi para R$ 20,3 mi (+27%).
- **F-02:** `AVG(payment_installments)` sobre linhas mistura vouchers (sempre 1x) com cartão; filtre `payment_type = 'credit_card'` para "parcelamento médio".
- **F-03:** `COUNT(*)` em `order_payments` = nº de meios, não de pedidos.
