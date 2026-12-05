# PayFlow data model

- **Status:** Draft v1 (Challenge 1.1)
- **Last updated:** 2026-12-05
- **Related ADRs:** 0002 (ledger model), 0003 (rounding), 0004 (money representation)

> Educational simulation. No real money, card data or bank details are ever stored.

---

## 1. Glossary

| Term | Meaning |
|---|---|
| **Account** | A ledger bucket that holds USD. It is either a *user* account (owned by a user) or a *system* account (owned by PayFlow, representing the outside world or money in flight). |
| **Ledger transfer** | An immutable row recording that `amount` moved `from_account → to_account`. This is the only record of money. |
| **Balance** | The sum of incoming transfers minus the sum of outgoing transfers for an account. It is derived, never stored (v1). |
| **Payment** | A user's request to pay an external payee through the provider. Its `status` describes the workflow and can change. |
| **Payment attempt** | One call to the provider for a payment, with its outcome and error details. Append-only. |
| **Reserve / settle / release** | The three ledger moves of a payment: funds go to clearing when the payment is created, then to payouts on success, or back to the user on failure. |
| **Unknown outcome** | The provider may or may not have processed the payment (e.g. a timeout). This is not a failure. |
| **Clearing account** | A system account holding money whose final destination isn't known yet. |

---

## 2. Money representation (ADR-0004)

| Aspect | Rule |
|---|---|
| Currency | USD only. Every money row has `currency` with `CHECK (currency = 'USD')`. |
| DB type | `NUMERIC` with no fixed precision or scale, plus `CHECK (amount = round(amount, 2))` and an upper bound. Never `NUMERIC(p, 2)`, because that rounds silently. |
| Sign | Transfer amounts are always `> 0`. Direction comes from `from → to`. |
| Python | `decimal.Decimal` only. No `float`. |
| JSON | Strings with 2 decimal places: `"30.00"`. |
| Invalid input | More than 2 decimal places, `<= 0`, or non-USD: **HTTP 400** at the API, and an integrity error at the database. Input is never rounded. |
| Computed amounts | `ROUND_CEILING`, once, on positive values (ADR-0003). |

---

## 3. Entity overview

```mermaid
erDiagram
    USER ||--o{ ACCOUNT : owns
    ACCOUNT ||--o{ DEPOSIT : receives
    ACCOUNT ||--o{ P2P_TRANSFER : "sends / receives"
    ACCOUNT ||--o{ PAYMENT : "pays from"
    PAYMENT ||--o{ PAYMENT_ATTEMPT : has
    PAYMENT ||--o{ PAYMENT_STATUS_HISTORY : has
    ACCOUNT ||--o{ LEDGER_TRANSFER : "from / to"
    DEPOSIT ||--o| LEDGER_TRANSFER : "posted as"
    P2P_TRANSFER ||--o| LEDGER_TRANSFER : "posted as"
    PAYMENT ||--o{ LEDGER_TRANSFER : "reserve / settle / release"
```

---

## 4. Tables

`user` is Django's auth user and is not repeated here. Proposed table names omit the Django app
prefix.

### 4.1 `account`

| Column | Type | Constraints / notes |
|---|---|---|
| id | bigint identity | PK |
| owner_id | FK → user | NULL for system accounts |
| kind | text | `CHECK (kind IN ('user','system'))` |
| code | text | UNIQUE, e.g. `user:alice`, `clearing:provider_pending` |
| currency | char(3) | `CHECK (currency = 'USD')` |
| created_at | timestamptz | default `now()` |

- `CHECK ((kind = 'user') = (owner_id IS NOT NULL))`. User accounts have an owner, and system
  accounts don't.
- There is no `balance` column in v1. See §8.

### 4.2 `deposit`

| Column | Type | Constraints / notes |
|---|---|---|
| id | bigint identity | PK |
| account_id | FK → account | Must be a user account |
| amount | numeric | `> 0`, 2 decimal places, upper bound |
| currency | char(3) | `= 'USD'` |
| status | text | `CHECK (status IN ('completed'))` (simulated deposits complete instantly) |
| created_at | timestamptz | |

