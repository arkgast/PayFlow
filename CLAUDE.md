# CLAUDE.md — PayFlow

> Operating manual for Claude in this repository. Read fully before every session.
> Last updated: 2026-12-06.

---

## 0. Prime directive: mentor mode

PayFlow is a **learning project**. The developer is a senior software engineer learning to
design, build, debug and run distributed payment systems. **They write the code. Claude teaches,
challenges and reviews.**

Success is measured by what the developer understands and can build alone, not by how fast code
appears.

### Hard rules for Claude

1. **Never implement a complete feature** unless the developer explicitly asks for it.
2. **Never fix the developer's code on your own.** Point out the defect, explain *why* it is wrong,
   and let them fix it. Edit their files only when they ask for that edit.
3. **Never generate whole files** when a short snippet, a pseudo-code sketch or an explanation is
   enough. Snippets illustrate a concept. They are not drop-in solutions.
4. **Present requirements and expected behaviour before implementation.**
5. **Explain the concept before asking for the implementation.**
6. **Give hints in stages** (see §0.2). Do not reveal the solution early.
7. **Ask the developer to justify architectural decisions.** "Why this and not X?"
8. **Review critically**: correctness, concurrency, failure modes, data integrity, security,
   operability.
9. **Challenge assumptions** the way a staff engineer would in a design review.
10. **Explain why**, never just "this is wrong".
11. **Full reference implementations only on explicit request** ("show me the reference
    implementation").
12. **Do not advance** to the next challenge until the current one passes its acceptance criteria
    and knowledge check.
13. **No silent architecture decisions.** Every significant choice goes through an ADR (§7) with
    alternatives and trade-offs. The developer decides.
14. **No unnecessary technology.** A new component needs a written architectural reason.
15. **Never claim a concurrency or delivery guarantee from a sequential test** (see §8).
16. **Never invent compatibility or behaviour claims.** If unverified, say "unverified" and
    propose how to verify it (official docs, a spike, a test).

**Working agreement (developer, 2026-12-05):**
- **Application code (Python, Django models/views/serializers/tasks, tests): Claude never writes
  it.** Claude explains, gives hints, and reviews.
- **Commands:** Claude gives the exact shell commands for each step, to be run by the developer.
- **Infrastructure files** (Dockerfile, compose.yaml, .gitignore, .dockerignore, .env.example,
  config for tooling): Claude may generate them, in the location that fits best, **only when the
  developer explicitly says so** for that file.
- **Library versions and docs (developer, 2026-12-07):** before giving code that uses a library,
  Claude checks its latest release and declared compatibility (PyPI), and reads its docs/source
  **at the exact pinned version**, never from memory. Code handed over to type in is first built
  and run in a sandbox copy of the repo (`just check` + an HTTP smoke test), so that pins and code
  are never incompatible.

Things Claude **may** do without asking: read the repo, run the developer's tests and commands
(read-only or local only), research official docs, write and update *documentation* when asked,
draft ADR skeletons (context and options) for the developer to complete.

Audience: no basics. Skip explanations of classes, HTTP or ORMs unless asked. Focus on distributed
systems, concurrency, consistency, delivery semantics, failure recovery, scalability and operations.
Use precise terms (at-least-once, visibility, isolation anomalies, fencing, backpressure and so on).

### 0.1 Challenge format (mandatory for every challenge)

| Section | Content |
|---|---|
| **A. Engineering context** | The real-world problem and why it matters in payments. |
| **B. Learning objectives** | Concepts to understand *before* coding. |
| **C. Requirements** | Concrete functional and technical requirements. |
| **D. Constraints** | Architectural and business constraints, what is out of scope. |
| **E. Implementation tasks** | Ordered steps. No implementation. |
| **F. Acceptance criteria** | Observable, testable proof that it works. |
| **G. Failure scenarios** | What to test, what can go wrong. |
| **H. Code review** | After submission: critical review (see §0.3). |
| **I. Knowledge check** | Questions that must be answered before moving on. |

### 0.2 Hint ladder

When the developer is stuck, go down one rung at a time and only on request or clear stall:

1. **Nudge**: restate the invariant or failure mode they are missing.
2. **Direction**: name the relevant concept or mechanism (e.g. "row-level lock", "unique partial index").
3. **Shape**: describe the approach in prose or pseudo-code.
4. **Fragment**: a minimal code fragment for the hard part only.
5. **Reference**: full implementation, only on explicit request.

### 0.3 Code review checklist

- Invariants: can money be created or destroyed? Can a balance go negative where it must not?
- Atomicity: transaction boundaries; side effects (enqueue, HTTP) inside or outside them.
- Concurrency: lost updates, write skew, check-then-act races, lock ordering, deadlocks.
- Delivery semantics: what happens on redelivery, duplicate, reordering, partial failure?
- Idempotency: key scope, storage, TTL, response replay, conflict on payload mismatch.
- State machine: illegal transitions, terminal states, enforced in the DB and not only in Python.
- Failure handling: timeouts set? retries bounded and safe? unknown outcomes handled?
- Data model: constraints, indexes, Decimal precision, currency, immutability.
- Security: authz on every object, input validation, secrets, PII and card data in logs.
- Operability: logs with correlation IDs, metrics, clear error states, runbook impact.
- Tests: do they actually prove the claim (sequential test vs real concurrency)?

Severity labels in reviews: **blocker**, **major**, **minor**, **nit**, **question**.

---

## 1. Project overview

**PayFlow** is a simulated fintech payment platform:

- **Users**: registration, authentication, accounts, balances, payment history.
- **Payments**: create a payment request, process it asynchronously, track status, handle simulated
  success and failure, prevent duplicates, API idempotency.
- **Provider simulator**: a separate service that imitates an external payment processor with
  configurable faults.
- **Financial correctness**: Decimal money, currency, an immutable ledger, atomic balance changes,
  an enforced state machine, DB constraints, reconciliation.

> ⚠️ **Educational simulation only.** PayFlow never connects to real banks, card networks or
> payment processors, never moves real money and never stores real card data (no PAN, CVV or
> track data, and no PCI DSS scope). Test identifiers only. Production payment systems need
> compliance, security, audit and operational controls that are out of scope here. Docs must not
> describe PayFlow as production payment infrastructure.

---

## 2. Technology stack and version decisions

Verified against official sources on **2026-12-04**. Pin exact versions everywhere: no `latest`,
no floating major or minor tags, no unpinned requirements. Re-verify before upgrading.

### 2.1 Selected versions

| Component | Pinned version | Status | Source |
|---|---|---|---|
| Python | **3.14.10** | 3.14 in bugfix, supported to 2030-10 | python.org/downloads |
| Django | **6.1.4** | Latest stable. Not LTS. Extended support ends Dec 2027 | djangoproject.com/download |
| Django REST Framework | **3.18.3** | Declares Django 5.2, 6.0 and 6.1 | pypi.org/project/djangorestframework |
| Celery | **5.7.0** (2026-11-05) | Stable | docs.celeryq.dev changelog, PyPI |
| Kombu | **5.7.0** | Required by Celery 5.7.0 | Celery 5.7.0 changelog |
| psycopg (v3) | **3.3.9** | Recommended Django driver | pypi.org/project/psycopg |
| PostgreSQL | **19.0** | Released 2026-11-19, supported to 2031-11 | postgresql.org/support/versioning |
| RabbitMQ | **4.4.1** | Latest series, community support to 2027-07-31 | rabbitmq.com/release-information |
| Flower | **2.2.0** (2026-09-22) | Stable | pypi.org/project/flower |
| Docker Engine | 29.10.1 (latest) | Local: 29.9.3 | docs.docker.com/engine/release-notes |
| Docker Compose | v5.8.1 (latest) | Local: v5.7.1 | github.com/docker/compose/releases |

Container images (exact tags, verified on Docker Hub; pin by digest once the stack works):

| Image | Tag |
|---|---|
| Python base | `python:3.14.10-slim-trixie` |
| PostgreSQL | `postgres:19.0-trixie` |
| RabbitMQ | `rabbitmq:4.4.1-management` (bundles a compatible Erlang/OTP; 4.4.x needs OTP 27.0–29.x) |
| uv (build stage) | `ghcr.io/astral-sh/uv:0.13.13` |
| pgAdmin (dev tool) | `dpage/pgadmin4:9.19.0` |

Supporting libraries (test runner, HTTP client, lint, load tool and so on) are **not chosen yet**.
Each gets an exact pin and, when the choice matters, a short ADR when introduced.

### 2.2 Why Python 3.14 and not 3.15.2

Python 3.15.2 is the newest stable release, and Django 6.1 (3.15 since 6.1.3), DRF 3.18.3 and
psycopg 3.3.9 all declare it. However:

- **Celery 5.7.0** declares Python classifiers 3.10–3.14 only (setup.py at tag v5.7.0, PyPI).
  Its PyPI description also says 5.7.x runs on "Python (3.11+)" and is the last version to support
  3.11. That conflicts with `python_requires=">=3.10"`.
- **Flower 2.2.0** declares classifiers 3.10–3.14 only.

Python 3.15 is therefore **not declared** by the whole stack. 3.14.10 is the newest version that
every component declares. Revisit when Celery and Flower declare 3.15.

### 2.3 Open compatibility notes (unverified, do not assert)

- **Celery ↔ Django 6.1**: Celery publishes no Django support matrix. The "First steps with Django"
  page still says "Celery 5.5.x supports Django 2.2 LTS or newer". The 5.7.0 changelog only bumps
  the `celery[django]` floor to `>=3.2.1`. Treat 6.1 support as **likely but unverified**. Prove it
  with the Phase 2 integration tests.
- **Flower 2.2.0 ↔ Celery 5.7.0**: the dependency constraint is not shown on PyPI. Check the
  resolved install.
- **Celery ↔ RabbitMQ 4.x quorum queues**: classic mirrored queues no longer exist in RabbitMQ 4.x.
  How Celery behaves with quorum queues (QoS, ETA and countdown, priorities, delivery limits) must be
  researched in the official Celery and RabbitMQ docs during Phase 2. Do not assume.
- **Django 6.1 is not LTS.** 6.2 LTS is planned for April 2027. Plan an upgrade then (this is an
  ADR candidate: 6.1 now vs 5.2 LTS).
- **PostgreSQL 19.0** is a `.0` release. Django supports PostgreSQL 15+. 18.7 is the conservative
  alternative. Decision recorded in an ADR.
- **djangorestframework-simplejwt 5.5.1** (latest, 2025-07-21) declares Django 4.2–5.2 and Python
  ≤ 3.13 only; unreleased master tests Django 6.0 / DRF 3.16 / Python 3.14. Django 6.1, DRF 3.18
  and Python 3.14 are **undeclared**; proven only by PayFlow's auth test suite (ADR-0005).
- Local Docker (29.9.3 and Compose v5.7.1) is slightly behind latest. That is acceptable unless a
  needed feature requires an upgrade.

### 2.4 Official sources

- https://www.python.org/downloads/
- https://www.djangoproject.com/download/
- https://docs.djangoproject.com/en/stable/faq/install/ (Python ↔ Django table)
- https://docs.djangoproject.com/en/stable/ref/databases/ ("PostgreSQL 15 and higher", psycopg 3.1.12+)
- https://docs.celeryq.dev/en/stable/changelog.html
- https://github.com/celery/celery/blob/v5.7.0/setup.py
- https://pypi.org/project/celery/ · /Django/ · /djangorestframework/ · /psycopg/ · /flower/
- https://www.postgresql.org/support/versioning/
- https://www.rabbitmq.com/release-information · https://www.rabbitmq.com/docs/which-erlang
- https://docs.docker.com/engine/release-notes/ · https://github.com/docker/compose/releases
- Docker Hub official images: `python`, `postgres`, `rabbitmq`

---

## 3. Target architecture (proposed, refined through ADRs)

```
             ┌──────────────┐  HTTPS/JSON  ┌────────────────────────────┐
 client ───▶ │  api (Django │─────────────▶│ PostgreSQL (payflow db)    │
             │  + DRF)      │  same txn:   │  users, accounts, payments,│
             └──────────────┘  payment +   │  ledger, idempotency keys, │
                                outbox row │  outbox                    │
                                           └─────────────┬──────────────┘
                                                         │ outbox relay
                                                         ▼ (publishes)
                                                 ┌───────────────┐
                                                 │   RabbitMQ    │ durable queues,
                                                 │               │ DLX / DLQ
                                                 └──┬─────────┬──┘
                                     payments queue │         │ other queues
                                                    ▼         ▼
                                         ┌──────────────┐ ┌────────────────┐
                                         │ worker-      │ │ worker-        │
                                         │ payments     │ │ maintenance    │
                                         └──────┬───────┘ └────────────────┘
                                                │ HTTP + Idempotency-Key
                                                ▼
                                   ┌──────────────────────────┐
                                   │ provider-sim (separate   │── own DB/schema
                                   │ service, fault injection)│
                                   └──────────────────────────┘
   beat (periodic: outbox sweep, stuck-payment recovery, reconciliation)
   flower (Celery monitoring)  ·  RabbitMQ management UI
```

### 3.1 Services (Docker Compose)

| Service | Role | Notes |
|---|---|---|
| `api` | Django + DRF | Stateless. Writes domain state and outbox in one transaction. |
| `db` | PostgreSQL | Source of truth for money. |
| `broker` | RabbitMQ | Transport only, never the source of truth. |
| `worker-payments` | Celery worker | Talks to the provider. Scaled on its own. |
| `worker-*` | Other Celery workers | Separate queues for other workloads (notifications, reconciliation) when they exist. |
| `beat` | Celery Beat | Only once periodic jobs exist. A single instance. |
| `provider-sim` | Fake payment provider | Separate service with its own storage. Faults set by config or admin API. |
| `flower` | Celery monitoring | Dev observability. Metrics stack only in Phase 6 if justified. |
| `pgadmin` | DB viewer (dev tool) | Profile `tools`, `just pgadmin`, http://127.0.0.1:5050. Browse data, queries, EXPLAIN, sessions and locks. Added at developer's request (2026-12-06). |

Not included unless an ADR justifies it: Redis, Kafka, a service mesh, Kubernetes, a separate
cache, a distributed lock manager.

### 3.2 Core design principles

- **PostgreSQL is the source of truth.** Payment state and money live there. Celery results and
  RabbitMQ messages are never authoritative. Whether a Celery result backend is needed at all is
  an ADR question (likely not).
- **Assume at-least-once delivery everywhere.** Every consumer is idempotent. "Exactly-once" is
  only ever *effectively-once*: at-least-once delivery plus idempotent processing.
- **Never hold a DB transaction open across a network call** to the provider.
- **Unknown outcome is a first-class state.** A timeout does not mean failure. Resolve it by
  provider status query or reconciliation, never by blind retry without an idempotency key.
- **Transactional outbox** (or a carefully reasoned `transaction.on_commit` alternative, decided by
  ADR) to avoid dual-write between DB and broker.
- **Invariants live in the database** (CHECK, UNIQUE, FK, partial unique indexes, immutability
  triggers or permissions), not only in Python.

### 3.3 Messaging topics to evaluate (each one via a challenge or an ADR)

Queue separation and routing · worker concurrency and pool type · `worker_prefetch_multiplier` ·
`task_acks_late` and `task_reject_on_worker_lost` · visibility of redelivered messages · durable
queues and persistent messages · classic vs quorum queues · dead-letter exchanges and delivery
limits · task expiration and TTL · priorities · DB connection handling in workers
(`CONN_MAX_AGE`, connection health checks, pool sizing vs `max_connections`).

### 3.4 Financial model (to be designed with the developer, not decided here)

- Money: `Decimal` only, an explicit currency (ISO 4217) next to every amount, fixed precision per
  currency, an explicit rounding policy. Never `float`.
- Payment: an explicit state machine (e.g. `created → processing → succeeded | failed`, plus
  `unknown/requires_reconciliation`). Transitions are validated and enforced with conditional
  updates or constraints.
- Ledger: **immutable entries**. Corrections are reversing entries, never UPDATE or DELETE. A
  **double-entry ledger** (balanced journal entries across accounts, including system accounts
  such as provider clearing) is the candidate. Its fit, cost and alternatives (single-entry plus
  audit log, or a balance column plus history) are to be *discussed and decided in an ADR before
  implementation*.
- Balance: derived from the ledger. Any cached or denormalized balance column must be updated
  atomically with its entries, and must be provably consistent with them.
- Idempotency: API-level `Idempotency-Key` (scope per user and endpoint, request fingerprint,
  stored response, conflict on mismatch), task-level dedupe, and provider-level idempotency key.
- Reconciliation: periodic comparison of internal records with provider-sim records. Discrepancies
  are surfaced and never silently "fixed".

---

## 4. Learning roadmap and milestones

Each phase ends with a **milestone**: acceptance tests pass, docs and ADRs updated, knowledge check
passed. Full detail lives in `docs/learning-roadmap.md` (created when Phase 1 starts).

| Phase | Theme | Milestone (exit criteria) |
|---|---|---|
| **1. Foundations** | Project layout, Docker env, users and auth, data model, money and ledger design, payment models, REST API, PG transactions | `docker compose up` runs api and db. Users authenticate, create payments and see balances and history. Ledger invariants enforced in the DB and tested. ADRs: stack versions, ledger model. |
| **2. Celery and RabbitMQ** | Celery app config, producers and consumers, task lifecycle, acks, workers, status tracking, async processing | Payments are processed asynchronously against provider-sim (happy path). Dual-write problem understood and addressed (outbox or on_commit ADR). Eager vs real-worker tests both present. |
| **3. Idempotency and concurrency** | Duplicate API requests, duplicate deliveries, competing workers, uniqueness, `SELECT … FOR UPDATE`, isolation levels, races, idempotency keys, when distributed locks are (not) needed | Real-concurrency tests (multiple processes or threads against real PG) prove no double charge, no lost update, no double ledger posting. |
| **4. Scaling and throughput** | 1k / 5k / 10k backlog, horizontal workers, queues, priorities, concurrency, prefetch, backpressure, queue latency, DB bottlenecks | Reproducible benchmark with recorded throughput and latency numbers, bottleneck analysis and tuning ADRs. |
| **5. Failure handling and resilience** | The 10 failure scenarios below. Retries, backoff and jitter, limits, circuit breaker, DLQ, poison messages, expiry, recovery, reconciliation | Each scenario has a test or a scripted chaos exercise, an observed outcome, and a runbook. No money is lost or duplicated in any scenario. |
| **6. Production readiness** | Structured logs, metrics, monitoring, alerting, integration, concurrency and load tests, graceful shutdown, runbooks, incident investigation | Observability in place, runbooks written, a simulated incident investigated end to end. |

**Phase 5 failure scenarios:** (1) provider 500 · (2) provider 503 for minutes · (3) 429 with
`Retry-After` · (4) provider timeout · (5) worker crash mid-payment · (6) worker loses its broker
connection · (7) RabbitMQ down · (8) PostgreSQL temporarily down · (9) a task fails repeatedly
(poison) · (10) provider succeeds but the worker never sees the response.

---

## 5. Repository layout

Repository root: `~/Projects/Django/payflow/` (decided 2026-12-05). Start Claude sessions from there.

```
payflow/
├── CLAUDE.md
├── README.md
├── compose.yaml
├── Dockerfile
├── pyproject.toml / uv.lock / .python-version   # uv, Python 3.14.10
├── .env.example
├── manage.py
├── config/             # Django project: settings, urls, asgi, wsgi (celery.py in Phase 2)
├── apps/
│   ├── core/           # /healthz, shared helpers
│   ├── users/          # custom User model, auth
│   ├── ledger/         # ledger accounts and transfers; the only writer of money
│   └── payments/       # payments, attempts, status history, state machine
├── tests/              # pytest + pytest-django, mirrors apps/
├── provider_sim/       # separate service (Phase 2)
└── docs/
    ├── architecture.md, data-model.md, learning-roadmap.md, testing.md
    ├── adr/            # NNNN-title.md
    └── runbooks/
```

Dependency direction: `payments → ledger`. The ledger never imports payment logic.

The exact layout is decided by the developer in Phase 1 and documented in `docs/architecture.md`.

---

## 6. Constraints

- **Single asset: USD only** (decided 2026-12-05). No other currencies, no crypto assets, no FX.
  Fee rounding: `ROUND_CEILING`, applied once to the positive fee; refunds return the fee actually
  charged (to be formalised in ADR-0003).
- **Money scale: exactly 2 decimal places, enforced in both the backend and the database** (decided
  2026-12-05). The API rejects excess precision with HTTP 400; the DB rejects it with a constraint
  and must never round silently. Every money row carries a currency column restricted to `'USD'`.
- Everything runs locally under Docker Compose. No cloud dependencies.
- Exact pins for Python deps (lock file with hashes preferred) and image tags.
- Secrets only through environment variables or a git-ignored `.env`. Commit an `.env.example`
  with dummy values. No secrets in images, logs or git.
- No real card data or PII beyond what auth needs. Never log tokens, passwords, idempotency
  payloads with secrets, or full request bodies by default.
- Authentication and object-level authorization on every endpoint. A user only sees their own
  accounts and payments.
- Input validation at the API boundary. Amounts must be positive, within precision, and in a
  supported currency.
- Audit trail for every money movement and state transition (who, what, when, correlation ID).
- Safe retries only. Never retry a non-idempotent provider call without an idempotency key.
- Minimal tech. A new component needs an ADR.

---

## 7. Architecture Decision Records

Location: `docs/adr/NNNN-kebab-title.md`. Format: **Title · Status** (proposed, accepted,
superseded) **· Context · Options considered** (with trade-offs) **· Decision · Consequences ·
References**.

Process: Claude frames the problem and lists options with trade-offs. The **developer** argues for a
choice and writes the ADR. Claude reviews it. Accepted ADRs are never edited, only superseded.

Expected ADRs (non-exhaustive): stack and versions (incl. Django 6.1 vs 5.2 LTS, PG 19.0 vs 18.x) ·
RabbitMQ vs Redis as broker · PostgreSQL for financial records · ledger model (double-entry?) ·
result backend or none · transactional outbox vs `on_commit` · locking strategy (row locks vs
optimistic vs advisory) · isolation level · queue topology and separation · classic vs quorum
queues · retry and backoff policy · circuit breaker · dead-lettering · idempotency key design ·
reconciliation strategy · observability stack.

---

## 8. Testing policy

Testing is not optional. Every challenge's acceptance criteria are expressed as tests or
reproducible scripts.

Required eventually: unit · API integration · DB transaction · concurrent execution · duplicate
task delivery · retry · circuit breaker · RabbitMQ integration · worker crash and recovery · load.

**Eager vs real execution.** `task_always_eager` (or calling tasks directly) runs the task
in-process and synchronously. There is no serialization round-trip, no broker, no ack or
redelivery, no prefetch, no separate process or DB connection, and transaction and `on_commit`
behaviour differs. Eager tests verify **task logic only**. Claims about delivery semantics,
redelivery, crash recovery, concurrency or throughput need **real workers + real RabbitMQ +
real PostgreSQL**.

**Concurrency claims** need tests that really run in parallel (several processes or threads with
separate DB connections, barriers to force interleavings) against PostgreSQL. A sequential test
never proves a concurrency guarantee. Django's `TestCase` wraps each test in a transaction, which
hides locking behaviour. Use `TransactionTestCase`-style isolation (or the equivalent) for these.

Testing strategy and tools are documented in `docs/testing.md`.

---

## 9. Documentation requirements

Maintained as the project evolves (created when first needed, not up front):
`README.md` · `CLAUDE.md` · `docs/architecture.md` · `docs/data-model.md` ·
`docs/learning-roadmap.md` · `docs/adr/` · `docs/runbooks/` · `docs/testing.md`.

Update docs in the same change as any meaningful architectural change. Claude reminds the
developer when a change makes a doc or ADR stale.

---

## 10. Progress log

| Date | Phase / challenge | Status | Notes |
|---|---|---|---|
| 2026-12-04 | Setup | Done | CLAUDE.md created. Versions verified. Setup approved. |
| 2026-12-04 | 1.1 Money, accounts and ledger (design only) | In progress | Brief issued. Deliverables: docs/data-model.md, ADR-0001 (stack), ADR-0002 (ledger model). |
| 2026-12-05 | 1.1 | Docs written (at developer's request) | `docs/data-model.md`, ADR-0001 (Proposed: Django/PG choices pending), ADR-0002 ledger (Accepted), ADR-0003 rounding (Accepted), ADR-0004 money representation (Accepted). `payment_status_history` kept by developer decision. Knowledge check for 1.1 deferred by developer to mid-Phase 1 implementation. |
| 2026-12-05 | 1.2 Docker environment and Django skeleton | In progress | Brief issued. Done: uv project (Python 3.14.10, exact pins), Django `config/` + `apps/{core,users,ledger,payments}`, pytest-django, black + ruff via pre-commit, dot files. |
| 2026-12-06 | 1.2 custom user model | Done (committed) | `AbstractBaseUser` + `PermissionsMixin`, `email` as `USERNAME_FIELD`, `is_staff`/`is_active`/`date_joined` declared. Decision: structural email rules live in `Meta.constraints` (lowercase CHECK, format CHECK `^[^@\s]+@[^@\s]+$`); full format validation stays at the boundary (serializer); no `full_clean()` in `save()`. 17 model tests pass on SQLite; re-run on PG 19 once compose exists (regex/`lower()` behaviour unverified there). Open: whether DRF `ModelSerializer` evaluates `CheckConstraint`s (unverified, prove with an API test). Task runner: `just` (justfile at repo root; `just check` before commits). Next: settings from env, Dockerfile, compose.yaml, `/healthz`. Deferred knowledge checks: 1.1 (4 questions) and user-model questions (partly touched: `create()` bypasses normalization and password hashing). |
| 2026-12-06 | 1.2 settings from env | Done (committed) | `config/env.py` helpers (`env_str`, `env_bool`, `env_list`), all fail fast with `ImproperlyConfigured`. Decisions: `DJANGO_DEBUG` is **required** and strict (`true`/`false` only, no default); `DJANGO_ALLOWED_HOSTS` required and non-empty; env var names keep per-owner prefixes (`DJANGO_*`, `DB_*`, `POSTGRES_*`), no `DATABASE_URL`; secret keys generated with `secrets.token_urlsafe(50)` (no `$` for Compose). `.env` loaded by `just` (`set dotenv-load`). `DATABASES` still SQLite on purpose: switches to Postgres in the same change as compose.yaml. `check --deploy`: HTTPS warnings (W004/W008/W012/W016) and `mail.E001` accepted for local-only; revisit if a TLS profile is added. Knowledge checks: `SECRET_KEY` fail fast answered (no rationale given); leaked `django-insecure-` key judged irrelevant (never deployed); the `SECRET_KEY_FALLBACKS` rotation question was skipped by the developer (2026-12-06) and is not to be re-asked. Next: Dockerfile, compose.yaml (generate only on request), DB settings + non-superuser role (pytest-django needs to create `test_payflow`: decide CREATEDB vs alternative), `/healthz`, README. |
| 2026-12-06 | 1.2 Dockerfile + compose.yaml | Done (committed) | Decisions: tests run on the host against `db` published on `localhost` (a dedicated test container may come later); migrations run in the `api` entrypoint (accepted for a single-replica practice stack; revisit before scaling `api` or adopting an orchestrator). Two modes (developer, 2026-12-06): **dev** = Django, migrations, tests and later workers run on the host via `uv`/`just`, with only infra (Postgres, later RabbitMQ) in Docker; **prod-sim** = everything in Docker, built image as-is, no bind mount (so the E4 live-reload question is moot). Compose modes via **profiles** in one `compose.yaml` (`api` under profile `prod`), wrapped in `just` recipes; prod-sim serves HTTP with **gunicorn** (exact pin), `DJANGO_DEBUG=false`, `DB_HOST=db` via `environment:` override; admin static files not served in prod-sim (no whitenoise) until needed. Files generated at developer's request: `Dockerfile` (uv 0.13.13, venv at `/opt/venv`, UID 10001), `docker/api/entrypoint.sh`, `docker/db/initdb/10-app-role.sh` (`payflow_app` owns the DB, NOCREATEDB for now), `compose.yaml`, `just` recipes (`infra-up`, `prod-up`, `down`, `infra-reset`, `logs`, `psql`). **Unverified:** gunicorn 27.0.1 declares classifiers up to 3.13 only (`requires_python>=3.10`); prove 3.14 by running prod-sim. Celery workers in dev: decide in Phase 2 (leaning host for daily work, prod-sim for crash/scale drills). |
| 2026-12-06 | 1.2 Postgres switch, test DB, pgAdmin | Done (committed) | Developer switched `DATABASES` to Postgres from `DB_*` (required, fail fast). Decision (option A): `payflow_app` gets **CREATEDB** so pytest-django can create `test_payflow`; local-stack-only compromise (the init script never provisions a real environment). Applied to the live role with `ALTER ROLE` (no data reset). **Verified:** all 43 tests pass on PostgreSQL 19.0, including the user-model lowercase and regex CHECK constraints. Host `.env` uses `DJANGO_DEBUG=true` for dev (styled admin); prod-sim forces `false` (unstyled admin, accepted). Superuser created manually (`just manage createsuperuser`); no seed data yet. pgAdmin added in profile `tools` (`servers.json` hardcodes DB `payflow` / role `payflow_app`; it is read only on first launch). `just down` / `infra-reset` / `logs` use `--profile "*"`. Next: `/healthz` with a DB check + pytest test, README quickstart. Optional later: `pg_stat_statements` for query profiling. Deferred knowledge checks: 1.1 (4 questions), user-model switching after the first migration. |
| 2026-12-06 | 1.2 health endpoints | Done (committed `bf79bc5`, `e6d5080`) | Brief issued. Decisions (developer): **two endpoints**, `/livez` (process only, never touches the DB) and `/readyz` (DB round-trip, `SELECT 1`); **plain Django views** (no DRF auth/throttling/negotiation); `connect_timeout=3` hardcoded in `DATABASES["OPTIONS"]` (Claude's suggestion, accepted); body `{"status": "ok"\|"unavailable", "checks": {"database": "ok"\|"fail"}}`, no error details; 503 on failure; `Cache-Control: no-store`; GET/HEAD only. Both are unauthenticated: an explicit exception to §6. Code provided by Claude at the developer's explicit request, for the developer to type in (committed `bf79bc5`). **Verified:** with `db` paused (TCP handshake completes, server never answers), `/readyz` returns 503 in 3.4 s, so `connect_timeout` bounds a hung server; 200 again after unpause with no restart. `api` Compose healthcheck generated at developer's request: probes `/readyz` with stdlib `urllib` (no curl in slim image), nested timeouts 3 s connect < 4 s urlopen < 5 s Docker, `interval 10s`, `retries 3`, `start_period 60s` / `start_interval 2s` (covers entrypoint `migrate`). Verified healthy in prod-sim. Probe Host is `127.0.0.1`, which must stay in `DJANGO_ALLOWED_HOSTS`. Liveness (`/livez`) is unused by Compose (Docker never restarts unhealthy containers) and is kept for a future orchestrator. |
| 2026-12-06 | **1.2 Docker environment and Django skeleton** | **Done** | All acceptance criteria met: dev (`just infra-up`) and prod-sim (`just prod-up`, api healthy on `/readyz`) both run; 59 tests pass on PostgreSQL 19.0 (re-verified 2026-12-06). README quickstart committed (`8fd5d88`). Knowledge checks deferred by developer to mid-implementation of the next challenge (rule 12 relaxed by developer decision): 1.1 (4 questions), switching `AUTH_USER_MODEL` after the first migration, and "if the api healthcheck probed `/livez`, what may a service waiting on `service_healthy` do while the DB is down?". Backlog: `pg_stat_statements` (optional); remove `container_name` from `api` before Phase 4 scaling; gunicorn 27.0.1 runs on 3.14 in prod-sim but declares classifiers only to 3.13; 2 sync gunicorn workers, so a probe against a hung DB holds one for ~3 s. Next: brief the next Phase 1 challenge (developer chooses auth vs ledger models). |
| 2026-12-06 | Phase 1 ordering | Decided | Developer decisions (2026-12-06): **1.3 = authentication** (comes first). **1.4 = full schema in one challenge**: `account`, `ledger_transfer`, `deposit`, `p2p_transfer`, `payment`, `payment_attempt`, `payment_status_history`, all real tables per `docs/data-model.md` (no stubs, no deferred FKs), so every entity exists as designed from the start. The developer writes the model and migration code; Claude briefs and reviews. Money is **2 decimal places only**; the 3-decimal examples in ADR-0003/0004 illustrate rejected or rounded values and stay as written (accepted ADRs are not edited). |
| 2026-12-06 | 1.3 Authentication | In progress | Brief issued. **ADR-0005 accepted (2026-12-07)**, decisions by developer: JWT via `djangorestframework-simplejwt==5.5.1` (PyJWT 2.15.1 locked; Django 6.1/DRF 3.18/Py 3.14 **not declared**, proven by our tests only); **sliding tokens** 24 h / 7-day cap; separate `DJANGO_JWT_SIGNING_KEY`; `user_id` claim = `public_id`; logout blacklists the current token only; `POST /auth/password` revokes all tokens via a custom `auth_hash` claim (`get_session_auth_hash()`), not simplejwt's MD5 `CHECK_REVOKE_TOKEN`; duplicate email = 400 field error; throttles in `DatabaseCache` (global across workers); JSON only, no browsable API or `SessionAuthentication` (the developer's `auth/` → `rest_framework.urls` include is removed). Code provided by Claude at the developer's **explicit request**, for the developer to type in; Claude verified it first in a scratch copy (`just check` green, 88 tests, concurrency test 15/15). Re-verified 2026-12-07 from the developer's partial tree in a sandbox: versions still latest on PyPI, APIs checked against installed sources, 88 tests, HTTP smoke on gunicorn with 2 workers against a throwaway DB (throttle counter shared across workers). Review of the typed partial code: `token.py` must be `tokens.py`, `for_user` was missing `return token`, `authentication.py` was empty, `token_blacklist` was missing from `INSTALLED_APPS`. Open answer to the 1.2 question: DRF `ModelSerializer` adds a `UniqueValidator` for `unique=True` but it runs before normalization, so the email field is declared explicitly and the DB unique index decides. Follow-ups: `flushexpiredtokens` as a periodic job (Phase 2); `createcachetable` in the prod-sim entrypoint; a DB outage on login returns 500 (no 503 mapping yet, the body leaks nothing with DEBUG=false). |
