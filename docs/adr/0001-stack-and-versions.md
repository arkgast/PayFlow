# 0001. Technology stack and pinned versions

- **Status:** Accepted (developer proceeded with the proposal on 2026-12-05)
- **Date:** 2026-12-05
- **Deciders:** PayFlow developer, with the mentor's review

## Context

PayFlow needs a pinned and verified stack. The stack is Django, Django REST Framework, Celery,
RabbitMQ, PostgreSQL and Python, all running under Docker Compose. Versions were checked against
official sources on 2026-12-04 (full list in `CLAUDE.md` §2).

Two choices carry real trade-offs:

1. **Django 6.1.4** (latest, not LTS) vs **Django 5.2 LTS**.
2. **PostgreSQL 19.0** (released 2026-11-19) vs **PostgreSQL 18.7**.

Python is fixed by compatibility. Python 3.15.2 is the newest release, but Celery 5.7.0 and
Flower 2.2.0 do not declare support for it. **Python 3.14.10** is the newest version that every
component declares.

## Options considered

### Django

| | Django 6.1.4 | Django 5.2.20 LTS |
|---|---|---|
| Support | Mainstream support ends Apr 2027, extended support ends Dec 2027 | Extended support until Apr 2028 |
| Python | 3.12–3.15 | 3.10–3.14 |
| DRF 3.18.3 | Declared | Declared |
| Celery 5.7.0 | No published matrix. Expected to work, **unverified** | No published matrix. Expected to work, **unverified** |
| Upgrade path | 6.2 LTS (Apr 2027) is a single minor-version step | 5.2 → 6.2 LTS crosses a major version |
| Learning value | Current APIs and documentation | Older APIs |

### PostgreSQL

| | PostgreSQL 19.0 | PostgreSQL 18.7 |
|---|---|---|
| Maturity | `.0` release, about two weeks old | Seventh patch release of its line |
| Support | Until Nov 2031 | Until Nov 2030 |
| Django support | Django supports PostgreSQL 15 and later | Same |
| Risk | Early bugs. Tooling and images are new | Lower |

## Decision

Matching the pins in `CLAUDE.md`:

- Django **6.1.4**, with a planned upgrade to 6.2 LTS after it is released in April 2027.
- PostgreSQL **19.0**. This is a learning environment, so the risk of a `.0` release is acceptable.
  If a 19.0 bug blocks progress, fall back to 18.7.
- Python **3.14.10**, Celery **5.7.0**, Kombu **5.7.0**, DRF **3.18.3**, psycopg **3.3.9**,
  RabbitMQ **4.4.1**, Flower **2.2.0**.
- Exact pins everywhere. Container images use exact tags, and are pinned by digest once the
  stack runs.

## Consequences

- Django 6.1 support ends December 2027, so an upgrade to 6.2 LTS must be scheduled.
- Celery 5.7 with Django 6.1 is **unverified**. The Phase 2 integration tests are the proof.
- Moving to Python 3.15 waits until Celery and Flower declare support for it.

## References

- https://www.djangoproject.com/download/
- https://docs.djangoproject.com/en/stable/faq/install/
- https://docs.djangoproject.com/en/stable/ref/databases/
- https://www.postgresql.org/support/versioning/
- https://www.python.org/downloads/
- https://github.com/celery/celery/blob/v5.7.0/setup.py
- https://pypi.org/project/flower/