### 4.3 `p2p_transfer`

| Column | Type | Constraints / notes |
|---|---|---|
| id | bigint identity | PK |
| from_account_id | FK → account | User account |
| to_account_id | FK → account | User account. `CHECK (from_account_id <> to_account_id)` |
| amount | numeric | `> 0`, 2 decimal places |
| currency | char(3) | `= 'USD'` |
| status | text | `CHECK (status IN ('completed'))`. It is atomic, so there is no intermediate state. |
| created_at | timestamptz | |

### 4.4 `payment`

| Column | Type | Constraints / notes |
|---|---|---|
| id | bigint identity / public id | PK. Also used as the **provider idempotency key**. |
| account_id | FK → account | User account paying |
| payee_ref | text | Opaque simulated payee identifier. No real bank data. |
| amount | numeric | `> 0`, 2 decimal places |
| currency | char(3) | `= 'USD'` |
| status | text | `CHECK (status IN ('pending','processing','succeeded','failed','unknown'))` |
| idempotency_key | text | Client-supplied. `UNIQUE (account_id, idempotency_key)`. Full design in Phase 3. |
| provider_ref | text | Provider's id, set when the provider confirms |
| failure_code | text | Set only when `status = 'failed'` |
| created_at / updated_at | timestamptz | |

- `CHECK ((status = 'failed') = (failure_code IS NOT NULL))`
- `CHECK (status <> 'succeeded' OR provider_ref IS NOT NULL)`

### 4.5 `payment_status_history` (append-only)

| Column | Type | Constraints / notes |
|---|---|---|
| id | bigint identity | PK |
| payment_id | FK → payment | |
| from_status | text | NULL for creation |
| to_status | text | |
| reason | text | Short, non-sensitive, e.g. `provider 200`, `timeout, retries exhausted` |
| at | timestamptz | |

Written in the **same transaction** as every status change.

### 4.6 `payment_attempt` (append-only)

| Column | Type | Constraints / notes |
|---|---|---|
| id | bigint identity | PK |
| payment_id | FK → payment | |
| attempt_no | int | `UNIQUE (payment_id, attempt_no)` |
| provider_idempotency_key | text | The same value on every attempt of a payment |
| outcome | text | `CHECK (outcome IN ('success','declined','transient_error','timeout'))` |
| http_status | int | NULL on timeout |
| error_code | text | Provider or transport error code |
| error_detail | text | Sanitized message. No secrets, no full payloads. |
| provider_ref | text | When returned |
| latency_ms | int | |
| started_at | timestamptz | |

### 4.7 `ledger_transfer` (append-only, the only money table)

| Column | Type | Constraints / notes |
|---|---|---|
| id | bigint identity | PK |
| from_account_id | FK → account | |
| to_account_id | FK → account | `CHECK (from_account_id <> to_account_id)` |
| amount | numeric | `CHECK (amount > 0 AND amount = round(amount, 2))`, upper bound |
| currency | char(3) | `= 'USD'` |
| kind | text | `CHECK (kind IN ('deposit','p2p','reserve','settle','release'))` |
| deposit_id | FK → deposit | nullable |
| p2p_transfer_id | FK → p2p_transfer | nullable |
| payment_id | FK → payment | nullable |
| created_at | timestamptz | default `now()` |

- `CHECK (num_nonnulls(deposit_id, p2p_transfer_id, payment_id) = 1)`. Exactly one business
  reference is set.
- The kind must match the reference: `deposit` ⇒ `deposit_id`, `p2p` ⇒ `p2p_transfer_id`,
  `reserve|settle|release` ⇒ `payment_id`.
- `UNIQUE (deposit_id)`, `UNIQUE (p2p_transfer_id)`, `UNIQUE (payment_id, kind)` (partial
  indexes where the column is not null). These make double posting impossible.
