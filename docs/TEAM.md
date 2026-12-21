# Team responsibilities and contribution record

Forma is delivered by a team of three. Because the specification defines four tracks (Frontend, Backend, Data & Security, Operations & AI), the Data & Security scope is split between Frontend QA/Security and Backend/Operations. All work is tracked in [GitHub Issues](https://github.com/37822-glitch/course-catalog-team/issues?q=is%3Aissue) and integrated into `main` through pull requests with independent review.

## Team roster and role distribution (3-person team)

| Member | GitHub | Primary role | Responsibilities | Requirement scope |
| --- | --- | --- | --- | --- |
| Ерлан | [@37822-glitch](https://github.com/37822-glitch) | Backend, DevOps & AI | FastAPI REST & GraphQL services, PostgreSQL schema & migrations, video streaming, WebSocket broadcast, Docker Compose, GitHub Actions CI, VPS/HTTPS deployment, AI indexing & assistant | FR-01–07, API-01–06, VID-01–05, RT-01–03, AI-01–07, DEP-01–05, QA-01–05, FX-01–02, DOC-01–03 |
| Гайдар | [@GaidarSnifsMef](https://github.com/GaidarSnifsMef) | Frontend QA, Security & Team Docs | Frontend cleanup (`web/`), regression tests for safe redirect handling (`safeNext`/`loginPath`), dependency audits (`npm audit`, `pip-audit`), session-expiry check (`ACCESS_TOKEN_MINUTES=1`), DB outage & API log hygiene verification, team & defense documentation | UI-04, SEC-07, SEC-12, SEC-13, FR-04, DOC-04, DOC-05, GIT-02 |
| Нурмухаммед | [@azachtostoboy](https://github.com/azachtostoboy) | Frontend & Release Review | Release review and merge approval for `main`, frontend UX/navigation verification, student player & enrollment walkthroughs, demo rehearsal coordination | GIT-01, FR-01–07, UI-01–05, VID-06–07, RT-04, DOC-03 |

## Verified contributions, PRs, and Issues

| Member | Pull Requests | Linked Issues | Requirements closed & verification evidence |
| --- | --- | --- | --- |
| Ерлан (`@37822-glitch`) | [PR #1](https://github.com/37822-glitch/course-catalog-team/pull/1) (merged into `main` at [`459a571`](https://github.com/37822-glitch/course-catalog-team/commit/459a571)); follow-up PRs [#8](https://github.com/37822-glitch/course-catalog-team/pull/8), [#9](https://github.com/37822-glitch/course-catalog-team/pull/9), [#10](https://github.com/37822-glitch/course-catalog-team/pull/10), [#11](https://github.com/37822-glitch/course-catalog-team/pull/11) | [#2](https://github.com/37822-glitch/course-catalog-team/issues/2) (closed), [#4](https://github.com/37822-glitch/course-catalog-team/issues/4), [#5](https://github.com/37822-glitch/course-catalog-team/issues/5), [#6](https://github.com/37822-glitch/course-catalog-team/issues/6) | Integrated full-stack release (FR-01–08, API-01–06, VID-01–07, RT-01–04, AI-01–07, DEP-01–05, QA-01–05). Reviewed and merged by `@azachtostoboy`. Green CI [`Verify` on `main`](https://github.com/37822-glitch/course-catalog-team/actions/runs/50867287472) (`434 of 434 as expected`). |
| Гайдар (`@GaidarSnifsMef`) | [PR #12](https://github.com/37822-glitch/course-catalog-team/pull/12) (`chore/clean-web-and-sec-checks`, open for review); PR `docs/team-and-verification` (this PR) | [#3](https://github.com/37822-glitch/course-catalog-team/issues/3), [#4](https://github.com/37822-glitch/course-catalog-team/issues/4), [#7](https://github.com/37822-glitch/course-catalog-team/issues/7) | Closed UI-04 (removed `web/AGENTS.md` and `web/CLAUDE.md`), SEC-07 & FR-04 (regression tests in `web/tests/access.test.ts` + `ACCESS_TOKEN_MINUTES=1` expiry verification), SEC-12 (DB outage `503` without stacktrace + API log audit), SEC-13 (`npm audit --omit=dev` and `pip-audit` both 0 vulnerabilities), DOC-04, DOC-05, GIT-02. |
| Нурмухаммед (`@azachtostoboy`) | Approved and merged [PR #1](https://github.com/37822-glitch/course-catalog-team/pull/1#pullrequestreview-6446069799); reviewer for team PRs | [#2](https://github.com/37822-glitch/course-catalog-team/issues/2), [#3](https://github.com/37822-glitch/course-catalog-team/issues/3), [#7](https://github.com/37822-glitch/course-catalog-team/issues/7) | Independent review and merge of the integrated release into `main` (GIT-01), frontend user-flow verification, and defense rehearsal coordination. |

## Branch and review policy (GIT-01, GIT-02)

1. All changes enter `main` via feature or chore pull requests from each contributor's own GitHub account (`@37822-glitch`, `@GaidarSnifsMef`, `@azachtostoboy`).
2. Every PR must pass the [`Verify`](../.github/workflows/ci.yml) workflow (lint, unit tests, production build, Docker Compose startup, `alembic check`, and `check_all.py`) and receive approval from another team member before merge.
3. Commit messages reference exact requirement IDs (`UI-04`, `SEC-07`, `FR-04`, `DOC-04`, `DOC-05`, `GIT-02`, etc.) so reviewers can trace each requirement from issue to commit and verification evidence in [CHECKS.md](CHECKS.md).
