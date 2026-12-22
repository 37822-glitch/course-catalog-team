# Forma · Courses

[![Verify](https://github.com/37822-glitch/course-catalog-team/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/37822-glitch/course-catalog-team/actions/workflows/ci.yml)

[Open the live catalog](https://asyncmesh.net/courses) · [Create a student account](https://asyncmesh.net/register) · [API health](https://api.asyncmesh.net/health)

Forma is a video course catalog built from the Advanced Web Technologies Lab 9 projects. Students discover and save courses, enroll, watch lessons and track progress. Administrators manage courses, upload private videos and review learning activity.

![Course catalog on desktop](docs/screenshots/catalog.png)

## Local launch

Use Docker Compose v2 or later with ports 3000 and 8000 free. From an unpacked source archive, open its root and start with the second line.

```sh
git clone https://github.com/37822-glitch/course-catalog-team.git course-catalog-team && cd course-catalog-team
cp .env.example .env
docker compose up --build
```

The default branch is `main`. [Track assigned issues](https://github.com/37822-glitch/course-catalog-team/issues?q=is%3Aissue) and see the [release checks](docs/CHECKS.md).

Open [Forma](http://localhost:3000/courses) in Chrome. Use the exact hostname `localhost` for both services. The browser origin, session and WebSocket checks depend on it. [REST documentation](http://localhost:8000/docs), [GraphQL](http://localhost:8000/graphql) and the [health endpoint](http://localhost:8000/health) are available locally.

The first start creates random development secrets, applies migrations and seeds 12 courses, 8 student profiles and 39 lessons. Each published lesson has a private copy of the original 14-second [demonstration clip](api/seed/sample.mp4). The clip demonstrates seeking and completion. It is shared sample content across subjects.

### Demo accounts for local use only

| Account | Password | What to demonstrate |
| --- | --- | --- |
| `aigerim@example.com` | `aigerim-demo-pass` | Two enrollments and progress |
| `daniyar@example.com` | `daniyar-demo-pass` | Three enrollments and a different profile |
| `asel@example.com` | `asel-demo-password` | Empty list before the first enrollment |
| `admin@example.com` | `admin-demo-password` | Manage courses, lessons, uploads and analytics |

[Log in](http://localhost:3000/login) or [register](http://localhost:3000/register) with a new email and a 15–128 character password. Open the profile in the top right to log out. After 15 minutes sign in again to return to the requested page.

## Verification

In a second terminal in the repository root, use Python 3.13 with the local development stack running in the default mock mode.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-check.txt
python check_all.py
docker compose exec api alembic check
```

The acceptance script uses HTTPX and websockets and exits with a nonzero code on failure. It creates unique test accounts, removes its test enrollments, lessons and courses, and leaves those accounts in the local DB. Use a disposable development stack. When changing the video limit, pass the same `MAX_VIDEO_MB` to the checker. The supplied configuration uses 50 MiB. The CI job uses 2 MiB.

```sh
docker compose run --rm -v "$PWD/api/tests:/app/tests:ro" api python -m unittest discover -s tests
npm ci --prefix web
npm run lint --prefix web
npm test --prefix web
npm run build --prefix web
npm audit --omit=dev --prefix web
python -m pip install ruff pip-audit
ruff check api
pip-audit -r api/requirements.txt
```

Use Node 24 for the frontend checks. [CI](.github/workflows/ci.yml) runs on pull requests and pushes to main. Changes reach main only after independent teammate review. Record assignments and actual review evidence in [TEAM.md](docs/TEAM.md).

### Storage and AI

`docker compose down` stops the stack but keeps the named volumes. Restart with `docker compose up -d --wait`. Only for an intentionally disposable environment, `docker compose down -v` permanently removes that project's database, videos and generated credentials.

Mock mode is deterministic and needs no key. In `.env` select `AI_MODE=live` and set a server-only `OPENAI_API_KEY` for paid provider requests. Recreate the API with `docker compose up -d --wait api`, then run `docker compose exec api python reindex.py` after changing modes, models or dimensions. In live mode without a key, the catalog remains available and AI requests return 503. See the [live verification procedure](docs/AI_USE.md#live-verification) before testing with a real provider.

## Public deployment

[Forma](https://asyncmesh.net/courses) runs on a VPS with its own PostgreSQL database and video storage. Browse the catalog as a guest or [register](https://asyncmesh.net/register) to enroll, watch lessons and save progress. The demo accounts above work only on the local development stack. The public assistant uses deterministic mock mode. See the [deployment instructions](docs/DEPLOYMENT.md) for configuration and verification.

## Defense materials

- [Seven-minute demonstration and fallback screenshots](docs/DEMO.md)
- [Extra feature proposal](docs/PROPOSAL.md) · [Architecture, data, roles and trade-offs](docs/ARCHITECTURE.md)
- [Team contributions](docs/TEAM.md) · [AI use](docs/AI_USE.md)

- [Local acceptance results](docs/CHECKS.md)