- At most one of `settle` / `release` per payment, e.g. a partial unique index on `(payment_id)`
  where `kind IN ('settle','release')`.
- **Immutability:** a `BEFORE UPDATE OR DELETE` trigger (and a `TRUNCATE` trigger) raises an
  exception, and the application's DB role has no `UPDATE`/`DELETE` privilege on the table.
- Indexes on `(from_account_id)` and `(to_account_id)` for balance queries.

---

## 5. Payment state machine

```
            reserve funds
 (API) ──▶ PENDING ──worker picks up──▶ PROCESSING ──┬── provider OK ─────────▶ SUCCEEDED  (terminal)
                                         ▲    │       ├── provider declined ──▶ FAILED     (terminal)
                                         │    │       │
                         retry, same     │    └───────┘ transient error (503/429): attempt logged,
                         provider key    │              stays PROCESSING, retry with backoff
                                         │
                                         │    timeout / no response / retries exhausted
                                         └──────────── UNKNOWN ──status query / reconciliation──▶ SUCCEEDED | FAILED
```

| From | To | Trigger | Ledger effect |
|---|---|---|---|
| — | pending | API creates the payment (same transaction as the reserve) | **reserve** `user → clearing:provider_pending` |
| pending | processing | Worker picks it up | none |
| processing | processing | Transient error, retry scheduled | none (attempt row only) |
| processing | succeeded | Provider confirms | **settle** `clearing → world:payouts` |
| processing | failed | Provider definitively declines | **release** `clearing → user` |
| processing | unknown | Timeout or lost response, retries exhausted | none |
| unknown | succeeded | Status query or reconciliation finds success | **settle** |
| unknown | failed | Status query or reconciliation finds failure | **release** |

- `succeeded` and `failed` are **terminal**.
- Transitions use conditional updates (`UPDATE … WHERE id = ? AND status = <expected>`), so two
  workers can't both apply the same transition. Optionally, a trigger validates allowed
  `(from, to)` pairs.
- The status change, its `payment_status_history` row and its ledger transfer (if any) are
  committed in **one database transaction**.
- A provider call never happens inside an open DB transaction.

---

## 6. Posting rules

| Event | from → to | kind |
|---|---|---|
| Deposit | `world:deposits → user` | deposit |
| User-to-user | `user A → user B` | p2p |
| Payment created | `user → clearing:provider_pending` | reserve |
| Payment succeeded | `clearing:provider_pending → world:payouts` | settle |
| Payment failed | `clearing:provider_pending → user` | release |

Only the ledger module writes `ledger_transfer` rows.

---

## 7. Worked example: every row, in time order

Alice deposits 100.00, sends Bob 20.00, then makes three payments: PAY-1 (30.00) succeeds, PAY-2
(25.00) is declined, PAY-3 (15.00) hits a 503 and then a timeout, so its outcome is unknown.
Times are UTC on 2026-12-05.

### `account`

| id | owner | kind | code | currency |
|---|---|---|---|---|
| A1 | alice | user | `user:alice` | USD |
| A2 | bob | user | `user:bob` | USD |
| S1 | — | system | `world:deposits` | USD |
| S2 | — | system | `clearing:provider_pending` | USD |
| S3 | — | system | `world:payouts` | USD |

### `deposit`

| id | account_id | amount | currency | status | created_at |
|---|---|---|---|---|---|
| D1 | A1 | 100.00 | USD | completed | 10:00:00 |

### `p2p_transfer`

| id | from_account_id | to_account_id | amount | currency | status | created_at |
|---|---|---|---|---|---|---|
| X1 | A1 | A2 | 20.00 | USD | completed | 10:05:00 |

### `payment` (final state)

| id | account_id | payee_ref | amount | currency | status | idempotency_key | provider_ref | failure_code | created_at | updated_at |
|---|---|---|---|---|---|---|---|---|---|---|
| PAY-1 | A1 | payee_ext_42 | 30.00 | USD | succeeded | k-111 | prov_9f3 | — | 10:10:00 | 10:10:01 |
| PAY-2 | A1 | payee_ext_77 | 25.00 | USD | failed | k-222 | — | payee_account_closed | 10:20:00 | 10:20:01 |
| PAY-3 | A1 | payee_ext_91 | 15.00 | USD | unknown | k-333 | — | — | 10:30:00 | 10:30:47 |

