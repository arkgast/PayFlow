# 0004. Money representation: USD only, exactly 2 decimal places, enforced twice

- **Status:** Accepted
- **Date:** 2026-12-05
- **Deciders:** PayFlow developer, with the mentor's review

## Context

Money must be represented exactly, in the database, in the Python domain and on the wire. The
alternatives that were discussed and rejected are recorded below.

PostgreSQL behaviour that matters here: a value inserted into `NUMERIC(p, s)` with more than `s`
decimal places is **rounded silently** when the input is converted, which happens before any CHECK
constraint runs. A CHECK on such a column can never see the original value.

## Options considered

| Option | Verdict | Why |
|---|---|---|
| `float` / `double precision` | Rejected | Binary floating point can't represent most decimal fractions exactly |
| Two columns (integer part plus decimal part) | Rejected | Ambiguous scale (`1.05` vs `1.5`). No home for the sign of `-0.05`. More than one representation of the same value. Every SUM, CHECK and comparison has to reassemble the number. Couples the storage layout to the API contract. |
| `BIGINT` minor units (cents) | Not chosen | Exact and fast, but every boundary needs a conversion and people must read amounts in cents |
| `NUMERIC(p, 2)` | Rejected | Silently rounds 3-decimal values, which contradicts "never round input" |
| **`NUMERIC` (no fixed precision or scale) plus CHECK constraints** | **Chosen** | Stores exactly what it receives, so a CHECK can reject anything with more than 2 decimal places |
| Multi-currency / assets (incl. USDT) | Deferred | Scope cut: USD only. Each money row still carries a currency column. |

## Decision

| Aspect | Rule |
|---|---|
| Currency | **USD only.** Every money row has `currency` with `CHECK (currency = 'USD')`. |
| DB column | `amount NUMERIC` (no fixed scale), plus `CHECK (amount = round(amount, 2))`, plus an upper bound, e.g. `CHECK (amount <= 999999999999.99)` |
| Sign | Ledger transfer amounts are **always positive** (`CHECK (amount > 0)`). The direction is given by `from_account → to_account`. |
| Python | `decimal.Decimal` only. `float` is forbidden in money code. |
| API wire format | JSON **strings** with exactly 2 decimal places, e.g. `"30.00"`. JSON numbers are rejected. |
| Validation | **Both layers.** The API rejects more than 2 decimal places, non-positive values and non-USD currencies with **HTTP 400**. The database rejects them through constraints. No layer ever rounds input. |
| Computed amounts | Rounded per ADR-0003 before they reach the database |

## Consequences

- A bug anywhere (domain code, a worker, a migration, the shell) that produces `10.005` fails with
  an integrity error instead of silently storing `10.01`.
- **Implementation note (to verify in Phase 1):** Django's `DecimalField` requires `max_digits`
  and `decimal_places`, which map to `NUMERIC(p, s)`, the type that rounds silently. Getting an
  unconstrained `NUMERIC` column needs a custom field or a migration with explicit SQL. Also check
  whether Django quantizes `Decimal` values before sending them to the database.
- Adding a currency later means relaxing the `currency` CHECK and adding per-currency scale rules.
  The column already exists.

## References

- PostgreSQL numeric types: https://www.postgresql.org/docs/current/datatype-numeric.html
- Django `DecimalField`: https://docs.djangoproject.com/en/stable/ref/models/fields/#decimalfield
- ADR-0003 (rounding policy)
