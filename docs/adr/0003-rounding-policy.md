# 0003. Rounding policy for computed amounts

- **Status:** Accepted
- **Date:** 2026-12-05
- **Deciders:** PayFlow developer, with the mentor's review

## Context

User-supplied amounts are **never rounded**. Anything with more than 2 decimal places is rejected
(ADR-0004).

Amounts the system *computes*, such as future fees or percentages, can produce extra decimal
places (e.g. 2.9% of 10.32 = 0.29928). These must be rounded to 2 decimal places with a single,
explicit, documented rule.

Fees are not in scope yet. This policy applies as soon as any computed amount exists.

## Options considered

| Mode | 0.125 → | -0.121 → | Typical use | Notes |
|---|---|---|---|---|
| Round half to even (`ROUND_HALF_EVEN`) | 0.12 | -0.12 | Internal accruals and aggregations | No systematic bias. Python's `Decimal` default. |
| Round half up / away from zero (`ROUND_HALF_UP`) | 0.13 | -0.12 | Invoices and tax lines | Small upward bias. Matches PostgreSQL `round(numeric)`. |
| **Directed: toward +∞ (`ROUND_CEILING`)** | 0.13 | -0.12 | Contractual "never under-collect" | Always favours the side receiving the positive amount |
| Directed: away from zero (`ROUND_UP`) | 0.13 | -0.13 | — | The name is misleading: "up" here means a larger magnitude |

## Decision

1. **Mode: `ROUND_CEILING`** (toward positive infinity). Note that Python's `ROUND_UP` means away
   from zero, and is **not** this mode.
2. **Round once, at the end** of a calculation, never on intermediate results.
3. **Round only positive computed amounts** (e.g. the fee as a positive number). The direction of
   the money is applied afterwards, by the ledger transfer (`from → to`). This keeps the economic
   effect of rounding independent of any sign convention.
4. **Never recompute when reversing.** Refunds and reversals return the amount actually recorded
   in the ledger.
5. **One place of computation:** Python `Decimal` in the domain layer, with the rounding mode
   passed explicitly (`quantize(Decimal("0.01"), rounding=ROUND_CEILING)`). Never round in SQL,
   and never rely on a default `Decimal` context.
6. Any leftover from splitting an amount is allocated deterministically, and the transfers still
   sum exactly.

## Consequences

- Computed fees always favour the platform by up to 0.0099 per operation. This is a conscious
  choice, and would be disclosed in pricing terms in a real system. Consumer-protection rules in
  some jurisdictions restrict rounding that consistently favours the business.
- Fee refunds can't drift from the fee charged, because they are copied from the ledger.
- Code review must reject any `round()`, `float` or implicit `Decimal` context in money code.

## References

- Python `decimal` rounding modes: https://docs.python.org/3/library/decimal.html#rounding-modes
- PostgreSQL mathematical functions (`round(numeric)` rounds ties away from zero): https://www.postgresql.org/docs/current/functions-math.html