### `payment_status_history`

| payment_id | from_status | to_status | reason | at |
|---|---|---|---|---|
| PAY-1 | — | pending | created via API | 10:10:00.000 |
| PAY-1 | pending | processing | worker picked up | 10:10:00.400 |
| PAY-1 | processing | succeeded | provider 200 | 10:10:00.600 |
| PAY-2 | — | pending | created via API | 10:20:00.000 |
| PAY-2 | pending | processing | worker picked up | 10:20:00.300 |
| PAY-2 | processing | failed | provider declined | 10:20:00.550 |
| PAY-3 | — | pending | created via API | 10:30:00.000 |
| PAY-3 | pending | processing | worker picked up | 10:30:00.350 |
| PAY-3 | processing | unknown | timeout, retries exhausted | 10:30:47.000 |

### `payment_attempt`

| id | payment_id | attempt_no | provider_idempotency_key | outcome | http_status | error_code | error_detail | provider_ref | latency_ms | started_at |
|---|---|---|---|---|---|---|---|---|---|---|
| AT1 | PAY-1 | 1 | PAY-1 | success | 200 | — | — | prov_9f3 | 180 | 10:10:00.410 |
| AT2 | PAY-2 | 1 | PAY-2 | declined | 422 | payee_account_closed | Payee account is closed | — | 210 | 10:20:00.320 |
| AT3 | PAY-3 | 1 | PAY-3 | transient_error | 503 | service_unavailable | retry_after: none | — | 95 | 10:30:00.360 |
| AT4 | PAY-3 | 2 | PAY-3 | timeout | — | read_timeout | no response after 5000 ms | — | 5000 | 10:30:42.000 |

### `ledger_transfer`

| id | from_account | to_account | amount | currency | kind | reference | created_at |
|---|---|---|---|---|---|---|---|
| T1 | S1 `world:deposits` | A1 `user:alice` | 100.00 | USD | deposit | deposit_id=D1 | 10:00:00 |
| T2 | A1 `user:alice` | A2 `user:bob` | 20.00 | USD | p2p | p2p_transfer_id=X1 | 10:05:00 |
| T3 | A1 `user:alice` | S2 `clearing:provider_pending` | 30.00 | USD | reserve | payment_id=PAY-1 | 10:10:00.000 |
| T4 | S2 `clearing:provider_pending` | S3 `world:payouts` | 30.00 | USD | settle | payment_id=PAY-1 | 10:10:00.600 |
| T5 | A1 `user:alice` | S2 `clearing:provider_pending` | 25.00 | USD | reserve | payment_id=PAY-2 | 10:20:00.000 |
| T6 | S2 `clearing:provider_pending` | A1 `user:alice` | 25.00 | USD | release | payment_id=PAY-2 | 10:20:00.550 |
| T7 | A1 `user:alice` | S2 `clearing:provider_pending` | 15.00 | USD | reserve | payment_id=PAY-3 | 10:30:00.000 |

### Resolving PAY-3: exactly one of these is appended later

| id | from_account | to_account | amount | kind | when |
|---|---|---|---|---|---|
| T8 | S2 `clearing:provider_pending` | S3 `world:payouts` | 15.00 | settle | Provider reports **succeeded** |
| T8 | S2 `clearing:provider_pending` | A1 `user:alice` | 15.00 | release | Provider reports **failed** |

### Derived balances after T7

