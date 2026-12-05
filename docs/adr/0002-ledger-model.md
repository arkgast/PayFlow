# 0002. Ledger model: double-entry, append-only transfers

- **Status:** Accepted
- **Date:** 2026-12-05
- **Deciders:** PayFlow developer, with the mentor's review

## Context

PayFlow moves money in three ways:

- deposits into user accounts,
- user-to-user transfers,
- outgoing payments carried out asynchronously by an external provider (simulated).

Provider payments can succeed, fail, or end in an **unknown** outcome (timeouts, lost responses).

At any moment the system must be able to answer **"where is every cent right now, and why?"**,
including while a payment is in flight. It must also make it hard for a bug to create or destroy
money.

A `status` field on a payment describes how a workflow is progressing. It is not accounting.

## Options considered

| Option | Shape | Pros | Cons |
|---|---|---|---|
| **A. Double-entry ledger** | Every movement goes *from* one account *to* another, including system accounts that represent the outside world | Money is conserved, and the database can enforce it. Every amount has a counterparty. Money in flight has a precise location (a clearing account). The postings themselves are the audit trail. Industry standard. | More rows and more design work. Balances are derived rather than a single column. System accounts become hot spots under contention. |
| **B. Balance column plus history table** | `account.balance` updated in place, with a transactions log next to it | Simple. Reading a balance is O(1). | Balance and history can drift apart. Nothing enforces conservation. Money in flight needs extra fields and flags. |
| **C. Single-entry plus audit log** | One signed row per account movement | Simple to append | No counterparty, so money can appear or vanish without breaking any rule. Reconciliation is hard. |

Within option A, there are sub-decisions:

| Sub-decision | Options | Choice | Reason |
|---|---|---|---|
| Entry shape | (1) N postings per journal entry, summing to zero; (2) **two-sided transfer**: one row with `from_account`, `to_account` and `amount` | **Transfer** | Every PayFlow flow moves money from one account to one other account. A transfer balances by construction, so no cross-row "sum = 0" trigger is needed. Multi-leg events (e.g. payment plus fee) become several transfers in one DB transaction. |
| When funds leave the user | (1) post only when the outcome is known; (2) **reserve when the payment is created** | **Reserve at creation** | Funds are protected immediately. A timeout or a worker crash cannot let the user spend the same money twice. |
| Linking a transfer to its business record | (1) polymorphic `ref_type` + `ref_id`; (2) **separate nullable foreign keys** plus a CHECK that exactly one is set | **Separate FKs** | Real referential integrity on financial data, at the cost of a few nullable columns. |
| Error and status information | (1) status on ledger rows; (2) **status on the payment, errors on attempts, ledger holds facts only** | **(2)** | A status on a ledger row would change what that row means over time, which breaks immutability. |

## Decision

**Option A: double-entry, using append-only two-sided transfers.**

### System accounts

| Account | Represents |
|---|---|
| `world:deposits` | Money that entered PayFlow from outside. Its balance goes negative as deposits arrive. |
| `clearing:provider_pending` | Money submitted to the provider whose outcome is not yet final. |
| `world:payouts` | Money that left PayFlow through the provider successfully. |

### Posting rules

| Business event | Ledger transfer | `kind` |
|---|---|---|
| Deposit completed | `world:deposits → user` | `deposit` |
| User-to-user transfer | `user A → user B` (one DB transaction) | `p2p` |
| Payment created (`pending`) | `user → clearing:provider_pending` | `reserve` |
| Payment `succeeded` | `clearing:provider_pending → world:payouts` | `settle` |
| Payment `failed` (definitive decline) | `clearing:provider_pending → user` | `release` |
| `processing`, retries, `unknown` | **No ledger change**. Funds stay in clearing. | — |

### Reference scenario

Alice deposits 100.00, sends Bob 20.00, then makes three payments: PAY-1 (30.00) succeeds,
PAY-2 (25.00) is declined, PAY-3 (15.00) ends unknown.

| id | from_account | to_account | amount | kind | ref |
|---|---|---|---|---|---|
| T1 | `world:deposits` | `user:alice` | 100.00 | deposit | D1 |
| T2 | `user:alice` | `user:bob` | 20.00 | p2p | X1 |
| T3 | `user:alice` | `clearing:provider_pending` | 30.00 | reserve | PAY-1 |
| T4 | `clearing:provider_pending` | `world:payouts` | 30.00 | settle | PAY-1 |
| T5 | `user:alice` | `clearing:provider_pending` | 25.00 | reserve | PAY-2 |
| T6 | `clearing:provider_pending` | `user:alice` | 25.00 | release | PAY-2 |
| T7 | `user:alice` | `clearing:provider_pending` | 15.00 | reserve | PAY-3 |

Resulting balances:

| Account | Balance |
|---|---|
| `user:alice` | 35.00 |
| `user:bob` | 20.00 |
| `clearing:provider_pending` | 15.00 (= PAY-3 in flight) |
| `world:payouts` | 30.00 |
| `world:deposits` | −100.00 |
| **Total** | **0.00** |

The full table-by-table walkthrough is in `docs/data-model.md` §7.

## Consequences

**Positive**
- Conservation by construction: the system-wide total is always 0.00.
- `clearing:provider_pending` always equals the sum of payments in `pending`, `processing` or
  `unknown`. That gives a continuous reconciliation check.
- An unknown outcome never loses money and never credits it back too early.
- No separate money audit log is needed. Status changes are audited in `payment_status_history`.

**Negative and risks**
- Balances are computed (`SUM` of incoming minus outgoing). Cost grows with history. A cached
  balance or snapshots may be needed later (see the Phase 3 and 4 decisions).
- "User balance ≥ 0" can't be a single-row CHECK on derived balances. It needs row locking
  (Phase 3) or a cached balance column with a CHECK.
- `clearing:provider_pending` is touched by every payment, which makes it a contention hot spot
  (Phase 4).
- More rows and more concepts than a balance column. Mitigation: a single ledger module is the
  only code allowed to write transfers.

**Non-goals**
- FX and multiple currencies (USD only). The model stays compatible, because each transfer
  carries a currency.
- Fees and refunds have no posting rules yet. They will be added through new `kind` values when
  introduced.

## References

- `docs/data-model.md`
- ADR-0003 (rounding), ADR-0004 (money representation)
- Martin Fowler, "Accounting Patterns" (account, entry, posting rules): https://martinfowler.com/eaaDev/AccountingNarrative.html
- TigerBeetle documentation, "Transfers" (two-sided transfer model): https://docs.tigerbeetle.com/
