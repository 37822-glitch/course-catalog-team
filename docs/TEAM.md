# Team responsibilities and contribution record

Forma is delivered by a team of three. Because the specification defines four tracks (Frontend, Backend, Data & Security, Operations & AI), the Data & Security scope is split between Frontend QA/Security and Backend/Operations. The release tasks are tracked in [GitHub Issues](https://github.com/37822-glitch/course-catalog-team/issues?q=is%3Aissue) and linked to the review record below.

## Team roster and role distribution (3-person team)

| Member | GitHub | Primary role | Responsibilities | Requirement scope |
| --- | --- | --- | --- | --- |
| Ерлан | [@37822-glitch](https://github.com/37822-glitch) | Backend, DevOps & AI | FastAPI REST & GraphQL services, PostgreSQL schema & migrations, video streaming, WebSocket broadcast, Docker Compose, GitHub Actions CI, VPS/HTTPS deployment, AI indexing & assistant | FR-01–07, API-01–06, VID-01–05, RT-01–03, AI-01–07, DEP-01–05, QA-01–05, FX-01–02, DOC-01–03 |
| Гайдар | [@GaidarSnifsMef](https://github.com/GaidarSnifsMef) | Frontend QA, Security & Team Docs | Frontend cleanup (`web/`), regression tests for safe redirect handling (`safeNext`/`loginPath`), dependency audits (`npm audit`, `pip-audit`), session-expiry check (`ACCESS_TOKEN_MINUTES=1`), DB outage & API log hygiene verification, team & defense documentation | UI-04, SEC-07, SEC-12, SEC-13, FR-04, DOC-04, DOC-05, GIT-02 |
| Нурмухаммед | [@azachtostoboy](https://github.com/azachtostoboy) | Frontend & Release Review | Release review and merge approval for `main`, frontend UX/navigation verification, student player & enrollment walkthroughs, demo rehearsal coordination | GIT-01, FR-01–07, UI-01–05, VID-06–07, RT-04, DOC-03 |

## Verified contributions, PRs, and Issues

| Member | Pull Requests | Linked Issues | Verified work and remaining evidence |
| --- | --- | --- | --- |
| Ерлан (`@37822-glitch`) | [PR #1](https://github.com/37822-glitch/course-catalog-team/pull/1) (merged into `main` at [`459a571`](https://github.com/37822-glitch/course-catalog-team/commit/459a571)) and follow-up PRs [#8](https://github.com/37822-glitch/course-catalog-team/pull/8), [#9](https://github.com/37822-glitch/course-catalog-team/pull/9), [#10](https://github.com/37822-glitch/course-catalog-team/pull/10), [#11](https://github.com/37822-glitch/course-catalog-team/pull/11) | [#2](https://github.com/37822-glitch/course-catalog-team/issues/2) (closed), [#5](https://github.com/37822-glitch/course-catalog-team/issues/5), [#6](https://github.com/37822-glitch/course-catalog-team/issues/6) | Integrated the full-stack release with mock AI (FR-01–08, API-01–06, VID-01–07, RT-01–04, DEP-01–05, QA-01–05). PR #1 was reviewed and merged by `@azachtostoboy`. Successful live AI verification remains in #5. Green CI [`Verify` on `main`](https://github.com/37822-glitch/course-catalog-team/actions/runs/50867287472) (`434 of 434 as expected`). |
| Гайдар (`@GaidarSnifsMef`) | [PR #12](https://github.com/37822-glitch/course-catalog-team/pull/12) merged at [`a772594`](https://github.com/37822-glitch/course-catalog-team/commit/a77259473ef3da30394e8aea422cbd1bfa7c354d) after [review by 37822-glitch](https://github.com/37822-glitch/course-catalog-team/pull/12#pullrequestreview-6446680168). [PR #13](https://github.com/37822-glitch/course-catalog-team/pull/13) merged at [`0963c07`](https://github.com/37822-glitch/course-catalog-team/commit/0963c070da571a9c2735b2b7ae120754d9c528ec) after [review by 37822-glitch](https://github.com/37822-glitch/course-catalog-team/pull/13#pullrequestreview-6446766436). | [#4](https://github.com/37822-glitch/course-catalog-team/issues/4), related to [#3](https://github.com/37822-glitch/course-catalog-team/issues/3) and [#7](https://github.com/37822-glitch/course-catalog-team/issues/7) | Added eight SEC-07 and FR-04 redirect cases in [access.test.ts](../web/tests/access.test.ts). Reported the SEC-12 outage and log checks and SEC-13 audits in #12. Documented DOC-04 and DOC-05 in [DEMO](DEMO.md), [CHECKS](CHECKS.md) and this roster. |
| Нурмухаммед (`@azachtostoboy`) | [Reviewed and merged PR #1](https://github.com/37822-glitch/course-catalog-team/pull/1#pullrequestreview-6446069799) | [#3](https://github.com/37822-glitch/course-catalog-team/issues/3), [#7](https://github.com/37822-glitch/course-catalog-team/issues/7) | GIT-01 release review. GIT-02 still needs a merged PR authored by this contributor. |

The roster lists responsibilities. For individual credit, link the author's own merged PR and its review for each stage. A review alone does not count as an authored change.

Release commits for PR #1 cover [REST and GraphQL](https://github.com/37822-glitch/course-catalog-team/commit/4106f14), [video and WebSocket](https://github.com/37822-glitch/course-catalog-team/commit/e90e229), [AI and extensions](https://github.com/37822-glitch/course-catalog-team/commit/8a63f53), [deployment](https://github.com/37822-glitch/course-catalog-team/commit/38ebc93) and [acceptance checks](https://github.com/37822-glitch/course-catalog-team/commit/2cdaacd).

## Branch and review policy (GIT-01, GIT-02)

1. All changes enter `main` via feature or chore pull requests from each contributor's own GitHub account (`@37822-glitch`, `@GaidarSnifsMef`, `@azachtostoboy`).
2. Every PR must pass the [`Verify`](../.github/workflows/ci.yml) workflow (lint, unit tests, production build, Docker Compose startup, `alembic check`, and `check_all.py`) and receive approval from another team member before merge.
3. Commit messages reference exact requirement IDs (`UI-04`, `SEC-07`, `FR-04`, `DOC-04`, `DOC-05`, `GIT-02`, etc.) so reviewers can trace each requirement from issue to commit and verification evidence in [CHECKS.md](CHECKS.md).
4. Link the assigned issue in the PR, explain the change and provide steps to repeat a successful case and a refusal. After merging, check Verify on `main` and record the stage, requirement, merged PR and reviewer here.
5. Before the [defense rehearsal](DEMO.md), each member should be able to trace a request from the browser to PostgreSQL and explain where the server enforces permissions.