| Account | In | Out | Balance |
|---|---|---|---|
| `user:alice` | T1 100 + T6 25 = 125.00 | T2 20 + T3 30 + T5 25 + T7 15 = 90.00 | **35.00** |
| `user:bob` | T2 20.00 | — | **20.00** |
| `clearing:provider_pending` | T3 30 + T5 25 + T7 15 = 70.00 | T4 30 + T6 25 = 55.00 | **15.00** |
| `world:payouts` | T4 30.00 | — | **30.00** |
| `world:deposits` | — | T1 100.00 | **−100.00** |
| **Total** | | | **0.00** |

---

## 8. Balances

- **v1:** the balance is derived: `SUM(amount) WHERE to_account = X` minus
  `SUM(amount) WHERE from_account = X`.
- Because payments reserve at creation, the ledger balance of a user account **is** the spendable
  balance. There is no separate "available balance" in v1.
- **Open (Phase 3 and 4):** a cached `balance` column, updated in the same transaction as each
  transfer. It allows `CHECK (balance >= 0)` for user accounts and O(1) reads, but needs locking
  and a drift check.

---

## 9. Invariants and enforcement

| # | Invariant | Layer | Mechanism | On violation |
|---|---|---|---|---|
| I1 | Amounts have exactly 2 decimal places and are > 0 | API + DB | Serializer validation; `CHECK (amount > 0 AND amount = round(amount, 2))` on an unconstrained `NUMERIC` | 400 / IntegrityError |
| I2 | Currency is USD | API + DB | Serializer; `CHECK (currency = 'USD')` | 400 / IntegrityError |
| I3 | Money is conserved | DB (structure) | A two-sided transfer balances by construction | Impossible to represent |
| I4 | Ledger is append-only | DB | UPDATE/DELETE/TRUNCATE triggers; role privileges | Exception |
| I5 | No double posting per business event | DB | Unique indexes on references and `(payment_id, kind)`; one settle/release per payment | IntegrityError (handled idempotently) |
| I6 | Exactly one business reference per transfer, matching its kind | DB | `num_nonnulls(...) = 1` plus kind/reference CHECK | IntegrityError |
| I7 | Valid payment transitions only | App + DB | Conditional UPDATE on the expected status; optional transition trigger | 0 rows updated → conflict |
| I8 | Status change, history and ledger move are atomic | App | One DB transaction | Rollback |
| I9 | User balance never goes below 0 | App (+ DB later) | Row lock on the account during the debit (Phase 3); CHECK if a cached balance is added | 400 / 409 insufficient funds |
| I10 | `clearing:provider_pending` = sum of in-flight payments | Reconciliation | Periodic job | Alert |
| I11 | System-wide total = 0.00 | Reconciliation | Periodic job | Alert |
| I12 | `world:payouts` matches provider records | Reconciliation | Phase 5 job | Alert, investigation |

---

## 10. Reconciliation checks

1. Sum of all account balances = **0.00**.
2. Balance of `clearing:provider_pending` = sum of `payment.amount` where status is `pending`,
   `processing` or `unknown`.
3. Balance of `world:payouts` = sum of payments the provider reports as succeeded.
4. Balance of `world:deposits` = −(sum of completed deposits).

---

## 11. Open questions

- **Refunds and reversals (R6):** new kinds (e.g. `refund`). Does a refund go through the
  provider, and through clearing? How do you prevent refunds that exceed the original payment?
- **Fees:** not in v1. When added: a `fees:revenue` system account and a `fee` kind, with rounding
  per ADR-0003.
- **Idempotency keys (Phase 3):** scope, stored request fingerprint and response, retention, and
  behaviour when the same key arrives with a different payload. A dedicated table vs the current
  `payment.idempotency_key` column.
- **Cached balance and locking strategy (Phase 3):** derived vs cached, `SELECT … FOR UPDATE` on
  the account row, and lock ordering for p2p transfers to avoid deadlocks.
- **Hot system accounts (Phase 4):** contention on `clearing:provider_pending`.
- **Django and unconstrained `NUMERIC` (Phase 1):** a custom field or explicit SQL. Check whether
  Django quantizes `Decimal` values before sending them to the database.
- **Unknown outcomes:** how long before an `unknown` payment escalates to a manual investigation?
